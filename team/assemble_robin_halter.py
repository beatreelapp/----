import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


dress_path, output_path = map(Path, sys.argv[sys.argv.index("--") + 1:])
scene = bpy.context.scene
rig = scene.objects["Human.rig"]
body = scene.objects.get("Human") or scene.objects["Robin | MPFB body"]
dress_name = "Robin | halter dress"
assert any(obj.type == "CURVES" and obj.parent == rig for obj in scene.objects)
assert all(name in scene.objects for name in ("Robin | brows", "Robin | lashes"))
assert all(bone.matrix_basis == Matrix.Identity(4) for bone in rig.pose.bones)
assert dress_name not in scene.objects

with bpy.data.libraries.load(str(dress_path.resolve()), link=False) as (source, target):
    assert dress_name in source.objects
    target.objects = [dress_name]
dress = target.objects[0]
scene.collection.objects.link(dress)
bpy.ops.object.select_all(action="DESELECT")
dress.select_set(True)
bpy.context.view_layer.objects.active = dress
bpy.context.view_layer.update()

world_matrix = dress.matrix_world.copy()
dress.parent = rig
dress.matrix_parent_inverse = rig.matrix_world.inverted()
dress.matrix_world = world_matrix

transfer = dress.modifiers.new("Human weights", "DATA_TRANSFER")
transfer.object = body
transfer.use_vert_data = True
transfer.data_types_verts = {"VGROUP_WEIGHTS"}
transfer.vert_mapping = "POLYINTERP_NEAREST"
transfer.layers_vgroup_select_src = "ALL"
transfer.layers_vgroup_select_dst = "NAME"
bpy.ops.object.modifier_move_to_index(modifier=transfer.name, index=0)
bpy.ops.object.datalayout_transfer(modifier=transfer.name)
bpy.ops.object.modifier_apply(modifier=transfer.name)

deform_names = {bone.name for bone in rig.data.bones if bone.use_deform}
deform_groups = {group.index for group in dress.vertex_groups if group.name in deform_names}
unweighted = sum(
    not any(item.group in deform_groups and item.weight > 1e-6 for item in vertex.groups)
    for vertex in dress.data.vertices
)
assert not unweighted, f"{unweighted} dress vertices have no deform weights"

armature = dress.modifiers.new("Human.rig", "ARMATURE")
armature.object = rig
bpy.ops.object.modifier_move_to_index(modifier=armature.name, index=0)
bpy.context.view_layer.update()


def world_vertices(obj):
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [evaluated.matrix_world @ vertex.co for vertex in evaluated.data.vertices]


before = world_vertices(dress)
leg = rig.pose.bones["upperleg01.L"]
leg.matrix_basis = Matrix.Rotation(0.20, 4, "X")
bpy.context.view_layer.update()
after = world_vertices(dress)
leg.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
max_motion = max((a - b).length for a, b in zip(before, after, strict=True))
rest_error = max((a - b).length for a, b in zip(before, world_vertices(dress), strict=True))
assert max_motion > 0.01 and rest_error < 1e-5, (max_motion, rest_error)
print(f"FIT: {len(dress.data.vertices)} weighted vertices, {len(deform_groups)} deform groups, {max_motion * 1000:.1f} mm thigh test movement")

skin = scene.objects.get("Human.high-poly") or body
skin_eval = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
verts = [skin_eval.matrix_world @ v.co for v in skin_eval.data.vertices]
faces = [tuple(p.vertices) for p in skin_eval.data.polygons]
surface = BVHTree.FromPolygons(verts, faces)
signed = []
for vertex in dress.data.vertices:
    co = dress.matrix_world @ vertex.co
    loc, normal, _, distance = surface.find_nearest(co)
    signed.append(distance if (co - loc).dot(normal) >= 0 else -distance)
print(f"FIT: {sum(d < -0.003 for d in signed)} of {len(signed)} dress vertices over 3 mm inside the high-poly skin")
print(f"FIT: signed clearance {min(signed)*1000:.1f} to {max(signed)*1000:.1f} mm")

camera = scene.camera
assert camera is not None
camera.data.type = "ORTHO"
body_points = world_vertices(body)
low = min(co.z for co in body_points)
high = max(co.z for co in body_points)
target = Vector((0, -0.025, (low + high) / 2))
camera.data.ortho_scale = (high - low) * 1.13

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.render.resolution_x = 620
scene.render.resolution_y = 930
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"

views = {
    "front": Vector((0, -1, 0)),
    "three_quarter": Vector((1, -1, 0)).normalized(),
    "side": Vector((1, 0, 0)),
    "back": Vector((0, 1, 0)),
}


def set_view(direction):
    camera.location = target + direction * 4
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()


output_path = output_path.resolve()
output_path.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.file.pack_all()
set_view(views["front"])
scene.render.filepath = "//"
bpy.ops.wm.save_as_mainfile(filepath=str(output_path), compress=True, copy=True)

render_dir = output_path.parent / "renders"
render_dir.mkdir(exist_ok=True)
for name, direction in views.items():
    set_view(direction)
    scene.render.filepath = str(render_dir / f"{name}.png")
    bpy.ops.render.render(write_still=True)
