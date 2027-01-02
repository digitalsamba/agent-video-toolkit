from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import gpu_canary as trial
from gpu_plan import fingerprint


class Canary(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "drill.db"
        self.db = self.enterContext(closing(sqlite3.connect(self.path)))
        self.create = Mock(return_value="42")
        self.request = trial.public_probe()

    def begin(self, expires=60):
        approval = fingerprint(["probe", self.request, expires])
        return trial.begin(self.db, "probe", self.request, approval, expires, self.create, clock=lambda: 0)

    def test_only_public_probe_once(self):
        for key, value in [("files", ["secret"]), ("command", ["render"]), ("workers", 2), ("trial", "V2")]:
            with patch.dict(self.request, {key: value}), self.assertRaises(ValueError):
                self.begin()
        with self.assertRaises(ValueError):
            self.begin(0)
        self.create.assert_not_called()
        self.begin()
        with self.assertRaises(sqlite3.IntegrityError):
            self.begin()
        with self.assertRaises(ValueError):
            trial.receipt(self.db, "probe", "45")
        self.create.assert_called_once()

    def test_restart_after_lost_reply_and_delayed_resource(self):
        self.create.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.begin()
        api = Mock()
        item = dict(name="probe", id="42")
        other = dict(name="other", id="43")
        with closing(sqlite3.connect(self.path)) as db:
            with self.assertRaisesRegex(ValueError, "Unconfirmed"):
                trial.recover(db, api)
            trial.receipt(db, "probe", "42")
            api.audit_inventory.side_effect = [PermissionError(), [], [dict(item, id="43")],
                                              [item, other], [item, other], [other]]
            for error in (PermissionError, ValueError, ValueError):
                with self.assertRaises(error):
                    trial.recover(db, api)
            api.destroy.assert_not_called()
            api.destroy.side_effect = [TimeoutError(), None]
            with self.assertRaises(TimeoutError):
                trial.recover(db, api)
            trial.recover(db, api)
            trial.recover(db, api)
            self.assertEqual(api.destroy.call_count, 2)
            for call in api.destroy.call_args_list:
                self.assertEqual(call.args, ("probe", "42"))
            self.assertEqual(db.execute("SELECT state FROM v1").fetchone()[0], "closed")
        with self.assertRaises(sqlite3.IntegrityError):
            self.begin()

    def test_restart_after_failed_final_audit(self):
        self.begin()
        api = Mock()
        api.audit_inventory.side_effect = [[dict(name="probe", id="42")], PermissionError(), [], []]
        with self.assertRaises(PermissionError):
            trial.recover(self.db, api)
        with closing(sqlite3.connect(self.path)) as db:
            trial.recover(db, api)
            self.assertTrue(api.destroy.call_args.kwargs["acknowledged"])
            self.assertEqual(db.execute("SELECT state FROM v1").fetchone()[0], "closed")

    def test_crash_before_delete_is_not_acknowledgement(self):
        self.begin()
        api = Mock()
        api.audit_inventory.side_effect = [[dict(name="probe", id="42")], [], []]
        api.destroy.side_effect = [TimeoutError(), None]
        with self.assertRaises(TimeoutError):
            trial.recover(self.db, api)
        trial.recover(self.db, api)
        self.assertFalse(api.destroy.call_args.kwargs["acknowledged"])

    def test_expiry_after_reservation_never_dispatches(self):
        approval = fingerprint(["probe", self.request, 60])
        with self.assertRaisesRegex(ValueError, "after reservation"):
            trial.begin(self.db, "probe", self.request, approval, 60, self.create,
                        clock=Mock(side_effect=[0, 0, 61]))
        self.create.assert_not_called()
        with self.assertRaisesRegex(ValueError, "without dispatch"):
            trial.recover(self.db, Mock())
        with self.assertRaises(sqlite3.IntegrityError):
            self.begin()

    def test_numeric_receipt_survives_database_error_in_private_exception(self):
        self.create.return_value = 42
        with patch.object(trial, "receipt", side_effect=sqlite3.OperationalError()), self.assertRaisesRegex(
                RuntimeError, "42"):
            self.begin()
        self.assertEqual(self.db.execute("SELECT state FROM v1").fetchone()[0], "pending")
        with self.assertRaises(sqlite3.IntegrityError):
            self.begin()

    def test_throttled_audit_retains_receipt(self):
        from blender_market import Transient

        self.begin()
        api = Mock()
        api.audit_inventory.side_effect = Transient()
        waits = []
        with self.assertRaises(Transient):
            trial.recover(self.db, api, sleep=waits.append)
        self.assertEqual(waits, [20, 20])
        api.destroy.assert_not_called()
        self.assertEqual(self.db.execute("SELECT handle,state FROM v1").fetchone(), ("42", "created"))

    def test_numeric_receipt(self):
        self.create.return_value = 42
        self.assertEqual(self.begin(), "42")
        self.assertEqual(self.db.execute("SELECT handle FROM v1").fetchone()[0], "42")


class Supervision(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.window = trial.PollWindow(lambda: self.now, self.advance)
        self.api = Mock()
        self.api.find.return_value = ("42", True, 0.4)
        self.guard = Mock(return_value=True)
        self.collect = Mock(return_value=False)

    def advance(self, seconds):
        self.now += seconds

    def monitor(self, end=45):
        return trial.monitor(self.api, "probe", "42", 0.4, end, self.guard, self.collect,
                             window=self.window)

    def test_independent_collection_and_backoff(self):
        from blender_market import Transient

        self.api.find.side_effect = [Transient(), ("42", False, None), ("42", True, 0.4)]
        self.collect.side_effect = lambda: self.now >= 10
        self.monitor()
        self.assertEqual(self.now, 34)
        self.assertEqual(self.api.find.call_count, 3)
        self.assertEqual(self.collect.call_count, 6)

    def test_no_success_after_deadline_or_guard_loss(self):
        def slow():
            self.advance(45)
            return True

        self.collect.side_effect = slow
        with self.assertRaises(TimeoutError):
            self.monitor()
        self.now = 0
        self.guard.return_value = False
        with self.assertRaises(RuntimeError):
            self.monitor()
        self.api.find.assert_called_once()

    def test_no_unverified_worker(self):
        for row in (("9", True, 0.4), ("42", True, None), ("42", False, 0.41), ("42", True, float("nan"))):
            self.window = trial.PollWindow(lambda: self.now, self.advance)
            self.api.find.return_value = row
            with self.assertRaises(ValueError):
                self.monitor()
        self.collect.assert_not_called()

    def test_throttle_limit(self):
        from blender_market import Transient

        self.api.find.side_effect = Transient()
        with self.assertRaises(Transient):
            self.monitor()
        self.assertEqual(self.now, 40)
        with patch.object(trial, "recover") as recovery:
            self.window.cleanup(Mock(), self.api)
            recovery.assert_called_once()
        self.assertEqual(self.now, 60)

    def test_replay(self):
        result = trial.poll_drill()
        self.assertEqual(result["inventory_s"], [0, 14, 34, 48, 62, 76, 90, 104, 118])
        self.assertEqual(result["returned_s"], 118)
        self.assertEqual(result["cleanup_reads_s"], [132, 142, 162, 172, 182, 192, 202, 212, 222])
        self.assertEqual(result["status"], "closed")
