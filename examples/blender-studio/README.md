# Which way does Mara look?

Mara hears something as she reaches for her tea. Can we read the glance and still see the cup? Compare the fitted kitchen character in one live Blender process. No service credentials needed. Run from the toolkit root with Blender on PATH. These examples use Bash. See the [platform notes](../../docs/blender-cloud-studio.md#operating-the-first-version).

## Build the original

Use a fresh scratch directory to leave any existing kitchen output alone. The fit needs its output directory to exist. Check the original EEVEE stills and the solver report before continuing.

```bash
mkdir -p scratch/studio-kitchen/out
cp examples/blender-kitchen/spec.json examples/blender-kitchen/mara.json scratch/studio-kitchen/
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/mara.glb \
  --fit tests/fixtures/blender-fitted/fit.json --out scratch/studio-kitchen/out/mara-fitted.blend
uv run tools/blender_render.py check scratch/studio-kitchen/spec.json
uv run tools/blender_session.py --session kitchen start scratch/studio-kitchen/out/scene.blend
```

For an automated local benchmark after check, replace the start command with the following.

```bash
uv run examples/blender-studio/benchmark.py scratch/studio-kitchen/out/scene.blend
```

It creates its own session, runs both sheets, replays the pick, checks the changed pixels and restored image, then shuts down. Its elapsed time includes startup and shutdown. It excludes fitting and check.

## Check the hand before the sip

Use the [fitted finger check](../../docs/blender/discoveries/grasp-contact.md#fingers-on-a-single-fitted-mesh)
on the saved kitchen scene. It measures each finger against the mug and
handle from the release on the table through the next lift and sip.

Add `--check-faces` to the mug command to catch crossings between sampled
vertices. Inside Blender use `grip_samples(..., check_faces=True)`. The
extra `face_overlap` field is true when the finger and prop surfaces
intersect. A false result can still mean the finger is entirely inside
the prop. A null result means there were no complete faces to test.
Read depth and gap alongside this field.

On the kitchen hold, the middle finger registered zero depth on frames
493 and 511. The closest sampled vertex was about 0.15 mm from the handle
on each frame, yet the faces crossed it. Fitted patches include only
faces whose vertices all belong to that finger. Check the web and palm
separately. Keep vertex order and face connectivity stable during evaluation.

## Carry a mug between two stands

Ten seconds. Mara picks a mug up, walks and sets it down somewhere else. The example checks every frame for
slipping, clipping, grip and a steady prop, and ships two broken takes that must fail. Fit her once.

```bash
mkdir -p scratch/carry/fit
cp tests/fixtures/blender-fitted/mara.json scratch/carry/fit/
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/mara.glb \
  --fit tests/fixtures/blender-fitted/fit.json --out scratch/carry/fit/mara-fitted.blend
carry() { blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P examples/blender-studio/carry.py -- scratch/carry/fit "$@"; }
carry scratch/carry/clean                # no failures
carry scratch/carry/slip --take slip     # exits with 3, the mug slides 12 mm
carry scratch/carry/clip --take clip     # exits with 3, a finger through the handle
```

Each output directory must be new. It gets `carry.blend` and `report.json`, with a row for every frame and a
digest to compare two builds.

**Preview a correction.** Edit `grip.curl` in [carry.json](carry.json), two angles in degrees for each finger,
then check a few held frames and render a close still. The range needs frames from before the pickup (44) or
after the release (190). Run two takes at once to compare them in about eight seconds.

```bash
carry scratch/carry/before --take clip --frames 40-50 --stills 100 &
carry scratch/carry/after --frames 40-50 --stills 100 & wait
ffmpeg -i scratch/carry/before/close-0100.png -i scratch/carry/after/close-0100.png \
  -filter_complex hstack scratch/carry/compare.png
```

![The ring finger cuts through the handle, then goes round it](carry.jpg)

**Render the checked scene.** Ranges can run at the same time. Watch the movie at normal speed before
accepting it. It is silent, so `qc.py --render` reports the missing audio.

```bash
for r in "1 80" "81 160" "161 240"; do set -- $(echo $r)
  blender -b --disable-autoexec scratch/carry/clean/carry.blend -s $1 -e $2 -a & done; wait
ffmpeg -framerate 24 -start_number 1 -i scratch/carry/clean/frames/carry-%04d.png \
  -c:v libx264 -pix_fmt yuv420p -crf 16 scratch/carry/carry.mp4
```

For another prop, name its meshes as [carry_check.py](../../lib/blender/carry_check.py) describes. Read
[what went wrong](../../docs/blender/discoveries/carry-shot.md) before changing the grip or the stands.

## Direct the session yourself

Leave the start terminal open. Wait for ready. In a second terminal run the following. The first request on a fresh process measures a cold frame. The next 17 measure repeated edits.

```bash
uv run tools/blender_session.py --session kitchen status
uv run tools/blender_experiment.py --session kitchen examples/blender-studio/looks.json --repeat 3
```

![Control, two turns, pitch, a closer lens and changed light](looks.jpg)

The tighter framing makes the face larger. The laptop still hides the cup in all six. Try the other direction of turn and change when we catch her.

```bash
uv run tools/blender_experiment.py --session kitchen examples/blender-studio/refine.json
```

![Two readings at frame 480, then frames 495 and 470](refine.jpg)

**Pick Later.** At 495 both eyes read and the cup clears the screen. The bright fingers lose detail. Review exposure and lip contact in motion before using it. To save that choice pass the second command's printed directory in REPORT, for example `REPORT=scratch/blender-sessions/kitchen/<id>` with the actual id.

```bash
uv run tools/blender_experiment.py "$REPORT/report.json" --select Later \
  --critique "Both eyes and the cup read. Check the bright fingers and lip contact in motion."
uv run tools/blender_experiment.py --session kitchen "$REPORT/selection.json"
uv run tools/blender_session.py --session kitchen checkpoint glance-v1
uv run tools/blender_session.py --session kitchen reset
uv run tools/blender_session.py --session kitchen restore glance-v1
uv run tools/blender_session.py --session kitchen render --frames 495-496 --seed 17
uv run tools/blender_session.py --session kitchen stop
```

Choose a new checkpoint name on a repeat. The selection records frame, mode and seed. The checkpoint stores offsets for any frame of the exact scene. Keep the scene and its dependencies. See [measurements](../../docs/blender/benchmarks/kitchen.md) and [operating notes](../../docs/blender-cloud-studio.md).

## Exercise the Pod image without renting a Pod

For Docker with Linux amd64 support, OpenSSH and the checked kitchen above, use

```bash
docker buildx build --platform linux/amd64 --load -t toolkit-blender-studio:5.3.0-test \
  -f examples/blender-studio/Pod.Dockerfile examples/blender-studio
uv run examples/blender-studio/container_check.py scratch/studio-kitchen/out/scene.blend
```

The check generates a temporary SSH identity and binds the test container to loopback. Docker exec stands in for the Pod host key API and CPU stands in for OptiX. It discovers relative assets in local Blender, sends them and the worker over SSH, renders twice and times another startup against the same cache. It then destroys the container, loads a local checkpoint into a second container and compares decoded RGB pixels. For a different scene pass `--frame` and `--edits` with that camera or rig. Use the same image digest for both runs. This publishes nothing. It leaves the image in Docker.

## Check a line of dialogue

For a bounded series of edits follow the [review walkthrough](../../docs/blender/performance-review.md). Here is a separate, silent diagnostic for the fitted kitchen face. Use the clean checked scene from above. Pick an unused output beside it. The example creates speech keys on the copy, leaving the original scene and shot spec untouched.

```bash
blender -b --factory-startup --disable-autoexec scratch/studio-kitchen/out/scene.blend \
  --python-exit-code 1 -P examples/blender-studio/speech.py -- \
  examples/blender-studio/speech.json scratch/studio-kitchen/out/speaking.blend
uv run tools/blender_session.py --session speech start scratch/studio-kitchen/out/speaking.blend
```

In another terminal, render the four keyed poses, inspect the printed directory and stop the worker.

```bash
uv run tools/blender_experiment.py --session speech examples/blender-studio/speech-check.json
uv run tools/blender_session.py --session speech stop
```

![Mara at the seal, open vowel, rounded lips and rest](speech.jpg)

For a real line use a short local recording, its exact English transcript and FFmpeg. This optional step needs PocketSphinx. The first run may download the package. Audio stays local. Run from the repository root.

```bash
uv run --no-project --python 3.12 --with pocketsphinx==5.0.4 python tools/blender_speech.py \
  line.wav --text "We move now." > scratch/line.json
```

Inspect the phone spans and edit the cues. Pass scratch/line.json instead of speech.json when creating another fresh copy. Set `--first` after the output path to place the trimmed line at the right frame. Set `--trim` in the alignment command to the seconds removed from the start in the edit. Review frames for your recording. The example does not mix audio or change the shot spec. Keep the recording and its JSON private. See [speech findings](../../docs/blender/discoveries/speech-cues.md) for limitations and the custom rig interface.

## Check a two-person exchange

Mara turns to Dev, speaks and waits for a reaction. Watch Dev's eyes before his head moves. The camera changes at frame 50 to show the frown easing into a smile. This three-second test uses silent cues, a fitted speaker and a clay listener. It calls `ClayPerson` directly. The shot compiler still takes one actor per set.

Run from the toolkit root with Blender 5.3.0. Use a fresh directory for each take.

```bash
work=$(mktemp -d)
cp tests/fixtures/blender-fitted/mara.json "$work/"
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/mara.glb \
  --fit tests/fixtures/blender-fitted/fit.json --out "$work/mara-fitted.blend"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P examples/blender-studio/exchange.py -- "$work" "$work/take" --render
ffmpeg -framerate 24 -start_number 1 -i "$work/take/frames/turn-%04d.png" \
  -c:v libx264 -pix_fmt yuv420p -crf 15 "$work/exchange.mp4"
```

Open `$work/exchange.mp4` or scrub `$work/take/exchange.blend`. The script saves and reopens the scene before sampling every frame into `checks.json`. Omit `--render` to skip the PNGs. To see the failures, run this command separately. It writes the report and exits with status 1.

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
  -P examples/blender-studio/exchange.py -- "$work" "$work/broken" --broken
```

Compare [the measurements and failed take](../../docs/blender/discoveries/speech-cues.md#when-a-smile-keeps-the-lips-apart).

## Carry a live pitch edit into the source

Run either command at the toolkit root with Blender 5.3.0 on PATH. Pick a new directory each time. The desk example needs no fitted model. The kitchen example also fits the public character and runs the dense grip test, which can take several minutes.

```bash
uv run examples/blender-studio/replay.py desk scratch/desk-replay
uv run examples/blender-studio/replay.py kitchen scratch/kitchen-replay
```

Open `live.json` and `rebuilt.json` side by side. The live render adds a five degree chin lift at three frames. The rebuilt spec puts the new pitch and the return into two look beats. Its render uses an empty edit map. Both builds start with the same scene inputs. The kitchen specs share the fitted file and the character JSON beside them. Keep those files with the spec.

Inspect the numbered PNGs under `live/` and `rebuilt/`, and read `comparison.json`. Both subdirectories include their own scene, events, compiler checks and sampled transforms. The script stops on a failed check. The [replay notes](../../docs/blender/performance-review.md#check-a-second-scene-with-a-held-prop) explain the thresholds and why a small change in pose can affect individual pixels.

## Measure a harder Cycles sequence

Use only the [public Mara fixture](../../tests/fixtures/blender-fitted/README.md). Work in a fresh directory. The fitted kitchen character, moving hands and cut give the GPU a different workload from Disk Panic. Prepare the [26-frame range](../gpu-planning/vast-kitchen-range.json) once. Derive the [three samples](../gpu-planning/vast-kitchen-sample.json) from that saved blend so both attempts use identical inputs.

```bash
k=scratch/kitchen-qualification
mkdir -p "$k/source/out"
cp examples/blender-kitchen/{spec,mara,grips}.json "$k/source/"
uv run tools/blender_render.py fit --model tests/fixtures/blender-fitted/mara.glb \
  --fit tests/fixtures/blender-fitted/fit.json --out "$k/source/out/mara-fitted.blend"
uv run tools/blender_render.py batch prepare "$k/source/spec.json" --engine cycles \
  --config examples/gpu-planning/vast-kitchen-range.json --out "$k/job"
uv run examples/blender-studio/kitchen_jobs.py "$k/job/job.json"
blender -b --factory-startup --disable-autoexec "$k/job/scene.blend" --python-exit-code 1 \
  -P lib/blender/cloud_frames.py -- draw "$k/job/local.json" "$k/reference"
uv run tools/blender_frame_check.py "$k/job/sample.json" "$k/reference"
uv run tools/blender_frame_check.py "$k/job/job.json" "$k/reference"
```

The example reference command uses Metal. Check the returned device, view the stills and retain each fingerprint before any rental. The checker binds the picture settings, scene digest, frame numbers and PNGs. It cannot establish where an image came from. A new compilation may produce a different blend digest.

Preview the sample first. Use the [supervised start and cleanup procedure](../../docs/projects/gpu-providers/USAGE.md#supervised-vast-cycles-trial) only with approval. After closure use the sample fingerprint, job and journal together.

```bash
uv run tools/blender_render.py batch vast "$k/job/sample.json" --run "$k/sample" --pin-host
# After the separately approved trial and cleanup
uv run tools/blender_frame_check.py "$k/job/sample.json" "$k/reference" \
  --journal "$k/sample/state.sqlite" --expected "$SAMPLE_FINGERPRINT"
```

Require all three frames within a worst channel mean absolute error of 1 and a maximum reduced 16 pixel tile error of 24. Check `serial_timing` from [batch report](../../docs/projects/gpu-providers/USAGE.md#short-vast-sequences). For this plan require less than 150 seconds to the first lease and at most 15 seconds for both the mean frame and the slowest lease. Allow 390 seconds for 26 frames and 60 for closure. A different host can be slower. Stop on failure.

```bash
uv run tools/blender_render.py batch vast "$k/job/job.json" --run "$k/range" \
  --avoid-run "$k/sample" --frame-seconds 15
# After the separately approved trial and cleanup
uv run tools/blender_frame_check.py "$k/job/job.json" "$k/reference" \
  --journal "$k/range/state.sqlite" --expected "$RANGE_FINGERPRINT"
uv run tools/blender_render.py batch assemble "$k/job/job.json" \
  --journal "$k/range/state.sqlite" --preview-mp4
```

## Check EEVEE hardware

[The public EEVEE diagnostic](eevee_probe.py) prints a JSON argument array. It has no provider client. Use a fresh challenge for each run. Run the array directly in the pinned Blender worker with NVIDIA graphics capabilities. Capture standard output to a small local file. On a local machine with Blender on PATH the following check needs no cloud credentials.

```bash
probe=$(mktemp -d)
challenge=$(uv run python -c 'import secrets; print(secrets.token_hex(16))')
uv run examples/blender-studio/eevee_probe.py --challenge "$challenge" > "$probe/command.json"
uv run python -c 'import json,subprocess,sys; subprocess.run(json.load(open(sys.argv[1])),check=True)' \
  "$probe/command.json" > "$probe/eevee.log"
uv run examples/blender-studio/eevee_probe.py --verify "$probe/eevee.log" --challenge "$challenge"
```

Only the expected RTX 4090 renderer, NVIDIA vendor and OpenGL or Vulkan backend can pass. A Metal control can return two correct draws and still exit 2 at verification. Software rendering should stop at the first device check. Verify the actual host, placement and deletion separately. This diagnostic tests simple emissive geometry. It provides no production evidence for textured scenes, lighting or animation throughput.

## Compare a textured EEVEE animation

Prepare the [public kitchen blend](#measure-a-harder-cycles-sequence) once. Use that exact file for every comparison and record its SHA256. The [animation checker](eevee_kitchen.py) uses the film worker to render frames 430 through 455 at 960 by 540 with 16 EEVEE samples. It expects two linked packed image textures, eight lights with shadows enabled and a cut at 443. Use a fresh directory for each run. Keep the 26 images, logs and challenges private.

Create a local reference on Metal. The scene must be the trusted public kitchen example. The command needs Blender 5.3.0 on PATH.

```bash
job=scratch/kitchen-qualification/job
trial=$(mktemp -d)
challenge=$(uv run python -c 'import secrets; print(secrets.token_hex(16))')
uv run examples/blender-studio/eevee_kitchen.py --scene "$job/scene.blend" \
  --challenge "$challenge" > "$trial/command.json"
uv run python -c 'import json,subprocess,sys; subprocess.run(json.load(open(sys.argv[1])),check=True)' \
  "$trial/command.json" > "$trial/metal.log"
uv run examples/blender-studio/eevee_kitchen.py --verify "$trial/metal.log" \
  --challenge "$challenge" --out "$trial/metal"
```

Check the pictures and save the returned fingerprint before comparing a remote transcript. The reference reports `graphics_verified=false` because it is a Metal control. A remote attempt needs separate spending and public transfer authority. Use a different challenge, the same saved blend and the same Blender build. This helper has no provider client and cannot start a rental.

```bash
uv run examples/blender-studio/eevee_kitchen.py --verify "$REMOTE_LOG" \
  --challenge "$REMOTE_CHALLENGE" --out "$trial/remote" \
  --reference "$trial/metal" "$METAL_FINGERPRINT"
```

For a second host add another `--reference "$trial/remote" "$FIRST_FINGERPRINT"` and use a new output directory. The checker requires a reported NVIDIA GeForce RTX 4090, NVIDIA vendor and OpenGL or Vulkan. Check the actual host, machine, dispatch receipt and deletion independently. Image checks cannot authenticate an untrusted host.

Every frame must have the right number and digest. The maximum absolute channel mean is 1 on an 8-bit scale and the maximum rounded mean over each 16 pixel tile is 24. Each pose must be closer in mean RGB absolute difference to the corresponding reference than to either adjacent reference. All 26 poses must differ in this specific animation. See the [control results](../../docs/blender/discoveries/marketplace-qualification.md#textured-eevee-controls).

[Two verified Vast hosts passed this diagnostic](../../docs/blender/discoveries/marketplace-qualification.md#textured-eevee-on-vast). Use local or RunPod for EEVEE films. Use the [supervised EEVEE trial](../../docs/projects/gpu-providers/USAGE.md#supervised-vast-eevee) to test individual frame delivery.

## Rehearse a warm kitchen session

Start from the [public kitchen Cycles blend](#measure-a-harder-cycles-sequence). Use a new private reference directory. This local command opens one Blender process, draws frame 443 with the original camera, changes the focal length to 35, 43 and 65 mm in turn and draws the original view again. The preview profile uses 1280 by 720 pixels and 12 samples. Keep the scene digest, build and image digests together.

```sh
uv run examples/blender-studio/warm_kitchen.py --reference "$k/job/scene.blend" "$k/warm-reference"
```

[The edit drill](warm_kitchen.py) has no rental command. Its `run` function needs an already approved supervised channel, the local reference folder, a new output directory and the five frozen digests. It uses separate temporary reply and PNG grants for each edit. The client for the 43 mm edit exits after dispatch. A fresh client reads its pending token from disk before the controller issues the PNG grant. The controller and watchdog must stay alive. Check the five ordered process reports, visual changes and restoration against the local controls. A process ID and worker token are self-reported evidence. Check placement and cleanup independently.

This tests a client disconnect while the controller remains online. It does not exercise a laptop outage, controller restart or general interactive editing. Keep ordinary iterative sessions on local Blender or RunPod.

The [first live drill](../../docs/blender/discoveries/marketplace-qualification.md#live-warm-cycles) passed visual and client checks. It did not confirm compute activity. For future trials inspect `monitor` and `peak_sm` on each reply. A missing percentage means no usable matching Blender sample. A zero means the matching process reported zero activity in the available samples. A positive value indicates observed GPU activity during the request window. It cannot attribute that activity to a particular Cycles kernel. Container and host process IDs can differ.

The monitor requests three samples at the start of each edit. A complete monitor run can miss later activity. The `observation` field distinguishes an unavailable probe, no visible Blender process, a different process ID, a matching process without a percentage, and a numeric sample. A probe timeout leaves the image check intact.
