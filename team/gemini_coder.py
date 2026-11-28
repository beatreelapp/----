"""Experimental: Gemini applies a code change to the MPFB build, then Blender tests it.

Runs only from the "Robin - Gemini coder (experiment)" workflow. It never touches main or the
studio chat: the change, the renders and a report go to a new branch gemini-try/<run number>.
Gemini may only edit team/build_mpfb_request.py, and only with exact search/replace edits.
"""
import json, os, pathlib, py_compile, subprocess, sys, urllib.request, urllib.error

TARGET = pathlib.Path("team/build_mpfb_request.py")
PLAN = {"femininity": 1.0, "age": 0.5, "proportions": 0.5, "cupsize": 1.0, "vertical": 0.85,
        "firmness": 0.85, "distance": 0.35, "waist": 0.0, "hip": 0.75, "buttocks": 0.85,
        "thigh": 0.75, "calf": 0.6, "muscle": 0.8, "weight": 0.5}
MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash",
          "gemini-3-flash-preview", "gemini-2.5-flash"]
RUN = os.environ.get("GITHUB_RUN_NUMBER", "local")
OUT = pathlib.Path("gemini_runs") / RUN
OUT.mkdir(parents=True, exist_ok=True)
report = {"task": os.environ["TASK"], "attempts": [], "status": "failed"}


def ask_gemini(prompt):
    key = os.environ["GEMINI_API_KEY"].strip()
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}).encode()
    errors = []
    for model in MODELS:
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            return model, json.loads(text)
        except urllib.error.HTTPError as e:
            errors.append(f"{model}: http {e.code}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{model}: {type(e).__name__}")
    raise RuntimeError("Gemini did not answer: " + "; ".join(errors))


def apply_edits(source, edits):
    for e in edits:
        old, new = e["old"], e["new"]
        if source.count(old) != 1:
            raise ValueError(f"edit text must appear exactly once, found {source.count(old)}: {old[:80]!r}")
        source = source.replace(old, new, 1)
    return source


original = TARGET.read_text()
feedback = ""
for attempt in range(1, int(os.environ.get("MAX_TRIES", "3")) + 1):
    prompt = (
        "You edit a Blender 4.3 + MPFB2 Python build script. Apply the task below with the smallest change.\n"
        "Rules: change only this file; keep the mesh, rig, body controls, file names and renders working; "
        "do not remove checks. Return JSON {\"edits\":[{\"old\":\"exact existing text\",\"new\":\"replacement\"}],"
        "\"note\":\"one short sentence\"}. Each old text must be copied exactly from the file and appear once.\n\n"
        f"TASK:\n{report['task']}\n\n{feedback}FILE {TARGET}:\n{original}")
    entry = {"attempt": attempt}
    report["attempts"].append(entry)
    try:
        entry["model"], answer = ask_gemini(prompt)
        entry["note"] = str(answer.get("note", ""))[:300]
        changed = apply_edits(original, answer["edits"])
        if changed == original:
            raise ValueError("no change")
        TARGET.write_text(changed)
        py_compile.compile(str(TARGET), doraise=True)
        plan = OUT / "plan.json"
        plan.write_text(json.dumps(PLAN))
        build = subprocess.run(["bash", "team/run_mpfb_request.sh", str(plan), str(OUT)],
                               capture_output=True, text=True, timeout=900)
        (OUT / f"build_log_{attempt}.txt").write_text(build.stdout[-20000:] + "\n" + build.stderr[-20000:])
        if build.returncode:
            raise RuntimeError("Blender build failed: " + (build.stderr or build.stdout)[-1500:])
        metrics = json.loads((OUT / "metrics.json").read_text())
        for name in ("front.png", "face.png", "face_skin.png", "front_skin.png", "Robin_MPFB_Base.blend"):
            if not (OUT / name).is_file():
                raise RuntimeError("missing output " + name)
        if metrics.get("bones") != 163 or metrics.get("requested_controls") != PLAN:
            raise RuntimeError("body or rig changed: " + json.dumps(metrics)[:400])
        entry["result"] = "ok"
        report["status"] = "ok"
        break
    except Exception as e:  # noqa: BLE001
        entry["result"] = f"{type(e).__name__}: {e}"[:2000]
        TARGET.write_text(original)
        feedback = f"YOUR PREVIOUS ATTEMPT FAILED: {entry['result']}\nFix it.\n\n"

(OUT / "plan.json").unlink(missing_ok=True)
(OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False, indent=2))
sys.exit(0 if report["status"] == "ok" else 1)
