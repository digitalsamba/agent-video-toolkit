# Reproduce the private Linux reference

Use the [studio workflow](../../../../examples/unreal-studio/README.md#operate-a-saved-take-from-the-laptop) with an existing approved private editor cache. The operator needs the toolkit Python environment, FFmpeg and ffprobe. Use a private, backed up destination outside Git with at least 1 GiB free. No local Unreal installation is needed.

## Preflight

Check existing leases, the project ledger, rights, deployment permission, transfer scope, private volume ID, region and limits. Quote again immediately before requesting a worker. The project limit covers every lease including failed and earlier runs. Subtract ancillary reserves and any spending outside this ledger. Keep that ledger across trials. Never enter an account credential on a worker.

```sh
.venv/bin/python tools/unreal_cloud.py pods
.venv/bin/python tools/unreal_cloud.py quote --max-seconds 3600 --data-center EUR-IS-1 --data-center EUR-IS-2
```

The following example costs money. Use only under a current approval for this specific trial. Set VOLUME to the authorised global volume and LIMIT to the cumulative compute and temporary disk ceiling in USD. The example caps the GPU at $0.89 per hour plus the allowance for 160 GB of temporary disk. Keep the controller online and monitor the deadline. The worker runs with no inbound ports, uses a digest pinned engine, checks Vulkan and installs the EXR reader in an isolated Python environment.

```sh
.venv/bin/python tools/unreal_cloud.py start --blank --reference \
  --volume "${VOLUME:?}" --max-seconds 3600 --idle-timeout 900 \
  --data-center EUR-IS-1 --data-center EUR-IS-2 \
  --budget-usd 0.92 --max-hourly-usd 0.89 --project-budget-usd "${LIMIT:?}" \
  --authorize-spend
```

## Run one stage at a time

Set LEASE to the returned studio name and OUT to a new private directory. Use the same OUT for both downloads. These commands do not start a rental. Use only on the matching approved worker. The client uses RunPod exec, which carries the session without SSH. The studio SSH relay in tools/unreal_remote.py handles interactive commands and has no batch render transport.

```sh
client=examples/unreal-studio/reference_client.py
.venv/bin/python "$client" "${LEASE:?}" prepare
.venv/bin/python "$client" "$LEASE" status
```

Poll status until prepare exits with code zero. This also renews the reference hold while the editor restarts. Check at least once per minute while supervising. The provider deadline and outer timeout are independent of this hold. If a launch response is lost, check status before acting. A failed phase needs diagnosis and cleanup. Never submit the same phase twice.

```sh
.venv/bin/python "$client" "$LEASE" preview --out "${OUT:?}"
```

Check chart.json for nine sets of ten passing patches and inspect pilot.mp4 for moving geometry, shadows and exposure. The preview also downloads the private snapshot. Only proceed on success.

```sh
.venv/bin/python "$client" "$LEASE" repeat
.venv/bin/python "$client" "$LEASE" status
```

After repeat exits with code zero, retrieve the original PNG edit and decoded movie evidence. Allow substantial time for transfer. The client fetches one file at a time, retries throttled reads and checks each digest. On interruption rerun retrieve with the same destination. It rejects a changed local copy. Preserve the journal and the partial files.

```sh
.venv/bin/python "$client" "$LEASE" retrieve --out "$OUT"
.venv/bin/python examples/unreal-studio/verify_reference.py "$OUT"
```

Preserve inputs.json, the store, take.json, arcs.json, chart.json, trials.json, movies, edit manifest and frames privately. Keep the verified snapshot and edit digests separately. For new comparisons use the same snapshot, camera bindings and pinned worker sources. Regenerating the scene creates new sequence identities.

## Always close

On success, failure or cancellation, check the exact active studio lease before stopping. The managed stop command targets the single outstanding Unreal worker. Confirm disappearance independently, then reconcile billing. If startup is still holding the controller lock, use `tools/unreal_cloud.py cancel "$LEASE"` through the same Python environment. Never stop another operator's resources. Keep the full reservation while charges are pending.

```sh
.venv/bin/python tools/unreal_cloud.py status
.venv/bin/python tools/unreal_cloud.py stop
.venv/bin/python tools/unreal_cloud.py pods
.venv/bin/python tools/unreal_cloud.py reconcile
```
