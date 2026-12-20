# Compare two renders on one clock

When a detail changes during a camera move, pause and drag a divider across
the frame. A pair of players can land on slightly different poses. Pack
the two images above one another in a single movie. The canvas takes the left
region from the top image and the right region from the bottom. If the
browser drops a picture, both sides advance together.

## Make a local review

Use the [split viewer](../../../tools/blender_compare.py) with FFmpeg,
ffprobe and two folders of numbered sRGB PNGs. The filenames can have
different amounts of padding. Both folders must cover the same continuous
range. Give both endpoints to review just part of a longer sequence.

```bash
uv run tools/blender_compare.py scratch/first scratch/second \
    --first 120 --last 239 --fps 30 --labels "Original" "Revision" \
    --out scratch/review-turn
```

Open `index.html` in the new folder. Keep `pair.mp4` beside it. Both files
work offline in a browser with H.264 playback. The page carries the labels
and frame numbers. Keep the two files private if either input is private.
There is no audio. Drag across the image, move the timeline, or use the
arrow keys on the focused slider. The number under the picture is the
original frame number. One frame also works as a still comparison.

- Supply matching, even dimensions and an integer rate from 1 to 120 fps.
  Use opaque RGB or RGBA. Composite any transparency over the same background
  first. Convert other colour spaces to sRGB before the comparison. The
  tool assumes sRGB and reads eight bits per channel.
- Use the same camera transforms, lens, light and pose times. Check landmarks
  and silhouettes. Matching filenames alone cannot establish that the camera
  and animation agree. See [framing the comparison](portrait-frame.md).
- This is a compressed preview. Check small edges on the original PNGs.
  Stacking doubles the height the browser must decode. Reduce both renders
  by the same amount if a device cannot play the result.

## Check the displayed picture

One test used 120 frames with three moving subjects at 30 fps. A seek a
quarter of the way into a frame avoids its boundary. At the end the media
time was 4 seconds. The last index was 119, so replay must return to the
first frame. Check backwards seeks and the last picture as well as play.

Captures in Chromium, Firefox and WebKit showed the right halves at the
start, middle and end of the divider. We compared three times in each
browser against the original PNGs and a control with the halves swapped.
The divider was hidden for those measurements. The correctly assembled
image was closer in all 27 captures. Check the two extremes too. A small
detail can stay on the same side of a fixed divider throughout the shot.

The first MP4 had a BT.709 matrix but no transfer tag or primaries in the
probe report. WebKit displayed lighter midtones. Changing only the transfer
tag to sRGB left every decoded YUV sample intact. Across nine WebKit
captures the largest mean absolute channel error against the PNGs dropped
from 7.58 to 1.75 on a scale of 255. We measured the same regions after
resizing each image to 360 by 202 and trimming two pixels from each edge.
The result describes these browsers and this footage.

Set the matrix during RGB conversion. Set colour properties on the output
of the filter as well as on the encoder. On one FFmpeg build, encoder
options alone left tags missing after stacking. Probe the actual movie for
the matrix, primaries, transfer and range. Check the frame count by decoding
the pictures. See [catching incomplete decodes](flicker-input.md).

Run `uv run python -m unittest discover -s tests/python -p test_blender_compare.py -v`.
The tests include a real encode and decode of distinct colour patches.

For the on-screen check, [run the local viewer tests](portrait-frame.md#repeat-the-browser-checks).
To inspect a small change in one frame, [compare two stills](matched-stills.md).
They include nine screenshots of a split with three pairs of known colours.
