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
