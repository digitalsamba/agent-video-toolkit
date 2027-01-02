"""Supervised interactive sessions using the in-memory marketplace and real journals."""
import base64
from contextlib import nullcontext
import os
import hashlib
import io
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import blender_session as studio
import blender_vast as vast
import blender_vast_session as interactive
import test_blender_vast


class Interactive(unittest.TestCase):
    def setUp(self):
        t = self.t = test_blender_vast.Trial()
        self.addCleanup(t.doCleanups)
        t.setUp()
        t.sequence([1, 2])
        self.folder = t.case.root / "session"
        self.folder.mkdir(mode=0o700)
        self.args = SimpleNamespace(scene=t.job.parent / "scene.blend", cloud="vast", max_seconds=600,
                                    idle_timeout=60, gpu="4090", public=True, vast_job=t.job,
                                    authorize_spend=False, supervised=False, approve_start=None,
                                    image=None, budget_usd=None, project_budget_usd=None,
                                    max_hourly_usd=None, temporary_key=False)
        self.info = dict(pid=4, blender="5.3.0", build="02f0899d78e3", frames=[1, 2001])
        self.files = t.doc["inputs"]["files"]
        store = t.case.storage
        put = store.put_object
        self.draws = []
        self.restart = False
        self.uploads = 0

        def transport(method, url, **kw):
            response = t.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                response.json()["offers"][0].update(machine_id=10, host_id=20)
            return response

        def write(Key, Body, **kwargs):
            if not Key.endswith("/task"):
                return put(Key, Body, **kwargs)
            data = json.loads(Body)
            if "output" in data:
                self.uploads += 1
                return put(Key, Body, **kwargs)
            if "studio" not in data:
                return put(Key, Body, **kwargs)
            session = "a" * 32
            if data["studio"] == "hello":
                meta = dict(token=data["token"], session=session, pid=8, device=interactive.DEVICE,
                            build=self.info["build"], blender=self.info["blender"])
            else:
                req = data["request"]
                self.draws.append(req)
                buf = io.BytesIO()
                Image.new("RGB", (1280, 640), "blue").save(buf, format="PNG")
                raw = buf.getvalue()
                store.pending[data["token"]] = raw
                meta = dict(session=session, pid=9 if self.restart else 8, ordinal=len(self.draws),
                            frame=req["frame"], samples=12, resolution=[1280, 640, 100],
                            render_s=0.1, peak_mib=256, context=True, monitor="complete",
                            observation="sampled", peak_sm=33, card_sm=48, size=len(raw),
                            sha=hashlib.sha256(raw).hexdigest())
            store.items[store.links[data["reply"]]["Key"]] = json.dumps(meta).encode().ljust(512)
        store.put_object = write
        t.api.session.request.side_effect = transport
        self.enterContext(patch.object(interactive, "trial",
                          side_effect=lambda *a, **kw: vast.trial(*a, **kw, clock=lambda: t.now, sleep=lambda _: None)))

    def start(self, callback=None):
        return interactive.start_session(self.args, self.folder, self.files, self.info,
                                         time.monotonic() + 600, callback)

    def approve(self):
        preview = self.start()
        self.assertTrue(preview["host_pinned"])
        self.assertNotIn("PUT", self.t.calls)
        self.assertFalse(self.t.case.storage.items)
        self.args.approve_start = preview["approval"]
        self.args.authorize_spend = self.args.supervised = True

    def test_interactive_session(self):
        self.approve()
        replies = []
        def draw(worker):
            for lens in (35, 43, 65):
                replies.append(worker.render(dict(frame=1, mode="preview", edits={"wide.lens":lens}, seed=0)))
        result = self.start(draw)
        self.assertTrue(result["session_closed"])
        self.assertEqual(result["state"], "CLOSED")
        self.assertEqual(result["reservation_state"], "CANCELLED")
        self.assertEqual(result["session_images"], 3)
        self.assertEqual(result["valid"], 0)
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(self.t.calls.count("DELETE"), 1)
        self.assertEqual([r["ordinal"] for r in replies], [1, 2, 3])
        self.assertTrue(all(Path(r["path"]).is_file() and r["peak_sm"] == 33 for r in replies))
        with self.assertRaises(vast.Refused):
            self.start(draw)
        self.assertEqual(self.t.calls.count("PUT"), 1)

    def test_invalid_png_never_published(self):
        self.approve()
        with patch.object(interactive, "validate_png", side_effect=ValueError), self.assertRaises(vast.Refused):
            self.start(lambda worker: worker.render(dict(frame=1, mode="preview", edits={}, seed=1)))
        self.assertEqual(self.uploads, 1)
        self.assertFalse(list(self.folder.glob("*.png")))
        self.assertFalse(list(self.folder.glob("*.part")))
        self.assertEqual(self.t.calls.count("DELETE"), 1)

    def test_worker_change_ends_rental_before_png(self):
        self.approve()
        self.restart = True
        with self.assertRaises(vast.Refused):
            self.start(lambda worker: worker.render(dict(frame=1, mode="preview", edits={}, seed=1)))
        self.assertEqual(self.uploads, 0)
        self.assertEqual(self.t.calls.count("DELETE"), 1)

    def test_session_and_batch_approvals_do_not_interchange(self):
        self.approve()
        with self.assertRaises(vast.Refused):
            vast.trial(self.t.job, self.folder / "vast", self.args.approve_start, pin_host=True,
                       clock=lambda: self.t.now, sleep=lambda _: None)
        self.args.idle_timeout += 1
        with self.assertRaises(vast.Refused):
            self.start()
        self.assertNotIn("PUT", self.t.calls)

    def test_no_permission_no_session(self):
        for key, value in (("public", False), ("authorize_spend", True), ("max_seconds", 700),
                           ("gpu", "5090"), ("budget_usd", 0.1), ("supervised", True)):
            with self.subTest(key=key), patch.object(self.args, key, value), self.assertRaises(vast.Refused):
                self.start()
        self.assertFalse(self.t.calls)

    def test_unapproved_frames_and_modes_do_not_dispatch(self):
        self.approve()
        def invalid(worker):
            for mode, interval in (("production", [1]), ("preview", [2,3]), ("final", [2])):
                with self.assertRaises(ValueError):
                    worker.validate_request(interval, mode)
            with self.assertRaises(ValueError):
                worker.restart()
        self.start(invalid)
        self.assertFalse(self.draws)

    def test_detached_reply_is_scoped_and_consumed_once(self):
        run = "a" * 32
        studio.write(self.folder / "status.json", dict(run=run, status="ready"))
        with studio.lock(self.folder / "server.lock"):
            ticket = studio.call(self.folder, "render", detach=True)
            req = studio.read(self.folder / (run + ".request"))
            self.assertEqual(req["id"], ticket["request_id"])
            reply = self.folder / (ticket["request_id"] + ".reply")
            studio.write(reply, dict(_run=run, images=[1]))
            with self.assertRaises(ValueError):
                studio.reattach(self.folder, "b" * 32, ticket["request_id"])
            self.assertEqual(studio.reattach(self.folder, run, ticket["request_id"]), {"images":[1]})
            self.assertFalse(reply.exists())
            with self.assertRaises(ValueError):
                studio.reattach(self.folder, run, ticket["request_id"])

    def test_cancel_before_reserving(self):
        self.approve()
        (self.folder / "cancel").touch()
        with self.assertRaises(vast.Refused):
            self.start()
        self.assertNotIn("PUT", self.t.calls)

    def test_cancel_during_draw_closes_worker(self):
        self.approve()

        def cancel_on_reply(worker):
            read = worker.channel._read

            def cancel(key):
                (self.folder / "cancel").touch()
                return read(key)

            with patch.object(worker.channel, "_read", side_effect=cancel):
                worker.render(dict(frame=1, mode="preview", edits={}, seed=1))

        with self.assertRaises(vast.Refused):
            self.start(cancel_on_reply)
        self.assertEqual(len(self.draws), 1)
        self.assertEqual(self.uploads, 0)
        self.assertFalse(list(self.folder.glob("*.png")))
        self.assertEqual(self.t.calls.count("DELETE"), 1)

    def test_interrupt_still_closes_worker(self):
        self.approve()
        def interrupted(worker):
            raise SystemExit(143)
        with self.assertRaises(SystemExit):
            self.start(interrupted)
        self.assertEqual(self.t.calls.count("DELETE"), 1)

    def test_marketplace_hello_then_draw(self):
        from unittest.mock import Mock
        with patch.object(sys, "path", [str(studio.ROOT / "lib/blender"), *sys.path]):
            import market_worker as remote
        source = b"fixture"
        info = dict(device=interactive.DEVICE, pid=42, build="test", blender="5.3.0")
        spec = dict(blend="scene.blend", version="5.3.0", build="test",
                    files={"scene.blend": dict(url="asset", sha=hashlib.sha256(source).hexdigest())})
        reads = [io.BytesIO(json.dumps(spec).encode()), io.BytesIO(source)]
        for task in (dict(studio="hello", request={"frame": 1}, token="1", reply="hello"),
                     dict(studio="draw", request={"frame": 1}, camera="wide", token="2", reply="meta"),
                     dict(token="2", output="output")):
            reads.append(io.BytesIO(json.dumps(task).encode()))
        reads.append(RuntimeError("end of test"))
        proc = Mock()
        result = dict(pid=42, engine="CYCLES", resolution=[1280,640,100], samples=12, camera="wide",
                      render_s=1, gpu_contexts=[], peak_mib=512, image=base64.b64encode(b"fixture").decode())
        proc.stdout = iter(b"STUDIO " + json.dumps(row).encode() + b"\n" for row in (info, result))
        monitor = dict(monitor="complete", peak_sm=None, observation="no_blender", card_sm=66)
        with (patch.dict(os.environ, CR_TASK="task", CR_INPUTS="inputs", CR_SECONDS="180"),
              patch.object(remote.urllib.request, "urlopen", side_effect=reads),
              patch.object(remote.subprocess, "Popen", return_value=nullcontext(proc)),
              patch.object(remote, "warm_monitor", return_value=nullcontext(monitor)),
              patch.object(remote, "upload") as send,
              self.assertRaisesRegex(RuntimeError, "end of test")):
            remote.run()
        proc.stdin.write.assert_called_once()
        hello, meta = [json.loads(c.args[1]) for c in send.call_args_list[:2]]
        self.assertEqual(hello["session"], meta["session"])
        self.assertEqual(meta["ordinal"], 1)
        self.assertEqual(meta["card_sm"], 66)
        self.assertIsNone(meta["peak_sm"])
        self.assertEqual(remote.card_peak("# gpu sm mem\n0 8 2\n1 90 2\n0 43 2"), 43)
        self.assertIsNone(remote.card_peak("0 - -\n0 110 0"))
