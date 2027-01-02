"""Bind a saved GPU recommendation to one supervised command and its actual payload."""

from datetime import datetime, timezone
from pathlib import Path
import math

from gpu_plan import decide, fingerprint, read, require

LEDGER = Path(__file__).resolve().parents[1] / "scratch/gpu-approvals"


def options(parser):
    parser.add_argument("--gpu-plan", type=Path, help="compare saved offers offline and bind the selected route")
    parser.add_argument("--approve-plan", help="one-use digest from this command's --gpu-plan preview")


def check_flags(args, launching):
    if args.approve_plan and not args.gpu_plan:
        raise ValueError("--approve-plan requires --gpu-plan")
    if args.gpu_plan and bool(args.approve_plan) != launching:
        raise ValueError("Use --approve-plan only with a paid start, and always for a planned start")


class Review:
    def __init__(self, path, *, requested, workload, files, image, scope):
        self.path = path
        self.document = read(path)
        require(not self.document.get("replay"), "Replay cannot be approved")
        self.saved = fingerprint(self.document)
        job = self.document["job"]
        require(job["workload"] == workload, "Different workload")
        require(set(job["files"]) == set(files), "Classify the exact payload files: " + ", ".join(sorted(files)))
        if requested != "auto":
            require(job["provider"] in ("auto", requested), "Conflicting provider choices")
            job["provider"] = requested
        self.requested = requested
        self.result = decide(self.document, datetime.now(timezone.utc))
        selected = self.result["selected"]
        self.offer = None
        self.result.update(files=files, scope=scope)
        if not selected or selected["provider"] == "local":
            return
        offer = next(o for o in self.document["offers"] if o["id"] == selected["id"])
        require(offer["image_digest"] == image.split("@sha256:")[-1], "Different worker image")
        version = "unreal-v1" if workload == "unreal" else "film-v1"
        require(offer["command_version"] == version and offer["cleanup_version"] == "cleanup-v1",
                "Update command and cleanup qualification")
        self.offer = offer
        self.result["approval"] = fingerprint([self.saved, requested, selected["id"], files, scope])

    def verify(self, approval):
        require(self.offer and approval and approval == self.result["approval"], "Missing or changed GPU approval")
        current = read(self.path)
        require(fingerprint(current) == self.saved, "GPU plan changed")
        if self.requested != "auto":
            current["job"]["provider"] = self.requested
        fresh = decide(current, datetime.now(timezone.utc))["selected"]
        require(fresh and fresh["id"] == self.offer["id"], "Refresh expired quote or qualification")

    def check_payload(self, work, worker):
        from blender_session import digest
        for base, files in ((work, self.result["files"]), (worker, self.result["scope"]["scripts"])):
            for name, expected in files.items():
                path = base / name
                require(not path.is_symlink() and path.is_file() and digest(path) == expected,
                        "Reviewed content changed before transfer")

    def live(self, rate, capacity):
        self.verify(self.result["approval"])
        require(math.isfinite(rate) and 0 < rate <= self.offer["hourly_usd"]
                and capacity >= self.offer["workers"], "Live price or stock outside approved limits")

    def consume(self, approval):
        self.verify(approval)
        LEDGER.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            (LEDGER / approval).touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            raise ValueError("Approval used. Reconcile this attempt and refresh the plan") from None
