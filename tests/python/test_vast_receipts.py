from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import vast_receipts as vr


def entry(seq=10, **extra):
    return dict(dict(id=seq, api_route="api.ask_PUT", args=dict(contract_id=41), user_id=1,
                     api_key_id=2, created_at=101.2), **extra)


def page(*rows, **extra):
    return dict(dict(audit_logs=list(rows), logs_found=len(rows), total_logs=len(rows),
                     success=True, next_token=None), **extra)


class Receipts(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api._call.return_value = page()
        self.api.audit_inventory.return_value = []
        self.identity = self.enterContext(patch.object(vr, "identity", return_value=1))
        self.label = "v1-" + "a" * 32
        self.intent = vr.before_dispatch(self.api, 1, 2, self.label, 100, 200)
        self.api.audit_inventory.return_value = [dict(id="41", name=self.label)]
        self.api._call.return_value = page(entry())

    def recover(self):
        return vr.candidate(self.api, self.intent, now=lambda: 260)

    def test_exact_independent_match_is_read_only(self):
        event = self.recover()
        self.assertEqual(event.contract, 41)
        self.assertNotIn("contract", repr(event))
        self.assertEqual(self.api.audit_inventory.call_count, 3)
        for args, kwargs in self.api._call.call_args_list:
            self.assertEqual(args, ("GET", "/v1/audit_logs/"))
            self.assertTrue(kwargs["listing"])
        self.api.destroy.assert_not_called()

    def test_conflicts_and_missing_events(self):
        for data in (page(), page(entry(), entry(9)), page(entry(user_id=2)), page(entry(api_key_id=3)),
                     page(entry(created_at=99)), page(entry(created_at=200)), page(entry(args={})),
                     page(entry(args={"contract_id": True})), page(entry(api_route="api.instance_POST")),
                     page(entry(), total_logs=2), page(entry(), logs_found=True), page(entry(), success=False)):
            self.api._call.return_value = data
            with self.assertRaises(vr.CatalogError):
                self.recover()

    def test_not_yet_quiet_or_wrong_identity(self):
        with self.assertRaises(vr.CatalogError):
            vr.candidate(self.api, self.intent, now=lambda: 259)
        self.identity.return_value = 2
        with self.assertRaises(vr.CatalogError):
            self.recover()

    def test_racing_snapshot_or_renamed_instance(self):
        self.api._call.side_effect = [page(entry()), page(entry(11), entry())]
        with self.assertRaises(vr.CatalogError):
            self.recover()
        self.api._call.side_effect = None
        for rows in ([], [dict(id="42", name=self.label)], [dict(id="41", name="other")],
                     [dict(id="41", name=self.label)] * 2):
            self.api.audit_inventory.side_effect = [[dict(id="41", name=self.label)], rows]
            with self.assertRaises(vr.CatalogError):
                self.recover()

    def test_cross_page_order_and_truncation(self):
        first = page(entry(), total_logs=2, next_token="next")
        self.api._call.side_effect = [first, page(entry(9, args=dict(contract_id=42)), total_logs=2)]
        self.assertEqual(len(vr.history(self.api, 1)), 2)
        for last in (first, page(entry(), total_logs=2), page(entry(9)), page(total_logs=2)):
            self.api._call.side_effect = [first, last]
            with self.assertRaises(vr.CatalogError):
                vr.history(self.api, 1)

    def test_never_reuse_baseline_or_occupied_slot(self):
        with self.assertRaises(vr.CatalogError):
            vr.before_dispatch(self.api, 1, 2, self.label, 150, 200)
        self.api.audit_inventory.return_value = []
        old = vr.before_dispatch(self.api, 1, 2, self.label, 150, 200)
        self.api._call.return_value = page(entry(11, created_at=151), entry())
        self.api.audit_inventory.return_value = [dict(id="41", name=self.label)]
        with self.assertRaises(vr.CatalogError):
            vr.candidate(self.api, old, now=lambda: 260)

    def test_summary_excludes_known_ids_and_reports_ambiguity(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "journal.db"
        db = sqlite3.connect(path)
        db.executescript("""CREATE TABLE workers(handle,started,deadline,provider);
            INSERT INTO workers VALUES('41',100,200,'vast'),(NULL,100,200,'vast'),(NULL,120,180,'vast');""")
        db.close()
        events = [vr.Event(10, 1, 2, 130, 41, True)]
        self.assertEqual(vr.summary(events, path)["unresolved_windows_with_events"], 0)
        events.extend([vr.Event(12, 1, 3, 140, 43, True), vr.Event(13, 1, None, 150, 44, False)])
        foreign = vr.summary(events, path)
        self.assertEqual(foreign["other_key_windows"], 2)
        self.assertEqual(foreign["unresolved_windows_with_events"], 0)
        self.assertEqual(foreign["orphan_delete_events"], 1)
        events = events[:1] + [vr.Event(11, 1, 2, 140, 42, True)]
        report = vr.summary(events, path)
        self.assertEqual(report["ambiguous_windows"], 2)
        self.assertEqual(report["unjournaled_without_delete_event"], 1)
        self.assertFalse(report["automatic_adoption"])
        with self.assertRaises(vr.CatalogError):
            vr.summary(events[1:], path)
