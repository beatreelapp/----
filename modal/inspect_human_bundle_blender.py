"""Inspect official Blender Human Base Meshes v1.4.1 without altering any asset.

Called by Blender in headless mode. Export JSON report and one preview if a
matching female collection exists. No model export or merging at this stage.
"""
import bpy
import json
import os
import re
from mathutils import Vector

root=os.environ.get("ROBIN_ASSET_ROOT", "/tmp/human_bundle")
path=os.path.join(root, "human-base-meshes-bundle-v1.4.1", "human_base_meshes_bundle.blend")
out=os.environ.get("ROBIN_OUTPUT_DIR", "/tmp/human_audit")
os.makedirs(out,exist_ok=True)

with bpy.data.libraries.load(path, link=False) as (source, target):
    available={
        "collections":list(source.collections),
        "objects":list(source.objects),
        "meshes":list(source.meshes),
        "armatures":list(source.armatures),
        "materials":list(source.materials),
    }
    # Collections are the published assets in the bundle.
    matches=[n for n in source.collections if "female" in n.lower() and ("real" in n.lower() or "body" in n.lower())]
    if matches:
        target.collections=[matches[0]]

loaded=list(target.collections)
report={
  "bundle":"human-base-meshes-bundle-v1.4.1",
  "source":"official Blender demo-file asset bundle",
  "library_available":available,
  "female_collection_candidates":matches,
  "selected_collection":matches[0] if matches else None,
  "individual_teeth_asset_confirmed":any("teeth" in s.lower() or "tooth" in s.lower() for s in available["objects"]+available["collections"]),
  "jaw_asset_candidate":any("jaw" in s.lower() for s in available["collections"]+available["objects"]),
  "skeletal_geometry_candidate":any("skeleton" in s.lower() or "skull" in s.lower() for s in available["collections"]+available["objects"]),
  "armature_datablocks":len(available["armatures"]),
  "caution":"A skeleton mesh is not necessarily an animation armature. Source topology and pose must be evaluated before use.",
  "preview_rendered":False
}
with open(os.path.join(out,"asset_inventory.json"),"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
usable=[]
for coll in loaded:
    if coll:
        bpy.context.scene.collection.children.link(coll)
        for o in coll.all_objects:
            if o.type=="MESH":
                usable.append(o)
if usable:
    bpy.context.view_layer.update()
    # Camera orient to the full collection's geometric bounds.
    corners=[]
    for o in usable:
        corners.extend([o.matrix_world @ Vector(c) for c in o.bound_box])
    min_v=Vector((min(v.x for v in corners),min(v.y for v in corners),min(v.z for v in corners)))
    max_v=Vector((max(v.x for v in corners),max(v.y for v in corners),max(v.z for v in corners)))
    c=(min_v+max_v)*.5
    diameter=max((max_v-min_v).length,.1)
    cam_data=bpy.data.cameras.new("Inspector camera")
    cam=bpy.data.objects.new("Inspector camera",cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location=c+Vector((diameter*.7,-diameter*1.3,diameter*.4))
    direction=c-cam.location
    cam.rotation_euler=direction.to_track_quat("-Z","Y").to_euler()
    cam_data.type="ORTHO";cam_data.ortho_scale=max((max_v-min_v).x*1.4,(max_v-min_v).z*1.15,.5)
    bpy.context.scene.camera=cam
    world=bpy.context.scene.world
    world.color=(.35,.35,.35)
    for at in ((2,-3,5),(-3,-2,3)):
        light_data=bpy.data.lights.new("Inspector area",type="AREA")
        light=bpy.data.objects.new("Inspector area",light_data)
        bpy.context.scene.collection.objects.link(light)
        light.location=c+Vector(at)*diameter*.55
        light_data.energy=300;light_data.shape="DISK";light_data.size=diameter*1.1
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items} else "BLENDER_EEVEE"
    scene.render.resolution_x=650;scene.render.resolution_y=800;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.filepath=os.path.join(out,"female_base_inspection.png")
    bpy.ops.render.render(write_still=True)
    report["preview_rendered"]=True
    report["actual_female_meshes"]=[{"name":o.name,"vertices":len(o.data.vertices),"faces":len(o.data.polygons)} for o in usable]
with open(os.path.join(out,"asset_inventory.json"),"w",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
print("HUMAN_ASSET_INSPECTION_OK",report["selected_collection"])
