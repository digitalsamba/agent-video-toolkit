"""Check a silent, opaque Blender film against a frozen local sequence without cloud access."""
import argparse
import json
from pathlib import Path

from PIL import Image

from blender_session import digest
from gpu_plan import require
from gpu_s1 import check_movie, compare_errors, freeze


def check(reference, expected, frames, movie, *, count, size, fps):
    require(count > 0 and fps > 0 and min(size) > 0, "Invalid film settings")
    require(reference.resolve() != frames.resolve(), "Use a separate candidate directory")
    require(freeze(reference, count) == expected, "Reference changed")
    candidate = freeze(frames, count)
    worst = tile = 0
    for i in range(1, count + 1):
        name = f"{i:06}.png"
        with Image.open(reference / name, formats=["PNG"]) as ref, Image.open(frames / name, formats=["PNG"]) as pic:
            require(ref.size == tuple(size) and not ref.is_animated and not pic.is_animated, f"Invalid frame {i}")
            try:
                mean, block = compare_errors(ref, pic, 1)
            except ValueError as exc:
                raise ValueError(f"Frame {i}: {exc}") from exc
            worst, tile = max(worst, mean), max(tile, block)
    encoded = digest(movie)
    result = check_movie(movie, None, frames, count=count, size=size, fps=fps)
    require(freeze(reference, count) == expected and freeze(frames, count) == candidate, "Frames changed during check")
    require(digest(movie) == encoded, "Movie changed during check")
    return dict(movie=encoded, count=count, png_worst_mae=worst, worst_tile=tile, frames=candidate, **result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="Local six-digit RGB PNGs starting at 000001")
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--expected", help="Digest from the initial reference check")
    parser.add_argument("--frames", type=Path)
    parser.add_argument("--movie", type=Path)
    parser.add_argument("--size", type=int, nargs=2, metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--fps", type=int)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("Use a positive frame count")
    options = (args.expected, args.frames, args.movie, args.size, args.fps)
    if all(value is None for value in options):
        print(freeze(args.reference, args.count))
    elif not all(options):
        parser.error("Supply --expected, --frames, --movie, --size and --fps together")
    else:
        print(json.dumps(check(args.reference, args.expected, args.frames, args.movie,
                               count=args.count, size=args.size, fps=args.fps)))


if __name__ == "__main__":
    main()
