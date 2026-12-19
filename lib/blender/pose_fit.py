"""Small world-space fits for Blender object controls at one evaluated pose."""

import math

from mathutils import Vector


def _point(value):
    v = Vector(value)
    if len(v) != 3 or not all(map(math.isfinite, v)):
        raise ValueError("Expected a finite 3D point")
    return v


def _rigid(matrix):
    if (len(matrix) != 4 or len(matrix[0]) != 4
            or tuple(matrix[3]) != (0, 0, 0, 1)
            or not all(math.isfinite(x) for row in matrix for x in row)):
        raise ValueError("Expected a finite affine 4x4 matrix")
    basis = matrix.to_3x3()
    gram = basis.transposed() @ basis
    if (basis.determinant() <= 0 or any(
            abs(gram[i][j] - int(i == j)) > 1e-5
            for i in range(3) for j in range(3))):
        raise ValueError("Use a rigid frame without scale or reflection")


def contact_matrix(target_world, local_socket):
    """Return a control matrix that places its local socket at the target.

    Use rigid frames for both inputs. Apply to an unparented control without
    constraints, then update the view layer before measuring the resulting pose.
    """
    _rigid(target_world)
    _rigid(local_socket)
    return target_world @ local_socket.inverted()


def lift_needed(base_points, moving_points, axis=(0, 0, 1), gap=0.0):
    """Separate two sampled bands along an axis. Return distance in scene units.

    Use opposing contact patches in the same space. The result only guarantees
    separation of the samples along this axis, within floating point precision.
    """
    direction = _point(axis)
    if direction.length < 1e-8 or not math.isfinite(gap) or gap < 0:
        raise ValueError("Need a direction and a nonnegative finite gap")
    direction.normalize()
    top = max(_point(p).dot(direction) for p in base_points)
    bottom = min(_point(p).dot(direction) for p in moving_points)
    return max(0.0, top + gap - bottom)


def fit_elbow(shoulder, wrist, pole, upper, lower):
    """Solve a two-link arm toward a world-space pole point, keeping the wrist fixed."""
    if not all(math.isfinite(n) and n > 0 for n in (upper, lower)):
        raise ValueError("Arm lengths must be finite and positive")
    origin = _point(shoulder)
    delta = _point(wrist) - origin
    distance = delta.length
    if distance < 1e-8 or not abs(upper - lower) <= distance <= upper + lower:
        raise ValueError("Wrist is unreachable or coincident with shoulder")
    axis = delta / distance
    hint = _point(pole) - origin
    bend = hint - axis * hint.dot(axis)
    if bend.length < 1e-6 * max(1.0, hint.length):
        raise ValueError("Choose a pole away from the shoulder to wrist line")
    along = (upper * upper - lower * lower + distance * distance) / (2 * distance)
    height = math.sqrt(max(0.0, upper * upper - along * along))
    return origin + axis * along + bend.normalized() * height


def floor_hits(camera, scene, z=0.0):
    """Return bottom left and right floor hits for a full uncropped render.

    Pass an updated perspective or orthographic camera with unit world scale.
    Ignores occlusion. Reject rays outside the camera clipping range.
    """
    data = camera.data
    if data.type not in ('PERSP', 'ORTHO') or scene.render.use_border or not math.isfinite(z):
        raise ValueError("Need a full perspective or orthographic frame and finite floor")
    world = camera.matrix_world
    _rigid(world)
    corners = sorted(data.view_frame(scene=scene), key=lambda p: p.y)[:2]
    hits = []
    for corner in sorted(corners, key=lambda p: p.x):
        if data.type == 'PERSP':
            origin = world.translation
            ray = world.to_3x3() @ (corner / -corner.z)
        else:
            origin = world @ Vector((corner.x, corner.y, 0))
            ray = world.to_3x3() @ Vector((0, 0, -1))
        if abs(ray.z) < 1e-8:
            raise ValueError("Bottom ray parallel to floor")
        depth = (z - origin.z) / ray.z
        if not data.clip_start <= depth <= data.clip_end:
            raise ValueError("Floor outside visible depth")
        hits.append(origin + ray * depth)
    return tuple(hits)
