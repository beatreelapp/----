"""Trim the lip where Robin's straight halter edge meets each underarm."""

import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


LOWER = 1.151
UPPER = 1.190


def smoothstep(value):
    value = min(1.0, max(0.0, value))
    return value * value * (3 - 2 * value)


def depth_limit(x, z):
    # This plane continues the new edge through the underarm, where its
    # depth (rather than its width in the front view) forms the visible lip.
    line = -.105 + 1.32 * (UPPER - z)
    release = .19 * (
        smoothstep((LOWER - z) / .021)
        + smoothstep((z - UPPER) / .014)
        + smoothstep((.120 - abs(x)) / .022)
    )
    return line + release


def contacts(dress, body):
    graph = bpy.context.evaluated_depsgraph_get()
    surface = dress.evaluated_get(graph).data
    intersections = BVHTree.FromObject(dress, graph).overlap(BVHTree.FromObject(body, graph))
    return sum(
        1
        for index in {index for index, _ in intersections}
        if abs(surface.polygons[index].center.x) > .111
        and LOWER - .016 < surface.polygons[index].center.z < UPPER + .01
    )


def trim(dress):
    if not np.allclose(dress.matrix_world, np.eye(4)):
        raise ValueError("Expected the halter dress in world coordinates")
    mesh = bmesh.new()
    mesh.from_mesh(dress.data)
    original_depth = mesh.verts.layers.float.new("underarm_original_depth")
    outside = 0
    for vertex in mesh.verts:
        x, y, z = vertex.co
        vertex[original_depth] = y
        vertex.co.y = y - depth_limit(x, z)
        if vertex.co.y > 0:
            if abs(x) < .109 or not LOWER - .014 < z < UPPER + .01:
                raise ValueError(f"Underarm cut reaches fabric outside the two underarms: {x:.4f}, {y:.4f}, {z:.4f}")
            outside += 1
    if not outside:
        raise ValueError("The underarm cut did not reach the fabric")
    result = bmesh.ops.bisect_plane(
        mesh,
        geom=list(mesh.verts) + list(mesh.edges) + list(mesh.faces),
        dist=1e-7,
        plane_co=(0, 0, 0),
        plane_no=(0, 1, 0),
        clear_outer=True,
    )
    border = [element for element in result["geom_cut"] if isinstance(element, bmesh.types.BMVert)]
    for vertex in mesh.verts:
        vertex.co.y = vertex[original_depth]
    straight = [vertex for vertex in border if LOWER < vertex.co.z < UPPER and abs(vertex.co.x) >= .120]
    for vertex in straight:
        vertex.co.y = depth_limit(vertex.co.x, vertex.co.z)
    counts = [sum(side * vertex.co.x > 0 for vertex in straight) for side in (-1, 1)]
    if min(counts) < 3:
        raise ValueError(f"Expected a straight cut on both underarms, got {counts}")
    mesh.verts.layers.float.remove(original_depth)
    mesh.normal_update()
    mesh.to_mesh(dress.data)
    mesh.free()
    dress.data.update()
    bpy.context.view_layer.update()
    print(f"Straight underarm border vertices: {counts[0]} left and {counts[1]} right", flush=True)


def main():
    destination = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    dress = bpy.data.objects["Robin | halter dress"]
    body = bpy.data.objects["Robin | MPFB body"]
    assert any(mod.type == "ARMATURE" and mod.object.name == "Human.rig" for mod in dress.modifiers)
    prior = contacts(dress, body)
    trim(dress)
    now = contacts(dress, body)
    print(f"Underarm body contacts: {prior} before, {now} after", flush=True)
    if now > prior:
        raise ValueError("The cut introduced a body intersection")
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)


if __name__ == "__main__":
    main()
