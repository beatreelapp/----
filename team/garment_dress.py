# Robin's summer dress (user's reference, 29 Nov 2026), step 1: bodice + skirt, white with small dots.
# The dress is a separate object (never merged into the body): the bodice is cut from Robin's own torso surface and
# lifted off the skin (it follows her bust and waist, not glued), the skirt is real cloth: a flared tube pinned at the
# waist that falls with gravity over her hips (Blender cloth simulation), so it gets natural folds.
import bpy, numpy as np, math
from mathutils import Vector

TORSO = ('spine01', 'spine02', 'spine03', 'spine04', 'spine05', 'breast.L', 'breast.R', 'pelvis.L', 'pelvis.R', 'root',
         'clavicle.L', 'clavicle.R', 'shoulder01.L', 'shoulder01.R')


def _eval_positions(obj):
    """Rest positions with the shape keys mixed (same vertex order as the mesh; modifiers like the helper mask skipped)."""
    me = obj.data; n = len(me.vertices); co = np.empty(n * 3)
    if me.shape_keys:
        ref = me.shape_keys.reference_key; ref.data.foreach_get('co', co); base = co.reshape(n, 3).copy(); mix = base.copy()
        for kb in me.shape_keys.key_blocks:
            if kb == ref or kb.mute or kb.value == 0: continue
            k = np.empty(n * 3); kb.data.foreach_get('co', k); mix += kb.value * (k.reshape(n, 3) - base)
    else:
        me.vertices.foreach_get('co', co); mix = co.reshape(n, 3)
    M = np.array(obj.matrix_world); return mix @ M[:3, :3].T + M[:3, 3]


def _vertex_normals(obj, P):
    me = obj.data; N = np.zeros_like(P)
    for p in me.polygons:
        v = list(p.vertices); a, b, c = P[v[0]], P[v[1]], P[v[2]]; n = np.cross(b - a, c - a)
        N[v] += n
    return N / (np.linalg.norm(N, axis=1)[:, None] + 1e-12)


def _dominant_groups(body):
    names = {g.index: g.name for g in body.vertex_groups}; dom = []
    for v in body.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            nm = names.get(g.group, '')
            if g.weight > bw and nm not in ('body',) and not nm.startswith(('helper', 'joint', 'robin')): best, bw = nm, g.weight
        dom.append(best or '')
    return np.array(dom)


def measure(body):
    P = _eval_positions(body); dom = _dominant_groups(body)
    gid = body.vertex_groups['body'].index
    skin = np.array([any(g.group == gid and g.weight > 0.5 for g in v.groups) for v in body.data.vertices])
    print('ROBIN: dress groups', len(body.vertex_groups), [g.name for g in body.vertex_groups][:60], 'skin', int(skin.sum()), 'dom sample', sorted(set(dom.tolist()))[:40], flush=True)
    torso = skin & np.isin(dom, TORSO)
    xc = float(np.median(P[torso, 0]))
    zs = P[torso, 2]; z0, z1 = np.percentile(zs, 2), np.percentile(zs, 98)
    widths = []
    for z in np.linspace(z0 + 0.1 * (z1 - z0), z0 + 0.7 * (z1 - z0), 60):
        s = torso & (np.abs(P[:, 2] - z) < 0.006)
        if s.sum() > 10: widths.append((np.ptp(P[s, 0]), z))
    waist_z = min(widths)[1]
    print('ROBIN: dress measure', 'torso', int(torso.sum()), 'groups', sorted(set(dom[torso].tolist()))[:20], flush=True)
    br = skin & np.isin(dom, ('breast.L', 'breast.R'))
    if not br.any():                                   # fallback: front-most torso point above the waist, off the midline
        br = torso & (P[:, 2] > waist_z + 0.05) & (np.abs(P[:, 0] - xc) > 0.03)
    apex = P[br][np.argmin(P[br, 1])]
    sw = lambda pre: np.array([d.startswith(pre) for d in dom])
    arm = skin & sw('upperarm01')
    armpit_z = float(np.percentile(P[arm, 2], 3)) if arm.any() else float(apex[2] + 0.08)
    legs = skin & sw('upperleg')
    crotch_z = float(P[legs & (np.abs(P[:, 0] - xc) < 0.03), 2].max()) if (legs & (np.abs(P[:, 0] - xc) < 0.03)).any() else waist_z - 0.2
    return dict(P=P, dom=dom, skin=skin, torso=torso, xc=xc, waist_z=float(waist_z), apex=apex, armpit_z=armpit_z, crotch_z=crotch_z)


def dress_material(dot_rgb=(0.72, 0.12, 0.13)):
    m = bpy.data.materials.new('Robin dress'); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value = 0.78
    for k, v in (('Sheen Weight', 0.35), ('Sheen Roughness', 0.6)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    tc = nt.nodes.new('ShaderNodeTexCoord'); vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 38.0
    vor.inputs['Randomness'].default_value = 0.85
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.11; mr.inputs['From Max'].default_value = 0.135
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = dot_rgb + (1,); mix.inputs[7].default_value = (0.86, 0.84, 0.81, 1)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector']); nt.links.new(vor.outputs['Distance'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], mix.inputs[0]); nt.links.new(mix.outputs[2], bs.inputs['Base Color'])
    return m


def _obj_from(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def make_bodice(body, M, lift=0.003, neck_above_apex=0.045, strap_inner=0.075):
    P, torso, xc = M['P'], M['torso'], M['xc']; apex = M['apex']; wz = M['waist_z']
    ymid = float(np.median(P[torso & (np.abs(P[:, 2] - apex[2]) < 0.02), 1]))
    front = P[:, 1] < ymid
    top_front = apex[2] + neck_above_apex; top_back = apex[2] + neck_above_apex + 0.01
    strap = np.abs(P[:, 0] - xc) > strap_inner
    inside = torso & (P[:, 2] > wz - 0.004) & np.where(front, (P[:, 2] < top_front) | strap, (P[:, 2] < top_back) | strap)
    inside &= ~np.isin(M['dom'], ('neck01', 'neck02', 'neck03'))
    me = body.data
    faces = [list(p.vertices) for p in me.polygons if all(inside[list(p.vertices)])]
    used = sorted({i for f in faces for i in f}); remap = {v: k for k, v in enumerate(used)}
    # normals of the body (outward), lift the bodice off the skin; less lift under the bust (shapes the bust)
    Nb = _vertex_normals(body, P)
    ctr = np.array([xc, ymid, (wz + apex[2]) / 2])
    sgn = np.sign(((P[used] - ctr) * Nb[used]).sum(1)); sgn[sgn == 0] = 1
    under = np.exp(-((P[used, 2] - (apex[2] - 0.065)) / 0.012) ** 2) * (P[used, 1] < ymid)
    off = (lift * (1 - 0.6 * under))[:, None] * Nb[used] * sgn[:, None]
    ob = _obj_from('Robin | dress bodice', P[used] + off, [[remap[i] for i in f] for f in faces])
    return ob, inside, dict(faces=len(faces), top_front=round(float(top_front), 3), waist_z=round(wz, 3))


def _radius_fn(P, sel, xc, yc):
    """Body cross-section radius per angle (max), for a set of vertices."""
    ang = np.arctan2(P[sel, 1] - yc, P[sel, 0] - xc); r = np.hypot(P[sel, 0] - xc, P[sel, 1] - yc)
    bins = np.linspace(-math.pi, math.pi, 73); out = np.zeros(72)
    for k in range(72):
        m = (ang >= bins[k]) & (ang < bins[k + 1]); out[k] = r[m].max() if m.any() else 0
    for _ in range(3): out = np.maximum(out, (np.roll(out, 1) + np.roll(out, -1)) / 2 * 0.98)
    return lambda th: np.interp((th + math.pi) / (2 * math.pi) * 72 - 0.5, np.arange(72), out, period=72)


def make_skirt(body, M, length_below_crotch=0.085, flare=0.075, n_around=112, n_rings=34, frames=45):
    P, skin, xc = M['P'], M['skin'], M['xc']; wz = M['waist_z']; hem_z = M['crotch_z'] - length_below_crotch
    lower = skin & ~np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    band = lower & (P[:, 2] < wz + 0.01) & (P[:, 2] > hem_z - 0.02)
    yc = float(np.median(P[band, 1]))
    r_body = _radius_fn(P, band, xc, yc)                                   # widest body (hips/buttocks/thighs) under the skirt
    r_waist = _radius_fn(P, lower & (np.abs(P[:, 2] - wz) < 0.008), xc, yc)
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    verts = []
    for k in range(n_rings):
        t = k / (n_rings - 1); z = wz - t * (wz - hem_z)
        rw = r_waist(th) + 0.004; rb = r_body(th) + 0.012
        r = np.maximum(rw * (1 - min(1, t * 3)) + rb * min(1, t * 3), rw) + flare * t ** 1.3
        verts += list(zip(xc + r * np.cos(th), yc + r * np.sin(th), np.full(n_around, z)))
    faces = [[k * n_around + i, k * n_around + (i + 1) % n_around, (k + 1) * n_around + (i + 1) % n_around, (k + 1) * n_around + i]
             for k in range(n_rings - 1) for i in range(n_around)]
    ob = _obj_from('Robin | dress skirt', verts, faces)
    pin = ob.vertex_groups.new(name='pin'); pin.add(list(range(n_around)), 1.0, 'REPLACE')
    # cloth: cotton, pinned at the waist seam, falls over her hips; body is the collider
    col = body.modifiers.get('Robin collision') or body.modifiers.new('Robin collision', 'COLLISION')
    body.collision.thickness_outer = 0.004; body.collision.cloth_friction = 5.0
    cl = ob.modifiers.new('cloth', 'CLOTH'); s = cl.settings
    s.quality = 8; s.mass = 0.25; s.tension_stiffness = 12; s.compression_stiffness = 12; s.shear_stiffness = 5; s.bending_stiffness = 0.6
    s.air_damping = 2.0; s.vertex_group_mass = 'pin'
    cl.collision_settings.distance_min = 0.003; cl.collision_settings.use_self_collision = False
    sc = bpy.context.scene; f0, f1 = sc.frame_start, sc.frame_end
    sc.frame_start = 1; sc.frame_end = frames; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    newme = bpy.data.meshes.new_from_object(ev); ob.modifiers.remove(cl); old = ob.data; ob.data = newme; bpy.data.meshes.remove(old)
    for p in ob.data.polygons: p.use_smooth = True
    sc.frame_start, sc.frame_end = f0, f1; sc.frame_set(1)
    body.modifiers.remove(body.modifiers['Robin collision'])
    Q = np.array([tuple(v.co) for v in ob.data.vertices])
    return ob, dict(hem_z=round(float(hem_z), 3), rings=n_rings, around=n_around, frames=frames,
                    hem_drop_mm=round(float((hem_z - Q[-n_around:, 2].mean()) * 1000), 1))


def finish(body, rig, objs, hide_mask):
    mat = dress_material()
    for ob in objs:
        ob.data.materials.append(mat)
        so = ob.modifiers.new('thickness', 'SOLIDIFY'); so.thickness = 0.0009; so.offset = 1.0
        ss = ob.modifiers.new('smooth', 'SUBSURF'); ss.levels = 1; ss.render_levels = 1
        # weights from the body (so the dress moves with her bones), armature first in the stack
        dt = ob.modifiers.new('weights', 'DATA_TRANSFER'); dt.object = body; dt.use_vert_data = True
        dt.data_types_verts = {'VGROUP_WEIGHTS'}; dt.vert_mapping = 'POLYINTERP_NEAREST'; dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
        bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.datalayout_transfer(modifier=dt.name)
            bpy.ops.object.modifier_move_to_index(modifier=dt.name, index=0)
            bpy.ops.object.modifier_apply(modifier=dt.name)
        am = ob.modifiers.new('rig', 'ARMATURE'); am.object = rig
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.modifier_move_to_index(modifier=am.name, index=0)
    # hide the skin under the bodice (non destructive: a mask, the body stays whole)
    vg = body.vertex_groups.get('robin_under_dress') or body.vertex_groups.new(name='robin_under_dress')
    idx = np.nonzero(hide_mask)[0].tolist()
    if idx: vg.add(idx, 1.0, 'REPLACE')
    mk = body.modifiers.new('Robin dress mask', 'MASK'); mk.vertex_group = vg.name; mk.invert_vertex_group = True
    return len(idx)


def build(body, rig):
    M = measure(body)
    bod, inside, bi = make_bodice(body, M)
    sk, si = make_skirt(body, M)
    # skin hidden: bodice region shrunk by one ring (no gap at the neckline/armholes) + hips under the skirt top
    me = body.data; nb = [[] for _ in me.vertices]
    for e in me.edges: a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    hide = inside.copy()
    for _ in range(2): hide = hide & np.array([all(hide[j] for j in nb[i]) if hide[i] else False for i in range(len(nb))])
    n_hidden = finish(body, rig, [bod, sk], hide)
    return [bod, sk], dict(bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                           apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))
