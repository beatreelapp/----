"""Gemini looks at a face tune sheet and suggests the next face values. Face tune only; not the chat.

Usage: python3 team/face_review.py <sheet.png> <labels.json> <out_dir>
Writes review.json and review.md. Suggestions are advice: nothing is applied automatically.
"""
import base64, io, json, os, pathlib, sys, urllib.error, urllib.request
from PIL import Image

sheet, labels_path, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
labels = json.loads(labels_path.read_text())
im = Image.open(sheet).convert("RGB")
im.thumbnail((1600, 3000))
buf = io.BytesIO()
im.save(buf, "JPEG", quality=88)

CONTROLS = ("head-age head-fat head-oval head-round head-square head-scale-vert head-scale-horiz head-scale-depth "
            "forehead-scale-vert forehead-nubian forehead-temple eyebrows-angle eyebrows-trans-up eyebrows-trans-down "
            "eye-scale eye-height1 eye-height2 eye-height3 eye-corner1 eye-corner2 eye-trans-up eye-trans-down eye-trans-in "
            "eye-trans-out eye-bag eye-eyefold-angle eye-epicanthus nose-scale-vert nose-scale-horiz nose-scale-depth "
            "nose-width1 nose-width2 nose-width3 nose-hump nose-greek nose-point-width nose-flaring nose-septumangle "
            "nose-volume nose-nostrils-width nose-curve cheek-bones cheek-volume cheek-inner mouth-scale-horiz "
            "mouth-scale-vert mouth-upperlip-volume mouth-lowerlip-volume mouth-upperlip-height mouth-lowerlip-height "
            "mouth-cupidsbow mouth-angles mouth-philtrum-volume mouth-laugh-lines chin-height chin-width chin-prominent "
            "chin-bones chin-prognathism neck-scale-horiz neck-scale-vert")
prompt = (
    "You are a facial anatomy and 3D character expert. The image is a comparison sheet. Row 1 is the BALD REFERENCE woman "
    "(front, profile, three-quarter, then the same profile, then a nose close-up). In each model row the 4th picture overlays "
    "the reference profile outline (red) on the model profile outline (cyan), aligned at skull top and nose tip: use it to judge skull, jaw and neck shape precisely. The 5th picture overlays the FRONT outlines the same way (aligned on skull top and skull width): use it for jaw width at the jaw angles versus the cheekbones. Each next row is a version of a bald 3D model, labelled with the "
    "MPFB face values applied on top of its current face:\n" + json.dumps(labels, ensure_ascii=False) + "\n"
    "Ignore hair, eyebrows, lashes, skin texture and lighting: they are not modelled yet. Judge only the face SHAPE. "
    "Keep the face clearly feminine, slim but not gaunt, and the reference's age; never suggest masculine or older-looking changes. "
    "Allowed controls (values -1..1; eyebrows-trans-up/down, eye-trans-* accept 0..1): " + CONTROLS + ". "
    "Suggest only small changes (absolute value <= 0.3) where the difference is clearly visible. "
    + (("The user also asks: " + os.environ["REVIEW_QUESTION"].strip() + " Answer it precisely in the field "
        "\"explanation\": per view (front, profile, three-quarter), say where and how much the shapes differ, which row is "
        "best and why. ") if os.environ.get("REVIEW_QUESTION", "").strip() else "") +
    "Reply in Arabic, JSON only: {\"closest\": \"row name\", \"differences\": [3 short strings], \"explanation\": \"text\", "
    "\"values\": {\"control\": number}, \"reasons\": {\"control\": \"short reason\"}, \"confidence\": \"low|medium|high\"}")
body = json.dumps({"contents": [{"parts": [{"text": prompt},
                                           {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}]}],
                   "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}).encode()
key = os.environ.get("GEMINI_API_KEY", "").strip()
review, errors = None, []
for model in ("gemini-3.6-flash", "gemini-3.7-flash", "gemini-3.5-flash", "gemini-3-flash-preview"):
    if not key:
        errors.append("GEMINI_API_KEY missing")
        break
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                 data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
        review = json.loads("".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"] if not p.get("thought")))
        review["model"] = model
        break
    except urllib.error.HTTPError as e:
        errors.append(f"{model}: http {e.code}")
    except Exception as e:  # noqa: BLE001
        errors.append(f"{model}: {type(e).__name__}")

out.mkdir(parents=True, exist_ok=True)
if review is None:
    review = {"error": "; ".join(errors)}
    md = "### 🔴 مراجعة Gemini لم تنجح\n" + review["error"] + "\n"
else:
    values = review.get("values") or {}
    clean = {k: v for k, v in values.items() if k in CONTROLS.split() and isinstance(v, (int, float)) and abs(v) <= 0.3}
    review["values_checked"] = clean
    review["values_rejected"] = {k: v for k, v in values.items() if k not in clean}
    md = (f"### مراجعة Gemini ({review['model']}, ثقة: {review.get('confidence', '?')})\n"
          f"**الأقرب:** {review.get('closest', '?')}\n\n**الفروق:**\n" +
          "".join(f"- {d}\n" for d in review.get("differences", [])) +
          (f"\n**الشرح:**\n{review['explanation']}\n" if review.get("explanation") else "") +
          "\n**القيم المقترحة (نصيحة فقط، لم تُطبَّق):**\n`" + ", ".join(f"{k}={v}" for k, v in clean.items()) + "`\n\n" +
          "".join(f"- {k}: {r}\n" for k, r in (review.get("reasons") or {}).items() if k in clean) +
          (f"\nرُفضت (خارج القواعد): `{review['values_rejected']}`\n" if review["values_rejected"] else ""))
(out / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2))
(out / "review.md").write_text(md)
print(md)
