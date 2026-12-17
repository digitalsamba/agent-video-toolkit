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

Use only trusted, independently renderable scenes. Local package support does not authorise upload. Keep marketplace trials restricted to the approved public fixture. Object storage uses simulated S3 in tests. Revocation prevents accepting a returned attempt, but already issued signed links remain usable until expiry. For durable cleanup pass the submitted job's Journal as the journal argument to PrivateStore. Use that same journal, job and bucket across restarts. Call revoke on each completed or abandoned attempt before discarding its lease. It records a fence before remote deletion. Call sweep_revoked on restart and at least 660 seconds after revocation. Check that pending is zero. Repeat on errors and after any in-flight writes finish. A verified HEAD absence is a point-in-time check. Keep the journal for later sweeps. Without the journal, revocation is in memory only. This helper covers attempt PNGs. Input retention and other staging keys require separate cleanup.

Never put tokens or signed URLs in offer snapshots. Use plain source labels. The studio allocation lock still permits one live Pod at a time. Do not run studio lease tests during a rental. Failed termination or an ambiguous create requires reconciliation before another rental. See the [pilot](benchmarks/PILOT.md).

## Authored Cycles scenes

Use the configuration above with a new output directory. This operation is local. It reads a trusted blend with automatic script execution disabled. Review the files in job.json before considering any transfer.

```sh
uv run tools/blender_render.py batch package path/to/scene.blend --out scratch/authored --config config.json
uv run tools/blender_render.py batch plan scratch/authored/job.json
uv run tools/blender_render.py batch reference scratch/authored/job.json
```

* Use a saved active camera, a timeline starting at 1 with unit steps, integer fps and the supported Cycles PNG settings. For multiple cameras supply a config shots array of objects with id, camera and inclusive frames covering the timeline. Assembly uses silent metadata for authored files. It does not import Blender sequencer audio or generate still-surface probes. Toolkit specs keep the existing sound and assembly path.
* Keep all unpacked assets below the blend directory. Use Blender relative paths, including inside linked libraries. Blender resolves each library base. The controller copies only discovered files, preserves layout and checks SHA256 after reopening. Supported extensions are in blender_job.ASSET_SUFFIXES. Symlinks, missing assets and paths outside the package fail preparation. Use simple ASCII filenames for Pod transport.
* Use independent for stateless scenes. For supported point caches set independence to baked, bake every frame to Blender's local disk cache and keep the original filename. The controller expects the blendcache directory and BPHYSICS header for every required file. This verifies presence and transfer integrity. Check representative frames for correct simulation behaviour. External cache directories, fluid, dynamic paint, ocean, simulation nodes, tiled textures and file sequences need conversion first. All particle systems require disk bakes, including static hair. Prefer a single geometry cache where suitable. Embedded executable text and external scripts are unsupported. This is a trusted-input workflow and cannot prove that arbitrary add-ons or procedural scenes are self-contained.
* Both prepare and package check every requested frame without rendering. Animated exposure is captured in the picture hash. Unexpected changes to other tracked settings or cameras stop the job. The Pod adapter repeats the check locally before reservation. The local check allows 120 seconds plus one second per selected frame. Failed attempts can leave diagnostics in the output directory. Retry in a new directory. Existing v1 jobs keep their original interpretation.

## Recover a queued upload

The offline controller contract in tools/blender_queue.py expects an existing Journal lease and a PrivateStore backed by that same journal. No live vendor queue is connected. Keep account credentials on the controller. Authenticate the worker and bind its callback to the assigned lease before invoking this API.

1. Call QueueTransfers.issue with the lease, PNG SHA256 and byte count. Persist the declaration before returning the scoped PUT URL. Allow four grants per lease including the initial one. The worker must retain the exact bytes for retries.
2. Use lib/blender/frame_upload.py with a monotonic deadline. It retries transient failures twice with the same conditional write. A 412 response can follow a lost acknowledgement. Only collect on the controller can accept the stored frame. Never log the URL. Socket timeouts apply per operation. Use an external worker watchdog for a wall-clock limit, including DNS and stalled uploads.
3. Call collect with the original lease. Acknowledge accepted deliveries. Poll pending transfers within the lease. Discard fenced results. Do not retry a create operation in response to a transfer failure.
4. Call recover after a restart or cancellation and before claiming new work. Investigate local io_failed and remote cleanup_failed and repeat the call. A completed frame remains committed even if deletion fails. Expired work consumes the normal retry budget on the next claim. Sweep revoked objects after grant expiry as described above. Live integrations still need a service timer, authenticated message handling and provider resource reconciliation.
