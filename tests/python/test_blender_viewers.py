"""Opt-in browser checks for the two local Blender inspection pages.

    BLENDER_BROWSER=chromium uv run python -m unittest discover -s tests/python -p test_blender_viewers.py -v

Uses the Playwright installation in playwright/, FFmpeg and ffprobe. No Blender or model required.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "lib/blender"), str(ROOT / "tools")]
import blender_compare
import portrait_orbit

BROWSER = os.environ.get("BLENDER_BROWSER")


@unittest.skipUnless(BROWSER, "Set BLENDER_BROWSER to run the local viewer checks")
class Viewers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def visit(self, target, mode):
        script = ROOT / "playwright/scripts/check-blender-viewers.cjs"
        subprocess.run(["node", str(script), BROWSER, mode, str(target)], check=True, timeout=90)

    def test_seek_and_replay_changed_triangles(self):
        # The first jump wraps both signed coordinate and normal differences.
        # Alternate diagonals, then seek to a frame with no index changes.
        poses, expected = [], []
        for i, y in enumerate([-1, 1, 0, 1, -1]):
            p = np.array([[-1, y, -1], [1, y, -1], [1, y, 1], [-1, y, 1]])
            n = np.tile([0, (-1) ** i, 0], (4, 1))
            t = np.array([[0, 1, 3], [1, 2, 3]] if i % 2 else [[0, 1, 2], [0, 2, 3]])
            poses.append([(p, n, t)])
            expected.append([a.ravel().tolist() for a in (p * 32767, n * 127, t)])
        meta, payload, _ = portrait_orbit._sequence(poses, 1)
        meta.update(first=47, fps=12)
        template = Path(portrait_orbit.__file__).with_suffix(".html").read_text(encoding="utf-8")
        page = self.root / "turn.html"
        page.write_text(
            template.replace("{{MESH}}", payload).replace("{{SETTINGS}}", json.dumps(meta)),
            encoding="utf-8",
        )
        (self.root / "buffers.json").write_text(json.dumps(expected), encoding="utf-8")
        self.visit(page, "orbit")

    def test_both_halves_show_the_selected_frame(self):
        left, right = self.root / "first", self.root / "second"
        left.mkdir()
        right.mkdir()
        # Independent colours identify both the source frame and the side.
        colours = [
            ((35, 91, 158), (202, 91, 41)),
            ((85, 138, 108), (130, 170, 72)),
            ((185, 71, 66), (37, 119, 181)),
        ]
        for i, pair in enumerate(colours, 31):
            for folder, rgb in zip([left, right], pair):
                Image.new("RGB", (192, 108), rgb).save(folder / f"{i:04}.png")
        page = blender_compare.compare(left, right, self.root / "pair", fps=24)
        self.visit(page, "split")
        for frame, pair in enumerate(colours):
            for split in (0, 50, 100):
                with self.subTest(frame=frame, split=split):
                    with Image.open(page.parent / f"{frame}-{split}.png") as image:
                        rgb = np.asarray(image.convert("RGB"), dtype=float)
                    h, w = rgb.shape[:2]
                    for x in (w // 4, 3 * w // 4):
                        patch = rgb[h // 3 : 2 * h // 3, x - 8 : x + 8]
                        target = pair[int(x * 100 >= w * split)]
                        np.testing.assert_allclose(patch.mean((0, 1)), target, atol=6, rtol=0)


if __name__ == "__main__":
    unittest.main()
