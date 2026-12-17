from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_blender_job import fixture, RenderJob
from blender_provider import plan, providers
import blender_render


def quote(**changes):
    return {**dict(provider="runpod", gpu="4090", backend="OPTIX", region="EU", vram_gib=24,
                   ram_gib=48, cpu_cores=6, capacity=2, gpu_usd_h=0.9, extra_usd_h=0.01,
                   fixed_usd=0.01, currency="USD", source="synthetic", retrieved="2026-12-17T00:00:00Z",
                   expires="2026-12-17T01:00:00Z", startup_s=35, load_s=3, transfer_s=5, idle_s=1,
                   retry_fraction=0.1, seconds_per_frame=10), **changes}


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.args = fixture()
        self.now = datetime(2026,12,17,0,20,tzinfo=timezone.utc)

    def plan(self, *offers):
        return plan(RenderJob.resolve(**self.args, frames=list(range(1,11))), offers, self.now)

    def test_policies(self):
        opts = self.args["execution"]
        for strategy in ("cheapest", "fastest", "manual", "balanced"):
            opts.update(strategy=strategy, gpu="4090")
            best = self.plan(quote(), quote(gpu_usd_h=.8, seconds_per_frame=30))["best"]
            self.assertEqual(best["offer"], 0)
            self.assertTrue(best["provisional"])
            if strategy == "fastest":
                self.assertEqual(best["workers"], 2)
                self.assertAlmostEqual(best["seconds"], 110)
            if strategy == "cheapest":
                self.assertEqual(best["workers"], 1)
                self.assertAlmostEqual(best["usd"], 154*.91/3600+.01)

    def test_filter(self):
        self.assertIsNone(self.plan()["best"])
        for k, v in (("region","US"), ("gpu_usd_h",None), ("gpu_usd_h",1.01),
                     ("capacity",0), ("backend","CPU"), ("vram_gib",8), ("provider","vast"),
                     ("source",""), ("expires","2026-12-17T00:10:00Z"), ("startup_s",121),
                     ("seconds_per_frame",900), ("fixed_usd",3), ("currency","EUR")):
            with self.subTest(field=k):
                result = self.plan(quote(**{k:v}))
                self.assertIsNone(result["best"])
                self.assertTrue(result["rejected"][0]["reasons"])

    def test_offline_cli(self):
        self.assertEqual(providers()["modal"]["model"], "function")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"job.json"
            path.write_text(RenderJob.resolve(**self.args, frames=[1]).json_text)
            with patch("sys.argv", ["blender_render.py","batch","plan",str(path)]), \
                    patch("socket.socket", side_effect=AssertionError), patch("builtins.print") as output, \
                    self.assertRaises(SystemExit) as exit:
                blender_render.main()
            self.assertEqual(exit.exception.code, 0)
            self.assertTrue(json.loads(output.call_args.args[0])["dry_run"])

    def test_function_adapter(self):
        from blender_provider import function_worker
        from unittest.mock import Mock
        function = Mock()
        function.submit.return_value = "handle"
        function.result.side_effect = [{"frame":1}, TimeoutError()]
        with function_worker(function) as worker:
            self.assertEqual(worker.render({"frame":1}), {"frame":1})
            with self.assertRaises(TimeoutError):
                worker.render({"frame":2})
        function.cancel.assert_called_once_with("handle")
