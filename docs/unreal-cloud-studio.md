# Unreal cloud studio

Living specification and implementation plan, 15 December 2026. Target UE 5.9.0. Keep a product stage open, change one creative decision and judge the returned frame on the laptop. One jointed character and a short interior have draft evidence. Public streaming and distributed rendering remain outside the tested workflow.

## Where to start

| Goal | Start here | Evidence |
|---|---|---|
| Light a primitive set | Add an optional surface to a cube, cylinder or sphere | [Interior lighting and edit recovery](unreal/discoveries/night-call.md) |
| Edit a performance in Sequencer | Add a layered head turn or manual focus keys to a clip | [Native take comparisons](unreal/discoveries/native-takes.md) |
| Check moving contacts and sequence features | [Physical acting](unreal/discoveries/physical-acting.md) | [Character finishes](unreal/discoveries/character-finishes.md) |
| Prove a pickup, carry and release before moving it to Unreal | [Carry a mug between two stands](blender/discoveries/carry-shot.md) | Local Blender only. The action has not been imported into Unreal |
| Render scanned trees and ground plants with wind | [An oak wood at dawn](unreal/discoveries/oak-wood.md) | `lib/unreal_studio/foliage.py` packs assets, places instances and sets the wind |
| Bring a soft character and a simulated cloak from Blender | [A cloaked walker](unreal/discoveries/cloaked-walker.md) | `lib/blender/skin_cloth.py` puts cloth on bones, `lib/blender/ground.py` plants a walk on uneven ground, `lib/unreal_studio/skinned.py` holds two render fixes |
| Check that a walk looks like a person's before paying to render it | [A recorded walk](blender/discoveries/recorded-walk.md) | `lib/blender/recorded_walk.py` turns a motion capture clip into a long straight walk. Rendered in Unreal, with what to check before renting |
| Compare a jointed performance | [Beacon walkthrough](../examples/unreal-studio/README.md#compare-two-beacon-performances) | [Timing checks](unreal/discoveries/beacon.md) |
| Direct a fresh product shot | [Blank stage and selection journal](../examples/unreal-studio/README.md#direct-a-new-radio-shot) | [Managed authoring trials](unreal/discoveries/managed-authoring.md) |
| Reuse one set across episodes | [Shared set timings and review](unreal/discoveries/short-series.md) | Separate restore, editor, capture and retrieval time. |
| Operate an existing cloud take | [Runpod lifecycle commands](../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) | [Startup measurements](unreal/discoveries/managed-startup.md) |
| Render the original product locally | [Install prerequisites and open a disposable stage](../examples/unreal-studio/README.md#start-a-private-stage) | [Mac editor results](unreal/discoveries/metal-stage.md) |
| Check whether a host can change lighting | [Two-frame smoke command](../examples/unreal-studio/README.md#one-command-editor-check) | Compare both images and check the graphics adapter. A passing doctor only finds a build. |
| Save a new performance from a restored worker | [Cloud retake](unreal/discoveries/cloud-retake.md) | [Portable replay](unreal/discoveries/portable-replay.md) |
| Reopen a saved native performance | [Use the private snapshot store](../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) | [Portable replay](unreal/discoveries/portable-replay.md) |
| Move a take between machines | [Save and restore](../examples/unreal-studio/README.md#restore-the-speaker-in-a-fresh-project), then [replicate](../examples/unreal-studio/README.md#copy-a-saved-take-to-private-storage) | [Blender speaker across two GPU leases](unreal/discoveries/speaker-leases.md) |
| Finish a series from rendered plates | [Check shot overlap, animal timing and sound](unreal/discoveries/season-one.md) | Local compositing and scheduled release checks |
| Evaluate a cloud editor | Read the [provider runbook](unreal/providers.md#private-deployment-runbook) and [known registry failures](unreal/discoveries/epic-images.md) before the [private staging procedure](../examples/unreal-studio/README.md#stage-the-pinned-private-editor) | [Runpod render and recovery](unreal/discoveries/linux-stage.md) passed for primitives. Budget and verify shutdown before renting anything. |

## Decision 1. Keep the editor on one machine

```
director -> agent -> CLI -> private project mailbox -> editor tick -> Metal, Vulkan or DX12
                        <- JSON + named PNG         <- camera capture
                       -> sheet -> human or agent choice -> checkpoint
```

First prove a local round trip. Then qualify a private Linux host for graphics before considering a lease. Try a Windows graphics workstation if Vulkan, drivers or authoring plugins block the shot. Split production workers only after measuring repeatable project restores. Keep an editor alive across changes and keep accepted work outside its lifetime. Never treat a successful CUDA test as a rendered frame.

## Acceptance

1. Doctor identifies the editor build. An absent installation still permits offline planning and tests.
2. On one editor PID inspect a level, change the key, check two different images, compare six views and save the choice. Restart and check scene and pixels.
3. Export an original Blender prop, check its physical dimensions, material and orientation in the editor. Animate a camera for 150 frames at 30 fps. Inspect the clip and check it with QC.
4. Repeat on a quoted, authorised worker. Measure time to local pixels, reconcile charges and verify termination. The Linux primitive and Blender speaker passed. Measure laptop round trips separately.

## What is ready

Start with the [walkthrough and rendered sheets](../examples/unreal-studio/README.md), [local evidence](unreal/discoveries/metal-stage.md), [provider decision and cost gates](unreal/providers.md) and [interchange and character plan](unreal/interchange.md).

| Question | Evidence and boundary |
|---|---|
| Can an agent drive a warm editor and see edits? | Yes on Mac and Linux RTX 4090. The controller inspected actors and assets, changed lights and camera parameters, captured different stills and restored a baseline on one PID. A human or multimodal agent must inspect the files. |
| Can it use Blender assets and create a movie? | One original rigid FBX with reconstructed finishes, a Cine Camera Actor, a Level Sequence with camera cut and five seconds of Movie Render Queue footage passed Mac and Linux tests. The separate [Beacon trial](unreal/discoveries/beacon.md) covers a jointed mechanical character. The [moving step trial](unreal/discoveries/managed-step.md#mac-and-linux-comparison) matched two locked performances on Mac and Linux. |
| Can work survive shutdown? | Local map, sequence and JSON checkpoint survived. The [speaker snapshot](unreal/discoveries/stage-restore.md) restores saved packages into a fresh local project. A [synthetic snapshot](unreal/discoveries/stage-restore.md#replicating-across-data-centres) survived Pod deletion and a change of data centre. A fresh Linux editor on the same Pod also replayed a real snapshot. A [speaker replay](unreal/discoveries/speaker-leases.md) after Pod deletion matched all eight actors and the original snapshot digest in a different data centre. A [radio trial](unreal/discoveries/managed-authoring.md) restored a new shot across two leases. A local interruption test blocked a mixed map and sidecar. Crash consistency across packages remains open. |
| Which provider, at what cost? | One [Runpod RTX 4090](unreal/discoveries/runpod-vulkan.md) returned a synthetic Vulkan image twice at $0.89 per GPU hour. The [cloud movie trial](unreal/discoveries/linux-stage.md) used about $0.28 of GPU and temporary disk at quoted rates. The SSH adapter assumes an existing supervised host. The separate [Runpod controller](../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) can start a trusted snapshot after explicit budget and rate checks. |

### Repository baseline

At 71f042b, [PR 322](https://github.com/digitalsamba/agent-video-toolkit/pull/322) keeps a checked Blender scene open, measures iterations and owns Runpod receipts. [PR 327](https://github.com/digitalsamba/agent-video-toolkit/pull/327) adds a grip adjustment with contact checks. Keep those authoring constraints in Blender. Reuse its session locks, atomic JSON, hashing, latency statistics and labelled sheets. Use [the review method](blender/performance-review.md) to agree a goal, limit, selected take and reason. A green tile means a usable file. It says nothing about acting.

Use Remotion for titles, UI, charts and the final edit. Choose the [Blender route](blender.md) for existing rigs, validated contact and offline assets. Choose Unreal for editable staging and warm camera tests on a qualified host. Combine them with baked assets and approved rendered clips. Keep an original shot specification and uncompressed frames for finishing. See [QC](qc.md) before delivery. The registry lists tools as experimental. A working session still needs direction. No unattended video job is registered.

## Controller contract

Only the controller launches an installed full editor. The generated private project includes its own Python startup module. No Python packages are installed into Epic. The supervisor owns a lock, random run directory, deadline, idle counter and heartbeat. Each client serialises a single request under the run, writes JSON by rename and correlates a random ID. A Slate post-tick callback runs editor calls serially on the game thread. A screenshot or queue completion yields to later ticks. An independent experiment holds a lock through restoration. Timeouts leave pending work visible. Inspect before retrying. Stopping may discard unsaved changes. This is a trusted single-user filesystem protocol. It has no daemon listening for incoming commands.

* Request fields are op and id plus a full bounded scene for apply or capture. A camera has position, target and lens in mm. A point light has position, RGB and intensity. Static meshes take positive XYZ scales. Positions use cm. See [the concrete schema](../lib/unreal_studio/stage.py). No arbitrary Python, console input, URL, upload or engine object path is accepted over the relay.
* Inspect reports actual actor labels, classes and locations alongside the last managed scene and project asset paths. Treat manual edits as divergence. A complete apply reconciles toolkit actors in place when types match. Use a dedicated Stage project. This is not a general editor for existing maps.
* Checkpoints are immutable JSON takes. Save persists the current map and a stage-state.json sidecar. A saved sequence binds the current Camera, so save before authoring a cut. Restore before regenerating derived work. Stop and start after a crash. Verify components and images after recovery. No undo or guarantee of transactionality across map, material, sequence and JSON files.
* Results include elapsed seconds, IDs or paths and image hashes. Project logs stay private. CLI errors are separate from editor tracebacks. Run `uv run tools/unreal_controller.py --help` for operations. The defaults are 600 s idle and 1800 s overall including startup. Under hard interruption the local editor can outlive its controller. Verify child exit. A provider deadline is separately mandatory.

## Decision 3. Editor control and alternatives

Research checked 15 December 2026 against [Epic's 5.9 release](https://www.unrealengine.com/news/unreal-engine-5-9-is-now-available?lang=en) and the installed build. Pin that exact build and plugin set for repeatability. The product stage ran on Mac and Linux. Other bridges and Windows remain to be tested.

| Interface | Use and trade-off |
|---|---|
| [Editor Python](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python) and Editor Utility Widgets | Python can author assets, levels, cameras and tracks inside the editor. Widgets suit a human preview panel. A one-shot Python commandlet is good for batch metadata or import checks. It does not provide our persistent Slate viewport. Packaged games do not run this editor bridge. |
| [Epic Unreal MCP](https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor) | First-party editor server in 5.9, local HTTP with serial game-thread tools, extensible toolsets and no default authentication. Observed auto-start on this installation. The project requests it off. Evaluate opt-in local exploration separately. A remote studio should never forward the general editor port. |
| [Remote Control](https://dev.epicgames.com/documentation/unreal-engine/remote-control-quick-start-for-unreal-engine) | Presets expose selected controls nicely for virtual production. Broad object calls need access controls. Packaged use needs explicit runtime setup and cooked references. It cannot replace editor asset factories. |
| [chongdashu/unreal-mcp](https://github.com/chongdashu/unreal-mcp) | MIT, C++ plugin and Python client, actors and Blueprints, README targets 5.5+ and calls it experimental. Repository snapshot showed 33 commits. Requires a plugin build and a trusted editor connection. No tested 5.9 unattended guarantee. |
| [runreal/unreal-mcp](https://github.com/runreal/unreal-mcp) | [MIT](https://github.com/runreal/unreal-mcp/blob/main/LICENSE), Node with Python remote execution, README reports 5.4+, 24 commits in snapshot. Easy to extend but grants general editor scripting. Leave remote execution off. Neither commit count establishes maintenance or reliability. |
| Native editor module or runtime | A C++ module can add delegates, stable typed operations and richer GPU telemetry if Python proves insufficient. Rebuild against every target. A cooked runtime can play prepared sequences, change exposed parameters and render supported passes, but arbitrary authoring, reimport and saving editor packages require editor services. |

The initial interface is the CLI because it records complete changes, bounds calls and works without another server. Use an authenticated workstation stream for manual material graph work, troubleshooting dialogs and judging motion. Pixel Streaming adds signalling, encoding and continuous bandwidth. Measure human benefit before enabling it. For AI stills the cost to measure is request through local decode. The editor's own [automation framework](https://dev.epicgames.com/documentation/unreal-engine/automation-test-framework-in-unreal-engine) can later exercise native plugins and compare maps on pinned machines.

## Picture and motion

[Sequencer scripting](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-scripting-in-sequencer-in-unreal-engine) authors a possessable camera and transform channels. [Movie Render Queue](https://dev.epicgames.com/documentation/unreal-engine/movie-render-pipeline-in-unreal-engine) consumes a saved level and sequence. New per-job settings avoid editing a production preset. Keep PNG proof and delivery separate. Movie Render Graph is a candidate for reusable shot overrides, layers and output branches once regular queue results are stable.

| Profile | Aim on warm infrastructure | Current scope |
|---|---|---|
| inspect | under 2 s | 640 by 360 camera viewport, rough framing |
| draft | 1 to 5 s | 960 by 540 camera viewport, compare lights and colour |
| preview | 5 to 30 s | five-second queue example, deferred PNG, default sampling. Screenshot preview exceeds this target here |
| review | 30 to 120 s | [Local hd trial](unreal/discoveries/hd-review.md) at 1920 by 1080, four spatial samples. Exposure control remains open |
| production | measured per scene | [Local linear EXR trial](unreal/discoveries/linear-exr.md) with a fixed exposure chart. [OCIO chart check](unreal/discoveries/ocio-chart.md) on CPU. Display calibration and separate passes remain open |

The stills show stronger edges and faceting than the queue frames. A viewport can change exposure between requests. For review lock filmback, shutter, aperture, focal distance, exposure and display transform. Record texture streaming completion, screen percentage, scalability, TSR history and engine and render warm-up. Test motion blur with the intended shutter. Change spatial and temporal samples independently. Record ghosting and noise before increasing either. Verify OCIO transform with a chart, alpha with a composite and supported passes against the chosen renderer. Path tracing is a separate convergence trial. Do not promise alpha or arbitrary AOVs across deferred, Lumen and path tracing.

Expand the fixed product orbit to target bounds and compare lens, dolly, crane, follow and handheld curves with one variable changed. Borrow Blender's projected bounds and line-of-sight checks. Recompute them for the actual Unreal projection, sweep the camera for collision and trace to several points on the subject at cuts and between keys. Inspect start, extremes and end. The present capture guard only detects flat or wrongly sized files. Use the [managed selection workflow](../examples/unreal-studio/README.md#direct-a-new-radio-shot) for a signed orbit from a reviewed view. Without an angle the local sequence command still uses the preset.

## Project storage and measurement

Use [local studio storage](studio-storage.md) for private archives and reviewed retention. See [stage retention findings](unreal/discoveries/stage-retention.md) for the difference between duplicate frames and eligible cleanup.

Keep source FBX, textures, animation, licence record and export script as immutable inputs. Retain the uproject, Content including external actors, Config, custom source and plugin versions, sidecar and checkpoints. Use `uv run tools/unreal_benchmark.py manifest > scratch/first.json`, then repeat with `--previous scratch/first.json` after saving and stopping. It reports changed hashes, bytes and removals. Review Config for secrets before any transfer. The private marker is local trust state. For the example stage give restore a destination that does not exist. Do not execute untrusted startup scripts. Keep engine builds and compiled plugins separately pinned. Intermediate, Saved logs, local user state and Derived Data Cache are excluded. Copy accepted frames out of Saved separately. DDC accelerates shader and asset rebuilds. It cannot recover source work.

Use private content-addressed snapshots with a manifest committed last and validated by rereading every hash. The [snapshot tool](../examples/unreal-studio/README.md#restore-the-speaker-in-a-fresh-project) saves locally and can replicate a take to a mounted private directory. The wider benchmark manifest only reports deltas. For a future approved transfer use the R2 client in tools/file_transfer.py with a private bucket and scoped access. Avoid its public fallback services. A provider volume is a cache, never the only copy. Git LFS with locking suits a small private team. Consider Perforce for concurrent binary editing and large depots. Keep engine binaries and project assets outside this public repo.

Run the reference stage twice on a cold machine and twice on the same editor. Keep the hardware, engine build, plugin hashes, OS, RHI and driver, CPU, RAM, VRAM, storage, resolution, viewport fps and utilisation samples with each report. Time provisioning, install, DDC, project load, shader completion, import, modifications, capture, transfer, decode, queue and encode separately. Supervisor startup combines several of these. It cannot isolate shader time. The probe samples NVIDIA and Vulkan when available. It cannot certify graphics. The remote relay adds round trip time. Record actual idle seconds and posted GPU, storage and transfer charges. Use the same scene, framing, resolution and warm state before comparing Blender. The existing [kitchen results](blender/benchmarks/kitchen.md) have a different workload.

For a ten-minute trial start a stopwatch at the warm request, agree on a useful difference, count only visually accepted alternatives and include review time. Supply the actual window and attributable bill to `uv run tools/unreal_benchmark.py report REPORT --window 600 --useful COUNT --posted-usd TOTAL`. Add `--finished-seconds` only for accepted footage. Missing costs remain null. Never multiply a short capture rate to claim ten minutes of useful work. Furnished interior, skeletal shot, Lumen, hardware RT and cold cloud benchmarks remain open.

## Licence and release boundary

**Research, not legal advice.** Read the [current Epic agreement](https://www.unrealengine.com/eula/unrealengine), [5.9 changes](https://www.unrealengine.com/news/whats-changing-in-the-unreal-engine-eula-with-5-9) and the actual terms your organisation accepted. The December 10 update covers qualifying rendered files that need no engine at playback as royalty-free Linear Products, including commercial distribution. Users working solely on those products have a seat exception. A separate exception covers groups below $10 million gross revenue in the previous 12 months including advances and fundraising. Seats count humans responsible for agents. Check mixed interactive work, live broadcasts, hosted platforms, legacy agreements and custom licences separately. Older threshold summaries are inadequate for 5.9.

Epic changed source-sharing terms in 5.9. Fork notices, release forms, Engine Product conditions and third-party rights still matter. Source access through an Epic account or authorised repository does not by itself clear a public binary or container release. Our operational choice is a privately installed build for an authorised operator. No engine distribution, keys, private plugins or example projects from Epic. Review hosted platform conditions before giving customers access. Use privately scoped backups and images with no baked credentials. No account terms accepted on behalf of the operator.

[Fab Standard](https://www.fab.com/eula) allows incorporation and private collaboration subject to terms. Check each listing, Reference Only limitations, attribution and other licences. Do not publish standalone assets. Check [MetaHuman terms](https://www.metahuman.com/license), performer permission, voice and likeness rights, AI training restrictions and plugin seats separately. Directing a scene is distinct from training a model. Keep restricted inputs and screenshots away from external inference until rights are clear.

For batch delivery, follow the [offline Movie Render Queue goals](projects/unreal-rendering/ROADMAP.md). Keep interactive authoring on one host.

## What to do next

1. Repeat the idle and interrupted save checks on another host. Test a network loss during a request. Require an explicit private deployment decision before a paid test.
2. Repeat the [first ten-minute study](unreal/discoveries/managed-authoring.md) after measuring a batched review. Record missing features and cost discrepancies before extracting a generic GPU lease. Do not enable provisioning on mock evidence.
3. The [local gaze and subframe trial](unreal/discoveries/focus.md) passed for one rigid hand and two eye targets. The [listening study](unreal/discoveries/listening.md) compares two reaction timings with identical sound. The [dialogue scene](unreal/discoveries/dialogue-scene.md) checks voice timing across cuts. Verify exposure and the local linear preset on a second host. Only then consider hybrid distribution. Match engine and plugins, hash all inputs, warm caches, distribute shots before frames and test overlaps for history and simulation differences.

For every significant discovery update this page or add a linked note in docs/unreal/discoveries/ before ending the session. Capture objective, revision, environment, attempts, failures, cause, outcome, reproduction, evidence, limitations, next practice and official sources. Label research, single observations, repeated verification, recommendations and superseded advice explicitly. Keep project critique private. Promote repeated findings to a test, helper, preset or skill.
