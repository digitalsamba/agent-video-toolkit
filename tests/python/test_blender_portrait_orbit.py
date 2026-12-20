"""Check compression, bounds and evaluated geometry of the offline orbit."""

import base64
import gzip
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib/blender"))
import portrait_orbit


def unpack(meta, data):
    raw = gzip.decompress(base64.b64decode(data))
    k = meta["indices"]
    n = meta["vertices"]
    assert len(raw) == k * 4 + n * 9
    tri = np.cumsum(np.frombuffer(raw, "<i4", k), dtype=np.int64).reshape(-1, 3)
    p = np.frombuffer(raw, "<i2", n * 3, k * 4).reshape(-1, 3)
    normal = np.frombuffer(raw, "i1", n * 3, k * 4 + n * 6).reshape(-1, 3)
    return tri, p.astype(float), normal.astype(float) / 127


def triangle(d=0):
    return (
        np.array([[0, 0, d], [1, 0, d], [0, 2, d]], float),
        np.tile([0.0, 0.0, 1.0], (3, 1)),
        np.array([[2, 1, 0]]),
    )


def exercise():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def add(name):
        p, _, tri = triangle()
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([*p.tolist(), [3000.0, 3000.0, 3000.0]], [], tri.tolist())
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        return obj

    a, b = add("PrivateA"), add("PrivateB")
    a.scale = (1.0, 2.0, 0.5)
    b.location.z = 3.0
    a.shape_key_add(name="Basis")
    raised = a.shape_key_add(name="Lift")
    raised.data[1].co.z = 2.0
    raised.value = 0.0
    raised.keyframe_insert("value", frame=1)
    raised.value = 1.0
    raised.keyframe_insert("value", frame=3)
    scene.frame_set(2, subframe=0.25)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "review.html"
        for base, detail in [([], [b]), ([a], [a]), ([a], [a.copy()])]:
            with np.testing.assert_raises(ValueError):
                portrait_orbit.save_orbit(path, base, detail=detail)
            assert not path.exists()
        # A disabled object can have its original mesh in the viewport graph.
        # Reject both ways to hide it, even when it is the second selection.
        a.hide_set(True)
        with np.testing.assert_raises_regex(ValueError, "viewport"):
            portrait_orbit.save_orbit(path, [b], detail=[a])
        assert a.hide_get() and not path.exists()
        a.hide_set(False)
        a.hide_viewport = True
        with np.testing.assert_raises_regex(ValueError, "viewport"):
            portrait_orbit.save_orbit(path, [a], detail=[b])
        assert a.hide_viewport and not path.exists()
        a.hide_viewport = False
        a.hide_render = True
        error = portrait_orbit.save_orbit(path, [a], detail=[b])
        assert scene.frame_current == 2 and scene.frame_subframe == 0.25
        page = path.read_text(encoding="utf-8")
        assert "PrivateA" not in page and "PrivateB" not in page
        assert "{{MESH}}" not in page and "{{SETTINGS}}" not in page
        payload = re.search(r'id="data">([^<]+)</script>', page)[1]
        meta = json.loads(re.search(r"const \{vertices,indices,split,views\}=(.+);", page)[1])
        assert meta["vertices"] == 6 and meta["split"] == 3 and meta["indices"] == 6
        _, p, n = unpack(meta, payload)
        # One loose point must not change the bounds. Read the evaluated shape
        # key and the nonuniform scale independently of the exporter.
        expected = raised.value
        assert 0.5 < expected < 1
        np.testing.assert_allclose((p[1] - p[0]) * 2 / 32767, [1, 0, expected], atol=0.0001)
        np.testing.assert_allclose((p[3] - p[0]) * 2 / 32767, [0, 0, 3], atol=0.0001)
        assert abs(np.dot(n[0], [1, 0, expected])) < 0.01 and abs(n[0, 2]) > 0.5
        assert error < 0.00006
        with np.testing.assert_raises(FileExistsError):
            portrait_orbit.save_orbit(path, [b])
        assert path.read_text(encoding="utf-8") == page
        # An artist can link a character whose object names match a local cast member.
        file = str(Path(temp) / "cast.blend")
        bpy.data.libraries.write(file, {b})
        with bpy.data.libraries.load(file, link=True) as (_, imported):
            imported.objects = [b.name]
        other = imported.objects[0]
        scene.collection.objects.link(other)
        assert b.name == other.name and b != other
        portrait_orbit.save_orbit(Path(temp) / "cast.html", [b], detail=[other])
    print("Checked evaluated geometry")


class OrbitTests(unittest.TestCase):
    def test_round_trip_with_two_scales_and_reversed_indices(self):
        base, detail = triangle(), triangle(1.0)
        detail[0][:, :2] *= 0.001
        meta, data, error = portrait_orbit._pack([base, detail], 1)
        self.assertEqual(len(meta["views"]), 3)
        self.assertEqual(meta["split"], 3)
        tri, p, n = unpack(meta, data)
        self.assertLessEqual(error, np.sqrt(3) * 0.5 / 32767)
        np.testing.assert_array_equal(tri, [[2, 1, 0], [5, 4, 3]])
        np.testing.assert_array_equal(n, [[0, 0, 1]] * 6)
        np.testing.assert_allclose(
            p / 32767 + [0.5, 1, 0.5], np.vstack([base[0], detail[0]]), atol=0.5 / 32767
        )
        for group, view in zip((p, p[:3], p[3:]), meta["views"]):
            self.assertAlmostEqual(np.linalg.norm(group - view[:3], axis=1).max(), view[3])
        self.assertLess(meta["views"][-1][3], meta["views"][0][3] * 0.002)

    def test_one_layer_and_translation(self):
        p, n, t = triangle()
        meta, data, _ = portrait_orbit._pack([(p, n, t)], 1)
        self.assertEqual(meta["indices"], meta["split"])
        self.assertEqual(len(meta["views"]), 1)
        self.assertEqual(data, portrait_orbit._pack([(p + [1e7, -1e6, 42], n, t)], 1)[1])

    def test_catch_invalid_data_before_casting(self):
        p, n, t = triangle()
        for parts, count in [
            ([], 0),
            ([(p, n, t)], 0),
            ([(p, n, t + 1)], 1),
            ([(p, n[:2], t)], 1),
            ([(p, n + np.nan, t)], 1),
            ([(p + np.inf, n, t)], 1),
            ([(p * 0, n, t)], 1),
            ([(p, n, t), (p * 1e-10, n, t)], 1),
        ]:
            with self.assertRaises(ValueError):
                portrait_orbit._pack(parts, count)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_freeze_evaluated_pose(self):
        result = subprocess.run(
            [
                shutil.which("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "-t",
                "4",
                "-P",
                str(Path(__file__).resolve()),
                "--",
                "exercise",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Checked evaluated geometry", result.stdout)


if __name__ == "__main__":
    if "--" in sys.argv and sys.argv[-1] == "exercise":
        exercise()
    else:
        unittest.main()
