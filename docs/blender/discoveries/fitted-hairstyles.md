# Try a short cut on a fitted character

A short cut can still catch a collar. One ringlet cleared at the root and crossed
the cloth farther along the curve for an entire turn. Measure the shoulder at
each pose in head space, then roll low tips up the skull before sweeping the locks.
Leave the roots where they were and keep the lift of each point above the scalp.

## Make the first copy

Start with a fresh fitted `ClayPerson` in a Blender scene. Read the
[scalp requirements](painted-scalp.md) and [facial controls](facial-hair.md).
The [experimental builder](../../../lib/blender/hairstyles.py) removes the original
hair and brows. It changes the rest mesh, shape keys, weights and materials in
memory. Use a copy and discard it after a failed fit. Keep the clothing in the
body mesh and keep vertex order intact throughout the shot.

Key the action first. For a turn from frames 31 to 78 inclusive, run this inside
Blender with `lib/blender` on the Python path.

```python
from hairstyles import fit

result = fit(person, "curly", first=31, last=78, seed=27, soften=True)
print([piece.name for piece in result.objects])
```

Omit both frames to measure a still at the current time. Use the actual frame
range of a shot. The measurement keeps upper body positions for each frame in
memory. `soften=True` first smooths the [join between the neck and collar](character-fit.md#check-the-seam-when-the-head-turns).
Check the weights and action again after smoothing. The builder leaves the
playhead at its original frame and fraction of a frame.

## Repeat with the same settings

Make a fresh copy for each cut. Keep the seed, action, lens and lights fixed.
The options below share the [same hairline](hairline.md).

| Style | What to inspect |
| --- | --- |
| `short` | One side part. Look for slits where the sweep turns at the crown. |
| `curly` | Loose ringlets. Check the lowest curl in both profiles as the head turns. |
| `coils` | Denser spirals with varied tilt and phase. Check for rows of open rings. |
| `buzz` | 11,600 short tapered hairs. The base length ranges from 3 to 8 mm and falls towards the edge. |
| `none` | Bare scalp with new brows. The original model still needs distinct hair to remove. |

Use `facial="beard"`, `"moustache"` or `"stubble"` with a cut. As a style by
itself each leaves the scalp bare. Use `bold=True` for thicker brows or
`"brows"` for thicker brows alone. `colour=(0.22, 0.13, 0.09)` sets the base
hair colour in sRGB fractions. A fine finish (`fine=True`) adds strands along
the larger locks and makes the brows from narrow curved strips. The buzz cut
already uses individual fibres. There, only the brows change.

Check the front, each cheek, both profiles and the back. Review the moving shot
too. The collar measurement covers the fitted body on the sampled poses. It
does not check a separate garment, loose accessories or contact between hairs.
Redo the fit if the motion, frame rate or clothes change.

## Measure against the moving face

Four cuts on three fitted characters gave 12 turns at 24 frames per second.
The head turned 32 degrees each way over 48 frames. With the same settings on
each character and the collar option on, the tests found no intersections of the
hair meshes with the detected rear collar. The largest brow attachment error
was under 0.0011 mm. This measures the motion of the roots relative to their
skin triangles. Review the appearance separately.

When comparing two builds, use the same local axes for the brow movement. An
earlier version moved lifted brows backwards along the model's Y axis. Moving
them along the fitted head's depth axis changed the projected width of one
buzz cut by up to 0.10 pixel at 640 pixels across. The hair count and weight
totals stayed the same. Repeating the test with just the old brow direction
restored the earlier measurements on all three. Check the brows before tracing
a change in framing to the fibres.
