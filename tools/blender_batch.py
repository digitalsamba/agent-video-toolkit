"""Local controller for Blender batch preparation and offline planning."""

from contextlib import contextmanager
import json
from pathlib import Path
import time

from blender_job import RenderJob, _unique
from blender_provider import plan, providers
from blender_session import Local, Worker, assets, digest, write


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)


def prepare(spec, out, config, *, engine=None, res=None):
    import blender_render
    spec, out = Path(spec).resolve(), Path(out).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    checks = blender_render.run_compiler(spec, out, "prepare", res, engine)
    if not checks["passed"]:
        raise ValueError("Scene checks failed")
    final = checks["final"]
    scene = out / "scene.blend"
    worker = Worker(Local(), scene, out, time.monotonic() + 120)
    try:
        info = worker.start()
        files = assets(scene, info["dependencies"], remote=True)
    finally:
        worker.close()
    inputs = dict(blend=scene.name, files=files, scene=final["scene"], source_sha256=digest(spec),
                  blender_version=checks["blender"], blender_build=final["build"],
                  compiler_version=digest(blender_render.COMPILER), toolkit_revision=config["toolkit_revision"],
                  independence=config["independence"], image_sha256=config["image_sha256"])
    job = RenderJob.resolve(checks, project=config["project"], inputs=inputs, settings=final["settings"],
                            execution=config["execution"], frames=config.get("frames"))
    write(out / "job.json", job.to_dict())
    return job


def request(job, frame, *, local_reference=False, persistent=True):
    doc = job.to_dict()
    if frame not in doc["frames"]:
        raise ValueError("Frame outside job")
    picture = doc["picture"]
    shot = next(s for s in picture["shots"] if s["frames"][0] <= frame <= s["frames"][1])
    return dict(mode="final", frame=frame, seed=picture["seed"], scene=doc["inputs"]["scene"],
                build=doc["inputs"]["blender_build"], expected_camera=shot["camera"], edits={},
                settings={k: v for k, v in picture.items() if k != "shots"},
                local_reference=local_reference, persistent=persistent)


@contextmanager
def worker_session(job, root, folder, provider, deadline, *, reference=False):
    inputs = job.to_dict()["inputs"]
    scene = root / inputs["blend"]
    worker = Worker(provider, scene, folder, deadline)
    worker.manifest = inputs["files"]
    try:
        info = worker.start()
        if info["blender"] != inputs["blender_version"] or info["build"] != inputs["blender_build"]:
            raise ValueError("Worker Blender version or build mismatch")
        if not reference:
            opts = job.to_dict()["execution"]
            if (info["device"].split()[0] not in opts["backends"]
                    or opts.get("gpu", "") not in info["device"]):
                raise ValueError("Unexpected GPU model or backend")
        yield worker
    finally:
        worker.close()


class SecureRental:
    """Retain the studio's exclusive lock, ledger, quote, timer and cleanup path."""

    def __init__(self, args, root, folder):
        self.args, self.root, self.folder = args, root, folder

    @contextmanager
    def open(self, job):
        import blender_pod
        doc = job.to_dict()
        opts, inputs = doc["execution"], doc["inputs"]
        args = self.args
        if ("runpod" not in opts["providers"] or "OPTIX" not in opts["backends"]
                or args.gpu != opts.get("gpu") or not args.image.endswith("@sha256:" + inputs["image_sha256"])
                or args.max_seconds > opts["max_seconds"] or args.provision_timeout > opts["provision_seconds"]
                or args.max_hourly_usd > opts["max_hourly_usd"] or args.budget_usd > opts["budget_usd"]
                or args.project_budget_usd > opts["project_budget_usd"]):
            raise ValueError("Studio request outside batch limits")
        deadline = time.monotonic() + args.max_seconds
        with blender_pod.lease(args, self.folder, inputs["files"], deadline) as provider:
            with worker_session(job, self.root, self.folder, provider, deadline) as worker:
                yield worker


def add_parser(sub):
    batch = sub.add_parser("batch", help="prepare and plan Cycles frames offline")
    actions = batch.add_subparsers(dest="action", required=True)
    actions.add_parser("providers", help="list known provider capabilities")
    gpus = actions.add_parser("gpus", help="inspect a local offer snapshot")
    gpus.add_argument("offers")
    build = actions.add_parser("prepare", help="compile a trusted spec without rendering the animation")
    build.add_argument("spec")
    build.add_argument("--out", required=True, help="new private job directory")
    build.add_argument("--config", required=True)
    build.add_argument("--engine", choices=["cycles"])
    build.add_argument("--res")
    estimate = actions.add_parser("plan", help="compare a job against a local offer snapshot")
    estimate.add_argument("job")
    estimate.add_argument("--offers")


def main(args):
    try:
        if args.action == "providers":
            result = providers()
        elif args.action == "gpus":
            result = read(args.offers)
        elif args.action == "prepare":
            job = prepare(args.spec, args.out, read(args.config), engine=args.engine, res=args.res)
            result = dict(job=str(Path(args.out) / "job.json"), picture_hash=job.picture_hash)
        else:
            result = plan(RenderJob(Path(args.job).read_text()), read(args.offers) if args.offers else [])
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
