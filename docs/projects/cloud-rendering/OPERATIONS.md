# Blender batch operations

Run from the root with a trusted shot spec. These commands do not rent GPUs. Provider capabilities describe research or the existing studio integration. They imply no live stock or billing permission. The batch adapter has no paid CLI entry.

```sh
uv run tools/blender_render.py batch providers
uv run tools/blender_render.py batch prepare examples/blender-disk-panic/spec.json \
  --engine cycles --res 320x180 --out scratch/demo-batch --config config.json
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json
uv run tools/blender_render.py batch gpus offers.json
uv run tools/blender_render.py batch plan scratch/demo-batch/job.json --offers offers.json
```

Preparation uses the final compiler settings, stores the blend, checks, still points and sound events, reopens it locally and records the external files. Use a new directory. Use a durable private location instead of scratch for real work. A check failure or unsupported dependency leaves diagnostics but no job. Remove the frames field for a full timeline. Configuration example for an offline comparison with a placeholder image digest follows.

```json
{
  "project": "demo", "toolkit_revision": "example", "independence": "independent",
  "image_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "frames": [1, 2, 3],
  "execution": {
    "providers": ["runpod"], "regions": ["EU"], "sensitivity": "public",
    "destination": "frames", "strategy": "balanced", "backends": ["OPTIX"],
    "vram_gib": 16, "ram_gib": 16, "cpu_cores": 2, "batch_size": 1,
    "max_workers": 2, "max_seconds": 600, "provision_seconds": 180,
    "idle_seconds": 60, "lease_seconds": 120, "max_retries": 1,
    "max_hourly_usd": 1, "budget_usd": 2, "project_budget_usd": 8
  }
}
```

Offers are a local JSON array. Use sanitised snapshots without credentials. The example uses synthetic USD rates and a short validity interval. An expired example will be rejected. Use a fresh measured snapshot for a real estimate. The extra hourly rate includes CPU, memory and disk. Fixed costs cover the entire job. Transfer seconds are per worker. The retry fraction estimates wasted frame time. Worker estimates conservatively include idle time through the slowest batch.

```json
[{
  "provider": "runpod", "gpu": "4090", "backend": "OPTIX", "region": "EU",
  "vram_gib": 24, "ram_gib": 32, "cpu_cores": 4, "capacity": 2,
  "gpu_usd_h": 0.9, "extra_usd_h": 0.01, "fixed_usd": 0.02,
  "currency": "USD", "source": "synthetic",
  "retrieved": "2026-12-17T00:00:00Z", "expires": "2026-12-17T00:15:00Z",
  "startup_s": 50, "load_s": 5, "transfer_s": 10, "idle_s": 5,
  "retry_fraction": 0.1, "seconds_per_frame": 7
}]
```

All plans are provisional. No supplied offers means unknown prices. Inspect rejected entries, especially missing rates, placement, capacity and time limits. Manual mode requires one provider and an explicit gpu. The planner makes no network requests.
