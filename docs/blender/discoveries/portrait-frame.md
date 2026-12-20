# Keep the same framing across a portrait comparison

If the camera moves back for a tall bun, the face gets smaller too. Fit the camera
once for the original, the bare scalp and all the replacements. Keep the target,
lens, rotations and distance fixed as you switch versions. The slider can then
cross the eyes without the eyes changing position.

## Choose the points and views

Use the evaluated world coordinates in each version. Include the chin, ears, the
old hair patch and the tips of every new lock. For a moving comparison include
the poses you plan to show. A selection of poses only bounds those samples.
Leave out objects that can leave the frame, such as a shoulder in a close-up.
If you use [collection instances](portrait-cast.md), apply the instance matrix
as well as the object's evaluated world matrix.

Pick one target. The midpoint between the minimum and maximum along each world
axis is a useful starting place. Move the target for composition before fitting
the distance. Use a perspective camera without a parent, constraints or scale.
The projection needs the actual delivery dimensions and pixel aspect.

```python
import bpy
import numpy as np
from mathutils import Matrix, Vector
from lib.blender.portrait_frame import common_distance

# points is an N by 3 NumPy array with the combined world coordinates.
target = 0.5 * (points.min(axis=0) + points.max(axis=0))
directions = [(0, -1, 0.08), (1, -1, 0.1), (1, 0, 0.08), (0, 1, 0.08)]
rotations = [np.asarray((-Vector(v)).to_track_quat("-Z", "Y").to_matrix()) for v in directions]
scene = bpy.context.scene
camera = scene.camera
render = scene.render
graph = bpy.context.evaluated_depsgraph_get()
projection = camera.calc_matrix_camera(
    graph, x=render.resolution_x, y=render.resolution_y,
    scale_x=render.pixel_aspect_x, scale_y=render.pixel_aspect_y,
)
clip = camera.data.clip_start, camera.data.clip_end
distance = common_distance(points, target, rotations, projection, clip=clip, margin=0.045)
for rotation in rotations:
    pose = Matrix(rotation.tolist()).to_4x4()
    pose.translation = Vector(target + rotation[:, 2] * distance)
    camera.matrix_world = pose
    bpy.context.view_layer.update()
    # Check and save this view of each version before moving to the next.
```

[The solver](../../../lib/blender/portrait_frame.py) uses a fraction of the full
image width on the left and right and of the full height at the top and bottom.
An edge close to the camera needs more room than the same edge near the back.
In camera axes with the origin at the target, a point at height `y` and depth
coordinate `z` has projected height `p11 * y / (distance - z) - p12` for a
standard Blender lens. Both signs of the height and both sides of the width
give a minimum distance. Keep the largest across all points and views. Check
the near and far planes for every view and for the target. An extreme shift
can put the target outside the requested margins at every distance.

## Check the registration

Project the points again using the actual camera matrices after placement.
Allow for Blender's precision. Leave a small reserve inside the clipping range
and round a minimum distance up only if the far plane still clears the set.
Look for occlusion, including the wall behind the camera when turning all the
way around a one-sided set. The bounds cover the points supplied. Hair width
from a shader, motion blur, cropping and lens effects can extend beyond them.

Compare fixed facial landmarks on both sides of the split at the same pose.
Keep lighting, seed and colour management unchanged. If a fitting step changed
the neck weights, use the same weights throughout. For a view of the old hair
on that rig, restore every original vertex and shape key after fitting. Verify
the restored arrays before rendering. Label a mask as the selected area.
Smoothing the seam can also change the surrounding points.

A check in Blender 5.3 used three figures, six angles and between 439,782
and 820,310 world points per figure. For each of the three figures the smallest
margin over all angles was within 0.000001 of 0.045 at 768 by 768, 1920 by
1080 and 1080 by 1920. At square resolution the rounded field sizes reproduced
all 18 camera matrices from an independent fit. The 777, 1,583 and 658 selected
points near the eyes and mouth kept their world positions across versions at
the reference pose. To exercise the geometry without a Blender installation,
run `python -m unittest discover -s tests/python -p test_blender_portrait_frame.py`.
