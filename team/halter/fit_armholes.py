"""Fair the outer halter edges on Robin's fitted and rigged dress.

Run with Blender 4.3: blender -b input.blend --python fit_armholes.py -- output.blend
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).parent))
from fit_halter_reference import ease, smooth_boundary, topology


# The paired outer edges share one front silhouette and one depth profile.
# These stations follow the folds from below the arm to the neck band.
PROFILE = np.array([
    (1.070, .113, -.013),
    (1.094, .125, -.025),
    (1.133, .135, -.043),
    (1.171, .141, -.066),
    (1.211, .141, -.094),
    (1.247, .135, -.092),
    (1.277, .124, -.078),
    (1.305, .110, -.058),
    (1.327, .099, -.031),
    (1.342, .091, .009),
])


def natural_spline(x, y, stations):
    """Interpolate the traced edge with continuous tangent and curvature."""
    spans = np.diff(x)
    matrix = np.eye(len(x))
    rhs = np.zeros(len(x))
    for k in range(1, len(x) - 1):
        left, right = spans[k-1:k+1]
        matrix[k, k-1:k+2] = left, 2 * (left + right), right
        rhs[k] = 6 * ((y[k+1] - y[k]) / right - (y[k] - y[k-1]) / left)
    slopes = np.linalg.solve(matrix, rhs)
    a = np.clip(np.searchsorted(x, stations) - 1, 0, len(x) - 2)
    b = a + 1
    h = x[b] - x[a]
    v = np.clip((stations - x[a]) / h, 0, 1)
    u = 1 - v
    return u*y[a] + v*y[b] + ((u**3-u)*slopes[a] + (v**3-v)*slopes[b]) * h*h / 6


def fit_armholes(dress, body):
    mesh = dress.data
    source = np.array([vertex.co[:] for vertex in mesh.vertices])
    directed, boundaries = topology(mesh)
    candidates = [loop for loop in boundaries
                  if source[loop, 2].min() < 1.08 and source[loop, 2].max() > 1.3]
    if len(candidates) != 1 or not np.allclose(dress.matrix_world, np.eye(4)):
        raise ValueError("Expected Robin's outer halter boundary in world coordinates")
    outer = candidates[0]
    points = source[outer]
    smooth = smooth_boundary(points, .014)
    height = smooth[:, 2]
    strength = ease((height - 1.071) / .037) * ease((1.350 - height) / .027)
    strength *= ease((np.abs(points[:, 0]) - .068) / .019)
    strength *= ease((.030 - points[:, 1]) / .039)
    proposal = np.column_stack((
        np.sign(points[:, 0]) * natural_spline(PROFILE[:, 0], PROFILE[:, 1], height),
        natural_spline(PROFILE[:, 0], PROFILE[:, 2], height),
        height,
    ))

    dg = bpy.context.evaluated_depsgraph_get()
    skin = BVHTree.FromObject(body, dg)
    body_space = body.matrix_world.inverted()
    normal_matrix = body.matrix_world.to_3x3()
    for j in np.flatnonzero(strength > 0):
        pos = Vector(proposal[j])
        skin_point, normal, _, distance = skin.find_nearest(body_space @ pos)
        if skin_point is None or distance > .026:
            continue
        outward = (normal_matrix @ normal).normalized()
        gap = (pos - body.matrix_world @ skin_point).dot(outward)
        proposal[j] += np.array(outward) * float(np.clip(.0038 - gap, -.008, .016))
    side = smooth_boundary(proposal * strength[:, None] + points * (1 - strength[:, None]), .009)
    new_border = points + (side - points) * strength[:, None]

    # Transfer the contour into the adjacent fabric without pulling the
    # neckline or the skirt. The fit fades by distance from the outer edge.
    changed = np.flatnonzero(strength > .001)
    rail = KDTree(len(changed))
    for j in changed:
        rail.insert(Vector(points[j]), int(j))
    rail.balance()
    zone = np.zeros(len(source))
    for i, pos in enumerate(source):
        if 1.055 < pos[2] < 1.354 and abs(pos[0]) > .071:
            _, j, distance = rail.find(Vector(pos))
            zone[i] = ease((.061 - distance) / .061) * strength[j]
    locked = np.concatenate(boundaries)
    src, dst = directed.T
    degree = np.bincount(src, minlength=len(source)).clip(1)

    def average(values):
        return np.stack([np.bincount(src, weights=column[dst], minlength=len(source)) / degree
                         for column in values.T], axis=1)

    displacement = np.zeros_like(source)
    for _ in range(110):
        displacement = average(displacement) * (.93 + .065 * zone[:, None])
        displacement[zone == 0] = 0
        displacement[locked] = 0
        displacement[outer] = new_border - points
    fitted = source + displacement

    # Recheck the affected strip on the evaluated mesh, including thickness.
    # Nudge surface contacts locally through their closest control vertices.
    active = np.flatnonzero(zone > .006)
    contact_count = 0
    for step in range(9):
        for vertex, position in zip(mesh.vertices, fitted):
            vertex.co = position
        mesh.update()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        evaluated = dress.evaluated_get(dg)
        controls = KDTree(len(active))
        for index in active:
            controls.insert(Vector(fitted[index]), int(index))
        controls.balance()
        overlaps = {i for i, _ in BVHTree.FromObject(dress, dg).overlap(skin)}
        contacts = set()
        for index in overlaps:
            polygon = evaluated.data.polygons[index]
            _, _, distance = controls.find(polygon.center)
            if distance < .009:
                contacts.update(polygon.vertices)
        contact_count = len(contacts)
        if not contacts:
            break
        if step == 8:
            raise ValueError(f"{contact_count} evaluated fabric vertices still touch Robin")
        corrections = np.zeros_like(source)
        magnitudes = np.zeros(len(source))
        for index in contacts:
            point = evaluated.data.vertices[index].co
            location, normal, _, distance = skin.find_nearest(body_space @ point)
            if location is None or distance > .025:
                continue
            outward = (normal_matrix @ normal).normalized()
            gap = (point - body.matrix_world @ location).dot(outward)
            shift = float(np.clip(.0020 - gap, .0005, .012))
            for _, control, distance in controls.find_n(point, 5):
                influence = shift * float(np.exp(-.5 * (distance / .009)**2))
                if influence > magnitudes[control]:
                    corrections[control] = np.array(outward) * influence
                    magnitudes[control] = influence
        correction = .72 * corrections + .55 * average(corrections)
        correction[zone == 0] = 0
        fitted += correction

    if not np.isfinite(fitted).all() or not np.array_equal(fitted[source[:, 2] < 1.05], source[source[:, 2] < 1.05]):
        raise ValueError("Expected finite coordinates and an unchanged skirt")
    print(f"Checked both outer edges. Evaluated fabric contacts in the fitted strip: {contact_count}")


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    dress = bpy.data.objects["Robin | halter dress"]
    body = bpy.data.objects.get("Robin | MPFB body") or bpy.data.objects["Human"]
    fit_armholes(dress, body)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == "__main__":
    main()
