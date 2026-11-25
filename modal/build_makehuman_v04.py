"""Real human base v0.4 from official MakeHuman CC0 *assembled* base.obj.

This is a real continuous human base mesh, NOT the exploded Blender modular kit.
The output is an editable anatomical starting point, not a finished likeness/rig.
"""
import bpy,os,json,math
from mathutils import Vector
OUT=os.environ.get("ROBIN_OUTPUT_DIR","/tmp/makehuman_v04")
SRC=os.environ.get("MAKEHUMAN_BASE_OBJ","/root/makehuman_body_only.obj")
os.makedirs(OUT,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system="METRIC"
before=set(bpy.data.objects)
bpy.ops.wm.obj_import(filepath=SRC,forward_axis="NEGATIVE_Z",up_axis="Y",use_split_objects=False)
objs=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]
if not objs:raise RuntimeError("MakeHuman OBJ import returned no mesh")
body=max(objs,key=lambda o:len(o.data.vertices))
body.name="NEW_CHARACTER_BODY_CC0_EDITABLE"
if len(body.data.vertices)<5000:raise RuntimeError("Suspiciously low vertex count for MakeHuman base")
for o in objs:
    if o!=body:
        o.hide_render=True
# Blender OBJ importer already converts MakeHuman's Y-up file to Z-up.
# Do NOT rotate again: it would tip the model sideways.
bpy.context.view_layer.objects.active=body
body.select_set(True)
def dimensions(o):
    b=[o.matrix_world @ Vector(v) for v in o.bound_box]
    low=Vector(tuple(min(x[i] for x in b) for i in range(3)))
    high=Vector(tuple(max(x[i] for x in b) for i in range(3)))
    return low,high,high-low
lo,hi,size=dimensions(body)
if size.z<=0:raise RuntimeError("Y up transform did not yield upright body")
ratio=1.72/size.z
body.scale=(ratio,ratio,ratio)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
lo,hi,size=dimensions(body)
body.location-=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
bpy.context.view_layer.update()
lo,hi,size=dimensions(body)
if not (1.69<size.z<1.74):raise RuntimeError("Incorrect height normalization")
if not (0.25<size.x<1.9):raise RuntimeError("Unexpected horizontal extent "+str(size.x))
skin=bpy.data.materials.new("SKIN_neutral_clay_for_anatomical_review")
skin.diffuse_color=(0.62,0.4,0.31,1)
skin.use_nodes=True
skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(0.62,0.4,0.31,1)
body.data.materials.clear();body.data.materials.append(skin)
for poly in body.data.polygons:poly.use_smooth=True
report={
  "stage":"v0.4_official_MakeHuman_connected_base",
  "source_url":"https://github.com/makehumancommunity/makehuman/blob/master/makehuman/data/3dobjs/base.obj",
  "source_license":"CC0 1.0 (as stated in base.obj header)",
  "mesh_name":body.name,
  "vertex_count":len(body.data.vertices),
  "face_count":len(body.data.polygons),
  "dimensions_m":list(map(lambda n:round(n,4),size)),
  "height_m":round(size.z,4),
  "garments_fused":False,
  "garment_meshes":[],
  "t_pose_verified":False,
  "rig_ready":False,
  "teeth_checked":False,
  "reference_likeness_checked":False,
  "status":"BASE_IMPORTED_NEEDS_VISUAL_QA",
  "warning":"Default human base, not yet tailored to target silhouette, T-pose or realistic skin."
}
def write_report():
    with open(os.path.join(OUT,"body_report_v04.json"),"w") as f:json.dump(report,f,indent=2)
write_report()
# Save only mesh; non-render geometry remains editable as its own object.
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,"human_body_base_v04.blend"))
# Export explicitly selected body only; prevents hidden junk and camera assets.
bpy.ops.object.select_all(action="DESELECT");body.hide_set(False);body.select_set(True)
bpy.context.view_layer.objects.active=body
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"human_body_base_v04.glb"),
                          export_format="GLB",use_selection=True)
# Preview camera orthographic, adequate resolution to see the entire figure.
camdat=bpy.data.cameras.new("QA_camera")
cam=bpy.data.objects.new("QA_camera",camdat);scene.collection.objects.link(cam)
camdat.type="ORTHO";camdat.ortho_scale=2.25;scene.camera=cam
scene.render.engine="BLENDER_WORKBENCH"
scene.display.shading.light="STUDIO";scene.display.shading.color_type="MATERIAL"
scene.render.resolution_x=600;scene.render.resolution_y=820
scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG"
target=Vector((0,0,.85));distance=4.2
for name,vector in [("front",(0,-distance,0)),("side",(distance,0,0)),("back",(0,distance,0))]:
    cam.location=target+Vector(vector)
    cam.rotation_euler=(target-cam.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=os.path.join(OUT,"body_"+name+".png")
    bpy.ops.render.render(write_still=True)
print("MAKEHUMAN_CONNECTED_BASE_OK",len(body.data.vertices),len(body.data.polygons),tuple(round(x,3) for x in size))
