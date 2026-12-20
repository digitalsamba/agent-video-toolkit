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

## Turn a portrait freely

A ponytail ran out of the side of a viewer that had room for the head from
the front. In the same viewer a moustache on its own occupied only a few
pixels. A fixed list of camera angles cannot bound every view the reader
can choose. A point can cross a frame edge during a turn even when
both end views fit.

Use `common_distance` for known views. For a free orbit, replace the call
in the example above with the following.

```python
from lib.blender.portrait_frame import orbit_distance

distance = orbit_distance(points, target, projection, clip=clip, margin=0.045)
```

At the fitted distance you can rotate the camera about the same target
without changing the distance as you drag. Include the whole portrait
area you want to keep. To inspect just the hair, collect the vertices of
the visible pieces again, move the target to the middle of those bounds
and refit. Reset any manual pan or zoom when the target changes. To reveal
the bare scalp, use the same camera as the complete head and keep the
replacement skin colour. In one test hiding the locks also removed that
colour and revealed parts of the old painted hair.

The most distant point from the target traces a sphere of radius `r`.
For a frame edge the lower bound on distance is a dot product of the
point in camera coordinates and a vector `(slope_x, slope_y, 1)`. The
largest possible value is `r` times the length of that vector. Use the
largest of the four results and leave room for the near and far planes
at both ends of a diameter. This includes rolled views. The extra space
can be substantial for a portrait with a limited turn. A fresh crop,
another aspect ratio, a zoom or a different lens can all change the bounds.

For a simple check, use a projection with both focal coefficients equal to
two, zero shift and zero margin. Put one point one unit to the right of
the target. A front view and a side view both fit at distance two with
ample clipping range. A rotation between them takes the point out of frame.
The whole orbit needs a distance of at least the square root of five.

A check with three different heads covered 48 portraits and 45 separate
hair pieces or groups. Each had 216 views from 36 compass points and six
elevations. Projecting the vertices of each convex hull through independent
camera matrices gave at least 4.54% clearance for the selected face and
hair points together, and 7.42% for the isolated pieces. The test excluded
shoulders and let the viewer crop in after the initial fit.
