# The user's own hair density painting (hairline painter page, 29 Nov 2026): a grid around the head centre,
# polar angle 0..120 deg in 3 deg rows, azimuth -180..180 deg in 3 deg columns, values 0..9.
import numpy as np, json

def load(path='refs/hair_paint_grid.txt'):
    g = open(path).read().strip(); G = np.zeros((40, 120))
    for row in g.split(' / '):
        k, v = row.split('='); a = 0
        for t in v.split():
            c, n = t.split('x'); G[int(k), a:a + int(n)] = float(c) / 9; a += int(n)
    return smooth(G)

def smooth(G, sigma=1.1):
    # The painting is per vertex (~5 mm) on a 3 deg grid: blur it so the hairline is a smooth curve, not stair steps.
    k = np.exp(-0.5 * (np.arange(-3, 4) / sigma) ** 2); k /= k.sum()
    A = sum(np.roll(G, i, axis=1) * w for i, w in zip(range(-3, 4), k))           # azimuth wraps around
    Gp = np.pad(A, ((3, 3), (0, 0)), mode='edge')
    return sum(Gp[3 + i:3 + i + G.shape[0]] * w for i, w in zip(range(-3, 4), k))

def density(G, Q_mm):
    """Q_mm: points in mm relative to the painter's head centre, Blender axes (x right, y back, z up)."""
    x, y, z = Q_mm[:, 0], Q_mm[:, 1], Q_mm[:, 2]; r = np.linalg.norm(Q_mm, axis=1) + 1e-9
    pol = np.degrees(np.arccos(np.clip(z / r, -1, 1))); az = np.degrees(np.arctan2(x, -y))
    fp = pol / 3 - 0.5; fa = (az + 180) / 3 - 0.5
    p0 = np.clip(np.floor(fp).astype(int), 0, 39); p1 = np.clip(p0 + 1, 0, 39); tp = np.clip(fp - np.floor(fp), 0, 1)
    a0 = np.floor(fa).astype(int) % 120; a1 = (a0 + 1) % 120; ta = fa - np.floor(fa)
    v = (G[p0, a0] * (1 - ta) + G[p0, a1] * ta) * (1 - tp) + (G[p1, a0] * (1 - ta) + G[p1, a1] * ta) * tp
    return np.where(pol > 120, 0.0, v)
