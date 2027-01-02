"""Public Blender 5.3 EEVEE diagnostic. Build a worker command or verify its transcript offline."""

import argparse
import base64
import hashlib
import io
import json
import re
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parents[2]

SCENE = """
import base64, hashlib, tempfile, gpu as graphics
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = scene.render.resolution_y = 128
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
scene.render.dither_intensity = 0
scene.view_settings.view_transform = 'Raw'
scene.eevee.taa_render_samples = 8
world = bpy.data.worlds.new('Black')
world.use_nodes = True
world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0
scene.world = world
bpy.ops.object.camera_add(location=(0, 0, 4))
scene.camera = bpy.context.object
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = 4
bpy.ops.mesh.primitive_cube_add(size=1)
box = bpy.context.object
material = bpy.data.materials.new('Signal')
material.use_nodes = True
nodes = material.node_tree.nodes
emit = nodes.new('ShaderNodeEmission')
emit.inputs['Color'].default_value = (1, 0, 0, 1)
material.node_tree.links.new(emit.outputs[0], nodes.get('Material Output').inputs[0])
box.data.materials.append(material)
for frame, x in [(1, -0.75), (2, 0.75)]:
    box.location.x = x
    box.keyframe_insert(data_path='location', frame=frame)
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    draw(dict(frames=[1, 2], backends=[]), folder)
    images = []
    for frame in (1, 2):
        data = (folder / f'{frame:06}.png').read_bytes()
        images.append(dict(png=base64.b64encode(data).decode(), sha256=hashlib.sha256(data).hexdigest()))
    say('PROBE', dict(challenge=challenge, engine=scene.render.engine, renderer=graphics.platform.renderer_get(),
                      vendor=graphics.platform.vendor_get(), backend=graphics.platform.backend_type_get(),
                      version=bpy.app.version_string, build=bpy.app.build_hash.decode(), images=images))
"""


def command(challenge=None):
    if challenge is not None and not re.fullmatch("[a-f0-9]{32}", challenge):
        raise ValueError("Expected 32 lowercase hex characters")
    # Use the film worker itself, including its first-render hardware check.
    worker, marker, _ = (ROOT / "lib/blender/cloud_frames.py").read_text().partition('if __name__ == "__main__":')
    if not marker:
        raise ValueError("Unexpected film worker layout")
    code = worker + f"\nchallenge = {challenge!r}\n" + SCENE
    compile(code, "<eevee-probe>", "exec")
    payload = base64.b64encode(zlib.compress(code.encode(), 9)).decode()
    return ["blender", "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
            "--python-expr", "import zlib,base64,sys;exec(zlib.decompress(base64.b64decode(''.join(sys.argv[sys.argv.index('--')+1:]))))",
            "--", *[payload[i:i + 900] for i in range(0, len(payload), 900)]]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(path, challenge=None):
    from PIL import Image

    if challenge is not None and not re.fullmatch("[a-f0-9]{32}", challenge):
        raise ValueError("Expected 32 lowercase hex characters")
    check(path.stat().st_size <= 65536, "Oversized EEVEE transcript")
    lines = [line for line in path.read_text().splitlines() if line.startswith("CLOUD-")]
    check([line.split(" ", 1)[0] for line in lines] ==
          ["CLOUD-READY", "CLOUD-CARD", "CLOUD-FRAME", "CLOUD-FRAME", "CLOUD-END", "CLOUD-PROBE"],
          "Expected one complete EEVEE draw sequence")
    ready, card, first, second, end, result = [json.loads(line.split(" ", 1)[1]) for line in lines]
    check(result.get("challenge") == challenge, "Unexpected EEVEE challenge")
    check(ready == dict(device="eevee", blender="5.3.0") and result["engine"] == "BLENDER_EEVEE"
          and result["version"] == ready["blender"] and result["build"] == "02f0899d78e3"
          and [first["frame"], second["frame"]] == [1, 2] and end == {}, "Unexpected worker or frames")
    check(card["name"] == result["renderer"] and len(result["images"]) == 2, "Inconsistent device or image count")
    for center, item in zip((40, 88), result["images"]):
        raw = base64.b64decode(item["png"], validate=True)
        check(hashlib.sha256(raw).hexdigest() == item["sha256"], "Wrong PNG digest")
        with Image.open(io.BytesIO(raw), formats=["PNG"]) as im:
            check(im.size == (128, 128) and im.format == "PNG" and im.mode == "RGB" and not im.is_animated, "Wrong EEVEE image")
            im.load()
            for y in range(128):
                for x in range(128):
                    distance = max(abs(x + .5 - center), abs(y + .5 - 64))
                    if abs(distance - 16) < 2:
                        continue  # Ignore only the antialiased boundary.
                    red, green, blue = im.getpixel((x, y))
                    check(max(abs(red - (255 if distance < 16 else 0)), green, blue) <= 1,
                          "Unexpected EEVEE pixels")
    hardware = (result["renderer"] in ("NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 4090/PCIe/SSE2")
                and result["vendor"] in ("NVIDIA", "NVIDIA Corporation")
                and result["backend"] in ("OPENGL", "VULKAN"))
    return dict(graphics_verified=hardware, valid_draws=2, backend=result["backend"],
                reason="RTX 4090 EEVEE draw passed" if hardware else "Expected a native NVIDIA RTX 4090 renderer")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--challenge", help="fresh 32-character lowercase hex value for this run")
    args = parser.parse_args()
    report = verify(args.verify, args.challenge) if args.verify else command(args.challenge)
    print(json.dumps(report))
    if args.verify and not report["graphics_verified"]:
        raise SystemExit(2)
