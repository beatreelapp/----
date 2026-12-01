# local try-on: open Robin (robin_base.blend), cut the halter dress, let it fall as real cloth, render quick views
import sys, math, time, numpy as np; sys.path.insert(0,'/home/claude/halter'); sys.path.insert(0,'/home/claude/----/team')
import bpy, halter, garment_dress as g
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/tmp/b125/face_tune/125/E/robin_base.blend')
body=bpy.data.objects['Human']; rig=bpy.data.objects['Human.rig']
for o in bpy.data.objects:
    if o.type=='MESH' and o is not body: o.hide_render=True
M=g.measure(body,rig); P=M['P']
arms=np.array([d.startswith(('upperarm','lowerarm','wrist','finger','metacarpal')) for d in M['dom']])
core=M['skin']&~arms
neck=rig.pose.bones.get('neck01'); neck_z=float((rig.matrix_world@neck.head).z)+0.02
center=(0.0,-0.09504,0.79554)
import json
import fillfield as _ff
_FP,_Ff,_Fkd=_ff.load('/home/claude/dresspaint/body.json','/home/claude/handoff/fabric_runs.txt')
from scipy.spatial import cKDTree
_bj=json.load(open('/home/claude/dresspaint/body.json')); _q=np.array(_bj['pos']); _pp=np.c_[_q[:,0],_q[:,2],-_q[:,1]]
_on=np.zeros(len(_pp),bool)
for _r in open('/home/claude/handoff/fabric_runs.txt').read().strip().split(','):
    _a,_b=map(int,_r.split('-')); _on[_a:_b+1]=True
_kd=cKDTree(_pp)
def fill_keep(Vw):
    pp=np.c_[Vw[:,0]*1000,(Vw[:,2]-center[2])*1000,-(Vw[:,1]-center[1])*1000]
    _,i=_kd.query(pp,k=3); return _on[i].sum(1)>=2
V,F,info=halter.build(P,core,center,apex=np.array(M['apex']),neck_z=neck_z+0.02,hem_z=0.25,ease=0.002,drape_to=0.7955+0.232,field=lambda Vw: _ff.sample(Vw,center,_FP,_Ff,_Fkd))
V,ne=halter.smooth_edges(V,F); info['edge_verts']=ne
me=bpy.data.meshes.new('Robin | halter dress'); me.from_pydata([tuple(p) for p in V],[],[tuple(f) for f in F]); me.update()
for p in me.polygons: p.use_smooth=True
ob=bpy.data.objects.new('Robin | halter dress',me); bpy.context.scene.collection.objects.link(ob)
# ---- skin bodice above the glue line (from her skin, cut on his fabric area); tube only below ----
import skinpiece, bmesh as _bm
SEAM=240.0
_bmT=_bm.new(); _bmT.from_mesh(ob.data); _bmT.verts.ensure_lookup_table()
_del=[v for v in _bmT.verts if (v.co.z-center[2])*1000>SEAM+4]; _bm.ops.delete(_bmT,geom=_del,context='VERTS')
_tube_top=[v.index for v in _bmT.verts if v.is_boundary and (v.co.z-center[2])*1000>SEAM-12]
_ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get()); _me=_ev.to_mesh(); _mw=body.matrix_world
_SV=np.array([(_mw@v.co)[:] for v in _me.vertices]); _SN=np.array([(_mw.to_3x3()@v.normal).normalized()[:] for v in _me.vertices])
_ST=[]
for p_ in _me.polygons:
    vs=list(p_.vertices)
    for k in range(1,len(vs)-1): _ST.append([vs[0],vs[k],vs[k+1]])
_body_mask=np.array([any(g.group==body.vertex_groups['body'].index and g.weight>0.5 for g in v.groups) for v in _me.vertices]) if 'body' in body.vertex_groups else np.ones(len(_SV),bool)
_ST=[t for t in _ST if _body_mask[t].all()]
_fs=_ff.sample(_SV,center,_FP,_Ff,_Fkd); _syp=(_SV[:,2]-center[2])*1000
_fs=np.where(_syp>560,np.minimum(_fs,566-_syp),_fs)
BV,BF=skinpiece.build(_SV,_ST,_SN,_fs,_syp,seam=SEAM)
_body_eval_free=_ev.to_mesh_clear()
_bmT.verts.ensure_lookup_table(); _n0=len(_bmT.verts)
_nv=[_bmT.verts.new(tuple(p)) for p in BV]; _bmT.verts.ensure_lookup_table()
for f in BF:
    try: _bmT.faces.new([_nv[i] for i in f])
    except ValueError: pass
# sew the bodice to the skirt: springs between the two edges (Blender cloth sewing)
_bmT.verts.ensure_lookup_table()
_bot=[v for v in _nv if v.is_boundary and abs((v.co.z-center[2])*1000-SEAM)<1.5]
_top=[_bmT.verts[i] for i in _tube_top]
if _top:
    _TP=np.array([v.co[:] for v in _top]); 
    for v in _bot:
        j=int(np.argmin(np.linalg.norm(_TP-np.array(v.co[:]),axis=1)))
        if np.linalg.norm(_TP[j]-np.array(v.co[:]))<0.06:
            try: _bmT.edges.new((v,_top[j]))
            except ValueError: pass
info['bodice_verts']=len(BV); info['sewn']=len(_bot)
_bmT.to_mesh(ob.data); _bmT.free(); ob.data.update()
V=np.array([v.co[:] for v in ob.data.vertices])
yp=(V[:,2]-center[2])*1000
dg0=bpy.context.evaluated_depsgraph_get(); pm=bpy.data.meshes.new_from_object(body.evaluated_get(dg0))
proxy=bpy.data.objects.new('soft cup proxy',pm); proxy.matrix_world=body.matrix_world.copy(); bpy.context.scene.collection.objects.link(proxy); proxy.hide_render=True
_mw=np.array(body.matrix_world); PP=np.array([v.co[:] for v in pm.vertices])@_mw[:3,:3].T+_mw[:3,3]
_ap=np.array(M['apex']); nip=proxy.vertex_groups.new(name='nip')
for sx in (1,-1):
    a_=_ap.copy(); a_[0]=abs(a_[0])*sx; dd=np.linalg.norm(PP-a_,axis=1)
    for i in np.nonzero(dd<0.04)[0]: nip.add([int(i)],float(halter.smooth01((0.04-dd[i])/0.02)),'REPLACE')
_sm=proxy.modifiers.new('smooth','SMOOTH'); _sm.factor=1.0; _sm.iterations=30; _sm.vertex_group='nip'
_e=proxy.evaluated_get(bpy.context.evaluated_depsgraph_get()); _pm2=bpy.data.meshes.new_from_object(_e); proxy.modifiers.remove(_sm); proxy.data=_pm2
# the smoothing pulls the nipple in: lift the smoothed patch out again so it covers the nipple like a cup (a dome over it, never under it)
_PS=np.array([v.co[:] for v in _pm2.vertices]); _N=np.array([v.normal[:] for v in _pm2.vertices]); _P0=np.array([v.co[:] for v in pm.vertices])
_w=np.zeros(len(_PS))
for sx in (1,-1):
    a_=_ap.copy(); a_[0]=abs(a_[0])*sx; dd=np.linalg.norm(PP-a_,axis=1); _w=np.maximum(_w,np.where(dd<0.04,halter.smooth01((0.04-dd)/0.02),0))
_D=_P0-_PS; _core=_w>0.85
if np.einsum('ij,ij->i',_N[_core],_D[_core]).mean()<0: _N=-_N        # normals point out of her body
_h=np.einsum('ij,ij->i',_D,_N); _lift=float(np.max(np.where(_core,_h,0)))+0.0015
for v in _pm2.vertices:
    if _w[v.index]>0: v.co=Vector(_PS[v.index]+_N[v.index]*_lift*float(_w[v.index]))
_pm2.update(); info_cup=round(_lift*1000,1)
# glue the bust and the strap onto her skin (shrinkwrap, 2.5 mm off the skin), fading out under the bust
apx=np.array(M['apex']); apex_yp=(apx[2]-center[2])*1000
_ax=np.abs(V[:,0])*1000; _ao=halter.interp_curve(halter.ARM_OUTER,yp); _ao=np.where(np.isnan(_ao),halter.ARM_OUTER[0][0],_ao)
w=np.where(V[:,1]<info['yc'], halter.smooth01((yp-(apex_yp-30))/35)*halter.smooth01((_ao-_ax)/15), 0.0)   # only inside the strap, never the side under the arm
_vi=halter.interp_curve(halter.V_INNER,yp); _ao2=halter.interp_curve(halter.ARM_OUTER,yp)
_strap=(yp>330)&(_ax>=np.nan_to_num(_vi,nan=1e9)-3)&(_ax<=np.nan_to_num(_ao2,nan=-1)+3)
w=np.maximum(w,_strap.astype(float))          # the whole strap lies on her skin, also where it wraps behind the neck
cg=ob.vertex_groups.new(name='conform')
for i in np.nonzero(w>0.001)[0]: cg.add([int(i)],float(w[i]),'REPLACE')
sw=ob.modifiers.new('wrap','SHRINKWRAP'); sw.target=proxy; sw.wrap_method='NEAREST_SURFACEPOINT'; sw.wrap_mode='OUTSIDE_SURFACE'; sw.offset=0.0025; sw.vertex_group='conform'
_ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); _m=bpy.data.meshes.new_from_object(_ev); ob.modifiers.remove(sw); _o=ob.data; ob.data=_m; bpy.data.meshes.remove(_o)
V=np.array([v.co[:] for v in ob.data.vertices]); info['glued']=int((w>0.5).sum())
ax_=np.abs(V[:,0])*1000; frn=V[:,1]<info['yc']
vin=halter.interp_curve(halter.V_INNER,yp); aout=halter.interp_curve(halter.ARM_OUTER,yp)
tape=frn&(yp>262)&(yp<520)&(np.abs(ax_-np.nan_to_num(vin,nan=-999))<16)          # invisible tape along the plunge edge (as in real plunge dresses)
tape|=frn&(yp>335)&(yp<520)&(np.abs(ax_-np.nan_to_num(aout,nan=-999))<12)       # and along the strap's outer edge over the bust
tape&=(yp<480); info['taped']=int(tape.sum())
pin=ob.vertex_groups.new(name='pin'); pin.add([int(i) for i in np.nonzero(yp>545)[0]],1.0,'REPLACE'); pin.add([int(i) for i in np.nonzero(tape&(yp<=545))[0]],0.45,'REPLACE')
stg=ob.vertex_groups.new(name='stiff'); _st=frn&(yp>225); stg.add([int(i) for i in np.nonzero(_st)[0]],1.0,'REPLACE')
shg=ob.vertex_groups.new(name='shorten'); _sh=frn&(yp>480)&(yp<=545); shg.add([int(i) for i in np.nonzero(_sh)[0]],1.0,'REPLACE'); info['shorten_verts']=int(_sh.sum())
col=proxy.modifiers.new('Robin collision','COLLISION'); proxy.collision.thickness_outer=0.003; proxy.collision.cloth_friction=5.0
cl=ob.modifiers.new('cloth','CLOTH'); st=cl.settings; st.use_sewing_springs=True; st.sewing_force_max=5.0
st.quality=12; st.mass=0.09; st.tension_stiffness=40; st.compression_stiffness=40; st.shear_stiffness=15; st.bending_stiffness=0.05
st.air_damping=2.0; st.vertex_group_shrink='shorten'; st.vertex_group_bending='stiff'; st.bending_stiffness_max=1.5; st.shrink_min=0.0; st.shrink_max=0.08; st.vertex_group_mass='pin'
cl.collision_settings.distance_min=0.003; cl.collision_settings.use_self_collision=False
sc=bpy.context.scene; FR=int(sys.argv[-1]) if sys.argv[-1].isdigit() else 40
sc.frame_start=1; sc.frame_end=FR; cl.point_cache.frame_start=1; cl.point_cache.frame_end=FR
t0=time.time()
for f in range(1,FR+1): sc.frame_set(f)
info['sim_s']=round(time.time()-t0,1)
dg=bpy.context.evaluated_depsgraph_get(); ev=ob.evaluated_get(dg); nm=bpy.data.meshes.new_from_object(ev)
ob.modifiers.remove(cl); old=ob.data; ob.data=nm; bpy.data.meshes.remove(old); proxy.modifiers.remove(col)
import bmesh
bm=bmesh.new(); bm.from_mesh(ob.data); cut=[v for v in bm.verts if v.co.z<0.296]
bmesh.ops.delete(bm,geom=cut,context='VERTS'); bm.to_mesh(ob.data); bm.free(); info['hem_cut']=len(cut)
Q=np.array([v.co[:] for v in ob.data.vertices]); info['lowest_z']=round(float(Q[:,2].min()),3)
for p in ob.data.polygons: p.use_smooth=True
so=ob.modifiers.new('t','SOLIDIFY'); so.thickness=0.0012; so.offset=1.0; ss=ob.modifiers.new('s','SUBSURF'); ss.levels=1; ss.render_levels=1
ob.data.materials.append(g.heather_material())
info['cup_lift_mm']=info_cup; print('INFO',info)
bpy.ops.wm.save_as_mainfile(filepath='/tmp/halter_try.blend',compress=True)
for o in [o for o in bpy.data.objects if o.type=='LIGHT']: bpy.data.objects.remove(o)
for nm_,rot,en in (('key',(0.9,0,0.5),3.5),('fill',(1.1,0,-0.9),1.5),('rim',(1.2,0,3.0),2.5)):
    L=bpy.data.objects.new(nm_,bpy.data.lights.new(nm_,'SUN')); L.data.energy=en; L.rotation_euler=rot; sc.collection.objects.link(L)
if not sc.world: sc.world=bpy.data.worlds.new('w')
sc.world.use_nodes=True; sc.world.node_tree.nodes['Background'].inputs[0].default_value=(0.18,0.18,0.19,1); sc.world.node_tree.nodes['Background'].inputs[1].default_value=1.0
skin=bpy.data.materials.new('preview skin'); skin.use_nodes=True; bs=skin.node_tree.nodes['Principled BSDF']; bs.inputs['Base Color'].default_value=(0.80,0.55,0.42,1); bs.inputs['Roughness'].default_value=0.5
body.data.materials.clear(); body.data.materials.append(skin)
sc.render.engine='CYCLES'; sc.cycles.samples=12; sc.cycles.use_denoising=True; sc.render.resolution_x=360; sc.render.resolution_y=640
cam=sc.camera or bpy.data.objects.new('cam',bpy.data.cameras.new('cam'))
if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
sc.camera=cam; cam.data.type='ORTHO'; cam.data.ortho_scale=1.25
ce=Vector((0,-0.07,0.90))
for nm_,d in (('f',(0,-1,0)),('q',(0.7071,-0.7071,0)),('s',(1,0,0)),('b',(0,1,0))):
    cam.location=ce+Vector(d)*3; cam.rotation_euler=(ce-cam.location).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=f'/tmp/hl_{nm_}.png'; bpy.ops.render.render(write_still=True)
