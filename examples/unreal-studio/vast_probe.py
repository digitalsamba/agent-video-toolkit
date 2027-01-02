"""Build the public Vast Vulkan diagnostic offline. No provider client, editor or assets."""

import hashlib
import json

from salad_probe import IMAGE, command


def plan():
    # Keep the draw implementation and return format identical to the native Debian control.
    args = command(dzn=False)
    request = dict(
        image=IMAGE,
        disk=30,
        runtype="args",
        args=args,
        env="-e NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,display",
        cancel_unavail=True,
        target_state="running",
    )
    encoded = json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
    return dict(
        public_probe=request,
        sha256=hashlib.sha256(encoded).hexdigest(),
        provisioning_enabled=False,
        workload="Vulkan offscreen triangle",
        graphics_verified=False,
        unreal_verified=False,
        verify="uv run tools/unreal_benchmark.py graphics-report PROBE_LOG",
    )


if __name__ == "__main__":
    print(json.dumps(plan()))
