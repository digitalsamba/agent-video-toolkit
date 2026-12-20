"""Frame several treatments of a portrait with one perspective camera distance."""

from __future__ import annotations

from numbers import Real

import numpy as np


def _projection(points, centre, projection, clip, margin):
    points = np.asarray(points, dtype=float)
    centre = np.asarray(centre, dtype=float)
    p = np.asarray(projection, dtype=float)
    clip = np.asarray(clip, dtype=float)
    if points.ndim != 2 or not len(points) or points.shape[1] != 3 or centre.shape != (3,):
        raise ValueError("Supply world coordinates and one target")
    if not all(np.isfinite(a).all() for a in (points, centre, p, clip)):
        raise ValueError("Use finite coordinates and camera parameters")
    if clip.shape != (2,) or not 0 < clip[0] < clip[1]:
        raise ValueError("Supply increasing, positive clipping distances")
    if not isinstance(margin, Real) or isinstance(margin, bool) or not 0 <= margin < 0.5:
        raise ValueError("Use a margin from zero to less than half the frame")
    limit = 1 - 2 * margin
    if (
        p.shape != (4, 4)
        or not np.array_equal(p[3], [0, 0, -1, 0])
        or np.any(p[:2, 3] != 0)
        or min(p[0, 0], p[1, 1]) <= 0
    ):
        raise ValueError("Use a Blender perspective projection without the view transform")
    if np.max(np.abs(p[:2, 2])) >= limit:
        raise ValueError("The lens shift puts the target outside the requested margin")

    # For depth d and local coordinates x and y, image X is
    # (p00*x + p01*y) / d - p02. Each edge gives a lower bound on d.
    sides = np.vstack((p[:2, :3], -p[:2, :3]))
    slopes = sides[:, :2] / (limit + sides[:, 2, None])
    return points - centre, slopes, clip


def common_distance(points, centre, rotations, projection, *, clip, margin=0.045):
    """Minimum distance to fit every point under every view, including near and far clipping.

    Supply world points (N, 3), one target (3,), camera-to-world rotations (K, 3, 3)
    and one Blender perspective matrix from calc_matrix_camera. Use the same camera's
    (clip_start, clip_end). The margin is a fraction of each full image dimension on
    each side. Position the camera at centre + distance * rotation[:, 2].
    """
    rotations = np.asarray(rotations, dtype=float)
    if rotations.ndim != 3 or not len(rotations) or rotations.shape[1:] != (3, 3):
        raise ValueError("Supply one or more 3 by 3 camera rotations")
    if not np.isfinite(rotations).all():
        raise ValueError("Use finite camera rotations")
    if not np.allclose(rotations.transpose(0, 2, 1) @ rotations, np.eye(3), rtol=0, atol=2e-6) or np.any(
        np.linalg.det(rotations) <= 0
    ):
        raise ValueError("Remove scale, reflections and shear from camera rotations")
    relative, slopes, (near, far) = _projection(points, centre, projection, clip, margin)
    lower, upper = near, far
    for rotation in rotations:
        local = relative @ rotation
        z = local[:, 2]
        lower = max(lower, z.max() + near)
        upper = min(upper, z.min() + far)
        for slope in slopes:
            lower = max(lower, (local[:, :2] @ slope + z).max())
    if not np.isfinite(lower) or lower > upper:
        raise ValueError("No common camera distance fits within the clipping range")
    return float(lower)


def orbit_distance(points, centre, projection, *, clip, margin=0.045):
    """Fit every rotation about one target, including intermediate and rolled views.

    Inputs match common_distance with the rotations omitted. The target stays fixed.
    Rotate the camera about it, taking the camera's positive Z axis as the direction
    from target to camera. The result can leave extra space for a limited turn.
    """
    relative, slopes, (near, far) = _projection(points, centre, projection, clip, margin)
    radius = np.max(np.hypot.reduce(relative, axis=1))
    # Each edge requires distance >= slope_x*x + slope_y*y + z.
    # A full rotation can align the furthest point with any one of these normals.
    length = np.hypot(1.0, np.hypot(slopes[:, 0], slopes[:, 1]))
    lower = max(radius + near, radius * length.max())
    if not np.isfinite(lower) or lower > far - radius:
        raise ValueError("No orbit fits within the clipping range")
    return float(lower)
