"""tools/cloud_render.py without a provider: the plan, the limits, and what is said and deleted when things go wrong."""

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "lib/blender")]
import cloud_render as cr  # noqa: E402

INFO = dict(first=1, last=100, size=[64, 36], samples=64, engine="cycles", fps=24.0, files=[], sound=False,
            version=[5, 3], assets=[])


def picture(path, size=(64, 36)):
    from PIL import Image
    Image.new("RGB", size, (10, 20, 30)).save(path)


class Plan(unittest.TestCase):
    def test_every_machine_can_finish_the_film_alone(self):
        for count in (1, 7, 100):
            for machines in (1, 3, 10):
                orders = cr.split(list(range(1, count + 1)), machines)
                self.assertEqual(len(orders), machines)
                for order in orders:
                    self.assertEqual(sorted(order), list(range(1, count + 1)))

    def test_own_share_first_and_the_shares_do_not_overlap(self):
        orders = cr.split(list(range(1, 101)), 4)
        self.assertEqual(sorted(f for order in orders for f in order[:25]), list(range(1, 101)))

    def test_a_broken_or_wrong_sized_picture_is_drawn_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            picture(folder / "000001.png")
            picture(folder / "000002.png", (32, 18))
            data = (folder / "000001.png").read_bytes()
            (folder / "000003.png").write_bytes(data[:len(data) // 2])
            self.assertEqual(cr.missing(folder, {**INFO, "last": 4}), [2, 3, 4])

    def test_a_changed_scene_never_reuses_old_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "a.blend"
            scene.write_bytes(b"one")
            first = cr.keep(Path(tmp), INFO, scene)
            self.assertEqual(first, cr.keep(Path(tmp), INFO, scene))
            self.assertNotEqual(first, cr.keep(Path(tmp), {**INFO, "samples": 32}, scene))
            scene.write_bytes(b"two")
            self.assertNotEqual(first, cr.keep(Path(tmp), INFO, scene))

    def test_the_provider_is_told_to_stop_at_the_end(self):
        rows = cr.stop_times(1798671600)  # 2026-12-30 23:00:00 UTC
        self.assertEqual(rows[0], {"schedule": "0 23 * * *", "replicas": 0})
        self.assertTrue(all(r["replicas"] == 0 for r in rows))
        self.assertEqual(rows[-1]["schedule"], "30 23 * * *")


class SpecKey(unittest.TestCase):
    def test_it_follows_the_files_a_spec_names_and_nothing_else(self):
        import blender_render as br
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "spec.json").write_text(json.dumps({"title": "A film. With words", "cast": [{"model": "who.json"}]}))
            (folder / "who.json").write_text(json.dumps({"model": "who.blend"}))
            (folder / "who.blend").write_bytes(b"one")
            key = br.spec_key(folder / "spec.json", "1920x1080")
            self.assertEqual(key, br.spec_key(folder / "spec.json", "1920x1080"))
            self.assertNotEqual(key, br.spec_key(folder / "spec.json", "640x360"))
            (folder / "note.txt").write_text("nothing to do with it")
            self.assertEqual(key, br.spec_key(folder / "spec.json", "1920x1080"))
            (folder / "who.blend").write_bytes(b"two")
            self.assertNotEqual(key, br.spec_key(folder / "spec.json", "1920x1080"))


class EeveeResume(unittest.TestCase):
    def test_check_card_on_first_rendered_frame(self):
        import runpy

        scene = SimpleNamespace(render=SimpleNamespace(engine="BLENDER_EEVEE"), frame_set=mock.Mock())
        bpy = mock.Mock()
        bpy.context.scene = scene
        bpy.app.version_string = "5.3"
        def render(**kwargs):
            Path(scene.render.filepath).write_bytes(b"test")
        bpy.ops.render.render.side_effect = render
        for card in ("llvmpipe", "SwiftShader", "RTX 4090"):
            graphics = mock.Mock()
            graphics.platform.renderer_get.return_value = card
            with (tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()),
                  mock.patch.dict(sys.modules, bpy=bpy, gpu=graphics)):
                draw = runpy.run_path(str(cr.WORKER / "cloud_frames.py"))["draw"]
                folder = Path(tmp)
                (folder / "done.json").write_text("[1]")
                (folder / "000002.png").touch()
                plan = dict(frames=[1, 2, 3, 4], backends=[])
                if card == "RTX 4090":
                    draw(plan, folder)
                    self.assertTrue((folder / "000004.png").exists())
                else:
                    with self.assertRaises(SystemExit):
                        draw(plan, folder)
                    self.assertFalse((folder / "000003.png").exists())
                graphics.platform.renderer_get.assert_called_once()


class Limits(unittest.TestCase):
    def draw(self, **kw):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            scene = Path(tmp) / "a.blend"
            scene.write_bytes(b"x")
            info = {**INFO, **kw.pop("info", {})}
            quote = dict(gpu_usd_h=0.89, disk_allowance_usd_h=0.005, stock="LOW")
            with mock.patch.object(cr, "pack", return_value=info), \
                    mock.patch.object(cr, "runpod_rate", return_value=quote), mock.patch.object(cr, "check_clock"), \
                    mock.patch.object(cr, "runpod", return_value={}) as rented, \
                    mock.patch.object(cr, "salad", return_value={}) as many:
                try:
                    result = cr.draw(scene, Path(tmp) / "w", **kw)
                except cr.Stop as stop:
                    result = str(stop)
            return result, out.getvalue(), rented, many

    def test_nothing_is_rented_without_rent(self):
        result, text, rented, _ = self.draw(budget=1)
        self.assertIsNone(result)
        rented.assert_not_called()
        self.assertIn("Nothing was rented", text)

    def test_a_budget_is_required_and_must_buy_something(self):
        for budget in (None, 0, -1, float("nan"), 0.01):
            result, _, rented, _ = self.draw(budget=budget, rent=True)
            self.assertIsInstance(result, str)
            rented.assert_not_called()

    def test_the_time_limit_never_costs_more_than_the_budget(self):
        _, _, rented, _ = self.draw(budget=0.5, rent=True)
        limit = rented.call_args.args[5]
        self.assertLessEqual(limit * 0.895 / 3600, 0.5)

    def test_eevee_is_refused_on_salad(self):
        result, _, _, many = self.draw(budget=1, rent=True, provider="salad", public=True, info=dict(engine="eevee"))
        self.assertIn("Eevee does not draw", result)
        many.assert_not_called()

    def test_salad_needs_the_scene_to_be_called_public(self):
        with mock.patch("blender_market.connect") as connect, mock.patch.object(cr, "salad_rate", return_value=("g", 0.347, 400)):
            connect.return_value.__enter__.return_value = SimpleNamespace()
            result, text, _, many = self.draw(budget=1, rent=True, provider="salad")
        self.assertIn("--public", result)
        self.assertIn("CAN READ YOUR FILES", text)
        many.assert_not_called()

    def test_salad_preserves_recommended_rate(self):
        opts = dict(budget=1, rent=True, provider="salad", machines=2, public=True,
                    independent=True, priority="high", salad_max_hourly_usd=0.44)
        with mock.patch("blender_market.connect"), mock.patch.object(cr, "salad_rate") as quote:
            for rate in (0.44, 0.41, 0.45):
                quote.return_value = ("g", rate, 2)
                result, _, _, many = self.draw(**opts)
                if rate > 0.44:
                    self.assertIn("above the quoted", result)
                    many.assert_not_called()
                else:
                    self.assertEqual(many.call_args.kwargs["quoted_rate"], rate)
            quote.return_value = ("g", 0.44, 2)
            result, _, _, many = self.draw(**opts, info=dict(last=1))
            self.assertIn("frames remaining 1", result)
            many.assert_not_called()
        for value in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(cr.Stop):
                cr.draw(None, None, provider="salad", budget=1, salad_max_hourly_usd=value)
        with self.assertRaises(cr.Stop):
            cr.draw(None, None, provider="runpod", budget=1, salad_max_hourly_usd=0.44)

    def test_r2_check_only_constructs_and_closes_client(self):
        with mock.patch("file_transfer.get_r2_client") as build:
            client = mock.Mock()
            build.return_value = client, dict(bucket_name="private")
            self.assertTrue(cr.staging_configured())
            self.assertEqual(client.mock_calls, [mock.call.close()])
            build.side_effect = ValueError("private")
            self.assertFalse(cr.staging_configured())

    def test_salad_shortage_stops_preview_and_launch(self):
        with (mock.patch("blender_market.connect"),
              mock.patch.object(cr, "salad_rate", return_value=("g", 0.347, 1))):
            for rent in (False, True):
                result, text, _, many = self.draw(budget=1, rent=rent, provider="salad", machines=2, public=True)
                self.assertIn("available after quota 1", result)
                self.assertNotIn("To start", text)
                many.assert_not_called()

    def test_stock_wait_preserves_scope_and_only_waits_with_rent(self):
        opts = dict(provider="salad", budget=.12, public=True, independent=True, priority="high",
                    machines=1, salad_max_hourly_usd=.44, salad_wait_seconds=600)
        with (mock.patch("blender_market.connect"), mock.patch.object(cr, "salad_rate") as quote,
              mock.patch.object(cr.time, "sleep") as pause):
            quote.side_effect = [("g", .44, 0), ("g", .44, 0), ("g", .42, 1)]
            result, _, _, many = self.draw(**opts)
            self.assertIn("available after quota 0", result)
            many.assert_not_called()
            pause.assert_not_called()
            _, _, _, many = self.draw(**opts, rent=True)
            pause.assert_called_once_with(20)
            many.assert_called_once()
            self.assertEqual(many.call_args.args[5:8], (981, 1, "high"))
            self.assertEqual(many.call_args.kwargs["quoted_rate"], .42)
            self.assertIsNotNone(many.call_args.kwargs["stock_until"])
        for change in (dict(machines=None), dict(public=False), dict(independent=False),
                       dict(salad_wait_seconds=601), dict(provider="auto"), dict(salad_max_hourly_usd=None)):
            with self.assertRaises(cr.Stop):
                cr.draw(None, None, **(opts | change))

    def test_short_wait_rechecks_with_time_left(self):
        with (mock.patch.object(cr, "salad_rate", side_effect=[("g", .44, 0), ("g", .44, 1)]),
              mock.patch.object(cr.time, "monotonic", side_effect=[0, 1, 5, 6]),
              mock.patch.object(cr.time, "sleep") as pause):
            self.assertEqual(cr.salad_stock(None, "high", 1, .44, 9), ("g", .44, 1))
            pause.assert_called_once_with(4)

    def test_stock_wait_aborts_before_upload_on_timeout_or_reprice(self):
        for rate in (.44, .45):
            with (tempfile.TemporaryDirectory() as tmp, mock.patch("blender_market.connect") as connect,
                  mock.patch("file_transfer.get_r2_client") as storage,
                  mock.patch.object(cr, "salad_rate", return_value=("gpu", rate, 0)),
                  mock.patch.object(cr.time, "monotonic", side_effect=[10, 10, 11]),
                  mock.patch.object(cr.time, "sleep") as pause):
                client = mock.Mock()
                storage.return_value = client, dict(bucket_name="test")
                with self.assertRaisesRegex(cr.Stop, "expired" if rate == .44 else "price increased"):
                    cr.salad(INFO, Path(tmp), Path(tmp), [1], .12, 981, 1, "high",
                             quoted_rate=.44, stock_until=11)
                self.assertEqual(pause.call_count, int(rate == .44))
                client.put_object.assert_not_called()
                client.upload_file.assert_not_called()
                connect.return_value.__enter__.return_value._call.assert_not_called()

    def test_salad_rechecks_price_and_stock_before_upload(self):
        for rate, stock in ((0.4, 1), (0.5, 2)):
            with (tempfile.TemporaryDirectory() as tmp, mock.patch("blender_market.connect") as connect,
                  mock.patch("file_transfer.get_r2_client") as storage,
                  mock.patch.object(cr, "salad_rate", return_value=("gpu", rate, stock))):
                client = mock.Mock()
                storage.return_value = client, dict(bucket_name="test")
                with self.assertRaisesRegex(cr.Stop, "Preview again"):
                    cr.salad(INFO, Path(tmp), Path(tmp), [1, 2], 1, 600, 2, "high", quoted_rate=0.4)
                client.put_object.assert_not_called()
                client.upload_file.assert_not_called()
                connect.return_value.__enter__.return_value._call.assert_not_called()

    def test_it_stops_early_when_the_rest_will_not_fit(self):
        progress = cr.Progress(INFO, list(range(100)), 0.89, 60, 1)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(cr.Stop, "--budget-usd"):
            progress.update(8, [30.0] * 8)

    def test_it_carries_on_when_the_rest_fits(self):
        progress = cr.Progress(INFO, list(range(100)), 0.89, 600, 1)
        with contextlib.redirect_stdout(io.StringIO()):
            progress.update(8, [1.0] * 8)


class Stock(unittest.TestCase):
    def test_it_waits_for_a_card_and_then_rents_once(self):
        calls = mock.Mock(side_effect=[cr.NoCard(), cr.NoCard(), "done"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cr.wait_for_card(calls, 5, sleep=lambda s: None), "done")
        self.assertEqual(calls.call_count, 3)

    def test_it_gives_up_and_says_nothing_was_rented(self):
        clock = iter([0, 100, 400]).__next__
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(cr.Stop, "Nothing was rented"):
            cr.wait_for_card(mock.Mock(side_effect=cr.NoCard), 5, sleep=lambda s: None, clock=clock)

    def rent(self, error, row, price=0.89):
        """One attempt whose lease fails with `error` after leaving `row` in the ledger."""
        import blender_pod
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "scratch/blender-sessions/pod-receipts.json"

            @contextlib.contextmanager
            def lease(*args, **kw):
                ledger.write_text(json.dumps([row] if row else []))
                raise error
                yield
            with mock.patch.object(cr, "ROOT", Path(tmp)), mock.patch.object(blender_pod, "lease", lease), \
                    mock.patch.object(cr, "runpod_rate", return_value={"gpu_usd_h": price}), contextlib.redirect_stdout(io.StringIO()):
                cr.runpod(INFO, Path(tmp), Path(tmp), [1], 1, 600, 0.89)

    def test_only_a_request_that_was_turned_down_is_tried_again(self):
        import blender_pod
        refused = dict(name="studio-a", status="rejected", id=None, reserved_usd=0, http_status=400)
        with self.assertRaises(cr.NoCard):
            self.rent(blender_pod.ProviderError("POST", 400), refused)
        with self.assertRaises(cr.NoCard):
            self.rent(ValueError("Insufficient stock or rate above approved ceiling"), None)
        with self.assertRaisesRegex(cr.Stop, "price rose"):
            self.rent(ValueError("Insufficient stock or rate above approved ceiling"), None, price=0.99)

    def test_the_same_error_after_renting_never_rents_again(self):
        import blender_pod
        rented = dict(name="studio-a", status="terminated", id="x", reserved_usd=1, started=1.0)
        for error, row in ((blender_pod.ProviderError("PATCH", 400), rented),
                           (blender_pod.ProviderError("POST", 500), dict(rented, status="pending", id=None)),
                           (blender_pod.ProviderError("POST", 401), dict(rented, status="rejected", id=None, reserved_usd=0, http_status=401)),
                           (RuntimeError("lost"), dict(rented, status="pending", id=None))):
            with self.assertRaises(RuntimeError):
                self.rent(error, row)


    def test_a_machine_that_could_not_be_deleted_is_asked_again_until_it_is_gone(self):
        import blender_pod
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "pod-receipts.json"
            entry = dict(name="studio-a", id="x", status="cleanup required", started=cr.time.time() - 100,
                         elapsed_s=50, estimated_usd=0.01, reserved_usd=1)
            ledger.write_text(json.dumps([entry]))
            with mock.patch.object(blender_pod, "terminate", side_effect=[RuntimeError("down"), RuntimeError("down"), None]) as asked, \
                    contextlib.redirect_stdout(io.StringIO()):
                done = cr.delete_later(ledger, entry, sleep=lambda s: None)
            self.assertEqual((done["status"], asked.call_count), ("terminated", 3))
            self.assertAlmostEqual(done["estimated_usd"], 0.02, places=3)
            self.assertEqual(json.loads(ledger.read_text())[0]["status"], "terminated")
            clock = iter([0, 700]).__next__
            with mock.patch.object(blender_pod, "terminate", side_effect=RuntimeError("down")), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cr.delete_later(ledger, entry, sleep=lambda s: None, clock=clock)["status"], "cleanup required")


class RunPod(unittest.TestCase):
    """The whole loop against a machine that is only a folder of names."""

    def go(self, *, frames, dropped=0, stops_after=None):
        import blender_pod
        import tarfile
        told, drawn, sent, looks = [], [], set(), iter(range(10**6))
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "scene.blend").write_bytes(b"scene")
            picture(work / "p.png")
            data = (work / "p.png").read_bytes()

            def machine(words, input=None, **kw):
                self.assertEqual(words[0], "ssh")
                command, out = words[-1], b""
                told.append(command)
                if command.startswith("grep"):
                    if next(looks) < dropped:
                        raise cr.subprocess.TimeoutExpired("ssh", 1)
                    for _ in range(2):
                        if len(drawn) < (stops_after or frames):
                            drawn.append(len(drawn) + 1)
                    out = "".join(f'CLOUD-FRAME {{"frame": {f}, "s": 1.0}}\n' for f in drawn).encode()
                    out += b"CLOUD-EXIT 1\n" if stops_after and len(drawn) >= stops_after else b""
                elif "tar -cf" in command:
                    most = int(command.split("head -")[1].split()[0])
                    buffer = io.BytesIO()
                    with tarfile.open(fileobj=buffer, mode="w") as tar:
                        for f in [f for f in drawn if f"{f:06d}.png" not in sent][:most]:
                            item = tarfile.TarInfo(f"{f:06d}.png")
                            item.size = len(data)
                            tar.addfile(item, io.BytesIO(data))
                    out = buffer.getvalue()
                elif command.startswith("cat >> /tmp/film/sent"):
                    sent.update(input.decode().split())
                return SimpleNamespace(returncode=0, stdout=out)

            @contextlib.contextmanager
            def lease(*args, **kw):
                yield SimpleNamespace(ssh=["ssh", "-p", "1", "root@host"])
            folder = work / "frames"
            folder.mkdir()
            with mock.patch.object(cr, "ROOT", work), mock.patch.object(blender_pod, "lease", lease), \
                    mock.patch.object(cr.subprocess, "run", machine), mock.patch.object(cr.time, "sleep"), \
                    contextlib.redirect_stdout(io.StringIO()):
                try:
                    cr.runpod(INFO, work, folder, list(range(1, frames + 1)), 1, 600, 0.89)
                    word = "done"
                except cr.Stop as stop:
                    word = str(stop)
            return word, sorted(int(p.stem) for p in folder.glob("0*.png")), told

    def test_every_frame_comes_home_once(self):
        word, home, _ = self.go(frames=30)
        self.assertEqual((word, home), ("done", list(range(1, 31))))

    def test_a_few_lost_calls_do_not_end_it(self):
        word, home, _ = self.go(frames=6, dropped=4)
        self.assertEqual((word, home), ("done", [1, 2, 3, 4, 5, 6]))

    def test_frames_drawn_before_blender_stopped_are_kept(self):
        word, home, _ = self.go(frames=9, stops_after=5)
        self.assertIn("Blender stopped", word)
        self.assertEqual(home, [1, 2, 3, 4, 5])


class Trips(unittest.TestCase):
    def test_big_frames_travel_in_smaller_lots(self):
        self.assertEqual([cr.trip(size) for size in (100_000, 2_000_000, 8_000_000, 50_000_000)], [20, 6, 1, 1])

    def test_the_recovery_command_exists(self):
        import subprocess
        source = Path(cr.__file__).read_text()
        self.assertIn("tools/blender_session.py resolve", source)
        told = subprocess.run([sys.executable, str(cr.ROOT / "tools/blender_session.py"), "resolve", "--help"],
                              capture_output=True, text=True)
        self.assertIn("--confirm-no-creation", told.stdout)


class Clock(unittest.TestCase):
    def test_a_wrong_clock_rents_nothing(self):
        from email.utils import formatdate
        import requests
        for shift, stops in ((0, False), (30, False), (3600, True), (-86400, True)):
            reply = SimpleNamespace(headers={"Date": formatdate(cr.time.time() + shift, usegmt=True)})
            with mock.patch.object(requests, "get", return_value=reply):
                if stops:
                    with self.assertRaisesRegex(cr.Stop, "clock"):
                        cr.check_clock("https://example.invalid")
                else:
                    cr.check_clock("https://example.invalid")
        with mock.patch.object(requests, "get", side_effect=requests.ConnectionError), self.assertRaises(cr.Stop):
            cr.check_clock("https://example.invalid")


class Strangers(unittest.TestCase):
    def test_odd_status_files_do_no_harm(self):
        for raw in (None, b"", b"[]", b"nonsense", b'{"times": 3}', b'{"stage": "x", "times": {"a": 1}}', b'{"started": {}, "log": 7}'):
            self.assertIsInstance(cr.read_status(raw), dict)
        got = cr.read_status(json.dumps(dict(stage="failed", started="now", times={"3": 1.5, "4": "x", "5": True},
                                             log=["\x1b[2Jhello\nthere" + "z" * 999])).encode())
        self.assertEqual(got["times"], {3: 1.5})
        self.assertEqual(got["ran"], 0)
        self.assertEqual(cr.read_status(b'{"stage": "drawing", "started": 100, "at": 130}')["ran"], 30)
        self.assertNotIn("\x1b", got["log"][0])
        self.assertLessEqual(len(got["log"][0]), 200)

    def test_only_a_png_of_the_right_size_is_opened(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.png"
            Image.new("RGB", (64, 36)).save(path, format="BMP")
            self.assertFalse(cr.good(path, [64, 36]))
            path.write_bytes(b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 64 36\n")
            self.assertFalse(cr.good(path, [64, 36]))


class Film(unittest.TestCase):
    def test_a_shorter_range_does_not_pick_up_frames_beyond_it(self):
        with mock.patch("blender_render.ffmpeg") as made, mock.patch("blender_render.need_ffmpeg"):
            cr.film(Path("f"), {**INFO, "first": 3, "last": 7}, Path("o.mp4"))
        words = list(made.call_args.args)
        self.assertEqual(words[words.index("-frames:v") + 1], 5)
        self.assertEqual(words[words.index("-start_number") + 1], 3)

    def test_two_windows_cannot_draw_the_same_film(self):
        from blender_session import lock
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "w"
            work.mkdir()
            with lock(work / "in-use.lock"), self.assertRaisesRegex(cr.Stop, "another window"):
                cr.draw(Path(tmp) / "a.blend", work, budget=1)

    def test_a_changed_picture_outside_the_scene_starts_afresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp) / "a.blend"
            scene.write_bytes(b"x")
            self.assertNotEqual(cr.keep(Path(tmp), INFO, scene), cr.keep(Path(tmp), {**INFO, "assets": ["other"]}, scene))


class FakeSalad:
    """Remembers what exists. `keeps` machines cannot be deleted."""

    def __init__(self, confirm=True, keeps=()):
        self.there, self.confirm, self.keeps, self.bodies = {}, confirm, keeps, []
        self.session, self.args = None, ()

    def find(self, name):
        return (self.there[name].get("id", name), True, None) if name in self.there else None

    def _call(self, method, path, body=None, **kw):
        if method == "POST":
            self.there[body["name"]] = dict(body, id="receipt-" + body["name"])
            self.bodies.append(body)
            return {"id": "receipt-" + body["name"]}
        elif method == "GET":
            data = dict(self.there[path[1:]])
            if not self.confirm:
                data["scheduled-scaling-enabled"], data["scaling-actions"] = False, []
            return data
        elif method == "DELETE" and path[1:] not in self.keeps:
            self.there.pop(path[1:], None)
        return {}


class FakeStore:
    class exceptions:
        class NoSuchKey(Exception):
            pass

    def __init__(self):
        self.files, self.offline = {}, False

    def generate_presigned_url(self, op, Params, ExpiresIn):
        return "https://example.invalid/" + Params["Key"]

    def put_object(self, Bucket, Key, Body):
        self.files[Key] = Body

    def upload_file(self, path, bucket, key):
        self.files[key] = Path(path).read_bytes()

    def get_object(self, Bucket, Key):
        if Key not in self.files:
            raise self.exceptions.NoSuchKey()
        return {"Body": io.BytesIO(self.files[Key])}

    def download_file(self, bucket, key, path):
        if self.offline:
            raise OSError("no network")
        Path(path).write_bytes(self.files[key])

    def delete_object(self, Bucket, Key):
        self.files.pop(Key, None)

    def get_paginator(self, _):
        return SimpleNamespace(paginate=lambda Bucket, Prefix: [
            {"Contents": [{"Key": k, "Size": len(self.files[k])} for k in list(self.files) if k.startswith(Prefix)]}])


class Salad(unittest.TestCase):
    def go(self, api, *, frames=6, act=None, limit=600, review=None):
        store, out = FakeStore(), io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            work = Path(tmp)
            folder = work / "frames"
            folder.mkdir()
            (work / "scene.blend").write_bytes(b"scene")
            picture(work / "p.png")

            def tick(_):
                if act:
                    act(store, (work / "p.png").read_bytes())

            connect = mock.MagicMock()
            connect.return_value.__enter__.return_value = api
            with mock.patch("blender_market.connect", connect), mock.patch("file_transfer.get_r2_client", return_value=(store, {"bucket_name": "b"})), \
                    mock.patch.object(cr, "salad_rate", return_value=("gpu", 0.347, 400)), mock.patch.object(cr.time, "sleep", tick):
                try:
                    cr.salad(INFO, work, folder, list(range(1, frames + 1)), 0.5, limit, 2, "medium", review=review)
                    result = sorted(p.name for p in folder.glob("0*.png"))
                except cr.Stop as stop:
                    result = str(stop)
            self.pending = cr.pending_salad(work)
        return result, out.getvalue(), store

    def test_frames_come_home_and_everything_is_deleted(self):
        def act(store, data):
            for key in [k for k in store.files if k.endswith(("plan-0", "plan-1"))]:
                for f in json.loads(store.files[key])["frames"][:3]:
                    store.files[key.rsplit("/", 1)[0] + f"/frames/{f:06d}.png"] = data
        api = FakeSalad()
        result, text, store = self.go(api, act=act)
        self.assertEqual(len(result), 6)
        self.assertEqual((api.there, store.files), ({}, {}))
        self.assertIn("confirmed by Salad", text)
        self.assertEqual(len(api.bodies), 2)

    def test_allocation_timeout_without_status_has_unknown_cost(self):
        api = FakeSalad()
        now = [1000]
        def advance(store, data):
            now[0] += 600
        with mock.patch.object(cr.time, "time", side_effect=lambda: now[0]):
            result, text, store = self.go(api, act=advance)
        self.assertIn("No worker status", result)
        self.assertIn("timing is incomplete", text)
        self.assertNotIn("$0.000", text)
        self.assertEqual((api.there, store.files, self.pending), ({}, {}, []))

    def test_frames_that_could_not_be_downloaded_stay_and_are_fetched_next_time(self):
        def act(store, data):
            store.offline = True
            for key in [k for k in store.files if k.endswith("plan-0")]:
                for f in json.loads(store.files[key])["frames"]:
                    store.files[key.rsplit("/", 1)[0] + f"/frames/{f:06d}.png"] = data
        api = FakeSalad()
        _, text, store = self.go(api, act=act)
        self.assertIn("still in your storage", text)
        self.assertEqual((api.there, len(store.files)), ({}, 6))
        store.offline = False
        prefix = next(iter(store.files)).split("frames/")[0]
        with tempfile.TemporaryDirectory() as tmp, mock.patch("file_transfer.get_r2_client", return_value=(store, {"bucket_name": "b"})):
            folder = Path(tmp) / "frames-000aaaaaaa"
            folder.mkdir()
            record = Path(tmp) / (prefix.split("/")[1] + "-storage.json")
            record.write_text(json.dumps(dict(bucket="b", prefix=prefix, folder=folder.name, size=INFO["size"])))
            cr.recover_salad(Path(tmp))
            self.assertEqual(len(list(folder.glob("0*.png"))), 6)
        self.assertEqual(store.files, {})

    def test_early_deletion_never_touches_a_reused_name(self):
        api = FakeSalad()
        api.there["finished"] = dict(id="replacement")
        deleting = []
        self.assertFalse(cr._remove_group(api, "finished", "original", deleting, mock.Mock()))
        self.assertFalse(deleting)
        self.assertIn("finished", api.there)

    def test_corrupt_storage_is_retained(self):
        store = FakeStore()
        prefix = "cloud-render/film-1234567890/"
        key = prefix + "frames/000001.png"
        store.files[key] = b"corrupt"
        with tempfile.TemporaryDirectory() as tmp, mock.patch("file_transfer.get_r2_client",
                                                              return_value=(store, {"bucket_name": "b"})):
            work = Path(tmp)
            folder = work / "frames-000aaaaaaa"
            folder.mkdir()
            record = work / "film-1234567890-storage.json"
            record.write_text(json.dumps(dict(prefix=prefix, bucket="b", folder=folder.name, size=INFO["size"])))
            picture(work / "good.png")
            store.files[prefix + "frames/000002.png"] = (work / "good.png").read_bytes()
            with self.assertRaisesRegex(cr.Stop, "invalid stored frame"):
                cr.recover_salad(work)
            self.assertTrue(cr.good(folder / "000002.png", INFO["size"]))
            self.assertNotIn(prefix + "frames/000002.png", store.files)
            self.assertTrue(record.exists())
            self.assertIn(key, store.files)

    def test_expired_lost_reply_needs_manual_confirmation_and_repeated_absence(self):
        run = "film-1234567890"
        name = run + "-0"
        api = mock.Mock(args=("key", "org", "project"))
        with (tempfile.TemporaryDirectory() as tmp, mock.patch("blender_market.connect") as connect,
              mock.patch.object(cr.time, "sleep"), mock.patch.object(cr.time, "time", return_value=3000)):
            connect.return_value.__enter__.return_value = api
            work = Path(tmp)
            record = work / (run + ".json")
            intent = dict(provider="salad", account=cr.salad_account(api), ends=2999,
                          receipts={name: None, run + "-1": "known"}, deleting=[])
            record.write_text(json.dumps(intent))
            for value in (run, "film-aaaaaaaaaa"):
                with self.assertRaises(cr.Stop):
                    cr.recover_salad(work, value)
            api.find.assert_not_called()
            intent["ends"] = 1000
            record.write_text(json.dumps(intent))
            api.find.return_value = None
            for conflict in (dict(name=name, id="replacement"), dict(name="other", id="known")):
                api.audit_inventory.side_effect = [[], [], [conflict]]
                with self.assertRaises(cr.Stop):
                    cr.recover_salad(work, run)
                self.assertTrue(record.exists())
            api.find.return_value = ("reused", True, None)
            with self.assertRaises(cr.Stop):
                cr.recover_salad(work, run)
            api.find.return_value = None
            api.audit_inventory.side_effect = [[], [], []]
            cr.recover_salad(work, run)
            self.assertFalse(cr.pending_salad(work))
            self.assertEqual(json.loads(record.with_suffix(".absent.json").read_text()), intent)
            api._call.assert_not_called()

    def test_no_deletion_without_confirmed_identity(self):
        api = SimpleNamespace(find=mock.Mock(side_effect=KeyError("odd")), _call=mock.Mock())
        self.assertEqual(cr.salad_delete(api, {"a": "a"}, sleep=lambda s: None), ["a"])
        api._call.assert_not_called()
        for result in (("other", True, None), None):
            api.find = mock.Mock(return_value=result)
            self.assertEqual(cr.salad_delete(api, {"a": None}, sleep=lambda _: None), ["a"])
            api._call.assert_not_called()
        api.find = mock.Mock(return_value=("other", True, None))
        self.assertEqual(cr.salad_delete(api, {"a": "a"}, sleep=lambda _: None), ["a"])
        api._call.assert_not_called()

    def test_ctrl_c_while_deleting_waits_and_every_group_is_asked(self):
        import signal
        asked = []

        def call(method, path, **kw):
            if not asked:
                signal.raise_signal(signal.SIGINT)
            asked.append(path)
        # A job started in the background has Ctrl-C switched off, and this test needs it
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        there = {"a", "b"}
        api = SimpleNamespace(find=lambda n: (n, True, None) if n in there and f"/{n}" not in asked else None, _call=call)
        with self.assertRaises(KeyboardInterrupt):
            cr.salad_delete(api, {"a": "a", "b": "b"}, sleep=lambda s: None)
        self.assertEqual(asked, ["/a", "/b"])

    def test_a_busy_service_does_not_end_the_film(self):
        api, fails = FakeSalad(), iter([1, 1])
        find = api.find

        def busy(name):
            if next(fails, None):
                raise RuntimeError("429")
            return find(name)
        api.find = busy

        def act(store, data):
            for key in [k for k in store.files if k.endswith("plan-0")]:
                for f in json.loads(store.files[key])["frames"]:
                    store.files[key.rsplit("/", 1)[0] + f"/frames/{f:06d}.png"] = data
        _, text, _ = self.go(api, act=act)
        self.assertEqual(api.there, {})
        self.assertIn("All machines deleted", text)

    def test_a_group_that_shows_up_late_is_still_deleted(self):
        api = FakeSalad()
        looks = iter([None, None])
        find = api.find

        def late(name):
            for nothing in looks:
                return nothing
            api.there.setdefault(name, {}) if not api.gone else None
            return find(name)
        api.gone, real = False, api._call

        def call(method, path, **kw):
            api.gone = api.gone or method == "DELETE"
            return real(method, path, **kw)
        api.find, api._call = late, call
        self.assertEqual(cr.salad_delete(api, {"a": "a"}, sleep=lambda s: None), [])
        self.assertTrue(api.gone)

    def test_lost_create_and_delete_replies(self):
        for lost in ("POST", "DELETE"):
            api = FakeSalad(confirm=False)
            real = api._call

            def call(method, path, **kw):
                result = real(method, path, **kw)
                if method == lost:
                    raise cr.Stop("lost reply")
                return result

            api._call = call
            _, text, _ = self.go(api)
            self.assertFalse(api.there)
            self.assertIn("confirmed by Salad", text)
            self.assertEqual(len(api.bodies), 1)

    def test_rejected_first_group(self):
        from blender_market import CreateRejected
        api = FakeSalad()
        api._call = mock.Mock(side_effect=CreateRejected("quota"))
        result, _, store = self.go(api)
        self.assertEqual(result, "quota")
        self.assertFalse(store.files)
        self.assertFalse(self.pending)

    def test_rejected_second_group_versus_uncertain_post(self):
        from blender_market import CreateRejected
        for error in (CreateRejected("quota"), cr.Stop("timeout")):
            api = FakeSalad()
            real = api._call

            def call(method, path, **kw):
                if method == "POST" and api.bodies:
                    raise error
                return real(method, path, **kw)

            api._call = call
            result, text, _ = self.go(api)
            self.assertEqual(result, str(error))
            self.assertFalse(api.there)
            self.assertEqual("CHECK THIS NOW" in text, isinstance(error, cr.Stop))

    def test_real_salad_identity_and_rejections(self):
        from blender_market import CatalogError, CreateRejected, Salad
        session = mock.Mock()
        api = Salad(session, ("fake", "org", "project"))
        response = session.request.return_value
        response.status_code = 200
        response.json.return_value = {"id": "distinct-id", "name": "a", "current_state": {"status": "starting"}}
        self.assertEqual(api.find("a")[0], "distinct-id")
        with self.assertRaises(CatalogError):
            api.find("wrong")
        for code in (400, 401, 403, 404, 422, 408, 409, 429, 500):
            response.status_code = code
            with self.assertRaises(CatalogError) as caught:
                api._call("POST", "", body={})
            self.assertEqual(isinstance(caught.exception, CreateRejected), code in (400, 401, 403, 404, 422))

    def test_expired_before_second_group(self):
        review = mock.Mock(result={"approval": "mock"})
        review.verify.side_effect = [None, cr.Stop("expired")]
        api = FakeSalad()
        result, text, _ = self.go(api, review=review)
        self.assertIn("expired", result)
        self.assertEqual(len(api.bodies), 1)
        self.assertFalse(api.there)
        self.assertNotIn("CHECK THIS NOW", text)

    def test_restart_with_nonce_and_unrelated_group(self):
        api = FakeSalad()
        name = "film-1234567890-0"
        api.there[name] = dict(id="owned", name=name, container=dict(environment_variables=dict(CR_RECEIPT="exact")))
        api.there["unrelated"] = dict(id="other")
        with tempfile.TemporaryDirectory() as tmp, mock.patch("blender_market.connect") as connect, \
                mock.patch.object(cr.time, "sleep"), contextlib.redirect_stdout(io.StringIO()):
            work = Path(tmp)
            record = work / "film-1234567890.json"
            connect.return_value.__enter__.return_value = api
            data = dict(receipts={name: None}, nonces={name: "wrong"}, deleting=[], provider="salad",
                        account=cr.salad_account(api))
            record.write_text(json.dumps(data))
            with self.assertRaises(cr.Stop):
                cr.recover_salad(work)
            self.assertTrue(record.exists())
            self.assertIn(name, api.there)
            store = FakeStore()
            prefix = "cloud-render/film-1234567890/"
            store.files[prefix + "code"] = b"old"
            folder = work / "frames-000aaaaaaa"
            folder.mkdir()
            storage = work / "film-1234567890-storage.json"
            storage.write_text(json.dumps(dict(folder=folder.name, prefix=prefix, bucket="b", size=INFO["size"])))
            data["nonces"][name] = "exact"
            record.write_text(json.dumps(data))
            with mock.patch("file_transfer.get_r2_client", return_value=(store, {"bucket_name": "b"})):
                cr.recover_salad(work)
            self.assertFalse(store.files)
            self.assertFalse(storage.exists())
            self.assertFalse(record.exists())
            self.assertEqual(list(api.there), ["unrelated"])

    def test_no_confirmed_stop_time_means_no_machine(self):
        api = FakeSalad(confirm=False)
        result, _, store = self.go(api)
        self.assertIn("did not confirm the stop time", result)
        self.assertEqual((len(api.bodies), api.there, store.files), (1, {}, {}))

    def test_a_machine_that_cannot_be_deleted_is_shouted_about(self):
        api = FakeSalad(confirm=False)
        api._call = (lambda real: lambda m, p, body=None, **k: {} if m == "DELETE" else real(m, p, body=body, **k))(api._call)
        _, text, _ = self.go(api)
        self.assertIn("CHECK THIS NOW", text)

    def test_all_failed_machines_end_the_job(self):
        def act(store, data):
            for key in [k for k in store.files if "/plan-" in k]:
                store.files[key.replace("plan-", "status-")] = json.dumps(dict(stage="failed", started=0, log=["no card"], times={})).encode()
        api = FakeSalad()
        result, text, _ = self.go(api, act=act)
        self.assertIn("Every machine stopped", result)
        self.assertIn("no card", text)
        self.assertEqual(api.there, {})


def has_blender():
    import blender_render as br
    return br.installed_blender() is not None


@unittest.skipUnless(has_blender(), "needs Blender")
class InBlender(unittest.TestCase):
    """The scene check against real files. One Blender makes them all."""

    MAKE = """
import bpy, os
def save(name, change):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'; s.cycles.samples = 8; s.frame_end = 12
    s.render.resolution_x, s.render.resolution_y = 128, 72
    change(s)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(FOLDER, name + '.blend'))
def picture(s, there):
    path = os.path.join(FOLDER, 'wood.png')
    image = bpy.data.images.new('wood', 8, 8); image.filepath_raw = path; image.file_format = 'PNG'; image.save()
    image = bpy.data.images.load(path)
    node = bpy.data.materials[0].node_tree.nodes.new('ShaderNodeTexImage'); node.image = image
    if not there: image.filepath = os.path.join(FOLDER, 'gone.png')
def scale(s): s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1920, 1080, 33
def cameras(s):
    data = bpy.data.cameras.new('b'); other = bpy.data.objects.new('b', data); s.collection.objects.link(other)
    first = s.camera; s.camera = None
    s.timeline_markers.new('a', frame=1).camera = first; s.timeline_markers.new('b', frame=6).camera = other
def driven(expression, script=False):
    def change(s):
        curve = bpy.data.objects['Cube'].driver_add('location', 0).driver
        curve.type = 'SCRIPTED'; curve.expression = expression
        if script: bpy.data.texts.new('ui.py').use_module = True
    return change
save('sum', driven('frame / 10 + sin(frame)', True))
save('python', driven('len(str(frame))'))
def off(s):
    m = bpy.data.objects['Cube'].modifiers.new('c', 'CLOTH'); m.show_render = False
save('off', off)
save('fine', lambda s: None)
save('picture', lambda s: picture(s, True))
save('gone', lambda s: picture(s, False))
save('cloth', lambda s: bpy.data.objects['Cube'].modifiers.new('c', 'CLOTH'))
save('region', lambda s: setattr(s.render, 'use_border', True))
save('scale', scale)
save('cameras', cameras)
save('clear', lambda s: setattr(s.render, 'film_transparent', True))
"""

    @classmethod
    def setUpClass(cls):
        import subprocess
        from blender_render import find_blender
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        script = cls.folder / "make.py"
        script.write_text(f"FOLDER = {cls.tmp.name!r}\n" + cls.MAKE)
        subprocess.run([find_blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(script)],
                       check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def pack(self, name, **kw):
        return cr.pack(self.folder / f"{name}.blend", self.folder / f"{name}-cloud", **kw)

    def test_a_plain_scene_and_its_picture_travel(self):
        info = self.pack("picture", size=[64, 36], samples=4)
        self.assertEqual((info["size"], info["samples"], info["engine"], info["last"]), ([64, 36], 4, "cycles", 12))
        self.assertIn(__import__("hashlib").sha256((self.folder / "wood.png").read_bytes()).hexdigest(), info["assets"])
        self.assertTrue((self.folder / "picture-cloud/scene.blend").exists())
        self.assertTrue(self.pack("clear")["alpha"])
        self.pack("cameras")
        self.pack("off")
        self.assertIn("ui.py", self.pack("sum")["notes"][0])

    def test_problems_are_named(self):
        for name, words in (("gone", "gone.png"), ("cloth", "cloth on Cube is not baked"), ("region", "Render Region"),
                            ("python", "a driver on Cube needs Python"),
                            ("scale", "633x356")):
            with self.assertRaisesRegex(cr.Stop, words):
                self.pack(name)


if __name__ == "__main__":
    unittest.main()
