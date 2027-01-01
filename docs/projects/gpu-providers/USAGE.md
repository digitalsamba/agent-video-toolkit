# Compare saved GPU offers

Use this experimental tool when you have measured timings and current quotes. It reads a local JSON file. It cannot discover stock, buy compute or certify the evidence you give it. Keep account information, asset lists, approvals and provider receipts in private storage.

## Try a replay

From the repository root, run these two separate offline exercises. Give the second a new scratch filename each time.

```sh
uv run tools/gpu_plan.py examples/gpu-planning/december.json --as-of 2026-12-30T12:02:00Z
uv run tools/gpu_canary.py --drill scratch/v1-rehearsal.sqlite
```

The [example](../../../examples/gpu-planning/december.json) reconstructs the [540 frame comparison](../../cloud-render.md). The totals reflect rounded observations. The split between startup and transfer, nonbillable time, zero extras, driver, image IDs and qualification records are illustrative. This file is expired and cannot approve a rental. The planner marks historical output as a replay. Exit 1 means no eligible offer. Exit 2 means invalid input.

The second command creates a single simulated V1 request and exercises the Vast cleanup loop. It has no credentials, uploads or live transport. The fixed public probe accepts no scene or user command. Live V1 remains disabled pending independent expiry evidence and separate authority.

## Prepare a private plan

Use the example structure. Keep one offer per provider configuration and unique offer IDs. Include alternatives even if one is likely to fail. The planner lists each reason for exclusion. Times are UTC with a final Z. Use fresh cloud quotes valid for at most 120 seconds.

| Section | Required facts |
|---|---|
| job | Choose cycles, eevee, session or unreal. Set provider to auto or a specific provider. Give the remaining frame count, frame independence, RAM and VRAM in GiB, maximum lease seconds, delivery deadline in seconds, total USD budget and allowed regions. ANY accepts unpinned placement. |
| files | In job.files list the packed payload by filename. Classify each as public, private or unknown. Include scene.blend and each separate movie for Blender. For Unreal use worker.zip and inspect its contents in the preview. A classification covers every embedded asset. Unknown prevents cloud use. |
| offers | Record provider, class, GPU, actual driver, image digest without the prefix, workload, supervision, command and cleanup versions. Include region, available workers, requested workers, RAM, VRAM, price per machine including hourly disk, provider shutdown evidence and quote times. Set priority for Salad if different from medium. |
| history | Append each dated test with matching identity, tested time, expiry, outcome and evidence link. Use pass only for verified results. A later failure, mismatch or expired record excludes the route. Use film-v1 or unreal-v1 for the integrated commands and cleanup-v1 for this recovery version. |
| timings | Each stage has low, typical and high seconds. Use measured queue, startup, aggregate transfer, time per frame, assembly including checks, and cleanup. Include a source and retry fraction. A nonbillable interval needs billing evidence. Avoid counting a stage twice. |
| costs | Enter total storage, traffic and request estimates separately in USD. Supply a verified upper bound for their sum in extras_cap_usd. Missing charges cannot win a comparison. The maximum models all workers for the full lease plus that bound. The provider issues the actual bill. |

The planner ranks eligible offers by typical USD total, delivery time and stable ID. A film must meet the deadline through assembly and checks. A session must reach its first frame by the deadline and reserves its full time including idle use. Review the high case as well. A typical deadline is a forecast. A local win leaves rendering to the existing local command.

## Preview a film or editor

These commands read your own plan. They prepare files locally and make no provider calls.

```sh
uv run tools/cloud_render.py scene.blend --provider auto --gpu-plan scratch/film.json --budget-usd 1
uv run tools/blender_render.py render spec.json --engine cycles --cloud auto --gpu-plan scratch/film.json --budget-usd 1
uv run tools/unreal_cloud.py quote --gpu-plan scratch/editor.json --blank --volume VOLUME --data-center SITE --max-seconds 1800 --max-hourly-usd 0.90 --project-budget-usd 2
```

For Salad add `--public` only with permission to expose the entire payload. The film commands require ANY placement. The Unreal command requires a specific site, a volume, and either a blank editor or a take digest. Include the hourly disk allowance in the saved price. Use `--take` with `--local-store` to preview a local restore. A private snapshot enters the reviewed archive. The existing upload permission still applies at start.

Only a selected cloud route gets an approval digest. It covers the plan, files, worker code, selected offer and command settings. Check the actual assets, trial evidence, limits, rate and provider identity with the owner. Saved hardware and driver evidence comes from the operator. Availability APIs cannot prove the identity of a future machine. The launch paths recheck rates, capacity and expiry. The reviewed Blender copy is reused for the start. Rebuild the preview if inputs change.

**Only after explicit approval**, repeat the same film preview with `--rent --approve-plan DIGEST`. For Unreal change quote to start, preserve the reviewed options and supply the matching session budget, `--authorize-spend`, `--approve-plan DIGEST` and any required `--allow-upload`. A digest is single use within this checkout. Keep scratch/gpu-approvals intact. Resolve uncertain attempts before requesting a fresh plan. Never drop the plan flags to retry a refused rental. Existing commands without plans retain their original selection behaviour.

## Recover a Salad film

Use `uv run tools/cloud_render.py --recover-salad WORK` with the original private film work directory. For a spec this is the cloud subfolder of its output directory. For a blend file use the folder ending in -cloud beside it. This command can delete matching rented groups, retrieve frames and remove their temporary objects. It never creates a group.

Use the original account and bucket. Cleanup checks the provider ID. A lost creation reply requires a matching launch marker on the exact group. If the service hides the marker or inventory is uncertain, keep the journal and inspect the account. A crash before dispatch or a manual deletion before the controller recorded its attempt can leave no proof of the outcome. Review the exact provider inventory and billing history before retiring the record. Older records without the required identity or dimensions need manual reconciliation. A slow upload can consume the approval and outlast the quote. Recheck storage and obtain a fresh preview. Verify the provider bill separately. The [older batch command](../cloud-rendering/OPERATIONS.md) has its own recovery procedure.
