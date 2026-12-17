# Blender batch operations

Run from the root with a trusted shot spec. These commands do not rent GPUs. See [optional setup](research/setup.md) for separate read-only checks. Provider capabilities describe research or the existing studio integration. They imply no live stock or billing permission. The batch adapter has no paid CLI entry.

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

For **local only**, change the example to `"providers": [], "regions": []` and set max_hourly_usd, budget_usd and project_budget_usd to 0. Keep the placeholder digest and the other fields. This rules out every cloud offer. No account, vendor SDK or uploaded image is needed.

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

## Local reference and recovery

With the example above, substitute a full timeline before attempting film assembly. Use Blender 5.3.0, FFmpeg and ffprobe. Pass the same immutable job path to every command.

```sh
job=scratch/demo-batch/job.json
uv run tools/blender_render.py batch benchmark "$job"
uv run tools/blender_render.py batch reference "$job"
uv run tools/blender_render.py batch status "$job"
uv run tools/blender_render.py batch logs "$job"
uv run tools/blender_render.py batch resume "$job"
uv run tools/blender_render.py batch report "$job"
uv run tools/blender_render.py batch assemble "$job"
```

Benchmark records fresh, persistent and reverse CPU passes separately. Reference uses reference.sqlite and a blobs directory beside job.json. Keep these together on a private local filesystem. Resume checks stored hashes and repairs missing outputs within retry and time limits. After a crash wait for outstanding leases to expire. Use `batch cancel "$job"` to stop the reference permanently. Start a new job after cancellation. Sparse pilots cannot produce a complete movie. Use `assemble "$job" --clips` for whole selected shots. Sound and frame timing use the compiler metadata.

Only trusted, independently renderable toolkit specs are supported. Keep external caches, scripts, linked libraries and unbaked simulations out of trials. No automatic discovery of arbitrary blend dependencies. Object storage uses simulated S3 in tests. Revocation prevents accepting a returned attempt, but already issued signed links remain usable until expiry. For durable cleanup pass the submitted job's Journal as the journal argument to PrivateStore. Use that same journal, job and bucket across restarts. Call revoke on each completed or abandoned attempt before discarding its lease. It records a fence before remote deletion. Call sweep_revoked on restart and at least 660 seconds after revocation. Check that pending is zero. Repeat on errors and after any in-flight writes finish. A verified HEAD absence is a point-in-time check. Keep the journal for later sweeps. Without the journal, revocation is in memory only. This helper covers attempt PNGs. Input retention and other staging keys require separate cleanup.

Never put tokens or signed URLs in offer snapshots. Use plain source labels. The studio allocation lock still permits one live Pod at a time. Do not run studio lease tests during a rental. Failed termination or an ambiguous create requires reconciliation before another rental. See the [pilot](benchmarks/PILOT.md).
