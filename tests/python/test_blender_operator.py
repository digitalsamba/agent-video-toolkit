"""Offline marketplace operator controls."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_blender_job import fixture, RenderJob
from test_blender_plan import quote
import blender_render
from blender_operator import rehearse


class OperatorTests(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.data["execution"].update(providers=["salad", "vast"], sensitivity="public",
                                      regions=["ANY"], max_retries=1)
        self.job = RenderJob.resolve(**self.data, frames=[1, 2, 2001, 2002])
        self.offer = quote(provider="vast", backend="CUDA", region="ANY", bounded_extras=True)
        self.params = dict(job=self.job, offer=self.offer, ceiling=1.0, expires=self.offer["expires"],
                           scenario="recover", clock=lambda: 1797466800)
        sockets = patch("socket.socket", side_effect=AssertionError)
        sockets.start()
        self.addCleanup(sockets.stop)

    def simulate(self, **changes):
        args = {**self.params, **changes}
        preview = rehearse(**args, approval_digest=None)
        return rehearse(**args, approval_digest=preview["request_sha256"])

    def test_restart_both_markets(self):
        for provider in ("salad", "vast"):
            result = self.simulate(offer=dict(self.offer, provider=provider))
            self.assertEqual(result["state"], "COMPLETED")
            self.assertEqual(result["active_workers"], 0)
            self.assertEqual(result["simulated_holds_usd"], 0.356668)
            steps = result["progress"]
            self.assertEqual([s["action"] for s in steps],
                             ["submit", "lost", "cleanup", "resume", "first_batch", "cleanup"])
            self.assertEqual(steps[3]["counts"], {"COMPLETED": 1, "RETRY_PENDING": 1, "PENDING": 2})
            self.assertEqual(steps[-1]["retries"], 1)
            self.assertEqual(steps[-1]["outstanding"], 0)

    def test_cancel_with_live_lease(self):
        result = self.simulate(scenario="cancel")
        self.assertEqual(result["active_workers"], 0)
        self.assertEqual(result["progress"][-1]["counts"], {"COMPLETED": 1, "CANCELLED": 3})
        self.assertEqual(result["state"], "CANCELLED")

    def test_failure_and_replacement_limits(self):
        with self.assertRaisesRegex(ValueError, "Budget"):
            self.simulate(ceiling=0.25)
        self.data["execution"]["max_retries"] = 0
        result = self.simulate(job=RenderJob.resolve(**self.data, frames=[1]))
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(result["active_workers"], 0)

    def test_invalid_inputs(self):
        self.data["execution"]["sensitivity"] = "private"
        self.data["execution"]["regions"] = ["EU"]
        for change in (
            dict(job=RenderJob.resolve(**self.data, frames=[1])),
            dict(offer=dict(self.offer, provider="runpod")),
            dict(offer=dict(self.offer, bounded_extras=False)),
            dict(offer=dict(self.offer, capacity=0)),
            dict(offer=dict(self.offer, region="EU")),
            dict(offer=dict(self.offer, expires=self.offer["retrieved"])),
            dict(expires=self.offer["retrieved"]), dict(ceiling=float("nan")),
        ):
            with self.subTest(change=list(change)), self.assertRaises(ValueError):
                self.simulate(**change)

    def test_approval_scope(self):
        digest = rehearse(**self.params, approval_digest=None)["request_sha256"]
        for change in (
            dict(job=RenderJob.resolve(**self.data, frames=[1])),
            dict(offer=dict(self.offer, provider="salad")), dict(offer=dict(self.offer, fixed_usd=0.02)),
            dict(scenario="cancel"), dict(ceiling=2), dict(expires="2026-12-17T00:50:00Z"),
        ):
            with self.assertRaisesRegex(ValueError, "does not match"):
                rehearse(**{**self.params, **change}, approval_digest=digest)

    def test_cli_preview_and_complete(self):
        with tempfile.TemporaryDirectory() as folder:
            job, offer = Path(folder) / "job", Path(folder) / "offer"
            job.write_text(self.job.json_text)
            offer.write_text(json.dumps(self.offer))
            args = ["blender_render.py", "batch", "rehearse", str(job), "--offer", str(offer),
                    "--ceiling-usd", "1", "--expires", self.offer["expires"]]
            for preview in (True, False):
                with (patch("sys.argv", args), patch("builtins.print") as output,
                      patch("blender_operator.rehearse", side_effect=lambda *a: rehearse(*a, clock=self.params["clock"])),
                      self.assertRaises(SystemExit) as exit):
                    blender_render.main()
                self.assertEqual(exit.exception.code, 0)
                result = json.loads(output.call_args.args[0])
                self.assertTrue(result["simulation"])
                self.assertEqual(result["preview"], preview)
                args.extend(["--approve-simulation", result["request_sha256"]])
            self.assertEqual(result["state"], "COMPLETED")
            self.assertEqual(set(Path(folder).iterdir()), {job, offer})
