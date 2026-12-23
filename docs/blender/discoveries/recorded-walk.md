# A recorded walk on a fitted character

23 December 2026. Blender 5.3 on a laptop. No GPU rental.

Played at full speed, the walk in [the cloaked walker](../../unreal/discoveries/cloaked-walker.md) looked stunted.
Every check on it had passed: the feet were planted, nothing jumped, the bones matched. None of them asked whether the
walk was a natural one. Measured the same way as a recorded person, the fault was plain.

| Measured on the skeleton | Our walk verb, as filmed | Recorded walk on the same body |
|--------------------------|--------------------------|--------------------------------|
| Steps a second | 3.0 | 1.7 |
| Speed, on a 0.66 m leg | 1.49 m/s | 0.74 m/s |
| Straightest the knee gets | bent 24 degrees | straight |
| Hips rise and fall, share of the leg | 10% | 5% |
| Arm swing | 46 degrees | 21 to 24 degrees |

Side by side at full and half speed, the recording was the clear choice.

## Why the walk verb scurried

The shot gave `walk` 230 frames. It ended in a turn of more than 30 degrees, and a turn took a fixed 30% of the time,
69 frames for two steps. The walk had to fit in the rest. The character then stood turning slowly at the end.

A right angle turn now takes a second and a half at most. The first cap was half that. It passed the new test, but two
older tests that walk a character with a cup failed: the quick spin threw a hand 4 cm into the body. A shot that was
already fine keeps its timing with the longer cap. Each entry of `walks` in `checks.json` also has `steps_s`, the
usual steps a second of the walk itself, leaving out its turns. A stroll is 1.4 to 2. Near 3 it is a scurry. The bent
knee is not fixed: the verb keeps the knee soft all through a step, so use a recording when the legs are in view and
the walk has to pass for a person's.

## The recording

[100STYLE](https://zenodo.org/records/8127870) by Ian Mason is CC BY 4.0, so it can go in a published film with a
credit. The zip is 1.5 GB, but the server answers range requests, so Python's `zipfile` over a small reader fetched
the single 5.5 MB walk needed. Its terms were read on the Zenodo record. The CMU library's site did not answer, so its
terms were not checked. LaFAN1 is licensed for non-commercial use without derivatives, which rules it out here.

The room was about 3 by 4 metres. The actor walks in circles, and
the straight stretches found were four seconds at most.
`lib/blender/recorded_walk.py` makes a long walk out of it:

1. `read_bvh` reads the joints into metres with Z up, facing -Y.
2. `strides` cuts the clip at each forward reach of one foot, keeps the straightest and takes the steady bend out.
   Nine of 78 strides were used, so no two steps repeat.
3. `join` lays them end to end. The difference at each join fades out over 30 frames, half a second at 60 fps.
4. `fit` scales the path by the leg, and the timing by its square root. Shorter legs step sooner.
5. `plant` holds the ball of each planted foot in place, rests the lowest point of the shoe on the floor and lifts the
   other foot clear. The foot still turns, so its heel and toe slide a little as it rolls.

It needs numpy only. Turning the character's own bones by the result was done in a private script: the pelvis, chest
and head drive the rig's controls, the feet drive its leg IK, and the arms are turned directly by the direction of
each recorded bone. `ground.settle` then puts the walk on uneven ground.

## What went wrong, and the fix

- **The toe scraped on every step.** A guessed outline of the shoe left the swinging foot sliding along the ground at
  up to 112 mm a frame. Reading the sole from the mesh, and asking for 3 cm of clearance, brought the worst to 18 mm.
- **The head hung.** The actor looked at the floor, 22 degrees down. Take the average pitch out and put back what the
  scene wants. The nods between steps stay.
- **An invented stop would have shown.** The same actor's transition clip has a real one: the left foot plants ahead
  and the right comes to rest on its toes. Look for a moment when the hips are nearly still and one foot is flat.
- **A stop beside a thing needs no turn.** Turning the whole body to face what a hand will touch cost two more steps.
  Stopping a little sooner put it within reach with the chest turned 20 degrees.

## Results

| Check | Measured |
|-------|----------|
| Sole on the ground | median slide 0.6 mm a frame, 9.7 mm at the 95th percentile, 20 mm at worst as the foot rolls onto its toe |
| Deepest the shoe goes into the ground | 14 mm, against 15 mm before |
| Sharpest change in a joint's motion, 99th percentile | 16 mm, against 69 mm before |
| Cloak, same settings, frames where cloth is inside the body | 3 of 357, against 112 |
| Build of the walk | 7 to 10 s |
| Cloth simulation | 85 s |

The cloak behaved far better. The pace, the stop, the start and the turn all changed together, so this does not show
which of them did it.

## Not done

- A slower walk covers less ground in the same shot, so the start has to move closer, and anything in the foreground
  hides the legs for longer. Look at the new pace through the shot's own camera.
- The toes do not bend. The recording has no toe motion worth using and the rig has one foot bone.
- One character and one style of walk. Stairs, turns and a carried load have not been tried.
- The new walk has not been rendered in Unreal.
