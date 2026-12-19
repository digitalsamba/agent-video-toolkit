"""Run the pose fits in factory Blender, including an independent projection check."""

from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class PoseFitTests(unittest.TestCase):
    def run_pose(self, script):
        prelude = """
import bpy
import sys
import unittest
from mathutils import Matrix, Vector
sys.path.insert(0, "lib/blender")
from pose_fit import contact_matrix, lift_needed, fit_elbow, floor_hits
case = unittest.TestCase()
"""
        result = subprocess.run(
            ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
             "--python-exit-code", "1", "--python-expr", prelude + script],
            cwd=Path(__file__).resolve().parents[2], timeout=90, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_follow_rotated_socket(self):
        self.run_pose("""
hand = bpy.context.object
socket = Matrix.Translation((.3, .1, -.2)) @ Matrix.Rotation(.2, 4, 'X')
for angle in (0, .8, 1.6):
    goal = Matrix.Translation((1, 2, angle)) @ Matrix.Rotation(angle, 4, 'Z')
    hand.matrix_world = contact_matrix(goal, socket)
    bpy.context.view_layer.update()
    world = hand.matrix_world @ socket
    for a, b in zip(world, goal):
        case.assertLess((a - b).length, 1e-5)
for bad in (Matrix.Scale(2, 4), Matrix.Scale(-1, 4), Matrix.Shear('XY', 4, (.1, 0)),
            Matrix.Identity(3), Matrix.Translation((float('nan'), 0, 0))):
    case.assertRaises(ValueError, contact_matrix, bad, socket)
    case.assertRaises(ValueError, contact_matrix, goal, bad)
""")

    def test_signed_bend(self):
        self.run_pose("""
for sign in (-1, 1):
    e = fit_elbow((2, 1, 1), (2, 1, 6), (2, sign + 1, 3), 3, 4)
    case.assertGreater((e.y - 1) * sign, 0)
    case.assertAlmostEqual((e - Vector((2, 1, 1))).length, 3, places=5)
    case.assertAlmostEqual((e - Vector((2, 1, 6))).length, 4, places=5)
for dist in (0, .9, 7.1):
    case.assertRaises(ValueError, fit_elbow, (0,0,0), (0,0,dist), (1,0,0), 3, 4)
case.assertRaises(ValueError, fit_elbow, (0,0,0), (0,0,5), (0,0,2), 3, 4)
case.assertRaises(ValueError, fit_elbow, (0,0,0), (0,0,5), (1,0,2), -3, 4)
""")

    def test_band_lift(self):
        self.run_pose("""
a, b = [(0,2,1), (0,4,0)], [(0,3,7), (0,8,1)]
case.assertAlmostEqual(lift_needed(a, b, (0,3,0), .25), 1.25)
case.assertEqual(lift_needed(b, [(0,10,1)], (0,1,0)), 0)
case.assertRaises(ValueError, lift_needed, [], b)
case.assertRaises(ValueError, lift_needed, a, b, (0,0,0))
case.assertRaises(ValueError, lift_needed, a, b, gap=-1)
""")

    def test_bottom_corners(self):
        self.run_pose("""
from bpy_extras.object_utils import world_to_camera_view
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 360, 640
cam = scene.camera
cam.location = (1, 2, 5)
cam.rotation_euler = (.35, .1, -.27)
cam.data.shift_x = .14
cam.data.shift_y = -.04
bpy.context.view_layer.update()
for kind in ('PERSP', 'ORTHO'):
    cam.data.type = kind
    for x, p in enumerate(floor_hits(cam, scene, .4)):
        uv = world_to_camera_view(scene, cam, p)
        case.assertAlmostEqual(uv.x, x, places=5)
        case.assertAlmostEqual(uv.y, 0, places=5)
        case.assertAlmostEqual(p.z, .4, places=5)
    case.assertRaises(ValueError, floor_hits, cam, scene, -10000)
scene.render.use_border = True
case.assertRaises(ValueError, floor_hits, cam, scene)
""")
