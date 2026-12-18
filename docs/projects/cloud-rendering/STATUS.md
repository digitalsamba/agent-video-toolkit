# Cloud rendering status

Updated 2026-12-18. Phase 0 complete. Phase 1 offline foundation complete. Phase 2 recovery tested locally. Phase 3 pilots partially complete.

| DONE | IN_PROGRESS | READY | TODO | BLOCKED | DEFERRED | REVIEW |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 82 | 1 | 0 | 0 | 1 | 1 | 2 |

CR-TEST-002 release checks are in progress. CR-STOR-005 passed local recovery and journal export checks on both providers. CR-STOR-006 verified restart cleanup and a bounded final sweep with simulated storage. CR-STOR-007 and CR-STOR-008 passed mixed-bucket recovery, request replay and shared retention review offline. 242 focused Blender and 17 Modal tests passed. [Production review](RELEASE.md) complete under D43. Keep public trials supervised. General release is on hold for independent cleanup, settlement and operator controls. CR-CORE-007 inventory checks passed. CR-COST-005 offline statement review passed. Follow [operator checks](OPERATIONS.md#audit-marketplace-resources). The 22:33 UTC inventories were empty. One missing Vast receipt still requires review. CR-CORE-008 passed offline under D46. CR-SEC-003 passed offline under D47. CR-SEC-004 passed offline under D48. D49 passed the clean checkout [operator guide](QUICKSTART.md) and CLI drill. CR-MOD-001 passed the [billing check](research/modal.md#18-december-billing-check). At 09:14 UTC on 18 December both inventories were empty. The isolated snapshot handoff passed locally. The [Salad draft and Vast receipts](RELEASE.md#recovery-handoff-and-billing-evidence-on-18-december) remain provisional. CR-SEC-002 passed the [independent synthetic rehearsal](RELEASE.md#independent-host-rehearsal-on-18-december). D50 verified one [live Salad drill](RELEASE.md#salad-recovery-on-18-december) after launcher exit. 115 focused tests passed and the storage audit had no warnings. CR-SEC-005 added the optional [recovery preflight](research/setup.md#optional-salad-recovery-access). 134 focused tests passed. The [separate member drill](RELEASE.md#separate-salad-member-on-18-december) passed under D52 with 122 render markers. CR-SEC-006 passed the offline [disposable primary drill](RELEASE.md#disposable-primary-loss-on-18-december) and 135 focused tests. CR-SEC-002 passed the [combined drill](RELEASE.md#combined-salad-controller-loss-on-18-december) for one supervised Salad worker after removal of its primary container. The standard workflow still needs independent cleanup. D55 verified offline receipt gap handling in 139 focused tests. D56 passed the [local handoff rehearsal](RELEASE.md#operator-handoff-rehearsal-on-18-december) and 149 focused tests. D57 passed the [durable handoff drill](RELEASE.md#durable-handoff-on-18-december) for both synthetic providers and 151 focused tests. D58 verified the [minimal handoff](RELEASE.md#minimal-handoff-on-18-december) and 153 focused tests. D59 passed [allocation checks](RELEASE.md#allocation-checks-on-18-december) and 160 focused tests. D60 passed [private delivery](RELEASE.md#private-delivery-on-18-december) with fake account scopes and 166 focused tests. D61 verified the installed [restricted receiver](RELEASE.md#restricted-receiver-on-18-december) and 168 focused tests. Both slots disabled. D62 passed [Vast recovery preflight](RELEASE.md#vast-recovery-preflight-on-18-december) offline and 171 focused tests. D63 passed [journal loss checks and independent Vast reads](RELEASE.md#journal-loss-audit-and-independent-vast-read-on-18-december) and 175 focused tests. D64 passed [journal cancellation](RELEASE.md#marketplace-cancellation-on-18-december) and 208 focused tests. D65 verified the [transfer CLI](RELEASE.md#transfer-recovery-cli-on-18-december) with simulated R2. D66 passed [endpoint binding](RELEASE.md#storage-binding-on-18-december) and 217 focused tests. D67 passed [supervised submission](RELEASE.md#supervised-submission-on-18-december) with HTTP doubles and 228 focused tests. D68 verified [one supervised Salad worker](benchmarks/SUPERVISED.md). Settlement, independent cleanup and Vast qualification remain open. See the [usage and receipt review](RELEASE.md#usage-update-and-missing-receipts-on-18-december) and [remaining release work](HANDOFF.md#release-work-remaining).

CR-ARCH-003 and CR-SCHED-002 passed catalogue and offline controller checks. CR-COST-002 and CR-SCHED-003 passed. CR-TEST-004 is in review pending settlement. CR-SCHED-004 verified a [live Salad pair](benchmarks/PAIR.md). D28 verified no active Vast rental for the unmatched request. No historical receipt or release of funds. The [supervised submit command](OPERATIONS.md#submit-one-supervised-public-worker) can incur charges with explicit approval.

The owner confirmed Vast.ai and SaladCloud accounts. CR-DISC-003 verified read access on both services. D12 approves optional provider evaluation. The [marketplace pilot](benchmarks/MARKETPLACE.md) passed both three-frame quality gates. CR-BENCH-003 delivered 140 passing frames across six attempts. Animated exposure and offline queue interruption checks passed. CR-SAL-004 passed 160 focused tests with HTTP doubles. Live redelivery is unverified. Independent live qualification requires permission. New external issues, private uploads and larger budgets require permission.

The [scale trials](benchmarks/SCALE.md) delivered 30 verified frames each on four Vast and ten Salad workers. One Vast removal error recovered through the watchdog. One Salad group required manual absence checks. The simulated host outage drill passed. Independent failover remains unverified.

## Spend

Separate cumulative USD 10 ceilings approved 17 December. Preserve all holds including the unmatched Vast submission. Full film complete. 348 valid frames, audio and decode verified. All 43 earlier trial rows and four additional Salad rows closed. Earlier trial prefixes were empty. USD 8.270068 held on Salad and USD 6.142720 on Vast. The earlier sweep verified 709 keys absent. Six additional targets passed after expiry and the new prefix was empty twice. No final settlement inferred.

Earlier [channel drill](benchmarks/CHANNEL.md) approval on 2026-12-17. USD 5 each on Vast and Salad. Prior holds of USD 1.50 and USD 2.25 respectively are included above. Five rentals verified absent. Final bills pending. No new starts planned.

Approved 2026-12-17 in USD. Smoke ceiling $2, finalist ceiling $6, total $8. Provisional $0.131356 including marketplace and earlier failures. Retain $0.206488 in RunPod reservations plus $0.062709 reported by Modal. No live pilot resources. Six [finalist attempts](benchmarks/FINALISTS.md) used all planned starts. Retain $5.40 in separate holds pending settlement. Model $0.142559, updated mixed estimate $0.154818. No active trial resources. Keep each stage separate. Requote and record commitments before rental.

## Evidence

* PR 408 follow-up passed 174 focused Blender and 17 Modal tests. Both expiry sweeps verified 60 keys. Storage audit showed no warnings.

* 92 focused Blender tests passed. [Setup](research/setup.md) covers local-only use and all four optional vendors. Both marketplace preflight commands passed live without provisioning.

* 87 focused Blender tests passed after freeing the studio lock. Ten simulated workers completed 30 frames despite two failures. Six real local frames recovered a missing output and assembled with audio. Two live GPUs each passed three frames in separate trials. No live fleet tested.

* 69 focused tests passed including SQLite crash recovery, real Blender CPU frames and mocked rental. The planner suite then passed four tests including function cancellation. The documented CLI rejected an expired synthetic offer.

* The job contract passed 13 tests. Combined focused Blender run passed 60 tests. Modal passed 17. Verified numeric bounds against Blender 5.3.0 RNA.

### Discovery baseline

* Historical CSV replay reproduced $0.282000 for 14 portrait images. See [benchmark plan](benchmarks/README.md). See [matched pilot](benchmarks/PILOT.md) for subsequent results.
* 47 focused Blender tests and 17 Modal tests passed. The sandbox lacked Metal and an add-on could not bind a local port. A clean local configuration with Metal resolved the product-shot failure.
* A separate broad Blender run was stopped during the lengthy lecture fixture after 114 passes, including the Christmas scene. The focused set overlaps that run. Full regression status is unknown.
* Copy lint, local links, the 31-task dependency graph, Git visibility and both 30-frame selections passed checks. Historical JSON totals matched the CSVs.
* [Handoff](HANDOFF.md) contains reproduction commands. [Risks](RISKS.md) lists outstanding validations.

* CR-DISC-003 on 2026-12-17. [Vast](research/vast-ai.md) search succeeded. After correcting [private setup](research/setup.md), [Salad](research/saladcloud.md) organisation and project checks passed. Desktop 4090 low priority showed 387 at $0.253/hour. Requote before use. No new spend.

* CR-TEST-003 passed 97 focused tests after PR 399 review. The live preflight and review fixes incurred no GPU charges.

* 100 focused Blender tests passed after CR-STOR-003, including cost replay, transfer revocation across restart and updated discovery filters. Cloud trials ended with no active instances. The marketplace holds total $0.58. These holds are separate from estimated spend and include the rejected request pending final reconciliation.

* CR-BENCH-003 passed 102 focused tests including repeated accounting and offline request replay. Two full trials per provider. The controller cancelled one allocation and one upload failed. All six rentals confirmed absent.
* 116 focused tests passed for CR-CORE-004, CR-STOR-001 and CR-SAL-002. Replayed all 30 finalist requests offline. Generated a linked texture fixture and assembled a three-frame cloth bake. Simulated interrupted delivery, late acknowledgement, restart, cancellation and deletion failure. No new cloud use.
* 135 focused tests passed. Live catalogue comparison returned both RunPod tiers, Vast and Salad. Modal requires a snapshot. The explicit example ranked Vast first in balanced mode at the observed prices. No rentals, input uploads or additional spend.
* CR-TEST-004 passed the Vast controller crash and Salad cancellation drills. Eight deliveries passed. A first Vast allocation required spaced reconciliation. A late update after cancellation was fixed and verified on a fresh allocation. CR-COST-002 passed offline and live journal replay. PR 404 at a050944 and review follow-up. All 147 focused tests passed including the simulated ten-worker admission and watchdog loss drills. Six Vast upload keys passed the expiry sweep.
* CR-SCHED-004 passed 157 focused tests. Six live deliveries, zero retries, both Salad groups absent. Earlier failed Salad start reconciled. Vast watchdog exhausted recovery without a matching rental. CR-VAST-002 is open.
* 167 focused tests passed. Ten simulated channels survived one loss and assembled a 30-frame sequence. The five new concurrency cases passed 50 stress runs. A separate local replay retained all 30 Fireside reference checksums. No new spend.
