import copy
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gpu_plan as gp


class Decisions(unittest.TestCase):
    def setUp(self):
        self.data = gp.read(ROOT / "examples/gpu-planning/december.json")
        self.job = self.data["job"]
        self.salad, self.pod, self.local = self.data["offers"]
        self.now = datetime(2026, 12, 30, 12, 2, tzinfo=timezone.utc)

    def plan(self):
        return gp.decide(self.data, self.now)

    def test_december_comparison(self):
        original = copy.deepcopy(self.data)
        result = self.plan()
        self.assertEqual(self.data, original)
        self.assertEqual(result["selected"]["provider"], "salad")
        for row, seconds, usd in [(result["selected"], 420, .13), (result["alternatives"][0], 780, .19),
                                  (result["rejected"][0], 6300, 0)]:
            typical = row["estimate"]["typical"]
            self.assertAlmostEqual(typical["checked_movie_s"], seconds)
            self.assertAlmostEqual(typical["total_usd"], usd, places=2)

    def test_short_shot_goes_local(self):
        self.job["frames"] = 5
        self.assertEqual(self.plan()["selected"]["provider"], "local")

    def test_matrix(self):
        self.data["offers"].append(dict(self.salad, id="vast", provider="vast", workers=1))
        self.data["history"].append(dict(self.data["history"][0], provider="vast"))
        for task in gp.ROUTES:
            for row in [self.job, *self.data["offers"], *self.data["history"]]:
                row["workload"] = task
            self.assertEqual(self.plan()["selected"]["provider"], "salad" if task == "cycles" else "runpod")
            with self.subTest(task=task):
                for mode in ("auto", "vast"):
                    self.job["provider"] = mode
                    row = next(r for r in self.plan()["rejected"] if r["provider"] == "vast")
                    self.assertIn("Unsupported route", str(row["reasons"]))
                self.assertIsNone(self.plan()["selected"])
                self.job["provider"] = "auto"

    def test_private_asset_and_unknown_permission(self):
        for visibility in ("private", "unknown"):
            self.job["files"]["face.png"] = visibility
            selection = self.plan()["selected"]
            self.assertEqual(selection and selection["provider"], "runpod" if visibility == "private" else None)
        self.job["provider"] = "salad"
        self.assertIsNone(self.plan()["selected"])

    def test_rejections_do_not_override_manual_choice(self):
        self.job["provider"] = "salad"
        for key, value in [("provider_stop", False), ("capacity", 4), ("ram_gib", 1), ("vram_gib", 1),
                           ("driver", "changed"), ("gpu", "5090"), ("image_digest", "1"), ("cleanup_version", "v2"),
                           ("expires", "2026-12-30T12:02:00Z"), ("storage_usd", None), ("extras_cap_usd", None),
                           ("hourly_usd", -1), ("workers", 11), ("hourly_usd", 3), ("retry_fraction", -1)]:
            with self.subTest(key=key):
                old = self.salad[key]
                self.salad[key] = value
                self.assertIsNone(self.plan()["selected"])
                self.salad[key] = old
        self.job["regions"] = ["EU"]
        self.assertIsNone(self.plan()["selected"])

    def test_tie_is_stable(self):
        self.data["offers"].append(dict(self.salad, id="a"))
        self.assertEqual(self.plan()["selected"]["id"], "a")
        self.data["offers"].reverse()
        self.assertEqual(self.plan()["selected"]["id"], "a")

    def test_evidence_expiry_and_failure(self):
        row = self.data["history"][0]
        self.data["history"].append(dict(row, outcome="failed", tested="2026-12-30T12:01:00Z"))
        self.assertEqual(self.plan()["selected"]["provider"], "runpod")
        self.data["history"].pop()
        row["expires"] = "2026-12-30T12:02:00Z"
        self.assertEqual(self.plan()["selected"]["provider"], "runpod")

    def test_time_and_money(self):
        self.pod.update(retry_fraction=.1, storage_usd=.01, requests_usd=.01, traffic_usd=.01, extras_cap_usd=.05)
        for key in ("queue_s", "transfer_s", "assembly_s", "cleanup_s"):
            self.pod["timings"][key] = [1, 2, 3]
        estimate = gp.estimate(self.job, self.pod)
        self.assertAlmostEqual(estimate["typical"]["checked_movie_s"], 83.4 + 8 + 540 * 1.29 * 1.1)
        self.assertAlmostEqual(estimate["typical"]["first_frame_s"], 83.4 + 4 + 1.29)
        self.assertAlmostEqual(estimate["maximum_usd"], .89 / 3 + .05)
        self.assertAlmostEqual(estimate["typical"]["total_usd"], .89 * estimate["typical"]["lease_s"] / 3600 + .03)
        del self.pod["traffic_usd"]
        estimate = gp.estimate(self.job, self.pod)
        self.assertIsNone(estimate["maximum_usd"])
        self.assertIsNone(estimate["typical"]["total_usd"])

    def test_history_and_limits(self):
        self.job.update(provider="runpod", max_seconds=780)
        self.assertIsNotNone(self.plan()["selected"])
        self.job["max_seconds"] = 779
        self.assertIsNone(self.plan()["selected"])
        self.job["max_seconds"] = 1200
        self.data["history"][1]["tested"] = "2026-12-30T12:03:00Z"
        self.assertIsNone(self.plan()["selected"])
        del self.data["history"][0]["driver"]
        self.assertIsNone(self.plan()["selected"])
        self.data["offers"].append(self.pod)
        with self.assertRaisesRegex(ValueError, "unique"):
            self.plan()
