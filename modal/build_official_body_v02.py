"""Character v0.2 — start from official Blender Human Base Meshes, never spheres.

Produces an editable .blend, a preview .glb, three diagnostic images, and JSON.
Does NOT silently alter original Robin or pretend a rig/teeth are present.
"""
import bpy
import os
import json
import math
from mathutils import Vector

OUT=os.environ.get("ROBIN_OUTPUT_DIR","/tmp/character_v02")
LIB=os.environ.get("HUMAN_BUNDLE_BLEND","/tmp/human_bundle/human-base-meshes-bundle-v1.4.1/human_base_meshes_bundle.blend")
os.makedirs(OUT,exist_ok=True)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1.0

# Blender Asset Browser libraries often expose a root EMPTY that instances
# a collection containing the real meshes. Loading only that EMPTY yielded
# 'Female body asset loaded but contains no visible mesh' in the first runs.
with bpy.data.libraries.load(LIB, link=False) as (src, dst):
    source_objects=list(src.objects)
    source_collections=list(src.collections)
    # Load all asset datablocks to resolve nested collection instances safely.
    dst.objects=source_objects
    dst.collections=source_collections

def good_name(name):
    # Blender collections/objects may be named 'Realistic Body Female'
    # or 'realistic_body_female', etc.
    import re
    words=set(re.findall(r"[a-z]+", name.lower().replace("_"," ").replace("-"," ")))
    return "female" in words and "body" in words

def rank(obj):
    name=obj.name.lower()
    return (
       (20 if "realistic" in name else 0)
       +(5 if "body" in name else 0)
       +(10 if obj.type=="MESH" else 0)
       +(10 if obj.type=="EMPTY" and obj.instance_collection else 0)
    )

root_candidates=sorted(
    (o for o in bpy.data.objects if good_name(o.name)),key=rank,reverse=True)
collection_candidates=sorted(
    (c for c in bpy.data.collections if good_name(c.name)),
    key=lambda c:(20 if "realistic" in c.name.lower() else 0),reverse=True)
if not root_candidates and not collection_candidates:
    raise RuntimeError("No female body asset names. Objects="+
        repr([(o.name,o.type) for o in bpy.data.objects][:80])+
        " Collections="+repr([c.name for c in bpy.data.collections][:80]))

target_root=root_candidates[0] if root_candidates else None
target_collection=(
    target_root.instance_collection if target_root and target_root.instance_collection
    else (collection_candidates[0] if collection_candidates else None)
)

# If the root is a collection instance: make a REAL copy of its meshes instead
# of treating its empty controller as a visible mesh.
objects=[]
if target_collection:
    for original in target_collection.all_objects:
        if original.type not in {"MESH","ARMATURE"}:continue
        obj=original.copy()
        if original.data:obj.data=original.data.copy()
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)

if not any(o.type=="MESH" for o in objects):
    # When the published asset is a mesh or ordinary object hierarchy.
    chosen=target_root
    source_meshes=[]
    if chosen:
        if chosen.type=="MESH":source_meshes.append(chosen)
        source_meshes.extend(o for o in chosen.children_recursive if o.type=="MESH")
    if not source_meshes:
        source_meshes=[o for o in bpy.data.objects
            if o.type=="MESH" and good_name(o.name)]
    for original in source_meshes:
        obj=original.copy()
        if original.data:obj.data=original.data.copy()
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)

meshes=[o for o in objects if o.type=="MESH" and len(o.data.vertices)>0]
if not meshes:
    raise RuntimeError(
        "Female asset found, but no source meshes resolved. root="+
        repr((target_root.name,target_root.type) if target_root else None)+
        " collection="+repr(target_collection.name if target_collection else None)+
        " catalog="+repr([(o.name,o.type,o.instance_collection.name if o.instance_collection else None)
            for o in bpy.data.objects][:80]))
bpy.context.view_layer.update()

def bbox_world(obs):
    pts=[o.matrix_world @ Vector(p) for o in obs for p in o.bound_box]
    return (Vector(tuple(min(p[i] for p in pts) for i in range(3))),
            Vector(tuple(max(p[i] for p in pts) for i in range(3))))

lo,hi=bbox_world(meshes)
dims=hi-lo
if dims.z <= 0:raise RuntimeError("Invalid body Z height")
# Normalize as a coherent group to height of 1.72 m (reference target, not measured anatomy).
target_height=1.72
ratio=target_height/dims.z
parent=bpy.data.objects.new("NEW_CHARACTER_SCALE_ROOT",None)
scene.collection.objects.link(parent)
# set parent without distorting local world location, then place at origin.
for obj in list(objects):
    if obj.parent is None and obj != parent:
        w=obj.matrix_world.copy()
        obj.parent=parent
        obj.matrix_world=w
parent.scale=(ratio,ratio,ratio)
bpy.context.view_layer.update()
lo,hi=bbox_world(meshes)
parent.location=(-((lo.x+hi.x)/2),-((lo.y+hi.y)/2),-lo.z)
bpy.context.view_layer.update()
lo,hi=bbox_world(meshes)
size=hi-lo

# No garment object created: clothing must stay separate in later revisions.
# Inventory armature data: a mesh skeleton is not a functional rig.
armatures=[o.name for o in objects if o.type=="ARMATURE"]
names=[o.name for o in objects]
report={
 "stage":"v0.2_official_realistic_female_base",
 "source":"Blender Studio Human Base Meshes v1.4.1 (CC0)",
 "source_object_names":names,
 "body_mesh_objects":[o.name for o in meshes],
 "vertex_counts":{o.name:len(o.data.vertices) for o in meshes},
 "face_counts":{o.name:len(o.data.polygons) for o in meshes},
 "target_height_m":target_height,
 "bounds_m":[round(x,4) for x in size],
 "garment_objects":[],
 "garments_fused":False,
 "original_robin_untouched":True,
 "rig_armature_objects":armatures,
 "teeth_confirmed":False,
 "t_pose_verified":False,
 "pose_status":"Requires visual inspector review (not assumed)",
 "anatomy_quality":"Not visually inspected yet",
 "pass_status":"ASSET_IMPORTED_REQUIRES_REVIEW",
 "next":"Verify T-pose, topology and proportions before rigging/clothing"
}
with open(os.path.join(OUT,"body_report_v02.json"),"w",encoding="utf-8") as f:
    json.dump(report,f,ensure_ascii=False,indent=2)

# Reusable report camera, neutral clay preview, 3 orthographic views.
camdat=bpy.data.cameras.new("Inspector camera")
camera=bpy.data.objects.new("Inspector camera",camdat)
scene.collection.objects.link(camera)
scene.camera=camera
camdat.type="ORTHO"
camdat.ortho_scale=max(size.z*1.16,size.x*1.7)
target=Vector((0,0,size.z/2))
scene.render.engine="BLENDER_WORKBENCH"
scene.display.shading.light="STUDIO"
scene.display.shading.color_type="MATERIAL"
scene.render.resolution_x=560
scene.render.resolution_y=760
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.film_transparent=False
scene.camera.data.lens=50
for view,vec in [
 ("front",Vector((0,-2.5,0))),
 ("side",Vector((2.5,0,0))),
 ("back",Vector((0,2.5,0)))]:
    camera.location=target+vec*max(1,size.z)
    camera.rotation_euler=(target-camera.location).to_track_quat("-Z","Y").to_euler()
    scene.render.filepath=os.path.join(OUT,"body_"+view+".png")
    bpy.ops.render.render(write_still=True)

# Preview meshes are never mixed with their source garment meshes.
scene.camera=None
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,"character_base_v02.blend"))
# Blender 4.3 on Modal uses python3-numpy for glTF export.
try:
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"character_base_v02.glb"),
                              export_format="GLB",export_cameras=False,export_lights=False)
except Exception as err:
    # Preserve editable file and report; record failure explicitly.
    report["glb_error"]=str(err)
    with open(os.path.join(OUT,"body_report_v02.json"),"w",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
print("OFFICIAL_FEMALE_BASE_V02_OK",len(meshes),round(size.z,3))
