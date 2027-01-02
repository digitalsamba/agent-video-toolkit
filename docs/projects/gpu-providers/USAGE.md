# Compare GPU providers

## Start without a scene

Read `gpu_workflows` in `uv run tools/video_job.py catalog` for offline guidance. These two read-only commands work before an agent has a scene, budget or installed editor.

```sh
uv run tools/cloud_render.py --providers
uv run tools/unreal_cloud.py providers
```

For Blender, check `salad.high_priority_workers` for the smaller of stock, remaining quota and the ten-worker film limit. Check `vast.blender_screen` for the hardware sample. The local R2 client and distinct recovery key checks cannot establish access to a bucket or a shared Vast account. Inspect each catalogue's `ok`, `missing` and `error` fields separately. Credentials stay local. Report the missing setting names only.

For Unreal, read the eligibility reasons separately from the live stock. Check `salad.latest_probe` for the last attempt. Two advertised slots led to [no running replica](../../unreal/discoveries/salad-vulkan.md#live-allocation-timeout) in the January probe. Follow `secure.quote` only if Secure is in scope. Use the [blank editor check](../../../examples/unreal-studio/README.md#check-a-fresh-blank-editor) after an approved blank launch. Keep private projects off both marketplaces.

## Compare live catalogues

For a cloud request with an open provider choice, run the matching command first. Replace the illustrative dollar with the job budget. These commands rent nothing and upload no scene. They contact live catalogues with configured credentials and pack Blender inputs locally. Use saved offers instead for offline review.

```sh
uv run tools/cloud_render.py scene.blend --provider auto --budget-usd 1
uv run tools/blender_render.py render spec.json --engine cycles --cloud auto --budget-usd 1
uv run tools/unreal_cloud.py providers
```

* For a public Cycles film, confirm permission for every packed file and that frames can be drawn in any order. Add `--public --independent` to include Salad in recommendations. The comparison uses four CPUs, 16 GiB, available high priority 4090s and remaining replica quota. High priority completed the recovery trial. Direct Salad starts still default to medium. Preserve the suggested priority, worker count and `--salad-max-hourly-usd` when quoting. The ceiling applies to one worker. A higher price or insufficient capacity stops a direct start before upload. Repeat the comparison if the number of remaining frames falls below the requested worker count.
* Read `route` and `next_step` first. Only for a rental recommendation, remove the local timing hint and replace provider options using `recommendation.replace_provider_options`. Preview again without `--rent`. The ranking compares the slow GPU cost estimate for each proposed configuration, then duration. It excludes transfers, retries, local work and final assembly. It cannot predict queue delay, guarantee placement or set a bill ceiling. A null result means no recommended rental. Report the reasons and consider local work. Never raise the budget or change an explicit provider silently.
* For a Vast request use `--provider vast` or `--cloud vast` without a plan for a catalogue preview. Compare the raw sample with the Blender hardware screen and the 15 minute scenario. The screen does not certify a complete film or an Unreal host. The standard command cannot rent Vast.
* For Unreal, check both reasons even when stock is available. The [Vast graphics result](../../unreal/discoveries/vast-vulkan.md) covers a public triangle on two machines. If the person wants an editor lease, quote a qualified Secure site separately. Keep Unreal binaries and private scenes off marketplace machines.

The comparison grants no spending permission. For a live start use the explicitly approved provider and original scope. Automatic rental still requires a reviewed saved plan and digest.

## Choose a Blender route

Use an auto preview for an open choice. For a named provider keep that provider. Local rendering requires no cloud command. A preview never authorises spending. The same flags work with `blender_render.py render SPEC --cloud auto` and `cloud_render.py SCENE --provider auto`. The two hints below are mutually exclusive and only apply to live catalogue previews without saved plans.

```sh
# Film with a representative local time, in seconds per frame
uv run tools/cloud_render.py scene.blend --provider auto --budget-usd 0.30 \
  --public --independent --local-frame-seconds 2.96

# Separate supervised sample, if requested
uv run tools/cloud_render.py scene.blend --provider auto --budget-usd 0.30 \
  --public --independent --frames 1-3 --supervised-trial
```

| Returned route | Agent action |
| --- | --- |
| `measure_local` | Time representative frames locally with the same resolution, samples, engine and device. Divide render time by frames drawn. Repeat the preview with that measurement. |
| `local` | Render locally if possible. Check the reasons when no rental qualifies. A partially rendered film may require a separate local assembly step. |
| `salad` | For independent public Cycles frames, preview the recommended high priority worker count and price ceiling. Confirm the potential time saving warrants cost and allocation risk. |
| `runpod` | Preview the Secure quote. Keep private assets off both marketplaces. |
| `vast_preview` | Read `vast.requested_frames`. Prepare only those frames for a [sample](#supervised-vast-cycles-trial) or a [timed range](#short-vast-sequences). For [EEVEE](#supervised-vast-eevee) check graphics separately. Verify the exact quote, limits and approval before any start. |
| `blocked` | Report the blocker. Keep the requested scope. Do not start a different provider. |

Only the Salad and RunPod routes return a rental recommendation. Remove `--local-frame-seconds` before the provider-specific preview and carry over every flag in `recommendation.replace_provider_options`. For a public supervised trial, Vast can preview one to three samples or four to 48 consecutive frames. It does not rent through the film command. A catalogue screen does not confirm a job-specific price or availability. Keep interactive edits on the [session workflow](#interactive-vast-cycles).

**Timing policy.** Multiply the measured per-frame time by the remaining frame count. A rental must beat that projection at the slow end of the estimate, including startup and the longest worker share. Local wins ties. Even a small saving can put a rental up for review. Read `projected_seconds_saved` and check transfer, assembly, queue and cleanup costs before deciding. With no measurement, ask for one for up to 48 frames or when estimated serial GPU work fits within the leading rental’s startup allowance. For longer jobs the untimed comparison ranks rentals only. The default local command stays local.

The [phone orbit](../../blender/discoveries/marketplace-qualification.md#public-product-shot) took about 213 seconds locally for 72 frames. Salad timed out before its first frame. Use a timing for the current scene. The example value is specific to this run.

## Wait for Salad stock

An availability check can pass and the next one return zero. The [phone orbit](../../../examples/blender-product-shot/README.md#public-cycles-phone-orbit) reproduced this before any upload. Stock is a snapshot. A submitted group can still spend minutes allocating.

For an explicitly approved wait, add `--salad-wait-seconds 600` to the direct Salad film command. Choose 1 to 600 seconds. The default is zero. Keep the public and independent flags, priority, explicit machine count and per-worker price ceiling from the comparison. A preview checks once. With rental approval the initial and final stock checks share one deadline. Waiting begins before staging, does not extend the rental and does not retry creation. A higher price, network error or expired wait stops the command. Do not retry a failed submission without checking receipts and approval scope.

## Check a silent film

For a full opaque film with integer fps, freeze an independent local render of the same scene, engine, samples and resolution before renting. Use one RGB PNG per frame named from `000001.png`. Keep local controls outside the film cache so the controller cannot reuse them as remote output.

```sh
uv run tools/blender_film_check.py "$REFERENCE" --count 72 > "$PROJECT/reference.sha"
```

After rendering, set `FRAMES` to the six-digit PNG directory printed by the film command. Use the actual frame count, dimensions and frame rate. This example checks the three-second phone clip.

```sh
uv run tools/blender_film_check.py "$REFERENCE" --count 72 \
  --expected "$(cat "$PROJECT/reference.sha")" --frames "$FRAMES" \
  --movie "$MOVIE" --size 1280 720 --fps 24
```

The check requires every numbered frame, the frozen reference digest, RGB PNGs, square pixels, H.264, display metadata and every presentation timestamp. It compares all PNGs with local controls (maximum channel mean 1, rounded 16 by 16 tile mean 24) and every decoded frame with its PNG (5 and 60). Check the composition and motion separately. Use the [Disk Panic check](#s1-rehearsal-for-disk-panic) for that film with audio. These checks do not prove which provider drew a frame.

## Supervised Vast Cycles trial

The [first live command run](HANDOFF.md#live-supervised-cycles-command) returned all three example frames and agreed with Salad. Use `batch vast` only for an explicitly approved public Blender trial. The ordinary film, saved plan and `batch submit` paths cannot start Vast. This separate command is experimental. For EEVEE use the [graphics checks](#supervised-vast-eevee). Keep Unreal, full films and unattended work outside this trial.

Use one checkout and one controller for the account. Configure the two distinct Vast keys in the [private marketplace configuration](../cloud-rendering/OPERATIONS.md) and private R2 staging. Disable automatic top-up, check available credit and settle any open rental before starting. The owner must allow strangers to read every bundled file. Keep the provider console open for manual cleanup. Do not copy private preview files into chat.

The [example configuration](../../../examples/gpu-planning/vast-trial.json) selects frames 49, 181 and 334, one RTX 4090, a 600 second controller deadline and a USD 0.30 planning limit. Use a new private directory. These first two commands spend nothing.

```sh
uv run tools/blender_render.py batch prepare examples/blender-disk-panic/spec.json \
  --engine cycles --config examples/gpu-planning/vast-trial.json --out scratch/vast-job
uv run tools/blender_render.py batch vast scratch/vast-job/job.json --run scratch/vast-run
```

For another public source, review the project, revision, frame numbers, file visibility and independence before preparing the job. Use one to three samples or the short sequence workflow below, a single worker, CUDA, no automatic retries and a maximum of 600 seconds. Use `batch package` for an authored blend only with matching camera and shot metadata. The preview runs local Blender preflight and checks the account, inventory and eligible offers. It writes a private plan and storage scope. Review the job, files, rate, hold and expiry. A refresh replaces the digest. If the first price-sorted sample has no qualifying offer, an ordinary preview makes one more search with transfer price filters. When that search succeeds the preview binds the machine and host as well as the listing. An approved start never uses this second search to switch offers. A missing listing ends the attempt without switching hosts.

The hold uses the hourly ceiling through the requested duration plus five minutes for cleanup, 30 GB inbound, 1 GB outbound at the quoted rates and USD 0.002 for requests. It covers one attempt in its own journal. Check the entire project budget separately. Real charges can exceed the hold, especially after a controller outage or delayed storage deletion.

**Only after the owner approves that exact attempt, public transfer and potential overrun**, repeat the same preview command with both `--supervised` and `--approve-start DIGEST`. The digest expires in ten minutes. The command checks the listing and rates again. A new job or changed price requires a new review. A one-use marker in `scratch/vast-trials` is consumed before staging. Keep that directory intact. Success exports validated PNGs under `scratch/vast-run/frames/SHOT/`. Check their appearance separately.

On interruption inspect the Vast console immediately and compare the saved receipt in `state.sqlite` with the exact instance. A local watchdog can act only while the host is running. A lost create reply may leave a billing instance. Do not retry or delete by label alone. Resolve ownership manually and verify compute and storage absence. Inspect charges separately.

After all workers close, use the job UUID from the preview for this cleanup preview. Review the generated scope privately against the intended bucket. Repeat with `--approve-recovery DIGEST` using the cleanup digest to apply it. Check the result for pending sweeps. Shared input cache retention follows the [storage runbook](../cloud-rendering/OPERATIONS.md).

```sh
uv run tools/blender_render.py batch recover-transfers "$JOB_UUID" \
  --journal scratch/vast-run/state.sqlite --scope-file scratch/vast-run/scope.json --wait-seconds 660
```

## Short Vast sequences

The [supervised trial rules and cleanup](#supervised-vast-cycles-trial) apply to every sequence. The [live 12-frame sequence](HANDOFF.md#live-short-sequence) passed the image comparison against Salad. The [live repeat and shot change](../../blender/discoveries/marketplace-qualification.md#live-repeat-and-shot-change) passed for 12 and 20 frames. The [24-frame range](../../blender/discoveries/marketplace-qualification.md#live-paired-sequence) passed on two distinct hosts. The [26-frame kitchen range](../../blender/discoveries/marketplace-qualification.md#kitchen-cycles-range) passed on one host. The film preview flags ranges over 24 with `exceeds_paired_length` and over 26 with `exceeds_tested_length`. A false value only compares lengths. It cannot establish that the scene, hardware or timing matches. Use the [12-frame example](../../../examples/gpu-planning/vast-sequence.json) to preview frames 49 through 60 of Disk Panic. These commands prepare and quote without renting.

```sh
uv run tools/blender_render.py batch prepare examples/blender-disk-panic/spec.json \
  --engine cycles --config examples/gpu-planning/vast-sequence.json --out scratch/seq-job
uv run tools/blender_render.py batch vast scratch/seq-job/job.json --run scratch/seq-run --frame-seconds 15
```

For the [20-frame example](../../../examples/gpu-planning/vast-cut.json), substitute that configuration and use fresh job and run directories. Frames 63 through 82 cross a cut. At 15 seconds each they need 300 seconds. The live test allowed 255 seconds for provisioning. The example reduces this to 240 seconds so a 600 second plan leaves 60 seconds for closure. A slow start can therefore time out earlier. The example allows USD 0.30 per worker within a USD 0.60 project plan. Review both limits for your project. The samples share the public Disk Panic scene. Replace the frame numbers, image and revision as appropriate for other inputs.

Choose 4 to 48 consecutive opaque 8-bit frames at full scale, up to 2,073,600 pixels each. Set `batch_size` to 1 and omit a separate deadline. Use a conservative whole number of seconds per frame including polling and transfers, measured on comparable material. The example allows 15 seconds per frame based on the earlier sample. With 360 seconds for provisioning and 15 for shutdown, 225 of 600 seconds remain. Twelve frames need an estimated 180 seconds. Slower frames can still time out.

Review the projected time and hold. The preview reports `planned_closure_seconds` after subtracting the full provisioning allowance and estimated render time from the worker limit. A `closure_warning` appears below 60 seconds. This is planning guidance. Actual cleanup can take longer. A start requires fresh approval for the exact range and timing. Keep the same timing flag when following the supervised start instructions above. Verify cleanup before reviewing the result. Never split a film into paid attempts on one approval.

For a [full repeat on another host](#compare-two-complete-vast-runs), use the saved inputs and a new run directory. Add `--avoid-run PREVIOUS_RUN` to the preview and keep it on the separately approved start. The earlier preview must contain a listing, machine and host. Check `excluded_prior_host` and independently confirm the actual placement while the rental is live. This option excludes one placement. It neither cancels the new run nor limits it to missing frames.

After completion, check the timing from the controller journal using the job UUID from the preview.

```sh
uv run tools/blender_render.py batch report "$JOB_UUID" --journal scratch/seq-run/state.sqlite --text
```

For a single closed Vast or Salad worker with no retries and non-overlapping leases, the JSON report includes `serial_timing`. The mean includes transfers and gaps between frames. The slowest lease excludes gaps. Treat `slowest_lease_rounded_up_s` as a starting point for comparable work and add headroom for harder shots. On the original 12-frame run the mean was 13.548 seconds and the slowest lease was 14.654 seconds. The [new measurements](HANDOFF.md#live-repeat-and-shot-change) include about 52 seconds after the last frame. Budget for closure separately when estimating wall time. A new job still needs a fresh review.

For the Disk Panic qualification fixture, set `SALAD_HIGH_FRAMES` to the retained 540-frame high priority single-worker reference. This offline comparison verifies its digest and reads a single closed job journal. It compares all requested frames with the S1 tolerances of one channel mean and 24 per reduced 16 pixel tile. It cannot certify hardware identity or provider cleanup.

```sh
uv run tools/gpu_s1.py "$SALAD_HIGH_FRAMES" scratch/seq-job/job.json \
  --sequence-journal scratch/seq-run/state.sqlite
```

Make a silent MP4 at the job frame rate with FFmpeg. This command checks the journal and stored frames and writes a new file beside the job. A range may cross a shot boundary. Missing frames, gaps, alpha and holds prevent preview assembly.

```sh
uv run tools/blender_render.py batch assemble scratch/seq-job/job.json \
  --journal scratch/seq-run/state.sqlite --preview-mp4
```

## Compare two complete Vast runs

Use the [24-frame Disk Panic configuration](../../../examples/gpu-planning/vast-repeat.json) for frames 61 through 84. This is one second at 24 fps with the shot change at 73. The plan allows 180 seconds for startup, 360 for rendering at 15 seconds per frame and 60 for closure. A slow startup can consume the attempt. Each worker has a USD 0.30 allowance within a USD 0.60 plan. Holds cannot cap a bill. Check [the qualification record](../../blender/discoveries/marketplace-qualification.md#live-paired-sequence) before quoting.

For the first preview use `--pin-host` to require a known listing, machine and host even without a previous placement. Check `host_pinned`. The start rechecks the saved placement. A pinned offer does not prove which hardware the provider assigned. During each supervised run verify the live instance and its placement independently.

```sh
uv run tools/blender_render.py batch prepare examples/blender-disk-panic/spec.json \
  --engine cycles --config examples/gpu-planning/vast-repeat.json --out scratch/pair-job
uv run tools/blender_render.py batch vast scratch/pair-job/job.json \
  --run scratch/pair-a --frame-seconds 15 --pin-host
```

Only after an approved successful first run, verify the reference images, receipt, deletion and storage as above. Prepare the second job from the first one so the blend file stays byte-identical. The offline collector requires one complete closed job, rechecks the assets and writes a new ID and timestamp. Use its returned `repeat_job` path as `REPEAT_JOB`. The following preview excludes the first placement. Both attempts require explicit spending authority.

```sh
uv run tools/blender_render.py batch collect scratch/pair-job/job.json \
  --journal scratch/pair-a/state.sqlite --prepare-repeat
uv run tools/blender_render.py batch vast "$REPEAT_JOB" --run scratch/pair-b \
  --frame-seconds 15 --avoid-run scratch/pair-a
```

After the second approved run and cleanup, compare both complete ranges against Salad and each other. Each comparison applies the channel and tile limits above. The report checks images only. Keep the two independent placement and deletion checks separate.

```sh
uv run tools/gpu_s1.py "$SALAD_HIGH_FRAMES" scratch/pair-job/job.json \
  --sequence-journal scratch/pair-a/state.sqlite --repeat "$REPEAT_JOB" scratch/pair-b/state.sqlite
```

## Recover completed public frames

If a supervised Blender marketplace job stops early, check the provider and reconcile the worker first. For an intentional cancellation while the controller is running, use `batch cancel "$JOB_UUID" --journal scratch/seq-run/state.sqlite`. Wait for teardown and verify the receipt, inventory, [storage cleanup](#supervised-vast-cycles-trial) and charges. Never infer provider deletion from local files.

Use the original job file and its closed controller journal. This offline command checks all completed frames against their PNG format, dimensions and journal digests. With `--prepare-missing` it writes a new job beside the original only when some frames passed and others remain. It reuses the same verified assets, settings and budget fields. It cannot upload or rent.

```sh
uv run tools/blender_render.py batch collect scratch/seq-job/job.json \
  --journal scratch/seq-run/state.sqlite --prepare-missing
```

Exit 0 means every requested frame passed. Exit 3 means the result is partial. Inspect `verified`, `missing` and `remaining_job`. Exit 2 means the check failed. A corrupt completed frame is an error. Preserve the journal for investigation.

Review remaining project funds before a fresh preview and approval. The previous reservation still counts. For Vast, use a fresh run directory and the returned job. Omit `--frame-seconds` for one to three remaining frames. Longer ranges still require consecutive frames and timing evidence. No automatic provider change or retry occurs.

Once the second job closes, combine the results locally. Set `REMAINING_JOB` to the new job file. Each additional `--also` pair must belong to the same project with identical picture and inputs, a distinct job ID, and a subset of the original frame numbers. Duplicate completed frames stop the export.

```sh
uv run tools/blender_render.py batch collect scratch/seq-job/job.json \
  --journal scratch/seq-run/state.sqlite \
  --also "$REMAINING_JOB" scratch/second-run/state.sqlite --out scratch/collected
```

Use a new output directory. Verified frames appear under `scratch/collected/frames/` with six-digit filenames, even for a partial export. The original journals retain their own completion states. This command cannot certify an assembled film.

## Supervised cancellation drill

Use only with separate spending approval for each attempt, public data and the [supervised cleanup procedure](#supervised-vast-cycles-trial). The public example below previews a planned interruption. Set project funds separately to cover both attempts before preparing the original job. A copied job does not replenish the budget. The [first attempt timed out](HANDOFF.md#first-live-cancellation-drill). A [revised live drill](HANDOFF.md#live-cancellation-and-distinct-replacement) delivered four frames before cancellation and eight more on a separate host.

```sh
uv run tools/blender_render.py batch vast scratch/seq-job/job.json --run scratch/first-run \
  --frame-seconds 15 --cancel-after 4
```

The drill searches for low transfer costs before applying the catalogue limit. It selects a reported 24 GB RTX 4090 with positive host and machine identifiers. The preview binds the listing, host, machine and accepted frame count. Check that the actual rental matches the receipt and placement independently. The controller cancels after accepting the fourth frame before asking for a fifth. An intentional cancellation returns exit 2. Require `state=CANCELLED`, `valid=4` and `active_workers=0`. Verify inventory and deletion before any replacement. A timeout or unknown receipt does not count as a successful cancellation.

Use [collection](#recover-completed-public-frames) with the first journal and `--prepare-missing`. Check the first four frames against the reference. For this fixture the remaining job must cover exactly frames 53 through 60. Preview a separate attempt.

```sh
uv run tools/blender_render.py batch vast "$REMAINING_JOB" --run scratch/second-run \
  --frame-seconds 15 --replace-run scratch/first-run
```

The replacement needs a different listing, machine and host, unchanged account and staging, and the same picture identity. Use `--avoid-run DIR` on either drill command to exclude a previous failed placement as well. Repeat every preview option on the separately approved start. Check the second receipt, actual hardware and deletion independently. Collect the two journals together. Check the twelve unique frames in order and audit both storage scopes and charges. Never reuse a consumed job or infer permission to retry from a failure.

## Compare saved GPU offers

Use this experimental tool when you have measured timings and current quotes. It reads a local JSON file. It cannot discover stock, buy compute or certify the evidence you give it. Keep account information, asset lists, approvals and provider receipts in private storage.

## Try a replay

From the repository root, run these two separate offline exercises. Give the second a new scratch filename each time.

```sh
uv run tools/gpu_plan.py examples/gpu-planning/december.json --as-of 2026-12-30T12:02:00Z
uv run tools/gpu_canary.py --drill scratch/v1-rehearsal.sqlite
```

The [example](../../../examples/gpu-planning/december.json) reconstructs the [540 frame comparison](../../cloud-render.md). The totals reflect rounded observations. The split between startup and transfer, nonbillable time, zero extras, driver, image IDs and qualification records are illustrative. This file is expired and cannot approve a rental. The planner marks historical output as a replay. Exit 1 means no eligible offer. Exit 2 means invalid input.

The second command creates a single simulated V1 request and exercises the Vast cleanup loop. It has no credentials, uploads or live transport. The fixed public probe accepts no scene or user command. Live V1 remains disabled pending independent expiry evidence and separate authority.

## Prepare a private plan

Use the example structure. Keep one offer per provider configuration and unique offer IDs. Include alternatives even if one is likely to fail. The planner lists each reason for exclusion. Times are UTC with a final Z. Use fresh cloud quotes valid for at most 120 seconds.

| Section | Required facts |
|---|---|
| job | Choose cycles, eevee, session or unreal. Set provider to auto or a specific provider. Give the remaining frame count, frame independence, RAM and VRAM in GiB, maximum lease seconds, delivery deadline in seconds, total USD budget and allowed regions. ANY accepts unpinned placement. |
| files | In job.files list the packed payload by filename. Classify each as public, private or unknown. Include scene.blend and each separate movie for Blender. For Unreal use worker.zip and inspect its contents in the preview. A classification covers every embedded asset. Unknown prevents cloud use. |
| offers | Record provider, class, GPU, actual driver, image digest without the prefix, workload, supervision, command and cleanup versions. Include region, available workers, requested workers, RAM, VRAM, price per machine including hourly disk, provider shutdown evidence and quote times. Set priority for Salad if different from medium. |
| history | Append each dated test with matching identity, tested time, expiry, outcome and evidence link. Use pass only for verified results. A later failure, mismatch or expired record excludes the route. Use film-v1 or unreal-v1 for the integrated commands and cleanup-v1 for this recovery version. |
| timings | Each stage has low, typical and high seconds. Use measured queue, startup, aggregate transfer, time per frame, assembly including checks, and cleanup. Include a source and retry fraction. A nonbillable interval needs billing evidence. Avoid counting a stage twice. |
| costs | Enter total storage, traffic and request estimates separately in USD. Supply a verified upper bound for their sum in extras_cap_usd. Missing charges cannot win a comparison. The maximum models all workers for the full lease plus that bound. The provider issues the actual bill. |

The planner ranks eligible offers by typical USD total, delivery time and stable ID. A film must meet the deadline through assembly and checks. A session must reach its first frame by the deadline and reserves its full time including idle use. Review the high case as well. A typical deadline is a forecast. A local win leaves rendering to the existing local command.

## Preview a film or editor

These commands read your own plan. They prepare files locally and make no provider calls.

```sh
uv run tools/cloud_render.py scene.blend --provider auto --gpu-plan scratch/film.json --budget-usd 1
uv run tools/blender_render.py render spec.json --engine cycles --cloud auto --gpu-plan scratch/film.json --budget-usd 1
uv run tools/unreal_cloud.py quote --gpu-plan scratch/editor.json --blank --volume VOLUME --data-center SITE --max-seconds 1800 --max-hourly-usd 0.90 --project-budget-usd 2
```

For Salad add `--public` only with permission to expose the entire payload. The film commands require ANY placement. The Unreal command requires a specific site, a volume, and either a blank editor or a take digest. Include the hourly disk allowance in the saved price. Use `--take` with `--local-store` to preview a local restore. A private snapshot enters the reviewed archive. The existing upload permission still applies at start.

Only a selected cloud route gets an approval digest. It covers the plan, files, worker code, selected offer and command settings. Check the actual assets, trial evidence, limits, rate and provider identity with the owner. Saved hardware and driver evidence comes from the operator. Availability APIs cannot prove the identity of a future machine. The launch paths recheck rates, capacity and expiry. The reviewed Blender copy is reused for the start. Rebuild the preview if inputs change.

**Only after explicit approval**, repeat the same film preview with `--rent --approve-plan DIGEST`. For Unreal change quote to start, preserve the reviewed options and supply the matching session budget, `--authorize-spend`, `--approve-plan DIGEST` and any required `--allow-upload`. A digest is single use within this checkout. Keep scratch/gpu-approvals intact. Resolve uncertain attempts before requesting a fresh plan. Never drop the plan flags to retry a refused rental. Existing commands without plans retain their original selection behaviour.

## Recover a Salad film

Use `uv run tools/cloud_render.py --recover-salad WORK` with the original private film work directory. For a spec this is the cloud subfolder of its output directory. For a blend file use the folder ending in -cloud beside it. This command can delete matching rented groups, retrieve frames and remove their temporary objects. It never creates a group.

Use the original account and bucket. Cleanup checks the provider ID. A lost creation reply requires a matching launch marker on the exact group. If the service hides the marker or inventory is uncertain, keep the journal and inspect the account. A crash before dispatch or a manual deletion before the controller recorded its attempt can leave no proof of the outcome. Review the exact provider inventory and billing history before retiring the record. Older records without the required identity or dimensions need manual reconciliation. A slow upload or earlier worker creation can outlast the quote. Approval is consumed before staging and checked again before each group request. Expiry stops further creation and triggers cleanup of any groups already requested. Check charges and storage before seeking a fresh preview. Verify the provider bill separately. The [older batch command](../cloud-rendering/OPERATIONS.md) has its own recovery procedure.

### Reconcile an absent Salad group

For a lost creation reply or a group already removed in the portal, start with ordinary recovery. If no group exists and the receipt remains pending, review the exact project inventory and billing history. Wait at least 30 minutes after the recorded deadline. Use the private receipt filename without `.json` as `RUN`. Run this command only after confirming the run is absent.

```sh
uv run tools/cloud_render.py --recover-salad "$WORK" --confirm-salad-absent "$RUN"
```

This checks all recorded names and known IDs against the original project three times. Any visible group, name reuse, conflicting ID or failed read stops archival. Success retains the local receipt as `.absent.json`. This step makes no provider changes. Absence cannot prove that a group never ran or incurred charges. Run ordinary recovery again for storage.

If an invalid stored PNG is reported, recovery still retrieves valid later frames and retains the bad object and storage receipt for inspection. Check the named object in the original bucket. After resolving the damaged object, repeat recovery and preview the remaining frame set before any separately approved rental.

## S1 rehearsal for Disk Panic

Use trusted local benchmark copies only. The [public shot spec](../../../examples/blender-disk-panic/spec.json) defaults to EEVEE. Use the Cycles variant with Blender 5.3, 64 samples, 540 frames at 1920 by 1080 and 24 fps. Freeze one scene for both runs. The December RunPod reference and original mono mix are private local fixtures. Their SHA-256 fingerprints are pinned in [the checker](../../../tools/gpu_s1.py). A new reference needs a separate review.

Set REF to the reference PNG directory, MIX to its sound.wav, and FRAMES and MOVIE to the candidate PNG directory and MP4. Use a fresh temporary directory with at least 2 GiB free. FFmpeg and ffprobe must be on PATH.

```sh
uv run --offline --frozen tools/gpu_s1.py "$REF" "$FRAMES" "$MOVIE" "$MIX" --replay 1
uv run --offline --frozen tools/gpu_s1.py "$REF" "$FRAMES" "$MOVIE" "$MIX" --replay 5
```

The replay uses the film command's frame assignment and missing-frame scan. It omits one frame and truncates the next on the last worker in a disposable copy. It requires exactly those two in the retry list, copies them back from the retained render and checks the sequence hash. This tests local resume logic. Only a paid trial can test actual worker loss. Omit the replay flag for quality checks alone.

Require exactly 540 numbered PNGs, a matching decoded H.264 sequence, square pixels, limited range, BT.709 matrix and primaries, and timestamps within 1 ms of the 24 fps grid. Record the transfer tag. Both historical films and the 1 January trial reported sRGB transfer even though the current command requests BT.709. Inspect the actual output with ffprobe. Check each RGB channel on a 0 to 255 scale. Mean absolute error must stay at or below 1 for PNG against reference and 5 for movie against PNG. The corresponding 16 pixel tile limits are 24 and 60. These tolerances can miss small changes or swaps of very similar pictures. Review the picture before acceptance.

Require a single mono AAC track, start within 1 ms, duration within one frame and zero-lag correlation at least 0.98 at 44.1 kHz. In every quarter second, RMS difference may be at most 35 percent of reference RMS plus 0.002 full scale. Keep hashes and JSON results private.

## S1 live prerequisites

1. Recheck the [Salad quota and availability](https://docs.salad.com/container-engine/explanation/core-concepts/overview) for 4 CPU cores, 16 GiB and one RTX 4090 per group. Use medium priority and any region only for an explicitly public bundle. Inspect the scene, scripts and every dependency. Keep the mix local. Compare local rendering before paying.
2. Use separate clean work folders with identical scene bytes. Preview the current film command for one worker first and five next. Only an approved trial may interrupt one identified group. Record the frame set before recovery. Use the recovery command above on unresolved runs before any restart. Require zero unexpected retries, no duplicate output names and the first recovered frame within 600 seconds. A new paid attempt needs a new review.
3. Proposed time limits are 1800 seconds for one worker, 900 for five and 600 for one recovery worker. Stop at the first missed limit. At USD 0.347 per worker-hour that is USD 0.6651 for 6900 scheduled worker-seconds rounded up. Reserve cleanup and storage separately. Count boot, scheduling delays, replacements, transfers and retries. Require zero open groups and objects after cleanup. Recheck after signed links expire, up to 900 seconds after the limit. Reconcile posted charges within the larger of USD 0.01 and 10 percent of the measured estimate, always inside the approved ceiling.
4. Check [R2 billing](https://developers.cloudflare.com/r2/pricing/) against actual remaining allowances. Standard has free direct egress. Budget up to USD 0.0185 per GB-month, USD 4.50 per million Class A requests and USD 0.36 per million Class B requests at 1 January 2027 rates. Count lists, writes, status polling, reads and retries. Include rounding across the billing account. Existing plans may have transitional rates. Do not assume unused free tier. Leave the trial blocked while any exposure is unbounded.

These are draft limits. They provide no spend or upload authority. Require a fresh price, approved payload, expiry, attempt count, maximum total and cleanup owner before dispatch. Preserve the existing supervised route and all historical holds.

## V1 polling rehearsal

Run this offline before changing the [supervised polling schedule](HANDOFF.md#supervised-vast-retry). The simulation uses a virtual clock and an in-memory journal. It cannot upload, rent or delete a real resource.

```sh
uv run --offline --frozen tools/gpu_canary.py --poll-drill
```

Look for `simulated=true`, `live_enabled=false` and `status=closed`. A simulated worker becomes ready at 82 seconds. Collection checks every two seconds while inventory reads wait 14 seconds between responses. Throttling at second 14 delays the next inventory read to second 34. Simulated results arrive at 118. Cleanup inherits the next read time of 132. A second throttle at 142 delays the next check to 162. Five empty observations and a final audit close the journal at 222 seconds.

The monitor requires a running worker with the expected receipt and an acceptable price before reporting success. The caller must bound network calls, verify each result, check supervisor health and run cleanup even on failure. The simulation substitutes a timer for result validation. It cannot establish independent expiry, GPU performance, storage deletion or a final bill.

## V1 controller loss rehearsal

Use the [Cloudflare handoff drill](../../../examples/vast-watchdog/README.md#controller-loss-after-a-committed-handoff) to test scheduled recovery after the controller exits. It uses a synthetic receipt committed independently of the watchdog. It cannot certify provider expiry, prove the identity of an unreceipted instance or settle charges.

To exercise a missing reply before a receipt is saved, use the [separate provider database](../../../examples/vast-watchdog/README.md#lost-reply-before-receipt-persistence). Only an empty intent originates on the laptop. Both aggregate reports must pass. The fixture has no Vast credentials and cannot qualify an actual rental.

For local crash tests and the read-only failure cases run `node --test examples/vast-watchdog/test.mjs examples/vast-watchdog/receipt-test.mjs` with Node 24. The following Python exercise covers a different case. It models a provider that enforces an expiry even when the laptop never received a creation reply.

```sh
uv run --offline --frozen tools/gpu_canary.py --loss-drill scratch/v1-loss.sqlite
```

Always choose a new journal. A simulated provider records a contract and loses the reply before boot. A separate connection uses the simulated receipt to clean up. The exercise requires compute stopped by 900 seconds, compute and disk deleted by 960 seconds and a final charge at most USD 0.10. These are hypothetical provider guarantees. The local 120 second dispatch expiry does not end a rental. A slot protects one journal only. No live adapter exists. A live implementation would need independent contract enforcement, an external durable receipt and shared attempt limits across controllers. See the [Vast evidence](../../unreal/discoveries/vast-cache.md).

## Diagnose a failed Vast frame

After [supervised cleanup](#supervised-vast-cycles-trial), inspect `last_frame_failure` in the batch report if present. It describes the latest recorded frame diagnostic. Older jobs can lack this field. Do not infer the cause of the [kitchen timeout](../../blender/discoveries/marketplace-qualification.md#kitchen-timeout) from a generic transfer outcome.

| Code | What to check |
| --- | --- |
| `WORKER_INPUTS` | Input manifest, asset transfer and digest |
| `WORKER_STARTUP` | Blender process startup and first response |
| `WORKER_DEVICE` | Expected CUDA device, Blender version and build |
| `WORKER_RENDER` | Frame request, rendering and image encoding |
| `DECLARATION_TIMEOUT` | No valid image declaration arrived before the controller deadline |
| `OUTPUT_TIMEOUT` | The controller issued a PNG grant but did not complete collection in time |

Worker reports are untrusted hints. They reuse the one-use metadata slot and contain only the frame number and a fixed stage. They cannot request a PNG upload or approve another start. Errors before the worker can reach the task, a missing reply grant or a stalled process can still give no stage. Verify deletion and charges separately. Never retry under a consumed approval.

## Use the kitchen results

For the [same public Cycles scene](../../blender/discoveries/marketplace-qualification.md#kitchen-sample-repeat), preview frames 430 to 455 with `--frame-seconds 14`. The timing check projects 364 seconds inside a 435 second render window. The estimate uses the slowest of three leases rounded up. The full range took 267.422 seconds from the first lease to the last frame on a different placement. For the [different host exercise](../../../examples/blender-studio/README.md#measure-a-harder-cycles-sequence) use the existing 15 second allowance, or 390 seconds in total. Host and driver changes can invalidate either estimate. Sample again before relying on comparable throughput or changing the scene or picture settings.

For EEVEE films use local or RunPod. [Both Vast hosts passed the textured diagnostic](../../blender/discoveries/marketplace-qualification.md#textured-eevee-on-vast) using a separate transfer wrapper. For public batch tests follow the [EEVEE procedure](#supervised-vast-eevee). Keep the 540p EEVEE measurements separate from the 1080p Cycles timing.

## Supervised Vast EEVEE

Use this route only for an explicitly requested public trial with independent frames. The [supervision, approval and cleanup steps](#supervised-vast-cycles-trial) apply to both engines. The regular film command leaves Vast outside automatic selection.

Choose a public spec and a reviewed copy of the [sample configuration](../../../examples/gpu-planning/vast-kitchen-sample.json). Match the frame numbers, project and revision to the source. Keep the pinned image and CUDA device check. The worker also needs NVIDIA graphics support. Prepare with Blender 5.3.0 and set the intended EEVEE sample count in the spec. The example uses a 960 by 540 picture.

```sh
uv run tools/blender_render.py batch prepare "$SPEC" --engine eevee --res 960x540 \
  --config "$CONFIG" --out "$JOB_DIR"
uv run tools/blender_render.py batch vast "$JOB_DIR/job.json" --run "$RUN_DIR"
```

For an authored EEVEE blend, use `batch package` with the original camera and shot metadata in the config. Check the prepared job for `BLENDER_EEVEE`, resolution, samples and frame numbers. Preflight compares the actual scene with the job. A change of engine requires new preparation and approval. The preview pins the machine and host automatically. For four or more frames follow the [short sequence procedure](#short-vast-sequences) with EEVEE lease timing including transfers. The earlier single upload diagnostic cannot predict individual lease times.

For each completed frame check `eevee_reported_backends` in the batch report. The counts for Vulkan and OpenGL should sum to the valid frame count. A missing or unexpected NVIDIA RTX 4090 graphics report blocks the PNG upload. Treat device reports as worker claims. Independently match placement and deletion receipts and compare the PNGs against frozen references. The [live replacement drill](../../blender/discoveries/marketplace-qualification.md#live-eevee-replacement) exercised a planned cancellation across two hosts. Recovery from an unexpected host failure remains untested.

The [first integrated run](../../blender/discoveries/marketplace-qualification.md#integrated-eevee-batch) passed 26 kitchen frames at 960 by 540 with 16 samples. Its slowest lease was 9.413 seconds. The approved preview allowed 12 seconds per frame. Use a fresh sample before budgeting another scene or hardware configuration.

## Rehearse EEVEE replacement

Use the [cancellation procedure](#supervised-cancellation-drill) on a fresh public EEVEE job. The kitchen drill uses 430 through 455 and `--frame-seconds 12 --cancel-after 13`. Check for 13 valid frames through 442, no open workers and 13 reported graphics backends. Verify the first placement and deletion. Check the partial export against the frozen images before continuing. Only the close-up frames 443 through 455 belong in the new job. Use `--frame-seconds 12 --replace-run FIRST_RUN` for the separate preview. Confirm a different host and machine. Check the two closed journals together and require 26 unique matching frames.

For a separate [warm Cycles rehearsal](../../../examples/blender-studio/README.md#rehearse-a-warm-kitchen-session), keep preview edits out of finished frame collections. Time a first draw, three distinct edits and restoration on one process. The [live warm drill](../../blender/discoveries/marketplace-qualification.md#live-warm-cycles) recovered a client request. That rehearsal did not establish GPU activity. The [integrated session](../../blender/discoveries/marketplace-qualification.md#interactive-vast-session) later recorded positive Blender GPU activity on five draws.

## Interactive Vast Cycles

Use `tools/blender_session.py` for explicitly requested, supervised public Cycles edits. Local and RunPod remain the ordinary session routes. The separate [Vast account, approval and cleanup rules](#supervised-vast-cycles-trial) apply. The session uses the approved job for input identity, camera mapping, allowed frame numbers, GPU, price ceiling, duration and budget. Its previews never complete batch frames.

Prepare a fresh opaque 8-bit Cycles job at full scale, with a public Vast configuration and a verified RTX 4090. For the kitchen example use the [three-frame sample](../../../examples/blender-studio/README.md#measure-a-harder-cycles-sequence). Set `JOB` to the prepared sample JSON and `SCENE` to its exact blend. Review the manifest and confirm that all assets, object names and edits may be shared. Use a fresh session name per rental. This example assumes a 600 second job.

```sh
uv run tools/blender_session.py --session kitchen-edit start "$SCENE" \
  --cloud vast --public --vast-job "$JOB" --max-seconds 600 --idle-timeout 90
```

This command previews without uploading or renting. Inspect the quote, approved frames and limits. Only after explicit approval repeat the identical command with `--authorize-spend --supervised --approve-start DIGEST`. Session and batch digests are distinct. A submitted job is single use. Keep the controller running in the foreground. In another terminal wait for `ready`, then send edits.

```sh
uv run tools/blender_session.py --session kitchen-edit status
uv run tools/blender_session.py --session kitchen-edit checkpoint original
uv run tools/blender_session.py --session kitchen-edit render --frame 443 --mode preview \
  --seed 0 --edits '{"T6_sip.lens":43}' --detach
uv run tools/blender_session.py --session kitchen-edit result "$RUN" "$REQUEST_ID"
uv run tools/blender_session.py --session kitchen-edit restore original
uv run tools/blender_session.py --session kitchen-edit render --frame 443 --mode preview --seed 0
uv run tools/blender_session.py --session kitchen-edit stop
```

Use the `run` and `request_id` returned by `--detach`. A new local client can collect that reply once without resubmitting. This requires the original controller during rendering. Checkpoints store edits for the same scene revision. Restore without `--restart`. Use `stop` when ready. `cancel` interrupts active work and ends the entire session. Both request rental deletion. Continuing requires a fresh job and approval. The session supports inspect, draft, preview, review and review-raw, up to 48 draws and 16 MiB per PNG. Production output stays on the batch route.

Review `peak_sm` for activity attributed to the matching Blender process and `card_sm` for whole-card activity. A missing value means no usable reading. Zero means no activity observed in the sampled window. A busy card alone cannot attribute the work to Blender. These are worker reports. Check the actual placement separately.

After stop or interruption verify the exact instance deletion and inventory. Use the job ID and the [transfer cleanup procedure](#supervised-vast-cycles-trial) with `state.sqlite` and `scope.json` under `scratch/blender-sessions/kitchen-edit/vast/`. A closed local server alone cannot confirm deletion. A successful summary reports `state=CLOSED` and the number of previews in `session_images`. The same summary reports `reservation_state=CANCELLED` because preview images stay outside the batch. Check the session summary and verified PNGs separately.
