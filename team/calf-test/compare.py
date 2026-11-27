from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

out = Path(sys.argv[1])
font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
title = ImageFont.truetype(bold, 36)
body = ImageFont.truetype(font, 27)
heading = ImageFont.truetype(bold, 26)
panel = Image.new("RGB", (1400, 810), "#15181e")
draw = ImageDraw.Draw(panel)
draw.text((24, 19), "Robin | Calf close-up", font=title, fill="white")
draw.text((25, 66), "Rear view · Both calves · Identical framing and lighting", font=body, fill="#c9cdd4")
for x, label, state in ((20, "Before • 30.99 cm per calf", "before"), (700, "After • 32.54 cm per calf (+5.00%)", "after")):
    draw.text((x + 8, 114), label, font=heading, fill="white")
    with Image.open(out / (state + "_rear.png")) as image:
        panel.paste(image.convert("RGB"), (x, 157))
panel.save(out / "Robin_Calf_Comparison.png", optimize=True)
