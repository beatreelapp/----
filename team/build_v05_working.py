"""Robin v0.5 FREE Blender worker: versioned working copy and five-view QA.

This is a safe engineering baseline, not a completed body morph or rig.
No paid Modal, no fused clothing, no changes to original v0.4.
"""
import bpy, json, os, math
from pathlib import Path
from mathutils import Vector
root=Path(os.environ.get("GITHUB_WORKSPACE",os.getcwd()))
source=root/"preview/v04/human_body_base_v04.blend"
out=root/"build/v05"
out.mkdir(parents=True,exist_ok=True)
if not source.is_file(): raise RuntimeError("Missing verified v0.4 Blender file")
bpy.ops.wm.open_mainfile(filepath=str(source))
meshes=[o for o in bpy.data.objects if o.type=="MESH"]
if not meshes: raise RuntimeError("No mesh in source")
body=max(meshes,key=lambda x:len(x.data.vertices))
if len(body.data.vertices)<10000:raise RuntimeError("Suspicious topology")
# Make a distinct editable mesh copy, never edit source or pretend it is final.
body.data=body.data.copy()
body.name="ROBIN_V05_WORKING_BASE_NOT_FINAL"
body.data.name="ROBIN_V05_EDITABLE_SKIN"
bpy.context.view_layer.update()
bounds=[body.matrix_world @ Vector(c) for c in body.bound_box]
lo=Vector([min(p[i] for p in bounds) for i in range(3)])
hi=Vector([max(p[i] for p in bounds) for i in range(3)])
height=hi.z-lo.z
if not 1.69<height<1.75:raise RuntimeError("Invalid human height")
# Save before adding QA cameras so the work file remains clean.
bpy.ops.wm.save_as_mainfile(filepath=str(out/"robin_v05_working_base.blend"))
scene=bpy.context.scene
scene.render.engine="BLENDER_WORKBENCH"
scene.render.resolution_x=600
scene.render.resolution_y=820
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.display.shading.light="STUDIO"
scene.display.shading.color_type="MATERIAL"
cam_data=bpy.data.cameras.new("V05_QA_CAMERA")
cam=bpy.data.objects.new("V05_QA_CAMERA",cam_data)
scene.collection.objects.link(cam)
scene.camera=cam
cam_data.type="ORTHO"
cam_data.ortho_scale=2.35
center=Vector((0,0,(lo.z+hi.z)/2))
views={
 "front":(0,-4.5,0),"back":(0,4.5,0),
 "left":(-4.5,0,0),"right":(4.5,0,0),
 "three_quarter":(3.2,-3.2,0)}
for name,offset in views.items():
    cam.location=center+Vector(offset)
    direction=center-cam.location
    cam.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=str(out/("robin_"+name+".png"))
    bpy.ops.render.render(write_still=True)
report={
 "version":"v0.5-working-base",
 "build_status":"WORKING_COPY_ONLY",
 "source":"verified CC0 MakeHuman v0.4",
 "height_cm_measured":round(height*100,2),
 "vertex_count":len(body.data.vertices),
 "face_count":len(body.data.polygons),
 "design_targets_cm":{"height":172,"bust":108,"waist":76,"hips":116},
 "bust_cm_measured":None,"waist_cm_measured":None,"hips_cm_measured":None,
 "t_pose_verified":False,"a_leg_clearance_verified":False,
 "rig_ready":False,"walk_cycle_tested":False,
 "pass":False,
 "next_action":"Apply topology-preserving morphs and arm/leg rest-pose corrections; measure actual mesh circumferences; run deformation tests before approval."
}
(out/"qa_report.json").write_text(json.dumps(report,indent=2))
print("ROBIN_V05_FREE_WORKER_WORKING_COPY_CREATED")
