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
        self.tagged = entry(args=dict(contract_id=41, user_agent=self.intent.user_agent))
        self.api._call.return_value = page(self.tagged)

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

    def test_new_request_requires_its_exact_agent(self):
        agent = self.intent.user_agent
        self.assertRegex(agent, r"^studio-v1/1 dispatch-[0-9a-f]{32}$")
        self.assertNotIn(agent, repr(self.intent))
        for value in (None, agent[:-1], agent + " ", agent.upper(), "python-requests/1",
                      "studio-v1/1 dispatch-" + "0" * 32, {"private": agent}):
            self.api._call.return_value = page(entry(args=dict(contract_id=41, user_agent=value)))
            with self.assertRaises(vr.CatalogError):
                self.recover()
        self.api._call.side_effect = [page(self.tagged), page(entry())]
        with self.assertRaises(vr.CatalogError):
            self.recover()
        self.api.destroy.assert_not_called()

    def test_old_tag_cannot_be_reused(self):
        self.api.audit_inventory.return_value = []
        with patch.object(vr.secrets, "token_hex", return_value=self.intent.user_agent[-32:]):
            with self.assertRaises(vr.CatalogError):
                vr.before_dispatch(self.api, 1, 2, self.label, 150, 200)

    def test_history_keeps_only_recognised_dispatch_values(self):
        self.api._call.return_value = page(entry(args=dict(contract_id=41, user_agent="private")))
        events = vr.history(self.api, 1)
        self.assertIsNone(events[0].user_agent)
        self.assertEqual(vr.summary(events)["tagged_creations"], 0)
        self.api._call.return_value = page(self.tagged)
        self.assertEqual(vr.summary(vr.history(self.api, 1))["tagged_creations"], 1)

    def test_conflicts_and_missing_events(self):
        for data in (page(), page(self.tagged, dict(self.tagged, id=9)), page(dict(self.tagged, user_id=2)),
                     page(dict(self.tagged, api_key_id=3)), page(dict(self.tagged, created_at=99)),
                     page(dict(self.tagged, created_at=200)), page(entry(args={})),
                     page(entry(args=dict(contract_id=True, user_agent=self.intent.user_agent))),
                     page(dict(self.tagged, api_route="api.instance_POST")), page(self.tagged, total_logs=2),
                     page(self.tagged, logs_found=True), page(self.tagged, success=False)):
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
        self.api._call.side_effect = [page(self.tagged), page(entry(11), self.tagged)]
        with self.assertRaises(vr.CatalogError):
            self.recover()
        self.api._call.side_effect = None
        self.api._call.return_value = page(self.tagged)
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
        changed = entry(11, created_at=151, args=dict(contract_id=41, user_agent=old.user_agent))
        self.api._call.return_value = page(changed, self.tagged)
        self.api.audit_inventory.return_value = [dict(id="41", name=self.label)]
        with self.assertRaises(vr.CatalogError):
            vr.candidate(self.api, old, now=lambda: 260)

    def test_tagged_closeout_requires_both_views_and_preserves_privacy(self):
        primary = Mock(headers={"Authorization": "Bearer primary"})
        self.api.headers = {"Authorization": "Bearer recovery"}
        deleted = entry(11, api_route="api.instance_DELETE", args={"instance_id": 41}, created_at=210)
        good = page(deleted, self.tagged)
        primary._call.return_value = self.api._call.return_value = good
        primary.audit_inventory.return_value = self.api.audit_inventory.return_value = []

        def review():
            return vr.review_closed_trial(primary, self.api, self.intent, "41")

        self.assertEqual(review(), dict(exact_tag=True, matching_receipt=True, later_delete=True,
                                       inventories_empty=True, automatic_adoption=False, settlement_verified=False))
        with self.assertRaises(vr.CatalogError):
            vr.review_closed_trial(primary, self.api, self.intent, "41", now=lambda: 259)
        for changing in (primary, self.api):
            changing._call.side_effect = [good, page(entry(12), deleted, self.tagged)]
            with self.assertRaises(vr.CatalogError):
                review()
            changing._call.side_effect = None
        for bad in (page(deleted, entry()), page(self.tagged), page(dict(deleted, created_at=98), self.tagged),
                    page(dict(deleted, args={"instance_id": 43}), self.tagged),
                    page(deleted, self.tagged, entry(9))):
            self.api._call.return_value = bad
            with self.assertRaises(vr.CatalogError):
                review()
            primary._call.return_value = bad
            with self.assertRaises(vr.CatalogError):
                review()
            primary._call.return_value = good
        self.api._call.return_value = good
        with self.assertRaises(vr.CatalogError):
            vr.review_closed_trial(primary, self.api, self.intent, "42")
        primary.audit_inventory.return_value = [dict(id="41", name=self.label)]
        with self.assertRaises(vr.CatalogError):
            review()
        primary.audit_inventory.return_value = []
        primary.headers = self.api.headers
        with self.assertRaises(vr.CatalogError):
            review()
        for api in (primary, self.api):
            api.destroy.assert_not_called()
            self.assertTrue(all(call.args[0] == "GET" for call in api._call.call_args_list))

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


class ObserverTests(unittest.TestCase):
    def setUp(self):
        import vast_observer
        self.reader = vast_observer
        self.api = Mock()
        self.enterContext(patch.object(vr, 'identity', return_value=1))
        self.intent = vr.Intent(1, 2, 'v1-' + 'a'*32, 100, 200, (), 'studio-v1/1 dispatch-' + 'b'*32)
        self.create = entry(args=dict(contract_id=41, user_agent=self.intent.user_agent), private='secret')
        self.delete = entry(11, api_route='api.instance_DELETE', args=dict(instance_id=41), created_at=202)
        self.api._call.return_value = page(self.delete, self.create)
        self.api.audit_inventory.return_value = []

    def read(self, times=(260, 261)):
        return self.reader.snapshot(self.api, self.intent, 'c'*32, now=iter(times).__next__)

    def test_closed_and_active(self):
        closed = self.read()
        self.assertNotIn('secret', str(closed))
        self.assertEqual(closed['evidence']['deletion']['contract'], 41)
        self.assertIsNone(closed['evidence']['label'])
        self.api._call.return_value = page(self.create)
        self.api.audit_inventory.return_value = [dict(id='41', name=self.intent.label)]
        active = self.read()
        self.assertEqual(active['evidence']['label'], self.intent.label)
        self.assertEqual(active['pin'], closed['pin'])
        self.assertEqual(self.api.audit_inventory.call_count, 4)
        for args, kwargs in self.api._call.call_args_list:
            self.assertEqual(args, ('GET', '/v1/audit_logs/'))
        self.api.destroy.assert_not_called()

    def test_incomplete_or_changed(self):
        for times in [(259, 260), (260, 291), (261, 260)]:
            with self.assertRaises(vr.CatalogError):
                self.read(times)
        self.api.audit_inventory.side_effect = [[], [dict(id='41', name=self.intent.label)]]
        with self.assertRaises(vr.CatalogError):
            self.read()
        self.api.audit_inventory.side_effect = None
        self.api._call.side_effect = [page(self.delete, self.create), page(self.create)]
        with self.assertRaises(vr.CatalogError):
            self.read()

    def test_transport_refuses_other_operations(self):
        def probe(api, intent, challenge):
            for method, url in [('POST', api.base + '/v1/instances/'),
                                ('DELETE', api.base + '/v0/instances/41/'),
                                ('GET', api.base + '/v0/keys/'),
                                ('GET', 'https://other.invalid/v1/instances/')]:
                with self.assertRaises(vr.CatalogError):
                    api.session.request(method, url)
            api.session.get(api.base + '/v1/instances/?page=1')

        with patch.object(self.reader, 'snapshot', side_effect=probe), patch('requests.Session.send') as send:
            self.reader.read_vast(self.intent, 'c'*32, 'dummy')
            send.assert_called_once()
            self.assertFalse(send.call_args.kwargs['allow_redirects'])

    def test_reader_view_never_returns_baseline_or_unrelated_inventory(self):
        view = self.reader._view(self.api, self.intent, 'c'*32, now=lambda: 260)
        self.assertEqual(set(view), {'pin', 'challenge', 'creation', 'deletion', 'inventory'})
        self.assertEqual(view['pin'], self.reader.scope(self.intent)['pin'])
        self.assertEqual(view['inventory'], [])
        self.assertNotIn('secret', str(view))
        self.api.audit_inventory.return_value = [dict(id='100', name='private')]
        with self.assertRaises(vr.CatalogError):
            self.reader._view(self.api, self.intent, 'c'*32, now=lambda: 260)
