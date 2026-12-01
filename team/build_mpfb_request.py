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
# MakeHuman's hair editor pack (CC0): artist-made geometry-nodes hair for this base mesh
hp_zip=os.environ.get('ROBIN_HAIR_PACK')
if hp_zip and os.path.isfile(hp_zip) and os.path.getsize(hp_zip)>1000:
    with zipfile.ZipFile(hp_zip) as zf:
        names=zf.namelist(); zf.extractall(LocationService.get_user_data())
    print('ROBIN: hair pack files',[n for n in names if n.endswith('.blend')])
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
FACE_DIRS=('nose','eyes','mouth','chin','cheek','head','neck','ears','eyebrows','forehead','stomach','torso')
PAIRS=(('decr','incr'),('down','up'),('in','out'),('backward','forward'),('concave','convex'),('compress','uncompress'))
def face_target(name,value):
    if not isinstance(value,(int,float)) or not -1<=value<=1: raise ValueError('Face value out of -1..1: '+name)
    for d in FACE_DIRS:
        base=addon/'data'/'targets'/d
        single=base/(name+'.target.gz')
        if single.is_file():
            if value<0: raise ValueError(name+' only accepts 0..1')
            return [(single,value)]
        for neg,pos in PAIRS:
            a,b=base/(name+'-'+neg+'.target.gz'),base/(name+'-'+pos+'.target.gz')
            if a.is_file() and b.is_file(): return [(b if value>0 else a,abs(value))]
    if not name.startswith(('l-','r-')):
        both=[face_target(side+name,value) for side in ('l-','r-')]
        if all(both): return both[0]+both[1]
    return None
# Robin's chosen face (approved 28 Nov 2026, face tune run 30 variant 1): head L (natural female skull, ~18.4 x 14 cm,
# cephalic index 76), mouth set back behind the E-line (mouth-trans-backward 0.4), no chin fit. Torso depth 0.1 + light belly 0.1 (run 31 variant 4) so the torso matches chest and hips. Variants go on top.
# 29 Nov 2026: chin/jaw E approved (run 69): narrow jaw and chin, clean straight jawline, neck locked.
DEFAULT_FACE={'nose-width1': -0.3, 'nose-width2': -0.25, 'nose-point-width': -0.5, 'nose-flaring': -0.35, 'nose-hump': 0.2, 'nose-greek': -0.3, 'head-age': 0.6, 'chin-height': -0.25, 'chin-prominent': 0.25, 'mouth-upperlip-volume': 0.25, 'mouth-lowerlip-volume': 0.4, 'eye-height2': -0.3, 'eye-corner2': 0.3, 'cheek-bones': 0.25, 'chin-width': -1, 'head-oval': 0.6, 'head-scale-horiz': -0.25, 'head-back-scale-depth': 0.1, 'forehead-scale-vert': -0.3, 'neck-scale-horiz': -0.3, 'neck-double': -0.5, 'head-fat': -0.45, 'chin-bones': -1, 'chin-jaw-drop': -0.2, 'nose-nostrils-width': -0.3, 'nose-width3': -0.3, 'nose-point': 0.2, 'nose-scale-vert': 0.1, 'mouth-cupidsbow': 0.6, 'mouth-upperlip-height': 0.15, 'mouth-lowerlip-height': 0.25, 'mouth-scale-horiz': -0.15, 'mouth-philtrum-volume': 0.3, 'cheek-volume': -0.45, 'mouth-trans-backward': 0.4, 'torso-scale-depth': 0.1, 'stomach-pregnant': 0.1, 'skin-tone': 1.0, 'skin-gloss': 0.6, 'skin-makeup': 1.0, 'neck-lock': 1.0}
face_plan={**DEFAULT_FACE,**json.loads(os.environ.get('ROBIN_FACE') or '{}')}
head_fit_strength=float(face_plan.pop('head-fit',0) or 0)
# Skin look controls (0..1): skin-tone switches to the measured reference tone #D6A590, skin-gloss adds sheen, skin-freckles adds freckles.
skin_look={k:float(face_plan.pop(k,0) or 0) for k in ('skin-tone','skin-gloss','skin-freckles','skin-makeup')}
if any(not 0<=v<=1 for v in skin_look.values()): raise ValueError('skin controls must be 0..1')
chin_fit_strength=float(face_plan.pop('chin-fit',0) or 0)
# Brows (28 Nov 2026): brows 0..1 = hair density (0 = none); brow-shade -1..1 = lighter/darker than #98604F.
brow_look={k:float(face_plan.pop(k,0) or 0) for k in ('brows','brow-shade','lashes','lash-guide','lid-thick','blink-search','lash-fix','eyeliner','blink-shape','hair','hair-len','hair-guide','hair-long','hair-melanin','hair-red','brow-red','hair-pack','hairline-cm','hair-style','head-export','dress','torso-export','glb','skirt-drop','save-base','save-full')}
if not (0<=head_fit_strength<=1 and 0<=chin_fit_strength<=1): raise ValueError('head-fit and chin-fit must be 0..1')
# Neck lock: chin/jaw targets also move the top of the neck (that broke the neck once). With neck-lock=1 every
# chin-* target is faded out under the chin (base-mesh height, 100% above the chin bottom, 0% 3.5 cm lower).
neck_lock=float(face_plan.pop('neck-lock',0) or 0)
def _neck_mask():
    ys=[]
    for line in open(addon/'data'/'3dobjs'/'base.obj'):
        if line.startswith('v '): ys.append(float(line.split()[2]))
    ys=np.array(ys)[:len(body.data.vertices)]
    lo=6.2-0.35*max(neck_lock,1.0)                                   # neck-lock>1 = longer, softer fade
    t=np.clip((ys-lo)/(6.2-lo),0,1); return t*t*(3-2*t)
neck_info={'lock':neck_lock,'masked':[]}
for name,value in face_plan.items():
    found=face_target(name,value)
    if not found: raise ValueError('Unknown face control: '+name)
    for path,w in found:
        if w:
            key=TargetService.load_target(body,str(path),weight=w)
            if neck_lock and name.startswith('chin-'):
                import numpy as np
                basis=body.data.shape_keys.reference_key; n=len(body.data.vertices)
                a=np.empty(n*3); b=np.empty(n*3); key.data.foreach_get('co',a); basis.data.foreach_get('co',b)
                m=np.repeat(_neck_mask(),3); key.data.foreach_set('co',b+(a-b)*m); body.data.update()
                neck_info['masked'].append(key.name)
    print('ROBIN: face',name,value,[p.name for p,_ in found])
def head_fit(strength,mode='head'):
    """Shape key that moves skull, chin/jaw and neck towards the outlines in refs/head_fit/contours.json.
    The front of the face (brow to lower lip) keeps its profile; widths change mostly at the sides."""
    import numpy as np
    ref=json.loads(pathlib.Path('refs/head_fit/contours.json').read_text())
    me=body.data; n=len(me.vertices); keys=me.shape_keys
    def arr(block):
        a=np.empty(n*3); block.data.foreach_get('co',a); return a.reshape(n,3)
    basis=arr(keys.reference_key); mix=basis.copy()
    for kb in keys.key_blocks:
        if kb==keys.reference_key or kb.mute or kb.value==0: continue
        mix+=(arr(kb)-arr(kb.relative_key))*kb.value
    M=np.array(body.matrix_world); R=M[:3,:3]; T=M[:3,3]
    W=mix@R.T+T
    gid={g.name:g.index for g in body.vertex_groups}
    member=lambda name:np.array([any(g.group==gid[name] for g in v.groups) for v in me.vertices])
    is_body=member('body')
    eye=(W[member('joint-l-eye')].mean(0)+W[member('joint-r-eye')].mean(0))/2
    top=W[is_body,2].max()
    out={}
    disp=np.zeros((n,3))
    side,front=ref['side'],ref['front']
    s_side=(top-eye[2])/(side['eye_y']-side['top_y']); s_front=(top-eye[2])/(front['eye_y']-front['top_y'])
    z_low=eye[2]-(380-side['eye_y'])*s_side
    step=0.002
    zb=np.floor((W[:,2]-z_low)/step).astype(int)
    body_head=is_body&(W[:,2]>z_low)
    nb=int((top-z_low)/step)+2
    fy0=np.full(nb,np.nan); by0=fy0.copy(); hw0=fy0.copy(); cx0=fy0.copy()
    for b in range(nb):
        sel=body_head&(zb==b)
        if sel.sum()<4: continue
        ys=W[sel,1]; xs=W[sel,0]
        fy0[b],by0[b]=ys.min(),ys.max(); hw0[b]=(xs.max()-xs.min())/2; cx0[b]=(xs.max()+xs.min())/2
    fy1=np.full(nb,np.nan); by1=fy1.copy(); hw1=fy1.copy()
    for b in range(nb):
        z=z_low+(b+0.5)*step
        rs=str(int(round(side['eye_y']+(eye[2]-z)/s_side))); rf=str(int(round(front['eye_y']+(eye[2]-z)/s_front)))
        if rs in side['rows']:
            x0,x1=side['rows'][rs]
            fy1[b]=eye[1]-(x1-side['eye_x'])*s_side; by1[b]=eye[1]-(x0-side['eye_x'])*s_side
        if rf in front['rows']:
            x0,x1=front['rows'][rf]; hw1[b]=(x1-x0)/2*s_front
    def smooth(a,k=7):
        o=a.copy()
        for b in range(len(a)):
            w=a[max(0,b-k//2):b+k//2+1]; w=w[~np.isnan(w)]
            o[b]=w.mean() if len(w) else np.nan
        return o
    dback=smooth(by1-by0,11); dfront=smooth(fy1-fy0,11); kw=smooth(hw1/hw0,11)
    zc=z_low+(np.arange(nb)+0.5)*step
    ok=lambda a:~np.isnan(a)
    I=lambda zz,a:float(np.interp(zz,zc[ok(a)],a[ok(a)])) if ok(a).any() else 0.0
    face=lambda zz:eye[2]-0.078<zz<eye[2]+0.015
    wfront=lambda zz:0.0 if face(zz) else (min(max((eye[2]-0.078-zz)/0.012,0),1) if zz<=eye[2]-0.078 else 1.0)
    # Smooth lattice cage around the head: coarse control points cannot tear the surface.
    hv=W[body_head]
    lo_b=hv.min(0)-0.03; hi_b=hv.max(0)+0.03; lo_b[2]=z_low-0.02; size=hi_b-lo_b; ctr=(hi_b+lo_b)/2
    lat=bpy.data.lattices.new('robin_head_fit_lattice')
    lat.points_u,lat.points_v,lat.points_w=(5,7,12) if mode=='head' else (5,9,22)
    for ax in ('u','v','w'): setattr(lat,'interpolation_type_'+ax,'KEY_BSPLINE')
    lob=bpy.data.objects.new('robin_head_fit_lattice',lat); bpy.context.scene.collection.objects.link(lob)
    pco=np.array([p.co for p in lat.points]); pmin=pco.min(0); pmax=pco.max(0); prange=np.where(pmax-pmin>1e-6,pmax-pmin,1.0); pmid=(pmax+pmin)/2
    unit=size/prange   # metres per lattice unit, from the points' real extents
    lob.location=(ctr-pmid*unit).tolist(); lob.scale=unit.tolist()
    moves=[]
    for pt in lat.points:
        c=np.array(pt.co); pw=ctr+(c-pmid)*unit; zz=pw[2]
        f=I(zz,fy0); bk=I(zz,by0); hw=max(I(zz,hw0),1e-3); cx=I(zz,cx0)
        t=min(max((pw[1]-f)/max(bk-f,1e-3),0),1)
        if mode=='chin':
            # Chin, jaw and neck only: skull, nose, lips and front widths stay.
            # Front only (chin and jaw line). The back of the neck is never moved: moving it made a hump.
            # Long, smooth ramps so nothing steps: in below the lower lip, out again down the neck.
            wf=min(max((eye[2]-0.078-zz)/0.02,0),1)*min(max((zz-(eye[2]-0.17))/0.03,0),1)
            dy=I(zz,dfront)*wf*(1-t)**1.5; dx=0.0
            # Chin-neck angle: lift and tuck the soft tissue under the chin (front half only).
            chin_z=eye[2]-0.1045
            if t<0.6 and chin_z-0.035<zz<chin_z+0.01:
                bell=1-abs(zz-(chin_z-0.012))/0.023
                dz=0.014*max(bell,0)*(1-t/0.6)
            else: dz=0.0
        else:
            dy=I(zz,dback)*t*t+I(zz,dfront)*wfront(zz)*(1-t)**2
            r=min(abs(pw[0]-cx)/hw,1)
            dx=(pw[0]-cx)*(I(zz,kw)-1)*r*r
        d=np.array([dx,dy,dz if mode=='chin' else 0.0])*strength*min(max((zz-z_low)/0.03,0),1)
        L=np.linalg.norm(d); cap=0.03
        if L>cap: d*=cap/L
        moves.append(L)
        pt.co_deform=(c+d/unit).tolist()
    print('ROBIN: fit',mode,'lattice max move cm',round(max(moves)*100,2),'targets', int(np.sum(~np.isnan(dback))),int(np.sum(~np.isnan(dfront))))
    shown={m.name:m.show_viewport for m in body.modifiers}
    for m in body.modifiers: m.show_viewport=False
    def evaluated():
        bpy.context.view_layer.update()
        e=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        a=np.empty(len(e.vertices)*3); e.vertices.foreach_get('co',a)
        body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear(); return a.reshape(-1,3)
    before=evaluated()
    mod=body.modifiers.new('robin_head_fit','LATTICE'); mod.object=lob
    lob.data.update_tag() if hasattr(lob.data,'update_tag') else None; body.update_tag()
    after=evaluated()
    print('ROBIN: fit',mode,'evaluated max move cm',round(float(np.linalg.norm(after-before,axis=1).max())*100,3))
    body.modifiers.remove(mod); bpy.data.objects.remove(lob); bpy.data.lattices.remove(lat)
    for m in body.modifiers: m.show_viewport=shown.get(m.name,m.show_viewport)
    if before.shape!=(n,3): raise RuntimeError('head fit: unexpected evaluated vertex count')
    local=after-before
    disp=local@R.T
    key=body.shape_key_add(name='robin_'+mode+'_fit',from_mix=False)
    key.data.foreach_set('co',(basis+local).ravel()); key.value=1.0
    return {'mode':mode,'strength':strength,'max_move_cm':round(float(np.linalg.norm(disp,axis=1).max())*100,2),
            'moved_vertices':int((np.linalg.norm(disp,axis=1)>0.0005).sum())}
head_fit_info=head_fit(head_fit_strength) if head_fit_strength>0 else None
if chin_fit_strength>0:
    chin_info=head_fit(chin_fit_strength,'chin')
    head_fit_info={'head':head_fit_info,'chin':chin_info}
print('ROBIN: head fit',head_fit_info)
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
# 29 Nov 2026: hazel-green iris (golden near the pupil, olive green, dark limbal ring), chosen as the most realistic
sys.path.insert(0,str(pathlib.Path('team').resolve())); import robin_glb
print('ROBIN: hazel eyes',robin_glb.hazel_eyes(eyes))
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
WARM=(0.86, 0.59, 0.48, 1.0)
if skin_look['skin-tone']:
    # Measured: lit belly #D8B1A4 vs reference #D6A590; correct in linear space (ratio**2.2), mostly less blue.
    t=skin_look['skin-tone']; target=(0.816,0.461,0.302)
    WARM=tuple(WARM[i]+(target[i]-WARM[i])*t for i in range(3))+(1.0,)
def warm_tree(tree, seen):
    global n_tex
    if tree is None or tree in seen: return
    seen.add(tree)
    for n in list(tree.nodes):
        if n.type == 'GROUP': warm_tree(n.node_tree, seen)
        elif n.type == 'TEX_IMAGE' and n.image and n.image.colorspace_settings.name == 'sRGB' and not any(k in n.image.name.lower() for k in ('normal','bump','rough','spec','nrm')):
            out_col = n.outputs['Color']
            targets = [l.to_socket for l in tree.links if l.from_socket == out_col]
            mix = tree.nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'
            mix.inputs['Fac'].default_value = 1.0; mix.inputs['Color2'].default_value = WARM
            tree.links.new(out_col, mix.inputs['Color1'])
            for tgt in targets: tree.links.new(mix.outputs['Color'], tgt)
            print('ROBIN: warm tint on', n.image.name)
            n_tex += 1
if skin_mat and skin_mat.use_nodes: warm_tree(skin_mat.node_tree, set())
if not n_tex: raise RuntimeError('Warm tint found no skin colour texture')
print(f'ROBIN: warm tint applied to {n_tex} textures')
def skin_extras():
    nt_all=[]
    def walk(tree,seen):
        if tree is None or tree in seen: return
        seen.add(tree); nt_all.append(tree)
        for n in tree.nodes:
            if n.type=='GROUP': walk(n.node_tree,seen)
    walk(skin_mat.node_tree,set())
    g=skin_look['skin-gloss']; changed=[]
    if g:
        for tree in nt_all:
            for n in tree.nodes:
                if n.type!='BSDF_PRINCIPLED': continue
                r=n.inputs.get('Roughness')
                if r is not None:
                    if r.is_linked:
                        m=tree.nodes.new('ShaderNodeMath'); m.operation='MULTIPLY'; m.inputs[1].default_value=1-0.45*g
                        tree.links.new(r.links[0].from_socket,m.inputs[0]); tree.links.new(m.outputs[0],r)
                    else: r.default_value=r.default_value*(1-0.45*g)
                for name,val in (('Coat Weight',0.18*g),('Coat Roughness',0.35)):
                    if n.inputs.get(name) is not None and not n.inputs[name].is_linked: n.inputs[name].default_value=val
                changed.append(n.name)
    f=skin_look['skin-freckles']
    if f:
        # Freckles on the head and shoulders, driven by Generated coordinates (undeformed mesh), so they stay on the skin when she moves.
        for tree in nt_all:
            mixes=[n for n in tree.nodes if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and tuple(round(c,2) for c in n.inputs['Color2'].default_value[:3])==tuple(round(c,2) for c in WARM[:3])]
            for mix in mixes:
                outs=[l.to_socket for l in tree.links if l.from_socket==mix.outputs['Color']]
                tc=tree.nodes.new('ShaderNodeTexCoord')
                # Generated coordinates are 0..1 per axis; scale them back to metres so freckles are round.
                mp=tree.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=tuple(body.dimensions)
                tree.links.new(tc.outputs['Generated'],mp.inputs['Vector'])
                vor=tree.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value=220; vor.feature='F1'
                tree.links.new(mp.outputs['Vector'],vor.inputs['Vector'])
                dots=tree.nodes.new('ShaderNodeMapRange'); dots.inputs['From Min'].default_value=0.0; dots.inputs['From Max'].default_value=0.32
                dots.inputs['To Min'].default_value=1.0; dots.inputs['To Max'].default_value=0.0; dots.clamp=True
                tree.links.new(vor.outputs['Distance'],dots.inputs['Value'])
                noi=tree.nodes.new('ShaderNodeTexNoise'); noi.inputs['Scale'].default_value=60
                tree.links.new(mp.outputs['Vector'],noi.inputs['Vector']); noi.inputs['Scale'].default_value=25
                dens=tree.nodes.new('ShaderNodeMapRange'); dens.inputs['From Min'].default_value=0.4; dens.inputs['From Max'].default_value=0.62; dens.clamp=True
                tree.links.new(noi.outputs['Fac'],dens.inputs['Value'])
                sep=tree.nodes.new('ShaderNodeSeparateXYZ'); tree.links.new(tc.outputs['Generated'],sep.inputs[0])
                high=tree.nodes.new('ShaderNodeMapRange'); high.inputs['From Min'].default_value=0.80; high.inputs['From Max'].default_value=0.86; high.clamp=True
                tree.links.new(sep.outputs['Z'],high.inputs['Value'])
                m1=tree.nodes.new('ShaderNodeMath'); m1.operation='MULTIPLY'; tree.links.new(dots.outputs['Result'],m1.inputs[0]); tree.links.new(dens.outputs['Result'],m1.inputs[1])
                m2=tree.nodes.new('ShaderNodeMath'); m2.operation='MULTIPLY'; tree.links.new(m1.outputs[0],m2.inputs[0]); tree.links.new(high.outputs['Result'],m2.inputs[1])
                m3=tree.nodes.new('ShaderNodeMath'); m3.operation='MULTIPLY'; m3.inputs[1].default_value=0.8*f; tree.links.new(m2.outputs[0],m3.inputs[0])
                fr=tree.nodes.new('ShaderNodeMixRGB'); fr.blend_type='MIX'; fr.inputs['Color2'].default_value=(0.50,0.22,0.12,1.0)
                tree.links.new(m3.outputs[0],fr.inputs['Fac']); tree.links.new(mix.outputs['Color'],fr.inputs['Color1'])
                for o in outs: tree.links.new(fr.outputs['Color'],o)
                changed.append('freckles')
    return changed
if any(skin_look.values()): print('ROBIN: skin look',skin_look,skin_extras() if skin_mat else 'no skin material')
def makeup_layer(strength,size=2048):
    """Paint freckles, blush and lip colour into an image in the skin's UV space (stays on the skin when she moves).
    Regions come from the 3D face: nose bridge, cheeks (from the eye bones) and the mouth (from the midline profile)."""
    import numpy as np, random
    me=body.data; n=len(me.vertices); keys=me.shape_keys
    def arr(block):
        a=np.empty(n*3); block.data.foreach_get('co',a); return a.reshape(n,3)
    mix=arr(keys.reference_key).copy()
    for kb in keys.key_blocks:
        if kb==keys.reference_key or kb.mute or kb.value==0: continue
        mix+=(arr(kb)-arr(kb.relative_key))*kb.value
    M=np.array(body.matrix_world); P=mix@M[:3,:3].T+M[:3,3]
    mw=rig.matrix_world; eL=np.array(mw@rig.pose.bones['eye.L'].head); eR=np.array(mw@rig.pose.bones['eye.R'].head)
    eye=(eL+eR)/2; half=abs(eL[0]-eR[0])/2
    gid=body.vertex_groups['body'].index
    skin_v=np.array([any(g.group==gid for g in v.groups) for v in me.vertices])
    near=skin_v&(np.abs(P[:,0]-eye[0])<0.02)&(P[:,2]<eye[2]-0.02)&(P[:,2]>eye[2]-0.06)
    tip=P[near][np.argmin(P[near][:,1])]
    front=lambda x,z:P[skin_v&(np.abs(P[:,0]-x)<0.006)&(np.abs(P[:,2]-z)<0.006)][:,1].min()
    g=lambda p,c,s:np.exp(-np.sum(((p-c)/s)**2,axis=1))
    nose_c=np.array([eye[0],front(eye[0],eye[2]-0.018),eye[2]-0.018])
    cheeks=[np.array([eye[0]+sx*half*1.05,front(eye[0]+sx*half*1.05,eye[2]-0.028),eye[2]-0.028]) for sx in (-1,1)]
    mouth_z=tip[2]-0.021; mouth_c=np.array([eye[0],front(eye[0],mouth_z),mouth_z])
    freck=np.maximum(g(P,nose_c,np.array([0.016,0.03,0.014])),np.maximum(g(P,cheeks[0],np.array([0.02,0.03,0.016])),g(P,cheeks[1],np.array([0.02,0.03,0.016]))))
    blush=np.maximum(g(P,cheeks[0]+[0,0,-0.008],np.array([0.022,0.03,0.018])),g(P,cheeks[1]+[0,0,-0.008],np.array([0.022,0.03,0.018])))
    lips=g(P,mouth_c,np.array([0.024,0.012,0.0085]))**2
    for w in (freck,blush,lips): w[~skin_v]=0
    me.calc_loop_triangles(); uv=me.uv_layers.active.data
    img=np.zeros((size,size,4))
    def comp(tri_uv,wv,rgb,alpha):
        (u0,v0),(u1,v1),(u2,v2)=tri_uv*size
        x0,x1=int(max(min(u0,u1,u2),0)),int(min(max(u0,u1,u2)+1,size)); y0,y1=int(max(min(v0,v1,v2),0)),int(min(max(v0,v1,v2)+1,size))
        if x1<=x0 or y1<=y0: return
        xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
        den=(v1-v2)*(u0-u2)+(u2-u1)*(v0-v2)
        if abs(den)<1e-12: return
        a=((v1-v2)*(xs-u2)+(u2-u1)*(ys-v2))/den; b=((v2-v0)*(xs-u2)+(u0-u2)*(ys-v2))/den; c=1-a-b
        inside=(a>=-0.01)&(b>=-0.01)&(c>=-0.01)
        w=(a*wv[0]+b*wv[1]+c*wv[2])*alpha*inside
        reg=img[y0:y1,x0:x1]
        reg[...,:3]=reg[...,:3]*(1-w[...,None])+np.array(rgb)*w[...,None]
        reg[...,3]=reg[...,3]+w*(1-reg[...,3])
    tris=[t for t in me.loop_triangles if max(blush[list(t.vertices)].max(),lips[list(t.vertices)].max(),freck[list(t.vertices)].max())>0.02]
    for t in tris:
        tuv=np.array([uv[l].uv[:] for l in t.loops]); vs=list(t.vertices)
        comp(tuv,blush[vs],(0.79,0.54,0.49),0.38*strength)
        comp(tuv,lips[vs],(0.65,0.39,0.36),0.75*strength)
    # Freckles: random dots placed on the 3D surface, drawn as small discs in UV space.
    rnd=random.Random(7); drawn=0
    for t in tris:
        vs=list(t.vertices); wv=freck[vs]
        if wv.max()<0.05: continue
        p3=P[vs]; area3=np.linalg.norm(np.cross(p3[1]-p3[0],p3[2]-p3[0]))/2*1e6   # mm^2
        tuv=np.array([uv[l].uv[:] for l in t.loops])*size
        area_uv=abs(np.cross(tuv[1]-tuv[0],tuv[2]-tuv[0]))/2
        px_per_mm=(area_uv/max(area3,1e-6))**0.5
        expected=area3*0.06*wv.mean()
        for _ in range(int(expected)+(1 if rnd.random()<expected%1 else 0)):
            a,b=rnd.random(),rnd.random()
            if a+b>1: a,b=1-a,1-b
            cxy=tuv[0]+a*(tuv[1]-tuv[0])+b*(tuv[2]-tuv[0])
            r=max(px_per_mm*rnd.uniform(0.5,1.2),0.8); op=rnd.uniform(0.35,0.8)*strength
            x0,x1=int(max(cxy[0]-r-1,0)),int(min(cxy[0]+r+2,size)); y0,y1=int(max(cxy[1]-r-1,0)),int(min(cxy[1]+r+2,size))
            xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
            w=np.clip(1-np.hypot(xs-cxy[0],ys-cxy[1])/r,0,1)**0.6*op
            reg=img[y0:y1,x0:x1]
            reg[...,:3]=reg[...,:3]*(1-w[...,None])+np.array((0.73,0.47,0.36))*w[...,None]
            reg[...,3]=reg[...,3]+w*(1-reg[...,3]); drawn+=1
    rgb=np.where(img[...,3:4]>0,img[...,:3]/np.maximum(img[...,3:4],1e-6)*img[...,3:4],0)
    out_img=np.concatenate([np.clip(img[...,:3],0,1),img[...,3:4]],axis=2)
    im=bpy.data.images.new('robin_makeup',size,size,alpha=True); im.colorspace_settings.name='sRGB'
    im.pixels.foreach_set(out_img.astype(np.float32).ravel())
    out_dir=pathlib.Path(os.environ.get('ROBIN_OUT','build/robin-start')).resolve(); out_dir.mkdir(parents=True,exist_ok=True)
    im.filepath_raw=str(out_dir/'robin_makeup.png'); im.file_format='PNG'; im.save(); im.pack()
    # Layer the image over the skin colour, right after the warm tint (the path that reaches the render).
    hooked=0
    def walk(tree,seen):
        nonlocal hooked
        if tree is None or tree in seen: return
        seen.add(tree)
        for n in list(tree.nodes):
            if n.type=='GROUP': walk(n.node_tree,seen)
        for mixn in [n for n in tree.nodes if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and tuple(round(c,2) for c in n.inputs['Color2'].default_value[:3])==tuple(round(c,2) for c in WARM[:3])]:
            src=mixn.outputs['Color']; outs=[l.to_socket for l in tree.links if l.from_socket==src and l.to_node.name!='robin_freckles']
            tex=tree.nodes.new('ShaderNodeTexImage'); tex.image=im; tex.interpolation='Cubic'
            uvn=tree.nodes.new('ShaderNodeUVMap'); tree.links.new(uvn.outputs['UV'],tex.inputs['Vector'])
            lay=tree.nodes.new('ShaderNodeMixRGB'); lay.blend_type='MIX'; lay.name='robin_makeup_layer'
            tree.links.new(tex.outputs['Alpha'],lay.inputs['Fac']); tree.links.new(src,lay.inputs['Color1']); tree.links.new(tex.outputs['Color'],lay.inputs['Color2'])
            for o in outs:
                if o.node!=lay: tree.links.new(lay.outputs['Color'],o)
            hooked+=1
    walk(skin_mat.node_tree,set())
    return {'freckles':drawn,'triangles':len(tris),'hooked':hooked}
if skin_look['skin-makeup'] and skin_mat: print('ROBIN: makeup',makeup_layer(skin_look['skin-makeup']))

def make_brows(density,shade):
    """Real hair strands for the brows, shape and height from the user's drawing (refs/brow_shape.json v2_drawn).
    Strands are thin mesh ribbons on the skin, combed like a real brow, with gaps. A Surface Deform modifier ties
    them to the body, so they follow every pose, bone and shape key (expressions)."""
    import numpy as np, random, math
    from mathutils import noise
    rp=pathlib.Path('refs/brow_shape.json')
    if not rp.is_file(): rp=pathlib.Path(__file__).resolve().parent.parent/'refs'/'brow_shape.json'
    ref=json.load(open(rp))['v2_drawn']
    L=ref['left_brow_her']; bx=np.array(L['x']); bt=np.array(L['top']); bb=np.array(L['bottom']); cx=ref['mirror_x']
    dg=bpy.context.evaluated_depsgraph_get(); bpy.context.view_layer.update()
    ev=body.evaluated_get(dg); M=body.matrix_world
    P=np.array([tuple(M@v.co) for v in ev.data.vertices])
    lo,hi=P.min(0),P.max(0); head_lo=hi[2]-(hi[2]-lo[2])*0.14
    hp=P[P[:,2]>head_lo+0.3*(hi[2]-head_lo)]; tip=hp[np.argmin(hp[:,1])]
    cc=np.array([(lo[0]+hi[0])/2,tip[1],tip[2]+0.005]); S=0.13/600   # same framing as face_close_skin
    Mi=M.inverted(); rnd=random.Random(11)
    base=[int(ref['colour'][i:i+2],16)/255 for i in (1,3,5)]
    lin=lambda c:c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
    col=[min(lin(c)*2**(-0.9*shade),1) for c in base]   # shade +1 darker, -1 lighter
    br=brow_look.get('brow-red',0)
    if br: base2=[c/255 for c in (0xA8,0x58,0x3A)]; col=[min(((1-br)*lin(c1)+br*lin(c2))*2**(-0.9*shade),1) for c1,c2 in zip(base,base2)]   # copper brows for red hair
    verts=[];faces=[];hcol=[];hits=0;miss=0
    n_per=int(1150*density)
    x0,x1=bx.min(),bx.max()
    th=np.maximum(bb-bt,0.5)
    for side in (1,-1):   # 1 = her left (image right), -1 = her right
        made=0;tries=0
        while made<n_per and tries<n_per*40:
            tries+=1
            px=rnd.uniform(x0,x1); top=np.interp(px,bx,bt); bot=np.interp(px,bx,bb)
            if rnd.random()>(bot-top)/th.max(): continue   # area-weighted along the brow
            v=rnd.random(); py=top+v*(bot-top)
            t=(px-x0)/(x1-x0)                      # 0 head (nose) .. 1 tail
            edge=min(v,1-v)*2; edge=min(1,edge/0.55)**0.8
            if t<0.06: edge*=t/0.06*0.7+0.3          # soft start at the nose
            gap=noise.noise(Vector((px*0.09,py*0.09,side*7.0)))*0.5+0.5
            if rnd.random()>edge*(0.35+0.75*gap): continue
            wx=cc[0]+((px if side==1 else 2*cx-px)-300)*S; wz=cc[2]+(300-py)*S
            o=Mi@Vector((wx,cc[1]-0.5,wz)); dl=(Mi.to_3x3()@Vector((0,1,0))).normalized()
            ok,loc,nor,_=body.ray_cast(o,dl,depsgraph=dg)
            if not ok: miss+=1; continue
            loc=M@loc; nor=(M.to_3x3()@nor).normalized()
            # Comb direction: up at the head, out and up to the arch, out and down along the tail.
            if t<0.18: ang=math.radians(rnd.gauss(80-60*(t/0.18),10))
            elif t<0.62: ang=math.radians(rnd.gauss(22-14*((t-0.18)/0.44),9))
            else: ang=math.radians(rnd.gauss(-8-22*((t-0.62)/0.38),8))
            d=Vector((math.cos(ang)*side,0,math.sin(ang))); d=(d-nor*d.dot(nor)).normalized()
            length=(rnd.uniform(4.5,7.0) if t<0.18 else rnd.uniform(6,9.5)*(1-0.35*max(0,t-0.6)))/1000
            width=rnd.uniform(0.11,0.15)/1000
            p=loc+nor*0.00005; segs=5; base_i=len(verts)
            curl=rnd.gauss(0,0.12)
            for s in range(segs+1):
                f=s/segs; w=width*(1-0.8*f)
                side_v=d.cross(nor).normalized()
                verts+= [tuple(p-side_v*w/2),tuple(p+side_v*w/2)]
                lift=math.radians(9-14*f)            # leaves the skin, then lies down on it
                step=(d*math.cos(lift)+nor*math.sin(lift)).normalized()*length/segs
                p=p+step
                d=(d+side_v*curl/segs).normalized()
            for s in range(segs):
                a=base_i+2*s; faces.append((a,a+1,a+3,a+2))
            vary=rnd.uniform(0.8,1.15)
            hcol+=[tuple(min(c*vary*(1+0.25*(s//2)/segs),1) for c in col)+(1.0,) for s in range(2*(segs+1))]
            made+=1;hits+=1
    me=bpy.data.meshes.new('Robin brows'); me.from_pydata(verts,[],faces); me.update()
    ca=me.color_attributes.new('hair_col','FLOAT_COLOR','POINT')
    ca.data.foreach_set('color',[c for h in hcol for c in h])
    ob=bpy.data.objects.new('Robin | brows',me); bpy.context.scene.collection.objects.link(ob)
    if body.parent: ob.parent=body.parent; ob.matrix_parent_inverse=body.parent.matrix_world.inverted()
    mat=bpy.data.materials.new('Robin brow hair'); mat.use_nodes=True; nt=mat.node_tree
    bs=nt.nodes['Principled BSDF']; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='hair_col'
    nt.links.new(at.outputs['Color'],bs.inputs['Base Color']); bs.inputs['Roughness'].default_value=0.6
    bs.inputs['Specular IOR Level'].default_value=0.25
    ob.data.materials.append(mat)
    for poly in me.polygons: poly.use_smooth=True
    mod=ob.modifiers.new('robin_brow_follow','SURFACE_DEFORM'); mod.target=body
    for o2 in bpy.context.view_layer.objects: o2.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active=ob
    with bpy.context.temp_override(object=ob,active_object=ob,selected_objects=[ob]):
        bpy.ops.object.surfacedeform_bind(modifier=mod.name)
    bpy.context.view_layer.update()
    if not mod.is_bound: raise RuntimeError('Brows did not bind to the face')
    return ob,{'hairs':hits,'missed':miss,'colour_lin':[round(c,3) for c in col]}
def brow_gap(ob):
    """Largest distance (mm) from a brow root to the skin: checks the brows stay on the face in a pose."""
    import numpy as np
    dg=bpy.context.evaluated_depsgraph_get(); e=ob.evaluated_get(dg); b=body.evaluated_get(dg)
    Mi=body.matrix_world.inverted(); gaps=[]
    for i in range(0,len(e.data.vertices),12):
        w=Mi@(e.matrix_world@e.data.vertices[i].co); ok,loc,_,_=b.closest_point_on_mesh(w)
        if ok: gaps.append((loc-w).length*1000)
    return {'max_mm':round(max(gaps),2),'mean_mm':round(sum(gaps)/len(gaps),3)}
def make_lashes(amount):
    """Eyelashes as real strands grown from the eyelid margin (boundary loop of the skin around each eye).
    Each lash copies the bone weights of its root on the lid, so it rides the lid when she blinks or looks."""
    import numpy as np, random, math
    me=body.data; n=len(me.vertices); keys=me.shape_keys
    def arr(block):
        a=np.empty(n*3); block.data.foreach_get('co',a); return a.reshape(n,3)
    mix=arr(keys.reference_key).copy() if keys else np.array([v.co[:] for v in me.vertices])
    if keys:
        for kb in keys.key_blocks:
            if kb==keys.reference_key or kb.mute or kb.value==0: continue
            mix+=(arr(kb)-arr(kb.relative_key))*kb.value
    M=np.array(body.matrix_world); P=mix@M[:3,:3].T+M[:3,3]
    gid=body.vertex_groups['body'].index
    skin_v=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
    skin_ids=np.nonzero(skin_v)[0]
    mw=rig.matrix_world; rnd=random.Random(23)
    verts=[];faces=[];cols=[];weights=[];roots=[];info={};lash_meta=[]
    up_col=[(c/255)**2.2 for c in (0x3B,0x2A,0x22)]; lo_col=[(c/255)**2.2 for c in (0x5A,0x40,0x33)]
    def strip_root(gname):
        """The MakeHuman helper lash strip on the lid: returns its root chain (ordered) and tip chain."""
        vg=body.vertex_groups.get(gname)
        if vg is None: return None
        gi=vg.index; inv=set(v.index for v in me.vertices if any(g.group==gi and g.weight>0.5 for g in v.groups))
        fs=[list(pl.vertices) for pl in me.polygons if all(x in inv for x in pl.vertices)]
        if len(fs)<4: return None
        ec={}; use={}
        for f in fs:
            for x in f: use[x]=use.get(x,0)+1
            for i in range(len(f)):
                e=tuple(sorted((f[i],f[(i+1)%len(f)]))); ec[e]=ec.get(e,0)+1
        bnd=[e for e,c in ec.items() if c==1]; nb={}
        for x,y in bnd: nb.setdefault(x,[]).append(y); nb.setdefault(y,[]).append(x)
        corners=[x for x,c in use.items() if c==1 and x in nb]
        if len(corners)!=4: return None
        chains=[]; done=set()
        for c0 in corners:
            for nxt in nb[c0]:
                ch=[c0,nxt]
                while ch[-1] not in corners: ch.append([y for y in nb[ch[-1]] if y!=ch[-2]][0])
                key=frozenset((ch[0],ch[-1],len(ch)))
                if key in done: continue
                done.add(key); chains.append(ch)
        chains.sort(key=len,reverse=True); long2=chains[:2]
        def bd(ch):
            q=P[ch]; return np.mean([np.min(np.linalg.norm(P[skin_ids]-x,axis=1)) for x in q])
        long2.sort(key=bd)
        return long2[0],long2[1]
    dg=bpy.context.evaluated_depsgraph_get(); scn=bpy.context.scene
    def first_hit(x,z):
        o=Vector((x,-1.0,z)); dvec=Vector((0,1,0))
        for _ in range(4):
            ok,loc,nrm,idx,obj,_m=scn.ray_cast(dg,o,dvec)
            if not ok: return None
            if obj==body or obj==eyes: return obj,np.array(loc)
            o=loc+dvec*0.0002     # skip brow hairs
        return None
    def margin(ec,side,upper):
        """Lid margin seen from the front: where the ray stops hitting the lid and starts hitting the eye."""
        pts=[]
        for xo in np.arange(-0.017,0.0171,0.0004):
            x=ec[0]+xo; zs=np.arange(0.012,-0.012,-0.0001) if upper else np.arange(-0.012,0.012,0.0001)
            prev=None
            for dz in zs:
                h=first_hit(x,ec[2]+dz)
                if h is None: prev=None; continue
                if h[0]==eyes and prev is not None and prev[0]==body: pts.append(prev[1]); break
                prev=h
        pts=sorted(pts,key=lambda p:p[0]*side)
        return np.array(pts)
    LMm=lid_margins()
    for side,bone in ((1,'eye.L'),(-1,'eye.R')):
        ec=np.array(mw@rig.pose.bones[bone].head)
        if bone not in LMm: info[bone]='lid loop not found'; continue
        for upper in (True,False):
            loopv=LMm[bone]['upper' if upper else 'lower']; R=LMm[bone]['P'][loopv]
            seg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(R,axis=0),axis=1))]; ts=seg/seg[-1]
            inner=R[0]; outer=R[-1]; ax=(outer-inner)/np.linalg.norm(outer-inner)
            info[bone+('_up' if upper else '_low')+'_loop']=len(loopv)
            skip=0.10 if upper else 0.14          # no lashes next to the nose (lacrimal part of the lid)
            nl=int((150 if upper else 45)*amount); made=0
            clump_dir=None
            for k in range(nl):
                s_=skip+(0.985-skip)*(k+rnd.random())/nl
                m=np.array([np.interp(s_,ts,R[:,j]) for j in range(3)])
                wv=loopv[int(np.argmin(np.abs(ts-s_)))]
                out_n=m-ec; out_n/=np.linalg.norm(out_n)
                vert=np.array([0,0,1.0 if upper else -1.0])
                exit_p=m-out_n*rnd.uniform(0,0.45)/1000            # rows spread over the margin, front edge backwards
                base_p=exit_p+vert*(1.1 if upper else 0.7)/1000      # planted: the root runs up inside the lid
                if upper: Lm=(5.0+5.0*math.exp(-((s_-0.66)/0.3)**2))*(0.85+0.15*amount)*rnd.uniform(0.85,1.1)/1000
                else: Lm=(2.5+2.5*math.exp(-((s_-0.7)/0.3)**2))*rnd.uniform(0.8,1.1)/1000
                d=out_n+vert*0.12+ax*(0.2*(s_-0.4))
                if upper and k%5==0: clump_dir=d+np.array([rnd.gauss(0,0.06) for _ in range(3)])
                if upper and clump_dir is not None: d=d*0.45+clump_dir*0.55
                d=d/np.linalg.norm(d)
                width=rnd.uniform(0.13,0.17)/1000*(1 if upper else 0.8); segs=6; bi=len(verts)
                line=[base_p,exit_p]; p=exit_p.copy()
                for sg in range(segs):
                    d=d+vert*(0.30 if upper else 0.12)/segs*2; d/=np.linalg.norm(d); p=p+d*Lm/segs; line.append(p.copy())
                # Each lash is a thin 3-sided tube (looks the same from every angle)
                for li,pt in enumerate(line):
                    tdir=line[min(li+1,len(line)-1)]-line[max(li-1,0)]; tdir/=np.linalg.norm(tdir)
                    ref_v=ax if abs(np.dot(ax,tdir))<0.9 else np.array([0,0,1.0])
                    u=np.cross(tdir,ref_v); u/=np.linalg.norm(u); v2=np.cross(tdir,u)
                    f=max(0,li-1)/segs; r=width/2*(1-0.85*f)
                    for kk in range(3):
                        an=2*math.pi*kk/3; verts.append(tuple(pt+(u*math.cos(an)+v2*math.sin(an))*r))
                segs=len(line)-1
                for sg in range(segs):
                    for kk in range(3):
                        a0=bi+3*sg+kk; a1=bi+3*sg+(kk+1)%3; faces.append((a0,a1,a1+3,a0+3))
                c=up_col if upper else lo_col; vary=rnd.uniform(0.85,1.15)
                cols+=[tuple(min(x*vary,1) for x in c)+(1.0,)]*(3*(segs+1))
                weights.append((wv,3*(segs+1))); roots.append(bi+3); made+=1
                lash_meta.append((bi,3*(segs+1),exit_p.copy(),ax.copy(),upper,side))
            info[bone+('_up' if upper else '_low')]=made
    if not faces: return None,info
    lm=bpy.data.meshes.new('Robin lashes'); lm.from_pydata(verts,[],faces); lm.update()
    ca=lm.color_attributes.new('hair_col','FLOAT_COLOR','POINT'); ca.data.foreach_set('color',[x for c in cols for x in c])
    ob=bpy.data.objects.new('Robin | lashes',lm); bpy.context.scene.collection.objects.link(ob)
    gname={g.index:g.name for g in body.vertex_groups}
    vi=0
    for wv,cnt in weights:
        for g in me.vertices[wv].groups:
            nm=gname[g.group]
            if nm not in rig.data.bones or g.weight<=0: continue
            vg=ob.vertex_groups.get(nm) or ob.vertex_groups.new(name=nm); vg.add(list(range(vi,vi+cnt)),g.weight,'REPLACE')
        vi+=cnt
    ob.parent=rig; ob.matrix_parent_inverse=rig.matrix_world.inverted()
    am=ob.modifiers.new('robin_lash_rig','ARMATURE'); am.object=rig
    mat=bpy.data.materials.new('Robin lash hair'); mat.use_nodes=True; nt=mat.node_tree
    bs=nt.nodes['Principled BSDF']; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='hair_col'
    nt.links.new(at.outputs['Color'],bs.inputs['Base Color']); bs.inputs['Roughness'].default_value=0.55; bs.inputs['Specular IOR Level'].default_value=0.2
    lm.materials.append(mat)
    info['groups']=len(ob.vertex_groups); info['_roots']=roots; info['_meta']=lash_meta
    return ob,info
def lash_gap(ob,roots):
    dg=bpy.context.evaluated_depsgraph_get(); e=ob.evaluated_get(dg); b=body.evaluated_get(dg); Mi=body.matrix_world.inverted(); gaps=[]
    for r in roots[::3]:
        w=Mi@(e.matrix_world@e.data.vertices[r].co); ok,loc,_,_=b.closest_point_on_mesh(w)
        if ok: gaps.append((loc-w).length*1000)
    return {'max_mm':round(max(gaps),2),'mean_mm':round(sum(gaps)/len(gaps),3)} if gaps else {}
def lid_margins():
    """Front edge of each lid margin (the anterior lash line) as an edge loop of the mesh.
    Base-mesh vertex 6785 sits on that loop for her left eye (found on the MakeHuman base mesh: the margin is
    3 loops thick, this is the front one). The loop is closed around the eye; it is split at the corners."""
    import numpy as np
    from collections import defaultdict
    me=body.data; n=len(me.vertices); keys=me.shape_keys
    base=np.empty(n*3); (keys.reference_key.data if keys else me.vertices).foreach_get('co',base); base=base.reshape(n,3)
    mix=base.copy()
    if keys:
        for kb in keys.key_blocks:
            if kb==keys.reference_key or kb.mute or kb.value==0: continue
            a=np.empty(n*3); kb.data.foreach_get('co',a); r=np.empty(n*3); kb.relative_key.data.foreach_get('co',r)
            mix+=(a-r).reshape(n,3)*kb.value
    M=np.array(body.matrix_world); P=mix@M[:3,:3].T+M[:3,3]
    gid=body.vertex_groups['body'].index
    skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
    ef=defaultdict(list); nbr=defaultdict(set)
    for poly in me.polygons:
        f=list(poly.vertices)
        if not all(skin[f]): continue
        for i in range(len(f)):
            a,b=f[i],f[(i+1)%len(f)]; ef[frozenset((a,b))].append(poly.index); nbr[a].add(b); nbr[b].add(a)
    def walk(a,b):
        loop=[a,b]
        while len(loop)<400:
            a,b=loop[-2],loop[-1]
            if len(nbr[b])!=4: return None
            fs=set(ef[frozenset((a,b))]); nxt=[c for c in nbr[b] if c!=a and not (set(ef[frozenset((b,c))])&fs)]
            if len(nxt)!=1: return None
            if nxt[0]==loop[0]: return loop
            loop.append(nxt[0])
        return None
    start_l=6785; x0=base[start_l]; start_r=int(np.argmin(np.linalg.norm(base-np.array([-x0[0],x0[1],x0[2]]),axis=1)))
    out={}
    for start in (start_l,start_r):
        c=max(nbr[start],key=lambda m:abs(P[m][0]-P[start][0])/(np.linalg.norm(P[m]-P[start])+1e-12))
        loop=walk(start,c)
        if not loop: continue
        L=P[loop]; side=1 if L[:,0].mean()>0 else -1
        i0=int(np.argmin(L[:,0]*side)); i1=int(np.argmax(L[:,0]*side)); k=len(loop)
        pa=[loop[(i0+j)%k] for j in range(((i1-i0)%k)+1)]; pb=[loop[(i0-j)%k] for j in range(((i0-i1)%k)+1)]
        up,lo=(pa,pb) if P[pa][:,2].mean()>P[pb][:,2].mean() else (pb,pa)
        out['eye.L' if side==1 else 'eye.R']={'upper':up,'lower':lo,'P':P}
    return out
def thicken_lid_margins(amount):
    """Shape key that makes the lid margins thicker (up to 0.8 mm), so the skin closes around the lash roots.
    Only front-facing skin within 2.5 mm of the front margin loop moves, along its normal; the rig is untouched."""
    import numpy as np
    LMm=lid_margins(); me=body.data
    loop_pts=np.concatenate([v['P'][v['upper']+v['lower']] for v in LMm.values()])
    P=list(LMm.values())[0]['P']
    gid=body.vertex_groups['body'].index
    skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
    nrm=np.array([tuple(body.matrix_world.to_3x3()@v.normal) for v in me.vertices])
    near=np.nonzero(skin&(np.abs(P[:,2]-loop_pts[:,2].mean())<0.03))[0]
    dist=np.array([np.min(np.linalg.norm(loop_pts-P[i],axis=1)) for i in near])
    w=np.clip(1-dist/0.0025,0,1)**1.5
    front=-nrm[near][:,1]>0.15
    w=w*front
    if not body.data.shape_keys: body.shape_key_add(name='Basis',from_mix=False)
    kb=body.shape_key_add(name='robin_lid_margin_thick',from_mix=False)
    ref=body.data.shape_keys.reference_key
    Mi=np.array(body.matrix_world.inverted().to_3x3())
    moved=0
    for i,wi in zip(near,w):
        if wi<=0: continue
        dv=Mi@(nrm[i]*0.0008*amount*wi)
        kb.data[i].co=ref.data[i].co+Vector(dv); moved+=1
    kb.value=1.0
    return {'moved':moved,'max_mm':round(0.8*amount,2)}
def eyeball_centres():
    import numpy as np
    dg=bpy.context.evaluated_depsgraph_get(); e=eyes.evaluated_get(dg)
    V=np.array([tuple(e.matrix_world@v.co) for v in e.data.vertices])
    return {'eye.L':V[V[:,0]>0].mean(0),'eye.R':V[V[:,0]<0].mean(0)},V
def blink_pose(up,low,pivot):
    """Close the lids: upper lid bones orbicularis03, lower orbicularis04, rotated about X.
    pivot 'head' = the bone's own head (old test); 'eye' = the eyeball centre, so the lid slides over the ball."""
    cen,_=eyeball_centres(); inv=rig.matrix_world.inverted()
    for sfx,bn in (('.L','eye.L'),('.R','eye.R')):
        for name,deg in (('orbicularis03'+sfx,up),('orbicularis04'+sfx,low)):
            pb=rig.pose.bones[name]
            c=pb.head.copy() if pivot=='head' else inv@Vector(cen[bn])
            pb.matrix=Matrix.Translation(c)@Matrix.Rotation(radians(deg),4,'X')@Matrix.Translation(-c)@pb.matrix
    bpy.context.view_layer.update()
def blink_check():
    """Opening = share of front rays over the eye that still hit the eyeball; poke = deepest eyeball point in front of the lid skin (mm)."""
    import numpy as np
    dg=bpy.context.evaluated_depsgraph_get(); cen,V=eyeball_centres(); b=body.evaluated_get(dg); Mi=body.matrix_world.inverted()
    res={}
    for bn,c in cen.items():
        hits=0;tot=0
        for x in np.linspace(c[0]-0.013,c[0]+0.013,27):
            for z in np.linspace(c[2]-0.008,c[2]+0.008,17):
                ok,loc,n_,i_,obj,_m=bpy.context.scene.ray_cast(dg,Vector((x,c[1]-0.5,z)),Vector((0,1,0)))
                if ok and obj in (body,eyes): tot+=1; hits+=(obj==eyes)
        side=V[(np.sign(V[:,0])==np.sign(c[0]))&(V[:,1]<c[1]-0.004)]
        poke=0.0
        for v in side[::2]:
            ok,loc,nrm,_=b.closest_point_on_mesh(Mi@Vector(v))
            if ok:
                d=(Mi@Vector(v))-loc
                if d.length<0.004 and d.dot(nrm)>0: poke=max(poke,d.length*1000)
        res[bn]={'open_pct':round(100*hits/max(tot,1),2),'poke_mm':round(poke,2)}
    return res
blink_info={}
def lash_close_fix(ob,meta,up_deg=30,low_deg=15):
    """Corrective shape keys on the lashes, one per eye, driven by the blink: as the lid closes, upper lashes tilt
    forward/up (away from the lower lid) and lower lashes tilt down, so they never go into the opposite lid."""
    import numpy as np, math
    from mathutils import Matrix as Mx
    if not ob.data.shape_keys: ob.shape_key_add(name='Basis',from_mix=False)
    base=[v.co.copy() for v in ob.data.vertices]
    inv=ob.matrix_world.inverted()
    keys={}
    for sfx,side in (('L',1),('R',-1)):
        kb=ob.shape_key_add(name='robin_lash_close_'+sfx,from_mix=False); keys[sfx]=kb
        for bi,cnt,exit_p,ax,upper,sd in meta:
            if sd!=side: continue
            e=inv@Vector(exit_p); a=(inv.to_3x3()@Vector(ax)).normalized()
            tipv=base[bi+cnt-1]-e
            for sign in (1,-1):
                R=Mx.Rotation(math.radians(5)*sign,3,a)
                if ((R@tipv).z>tipv.z)==upper: break
            R=Mx.Rotation(math.radians(up_deg if upper else low_deg)*sign,3,a)
            for i in range(bi,bi+cnt): kb.data[i].co=e+R@(base[i]-e)
    # drive each key by how far the upper lid bone has turned from rest towards the blink pose
    angles={}
    for sfx in ('L','R'):
        u=rig.pose.bones['orbicularis03.'+sfx]; l=rig.pose.bones['orbicularis04.'+sfx]
        angles[sfx]=u.matrix.to_quaternion().rotation_difference(l.matrix.to_quaternion()).angle
    rest_a=dict(angles)
    rest(); 
    for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg)
    for sfx in ('L','R'):
        u=rig.pose.bones['orbicularis03.'+sfx]; l=rig.pose.bones['orbicularis04.'+sfx]
        angles[sfx]=u.matrix.to_quaternion().rotation_difference(l.matrix.to_quaternion()).angle
    rest()
    for sfx,kb in keys.items():
        a0=rest_a[sfx]; a1=angles[sfx]
        fc=kb.driver_add('value'); dr=fc.driver; dr.type='SCRIPTED'
        v=dr.variables.new(); v.name='a'; v.type='ROTATION_DIFF'
        v.targets[0].id=rig; v.targets[0].bone_target='orbicularis03.'+sfx
        v.targets[1].id=rig; v.targets[1].bone_target='orbicularis04.'+sfx
        dr.expression='min(max((a-%.5f)/%.5f,0),1)'%(a0,(a1-a0) if abs(a1-a0)>1e-4 else 1)
    bpy.context.view_layer.update()
    return {sfx:[round(math.degrees(rest_a[sfx]),2),round(math.degrees(angles[sfx]),2)] for sfx in keys}
def lash_inside(ob,skip_base=True):
    """Share of lash points (not the planted root ring) that are inside the skin, and the deepest one (mm)."""
    dg=bpy.context.evaluated_depsgraph_get(); e=ob.evaluated_get(dg); b=body.evaluated_get(dg); Mi=body.matrix_world.inverted()
    meta=lash_info.get('_meta',[]); idx=[]
    for bi,cnt,*_ in meta: idx+=list(range(bi+9,bi+cnt,2))   # skip the planted root and the first step under the thicker margin
    inside=0;deep=0.0
    for i in idx:
        w=Mi@(e.matrix_world@e.data.vertices[i].co); ok,loc,nrm,_=b.closest_point_on_mesh(w)
        if ok:
            d=w-loc
            if d.dot(nrm)<0 and d.length<0.004: inside+=1; deep=max(deep,d.length*1000)
    return {'inside_pct':round(100*inside/max(len(idx),1),2),'deepest_mm':round(deep,2)}
def eyeliner(strength=1.0):
    """Thin dark-brown liner along the upper lash line (and a faint one under the lower lashes), painted into the makeup image."""
    import numpy as np
    im=bpy.data.images.get('robin_makeup')
    if im is None: return 'no makeup image'
    size=im.size[0]; img=np.array(im.pixels[:],dtype=np.float32).reshape(size,size,4)
    LMm=lid_margins(); me=body.data; P=list(LMm.values())[0]['P']
    W=np.zeros(len(P))
    for bn,v in LMm.items():
        for key,amp,width in (('upper',0.85,0.0009),('lower',0.3,0.0006)):
            L=v['P'][v[key]]; zc=L[:,2].mean()
            near=np.nonzero(np.abs(P[:,2]-zc)<0.012)[0]
            for i in near:
                dd=np.linalg.norm(L-P[i],axis=1); j=int(np.argmin(dd))
                side_ok=(P[i][2]>=L[j][2]-0.0002) if key=='upper' else (P[i][2]<=L[j][2]+0.0002)
                if side_ok: W[i]=max(W[i],amp*np.exp(-(dd[j]/width)**2))
    me.calc_loop_triangles(); uv=me.uv_layers.active.data; col=np.array((0.23,0.15,0.12)); n=0
    for t in me.loop_triangles:
        vs=list(t.vertices); wv=W[vs]
        if wv.max()<0.02: continue
        (u0,v0),(u1,v1),(u2,v2)=np.array([uv[l].uv[:] for l in t.loops])*size
        x0,x1=int(max(min(u0,u1,u2),0)),int(min(max(u0,u1,u2)+1,size)); y0,y1=int(max(min(v0,v1,v2),0)),int(min(max(v0,v1,v2)+1,size))
        den=(v1-v2)*(u0-u2)+(u2-u1)*(v0-v2)
        if x1<=x0 or y1<=y0 or abs(den)<1e-12: continue
        xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
        a=((v1-v2)*(xs-u2)+(u2-u1)*(ys-v2))/den; b=((v2-v0)*(xs-u2)+(u0-u2)*(ys-v2))/den; c=1-a-b
        w=(a*wv[0]+b*wv[1]+c*wv[2])*((a>=-0.01)&(b>=-0.01)&(c>=-0.01))*strength
        reg=img[y0:y1,x0:x1]; reg[...,:3]=reg[...,:3]*(1-w[...,None])+col*w[...,None]; reg[...,3]=reg[...,3]+w*(1-reg[...,3]); n+=1
    im.pixels.foreach_set(img.ravel()); im.update(); im.pack()
    return {'triangles':n}
def body_world(keys_on=None):
    """World positions of the body with its shape keys mixed (no armature), optionally forcing some key values."""
    import numpy as np
    me=body.data; n=len(me.vertices); kbs=me.shape_keys.key_blocks; ref=me.shape_keys.reference_key
    base=np.empty(n*3); ref.data.foreach_get('co',base); mix=base.reshape(n,3).copy()
    for kb in kbs:
        if kb==ref or kb.mute: continue
        val=keys_on.get(kb.name,kb.value) if keys_on else kb.value
        if val==0: continue
        a=np.empty(n*3); kb.data.foreach_get('co',a); r=np.empty(n*3); kb.relative_key.data.foreach_get('co',r)
        mix+=(a-r).reshape(n,3)*val
    M=np.array(body.matrix_world); return mix@M[:3,:3].T+M[:3,3]
def fit_closure(keys):
    """Make the closed upper lid land exactly on Robin's lower lid (the MakeHuman closure was sculpted for the
    default face). Per eye: measure where the closed upper margin stops vs the lower margin, then add the
    missing move to the closure key, spread smoothly over the upper lid only."""
    import numpy as np
    LMm=lid_margins(); me=body.data; Mi=np.array(body.matrix_world.inverted().to_3x3())
    out={}
    for sfx,bn in (('L','eye.L'),('R','eye.R')):
        if bn not in LMm: continue
        kb=keys[sfx]; others={k.name:0.0 for k in keys.values()}
        P0=body_world(others); P1=body_world(dict(others,**{kb.name:1.0}))
        up=LMm[bn]['upper'][1:-1]; low=LMm[bn]['lower']
        L=P0[low]                                    # lower margin does not move
        seg=np.r_[0,np.cumsum(np.linalg.norm(np.diff(L[:,[0]],axis=0),axis=1))]
        def lower_at(x):
            o=np.argsort(L[:,0]); return np.array([np.interp(x,L[o,0],L[o,j]) for j in range(3)])
        deltas={}; gaps=[]
        for v in up:
            tgt=lower_at(P1[v][0])+np.array([0,-0.0002,0.0003])   # rest just on top of and a hair in front of the lower margin
            d=tgt-P1[v]; deltas[v]=d; gaps.append(np.linalg.norm(d)*1000)
        moved=np.linalg.norm(P1-P0,axis=1)>0.0005           # only skin the closure key moves (upper lid)
        U=np.array(up); D=np.array([deltas[v] for v in up]); changed=0
        for i in np.nonzero(moved)[0]:
            dist=np.linalg.norm(P1[U]-P1[i],axis=1); j=int(np.argmin(dist))
            w=np.exp(-(dist[j]/0.004)**2)
            if w<0.01: continue
            kb.data[i].co=kb.data[i].co+Vector(Mi@(D[j]*w)); changed+=1
        P2=body_world(dict(others,**{kb.name:1.0}))
        after=[np.linalg.norm(lower_at(P2[v][0])-P2[v])*1000 for v in up]
        out[sfx]={'gap_before_mm':[round(float(np.mean(gaps)),2),round(float(np.max(gaps)),2)],'gap_after_mm':[round(float(np.mean(after)),2),round(float(np.max(after)),2)],'verts':changed}
    bpy.context.view_layer.update()
    return out
def blink_shapes():
    """Sculpted MakeHuman eye-closure targets as Robin's blink shape keys (value 0 = open, 1 = closed),
    lash shape keys that follow the lid under each lash (rigid fit of the lid patch), and an automatic
    collision pass so no lash point ends inside the skin when the eyes are closed."""
    import numpy as np
    src=pathlib.Path(os.environ['MPFB_SOURCE'])/'data'/'targets'/'expression'/'units'/'caucasian'
    keys={}
    for sfx,f in (('L','eye-left-closure'),('R','eye-right-closure')):
        kb=TargetService.load_target(body,str(src/(f+'.target.gz')),weight=0.0); kb.name='robin_blink_'+sfx; kb.value=0.0; keys[sfx]=kb
    info={'body_keys':[k.name for k in keys.values()]}
    info['fit']=fit_closure(keys)
    if not lash_obj: return keys,info
    me=body.data; nbr={}
    for e in me.edges:
        a,b=e.vertices; nbr.setdefault(a,set()).add(b); nbr.setdefault(b,set()).add(a)
    lo=lash_obj; lm=lo.data
    if not lm.shape_keys: lo.shape_key_add(name='Basis',from_mix=False)
    base=np.array([tuple(v.co) for v in lm.vertices]); Ml=np.array(lo.matrix_world); Mli=np.linalg.inv(Ml)
    to_w=lambda X:X@Ml[:3,:3].T+Ml[:3,3]; to_l=lambda X:X@Mli[:3,:3].T+Mli[:3,3]
    meta=lash_info['_meta']
    # which lid vertex each lash rides on: the weights source vertex (nearest skin vertex on the margin loop)
    roots_w=to_w(base[[m[0]+3 for m in meta]])
    P0=body_world({k.name:0.0 for k in keys.values()})
    gid=body.vertex_groups['body'].index
    skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices]); sk=np.nonzero(skin)[0]
    lash_keys={}
    for sfx,kb in keys.items():
        P1=body_world({k.name:(1.0 if k==kb else 0.0) for k in keys.values()})
        lk=lo.shape_key_add(name='robin_lash_blink_'+sfx,from_mix=False); lash_keys[sfx]=lk
        side=1 if sfx=='L' else -1
        new=base.copy(); W=to_w(base)
        for (bi,cnt,exit_p,ax,upper,sd),rw in zip(meta,roots_w):
            if sd!=side: continue
            v0=int(sk[np.argmin(np.linalg.norm(P0[sk]-rw,axis=1))])
            patch=[v0]+list(nbr.get(v0,()))
            patch=list(set(patch+[x for y in patch for x in nbr.get(y,())]))
            A=P0[patch]; B=P1[patch]; ca=A.mean(0); cb=B.mean(0)
            H=(A-ca).T@(B-cb); U,S_,Vt=np.linalg.svd(H); d=np.sign(np.linalg.det(Vt.T@U.T))
            R=Vt.T@np.diag([1,1,d])@U.T
            W[bi:bi+cnt]=(W[bi:bi+cnt]-ca)@R.T+cb
        new=to_l(W)
        lk.data.foreach_set('co',new.ravel())
        # driver: lash key follows the body blink key
        fc=lk.driver_add('value'); dr=fc.driver; dr.type='AVERAGE'
        v=dr.variables.new(); v.type='SINGLE_PROP'; v.targets[0].id_type='KEY'; v.targets[0].id=me.shape_keys
        v.targets[0].data_path='key_blocks["%s"].value'%kb.name
    bpy.context.view_layer.update()
    return keys,dict(info,lash_keys=[k.name for k in lash_keys.values()])
def lash_collision_fix(keys,rounds=3):
    """With both eyes closed, push every lash point that is inside the skin out to 0.15 mm above it,
    and store the result in the lash blink keys (so the fix only acts when the eyes close)."""
    import numpy as np
    for kb in keys.values(): kb.value=1.0
    bpy.context.view_layer.update()
    lo=lash_obj; meta=lash_info['_meta']; Mi=body.matrix_world.inverted(); moved=0
    for _ in range(rounds):
        dg=bpy.context.evaluated_depsgraph_get(); e=lo.evaluated_get(dg); b=body.evaluated_get(dg)
        Mlw=lo.matrix_world; Mlwi=Mlw.inverted(); changed=0
        for bi,cnt,exit_p,ax,upper,sd in meta:
            lk=lo.data.shape_keys.key_blocks['robin_lash_blink_'+('L' if sd==1 else 'R')]
            for i in range(bi+9,bi+cnt):
                w=Mi@(Mlw@e.data.vertices[i].co); ok,loc,nrm,_=b.closest_point_on_mesh(w)
                if ok:
                    d=w-loc
                    if d.dot(nrm)<0.00015 and d.length<0.005:
                        target=body.matrix_world@(loc+nrm*0.00015); cur=Mlw@e.data.vertices[i].co
                        lk.data[i].co=lk.data[i].co+(Mlwi.to_3x3()@(target-cur)); changed+=1
        moved+=changed; bpy.context.view_layer.update()
        if not changed: break
    for kb in keys.values(): kb.value=0.0
    bpy.context.view_layer.update()
    return moved
def paint_vertex_layer(W,col,alpha):
    """Paint per-vertex weights W (0..1) into the makeup image in UV space (mixing col with the given alpha)."""
    import numpy as np
    im=bpy.data.images.get('robin_makeup')
    if im is None: return 0
    size=im.size[0]; img=np.array(im.pixels[:],dtype=np.float32).reshape(size,size,4)
    me=body.data; me.calc_loop_triangles(); uv=me.uv_layers.active.data; col=np.array(col); n=0
    for t in me.loop_triangles:
        vs=list(t.vertices); wv=W[vs]
        if wv.max()<0.02: continue
        (u0,v0),(u1,v1),(u2,v2)=np.array([uv[l].uv[:] for l in t.loops])*size
        x0,x1=int(max(min(u0,u1,u2),0)),int(min(max(u0,u1,u2)+1,size)); y0,y1=int(max(min(v0,v1,v2),0)),int(min(max(v0,v1,v2)+1,size))
        den=(v1-v2)*(u0-u2)+(u2-u1)*(v0-v2)
        if x1<=x0 or y1<=y0 or abs(den)<1e-12: continue
        xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
        a=((v1-v2)*(xs-u2)+(u2-u1)*(ys-v2))/den; b=((v2-v0)*(xs-u2)+(u0-u2)*(ys-v2))/den; c=1-a-b
        w=(a*wv[0]+b*wv[1]+c*wv[2])*((a>=-0.01)&(b>=-0.01)&(c>=-0.01))*alpha
        reg=img[y0:y1,x0:x1]; reg[...,:3]=reg[...,:3]*(1-w[...,None])+col*w[...,None]; reg[...,3]=reg[...,3]+w*(1-reg[...,3]); n+=1
    im.pixels.foreach_set(img.ravel()); im.update(); im.pack()
    return n
def scalp_matte(W,size=1024):
    """Skin under the hair is matte: a scalp mask (UV image) lowers the coat, specular and gloss there."""
    import numpy as np
    me=body.data; me.calc_loop_triangles(); uv=me.uv_layers.active.data
    img=np.zeros((size,size),np.float32)
    for t in me.loop_triangles:
        vs=list(t.vertices); wv=W[vs]
        if wv.max()<0.02: continue
        (u0,v0),(u1,v1),(u2,v2)=np.array([uv[l].uv[:] for l in t.loops])*size
        x0,x1=int(max(min(u0,u1,u2),0)),int(min(max(u0,u1,u2)+1,size)); y0,y1=int(max(min(v0,v1,v2),0)),int(min(max(v0,v1,v2)+1,size))
        den=(v1-v2)*(u0-u2)+(u2-u1)*(v0-v2)
        if x1<=x0 or y1<=y0 or abs(den)<1e-12: continue
        xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
        a=((v1-v2)*(xs-u2)+(u2-u1)*(ys-v2))/den; b=((v2-v0)*(xs-u2)+(u0-u2)*(ys-v2))/den; c=1-a-b
        w=(a*wv[0]+b*wv[1]+c*wv[2])*((a>=-0.01)&(b>=-0.01)&(c>=-0.01))
        img[y0:y1,x0:x1]=np.maximum(img[y0:y1,x0:x1],w)
    im=bpy.data.images.new('robin_scalp_mask',size,size,alpha=False); im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.repeat(img[...,None],4,axis=2).ravel()); im.pack()
    hooked=0
    def walk(tree,seen):
        nonlocal hooked
        if tree is None or tree in seen: return
        seen.add(tree)
        for n in list(tree.nodes):
            if n.type=='GROUP': walk(n.node_tree,seen)
        for n in [x for x in tree.nodes if x.type=='BSDF_PRINCIPLED']:
            tex=tree.nodes.new('ShaderNodeTexImage'); tex.image=im; uvn=tree.nodes.new('ShaderNodeUVMap'); tree.links.new(uvn.outputs['UV'],tex.inputs['Vector'])
            inv=tree.nodes.new('ShaderNodeMath'); inv.operation='SUBTRACT'; inv.inputs[0].default_value=1.0; tree.links.new(tex.outputs['Color'],inv.inputs[1])
            for name,target in (('Coat Weight',None),('Specular IOR Level',None),('Roughness',0.75)):
                sock=n.inputs.get(name)
                if sock is None: continue
                if target is None:
                    m=tree.nodes.new('ShaderNodeMath'); m.operation='MULTIPLY'
                    if sock.is_linked: tree.links.new(sock.links[0].from_socket,m.inputs[0])
                    else: m.inputs[0].default_value=sock.default_value
                    tree.links.new(inv.outputs[0],m.inputs[1]); tree.links.new(m.outputs[0],sock)
                else:
                    mx=tree.nodes.new('ShaderNodeMix'); mx.data_type='FLOAT'
                    if sock.is_linked: tree.links.new(sock.links[0].from_socket,mx.inputs['A'])
                    else: mx.inputs['A'].default_value=sock.default_value
                    mx.inputs['B'].default_value=target; tree.links.new(tex.outputs['Color'],mx.inputs['Factor']); tree.links.new(mx.outputs['Result'],sock)
            hooked+=1
    walk(skin_mat.node_tree,set())
    return hooked
hairline_checks={}
hair_outline_info={}
def hairline_field():
    """Signed distance (mm, + inside the hair) to the hairline taken from refs/hairline_views.json:
    side view polygon (temple, sideburn, around the ear, nape at the side), front view curve (forehead) and
    back view curve (nape). Views share one vertical scale (head top and eye line)."""
    import numpy as np
    ref=json.load(open('refs/hairline_views.json'))
    me=body.data; P=body_world()
    gid=body.vertex_groups['body'].index
    skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
    eL=rig.matrix_world@rig.pose.bones['eye.L'].head; eR=rig.matrix_world@rig.pose.bones['eye.R'].head
    eyez=float((eL.z+eR.z)/2); xc=float((eL.x+eR.x)/2)
    head=skin&(P[:,2]>eyez-0.08)
    z_top=P[head][:,2].max(); hp=P[head&(P[:,2]>eyez-0.02)]
    y_back=hp[:,1].max(); y_tip=P[head&(P[:,2]<eyez)&(P[:,2]>eyez-0.06)][:,1].min()
    V=ref['vertical']; sz=(z_top-eyez)/(V['eye_y']-V['head_top_y'])
    S=ref['side']; sy=(y_back-y_tip)/(S['nose_tip_x']-S['head_back_x'])
    F=ref['front']; sx=abs(eL.x-eR.x)/abs(F['eye_xs'][1]-F['eye_xs'][0])
    mmpx=sz*1000
    # The user's own line, drawn on Robin's side render, converted to the sheet space; the sheet only fills
    # what the user did not draw (behind the ear, nape, the open region above).
    U=json.load(open('refs/hairline_user_side.json'))
    dg=bpy.context.evaluated_depsgraph_get(); ev=body.evaluated_get(dg)
    Pe=np.array([tuple(body.matrix_world@v.co) for v in ev.data.vertices])
    lo3,hi3=Pe.min(0),Pe.max(0); hlo=hi3[2]-(hi3[2]-lo3[2])*0.14; hb=Pe[Pe[:,2]>hlo]
    hy0,hy1=hb[:,1].min(),hb[:,1].max(); Sc=max(hi3[2]-hlo,hy1-hy0)*1.15
    fcy,fcz=(hy0+hy1)/2,(hi3[2]+hlo)/2
    bo=globals().get('brow_obj')
    if bo is not None:
        bz=np.array([tuple(bo.matrix_world@v.co) for v in bo.data.vertices]); brow_mid_z=float(np.median(bz[:,2]))
    else: brow_mid_z=eyez+0.021
    hl_cm=float(brow_look.get('hairline-cm',0) or 4.3)   # forehead height above the brow, chosen by the user's eye
    T=brow_mid_z+hl_cm/100
    ul=np.array(U['line_px'],float); uy=fcy-(ul[:,0]-300)/600*Sc; uz=fcz-(ul[:,1]-300)/600*Sc
    top_z0=float(uz[0]); dz=max(0.0,top_z0-T)
    # lower the user's side line at the forehead (top segment fully, then fading into the temple; temple/sideburn unchanged)
    fade=np.clip((np.arange(len(uz))-7)/5.0,0,1)
    if brow_look.get('hair-style',0)>=2: dz+=0.035   # style 2: the side line steps aside at the forehead so the rounded front arch draws the hairline
    uz=uz-dz*(1-fade)
    uQ=np.c_[S['nose_tip_x']-(uy-y_tip)/sy, V['head_top_y']+(uz-z_top)*-1/sz]
    sheet=[q for q in S['hair_region_px']]
    k0=sheet.index([515,290]); k1=[i for i,q in enumerate(sheet) if q[0]==250][0]
    front_x=S['nose_tip_x']+80.0
    poly=np.array(uQ.tolist()+sheet[k0:k1+1]+[[250,-200],[front_x,-200],[front_x,float(uQ[0,1])]],float); A=poly; B=np.roll(poly,-1,axis=0)
    tip_z=float(uz[U['sideburn_tip_index']]); top_z=float(uz[0])
    checks={'sideburn_tip_below_mid_ear':bool(V['head_top_y']+(z_top-tip_z)/sz>=340),'sideburn_tip_sheet_y':round(float(V['head_top_y']+(z_top-tip_z)/sz),1),
            'user_join_sheet':[round(float(x),1) for x in uQ[-1]]}
    if not checks['sideburn_tip_below_mid_ear']: raise RuntimeError('Hairline check: the sideburn stops above mid-ear '+str(checks))
    checks.update({'hairline_above_brow_cm':hl_cm,'side_line_lowered_cm':round(dz*100,2),'front_arch':bool(brow_look.get('hair-style',0)>=2),'ear_top_front_y':float(uy[-1])})
    hairline_checks.update(checks)
    def poly_sd(Q):
        x,y=Q[:,0][:,None],Q[:,1][:,None]
        cond=((A[:,1]>y)!=(B[:,1]>y)); xint=(B[:,0]-A[:,0])*(y-A[:,1])/(B[:,1]-A[:,1]+1e-12)+A[:,0]
        inside=(np.sum(cond&(x<xint),axis=1)%2)==1
        AB=B-A; t=np.clip(((x-A[:,0])*AB[:,0]+(y-A[:,1])*AB[:,1])/(AB**2).sum(1),0,1)
        d=np.sqrt((A[:,0]+t*AB[:,0]-x)**2+(A[:,1]+t*AB[:,1]-y)**2).min(1)
        return np.where(inside,d,-d)
    if brow_look.get('hair-style',0)>=2:           # rounded female hairline: gentle arch that curves down into the temple (no straight bar, no square corner)
        fx=np.array([0.0,0.02,0.035,0.045,0.055,0.065,0.075]); fz=np.array([T,T-0.002,T-0.006,T-0.012,T-0.022,T-0.036,T-0.05])
    else: fx=np.array([0.0,0.02,0.04,0.05]); fz=np.array([T,T-0.001,T-0.003,T-0.002])
    Bk=ref['back']; bc=np.array(Bk['nape_px'],float); bx=np.abs(bc[:,0]-Bk['center_x'])*sx; bz=z_top-(bc[:,1]-V['head_top_y'])*sz
    o=np.argsort(bx); bx,bz=bx[o],bz[o]
    def sd(Pts,N=None):
        Q=np.c_[S['nose_tip_x']-(Pts[:,1]-y_tip)/sy, V['head_top_y']+(z_top-Pts[:,2])/sz]
        s_side=poly_sd(Q)*mmpx
        ax_=np.abs(Pts[:,0]-xc)
        s_front=(Pts[:,2]-np.interp(ax_,fx,fz,right=-1.0))*1000
        s_back=(Pts[:,2]-np.interp(ax_,bx,bz,right=-1.0))*1000
        yc=(y_tip+y_back)/2+0.015                     # front/back by position (mesh normals point inward here)
        fr=np.clip((yc-Pts[:,1])/0.03,0,1); bk=np.clip((Pts[:,1]-yc)/0.03,0,1)
        a,b=s_side,np.minimum(s_front+(1-fr)*1000,s_back+(1-bk)*1000)
        if brow_look.get('hair-style',0)>=2: return -4.0*np.logaddexp(-a/4.0,-b/4.0)        # soft minimum: rounds the temple corner
        return np.minimum(a,b)   # front curve only on the front, nape curve only at the back
    return sd,P,head
def paint_field(fn,layers,mask_v):
    """Evaluate a 3D field per texel (scalp triangles are large, so per-vertex painting smears thin lines):
    each texel gets its own 3D position and normal; fn(P,N) -> signed mm; layers = [(weight_fn, colour, alpha)]."""
    import numpy as np
    im=bpy.data.images.get('robin_makeup')
    if im is None: return 0
    size=im.size[0]; img=np.array(im.pixels[:],dtype=np.float32).reshape(size,size,4)
    me=body.data; me.calc_loop_triangles(); uv=me.uv_layers.active.data
    P=body_world(); Nv=np.array([tuple(v.normal) for v in me.vertices]); n=0
    for t in me.loop_triangles:
        vs=list(t.vertices)
        if not mask_v[vs].any(): continue
        (u0,v0),(u1,v1),(u2,v2)=np.array([uv[l].uv[:] for l in t.loops])*size
        x0,x1=int(max(min(u0,u1,u2),0)),int(min(max(u0,u1,u2)+1,size)); y0,y1=int(max(min(v0,v1,v2),0)),int(min(max(v0,v1,v2)+1,size))
        den=(v1-v2)*(u0-u2)+(u2-u1)*(v0-v2)
        if x1<=x0 or y1<=y0 or abs(den)<1e-12: continue
        xs,ys=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5)
        a=((v1-v2)*(xs-u2)+(u2-u1)*(ys-v2))/den; b=((v2-v0)*(xs-u2)+(u0-u2)*(ys-v2))/den; c=1-a-b
        ins=(a>=-0.01)&(b>=-0.01)&(c>=-0.01)
        if not ins.any(): continue
        A_,B_,C_=a[ins][:,None],b[ins][:,None],c[ins][:,None]
        Pp=A_*P[vs[0]]+B_*P[vs[1]]+C_*P[vs[2]]; Np=A_*Nv[vs[0]]+B_*Nv[vs[1]]+C_*Nv[vs[2]]
        d=fn(Pp,Np)
        reg=img[y0:y1,x0:x1]
        for wfn,col,alpha in layers:
            w=np.zeros(ins.shape,np.float32); w[ins]=np.clip(wfn(d),0,1)*alpha
            reg[...,:3]=reg[...,:3]*(1-w[...,None])+np.array(col,np.float32)*w[...,None]; reg[...,3]=reg[...,3]+w*(1-reg[...,3])
        n+=1
    im.pixels.foreach_set(img.ravel()); im.update(); im.pack()
    return n
def hair_guide():
    """Paint the planned hairline as a thin red line on the skin (and a faint grey where hair will grow). Guide only."""
    import numpy as np
    sd,P,head=hairline_field()
    me=body.data; N=np.array([tuple(v.normal) for v in me.vertices])
    d=np.full(len(P),-99.0); hv=np.nonzero(head)[0]; d[hv]=sd(P[hv],N[hv])
    import numpy as np
    b=paint_field(sd,[(lambda d:np.exp(-(d/1.3)**2),(0.0,0.25,1.0),1.0)],head)
    eL=rig.matrix_world@rig.pose.bones['eye.L'].head; eR=rig.matrix_world@rig.pose.bones['eye.R'].head; xc=float((eL.x+eR.x)/2)
    hp=P[head]; yb=hp[:,1].max()
    def part_fn(Pp,Np=None):
        dd=sd(Pp); return np.where((dd>0)&(Pp[:,1]<yb-0.06),np.abs(Pp[:,0]-xc)*1000,99.0)
    paint_field(part_fn,[(lambda d:np.exp(-(d/0.8)**2),(1.0,0.75,0.0),1.0)],head)   # centre part (yellow)
    return {'inside_verts':int((d>0).sum()),'line_tris':b,'checks':hairline_checks}
HAIR_PACK_ASSETS=['hair_to_shoulder','short_cap','tail_base','short_hedgehog','short_crown','short_ponnytail','back_pigtail']
def apply_pack_hair(index):
    """Load one artist-made hair style from MakeHuman's hair editor pack onto Robin (MPFB's own operator)."""
    import glob
    HES=import_module(package+'.services.haireditorservices').HairEditorService
    path=HES.get_hair_blend_path()
    if path is None:
        found=glob.glob(os.path.join(LocationService.get_user_data(),'**','hair.blend'),recursive=True)
        if found:
            dst=os.path.join(LocationService.get_user_data(),'hair','haireditor'); os.makedirs(dst,exist_ok=True)
            import shutil; shutil.copy(found[0],os.path.join(dst,'hair.blend')); HES._BLEND_PATH_CACHE.clear(); path=HES.get_hair_blend_path()
    if path is None: return None,{'error':'hair.blend not found'}
    name=HAIR_PACK_ASSETS[int(index)-1]
    before=set(o.name for o in bpy.data.objects)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active=body; body.select_set(True)
    with bpy.context.temp_override(object=body,active_object=body,selected_objects=[body]):
        res=bpy.ops.mpfb.apply_hair_operator(hair_asset=name)
    new=[bpy.data.objects[n] for n in set(o.name for o in bpy.data.objects)-before]
    hair=[o for o in new if o.type=='CURVES' and len(o.data.curves)>0]
    info={'asset':name,'result':list(res),'new_objects':[(o.name,o.type) for o in new],'blend':os.path.basename(path)}
    if hair:
        ob=hair[0]; info['curves']=len(ob.data.curves); info['modifiers']=[m.name for m in ob.modifiers]
        return ob,info
    return None,info
pack_hair=None
def make_style_hair(density=110.0,style=1):
    """Robin's chosen hairstyle: high ponytail + two big face-framing strands from a centre part, copper
    (team/hair_style.py). Roots only inside the approved hairline (hairline-cm above the brow)."""
    import numpy as np, sys
    sys.path.insert(0,str(pathlib.Path('team').resolve())); import hair_gen, hair_style
    sd,P,head=hairline_field()
    if style>=3:                                  # style 3: the user's own density painting (refs/hair_paint_grid.txt) is the hair map
        import hair_paint
        Gp=hair_paint.load(); c_paint=np.array([0.0,-0.0895,1.4581])   # painter head centre (build 73 head export)
        sd_old=sd
        def sd(Pts,N=None):
            dens=hair_paint.density(Gp,(np.asarray(Pts)-c_paint)*1000)*(sd_old(Pts)>-25.0)   # guard: never on the face/jaw
            return (dens-0.5)*14.0
        density=135.0
    if style>=4:                                  # style 4: the user's drawn outline (refs/hair_outline.txt) is the hairline, exactly
        import hair_outline
        from mathutils.kdtree import KDTree
        c_paint=np.array([0.0,-0.0895,1.4581])
        L=[hair_outline.to_blender(l)/1000.0+c_paint for l in hair_outline.load()]
        A=np.concatenate([l[:-1] for l in L]); B=np.concatenate([l[1:] for l in L])
        me0=body.data; E=np.array([tuple(e.vertices) for e in me0.edges]); E=E[head[E[:,0]]&head[E[:,1]]]
        def segdist(p1,q1,p2,q2):          # vectorised closest distance between segments p1q1 (n) and p2q2 (n)
            d1=q1-p1; d2=q2-p2; r=p1-p2; a=(d1*d1).sum(1)+1e-12; e=(d2*d2).sum(1)+1e-12; f=(d2*r).sum(1); c=(d1*r).sum(1); b=(d1*d2).sum(1); den=a*e-b*b
            sP=np.where(den>1e-12,np.clip((b*f-c*e)/np.maximum(den,1e-12),0,1),0.0); t=(b*sP+f)/e
            sP=np.where(t<0,np.clip(-c/a,0,1),np.where(t>1,np.clip((b-c)/a,0,1),sP)); t=np.clip(t,0,1)
            x=p1+d1*sP[:,None]-p2-d2*t[:,None]; return np.sqrt((x*x).sum(1))
        blocked=np.zeros(len(E),bool); mid=(P[E[:,0]]+P[E[:,1]])/2; elen=np.linalg.norm(P[E[:,0]]-P[E[:,1]],axis=1)
        for a_,b_ in zip(A,B):
            near=np.nonzero(np.linalg.norm(mid-(a_+b_)/2,axis=1)<elen/2+np.linalg.norm(b_-a_)/2+0.004)[0]
            if len(near): blocked[near]|=segdist(P[E[near,0]],P[E[near,1]],np.repeat(a_[None],len(near),0),np.repeat(b_[None],len(near),0))<0.0025
        adj=[[] for _ in range(len(P))]
        for (u,v),bl in zip(E,blocked):
            if not bl: adj[u].append(v); adj[v].append(u)
        hv=np.nonzero(head)[0]; top=int(hv[np.argmax(P[hv,2])]); filled=np.zeros(len(P),bool); filled[top]=True; st=[top]
        while st:
            v=st.pop()
            for u in adj[v]:
                if not filled[u]: filled[u]=True; st.append(u)
        # active segments = the ones that really separate hair from skin; each knows which side is hair
        kd=KDTree(len(hv))
        for k,i in enumerate(hv): kd.insert(P[i],k)
        kd.balance(); side=np.zeros_like(A); act=np.zeros(len(A),bool)
        for k,(a_,b_) in enumerate(zip(A,B)):
            m=(a_+b_)/2; got=[hv[i] for _,i,_ in kd.find_range(m,0.012)]
            if not got: continue
            fi=[i for i in got if filled[i]]; ni=[i for i in got if not filled[i]]
            if fi and ni:
                t_=(b_-a_)/(np.linalg.norm(b_-a_)+1e-12); w=P[fi].mean(0)-P[ni].mean(0); w-=t_*np.dot(w,t_)
                side[k]=w/(np.linalg.norm(w)+1e-12); act[k]=True
        A2,B2,S2=A[act],B[act],side[act]
        fill_frac=float(filled[hv].mean()); outline_info={'segments':int(len(A)),'active':int(act.sum()),'filled_head_verts':int(filled[hv].sum()),'filled_frac':round(fill_frac,3)}
        if fill_frac>0.8: raise RuntimeError('Hair outline leaks (fill covers the face) '+str(outline_info))
        def sd(Pts,N=None):
            Pts=np.asarray(Pts); out=np.full(len(Pts),-30.0)
            for i0 in range(0,len(Pts),20000):
                Q=Pts[i0:i0+20000]; best=np.full(len(Q),1e9); sg=np.zeros(len(Q))
                for a_,b_,s_ in zip(A2,B2,S2):
                    ab=b_-a_; t=np.clip(((Q-a_)@ab)/(ab@ab+1e-12),0,1); c=a_+t[:,None]*ab; dv=Q-c; dd=np.linalg.norm(dv,axis=1)
                    upd=dd<best; best[upd]=dd[upd]; sg[upd]=np.sign(dv[upd]@s_+1e-12)
                # away from the line (> 4 mm) the fill decides: a wrong side guess can never leave a stray spot
                far=best>0.004
                if far.any():
                    sg[far]=[1.0 if filled[hv[kd.find(q)[1]]] else -1.0 for q in Q[far]]
                out[i0:i0+20000]=sg*best*1000
            return out
        hair_outline_info.update(outline_info)
    me=body.data; me.calc_loop_triangles()
    tris=np.array([tuple(t.vertices) for t in me.loop_triangles if all(head[list(t.vertices)])])
    T0,T1,T2=P[tris[:,0]],P[tris[:,1]],P[tris[:,2]]
    keep=sd((T0+T1+T2)/3)>(-3.0 if style<3 else -6.9 if style==3 else -12.0); tris,T0,T1,T2=tris[keep],T0[keep],T1[keep],T2[keep]
    area=np.linalg.norm(np.cross(T1-T0,T2-T0),axis=1)/2
    rng=np.random.default_rng(13); n_try=int(area.sum()*1e4*density)
    ti=rng.choice(len(tris),n_try,p=area/area.sum()); a=rng.random(n_try); b=rng.random(n_try); f=a+b>1; a[f]=1-a[f]; b[f]=1-b[f]
    R=T0[ti]+a[:,None]*(T1[ti]-T0[ti])+b[:,None]*(T2[ti]-T0[ti])
    d=sd(R); acc=rng.random(n_try)<(np.clip((d+0.5)/3.0,0,1) if style==1 else np.clip((d+1.0)/7.0,0,1)**1.5 if style==2 else (lambda t:t*t*(3-2*t))(np.clip((d/14.0+0.5-0.25)/0.5,0,1)) if style==3 else (lambda t:t*t*(3-2*t))(np.clip((d+1.0)/4.0,0,1)))   # style 2: hair thins out over ~7 mm at the border
    R=R[acc]; ti=ti[acc]; d=d[acc]
    hp=P[head]; ctr=hp.mean(0); z_top=hp[:,2].max(); y_back=hp[:,1].max()
    N=np.cross(T1[ti]-T0[ti],T2[ti]-T0[ti]); N/=np.linalg.norm(N,axis=1)[:,None]; N*=np.sign(np.sum(N*(R-ctr),axis=1))[:,None]
    eL=rig.matrix_world@rig.pose.bones['eye.L'].head; eR=rig.matrix_world@rig.pose.bones['eye.R'].head; xc=float((eL.x+eR.x)/2)
    # style 2 (chosen 29 Nov 2026, user's auburn reference): everything combed back from a centre part, flat to the scalp,
    # into a ponytail at the upper back of the head (lower than style 1), no front locks, dark auburn.
    want=np.array([xc,y_back-0.035,z_top-0.022]) if style==1 else np.array([xc,y_back+0.02,z_top-0.07]); hv=np.nonzero(head)[0]; q=P[hv][np.argmin(np.linalg.norm(P[hv]-want,axis=1))]
    tie=q+(q-ctr)/np.linalg.norm(q-ctr)*0.007
    ear_y=float(hairline_checks.get('ear_top_front_y',ctr[1]-0.005))
    info={'xc':xc,'tie':tie,'ctr':ctr,'y_split':ear_y+0.003}
    params=dict(front_depth_mm=32 if style==1 else -999,tail_dir=(0,0.75,0.55) if style==1 else (0,1.0,0.05),flat=0.0 if style in (1,4) else 1.0,volume_mm=6.0 if style>=4 else 0.0,baby_frac=0.12 if style<3 else 0.35,n_scalp=20,n_tail=30,tail_steps=34,tail_step=0.01,strand_steps=40,strand_step=0.009,guide_grid=0.008,wave_amp=0.012,clump=0.75,front_dup=3)
    paths,st=hair_style.build(body,R,N,d,info,rng,params)
    if style>=4:                                  # barber: cut every hair that crosses bare skin outside the user's line (the line itself is untouched)
        ns=params['n_scalp']; cand=[k for k,Pp in enumerate(paths) if len(Pp)>ns]
        cut=set()
        if cand:
            pts=np.concatenate([paths[k][1:ns] for k in cand]); owner=np.repeat(cand,ns-1)
            r0=np.array([paths[k][0] for k in cand]); near=np.abs(sd(r0))<30.0          # only hairs rooted near the line can cross it
            keep_pts=np.repeat(near,ns-1); dd=np.full(len(pts),10.0); dd[keep_pts]=sd(pts[keep_pts])
            cut=set(owner[dd<-1.5].tolist())
        paths=[Pp for k,Pp in enumerate(paths) if k not in cut]; st['barber_cut']=len(cut)
    if style>=3:                                  # follicular units: 1-3 hairs from the same spot, like a real scalp (~150k hairs)
        extra=[]
        for Pp in paths:
            if len(Pp)<6: continue
            for _ in range(rng.choice([0,1,2],p=[0.3,0.4,0.3])):
                t0=Pp[1]-Pp[0]; t0=t0/(np.linalg.norm(t0)+1e-12); o=rng.normal(0,1,3); o-=t0*np.dot(o,t0); o*=rng.uniform(0.00018,0.0004)/(np.linalg.norm(o)+1e-12)
                extra.append(Pp+o)
        paths=paths+extra; st['follicle_copies']=len(extra)
    ob=hair_gen.make_curves_object(paths,0.000042,0.000015,root_fade_mm=4.0 if style>=3 else 0.0)
    ob.data.materials.append(hair_gen.hair_material(0.62,1.0,tint=(1.0,0.5,0.25,1.0)) if style==1 else hair_gen.hair_material(0.85,1.0,color=(0.035,0.0045,0.0006),roughness=0.45))
    mw=ob.matrix_world.copy(); ob.parent=rig; ob.parent_type='BONE'; ob.parent_bone='head'; bpy.context.view_layer.update(); ob.matrix_world=mw
    if style>=2:                                   # hair elastic at the tie (hides where the strands converge)
        from mathutils import Vector as _V
        tail0=np.array([p_[min(len(p_)-1,info.get('n_scalp',20)+2)] for p_ in paths[:200] if len(p_)>25]).mean(0)
        ax=_V(tuple(tail0-tie)).normalized()
        bpy.ops.mesh.primitive_torus_add(major_radius=0.0085,minor_radius=0.0028,major_segments=32,minor_segments=10,location=tuple(tie+(tail0-tie)*0.15))
        band=bpy.context.object; band.name='Robin hair tie'; band.rotation_mode='QUATERNION'; band.rotation_quaternion=ax.to_track_quat('Z','Y')
        bm=bpy.data.materials.new('Robin hair tie'); bm.use_nodes=True; pb=bm.node_tree.nodes['Principled BSDF']
        pb.inputs['Base Color'].default_value=(0.03,0.012,0.008,1); pb.inputs['Roughness'].default_value=0.6; band.data.materials.append(bm)
        for pg in band.data.polygons: pg.use_smooth=True
        bpy.context.view_layer.update(); bmw=band.matrix_world.copy(); band.parent=rig; band.parent_type='BONE'; band.parent_bone='head'; bpy.context.view_layer.update(); band.matrix_world=bmw
    painted=paint_field(sd,[((lambda dd:np.clip(dd/2.5,0,1)) if style<3 else (lambda dd:np.clip((dd-3.0)/4.0,0,1)),(0.36,0.18,0.1) if style==1 else (0.2,0.07,0.04) if style==2 else (0.16,0.06,0.035),0.55 if style<3 else 0.45)],head)   # style 3: scalp tint only under dense hair
    Wv=np.zeros(len(P)); Wv[hv]=np.clip(sd(P[hv])/2.5,0,1); matte=scalp_matte(Wv)
    return ob,dict(st,outline=dict(hair_outline_info),strands=len(paths),points=int(sum(len(p) for p in paths)),tie=[round(float(x),3) for x in tie],scalp_tris=painted,matte=matte)
def make_long_hair(melanin=0.6,redness=1.0,density=70.0):
    """Long wavy hair with a centre part on the approved hairline (refs/hairline_*): Blender hair curves with the
    physically based Principled Hair BSDF (melanin), guides that fall with gravity and slide over the head and
    shoulders, clumped children, smooth waves. Parented to the head bone, so it turns and nods with her head."""
    import numpy as np, sys
    sys.path.insert(0,str(pathlib.Path('team').resolve())); import hair_gen
    sd,P,head=hairline_field()
    me=body.data; me.calc_loop_triangles()
    tris=np.array([tuple(t.vertices) for t in me.loop_triangles if all(head[list(t.vertices)])])
    T0,T1,T2=P[tris[:,0]],P[tris[:,1]],P[tris[:,2]]
    cen=(T0+T1+T2)/3; keep=sd(cen)>-3.0
    tris,T0,T1,T2=tris[keep],T0[keep],T1[keep],T2[keep]
    area=np.linalg.norm(np.cross(T1-T0,T2-T0),axis=1)/2
    rng=np.random.default_rng(9); n_try=int(area.sum()*1e4*density)
    ti=rng.choice(len(tris),n_try,p=area/area.sum()); a=rng.random(n_try); b=rng.random(n_try); f=a+b>1; a[f]=1-a[f]; b[f]=1-b[f]
    R=T0[ti]+a[:,None]*(T1[ti]-T0[ti])+b[:,None]*(T2[ti]-T0[ti])
    d=sd(R); dens=np.clip((d+0.5)/3.5,0,1)
    eL=rig.matrix_world@rig.pose.bones['eye.L'].head; eR=rig.matrix_world@rig.pose.bones['eye.R'].head; xc=float((eL.x+eR.x)/2)
    hp=P[head]; ctr=hp.mean(0); z_top=hp[:,2].max(); y_back=hp[:,1].max()
    crown=np.array([xc,y_back-0.045,z_top-0.012])
    part=(np.abs(R[:,0]-xc)<0.0015)&(R[:,1]<crown[1])&(R[:,2]>z_top-0.05)
    acc=(rng.random(n_try)<dens)&~part
    R=R[acc]; ti=ti[acc]
    N=np.cross(T1[ti]-T0[ti],T2[ti]-T0[ti]); N/=np.linalg.norm(N,axis=1)[:,None]
    N*=np.sign(np.sum(N*(R-ctr),axis=1))[:,None]
    params=dict(steps=48,step=0.011,guide_grid=0.010,wave_amp=0.016,clump=0.55)
    paths,ng=hair_gen.grow_hair(body,R,N,xc,crown,params,rng)
    ob=hair_gen.make_curves_object(paths,0.00004,0.000015)
    ob.data.materials.append(hair_gen.hair_material(melanin,redness))
    mw=ob.matrix_world.copy(); ob.parent=rig; ob.parent_type='BONE'; ob.parent_bone='head'; bpy.context.view_layer.update(); ob.matrix_world=mw
    # scalp under the hair: hair-coloured and matte, so the parting and gaps never show bright skin
    def scalp_w(d): return np.clip(d/2.5,0,1)
    painted=paint_field(sd,[(scalp_w,(0.5,0.33,0.26),0.45)],head)
    Nv=np.array([tuple(v.normal) for v in me.vertices]); Wv=np.zeros(len(P)); hv=np.nonzero(head)[0]; Wv[hv]=np.clip(sd(P[hv])/2.5,0,1)
    matte=scalp_matte(Wv)
    return ob,{'strands':len(paths),'guides':ng,'points':int(sum(len(p) for p in paths)),'melanin':melanin,'redness':redness,'scalp_tris':painted,'matte':matte}
def make_hair(amount,length_mm=5.0):
    """Short test hair (buzz length) with the user's reference hairline (refs/hairline_side.json): real strands,
    soft irregular hairline from a density field (no mesh edge), baby hairs on the border, darker scalp under the
    hair, combed from the crown. Each strand takes the bone weights of the scalp under it (moves with the head)."""
    import numpy as np, math, random
    from mathutils import noise
    ref=json.load(open('refs/hairline_side.json'))
    poly=np.array(ref['hair_region_px'],float); lm=ref['landmarks_px']
    me=body.data; P=body_world()
    gid=body.vertex_groups['body'].index
    skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
    eyez=float((rig.matrix_world@rig.pose.bones['eye.L'].head).z)
    head=skin&(P[:,2]>eyez-0.07)
    z_top=P[head][:,2].max(); hp=P[head&(P[:,2]>eyez-0.02)]
    y_back=hp[:,1].max(); tipv=P[head&(P[:,2]<eyez)&(P[:,2]>eyez-0.06)]; y_tip=tipv[:,1].min()
    sy=(y_back-y_tip)/(lm['nose_tip'][0]-lm['head_back'][0]); sz=(z_top-eyez)/(lm['eye'][1]-lm['head_top'][1])
    mm_per_px=(sy+sz)/2*1000
    def to_px(Y,Z): return np.c_[lm['nose_tip'][0]-(Y-y_tip)/sy, lm['head_top'][1]+(z_top-Z)/sz]
    A=poly; B=np.roll(poly,-1,axis=0)
    def signed_mm(Q):
        x,y=Q[:,0][:,None],Q[:,1][:,None]
        cond=((A[:,1]>y)!=(B[:,1]>y))
        xint=(B[:,0]-A[:,0])*(y-A[:,1])/(B[:,1]-A[:,1]+1e-12)+A[:,0]
        inside=(np.sum(cond&(x<xint),axis=1)%2)==1
        AB=B-A; t=np.clip(((x-A[:,0])*AB[:,0]+(y-A[:,1])*AB[:,1])/(AB**2).sum(1),0,1)
        dx=A[:,0]+t*AB[:,0]-x; dy=A[:,1]+t*AB[:,1]-y; d=np.sqrt(dx*dx+dy*dy).min(1)*mm_per_px
        return np.where(inside,d,-d)
    def density(Pts):
        sd=signed_mm(to_px(Pts[:,1],Pts[:,2]))
        nz=np.array([noise.noise(Vector(tuple(p*260))) for p in Pts])
        sd2=sd+nz*1.6
        return np.clip((sd2+0.5)/4.0,0,1)**1.4, sd
    me.calc_loop_triangles()
    tris=np.array([tuple(t.vertices) for t in me.loop_triangles if all(head[list(t.vertices)])])
    T0,T1,T2=P[tris[:,0]],P[tris[:,1]],P[tris[:,2]]
    area=np.linalg.norm(np.cross(T1-T0,T2-T0),axis=1)/2
    cen=(T0+T1+T2)/3; dc,_=density(cen); keep=dc>0.001
    # keep triangles near the region too (border band)
    sdc=signed_mm(to_px(cen[:,1],cen[:,2])); keep=sdc>-3.0
    tris,T0,T1,T2,area=tris[keep],T0[keep],T1[keep],T2[keep],area[keep]
    rng=np.random.default_rng(5)
    n_try=int(area.sum()*1e4*240*amount)        # ~150 hairs per cm2 at full density
    tri_i=rng.choice(len(tris),n_try,p=area/area.sum())
    a=rng.random(n_try); b=rng.random(n_try); f=a+b>1; a[f]=1-a[f]; b[f]=1-b[f]
    R=T0[tri_i]+a[:,None]*(T1[tri_i]-T0[tri_i])+b[:,None]*(T2[tri_i]-T0[tri_i])
    dens,sd=density(R); acc=rng.random(n_try)<dens
    baby=(sd>-1.5)&(sd<2.0)&(rng.random(n_try)<0.6)&(rng.random(n_try)<np.clip(0.35+0.0*sd,0,1)*3)
    acc=acc|(baby&(rng.random(n_try)<0.25))
    R=R[acc]; tri_i=tri_i[acc]; baby=baby[acc]; a=a[acc]; b=b[acc]; n=len(R)
    N=np.cross(T1[tri_i]-T0[tri_i],T2[tri_i]-T0[tri_i]); N/=np.linalg.norm(N,axis=1)[:,None]
    ctr=P[head].mean(0); N*=np.sign(np.sum(N*(R-ctr),axis=1))[:,None]
    crown=np.array([ctr[0],y_back-0.045,z_top-0.012])
    v=R-crown; t=v-N*np.sum(v*N,axis=1)[:,None]; t/=np.linalg.norm(t,axis=1)[:,None]+1e-9
    swirl=np.exp(-np.linalg.norm(v,axis=1)/0.03)[:,None]; t=t+np.cross(N,t)*0.8*swirl; t/=np.linalg.norm(t,axis=1)[:,None]+1e-9   # crown whorl
    g=np.array([0,0,-1.0]); gt=g-N*(N@g)[:,None]; gt/=np.linalg.norm(gt,axis=1)[:,None]+1e-9
    sidef=np.clip((crown[2]-R[:,2])/0.07,0,1)[:,None]
    d=t+gt*0.7*sidef+rng.normal(0,0.12,(n,3)); d-=N*np.sum(d*N,axis=1)[:,None]; d/=np.linalg.norm(d,axis=1)[:,None]
    L=np.where(baby,rng.uniform(1.8,3.2,n),rng.uniform(0.8,1.2,n)*length_mm)/1000
    rad=np.where(baby,rng.uniform(0.015,0.025,n),rng.uniform(0.036,0.05,n))/1000
    rings=[R-N*0.0003, R+N*0.00005]
    p=rings[-1].copy()
    for lift in (22,10,3):
        st=d*math.cos(math.radians(lift))+N*math.sin(math.radians(lift)); p=p+st*(L/3)[:,None]; rings.append(p.copy())
    nr=len(rings); rf=[1,1,0.75,0.45,0.15]
    verts=np.zeros((n,nr,3,3))
    for k,C in enumerate(rings):
        nxt=rings[min(k+1,nr-1)]-rings[max(k-1,0)]; nxt/=np.linalg.norm(nxt,axis=1)[:,None]+1e-12
        u=np.cross(nxt,N); u/=np.linalg.norm(u,axis=1)[:,None]+1e-12; w=np.cross(nxt,u)
        for j in range(3):
            an=2*math.pi*j/3; verts[:,k,j]=C+(u*math.cos(an)+w*math.sin(an))*(rad*rf[k])[:,None]
    V=verts.reshape(-1,3); per=nr*3
    faces=[]
    base=(np.arange(n)*per)[:,None]
    for k in range(nr-1):
        for j in range(3):
            a0=k*3+j; a1=k*3+(j+1)%3
            faces.append(np.c_[base+a0,base+a1,base+a1+3,base+a0+3])
    F=np.concatenate(faces,axis=0)
    hm=bpy.data.meshes.new('Robin hair test'); hm.vertices.add(len(V)); hm.vertices.foreach_set('co',V.ravel())
    hm.loops.add(F.size); hm.loops.foreach_set('vertex_index',F.ravel())
    hm.polygons.add(len(F)); hm.polygons.foreach_set('loop_start',np.arange(0,F.size,4)); hm.polygons.foreach_set('loop_total',np.full(len(F),4))
    hm.update(); hm.validate()
    basecol=np.array([(c/255)**2.2 for c in (0x8C,0x6A,0x45)])
    vary=rng.uniform(0.82,1.18,n)*np.where(baby,1.25,1.0)
    shade=np.array([0.55,0.7,0.95,1.1,1.2])
    C=(basecol[None,None,:]*vary[:,None,None]*shade[None,:,None])
    C=np.repeat(C[:,:,None,:],3,axis=2).reshape(-1,3); C=np.clip(C,0,1)
    ca=hm.color_attributes.new('hair_col','FLOAT_COLOR','POINT'); ca.data.foreach_set('color',np.c_[C,np.ones(len(C))].ravel())
    ob=bpy.data.objects.new('Robin | hair (test)',hm); bpy.context.scene.collection.objects.link(ob)
    ob.parent=rig; ob.matrix_parent_inverse=rig.matrix_world.inverted()
    mat=bpy.data.materials.new('Robin hair'); mat.use_nodes=True; nt=mat.node_tree; bs=nt.nodes['Principled BSDF']
    at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='hair_col'; nt.links.new(at.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value=0.58; bs.inputs['Specular IOR Level'].default_value=0.12
    hm.materials.append(mat)
    # bone weights from the nearest scalp vertex of each strand
    tv=tris[tri_i]; pick=np.where(a>b,np.where(a>1-a-b,tv[:,1],tv[:,0]),np.where(b>1-a-b,tv[:,2],tv[:,0]))
    gname={g.index:g.name for g in body.vertex_groups}; bones=set(rig.data.bones.keys())
    order=np.argsort(pick); sp=pick[order]; cuts=np.r_[0,np.nonzero(np.diff(sp))[0]+1,len(sp)]
    groups={}
    for c0,c1 in zip(cuts[:-1],cuts[1:]):
        vi=int(sp[c0]); hairs=order[c0:c1]; idx=(hairs[:,None]*per+np.arange(per)[None,:]).ravel().tolist()
        for gg in me.vertices[vi].groups:
            nm=gname[gg.group]
            if nm not in bones or gg.weight<=0: continue
            vg=groups.get(nm) or ob.vertex_groups.new(name=nm); groups[nm]=vg; vg.add(idx,gg.weight,'REPLACE')
    am=ob.modifiers.new('robin_hair_rig','ARMATURE'); am.object=rig
    # darker scalp under the hair
    Wv=np.zeros(len(P)); hv=np.nonzero(head)[0]; dv,_=density(P[hv]); Wv[hv]=dv
    painted=paint_vertex_layer(Wv,(0.30,0.22,0.16),0.8); matte=scalp_matte(Wv)
    return ob,{'strands':int(n),'baby':int(baby.sum()),'verts':int(len(V)),'groups':len(groups),'scalp_tris_painted':painted,'scalp_matte':matte,'mm_per_px':round(mm_per_px,3)}
hair_obj=None;hair_info={}
blink_keys={}
lid_info={}
if brow_look['lash-guide']>0:
    LM=lid_margins(); lid_info={b:{'upper':len(v['upper']),'lower':len(v['lower'])} for b,v in LM.items()}
    print('ROBIN: lid margins',lid_info)
lash_obj=None;lash_info={}
if brow_look['lashes']>0:
    lash_obj,lash_info=make_lashes(brow_look['lashes'])
    if lash_obj: lash_info['rest_gap']=lash_gap(lash_obj,lash_info['_roots'])
    print('ROBIN: lashes',{k:v for k,v in lash_info.items() if k not in ('_roots','_meta')})
if brow_look['lid-thick']>0:
    lash_info['lid_thick']=thicken_lid_margins(brow_look['lid-thick']); print('ROBIN: lid margins thicker',lash_info['lid_thick'])
if brow_look['eyeliner']>0:
    lash_info['eyeliner']=eyeliner(brow_look['eyeliner']); print('ROBIN: eyeliner',lash_info['eyeliner'])
if brow_look['blink-shape']>0:
    blink_keys,bi_=blink_shapes(); blink_info.update(bi_)
    if lash_obj:
        for kb in blink_keys.values(): kb.value=1.0
        bpy.context.view_layer.update(); blink_info['inside_before_fix']=lash_inside(lash_obj); blink_info['closed_check_before']=blink_check()
        for kb in blink_keys.values(): kb.value=0.0
        bpy.context.view_layer.update()
        blink_info['collision_moved']=lash_collision_fix(blink_keys)
        for kb in blink_keys.values(): kb.value=1.0
        bpy.context.view_layer.update(); blink_info['inside_after_fix']=lash_inside(lash_obj); blink_info['closed_check']=blink_check()
        for kb in blink_keys.values(): kb.value=0.0
        bpy.context.view_layer.update(); blink_info['open_check']=blink_check(); blink_info['inside_open']=lash_inside(lash_obj)
    print('ROBIN: blink shape',{k:v for k,v in blink_info.items() if k not in ('table',)})
brow_obj=None;brow_info={}
if brow_look['brows']>0:
    brow_obj,brow_info=make_brows(brow_look['brows'],brow_look['brow-shade']); brow_info['rest_gap']=brow_gap(brow_obj)
    print('ROBIN: brows',brow_info)
if brow_look['hair-guide']>0:
    hair_info['guide']=hair_guide(); print('ROBIN: hair guide',hair_info['guide'])
if brow_look['hair-style']>0:
    hair_obj,hair_info=make_style_hair(style=int(brow_look['hair-style'])); print('ROBIN: style hair',hair_info)
dress_objs,dress_info=[],{}
if brow_look.get('save-base',0)>0:                # Robin ready (body, rig, eyes, brows, lashes), saved once: clothes are tried on it quickly elsewhere
    try:
        bpy.ops.file.make_paths_relative()
        _bp=pathlib.Path(os.environ.get('ROBIN_OUT','build/robin-start')).resolve()/'robin_base.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(_bp),compress=True,copy=True)
        print('ROBIN: base saved',round(os.path.getsize(str(_bp))/1e6,1),'MB')
        if os.path.getsize(str(_bp))>95e6: _bp.unlink(); print('ROBIN: base too big for git, removed')
    except Exception as e: print('ROBIN: base save error |',e)
if brow_look.get('torso-export',0)>0:             # torso for the user's dress-outline painter (before any dress mask)
    sys.path.insert(0,str(pathlib.Path('team').resolve())); import garment_dress
    _o=pathlib.Path(os.environ.get('ROBIN_OUT','build/robin-start')).resolve(); _o.mkdir(parents=True,exist_ok=True)
    print('ROBIN: torso export',garment_dress.export_torso(body,rig,str(_o/'torso_mesh.json')))
if brow_look.get('dress',0)>0:                    # Robin's summer dress (separate objects, cloth skirt), step 1
    sys.path.insert(0,str(pathlib.Path('team').resolve())); import garment_dress
    if brow_look['dress']==3: os.environ['ROBIN_DRESS_NOMASK']='1'
    garment_dress.SKIRT_DROP=brow_look.get('skirt-drop',0)/100.0     # cm -> m
    if brow_look['dress']>=9: garment_dress.TENSION='refs/dress_tension_v1.txt'   # dress=9: v8 + the user's tension arc under the bust      # check: dress without the skin mask
    try: dress_objs,dress_info=(garment_dress.build_v10 if brow_look['dress']>=10 else garment_dress.build_v8 if brow_look['dress']>=8 else garment_dress.build_v7 if brow_look['dress']>=7 else garment_dress.build_v6 if brow_look['dress']>=6 else garment_dress.build_v5 if brow_look['dress']>=5 else garment_dress.build_v3 if brow_look['dress']>=4 else garment_dress.build_v2 if brow_look['dress']>=2 else garment_dress.build)(body,rig); print('ROBIN: dress',dress_info)
    except Exception:
        import traceback
        for ln in traceback.format_exc().splitlines(): print('ROBIN: dress error |',ln)
        raise
if brow_look['hair-pack']>0:
    pack_hair,hp_info=apply_pack_hair(brow_look['hair-pack']); hair_info['pack']=hp_info; print('ROBIN: pack hair',hp_info)
if brow_look['hair-long']>0:
    hair_obj,hair_info=make_long_hair(brow_look['hair-melanin'] or 0.6,brow_look['hair-red'] or 1.0); print('ROBIN: long hair',hair_info)
if brow_look['hair']>0:
    hair_obj,hair_info=make_hair(brow_look['hair'],brow_look['hair-len'] or 5.0); print('ROBIN: hair',hair_info)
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
if lash_obj:
    rest()
    for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg)
    lash_info['inside_closed_before']=lash_inside(lash_obj)
    rest()
    if brow_look['lash-fix']!=0:
        lash_info['fix_angles']=lash_close_fix(lash_obj,lash_info['_meta'],up_deg=30*brow_look['lash-fix'],low_deg=15*brow_look['lash-fix'])
        for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg)
        lash_info['inside_closed_after']=lash_inside(lash_obj)
        lash_info['fix_key_values']=[round(k.value,3) for k in lash_obj.data.shape_keys.key_blocks[1:]]
        rest(); lash_info['inside_open_after']=lash_inside(lash_obj)
        lash_info['fix_key_values_open']=[round(k.value,3) for k in lash_obj.data.shape_keys.key_blocks[1:]]
    print('ROBIN: lash inside',{k:lash_info.get(k) for k in ('inside_closed_before','inside_closed_after','inside_open_after','fix_key_values')})
    for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg)
    lash_info['blink_gap']=lash_gap(lash_obj,lash_info['_roots']); print('ROBIN: lashes in a blink',lash_info['blink_gap'])
if brow_obj:
    rest()
    for names,axis,deg in [(('head',),'Z',20),(('jaw',),'X',12)]:
        if all(n in rig.pose.bones for n in names): turn(names,axis,deg)
    brow_info['posed_gap']=brow_gap(brow_obj)
    scene.render.filepath=str(out/'face_brow_pose.png'); bpy.ops.render.render(write_still=True)
    print('ROBIN: brows in a pose',brow_info['posed_gap'])
rest()
print('ROBIN: motion test renders done (saved .blend stays in rest pose)')
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=16
scene.render.threads_mode='AUTO'
scene.render.resolution_x=scene.render.resolution_y=600
scene.cycles.use_denoising=True
if hair_obj:   # hair: more samples and an edge-keeping denoiser (the default one smeared the strands)
    scene.cycles.samples=40; scene.cycles.denoising_prefilter='ACCURATE'; scene.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
world=scene.world or bpy.data.worlds.new('World'); scene.world=world; world.use_nodes=True
bg=world.node_tree.nodes.get('Background'); bg.inputs[0].default_value=(0.55,0.55,0.58,1); bg.inputs[1].default_value=0.45
bpy.ops.object.light_add(type='AREA',location=(center.x-1.2,center.y-2.5,hi.z+0.3)); key=bpy.context.object
key.data.energy=350; key.data.size=2.5; key.rotation_euler=(center-key.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(out/'face_skin.png')
if not hair_obj: bpy.ops.render.render(write_still=True)
head_box=[p for p in pts if p.z>head_lo]
hy0,hy1=min(p.y for p in head_box),max(p.y for p in head_box)
face_c=Vector((center.x,(hy0+hy1)/2,(hi.z+head_lo)/2))
cam.data.ortho_scale=max(hi.z-head_lo,hy1-hy0)*1.15
# Studio light for judging shape: dim ambient, key from above-front-left (shadow under the jaw),
# soft fill from the right, rim from behind to separate jaw and neck.
bg.inputs[1].default_value=0.12
key.location=face_c+Vector((-1.3,-1.6,1.5)); key.rotation_euler=(face_c-key.location).to_track_quat('-Z','Y').to_euler()
key.data.energy=420; key.data.size=1.2
bpy.ops.object.light_add(type='AREA',location=face_c+Vector((1.8,-1.4,0.2))); fill=bpy.context.object
fill.data.energy=90; fill.data.size=2.0; fill.rotation_euler=(face_c-fill.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.light_add(type='AREA',location=face_c+Vector((0.9,1.8,0.9))); rim=bpy.context.object
rim.data.energy=260; rim.data.size=0.8; rim.rotation_euler=(face_c-rim.location).to_track_quat('-Z','Y').to_euler()
for view,direction in (('face_front_skin',(0,-1,0)),('face_side_skin',(-1,0,0)),('face_34_skin',(0.7071,-0.7071,0)))+((('face_back_skin',(0,1,0)),('face_back34_skin',(-0.7071,0.7071,0)),('face_top_skin',(0,-0.02,1)))[:1 if hair_obj else 3] if (hair_obj or brow_look['hair-guide']>0) else ()):
    cam.location=face_c+Vector(direction)*4
    cam.rotation_euler=(face_c-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/(view+'.png')); bpy.ops.render.render(write_still=True)
head_pts=[p for p in pts if p.z>head_lo+0.3*(hi.z-head_lo)]
tip=min(head_pts,key=lambda p:p.y)
nose_c=Vector((center.x,tip.y,tip.z+0.01))
cam.data.ortho_scale=0.16
cam.location=nose_c+Vector((-4,0,0)); cam.rotation_euler=(nose_c-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(out/'face_nose_side_skin.png')
if not hair_obj: bpy.ops.render.render(write_still=True)
cam.data.ortho_scale=0.13
close_c=Vector((center.x,tip.y,tip.z+0.005))
cam.location=close_c+Vector((0,-4,0)); cam.rotation_euler=(close_c-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(out/'face_close_skin.png'); bpy.ops.render.render(write_still=True)
if (lash_obj and not hair_obj) or brow_look['lash-guide']>0:
    eyeL=rig.matrix_world@rig.pose.bones['eye.L'].head
    ec=Vector((eyeL.x,tip.y,eyeL.z+0.002)); cam.data.ortho_scale=0.05
    if brow_look['lash-guide']>0 and 'eye.L' in LM:
        m=LM['eye.L']; Pm=m['P']
        lid_info['eye_close_px']={k:[[round(300+(Pm[v][0]-ec.x)/0.05*600,1),round(300-(Pm[v][2]-ec.z)/0.05*600,1)] for v in m[k]] for k in ('upper','lower')}
    cam.location=ec+Vector((0,-4,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_close_skin.png'); bpy.ops.render.render(write_still=True)
    cam.location=ec+Vector((2.83,-2.83,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_34_skin.png'); bpy.ops.render.render(write_still=True)
    if brow_look['blink-search']>0:
        table=[]
        for pivot in ('head','eye'):
            for up in (30,35,40,45,50):
                for low in (-6,-10,-14):
                    rest(); blink_pose(up,low,pivot); r=blink_check()
                    table.append({'pivot':pivot,'up':up,'low':low,'open':max(v['open_pct'] for v in r.values()),'poke':max(v['poke_mm'] for v in r.values())})
        rest(); blink_info['open_rest']=blink_check()
        closed=[t for t in table if t['open']<=0.5] or sorted(table,key=lambda t:t['open'])[:3]
        best=min(closed,key=lambda t:(t['poke'],t['up']))
        blink_info['table']=table; blink_info['best']=best; print('ROBIN: blink best',best)
        old_t=[t for t in table if t['pivot']=='head' and t['up']==35 and t['low']==-10][0]; blink_info['old_test']=old_t
        for tag,t in (('old',old_t),('best',best)):
            rest(); blink_pose(t['up'],t['low'],t['pivot'])
            cam.location=ec+Vector((0,-4,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(out/('eye_blink_%s.png'%tag)); bpy.ops.render.render(write_still=True)
            cam.location=ec+Vector((2.83,-2.83,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(out/('eye_blink34_%s.png'%tag)); bpy.ops.render.render(write_still=True)
            cam.location=ec+Vector((-4,0,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(out/('eye_blinkside_%s.png'%tag)); bpy.ops.render.render(write_still=True)
        rest()
    for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg)
    cam.location=ec+Vector((0,-4,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_blink_skin.png'); bpy.ops.render.render(write_still=True)
    cam.location=ec+Vector((2.83,-2.83,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_blink34_skin.png'); bpy.ops.render.render(write_still=True)
    es=Vector((eyeL.x,eyeL.y-0.006,eyeL.z)); cam.location=es+Vector((4,0,0)); cam.rotation_euler=(es-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_blinkside_skin.png'); bpy.ops.render.render(write_still=True)
    rest()
    if blink_keys:
        for tag,val in (('half',0.5),('closed',1.0)):
            for kb in blink_keys.values(): kb.value=val
            bpy.context.view_layer.update()
            cam.location=ec+Vector((0,-4,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
            scene.render.filepath=str(out/('eye_shape_%s.png'%tag)); bpy.ops.render.render(write_still=True)
            if tag=='closed':
                cam.location=ec+Vector((2.83,-2.83,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
                scene.render.filepath=str(out/'eye_shape_closed34.png'); bpy.ops.render.render(write_still=True)
                cam.location=es+Vector((4,0,0)); cam.rotation_euler=(es-cam.location).to_track_quat('-Z','Y').to_euler()
                scene.render.filepath=str(out/'eye_shape_closedside.png'); bpy.ops.render.render(write_still=True)
        for kb in blink_keys.values(): kb.value=0.0
        bpy.context.view_layer.update()
    rest()
    for names,axis,deg in motion_tests['face_blink']: turn(names,axis,deg*0.5)
    cam.location=ec+Vector((0,-4,0)); cam.rotation_euler=(ec-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'eye_halfblink_skin.png'); bpy.ops.render.render(write_still=True)
    rest()
cam.data.ortho_scale=(hi.z-head_lo)*1.1

cam.data.ortho_scale=max(hi.z-lo.z,(hi.x-lo.x)*800/540)*1.1
cam.location=center+Vector((0,-4,0)); cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=540; scene.render.resolution_y=800
scene.render.filepath=str(out/'front_skin.png'); bpy.ops.render.render(write_still=True)
if hair_obj or dress_objs:
    for nm,dv in (('side_skin',(1,0,0)),('back_skin',(0,1,0))):
        cam.location=center+Vector(dv)*4; cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(nm+'.png')); bpy.ops.render.render(write_still=True)
if dress_objs:                                    # closer dress views: from the knees to the chin
    vt,vb=(0.30,0.40) if dress_info.get('version')==10 else (0.22,0.30)      # the base dress goes from the neck to the knees
    zc=(dress_info['crotch_z']-vb+dress_info['apex_z']+vt)/2; dc=Vector((center.x,center.y,zc))
    cam.data.ortho_scale=(dress_info['apex_z']+vt-(dress_info['crotch_z']-vb))*1.05
    scene.render.resolution_x=700; scene.render.resolution_y=800
    for nm,dv in (('dress_front',(0,-1,0)),('dress_34',(0.7071,-0.7071,0)),('dress_side',(1,0,0)),('dress_back',(0,1,0))):
        cam.location=dc+Vector(dv)*4; cam.rotation_euler=(dc-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(nm+'.png')); bpy.ops.render.render(write_still=True)
    os_=cam.data.ortho_scale; cz=Vector((center.x,center.y,(dress_info['waist_z']+dress_info['apex_z'])/2+0.02)); cam.data.ortho_scale=0.42
    for nm,dv in (('dress_close34',(0.7071,-0.7071,0)),('dress_closeback',(-0.5,0.866,0))):   # close-ups of the fabric
        cam.location=cz+Vector(dv)*4; cam.rotation_euler=(cz-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(nm+'.png')); bpy.ops.render.render(write_still=True)
    cam.data.ortho_scale=os_
    # check view: the dress alone (body hidden), front
    hidden=[o for o in scene.objects if o.type=='MESH' and o not in dress_objs and not o.hide_render]
    for o in hidden: o.hide_render=True
    cam.location=dc+Vector((0,-4,0)); cam.rotation_euler=(dc-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'dress_only.png'); bpy.ops.render.render(write_still=True)
    cam.location=dc+Vector((0.7071,-0.7071,0))*4; cam.rotation_euler=(dc-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(out/'dress_only34.png'); bpy.ops.render.render(write_still=True)
    for o in hidden: o.hide_render=False
print('ROBIN: skin renders done')
if brow_look.get('glb',0)>0:                      # light GLB of Robin for the phone viewer
    try: print('ROBIN: glb',robin_glb.export(str(out/'robin.glb'),body,eyes,brow_obj if 'brow_obj' in globals() else None,lash_obj,hair_obj,dress_objs))
    except Exception:
        import traceback
        for ln in traceback.format_exc().splitlines(): print('ROBIN: glb error |',ln)
# Head and face proportions measured on the mesh, in units of H = eye centre to chin bottom.
def face_ratios():
    mw=rig.matrix_world
    eye=[(mw@rig.pose.bones[n].head) for n in ('eye.L','eye.R')]
    ez=(eye[0].z+eye[1].z)/2; ey=(eye[0].y+eye[1].y)/2
    head=[p for p in pts if p.z>head_lo]
    tipp=min((p for p in head if p.z<ez),key=lambda p:p.y)
    skin=set(i for i,v in enumerate(body.data.vertices) if any(g.group==body.vertex_groups['body'].index for g in v.groups))
    mid=[pts[i] for i in skin if pts[i].z>head_lo and abs(pts[i].x-center.x)<0.02]
    bins={}
    for p in mid:
        k=int((tipp.z-p.z)/0.002)
        if k>=0: bins[k]=min(bins.get(k,9),p.y)
    chin=None
    # Chin bottom: lowest midline point still in front (< 4 cm behind the nose tip) before the outline jumps back to the neck.
    last=None
    for k in range(15,140):
        if k not in bins: continue
        if bins[k]-tipp.y>0.06: break
        if bins[k]-tipp.y<0.04: last=k
    if last is not None: chin=tipp.z-last*0.002
    profile=[[k*0.2,round((bins[k]-tipp.y)*100,2)] for k in range(0,140) if k in bins]
    if chin is None: return {'error':'chin not found','profile_mm_cm':profile,'mid_count':len(mid)}
    H=ez-chin
    band=lambda z0,z1:[p for p in head if z0<=p.z<=z1]
    width=lambda ps:(max(p.x for p in ps)-min(p.x for p in ps)) if ps else 0
    top=max(p.z for p in head)
    brow=band(ez+0.12*H,ez+0.22*H)
    skull_len=max(p.y for p in brow)-min(p.y for p in brow)
    skull_w=max(width(band(ez+f*H,ez+f*H+0.004)) for f in (0.3,0.36,0.42,0.48,0.54,0.6))
    cheek_w=width([p for p in band(ez-0.18*H,ez-0.14*H) if p.y<ey+0.035])
    mouth_w=width(band(ez-0.65*H,ez-0.61*H))
    neck_w=width(band(chin-0.25*H,chin-0.21*H))
    r=lambda v:round(v/H,3)
    # Ricketts E-line: nose tip to chin; lips should sit behind it (real reference: upper 0.066, lower 0.039 of the line length).
    def front_min(k0,k1):
        ks=[k for k in range(k0,k1+1) if k in bins]
        k=min(ks,key=lambda k:bins[k]); return k*0.2,(bins[k]-tipp.y)*100
    # Chin point of the E-line = where a line from the nose tip touches the chin (smallest backward slope).
    chin_ks=[k for k in range(15,(last or 35)+1) if k in bins]
    kp=min(chin_ks,key=lambda k:(bins[k]-tipp.y)/(k*0.002))
    pz,py=kp*0.2,(bins[kp]-tipp.y)*100; uz,uy=front_min(6,11); lz,ly=front_min(11,17)
    Lline=(pz**2+py**2)**0.5
    behind=lambda z,y:((-py)*z-(pz)*(-y))/Lline/Lline
    eline={'eline_upper':round(behind(uz,uy),3),'eline_lower':round(behind(lz,ly),3),'eline_length_cm':round(Lline,2),
           'midline_profile_cm':[[round(k*0.2,1),round((bins[k]-tipp.y)*100,2)] for k in range(0,(last or 35)+1) if k in bins]}
    return {'H_cm':round(H*100,2),'top_to_eye':r(top-ez),'skull_length':r(skull_len),'skull_width':r(skull_w),
            'cheek_width':r(cheek_w),'mouth_level_width':r(mouth_w),'neck_width':r(neck_w),
            **eline,
            'reference':{'top_to_eye':1.04,'skull_length':2.01,'skull_width':1.33,'cheek_width':1.17,'mouth_level_width':1.10,'neck_width':0.85,'eline_upper':0.066,'eline_lower':0.039}}
try: ratios=face_ratios()
except Exception as exc: ratios={'error':repr(exc)}
print('ROBIN: face ratios',ratios)
# Head export for the user's hairline painter (small JSON: head + upper neck, base-mesh vertex ids, current hairline field).
if brow_look.get('head-export',0)>0:
    import numpy as np
    try:
        sd_fn,Ph,headm=hairline_field()
        eL=rig.matrix_world@rig.pose.bones['eye.L'].head; eyez=float(eL.z)
        me=body.data; me.calc_loop_triangles()
        gid=body.vertex_groups['body'].index
        skin=np.array([any(g.group==gid and g.weight>0.5 for g in v.groups) for v in me.vertices])
        sel=skin&(Ph[:,2]>eyez-0.17)
        tris=[tuple(t.vertices) for t in me.loop_triangles if all(sel[list(t.vertices)])]
        used=sorted(set(i for t in tris for i in t)); remap={v:k for k,v in enumerate(used)}
        Q=Ph[used]; c=Q.mean(0); sdv=sd_fn(Q)
        exp={'ids':used,'pos':np.round((Q-c)*1000,1).tolist(),'tri':[[remap[i] for i in t] for t in tris],
             'sd_mm':np.round(sdv,1).tolist(),'center_m':c.round(4).tolist(),'eye_z_mm':round((eyez-c[2])*1000,1),
             'xc_mm':round((float(eL.x+(rig.matrix_world@rig.pose.bones['eye.R'].head).x)/2-c[0])*1000,1)}
        (out/'head_mesh.json').write_text(json.dumps(exp,separators=(',',':')))
        print('ROBIN: head export',len(used),'verts',len(tris),'tris')
    except Exception as exc: print('ROBIN: head export failed',repr(exc))
(out/'metrics.json').write_text(json.dumps({'requested_controls':plan,'mpfb_gender':macro['gender'],'visible_body_bounds_cm':[round(v*100,2) for v in hi-lo],'bones':len(rig.data.bones),'mesh':body.name,'face':face_plan,'face_ratios':ratios,'head_fit':head_fit_info,'brows':brow_info,'lashes':{k:v for k,v in lash_info.items() if k not in ('_roots','_meta')},'lid_margin':lid_info,'blink':blink_info,'hair':hair_info,'neck':neck_info,'dress':dress_info},indent=2))

if brow_look['save-full']>0:
    rest()
    cam.location=center+Vector((0,-4,0))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.resolution_x=540
    scene.render.resolution_y=800
    scene.render.filepath='//'
    bpy.ops.file.pack_all()
    full_path=out/'robin_full.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(full_path),compress=True,copy=True)
    print('ROBIN: full saved',round(full_path.stat().st_size/1e6,1),'MB')
