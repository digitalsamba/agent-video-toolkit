# Put several animated portraits in one shot

Use [append_portrait](../../../lib/blender/portrait_cast.py) for a disposable Blender 5.3
set. Start with one trusted, self-contained rig per file, with matching frame rates.
Pack its textures. Include all the rig controls and any hair that moves with the face.
Remove the scenery and any spare objects first. The helper brings in every object
except lights and cameras, even objects outside the active view layer.

```python
from math import radians
from lib.blender.portrait_cast import append_portrait, placement

left = append_portrait("speaker.blend", "Speaker")
right = append_portrait("listener.blend", "Listener", delay=2.5)
left.handle.matrix_world = placement((0, -0.10, 1.7), (-0.6, 0, 1.6), yaw=radians(12))
right.handle.matrix_world = placement((0, -0.09, 1.5), (0.6, 0.1, 1.6), yaw=radians(-12))
```

The two triples in each placement are a landmark in the source file and its mark on
the new set. Use world coordinates from one reference pose. A point between the eyes
works for portraits. For a full figure on the ground, use the bottom of the feet. To
match head sizes, set `scale` to the desired width divided by the measured width.

## Keep the rig together

- Save an independent list of the source object names. Blender replaced the names in
  the list assigned to `loaded.objects` with object references. A lookup by the old
  name then failed. The returned `objects` map keeps the names from the file even when
  Blender adds a suffix to the second rig.
- Keep the appended objects in a collection outside the scene tree. Put one instance
  of that collection in the shot. Translating this handle leaves the original
  parenting, rig constraints and local shape drivers intact. Linking the collection to
  the scene too draws the character twice.
- Delay only the new actions. A material shared by two meshes or an action with more
  than one slot must move once. Shift the handles as well as the keys. Test a pose
  between keys with free handles. The delay uses source frames and can be fractional.
  Limit it to directly keyed motion and expressions driven by the pose. Bake other
  animation first. NLA, curve modifiers, sampled curves, simulations, timed materials
  and drivers that read the clock are outside this method. The helper rejects several
  of these cases. It cannot infer the timing dependencies of an arbitrary rig.
- For a reverse view on a one-sided set, turn the figures on their marks. Carrying
  the camera around them put it behind the wall in the first test.

## Check the shot

At a fractional time use `scene.frame_set(int(t), subframe=t-int(t))` for positive
`t`. Project evaluated vertices with the camera projection, inverse camera world
matrix, instance world matrix and evaluated object world matrix, in that order.
Divide by the homogeneous coordinate. Measure the bun, loose tips and lettering as
well as the face. Keep intentional detail crops separate from the wide shot.

For a cut between two treatments of the same rig, keep one performance clock across
the cut. Record the source time of each person after its offset. A viewer can then
pause the finished film and open the nearest comparison pose, even in slow motion.

In a three-person check, the neck angles agreed with the original readings to within
0.005 degrees at all 48 samples per figure, before and after reopening the combined
file. The reference readings were rounded to two decimal places. The test included
a fractional delay. This measures timing and placement. It says nothing about hair
collisions or the quality of the acting. Run the independent regression with
`python -m unittest discover -s tests/python -p test_blender_portrait_cast.py` with
Blender on PATH.
