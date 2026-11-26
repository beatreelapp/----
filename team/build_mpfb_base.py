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
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
macro=TargetService.get_default_macro_info_dict()
macro.update(gender=0.0,age=0.5)
body=HumanService.create_human(macro_detail_dict=macro)
rig=HumanService.add_builtin_rig(body,'default',import_weights=True)
if not rig or not body.find_armature(): raise RuntimeError('Missing weighted rig')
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
for name,direction in [('front',(0,-1,0)),('side',(1,0,0))]:
    cam.location=center+Vector(direction)*4
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Robin_MPFB_Base.blend'),compress=True)
(out/'metrics.json').write_text(json.dumps({'visible_body_bounds_cm':[round(v*100,2) for v in hi-lo],'bones':len(rig.data.bones),'mesh':body.name},indent=2))
