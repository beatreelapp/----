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

# Asset bundles use Blender datablocks as assets, not necessarily collections.
with bpy.data.libraries.load(LIB,link=False) as (src,dst):
    names=list(src.objects)
    coll_names=list(src.collections)
    def tokens(name):
        import re
        return set(re.findall(r"[a-z]+",name.lower().replace("_"," ").replace("-"," ")))
    def score(name):
        t=tokens(name)
        if not {"female","body"}.issubset(t): return -1
        return (20 if "realistic" in t else 0)+(8 if "real" in t else 0)-(30 if "stylized" in t else 0)
    female=sorted((n for n in names if score(n)>0),key=score,reverse=True)
    collection_matches=sorted((n for n in coll_names if score(n)>0),key=score,reverse=True)
    if female:
        dst.objects=[female[0]]
        dst.collections=[]
    elif collection_matches:
        dst.collections=[collection_matches[0]]
        dst.objects=[]
    else:
        raise RuntimeError(
            "Realistic female asset not found in datablocks. "
            +"Object examples: "+repr(names[:80])
            +" Collection examples: "+repr(coll_names[:80]))

objects=[]
for obj in dst.objects:
    if obj and obj.name not in scene.collection.objects:
        scene.collection.objects.link(obj)
        objects.append(obj)
for coll in dst.collections:
    if coll:
        scene.collection.children.link(coll)
        objects.extend(list(coll.all_objects))

meshes=[o for o in objects if o.type=="MESH"]
if not meshes:raise RuntimeError("Female body asset loaded but contains no visible mesh")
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
