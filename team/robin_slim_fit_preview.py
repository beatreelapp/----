"""Blender: run on a private copy of Robin_Slim, in the neutral rest pose.
blender -b Robin_Slim.blend --python-exit-code 1 --python robin_fit.py -- fit.json
JSON keys: body (exact skin mesh name), source_sha256, output (new .blend),
rings (bust, waist, hips: ordered vertex IDs on verified closed skin edge loops),
torso_group (painted continuous weights, zero on head, arms, legs and boundaries).
Units must be meters, world Z up, X across body, Y depth. Use reference-aligned
front/side photos to approve landmarks before running. No inferred vertex IDs.
"""
import bpy, sys, json, math, hashlib
from pathlib import Path
from mathutils import Vector

def require(ok, message):
    if not ok:
        raise ValueError(message)

cfg = json.loads(Path(sys.argv[sys.argv.index("--")+1]).read_text())
source = Path(bpy.data.filepath).resolve()
out = Path(cfg["output"]).resolve()
require(source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == cfg["source_sha256"], "Wrong source")
require(out.suffix.lower() == ".blend" and not out.exists() and out != source, "Choose a new output")
scene = bpy.context.scene
require(scene.unit_settings.scale_length == 1, "Expected meters")
obj = scene.objects.get(cfg["body"])
require(obj and obj.type == "MESH" and obj.data.users == 1, "Select a verified single-user skin mesh")
mesh = obj.data
require(not mesh.shape_keys or (mesh.shape_keys.use_relative and all(k.value == 0 for k in list(mesh.shape_keys.key_blocks)[1:])), "Neutral relative shape keys required")
world = obj.matrix_world
inv = world.inverted()
pts = [world @ v.co for v in mesh.vertices]
evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
require(len(evaluated.data.vertices)==len(pts) and all((evaluated.matrix_world @ v.co - p).length < 0.0001 for v,p in zip(evaluated.data.vertices,pts)), "Rest mesh and evaluated mesh differ")
require(abs(max(p.z for p in pts)-min(p.z for p in pts)-1.72)<=0.005,"Check body height and units")
group = obj.vertex_groups[cfg["torso_group"]]
weights = [next((g.weight for g in v.groups if g.group==group.index),0) for v in mesh.vertices]
targets = {"hips":100,"waist":72,"bust":94}
edges = {tuple(sorted(e.vertices)) for e in mesh.edges}
rings, anchors, before = {}, [], {}
def perimeter(points, ids):
    return 100*sum((points[a]-points[b]).length for a,b in zip(ids,ids[1:]+ids[:1]))
for name, target in targets.items():
    ids = cfg["rings"][name]
    require(len(set(ids))==len(ids)>=12 and all(type(i)==int and 0<=i<len(pts) for i in ids),"Invalid ring "+name)
    require(all(tuple(sorted((a,b))) in edges for a,b in zip(ids,ids[1:]+ids[:1])), "Unconnected ring "+name)
    require(all(weights[i]>.99 for i in ids),"Ring outside torso mask")
    ring = [pts[i] for i in ids]
    center = sum(ring,Vector((0,0,0)))/len(ids)
    require(max(abs(p.z-center.z) for p in ring)<0.012,"Verify horizontal landmark "+name)
    actual = perimeter(pts,ids)
    factor = 1 if abs(actual-target)<=0.5 else target/actual
    require(abs(factor-1)<=0.035,"Correction exceeds conservative limit: "+name)
    rings[name],before[name]=ids,actual
    anchors.append((center.z,center,factor))
require(all(b[0]-a[0]>.04 for a,b in zip(anchors,anchors[1:])),"Check anatomical order")
if all(a[2]==1 for a in anchors):
    print("Within 0.5 cm; unchanged",before)
    sys.exit(0)
anchors.insert(0,(anchors[0][0]-.09,anchors[0][1],1))
anchors.append((anchors[-1][0]+.09,anchors[-1][1],1))
new=[p.copy() for p in pts]
for i,p in enumerate(pts):
    for (za,ca,fa),(zb,cb,fb) in zip(anchors,anchors[1:]):
        if za<=p.z<=zb and weights[i]>0:
            t=(p.z-za)/(zb-za)
            t=t*t*(3-2*t)
            c=ca.lerp(cb,t)
            d=(fa+(fb-fa)*t-1)*weights[i]
            new[i].x+=(p.x-c.x)*d
            new[i].y+=(p.y-c.y)*d
            break
after={n:perimeter(new,r) for n,r in rings.items()}
require(all(abs(after[n]-v)<=0.5 for n,v in targets.items()),"Candidate outside target tolerance")
for a,b in edges:
    length=(pts[a]-pts[b]).length
    if length>1e-6:
        require(abs((new[a]-new[b]).length/length-1)<.08,"Local edge distortion")
mesh.calc_loop_triangles()
for tri in mesh.loop_triangles:
    a,b,c=tri.vertices
    old_normal=(pts[b]-pts[a]).cross(pts[c]-pts[a])
    if old_normal.length_squared>1e-18:
        normal=(new[b]-new[a]).cross(new[c]-new[a])
        require(old_normal.dot(normal)>0,"Triangle flipped")
if not mesh.shape_keys:
    obj.shape_key_add(name="Basis")
key=obj.shape_key_add(name="Robin torso fit preview",from_mix=False)
for v,p in zip(key.data,new):
    v.co=inv @ p
key.value=1
bpy.ops.wm.save_as_mainfile(filepath=str(out),copy=True)
print("Preview only; inspect front, side, three-quarter and garment clearance.",before,after)
