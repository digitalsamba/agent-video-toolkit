"""Measure a painted, front-facing head in units of eye spacing.

Points use the same coordinates as the uncentred model in the fit file (front is -Y, up is Z).
Colours are unlit sRGB values from zero to one. The profile describes a model, never a real person's age.
"""

from __future__ import annotations

import numpy as np


def chroma(rgb):
    return rgb / np.maximum(rgb.sum(axis=-1, keepdims=True), 1e-6)


def _require_rgb(values):
    if not np.isfinite(values).all() or values.min() < 0 or values.max() > 1:
        raise ValueError("Supply finite sRGB values from zero to one")


def _frame(face):
    eyes = np.asarray(face["eyes"], dtype=float)
    if eyes.shape != (2, 2) or not np.isfinite(eyes).all():
        raise ValueError("Need both eye centres in the front plane")
    spacing = eyes[1, 0] - eyes[0, 0]
    if spacing <= 0:
        raise ValueError("Provide the eyes from low x to high x")
    return eyes.mean(axis=0), float(spacing)


def _centre(values):
    if not len(values):
        raise ValueError("No matching skin on the front of the face")
    return np.median(values, axis=0)


def _profile(points, colours, face, skin):
    origin, span = _frame(face)
    x, z = origin
    near = (
        (np.abs(points[:, 0] - x) < 1.9 * span)
        & (points[:, 2] > z - 2.55 * span)
        & (points[:, 2] < z + 1.5 * span)
    )
    p = (points[near] - [x, 0, z]) / span
    c = colours[near]
    # Match the skin by chromaticity and exposure together. White whiskers and dark rims can be in front of it.
    distance = np.linalg.norm(chroma(c) - chroma(skin), axis=1)
    light = c.sum(axis=1) / skin.sum()
    neutral_distance = np.linalg.norm(chroma(skin) - 1 / 3)
    mask = (distance < min(0.09, 0.6 * neutral_distance)) & (light > 0.57) & (light < 1.53)
    x0, y0, z0 = p.T
    cheeks = mask & (np.abs(x0) > 0.32) & (np.abs(x0) < 0.85) & (z0 < -0.28) & (z0 > -0.70)
    if cheeks.sum() < 15:
        raise ValueError("Too few skin points beside the nose")
    # Back of the head and neck can share the paint. Only use the near surface on each side.
    front = np.percentile(y0[cheeks], 12)
    p[:, 1] -= front
    mask &= y0 < 0.82
    centre = np.array([x, front * span, z])
    return p, c, mask, centre, span


def _nose(p, mask, toy):
    x, y, z = p.T
    # In a toy the nose can be a bump on a round head. Glasses can be nearer than the bump.
    candidates = mask & (np.abs(x) < 0.31) & (z < -0.065) & (z > (-0.62 if toy else -1.05))
    if candidates.sum() < 12:
        raise ValueError("No visible nose surface between the eyes and mouth")
    tail = np.percentile(y[candidates], 3)
    tip = _centre(p[candidates & (y <= tail + 0.012)])
    # Full width at half the height above the cheek on the same row.
    row = mask & (np.abs(z - tip[2]) < 0.055)
    side = row & (np.abs(x) > 0.39) & (np.abs(x) < 0.70)
    if not side.any():
        return tip, None, None
    depth = float(np.percentile(y[side], 20) - tip[1])
    ridge = row & (np.abs(x - tip[0]) < 0.45) & (y <= tip[1] + 0.5 * depth)
    if depth <= 0 or ridge.sum() < 3 or np.ptp(x[ridge]) <= 0:
        return tip, None, None
    width = float(np.ptp(x[ridge]))
    return tip, width, depth


def _jaw(p, mask, face, origin, span):
    x, y, z = p.T
    if face.get("toy"):
        # A moustache divides a skin mask. The lower patch still describes the rounded chin.
        lower = mask & (np.abs(x) < 0.55) & (z < -0.62) & (z > -1.9) & (y < 0.56)
        if lower.sum() < 20:
            raise ValueError("No visible chin under the painted eyes")
        # A coat button can have the same colour. Keep a continuous band of face-sized support.
        heights = np.sort(z[lower])
        bands = np.split(heights, np.flatnonzero(np.diff(heights) > 0.13) + 1)
        band = max(bands, key=lambda h: np.ptp(h))
        if np.ptp(band) < 0.16:
            raise ValueError("No continuous lower face on this model")
        chin = float(np.percentile(band, 1))
    else:
        chin = float((face["chin"] - origin[2]) / span)
    if not (-3.0 < chin < -0.35):
        raise ValueError("Check chin and eye positions")
    # This is an exposed lower face width. A covering beard or scarf can hide one or both edges.
    row = mask & (np.abs(z - 0.72 * chin) < 0.07) & (np.abs(x) < 1.6) & (y < 0.68)
    width = None
    if np.count_nonzero(row & (x < -0.2)) >= 5 and np.count_nonzero(row & (x > 0.2)) >= 5:
        edges = np.percentile(x[row], [2, 98])
        if edges[1] - edges[0] <= 2 * float(face["half_width"]) / span:
            width = float(edges[1] - edges[0])
    return chin, width


def measure(face, points, colours, skin, *, mouth_source="landmarks"):
    """Read a fit in its original units. Eye centres, origin and spacing stay in metres.

    Other lengths are multiples of eye spacing. XZ positions are relative to the midpoint
    of the two eyes. Y is relative to the front of the cheeks.
    """
    points, colours, skin = (np.asarray(a, float) for a in (points, colours, skin))
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or not points.size
        or points.shape != colours.shape
        or not np.isfinite(points).all()
    ):
        raise ValueError("Supply a finite position and an RGB colour per point")
    if skin.shape != (3,) or not skin.sum() > 0:
        raise ValueError("Supply a non-black skin sample")
    _require_rgb(skin)
    _require_rgb(colours)
    half = float(face["half_width"])
    if not np.isfinite(half) or half <= 0:
        raise ValueError("Check face width")
    p, c, mask, origin, span = _profile(points, colours, face, skin)
    nose, width, depth = _nose(p, mask, face.get("toy"))
    chin, jaw_width = _jaw(p, mask, face, origin, span)
    eye_size = np.asarray(face["eye_size"], float) / span
    if eye_size.shape != (2,) or not np.isfinite(eye_size).all() or not (eye_size > 0).all():
        raise ValueError("Check eye size")
    mouth = (np.asarray(face["mouth"], float) - origin[[0, 2]]) / span
    mw = float(face["mouth_width"] / span)
    if mouth.shape != (2,) or not np.isfinite(mouth).all() or not 0 < mw < 3:
        raise ValueError("Check mouth dimensions")
    if mouth_source not in ("landmarks", "paint", "covered", "estimate"):
        raise ValueError("Unknown source of the mouth position")
    cheeks = (
        mask
        & (np.abs(p[:, 0]) > 0.39)
        & (np.abs(p[:, 0]) < 0.80)
        & (p[:, 2] < -0.29)
        & (p[:, 2] > -0.67)
        & (p[:, 1] < 0.28)
    )
    swatch = _centre(c[cheeks])
    return dict(
        origin=origin.tolist(),
        spacing=span,
        eyes=dict(size=eye_size.tolist(), centres=np.asarray(face["eyes"], float).tolist()),
        nose=dict(tip=nose.tolist(), width=width, projection=depth),
        mouth=dict(centre=mouth.tolist(), width=mw, source=mouth_source),
        jaw=dict(chin=chin, exposed_width=jaw_width, source="surface" if face.get("toy") else "landmarks"),
        skin=swatch.tolist(),
    )
