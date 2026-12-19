# One hairline for several cuts

Choose the edge of the hair once, on the fitted skin. Use it for the colour at
the roots, the fine hairs in front and the thicker locks behind. A straight
boundary painted up to the edge of a smooth shell can look like a hat.

## Sample the surface

Start with [a fitted scalp](painted-scalp.md) on a copy of the character.
Use its `Head`, the result of `reshape` and the same triangle indices.
[The hairline helper](../../../lib/blender/hairline.py) uses Blender's mesh
queries in memory. It returns arrays and leaves the scene alone.

```python
import numpy as np
from hairline import Hairline, crop, wisps

line = Hairline(head, result, triangles, seed=27)
a = np.linspace(-np.pi, np.pi, 360, endpoint=False)
edge = line.points(a, line.line(a))
tinted = line.tint()
small = wisps(line)
```

The azimuth starts at the forehead and increases towards positive X. Angles
are in radians. The profile rises over each ear, dips at the temples and
continues across the seam at the nape. Rays from the estimated skull centre
find the actual depth. A ray low at the back may hit a shoulder. Use the
last scalp depth above that hit when placing the small hairs along the rim.
If a high obstruction covers the scalp, stop and inspect the fit.

- `line.line(a)` returns the elevation of the edge. `line.points(a, b, lift=0.001)`
  returns points in rest space, lifted one millimetre along the ray.
- `line.roots(500)` samples directions in solid angle with a thinning edge.
  The three arrays give the azimuth, elevation and signed angle above the edge.
  `line.edge_roots(500)` instead returns two angles per root in a narrow band
  along the edge. The generator is seeded. Keep the order of the calls fixed.
- `line.tint()` returns a new fit. Apply its tint and opacity to the body
  material as in the scalp guide. The colour fades over about 11 mm. For a bob,
  use `draped=True` to keep colour above the turned edge at the nape. Otherwise
  a pale line can show below the cut. For a scarf use `temples=True` in both
  `tint` and `wisps`.
- `wisps(line)` returns staggered, tapered guides for the edge. For a buzz cut
  use `crop(line)` with `line.tint(shade=0.89, amount=0.94)`. Each set contains
  `points` and `colours` of shape (hairs, points, 3) and `radii` of shape
  (hairs, points). Rest positions and radii are in metres. Colours are sRGB
  fractions. Use the body's rest transform to move the guides into head space.
  Convert colour to linear when assigning it to a shader.

## Build out from the edge

These are construction notes from comparing the same settings on three
painted characters. The helper supplies the hairline and short guides. The
longer cuts need additional curves.

| Cut | Construction | Failure to check |
| --- | --- | --- |
| Short | Lead one sweep from the part to the tips. Leave small variations along the part. | Two overlapping sweeps left slits. Turning the tips still left crossings. |
| Fringe | Start the side sections farther back and let the centre span the forehead. | Bringing both side sections forward left a small rectangle in the middle. |
| Loose curls | Make smaller curls at the rim. Keep the axes close to the skin. | Tilting the larger spirals upright exposed loops at both temples. |
| Tight coils | Pack small spirals more closely. Vary their tilt, phase and direction. | Coils seen end on can read as rows of rings. |
| Ponytail, bun and braid | Comb from the edge towards a band. Wind a bun round it or take three guides alternately over and under. Move the lower band with the braid. | Watch both ties when the head reverses. Weight the bend below the upper one. |
| Waves and bob | Keep an inner layer behind the hanging guides. Measure the shoulder at each height through the turn. Roll the shorter ends in. | A fixed gap at the highest shoulder left daylight over the lower one. A loose wave can still leave a small gap in profile. |
| Headscarf | Keep a strip of hair inside the opening. Gather folds into the knot and attach the knot to a measured point on the cloth. | A knot attached to a smooth cap looked detached in profile. The tested wrap stops above the ears. |

For a solid lock, take a tangent at each station, cross it with an up direction
and normalise. If the directions are nearly parallel, use the coordinate axis
least aligned with the tangent. Flip the cross section when consecutive axes
point in opposite directions. Sweep a tapered ellipse and close both ends.
A finer finish can use the same path with more narrow strands over a solid
core. This still reads as sculpted hair. Compare both finishes under one light.

## Check the whole curve

One low curl hit a raised collar in every frame even though its root was clear.
Measure the cloth under the full length of the curve and roll the low part up
over it. Inspect the front, each cheek, both profiles and the back. Then check
the turn with the eyes leading the head. Include the lifted brow under the fringe
and the frames after a change of direction. Repeat after changing the action,
the collar or the fit.
