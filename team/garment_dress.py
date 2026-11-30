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


def _dominant_groups(body, bones):
    names = {g.index: g.name for g in body.vertex_groups if g.name in bones}; dom = []
    for v in body.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            nm = names.get(g.group, '')
            if nm and g.weight > bw: best, bw = nm, g.weight
        dom.append(best or '')
    return np.array(dom)


def measure(body, rig):
    P = _eval_positions(body); dom = _dominant_groups(body, {b.name for b in rig.data.bones})
    gid = body.vertex_groups['body'].index
    skin = np.array([any(g.group == gid and g.weight > 0.5 for g in v.groups) for v in body.data.vertices])
    print('ROBIN: dress skin', int(skin.sum()), 'groups', sorted(set(dom[skin].tolist()))[:12], flush=True)
    torso = skin & np.isin(dom, TORSO)
    xc = float(np.median(P[torso, 0]))
    print('ROBIN: dress measure', 'torso', int(torso.sum()), 'groups', sorted(set(dom[torso].tolist()))[:20], flush=True)
    br = skin & np.isin(dom, ('breast.L', 'breast.R'))
    if not br.any():                                   # fallback: front-most torso point above the waist, off the midline
        br = torso & (P[:, 2] > np.median(P[torso, 2])) & (np.abs(P[:, 0] - xc) > 0.03)
    apex = P[br][np.argmin(P[br, 1])]
    sw = lambda pre: np.array([d.startswith(pre) for d in dom])
    arm = skin & sw('upperarm01')
    armpit_z = float(np.percentile(P[arm, 2], 3)) if arm.any() else float(apex[2] + 0.08)
    legs = skin & sw('upperleg')
    noarm = skin & ~np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal', 'shoulder')) for d in dom])
    crotch_z = float(P[legs & (np.abs(P[:, 0] - xc) < 0.03), 2].max()) if (legs & (np.abs(P[:, 0] - xc) < 0.03)).any() else float(apex[2]) - 0.42
    widths = []
    for z in np.linspace(crotch_z + 0.10, apex[2] - 0.07, 50):
        sl = noarm & (np.abs(P[:, 2] - z) < 0.005)
        if sl.sum() > 10: widths.append((float(np.ptp(P[sl, 0])), float(z)))
    waist_z = min(widths)[1]
    return dict(P=P, dom=dom, skin=skin, torso=torso, xc=xc, waist_z=float(waist_z), apex=apex, armpit_z=armpit_z, crotch_z=crotch_z)


def dress_material(dot_rgb=(0.72, 0.12, 0.13)):
    m = bpy.data.materials.new('Robin dress'); m.use_nodes = True; nt = m.node_tree
    bs = nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value = 0.78
    for k, v in (('Sheen Weight', 0.35), ('Sheen Roughness', 0.6)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    tc = nt.nodes.new('ShaderNodeTexCoord'); vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 30.0
    vor.inputs['Randomness'].default_value = 0.85
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.13; mr.inputs['From Max'].default_value = 0.155
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = dot_rgb + (1,); mix.inputs[7].default_value = (0.86, 0.84, 0.81, 1)
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector']); nt.links.new(vor.outputs['Distance'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], mix.inputs[0]); nt.links.new(mix.outputs[2], bs.inputs['Base Color'])
    return m


def _obj_from(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces]); me.update()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob


def make_bodice(body, M, lift=0.0038, neck_above_apex=0.045, strap_inner=0.075):
    import bmesh
    from mathutils.bvhtree import BVHTree
    P, torso, xc = M['P'], M['torso'], M['xc']; apex = M['apex']; wz = M['waist_z']
    ymid = float(np.median(P[torso & (np.abs(P[:, 2] - apex[2]) < 0.02), 1]))
    top_front = float(apex[2] + neck_above_apex); top_back = top_front + 0.01
    dom = M['dom']
    limbs = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal', 'upperleg', 'lowerleg', 'foot', 'toe', 'neck', 'head', 'jaw', 'eye')) for d in dom])
    ok = ~limbs & (P[:, 2] > wz - 0.03) & (P[:, 2] < M['armpit_z'] + 0.12)
    # the torso surface = everything connected to the front of the waist inside that band (no skin-group test: helpers are separate pieces)
    me0 = body.data; nb = [[] for _ in me0.vertices]
    for e in me0.edges: a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    cand = np.nonzero(ok & M['skin'])[0]; seed = int(cand[np.argmin(np.linalg.norm(P[cand] - np.array([xc, P[cand, 1].min(), wz + 0.03]), axis=1))])
    region = np.zeros(len(P), bool); region[seed] = True; st = [seed]
    while st:
        v = st.pop()
        for u in nb[v]:
            if ok[u] and not region[u]: region[u] = True; st.append(u)
    print('ROBIN: dress region', int(region.sum()), 'skin', int((region & M['skin']).sum()), flush=True)
    me = body.data
    faces = [list(p.vertices) for p in me.polygons if all(region[list(p.vertices)])]
    used = sorted({i for f in faces for i in f}); remap = {v: k for k, v in enumerate(used)}
    Nb = _vertex_normals(body, P)
    ctr = np.array([xc, ymid, (wz + apex[2]) / 2])
    sgn = np.sign(((P[used] - ctr) * Nb[used]).sum(1)); sgn[sgn == 0] = 1
    OUT = Nb[used] * sgn[:, None]; V = P[used] + lift * OUT
    F = [[remap[i] for i in f] for f in faces]
    # fabric: Laplacian smoothing, then never closer than 'lift' to the skin -> spans the cleavage, no nipple bumps
    bvh = BVHTree.FromPolygons([tuple(p) for p in P.tolist()], [tuple(p.vertices) for p in me.polygons])
    nbr = [set() for _ in V]
    for f in F:
        for a in range(len(f)): nbr[f[a]].add(f[a - 1]); nbr[f[a]].add(f[(a + 1) % len(f)])
    nbr = [list(n) for n in nbr]
    for it in range(14):
        avg = np.array([V[n].mean(0) if n else V[k] for k, n in enumerate(nbr)])
        V = V * 0.4 + avg * 0.6
        # never closer than 'lift' to its own skin point, measured along its own outward direction
        # (nearest-surface tests confused the belly with the underside of the bust and pushed cloth into the body)
        dd = ((V - P[used]) * OUT).sum(1); low = dd < lift
        V[low] += (lift - dd[low])[:, None] * OUT[low]
    bm = bmesh.new()
    vv = [bm.verts.new(tuple(v)) for v in V]
    for f in F:
        try: bm.faces.new([vv[i] for i in f])
        except ValueError: pass
    bm.normal_update()
    def cut(co, no):
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)
    cut((0, 0, wz), (0, 0, 1)); cut((0, 0, top_front), (0, 0, 1)); cut((0, 0, top_back), (0, 0, 1))
    cut((xc + strap_inner, 0, 0), (1, 0, 0)); cut((xc - strap_inner, 0, 0), (1, 0, 0))
    kill = []
    for f in bm.faces:
        c = f.calc_center_median(); front = c.y < ymid
        if c.z < wz: kill.append(f); continue
        if abs(c.x - xc) < strap_inner and c.z > (top_front if front else top_back): kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context='VERTS')
    mesh = bpy.data.meshes.new('Robin | dress bodice'); bm.to_mesh(mesh); bm.free()
    for p in mesh.polygons: p.use_smooth = True
    ob = bpy.data.objects.new('Robin | dress bodice', mesh); bpy.context.scene.collection.objects.link(ob)
    inside = region & (P[:, 2] > wz) & ~((np.abs(P[:, 0] - xc) < strap_inner) & (P[:, 2] > np.where(P[:, 1] < ymid, top_front, top_back)))
    return ob, inside, dict(faces=len(mesh.polygons), top_front=round(top_front, 3), waist_z=round(wz, 3))


def _radius_fn(P, sel, xc, yc):
    """Body cross-section radius per angle (max), for a set of vertices."""
    ang = np.arctan2(P[sel, 1] - yc, P[sel, 0] - xc); r = np.hypot(P[sel, 0] - xc, P[sel, 1] - yc)
    bins = np.linspace(-math.pi, math.pi, 73); out = np.zeros(72)
    for k in range(72):
        m = (ang >= bins[k]) & (ang < bins[k + 1]); out[k] = r[m].max() if m.any() else 0
    for _ in range(3): out = np.maximum(out, (np.roll(out, 1) + np.roll(out, -1)) / 2 * 0.98)
    return lambda th: np.interp((th + math.pi) / (2 * math.pi) * 72 - 0.5, np.arange(72), out, period=72)


def make_skirt(body, M, length_below_crotch=0.085, flare=0.075, n_around=112, n_rings=34, frames=45, drop=0.0):
    P, skin, xc = M['P'], M['skin'], M['xc']; wz = M['waist_z'] - drop; hem_z = M['crotch_z'] - length_below_crotch
    lower = skin & ~np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    band = lower & (P[:, 2] < wz + 0.01) & (P[:, 2] > hem_z - 0.02)
    yc = float(np.median(P[band, 1]))
    r_body = _radius_fn(P, band, xc, yc)                                   # widest body (hips/buttocks/thighs) under the skirt
    r_waist = _radius_fn(P, lower & (np.abs(P[:, 2] - wz) < 0.008), xc, yc)
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    verts = []
    for k in range(n_rings):
        t = k / (n_rings - 1); z = (wz + 0.012) - t * (wz + 0.012 - hem_z)      # top ring tucked 12 mm under the bodice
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


def finish(body, rig, objs, hide_mask, mat=None):
    mat = mat or dress_material()
    for ob in objs:
        ob.data.materials.append(mat)
        so = ob.modifiers.new('thickness', 'SOLIDIFY'); so.thickness = 0.0012; so.offset = 1.0; so.use_rim = True     # closed hem: no seeing inside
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
    import os
    if os.environ.get('ROBIN_DRESS_NOMASK'): mk.show_render = False; mk.show_viewport = False
    return len(idx)


def inside_or_band(inside, P, M):
    # vertices of the torso band (inside the bodice region, or just below it where the skirt is)
    return inside | (P[:, 2] < M['waist_z'] + 0.005)


def build(body, rig):
    M = measure(body, rig)
    bod, inside, bi = make_bodice(body, M)
    sk, si = make_skirt(body, M)
    # skin hidden: bodice region shrunk by one ring (no gap at the neckline/armholes) + hips under the skirt top
    me = body.data; nb = [[] for _ in me.vertices]
    for e in me.edges: a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    hide = inside.copy()
    for _ in range(2): hide = hide & np.array([all(hide[j] for j in nb[i]) if hide[i] else False for i in range(len(nb))])
    # the waist band under the bodice seam and the skirt top is always covered: hide it fully (no skin poking through)
    P = M['P']; arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - 0.07) & (P[:, 2] < M['apex'][2] - 0.035) & inside_or_band(inside, P, M)
    n_hidden = finish(body, rig, [bod, sk], hide)
    return [bod, sk], dict(bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                           apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


def export_torso(body, rig, path):
    """Small JSON of Robin's torso (waist to neck, upper arms) for the user's dress-outline painter.
    Positions in mm around a centre, Blender axes; same rest shape the dress is cut from."""
    import json
    M = measure(body, rig); P = M['P']; dom = M['dom']
    low_arm = np.array([d.startswith(('lowerarm', 'wrist', 'finger', 'metacarpal', 'head', 'jaw', 'eye')) for d in dom])
    keep = M['skin'] & ~low_arm & (P[:, 2] > M['waist_z'] - 0.005) & (P[:, 2] < M['armpit_z'] + 0.17)
    tris = []
    for p in body.data.polygons:
        v = list(p.vertices)
        if all(keep[v]):
            for k in range(1, len(v) - 1): tris.append([v[0], v[k], v[k + 1]])
    used = sorted({i for t in tris for i in t}); remap = {v: k for k, v in enumerate(used)}
    Q = P[used]; c = Q.mean(0)
    json.dump({'pos': np.round((Q - c) * 1000, 1).tolist(), 'tri': [[remap[i] for i in t] for t in tris], 'center_m': c.round(4).tolist(),
               'xc_mm': round((M['xc'] - c[0]) * 1000, 1), 'waist_mm': round((M['waist_z'] - c[2]) * 1000, 1),
               'apex_mm': [round(float(x), 1) for x in (M['apex'] - c) * 1000]}, open(path, 'w'), separators=(',', ':'))
    return len(used), len(tris)


# ---------------- v2: the user's own outline (refs/dress_outline.txt), strapless, real-cloth bodice ----------------
TORSO_EXPORT_CENTER = np.array([0.0, -0.043, 1.1932])        # centre of the torso the user drew on (build 93)


def _outline_world(path='refs/dress_outline.txt'):
    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path('team').resolve())); import hair_outline
    return [hair_outline.to_blender(l) / 1000.0 + TORSO_EXPORT_CENTER for l in hair_outline.load(path)]


def _smooth_torso(body, M):
    """Robin's torso band as a smooth surface (Catmull-Clark of her own mesh): the dress is cut from the round shape
    you see in renders, not from the coarse cage (that made the bust look boxy)."""
    P, dom = M['P'], M['dom']
    low = np.array([d.startswith(('lowerarm', 'wrist', 'finger', 'metacarpal', 'head', 'jaw', 'eye')) for d in dom])
    keep = M['skin'] & ~low & (P[:, 2] > M['waist_z'] - 0.02) & (P[:, 2] < M['armpit_z'] + 0.17)
    faces = [list(p.vertices) for p in body.data.polygons if all(keep[list(p.vertices)])]
    used = sorted({i for f in faces for i in f}); remap = {v: k for k, v in enumerate(used)}
    tmp = _obj_from('robin_tmp_torso', P[used], [[remap[i] for i in f] for f in faces])
    ss = tmp.modifiers.new('ss', 'SUBSURF'); ss.levels = 2; ss.render_levels = 2
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); return me


def _split_outline(path):
    borders, circles = [], []
    for l in _outline_world(path):
        ext = np.ptp(l, axis=0).max(); closed = np.linalg.norm(l[0] - l[-1]) < 0.015
        if closed and ext < 0.09: circles.append((l.mean(0), float(np.linalg.norm(l - l.mean(0), axis=1).max())))
        else: borders.append(l)
    return borders, circles


def make_bodice_outline(body, M, lift=0.0042, edge_lift=0.0006, path='refs/dress_outline.txt', foam=0.0, foam_taper=0.03, open_bottom=False, tension=None):
    import bmesh, heapq
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    wz, xc = M['waist_z'], M['xc']
    me = _smooth_torso(body, M)
    S = np.array([tuple(v.co) for v in me.vertices]); Fs = [list(p.vertices) for p in me.polygons]
    bvh = BVHTree.FromPolygons([tuple(v) for v in S.tolist()], [tuple(f) for f in Fs])
    # the user's line, projected onto this surface (it was drawn on a slightly different smoothing)
    L = []
    borders, circles = _split_outline(path)
    for l in borders:
        L.append(np.array([tuple(bvh.find_nearest(tuple(q))[0]) for q in l]))
    A = np.concatenate([l[:-1] for l in L]); B = np.concatenate([l[1:] for l in L])
    E = np.array([tuple(e.vertices) for e in me.edges])
    mid = (S[E[:, 0]] + S[E[:, 1]]) / 2; elen = np.linalg.norm(S[E[:, 0]] - S[E[:, 1]], axis=1)
    blocked = np.zeros(len(E), bool)
    for a_, b_ in zip(A, B):
        near = np.nonzero(np.linalg.norm(mid - (a_ + b_) / 2, axis=1) < elen / 2 + np.linalg.norm(b_ - a_) / 2 + 0.004)[0]
        if not len(near): continue
        p1, q1 = S[E[near, 0]], S[E[near, 1]]; d1 = q1 - p1; d2 = b_ - a_; r = p1 - a_
        aa = (d1 * d1).sum(1) + 1e-12; ee = d2 @ d2 + 1e-12; ff = r @ d2; cc = (d1 * r).sum(1); bb = d1 @ d2; den = aa * ee - bb * bb
        s_ = np.where(den > 1e-12, np.clip((bb * ff - cc * ee) / np.maximum(den, 1e-12), 0, 1), 0.0); t_ = (bb * s_ + ff) / ee
        s_ = np.where(t_ < 0, np.clip(-cc / aa, 0, 1), np.where(t_ > 1, np.clip((bb - cc) / aa, 0, 1), s_)); t_ = np.clip(t_, 0, 1)
        x = p1 + d1 * s_[:, None] - (a_ + d2 * t_[:, None]); blocked[near] |= np.sqrt((x * x).sum(1)) < 0.003
    adj = [[] for _ in S]
    for (u, v), bl in zip(E, blocked):
        if not bl: adj[u].append(v); adj[v].append(u)
    cand = np.nonzero(np.abs(S[:, 2] - (wz + 0.015)) < 0.01)[0]
    seed = int(cand[np.argmin(S[cand, 1] + np.abs(S[cand, 0] - xc))])
    filled = np.zeros(len(S), bool); filled[seed] = True; st = [seed]
    while st:
        v = st.pop()
        for u in adj[v]:
            if not filled[u]: filled[u] = True; st.append(u)
    ecount = {}
    for f in Fs:
        for k in range(len(f)): e = tuple(sorted((f[k], f[k - 1]))); ecount[e] = ecount.get(e, 0) + 1
    open_v = {i for e, c in ecount.items() if c == 1 for i in e}
    leak = [i for i in open_v if filled[i] and S[i, 2] > wz + 0.02]
    if leak: raise RuntimeError('Dress outline leaks to the neck/arms at %d open vertices' % len(leak))
    # cloth piece = filled faces above the waist seam
    keepf = [f for f in Fs if all(filled[f]) and S[f, 2].mean() > wz - (0.022 if foam > 0 and not open_bottom else 0.002)]   # with foam: a waistband over the skirt top
    used = sorted({i for f in keepf for i in f}); remap = {v: k for k, v in enumerate(used)}
    V = S[used].copy(); F = [[remap[i] for i in f] for f in keepf]
    # normals (outward), distance to the open edge (not the waist) -> lift: hugging at the edge, 3.5 mm inside
    Nv = np.zeros_like(V)
    for f in F:
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); Nv[f] += n
    Nv /= np.linalg.norm(Nv, axis=1)[:, None] + 1e-12
    ctr = np.array([xc, float(np.median(V[:, 1])), float(np.median(V[:, 2]))])
    if np.mean(((V - ctr) * Nv).sum(1)) < 0: Nv = -Nv
    ec2 = {}
    for f in F:
        for k in range(len(f)): e = tuple(sorted((f[k], f[k - 1]))); ec2[e] = ec2.get(e, 0) + 1
    bverts = sorted({i for e, c in ec2.items() if c == 1 for i in e})
    top_edge = [i for i in bverts if V[i, 2] > wz + 0.006]
    if open_bottom: top_edge = list(bverts)               # bare belly: the bottom hem is an open edge too (thin, hugging)
    # the top edge: smooth it along itself (no zigzag from the surface triangles), stays on the surface
    bn = {i: [] for i in top_edge}
    for e, c in ec2.items():
        if c == 1 and e[0] in bn and e[1] in bn: bn[e[0]].append(e[1]); bn[e[1]].append(e[0])
    Lc = np.concatenate(L)
    for it in range(12):
        Vn = V.copy()
        for i, ns in bn.items():
            if len(ns) == 2: Vn[i] = V[i] * 0.4 + (V[ns[0]] + V[ns[1]]) * 0.3
        for i in bn: V[i] = np.array(bvh.find_nearest(tuple(Vn[i]))[0])
    if open_bottom:                                       # the bottom hem is one level line (parallel to the skirt's top edge)
        for i in bn:
            if V[i, 2] < wz + 0.006: V[i, 2] = wz - 0.002
    nb = [[] for _ in V]
    for e in ec2: a, b = e; nb[a].append(b); nb[b].append(a)
    dist = np.full(len(V), 1e9); h = [(0.0, i) for i in top_edge]
    for i in top_edge: dist[i] = 0.0
    heapq.heapify(h)
    while h:
        d, v = heapq.heappop(h)
        if d > dist[v]: continue
        for u in nb[v]:
            nd = d + float(np.linalg.norm(V[u] - V[v]))
            if nd < dist[u]: dist[u] = nd; heapq.heappush(h, (nd, u))
    t = np.clip(dist / 0.012, 0, 1); t = t * t * (3 - 2 * t)
    want = edge_lift + (lift - edge_lift) * t; Vs = V.copy()
    # the cloth rests on a softened copy of her skin (nipples and small dips do not show through fabric)
    nbr0 = [np.array(n) for n in nb]
    Vsrc = Vs.copy()
    # the user's circles (over the nipples): inside them the cloth rests on a flattened skin, blended out at the rim
    zw = np.zeros(len(Vs))
    if foam > 0 and not circles:                          # no drawn circles: flatten the skin around both breast tips
        ap = np.array(M['apex'], float); ap2 = ap.copy(); ap2[0] = 2 * xc - ap[0]
        circles = [(ap, 0.026), (ap2, 0.026)]
    for c, r in circles:
        dc = np.linalg.norm(Vs - c, axis=1); x = np.clip((1.35 * r - dc) / (0.6 * r), 0, 1); zw = np.maximum(zw, x * x * (3 - 2 * x))
    for it in range(60):
        avg = np.array([Vs[n].mean(0) if len(n) else Vs[k] for k, n in enumerate(nbr0)])
        Vs = Vs + 0.6 * (avg - Vs) * zw[:, None]
    for it in range(6):                                   # soften the tips (plain smoothing), then shape-preserving passes
        avg = np.array([Vs[n].mean(0) if len(n) else Vs[k] for k, n in enumerate(nbr0)])
        Vs = Vs + 0.5 * (avg - Vs) * (t[:, None] > 0.6)
    for it in range(30):
        avg = np.array([Vs[n].mean(0) if len(n) else Vs[k] for k, n in enumerate(nbr0)])
        Vs = Vs + 0.5 * (avg - Vs) * (t[:, None] > 0.3)
        avg = np.array([Vs[n].mean(0) if len(n) else Vs[k] for k, n in enumerate(nbr0)])
        Vs = Vs - 0.53 * (avg - Vs) * (t[:, None] > 0.3)
    bridge_iters = 10
    if foam > 0:
        # hidden foam cups (user, 30 Nov 2026): a molded dome over each breast, thick in the middle, thinning to nothing
        # at the open edge (the edge stays a thin fabric edge), and the fabric stretched taut over it
        ap = np.array(M['apex'], float); ap2 = ap.copy(); ap2[0] = 2 * xc - ap[0]
        d = np.minimum(np.linalg.norm(Vs - ap, axis=1), np.linalg.norm(Vs - ap2, axis=1))
        bw = np.clip((0.095 - d) / 0.045, 0, 1); bw = bw * bw * (3 - 2 * bw)
        tf = np.clip(dist / foam_taper, 0, 1); tf = tf * tf * (3 - 2 * tf)
        want = want + foam * bw * tf; bridge_iters = 70
        if not open_bottom:
            wb = np.clip((wz + 0.004 - Vs[:, 2]) / 0.016, 0, 1); want = want + 0.006 * wb * wb * (3 - 2 * wb)   # waistband sits over the skirt
    V = Vs + want[:, None] * Nv
    # fabric bridges small dips and bumps (cleavage, nipples): smooth the inside, never closer than 'want' to its own skin point
    nbr = [np.array(n) for n in nb]; inner = t > 0.6
    for it in range(bridge_iters):
        avg = np.array([V[n].mean(0) if len(n) else V[k] for k, n in enumerate(nbr)])
        if foam > 0:                                      # move along the normal only (no sliding: the edge stays clean)
            mv = ((avg - V) * Nv).sum(1); V[inner] += 0.55 * mv[inner, None] * Nv[inner]
        else: V[inner] = V[inner] * 0.45 + avg[inner] * 0.55
        dd = ((V - Vs) * Nv).sum(1); low = dd < want; V[low] += (want[low] - dd[low])[:, None] * Nv[low]
    tinfo = None
    if tension:
        # targets from his arc, then the cloth relaxes like stretched fabric (no folds or tears): umbrella smoothing in the
        # moved zone, never behind the arc target, never closer to her skin than 'want'
        Vt = V.copy(); tinfo = _apply_tension(Vt, S, M, tension, [np.array([], int)] * len(V))
        moved = (V[:, 1] - Vt[:, 1]) > 0.0005; zone = moved.copy()
        for _ in range(4): zone = zone | np.array([zone[n].any() if len(n) else False for n in nbr])
        zone &= ~np.isin(np.arange(len(V)), bverts)
        fm = np.where(moved, Vt[:, 1], np.inf); V[moved, 1] = np.minimum(V[moved, 1], Vt[moved, 1])
        deg = np.array([len(n) for n in nbr]); owner = np.repeat(np.arange(len(V)), deg); flat = np.concatenate([n for n in nbr if len(n)])
        for it in range(60):
            acc = np.zeros_like(V); np.add.at(acc, owner, V[flat]); avg = acc / np.maximum(deg, 1)[:, None]
            V[zone] += 0.5 * (avg[zone] - V[zone])
            V[:, 1] = np.minimum(V[:, 1], fm)
            dd = ((V - Vs) * Nv).sum(1); low = zone & (dd < want); V[low] += (want[low] - dd[low])[:, None] * Nv[low]
        tinfo['zone'] = int(zone.sum())
    ob = _obj_from('Robin | dress bodice', V, F)
    pins = top_edge
    # skin hidden under the bodice only far (> 15 mm) from its open edge: through any gap you see skin, never the inside
    # skin hidden only where the smooth skin is inside the user's fill AND > 15 mm (along the skin) from his line
    srcs = np.unique(E[blocked].ravel()); dS = np.full(len(S), 1e9); dS[srcs] = 0.0
    adjw = [[] for _ in S]
    for (u, v) in E:
        w = float(np.linalg.norm(S[u] - S[v])); adjw[u].append((v, w)); adjw[v].append((u, w))
    h = [(0.0, int(i)) for i in srcs]; heapq.heapify(h)
    while h:
        d, v = heapq.heappop(h)
        if d > dS[v]: continue
        for u, w in adjw[v]:
            if d + w < dS[u]: dS[u] = d + w; heapq.heappush(h, (d + w, u))
    P = M['P']; kd2 = KDTree(len(S))
    for k, q in enumerate(S): kd2.insert(tuple(q), k)
    kd2.balance()
    hide = np.zeros(len(P), bool)
    band = M['skin'] & (P[:, 2] > wz - 0.01) & (P[:, 2] < M['armpit_z'] + 0.05)
    for i in np.nonzero(band)[0]:
        co, k, d = kd2.find(tuple(P[i]))
        if d < 0.014 and filled[k] and dS[k] > 0.02 and (not open_bottom or S[k, 2] > wz + 0.022): hide[i] = True
    for c, r in circles:                                  # the skin under the circles is always covered (and flattened cloth sits above it)
        hide |= M['skin'] & (np.linalg.norm(P - c, axis=1) < 1.25 * r)
    # the mask removes every face touching a hidden vertex (her faces are 1-2 cm): keep only vertices whose whole ring is hidden
    nbc = [[] for _ in P]
    for e in body.data.edges: a, b = e.vertices; nbc[a].append(b); nbc[b].append(a)
    hide = np.array([hide[i] and all(hide[j] for j in nbc[i]) for i in range(len(P))])
    bpy.data.meshes.remove(me)
    return ob, hide, dict(faces=len(F), top_edge=len(top_edge), pins=len(pins), outline_pts=int(len(Lc)), filled=int(filled.sum()), circles=len(circles), foam_mm=round(foam * 1000, 1), max_lift_mm=round(float(want.max()) * 1000, 1), tension=tinfo)


TORSO_CENTER = (0.0, -0.043, 1.1932)      # the dress painter's origin (torso export), metres


def _upper_hull(pts):
    """Front envelope (upper convex hull) of 2D points (x, front): fabric stretched across a body slice."""
    pts = sorted(map(tuple, pts)); up = []
    for p in pts:
        while len(up) >= 2 and (up[-1][0] - up[-2][0]) * (p[1] - up[-2][1]) - (up[-1][1] - up[-2][1]) * (p[0] - up[-2][0]) >= 0: up.pop()
        up.append(p)
    return np.array(up)


def _apply_tension(V, S, M, path, nbr, fade_mm=25.0):
    """User's tension arc (30 Nov 2026): under the bust the fabric hangs from the bust along his arc instead of tucking
    under it, bridges the cleavage, and blends into the body at the sides and above the hem. Only pushes cloth outward."""
    cx, cy, cz = TORSO_CENTER
    arc = np.array([[float(v) for v in t.split(',')] for ln in open(path) if not ln.startswith('#') for t in ln.split()])
    arc = arc[np.argsort(arc[:, 0])]                                      # (painter y up, painter z front), mm
    toP = lambda A: np.c_[(A[:, 0] - cx) * 1000, (A[:, 2] - cz) * 1000, -(A[:, 1] - cy) * 1000]
    Vp, Sp = toP(V), toP(S); ap = toP(np.array([M['apex']]))[0]; ax_ = abs(ap[0]); ay = ap[1]
    bot = (M['waist_z'] - 0.002 - cz) * 1000
    def hull_at(y):
        sl = Sp[np.abs(Sp[:, 1] - y) < 2.5]
        sl = sl[sl[:, 2] > np.percentile(sl[:, 2], 40)] if len(sl) > 8 else sl
        H = _upper_hull(sl[:, [0, 2]]) if len(sl) > 2 else None
        return (lambda x: np.interp(x, H[:, 0], H[:, 1], left=-1e9, right=-1e9)) if H is not None and len(H) > 1 else (lambda x: np.full_like(np.asarray(x, float), -1e9))
    Hb = hull_at(ay); drop = lambda x: float(Hb(np.array([ax_]))[0]) - Hb(x)
    # the arc, extended below its end with its last slope (it meets the body there)
    k = (arc[5, 1] - arc[0, 1]) / (arc[5, 0] - arc[0, 0])
    Fz = lambda y: np.where(y >= arc[0, 0], np.interp(y, arc[:, 0], arc[:, 1]), arc[0, 1] + (y - arc[0, 0]) * k)
    sel = np.nonzero((Vp[:, 1] < ay) & (Vp[:, 1] > bot) & (Vp[:, 2] > 0) & (np.abs(Vp[:, 0]) < ax_ + 90))[0]
    hulls = {}; moved = 0; gmax = 0.0
    for i in sel:
        yb = int(round(Vp[i, 1] / 3.0))
        if yb not in hulls: hulls[yb] = hull_at(yb * 3.0)
        x, y, z = Vp[i]
        T = float(Fz(np.array(y))) - float(drop(np.array([x]))[0])
        fade = np.clip((y - bot) / fade_mm, 0, 1); fade = fade * fade * (3 - 2 * fade)
        hz = float(hulls[yb](np.array([x]))[0])
        dcol = abs(abs(x) - ax_); w = np.clip((75.0 - dcol) / 30.0, 0, 1); w = w * w * (3 - 2 * w)   # under each cup only (no shelf)
        if hz < -1e8 or (w == 0 and (abs(x) > ax_ or hz - z > 45)): continue   # sides and back of her: never pulled forward
        T = hz + max(0.0, T - hz) * fade * w
        T = min(T, z + 75.0)
        r = 6.0; h = np.clip(0.5 + 0.5 * (T - z) / r, 0, 1); zn = T * h + z * (1 - h) + r * h * (1 - h)   # smooth max (no crease)
        if zn > z + 0.2: gmax = max(gmax, zn - z); Vp[i, 2] = zn; moved += 1
    for it in range(8):                                                   # soften the edge of the moved zone
        avg = np.array([Vp[n].mean(0) if len(n) else Vp[q] for q, n in enumerate(nbr)])
        nz = Vp[:, 2] * 0.5 + avg[:, 2] * 0.5; Vp[sel, 2] = np.maximum(Vp[sel, 2], nz[sel])
    V[:, 1] = cy - Vp[:, 2] / 1000.0
    return dict(moved=int(moved), max_out_mm=round(gmax, 1))


def build_v2(body, rig):
    M = measure(body, rig)
    bod, hide, bi = make_bodice_outline(body, M)
    sk, si = make_skirt(body, M)
    P = M['P']; arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - 0.07) & (P[:, 2] < M['waist_z'] + 0.01)
    n_hidden = finish(body, rig, [bod, sk], hide)
    return [bod, sk], dict(version=2, bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                           apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v3: evening gown (user's design, 30 Nov 2026): emerald satin, strapless, open back to the waist,
# fitted skirt above the knee, his circles flatten the cloth over the nipples ----------------
def satin_material(rgb=(0.0012, 0.024, 0.011)):
    m = bpy.data.materials.new('Robin emerald satin'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = rgb + (1,); bs.inputs['Roughness'].default_value = 0.42
    for k, v in (('Anisotropic', 0.55), ('Sheen Weight', 0.25), ('Sheen Roughness', 0.45), ('Specular IOR Level', 0.35)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    if 'Sheen Tint' in bs.inputs: bs.inputs['Sheen Tint'].default_value = (0.2, 0.55, 0.4, 1)
    # soft fabric ripples (satin is never perfectly smooth: no plastic look)
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 2.0; mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 0.35)
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.12; bp.inputs['Distance'].default_value = 0.004
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    tg = nt.nodes.new('ShaderNodeTangent'); tg.direction_type = 'RADIAL'; tg.axis = 'Z'
    if 'Tangent' in bs.inputs: nt.links.new(tg.outputs['Tangent'], bs.inputs['Tangent'])
    return m


def _hull_radius(P2, xc, yc, th):
    """Radius of the 2D convex hull of a body slice, per angle (a fitted skirt spans between the thighs)."""
    pts = sorted(map(tuple, np.round(P2, 6)))                 # monotone-chain convex hull (no scipy in Blender)
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    H = np.array(lo[:-1] + up[:-1]); H = np.vstack([H, H[:1]])
    out = np.zeros(len(th))
    for k, a in enumerate(th):
        d = np.array([math.cos(a), math.sin(a)]); best = 0.0
        for p0, p1 in zip(H[:-1] - [xc, yc], H[1:] - [xc, yc]):
            e = p1 - p0; den = d[0] * e[1] - d[1] * e[0]
            if abs(den) < 1e-12: continue
            t = (p0[0] * e[1] - p0[1] * e[0]) / den; u = (p0[0] * d[1] - p0[1] * d[0]) / den
            if t > 0 and -1e-6 <= u <= 1 + 1e-6: best = max(best, t)
        out[k] = best
    return out


def make_skirt_fitted(body, rig, M, ease_top=0.004, ease_hem=0.010, n_around=96, n_rings=40):
    P, skin, xc, wz = M['P'], M['skin'], M['xc'], M['waist_z']
    knee = min(float((rig.matrix_world @ rig.pose.bones[b].head).z) for b in ('lowerleg01.L', 'lowerleg01.R'))
    hem_z = knee + 0.07
    limbs = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    low = skin & ~limbs
    yc = float(np.median(P[low & (np.abs(P[:, 2] - wz) < 0.01), 1]))
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    rings = []; widest = None
    for k in range(n_rings):
        t = k / (n_rings - 1); z = (wz + 0.004) - t * (wz + 0.004 - hem_z)
        sl = low & (np.abs(P[:, 2] - z) < 0.008)
        r = _hull_radius(P[sl][:, :2], xc, yc, th) + (0.0012 if k == 0 else ease_top) + (ease_hem - ease_top) * t
        if widest is not None and z < M['crotch_z'] + 0.05: r = np.maximum(r, widest * (0.97 - 0.12 * max(0.0, (M['crotch_z'] - z) / max(M['crotch_z'] - hem_z, 1e-3))))
        if z < M['crotch_z'] + 0.12 and (widest is None or r.mean() > widest.mean()): widest = r.copy()
        rings.append(np.c_[xc + r * np.cos(th), yc + r * np.sin(th), np.full(n_around, z)])
    R = np.array(rings)
    for _ in range(3):                                      # smooth along the height (no ridges)
        R[1:-1] = R[1:-1] * 0.5 + (R[:-2] + R[2:]) * 0.25
    verts = R.reshape(-1, 3)
    faces = [[k * n_around + i, k * n_around + (i + 1) % n_around, (k + 1) * n_around + (i + 1) % n_around, (k + 1) * n_around + i]
             for k in range(n_rings - 1) for i in range(n_around)]
    ob = _obj_from('Robin | dress skirt', verts, faces)
    # skin fully inside the skirt is hidden (keeps the skin from poking through when she moves)
    hide = low & (P[:, 2] < wz - 0.03) & (P[:, 2] > hem_z + 0.035)
    return ob, hide, dict(hem_z=round(hem_z, 3), knee_z=round(knee, 3), rings=n_rings, around=n_around)


def build_v3(body, rig):
    M = measure(body, rig)
    bod, hide, bi = make_bodice_outline(body, M, path='refs/dress_outline_v3.txt')
    sk, hide2, si = make_skirt_fitted(body, rig, M)
    P = M['P']; arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - 0.07) & (P[:, 2] < M['waist_z'] - 0.03)
    nbc = [[] for _ in P]
    for e in body.data.edges: a, b = e.vertices; nbc[a].append(b); nbc[b].append(a)
    hide2 = np.array([hide2[i] and all(hide2[j] for j in nbc[i]) for i in range(len(P))])
    n_hidden = finish(body, rig, [bod, sk], hide | hide2, mat=satin_material())
    return [bod, sk], dict(version=3, bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                           apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v5: bandage dress (user's idea, 30 Nov 2026): the v3 cut (strapless, V front, open back, his circles,
# fitted skirt) wrapped in 5 cm strips. Each strip is a real piece of cloth that bulges a little and overlaps the strip
# below it (shingles: no gap shows), knit fabric with a hair-like sheen running along the strip ----------------
def bandage_material(rgb=(0.0016, 0.030, 0.014)):
    m = bpy.data.materials.new('Robin emerald bandage knit'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = rgb + (1,); bs.inputs['Roughness'].default_value = 0.5
    for k, v in (('Anisotropic', 0.75), ('Sheen Weight', 0.6), ('Sheen Roughness', 0.35), ('Specular IOR Level', 0.3)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    if 'Sheen Tint' in bs.inputs: bs.inputs['Sheen Tint'].default_value = (0.25, 0.7, 0.5, 1)
    tg = nt.nodes.new('ShaderNodeTangent'); tg.direction_type = 'RADIAL'; tg.axis = 'Z'      # sheen runs around her, along each strip
    if 'Tangent' in bs.inputs: nt.links.new(tg.outputs['Tangent'], bs.inputs['Tangent'])
    # knit grain: fine noise stretched along the strip (like many hairs side by side), very soft
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (0.25, 0.25, 6.0)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 60.0; nz.inputs['Detail'].default_value = 1.0
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.06; bp.inputs['Distance'].default_value = 0.002
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return m


def make_bandage(objs, xc, yc, H=0.05, ov=0.005, top_off=0.0006, bot_off=0.0020, bulge=0.0007, step=0.01):
    """Cut the dress surface into horizontal strips H tall (each reaches ov below its seam), lift each one: low edge over
    the strip below, round in the middle. Returns one mesh object holding every strip."""
    import bmesh
    bm = bmesh.new()
    for ob in objs:
        b2 = bmesh.new(); b2.from_mesh(ob.data); b2.normal_update()
        s = sum((v.normal.x * (v.co.x - xc) + v.normal.y * (v.co.y - yc)) for v in b2.verts)
        if s < 0: bmesh.ops.reverse_faces(b2, faces=b2.faces[:])
        tmp = bpy.data.meshes.new('tmp'); b2.to_mesh(tmp); b2.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
        bpy.data.objects.remove(ob)
    zmin = min(v.co.z for v in bm.verts); zmax = max(v.co.z for v in bm.verts)
    seams = [zmin + 0.004 + k * H for k in range(int((zmax - zmin) / H) + 2)]
    cuts = sorted({round(z, 5) for s0 in seams for z in [s0, s0 - ov] + [s0 + j * step for j in range(1, int(H / step))]})
    for z in cuts:
        if zmin < z < zmax:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
    bm.normal_update(); bm.verts.index_update()
    V, F = [], []
    for k, s0 in enumerate(seams):
        lo, hi = s0 - ov, s0 + H
        fs = [f for f in bm.faces if lo - 1e-5 <= f.calc_center_median().z <= hi + 1e-5]
        if not fs: continue
        idx = {}
        for f in fs:
            row = []
            for v in f.verts:
                if v.index not in idx:
                    s = min(max((v.co.z - lo) / (hi - lo), 0.0), 1.0)
                    off = top_off + (bot_off - top_off) * (1 - s) + bulge * math.sin(math.pi * s)
                    idx[v.index] = len(V); V.append(tuple(v.co + v.normal * off))
                row.append(idx[v.index])
            F.append(row)
    bm.free()
    return _obj_from('Robin | bandage dress', V, F), dict(strips=len(seams), faces=len(F))


def build_v5(body, rig):
    M = measure(body, rig)
    bod, hide, bi = make_bodice_outline(body, M, path='refs/dress_outline_v3.txt')
    sk, hide2, si = make_skirt_fitted(body, rig, M)
    P = M['P']; arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    yc = float(np.median(P[M['skin'] & ~arms & (np.abs(P[:, 2] - M['waist_z']) < 0.01), 1]))
    dress, info = make_bandage([bod, sk], M['xc'], yc)
    hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - 0.07) & (P[:, 2] < M['waist_z'] - 0.03)
    nbc = [[] for _ in P]
    for e in body.data.edges: a, b = e.vertices; nbc[a].append(b); nbc[b].append(a)
    hide2 = np.array([hide2[i] and all(hide2[j] for j in nbc[i]) for i in range(len(P))])
    n_hidden = finish(body, rig, [dress], hide | hide2, mat=bandage_material())
    dress.modifiers['thickness'].thickness = 0.0009
    return [dress], dict(version=5, bandage=info, bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                         apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v6: the white summer dress (v2) with hidden foam cups over the bust (user's choice, 30 Nov 2026) ----------------
SKIRT_DROP = 0.0       # m: the skirt starts this far below the waist, the belly shows between top and skirt (user, 30 Nov 2026)


def build_v6(body, rig):
    M = measure(body, rig); drop = float(SKIRT_DROP)
    bod, hide, bi = make_bodice_outline(body, M, foam=0.006, open_bottom=drop > 0)
    sk, si = make_skirt(body, M, drop=drop)
    P = M['P']; arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    if drop > 0: hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - drop - 0.07) & (P[:, 2] < M['waist_z'] - drop - 0.015)
    else: hide |= M['skin'] & ~arms & (P[:, 2] > M['waist_z'] - 0.07) & (P[:, 2] < M['waist_z'] + 0.01)
    si['drop_cm'] = round(drop * 100, 1)
    n_hidden = finish(body, rig, [bod, sk], hide)
    return [bod, sk], dict(version=6, bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                           apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v7 (user, 30 Nov 2026): bare belly; the skirt is a fitted yoke (a band hugging her hips, level top edge
# parallel to the top's hem) and a soft flounce sewn under it at his line, with more fabric at the back and sides ----------------
def make_yoke_flounce(body, rig, M, drop=0.08, yoke_h=0.08, n_around=144, frames=80, seed=7, uv=False):
    P, skin, xc, wz = M['P'], M['skin'], M['xc'], M['waist_z']
    limbs = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    low = skin & ~limbs
    top_z = wz - drop + 0.012; seam_z = top_z - yoke_h; hem_z = M['crotch_z'] - 0.085
    yc = float(np.median(P[low & (np.abs(P[:, 2] - top_z) < 0.01), 1]))
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    # yoke: level rings on the convex hull of each body slice (hugs, no crumple), 1.5 mm at the top edge, 3 mm at the seam
    nr = 12; R = []
    for k in range(nr):
        t = k / (nr - 1); z = top_z - t * yoke_h
        sl = low & (np.abs(P[:, 2] - z) < 0.008)
        r = _hull_radius(P[sl][:, :2], xc, yc, th) + 0.004 + 0.001 * t
        R.append(r)
    R = np.array(R)
    for _ in range(3): R[1:-1] = np.maximum(R[1:-1], R[1:-1] * 0.5 + (R[:-2] + R[2:]) * 0.25)   # smooth outward only
    R = np.maximum.accumulate(R, axis=0)                    # never narrower lower down (a skirt does not tuck in)
    yv = [(xc + R[k] * np.cos(th), yc + R[k] * np.sin(th), np.full(n_around, top_z - k / (nr - 1) * yoke_h)) for k in range(nr)]
    yv = np.concatenate([np.c_[a, b, c] for a, b, c in yv])
    quad = lambda rows: [[k * n_around + i, k * n_around + (i + 1) % n_around, (k + 1) * n_around + (i + 1) % n_around, (k + 1) * n_around + i]
                         for k in range(rows - 1) for i in range(n_around)]
    yoke = _obj_from('Robin | dress yoke', yv, quad(nr))
    # flounce: a cone sewn 6 mm above the seam; extra fabric uneven around her (more at the back and sides, a little random)
    rng = np.random.default_rng(seed); w_back = (1 + np.sin(th)) / 2
    var = sum(rng.uniform(0.004, 0.008) * np.sin(h * th + rng.uniform(0, 6.283)) for h in (3, 5, 7))
    flare = 0.085 + 0.05 * w_back + var
    r0 = R[-1] + 0.0012; z0 = seam_z + 0.006; nf = 30; fv = []
    for k in range(nf):
        t = k / (nf - 1); z = z0 - t * (z0 - hem_z)
        r = r0 + flare * t ** 1.15
        fv.append(np.c_[xc + r * np.cos(th), yc + r * np.sin(th), np.full(n_around, z)])
    fl = _obj_from('Robin | dress flounce', np.concatenate(fv), quad(nf))
    pin = fl.vertex_groups.new(name='pin'); pin.add(list(range(n_around)), 1.0, 'REPLACE')
    if uv: cyl_uv(yoke, xc, yc); cyl_uv(fl, xc, yc)      # print pattern made before the fall: it folds with the cloth
    col = body.modifiers.get('Robin collision') or body.modifiers.new('Robin collision', 'COLLISION')
    body.collision.thickness_outer = 0.004; body.collision.cloth_friction = 5.0
    cl = fl.modifiers.new('cloth', 'CLOTH'); st = cl.settings
    st.quality = 10; st.mass = 0.15; st.tension_stiffness = 8; st.compression_stiffness = 8; st.shear_stiffness = 3; st.bending_stiffness = 0.08
    st.air_damping = 2.5; st.vertex_group_mass = 'pin'
    cl.collision_settings.distance_min = 0.003; cl.collision_settings.use_self_collision = True; cl.collision_settings.self_distance_min = 0.002
    sc = bpy.context.scene; f0, f1 = sc.frame_start, sc.frame_end
    sc.frame_start = 1; sc.frame_end = frames; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); ev = fl.evaluated_get(dg)
    newme = bpy.data.meshes.new_from_object(ev); fl.modifiers.remove(cl); old = fl.data; fl.data = newme; bpy.data.meshes.remove(old)
    for p in fl.data.polygons: p.use_smooth = True
    sc.frame_start, sc.frame_end = f0, f1; sc.frame_set(1)
    body.modifiers.remove(body.modifiers['Robin collision'])
    hide = low & (P[:, 2] < top_z - 0.006) & (P[:, 2] > seam_z - 0.01)
    Q = np.array([tuple(v.co) for v in fl.data.vertices])
    return [yoke, fl], hide, dict(top_z=round(top_z, 3), seam_z=round(seam_z, 3), hem_z=round(hem_z, 3),
                                  hem_drop_mm=round(float((hem_z - Q[-n_around:, 2].mean()) * 1000), 1))


def build_v7(body, rig):
    M = measure(body, rig); drop = float(SKIRT_DROP) or 0.08
    bod, hide, bi = make_bodice_outline(body, M, foam=0.006, open_bottom=True)
    sk, hide2, si = make_yoke_flounce(body, rig, M, drop=drop)
    P = M['P']
    nbc = [[] for _ in P]
    for e in body.data.edges: a, b = e.vertices; nbc[a].append(b); nbc[b].append(a)
    hide2 = np.array([hide2[i] and all(hide2[j] for j in nbc[i]) for i in range(len(P))])
    n_hidden = finish(body, rig, [bod] + sk, hide | hide2)
    si['drop_cm'] = round(drop * 100, 1)
    return [bod] + sk, dict(version=7, bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                            apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v8 (user, 30 Nov 2026): cherry print (his ChatGPT cherry, refs/cherry_tile.png: 9 x 12 cm half-drop tile,
# cherries 1.2 cm, upright) on cream cotton. The print lives in a UV map made at rest, so it sticks to the fabric ----------------
TILE_W, TILE_H = 0.09, 0.12
TENSION = None          # path of the user's tension arc (dress=9 sets refs/dress_tension_v1.txt)


def cyl_uv(ob, xc, yc, nth=96, dz=0.01):
    """Flat pattern for a piece around her body, like a tailor's pattern: u = real distance around her at that height
    (from the front centre), v = real distance up along the surface. The cut (zipper) is at the back centre."""
    me = ob.data; Q = np.array([tuple(v.co) for v in me.vertices])
    th = np.arctan2(Q[:, 1] - yc, Q[:, 0] - xc); th = np.where(th > math.pi / 2, th - 2 * math.pi, th)   # front = -pi/2, seam at the back
    r = np.hypot(Q[:, 0] - xc, Q[:, 1] - yc)
    t0 = -1.5 * math.pi; tg = t0 + (np.arange(nth) + 0.5) * 2 * math.pi / nth
    z0 = Q[:, 2].min() - 1e-6; nz = int((Q[:, 2].max() - z0) / dz) + 2; zg = z0 + np.arange(nz) * dz
    ti = np.clip(((th - t0) / (2 * math.pi) * nth).astype(int), 0, nth - 1); zi = np.clip(np.round((Q[:, 2] - z0) / dz).astype(int), 0, nz - 1)
    G = np.full((nz, nth), np.nan); acc = {}
    for a_, b_, rr in zip(zi, ti, r): acc.setdefault((a_, b_), []).append(rr)
    for (a_, b_), v in acc.items(): G[a_, b_] = np.median(v)
    for j in range(nz):                                    # fill empty cells along the ring (periodic), then from the nearest row
        ok = ~np.isnan(G[j])
        if ok.sum() >= 2: G[j] = np.interp(tg, np.r_[tg[ok] - 2 * math.pi, tg[ok], tg[ok] + 2 * math.pi], np.tile(G[j, ok], 3))
    rows = [j for j in range(nz) if not np.isnan(G[j]).any()]
    for j in range(nz):
        if np.isnan(G[j]).any(): G[j] = G[min(rows, key=lambda k: abs(k - j))]
    for _ in range(3):                                     # gentle smoothing (no wobble in the print)
        G = G * 0.5 + (np.roll(G, 1, 1) + np.roll(G, -1, 1)) * 0.25
        G[1:-1] = G[1:-1] * 0.5 + (G[:-2] + G[2:]) * 0.25
    dth = 2 * math.pi / nth
    U = np.cumsum(G * dth, axis=1); fc = int((-0.5 * math.pi - t0) / dth); U = U - U[:, [fc]]
    dv = np.sqrt(dz ** 2 + np.diff(G, axis=0) ** 2); Vg = np.vstack([np.zeros((1, nth)), np.cumsum(dv, axis=0)]) + z0
    fz = np.clip((Q[:, 2] - z0) / dz, 0, nz - 1.001); ft = np.clip((th - t0) / dth - 0.5, 0, nth - 1.001)
    z_ = fz.astype(int); t_ = ft.astype(int); wz_ = fz - z_; wt = ft - t_
    bil = lambda A: (A[z_, t_] * (1 - wz_) * (1 - wt) + A[z_ + 1, t_] * wz_ * (1 - wt) + A[z_, t_ + 1] * (1 - wz_) * wt + A[z_ + 1, t_ + 1] * wz_ * wt)
    Uu = bil(U) / TILE_W; Vv = bil(Vg) / TILE_H
    C = np.interp(fz, np.arange(nz), (G * dth).sum(1)) / TILE_W      # one full turn, for faces across the back seam
    uv = me.uv_layers.new(name='print'); me.uv_layers.active = uv
    for poly in me.polygons:
        vs = [me.loops[li].vertex_index for li in poly.loop_indices]; across = np.ptp(th[vs]) > math.pi
        for li, vi in zip(poly.loop_indices, vs):
            u = Uu[vi] + (C[vi] if across and th[vi] < -0.5 * math.pi else 0.0)
            uv.data[li].uv = (float(u), float(Vv[vi]))


def relax_uv(ob, xc, yc):
    """Bodice (curvy: cups, cleavage): a real low-stretch unwrap (Blender's conformal), cut at the back centre, then turned and
    scaled to match the tailor's pattern so the cherries stay upright and 1.2 cm, never smeared."""
    import bmesh
    me = ob.data; L = me.uv_layers['print']
    tgt = np.array([tuple(d.uv) for d in L.data]) * [TILE_W, TILE_H]
    Q = np.array([tuple(v.co) for v in me.vertices]); th = np.arctan2(Q[:, 1] - yc, Q[:, 0] - xc); th = np.where(th > math.pi / 2, th - 2 * math.pi, th)
    bm = bmesh.new(); bm.from_mesh(me)
    for e in bm.edges:
        a_, b_ = e.verts; e.seam = abs(th[a_.index] - th[b_.index]) > math.pi
    bm.to_mesh(me); bm.free()
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.0); bpy.ops.object.mode_set(mode='OBJECT')
    src = np.array([tuple(d.uv) for d in me.uv_layers['print'].data])
    # islands (faces joined across non-seam edges); fit each with a similarity transform (turn + uniform scale + shift)
    par = list(range(len(me.polygons)))
    def f_(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    seam = {tuple(sorted(e.vertices)) for e in me.edges if e.use_seam}; owner = {}
    for poly in me.polygons:
        for ek in poly.edge_keys:
            if ek in seam: continue
            if ek in owner: par[f_(poly.index)] = f_(owner[ek])
            else: owner[ek] = poly.index
    isl = {}
    for poly in me.polygons: isl.setdefault(f_(poly.index), []).extend(poly.loop_indices)
    out = src.copy()
    for loops in isl.values():
        X = src[loops]; Y = tgt[loops]; mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my
        Um, Sg, Vt = np.linalg.svd(Yc.T @ Xc); Dm = np.diag([1, np.sign(np.linalg.det(Um @ Vt))]); Rm = Um @ Dm @ Vt
        sc = np.trace(np.diag(Sg) @ Dm) / max((Xc ** 2).sum(), 1e-12)
        out[loops] = (sc * (Rm @ Xc.T)).T + my
    for i, d in enumerate(me.uv_layers['print'].data): d.uv = (float(out[i, 0] / TILE_W), float(out[i, 1] / TILE_H))
    return len(isl)


def cherry_material():
    import pathlib
    m = bpy.data.materials.new('Robin cherry cotton'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value = 0.82
    for k, v in (('Sheen Weight', 0.3), ('Sheen Roughness', 0.6), ('Specular IOR Level', 0.35)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    img = bpy.data.images.load(str(pathlib.Path('refs/cherry_tile.png').resolve())); img.pack()
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img; tx.extension = 'REPEAT'; tx.interpolation = 'Cubic'
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'print'
    nt.links.new(uvn.outputs['UV'], tx.inputs['Vector']); nt.links.new(tx.outputs['Color'], bs.inputs['Base Color'])
    return m


def build_v8(body, rig):
    M = measure(body, rig); drop = float(SKIRT_DROP) or 0.08
    bod, hide, bi = make_bodice_outline(body, M, foam=0.006, open_bottom=True, tension=TENSION)
    P = M['P']; limbs = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    yc = float(np.median(P[M['skin'] & ~limbs & (np.abs(P[:, 2] - M['waist_z']) < 0.01), 1]))
    cyl_uv(bod, M['xc'], yc); bi['uv_islands'] = relax_uv(bod, M['xc'], yc)
    sk, hide2, si = make_yoke_flounce(body, rig, M, drop=drop, uv=True)
    nbc = [[] for _ in P]
    for e in body.data.edges: a, b = e.vertices; nbc[a].append(b); nbc[b].append(a)
    hide2 = np.array([hide2[i] and all(hide2[j] for j in nbc[i]) for i in range(len(P))])
    n_hidden = finish(body, rig, [bod] + sk, hide | hide2, mat=cherry_material())
    si['drop_cm'] = round(drop * 100, 1)
    return [bod] + sk, dict(version=8, print='cherry', bodice=bi, skirt=si, hidden_skin_verts=n_hidden, waist_z=round(M['waist_z'], 3),
                            apex_z=round(float(M['apex'][2]), 3), crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))


# ---------------- v10 (user, 30 Nov 2026): DRAPING. A plain closed base dress from the neck to the knees, real cloth (gravity,
# collision with her body), no tension and no padding: the "first fitting". Later we cut styles out of it and tighten where
# he marks. Colour: light heather grey (shows the folds; the colour is only a material, changed later without re-simulating) ----------------
def heather_material(base=(0.30, 0.30, 0.31)):
    m = bpy.data.materials.new('Robin heather cotton'); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes['Principled BSDF']
    bs.inputs['Roughness'].default_value = 0.85
    for k, v in (('Sheen Weight', 0.5), ('Sheen Roughness', 0.5), ('Specular IOR Level', 0.3)):
        if k in bs.inputs: bs.inputs[k].default_value = v
    tc = nt.nodes.new('ShaderNodeTexCoord')
    fine = nt.nodes.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 900.0; fine.inputs['Detail'].default_value = 0.0   # melange threads
    big = nt.nodes.new('ShaderNodeTexNoise'); big.inputs['Scale'].default_value = 6.0; big.inputs['Detail'].default_value = 1.0       # dye unevenness
    for n in (fine, big): nt.links.new(tc.outputs['Object'], n.inputs['Vector'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[6].default_value = tuple(c * 0.78 for c in base) + (1,); mx.inputs[7].default_value = tuple(min(1, c * 1.22) for c in base) + (1,)
    nt.links.new(fine.outputs['Fac'], mx.inputs[0])
    mx2 = nt.nodes.new('ShaderNodeMix'); mx2.data_type = 'RGBA'; mx2.blend_type = 'MULTIPLY'; mx2.inputs[0].default_value = 0.12
    nt.links.new(mx.outputs[2], mx2.inputs[6]); nt.links.new(big.outputs['Color'], mx2.inputs[7]); nt.links.new(mx2.outputs[2], bs.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.05; bp.inputs['Distance'].default_value = 0.0008
    nt.links.new(fine.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
    return m


def make_base_dress(body, rig, M, ease=0.012, n_around=128, ring_dz=0.012, frames=70):
    from mathutils.kdtree import KDTree
    P, skin, xc = M['P'], M['skin'], M['xc']
    mw = rig.matrix_world
    nb = rig.pose.bones.get('neck01') or rig.pose.bones.get('neck')
    top_z = float((mw @ nb.head).z) + 0.008 if nb else M['armpit_z'] + 0.13
    knee = min(float((mw @ rig.pose.bones[b].head).z) for b in ('lowerleg01.L', 'lowerleg01.R'))
    hem_z = knee + 0.01
    arms = np.array([d.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal')) for d in M['dom']])
    core = skin & ~arms
    yc = float(np.median(P[core & (np.abs(P[:, 2] - M['waist_z']) < 0.01), 1]))
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    zs = np.arange(top_z, hem_z, -ring_dz); R = []
    for z in zs:
        sl = core & (np.abs(P[:, 2] - z) < 0.007)
        R.append(_hull_radius(P[sl][:, :2], xc, yc, th) if sl.sum() > 4 else (R[-1] if R else np.full(n_around, 0.06)))
    R = np.array(R)
    for _ in range(3): R[1:-1] = np.maximum(R[1:-1], R[1:-1] * 0.5 + (R[:-2] + R[2:]) * 0.25)
    ka = int(np.argmin(np.abs(zs - float(M['apex'][2]))))
    R[ka:] = np.maximum.accumulate(R[ka:], axis=0)          # below the bust it falls straight (a sack), wider only over the hips
    R = R + ease; R[0] = R[0] - ease + 0.004                  # the neck ring sits close
    verts = np.concatenate([np.c_[xc + R[k] * np.cos(th), yc + R[k] * np.sin(th), np.full(n_around, zs[k])] for k in range(len(zs))])
    nr = len(zs)
    faces = [[k * n_around + i, k * n_around + (i + 1) % n_around, (k + 1) * n_around + (i + 1) % n_around, (k + 1) * n_around + i]
             for k in range(nr - 1) for i in range(n_around)]
    # arm holes: no cloth where her upper arms and shoulders pass through the tube
    up = skin & np.array([d.startswith(('upperarm', 'lowerarm')) for d in M['dom']]) & (P[:, 2] > M['armpit_z'] - 0.12)
    kd = KDTree(int(up.sum()))
    for k, q in enumerate(P[up]): kd.insert(tuple(q), k)
    kd.balance()
    keep = []
    for f in faces:
        c = verts[f].mean(0)
        if kd.find(tuple(c))[2] > 0.035: keep.append(f)
    used = sorted({i for f in keep for i in f}); remap = {v: k for k, v in enumerate(used)}
    V = verts[used]; F = [[remap[i] for i in f] for f in keep]
    ob = _obj_from('Robin | base dress', V, F)
    pin = ob.vertex_groups.new(name='pin'); pin.add([k for k, v in enumerate(V) if v[2] > zs[1] - 1e-4], 1.0, 'REPLACE')
    cyl_uv(ob, xc, yc)
    col = body.modifiers.get('Robin collision') or body.modifiers.new('Robin collision', 'COLLISION')
    body.collision.thickness_outer = 0.004; body.collision.cloth_friction = 5.0
    cl = ob.modifiers.new('cloth', 'CLOTH'); st = cl.settings
    # light, fine mesh (9k vertices): mass per vertex must be small or the cloth stretches to the floor (first try: 4.6 m)
    st.quality = 10; st.mass = 0.03; st.tension_stiffness = 40; st.compression_stiffness = 40; st.shear_stiffness = 15; st.bending_stiffness = 0.4
    st.air_damping = 2.0; st.vertex_group_mass = 'pin'
    cl.collision_settings.distance_min = 0.004; cl.collision_settings.use_self_collision = False
    sc = bpy.context.scene; f0, f1 = sc.frame_start, sc.frame_end
    sc.frame_start = 1; sc.frame_end = frames; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = frames
    import time; t0 = time.time()
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    newme = bpy.data.meshes.new_from_object(ev); ob.modifiers.remove(cl); old = ob.data; ob.data = newme; bpy.data.meshes.remove(old)
    for p in ob.data.polygons: p.use_smooth = True
    sc.frame_start, sc.frame_end = f0, f1; sc.frame_set(1)
    body.modifiers.remove(body.modifiers['Robin collision'])
    Q = np.array([tuple(v.co) for v in ob.data.vertices])
    E = np.array([tuple(e.vertices) for e in ob.data.edges]); st_ = np.linalg.norm(Q[E[:, 0]] - Q[E[:, 1]], axis=1) / np.maximum(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1), 1e-9)
    return ob, dict(top_z=round(top_z, 3), hem_z=round(hem_z, 3), rings=nr, verts=len(V), armhole_faces_removed=len(faces) - len(keep),
                    stretch_p99=round(float(np.percentile(st_, 99)), 3),
                    sim_s=round(time.time() - t0, 1), hem_drop_mm=round(float((V[:, 2].min() - Q[:, 2].min()) * 1000), 1))


def build_v10(body, rig):
    M = measure(body, rig)
    ob, info = make_base_dress(body, rig, M)
    finish(body, rig, [ob], np.zeros(len(M['P']), bool), mat=heather_material())
    return [ob], dict(version=10, base=info, waist_z=round(M['waist_z'], 3), apex_z=round(float(M['apex'][2]), 3),
                      crotch_z=round(M['crotch_z'], 3), armpit_z=round(M['armpit_z'], 3))
