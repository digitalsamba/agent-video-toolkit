# Will this Cycles shot shimmer?

A clip can pass a freeze check and look good on a contact sheet, and still
shimmer when it plays. Fur, leaves, reeds and water are where it shows. Two
different things cause it, and each has its own small test.

## Test 1: the noise in one frame

Draw one frame twice and change only the seed. Nothing in the scene has moved,
so whatever differs between the two pictures is noise. In a clip that noise
changes wherever the subject, the light or the camera moves, and everywhere if
Animate Seed is on. The test shows how much noise there is and where. It does not
show how the clip will play.

Save the scene first. Run this in Blender's text editor and do not save
afterwards, because it changes the seed and the output settings.

```python
import bpy
scene = bpy.context.scene
scene.frame_set(140)
scene.render.image_settings.media_type = "IMAGE"
scene.render.image_settings.file_format = "PNG"
for seed in (1, 2):
    scene.cycles.seed = seed
    scene.render.filepath = f"//seed-{seed}.png"
    bpy.ops.render.render(write_still=True)
```

The pictures are beside the `.blend`. Run this in that folder. It needs OpenCV
(`uv sync --extra vision`). The size is for a 16:9 shot, so swap it for a tall one.

```python
import cv2, numpy as np
a, b = (cv2.resize(cv2.imread(f"seed-{s}.png"), (960, 540), interpolation=cv2.INTER_AREA).astype(np.float32) for s in (1, 2))
difference = np.abs(a - b).mean(2)
print("mean", difference.mean(), "99th percentile", np.percentile(difference, 99))
cv2.imwrite("noise-times-8.png", np.clip(difference * 8, 0, 255).astype(np.uint8))
```

Look at the picture as well as the number.

### What we measured

A furred animal standing in a lake with leafy trees behind, Blender 5.3, denoiser
on. Pairs of stills, levels out of 255, compared at 960 by 540. The fur column is
the mean of a fixed box round the animal.

| Setting | Whole frame | Round the fur |
|---|---|---|
| Draft, 960 wide, 24 samples | 2.57 | 3.81 |
| 1920 wide, 64 samples | 0.83 | 2.23 |
| 1920 wide, 256 samples | 0.51 | 1.47 |
| 1920 wide, 64 samples, after the light and hair changes | 0.67 | 1.25 |
| 1920 wide, 256 samples, after the light and hair changes | 0.41 | 0.80 |

Part of the step from the draft comes from size: four pixels of the larger picture
are averaged into one.

- **More samples.** The denoiser makes each frame look clean by itself. It does
  not make two frames agree.
- **A larger, weaker light.** A small bright lamp behind the fur left one patch
  that still sparkled at 256 samples.
- **Thicker, duller hairs.** Fewer strands, a wider root (about 3 mm to 5 mm),
  higher roughness, and less light passing through them (0.35 to 0.10).

The light and hair changes were made together, so we don't know how much each did.

## Test 2: movement that is too fast

The noise was reduced and the water still flickered. Test 1 could not show it,
because the cause was the movement itself. Noise that changes between frames shows
in this test too, so run Test 1 first. Draw nine frames in a row as PNGs, here
`f0071.png` to `f0079.png`, and run this in their folder. For each
frame, take its difference from the average of the one before and the one after.
Steady movement mostly cancels. What goes one way and then back stays.

```python
import cv2, numpy as np
frames = [cv2.imread(f"f{n:04d}.png").astype(np.float32).mean(2) for n in range(71, 80)]
flicker = np.mean([np.abs(frames[i] - (frames[i - 1] + frames[i + 1]) / 2) for i in range(1, len(frames) - 1)], 0)
cv2.imwrite("flicker-times-8.png", np.clip(flicker * 8, 0, 255).astype(np.uint8))
```

The picture was brightest on the rings made by falling drops and on the edges of
the reflection they crossed. The rings were a sine wave with a crest every 10.5 cm
moving at 0.55 m a second, so each point on the water went up and down about five
times a second. With crests 21 cm apart at 0.26 m a second that is a little over
once a second.

Spacing, speed and the number of drops changed together. In a fixed box round the
animal's legs the flicker went from 6.0 to 2.3 levels out of 255. The first figure
is from a 1920 wide clip at 256 samples and the second from a 960 wide draft at
128, both compared at 960 by 540, so this is not a clean measure of the gain.

Work out the rate before drawing: speed divided by the distance between crests is
how many times a second the water moves. Anything that really does move fast, such as
swinging antlers, is bright in this picture too and is not a fault.

## Showing a draft

A 24 sample draft enlarged to full size shows noise that the final picture will
not have. Raise the samples, or say that the draft will shimmer.

This is one scene, so compare your own shot before and after a change. For a light
whose shadow changes on every frame in Eevee see [building sets](../sets.md). For
checking a finished movie see [which frames the flicker check read](flicker-input.md).
