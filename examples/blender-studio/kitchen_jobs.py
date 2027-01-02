"""Derive the public kitchen sample and local draw plan from the prepared 26-frame job."""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from blender_job import RenderJob
from blender_session import digest
from blender_storage import verify_tree
from blender_vast import sequence_plan, validate


def files(job):
    doc = job.to_dict()
    validate(job)
    sequence_plan(doc, 15)
    config = ROOT / "examples/gpu-planning"
    sample, full = [json.loads((config / f"vast-kitchen-{name}.json").read_text()) for name in ("sample", "range")]
    if (doc["frames"] != full["frames"] or doc["execution"] != full["execution"]
            or doc["project"] != full["project"] or set(doc["inputs"]["files"]) != {"scene.blend"}
            or doc["inputs"]["source_sha256"] != digest(ROOT / "examples/blender-kitchen/spec.json")):
        raise ValueError("Expected the public kitchen range and its saved scene")
    frames = sample["frames"]
    order = frames + [n for n in doc["frames"] if n not in frames]
    if sorted(order) != doc["frames"]:
        raise ValueError("Invalid sample frames")
    doc.update(frames=frames, execution=sample["execution"], id=str(uuid4()),
               created=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))
    short = RenderJob(json.dumps(doc))
    validate(short)
    return short, dict(frames=order, backends=["METAL"])


def main(path):
    job = RenderJob(path.read_text())
    short, plan = files(job)
    verify_tree(path.parent, job.to_dict()["inputs"]["files"])
    if path.with_name("local.json").exists() or path.with_name("sample.json").exists():
        raise ValueError("Use a fresh job directory")
    with path.with_name("sample.json").open("x") as stream:
        stream.write(short.json_text)
    with path.with_name("local.json").open("x") as stream:
        json.dump(plan, stream)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
