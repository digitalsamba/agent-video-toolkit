"""Inside Blender, for tools/cloud_render.py. Two jobs, both plain files in and out:

    blender -b scene.blend -P cloud_frames.py -- pack settings.json     one self-contained copy, and a report on it
    blender -b scene.blend -P cloud_frames.py -- draw plan.json FOLDER  the frames in the plan's order

`draw` never waits for anybody: a finished frame is a PNG in FOLDER, and whoever wants it takes it from there.
FOLDER/done.json, when it appears, lists frames another machine has finished, so they are skipped."""

import json
import os
from pathlib import Path
import shutil
import sys
import time

import bpy


def say(word, data):
    print(f"\nCLOUD-{word} " + json.dumps(data), flush=True)


def cannot_travel(scene):
    """Why this scene would come out wrong somewhere else, in words the person can act on. Empty when it is fine."""
    found = []

    def cache(what, owner, point_cache):
        if not point_cache.is_baked:
            found.append(f"{what} on {owner} is not baked: bake it, save, and try again")
        elif point_cache.use_disk_cache or point_cache.use_external:
            found.append(f"{what} on {owner} is baked to files on disk: turn Disk Cache off, bake again, and save")

    if scene.rigidbody_world:
        cache("the rigid body simulation", scene.name, scene.rigidbody_world.point_cache)
    for obj in scene.objects:
        for mod in obj.modifiers:
            if not mod.show_render:
                continue
            if mod.type in {"CLOTH", "SOFT_BODY"}:
                cache(mod.type.lower().replace("_", " "), obj.name, mod.point_cache)
            elif mod.type in {"FLUID", "DYNAMIC_PAINT", "OCEAN"} and not (mod.type == "OCEAN" and not mod.is_cached):
                found.append(f"{mod.type.lower().replace('_', ' ')} on {obj.name} keeps files outside the scene, "
                             "which cannot be sent: draw this scene on your own machine")
        for system in obj.particle_systems:
            hair = system.settings.type == "HAIR"
            if system.use_hair_dynamics if hair else system.settings.physics_type != "NO":
                cache("particles", obj.name, system.point_cache)
    if any(node.type == "SIMULATION_OUTPUT" for group in bpy.data.node_groups if group.users for node in group.nodes):
        found.append("a geometry nodes simulation cannot be sent: turn it into plain geometry first")
    found += [f"the volume {v.filepath} is a file outside the scene, which cannot be sent" for v in bpy.data.volumes
              if v.users and v.filepath and not v.packed_file]
    found += [f"the Alembic or USD file {c.filepath} cannot be sent: turn it into plain geometry first"
              for c in bpy.data.cache_files if c.users]
    found += [f"the linked file {lib.filepath} is missing" for lib in bpy.data.libraries
              if not Path(bpy.path.abspath(lib.filepath)).is_file()]
    editor = scene.sequence_editor
    if editor and scene.render.use_sequencer and any(s.type != "SOUND" and not s.mute for s in getattr(editor, "strips_all", [])):
        found.append("the video sequencer is part of the picture: turn Sequencer off under Output, Post Processing")
    # A plain sum is worked out without Python. Anything else needs a script to run by itself, which is off out there
    owners = set(bpy.data.user_map()) | {o.node_tree for o in bpy.data.user_map() if getattr(o, "node_tree", None)}
    found += [f"a driver on {owner.name} needs Python ({curve.driver.expression}): bake it to keyframes, or make it a plain sum"
              for owner in owners if getattr(owner, "animation_data", None) for curve in owner.animation_data.drivers
              if curve.driver.type == "SCRIPTED" and not curve.driver.is_simple_expression]
    return found


def pack(settings):
    scene, out = bpy.context.scene, Path(settings["out"])
    r, c = scene.render, scene.cycles
    problems = cannot_travel(scene)
    if scene.camera is None and not any(m.camera for m in scene.timeline_markers):
        problems.append("the scene has no camera")
    if r.use_border:
        problems.append("only part of the picture is set to be drawn: turn Render Region off")
    outside = [p for p in bpy.utils.blend_paths(absolute=True, packed=False, local=False) if p]
    movies = [i for i in bpy.data.images if i.source == "MOVIE" and i.users]
    for n, image in enumerate(movies):  # Blender cannot put a video inside the .blend: it travels beside it
        source = Path(bpy.path.abspath(image.filepath, library=image.library))
        if source.is_file():
            target = out.parent / f"movie-{n}{source.suffix.lower()}"
            shutil.copyfile(source, target)
            image.filepath = "//" + target.name
        else:
            problems.append(f"the video {image.filepath} of image '{image.name}' is missing")
    problems += [f"image '{i.name}' is a sequence of files: make it one video or pack it as separate images"
                 for i in bpy.data.images if i.source == "SEQUENCE" and i.users]
    for image in bpy.data.images:
        if image.source == "FILE" and image.users and not image.packed_file:
            if not Path(bpy.path.abspath(image.filepath, library=image.library)).is_file():
                problems.append(f"the picture {image.filepath} of image '{image.name}' is missing")
    if settings.get("size"):
        r.resolution_x, r.resolution_y = settings["size"]
        r.resolution_percentage = 100
    if settings.get("samples"):
        c.samples = scene.eevee.taa_render_samples = settings["samples"]
    c.denoising_use_gpu = True  # on the processor this one step can take most of the frame
    if hasattr(r.image_settings, "media_type"):
        r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA" if r.film_transparent else "RGB"
    r.image_settings.color_depth = "8"
    r.image_settings.compression = 15
    first, last = settings.get("frames") or (scene.frame_start, scene.frame_end)
    if first < 0:
        problems.append("the film starts before frame 0: move it to start at 0 or later")
    picture = [v * r.resolution_percentage // 100 for v in (r.resolution_x, r.resolution_y)]  # as Blender rounds it
    if any(v % 2 for v in picture):
        problems.append(f"the picture is {picture[0]}x{picture[1]}, and a film needs even numbers: change the size")
    eevee = "EEVEE" in r.engine
    if not eevee and r.engine != "CYCLES":
        problems.append(f"the render engine is {r.engine}: choose Eevee or Cycles")
    if not problems:
        bpy.ops.file.pack_all()
        if bpy.data.libraries:
            bpy.ops.file.pack_libraries()
        bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    notes = [f"the script {text.name} inside the scene does not run on a rented machine. Fine for a rig's buttons, "
             "wrong if it moves or changes anything" for text in bpy.data.texts if text.use_module]
    say("SCENE", dict(problems=problems, notes=notes, engine="eevee" if eevee else "cycles", first=first, last=last,
                      size=picture, alpha=r.film_transparent, assets=outside,
                      samples=scene.eevee.taa_render_samples if eevee else c.samples, fps=r.fps / r.fps_base,
                      sound=bool(getattr(scene.sequence_editor, "strips_all", None)
                                 and any(s.type == "SOUND" for s in scene.sequence_editor.strips_all)),
                      version=list(bpy.app.version[:2]), files=[p.name for p in sorted(out.parent.glob("movie-*"))]))


def gpu(scene, wanted):
    """The first of `wanted` this machine has. Drawing on the processor would be slow and dear, so it is refused."""
    if "EEVEE" in scene.render.engine:
        return "eevee"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in wanted:
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices()
        for device in prefs.devices:
            device.use = device.type == backend
        names = [d.name for d in prefs.devices if d.use]
        if names:
            scene.cycles.device = "GPU"
            return f"{backend}: {', '.join(names)}"
    raise SystemExit("No graphics card for Cycles on this machine")


def draw(plan, folder):
    scene = bpy.context.scene
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.use_persistent_data = True
    info = dict(device=gpu(scene, plan["backends"]), blender=bpy.app.version_string)
    say("READY", info)
    check_card = info["device"] == "eevee"
    for frame in plan["frames"]:
        try:
            if frame in json.loads((folder / "done.json").read_text()):
                continue
        except (OSError, ValueError):
            pass
        if (folder / f"{frame:06d}.png").exists():
            continue
        start = time.monotonic()
        scene.frame_set(frame)
        part = folder / f"part-{frame:06d}.png"
        scene.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        if check_card:
            import gpu as graphics
            name = graphics.platform.renderer_get()
            say("CARD", dict(name=name))
            if not plan.get("allow_software") and (not name or any(
                w in name.lower() for w in ("llvmpipe", "softpipe", "software", "swiftshader")
            )):
                raise SystemExit("Eevee is drawing on the processor here, not on a graphics card")
            check_card = False
        os.replace(part, folder / f"{frame:06d}.png")  # a name without "part" is a whole file
        say("FRAME", dict(frame=frame, s=round(time.monotonic() - start, 3)))
    say("END", {})


if __name__ == "__main__":
    job, *rest = sys.argv[sys.argv.index("--") + 1:]
    data = json.loads(Path(rest[0]).read_text())
    pack(data) if job == "pack" else draw(data, Path(rest[1]))
