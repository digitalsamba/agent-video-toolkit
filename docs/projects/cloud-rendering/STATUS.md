# Cloud rendering status

Updated 2026-12-17. Phase 0 complete. Phase 1 in progress. Offline job validation is available.

| DONE | READY | TODO | BLOCKED | DEFERRED |
|---:|---:|---:|---:|---:|
| 6 | 3 | 18 | 3 | 1 |

CR-CORE-001 is complete. [CR-CORE-002](BACKLOG.md) is next for SQLite persistence. CR-WORK-001 and CR-ARCH-002 are also ready. No dispatch or storage service is enabled.

The owner confirmed Vast.ai and SaladCloud accounts. CR-DISC-003 awaits private configuration. CR-SAL-001 and CR-VAST-001 also need a maintainer discussion and completed safety gates. No decision blocks offline work. New external issues, private uploads and larger budgets require permission.

## Spend

Approved 2026-12-17 in USD. Smoke ceiling $2, finalist ceiling $6, total $8. Spent $0, committed $0, no paid resources created by this project. No account-wide inventory checked. Keep each stage separate. Requote and record commitments before rental.

## Evidence

* The job contract passed 13 tests. Combined focused Blender run passed 60 tests. Modal passed 17. Verified numeric bounds against Blender 5.3.0 RNA.

### Discovery baseline

* Historical CSV replay reproduced $0.282000 for 14 portrait images. See [benchmark plan](benchmarks/README.md). Live comparisons remain unmeasured.
* 47 focused Blender tests and 17 Modal tests passed. The sandbox lacked Metal and an add-on could not bind a local port. A clean local configuration with Metal resolved the product-shot failure.
* A separate broad Blender run was stopped during the lengthy lecture fixture after 114 passes, including the Christmas scene. The focused set overlaps that run. Full regression status is unknown.
* Copy lint, local links, the 31-task dependency graph, Git visibility and both 30-frame selections passed checks. Historical JSON totals matched the CSVs.
* [Handoff](HANDOFF.md) contains reproduction commands. [Risks](RISKS.md) lists outstanding validations.
