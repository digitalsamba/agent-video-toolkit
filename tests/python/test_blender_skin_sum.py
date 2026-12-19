"""Check the head and collar blend with real Blender vertex groups."""

from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class SkinWeights(unittest.TestCase):
    def test_blending_at_the_end_of_the_collar(self):
        scene = """
import bpy
import sys
import unittest

sys.path.insert(0, "lib/blender")
from fit_model import skin

case = unittest.TestCase()
body = bpy.data.objects["Cube"]
groups = [body.vertex_groups.new(name=n) for n in ("spine", "neck", "upper.L", "upper.R")]
for g, value in zip(groups, (0.50, 0.43, 0.25, 0.25)):
    g.add(list(range(7)), value, 'REPLACE')
fraction = [0.0, 0.00005, 0.5, 0.9997, 0.99985, 0.99995, 1.0, 0.4]
case.assertEqual(skin(body, fraction), 1)
for v, expected in zip(body.data.vertices, fraction, strict=True):
    weights = {g.group: g.weight for g in v.groups}
    case.assertAlmostEqual(sum(weights.values()), 1.0, delta=1e-6)
    case.assertAlmostEqual(weights.get(groups[1].index, 0), expected, delta=1e-6)
    if expected == 1:
        case.assertEqual(len(weights), 1)
case.assertAlmostEqual(groups[0].weight(7), 0.6, delta=1e-6)
"""
        result = subprocess.run(
            [
                shutil.which("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "--python-expr",
                scene,
            ],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True,
            text=True,
            timeout=90,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
