import concurrent.futures
from datetime import datetime, timezone
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock

from test_blender_plan import quote
from test_blender_job import fixture, RenderJob
from blender_state import Journal
from blender_budget import Approval, Budget, exposure


class BudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = datetime(2026, 12, 17, 0, 20, tzinfo=timezone.utc).timestamp()
        self.path = Path(tmp.name) / "db"
        self.db = Journal(self.path, lambda: self.now)
        self.addCleanup(self.db.close)
        self.b = Budget(self.db)
        self.job = RenderJob.resolve(**fixture(), frames=[1])
        self.key = self.db.submit(self.job)
        self.approval = Approval(
            self.key, self.job.picture_hash, "runpod", "EU", 0.30, "2026-12-17T01:00:00Z", True
        )
        self.offer = quote(bounded_extras=True)

    def test_race_and_delayed_bill(self):
        def start(i):
            db = Journal(self.path, lambda: self.now)
            try:
                b = Budget(db)
                worker = b.reserve(self.key, self.offer, self.approval)
                b.record(worker, "PROVISIONING", handle=str(i))
                return worker
            except ValueError:
                return None
            finally:
                db.close()

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            result = list(filter(None, pool.map(start, [1, 2])))
        self.assertEqual(len(result), 1)
        w = result[0]
        self.b.record(w, "CLOSED", billed=0.01)
        self.assertEqual(exposure(self.db.db.execute("SELECT * FROM workers").fetchone()), 178334)
        self.b.record(w, "CLOSED", billed=0.34)
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.b.reserve(self.key, self.offer, self.approval)

    def test_rejections(self):
        for changes in (
            {"bounded_extras": False},
            {"region": "US"},
            {"gpu_usd_h": 4},
            {"expires": "2026-12-17T00:10:00Z"},
            {"startup_s": 500},
        ):
            with self.assertRaises(ValueError):
                self.b.reserve(self.key, {**self.offer, **changes}, self.approval)
        with self.assertRaises(ValueError):
            self.b.reserve(self.key, self.offer, None)
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM workers").fetchone()[0], 0)

    def test_lost_create_and_timeout(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        terminate = Mock()
        report = self.b.audit("runpod", lambda: [dict(name=w, id="unknown")], terminate)
        terminate.assert_not_called()
        self.assertEqual(report[0]["status"], "UNRESOLVED")
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            self.b.reserve(self.key, self.offer, self.approval)

    def test_failed_delete_and_reconciliation(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="owned")
        self.b.record(w, "READY")
        pods = [dict(name=w, id="owned"), dict(name="studio-other", id="other")]
        self.assertFalse(self.b.audit("runpod", lambda: pods))
        self.now += 31
        failed = Mock(side_effect=TimeoutError())
        self.b.audit("runpod", lambda: pods, failed)
        failed.assert_called_once_with("owned")
        report = self.b.audit("runpod", lambda: pods, lambda _: pods.pop(0))
        self.assertEqual(report[0]["status"], "CLOSED")
        self.assertEqual(pods[0]["id"], "other")

    def test_provision_deadline(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="one")
        self.now += 121
        with self.assertRaises(ValueError):
            self.b.record(w, "READY")

    def test_definite_rejection_only(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        receipt = dict(name=w, status="rejected", reserved_usd=0, http_status=400)
        for changes in ({"id": "one"}, {"status": "pending"}, {"http_status": 503}, {"name": "another"}):
            with self.assertRaises(ValueError):
                self.b.reject(w, {**receipt, **changes})
        self.b.reject(w, receipt)
        self.assertNotEqual(w, self.b.reserve(self.key, self.offer, self.approval))

    def test_confirm_absent_after_lost_delete(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b.record(w, "PROVISIONING", handle="owned")
        pods = [dict(name=w, id="owned")]

        def lost(handle):
            pods.clear()
            raise TimeoutError()

        self.now += 121
        self.assertEqual(self.b.audit("runpod", lambda: pods, lost)[0]["status"], "UNRESOLVED")
        self.assertEqual(self.b.audit("runpod", lambda: pods)[0]["status"], "CLOSED")
        self.assertGreater(exposure(self.db.db.execute("SELECT * FROM workers").fetchone()), 0)

    def test_unused_intent(self):
        w = self.b.reserve(self.key, self.offer, self.approval)
        self.b._release_unallocated(w, "NOT_SUBMITTED")
        second = self.b.reserve(self.key, self.offer, self.approval)
        self.assertNotEqual(second, w)
        self.assertEqual(self.b.audit("runpod", lambda: [])[0]["status"], "UNRESOLVED")
