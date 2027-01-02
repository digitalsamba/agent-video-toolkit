# Choosing a GPU for Blender and Unreal

Start with [the handoff](HANDOFF.md) and [command guide](USAGE.md). This plan covers provider selection, qualification and recovery. The existing [Blender release](../cloud-rendering/FINAL.md) and [Unreal trials](../../unreal/providers.md) remain the record of what ran. Planning grants no rental or transfer authority.

## What success looks like

Given a job, the toolkit shows which providers qualify, what each would cost through cleanup, and why it rejected the others. A second agent can repeat the decision from the same inputs. An interrupted controller can resume without renting twice. Keep explicit provider choices and existing local defaults. Offer automatic selection as an option.

| Workload | First route to evaluate | Evidence still needed |
|---|---|---|
| Finished public Cycles film with independent frames | Compare Salad with local and RunPod. Prefer Salad when it meets the deadline and wins on expected total cost | [Five workers completed 540 frames twice](../../cloud-render.md). [The 72-frame product clip timed out during allocation](../../blender/discoveries/marketplace-qualification.md#public-product-shot). Compare measured local time for short clips. Stock cannot guarantee a start |
| Short public Cycles range | [Supervised Vast sequence](USAGE.md#short-vast-sequences) after timing an equivalent sample | [Two distinct hosts passed the same 24 frames](HANDOFF.md#paired-vast-runs). [Cancellation and replacement passed](HANDOFF.md#live-cancellation-and-distinct-replacement). Keep Vast supervised and outside automatic selection. The [kitchen range passed 26 frames](../../blender/discoveries/marketplace-qualification.md#kitchen-cycles-range) on a different host from the sample. The first timeout remains unexplained. Allow 15 seconds per frame for a different host |
| Private Blender scene | Local or approved RunPod Secure | Keep private assets off marketplace workers |
| EEVEE | Local or RunPod for films. [Supervised Vast](USAGE.md#supervised-vast-eevee) for public trials | [Two Vast hosts passed 26 textured frames each](../../blender/discoveries/marketplace-qualification.md#textured-eevee-on-vast). [The integrated worker delivered 26 individual frames](../../blender/discoveries/marketplace-qualification.md#integrated-eevee-batch). [A second host rendered only the 13 missing frames](../../blender/discoveries/marketplace-qualification.md#live-eevee-replacement) after planned cancellation. The current Salad path falls back to CPU |
| Repeated Blender edits | Local or RunPod session, [supervised Vast](USAGE.md#interactive-vast-cycles) for public Cycles previews | [Five draws showed Blender GPU activity](../../blender/discoveries/marketplace-qualification.md#interactive-vast-session). Client reconnect and restore passed. Controller loss and speedup remain untested |
| Unreal | Local or RunPod Secure | [Two Vast hosts passed the public Vulkan test](../../unreal/discoveries/vast-vulkan.md). Check expiry, hosting rights and a private editor separately. Revisit Salad only with new graphics evidence |

The [live Blender comparison](USAGE.md#choose-a-blender-route) now reports an agent action for local timing, film quotes or supervised trial previews. Explicit provider choices and saved offers retain their own paths.

A Blender compute pass says nothing about Unreal graphics. A benchmark harness cannot qualify a different launch command. A supervised pass covers only the specific workload, provider class, image and command tested.

## Work that can proceed offline

Each row is a separately testable change. Work in dependency order. Continue on other rows when a trial needs approval.

| ID | Depends on | Build and verify |
|---|---|---|
| P1 | Baseline | Capture the current command matrix in tests. Exercise public and private Cycles, EEVEE, live edits and Unreal. Distinguish the finished film command from legacy batch submission in both studio guides and agent instructions. Make the existing Vast hold enforceable in the real submission path before any side effect. Keep preview, simulation, audit and cleanup available. Test a direct invocation with a valid approval digest and assert zero creates or uploads. |
| P2 | P1 | Define the qualification record below. Add a pure decision function and a local preview using saved offers. Filter by workload, permission to share every bundled file, device, memory, location, capacity, qualification and shutdown guarantees. Reject unknown privacy for marketplace use. Show missing evidence and how to obtain it. Test offline with no keys, stale quotes, ties, unavailable cards and an explicitly requested but ineligible provider. |
| P3 | P2 | Compare startup, throughput, queue delay, assembly, retries, transfer, storage and cleanup. Separate expected cost from maximum exposure and unknown charges. Show time to first frame for sessions and time to checked movie for films. Replay the [December measurements](../../cloud-render.md), including a short shot where startup dominates. Use measured ranges. Never infer speed from the GPU name alone. |
| P4 | P1 | Exercise existing Salad and Vast lifecycle code with fake providers and a durable journal. Record intent before create. Simulate a lost reply, late creation, duplicate callback, controller restart, missing page of inventory, stale quote, failed deletion, expired credentials and delayed bill. Recover the exact resource or block another start. Never delete unrelated resources. Preserve historical holds. Build a separate trial command disabled by default. Test that V1 authority permits only the named public canary, never a render, private payload or second launch. |
| P5 | P3, P4 | Connect preview to the Blender film command and Unreal quote path without changing defaults. Display the proposed provider, reason, rejected alternatives, files, limits and quote expiry. Bind approval to the plan. Recheck it before launch. A changed provider or wider scope requires coverage in the original approval or a fresh decision. Test that preview cannot start, transfer or mutate account state. |

## Trials and decisions

Prepare fixtures, mock failures and read current provider documentation while offline implementation proceeds. Record dates and sources. Recheck live offers immediately before proposing spend. Each trial starts with the smallest discriminating test. Stop its branch at the first failed prerequisite and record what would justify another attempt.

| ID | Prerequisite | Trial and pass condition |
|---|---|---|
| S1 | P5 | On an approved public Cycles fixture, compare one and several Salad workers using the current film command. Interrupt a worker and resume missing frames. Require every frame, correct order, image comparison, audio sync, movie QC, verified cleanup and costs. Preserve the existing supervised route while testing. |
| V1 | P4 | Recheck [Vast expiry](../../unreal/discoveries/vast-cache.md), storage and billing. Separate an offer end date from an enforceable rental deadline. Prepare an independent cleanup drill for stalled boot and laptop loss. Test only with a bounded public canary using the P4 trial command under separate trial authority. Require effective expiry and verified deletion of compute and storage. A laptop timer cannot satisfy the Unreal requirement. |
| V2 | P5, V1 | Qualify the actual Vast Blender submission command by extending the P4 command under a new approval for that exact workload. Keep general starts blocked. Rehearse a public Cycles frame, a short range, cancellation and recovery on a replacement host. Match each request to a receipt. Follow [CR-TEST-010](../cloud-rendering/BACKLOG.md) for wider use. |
| V3 | V2 | Test a real EEVEE draw and a warm Cycles session separately. Verify hardware, compare output against local references, time three edits and recover after disconnect. Promote only the passing mode. |
| U1 | P5, plus V1 for Vast | Run a public offscreen Vulkan draw on Vast, then repeat on a replacement machine. Check hardware identity and read back pixels. Reject software rendering. For Salad repeat the [failed probe](../../unreal/discoveries/salad-vulkan.md) only if a changed image, driver or host class addresses the failure. Salad can proceed independently of Vast. |
| U2 | U1 for that provider | Verify hosting rights, location, private storage, scoped access, deletion, transfer price and the independent provider deadline. Obtain explicit engine and asset approval. Compare a cold start, warm edit, snapshot restore and five second HD movie to the [RunPod reference](../../unreal/discoveries/runpod-reference.md). Require the same visual tolerances and recovery checks. |
| R1 | Per route | Repeat on a second host. Compare identical scene, versions, settings and output quality. Publish measured totals, uncertainty, failed attempts and remaining limitations. Enable only passing routes. Keep a tested switch back to the previous selection behaviour. |

## Evidence for each decision

P2 records workload, provider class, GPU model, image digest, driver, command version, supervision mode, test date, expiry, outcome and evidence link. Each trial writes a result, including failures. Expired, missing or mismatched evidence excludes a route from automatic selection. Invalidate affected records on driver, image, launch or cleanup changes and after a failed repeat. Retain the last working route.

Before requesting spend, freeze the reference frames and numeric tolerances for pixel error, recovery seconds, total runtime and cost variance. Use the existing workload tests where available. Require zero missing or duplicate output frames, zero unresolved resources and two successful runs on distinct hosts for promotion. Count a replacement run toward that requirement only when it completes the same checks. The agent reports results against the frozen criteria. The owner approves visual acceptance and changes to defaults. A failed trial stays out of automatic selection.

## Control of spend and data

* Before a trial, present one bounded proposal covering named providers, public fixture or exact private files, regions, maximum workers and attempts, hourly cap, wall time, total including storage and traffic, and expiry. Include the numeric pass criteria, the cheaper alternative and the condition for stopping. Preserve per command approvals and required preview digests. Never carry old project balances into a new trial.
* Reserve worst case cost across concurrent workers and retries before each create. Stop if the remaining ceiling cannot cover cleanup, an exposure is unknown, or a request is unresolved. On interruption recover first. Inspect all inventory pages, revoke temporary access, verify deletion and reconcile receipts. Keep estimates separate from posted charges.
* A remote watchdog may supplement provider expiry. Changing the Unreal deadline rule requires a separate documented decision. If no qualifying offer exists, leave Vast blocked and continue other work.
* Unattended rental is a separate release decision after independent cleanup, controller loss and delayed creation drills pass. Until then keep paid trials supervised. Keep private logs and receipts out of Git.
