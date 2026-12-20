"""Export a clay study of the current Blender pose to one local HTML file."""

from __future__ import annotations

import base64
import gzip
import json
from pathlib import Path

import numpy as np


def _surface(obj, graph):
    """Use the evaluated mesh in world space. Keep only vertices used in triangles."""
    if obj.type != "MESH":
        raise ValueError("Supply ordinary mesh objects")
    if not obj.visible_get():
        raise ValueError("Show each mesh in the active viewport before exporting")
    evaluated = obj.evaluated_get(graph)
    if not evaluated.is_evaluated:
        raise ValueError("Enable each mesh in the viewport before exporting")
    mesh = evaluated.data
    matrix = np.asarray(evaluated.matrix_world, dtype=float)
    mesh.calc_loop_triangles()
    faces = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    if not len(faces):
        raise ValueError("Each object needs at least one triangle")
    mesh.loop_triangles.foreach_get("vertices", faces)
    indices, local = np.unique(faces, return_inverse=True)
    points = np.empty(len(mesh.vertices) * 3, np.float32)
    normals = np.empty_like(points)
    mesh.vertices.foreach_get("co", points)
    mesh.vertices.foreach_get("normal", normals)
    linear = matrix[:3, :3]
    try:
        # Row vectors use the transpose of the usual normal matrix.
        axes = normals.reshape(-1, 3)[indices] @ np.linalg.inv(linear)
    except np.linalg.LinAlgError as error:
        raise ValueError("Remove objects with a singular transform") from error
    world = points.reshape(-1, 3)[indices] @ linear.T + matrix[:3, 3]
    return world, axes, local.reshape(-1, 3)


def _fit(points):
    centre = (points.max(0) + points.min(0)) / 2
    radius = float(np.linalg.norm(points - centre, axis=1).max())
    if not np.isfinite(radius) or not radius:
        raise ValueError("The selection needs a visible extent")
    return [*centre.tolist(), radius]


def _pack(parts, count):
    """Combine the two groups. Use one scale so each part stays registered."""
    if not 1 <= count <= len(parts):
        raise ValueError("Select a base mesh")
    total = sum(len(p) for p, _, _ in parts)
    if total > 2**31 - 1 or sum(t.size for _, _, t in parts) > 2**31 - 1:
        raise ValueError("Use a smaller selection for the browser")
    positions, axes, triangles = [], [], []
    offset = 0
    for p, n, t in parts:
        if p.ndim != 2 or p.shape[1] != 3 or n.shape != p.shape or not len(p):
            raise ValueError("Each position needs a normal")
        if (
            t.ndim != 2
            or t.shape[1] != 3
            or not len(t)
            or t.dtype.kind not in "ui"
            or t.min() < 0
            or t.max() >= len(p)
        ):
            raise ValueError("Use complete triangles with valid indices")
        positions.append(p)
        axes.append(n)
        triangles.append(t.astype(np.int64) + offset)
        offset += len(p)
    p = np.vstack(positions).astype(float)
    n = np.vstack(axes).astype(float)
    if not np.isfinite(p).all() or not np.isfinite(n).all():
        raise ValueError("Use finite geometry")
    # Encode relative to a local origin. There are no scene names or global offsets in the file.
    origin = (p.max(0) + p.min(0)) / 2
    scale = float(np.max(np.abs(p - origin))) / 32767
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("The selection needs a finite extent")
    grid = np.round((p - origin) / scale)
    if np.max(np.abs(grid)) > 32767:
        raise ValueError("The encoded position is out of range")
    # A thin piece can round to a line with nonzero extent. Keep at least one
    # visible triangle per object. A local close-up can use a finer scale.
    for faces in triangles:
        for index in range(0, len(faces), 4096):
            a, b, c = grid[faces[index : index + 4096]].transpose(1, 0, 2)
            if np.any(np.cross(b - a, c - a)):
                break
        else:
            raise ValueError("An object has no visible triangle at this scale. Export it separately.")
    error = float(np.max(np.linalg.norm(grid * scale - (p - origin), axis=1)))
    cut = sum(map(len, positions[:count]))
    # Fit the points as the browser receives them, including rounding.
    views = [_fit(grid)]
    if count < len(parts):
        views.extend((_fit(grid[:cut]), _fit(grid[cut:])))
    unit = n / np.maximum(np.hypot.reduce(n, axis=1)[:, None], 1e-30)
    normals = np.round(unit * 127).astype("i1")
    ids = np.vstack(triangles).ravel()
    changes = np.diff(ids, prepend=0).astype("<i4")
    if not np.array_equal(np.cumsum(changes, dtype=np.int64), ids):
        raise ValueError("A triangle changed during packing")
    raw = changes.tobytes() + grid.astype("<i2").tobytes() + normals.tobytes()
    meta = dict(vertices=total, indices=len(ids), split=sum(t.size for t in triangles[:count]), views=views)
    data = base64.b64encode(gzip.compress(raw, compresslevel=3, mtime=0)).decode("ascii")
    return meta, data, error


def save_orbit(path, objects, *, detail=()):
    """Write a private WebGL 2 study of explicit mesh objects at the current pose.

    Pass the body in objects and an optional second group in detail. Each mesh
    must be visible in the active view layer. Render visibility is ignored.
    The file contains recoverable geometry with approximate normals. Materials
    and rigs are omitted. Returns the maximum
    vertex displacement in world units after packing. Inspect the result before
    sharing. Use Blender for the original surfaces and exact measurements.
    """
    import bpy

    target = Path(path).absolute()
    if target.suffix.lower() != ".html":
        raise ValueError("Choose an HTML file for this view")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    base = list(objects)
    items = base + list(detail)
    layer = bpy.context.view_layer
    layer.update()
    # Different linked libraries can each have an object with the same name.
    if not base or len(set(items)) != len(items) or not set(items).issubset(layer.objects):
        raise ValueError("Choose a base and distinct objects from the active view layer")
    graph = bpy.context.evaluated_depsgraph_get()
    meta, data, error = _pack([_surface(obj, graph) for obj in items], len(base))
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    page = html.replace("{{MESH}}", data).replace("{{SETTINGS}}", json.dumps(meta, allow_nan=False))
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as file:
        file.write(page)
    return error
