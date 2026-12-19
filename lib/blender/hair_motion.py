"""Read the fitted shoulders in each pose of the finished animation."""

from __future__ import annotations

import bpy
import numpy as np

from hair_base import coords


def cloud(g, frames):
    """Sweep the collar and shoulders through a turn, in skull half widths."""
    sc = bpy.context.scene
    current, sub = sc.frame_current, sc.frame_subframe
    out = []
    try:
        for i in frames:
            if i is not None:
                sc.frame_set(i)
            ev = bpy.context.evaluated_depsgraph_get()
            mesh = g.body.evaluated_get(ev)
            if len(mesh.data.vertices) != len(g.mask):
                raise ValueError("Measure the original body without topology changes")
            m = np.asarray(g.person.head.matrix_world.inverted() @ mesh.matrix_world)
            points = coords(mesh.data.vertices) @ m[:3, :3].T + m[:3, 3]
            v = g.frame.local(points * g.size - g.shift)
            x, y, z = ((v - np.array([0, g.skull.centre[1], 0])) / g.width).T
            select = (np.abs(x) < 2.5) & (z < 0.6) & (z > -3.1) & (~g.mask)
            out.append(np.column_stack([x[select], y[select], z[select]]))
    finally:
        sc.frame_set(current, subframe=sub)
    return out
