# Verify which frames the flicker check read

An empty list of flashes can mean the decoder delivered no pictures. In one
test a missing file, an invalid MP4 and a six-frame movie supplied for a
twelve-frame shot all produced the same clean report as the complete movie.

## Use the film's frame numbers

The [render command](../../../tools/blender_render.py) reads the camera tracks
in `still_points.json` and the pictures from the encoded video. Each track
has an inclusive frame range. The first decoded image of a clip can be at
frame 31 of a film. For a shot at frames 31 to 42, pass 31 with the twelve
frame clip or 1 with the complete film. Both checks need the picture at 42.
The first and last frames provide neighbours for the ten interior frames.

The decoder passes through the pictures it receives. Filling time gaps with
copies could let a short sequence reach the expected count. A control kept
the original first and last timestamps but dropped six pictures from the
middle. Only six came through. Check the timestamps and the actual order of
the [poses at cuts](held-playback.md) separately. A file with an extra copy
in place of a lost picture can still have the expected frame count.

## Read the report

- A missing track, a missing video, a decode failure or an incomplete frame
  range fails the check. Look for `flicker_error` in `render_checks.json`.
  The failure replaces an earlier successful report. The sound timing check
  uses the same decoder and records a read failure under `hit_error`.
- Check `flicker_coverage` for each requested shot. It records the frame range,
  the number of frames with at least one measured point and the total samples.
  Five points on one frame count as five samples and one measured frame.
- A close-up can fill the frame without exposing a single patch of wall.
  Zero samples on a fully decoded shot means the surface check was skipped.
  A skip alone does not fail the render. Inspect the shot separately. The
  same applies when a deliberate change of light excludes all eligible points.
- With a moving camera, track one physical point on the set across three
  consecutive pictures. It needs a clear patch in all three. Exclude points
  behind an actor, a title or a moving shadow. Discard triples that cross a
  cut. A constant screen coordinate can slide across a pattern and give
  a false flash. See [the camera measurements](../../../lib/blender/cameras.py).

Run `uv run python -m unittest discover -s tests/python -p test_blender_flicker.py -v`.
Install FFmpeg for the missing-picture test. The tests run without Blender.
