"""Fit the approved rounded halter neckline to the rigged Robin dress.

Run with Blender 4.3: blender -b input.blend --python fit_halter_reference.py -- output.blend
"""
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def ease(value):
    value = np.clip(value, 0, 1)
    return value * value * (3 - 2 * value)


def topology(mesh):
    """Return directed mesh adjacency and the ordered boundary loops."""
    edge_use = defaultdict(int)
    for indices in (list(face.vertices) for face in mesh.polygons):
        for a, b in zip(indices, indices[1:] + indices[:1]):
            edge_use[tuple(sorted((a, b)))] += 1
    edges = np.array(list(edge_use))
    boundary = defaultdict(set)
    for (a, b), count in edge_use.items():
        if count == 1:
            boundary[a].add(b)
            boundary[b].add(a)
    if any(len(neighbors) != 2 for neighbors in boundary.values()):
        raise ValueError("Expected closed dress boundary loops")
    pending = set(boundary)
    loops = []
    while pending:
        index = min(pending)
        loop = []
        while index in pending:
            loop.append(index)
            pending.remove(index)
            neighbors = boundary[index] & pending
            if not neighbors:
                break
            index = min(neighbors)
        loops.append(np.array(loop))
    return np.concatenate([edges, edges[:, ::-1]]), loops


def cubic(a, b, c, d):
    t = np.linspace(0, 1, 200)[:, None]
    return (1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d


def rounded_neckline(points):
    """Return an evenly traced U in front projection with a smooth neck join."""
    lower = cubic(*np.array([(0, 1.192), (.047, 1.192), (.049, 1.214), (.052, 1.267)]))
    upper = cubic(*np.array([(.052, 1.267), (.055, 1.320), (.054, 1.335), (.055, 1.351)]))
    profile = np.concatenate([lower, upper[1:]])
    planar = points[:, [0, 2]]
    stations = np.r_[0, np.cumsum(np.linalg.norm(np.diff(planar, axis=0), axis=1))]
    crossings = np.flatnonzero((planar[:-1, 0] < 0) != (planar[1:, 0] < 0))
    if len(crossings) != 1:
        raise ValueError("Expected the opening to cross the midpoint once")
    i = int(crossings[0])
    fraction = abs(planar[i, 0]) / abs(planar[i + 1, 0] - planar[i, 0])
    center = stations[i] + fraction * (stations[i + 1] - stations[i])
    curve_arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))]
    updated = points.copy()
    for sign in (-1, 1):
        half = np.flatnonzero(np.sign(points[:, 0]) == sign)
        arc = np.abs(stations[half] - center)
        position = arc / arc.max() * curve_arc[-1]
        x = sign * np.interp(position, curve_arc, profile[:, 0])
        z = np.interp(position, curve_arc, profile[:, 1])
        blend = ease((points[half, 2].max() - points[half, 2]) / .020)
        updated[half, 0] += blend * (x - points[half, 0])
        updated[half, 2] += blend * (z - points[half, 2])
    return updated


def smooth_boundary(points, width):
    """Filter on arc length so tiny triangles don't give corners extra influence."""
    delta = np.roll(points, -1, axis=0) - points
    stations = np.r_[0, np.cumsum(np.linalg.norm(delta, axis=1))]
    total = stations[-1]
    samples = np.linspace(0, total, int(np.ceil(total / .001)), endpoint=False)
    closed = np.vstack([points, points[0]])
    sampled = np.stack([np.interp(samples, stations, axis) for axis in closed.T], axis=1)
    sigma = len(samples) * width / total
    distance = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
    weights = np.exp(-.5 * (distance / sigma)**2)
    result = sum(np.roll(sampled, i, axis=0) * w for i, w in zip(distance, weights)) / weights.sum()
    return np.stack([np.interp(stations[:-1], samples, axis, period=total) for axis in result.T], axis=1)


def fit_dress(dress, body):
    if not np.allclose(dress.matrix_world, np.eye(4)):
        raise ValueError("Expected the dress mesh to be in Robin's world coordinates")
    mesh = dress.data
    coords = np.array([vertex.co[:] for vertex in mesh.vertices])
    edges, loops = topology(mesh)
    target = coords.copy()
    fixed = np.zeros(len(coords), bool)
    neckline = np.zeros(len(coords), bool)
    armhole = np.zeros(len(coords), bool)
    for loop in loops:
        points = coords[loop]
        if points[:, 2].max() < 1.3:
            continue
        relaxation = smooth_boundary(points, .019)
        amount = ease((points[:, 2] - 1.105) / .165)
        target[loop] = points + (relaxation - points) * amount[:, None]
        if points[:, 2].min() > 1.1:
            # This loop is the continuous inside edge, including the neck band.
            front = points[:, 1] < -.028
            start = np.flatnonzero(front & ~np.roll(front, 1))
            if len(start) != 1:
                raise ValueError("Couldn't isolate a continuous front neckline")
            ordered = np.roll(loop, -int(start[0]))[:front.sum()]
            neckline[ordered] = True
            shape = rounded_neckline(coords[ordered])
            target[ordered, 0] = shape[:, 0]
            target[ordered, 2] = shape[:, 2]
        else:
            armhole[loop] = True
            # Give the outer shoulders one broad transition into the armhole.
            shoulder = ease((points[:, 2] - 1.231) / .064)
            shoulder *= ease((-.005 - points[:, 1]) / .067)
            silhouette = smooth_boundary(points, .030)
            target[loop] += (silhouette - target[loop]) * shoulder[:, None] * .83
        fixed[loop] = True

    depsgraph = bpy.context.evaluated_depsgraph_get()
    body_tree = BVHTree.FromObject(body, depsgraph)
    body_space = body.matrix_world.inverted()
    normal_matrix = body.matrix_world.to_3x3()
    src, dst = edges.T
    degree = np.bincount(src, minlength=len(coords)).clip(1)

    def average(values):
        return np.stack([np.bincount(src, weights=column[dst], minlength=len(coords)) / degree
                         for column in values.T], axis=1)

    # Keep the armhole close to the side of the torso, with a soft transition
    # onto the strap. Excluding the underside of the arm avoids false hits.
    for index in np.flatnonzero(armhole & (np.abs(coords[:, 0]) > .107)):
        x, y, z = target[index]
        weight = ease((z - 1.05) / .062) * ease((1.267 - z) / .074)
        if weight == 0:
            continue
        location, normal, _, distance = body_tree.find_nearest(body_space @ Vector((x, y, z)))
        if location is None or distance > .045:
            continue
        surface = body.matrix_world @ location
        outward = (normal_matrix @ normal).normalized()
        target[index] += weight * (np.array(surface + .0045 * outward) - target[index])

    # Propagate the redesigned borders through their neighboring surface.
    movement = target - coords
    upper = ease((coords[:, 2] - 1.055) / .075)
    for _ in range(100):
        movement = .97 * average(movement) * upper[:, None]
        movement[fixed] = target[fixed] - coords[fixed]
    fitted = coords + movement
    front = ease((-.045 - coords[:, 1]) / .055)
    chest = front * ease((coords[:, 2] - 1.045) / .058)
    chest *= ease((1.37 - coords[:, 2]) / .055)

    # Fair the old triangulation above the waist while retaining the cut lines.
    fairing = np.maximum(chest, ease((coords[:, 2] - 1.240) / .10) * .75)
    for _ in range(33):
        even = average(fitted) - fitted
        step = .35 * fairing[:, None] * even
        step[fixed] = 0
        fitted += step

    # Fit the bodice to a smoothly bridged front surface. A ray follows the
    # actual skin above the cup, and two cross-sections span the underbust fold.
    front_ray = (body_space.to_3x3() @ Vector((0, 1, 0))).normalized()

    def front_skin(x, z):
        origin = body_space @ Vector((x, -.50, z))
        point, _, _, _ = body_tree.ray_cast(origin, front_ray)
        return (body.matrix_world @ point).y if point is not None else None

    limits = np.full(len(coords), np.inf)
    depth = fitted.copy()
    front_border = neckline
    for index in np.flatnonzero((chest > .03) | front_border):
        x, y, z = fitted[index]
        surface = front_skin(x, z)
        if surface is None or abs(surface - y) > (.085 if front_border[index] else .055):
            continue
        limits[index] = surface - .0032
        desired = surface - .004
        if 1.011 < z < 1.130 and abs(x) < .14:
            waist = front_skin(x * .75, 1.011)
            cup = front_skin(x, 1.130)
            if waist is not None and cup is not None:
                fraction = (z - 1.011) / .119
                bridge = waist + (cup - waist) * ease(fraction)
                weight = ease((.14 - abs(x)) / .034)
                desired += weight * (min(desired, bridge - .004) - desired)
        weight = 1.0 if front_border[index] else chest[index] * .95
        depth[index, 1] = min(y + weight * (desired - y), limits[index])

    smooth_region = np.maximum(chest, ease((coords[:, 2] - 1.248) / .055) * .85)
    finite = np.isfinite(limits)
    front_border &= finite
    target_depth = depth[:, 1].copy()
    for _ in range(135):
        surrounding = average(depth)
        depth[:, 1] += .49 * smooth_region * (surrounding[:, 1] - depth[:, 1])
        depth[finite, 1] = np.minimum(depth[finite, 1], limits[finite])
        depth[front_border, 1] = target_depth[front_border]
    fitted[:, 1] = depth[:, 1]
    near_body = (coords[:, 2] > 1.245) | (chest > .07) | (armhole & (coords[:, 2] > 1.065))
    for index in np.flatnonzero(near_body & ~finite):
        point = Vector(fitted[index])
        location, normal, _, distance = body_tree.find_nearest(body_space @ point)
        if location is None or distance > .03:
            continue
        world_normal = (normal_matrix @ normal).normalized()
        surface = body.matrix_world @ location
        clearance = (point - surface).dot(world_normal)
        offset = .0032 - clearance
        if offset > 0 or (fixed[index] and offset > -.018):
            fitted[index] += np.array(world_normal) * offset

    if not np.isfinite(fitted).all() or not np.array_equal(fitted[coords[:, 2] < .98], coords[coords[:, 2] < .98]):
        raise ValueError("The fitting must be finite and preserve the skirt below the waist")

    def update_mesh(positions):
        for vertex, position in zip(mesh.vertices, positions):
            vertex.co = position
        mesh.update()
        bpy.context.view_layer.update()

    # Check the evaluated cloth, since solidification and subdivision
    # can close the clearance left by the control mesh.
    update_mesh(fitted)
    active = np.flatnonzero((coords[:, 2] > 1.048) & (coords[:, 1] < -.061))
    contact_count = 0
    for _ in range(7):
        depsgraph = bpy.context.evaluated_depsgraph_get()
        evaluated = dress.evaluated_get(depsgraph)
        crossing = {i for i, _ in BVHTree.FromObject(dress, depsgraph).overlap(body_tree)}
        contact_vertices = set()
        for index in crossing:
            face = evaluated.data.polygons[index]
            if 1.054 < face.center.z < 1.305 and face.center.y < -.073:
                contact_vertices.update(face.vertices)
        contact_count = len(contact_vertices)
        if not contact_vertices:
            break

        controls = KDTree(len(active))
        for index in active:
            controls.insert(Vector(fitted[index]), int(index))
        controls.balance()
        correction = np.zeros_like(fitted)
        magnitude = np.zeros(len(fitted))
        for index in contact_vertices:
            point = evaluated.data.vertices[index].co
            location, normal, _, distance = body_tree.find_nearest(body_space @ point)
            if location is None or distance > .025:
                continue
            outward = (normal_matrix @ normal).normalized()
            gap = (point - body.matrix_world @ location).dot(outward)
            shift = float(np.clip(.0020 - gap, .0005, .012))
            for _, control, distance in controls.find_n(point, 5):
                influence = shift * float(np.exp(-.5 * (distance / .009)**2))
                if influence > magnitude[control]:
                    correction[control] = np.array(outward) * influence
                    magnitude[control] = influence
        correction = .72 * correction + .65 * average(correction)
        correction[coords[:, 2] < 1.045] = 0
        fitted += correction
        update_mesh(fitted)
    print(f"Fitted {len(coords)} dress vertices and checked clearance at the bodice ({contact_count} contact vertices)")


def main():
    output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    dress = bpy.data.objects["Robin | halter dress"]
    body = bpy.data.objects.get("Robin | MPFB body") or bpy.data.objects["Human"]
    fit_dress(dress, body)
    material = dress.data.materials[0]
    material.name = "Robin | charcoal halter"
    base_color = material.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    mix = base_color.links[0].from_node
    textile = next(socket for socket in mix.inputs if socket.identifier == "A_Color")
    heather = textile.links[0].from_node
    for socket in heather.inputs:
        if socket.identifier == "A_Color":
            socket.default_value = (.020, .022, .025, 1)
        elif socket.identifier == "B_Color":
            socket.default_value = (.048, .050, .055, 1)
    mix.inputs[0].default_value = .012
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)


if __name__ == "__main__":
    main()
