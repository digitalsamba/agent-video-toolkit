"""Reopen a portrait without the source library or its texture."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class PortraitFile(unittest.TestCase):
    def test_append_link_pack_and_change_views(self):
        script = """
import bpy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from lib.blender.portrait_file import save_portrait

case = unittest.TestCase()
root = Path(sys.argv[-1])
source = root / "body.blend"
texture = root / "paint.png"
portrait = root / "portrait.blend"
views = [("Front", (0, -2, 0), (1.57, 0, 0)), ("Back", (0, 2, 0), (1.57, 0, 3.14))]
paint = bpy.data.images.new("Paint", width=8, height=8)
paint.filepath_raw = str(texture)
paint.file_format = "PNG"
paint.save()
bpy.data.images.remove(paint)
body = bpy.data.objects["Cube"]
mat = bpy.data.materials.new("Swatch")
mat.use_nodes = True
mat.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images.load(str(texture))
body.data.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath=str(source))

def build(link):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    scene.camera.data.lens = 85
    scene.frame_set(31)
    with bpy.data.libraries.load(str(source), link=link) as (_, data):
        data.objects = ["Cube"]
    scene.collection.objects.link(data.objects[0])
    return scene

build(True)
with case.assertRaisesRegex(ValueError, "linked data"):
    save_portrait(portrait, views)
case.assertFalse(portrait.exists())
scene = build(False)
scene.timeline_markers.new("Keep")
with case.assertRaisesRegex(ValueError, "marker"):
    save_portrait(portrait, views)
scene.timeline_markers.clear()
with case.assertRaisesRegex(ValueError, "view"):
    save_portrait(portrait, [])
case.assertEqual(save_portrait(portrait, iter(views)), portrait)
with case.assertRaises(FileExistsError):
    save_portrait(portrait, views)
bpy.ops.wm.read_factory_settings(use_empty=True)
source.rename(root / "hidden.blend")
texture.rename(root / "hidden.png")
bpy.ops.wm.open_mainfile(filepath=str(portrait), load_ui=False, use_scripts=False)
reopened = bpy.context.scene
case.assertIn("Cube", reopened.objects)
case.assertFalse(any(lib.users_id for lib in bpy.data.libraries))
case.assertTrue(bpy.data.images["paint.png"].packed_file)
case.assertEqual((reopened.frame_start, reopened.frame_end), (31, 32))
case.assertEqual(len(reopened.timeline_markers), 2)
for i, (name, location, angles) in enumerate(views):
    reopened.frame_set(31 + i)
    case.assertEqual(reopened.camera.name, f"{i + 1:02d} {name}")
    case.assertEqual(reopened.camera.data.lens, 85)
    case.assertEqual(tuple(reopened.camera.location), location)
    for x, y in zip(reopened.camera.rotation_euler, angles):
        case.assertAlmostEqual(x, y, places=5)
"""
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [
                    shutil.which("blender"),
                    "-b",
                    "--factory-startup",
                    "--disable-autoexec",
                    "--python-exit-code",
                    "1",
                    "--python-expr",
                    script,
                    "--",
                    str(Path(tmp).resolve()),
                ],
                cwd=Path(__file__).resolve().parents[2],
                capture_output=True,
                text=True,
                timeout=90,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
