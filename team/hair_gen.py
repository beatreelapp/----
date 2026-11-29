# Long hair for Robin: guide strands that fall with gravity and collide with the body, children
# interpolated from the guides with clumps and smooth waves (no frizz), as Blender hair curves.
# Long wavy hair generator: guides with collision + interpolated children with clumps and waves.
import bpy, numpy as np, math, random
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

def grow_hair(body_obj, roots, normals, part_x, crown, params, rng):
    """roots,normals: (n,3) arrays in world space (scalp roots, outward normals). Returns list of (npts,3) arrays."""
    dg=bpy.context.evaluated_depsgraph_get()
    bvh=BVHTree.FromObject(body_obj,dg); M=body_obj.matrix_world; Mi=M.inverted()
    # outward sign of BVH normals
    top=Vector(tuple(crown))+Vector((0,0,0.3)); loc,nrm,_,_=bvh.find_nearest(Mi@top); flip=1.0 if (Mi@top-loc).dot(nrm)>0 else -1.0
    steps=params['steps']; step=params['step']
    def collide(p,layer):
        pl=Mi@Vector(tuple(p)); loc,nrm,_,_=bvh.find_nearest(pl)
        if loc is None: return p,None
        nn=nrm*flip; d=(pl-loc).dot(nn)
        if d<layer: pl=loc+nn*layer; return np.array(M@pl),np.array((M.to_3x3()@nn).normalized())
        return p,None
    # guides on a ~9 mm grid
    key=np.floor(roots/params['guide_grid']).astype(int); _,gi=np.unique(key,axis=0,return_index=True)
    G=roots[gi]; GN=normals[gi]; paths=[]
    for r,nrm in zip(G,GN):
        sx=np.sign(r[0]-part_x) or 1.0
        lat=np.array([sx,0,0]); back=np.array([0,1.0,0])
        frontness=np.clip((crown[1]-r[1])/0.08,0,1)
        d=lat*(0.45+0.35*frontness)+back*(0.6*(1-frontness)+0.25)+np.array([0,0,-0.45])
        d=d-nrm*np.dot(d,nrm); d/=np.linalg.norm(d)+1e-9
        v=d*0.9+nrm*0.25; v/=np.linalg.norm(v)
        p=r.copy(); pts=[r.copy()]; layer0=rng.uniform(0.002,0.005)
        for i in range(steps):
            g=0.15+0.55*min(1.0,i/8)
            v=v+np.array([0,0,-1.0])*g*0.45; v/=np.linalg.norm(v)
            p=p+v*step
            layer=layer0+0.002*min(1.0,i/10)
            p2,nn=collide(p,layer)
            if nn is not None:
                vn=np.dot(v,nn)
                if vn<0: v=v-nn*vn; v/=np.linalg.norm(v)+1e-9
                p=p2
            pts.append(p.copy())
        paths.append(np.array(pts))
    paths=np.array(paths)                       # (g, steps+1, 3)
    # waves on guides (after ~12 cm), per guide phase
    s=np.arange(steps+1)*step
    amp=np.clip((s-0.10)/0.15,0,1)*params['wave_amp']
    for k in range(len(paths)):
        t=np.gradient(paths[k],axis=0); t/=np.linalg.norm(t,axis=1)[:,None]+1e-9
        out=paths[k]-np.array([crown[0],crown[1],paths[k][:,2].mean()]); out[:,2]=0; out/=np.linalg.norm(out,axis=1)[:,None]+1e-9
        side=np.cross(t,out); side/=np.linalg.norm(side,axis=1)[:,None]+1e-9
        ph=rng.uniform(0,2*math.pi); lam=rng.uniform(0.07,0.10)
        paths[k]+=side*(amp*np.sin(2*math.pi*s/lam+ph))[:,None]+out*(amp*0.5*np.cos(2*math.pi*s/lam+ph))[:,None]
    # children
    kd=KDTree(len(G))
    for i,g in enumerate(G): kd.insert(Vector(tuple(g)),i)
    kd.balance()
    out_paths=[]
    clump=params['clump']*np.clip((s-0.05)/0.35,0,1)**1.2
    for r in roots:
        nb=kd.find_n(Vector(tuple(r)),3)
        w=np.array([1/(d+1e-4) for _,_,d in nb]); w/=w.sum(); ids=[i for _,i,_ in nb]
        base=np.tensordot(w,paths[ids],axes=1)
        off=r-np.tensordot(w,G[ids],axes=1)
        main=paths[ids[0]]+(r-G[ids[0]])*0.3
        P=(base+off)*(1-clump)[:,None]+main*clump[:,None]
        jit=rng.normal(0,0.0025,3); jit2=rng.normal(0,0.002,3)
        P+=np.outer(np.clip(s/0.3,0,1),jit)+np.outer(np.sin(s/0.06+rng.uniform(0,6.3)),jit2)*np.clip(s/0.2,0,1)[:,None]   # smooth per-strand variation (no frizz)
        P[0]=r
        n_keep=int(len(P)*rng.uniform(0.82,1.0))
        out_paths.append(P[:n_keep])
    # collision for children (cheap: every other point, then neighbours follow)
    for P in out_paths:
        for i in range(1,len(P)):
            P[i],_=collide(P[i],0.0018)
        for _ in range(2):                               # smooth out collision kinks
            P[1:-1]=P[1:-1]*0.5+(P[:-2]+P[2:])*0.25
    return out_paths,len(G)

def make_curves_object(paths,radius_root,radius_tip,name='Robin | hair',root_fade_mm=0.0):
    hc=bpy.data.hair_curves.new(name)
    sizes=[len(p) for p in paths]; hc.add_curves(sizes)
    pos=np.concatenate(paths).astype(np.float32); hc.attributes['position'].data.foreach_set('vector',pos.ravel())
    def prof(p):
        r=np.linspace(radius_root,radius_tip,len(p))*(0.5 if len(p)<=3 else 1.0)    # short wisps (baby hairs) are finer
        if root_fade_mm>0:                     # root fade: a hair leaves the skin fine, full width after a few mm (soft hairline)
            s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]*1000/root_fade_mm; t=np.clip(s,0,1)
            r=r*(0.12+0.88*t*t*(3-2*t))
        return r
    rad=np.concatenate([prof(p) for p in paths]).astype(np.float32)
    ra=hc.attributes.get('radius') or hc.attributes.new('radius','FLOAT','POINT'); ra.data.foreach_set('value',rad)
    ob=bpy.data.objects.new(name,hc); bpy.context.scene.collection.objects.link(ob)
    return ob

def hair_material(melanin,redness,name='Robin hair',tint=(1.0,0.8,0.65,1.0),color=None,roughness=0.28):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree
    for n in list(nt.nodes):
        if n.type!='OUTPUT_MATERIAL': nt.nodes.remove(n)
    h=nt.nodes.new('ShaderNodeBsdfHairPrincipled'); h.parametrization='MELANIN'
    h.inputs['Melanin'].default_value=melanin; h.inputs['Melanin Redness'].default_value=redness; h.inputs['Tint'].default_value=tint   # copper: extra warm tint
    h.inputs['Roughness'].default_value=roughness; h.inputs['Radial Roughness'].default_value=0.4
    h.inputs['Coat'].default_value=0.0; h.inputs['Random Color'].default_value=0.12; h.inputs['Random Roughness'].default_value=0.12
    # darker roots: melanin up near the root via Hair Info intercept
    hi=nt.nodes.new('ShaderNodeHairInfo'); mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=0.0; mr.inputs['From Max'].default_value=0.15
    mr.inputs['To Min'].default_value=min(melanin+0.12,0.95); mr.inputs['To Max'].default_value=melanin
    nt.links.new(hi.outputs['Intercept'],mr.inputs['Value']); nt.links.new(mr.outputs['Result'],h.inputs['Melanin'])
    if color is not None:                       # direct colour (dark auburn): melanin model washes out saturated reds
        for l in list(nt.links):
            if l.to_node==h and l.to_socket.name=='Melanin': nt.links.remove(l)
        h.parametrization='COLOR'
        mix=nt.nodes.new('ShaderNodeMix'); mix.data_type='RGBA'
        mix.inputs[6].default_value=tuple(c*0.55 for c in color)+(1,); mix.inputs[7].default_value=tuple(color)+(1,)
        mr2=nt.nodes.new('ShaderNodeMapRange'); mr2.inputs['From Max'].default_value=0.15
        nt.links.new(hi.outputs['Intercept'],mr2.inputs['Value']); nt.links.new(mr2.outputs['Result'],mix.inputs[0])
        nt.links.new(mix.outputs[2],h.inputs['Color'])
    nt.links.new(h.outputs['BSDF'],nt.nodes['Material Output'].inputs['Surface'])
    return m
