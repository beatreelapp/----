import bpy, pathlib, sys, os, json
from mathutils import Vector
addon=pathlib.Path(os.environ['MPFB_SOURCE']).resolve()
import addon_utils
repo=bpy.context.preferences.extensions.repos.get('user_default') or bpy.context.preferences.extensions.repos[0]
folder=pathlib.Path(repo.directory); folder.mkdir(parents=True,exist_ok=True)
link=folder/'mpfb'
if not link.exists(): link.symlink_to(addon,target_is_directory=True)
package='bl_ext.'+repo.module+'.mpfb'
addon_utils.enable(package,default_set=True)
from importlib import import_module
HumanService=import_module(package+'.services.humanservice').HumanService
TargetService=import_module(package+'.services.targetservice').TargetService
LocationService=import_module(package+'.services.locationservice').LocationService
AssetService=import_module(package+'.services.assetservice').AssetService
import zipfile
with zipfile.ZipFile(os.environ['ROBIN_ASSET_PACK']) as zf: zf.extractall(LocationService.get_user_data())
AssetService.invalidate_pack_metadata_cache()
if not AssetService.system_assets_pack_is_installed(): raise RuntimeError('MakeHuman system assets pack was not installed')
print('ROBIN: system assets pack installed in',LocationService.get_user_data())
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
macro=TargetService.get_default_macro_info_dict()
plan = json.loads(pathlib.Path(os.environ['ROBIN_PLAN']).read_text())
controls = ('femininity','age','muscle','weight','proportions','cupsize','firmness','distance','vertical','waist','hip','buttocks','thigh','calf')
if set(plan) != set(controls) or any(type(v) not in (int,float) or not 0 <= v <= 1 for v in plan.values()):
    raise ValueError('Expected all normalized MPFB controls')
macro.update({k: plan[k] for k in ('age','muscle','weight','proportions','cupsize','firmness')})
macro['gender'] = 1 - plan['femininity']
body=HumanService.create_human(macro_detail_dict=macro)
targets = {
    'distance': ('breast/breast-dist','decr','incr'), 'vertical': ('breast/breast-trans','down','up'),
    'waist': ('torso/measure-waist-circ','decr','incr'), 'hip': ('hip/hip-scale-horiz','decr','incr'),
    'buttocks': ('buttocks/buttocks-volume','decr','incr'), 'thigh': ('legs/measure-thigh-circ','decr','incr'),
    'calf': ('legs/measure-calf-circ','decr','incr')}
for key, (stem, neg, pos) in targets.items():
    signed = 2 * plan[key] - 1
    if signed:
        path = addon/'data'/'targets'/(stem+'-'+(pos if signed > 0 else neg)+'.target.gz')
        TargetService.load_target(body,str(path),weight=abs(signed))
bpy.context.view_layer.update()
rig=HumanService.add_builtin_rig(body,'default',import_weights=True)
if not rig or not body.find_armature(): raise RuntimeError('Missing weighted rig')
eyes_clo=sorted(AssetService.list_mhclo_assets('eyes'),key=lambda f:('high-poly' not in str(f),str(f)))
if not eyes_clo: raise RuntimeError('No eyes asset in the system assets pack')
eye_mats=[f for f in AssetService.list_mhmat_assets('eyes') if f.stem=='green']
uuid=next((l.split(None,1)[1].strip() for l in open(eyes_clo[0],encoding='utf-8',errors='ignore') if l.startswith('uuid ')),None)
alt={uuid:eye_mats[0].name} if uuid and eye_mats else None
eyes=HumanService.add_mhclo_asset(str(eyes_clo[0]),body,asset_type='Eyes',subdiv_levels=0,material_type='MAKESKIN',alternative_materials=alt)
if not eyes or not any(m.type=='ARMATURE' and m.object==rig for m in eyes.modifiers) or not eyes.vertex_groups: raise RuntimeError('Eyes are not attached to the rig')
print('ROBIN: eyes',eyes_clo[0],'material',eye_mats[0] if eye_mats else 'default','groups',[g.name for g in eyes.vertex_groups])
skins=sorted(AssetService.list_mhmat_assets('skins'),key=str)
print('ROBIN: skins available',[f.stem for f in skins])
def skin_rank(f):
    n=str(f).lower()
    return (not ('female' in n and 'caucasian' in n), 'young' not in n, 'female2' not in n, 'special' in n, n)
if not skins: raise RuntimeError('No skins in the system assets pack')
skin=sorted(skins,key=skin_rank)[0]
HumanService.set_character_skin(str(skin),body,skin_type='ENHANCED_SSS')
if not body.material_slots or not body.material_slots[0].material: raise RuntimeError('Skin material was not applied')
skin_mat = body.material_slots[0].material
n_tex = 0
if skin_mat and skin_mat.use_nodes:
    srgb_nodes = [n for n in skin_mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and getattr(n.image.colorspace_settings, 'name', '') == 'sRGB']
    if srgb_nodes:
        for n in srgb_nodes:
            out_col = n.outputs.get('Color') or n.outputs[0]
            targets = [l.to_socket for l in skin_mat.node_tree.links if l.from_socket == out_col]
            mix = skin_mat.node_tree.nodes.new('ShaderNodeMixRGB')
            mix.blend_type = 'MULTIPLY'
            mix.inputs['Fac'].default_value = 0.35
            mix.inputs['Color2'].default_value = (1.0, 0.78, 0.62, 1.0)
            skin_mat.node_tree.links.new(out_col, mix.inputs['Color1'])
            for tgt in targets:
                skin_mat.node_tree.links.new(mix.outputs['Color'], tgt)
            n_tex += 1
    else:
        tint = (1.0, 0.78, 0.62, 1.0)
        for n in skin_mat.node_tree.nodes:
            for inp in n.inputs:
                if inp.name in ('Base Color', 'SkinColor') and hasattr(inp, 'default_value'):
                    v = inp.default_value
                    inp.default_value = (v[0]*tint[0], v[1]*tint[1], v[2]*tint[2], v[3] if len(v)>3 else 1.0)
print(f'ROBIN: warm tint applied to {n_tex} textures')
print('ROBIN: skin',skin)
body.name='Robin | MPFB body'
out=pathlib.Path(os.environ.get('ROBIN_OUT','build/robin-start')).resolve()
out.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.render.engine='BLENDER_WORKBENCH'
scene.display.shading.light='STUDIO'
scene.display.shading.show_shadows=True
scene.render.resolution_x=540
scene.render.resolution_y=800
scene.render.resolution_percentage=100
bpy.context.view_layer.update()
ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
pts=[ev.matrix_world@v.co for v in ev.data.vertices]
lo,hi=[Vector([fn(p[i] for p in pts) for i in range(3)]) for fn in (min,max)]
center=(hi+lo)*0.5
bpy.ops.object.camera_add()
cam=bpy.context.object
scene.camera=cam
cam.data.type='ORTHO'
cam.data.ortho_scale=max(hi.z-lo.z,(hi.x-lo.x)*800/540)*1.1
for name,direction in [('front',(0,-1,0)),('side',(1,0,0)),('back',(0,1,0))]:
    cam.location=center+Vector(direction)*4
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
head_lo=hi.z-(hi.z-lo.z)*0.14
cam.data.ortho_scale=(hi.z-head_lo)*1.1
cam.location=Vector((center.x,center.y,(hi.z+head_lo)/2))+Vector((0,-4,0))
cam.rotation_euler=(Vector((center.x,center.y,(hi.z+head_lo)/2))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=scene.render.resolution_y=800
scene.display.shading.color_type='TEXTURE'
scene.render.filepath=str(out/'face.png')
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Robin_MPF​​B_Base.blend'.replace('\u200b','')),compress=True)
from math import radians
from mathutils import Matrix
def turn(names,axis,deg):
    for n in names:
        pb=rig.pose.bones[n]; h=pb.head.copy()
        pb.matrix=Matrix.Translation(h)@Matrix.Rotation(radians(deg),4,axis)@Matrix.Translation(-h)@pb.matrix
        bpy.context.view_layer.update()
def rest():
    for pb in rig.pose.bones: pb.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
motion_tests={'face_look':[(('eye.L','eye.R'),'Z',25)],
    'face_blink':[(('orbicularis03.L','orbicularis03.R'),'X',35),(('orbicularis04.L','orbicularis04.R'),'X',-10)],
    'face_jaw':[(('jaw',),'X',15)]}
for test_name,moves in motion_tests.items():
    rest()
    for names,axis,deg in moves: turn(names,axis,deg)
    scene.render.filepath=str(out/(test_name+'.png'))
    bpy.ops.render.render(write_still=True)
rest()
print('ROBIN: motion test renders done (saved .blend stays in rest pose)')
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=16
scene.render.threads_mode='AUTO'
scene.render.resolution_x=scene.render.resolution_y=600
scene.cycles.use_denoising=True
world=scene.world or bpy.data.worlds.new('World'); scene.world=world; world.use_nodes=True
bg=world.node_tree.nodes.get('Background'); bg.inputs[0].default_value=(0.55,0.55,0.58,1); bg.inputs[1].default_value=0.45
bpy.ops.object.light_add(type='AREA',location=(center.x-1.2,center.y-2.5,hi.z+0.3)); key=bpy.context.object
key.data.energy=350; key.data.size=2.5; key.rotation_euler=(center-key.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(out/'face_skin.png'); bpy.ops.render.render(write_still=True)
cam.data.ortho_scale=max(hi.z-lo.z,(hi.x-lo.x)*800/540)*1.1
cam.location=center+Vector((0,-4,0)); cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=540; scene.render.resolution_y=800
scene.render.filepath=str(out/'front_skin.png'); bpy.ops.render.render(write_still=True)
print('ROBIN: skin renders done')
(out/'metrics.json').write_text(json.dumps({'requested_controls':plan,'mpfb_gender':macro['gender'],'visible_body_bounds_cm':[round(v*100,2) for v in hi-lo],'bones':len(rig.data.bones),'mesh':body.name},indent=2))
