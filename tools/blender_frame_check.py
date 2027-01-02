"""Freeze local RGB reference frames and compare a closed public Blender job offline."""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from PIL import Image, ImageChops

from blender_job import RenderJob
from blender_storage import collect_frames, validate_png
from gpu_s1 import compare


def fingerprint(job, directory):
    doc = job.to_dict()
    picture = doc["picture"]
    if picture["alpha"] or picture["depth"] != 8 or doc["execution"]["sensitivity"] != "public":
        raise ValueError("Expected public opaque 8-bit RGB output")
    digest = hashlib.sha256(job.picture_hash.encode())
    for n in doc["frames"]:
        name = f"{n:06}.png"
        digest.update(name.encode())
        digest.update(validate_png(directory / name, picture).encode())
    return digest.hexdigest()


def check(job, directory, expected, journal):
    if fingerprint(job, directory) != expected:
        raise ValueError("Reference images, frame numbers or scene settings changed")
    worst = tile = 0
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "checked"
        result = collect_frames(job, journal, [], target)
        if not result["complete"]:
            raise ValueError("Expected every requested frame")
        for n in result["verified"]:
            name = f"{n:06}.png"
            with Image.open(directory / name) as ref, Image.open(target / "frames" / name) as candidate:
                try:
                    worst = max(worst, compare(ref, candidate, 1))
                except ValueError as exc:
                    raise ValueError(f"Frame {n} failed comparison. {exc}") from exc
                delta = ImageChops.difference(ref, candidate).reduce(16)
                tile = max(tile, max(high for low, high in delta.getextrema()))
    if fingerprint(job, directory) != expected:
        raise ValueError("Reference changed during comparison")
    return dict(verified=result["verified"], worst_channel_mae=worst, worst_tile=tile, live_qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("reference", type=Path, help="directory with six-digit PNGs")
    parser.add_argument("--journal", type=Path)
    parser.add_argument("--expected", help="fingerprint frozen before the trial")
    args = parser.parse_args()
    if (args.journal is None) != (args.expected is None):
        parser.error("Use --journal and --expected together")
    try:
        job = RenderJob(args.job.read_text())
        if args.journal is None:
            report = dict(fingerprint=fingerprint(job, args.reference), frames=job.to_dict()["frames"])
        else:
            report = check(job, args.reference, args.expected, args.journal)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
