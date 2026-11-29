# Robin's hairstyle (chosen 29 Nov 2026): high ponytail (style 3) + two big face-framing strands from a centre part
# (style 6), copper. Each group of hair is built separately (no blending across the part or across the line between
# the front strands and the ponytail), so the part and the section line stay clean.
import bpy, numpy as np, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


class Collider:
    def __init__(self, body_obj):
        dg = bpy.context.evaluated_depsgraph_get()
        self.bvh = BVHTree.FromObject(body_obj, dg)
        self.M = body_obj.matrix_world.copy(); self.Mi = self.M.inverted(); self.R = self.M.to_3x3()
        self.flip = 1.0

    def orient(self, outside_point):
        p = self.Mi @ Vector(tuple(outside_point)); loc, nrm, _, _ = self.bvh.find_nearest(p)
        self.flip = 1.0 if (p - loc).dot(nrm) > 0 else -1.0

    def push(self, p, layer):
        pl = self.Mi @ Vector(tuple(p)); loc, nrm, _, _ = self.bvh.find_nearest(pl)
        if loc is None: return p, None
        nn = nrm * self.flip; d = (pl - loc).dot(nn)
        if d < layer:
            pl = loc + nn * layer
            return np.array(self.M @ pl), np.array((self.R @ nn).normalized())
        return p, None


def _tangent(v, n):
    t = v - n * np.dot(v, n); l = np.linalg.norm(t)
    return t / l if l > 1e-9 else t


def _resample(P, n):
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    if seg[-1] < 1e-9: return np.repeat(P[:1], n, axis=0)
    t = np.linspace(0, seg[-1], n)
    return np.c_[[np.interp(t, seg, P[:, j]) for j in range(3)]].T


def _waves(P, amp, lam, phase, start, axis_c):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    a = np.clip((s - start) / 0.10, 0, 1) * amp
    t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    out = P - axis_c; out[:, 2] = 0; out /= np.linalg.norm(out, axis=1)[:, None] + 1e-9
    side = np.cross(t, out); side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    return P + side * (a * np.sin(2 * math.pi * s / lam + phase))[:, None] + out * (0.5 * a * np.cos(2 * math.pi * s / lam + phase))[:, None]


def build(body_obj, roots, normals, sd_mm, info, rng, params):
    """roots/normals: scalp roots; sd_mm: distance inside the hairline (mm). info: dict with xc, tie, ctr, y_split.
    Returns list of strand point arrays and stats."""
    col = Collider(body_obj); col.orient(info['ctr'] + np.array([0, 0, 0.4]))
    xc = info['xc']; tie = info['tie']; ctr = info['ctr']
    # groups
    part = np.abs(roots[:, 0] - xc) < 0.0009
    front = (sd_mm < params['front_depth_mm']) & (roots[:, 1] < info['y_split'])
    grp = np.where(front, np.where(roots[:, 0] > xc, 1, 2), 0)          # 0 ponytail, 1 left strand, 2 right strand
    keep = ~part
    baby = (grp == 0) & (sd_mm < 4.0) & (rng.random(len(roots)) < params.get('baby_frac', 0.12))
    stats = {'pony': int(((grp == 0) & keep & ~baby).sum()), 'left': int(((grp == 1) & keep).sum()), 'right': int(((grp == 2) & keep).sum()), 'baby': int((baby & keep).sum())}
    out = []
    NS, NT = params['n_scalp'], params['n_tail']

    def pony_guide(r, n):
        p = r + n * 0.0005; pts = [r.copy(), p.copy()]
        layer0 = rng.uniform(0.0012, 0.0025) if not params.get('flat') else rng.uniform(0.0008, 0.0016)   # slicked back: flat to the scalp
        lift_k = rng.uniform(0.5, 1.0)
        for _ in range(120):
            to = tie - p; dist = np.linalg.norm(to)
            if dist < 0.009: break
            nn = (p - ctr); nn /= np.linalg.norm(nn)
            d = _tangent(to / dist, nn)
            p = p + d * min(0.004, dist)
            vol = 0.004 * np.exp(-dist / (0.03 if not params.get('flat') else 0.015))                            # soft volume near the tie
            lift = params.get('volume_mm', 0) / 1000 * lift_k * min(1.0, (len(pts) - 1) / 5)                   # full, lifted hair (not glued to the scalp)
            p, _ = col.push(p, layer0 + vol + lift); pts.append(p.copy())
        ring = tie + _tangent(p - tie, np.array([0, 1.0, 0.3]) / np.linalg.norm([0, 1, 0.3])) * 0.007
        pts.append(ring)
        return _resample(np.array(pts), NS)

    def tail_guide(start, ph):
        p = start.copy(); v = np.array(params.get('tail_dir', (0, 0.75, 0.55)), float); v /= np.linalg.norm(v); pts = [p.copy()]
        for i in range(params['tail_steps']):
            g = 0.25 + 0.6 * min(1.0, i / 4)
            v = v + np.array([0, 0, -1.0]) * g * 0.5; v /= np.linalg.norm(v)
            p = p + v * params['tail_step']
            p2, nn = col.push(p, 0.006)
            if nn is not None:
                vn = np.dot(v, nn)
                if vn < 0: v = v - nn * vn; v /= np.linalg.norm(v) + 1e-9
                p = p2
            pts.append(p.copy())
        P = _waves(np.array(pts), params['wave_amp'], rng.uniform(0.07, 0.1), ph, 0.05, np.array([tie[0], tie[1] + 0.03, 0]))
        return _resample(P, NT)

    def strand_guide(r, n, side):
        p = r + n * 0.0005; pts = [r.copy(), p.copy()]
        lat = np.array([side, 0, 0.0]); v = _tangent(lat * 1.0 + np.array([0, 0.12, -0.45]), n); v = v * 0.85 + n * 0.3; v /= np.linalg.norm(v)
        layer0 = rng.uniform(0.0015, 0.003)
        for i in range(params['strand_steps']):
            g = 0.12 + 0.6 * min(1.0, i / 7)                              # swoop over the temple first, then fall
            v = v + np.array([0, 0, -1.0]) * g * 0.45; v /= np.linalg.norm(v)
            p = p + v * params['strand_step']
            p2, nn = col.push(p, layer0 + 0.004 * min(1.0, i / 8))     # lift off the cheek (curtain volume)
            if nn is not None:
                vn = np.dot(v, nn)
                if vn < 0: v = v - nn * vn; v /= np.linalg.norm(v) + 1e-9
                p = p2
            pts.append(p.copy())
        P = _waves(np.array(pts), params['wave_amp'] * 0.5, rng.uniform(0.08, 0.11), rng.uniform(0, 6.3), 0.12, np.array([ctr[0], ctr[1], 0]))
        return _resample(P, NS + NT)

    for g in (0, 1, 2):
        sel = np.nonzero((grp == g) & keep & ~baby)[0]
        if len(sel) == 0: continue
        R = roots[sel]; N = normals[sel]
        key = np.floor(R / params['guide_grid']).astype(int); _, gi = np.unique(key, axis=0, return_index=True)
        G = R[gi]; GN = N[gi]
        if g == 0:
            gs = np.array([pony_guide(r, n) for r, n in zip(G, GN)])
            ph = rng.uniform(0, 6.3, len(G))
            gt = np.array([tail_guide(gs[k][-1], ph[k]) for k in range(len(G))])
        else:
            side = 1.0 if g == 1 else -1.0
            gs = np.array([strand_guide(r, n, side) for r, n in zip(G, GN)])
        kd = KDTree(len(G))
        for i, q in enumerate(G): kd.insert(Vector(tuple(q)), i)
        kd.balance()
        tS = np.linspace(0, 1, NS)[:, None]; tT = np.linspace(0, 1, NT)[:, None]
        if g != 0:                                                         # front strands: denser so they read as solid locks
            k = params.get('front_dup', 1)
            R = np.vstack([R] + [R + rng.normal(0, 0.0008, R.shape) for _ in range(k - 1)])
        for r in R:
            nb = kd.find_n(Vector(tuple(r)), 3)
            w = np.array([1 / (d + 1e-4) for _, _, d in nb]); w /= w.sum(); ids = [i for _, i, _ in nb]
            off = r - np.tensordot(w, G[ids], axes=1)
            if g == 0:
                S = np.tensordot(w, gs[ids], axes=1) + off * (1 - tS) ** 1.5          # converge on the tie
                main = gt[ids[0]]
                spread = rng.normal(0, 1, 3) * 0.004
                Tl = np.tensordot(w, gt[ids], axes=1) * 0.5 + main * 0.5 + spread * (1.2 + 3.5 * tT ** 1.2)   # full, round tail
                Tl = Tl + (S[-1] - Tl[0])                                               # join the scalp part
                P = np.vstack([S, Tl[1:]])
            else:
                base = np.tensordot(w, gs[ids], axes=1) + off
                main = gs[ids[0]] + off * 0.3
                tt = np.linspace(0, 1, len(base))[:, None]; cl = params['clump'] * np.clip((tt - 0.15) / 0.6, 0, 1)
                P = base * (1 - cl) + main * cl
                P = P + np.outer(np.clip(tt[:, 0] / 0.3, 0, 1), rng.normal(0, 0.0015, 3))
            P[0] = r
            n_keep = int(len(P) * rng.uniform(0.86, 1.0))
            out.append(P[:n_keep])
    # baby hairs: short wisps on the border, combed the way of the ponytail
    for r, n in zip(roots[baby & keep], normals[baby & keep]):
        d = _tangent(tie - r, n); L = rng.uniform(0.006, 0.016)
        P = np.array([r + n * 0.0003, r + d * L * 0.5 + n * 0.0012, r + d * L + n * 0.0008 + rng.normal(0, 0.001, 3)])
        out.append(P)
    # collision pass for strands (skip roots) + smoothing
    for P in out:
        if len(P) < 4: continue
        for i in range(2, len(P)):
            P[i], _ = col.push(P[i], 0.0012)
        for _ in range(2): P[2:-1] = P[2:-1] * 0.5 + (P[1:-2] + P[3:]) * 0.25
    return out, stats
