"""Offline build and comparison of a textured EEVEE animation on the public Tea First scene."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import math
import zlib

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[2]
FRAMES = list(range(430, 456))
LIMIT = 48 * 1024**2

DRAW = """
import base64, hashlib, tempfile, gpu as graphics
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
scene.render.film_transparent = False
scene.eevee.taa_render_samples = 16
textures = {n.image.name for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes
            if n.type == 'TEX_IMAGE' and n.image and n.image.packed_file and n.outputs[0].is_linked}
lights = [o for o in scene.objects if o.type == 'LIGHT' and o.data.use_shadow]
if not textures or not lights:
    raise ValueError('Expected packed image texture and shadow-casting light')
for n in frames:
    scene.frame_set(n)
    if scene.camera.name != ('T5_lid' if n < 443 else 'T6_sip'):
        raise ValueError('Unexpected shot')
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    draw(dict(frames=frames, backends=[]), folder)
    say('KITCHEN', dict(challenge=challenge, engine=scene.render.engine, renderer=graphics.platform.renderer_get(),
                        vendor=graphics.platform.vendor_get(), backend=graphics.platform.backend_type_get(),
                        version=bpy.app.version_string, build=bpy.app.build_hash.decode(), textures=len(textures),
                        lights=len(lights), samples=scene.eevee.taa_render_samples))
    for n in frames:
        data = (folder / f'{n:06}.png').read_bytes()
        say('IMAGE', dict(frame=n, png=base64.b64encode(data).decode(), sha256=hashlib.sha256(data).hexdigest()))
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(scene, challenge):
    require(re.fullmatch("[a-f0-9]{32}", challenge), "Use a fresh 32-character lowercase hex challenge")
    worker, marker, _ = (ROOT / "lib/blender/cloud_frames.py").read_text().partition('if __name__ == "__main__":')
    require(marker, "Unexpected film worker layout")
    source = worker + f"\nchallenge={challenge!r}\nframes={FRAMES!r}\n" + DRAW
    compile(source, "<kitchen>", "exec")
    data = base64.b64encode(zlib.compress(source.encode(), 9)).decode()
    return ["blender", "-b", "--factory-startup", "--disable-autoexec", str(scene), "--python-exit-code", "1",
            "--python-expr", "import zlib,base64,sys;exec(zlib.decompress(base64.b64decode(''.join(sys.argv[sys.argv.index('--')+1:]))))",
            "--", *[data[i:i+900] for i in range(0, len(data), 900)]]


def frame_image(data):
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        require(image.size == (960, 540) and image.mode == "RGB" and not image.is_animated
                and data[24:26] == b"\x08\x02", "Expected 960 by 540 RGB8 PNG")
        return image.copy()


def fingerprint(folder):
    h = hashlib.sha256()
    for n in FRAMES:
        h.update(hashlib.sha256((folder / f"{n:06}.png").read_bytes()).digest())
    return h.hexdigest()


def verify(path, challenge, output, references=()):
    """Compare with each independently frozen reference. Publish only after all checks pass."""
    require(re.fullmatch("[a-f0-9]{32}", challenge), "Invalid challenge")
    require(path.stat().st_size <= LIMIT, "Oversized animation transcript")
    lines = [line.split(" ", 1) for line in path.read_text().splitlines() if line.startswith("CLOUD-")]
    expected = ["READY", "CARD"] + ["FRAME"] * len(FRAMES) + ["END", "KITCHEN"] + ["IMAGE"] * len(FRAMES)
    require([line[0] for line in lines] == ["CLOUD-" + event for event in expected],
            "Expected one complete animation")
    ready, card, *records = [json.loads(body) for _, body in lines]
    frames = records[:len(FRAMES)]
    end, meta, *images = records[len(FRAMES):]
    require(meta["challenge"] == challenge and ready == dict(device="eevee", blender="5.3.0")
            and meta["engine"] == "BLENDER_EEVEE" and meta["version"] == "5.3.0"
            and meta["build"] == "02f0899d78e3" and meta["samples"] == 16 and meta["textures"] == 2
            and meta["lights"] == 8 and end == {} and card["name"] == meta["renderer"],
            "Unexpected build, device, scene or challenge")
    for group in (frames, images):
        require([item["frame"] for item in group] == FRAMES, "Unexpected frame order")
    require(all(type(f["s"]) in (int, float) and math.isfinite(f["s"]) and 0 <= f["s"] <= 600
                for f in frames), "Invalid frame timing")
    if references:
        require(meta["renderer"] in ("NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 4090/PCIe/SSE2")
                and meta["vendor"] in ("NVIDIA", "NVIDIA Corporation")
                and meta["backend"] in ("OPENGL", "VULKAN"), "Expected NVIDIA RTX 4090 graphics")
    else:
        require(meta["backend"] == "METAL" and meta["vendor"].startswith("Apple"), "Expected local Metal control")
    require(all(fingerprint(folder) == digest for folder, digest in references), "Reference changed")
    maxima = [dict(channel=0, tile=0, wrong_pose=[]) for _ in references]
    data = {}
    seen = set()
    for n, item in zip(FRAMES, images):
        name = f"{n:06}.png"
        raw = base64.b64decode(item["png"], validate=True)
        require(hashlib.sha256(raw).hexdigest() == item["sha256"], f"Wrong frame digest at {n}")
        im = frame_image(raw)
        digest = hashlib.sha256(im.tobytes()).digest()
        require(digest not in seen, f"Repeated pixels at {n}")
        seen.add(digest)
        data[name] = raw
        for (folder, _), peak in zip(references, maxima):
            baseline = frame_image((folder / name).read_bytes())
            diff = ImageChops.difference(im, baseline)
            means = ImageStat.Stat(diff).mean
            tile = max(high for low, high in diff.reduce(16).getextrema())
            if max(means) > peak["channel"]:
                peak.update(channel=max(means), channel_frame=n)
            if tile > peak["tile"]:
                peak.update(tile=tile, tile_frame=n)
            # Tiny motions can fit the absolute limits even when adjacent poses are swapped.
            for other in (n - 1, n + 1):
                if other not in FRAMES:
                    continue
                neighbor = frame_image((folder / f"{other:06}.png").read_bytes())
                distance = sum(ImageStat.Stat(ImageChops.difference(im, neighbor)).mean)
                if distance <= sum(means):
                    peak["wrong_pose"].append(n)
                    break
    require(all(fingerprint(folder) == digest for folder, digest in references), "Reference changed during check")
    require(all(m["channel"] <= 1 and m["tile"] <= 24 and not m["wrong_pose"] for m in maxima), f"Outside tolerance {maxima}")
    output.mkdir(mode=0o700, exist_ok=False)
    for name, raw in data.items():
        (output / name).write_bytes(raw)
    return dict(graphics_verified=bool(references), valid_draws=len(data), backend=meta["backend"],
                comparisons=maxima, fingerprint=fingerprint(output), seconds=sum(f["s"] for f in frames),
                reason="Verified textured animation" if references else "Local reference")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--scene", type=Path)
    action.add_argument("--verify", type=Path)
    parser.add_argument("--challenge", required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--reference", nargs=2, metavar=("DIR", "DIGEST"), action="append", default=[])
    args = parser.parse_args()
    if args.scene:
        if args.out or args.reference:
            parser.error("Use --out and --reference with --verify")
        print(json.dumps(command(args.scene, args.challenge)))
    else:
        if not args.out:
            parser.error("--verify requires --out")
        print(json.dumps(verify(args.verify, args.challenge, args.out,
                                [(Path(folder), digest) for folder, digest in args.reference])))
