# Public Vulkan on Vast

2 January 2027. The owner approved a supervised public diagnostic with a one-time exception to the provider shutdown rule. No editor, private scene, cache or inbound port was supplied. The independent shutdown rule remains in effect for Unreal. The [placement investigation](vast-cache.md) and [window measurements](provider-preview.md#public-probe-preparation) still apply.

**Two hosts passed.** The corrected public probe returned four native Vulkan draws across two different RTX 4090 hosts. See the [repeat](#repeat-on-a-third-host). This does not qualify an Unreal Editor rental.

## First probe returned software pixels

The 30 GB rental used one verified RTX 4090 at USD 0.446667 per hour with USD 0.268667 held. An independent inventory check matched the approval, machine, host and contract. The worker reported driver 620.73.04 and 24,564 MiB. The same machine had just completed the replacement Cycles frames. This made a useful check of the distinction between compute and graphics.

The [pinned Debian Python payload](../../../examples/unreal-studio/vast_probe.py) at revision `17942849` requested graphics, display, compute and utility. The public diagnostic returned a bounded transcript through one temporary write slot. The controller used the existing local reservation journal and watchdog. The scheduling record closed without a Blender render. Use the diagnostic transcript to judge graphics.

* The NVIDIA ICD manifest was present. Vulkan loader diagnostics reported a missing `libXext.so.6` and skipped `libGLX_nvidia.so.0`.
* The command `vulkaninfo --summary` exited successfully with only llvmpipe. The NVIDIA adapter appeared separately under OpenGL.
* Both 128 by 128 triangle PNGs passed independent digest and pixel checks. Both were CPU Vulkan draws. The [offline report](provider-preview.md#check-public-graphics-logs) correctly rejected the host configuration.

The controller stopped after this failure. Both inventory views were empty and the audit log matched the creation tag and deletion. One temporary response slot was used. No project assets were staged.

## Dependency check

Running the pinned Linux amd64 image locally with the original Debian package list reproduced the missing Xext library. Installing [libxext6](https://packages.debian.org/bookworm/amd64/libxext6/filelist) allowed the process to load Xext, EGL and the Vulkan loader. The revised public payload installs that package and checks Xext, EGL and NVIDIA GLX on the host. A second disposable local container ran the revised payload end to end. Both returned PNGs passed independent pixel checks. The report rejected the CPU adapter as expected. The local run established the dependency change. Only the subsequent rental established a working hardware draw.

## Corrected probe on a different host

After reviewing the failure, the owner authorised the unused second attempt with the Debian dependency fix. Three catalogue refreshes lost their selected listing before submission. No create was sent for those previews. Two offers were present across three consecutive read-only searches. The final rental cost USD 0.57 per hour with USD 0.251219 reserved. Both probes together held USD 0.519886 against USD 0.60 planned. Separate account reads confirmed different listings, hosts and machines.

At 05:48 UTC the second worker reported an RTX 4090 with driver 570.158.01 and 24,564 MiB. Xext, EGL and NVIDIA GLX loaded. Vulkan enumeration reported no loader errors and showed both the NVIDIA device and llvmpipe. The hardware adapter reported vendor 4318, discrete GPU, Vulkan and no translation. Both hardware draws passed the independent full pixel check. Their PNGs were byte-identical to the [RunPod Secure reference](runpod-vulkan.md). The CPU draws were excluded. The transcript arrived about 50 seconds after reservation and the worker closed at 101 seconds. Both account views confirmed deletion and the audit log matched the receipt.

![Reference matched by both 128 by 128 Vast draws](../../../examples/unreal-studio/vulkan-4090.png)

The machine, driver and package list all changed between the failed and passing probes. The successful result does not isolate a single cause. It covers the offscreen triangle only. Private placement, licence approval and provider shutdown remain open. No editor launch or change to automatic routing follows from this result.

## Repeat on a third host

At 06:23 UTC on 2 January 2027 the same corrected payload ran on a third verified machine and host, excluding both earlier Vulkan placements. The controller reserved USD 0.231037 against a USD 0.30 plan at USD 0.493889 per hour. The transcript arrived after 31 seconds. The worker closed after 82 seconds. Both inventory views were empty and the account history matched the creation tag and deletion.

The RTX 4090 reported 24,564 MiB and driver 595.99.02. Xext, EGL and NVIDIA GLX loaded. Vulkan listed NVIDIA and llvmpipe without loader errors. The two native NVIDIA draws were byte-identical to the Secure reference with a maximum channel difference of zero. The CPU results were excluded. This establishes repeatability for this small offscreen test across two driver versions. No editor files went to Vast.

Several listings disappeared from the broad catalogue between preview and dispatch. A query filtered by the saved machine found the exact listing again. The supervised Blender drill now uses this narrower query when rechecking a pinned machine. Keep the original filters and check the returned listing, host, price and machine against the approval. A changed offer still fails. Temporary inventory errors during the search occurred before submission. Only one rental was created.

## Recheck the evidence

Generate the fixed public argument array offline with `uv run examples/unreal-studio/vast_probe.py`. The output cannot rent a GPU. The supervised test wrapped those arguments in a temporary controller that returned only diagnostic lines through a single signed 65,536-byte write slot. The controller used the existing Vast reservation and cleanup lifecycle with a separate local accounting record. It never staged Blender files. The scheduling placeholder was cancelled on worker closure. The independent evidence comes from the graphics transcript and the provider receipts.

Run `uv run tools/unreal_benchmark.py graphics-report PROBE_LOG` against one ordered transcript. Require two valid hardware draws and compare their digest to the reference. The report keeps `unreal_verified` false. Keep presigned links, logs and receipts private.

At 05:59 UTC both temporary graphics slots were verified absent after expiry. The account audit found no remaining rentals or graphics objects. Vast showed USD 0.014 on the passing contract. The first charge had not posted. See the [combined closeout](../../projects/gpu-providers/HANDOFF.md#graphics-and-cleanup-closeout).
