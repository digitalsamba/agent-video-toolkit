from contextlib import ExitStack
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from test_blender_job import RenderJob, fixture
import blender_preflight as preflight
from blender_provider import plan
import requests


def reply(data, code=200):
    response = Mock(status_code=code)
    response.json.return_value = data
    return response


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "private"
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(preflight, "CONFIG", self.file))
        stack.enter_context(patch.dict(os.environ, {}, clear=True))
        self.session = stack.enter_context(patch("requests.Session")).return_value.__enter__.return_value

    def test_isolated_settings(self):
        self.assertEqual(preflight.check("vast")["missing"], ["VAST_API_KEY"])
        self.file.write_text("VAST_API_KEY=private\n")
        self.file.chmod(0o600)
        self.assertTrue(preflight.check("vast")["ok"])
        self.assertFalse(preflight.check("salad")["ok"])
        if os.name == "posix":
            self.file.chmod(0o644)
            self.assertFalse(preflight.check("vast", live=True)["ok"])
        self.session.request.assert_not_called()

    def test_vast(self):
        os.environ["VAST_API_KEY"] = "private"
        self.session.request.return_value = reply(
            {"offers": [dict(gpu_name="RTX 4090", num_gpus=1, dph_total=0.4, host="private")]}
        )
        result = preflight.check("vast", live=True)
        self.assertEqual(result["min_usd_h"], 0.4)
        self.assertNotIn("private", json.dumps(result))
        call = self.session.request.call_args
        self.assertEqual(call.args, ("POST", "https://console.vast.ai/api/v0/bundles/"))
        self.assertFalse(call.kwargs["allow_redirects"])
        self.assertEqual(call.kwargs["json"]["type"], "on-demand")

        self.assertEqual(call.kwargs["json"]["limit"], 50)
        preflight._vast(self.session, "private", details=True)
        self.assertEqual(self.session.request.call_args.kwargs["json"]["limit"], 100)

    def test_salad(self):
        os.environ.update(SALAD_API_KEY="private", SALAD_ORGANIZATION="team", SALAD_PROJECT="../wrong")
        self.assertFalse(preflight.check("salad", live=True)["ok"])
        self.session.request.assert_not_called()
        os.environ["SALAD_PROJECT"] = "default"
        tiers = ["batch", "low", "medium", "high"]
        self.session.request.side_effect = [
            reply(dict(container_groups_quotas=dict(container_replicas_quota=50, container_replicas_used=0))),
            reply({"items": [{"name": "private"}]}),
            reply(
                dict(
                    items=[
                        dict(name="RTX 4090 Laptop (16 GB)"),
                        dict(
                            name="RTX 4090 (24 GB)",
                            id="desktop",
                            prices=[dict(priority=t, price=".3") for t in tiers],
                        ),
                    ]
                )
            ),
            reply({"available_gpu_" + t: 0 for t in tiers}),
        ]
        result = preflight.check("salad", live=True)
        self.assertEqual(result["tiers"]["batch"]["available"], 0)
        self.assertNotIn("private", json.dumps(result))
        calls = self.session.request.call_args_list
        self.assertEqual([c.args[0] for c in calls], ["GET", "GET", "GET", "POST"])
        self.assertEqual(calls[-1].kwargs["json"]["gpu_classes"], ["desktop"])
        self.assertEqual(calls[-1].kwargs["json"], {"gpu_classes": ["desktop"], "cpu": 2, "memory": 16384})

    def test_failures_hide_payloads(self):
        os.environ["VAST_API_KEY"] = "private"
        self.session.request.side_effect = [
            reply({"error": "private"}, 401),
            requests.Timeout("private"),
            reply({"offers": None}),
            reply({"offers": []}, 302),
        ]
        for _ in range(4):
            result = preflight.check("vast", live=True)
            self.assertFalse(result["ok"])
            self.assertNotIn("private", json.dumps(result))

    def test_local_only(self):
        args = fixture()
        args["execution"].update(
            providers=[], regions=[], budget_usd=0, max_hourly_usd=0, project_budget_usd=0
        )
        job = RenderJob.resolve(**args, frames=[1])
        result = plan(job, [dict(provider="runpod", region="EU")])
        self.assertIsNone(result["best"])
        self.assertIn("provider outside allowlist", result["rejected"][0]["reasons"])
        args["execution"]["project_budget_usd"] = 1
        with self.assertRaises(ValueError):
            RenderJob.resolve(**args, frames=[1])
