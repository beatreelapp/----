import gzip
import hashlib
import json
import os
import shutil
import sys
from importlib import import_module
from pathlib import Path

import addon_utils
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

source = Path(bpy.data.filepath)
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(source, out / "Robin_Source_Backup.blend")

addon = Path(os.environ["MPFB_SOURCE"]).resolve()
repo = bpy.context.preferences.extensions.repos.get("user_default") or bpy.context.preferences.extensions.repos[0]
extension_dir = Path(repo.directory)
extension_dir.mkdir(parents=True, exist_ok=True)
link = extension_dir / "mpfb"
if not link.exists():
    link.symlink_to(addon, target_is_directory=True)
package = "bl_ext." + repo.module + ".mpfb"
addon_utils.enable(package, default_set=True)
targets = import_module(package + ".services.targetservice").TargetService
target_dir = addon / "data" / "targets" / "legs"

scene = bpy.context.scene
body, = [obj for obj in scene.objects if obj.type == "MESH" and obj.get("MPFB_HUM_is_human_project")]
rig = body.find_armature()
assert rig and body.data.shape_keys.use_relative
assert len(body.data.vertices) == 19158 and len(body.data.polygons) == 18486, "Unexpected MPFB topology"
assert scene.unit_settings.system == "METRIC"
assert body.matrix_world.is_identity, "Unexpected body transform"
context = bpy.context
basis = body.data.shape_keys.reference_key
count = len(basis.data)
start_active = body.active_shape_key_index
keys_before = {key.name: key.value for key in body.data.shape_keys.key_blocks}


def coords(collection):
    result = np.empty(count * 3, dtype=np.float32)
    collection.foreach_get("co", result)
    return result.reshape((-1, 3))


def evaluated():
    context.view_layer.update()
    obj = body.evaluated_get(context.evaluated_depsgraph_get())
    mesh = obj.to_mesh()
    mesh.calc_loop_triangles()
    vertices = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", vertices)
    triangles = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    obj.to_mesh_clear()
    return vertices.reshape((-1, 3)).astype(float), triangles.reshape((-1, 3))


def smoothstep(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


rest = coords(basis.data)
# The checkpoint rig is in its reference pose. Keep all original key positions
# and weights, and derive the mask from their current mixed surface.
mixed = np.array([point.co[:] for point in body.shape_key_add(from_mix=True).data])
body.shape_key_remove(body.data.shape_keys.key_blocks[-1])
knee = rig.data.bones["lowerleg01.L"].head_local.z
ankle = rig.data.bones["lowerleg02.L"].tail_local.z
span = knee - ankle
height_fraction = (mixed[:, 2] - ankle) / span
mask = smoothstep((height_fraction - 0.13) / 0.23) * smoothstep((0.89 - height_fraction) / 0.19)
mask *= np.abs(rest[:, 0]) > 0.025
tree = KDTree(count)
for index, xyz in enumerate(rest):
    tree.insert(xyz, index)
tree.balance()
mirror = np.arange(count)
for index in np.flatnonzero(mask):
    x, y, z = rest[index]
    _, other, distance = tree.find((-x, y, z))
    if distance > 0.00015:
        raise RuntimeError(f"Cannot verify mirrored vertex {index}: separation {distance:.6f} m")
    mirror[index] = other
mask = np.minimum(mask, mask[mirror])

before, triangles = evaluated()
sides = {label: triangles[np.all(before[triangles, 0] * sign > 0, axis=1)]
         for label, sign in (("left", 1), ("right", -1))}
low, high = ankle + span * 0.13, ankle + span * 0.89
levels = np.unique(np.r_[np.arange(low, high, 0.00025),
                         before[(before[:, 2] > low) & (before[:, 2] < high), 2] + 1e-9])


def profiles(vertices):
    result = {}
    for label, faces in sides.items():
        local = vertices[faces]
        zmin, zmax = local[:, :, 2].min(1), local[:, :, 2].max(1)
        measured = []
        for z in levels:
            plane = local[(zmin < z) & (zmax > z)]
            rolled = np.roll(plane, -1, axis=1)
            offset = plane[:, :, 2] - z
            hits = (offset > 0) != (np.roll(offset, -1, axis=1) > 0)
            rows, edge = np.nonzero(hits)
            start, end = plane[rows, edge], rolled[rows, edge]
            points = start[:, :2] + ((z - start[:, 2]) / (end[:, 2] - start[:, 2]))[:, None] * (end[:, :2] - start[:, :2])
            if len(points) != 2 * len(plane):
                raise RuntimeError("Unexpected calf cross-section topology")
            perimeter = np.linalg.norm(points[::2] - points[1::2], axis=1).sum()
            measured.append(perimeter)
        result[label] = np.array(measured)
    return result


def maxima(profiles_by_side):
    return {side: float(curve.max()) for side, curve in profiles_by_side.items()}


before_profile = profiles(before)
before_max = maxima(before_profile)
source_names = ("measure-calf-circ-incr", "l-lowerleg-muscle-incr", "r-lowerleg-muscle-incr")
new = [targets.load_target(body, str(target_dir / (name + ".target.gz"))) for name in source_names]
delta_calf, delta_left, delta_right = (coords(key.data) - rest for key in new)
reflection = np.array([-1, 1, 1])
delta_calf = (delta_calf + delta_calf[mirror] * reflection) * 0.5
delta_left = (delta_left + delta_right[mirror] * reflection) * 0.5
delta_right = delta_left[mirror] * reflection
delta_left[rest[:, 0] <= 0] = 0
delta_right[rest[:, 0] >= 0] = 0
for key, delta in zip(new, (delta_calf, delta_left, delta_right)):
    # Only soften and shape the calf cross-section. Preserve vertex heights,
    # leaving the vertical locations of the ankle, knee and existing contours.
    delta *= mask[:, None]
    delta[:, 2] = 0
    key.data.foreach_set("co", (rest + delta).astype(np.float32).ravel())
new[1].value = new[2].value = 0.16


def ratio(calf_weight):
    new[0].value = calf_weight
    vertices, faces = evaluated()
    assert np.array_equal(faces, triangles), "Evaluated topology changed"
    measured = maxima(profiles(vertices))
    return np.mean([measured[side] / before_max[side] for side in measured])


lo = 0
hi = 1
print("Calibration endpoints:", ratio(lo), ratio(hi), flush=True)
assert ratio(lo) < 1.05 < ratio(hi), "MPFB size target cannot bracket the requested 5% with this region mask"
for _ in range(20):
    mid = (lo + hi) * 0.5
    if ratio(mid) < 1.05:
        lo = mid
    else:
        hi = mid
new[0].value = (lo + hi) * 0.5
after, _ = evaluated()
after_profile = profiles(after)
after_max = maxima(after_profile)
assert all(abs(after_max[side] / n - 1.05) < 0.0005 for side, n in before_max.items()), "Per-leg gain did not meet tolerance"
assert abs(after_max["left"] - after_max["right"]) < 0.0001, "Bilateral measurement mismatch"
protected = (before[:, 2] <= low - 1e-5) | (before[:, 2] >= high + 1e-5)
outside_delta = np.linalg.norm(after[protected] - before[protected], axis=1).max()
assert outside_delta < 1e-6, "Geometry moved outside calf edit zone"
assert all(body.data.shape_keys.key_blocks[name].value == value for name, value in keys_before.items())
body.active_shape_key_index = start_active
edited = out / "Robin_Groq_Calf_Test.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(edited), compress=True)
report = {
    "source_git_blob": "2a89f06755cf15c4da4714cca8a79625add8ab3d",
    "source_sha256": hashlib.file_digest((out / "Robin_Source_Backup.blend").open("rb"), "sha256").hexdigest(),
    "method": "Maximum closed horizontal section perimeter on the evaluated body, searching calf heights at mesh vertex heights and every 0.25 mm",
    "mpfb_commit": "d9648f3257a0b9712281d466245f30d656250154",
    "calf_edit_height_cm": [low * 100, high * 100],
    "measurements": {
        side: {"before_cm": before_max[side] * 100, "after_cm": after_max[side] * 100,
               "change_pct": (after_max[side] / before_max[side] - 1) * 100,
               "before_section_z_cm": float(levels[np.argmax(before_profile[side])]) * 100,
               "after_section_z_cm": float(levels[np.argmax(after_profile[side])]) * 100}
        for side in sides
    },
    "added_localized_mpfb_keys": {key.name: {"before": 0, "after": key.value} for key in new},
    "source_keys_preserved": keys_before,
    "max_protected_vertex_displacement_mm": float(outside_delta) * 1000,
    "max_surface_vertex_displacement_mm": float(np.linalg.norm(after - before, axis=1).max()) * 1000,
    "topology": {"vertices": count, "polygons": len(body.data.polygons), "evaluated_vertices": len(before)},
    "rig": {"name": rig.name, "bones": len(rig.data.bones), "vertex_groups": len(body.vertex_groups)},
}
(out / "Robin_Calf_Measurements.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report["measurements"]), json.dumps(report["added_localized_mpfb_keys"]), flush=True)

# Create cameras only after saving the delivery file. All comparison cameras,
# light settings, pose and scales are held fixed across both states.
camera = scene.camera
camera.data.type = "ORTHO"
scene.render.engine = "BLENDER_WORKBENCH"
scene.display.shading.light = "STUDIO"
scene.display.shading.show_shadows = True
scene.display.shading.show_cavity = True
scene.display.shading.cavity_type = "WORLD"
scene.display.shading.color_type = "SINGLE"
scene.display.shading.single_color = (0.55, 0.51, 0.48)
scene.display.shading.background_type = "WORLD"
scene.world.color = (0.09, 0.095, 0.10)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.use_compositing = False
scene.render.use_sequencer = False

def render(name, direction, center, scale, resolution):
    center = Vector(center)
    camera.location = center + Vector(direction).normalized() * 4
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.ortho_scale = scale
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.filepath = str(out / (name + ".png"))
    bpy.ops.render.render(write_still=True)

views = {"Front": (0, -1, 0), "Side": (1, 0, 0), "Rear": (0, 1, 0)}
full_center = ((before.min(0) + before.max(0)) * 0.5).tolist()
full_scale = max(np.ptp(before[:, 2]), np.ptp(before[:, 0]) * 1.35) * 1.10
for name, direction in views.items():
    render("Robin_Calf_" + name, direction, full_center, full_scale, (720, 970))
close = {"rear": views["Rear"], "rear_oblique": (0.68, 1, 0), "side": views["Side"]}
key_values = [key.value for key in new]
for state, values in (("after", key_values), ("before", [0, 0, 0])):
    for key, value in zip(new, values):
        key.value = value
    for name, direction in close.items():
        render(state + "_" + name, direction, (0, -0.025, (ankle + knee) * 0.5), 0.48, (680, 640))
