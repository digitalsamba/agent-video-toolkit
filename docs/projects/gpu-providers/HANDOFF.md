# GPU provider handoff

Updated 2 January 2027. [PR #595](https://github.com/digitalsamba/agent-video-toolkit/pull/595) covers P1 through P5 and the subsequent Blender and Unreal qualification work from `c7a709c4`. Start with [usage and recovery](USAGE.md), [the roadmap](ROADMAP.md), [Blender closeout](../cloud-rendering/HANDOFF.md) and [Unreal studio](../../unreal-cloud-studio.md).

## Next session

For supervised public Cycles previews use the [interactive session guide](USAGE.md#interactive-vast-cycles) and check [the live result](#interactive-vast-cycles-on-2-january-2027).

Start with [the live comparison](USAGE.md#compare-live-catalogues). For public independent Cycles frames check high priority Salad stock and the Vast trial screen. Use [the latest routing checks](#agent-routing-and-frame-recovery) before assuming a provider can accept work.

S1 and V1 preparation is complete. Read [the rehearsal and trial limits](USAGE.md#s1-rehearsal-for-disk-panic) and [the new Vast screen](../../unreal/discoveries/vast-cache.md#v1-recheck-on-1-january-2027). The first [S1 trial](#s1-allocation-timeout-on-1-january-2027) missed the single-worker deadline. Keep the medium priority route out of automatic selection. The [high priority retry](#s1-high-priority-retry-on-1-january-2027) completed both films and recovered the interrupted share. Reconcile the itemised bill and investigate repeated work before promotion. The [supervised Vast sequence](#live-short-sequence) and [live replacement drill](#live-cancellation-and-distinct-replacement) delivered twelve checked frames each. Keep using the separate supervised command. The first [public Vulkan probe](../../unreal/discoveries/vast-vulkan.md) fell back to CPU. The corrected probe passed on two different hosts. See the [two-key comparison](#two-key-comparison-on-2-january-2027) for the account history. Require evidence of independent expiry and residual storage limits before enabling general launches. Keep ordinary Vast starts disabled. The separate [supervised Cycles trial](USAGE.md#supervised-vast-cycles-trial) needs its own approval.

| State | Work | Evidence |
|---|---|---|
| Done | Local baseline at `c7a709c4` | 233 tests in seven modules |
| Done | P1 | The new approved Vast test reproduced a start with an HTTP double before the fix. Both submission and transport now refuse. Preview and previous lease recovery remain available |
| Done | P2 | Saved offer comparison covers privacy, placement, stock, hardware and dated qualification. Explicit choices cannot silently fall back |
| Done | P3 | The [historical exercise](USAGE.md#try-a-replay) selects Salad for 540 frames and local for five. Illustrative timings cannot certify new work |
| Done | P4 | The single probe simulation ran locally. Failure tests cover provider replies, ownership, receipt recovery, delayed bills and storage cleanup |
| Done | P5 | Tested a real Blender pack and a blank Unreal archive preview with synthetic offers. Only test doubles exercised paid command paths |
| Awaiting settlement | S1 | Medium timed out in allocation. High completed one and five worker runs with live recovery |
| Warm, email and [controller loss](#independent-scheduled-recovery-on-2-january-2027) drills passed | [V1 Cloudflare watchdog](../../../examples/vast-watchdog/README.md) | [Lost reply drill](#lost-creation-reply-on-2-january-2027) passed with two databases. [Tagged lookup](#live-request-tag-verification) matched one real receipt. Off-host deletion, storage and expiry remain open |
| Supervised benchmark passed | V1 | Standard launches remain blocked pending independent expiry and storage evidence |
| Supervised handoff passed | V2 | [Four frames before cancellation and eight on a replacement host](#live-cancellation-and-distinct-replacement). No general film promotion |
| One hardware pass | U1 | [Vast returned two matching native draws](../../unreal/discoveries/vast-vulkan.md). Repeat the corrected configuration on a different host. Keep both marketplaces out of editor selection |
| Supervised previews passed | V3 | [EEVEE frame replacement](#eevee-replacement-and-warm-cycles-session) and [interactive Cycles](#interactive-vast-cycles-on-2-january-2027) on public inputs |
| Preparation only | U2 | Historical holds remain in place |
| Per route | R1 | Requires trial evidence and review |

## Repeat after each change

1. Pick a ready row. Write the failing case, implement the smallest change and rerun the focused tests. Recheck the baseline before moving on.
2. Use Claude CLI with Opus for an independent review of the public patch and tests. Include failure and rollback cases. Resolve findings, review revisions and record the result. Keep personal data, logs, account details and private paths out of review material.
3. Record the date, revision, changed behaviour, checks, unresolved questions and next action here. For Unreal add failed attempts and reusable evidence to [discoveries](../../unreal/discoveries/). Keep raw receipts and machine identifiers private.
4. If blocked, record the missing evidence and continue other eligible work. Group decisions for the owner when no independent work remains. Prepare changes locally. Follow the repository review and permission workflow before publishing or merging.
5. For a live trial, follow the spending and cleanup rules in the roadmap and studio guides. At studio handoff run the storage audit. If a rental is unresolved, prioritise recovery and report promptly.

## Local checks

From the repository root with dependencies installed, run the following. Extend the list with new tests as they land.

```sh
export UV_CACHE_DIR=scratch/uv-cache
PYTHONPATH=tests/python uv run --offline --frozen python -m unittest \
  test_vast_receipts test_vast_exposure test_blender_market test_blender_vast test_blender_preflight test_blender_submit test_cloud_render \
  test_unreal test_unreal_cloud test_unreal_salad test_unreal_graphics test_unreal_recovery \
  test_blender_budget test_blender_audit test_blender_durable_recovery test_blender_recovery_host \
  test_gpu_plan test_gpu_routing test_gpu_canary test_gpu_trials test_gpu_approval test_blender_batch test_blender_plan \
  test_blender_release test_blender_session test_blender_vast_session test_unreal_dialogue_cloud test_unreal_pair \
  test_unreal_reference test_unreal_warm
uv run --offline --frozen tools/copy_lint.py docs/projects/gpu-providers/*.md
```

## Decision log

1 January 2027. Opus reviewed the plan. Moved the restricted trial entry point ahead of the first Vast rental, specified qualification records and required measurable pass criteria before requesting a trial.

Opus found no remaining blockers on the second review. Include GPU model in the evidence and numeric acceptance limits in each proposal.

1 January 2027. Opus reviewed P1 through P3 and the P4 through P5 revisions. The tests now include an otherwise eligible Vast offer, explicit rejection versus uncertain creation, early deletion, a lost delete reply and recovery with both storage and compute records. The [Unreal note](../../unreal/discoveries/provider-preview.md) records the archive and placement checks.

The local storage audit flagged low free space and scratch above budget. No files were removed. Preserve approvals, unresolved receipts and older trial holds. No live trials, account changes, uploads or publications took place.

Final local verification on 1 January 2027 passed all 414 tests in the module list above. The catalog parsed, the public copy checks passed and the final Opus review reported no blockers. Recovery keeps a corrupt frame in storage for inspection. A lost creation reply without a matching launch marker still needs a manual account check.

### S1 and V1 preparation on 1 January 2027

Base revision 7088c313. All 425 tests passed. Two Opus reviews covered the public trial code. A regression test reproduced the risk of treating a recorded deletion intent as acknowledgement after a crash. Recovery now records acknowledgement separately. A database write failure after creation reports the receipt privately. Terminal expiry before dispatch consumes the attempt. The second review found no offline blocker. Follow-up checks added full-rate audio, display tags and smaller picture tiles. No live adapter, rental, publication or transfer of scene data.

S1 used three local packs from the December Cycles exercise. All were 540 frames at 1080p24 and 64 samples with no external assets reported. The spec matched Disk Panic. The three scene files differed in bytes, so use a single frozen scene for the new trial. Both historical Salad renders used five workers. The new offline checks compared all 1080 PNGs with the RunPod sequence and decoded both movies. Worst per-channel mean absolute error was 0.02286 for PNGs and 1.018 for decoded film on a 0 to 255 scale. Both audio correlations exceeded 0.99945. Simulated one and five worker assignments recovered only frames 1 and 2, then 433 and 434 respectively. Live cancellation and actual single-worker timings remain untested.

The read-only Salad sample at 20:58 UTC had seven medium priority RTX 4090s at USD 0.347 per worker-hour and enough available replica quota for five. Keep quota details private. Previous [startup times](../../cloud-render.md) ranged from 40 to 420 seconds. The film command estimated 13.7 to 91 minutes on one worker and 4.34 to 26.2 on five. The draft limits deliberately allow a slow run to fail. Refresh prices before any approval. Do not treat this sample as a current quote.

V1 exercised a lost creation reply, stalled boot, a separate simulated cleaner, disk cleanup and delayed settlement. Tests reject a late stop, missing or late disk removal and an absent or excessive bill. The simulated deadline and receipt log are assumptions. No qualifying short offer was found. Keep the existing supervised routes and all historical holds.

### S1 allocation timeout on 1 January 2027

At revision 948d84f2, the supervised film command requested one medium priority Salad RTX 4090, four CPU cores and 16 GiB for 1800 seconds. Both previews used identical Disk Panic scene bytes. The local audio stayed on the controller. The live request used the public Cycles scene at 64 samples, 540 frames and 1080p24. The 21:15 UTC check reported four available at USD 0.347 per worker-hour. The provider confirmed the stop schedule. At 21:32 the estimate was two. Every observed group state was allocating, including the last check with 56 seconds remaining. No worker heartbeat or frame arrived. The controller used the final seconds for cleanup and confirmed deletion at 21:45 UTC.

The [availability estimate](https://docs.salad.com/container-engine/explanation/core-concepts/overview) did not predict placement. Record time to first frame as a timeout, with no throughput sample. Do not mix this run into an average of successful startup times or claim a rendering failure. The [billing FAQ](https://docs.salad.com/container-engine/explanation/core-concepts/faqs) excludes allocation time. Observed running time was zero, with USD 0 estimated compute pending settlement. Both inventory checks were empty and the exact R2 prefix contained zero objects after deletion. The five-worker comparison, interruption and recovery did not run. No new qualification.

### S1 high priority retry on 1 January 2027

A separately approved retry used the same public scene, Blender 5.3 and the supervised film command at 948d84f2 with high priority RTX 4090s at USD 0.44 per worker-hour. The timer includes startup, transfer and remote cleanup. MP4 times include local encoding from the start of staging, before the independent quality check. All amounts are provisional.

| Workers requested | First frame home | Film command through remote cleanup | MP4 ready | Estimated compute |
|---|---:|---:|---:|---:|
| One | 204 s | 20.0 min | 20 min 19 s | USD 0.114 |
| Five, one interrupted | 54 s | 8.3 min | 8 min 34 s | USD 0.185 |

The controller received all 540 numbered frames once in each final folder. Both films passed [the frozen checks](USAGE.md#s1-rehearsal-for-disk-panic). Worst PNG channel mean absolute error was below 0.023, decoded movie error below 1.019 and audio correlation above 0.99945. Both were 22.5 seconds, H.264 with mono AAC, sRGB transfer and BT.709 matrix and primaries. Keep human visual approval separate.

The five workers reported starts at 51, 61, 70, 116 and 321 seconds. The controller had 13 frames when we requested a stop for worker one. The client raised a transport error. A separate read matched the receipt and confirmed stopped 12 seconds later. Of 108 assigned frames, 95 still needed recovery. They arrived between 143 and 269 seconds after the request. Other workers reported all 95. No replacement was rented. The final status samples contained 741 timings for 539 distinct frame numbers, including 202 repeated measurements across workers. Timings are incomplete and overlap. Count accepted files separately. Investigate sharing unfinished ranges without making all helpers start from the same end.

The [Salad stop endpoint](https://docs.salad.com/reference/saladcloud-api/container-groups/stop-container-group) accepts a request with HTTP 202. An empty 202 reproduced the error locally. The live response body was not captured. The narrow follow-up fix accepts an empty 202 only for Salad stop. Continue checking identity, state and deletion separately. Opus found no blocker. All 426 regression tests passed.

The controller can count an externally stopped worker until group deletion. Do not equate its estimate with posted charges. R2 reported no billable usage after the runs. Both Salad inventories and each temporary prefix were empty after cleanup. Keep automatic selection disabled pending settlement, review and qualification evidence. This exercise covers the supervised public Cycles path only.

After the signed links expired, both inventory views returned zero matching groups and all three temporary prefixes were empty. The final check finished at 22:47 UTC.

### Cloudflare cleanup drill on 1 January 2027

All 16 watchdog tests passed. Wrangler validated the fixture bundle and imported the schema locally. Miniflare executed the scheduled handler against D1 with zero outbound requests for the fixture and one intercepted inventory and deletion pair for the mock provider. The initial browser authorization timed out. Device authorization succeeded. See the [synthetic drill](../../../examples/vast-watchdog/README.md#hosted-synthetic-drill) for the account initialization step after error 10063.

The hosted Worker ran in fixture mode without a Vast key. The first observed check removed the synthetic instance 466 seconds after seeding, **346 seconds past the two-minute deadline**. D1 recorded absence at 526 and 586 seconds and zero remaining fixture rows. The schedule was new. This measures first activation and cannot predict steady-state delay. The laptop polled read-only status after seeding. No real provider deletion, laptop outage, disk cleanup or billing was tested.

The Worker and consumed D1 slot remain deployed for inspection. After the drill the API returned an empty cron list and disabled public and preview URLs. Keep V1 blocked. The next rehearsal needs a recent scheduled heartbeat before arming a fresh timed fixture. Require independent receipt recovery, alert delivery, bounded compute and storage and approval before any live trial.

### Cloudflare warm drill on 1 to 2 January 2027 UTC

A separate private Worker and fresh D1 database waited through initial trigger propagation. Two scheduled checks arrived 60 seconds apart. The arming transaction required a check no older than 30 seconds. The [report](../../../examples/vast-watchdog/report.sql) passed for the two-minute synthetic lease.

| Observation | Seconds from arming |
|---|---:|
| Watching | 54 and 114 |
| Deadline | 120 |
| Deletion attempt and acknowledgement tick | 174 |
| Empty inventory | 234 and 294 |

The delay was 54 seconds versus 346 in the cold drill. This single observation cannot bound future lateness. Times are recorded at tick start. No actual provider calls or charges were measured. The completed schedule was removed and both public and preview URLs were disabled. Preserve both D1 records. Use a fresh database and unused name for any repeat.

The first version of the recording trigger changed the D1 write count. The local Cloudflare runtime caught a false concurrency failure that SQLite unit tests missed. The deployed Worker checks the returned revision instead. The operator and insertion trigger enforced 30 seconds even though the initial hosted readiness view allowed 45. The consolidated schema uses 30 throughout. Both runtime paths and 28 offline tests passed. Opus reviewed the gate and the offline notification inspector.

The [receipt investigation](../../../examples/vast-watchdog/README.md#if-the-rental-reply-is-lost) found a creation event but no guarantee of the required fields. No webhook, external alert or live credential was installed. Next obtain evidence of the actual structured receipt fields and delivery timing, test an independent missed-check alert, and verify provider expiry and residual costs. Keep Vast starts disabled.

### V1 ownership, independent alerts and exposure on 2 January 2027

* **Ownership.** The read-only account check found no existing webhooks. The released instance creation notification has no payload schema in the type catalogue. Eleven historical instance charge rows in the sampled period had both source and label. They cannot establish that the same information reaches a webhook in time. Keep lost receipts unresolved. No Vast settings or prior holds changed.
* **Alerts.** A separate private fixture deployment has the [Healthchecks integration](../../../examples/vast-watchdog/README.md#independent-email-alarm). Its public URL, preview URL and schedule were disabled at deployment. See the [completed email drill](#external-email-drill-on-2-january-2027). A local Cloudflare runtime intercepted synthetic success pings. Opus flagged ignored HTTP 200 responses. Tests reject unknown and rate-limited checks. No email delivery claim follows from a Worker log.
* **Exposure.** At 00:11 UTC [the read-only screen](../../../examples/vast-watchdog/README.md#exposure-if-the-controller-and-watchdog-both-fail) priced ten of 63 sampled Blender offers that met the shape filter. None had 20 to 60 minutes left. The cheapest hourly quote modelled USD 0.110139 for 15 minutes or USD 316.751153 to its listed end. The smallest running cost to listed expiry was USD 201.358975. These scenarios exclude network charges and later stopped disk. They are neither bills nor guaranteed maxima. See the [separate 160 GB screen](../../unreal/discoveries/vast-cache.md#2-january-2027-screening). Keep V1 blocked.

Run `node --test examples/vast-watchdog/test.mjs`, the local runtime check in its README and `PYTHONPATH=tests/python uv run python -m unittest test_vast_exposure` alongside the baseline. The full targeted Python run passed 430 tests.

### External email drill on 2 January 2027

The operator confirmed both the DOWN and UP emails on a dedicated Healthchecks check. The private fixture had no rental or simulated lease. The Worker sent empty success pings. Disabling the Cloudflare trigger tested silence, without an explicit failure ping.

Two accepted deliveries 60 seconds apart preceded the disable request. Four more arrived during propagation. The operator confirmed DOWN after a measured gap of over three minutes. The first accepted recovery ping came 548 seconds after the last pre-outage ping. A second followed 60 seconds later. The 548 seconds measure the gap between pings, including operator and trigger delays. They do not measure email latency.

After recovery the trigger list was empty and public and preview URLs were disabled. The operator confirmed pausing Healthchecks. Four additional pings received HTTP acknowledgements during final schedule propagation, including pings after the reported pause. Confirm the check remains paused if automatic resume is enabled. The last observed gap exceeded 90 seconds. Do not treat this inactive drill as continuous monitoring. Before any future use verify the encrypted binding, schedule, fresh acknowledgements, active check and notification route.

This establishes email delivery for a missed heartbeat and recovery. No provider shutdown, real instance ownership, hard cost limit or storage cleanup was tested. Keep Vast starts disabled.

### Two-key comparison on 2 January 2027

The [independent contract lookup](../../../examples/vast-watchdog/README.md#independent-contract-lookup) found 36 audit rows visible to both configured keys on the same account. The 12 distinct creation contract IDs all had later delete events. Both inventories were empty. Eight IDs matched the primary Blender journal within its worker lifetimes. Four others matched the earlier receipt files in a separate read-only comparison. Eleven historical instance charge sources matched audit creation IDs. No receipt appeared in the outstanding request's window. Absence cannot establish zero spend or complete retention. Leave all prior holds unchanged.

Synthetic tests cover a lost response, later changes, identity conflicts, renamed resources, duplicate pages and overlapping journal windows. This work corroborates historical ownership and produces a review candidate only. No off-laptop audit credential, automatic adoption or live V1 start was enabled.

The [wider search](../../unreal/discoveries/vast-cache.md#contract-lookup-and-residual-costs-on-2-january-2027) did not establish any all-inclusive maximum. The [provider question](../../../examples/vast-watchdog/README.md#draft-question-for-provider-support) is an unsent draft. Do not resend earlier enquiries. Opus reviewed the code and suggested the independent account check, exclusion of known receipts from unresolved windows, separate handling of other launch keys and stricter market filters.

### Supervised public Vast trial on 2 January 2027

A separately approved supervised experiment allowed one RTX 4090, a 15-minute target and USD 0.50 planned spend with residual risk accepted. The standard Vast launch hold remained in place. The private one-shot benchmark used the public Fireside scene, pinned Blender 5.3 image and frames 49, 181 and 334. The local watchdog shared the laptop's network. Neither Cloudflare nor Healthchecks was armed for this trial.

At 01:14 UTC the refreshed quote was USD 0.408333 per hour with 30 GB disk. The 15-minute scenario with transfer and staging allowances was USD 0.184813. The independent recovery key matched the returned receipt to the creation audit entry and exact inventory label about 1.1 seconds after dispatch. The primary reply was available. This did not test a lost receipt.

No running state or frame was observed. The controller polled inventory every two seconds plus transfer time. Cleanup began during startup and the cleanup exception masked the original trigger. Vast acknowledged deletion about 57 seconds after dispatch. Rate limiting was confirmed during cleanup by HTTP 429 and an exhausted allowance. The controller and local guard competed for reads. After pausing the redundant poller, six inventory reads ten seconds apart alternating keys were empty. Both keys confirmed a single create and delete event for the contract. The initial storage sweep and the sweep after upload-link expiry were empty. At 01:21 the charge entry matched the ID and label and showed zero across compute, disk and transfer. Keep the reservation pending settlement.

For another approved trial use one inventory reader at a time, separate frame polling from status polling, allow time for rate-limit recovery, preserve the original error and never resubmit a create. The toolkit now classifies transient listing failures before rejecting incomplete inventory. A failed read cannot establish absence. Recheck partial, unauthorized and rate-limited responses in the marketplace tests.

### Supervised Vast retry

At 01:23 UTC on 2 January the approved retry used one RTX 4090 at USD 0.381667 per hour. The 15-minute scenario with transfer and staging allowances was USD 0.179448. Both scenarios together came to USD 0.36426 against the USD 0.50 plan. These estimates do not guarantee a billing limit.

The trial controller waited at least 14 seconds between status polls and backed off for 20 seconds on transient errors. It checked object storage separately about every two seconds and allowed only one cleanup process at a time. These timings worked for this run. The shared marketplace code now recognises throttled inventory reads as transient. It still rejects partial results and never repeats a create on HTTP 429.

The second key confirmed the receipt about one second after dispatch. From controller start, the worker was running by 82 seconds, all files arrived by 118 seconds and Vast acknowledged deletion by 129 seconds. Blender 5.3.0 Cycles used OptiX at 1920 × 1080 with 64 samples. Frames 49, 181 and 334 took 8.206, 6.367 and 6.389 seconds respectively. All three passed the CPU comparison with SSIM of 0.999982, 0.999954 and 0.999938 against a minimum of 0.999. The worker reported 34.87 seconds elapsed.

Six inventory checks ten seconds apart alternated between the two keys and found no instances. The standard launch hold remains in place. This run exercised neither lost-receipt recovery nor off-laptop shutdown.

At 01:29 UTC the post-expiry staging sweep was clean. Both keys showed empty inventories and one creation and deletion per contract. The first charge still showed zero. The retry rose from USD 0.008 to USD 0.029 (GPU 0.028, disk 0.001, transfer zero). The quote prorated through deletion acknowledgement was only USD 0.01367. The charge rows gave day boundaries for both timestamps, so the difference remains unexplained. Keep both reservations pending settlement.

### Supervision rehearsal on 2 January 2027

After `e1948b9e`, the [polling rehearsal](USAGE.md#v1-polling-rehearsal) reproduced separate result collection and inventory polling with throttles at startup and cleanup. The first replay exposed simultaneous handoff reads. Opus flagged that burst, the need to retry inconsistent counts and an inaccurate simulated lookup during cleanup. The revised rehearsal keeps the read delay through handoff and reports the simulated worker until deletion succeeds. Opus rechecked the fixes. The 450 Python checks passed.

Vast account audit, receipt lookup and historical absence review now use the same pagination and identity checks. Cleanup retries transient listing inconsistencies and refuses incomplete evidence. Both configured keys passed the updated empty inventory lookup at 01:39 UTC. The two posted charges still totalled USD 0.029. No rental or upload occurred in this rehearsal.

Keep the launch hold. See [local cleanup recovery](#local-cleanup-recovery) for the controller and watchdog changes. Independent expiry and storage evidence remain open. The virtual clock does not enforce provider deadlines.

### Local cleanup recovery

2 January 2027, following `9a6fcecb`. The [operator procedure](../cloud-rendering/OPERATIONS.md#recover-an-interrupted-worker-cleanup) covers controller and watchdog contention, diagnostic history and interrupted deletion. A separate lock per worker lets other workers shut down independently. A waiting process rereads the original journal after acquiring ownership. The controller records its failure phase before teardown. Read-only reports show approved categories without labels, receipts or exception text.

Tests reproduced competing deletion and a receipt timeout hidden by cleanup failure. Separate local processes then exercised suspension, normal completion and owner death after acknowledgement. Opus flagged indefinite lock waits, lagging inventory and missing diagnostics. The second review found no remaining defect in the patch. A further test confirmed that reissuing a deletion preserves the original acknowledgement and reservation. A lost retry reply also retains the prior acknowledgement. Opus checked this final case and all 457 Python regression tests passed locally.

No cloud rental was used for these tests. This work covers local marketplace reconciliation. A suspended owner can outlast all watchdog attempts. A host outage, a divergent journal or a provider that never deletes the worker still requires separate recovery. Keep Vast starts disabled pending independent expiry and storage safeguards.

### Independent scheduled recovery on 2 January 2027

Following `b88f46f4`, the [hosted handoff exercise](../../../examples/vast-watchdog/README.md#controller-loss-after-a-committed-handoff) separated an unreceipted lease from the synthetic dispatch record. The isolated Worker had a D1 binding and fixture mode only. No provider or notification credential was supplied. The local dispatch process exited after committing the handoff. Subsequent laptop queries observed progress without driving cleanup.

The first scheduled check arrived around eight minutes after the initial deployment. The Worker was updated before that first check. The database was still empty at the update. Two fresh checks 60 seconds apart preceded the reservation. At 02:08 UTC the controller recorded the intent and committed the fixture receipt one second later. The scheduled Worker attached it and observed the matching instance 53 seconds after arming. Deletion was acknowledged at 173 seconds, 53 seconds after the deadline. The independent checks at 233 and 293 seconds confirmed absence. The report returned `loss_passed=1` with zero remaining fixtures. After disabling the trigger the Cloudflare API returned zero schedules, public URL disabled and preview URL disabled. Retain the private database and inactive Worker for review.

Opus identified a direct receipt update that could imitate recovery. The drill now requires a scheduled claim, preserves its observations and rejects a direct update. A tick before dispatch can disqualify the timing result even if the eventual cleanup succeeds. Tests cover that case and abrupt controller exit before dispatch, after commit and before commit. The shared watchdog rejects partial inventory and restarts the absence interval after a failed read. All 41 Node tests, four local runtime scenarios and 457 Python regression checks passed.

This establishes recovery after a committed synthetic handoff. The laptop stayed online for read-only observation. A real creation can succeed before a separate receiver durably stores the receipt. That gap still needs an authoritative provider record binding the original request to the contract, or independent enforcement of a provider deadline. Keep unresolved holds and leave general Vast launches disabled. The fixture did not test real disk deletion, billing or notifications.

### Lost creation reply on 2 January 2027

Following `eda6f925`, a [separate provider database](../../../examples/vast-watchdog/README.md#lost-reply-before-receipt-persistence) removed the shared transaction from the earlier fixture. The private scheduled Worker consumed a dispatch slot before asking the simulated provider to create a contract. The local controller supplied only an intent and exited before dispatch. The Worker discarded the provider response. The simulated provider chose the contract ID and timestamp. Only its audit and inventory could supply a recovery candidate. The tests include a committed request that raises a transport error and an interrupted request that creates nothing. Neither can trigger another dispatch.

On the real account both independent views agreed on 14 historical creations with 14 later deletion records. Inventory was empty. All 14 creations had the same default client User-Agent and none met the new exact tag requirement. The read-only Python helper generates a fresh dispatch tag with each intent and refuses missing, changed or reused tags. It has no launch or deletion path. Do not treat caller-supplied metadata as provider authentication. The [observed limitations](../../../examples/vast-watchdog/README.md#observed-request-metadata) apply even to exact matches.

Opus identified missing partial evidence, a stale timestamp risk, late audit conflicts and tests that could fail for unrelated reasons. The fixture retains partial IDs, checks both database clocks, records conflicts and rechecks the audit after attachment. The report verifier requires one request, one creation and zero remaining fixtures alongside timely controller closure. A late duplicate invalidates the combined result. Clock skew or missing evidence can leave the slot unresolved. Keep the original deadline and reservation. Do not guess ownership.

The hosted drill passed after two fresh pulses. The scheduled Worker issued one synthetic request 48 seconds after arming. Matching observations committed at 168 and 229 seconds. Deletion was acknowledged at 348 seconds, 48 seconds after the five-minute deadline. Absence was observed at 408 and 468 seconds. The provider report showed one request, one creation and zero remaining instances. Both reports passed again after disabling the trigger. Cloudflare listed zero schedules and both public and preview URLs disabled. The two private databases and inactive fixture Worker remain for inspection.

Verification covered 52 Node tests, five Miniflare scenarios and 460 Python tests. No Vast credential went to Cloudflare and no real GPU was rented. The [subsequent supervised test](#live-request-tag-verification) kept its real receipt for comparison. An exact tag could corroborate that receipt. It cannot alone justify unattended deletion or establish a hard cost limit.

### Live request tag verification

2 January 2027, following `f5a89b23`. A separate supervised RTX 4090 trial used the pinned public image with `/bin/true`, no scene, no signed storage links and a local cleanup guard. The rate was USD 0.432222 per hour. The six-minute scenario with transfer allowances was USD 0.085587. The three planned attempts together came to USD 0.449847 against the USD 0.50 plan. A transient preflight read failed before dispatch. The revised check pinned the launch key using the previous verified receipt and compared the baseline through the recovery key.

At 02:48 UTC the controller persisted the intent locally, sent exactly one tagged request and saved the response privately for cleanup. The recovery key observed the exact custom User-Agent about 16 seconds after dispatch. The lookup used the private baseline, launch key, account, dispatch interval, tag and exact inventory label. It received no saved contract ID. Two calls completed about 89 and 151 seconds after dispatch and both IDs matched the receipt. Each call checked audit and inventory twice. The calls ran in the controller process and compared IDs in memory. The two full event snapshots were not saved independently.

Vast acknowledged deletion by the original receipt about 162 seconds after dispatch. Six subsequent empty checks alternated between keys. The new read-only closeout check corroborated the tag, receipt, deletion record and empty inventories on both views of the same account. Opus reviewed the experiment and recommended retaining both observations independently before comparison in future trials.

After a transient read and cooldown the stricter closeout check also verified unchanged histories across the inventory reads. All 461 Python regression tests passed. The posted charge rose from USD 0.016 to USD 0.025 and then USD 0.039. At 02:55 UTC it included USD 0.038 GPU, USD 0.001 disk and zero transfer. The three posted amounts totalled USD 0.068. This remains provisional. Do not release billing holds or infer final cost from the hourly rate.

This confirms correlation for one normal reply. It does not demonstrate recovery during a real laptop outage, a lost provider response or stalled boot. The scheduled Worker received no Vast credentials. Keep unattended adoption disabled. A future off-host observer should first run read-only, save both full normalised candidates privately before comparing with the original receipt and alert on conflicting evidence. Keep billing and independent shutdown requirements separate.

### Private read-only observer

2 January 2027, following `ef5cacfb`. The [observer](../../../examples/vast-watchdog/README.md#private-read-only-observer) uses a separate evidence database. It has no controller or billing binding. The trusted reader checks the pinned intent and returns only the matched events, active inventory label if present, timing, challenge and intent digest. The local adapter allows only account, audit and inventory GET requests. It disables redirects. No Vast credential, account log or real trial data went to Cloudflare.

The local Miniflare harness saved both normalised observations privately before it opened the original receipt. The gap between the first completion and second start was 61.2 seconds. Both matched the original tagged creation, later deletion and empty inventory. This historical check cannot reconstruct the active label or demonstrate independent live recovery. No new rental was made.

Opus identified a crash window before the first database write. The Worker now claims a row before each read. A missing result remains visible. Replays, gaps over 70 seconds, mismatches and stale evidence require review. The suite passed 58 Node tests and 464 Python tests. Keep all holds and unattended adoption disabled. A failed schedule needs independent monitoring. The observer has no alert destination.

The private hosted fixture returned two complete synthetic observations 60.13 seconds apart. Both agreed with the synthetic receipt. The report passed before and after removing the trigger. Cloudflare listed zero schedules and disabled public and preview URLs. The inactive Worker and its private database remain for inspection. Allow for trigger propagation before relying on any first tick.

The next dependency is a trusted independent reader with an enforced GET allowlist and an independently stored intent. [Vast permissions](https://docs.vast.ai/api-reference/permissions) document additional access even on restricted keys. Keep the existing keys local. Verify a separate source and missed-check alerts before considering a live off-laptop drill.

### Independent reader and controller disconnection

2 January 2027, following `e782af29`. The [private reader](../../../examples/vast-watchdog/README.md#independent-reader-and-controller-disconnection) checks two separately challenged views against a fixed scope. Its only binding is a private source. The scheduled observer holds its own intent pin and evidence database. The source receives no caller-selected operation, destination, credentials or receipt. The local harness used the new reader with the real recovery client. It corroborated the closed tagged trial after saving two historical observations. No real rental or provider mutation occurred.

The hosted drill used three private Workers and two isolated databases. The synthetic source database chose a contract ID independently. The controller preloaded a hidden record and exited 76 seconds before the simulated creation time. Visibility was delayed another 70 seconds. No controller polling or writes occurred during the next 364 seconds. Cloudflare stored three matching observations about 190, 250 and 310 seconds after exit. The first completion and third start were 119.362 seconds apart. A fourth observation during shutdown agreed. The separate provider receipt matched after reconnection. All three Workers had zero schedules with public and preview URLs disabled. The private deployments and synthetic evidence remain available for inspection.

Opus identified the need to distinguish visibility from creation. The revised tests reject a still-hidden entry, changed inventory, deletion inconsistencies, stale evidence and observations outside the disconnection interval. Opus reviewed the revised reader. Verification passed 65 Node tests and 465 Python tests.

The disconnected component was the controller process. The laptop stayed online. No live Vast credential or actual trial evidence went to Cloudflare. This proves independent sampling of a simulated provider. A live outage drill still needs an independently secured source with a restricted transport, durable intent and independently verified missed-check alerts. Keep unattended adoption, deletion from inferred ownership and release of billing holds disabled.

### Agent routing and frame recovery

2 January 2027, following `de2958ef`. Earlier agent guidance directed film requests straight to RunPod. Automatic comparison required an operator to prepare a plan even to inspect live availability. The Blender film and spec commands now compare live catalogues on an explicit auto preview. Direct starts retain their defaults. The separate Unreal providers command reports graphics exclusions. The local and saved approval paths remain available.

The Disk Panic example blend used EEVEE. The actual S1 blend and a freshly compiled Cycles spec tested the 540 frame path. At 03:55 UTC seven of 50 Vast listings passed the Blender hardware screen. The later spec preview found five. The four CPU Salad request returned zero slots in each tier. At USD 1 the slow Cycles estimate for Secure exceeded the budget. A separate USD 2 spec preview returned a Secure recommendation with the correct spec flag. No assets left the laptop and no rental was made. These figures are examples of changing stock. Recheck before proposing work.

The new Salad order assigns each helper a different part of a delayed worker's range before revisiting remaining frames. Each worker still covers every frame when alone. In a deterministic 540 frame simulation with one of five workers missing and completion updates every eight frame times, repeats fell from 324 to 12 and elapsed frame times from 216 to 138. This is a simulation. Verify real repeat counts, accepted frames, timing and cost in the next approved Salad run.

Opus raised concerns about frame independence, preserving command settings and delayed completion updates. The revised comparison requires explicit independence and public sharing for a Salad recommendation. The tests exercise sparse input, failure recovery and delayed updates. A full run caught a shadowed Unreal status function. The corrected suite passed 473 tests. Final Opus review found no blocking issue. Live checks verified the low tier field and uppercase stock values.

### Reusable supervised Vast trial

2 January 2027, following `a0904087`. The [trial command](USAGE.md#supervised-vast-cycles-trial) separates a single supervised public Cycles attempt from general film and batch starts. This uses the marketplace channel, validated frame store, local journal and watchdog. The original paid experiment used a different bootstrap. The first [live command result](#live-supervised-cycles-command) follows below.

Packaging the earlier Disk Panic film blend without the original shot settings failed local camera and settings validation on frame 49. Preparing the public spec directly with the new example configuration passed all three frame checks. The live preview verified the two account views and found a USD 0.444444 per hour offer. One refresh found no affordable match. A later preview under the USD 0.30 plan gave a USD 0.227041 reservation. This is a changing catalogue sample. No upload or rental occurred.

Opus identified races between run directories, uncertain receipts and final inventory checks. A checkout lock now covers trial admission through cleanup. A separate per-job marker blocks a second attempt from another directory. Check for an occupied account before committing the submission marker. A lost Vast reply retains the hold and requires manual review. Neither controller nor watchdog may delete based on a label alone. Use one checkout and resolve every attempt before starting a new job. The independent subprocess test also passed with the dispatch lock held.

All 480 regression tests passed. The supervised command completed against simulated provider and storage services, exported numbered PNGs, refused changed approvals and retained an unresolved creation. The final Opus review reported no blocking code findings. The following trial used a separate approval. Keep general Vast starts and unattended operation disabled.

### Live supervised Cycles command

2 January 2027, revision `b81f583e`. One extra supervised [Vast trial](USAGE.md#supervised-vast-cycles-trial) was authorised for the public Disk Panic spec. The live preview and dispatch matched the same listing. The request reserved USD 0.227041 against a USD 0.30 plan, with a USD 0.90 hourly ceiling and 600 second controller deadline. The live rate was USD 0.444444 per hour.

At 04:23 UTC the controller recorded one reservation, one submitted create and a receipt. The first frame completed about 73 seconds after reservation and all three were back after about 100 seconds. The command finished in 152.6 seconds including teardown. The journal closed with zero active workers. Both account views returned empty inventories. The recovery audit matched the request tag, contract and later deletion. No replacement was requested.

The three exported 1920 by 1080 PNGs passed file and digest checks. Against the previous single-worker high priority Salad render, the largest channel mean absolute errors on an 8-bit scale were 0.0553 for frame 49, 0.0539 for 181 and 0.0541 for 334. All met the S1 image thresholds including the 16 pixel tile check. Visual inspection showed the expected desk, face and side views. This comparison checks image agreement. It cannot establish relative throughput across different scenes or full films.

The film comparison now points agents to the separate preview for one to three public independent Cycles frames on a single worker. It never sets Vast eligible for ordinary film starts. Opus reviewed this distinction. A second host, cancellation and replacement recovery remain unverified for this command. No graphics, editor or unattended approval follows from this run.

At 04:36 UTC the expiry sweep confirmed all six revoked reply and output keys absent. No temporary objects remained under the project prefix. The private R2 cache retained one public scene input. Both Vast inventories remained empty. Posted GPU charges rose from USD 0.014 to USD 0.019 and then USD 0.031, with zero disk and transfer charges shown. Treat this as provisional until settlement. The controller reservation remains recorded. The regression suite passed 481 tests.

## Short sequence rehearsal

2 January 2027. The [12-frame sequence preview](USAGE.md#short-vast-sequences) passed local Disk Panic preflight. A read-only live quote returned USD 0.4444 per hour and a USD 0.227041 hold. The timing estimate used 180 of 225 available render seconds. No rental or upload occurred.

A simulated worker replayed existing Salad frames 49 through 60 through the controller and in-memory storage. FFprobe confirmed a silent 1920 by 1080 H.264 preview with 12 frames at 24 fps. Separate fixtures exercise a cut and reject changed timing or range. The next live test needs separate approval. Keep full-film routing unchanged until longer runs have evidence.

## Live short sequence

2 January 2027, revision `cc6799ff`. One supervised RTX 4090 rental returned Disk Panic frames 49 through 60 using the [sequence command](USAGE.md#short-vast-sequences). The rate was USD 0.444444 per hour with USD 0.227041 held. The controller used a 600 second limit and 15 seconds per frame for planning. The journal reached COMPLETED after 260.2 seconds with one closed worker. Both inventory views were empty. The audit history matched the dispatch tag and deletion.

| Interval | Seconds |
| --- | ---: |
| Reservation to first frame lease | 44.937 |
| First lease to final frame, including transfers | 162.580 |
| Mean per frame, including gaps | 13.548 |
| Slowest individual lease | 14.654 |
| Last frame to worker closure | 51.903 |

All twelve PNG digests matched the journal. All passed the S1 image checks against the high priority single-worker Salad reference. The worst channel mean absolute error was 0.0554 on an 8-bit scale. The contact sheet showed the expected continuous desk scene. FFprobe confirmed a silent 1920 by 1080 H.264 preview with twelve frames at 24 fps. This result covers half a second within one shot. It does not measure isolated GPU time, a complete film, a cut on a live rental or Unreal graphics.

The earlier three-frame trial and this run used the same listing. The [collector](USAGE.md#recover-completed-public-frames) exported twelve byte-identical copies from the live journal. In a separate simulated run a cancellation after four frames preserved those frames. A new job with a new approval on a different simulated listing returned only the eight missing frames. Combining both closed journals produced twelve files. Live cancellation and replacement remain unverified.

At 05:01 UTC the expiry sweep verified all 24 temporary reply and output keys absent. An initial project audit expected only the current input. Comparing against both job manifests identified the other object as the previous public scene input. Both cached inputs remain and no other objects were present. Both Vast inventory views were empty. The latest provisional charge was USD 0.021 for GPU time and zero for disk and transfer. The controller hold remains separate from the provider bill. The regression suite ran 535 tests with 534 passes and one skip for a disposable live Unreal Editor.

## First live cancellation drill

2 January 2027, 05:12 UTC. The [supervised cancellation drill](USAGE.md#supervised-cancellation-drill) targeted Disk Panic frames 49 through 60. Cancel after four verified frames and give the remaining eight to a different machine and host. Require a replacement within 600 seconds of first closure, two runs of at most 600 seconds each, twelve unique frames, worst channel mean absolute error at most 1, reduced 16 pixel tile error at most 24, and no open resources. The planning limit was USD 0.30 per worker at USD 0.90 per hour or less.

**Failed before the cancellation point.** One worker at USD 0.511111 per hour reserved USD 0.227041. The independent account view matched the receipt, machine and host. The instance reported running after about 30 seconds. The first frame reached its 180 second lease timeout with no output declaration and no issued PNG slot. GPU activity sampled at zero and the provider still reported running. This does not isolate a Blender, driver or network fault. The controller closed the worker after 262 seconds. Both account views were empty and the audit log confirmed creation and deletion. No replacement was launched under that failed plan.

The earlier command could leave a consumed trial marked RENDERING with pending frames after verified worker closure. New code ends the job as FAILED when the sole non-retryable worker has a receipt and has closed. Uncertain creations still require reconciliation. A regression test covers the timeout. The drill now narrows the reported memory range to 24,000 through 25,000 MB and allows explicit exclusion of a failed listing, machine and host. The original rental reported 23,028 MB. This is a conservative matching choice and does not establish a cause.

At 05:24 UTC the expiry sweep verified the one temporary reply slot absent. The two cached public inputs matched earlier manifests and there were no other project objects. The final inventory checks returned empty results and the provisional charge was USD 0.034 with no transfer or disk charge shown. After confirming closure, the new failure handler closed the local job as FAILED. Only one frame was attempted. The eleven unstarted frames remain undelivered. The regression suite ran 539 tests with one live editor test skipped.

## Live cancellation and distinct replacement

2 January 2027, revision `a658433e`. After the [first timeout](#first-live-cancellation-drill), a revised USD 0.83 plan covered the failed attempt and two more supervised rentals. The new requests excluded the failed listing, machine and host. One quote disappeared before reservation. It produced no upload or create. A fresh quote within the revised authority succeeded.

| Attempt | USD per hour | USD held | Accepted frames | Time to worker closure |
| --- | ---: | ---: | --- | ---: |
| Initial timeout | 0.511111 | 0.227041 | None | 262 s |
| Intentional cancellation | 0.432222 | 0.267365 | 49 through 52 | 123.5 s |
| Distinct replacement | 0.446667 | 0.268667 | 53 through 60 | 204.3 s |

The total hold was USD 0.763073. The first successful worker cancelled at 72.3 seconds after exactly four attempts and before a fifth lease. Both inventory views were empty and the audit history confirmed the deletion before the next start. The next worker used a different listing, host and machine. A separate account key matched each placement to its receipt. Both were RTX 4090s reporting 24,564 MiB. Drivers were 595.91.07 and 620.73.04 respectively.

The [collector](USAGE.md#recover-completed-public-frames) produced the eight-frame job. Measured from the first worker closing, the first replacement frame arrived after 116.91 seconds and the last after 199.65 seconds, within the 600 second target. The two journals yielded exactly twelve unique frames with no gaps. The largest channel mean absolute error against the single-worker Salad run was 0.05538 on the 8-bit scale. All passed the 16 pixel tile threshold. The combined silent H.264 preview contained 12 frames at 1920 by 1080 and 24 fps.

This covers a deliberate stop and a separately authorised handoff. The second machine completed only the missing suffix. Automatic retries, a full movie and unattended operation remain outside this test.

## Graphics and cleanup closeout

2 January 2027 at 05:59 UTC. The [first public Vulkan attempt and the corrected probe](../../unreal/discoveries/vast-vulkan.md) ran under separate explicit approval from the Blender work. The corrected configuration returned two native matching draws on one host. A [separately approved repeat](../../unreal/discoveries/vast-vulkan.md#repeat-on-a-third-host) subsequently matched the same reference. Neither editor placement nor another launch is authorised by these results.

The final audit matched five distinct creation receipts with deletion records. Both account inventories were empty. Expiry checks verified 27 temporary slots absent across all five runs. The public Blender cache contained two previously identified scene inputs. The separate graphics prefix was empty.

The three Blender attempts showed USD 0.034, 0.010 and 0.026. The successful Vulkan rental showed USD 0.014. The first Vulkan charge was still missing. The USD 0.084 posted subtotal excludes that missing charge and is provisional. Neither reservation amount is a settled bill.

Opus reviewed the drill, return transport, graphics checks and limits of the findings. The regression suite ran 540 tests with 539 passes and one skip for a live disposable editor. The focused routing and graphics checks passed after the host counts were added. The live catalogue command kept both marketplaces ineligible for editor starts.

## Graphics repeat and editor deployment

2 January 2027 at 06:34 UTC. A third Vast rental returned two more matching native draws on a different RTX 4090. See the [repeat measurement](../../unreal/discoveries/vast-vulkan.md#repeat-on-a-third-host). Across the six supervised Blender and Vulkan rentals the audit confirmed six deletions, 28 cleared temporary slots and empty inventories. Only the two public scene inputs remained. The latest rental initially showed USD 0.005 and later USD 0.038. The six-run subtotal was USD 0.122 with the first Vulkan charge still missing.

Use a separate Secure placement for the [blank editor check](../../unreal/discoveries/secure-smoke.md). The first deployment restored the editor and applied all ten actors. A local label comparison stopped the client before capture. The new smoke command validates scene keys and prefixed actor labels independently.

The [corrected capture](../../unreal/discoveries/secure-smoke.md#corrected-capture) passed on a second Secure lease. For an approved fresh blank editor, use [smoke-capture](../../../examples/unreal-studio/README.md#check-a-fresh-blank-editor) to validate the stage and download a checked still. Both editor leases were terminated and the private cache retained. The corrected Vulkan result qualifies only the public graphics probe on Vast.

## Agent discovery and pricing checks

2 January 2027. Begin with [the scene-free reports](USAGE.md#start-without-a-scene). The offline agent catalogue includes the same preview commands. An independent Opus exercise could select a Salad preview and reject private Unreal on Vast, but initially lacked the Vast sequence syntax. With prepare and preview shown together it produced both commands with the correct timing flag.

The public Disk Panic Cycles comparison used 540 frames, 1920 by 1080, 64 samples and an illustrative USD 1. It recommended five high priority Salad RTX 4090 workers at USD 0.44 per worker hour, with a GPU estimate of USD 0.16 to 0.96. Replaying all recommended options gave the same direct preview. The slower RunPod estimate exceeded that budget. The Salad command checks stock, remaining quota, worker count and the carried rate before dispatch.

For the Vast preview of frames 49 through 60, the first hourly price search found seven hardware matches and none within the transfer allowance. A filtered search found five within limits. The updated preview quoted USD 0.476111 per hour with USD 0.235073 held in the model. At 15 seconds per frame the projected 180 seconds fit the 225 second draw window. These are transient quotes. No rental or upload occurred. Failure tests cover price drift, missing listings, host changes, insufficient capacity and attempts to reuse a completed approval.

## Live repeat and shot change

2 January 2027. The controller used revision `16d75e15`. The examples retain the scene preparation revision `a0904087` from the saved job. Two sequential public Disk Panic runs used the saved scene and the [supervised sequence command](USAGE.md#short-vast-sequences). Each used one verified RTX 4090, a 600 second limit, no retries and 15 seconds per frame for planning. Both completed. Independent inventory checks matched each placement while live. Both account views were empty after each closure and the audit history confirmed the dispatch tag and deletion.

| Frames | USD per hour | USD held | Before first lease | Rendering with transfers | Mean per frame | Slowest lease | After last frame | Controller total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 49 through 60 | 0.446667 | 0.268667 | 44.454 s | 143.369 s | 11.947 s | 12.622 s | 52.356 s | 240.9 s |
| 63 through 82 | 0.493889 | 0.231037 | 72.837 s | 205.051 s | 10.253 s | 10.610 s | 51.872 s | 330.7 s |

All 32 PNGs matched their journal digests and passed comparison against the retained single-worker Salad reference. The second range crossed a shot boundary at frame 73. The [placement and image checks](../../blender/discoveries/marketplace-qualification.md#live-repeat-and-shot-change) explain why these runs support supervised short sequences only. No private assets or editor were sent.

At 07:48 UTC the expiry sweeps had verified 24 and 40 temporary slots absent with zero pending. Only the two expected public scene inputs remained in project storage. The provisional charges were USD 0.038 and USD 0.046 including disk, up from USD 0.026 and USD 0.039 at initial closure. The two holds totalled USD 0.499704. The revised preview flags plans that leave less than a minute for closure. The [20-frame configuration](../../../examples/gpu-planning/vast-cut.json) passed a local preparation with a 240 second provisioning limit, leaving a minute after 300 projected render seconds. The actual rental used 255 seconds as its provisioning limit.

## Salad allocation timeout

2 January 2027. The [revised headless Vulkan probe](../../unreal/discoveries/salad-vulkan.md#live-allocation-timeout) used the third and last approved attempt. There were no probe records. The project was empty after deletion. Earlier hardware failures still rule out an Unreal recommendation. The two Vast holds plus the USD 0.20 Salad allowance totalled USD 0.699704 within the USD 0.80 plan. Provisional Vast charges plus a full elapsed-time estimate for Salad were about USD 0.177. Final billing may differ.

## Paired Vast runs

2 January 2027, controller revision `3ff63b24`. The two [supervised public Disk Panic trials](../../blender/discoveries/marketplace-qualification.md#live-paired-sequence) passed all 24 frames each. Each allowed 180 seconds for provisioning, 360 for rendering and 60 for closure. Both completed without retries within the 600 second worker limit.

| Run | Driver | USD per hour | USD held | Before first lease | Sequence with transfers | Mean per frame | Slowest lease | After last frame | Controller total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 580.196.07 | 0.475000 | 0.235073 | 44.143 s | 234.960 s | 9.790 s | 10.626 s | 51.795 s | 331.9 s |
| Second | 620.73.04 | 0.446667 | 0.268667 | 58.668 s | 274.080 s | 11.420 s | 12.787 s | 51.832 s | 385.6 s |

The cheaper hourly offer took about 54 seconds longer through closure. Do not rank hosts by hourly price alone. These two observations cannot isolate a driver effect. The combined hold was USD 0.503740 within the USD 0.60 plan. Both inventory views were empty after each closure. The independent audit matched both dispatch tags and deletions.

At 12:47 UTC the expiry sweeps confirmed all 96 temporary slots absent with zero pending. Only the two public input cache entries remained. Both account views were still empty. Provisional charges increased from USD 0.041 and USD 0.040 at closure to USD 0.068 and USD 0.056, including USD 0.001 disk each and zero posted transfer. The combined USD 0.124 is a provider snapshot. It differs from multiplying quoted hourly prices by controller wall time. Check the settled statement before using these figures for cost comparisons.

The regression suite ran 626 tests with two skips. The offline agent catalogue includes the measured sequence times. The film preview flags requests over 24 frames while keeping Vast outside automatic selection.

## Kitchen sample and EEVEE hardware

2 January 2027. The plan allowed three sequential supervised public RTX 4090 rentals at USD 0.30 each. Two ran, each on a distinct verified host. The conditional 26-frame rental did not run. The controller used revision `7b9176d4` before the new failure diagnostics. The EEVEE trial used a separate supervised diagnostic transport with the pinned worker image and a generated two-frame scene.

| Attempt | USD per hour | USD held | Seconds to closure | Result |
| --- | ---: | ---: | ---: | --- |
| [Kitchen sample](../../blender/discoveries/marketplace-qualification.md#kitchen-timeout) | 0.570000 | 0.251219 | 306.55 | No frames. First lease timed out. No retry |
| [EEVEE](../../blender/discoveries/marketplace-qualification.md#live-eevee-diagnostic) | 0.432222 | 0.267365 | 124.63 | Two correct Vulkan draws. Both matched Metal exactly |

The total hold was USD 0.518584. At 13:45 UTC the provider showed provisional charges of USD 0.046 for the sample including USD 0.001 disk and USD 0.000 for the EEVEE diagnostic. The zero entry does not establish a free rental. Check settlement before cost comparisons. Both inventory views were empty. Audit tags and deletions matched both receipts. Both expired reply slots were verified absent. The public kitchen input remains cached. Neither project retained other objects.

After the timeout, simulated tests exercised all four worker failure stages, unknown declarations, missing replies and missing PNGs. The expanded suite also exposed a missing Salad queue provider identifier. With that corrected the suite ran 656 tests with two skips. The new [failure events](USAGE.md#diagnose-a-failed-vast-frame) have no paid validation yet. Keep the existing route choices. The [next trials](#supervised-kitchen-repeat) repeated the sample on another placement and exercised textured EEVEE scene transfer.

## Supervised kitchen repeat

2 January 2027. Fresh authority covered three sequential public trials at USD 0.30 each. All three used distinct verified RTX 4090 placements. Worker time runs from the journal start through closure.

| Trial | USD per hour | Planned hold USD | Worker seconds | Result |
| --- | ---: | ---: | ---: | --- |
| [Cycles repeat](../../blender/discoveries/marketplace-qualification.md#kitchen-sample-repeat) | 0.498889 | 0.227404 | 150.70 | Three samples passed. The earlier timeout remains unexplained |
| [Textured EEVEE](../../blender/discoveries/marketplace-qualification.md#textured-eevee-on-vast) | 0.570000 | 0.251219 | 118.02 | All 26 passed against Metal |
| Textured EEVEE repeat | 0.493889 | 0.231037 | 101.43 | All 26 passed against Metal and the first host |

The total planned hold was USD 0.709660. Both inventory views were empty after each run. Each dispatch tag and deletion matched the receipt. No retries ran. The regression suite ran 660 tests with two skips.

After all eight upload slots expired, the sweep verified six Cycles slots and one per EEVEE run absent. Only the cached public blend remained under the project prefix. Vast showed provisional charges of USD 0.021, 0.031 and 0.005 respectively, totalling USD 0.057. Settlement can change these amounts. Do not use them to estimate another rental.

## Integrated EEVEE and full kitchen Cycles range

2 January 2027. A new USD 0.60 plan covered two consecutive supervised public rentals with no retries. Both matched the same verified RTX 4090 machine and host in the independent inventory view, with driver 580.196.07. Each rental was closed and deletion confirmed before continuing. That placement differed from the earlier successful Cycles sample and both textured EEVEE diagnostic hosts.

| Job | Frames | USD per hour | Planned hold USD | Worker seconds | Controller seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Cycles at 1080p](../../blender/discoveries/marketplace-qualification.md#kitchen-cycles-range) | 26 | 0.475 | 0.235073 | 335.231 | 336.331 |
| [EEVEE at 540p](../../blender/discoveries/marketplace-qualification.md#integrated-eevee-batch) | 26 | 0.475 | 0.235073 | 176.584 | 177.324 |

The combined planning hold was USD 0.470146. The two jobs used different resolutions, sample counts and delivery sizes. These figures cannot isolate the effect of the engine.

After expiry both inventory views remained empty. The dispatch and deletion records matched both receipts. All 104 temporary slots were verified absent, with only the two public input blends cached in project storage. The provisional charges were USD 0.050 for Cycles and USD 0.044 for EEVEE, totalling USD 0.094. Settlement can change these amounts. The expanded regression suite ran 733 tests with two skips.

## EEVEE replacement and warm Cycles session

2 January 2027, revision `bb29537b`. One USD 0.90 plan covered three supervised public RTX 4090 rentals, sequentially, with no retries. The live inventory matched the approved machine and host for each worker. The first job reported cancellation after 89.46 seconds. The worker time below includes teardown.

| Trial | Rate USD per hour | Planned hold USD | Worker seconds | Result |
| --- | ---: | ---: | ---: | --- |
| [EEVEE cancellation](../../blender/discoveries/marketplace-qualification.md#live-eevee-replacement) | 0.498889 | 0.227404 | 140.696 | Frames 430 to 442 on Vulkan |
| EEVEE replacement | 0.475000 | 0.235073 | 123.017 | Frames 443 to 455 on Vulkan on a distinct host |
| [Warm Cycles](../../blender/discoveries/marketplace-qualification.md#live-warm-cycles) | 0.570000 | 0.251219 | 124.711 | Five checked views, three edits, client reconnect and exact restoration. GPU activity unverified |

The combined planned hold was USD 0.713696. The EEVEE procedure requires an explicit replacement decision and a new preview. The warm diagnostic used a separate controller harness and a fixed set of public requests. It does not enable general Vast sessions. The process activity monitor remained untested on a rental at that point.

Both account views were empty after each rental and again after expiry. Each dispatch tag and deletion matched the receipt. All 62 temporary upload slots were verified absent. Only the two public input blends remained cached in the project prefix. Provisional charges in trial order were USD 0.022, 0.042 and 0.018, totalling USD 0.082. Settlement may change these amounts. The final regression suite ran 743 tests with two skips.

## Interactive Vast Cycles on 2 January 2027

Starting from `03c4ba0b`, the [normal Blender session command](USAGE.md#interactive-vast-cycles) passed one approved public kitchen test. The RTX 4090 cost USD 0.498889 per hour with a planned hold of USD 0.227404 under a USD 0.30 plan. The worker journal recorded 107.639 seconds. [All five images](../../blender/discoveries/marketplace-qualification.md#interactive-vast-session) passed the frozen reference limits and reported positive GPU activity for the same Blender process. A second client collected the middle lens edit once. The restored baseline differed slightly within tolerance.

Opus reviewed the controller and public patch. Local tests cover cancellation before reservation and during rendering, interrupted shutdown, invalid PNGs and one-time reply collection. A cancelled draw ends the rental. No retry or automatic routing is enabled. Keep the controller online and verify receipts after each session.

After expiry both account views were empty. The dispatch tag and deletion matched the receipt. All 11 temporary upload slots were verified absent. Only the two public input blends remained cached. Vast showed USD 0.010 provisional with no disk or transfer charges posted. The regression suite ran 754 tests with two skips.

## Product film on 2 January 2027

Starting from `fc71e16a`, [the public phone orbit](../../blender/discoveries/marketplace-qualification.md#public-product-shot) tested prepared studio stills, a three-frame Vast sample and the recommended single-worker Salad route. Keep the local control frames outside the provider cache. [Check both PNGs and silent delivery](USAGE.md#check-a-silent-film).

The combined plan allowed USD 0.30 for Vast and USD 0.12 for Salad. The Vast rate was USD 0.498889 per hour with USD 0.227404 held. The first Salad command stopped on a pre-upload stock change. The separately approved submission kept the original USD 0.44 hourly ceiling and 981 second limit. No second group was authorised.

Opus identified a short polling interval that could expire without another check. Tests now cover recovery inside the interval, expiry, repricing, no submission on failure and a price drop without a longer rental. Local tests also check removal of the original texture, small tile corruption, an altered reference and real silent encoding. Opus found no remaining blocker on review. The suite ran 759 tests with two skips.

The Vast deletion matched the dispatch receipt, both inventories were empty and all six temporary slots were verified absent after expiry. Only the public input blend remained cached. The Salad allocation timed out with no status or frames. Its group was deleted and the project inventory and film prefix were empty. The local MP4 passed the silent film checks. Do not retry under this approval. Reconcile posted charges separately. The follow-up timeout regression checks that absent timing never implies a zero charge.

After Salad link expiry the group inventory and staging prefix were still empty. Both Vast account views were empty. Vast still reported USD 0.00 provisional. The full journal interval at the quoted rate would be about USD 0.015 for compute. Salad charges remain unknown. The final regression run passed 758 tests with two skips. In a separate no-tools exercise, Opus read the public agent guidance and chose local delivery for the short clip, preserved the Salad quote, separated the Vast sample and stopped on timeout.

## Agent routing on 2 January 2027

Starting from `4ba5ccd9`, the [Blender comparison](USAGE.md#choose-a-blender-route) separates local work, rental previews and supervised public trials. The 48-frame timing prompt uses the existing short-range limit. Longer untimed films also prompt when projected serial GPU work fits within the leading rental’s startup allowance. These are routing heuristics. Neither threshold qualifies a provider.

Live catalogue previews on the public phone blend returned `measure_local` without timing and `local` for 72 frames at 2.96 seconds per frame. A supervised preview for frames 1 to 3 returned `vast_preview`. The spec entry point also returned `local` at that timing when both rental options lacked stock. No scene upload or new rental occurred.

Offline offers verified five high priority Salad workers for a 540-frame public Cycles film when the projected rental was faster and cheapest. Tests cover remaining frames, uneven worker splits, ties, missing recovery credentials, private scenes, named providers and saved-plan boundaries. Opus checked the revised decisions. The regression suite ran 768 tests with two skips. Check current stock and time the actual scene before using these projections for a new job.
