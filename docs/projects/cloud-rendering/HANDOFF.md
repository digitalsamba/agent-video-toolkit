# Start here

Build resumable Blender Cycles rendering on top of existing tools. Phase 1 started on feat/blender-render-job. Phase 2 recovery and phase 3 public pilots. See [results](benchmarks/PILOT.md). CR-DISC-003 passed. CR-DOC-003 passed. D12 records approval for optional in-tree evaluation. Continue CR-STOR-001 and verify bounded teardown before CR-VAST-001 or CR-SAL-001. Read AGENTS.md, CLAUDE.md, [status](STATUS.md), [backlog](BACKLOG.md), [spec](SPEC.md), [assessment](ASSESSMENT.md) and [decisions](DECISIONS.md). Mark the task IN_PROGRESS before implementation. Update evidence, status and this file after each increment.

1. Inspect `git status -sb` and `git log -3 --oneline`. Discovery branch docs/cloud-rendering-discovery started at 7e38d7a, 13 commits behind cached origin/main. Review changes before integration. See PR 399 and CR-TEST-003 for the Opus CLI review and fixes. Check GitHub for current merge state.
2. Read tools/blender_state.py, tools/blender_batch.py, tools/blender_provider.py and [operations](OPERATIONS.md). Reservations live in tools/blender_budget.py. Review tools/blender_storage.py and tools/blender_dispatch.py before changing package policy. Keep the existing studio ledger and lock intact. No live CLI until placement, permissions, cleanup and spend checks pass.
3. Exercise offline commands from the toolkit root. Use a clean Blender configuration with local GPU access for integration tests. Run copy lint and review the diff.

```sh
export UV_CACHE_DIR="$PWD/scratch/uv-cache"
export BLENDER_USER_CONFIG="$PWD/scratch/cr-clean-config"
mkdir -p "$BLENDER_USER_CONFIG"
uv run --offline --no-sync docs/blender/benchmarks/costs.py
uv run --offline --no-sync python -m unittest discover -s tests/python -p 'test_blender*.py' -k test_blender_preflight -k test_blender_budget -k test_blender_storage -k test_blender_batch -k test_blender_plan -k test_blender_state -k test_blender_job -k test_blender_session -k test_blender_costs -k TimelineTests -k HostSideTests -k test_blender_diagnostics -k test_the_product_shot_example
uv run --offline --no-sync python -m unittest discover -s tests/python -p 'test_modal*.py'
uv run --offline --no-sync tools/copy_lint.py docs/projects/cloud-rendering/*.md docs/projects/cloud-rendering/*/*.md
```

[Benchmark approval](benchmarks/README.md) is $2 smoke and $6 separately for finalists, $8 total. Provisional $0.117921 smoke. Both Pods deleted and both apps stopped. Reconcile delayed receipts before another start. Preserve $0.206488 Pod reservations plus Modal charges. No finalist use. Never infer a new allowance on restart. Check the ledger before use. No private asset approval. Verify scoped [local setup](research/setup.md) without displaying credentials. No keys needed for phase 1. No external issue authorised. See [roadmap](ROADMAP.md) for gates. CR-RUN-004 completed with a startup timeout. CR-MOD-001 streamed successfully but lacks detailed usage. Check git status for changes. Private local receipts in scratch/cr-smoke and scratch/blender-sessions, including isolated scripts scratch/cr-bill.py, scratch/cr-mbill.py and scratch/cr-export.py in the scratch root. Do not rerun paid scripts. The local credentials template and scratch diagnostics stay untracked.

* CR-DISC-003 on 2026-12-17. [Vast](research/vast-ai.md) search succeeded. After correcting [private setup](research/setup.md), [Salad](research/saladcloud.md) organisation and project checks passed. Desktop 4090 low priority showed 387 at $0.253/hour. Requote before use. No new spend.
