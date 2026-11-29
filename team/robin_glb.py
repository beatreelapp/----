# Robin for the phone (29 Nov 2026): hazel-green eyes, and a light GLB (~200k triangles) of the whole character:
# body (skin texture, scalp tinted under the hair), eyes, brows, lashes, hair as cards (strands grouped into ribbons
# with a see-through strand texture, like phone games), the dress as a separate piece (toggle in the viewer).
import bpy, numpy as np, math


def hazel_eyes(eyes):
    """Recolour the iris texture: golden-brown near the pupil, olive green, dark limbal ring (realistic hazel-green)."""
    done = []
    for slot in eyes.material_slots:
        m = slot.material
        if not m or not m.use_nodes: continue
        for n in m.node_tree.nodes:
            if n.type != 'TEX_IMAGE' or not n.image or n.image.name in done: continue
            im = n.image; w, h = im.size
            if w < 64: continue
            px = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4); rgb = px[..., :3]
            mx = rgb.max(2); mn = rgb.min(2); sat = (mx - mn) / (mx + 1e-6)
            green = (sat > 0.12) & (rgb[..., 1] >= rgb[..., 0]) & (rgb[..., 1] >= rgb[..., 2] * 0.9)
            if green.sum() < 50: continue
            yy, xx = np.nonzero(green); pts = np.c_[yy, xx].astype(float)
            cen = pts[[np.argmin(pts.sum(1)), np.argmax(pts.sum(1))]]           # the texture holds two eyes: 2-means
            for _ in range(10):
                lab = np.argmin(((pts[:, None, :] - cen[None]) ** 2).sum(2), 1)
                cen = np.array([pts[lab == k].mean(0) if (lab == k).any() else cen[k] for k in range(2)])
            gy, gx = np.mgrid[0:h, 0:w]; t = np.ones((h, w))
            for k in range(2):
                rk = np.hypot(gy - cen[k, 0], gx - cen[k, 1]); rr = np.percentile(np.hypot(*(pts[lab == k] - cen[k]).T), 97) if (lab == k).any() else 1
                t = np.minimum(t, np.clip(rk / rr, 0, 1))
            lum = (0.3 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]); lum = lum / (np.percentile(lum[green], 70) + 1e-6)
            gold = np.array([0.62, 0.42, 0.14]); olive = np.array([0.36, 0.42, 0.17]); limb = np.array([0.12, 0.13, 0.07])
            a = np.clip((t - 0.25) / 0.35, 0, 1)[..., None]; b = np.clip((t - 0.78) / 0.22, 0, 1)[..., None]
            col = (gold * (1 - a) + olive * a) * (1 - b) + limb * b
            new = np.clip(col * np.clip(lum, 0.35, 1.6)[..., None], 0, 1)
            k = np.clip((sat - 0.12) / 0.1, 0, 1)[..., None] * green[..., None]
            rgb[:] = rgb * (1 - k) + new * k
            im.pixels.foreach_set(px.ravel()); im.update(); im.pack(); done.append(im.name)      # packed: renders and the GLB use the new pixels
    return done


def _strand_texture(name='robin_card_tex', w=96, h=384, rng=None):
    rng = rng or np.random.default_rng(5)
    a = np.zeros((h, w), np.float32)
    for _ in range(70):                                         # thin hairs across the card, tapering at the tip
        x0 = rng.uniform(2, w - 3); dx = rng.normal(0, 3); wd = rng.uniform(0.6, 1.4); L = rng.uniform(0.75, 1.0)
        ys = np.arange(h); xs = x0 + dx * ys / h
        for y in range(int(h * L)):
            x = xs[y]; i0 = int(x)
            for i in (i0 - 1, i0, i0 + 1):
                if 0 <= i < w: a[y, i] = max(a[y, i], np.clip(wd - abs(i + 0.5 - x), 0, 1) * (1 - 0.6 * y / h))
    v = np.linspace(0, 1, h)[:, None]
    root = np.array([0.10, 0.035, 0.02]); tip = np.array([0.36, 0.13, 0.06])
    col = root * (1 - v[..., None]) + tip * v[..., None]; col = np.broadcast_to(col, (h, w, 3))
    px = np.dstack([col, a]); im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(px[::-1].astype(np.float32).ravel())     # Blender images start at the bottom row
    im.pack(); return im


def hair_cards(hair_obj, ctr, max_cards=3600, grid=0.005, seg=16, rng=None):
    rng = rng or np.random.default_rng(3)
    hc = hair_obj.data; pos = np.empty(len(hc.points) * 3, np.float32); hc.attributes['position'].data.foreach_get('vector', pos)
    pos = pos.reshape(-1, 3); M = np.array(hair_obj.matrix_world); pos = pos @ M[:3, :3].T + M[:3, 3]
    offs = [c.first_point_index for c in hc.curves] + [len(pos)]; sizes = np.diff(offs)
    long_ = np.nonzero(sizes > 6)[0]; pos_in_long = {int(k): n for n, k in enumerate(long_)}
    roots = pos[np.array(offs[:-1])[long_]]
    key = np.floor(roots / grid).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True)
    groups = {}
    for k, g in zip(long_, inv.ravel()): groups.setdefault(int(g), []).append(int(k))
    gl = sorted(groups.values(), key=len, reverse=True)[:max_cards]
    V, F, UV, roots_out = [], [], [], []
    for g in gl:
        k = g[len(g) // 2]; P = pos[offs[k]:offs[k + 1]]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        if s[-1] < 0.004: continue
        t = np.linspace(0, s[-1], seg); Q = np.c_[[np.interp(t, s, P[:, j]) for j in range(3)]].T
        spread = float(np.std(roots[[pos_in_long[i] for i in g[:12]]], axis=0).mean()) if len(g) > 2 else 0.002
        width = float(np.clip(spread * 5 + 0.006, 0.006, 0.012))
        base = len(V)
        for i in range(seg):
            tg = Q[min(i + 1, seg - 1)] - Q[max(i - 1, 0)]; tg /= np.linalg.norm(tg) + 1e-9
            rad = Q[i] - ctr; rad /= np.linalg.norm(rad) + 1e-9
            side = np.cross(tg, rad); side /= np.linalg.norm(side) + 1e-9
            wi = width * (1 - 0.35 * i / (seg - 1))
            V += [Q[i] - side * wi / 2 + rad * 0.0004, Q[i] + side * wi / 2 + rad * 0.0004]
            UV += [(0.0, 1 - i / (seg - 1)), (1.0, 1 - i / (seg - 1))]
        for i in range(seg - 1):
            a = base + 2 * i; F.append((a, a + 1, a + 3, a + 2))
        roots_out.append(Q[0])
    me = bpy.data.meshes.new('Robin hair cards'); me.from_pydata([tuple(v) for v in V], [], F); me.update()
    uvl = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        for li in poly.loop_indices: uvl.data[li].uv = UV[me.loops[li].vertex_index]
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new('Robin hair cards', me); bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new('Robin hair cards'); mat.use_nodes = True; nt = mat.node_tree; bs = nt.nodes['Principled BSDF']
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = _strand_texture()
    nt.links.new(tx.outputs['Color'], bs.inputs['Base Color']); nt.links.new(tx.outputs['Alpha'], bs.inputs['Alpha'])
    bs.inputs['Roughness'].default_value = 0.45
    try: mat.blend_method = 'CLIP'; mat.alpha_threshold = 0.35
    except Exception: pass
    try: mat.surface_render_method = 'DITHERED'
    except Exception: pass
    mat.use_backface_culling = False; me.materials.append(mat)
    return ob, np.array(roots_out), len(F) * 2


def _baked_copy(obj, name, mat=None):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    me.transform(obj.matrix_world)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if mat is not None: me.materials.clear(); me.materials.append(mat)
    return ob


def _simple_mat(name, rgb, rough=0.6, image=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = tuple(rgb) + (1,); bs.inputs['Roughness'].default_value = rough
    if image is not None:
        tx = m.node_tree.nodes.new('ShaderNodeTexImage'); tx.image = image; m.node_tree.links.new(tx.outputs['Color'], bs.inputs['Base Color'])
    return m


def _all_nodes(tree, seen=None):
    seen = seen or set()
    for n in tree.nodes:
        yield n
        if n.type == 'GROUP' and n.node_tree and n.node_tree.name not in seen:
            seen.add(n.node_tree.name); yield from _all_nodes(n.node_tree, seen)


def _main_image(obj):
    best = None
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.use_nodes: continue
        for n in _all_nodes(m.node_tree):
            if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] >= 256:
                nm = (n.image.name + n.label + n.name).lower()
                score = n.image.size[0] + (100000 if any(k in nm for k in ('diffuse', 'albedo', 'color', 'skin', 'texture')) else 0) - (200000 if any(k in nm for k in ('normal', 'bump', 'rough', 'spec', 'sss', 'ao')) else 0)
                if best is None or score > best[0]: best = (score, n.image)
    return best[1] if best else None


def export(path, body, eyes, brow_obj, lash_obj, hair_obj, dress_objs, dress_mask_group='robin_under_dress', limit_px=1024):
    sc = bpy.context.scene; made = []; info = {}
    # frame 1, rest pose everything already; masks off for the body copy (the under-dress part becomes its own piece)
    mk = body.modifiers.get('Robin dress mask'); was = None
    if mk: was = mk.show_viewport; mk.show_viewport = False
    skin_img = _main_image(body)
    body_mat = _simple_mat('Robin skin', (0.72, 0.42, 0.30) if skin_img is None else (1, 1, 1), 0.55, skin_img); info['skin_texture'] = skin_img.name if skin_img else None
    b = _baked_copy(body, 'Robin body', body_mat); made.append(b)
    if mk: mk.show_viewport = was
    # scalp tint under the hair (vertex colour), split the skin under the dress into its own object
    hair = None
    if hair_obj is not None:
        ctr = np.array(hair_obj.matrix_world.translation)
        P = np.array([tuple(v.co) for v in b.data.vertices]); ctr = P[P[:, 2] > P[:, 2].max() - 0.25].mean(0)
        hair, roots, ntri = hair_cards(hair_obj, ctr); made.append(hair); info['hair_card_tris'] = int(ntri)
        from mathutils.kdtree import KDTree
        kd = KDTree(len(roots))
        for i, r in enumerate(roots): kd.insert(tuple(r), i)
        kd.balance()
        ca = b.data.color_attributes.new('Col', 'BYTE_COLOR', 'POINT'); cols = np.ones((len(P), 4), np.float32)
        for i, p in enumerate(P):
            if p[2] < P[:, 2].max() - 0.3: continue
            _, _, d = kd.find(tuple(p))
            if d is not None and d < 0.011: cols[i, :3] = (0.16, 0.06, 0.035)
        ca.data.foreach_set('color', cols.ravel())
        b.data.color_attributes.active_color = ca
    if dress_objs and dress_mask_group in body.vertex_groups:
        import bmesh
        gi = body.vertex_groups[dress_mask_group].index
        def hidden_faces(bm_):
            dl = bm_.verts.layers.deform.active
            if dl is None: return set()
            return {f for f in bm_.faces if any(v[dl].get(gi, 0.0) > 0.5 for v in f.verts)}
        bm = bmesh.new(); bm.from_mesh(b.data); under = hidden_faces(bm)
        if under:
            u = b.copy(); u.data = b.data.copy(); u.name = 'Robin body under dress'; sc.collection.objects.link(u); made.append(u)
            bm2 = bmesh.new(); bm2.from_mesh(u.data); keep = hidden_faces(bm2)
            bmesh.ops.delete(bm2, geom=[f for f in bm2.faces if f not in keep], context='FACES'); bm2.to_mesh(u.data); bm2.free()
            bmesh.ops.delete(bm, geom=list(under), context='FACES'); bm.to_mesh(b.data)
        info['under_dress_faces'] = len(under)
        bm.free()
    eye_img = _main_image(eyes)
    eo = _baked_copy(eyes, 'Robin eyes', _simple_mat('Robin eyes', (1, 1, 1), 0.15, eye_img)); made.append(eo)
    if eo.data.uv_layers:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(eo.data); uvl = bm.loops.layers.uv.active
        corn = [f for f in bm.faces if np.mean([l[uvl].uv.x for l in f.loops]) > 0.84 and np.mean([l[uvl].uv.y for l in f.loops]) < 0.16]
        bmesh.ops.delete(bm, geom=corn, context='FACES'); bm.to_mesh(eo.data); bm.free(); info['cornea_faces_removed'] = len(corn)
    if brow_obj: made.append(_baked_copy(brow_obj, 'Robin brows', _simple_mat('Robin brows', (0.25, 0.13, 0.08), 0.7)))
    if lash_obj: made.append(_baked_copy(lash_obj, 'Robin lashes', _simple_mat('Robin lashes', (0.05, 0.035, 0.03), 0.6)))
    for o in sc.objects:
        if o.name.startswith('Robin hair tie'): made.append(_baked_copy(o, 'Robin hair tie', _simple_mat('Robin tie', (0.04, 0.02, 0.015), 0.5)))
    fabric = _simple_mat('Robin dress fabric', (0.86, 0.84, 0.81), 0.8)
    for d in dress_objs:
        off = [mo for mo in d.modifiers if mo.type in ('SOLIDIFY', 'SUBSURF') and mo.show_viewport]
        for mo in off: mo.show_viewport = False
        made.append(_baked_copy(d, 'Robin dress ' + d.name.split('|')[-1].strip().replace('dress ', ''), fabric))
        for mo in off: mo.show_viewport = True
    for img in {skin_img, eye_img}:
        if img is not None and max(img.size) > limit_px: img.scale(limit_px, int(limit_px * img.size[1] / img.size[0]))
    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in made}
    bpy.ops.object.select_all(action='DESELECT')
    for o in made: o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=False, export_animations=False,
              export_skins=False, export_morph=False, export_yup=True, export_texcoords=True, export_normals=True,
              export_materials='EXPORT', export_image_format='JPEG')
    for extra in ({'export_vertex_color': 'ACTIVE'}, {'export_colors': True}, {}):
        try: bpy.ops.export_scene.gltf(**kw, **extra); break
        except TypeError: continue
    for o in made: bpy.data.objects.remove(o)
    info.update(tris=tris, total_tris=int(sum(tris.values())))
    return info
