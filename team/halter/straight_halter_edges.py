"""Trim Robin's outer halter edges to a straight line in front projection."""

import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def ease(value):
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def shoulder_line(z):
    # A straight line in the front view, measured in Blender world metres.
    return .091 + (.140 - .091) * (1.338 - z) / (1.338 - 1.188)


def affected(point):
    return 1.189 < point.z < 1.328 and point.y < -.029 and abs(point.x) > .086


def contacts(dress, body):
    dg = bpy.context.evaluated_depsgraph_get()
    surface = dress.evaluated_get(dg).data
    intersections = BVHTree.FromObject(dress, dg).overlap(BVHTree.FromObject(body, dg))
    return sum(1 for i in {i for i, _ in intersections} if affected(surface.polygons[i].center))


def trim(dress):
    if not np.allclose(dress.matrix_world, np.eye(4)):
        raise ValueError("Expected the halter mesh in world coordinates")
    mesh = bmesh.new()
    mesh.from_mesh(dress.data)
    original_x = mesh.verts.layers.float.new("original_x")
    outside = 0
    for vertex in mesh.verts:
        x, y, z = vertex.co
        vertex[original_x] = x
        # Release the cut beyond the endpoints and across the rear neck band.
        release = .19 * (
            ease((1.188 - z) / .025)
            + ease((z - 1.333) / .022)
            + ease((y + .012) / .042)
        )
        vertex.co.x = abs(x) - shoulder_line(z) - release
        outside += vertex.co.x > 0
    if not outside:
        raise ValueError("The line did not intersect the outer fabric")
    result = bmesh.ops.bisect_plane(
        mesh,
        geom=list(mesh.verts) + list(mesh.edges) + list(mesh.faces),
        dist=1e-7,
        plane_co=(0, 0, 0),
        plane_no=(1, 0, 0),
        clear_outer=True,
    )
    cut = [element for element in result["geom_cut"] if isinstance(element, bmesh.types.BMVert)]
    for vertex in mesh.verts:
        vertex.co.x = vertex[original_x]
    exact = [v for v in cut if 1.188 < v.co.z < 1.333 and v.co.y < -.012]
    if len(exact) < 20:
        raise ValueError("Both outer edges must contain a continuous trimmed segment")
    for vertex in exact:
        # The edge split interpolates its depth and deformation weights.
        # Snap the new edge to the prescribed front silhouette.
        vertex.co.x = math.copysign(shoulder_line(vertex.co.z), vertex.co.x)
    if min(sum(sign * v.co.x > 0 for v in exact) for sign in (-1, 1)) < 8:
        raise ValueError("One side of the halter was not trimmed")
    for vertex in mesh.verts:
        if affected(vertex.co) and abs(vertex.co.x) - shoulder_line(vertex.co.z) > .00002:
            raise ValueError("Fabric remains outside the straight cut")
    print(f"Straight cut created {len(exact)} border vertices on both sides", flush=True)
    mesh.verts.layers.float.remove(original_x)
    mesh.normal_update()
    mesh.to_mesh(dress.data)
    mesh.free()
    dress.data.update()
    bpy.context.view_layer.update()


def preview(output, before=False):
    scene = bpy.context.scene
    camera = scene.camera
    distance = abs(camera.location.y + .025)
    scale = camera.data.ortho_scale
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    scene.cycles.sample_clamp_indirect = 4
    views = (("before", 0),) if before else (
        ("after", 0), ("angled", 37), ("front", 0),
        ("quarter", 45), ("side", 90), ("back", 180),
    )
    for name, degrees in views:
        close = name in {"before", "after", "angled"}
        if close:
            focus = Vector((0, -.10, 1.21))
            camera.data.ortho_scale = .48
            scene.render.resolution_x, scene.render.resolution_y = 500, 470
        else:
            focus = Vector((0, -.025, .79554))
            camera.data.ortho_scale = scale
            scene.render.resolution_x, scene.render.resolution_y = 370, 550
        angle = math.radians(degrees)
        camera.location = focus + Vector((math.sin(angle) * distance, -math.cos(angle) * distance, 0))
        camera.rotation_euler = (focus - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(output / f"{name}.png")
        bpy.ops.render.render(write_still=True)


def main():
    mode, destination = sys.argv[sys.argv.index("--") + 1:]
    destination = Path(destination).resolve()
    if mode in {"before", "after"}:
        preview(destination, before=mode == "before")
        return
    if mode != "trim":
        raise ValueError("Expected trim, before or after")
    dress = bpy.data.objects["Robin | halter dress"]
    body = bpy.data.objects["Robin | MPFB body"]
    assert any(mod.type == "ARMATURE" and mod.object.name == "Human.rig" for mod in dress.modifiers)
    prior = contacts(dress, body)
    trim(dress)
    now = contacts(dress, body)
    if now > prior:
        raise ValueError(f"Front-edge body contacts increased from {prior} to {now}")
    print(f"Body contacts in the cut strip: {now}", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)


if __name__ == "__main__":
    main()
