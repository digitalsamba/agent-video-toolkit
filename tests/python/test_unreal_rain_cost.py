import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "examples/unreal-studio"))
import rain_cost as rain


class RainCost(unittest.TestCase):
    def test_fill_and_break_even(self):
        cost = rain.estimate(2443.39, 1702409, 83191054, .717185185, .0390625, .053333333)
        self.assertAlmostEqual(cost["cached_usd"], .49127089)
        self.assertAlmostEqual(cost["first_fill_usd"], 1.46052960)
        self.assertEqual(cost["runs_to_beat_secure"], 8)
        self.assertIsNone(rain.estimate(3600, 0, 0, 1, 0, 0)["runs_to_beat_secure"])
        self.assertEqual(rain.estimate(3600, 0, 0, .5, 0, 0)["runs_to_beat_secure"], 1)

    def test_bad_rates(self):
        for invalid in (-1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                rain.estimate(3600, 0, 0, .5, invalid, 0)

    def test_reject_modified_reference_before_decode(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "project.json").write_text(json.dumps({}))
            with patch.object(rain, "inventory", return_value={"files": {}}), \
                    self.assertRaisesRegex(ValueError, "original studio archive"):
                rain.measure(root, root)

    def test_native_inventory_and_camera_order(self):
        labels = ["HD1", "HD0", "HD2", "HD3", "HD4", "HD5", "UHD1"]
        mapping = {k: f"Content/Arc_{i:010x}.uasset" for i, k in enumerate(labels)}
        files = ["Stage.uproject", "Config/DefaultInput.ini", "Config/DefaultEngine.ini",
                 "Content/StudioStage.umap", *mapping.values()]
        files.extend(f"Content/Asset{i}.uasset" for i in range(122 - len(files)))
        project = Path(rain.__file__).with_name("Stage.uproject").read_bytes()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "native.tar.gz"
            with tarfile.open(path, "w:gz") as archive:
                for i, name in enumerate(files):
                    entry = tarfile.TarInfo(name)
                    data = project if i == 0 else b"x"
                    entry.mtime = i
                    entry.size = len(data)
                    archive.addfile(entry, io.BytesIO(data))
            self.assertEqual(rain.inspect_native(path, mapping), len(project) + 121)
            with self.assertRaises(ValueError):
                rain.inspect_native(path, dict(mapping, HD0=mapping["HD1"]))
            with self.assertRaisesRegex(ValueError, "order"):
                rain.inspect_native(path, dict(mapping, HD0=mapping["HD1"], HD1=mapping["HD0"]))
