# Robin's halter evening dress (user's design, 1 Dec 2026), built as real cloth:
# halter band behind the neck, deep wide V front, bare shoulders, back open in a U down to ~96 cm, fitted to mid-calf (32 cm),
# side slit on her left leg; under the bust the fabric hangs from the bust (his orange line) instead of tucking under it.
import bpy, bmesh, numpy as np, math

def smooth01(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

def hull_radius(P2, xc, yc, th):
    pts = sorted(map(tuple, np.round(P2, 6)))
    cr = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    H = np.array(lo[:-1] + up[:-1]); H = np.vstack([H, H[:1]]) - [xc, yc]
    out = np.zeros(len(th))
    for k, a in enumerate(th):
        d = np.array([math.cos(a), math.sin(a)]); best = 0.0
        for p0, p1 in zip(H[:-1], H[1:]):
            e = p1 - p0; den = d[0]*e[1] - d[1]*e[0]
            if abs(den) < 1e-12: continue
            t = (p0[0]*e[1] - p0[1]*e[0]) / den; u = (p0[0]*d[1] - p0[1]*d[0]) / den
            if t > 0 and -1e-6 <= u <= 1 + 1e-6: best = max(best, t)
        out[k] = best
    return out

def interp_curve(pts, y):
    """pts: [(x_mm, y_mm)] along a line; returns x at height y (mm), nan outside."""
    pts = sorted(pts, key=lambda p: p[1]); ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
    return np.where((y >= ys[0]) & (y <= ys[-1]), np.interp(y, ys, xs), np.nan)

# design in the painter's frame (mm, y up from the body centre 0.7955 m); the user's drawing gave the numbers, the lines are mine
_VIN = [(0,205),(3,210),(7,215),(12,222),(17,230),(21,239),(25,244),(29,249),(33,254),(37,259),(41,264),(44,270),(45,279),(48,287),(50,292),(53,298),
        (56,304),(59,311),(62,319),(64,325),(66,331),(68,338),(70,344),(72,352),(74,360),(76,365),(78,370),(79,376),(80,383),(80,390),(80,400),(79,410),
        (78,420),(78,430),(77,445),(77,453),(76,465),(76,474),(75,490),(72,511),(70,518),(67,530),(64,540),(62,549),(58,560),(55,566)]
V_INNER = [(max(0.0, x - 10.0 * float(np.clip((y - 240) / 40.0, 0, 1))), y) for x, y in _VIN]     # his line, 1 cm toward the middle (nipple cover)
ARM_OUTER = [(131,332),(132,342),(133,349),(134,356),(135,362),(137,370),(138,380),(139,390),(139,400),(139,410),(138,420),(137,430),(136,438),
             (135,444),(133,451),(131,458),(129,465),(125,472),(122,478),(118,487),(112,497),(105,509),(100,517),(96,523),(91,529),(85,537),(80,547),(78,556),(76,566)]
BACK_EDGE = [(0,160),(10,177),(20,189),(30,200),(40,210),(50,219),(60,227),(70,236),(80,248),(90,262),(100,278),(110,291),(120,307),(126,318),(130,327),(131,332)]   # his V back line: lower-back center up to under each armpit
# v2 strap (his straight-line drawing, Kim-style): replaces the curves above
from strap_v2_lines import STRAP_OUTER as _SO, STRAP_INNER as _SI, UNDER_BUST
V_INNER = [(x, y) for x, y, z in _SI] + [(70, 556), (66, 566)]
ARM_OUTER = [(131,332),(132,342),(133,349),(134,356),(135,362),(137,370),(138,380),(139,390),(139,400)] + [(x, y) for x, y, z in _SO if y >= 406] + [(90, 556), (86, 566)]
NECK_BAND = (527, 565)          # band behind the neck (y range, mm)

def build(body_P, body_skin_mask, center, hem_z=0.32, apex=None, drape_to=0.93, ease=0.004, n_around=224, dz=0.006,
          neck_z=None, slit_top=0.60, slit_side=+1, fill_keep=None, field=None):
    """Returns (verts, faces, info): the dress rest shape, openings cut along the design curves."""
    cx, cy, cz = center
    P = body_P[body_skin_mask]
    xc = 0.0
    zs = np.arange(neck_z, hem_z, -dz)
    yc = float(np.median(P[np.abs(P[:, 2] - 1.03) < 0.01, 1]))
    th = np.linspace(-math.pi, math.pi, n_around, endpoint=False)
    R = []
    for z in zs:
        sl = np.abs(P[:, 2] - z) < 0.013
        _yp = (z - cz) * 1000
        if _yp > 470: sl &= np.abs(P[:, 0]) < float(np.interp(_yp, [470, 530], [0.30, 0.105]))   # rings narrow smoothly from the shoulders to the neck: the strap stays one piece
        R.append(hull_radius(P[sl][:, :2], xc, yc, th) if sl.sum() > 5 else R[-1])
    R = np.array(R)
    for _ in range(4): R[1:-1] = np.maximum(R[1:-1], R[1:-1]*0.5 + (R[:-2] + R[2:])*0.25)
    # under the bust: the front hangs from the bust ring down to 'drape_to' (his orange line), sides and back stay fitted
    ka = int(np.argmin(np.abs(zs - apex[2])))
    front = smooth01((math.radians(75) - np.abs(np.angle(np.exp(1j*(th + math.pi/2))))) / math.radians(30))
    for k in range(ka, len(zs)):
        w = float(smooth01((zs[k] - drape_to) / (apex[2] - drape_to)))
        R[k] = R[k] + np.maximum(0, R[ka] - R[k]) * w * front
    R = R + ease
    V = np.concatenate([np.c_[xc + R[k]*np.cos(th), yc + R[k]*np.sin(th), np.full(n_around, zs[k])] for k in range(len(zs))])
    nr = len(zs)
    F = [[k*n_around + i, k*n_around + (i+1) % n_around, (k+1)*n_around + (i+1) % n_around, (k+1)*n_around + i] for k in range(nr-1) for i in range(n_around)]
    # openings (painter frame for the design curves)
    yp = (V[:, 2] - cz) * 1000; ax = np.abs(V[:, 0]) * 1000
    back = V[:, 1] > yc
    vin = interp_curve(V_INNER, yp); aout = interp_curve(ARM_OUTER, yp); bedge = interp_curve(BACK_EDGE, yp)
    keep_v = np.ones(len(V), bool)
    top = yp > NECK_BAND[1]; keep_v &= ~top
    # front above the V bottom: only between his V line and his strap/armhole line (the strap goes up to the neck)
    fr = ~back & (yp > V_INNER[0][1])
    keep_v &= ~(fr & (ax < np.nan_to_num(vin, nan=0)))
    keep_v &= ~(fr & (yp > ARM_OUTER[0][1]) & (ax > np.nan_to_num(aout, nan=-1)))
    keep_v &= ~(~back & (yp > NECK_BAND[1]))
    # back: open below the neck band down to the U
    bk = back & (yp < NECK_BAND[0]) & (yp > BACK_EDGE[0][1])
    keep_v &= ~(bk & (ax < np.nan_to_num(bedge, nan=1e9)))
    keep_v &= ~(back & (yp >= NECK_BAND[0]) & (ax > 80))                            # the band only behind the neck, not over the shoulders
    # bare shoulders at the back above the armpit (outside the back edge curve)
    keep_v &= ~(back & (yp > 330) & (yp < NECK_BAND[0]))                            # nothing at the back between the armpits and the band
    if fill_keep is not None:
        # his filled area (painter tool) decides the fabric; I add the strap (between his V line and strap line up to the neck band) and the neck band
        strap = ~back & (yp > 330) & (yp <= NECK_BAND[1]) & (ax >= np.nan_to_num(vin, nan=1e9)) & (ax <= np.nan_to_num(aout, nan=-1))
        band = back & (yp >= NECK_BAND[0]) & (yp <= NECK_BAND[1]) & (ax < 96)
        zone = ~back & (yp > 330)                      # strap zone: his two lines decide alone (clean edges, his width)
        keep_v = ((fill_keep(V) & ~zone) | strap | band) & ~top
    if field is not None:
        # his filled area as a smooth field (mm from his line); +1 cm of fabric toward the middle along the plunge (nipples covered)
        fv = field(V)
        near_v = ~back & (yp > 240) & (yp < 520) & (ax < np.nan_to_num(vin, nan=-1e9) + 25)
        fv = np.where(~back & (yp > V_INNER[0][1]) & (ax < np.nan_to_num(vin, nan=0)), -50.0, fv)   # the plunge: his V line (with the 1 cm for the nipples) decides
        fv = np.where(back & (yp > BACK_EDGE[0][1]) & (yp < NECK_BAND[0]) & (ax < np.nan_to_num(bedge, nan=1e9)), -50.0, fv)   # the back: his V line decides
        up = ~back & (yp > 330)                                   # the strap is narrower than the painter's triangles: his two lines add it
        strap = up & (yp <= NECK_BAND[1]) & (ax >= np.nan_to_num(vin, nan=1e9)) & (ax <= np.nan_to_num(aout, nan=-1))   # near the neck the strap wraps behind it
        band = back & (yp >= NECK_BAND[0]) & (yp <= NECK_BAND[1]) & (ax < 96)
        # upper strap (above 470): follow his two 3D lines (x and depth), so it climbs over the shoulder to behind the neck as one piece
        cy_ = center[1]
        from scipy.spatial import cKDTree as _KD
        _kd = _KD(P); _, _ni = _kd.query(V); Vs = P[_ni]                     # judge each point where it lands on her skin
        pz = -(Vs[:, 1] - cy_) * 1000; ax_s = np.abs(Vs[:, 0]) * 1000; yps = (Vs[:, 2] - cz) * 1000
        _si = sorted([(y, x, z) for x, y, z in _SI] + [(556, 70, -95), (566, 66, -108)]); _so = sorted([(y, x, z) for x, y, z in _SO] + [(556, 90, -112), (566, 86, -120)])
        ix = np.interp(yps, [q[0] for q in _si], [q[1] for q in _si]); iz = np.interp(yps, [q[0] for q in _si], [q[2] for q in _si])
        ox = np.interp(yps, [q[0] for q in _so], [q[1] for q in _so]); oz = np.interp(yps, [q[0] for q in _so], [q[2] for q in _so])
        sx, sz = ox - ix, oz - iz; L2 = sx*sx + sz*sz + 1e-9
        t = np.clip(((ax_s - ix)*sx + (pz - iz)*sz) / L2, 0, 1)
        d3 = np.hypot(ax_s - (ix + t*sx), pz - (iz + t*sz))
        hi = (yp > 470) & (yp <= NECK_BAND[1])
        strap = (strap & ~hi) | (hi & (d3 < 9))
        bodice = ~back & (yp > V_INNER[0][1]) & (yp <= ARM_OUTER[0][1]) & (ax >= np.nan_to_num(vin, nan=1e9))   # below the armpit: everything outside his V line
        keep_v = ((fv > 0) | strap | band | bodice) & ~top
        # edge on his line: slide each edge vertex toward where the field crosses zero
        G = np.arange(len(V)).reshape(nr, n_around); V = V.copy()
        pairs = [(G[:, :].ravel(), np.roll(G, -1, 1).ravel()), (G[:, :].ravel(), np.roll(G, 1, 1).ravel()),
                 (G[:-1, :].ravel(), G[1:, :].ravel()), (G[1:, :].ravel(), G[:-1, :].ravel())]
        for a_, b_ in pairs:
            m = keep_v[a_] & ~keep_v[b_] & (fv[a_] > 0) & (fv[b_] < 0) & ~strap[a_]
            t = np.clip(fv[a_][m] / (fv[a_][m] - fv[b_][m]), 0, 0.85)
            V[a_[m]] += (V[b_[m]] - V[a_[m]]) * t[:, None] * 0.5
    # slit on her left leg (+x), from the hem up to slit_top
    side = np.abs(np.angle(np.exp(1j*(np.arctan2(V[:, 1]-yc, V[:, 0]-xc) - (0 if slit_side > 0 else math.pi)))))
    keep_v &= ~((V[:, 2] < slit_top) & (side < 0.035))
    Fk = [f for f in F if keep_v[f].all()]
    used = sorted({i for f in Fk for i in f}); remap = {v: k for k, v in enumerate(used)}
    V2 = V[used]; F2 = [[remap[i] for i in f] for f in Fk]
    return V2, F2, dict(rings=nr, around=n_around, verts=len(V2), yc=round(yc, 4))


def smooth_edges(V, F, iters=25):
    """Cut edges follow the design curves smoothly (no stair steps): relax every open-edge loop along itself."""
    ec = {}
    for f in F:
        for k in range(len(f)): e = tuple(sorted((f[k], f[k-1]))); ec[e] = ec.get(e, 0) + 1
    nb = {}
    for (a, b), c in ec.items():
        if c == 1: nb.setdefault(a, []).append(b); nb.setdefault(b, []).append(a)
    ids = [i for i, n in nb.items() if len(n) == 2]
    V = V.copy()
    for _ in range(iters):
        Vn = V.copy()
        for i in ids: a, b = nb[i]; Vn[i] = V[i]*0.5 + (V[a] + V[b])*0.25
        V = Vn
    return V, len(ids)
