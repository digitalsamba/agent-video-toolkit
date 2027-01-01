# GPU provider handoff

Updated 1 January 2027. P1 through P5 are implemented locally on `feat/gpu-provider-planning` from `c7a709c4`. Start with [usage and recovery](USAGE.md), [the roadmap](ROADMAP.md), [Blender closeout](../cloud-rendering/HANDOFF.md) and [Unreal studio](../../unreal-cloud-studio.md).

## Next session

S1 and V1 preparation is complete. Read [the rehearsal and trial limits](USAGE.md#s1-rehearsal-for-disk-panic) and [the new Vast screen](../../unreal/discoveries/vast-cache.md#v1-recheck-on-1-january-2027). For S1, confirm remaining R2 allowances, bound requests and storage, inspect the exact public payload, refresh stock and cost, then request separate trial authority. For V1, require evidence of independent expiry and residual storage limits before proposing a live adapter. Keep Vast starts disabled.

| State | Work | Evidence |
|---|---|---|
| Done | Local baseline at `c7a709c4` | 233 tests in seven modules |
| Done | P1 | The new approved Vast test reproduced a start with an HTTP double before the fix. Both submission and transport now refuse. Preview and previous lease recovery remain available |
| Done | P2 | Saved offer comparison covers privacy, placement, stock, hardware and dated qualification. Explicit choices cannot silently fall back |
| Done | P3 | The [historical exercise](USAGE.md#try-a-replay) selects Salad for 540 frames and local for five. Illustrative timings cannot certify new work |
| Done | P4 | The single probe simulation ran locally. Failure tests cover provider replies, ownership, receipt recovery, delayed bills and storage cleanup |
| Done | P5 | Tested a real Blender pack and a blank Unreal archive preview with synthetic offers. Only test doubles exercised paid command paths |
| Preparation only | S1, V1, V2, V3, U1, U2 | No new spend, engine staging, asset transfers or live fault drills approved. Historical holds remain in place |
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
  test_blender_market test_blender_preflight test_blender_submit test_cloud_render \
  test_unreal_cloud test_unreal_salad test_unreal_recovery \
  test_blender_budget test_blender_audit test_blender_durable_recovery test_blender_recovery_host \
  test_gpu_plan test_gpu_canary test_gpu_trials test_gpu_approval test_blender_batch test_blender_plan \
  test_blender_release test_blender_session test_unreal_dialogue_cloud test_unreal_pair \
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
