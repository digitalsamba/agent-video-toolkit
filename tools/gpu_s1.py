"""Offline S1 checks for Disk Panic. Reads trusted local film folders. No cloud calls."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageChops, ImageStat

from cloud_render import missing, split
from gpu_plan import require

COUNT, SIZE, FPS = 540, [1920, 1080], 24


REFERENCE = "23926aa08f05d2140c1f18af16585bb756a15daf0d2680646efb06f43822a741"
SALAD_HIGH = "e5315f9b4c9ee453a58861b30972fbad949f5eb5fff9ef9629dcd86b203811f6"
SOUND = "7c8380cad580f91fa3c8a57acd6d6c625acda79933919de627b8ee5baab9257e"


def freeze(folder, count):
    names = [f"{i:06}.png" for i in range(1, count + 1)]
    require(sorted(p.name for p in folder.iterdir() if p.suffix.lower() == ".png") == names,
            "Expected one numbered PNG per frame")
    h = hashlib.sha256()
    for name in names:
        h.update(hashlib.sha256((folder / name).read_bytes()).digest())
    return h.hexdigest()


def replay(folder, count, size, workers):
    """Simulate a missing frame and a truncated write on the last worker, in a disposable copy."""
    info = dict(first=1, last=count, size=size)
    order = split(list(range(1, count + 1)), workers)
    lost, partial = order[-1][:2]
    with tempfile.TemporaryDirectory() as d:
        target = Path(d)
        for i in range(1, count + 1):
            name = f"{i:06}.png"
            if i == partial:
                (target / name).write_bytes(b"partial")
            elif i != lost:
                shutil.copyfile(folder / name, target / name)
        todo = missing(target, info)
        require(todo == sorted([lost, partial]), "Wrong recovery set")
        for i in split(todo, 1)[0]:
            name = f"{i:06}.png"
            shutil.copyfile(folder / name, target / name)
        require(freeze(target, count) == freeze(folder, count), "Resume changed frame data")
        return todo


def compare_errors(reference, candidate, limit):
    require(reference.mode == candidate.mode == "RGB" and candidate.size == reference.size, "Wrong image format")
    delta = ImageChops.difference(reference, candidate)
    error = max(ImageStat.Stat(delta).mean)
    tile = max(high for low, high in delta.reduce(16).getextrema())
    require(tile <= (24 if limit == 1 else 60), f"Damaged 16 pixel tile ({tile})")
    require(error <= limit, f"Channel mean absolute error {error:.4f} exceeds {limit}")
    return error, tile


def compare(reference, candidate, limit):
    return compare_errors(reference, candidate, limit)[0]


def correlation(a, b, rate=8000):
    require(abs(len(a) - len(b)) <= rate / FPS, "Wrong audio length")
    size = min(len(a), len(b))
    a, b = a[:size], b[:size]
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    require(norm > 0, "Empty audio")
    value = float(np.dot(a, b) / norm)
    require(value >= .98, "Audio differs or is out of sync")
    window = rate // 4
    for start in range(0, size, window):
        x, y = a[start:start + window], b[start:start + window]
        require(np.linalg.norm(x - y) <= .35 * np.linalg.norm(x) + .002 * np.sqrt(len(x)),
                "Local audio level or timing mismatch")
    return value


def audio(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", path, "-map", "0:a:0",
                                   "-ar", "44100", "-ac", "1", "-f", "f32le", "-"])
    return np.frombuffer(raw, "<f4").astype(float)


def check_movie(movie, sound, frames, *, count=COUNT, size=SIZE, fps=FPS):
    streams = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", movie]))["streams"]
    require(sorted(s["codec_type"] for s in streams) == (["audio", "video"] if sound else ["video"]),
            "Unexpected film streams")
    video = next(s for s in streams if s["codec_type"] == "video")
    require([video["width"], video["height"]] == list(size) and video["avg_frame_rate"] == f"{fps}/1"
            and video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p", "Wrong film format")
    require(video.get("sample_aspect_ratio") == "1:1" and video.get("color_range") == "tv"
            and video.get("color_primaries") == video.get("color_space") == "bt709"
            and video.get("color_transfer") in ("bt709", "iec61966-2-1"), "Wrong display metadata")
    if sound:
        sound_stream = next(s for s in streams if s["codec_type"] == "audio")
        require(sound_stream["channels"] == 1 and sound_stream["codec_name"] == "aac", "Expected mono AAC")
    pts = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
                                   "-show_entries", "frame=pts_time", "-of", "json", movie])
    stamps = json.loads(pts)["frames"]
    require(len(stamps) == count and all(abs(float(f["pts_time"]) - i / fps) < .001
                                        for i, f in enumerate(stamps)), "Wrong movie cadence")
    for s in streams:
        require(abs(float(s["start_time"])) < .001 and abs(float(s["duration"]) - count / fps) <= 1 / fps,
                "Unexpected stream timing")
    coeff = correlation(audio(sound), audio(movie), 44100) if sound else None
    command = ["ffmpeg", "-v", "error", "-xerror", "-i", movie, "-map", "0:v:0", "-fps_mode", "passthrough",
               "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    worst = 0
    with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
        try:
            for i in range(1, count + 1):
                raw = process.stdout.read(3 * size[0] * size[1])
                with Image.open(frames / f"{i:06}.png") as frame:
                    worst = max(worst, compare(frame, Image.frombytes("RGB", tuple(size), raw), 5))
            require(not process.stdout.read(1) and process.wait() == 0, "Extra frames or decode failure")
        finally:
            if process.poll() is None:
                process.kill()
    return dict(audio_correlation=coeff, movie_worst_mae=worst, transfer=video.get("color_transfer"))


def check_sequence(reference, job_path, journal, repeat=None):
    """Compare every frame of a closed public range with the single-worker Salad run."""
    from blender_job import RenderJob
    from blender_storage import collect_frames

    job = RenderJob(job_path.read_text())
    doc = job.to_dict()
    frames = doc["frames"]
    require(1 <= len(frames) <= 48 and 1 <= frames[0] <= frames[-1] <= COUNT
            and frames == list(range(frames[0], frames[-1] + 1)), "Expected a short consecutive S1 range")
    require(doc["picture"]["resolution"] == SIZE and not doc["picture"]["alpha"],
            "Expected opaque S1 resolution")
    jobs = [(job, journal)]
    if repeat:
        other = RenderJob(Path(repeat[0]).read_text())
        later = other.to_dict()
        require(later["id"] != doc["id"] and
                dict(later, id=doc["id"], created=doc["created"]) == doc,
                "Expected a distinct job with identical inputs, frames, project and settings")
        jobs.append((other, repeat[1]))
    require(freeze(reference, COUNT) == SALAD_HIGH, "Unrecognized high priority Salad reference")
    worst = [0.0] * len(jobs)
    between = 0.0
    with tempfile.TemporaryDirectory() as tmp:
        targets = []
        for i, (current, path) in enumerate(jobs):
            target = Path(tmp) / str(i)
            result = collect_frames(current, path, [], target)
            require(result["complete"], "Incomplete range")
            targets.append(target / "frames")
        for n in frames:
            name = f"{n:06}.png"
            with Image.open(reference / name) as ref:
                require(list(ref.size) == SIZE, f"Wrong frame {n}")
                baseline = ref.convert("RGB")
            first = None
            for i, folder in enumerate(targets):
                with Image.open(folder / name) as candidate:
                    worst[i] = max(worst[i], compare(baseline, candidate, 1))
                    if i:
                        between = max(between, compare(first, candidate, 1))
                    elif repeat:
                        first = candidate.copy()
    require(freeze(reference, COUNT) == SALAD_HIGH, "Reference changed during check")
    report = dict(first=frames[0], last=frames[-1], verified=len(frames), png_worst_mae=worst[0],
                  reference=SALAD_HIGH, live_qualified=False)
    if repeat:
        report.update(repeat_verified=len(frames), repeat_png_worst_mae=worst[1], between_runs_worst_mae=between)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("frames", type=Path, help="film frames folder or prepared job JSON for --sequence-journal")
    for name in ("movie", "sound"):
        parser.add_argument(name, type=Path, nargs="?")
    parser.add_argument("--sequence-journal", type=Path, help="check a closed short range against the high priority Salad run")
    parser.add_argument("--repeat", type=Path, nargs=2, metavar=("JOB", "JOURNAL"),
                        help="also compare an identical second job against Salad and the first run")
    parser.add_argument("--replay", type=int, choices=[1, 5])
    args = parser.parse_args()
    if args.repeat and not args.sequence_journal:
        parser.error("--repeat requires --sequence-journal")
    if args.sequence_journal:
        if args.movie or args.sound or args.replay:
            parser.error("Use --sequence-journal with just the reference and job")
        try:
            print(json.dumps(check_sequence(args.reference, args.frames, args.sequence_journal, args.repeat)))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        return
    if not args.movie or not args.sound:
        parser.error("The full film comparison requires a movie and sound")
    result = dict(reference=freeze(args.reference, COUNT), frames=freeze(args.frames, COUNT),
                  audio=hashlib.sha256(args.sound.read_bytes()).hexdigest(), live_qualified=False)
    require(result["reference"] == REFERENCE and result["audio"] == SOUND, "Unrecognized S1 reference or audio")
    result["movie"] = hashlib.sha256(args.movie.read_bytes()).hexdigest()
    if args.replay:
        result["simulated_workers"] = args.replay
        result["simulated_retry"] = replay(args.frames, COUNT, SIZE, args.replay)
    worst = 0
    for i in range(1, COUNT + 1):
        name = f"{i:06}.png"
        with Image.open(args.reference / name) as ref, Image.open(args.frames / name) as candidate:
            require(list(ref.size) == SIZE and ref.format == candidate.format == "PNG", f"Wrong frame {i}")
            worst = max(worst, compare(ref, candidate, 1))
    result.update(png_worst_mae=worst, **check_movie(args.movie, args.sound, args.frames))
    require(freeze(args.frames, COUNT) == result["frames"] and freeze(args.reference, COUNT) == REFERENCE
            and hashlib.sha256(args.movie.read_bytes()).hexdigest() == result["movie"]
            and hashlib.sha256(args.sound.read_bytes()).hexdigest() == SOUND, "Inputs changed during check")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
