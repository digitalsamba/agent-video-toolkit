# Resume a local render and check a reopened shot

For a managed job use the [Blender studio](../../blender-cloud-studio.md).
For a custom script that writes a sequence on one machine, two questions
come up after a restart. Which frames can I keep? Is this still the same shot?

## Share one queue

A check that renders a thumbnail needs the GPU too. Have the batch, preview
and test commands take the same exclusive lock before starting Blender.
Keep it until the process exits, including on an error. For an example of a
nonblocking file lock see [the session controller](../../../tools/blender_session.py).
Its server lock is local to one session directory. Independent directories
need their own shared outer lock to take turns on the same GPU. Keep the
lock file in place. Replacing it while it is held can let a second job in.

Check separately for unrelated renders before starting. Looking for a
pattern in the entire process command line matched the waiting command
itself. Check the executable and process identity from a script. Only stop
processes that belong to the job. A process listing alone cannot prevent
two waiting clients from starting together.

In one Mac run, the newest waiter sometimes got the lock first. Use a single
ordered queue or give long batches a chance to yield between short groups.
The time from a request to its last frame includes waiting. Record render
time separately. Keep the exact scripts used by running jobs. Editing a
sourced shell file in place left a waiting shell trying to execute a fragment
of a line. Three waiting jobs stopped. The completed groups still verified.
Use a new version of the script for the next job.

## Decide what to keep

1. Before the first frame, record the ordered ranges, resolution, rate,
   renderer, samples, seed, colour settings, Blender version and hashes of
   the source scenes, assets and scripts. Start in an empty output directory.
   Compare this record before resuming. Use a new directory if the inputs
   have changed.
2. Write each picture to a temporary file beside its destination. Wait for
   Blender to finish, decode the picture, check its dimensions and channels
   and replace the destination atomically. Record the frame number and a
   hash against the input record. Write the record atomically too. A
   temporary file, an unrecorded frame or a missing hash needs another
   render or an independent check.
3. At each group boundary, check all expected numbers and hashes. Verify
   the inputs again. Resume only verified work. Before encoding, verify the
   entire range again, including earlier groups. Reject duplicates, gaps
   and unexpected frames. Keep the original frame numbers through the check.
4. Decode the movie. Compare it to the numbered pictures on both sides of
   every cut. Check [pose order](held-playback.md), frame rate, first
   timestamps and audio duration. Set the colour matrix at conversion and
   label the result consistently. Compare an actual decode with that matrix.
   A tag alone cannot repair a conversion with different coefficients.
   For a JSON measurement mixed with FFmpeg messages, parse the object at
   its opening brace and check the fields. In one run extra messages after
   the loudness result caused a valid measurement to fail a whole-log parse.

A matching hash tells you that the bytes you checked are still there. It
cannot tell you whether the camera, expression or seed was right in the first
place. The checks above assume a trusted local folder and stable inputs.
A simulation may need to run from an earlier frame to reconstruct its state.

## Diagnose a changed picture

Open the packed shot in a fresh Blender with file scripts off. Check the
camera, lights, visibility, evaluated world vertices, active materials and
textures. A matching object transform alone misses a shape key. Compare the
first and last poses and a point between keys. Inspect the same pixels at
the same output resolution, view transform and exposure.

In one test of three portraits at 480 by 480 with 16 Cycles samples, the
screen flagged a change of more than eight levels in any eight-bit RGB
channel on over 1.5% of the pixels. The white curls just missed. The
evaluated positions, lights and camera agreed. Turning off persistent data
left a similar difference. Two renders of the saved shot at the same seed
and one with the seed incremented gave the following controls.

| Subject | Original vs reopened | Same seed twice | Change only the seed | Mean channel difference on reopening |
| --- | ---: | ---: | ---: | ---: |
| Ponytail | 0.7591% | 0% | 0.7214% | 0.455 |
| White curls | 1.5082% | 0% | 1.5048% | 0.685 |
| Beard | 0.4536% | 0% | 0.4327% | 0.379 |

Zero here means no pixel exceeded the threshold. Smaller differences remained.
The controls put the change in the range of sampling variation. They cannot
establish what changed during saving. Keep the original miss on record. If
a feature moved, compare geometry and masks at that location before accepting
a noisy frame. A global average can hide a lost catchlight or a thin gap.
