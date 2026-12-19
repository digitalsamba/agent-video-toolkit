"""Place a complete, self-contained Blender portrait in a different shot."""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def _vector(point):
    v = Vector(point)
    if len(v) != 3 or not all(isfinite(x) for x in v):
        raise ValueError("Use a finite three-dimensional position")
    return v


def placement(reference, target, *, scale=1.0, yaw=0.0):
    """Map a fixed point in the source file to the set. Yaw is in radians about Z."""
    if not isfinite(scale) or scale <= 0 or not isfinite(yaw):
        raise ValueError("Use positive scale and a finite yaw")
    return (
        Matrix.Translation(_vector(target))
        @ Matrix.Rotation(yaw, 4, "Z")
        @ Matrix.Scale(scale, 4)
        @ Matrix.Translation(-_vector(reference))
    )


def _delay(objects, actions, frames):
    """Delay only the freshly appended keyframe actions, including their handles."""
    if not frames:
        return
    for obj in objects:
        for owner in (obj, obj.data, getattr(obj.data, "shape_keys", None)):
            ad = getattr(owner, "animation_data", None)
            if ad and (ad.nla_tracks or (ad.action and ad.action not in actions)):
                raise ValueError("Delay needs independent keyframe actions without NLA")
    curves = []
    for action in actions:
        if action.library:
            raise ValueError("Cannot delay linked actions")
        for layer in action.layers:
            for strip in layer.strips:
                if strip.type != "KEYFRAME":
                    raise ValueError("Delay needs a keyframe strip")
                for bag in strip.channelbags:
                    for curve in bag.fcurves:
                        if curve.modifiers or curve.sampled_points:
                            raise ValueError("Delay needs keyframes without modifiers or sampled points")
                        curves.append(curve)
    for curve in curves:
        for key in curve.keyframe_points:
            left, right = key.handle_left.copy(), key.handle_right.copy()
            key.co.x += frames
            key.handle_left = (left.x + frames, left.y)
            key.handle_right = (right.x + frames, right.y)
        curve.update()


@dataclass
class Portrait:
    handle: bpy.types.Object
    objects: dict[str, bpy.types.Object]


def append_portrait(path, name, *, delay=0.0):
    """Append one trusted, single-character file to a disposable Blender 5.3 set.

    Use a local rig without linked assets, nested instances or scenery. Every object
    except lights and cameras belongs to the figure, including rig controls. The
    returned mapping uses names from the original file. Only the collection instance
    enters the active scene. A failure during import can leave unused data in memory.

    Positive delay starts the action later, in source frames. Use only directly
    keyed actions and pose-driven expressions. Scene-time drivers, simulations,
    animated materials, NLA and time remapping are outside this helper's scope.
    """
    source = Path(path).resolve(strict=True)
    if not source.is_file() or source.suffix.lower() != ".blend":
        raise ValueError("Choose a portrait .blend file")
    if not name or not isfinite(delay):
        raise ValueError("Provide a name and a finite delay")
    previous = {a.as_pointer() for a in bpy.data.actions}
    with bpy.data.libraries.load(str(source), link=False) as (available, loaded):
        names = list(available.objects)
        # Blender replaces items of the assigned list with Object references.
        loaded.objects = names.copy()
    objects = {}
    for key, obj in zip(names, loaded.objects, strict=True):
        if obj is None or obj.library or obj.instance_type != "NONE":
            raise ValueError(f"Expected an ordinary local object for {key}")
        if obj.type not in {"CAMERA", "LIGHT"}:
            objects[key] = obj
    if not objects:
        raise ValueError("Portrait contains no character objects")
    fresh = {a for a in bpy.data.actions if a.as_pointer() not in previous}
    _delay(objects.values(), fresh, delay)
    collection = bpy.data.collections.new(name)
    for actor in objects.values():
        collection.objects.link(actor)
    handle = bpy.data.objects.new(name, None)
    handle.instance_type = "COLLECTION"
    handle.instance_collection = collection
    bpy.context.scene.collection.objects.link(handle)
    return Portrait(handle, objects)
