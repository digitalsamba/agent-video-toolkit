"""Supervised trial through the real journal, mocked API and in-memory object store."""
import argparse
from contextlib import closing, nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import sys
import shutil
import subprocess
from PIL import Image
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import test_blender_market as market
import blender_vast as trial
import blender_batch
from blender_state import Journal


class Trial(unittest.TestCase):
    def setUp(self):
        fixture = self.case = market.MarketplaceTests("test_vast")
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.job = fixture.root / "job.json"
        self.run = fixture.root / "trial"
        self.enterContext(patch.object(trial, "CONTROL", fixture.root / "control"))
        self.doc = fixture.job.to_dict()
        self.doc["execution"].update(providers=["vast"], max_retries=0)
        self.job.write_text(json.dumps(self.doc))
        self.now = fixture.now.timestamp()
        self.api = fixture.vast
        self.api.session.request.side_effect = self.transport
        self.calls = []
        self.ready = self.enterContext(patch("blender_vast.check_recovery", return_value={"ok":True}))
        self.enterContext(patch("blender_vast.connect", side_effect=lambda name: nullcontext(self.api)))
        self.enterContext(patch("file_transfer.get_r2_client", return_value=fixture.fake_r2()))
        self.enterContext(patch("blender_batch.preflight"))
        self.enterContext(patch("blender_vast.preflight"))
        guard = self.enterContext(patch("blender_watchdog.guard"))
        guard.return_value.__enter__.return_value.poll.return_value = None
        self.owner = 12345678

    def transport(self, method, url, **kwargs):
        self.calls.append(method)
        if url.endswith("/users/current/"):
            return market.Mock(status_code=200,json=lambda:dict(id=self.owner,credit=10,
                               autobill_amount=0,autobill_threshold=0))
        data = self.case.api(method, url, **kwargs)
        if url.endswith("/bundles/"):
            data.json()["offers"][0].update(rentable=True,rented=False,is_bid=False,end_date=self.now+3600)
        if "/asks/" in url:
            self.assertRegex(kwargs["headers"]["User-Agent"], r"^studio-v1/1 dispatch-[0-9a-f]{32}$")
        return data

    def invoke(self, approval=None):
        return trial.trial(self.job, self.run, approval, clock=lambda:self.now, sleep=lambda _:None)

    def test_transfer_search_is_preview_only_and_pins_the_machine(self):
        self.doc["execution"].update(budget_usd=0.30, max_hourly_usd=0.90)
        self.job.write_text(json.dumps(self.doc))
        searches = []
        host = 20
        available = True

        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                filters = kw["json"]
                searches.append(filters)
                offers = response.json()["offers"]
                if not available:
                    offers.clear()
                elif "inet_down_cost" in filters:
                    offers[0].update(machine_id=10, host_id=host, inet_down_cost=0.001)
                else:
                    offers[0].update(inet_down_cost=0.01)
            return response

        self.api.session.request.side_effect = transport
        token = self.invoke()["approval"]
        self.assertEqual(len(searches), 2)
        self.assertNotIn("inet_down_cost", searches[0])
        self.assertIn("inet_down_cost", searches[1])
        self.assertNotIn("machine_id", searches[1])
        available = False
        with self.assertRaises(trial.NoListing):
            self.invoke(token)
        self.assertEqual(len(searches), 3)
        available = True
        host = 21
        with self.assertRaisesRegex(trial.Refused, "inputs changed"):
            self.invoke(token)
        self.assertNotIn("PUT", self.calls)
        self.assertFalse(self.case.storage.items)
        host = 20
        self.assertEqual(self.invoke(token)["state"], "COMPLETED")
        self.assertEqual(self.calls.count("PUT"), 1)
        self.assertTrue(all(query["machine_id"] == {"eq": 10} for query in searches[2:]))

    def test_preview_render_and_no_replay(self):
        result = self.invoke()
        self.assertNotIn(str(self.owner),json.dumps(result))
        self.assertIsNone(result["maximum_liability_usd"])
        for name in ("preview.json", "scope.json"):
            self.assertFalse((self.run/name).stat().st_mode & 0o077)
        self.assertNotIn("PUT",self.calls)
        self.assertFalse(self.case.storage.items)
        self.assertFalse((self.run/"state.sqlite").exists())
        finished = self.invoke(result["approval"])
        self.assertEqual(finished["valid"], 2)
        self.assertEqual(finished["state"], "COMPLETED")
        self.assertEqual(finished["active_workers"],0)
        self.assertEqual(self.case.storage.frames,[1,2001])
        self.assertEqual(sorted(f.name for f in (self.run/"frames").glob("*/*.png")),
                         ["f_0001.png", "f_2001.png"])
        self.assertEqual(self.calls.count("DELETE"),1)
        with self.assertRaises(trial.Refused):
            self.invoke(result["approval"])
        self.run = self.case.root / "second"
        with self.assertRaisesRegex(trial.Refused,"already attempted"):
            self.invoke()
        self.assertEqual(self.calls.count("PUT"),1)

    def test_no_submission_after_inventory_changes(self):
        token = self.invoke()["approval"]
        with patch.object(trial._Trial, "audit_inventory", return_value=[{"id":"other"}]):
            with self.assertRaisesRegex(trial.Refused, "Attempt consumed"):
                self.invoke(token)
        self.assertNotIn("PUT", self.calls)
        db = Journal(self.run/"state.sqlite",readonly=True)
        self.addCleanup(db.close)
        worker = db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(worker["state"],"CLOSED")
        self.assertEqual(worker["reserved"],0)
        self.assertFalse(db.db.execute("SELECT 1 FROM market_submissions").fetchone())

    def test_reject_changed_price_owner_expiry_or_approval(self):
        token = self.invoke()["approval"]
        with self.assertRaises(trial.Refused):
            self.invoke("bad")
        self.owner += 1
        with self.assertRaises(trial.Refused):
            self.invoke(token)
        self.owner -= 1
        self.case.rate += .01
        with self.assertRaises(trial.Refused):
            self.invoke(token)
        self.now += 601
        with self.assertRaises(trial.Refused):
            self.invoke(token)
        self.assertNotIn("PUT", self.calls)
        self.assertFalse(self.case.storage.items)

    def test_uncertain_reply_never_retried_or_deleted_by_label(self):
        token = self.invoke()["approval"]
        self.case.fail_create = True
        with self.assertRaises(trial.Refused):
            self.invoke(token)
        with self.assertRaises(trial.Refused):
            self.invoke(token)
        self.assertEqual(self.calls.count("PUT"),1)
        self.assertNotIn("DELETE",self.calls)
        db = Journal(self.run/"state.sqlite",readonly=True)
        self.addCleanup(db.close)
        worker = db.db.execute("SELECT * FROM workers").fetchone()
        self.assertEqual(worker["state"],"CLEANUP_REQUIRED")
        self.assertIsNone(worker["handle"])
        self.assertGreater(worker["reserved"],0)

    def test_invalid_inputs_stop_before_network(self):
        for key,value in (("sensitivity","private"),("providers",["salad"]),("max_retries",1),
                          ("max_workers",2),("max_seconds",601)):
            doc = json.loads(json.dumps(self.doc))
            doc["execution"][key]=value
            self.job.write_text(json.dumps(doc))
            with self.assertRaises(trial.Refused):
                self.invoke()
        self.assertFalse(self.calls)
        self.ready.assert_not_called()

    def test_cli_requires_explicit_supervision(self):
        parser=argparse.ArgumentParser()
        blender_batch.add_parser(parser.add_subparsers())
        for flags in (["--supervised"],["--approve-start","token"]):
            args=parser.parse_args(["batch","vast",str(self.job),"--run",str(self.run),*flags])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(blender_batch.main(args),2)
        self.assertFalse(self.calls)

    def test_explicit_supervised_cli_round_trip(self):
        parser = argparse.ArgumentParser()
        blender_batch.add_parser(parser.add_subparsers())
        command = ["batch", "vast", str(self.job), "--run", str(self.run)]
        run = trial.trial
        with patch.object(trial, "trial") as call:
            call.side_effect = lambda job, folder, token, **kw: run(
                job, folder, token, **kw, clock=lambda:self.now, sleep=lambda _:None)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(blender_batch.main(parser.parse_args(command)), 0)
            token = json.loads(out.getvalue())["approval"]
            self.assertFalse(self.case.created)
            out = io.StringIO()
            with redirect_stdout(out):
                approved = command + ["--supervised","--approve-start",token]
                self.assertEqual(blender_batch.main(parser.parse_args(approved)), 0)
            self.assertEqual(json.loads(out.getvalue())["valid"], 2)
            self.assertNotIn("private-key", out.getvalue())
            self.assertEqual(len(self.case.created), 1)

    def sequence(self, frames):
        self.doc["execution"].update(batch_size=1, provision_seconds=360)
        self.doc["picture"]["alpha"] = False
        self.doc["frames"] = frames
        self.job.write_text(json.dumps(self.doc))
        buf = io.BytesIO()
        Image.new("RGB", (64, 32), "blue").save(buf, format="PNG")
        self.case.storage.png = buf.getvalue()

    def attempt(self, seconds, token=None):
        return trial.trial(self.job, self.run, token, frame_seconds=seconds,
                           clock=lambda: self.now, sleep=lambda _: None)

    def eevee(self, bad_frame=None):
        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                response.json()["offers"][0].update(machine_id=10, host_id=21)
            if "/asks/" in url:
                self.assertIn("NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,display", kw["json"]["env"])
            return response

        self.api.session.request.side_effect = transport
        self.doc["picture"].update(engine="BLENDER_EEVEE", samples=16, seed=0, threshold=0,
                                   adaptive=False, animated_seed=False, denoiser="NONE")
        self.sequence([1, 2, 3, 4])
        store = self.case.storage
        original = store.put_object

        def write(Key, Body, **kwargs):
            original(Key, Body, **kwargs)
            if Key.endswith("/task") and "request" in (task := json.loads(Body)):
                self.assertEqual(task["request"]["settings"]["engine"], "BLENDER_EEVEE")
                key = store.links[task["reply"]]["Key"]
                declaration = json.loads(store.items[key])
                if declaration["frame"] != bad_frame:
                    declaration.update(engine="BLENDER_EEVEE", graphics=dict(
                        vendor="NVIDIA", renderer="NVIDIA GeForce RTX 4090", backend="VULKAN"))
                    store.items[key] = json.dumps(declaration).encode().ljust(512)
        store.put_object = write

    def test_eevee_pinned_hardware_each_frame(self):
        self.eevee()
        preview = self.attempt(10)
        self.assertTrue(preview["host_pinned"])
        self.assertEqual(preview["engine"], "BLENDER_EEVEE")
        result = self.attempt(10, preview["approval"])
        self.assertEqual(result["valid"], 4)
        self.assertEqual(result["eevee_reported_backends"], {"VULKAN": 4})
        with closing(Journal(self.run / "state.sqlite")) as db:
            rows = db.db.execute("SELECT number FROM events WHERE kind='EEVEE_VULKAN' ORDER BY number")
            self.assertEqual([r[0] for r in rows], [1, 2, 3, 4])

    def test_eevee_missing_second_device_closes_without_publication(self):
        self.eevee(bad_frame=2)
        with self.assertRaises(trial.Refused):
            self.attempt(10, self.attempt(10)["approval"])
        self.assertEqual(self.calls.count("DELETE"), 1)
        with closing(Journal(self.run / "state.sqlite")) as db:
            completed = db.db.execute("SELECT number FROM frames WHERE digest IS NOT NULL")
            self.assertEqual([r[0] for r in completed], [1])
            self.assertEqual(db.db.execute("SELECT number FROM events WHERE kind='WORKER_DEVICE'").fetchone()[0], 2)

    def test_eevee_refuses_private_other_providers_and_changed_engine(self):
        self.eevee()
        for change in (dict(sensitivity="private"), dict(providers=["salad"]), dict(backends=["OPTIX"])):
            with self.assertRaises(ValueError):
                trial.RenderJob(json.dumps(dict(self.doc, execution={**self.doc["execution"], **change})))
        preview = self.attempt(10)
        self.doc["picture"]["engine"] = "CYCLES"
        self.job.write_text(json.dumps(self.doc))
        with self.assertRaises(trial.Refused):
            self.attempt(10, preview["approval"])
        self.assertNotIn("PUT", self.calls)

    def test_eevee_device_contract(self):
        from blender_channel import graphics_backend
        card = dict(renderer="NVIDIA GeForce RTX 4090/PCIe/SSE2", vendor="NVIDIA Corporation", backend="OPENGL")
        self.assertEqual(graphics_backend(dict(engine="BLENDER_EEVEE", graphics=card)), "OPENGL")
        for change in (dict(renderer="llvmpipe"), dict(vendor="Mesa"), dict(backend="CPU"), dict(backend=None)):
            with self.assertRaises(ValueError):
                graphics_backend(dict(engine="BLENDER_EEVEE", graphics={**card, **change}))
        with self.assertRaises(ValueError):
            graphics_backend(dict(engine="CYCLES", graphics=card))

    def test_sequence_limits_before_network(self):
        for frames, seconds in [(list(range(1, 13)), None), (list(range(1, 13)), 19),
                                ([1, 2, 3, 5], 10), (list(range(1, 50)), 1), ([1, 2, 3, 4], 0)]:
            self.sequence(frames)
            with self.assertRaises(trial.Refused):
                self.attempt(seconds)
        self.assertFalse(self.calls)

    def test_short_reference_check_reopens_closed_journal(self):
        import gpu_s1

        self.sequence([2, 3, 4, 5])
        token = self.attempt(15)["approval"]
        self.attempt(15, token)
        ref = self.case.root / "salad"
        ref.mkdir()
        for n in range(1, 7):
            (ref / f"{n:06}.png").write_bytes(self.case.storage.png)
        journal = self.run / "state.sqlite"
        with patch.multiple(gpu_s1, COUNT=6, SIZE=[64, 32], SALAD_HIGH=gpu_s1.freeze(ref, 6)):
            result = gpu_s1.check_sequence(ref, self.job, journal)
            self.assertEqual((result["verified"], result["png_worst_mae"]), (4, 0))
            self.assertFalse(result["live_qualified"])
            Image.new("RGB", (64, 32), "white").save(ref / "000003.png")
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                gpu_s1.check_sequence(ref, self.job, journal)
            with patch.object(gpu_s1, "SALAD_HIGH", gpu_s1.freeze(ref, 6)):
                with self.assertRaisesRegex(ValueError, "tile"):
                    gpu_s1.check_sequence(ref, self.job, journal)

    def test_pinned_first_preview_and_identical_repeat_job(self):
        host = 21

        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                response.json()["offers"][0].update(machine_id=10, host_id=host)
            return response

        self.api.session.request.side_effect = transport
        self.sequence([1, 2, 3, 4])
        preview = trial.trial(self.job, self.run, frame_seconds=15, pin_host=True,
                              clock=lambda: self.now, sleep=lambda _: None)
        self.assertTrue(preview["host_pinned"])
        self.assertFalse(preview["excluded_prior_host"])
        host = 22
        with self.assertRaises(trial.Refused):
            self.attempt(15, preview["approval"])
        self.assertNotIn("PUT", self.calls)
        host = 21
        self.assertEqual(self.attempt(15, preview["approval"])["valid"], 4)
        calls = list(self.calls)
        parser = argparse.ArgumentParser()
        blender_batch.add_parser(parser.add_subparsers())
        command = ["batch", "collect", str(self.job), "--journal", str(self.run / "state.sqlite"),
                   "--prepare-repeat"]
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(blender_batch.main(parser.parse_args(command)), 0)
        result = json.loads(stdout.getvalue())
        other = json.loads(Path(result["repeat_job"]).read_text())
        self.assertNotEqual(other["id"], self.doc["id"])
        self.assertEqual(dict(other, id=self.doc["id"], created=self.doc["created"]), self.doc)
        self.assertTrue(result["requires_new_approval"])
        self.assertEqual(self.calls, calls)

    def test_repeat_checks_each_run_and_the_difference_between_them(self):
        import gpu_s1
        import uuid

        self.sequence([1, 2, 3, 4])
        repeat = self.case.root / "other.json"
        later = dict(self.doc, id=str(uuid.uuid4()))
        repeat.write_text(json.dumps(later))
        ref = self.case.root / "salad"
        ref.mkdir()
        for n in self.doc["frames"]:
            Image.new("RGB", (64, 32), (100, 0, 0)).save(ref / f"{n:06}.png")

        def export(job, path, additions, out):
            (out / "frames").mkdir(parents=True)
            for n in job.to_dict()["frames"]:
                mode = "RGBA" if path == "alpha" else "RGB"
                Image.new(mode, (64, 32), (100 if mode == "RGBA" else path, 0, 0)).save(
                    out / "frames" / f"{n:06}.png")
            return dict(complete=True)

        with patch.multiple(gpu_s1, COUNT=4, SIZE=[64, 32], SALAD_HIGH=gpu_s1.freeze(ref, 4)), \
                patch("blender_storage.collect_frames", side_effect=export):
            result = gpu_s1.check_sequence(ref, self.job, 99, (repeat, 100))
            self.assertEqual(result["between_runs_worst_mae"], 1)
            self.assertEqual(result["repeat_verified"], 4)
            self.assertFalse(result["live_qualified"])
            for left, right in [(99, 101), (100, 102), (98, 100)]:
                with self.assertRaisesRegex(ValueError, "Channel mean"):
                    gpu_s1.check_sequence(ref, self.job, left, (repeat, right))
            for left, right in [("alpha", 100), (100, "alpha")]:
                with self.assertRaisesRegex(ValueError, "Wrong image format"):
                    gpu_s1.check_sequence(ref, self.job, left, (repeat, right))
            for invalid in [self.doc, dict(later, frames=[1, 2, 3])]:
                repeat.write_text(json.dumps(invalid))
                with self.assertRaisesRegex(ValueError, "distinct job"):
                    gpu_s1.check_sequence(ref, self.job, 100, (repeat, 100))

    def test_tight_sequence_flags_closure_time_without_dispatch(self):
        self.sequence(list(range(1, 16)))
        preview = self.attempt(15)
        self.assertEqual(preview["planned_closure_seconds"], 15)
        self.assertIn("shorter range", preview["closure_warning"])
        self.assertNotIn("PUT", self.calls)

    def test_sequence_approval_binds_time_and_range(self):
        self.sequence(list(range(1, 13)))
        preview = self.attempt(15)
        self.assertEqual(preview["sequence"]["render_window_seconds"], 225)
        self.assertEqual(preview["planned_closure_seconds"], 60)
        self.assertIsNone(preview["closure_warning"])
        token = preview["approval"]
        with self.assertRaises(trial.Refused):
            self.attempt(14, token)
        self.sequence(list(range(2, 14)))
        with self.assertRaises(trial.Refused):
            self.attempt(15, token)
        self.assertNotIn("PUT", self.calls)
        self.sequence(list(range(1, 13)))
        self.assertEqual(self.attempt(15, token)["valid"], 12)
        self.assertEqual(self.case.storage.frames, list(range(1, 13)))
        self.assertEqual(self.calls.count("PUT"), 1)
        self.assertEqual(self.calls.count("DELETE"), 1)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_preview_movie(self):
        self.sequence(list(range(1995, 2007)))
        self.attempt(15, self.attempt(15)["approval"])
        parser = argparse.ArgumentParser()
        blender_batch.add_parser(parser.add_subparsers())
        command = ["batch", "assemble", str(self.job), "--journal", str(self.run / "state.sqlite"), "--preview-mp4"]
        out = io.StringIO()
        with redirect_stdout(out):
            rc = blender_batch.main(parser.parse_args(command))
        self.assertEqual(rc, 0, out.getvalue())
        path = json.loads(out.getvalue())["output"]
        streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                      "-of", "json", path]))["streams"]
        self.assertEqual(len(streams), 1)
        self.assertEqual(streams[0]["nb_frames"], "12")
        self.assertEqual(streams[0]["color_space"], "bt709")
        self.assertEqual(streams[0]["r_frame_rate"], str(self.doc["picture"]["fps"]) + "/1")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(blender_batch.main(parser.parse_args(command + ["--hold", "2"])), 2)

    def test_serial_report_includes_transfer_time_only_for_clean_attempts(self):
        from blender_dispatch import report
        from blender_reporting import display
        self.sequence(list(range(1, 5)))
        original = self.case.storage.put_object

        def delayed(Key, Body, **kwargs):
            if Key.endswith("/task") and "output" in json.loads(Body):
                self.now += 12.25
            return original(Key=Key, Body=Body, **kwargs)

        with patch.object(self.case.storage, "put_object", delayed):
            result = self.attempt(15, self.attempt(15)["approval"])
        timing = result["serial_timing"]
        self.assertEqual(timing["samples"], 4)
        self.assertEqual(timing["sequence_s"], 49)
        self.assertEqual(timing["mean_frame_s"], 12.25)
        self.assertEqual(timing["slowest_lease_rounded_up_s"], 13)
        self.assertIn("including transfers", display(result))
        db = Journal(self.run / "state.sqlite", existing=True)
        self.addCleanup(db.close)
        db.db.execute("UPDATE attempts SET started=started-1 WHERE number=2")
        self.assertNotIn("serial_timing", report(db, self.doc["id"]))

    def test_cancel_collect_then_complete_missing_range(self):
        from blender_channel import Channel
        from blender_storage import collect_frames
        from contextlib import closing

        self.sequence(list(range(1, 13)))
        original = trial.RenderJob(self.job.read_text())
        first = self.run / "state.sqlite"
        render = Channel.render

        def cancel(channel, lease, *args, **kwargs):
            result = render(channel, lease, *args, **kwargs)
            if lease.frame == 4:
                with closing(Journal(first, existing=True)) as db:
                    db.cancel_marketplace(self.doc["id"])
                with self.assertRaisesRegex(ValueError, "Reconcile"):
                    collect_frames(original, first, [], None)
            return result

        with patch.object(Channel, "render", cancel):
            result = self.attempt(15, self.attempt(15)["approval"])
        self.assertEqual(result["state"], "CANCELLED")
        self.assertEqual(result["active_workers"], 0)
        calls = list(self.calls)
        partial = collect_frames(original, first, [], None)
        self.assertEqual(partial["verified"], [1, 2, 3, 4])
        self.assertEqual(partial["missing"], list(range(5, 13)))
        self.assertEqual(self.calls, calls)

        parser = argparse.ArgumentParser()
        blender_batch.add_parser(parser.add_subparsers())
        command = ["batch", "collect", str(self.job), "--journal", str(first)]
        stdout = io.StringIO()
        with redirect_stdout(io.StringIO()):
            self.assertEqual(blender_batch.main(parser.parse_args(command + ["--prepare-repeat"])), 2)
        self.assertFalse(list(self.job.parent.glob("repeat-*.json")))
        with redirect_stdout(stdout):
            self.assertEqual(blender_batch.main(parser.parse_args(command + ["--prepare-missing"])), 3)
        response = json.loads(stdout.getvalue())
        self.assertTrue(response["requires_new_approval"])
        self.assertEqual(self.calls, calls)
        self.run = self.case.root / "replacement"
        self.job = Path(response["remaining_job"])
        self.doc = json.loads(self.job.read_text())
        self.assertEqual(self.doc["frames"], partial["missing"])
        self.assertNotEqual(self.doc["id"], original.to_dict()["id"])

        def replacement(method, url, **kw):
            response = self.transport(method, url, **kw)
            data = response.json()
            if "offers" in data:
                data["offers"][0]["id"] = 456
            if "new_contract" in data:
                data["new_contract"] = 43
            for instance in data.get("instances", []):
                instance["id"] = 43
            return response

        self.api.session.request.side_effect = replacement
        quote = self.attempt(15)
        self.assertEqual(self.calls.count("PUT"), 1)
        self.assertEqual(self.attempt(15, quote["approval"])["state"], "COMPLETED")
        self.assertEqual(self.case.storage.frames, list(range(1, 13)))
        self.assertEqual(self.calls.count("DELETE"), 2)
        out = self.case.root / "received"
        also = [(self.job, self.run / "state.sqlite")]
        result = collect_frames(original, first, also, out)
        self.assertTrue(result["complete"])
        self.assertEqual(len(list((out / "frames").glob("*.png"))), 12)
        with redirect_stdout(io.StringIO()):
            merged = command + ["--also", str(self.job), str(self.run / "state.sqlite")]
            self.assertEqual(blender_batch.main(parser.parse_args(merged)), 0)
        changed = dict(self.doc, picture=dict(self.doc["picture"], fps=30 if self.doc["picture"]["fps"] != 30 else 24))
        self.job.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "matching project"):
            collect_frames(original, first, also, None)
        self.job.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError, "new output"):
            collect_frames(original, first, also, out)
        with self.assertRaisesRegex(ValueError, "distinct public"):
            collect_frames(original, first, also * 2, None)
        next((self.run / "blobs").iterdir()).write_bytes(b"damaged")
        with self.assertRaises(ValueError):
            collect_frames(original, first, also, self.case.root / "bad")
        self.assertFalse((self.case.root / "bad").exists())

    def test_full_repeat_excludes_the_prior_host_without_cancelling(self):
        prior = self.case.root / "previous"
        prior.mkdir()
        evidence = prior / "preview.json"
        def save(machine, host, address="999"):
            evidence.write_text(json.dumps(dict(address=address, placement=dict(machine_id=machine, host_id=host))))

        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                response.json()["offers"][0].update(machine_id=10, host_id=20)
            return response

        self.api.session.request.side_effect = transport
        self.sequence(list(range(1, 13)))
        def repeat(token=None):
            return trial.trial(self.job, self.run, token, frame_seconds=15, avoid_run=prior,
                               clock=lambda: self.now, sleep=lambda _: None)

        for args in [(10, 21), (11, 20), (11, 21, "123")]:
            save(*args)
            with self.assertRaises(trial.NoListing):
                repeat()
        save(11, 21)
        preview = repeat()
        self.assertTrue(preview["excluded_prior_host"])
        self.assertFalse(preview["distinct_replacement"])
        self.assertNotIn("machine_id", json.dumps(preview))
        token = preview["approval"]
        save(12, 21)
        with self.assertRaises(trial.Refused):
            repeat(token)
        with self.assertRaises(trial.Refused):
            self.attempt(15, token)
        self.assertNotIn("PUT", self.calls)
        save(11, 21)
        result = repeat(token)
        self.assertEqual((result["state"], result["valid"]), ("COMPLETED", 12))

    def test_pinned_drill_requires_new_machine_and_host(self):
        from uuid import uuid4
        placement = dict(machine_id=10, host_id=20)
        searches = []
        available = True
        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                searches.append(kw["json"].get("machine_id"))
                response.json()["offers"][0].update(placement)
                if not available:
                    response.json()["offers"].clear()
            return response

        self.api.session.request.side_effect = transport
        self.sequence(list(range(1, 13)))
        def call(token=None, **kw):
            return trial.trial(self.job, self.run, token, frame_seconds=15,
                               clock=lambda: self.now, sleep=lambda _: None, **kw)

        token = call(cancel_after=4)["approval"]
        self.assertEqual(searches, [None])
        with self.assertRaises(trial.Refused):
            call(token, cancel_after=5)
        available = False
        with self.assertRaisesRegex(trial.Refused, "No matching Vast listing"):
            call(token, cancel_after=4)
        available = True
        placement.update(machine_id=11)
        with self.assertRaises(trial.Refused):
            call(token, cancel_after=4)
        placement.update(machine_id=10)
        self.assertNotIn("PUT", self.calls)
        result = call(token, cancel_after=4)
        self.assertEqual(searches[-2:], [{"eq": 10}, {"eq": 10}])
        self.assertEqual((result["state"], result["valid"], result["active_workers"]), ("CANCELLED", 4, 0))
        first = self.run
        self.run = self.case.root / "new"
        self.doc["id"] = str(uuid4())
        self.sequence(list(range(6, 13)))
        with self.assertRaisesRegex(trial.Refused, "missing frames"):
            call(replace_run=first)
        self.sequence(list(range(5, 13)))
        for machine, host in [(10, 20), (10, 21), (11, 20)]:
            placement.update(id=456, machine_id=machine, host_id=host)
            with self.assertRaisesRegex(trial.Refused, "No matching"):
                call(replace_run=first)
        placement.update(machine_id=11, host_id=21)
        avoided = self.case.root / "failed"
        avoided.mkdir()
        (avoided / "preview.json").write_text(json.dumps(dict(address="999", placement=placement)))
        with self.assertRaisesRegex(trial.Refused, "No matching"):
            call(replace_run=first, avoid_run=avoided)
        quote = call(replace_run=first)
        self.assertTrue(quote["distinct_replacement"])
        self.assertNotIn("machine_id", json.dumps(quote))
        result = call(quote["approval"], replace_run=first)
        self.assertEqual(result["valid"], 8)
        self.assertEqual(self.case.storage.frames, list(range(1, 13)))
        self.assertEqual(self.calls.count("PUT"), 2)
        self.assertEqual(self.calls.count("DELETE"), 2)

    def test_reported_failure_never_grants_png_upload(self):
        self._failure_reply("device", "WORKER_DEVICE")

    def test_unknown_failure_is_not_copied_to_journal(self):
        self._failure_reply("untrusted detail", None)

    def _failure_reply(self, failure, expected):
        from contextlib import closing
        self.sequence([1, 2, 3, 4])
        preview = self.attempt(15)
        with patch.object(trial.Channel, "_read", return_value=dict(frame=1, failure=failure)):
            with self.assertRaisesRegex(trial.Refused, "recorded worker closure"):
                self.attempt(15, preview["approval"])
        with closing(Journal(self.run / "state.sqlite", readonly=True)) as db:
            report = trial.report(db, self.doc["id"])
            self.assertEqual(report["state"], "FAILED")
            self.assertEqual(report["active_workers"], 0)
            self.assertEqual(db.db.execute("SELECT COUNT(*) FROM queue_outputs").fetchone()[0], 0)
            self.assertEqual(report.get("last_frame_failure"), dict(frame=1, kind=expected) if expected else None)
            self.assertNotIn("untrusted detail", json.dumps(report))

    def test_missing_declaration_and_missing_png_have_different_events(self):
        from contextlib import closing
        for issued in (False, True):
            with self.subTest(issued=issued):
                t = Trial()
                t.setUp()
                self.addCleanup(t.doCleanups)
                t.sequence([1, 2, 3, 4])
                def advance(seconds):
                    t.now += seconds

                def attempt(token=None):
                    return trial.trial(t.job, t.run, token, frame_seconds=15, clock=lambda: t.now, sleep=advance)

                token = attempt()["approval"]
                failure = (patch("blender_channel.QueueTransfers.collect", return_value="pending") if issued
                           else patch.object(trial.Channel, "_read", return_value=None))
                with failure, self.assertRaisesRegex(trial.Refused, "recorded worker closure"):
                    attempt(token)
                with closing(Journal(t.run / "state.sqlite", readonly=True)) as db:
                    result = trial.report(db, t.doc["id"])
                    kind = "OUTPUT_TIMEOUT" if issued else "DECLARATION_TIMEOUT"
                    self.assertEqual(result["last_frame_failure"], dict(frame=1, kind=kind))

    def test_timeout_does_not_leave_consumed_trial_rendering(self):
        from contextlib import closing
        self.sequence(list(range(1, 13)))
        preview = self.attempt(15)
        with patch.object(trial.Channel, "render", side_effect=TimeoutError()):
            with self.assertRaisesRegex(trial.Refused, "recorded worker closure"):
                self.attempt(15, preview["approval"])
        with closing(Journal(self.run / "state.sqlite", readonly=True)) as db:
            self.assertEqual(db.row(self.doc["id"])["state"], "FAILED")
            self.assertEqual(db.db.execute("SELECT state FROM workers").fetchone()[0], "CLOSED")
            self.assertEqual(db.status(self.doc["id"])["counts"], {"FAILED": 12})

    def test_eevee_cancel_and_replace_only_the_missing_frame(self):
        self.eevee()
        self._short_tail(eevee=True)

    def test_short_tail_is_an_ordinary_sample_on_a_distinct_host(self):
        self._short_tail(eevee=False)

    def _short_tail(self, eevee):
        from uuid import uuid4
        placement = dict(machine_id=10, host_id=20)
        def transport(method, url, **kw):
            response = self.transport(method, url, **kw)
            if url.endswith("/bundles/"):
                response.json()["offers"][0].update(placement)
            return response

        self.api.session.request.side_effect = transport
        self.sequence([1, 2, 3, 4])
        first = self.run
        opts = dict(frame_seconds=15, cancel_after=3, clock=lambda: self.now, sleep=lambda _: None)
        preview = trial.trial(self.job, first, **opts)
        result = trial.trial(self.job, first, preview["approval"], **opts)
        self.assertEqual(result["valid"], 3)
        if eevee:
            self.assertEqual(result["eevee_reported_backends"], {"VULKAN": 3})
        placement.update(id=456, machine_id=11, host_id=21)
        self.doc["id"] = str(uuid4())
        self.sequence([4])
        opts = dict(replace_run=first, clock=lambda: self.now, sleep=lambda _: None)
        second = self.case.root / "tail"
        preview = trial.trial(self.job, second, **opts)
        self.assertIsNone(preview["sequence"])
        self.assertTrue(preview["distinct_replacement"])
        result = trial.trial(self.job, second, preview["approval"], **opts)
        self.assertEqual(result["valid"], 1)
        if eevee:
            self.assertEqual(result["eevee_reported_backends"], {"VULKAN": 1})
        self.assertEqual(self.case.storage.frames, [1, 2, 3, 4])
