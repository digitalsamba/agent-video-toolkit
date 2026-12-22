"""Settle a walk made on a flat floor onto uneven ground.

The walk verbs plant feet at floor level. `settle` reads the finished walk, lifts each foot by the
ground under it and carries the body on a smooth line that follows the two. Call it after the walk and
before a hand is solved onto anything, because it moves the shoulders.
"""

import numpy as np


def lifts(left, right, height, smooth=21, low=0.6):
    """How far to raise each foot and the body on every frame.

    `left` and `right` are (frames, 2) places on the floor and `height(x, y)` is the ground. The body
    keeps nearer the lower foot (`low`), or that leg has to stretch. `smooth` is in frames and odd. Smoothing
    can carry the body a little above or below both feet for a few frames where the ground changes quickly.
    """
    if smooth < 1 or smooth % 2 == 0 or not 0.5 <= low <= 1:
        raise ValueError("Use an odd number of frames and a share from a half to one")
    feet = [np.array([float(height(x, y)) for x, y in side]) for side in (left, right)]
    body = np.minimum(*feet) * low + np.maximum(*feet) * (1 - low)
    window = np.hanning(smooth + 2)[1:-1]
    body = np.convolve(np.pad(body, smooth // 2, mode="edge"), window / window.sum(), mode="valid")
    return feet[0], feet[1], body


def settle(person, height, first, last, smooth=21, low=0.6):
    """Key the feet and the root of a `ClayPerson` onto the ground on every frame of a finished walk."""
    import bpy

    scene, frames = bpy.context.scene, range(first, last + 1)
    was = {1: [], -1: [], 0: []}
    for f in frames:
        scene.frame_set(f)
        for side in (1, -1):
            was[side].append(person.foot_t[side].location.copy())
        was[0].append(person.root.location.copy())
    left, right, body = lifts([p[:2] for p in was[1]], [p[:2] for p in was[-1]], height, smooth, low)
    for ob, at, up in ((person.foot_t[1], was[1], left), (person.foot_t[-1], was[-1], right),
                       (person.root, was[0], body)):
        for f, p, h in zip(frames, at, up):
            ob.location = (p.x, p.y, p.z + h)
            ob.keyframe_insert("location", frame=f)
