"""Overlay the profile outline of the bald reference (red) on Robin's profile outline (cyan).

Usage: python3 team/profile_overlay.py <ref_side.png> <robin_side.png> <out.png>
Both faces look to the right. Outlines are aligned on the top of the skull and the nose tip,
and scaled so the skull-top to nose-tip height matches. A measured, not eyeballed, comparison.
"""
import sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def mask(path, drop_dark):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    bg = im.crop((w - 24, 4, w - 4, 24)).resize((1, 1), Image.BOX).getpixel((0, 0))
    px = im.load()
    m = Image.new("L", (w, h), 0)
    mp = m.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 45 and not (drop_dark and r + g + b < 260):
                mp[x, y] = 255
    m = m.filter(ImageFilter.MedianFilter(5))
    if drop_dark:  # the reference panels have a label in their top strip
        m.paste(0, (0, 0, w, 45))
    return im, m


def landmarks(m):
    w, h = m.size
    mp = m.load()
    rows = [y for y in range(h) if sum(1 for x in range(0, w, 2) if mp[x, y]) > 6]
    top = rows[0]
    bottom = rows[-1]
    best = (0, top)
    for y in range(top, top + int((bottom - top) * 0.75)):
        xs = [x for x in range(w) if mp[x, y]]
        if xs and xs[-1] > best[0]:
            best = (xs[-1], y)
    return top, best  # skull top y, (nose x, nose y)


def front_marks(m):
    """Skull top y, and skull width/centre measured 22% of the way down the skull (above the ears)."""
    w, h = m.size
    mp = m.load()
    rows = [y for y in range(h) if sum(1 for x in range(0, w, 2) if mp[x, y]) > 6]
    top = rows[0]
    probe = top + int(0.22 * (rows[-1] - top) * 0.55)
    xs = [x for x in range(w) if mp[x, probe]]
    return top, probe, xs[0], xs[-1]


front = len(sys.argv) > 4 and sys.argv[4] == "front"
ref_im, ref_m = mask(sys.argv[1], True)
rob_im, rob_m = mask(sys.argv[2], False)
if front:
    rt, rp, rl, rr = front_marks(ref_m)
    bt, bp, bl, br = front_marks(rob_m)
    scale = (rr - rl) / max(1, br - bl)
    rob_m = rob_m.resize((max(1, int(rob_m.width * scale)), max(1, int(rob_m.height * scale))))
    dx, dy = int((rl + rr) / 2 - (bl + br) / 2 * scale), rt - int(bt * scale)
else:
    rt, (rnx, rny) = landmarks(ref_m)
    bt, (bnx, bny) = landmarks(rob_m)
    scale = (rny - rt) / max(1, bny - bt)
    rob_m = rob_m.resize((max(1, int(rob_m.width * scale)), max(1, int(rob_m.height * scale))))
    dx, dy = rnx - int(bnx * scale), rny - int(bny * scale)
placed = Image.new("L", ref_m.size, 0)
placed.paste(rob_m, (dx, dy))
edge = lambda m: ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(5)))
canvas = Image.blend(ref_im, Image.new("RGB", ref_im.size, (30, 30, 30)), 0.55)
canvas.paste((255, 70, 70), (0, 0), edge(ref_m))
canvas.paste((60, 230, 255), (0, 0), edge(placed))
d = ImageDraw.Draw(canvas)
d.text((8, 8), "red = reference   cyan = Robin", fill=(255, 255, 255))
canvas.save(sys.argv[3])
print("overlay", sys.argv[3], "scale", round(scale, 3))
