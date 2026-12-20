# Keep fine hair visible as the camera stops

A bright point on a dark braid can look like a hole in the mesh. Rotate
the lamp. If the point follows the light, inspect the normals before
filling the gap. A whole side of a swept strand can fit inside a pixel.
The sampled normal can swing from one side of the strand to the other
after a tiny camera move.

## Group the normals before lighting

Use this in a WebGL 2 viewer where you control the materials. In one
study, only fine fibres changed their normals for lighting. Each fibre
could borrow a direction from a nearby fibre or a broader lock. Skin,
clothing and the metal ties kept their own lighting.

Store the material number divided by eight in a spare channel of a
linear RGBA8 texture named `ink`. Round it on read. Use 5 for locks
and 6 for fibres. Store the unit normal in view space as `n * 0.5 + 0.5`
in the RGB channels of `normal`. Use nearest sampling and clamp to the
edge on these two textures and `depth`. Use a single texture level. Reconstruct the view position
with your projection in `xyz(uv, depthValue)`. Express its components
in skull half widths. In one test an absolute depth difference of
0.007 kept the full weight and 0.050 dropped it to zero. A difference
in the stored depth buffer value would depend on the camera distance.

The following fragment shader helper takes the current view position
`p`, the unit direction to the viewer and the unit normal facing the
viewer. Use high precision for floats and samplers, the pixel centre `uv` and an integer uniform
`quality`. Set it to zero while dragging or playing and one at rest.
Only call the helper for a fibre.

```glsl
vec3 fibre(vec3 p, vec3 viewer, vec3 n) {
    vec2 pixel = 1.0 / vec2(textureSize(normal, 0));
    const vec2 taps[8] = vec2[](
        vec2(1,0), vec2(-1,0), vec2(0,1), vec2(0,-1),
        vec2(-1,1), vec2(1,1), vec2(-1,-1), vec2(1,-1)
    );
    vec3 sum = n;
    int count = quality == 0 ? 4 : 8;
    for (int i = 0; i < count; ++i) {
        vec2 at = uv + pixel * taps[i];
        int kind = int(floor(textureLod(ink, at, 0.0).a * 8.0 + 0.5));
        if (kind != 6 && kind != 5) continue;
        float dz = abs(xyz(at, textureLod(depth, at, 0.0).r).z - p.z);
        vec3 nn = normalize(textureLod(normal, at, 0.0).xyz * 2.0 - 1.0);
        if (dot(nn, viewer) < 0.0) nn = -nn;
        float weight = (1.0 - smoothstep(0.007, 0.050, dz)) * (kind == 5 ? 1.5 : 1.0);
        sum += nn * weight;
    }
    if (dot(sum, sum) < 1e-8) return n;
    return normalize(mix(n, normalize(sum), 0.84));
}
```

The weights are starting values. Two unrelated locks can still be
close in depth. Check crossings with a moving lamp. With separate
transparent brow strips, calculate their screen coordinate from the
fragment position. In one shader that coordinate was only available
to the opaque pass. Check the opaque depth before blending the brows.

## Sample the shape at rest

While playing, draw once at the centre. On pause, draw four times with
the following offsets in pixels. Add `2.0 * offset / size * gl_Position.w`
to `gl_Position.xy` after projection. Use the actual buffer dimensions
for `size` and the same offset for every piece, including the brows.

```js
const offsets = [[-0.375,-0.125], [0.125,-0.375], [0.375,0.125], [-0.125,0.375]];
```

Clear the colour and depth for each sample. Save each complete opaque
picture, including the background, and average the four RGB values.
A viewer that keeps all four RGBA8 pictures needs another 16 bytes per
pixel and draws the scene four times. Reuse the buffers until the size
changes. A transparent [PNG export](portrait-frame.md) needs the alpha
as well. The clay viewer uses the offsets on export. It has no fibre
material or separate normal treatment.

## Check the surface and the silhouette separately

Three heads with braids each supplied three poses with different view
and light angles. Render a reference with the original shader at 1,664
pixels square and average blocks of four by four. In the 416 pixel
square original, select every visible fibre sample by material number.
Keep this same mask for every comparison. The table gives the mean
absolute RGB difference on a scale of 255, with equal weight for each
of the nine views. The last column changes only the reference, raising
values to a power of 2.2 before averaging and undoing it afterwards.

| Treatment | Display average | Approximate linear light average |
| --- | ---: | ---: |
| Single sample | 20.41 | 21.56 |
| Group normals | 14.76 | 16.06 |
| Average lit neighbours instead | 8.93 | 10.23 |
| Group normals and draw four times | 9.75 | 10.98 |

The normal treatment changed none of the 1,406,400 pixels outside the
151,104 fibre samples. Four draws also change coverage along other
edges. Check those edges separately. The reference measures agreement
with a denser render. It cannot establish how the hair looks in motion.

A three by three average of lit hair pixels gave the smallest error.
It used the same material gate and a depth fade between 0.008 and 0.060.
In [blind pairs](blind-comparison.md) one AI reviewer preferred
the single sample with grouped normals on two heads. The white crown
looked mottled and strands ran together at a dark tie with the average.
In a separate comparison the same reviewer preferred four draws over
one on all three heads with grouped normals. Both rounds used crops of
the crown and tie at display size. Inspect the result on your own
material before paying for the extra passes.
