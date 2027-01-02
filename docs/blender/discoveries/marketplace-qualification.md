# Marketplace qualification checks

2 January 2027. Keep the [supervised Cycles workflow](../../projects/gpu-providers/USAGE.md#short-vast-sequences) separate from the film command. Check [graphics evidence](../../unreal/discoveries/vast-vulkan.md) independently of a successful Cycles draw.

## Repeating a sequence

The earlier preview could exclude a prior host only during cancellation and replacement. A full supervised repeat now accepts `--avoid-run DIR` referring to a previous pinned preview. All three identifiers must differ. Reusing the approval with another exclusion, dropping it or switching placement fails. The earlier unpinned 12-frame run used the same listing as a later pinned rental. Its original host is unknown. Its charge and audit event do not contain a host ID. Excluding that later placement is useful evidence but cannot independently establish the historical machine.

Using the same public scene and real reference frames, an offline worker replay completed 49 through 60 and 63 through 82. The latter crosses the wide-to-alert cut at 73. Both assembled into H.264 previews. At 15 seconds per frame the longer range needs 300 seconds. A 255 second provisioning limit leaves 330 seconds after reserving 15 seconds for shutdown. A live quote for the repeat excluded the earlier listing and returned a USD 0.268667 hold. Quotes and replay timings cannot qualify a paid run.

The [offline journal comparison](../../projects/gpu-providers/USAGE.md#short-vast-sequences) reproduced the earlier 12-frame result with a worst channel mean absolute error of 0.0554. It checks the digest of the complete single-worker high priority Salad reference before and after the comparison. The older full film comparison uses a different reference. A simulated changed reference and an image outside tile tolerance both failed.

## Live repeat and shot change

On 2 January 2027 the supervised repeat returned all twelve frames from 49 through 60. The worst channel mean absolute error against the single-worker Salad reference was 0.0554. Against the original Vast run the error was below 0.00013. None of the twelve PNGs were byte-identical to their Vast counterparts. Verify each file against its own journal digest and compare decoded pixels across renders.

The live machine and host matched the new preview. Both differed from the later rental on the original listing. The [cancellation drill](../../projects/gpu-providers/HANDOFF.md#live-cancellation-and-distinct-replacement) provides a second check using placements recorded at the time with a separate account key. For frames 49 through 52 the new host differed from the one that actually returned those four frames. For 53 through 60 it matched the replacement. Both subsets agreed with the combined drill output within 0.00011 per channel on average. A full repeat with two independently recorded distinct hosts for all twelve frames remains unproven.

The [20-frame example](../../../examples/gpu-planning/vast-cut.json) follows the second live run with one change. It reduces provisioning from 255 to 240 seconds to allow a full minute for closure. The controller excluded the repeat placement and the live machine and host both differed. Ten wide frames precede the laptop close-up at frame 73. The preview showed the expected cut. The worst channel mean error across all twenty frames was 0.0562 or less on the 8-bit scale. Both runs passed every 16 pixel tile check. The largest rounded tile mean was zero. Both silent 1920 by 1080 H.264 previews played at 24 fps.

See [measured timings](../../projects/gpu-providers/HANDOFF.md#live-repeat-and-shot-change). Allow for about 52 seconds from the last frame to confirmed closure in these runs. The 15 seconds deducted by the sequence planner does not cover that entire interval. The transfer and cleanup hold is separate. A fresh local preparation matched the picture and execution settings and produced a different blend file digest. The two rentals used the same saved blend as the original run.

## EEVEE resume

The film worker previously inspected the graphics card at loop index zero. If another worker had finished that frame or the local copy existed, the renderer could skip the hardware check entirely. It now checks the first frame actually drawn before publishing its PNG. Tests simulate both skipped cases, software renderers and a hardware name. A local Blender 5.3.0 factory scene skipped frame 1, reported Metal and rendered two matching 480 by 270 stills. Both had channel ranges 51 through 171. This establishes local resume behaviour. Neither Vast nor Salad has a new EEVEE qualification from this test.

## Paired sequence checks

2 January 2027. The [paired workflow](../../projects/gpu-providers/USAGE.md#compare-two-complete-vast-runs) rehearsed frames 61 through 84 twice with simulated workers and the retained single-worker Salad images. Both closed journals supplied 24 frames, the previews assembled and all three image comparisons returned zero mean error as expected for replay. A separate collector check created a repeat job with only its ID and timestamp changed. Deliberately offset images that individually passed against a common reference failed the direct comparison. The checker also rejects a reused job ID, changed frame list and an alpha channel in either output.

A first preview can now require placement data. The old ordinary preview sometimes lacked machine and host fields, preventing a reliable exclusion later. A mock host change after preview stopped the start before creation. Replay cannot establish actual placement, provider cleanup, performance or live image quality.

A fresh local preparation matched the saved picture and execution settings. At 10:44 UTC two read-only previews using the saved blend returned different listings, hosts and machines. The first quoted USD 0.457778 per hour and a USD 0.227083 hold. Excluding that placement returned USD 0.432222 per hour and a USD 0.267365 hold. Each plan left 60 seconds for closure. These quotes are temporary and neither reserves capacity. No upload or rental occurred during preview.

## Live paired sequence

2 January 2027. Two verified Vast RTX 4090 hosts each completed Disk Panic frames 61 through 84 in one supervised attempt. Both rendered the same saved Blender 5.3.0 scene with Cycles, CUDA, 64 samples, OpenImageDenoise and opaque 1920 by 1080 output. The first run excluded the previous 20-frame placement. The second excluded the first. Each live receipt matched its preview through a separate account key. Listings, machines and hosts differed. The worker scripts, bootstrap, image digest, frame range, scene and settings matched. Only the job ID and creation time changed between the two job files.

The [paired checker](../../projects/gpu-providers/USAGE.md#compare-two-complete-vast-runs) verified 24 distinct frames per journal. The worst channel mean absolute errors against the frozen Salad reference were 0.0561131 and 0.0561141 rounded up. Between the two Vast runs the maximum was below 0.000128. Each limit was 1 on an 8-bit scale. The maximum rounded 16 pixel tile mean was zero across all comparisons against a limit of 24. No corresponding PNGs were byte-identical. Both silent 24 fps H.264 previews showed twelve wide frames followed by twelve close-ups beginning at frame 73.

The two hosts matched within tolerance for [one second of supervised public Cycles footage](../../projects/gpu-providers/HANDOFF.md#paired-vast-runs). The film preview now reports the largest tested length separately from the 48-frame command limit. Measure other scenes before quoting. These trials provide no coverage for sustained film throughput, unattended operation, private inputs, EEVEE or Unreal.

## Kitchen timeout

2 January 2027, controller revision `7b9176d4`. The [public kitchen exercise](../../../examples/blender-studio/README.md#measure-a-harder-cycles-sequence) used the invented Mara fixture and a fresh fit. The saved scene had 257 objects and 85,040 mesh faces counted over mesh objects, compared with 172 objects and 11,898 faces for the earlier Disk Panic blend. This describes scene geometry. It cannot predict GPU time.

The first draft assumed a cut at 394. The compiled shot list put the change from the laptop side view to the close-up at 443. The final job used 430 through 455, thirteen frames per camera. A local sandboxed launch found no Metal device. Running with GPU access on the M4 returned 26 RGB PNGs at 1920 by 1080 with Blender 5.3.0, Cycles, 64 samples and OpenImageDenoise. The frame calls took 465.844 seconds in total, averaging 17.917 seconds and ranging from 16.565 to 20.644 seconds. Frames 430, 443 and 455 ran first. All 26 camera and picture checks also passed in the pinned Linux image without a GPU. Simulated workers replayed the local images through the sample and range controllers. The range assembled into a silent 26-frame H.264 preview at 24 fps.

**The live sample failed.** A verified RTX 4090 reported 24,564 MB of GPU memory and driver 570.195.03. A separate inventory key matched the machine and host to the pinned offer. The provider reported running and the first frame lease started after 73.7 seconds. Frame 430 timed out after 181 seconds with no accepted image declaration or issued PNG grant. Sampled GPU utilisation was zero. The controller marked the job failed and the worker closed after 306.55 seconds. Frames 443 and 455 never leased. That plan ended without a second Cycles rental. The 26-frame range remains untested on Vast.

The recorded transfer outcome cannot distinguish a bootstrap, device, render or network fault. The worker did not report its stage in this version. The [updated diagnostic](../../projects/gpu-providers/USAGE.md#diagnose-a-failed-vast-frame) ran on the [later sample](#kitchen-sample-repeat). Only offline tests exercised the error messages.

## Live EEVEE diagnostic

2 January 2027. One different verified RTX 4090 host ran the [EEVEE diagnostic](../../../examples/blender-studio/README.md#check-eevee-hardware) through the film worker's draw function. The pinned Blender 5.3.0 Linux image reported build `02f0899d78e3`, NVIDIA Corporation, GeForce RTX 4090, Vulkan and driver 595.91.07 from the provider. The controller independently matched the live receipt, machine and host. The remote task generated its scene from code. No kitchen files were sent to this host.

The first local control returned grey background pixels at 13 instead of black. Setting the world shader strength to zero corrected the fixture. The Metal control then returned two valid images while failing the NVIDIA device check as expected. The same pinned Linux image on the laptop reported llvmpipe and stopped before publishing a completed frame.

On Vast the two 128 by 128 draws took 4.025 and 0.042 seconds inside the worker. A red emissive cube moved from left to right. The checker required two frame events in order, the run challenge, PNG digests, expected hardware strings and expected pixels within one code value outside a two-pixel antialiasing margin. An additional comparison against local Metal found zero differing RGB pixels across both complete images, including the edges. The reservation journal held the watchdog and cost records only. The two images came from the diagnostic transcript.

This passes a basic headless EEVEE draw on one host. The scene uses flat emission. The [textured trials](#textured-eevee-on-vast) extended coverage to lighting, materials, shadows and motion. At this stage the supervised command accepted Cycles only.

## Textured EEVEE controls

2 January 2027. The [textured sequence](../../../examples/blender-studio/README.md#compare-a-textured-eevee-animation) reused the saved public kitchen blend. The M4 rendered all 26 frames in 9.617 seconds summed across the film worker's frame calls at 960 by 540 and 16 EEVEE samples. The silent H.264 preview contained 26 frames at 24 fps. The first thirteen showed the side camera and the remaining thirteen the close-up. The worker reported two linked packed textures and eight lights with shadows enabled. The earlier Cycles run used 1920 by 1080 and 64 samples, so these times cannot isolate the engine choice.

For an offline test of the comparison logic, the pixel sources were Metal renders and the device records were synthetic. An unchanged local repeat matched exactly. Disabling shadows gave a worst channel mean error of 20.20 and tile error of 175. Removing image textures gave 27.66 and 255. Both failed. Swapping the images at 441 and 442 while keeping the frame numbers in order gave 0.0763 or less and 4. Both numeric limits alone would accept that swap. The neighbouring pose check rejected it. This test assumes continuous motion. Do not apply it to animation holds.

The pinned Linux image running offline on the laptop reported llvmpipe and the film worker refused to publish the first frame. A separate local transport rehearsal checked the saved blend digest, kept both temporary transfer URLs out of Blender's environment and returned all 26 image records through a simulated upload. The updated Cycles controller also replayed frames 430, 443 and 455 through a simulated worker. None of these local results qualifies a live rental.

## Kitchen sample repeat

2 January 2027, revision `810eff7f`. A fresh supervised sample on a different verified Vast RTX 4090 matched its live machine and host receipt. It reported 24,564 MB and driver 580.178.04. The first lease started after 58.86 seconds. Frames 430, 443 and 455 took 39.99 seconds together, with a slowest lease of 13.52 seconds. Closure took another 51.85 seconds. All three PNGs matched the frozen Metal references within tolerance. The worst channel mean error was 0.0121 and the largest tile error was 22 against limits of 1 and 24.

The new worker completed normally. The failure messages remain tested by simulation only. This run cannot explain the earlier timeout or attribute the difference to a driver. Use 14 seconds per frame for a new preview of this exact scene. The [subsequent range](#kitchen-cycles-range) used a fresh approval.

## Textured EEVEE on Vast

2 January 2027, revision `810eff7f`. Two distinct verified Vast RTX 4090 hosts passed the [public kitchen diagnostic](../../../examples/blender-studio/README.md#compare-a-textured-eevee-animation). Each fetched the same saved blend and checked its digest. Both reported Vulkan on the pinned Blender 5.3.0 build. The provider reported drivers 570.158.01 and 595.99.02 respectively. A separate inventory credential matched each live machine and host to its receipt.

Each host delivered 26 distinct 960 by 540 PNGs at 16 samples. All frame numbers, digests and neighbouring poses passed, including the cut at 443. Each silent H.264 preview contained 26 frames at 24 fps. The sums of the reported frame calls were 6.074 and 6.326 seconds. For total worker time including startup, transfer and closure see the [full worker measurements](../../projects/gpu-providers/HANDOFF.md#supervised-kitchen-repeat).

| Comparison over frames 430 to 455 | Worst channel mean | Maximum rounded tile mean |
| --- | ---: | ---: |
| First host against Metal | 0.031090 | 1 |
| Second host against Metal | 0.031071 | 1 |
| Second host against first | 0.000160 | 0 |
| Acceptance limit | 1 | 24 |

An independent array comparison of the decoded RGB pixels also checked adjacent poses. The largest unrounded tile differences were 0.6640625 against Metal and 0.015625 between hosts. In all three comparisons, every corresponding frame differed by at least one pixel.

This qualifies the supervised public diagnostic for this shot. It used the film worker draw function and a separate transfer wrapper with one bounded reply for the whole animation. The test did not exercise per-frame delivery, cancellation or resume for EEVEE. Keep film routing on local or RunPod until the production path can verify those behaviours.

## Kitchen Cycles range

2 January 2027. One verified Vast RTX 4090 on a different host from the successful sample returned all 26 public frames from 430 through 455. The first saved job still selected an older interval. The local fingerprint check caught the missing references before any rental. The corrected range reused the sample blend and picture settings. It passed an offline replay before live dispatch.

At 1920 by 1080 with 64 samples, the first lease began after 15.98 seconds. The sequence took 267.422 seconds including delivery, followed by 51.829 seconds to closure. Mean and slowest lease times were 10.285 and 10.878 seconds. The largest channel mean error against the frozen Metal frames was 0.012494 and the largest rounded tile error was 22. The three overlapping frames also matched the earlier Vast sample with channel mean error below 0.00004. The silent H.264 preview contained 26 frames at 24 fps. The change to the close-up occurred at 443.

The longest single supervised Cycles range is now 26 frames. The longest repeated range on distinct hosts remains 24. Neither result explains the original timeout or predicts throughput on a different host.

## Integrated EEVEE batch

2 January 2027. The [supervised command](../../projects/gpu-providers/USAGE.md#supervised-vast-eevee) now accepts explicitly prepared EEVEE specs and packaged EEVEE blends. The kitchen spec compiled successfully at 960 by 540 with its default 32 samples. For comparison with the earlier diagnostics, the live job instead used a saved EEVEE copy of the public kitchen scene at 16 samples. The controller packaged that copy with the original shot metadata. Its local Metal draws matched all 26 frozen reference frames exactly. Real Blender preflight rejected both directions of engine mismatch.

On a third RTX 4090 placement distinct from both diagnostic hosts, Blender 5.3.0 reported Vulkan after each draw. The controller checked graphics metadata before issuing each PNG grant. The 26 image declarations and 26 PNGs completed through the normal batch channel. Each frame from 430 to 455 matched the local control and both [earlier diagnostic sequences](#textured-eevee-on-vast), including all neighbouring pose checks. Against Metal the maximum channel mean error was 0.031090 and the maximum rounded tile error was 1. The H.264 preview contained 26 frames at 24 fps.

The first lease started after 16.662 seconds. The sequence took 108.133 seconds, with a mean lease of 4.159 and a maximum of 9.413 seconds including transfers. Closure took another 51.789 seconds. These timings include individual frame delivery. The earlier diagnostics uploaded all frames together. Keep the 540p EEVEE results separate from the 1080p Cycles measurements.

This qualifies one supervised public batch on this scene. The device report comes from the worker. It cannot authenticate a host. Missing graphics evidence on frame two stopped a simulated job after the first valid frame. A separate simulation cancelled after three frames and delivered only the missing fourth frame on another placement. Live EEVEE replacement, extended sequences and private or unattended use remain outside this result.

## EEVEE replacement and warm Cycles controls

2 January 2027, based on `d949365b`. The [EEVEE rehearsal](../../projects/gpu-providers/USAGE.md#rehearse-eevee-replacement) used the same saved kitchen blend and local images as the integrated batch. The first simulation put the second job outside its asset directory and stopped before dispatch. Keeping both job files beside the blend let the simulated controller accept 430 through 442, cancel and export only the missing 443 through 455 to another simulated host. Collection verified all 26 unique frames.

The [warm control](../../../examples/blender-studio/README.md#rehearse-a-warm-kitchen-session) uses frame 443 from the public Cycles scene. The initial 50 mm choice reproduced the original camera exactly. Changing the middle edit to 43 mm made all three edits distinct. Two local Blender 5.3.0 runs at 1280 by 720 with 12 samples gave identical decoded pixels for the five corresponding views. The final restored view matched the original. The first reconnect simulation launched a second client after receiving the PNG. The revised client reads the saved request token before the upload grant. Tests exercise a missing client response, guard exit, changed process, expired deadline, damaged transfer and cleanup errors.

The offline results use simulated provider responses. The controller stays online during the client disconnect. Neither a real worker replacement nor a warm marketplace session follows from these controls alone.

## Live EEVEE replacement

2 January 2027, revision `bb29537b`. The [planned cancellation](../../projects/gpu-providers/USAGE.md#rehearse-eevee-replacement) used the same saved kitchen EEVEE blend as the [single worker run](#integrated-eevee-batch). The controller accepted frames 430 to 442 and cancelled before requesting 443. Exit code 2 accompanied a cancelled journal with 13 valid frames and no open workers. The partial export matched both the local Metal controls and the previous single worker output.

After verified deletion, collection produced a new job for 443 to 455. An independent inventory view matched both live placements to their offers. Listing, host and machine all differed. The replacement delivered the first missing frame 60.87 seconds after the original worker closed and the last after 108.16 seconds. Each journal recorded 13 attempts and 13 Vulkan declarations. The merged export had 26 distinct frames in order, including the cut to the close-up on 443. All neighbouring pose checks passed. The worst channel mean error across both comparisons was 0.031090 and the worst rounded tile error was 1. The silent H.264 preview contained 26 frames at 960 by 540 and 24 fps.

This covers a deliberate stop and a separately approved replacement with a working controller. It provides no evidence of automatic failover during a lost machine or a controller outage.

## Live warm Cycles

2 January 2027, revision `bb29537b`. A separate supervised RTX 4090 rental ran the [fixed edit diagnostic](../../../examples/blender-studio/README.md#rehearse-a-warm-kitchen-session) on the public kitchen scene. It reused the marketplace channel and watchdog. The job journal reserved the worker. The five previews were stored separately from batch frames. Each request used frame 443, 1280 by 720 pixels and 12 samples. The worker reported one session token, a stable Blender process ID and consecutive draw numbers 1 through 5.

| View | Request seconds | Worker render seconds |
| --- | ---: | ---: |
| Original | 9.381 | 3.119 |
| 35 mm | 6.174 | 3.058 |
| 43 mm with reconnect | 8.270 | 3.059 |
| 65 mm | 9.206 | 3.063 |
| Restored | 8.119 | 3.060 |

The local editing client exited after dispatching the middle edit. A new process read the saved token before the controller granted the PNG upload. It collected the pending result without resubmitting. The controller, watchdog and worker stayed online. Timings cover dispatch through client acknowledgement, excluding rental startup, post-response cleanup and image comparison.

All five images matched the local CPU controls within tolerance. The worst channel mean error was 0.005232 or less and the worst rounded tile error was 1. Each edit changed the view. Decoded pixels after restoration matched the original exactly.

**Acceleration remains unverified.** Independent placement and the Blender startup check confirmed the RTX 4090 and CUDA configuration. None of the five post-render checks returned a Blender compute context. The original check returned the same empty result for a missing tool, a failed query or no visible Blender row. It cannot distinguish these causes or establish CPU fallback. A subsequent change samples process activity during the request and separates missing observations from zero percent activity. The [integrated session](#interactive-vast-session) subsequently tested that monitor live.

## Interactive Vast session

On 2 January 2027 the normal [session command](../../projects/gpu-providers/USAGE.md#interactive-vast-cycles) kept one Blender 5.3.0 process open on one verified Vast RTX 4090. A separate inventory read matched the selected machine and host. The controller became ready in 22.25 seconds. We used the public kitchen scene, Cycles frame 443, 1280 × 720, 12 samples and seed 0.

| Lens | Render seconds | Request seconds | Peak Blender SM | Peak card SM |
| --- | ---: | ---: | ---: | ---: |
| 50 mm baseline | 3.825 | 7.359 | 15% | 19% |
| 35 mm | 3.749 | 7.714 | 15% | 0% |
| 43 mm with reconnect | 3.740 | 7.294 | 22% | 27% |
| 65 mm | 3.737 | 7.303 | 26% | 0% |
| 50 mm restored | 3.725 | 7.258 | 15% | 3% |

Request times include polling, transfers and PNG checks. The client exited after submitting the 43 mm edit. A second client fetched its reply once. The five ordinals were consecutive. The controller and worker stayed online throughout.

All five requests reported a Blender compute context and positive streaming multiprocessor activity from the matching process ID and name in NVIDIA pmon. Whole-card dmon uses different sampling windows and recorded zero twice. These are worker reports during requests. They establish observed GPU activity for this test without measuring CPU speedup or individual kernels.

The local session reproduced the frozen references exactly. Across the five remote images the largest channel mean error was 0.008655 or less and the worst rounded tile error was 1, within limits of 1 and 24. After checkpoint restoration 55 of 921,600 pixels differed from the remote baseline by at most one channel level. This qualifies supervised public previews on the tested path. Private jobs, unattended sessions and recovery after controller loss remain outside scope.

## Public product shot

On 2 January 2027 the [phone orbit](../../../examples/blender-product-shot/README.md#public-cycles-phone-orbit) exercised a studio scene with two app stills and an imported mug. The first batch preparation failed. The saved scene still depended on a card PNG outside the job directory. Preparation now packs explicitly declared screen stills under the spec directory. The resulting job contained one blend. A separate local test removed the original screen and verified the rendered colour.

The local film worker rendered the complete packed scene on Metal in about 213 seconds. The three-second clip used Blender 5.3.0, Cycles at 64 samples, 1280 by 720 and 24 fps. The camera check reported a readable screen for the full orbit. We froze frames 1, 36 and 72 before the Vast start and all 72 before the Salad submission.

One supervised Vast 4090 returned all three samples. The independent account view matched the pinned host and machine. The maximum absolute channel mean error against local controls was 0.081011 or less. The largest unrounded 16 by 16 tile mean error was 0.207032 or less. The worker journal closed in 106.254 seconds including deletion checks. These samples do not establish full-film throughput.

The comparison recommended a single high priority Salad worker at USD 0.44 per hour. A direct preview succeeded, then stock fell to zero before staging. The command stopped before any upload or creation. The next inventory read showed no groups and two available slots. We added an [optional stock wait](../../projects/gpu-providers/USAGE.md#wait-for-salad-stock). A separately authorised start passed both stock checks without needing the new sleep path. The provider confirmed the group and all seven stop actions. It still showed one allocating replica after the local render duration had passed.

**Salad timed out with zero frames.** The last independent read, with 98 seconds left of 981, still showed allocation. No worker status arrived before teardown. The older controller printed a zero cost estimate from a missing start time. We now report incomplete timing and require a billing check. This was an allocation failure, with no speed or image data from Salad. The advertised capacity and ten-minute startup estimate both proved unreliable for this submission.

The local silent H.264 file passed all 72 timestamp and decoded image checks against its source PNGs. Maximum decoded channel mean error was under 0.966. For comparable short clips, time a local frame and compare the estimated local finish with startup alone before proposing a marketplace film. Keep the supervised Vast sample and the full film decision separate.
