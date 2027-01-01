"""Plan previews, one-use bindings and fake starts, with no external clients."""
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import blender_channel
import cloud_render as film
import gpu_approval
import gpu_plan
import unreal_cloud as ue
from test_cloud_render import INFO
import test_unreal_cloud


def current(provider, workload, image):
    doc = gpu_plan.read(ROOT / "examples/gpu-planning/december.json")
    now = datetime.now(timezone.utc)
    def stamp(offset):
        return (now + timedelta(seconds=offset)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for key in ("offers", "history"):
        row = next(r for r in doc[key] if r["provider"] == provider)
        row.update(image_digest=image.split(":")[-1], expires=stamp(110), workload=workload,
                   command_version="unreal-v1" if workload == "unreal" else "film-v1")
        doc[key] = [row]
    doc["offers"][0]["retrieved"] = stamp(-1)
    doc["history"][0]["tested"] = stamp(-10)
    doc["job"]["workload"] = workload
    return doc


class Film(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.work = self.root / "work"
        self.path = self.root / "offers.json"
        self.scene = self.root / "film.blend"
        self.scene.write_bytes(b"source")
        self.enterContext(patch.object(gpu_approval, "LEDGER", self.root / "ledger"))
        self.doc = current("salad", "cycles", blender_channel.IMAGE)
        self.path.write_text(json.dumps(self.doc))
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.call = dict(scene=self.scene, work=self.work, gpu_plan=self.path, provider="auto", budget=1, public=True)

        def prepare(*args, **kwargs):
            (args[1] / "scene.blend").write_bytes(b"packed")
            return dict(INFO, last=540)
        self.enterContext(patch.object(film, "pack", side_effect=prepare))
        self.connect = self.enterContext(patch("blender_market.connect"))
        self.rate = self.enterContext(patch.object(film, "salad_rate", return_value=("4090", .347, 5)))
        self.rent = self.enterContext(patch.object(film, "salad", return_value={}))
        self.enterContext(patch.object(film, "check_clock"))
        self.storage = self.enterContext(patch.object(film, "leftovers"))

    def preview(self):
        film.draw(**self.call)
        self.connect.assert_not_called()
        self.storage.assert_not_called()
        self.rent.assert_not_called()
        return json.loads(self.output.getvalue())["approval"]

    def test_consumed_once_and_no_repacking(self):
        approval = self.preview()
        with patch.object(film, "pack", side_effect=AssertionError):
            with self.assertRaisesRegex(film.Stop, "missing|frames"):
                film.draw(**self.call, rent=True, approve_plan=approval)
            self.assertEqual(self.rent.call_args.args[5:7], (1200, 5))
            with self.assertRaisesRegex(ValueError, "used"):
                film.draw(**self.call, rent=True, approve_plan=approval)
        self.rent.assert_called_once()

    def test_changed_files_and_provider(self):
        approval = self.preview()
        for change in (dict(provider="runpod"), dict(priority="high"), dict(machines=6), dict(budget=2)):
            with self.assertRaises((ValueError, film.Stop)):
                film.draw(**(self.call | change), rent=True, approve_plan=approval)
        (self.work / "scene.blend").write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "approval"):
            film.draw(**self.call, rent=True, approve_plan=approval)
        self.connect.assert_not_called()
        self.rent.assert_not_called()

    def test_stale_price_or_stock(self):
        approval = self.preview()
        for rate in [("4090", .348, 5), ("4090", .347, 4)]:
            self.rate.return_value = rate
            with self.assertRaisesRegex(ValueError, "price or stock"):
                film.draw(**self.call, rent=True, approve_plan=approval)
        self.doc["offers"][0]["expires"] = "2020-12-30T12:03:00Z"
        self.path.write_text(json.dumps(self.doc))
        with self.assertRaisesRegex(ValueError, "approval"):
            film.draw(**self.call, rent=True, approve_plan=approval)
        self.rent.assert_not_called()

    def test_pending_intent_and_missing_authority(self):
        approval = self.preview()
        (self.work / "film-0123456789.json").write_text("{}")
        with self.assertRaisesRegex(film.Stop, "--recover-salad"):
            film.draw(**self.call, rent=True, approve_plan=approval)
        with self.assertRaisesRegex(film.Stop, "approve-plan"):
            film.draw(**self.call, rent=True)
        self.connect.assert_not_called()

    def test_spec_round_trip_uses_reviewed_build(self):
        import blender_render as br
        from types import SimpleNamespace
        spec = self.root / "spec.json"
        spec.write_text("{}")
        checks = dict(shots=[dict(id="s", frames=[1, 540])], frames=540)
        args = SimpleNamespace(spec=str(spec), out=str(self.root), skip_check=True, alpha=False, clips=False,
                               shots=None, cloud="auto", gpu_plan=self.path, approve_plan=None, res=None,
                               engine="cycles", budget_usd=1, machines=None, wait=0, public=True,
                               priority="medium", rent=False)

        def compile_spec(*a, **kw):
            (self.root / "scene.blend").write_bytes(b"compiled")
            for name in ("checks.json", "events.json", "still_points.json"):
                (self.root / name).write_text(json.dumps(checks))
            return checks

        compile_spec()
        with patch.object(br, "run_compiler", side_effect=compile_spec) as compiler, patch.object(film, "stop_on_signals"):
            self.assertEqual(br.render(args), 0, self.output.getvalue())
            args.approve_plan = json.loads(self.output.getvalue())["approval"]
            args.rent = True
            self.rent.side_effect = film.Stop("fake dispatch")
            self.assertEqual(br.render(args), 2)
            self.assertIn("fake dispatch", self.output.getvalue())
            compiler.assert_called_once()
            self.rent.assert_called_once()

    def test_legacy_preview_skips_recovery(self):
        with patch.object(film, "runpod_rate", return_value=dict(gpu_usd_h=1, disk_allowance_usd_h=.01, stock="LOW")):
            film.draw(self.scene, self.work, budget=1)
        self.storage.assert_not_called()


class Editor(unittest.TestCase):
    def setUp(self):
        case = self.case = test_unreal_cloud.Lifecycle("test_start_requires_exactly_one_source_before_provider")
        self.addCleanup(case.doCleanups)
        case.setUp()
        self.enterContext(patch.object(gpu_approval, "LEDGER", case.root / "ledger"))
        self.path = case.root / "offers.json"
        self.doc = current("runpod", "unreal", ue.IMAGE)
        self.doc["offers"][0].update(region="EU-CZ-1", hourly_usd=.92)
        self.doc["job"].update(max_seconds=1800, budget_usd=.5, files={"worker.zip": "private"})
        self.path.write_text(json.dumps(self.doc))
        self.args = case.args
        vars(self.args).update(gpu_plan=self.path, data_center=["EU-CZ-1"], reference=False, distance_fields=False,
                               blank=False, local_store=None)

    def test_offline_quote_and_bound_start(self):
        with patch.object(sys, "argv", ["unreal_cloud.py", "quote", "--gpu-plan", str(self.path),
                "--volume", "vol", "--take", self.args.take, "--idle-timeout", "300", "--data-center", "EU-CZ-1",
                "--max-hourly-usd", "0.89", "--project-budget-usd", "1"]):
            result = ue.main()
        self.case.api.assert_not_called()
        self.case.pods.assert_not_called()
        ue.quote.assert_not_called()
        self.args.approve_plan = result["approval"]
        self.args.volume = "other"
        with self.assertRaisesRegex(ValueError, "approval"):
            ue.allocate(self.args, [])
        self.case.api.assert_not_called()
        self.args.volume = "vol"
        self.args.project_budget_usd = 1.0
        ue.allocate(self.args, [])
        self.assertIsNotNone(self.case.pod)

    def test_reject_changed_center(self):
        self.args.approve_plan = ue.gpu_preview(self.args).result["approval"]
        self.case.plan["eligible"] = ["other"]
        with self.assertRaisesRegex(ValueError, "placement"):
            ue.allocate(self.args, [])
        self.assertIsNone(self.case.pod)
