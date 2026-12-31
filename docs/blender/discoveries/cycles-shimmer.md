# Will this Cycles shot shimmer?

A clip can pass a freeze check and look good on a contact sheet, and still
shimmer when it plays. Fur, leaves, reeds and water are where it shows. Find out
with two pictures before you draw the shot.

Draw one frame twice and change only `scene.cycles.seed`. Nothing in the scene
has moved, so whatever differs between the two pictures is noise. In the clip it
changes on every frame, and people see shimmer.

```python
import bpy
scene = bpy.context.scene
scene.frame_set(140)
for seed in (1, 2):
    scene.cycles.seed = seed
    scene.render.filepath = f"//seed-{seed}.png"
    bpy.ops.render.render(write_still=True)
```

```python
import cv2, numpy as np
a, b = (cv2.resize(cv2.imread(f"seed-{s}.png"), (960, 540), interpolation=cv2.INTER_AREA).astype(np.float32) for s in (1, 2))
difference = np.abs(a - b).mean(2)
print("mean", difference.mean(), "99th percentile", np.percentile(difference, 99))
cv2.imwrite("noise-times-8.png", np.clip(difference * 8, 0, 255).astype(np.uint8))
```

Look at the picture as well as the number. It shows where the noise is.

## What we measured

A furred animal standing in a lake with leafy trees behind, Blender 5.3, denoiser
on. Levels out of 255, both pictures reduced to 960 by 540 first.

| Setting | Whole frame | On the fur |
|---|---|---|
| Draft, 960 wide, 24 samples | 2.57 | 3.81 |
| 1920 wide, 64 samples | 0.83 | 2.23 |
| 1920 wide, 256 samples | 0.51 | 1.47 |
| 64 samples after the changes below | 0.67 | 1.25 |
| 256 samples after the changes below | 0.41 | 0.80 |

The owner saw the shimmer in the draft. In a second, less busy scene drawn at 64
samples nobody reported any. This is one scene, so treat the numbers as a guide
and compare your own shot before and after a change.

## What helped

- **More samples.** The denoiser makes each frame look clean by itself. It does
  not make two frames agree.
- **A larger, weaker light.** A small bright lamp behind the fur left one patch
  that still sparkled at 256 samples.
- **Thicker, duller hairs.** Fewer strands, a wider root (3 mm to 5 mm), higher
  roughness, and less light passing through them (0.35 to 0.10).

These three fur and light changes were made together, so we don't know how much
each one did.

## Showing a draft

Draw fur and foliage drafts at 96 samples or more, or say that the draft will
shimmer. A 24 sample draft enlarged to full size shows noise that the final
picture will not have, and hides whether the final will have its own.

This is separate from a light whose shadow changes on every frame in Eevee. For
that see [building sets](../sets.md), and for checking a finished movie see
[which frames the flicker check read](flicker-input.md).
