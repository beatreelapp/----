"""Fair the baked halter surface over the two cup apices."""

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


APEX_RADIUS = 0.040
CLEARANCE = 0.0015


def _apices(measures):
    apex = measures["apex"]
    opposite = apex.copy()
    opposite[0] = 2 * measures["xc"] - apex[0]
    return apex, opposite


def _surface(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.data
    points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    faces = [tuple(face.vertices) for face in mesh.polygons]
    return BVHTree.FromPolygons(points, faces)


def _depth(surface, x, z, front):
    location, _, _, _ = surface.ray_cast(Vector((x, front, z)), Vector((0, 1, 0)))
    return location.y if location is not None else np.nan


def _profile(points):
    x, z = points.T
    return np.column_stack((np.ones_like(x), x, z, x*x, x*z, z*z))


def _smoothstep(t):
    t = np.clip(t, 0, 1)
    return t*t*(3 - 2*t)


def flatten_apex_circles(dress, body, measures):
    """Replace the local bump by the surrounding cup curvature, blended at the rim."""
    world = dress.matrix_world.copy()
    inverse_world = world.inverted()
    coords = np.array([world @ vertex.co for vertex in dress.data.vertices])
    skin = _surface(body)
    report = []
    for apex in _apices(measures):
        offsets = (coords[:, (0, 2)] - apex[[0, 2]]) / APEX_RADIUS
        distance = np.linalg.norm(offsets, axis=1)
        front_half = coords[:, 1] < apex[1] + APEX_RADIUS
        ring = front_half & (distance >= 0.62) & (distance <= 1.15)
        patch = front_half & (distance < 1)
        if not patch.any():
            raise ValueError("The simulated halter does not cover a cup apex")
        coefficients, _, rank, _ = np.linalg.lstsq(
            _profile(offsets[ring]), coords[ring, 1], rcond=None
        )
        if rank != 6:
            raise ValueError("Too few surrounding cloth samples to fit a cup")
        # Lift the fitted curve as a whole if needed. A pointwise clamp would
        # put the same small bump back into the cloth.
        grid = np.linspace(-0.65, 0.65, 27)
        samples = np.array([(x, z) for x in grid for z in grid if x*x + z*z <= 0.65**2])
        world_samples = apex[[0, 2]] + samples * APEX_RADIUS
        skin_depth = np.array([_depth(skin, x, z, apex[1] - 0.15) for x, z in world_samples])
        fit_depth = _profile(samples) @ coefficients
        outward = max(0.0, float(np.nanmax(fit_depth - skin_depth + CLEARANCE)))
        coefficients[0] -= outward
        blend = _smoothstep((1 - distance[patch]) / 0.35)
        target = _profile(offsets[patch]) @ coefficients
        new_depth = coords[patch, 1] + (target - coords[patch, 1]) * blend
        for index, depth in zip(np.flatnonzero(patch), new_depth, strict=True):
            point = coords[index].copy()
            point[1] = depth
            dress.data.vertices[index].co = inverse_world @ Vector(point)
        report.append({"vertices": int(patch.sum()), "clearance_lift_mm": round(outward * 1000, 2)})
    dress.data.update()
    bpy.context.view_layer.update()
    return report


def check_apex_coverage(dress, body, measures):
    """Check that the evaluated fabric is in front of skin over both cups."""
    surfaces = _surface(dress), _surface(body)
    result = []
    grid = np.linspace(-0.013, 0.013, 27)
    for apex in _apices(measures):
        gaps = []
        for x in grid:
            for z in grid:
                if x*x + z*z > 0.013**2:
                    continue
                cloth, skin = [_depth(surface, apex[0] + x, apex[2] + z, apex[1] - 0.15)
                               for surface in surfaces]
                gaps.append(skin - cloth)
        clearance = np.asarray(gaps)
        if not np.all(np.isfinite(clearance) & (clearance > 0)):
            raise ValueError("The evaluated dress does not cover the whole cup apex")
        result.append(round(float(clearance.min()) * 1000, 2))
    return result
