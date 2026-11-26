"""Versioned torso fitting study using world-space horizontal design sections."""
import bpy
import math
import json
import hashlib
from pathlib import Path
from mathutils import Vector

root = Path.cwd()
out = root / "preview/v06"
out.mkdir(exist_ok=True, parents=True)
source = root / "preview/v04/human_body_base_v04.blend"
reference = root / "references/robin_v1.png"
bpy.ops.wm.open_mainfile(filepath=str(source))
body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
world = body.matrix_world.copy()
inverse = world.inverted()
points = [world @ v.co for v in body.data.vertices]
base = min(v.z for v in points)
height = max(v.z for v in points) - base
body.data.calc_loop_triangles()
tris = [tuple(t.vertices) for t in body.data.loop_triangles]
def measure(fraction):
    z = base + height * fraction + 1e-6
    adjacency = {}
    for tri in tris:
        hits = []
        for i,j in zip(tri, tri[1:] + tri[:1]):
            a,b = points[i],points[j]
            if (a.z < z) != (b.z < z):
                hits.append(a.lerp(b, (z-a.z)/(b.z-a.z)))
        if len(hits)==2:
            a,b = (tuple(round(x,6) for x in pt) for pt in hits)
            if a==b:
                continue
            adjacency.setdefault(a,set()).add(b)
            adjacency.setdefault(b,set()).add(a)
    start=min(adjacency,key=lambda p:abs(p[0]))
    stack=[start]
    visited=set()
    length=0
    while stack:
        pt=stack.pop()
        if pt in visited:
            continue
        visited.add(pt)
        neighbors=adjacency[pt]
        if len(neighbors)!=2:
            raise RuntimeError("Open torso section")
        length+=sum(math.dist(pt,q) for q in neighbors)
        stack.extend(neighbors-visited)
    return length*50
levels = [('hip',0.50,116),('waist',0.65,76),('bust',0.75,108)]
before = {name:measure(f) for name,f,_ in levels}
def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)
knots = [(0.39,1)] + [(f,target/before[name]) for name,f,target in levels] + [(0.84,1)]
for i,p in enumerate(points):
    f = (p.z-base)/height
    for (a,k),(b,l) in zip(knots,knots[1:]):
        if a <= f <= b:
            gain = (k+(l-k)*smooth((f-a)/(b-a))-1)*(1-smooth((abs(p.x)-0.17)/0.045))
            p.x *= 1+gain
            p.y *= 1+gain
            body.data.vertices[i].co = inverse @ p
            break
body.data.update()
bpy.context.view_layer.update()
metrics = {name:dict(before_cm=round(before[name],2),after_cm=round(measure(f),2),target_cm=t,height_fraction=f) for name,f,t in levels}
(out/'metrics.json').write_text(json.dumps(dict(height_cm=height*100,sections=metrics,status='Candidate section estimates; landmark and pose review pending',source_sha256=hashlib.sha256(source.read_bytes()).hexdigest()),indent=2))
if reference.is_file():
    img=bpy.data.images.load(str(reference))
    img.pack()
    img.use_fake_user=True
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'robin_v06.blend'))
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'robin_v06.glb'),use_selection=True)
scene=bpy.context.scene
scene.render.engine='BLENDER_WORKBENCH'
scene.render.resolution_x=600
scene.render.resolution_y=820
scene.render.resolution_percentage=100
scene.display.shading.color_type='SINGLE'
scene.display.shading.light='STUDIO'
cam=bpy.data.objects.new('QA',bpy.data.cameras.new('QA'))
scene.collection.objects.link(cam)
scene.camera=cam
cam.data.type='ORTHO'
cam.data.ortho_scale=2.1
for name,xy in dict(front=(0,-4),back=(0,4),left=(-4,0),right=(4,0),three_quarter=(3,-4)).items():
    cam.location=(*xy,base+height/2)
    cam.rotation_euler=Vector((-xy[0],-xy[1],0)).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
