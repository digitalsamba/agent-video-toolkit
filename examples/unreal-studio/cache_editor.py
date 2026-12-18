"""Copy only pinned editor layers between trusted, private local mounts.

One writer, immutable source. Never execute, unpack or contact a provider.
The destination is a restore_engine cache, not a runnable container image.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from restore_engine import EDITOR_LAYERS, PIN
from stage_image import transfer, verified


def cache(source, target, *, copy=False):
    for folder in (source, target):
        if folder.is_symlink() or not folder.is_dir():
            raise ValueError("Expected an existing private directory")
    if source.samefile(target):
        raise ValueError("Use separate source and cache directories")
    index = source / "manifest.json"
    if index.is_symlink() or not index.is_file() or index.stat().st_size > 1024**2:
        raise ValueError("Missing or invalid source manifest")
    raw = index.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Wrong editor image")
    layers = json.loads(raw)["layers"]
    objects = {
        layers[n - 2]["digest"].removeprefix("sha256:"): layers[n - 2]["size"]
        for n in EDITOR_LAYERS
    }
    # Publish the manifest last. Never replace a damaged or linked cache entry.
    manifest = target / "manifest.json"
    published = manifest.exists()
    if manifest.is_symlink() or (published and not verified(manifest, len(raw), PIN)):
        raise ValueError("Unexpected destination manifest")
    missing = {}
    for sha, size in objects.items():
        dest = target / sha
        if dest.is_symlink() or dest.exists():
            if not verified(dest, size, sha):
                raise ValueError("Invalid cached layer")
        else:
            if published:
                raise ValueError("Incomplete published cache")
            missing[sha] = size
    pending = sum(missing.values()) + (0 if published else len(raw))
    result = dict(total_bytes=sum(objects.values()) + len(raw), missing_bytes=pending,
                  missing_layers=len(missing), copied_bytes=0, ready=published)
    if not copy or published:
        return result
    with tempfile.TemporaryDirectory(dir=target) as work:
        part = Path(work) / "part"
        for sha, size in missing.items():
            src = source / sha
            if src.is_symlink() or not src.is_file():
                raise ValueError("Missing or linked source layer")
            with src.open("rb") as stream:
                transfer(stream, part, size, sha)
            if not verified(part, size, sha):
                raise ValueError("Layer readback failed")
            os.replace(part, target / sha)
        part.write_bytes(raw)
        if not verified(part, len(raw), PIN):
            raise ValueError("Manifest readback failed")
        os.replace(part, manifest)
    result.update(copied_bytes=pending, ready=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--copy", action="store_true", help="Write missing verified objects")
    args = parser.parse_args()
    try:
        print(json.dumps(cache(args.source, args.target, copy=args.copy)))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Cache check failed ({type(exc).__name__})\n")
