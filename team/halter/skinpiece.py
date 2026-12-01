# bodice made from Robin's own skin (like the hairline on the scalp): cut exactly on his filled area, lifted 2.5 mm
import numpy as np
def clip(V, T, g):
    """keep the part of each triangle where g >= 0; new points exactly where g = 0 (clean edge, no saw teeth)"""
    out_v = [v for v in V]; key = {}; F = []
    def cut(a, b):
        k = (min(a, b), max(a, b))
        if k not in key:
            t = g[a] / (g[a] - g[b]); key[k] = len(out_v); out_v.append(V[a] + (V[b] - V[a]) * t)
        return key[k]
    for tri in T:
        s = [g[i] >= 0 for i in tri]
        if all(s): F.append(list(tri)); continue
        if not any(s): continue
        poly = []
        for k in range(3):
            a, b = tri[k], tri[(k + 1) % 3]
            if s[k]: poly.append(a)
            if s[k] != s[(k + 1) % 3]: poly.append(cut(a, b))
        for k in range(1, len(poly) - 1): F.append([poly[0], poly[k], poly[k + 1]])
    out_v = np.array(out_v); used = sorted({i for f in F for i in f}); rm = {o: n for n, o in enumerate(used)}
    return out_v[used], [[rm[i] for i in f] for f in F]
def build(Vw, T, N, field_mm, yp, seam=240.0, lift=0.0025):
    g = np.minimum(field_mm, yp - seam)
    V2, F2 = clip(Vw + N * lift, T, g)
    return V2, F2
