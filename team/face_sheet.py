"""Compose the face comparison sheet: reference row, then one row per variant (front, side, 3/4)."""
import json, pathlib, sys
from PIL import Image, ImageDraw

root = pathlib.Path(sys.argv[1])          # folder with one sub-folder per variant
out = pathlib.Path(sys.argv[2])
labels = json.loads(pathlib.Path(sys.argv[3]).read_text())   # {"A": "nose-width1=-0.15, ...", ...}
S, PAD, TXT = 400, 6, 26
views = ("face_front_skin.png", "face_side_skin.png", "face_34_skin.png", "profile_overlay.png", "front_overlay.png", "face_nose_side_skin.png")
refs = ("refs/bald/front.png", "refs/bald/side.png", "refs/bald/34.png", "refs/bald/side.png", "refs/bald/front.png", "refs/nose_side.png")
rows = [("REFERENCE (bald)", [pathlib.Path(r) for r in refs])]
for name in sorted(labels):
    rows.append((f"{name}: {labels[name] or 'no change'}", [root / name / v for v in views]))
sheet = Image.new("RGB", (len(views) * S + (len(views) + 1) * PAD, len(rows) * (S + TXT + PAD) + PAD), (40, 40, 40))
draw = ImageDraw.Draw(sheet)
for r, (title, files) in enumerate(rows):
    y = PAD + r * (S + TXT + PAD)
    draw.text((PAD, y + 6), title[:150], fill=(240, 240, 240))
    for c, f in enumerate(files):
        x = PAD + c * (S + PAD)
        if f.is_file():
            im = Image.open(f).convert("RGB")
            side = min(im.size)
            im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                          (im.width + side) // 2, (im.height + side) // 2)).resize((S, S))
            sheet.paste(im, (x, y + TXT))
        else:
            draw.text((x + 10, y + TXT + 10), "FAILED", fill=(255, 80, 80))
sheet.save(out)
print("sheet", out, sheet.size)
