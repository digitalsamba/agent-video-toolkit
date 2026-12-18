# Start here

Read AGENTS.md, CLAUDE.md, STATUS.md, BACKLOG.md, D32 through D48 and [RELEASE](RELEASE.md). Inspect git status and check the PR for feat/blender-late-workers based on e5a9302. PR 416 merged. CR-TEST-007 completed the review. CR-TEST-002 remains open. CR-CORE-007 passed simulated and live read-only checks. CR-COST-005 passed offline. See [audit](OPERATIONS.md#audit-marketplace-resources) and [billing](OPERATIONS.md#compare-a-private-billing-statement-offline). CR-CORE-008 passed [offline rehearsals](OPERATIONS.md#rehearse-marketplace-controls). CR-SEC-003 passed the [host loss drill](OPERATIONS.md#rehearse-controller-loss-offline). See [late workers](OPERATIONS.md#check-for-late-workers). Next CR-TEST-002. Run the operator path from a clean checkout with public fixtures and doubles, recording gaps before CR-DOC-002. CR-SEC-002 remains blocked. No paid starts, private uploads, account changes or releases of holds. Require Opus CLI review and merge.

Use the clean environment and offline commands in [Film and fault checks](RELEASE.md#film-and-fault-checks). Check for skipped Blender tests. 237 focused Blender and 17 Modal tests passed. Storage audit showed no warnings. [Operations](OPERATIONS.md) covers snapshots, retention and scoped cleanup. Local film at scratch/cr43-film/Fireside.mp4. Full decode and all 348 PNGs verified. Preserve the benchmark despite two audio warnings.

The 22:08 UTC read-only check on 17 December found all 43 trial rows closed and 15 prefixes empty. Earlier expiry sweep verified 709 keys absent. No rentals to restart. Separate cumulative USD 10 ceilings on Salad and Vast. Preserve USD 7.730068 and USD 6.142720 respectively in scratch/cr33/{salad,vast}/state.db. Four Vast charges total USD 0.226. A partial launch lacks a charge, a separate request lacks a receipt and final billing is unresolved. Private evidence and read-only review scripts under scratch/cr57-* on the original machine. Never rerun paid scripts.

## Release work remaining

* Evidence for CR-MOD-001, CR-TEST-004 and CR-VAST-002 needs the Modal component split, final provider receipts and a definitive answer for one Vast submission. Preserve uncertainty when evidence is unavailable.
* CR-SEC-002 requires an approved independent recovery environment. CR-SAL-003 needs an authenticated queue adapter and separate live approval. Neither drill is authorised here.
* CR-TEST-002 covers the remaining release gates, including an end-to-end operator workflow and safety checks. CR-DOC-002 covers migration, troubleshooting and fresh checkout validation. CR-DISC-004 is deferred research.

## Earlier milestones

CR-BENCH-003 results are in [finalists](benchmarks/FINALISTS.md). See [operations](OPERATIONS.md) for batch package and queue recovery. PR 402 changes on feat/blender-batch-recovery cover CR-CORE-004, CR-STOR-001 and CR-SAL-002. Check merge status before continuing. Private receipts in scratch/cr-final/market. Use scratch/cr-audit-market30.py only for scoped read-only settlement on this machine. Never restart the rental scripts. Both new providers rendered three valid public frames. Simulated interruption passed. Confirm actual queue behaviour before promoting either. See the latest [marketplace comparison](benchmarks/MARKETPLACE.md). Read AGENTS.md, CLAUDE.md, [status](STATUS.md), [backlog](BACKLOG.md), [spec](SPEC.md), [assessment](ASSESSMENT.md) and [decisions](DECISIONS.md). Mark the task IN_PROGRESS before implementation. Update evidence, status and this file after each increment.

1. Inspect `git status -sb` and `git log -3 --oneline`. Discovery branch docs/cloud-rendering-discovery started at 7e38d7a, 13 commits behind cached origin/main. Review changes before integration. See PR 399 and CR-TEST-003 for the Opus CLI review and fixes. Check GitHub for current merge state.
2. Read tools/blender_state.py, tools/blender_batch.py, tools/blender_provider.py and [operations](OPERATIONS.md). Reservations live in tools/blender_budget.py. Review tools/blender_storage.py and tools/blender_dispatch.py before changing package policy. Keep the existing studio ledger and lock intact. No live CLI until placement, permissions, cleanup and spend checks pass.
3. Exercise offline commands from the toolkit root. Use a clean Blender configuration with local GPU access for integration tests. Run copy lint and review the diff.

```sh
export UV_CACHE_DIR="$PWD/scratch/uv-cache"
export BLENDER_USER_CONFIG="$PWD/scratch/cr-clean-config"
mkdir -p "$BLENDER_USER_CONFIG"
uv run --offline --no-sync docs/blender/benchmarks/costs.py
uv run --offline --no-sync python -m unittest discover -s tests/python -p 'test_blender*.py' -k test_blender_operator -k test_blender_audit -k test_blender_release -k test_blender_preflight -k test_blender_budget -k test_blender_storage -k test_blender_market -k test_blender_batch -k test_blender_package -k test_blender_queue -k test_blender_plan -k test_blender_state -k test_blender_job -k test_blender_session -k test_blender_costs -k TimelineTests -k HostSideTests -k test_blender_diagnostics -k test_the_product_shot_example
uv run --offline --no-sync python -m unittest discover -s tests/python -p 'test_modal*.py'
uv run --offline --no-sync tools/copy_lint.py docs/projects/cloud-rendering/*.md docs/projects/cloud-rendering/*/*.md
```

[Benchmark approval](benchmarks/README.md) is $2 smoke and $6 separately for finalists, $8 total. Provisional $0.131356 smoke with the [marketplace pilot](benchmarks/MARKETPLACE.md). Both Pods deleted and both apps stopped. Reconcile delayed receipts before another start. Preserve $0.206488 Pod reservations plus Modal charges and $0.58 of marketplace trial holds until settlement. All six finalist attempts used. Keep $5.40 reserved pending settlement. See [finalists](benchmarks/FINALISTS.md), $0.154818 provisional with the Vast charges snapshot. No further rental planned. Never infer a new allowance on restart. Check the ledger before use. No private asset approval. Verify scoped [local setup](research/setup.md) without displaying credentials. No keys needed for phase 1. No external issue authorised. See [roadmap](ROADMAP.md) for gates. CR-RUN-004 completed with a startup timeout. CR-MOD-001 streamed successfully but lacks detailed usage. Check git status for changes. Private local receipts in scratch/cr-smoke and scratch/blender-sessions, including isolated scripts scratch/cr-bill.py, scratch/cr-mbill.py and scratch/cr-export.py in the scratch root. Do not rerun paid scripts. The local credentials template and scratch diagnostics stay untracked.

* CR-DISC-003 on 2026-12-17. [Vast](research/vast-ai.md) search succeeded. After correcting [private setup](research/setup.md), [Salad](research/saladcloud.md) organisation and project checks passed. Desktop 4090 low priority showed 387 at $0.253/hour. Requote before use. No new spend.

* [Marketplace pilot](benchmarks/MARKETPLACE.md) ran via isolated local scripts under scratch, with private receipts under scratch/cr-smoke/market. Do not retry create calls. Use scratch/cr-audit-market.py for read-only settlement and prefix checks on this machine. Replay the published JSON offline as described in the pilot. Use the matching job journal with PrivateStore and call sweep_revoked after grant expiry. No unattended fleet or queue validation yet.
