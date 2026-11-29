# The user's hair outline (hairline painter, 29 Nov 2026): polylines in mm around the painter head centre,
# painter axes (x right, y up, z front). 'm' = mirrored across the face midline.
import numpy as np

def load(path='refs/hair_outline.txt', xc=0.0):
    out = []
    for part in open(path).read().strip().split(' | '):
        head, pts = part.split(':', 1); n = int(head.split('#')[1]); mirror = 'm' in head.split('#')[0]
        P = np.array([[float(v) for v in q.split(',')] for q in pts.split()])
        assert len(P) == n, (head, len(P))
        out.append(P)
        if mirror: Q = P.copy(); Q[:, 0] = 2 * xc - Q[:, 0]; out.append(Q)
    return out

def to_blender(P):          # painter (x, y up, z front) -> Blender head-local mm (x, y back, z up)
    return np.c_[P[:, 0], -P[:, 2], P[:, 1]]
