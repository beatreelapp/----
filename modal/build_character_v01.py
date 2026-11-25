"""New Character v0.1: scale-correct anatomical BLOCKOUT, not final realism.

Body guide and swimsuit are strictly separate Blender objects.
Rendering output is an intermediate measurement/geometry test.
"""
import bpy
import math
import json
import os
from mathutils import Vector

OUT = os.environ.get("ROBIN_OUTPUT_DIR", "/tmp/robin_build")
os.makedirs(OUT, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1.0

def mat(name, color, roughness=.68, metallic=0.0):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=roughness
    bs.inputs["Metallic"].default_value=metallic
    return m

skin=mat("BODY_skin_placeholder_not_final",(.64,.37,.27))
hair=mat("HAIR_red_placeholder",(.25,.024,.032))
cloth=mat("GARMENT_blue_placeholder",(.025,.105,.52),.29,.35)
eyes=mat("EYES_placeholder",(.13,.16,.2))
objects=[]

def smooth(obj):
    for p in obj.data.polygons:p.use_smooth=True
    return obj

def ellipsoid(name, at, scale, material, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=at)
    ob=bpy.context.object;ob.name=name
    ob.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(material);smooth(ob)
    objects.append(ob)
    return ob

def loft(name, rings, material, n=24):
    """Rings: (center (x,y,z), radius_x, radius_y) with Z as axial direction."""
    vs=[];faces=[]
    for c,rx,ry in rings:
        for i in range(n):
            a=2*math.pi*i/n
            vs.append((c[0]+rx*math.cos(a),c[1]+ry*math.sin(a),c[2]))
    for k in range(len(rings)-1):
        for j in range(n):
            q=k*n+j;r=k*n+(j+1)%n
            faces.append((q,r,r+n,q+n))
    faces.append(tuple(reversed(tuple(range(n)))))
    faces.append(tuple((len(rings)-1)*n+i for i in range(n)))
    mesh=bpy.data.meshes.new(name+"Mesh")
    mesh.from_pydata(vs,[],faces);mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material);smooth(ob);objects.append(ob)
    return ob

def limb(name, points, radii, material, n=16):
    # Axis-independent ring loft around a polyline; suitable for the blocking stage.
    coords=[Vector(p) for p in points];vs=[];faces=[]
    for i,p in enumerate(coords):
        tangent=(coords[min(len(coords)-1,i+1)]-coords[max(0,i-1)]).normalized()
        tangent.normalize()
        guide=Vector((0,1,0))
        if abs(tangent.dot(guide))>.9:guide=Vector((1,0,0))
        u=tangent.cross(guide).normalized();v=tangent.cross(u).normalized()
        for j in range(n):
            angle=j*2*math.pi/n
            q=p+radii[i]*(math.cos(angle)*u+math.sin(angle)*v)
            vs.append(tuple(q))
    for i in range(len(points)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple((len(points)-1)*n+j for j in range(n)))
    mesh=bpy.data.meshes.new(name+"Mesh");mesh.from_pydata(vs,[],faces);mesh.update()
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
    ob.data.materials.append(material);smooth(ob);objects.append(ob)
    return ob

# Metric full-body guide: approx 1.72 m, adult character; measurements are provisional.
# Blender: Z up, negative Y = character front.
loft("BODY_torso_BLOCKOUT", [
    ((0,0,0.83),.185,.12),((0,0,0.92),.205,.135),
    ((0,.004,1.01),.19,.14),((0,.014,1.08),.147,.105),
    ((0,0,1.18),.135,.105),((0,0,1.25),.18,.125),
    ((0,0,1.33),.215,.13),((0,0,1.41),.19,.12),
    ((0,0,1.47),.125,.085),((0,0,1.49),.072,.069)
],skin)

ellipsoid("BODY_neck_BLOCKOUT",(0,0,1.50),(.067,.065,.10),skin)
ellipsoid("BODY_head_BLOCKOUT",(0,-.012,1.625),(.098,.086,.132),skin)
ellipsoid("HAIR_scalp_SEPARATE",(0,.012,1.682),(.100,.085,.07),hair)
ellipsoid("HAIR_ponytail_SEPARATE",(0,.103,1.57),(.055,.070,.19),hair)
for sign in (-1,1):
    side="L" if sign==1 else "R"
    ellipsoid("BODY_breast_"+side+"_BLOCKOUT",(sign*.115,-.113,1.285),(.10,.105,.09),skin)
    limb("BODY_arm_"+side+"_BLOCKOUT",
        [(sign*.205,0,1.438),(sign*.26,0,1.363),
         (sign*.32,-.003,1.22),(sign*.358,-.006,1.105),
         (sign*.386,-.019,.99)], [.075,.067,.056,.037,.028],skin)
    ellipsoid("BODY_hand_"+side+"_BLOCKOUT",(sign*.405,-.02,.917),(.034,.024,.092),skin)
    limb("BODY_leg_"+side+"_BLOCKOUT",
         [(sign*.107,0,.884),(sign*.122,-.004,.795),
          (sign*.126,.004,.675),(sign*.133,.014,.505),
          (sign*.143,.024,.455),(sign*.145,.018,.29),
          (sign*.146,.01,.11)],
         [.125,.132,.116,.073,.072,.050,.041],skin)
    ellipsoid("BODY_foot_"+side+"_BLOCKOUT",(sign*.146,-.080,.064),(.055,.124,.06),skin)
    # Separate fabric wedge. This is explicitly NOT joined with the torso.
    ellipsoid("GARMENT_top_cup_"+side+"_SEPARATE",(sign*.115,-.193,1.290),(.097,.04,.068),cloth)
    limb("GARMENT_top_strap_"+side+"_SEPARATE",
         [(sign*.14,-.197,1.347),(sign*.135,-.105,1.48)], [.005,.005],cloth,n=8)

# Waistband and bottom are separate mesh objects.
loft("GARMENT_bikini_bottom_SEPARATE",[
    ((0,0,.858),.174,.121),((0,0,.891),.180,.125),((0,0,.929),.188,.130)
],cloth)
limb("GARMENT_top_band_SEPARATE",[(-.18,-.135,1.243),(.18,-.135,1.243)],[.005,.005],cloth,n=8)
for sx in (-1,1):
    ellipsoid("EYES_eye_"+str(sx)+"_BLOCKOUT",(sx*.040,-.088,1.65),(.016,.008,.009),eyes,16,8)

# Geometry audit: do not claim anatomy realism or mesh continuity at this stage.
audit={"stage":"v0.1_anatomical_blockout","character":"adult_new_character_not_Robin",
       "estimated_height_m":1.76,
       "body_objects":[o.name for o in objects if o.name.startswith("BODY_")],
       "garment_objects":[o.name for o in objects if o.name.startswith("GARMENT_")],
       "fabric_fused_to_body":False,
       "production_ready":False,
       "limitations":["Anatomical blocking only","Body parts not yet welded / retopologized",
         "Face likeness, UVs, weight painting, and rigging not yet built",
         "Swimwear is placeholder geometry, not fitted final garment"]}
assert set(audit["body_objects"]).isdisjoint(audit["garment_objects"])
assert len(audit["garment_objects"])>=4
with open(os.path.join(OUT,"audit.json"),"w",encoding="utf-8") as f:json.dump(audit,f,indent=2)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,"adult_character_blockout_v01.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,"adult_character_blockout_v01.glb"),export_format="GLB")
print("ROBIN_BUILD_OK",len(objects),"objects")

# Build rerun after Blender numpy dependency fix.
