import bpy, sys, json
from pathlib import Path
from mathutils import Vector
actions = sys.argv[sys.argv.index("--")+1:]
scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type=="MESH" and not o.hide_render]
out = Path("/out")
change=json.loads(actions.pop())
print("Robin: checkpoint opened; actions=" + ",".join(actions), flush=True)
if change["key"]:
    targets=[o for o in meshes if o.data.shape_keys and o.data.shape_keys.use_relative and o.data.shape_keys.key_blocks.get(change["key"]) and o.data.shape_keys.key_blocks.get(change["key"]) != o.data.shape_keys.reference_key]
    if len(targets)!=1:
        raise ValueError("Shape key unavailable or ambiguous")
    targets[0].data.shape_keys.key_blocks[change["key"]].value=change["value"]
    bpy.context.view_layer.update()
def envelope():
    if not meshes:
        return None
    depsgraph = bpy.context.evaluated_depsgraph_get()
    corners = []
    for obj in meshes:
        evaluated = obj.evaluated_get(depsgraph)
        corners.extend(evaluated.matrix_world @ Vector(corner) for corner in evaluated.bound_box)
    size = [max(p[i] for p in corners) - min(p[i] for p in corners) for i in range(3)]
    units = scene.unit_settings
    return {
        "xyz_scene_units": size,
        "xyz_cm": [round(v * units.scale_length * 100, 2) for v in size]
                  if units.system in {"METRIC", "IMPERIAL"} else None,
        "method": "World-space bounding box of all render-visible mesh objects, including clothing and accessories"
    }

if "inspect" in actions or "inspect_controls" in actions:
    print("Robin: inspecting shape controls", flush=True)
    (out/"metrics.json").write_text(json.dumps({"visible_mesh_bounds":envelope() if "inspect" in actions else None,"controls":{o.name:list(o.data.shape_keys.key_blocks.keys()) for o in meshes if o.data.shape_keys},"relative_controls":{o.name:[k.name for k in o.data.shape_keys.key_blocks if k != o.data.shape_keys.reference_key] for o in meshes if o.data.shape_keys and o.data.shape_keys.use_relative},"meshes":len(meshes),"vertices":sum(len(o.data.vertices) for o in meshes)},indent=2))
if "copy" in actions:
    print("Robin: saving checkpoint", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"Robin-copy.blend"),compress=True)
views = {"front":(0,-1,0),"side":(1,0,0),"back":(0,1,0),"three_quarter":(0.65,-1,0.1)}
if meshes and any(v in actions for v in views):
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo, hi = [Vector([fn(p[i] for p in pts) for i in range(3)]) for fn in (min,max)]
    center = (lo+hi)/2
    size = max((hi-lo).length,0.01)
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size*1.03
    cam.data.clip_end = size*10+10
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.use_sequencer=False
    scene.render.use_compositing=False
    scene.render.use_border=False
    scene.render.resolution_x=scene.render.resolution_y=800
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    for name,d in views.items():
        if name in actions:
            cam.location=center+Vector(d).normalized()*size*2
            cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(out/(name+'.png'))
            print(f"Robin: rendering {name}", flush=True)
            bpy.ops.render.render(write_still=True)
            print(f"Robin: rendered {name}", flush=True)
