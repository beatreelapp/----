"""Robin Studio team: Groq text helper + Gemini visual inspector.

Uses pre-existing Blender diagnostic images and JSON report.
No model files or user secrets are uploaded. Neither agent runs arbitrary code.
Only authored prompts and the selected diagnostic images leave GitHub Actions.
"""
import base64
import json
import os
import pathlib
import urllib.request
import urllib.error

ROOT = pathlib.Path("team_input")
OUT = pathlib.Path("team_output")
OUT.mkdir(exist_ok=True)
SOURCE = ROOT / "body_report_v02.json"
IMAGES = [ROOT / f"body_{side}.png" for side in ("front", "side", "back")]

def write(name, content):
    (OUT / name).write_text(content, encoding="utf-8")

def post_json(url, data, headers, timeout=50):
    request=urllib.request.Request(url,data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type":"application/json", **headers},method="POST")
    with urllib.request.urlopen(request,timeout=timeout) as response:
        return json.load(response)

def safe_error(exc):
    # No provider response bodies or API keys in logs/artifacts.
    return type(exc).__name__ + (" (HTTP "+str(exc.code)+")" if isinstance(exc, urllib.error.HTTPError) else "")

def load_report():
    if not SOURCE.exists():
        return None, "No Blender body_report_v02.json found; no visual inspection could run."
    try:
        report=json.loads(SOURCE.read_text(encoding="utf-8"))
    except (OSError,ValueError):
        return None,"Invalid Blender report JSON"
    return report,None

def groq_helper(report):
    key=os.getenv("GROQ_API_KEY","")
    if not key:
        return "NOT CONFIGURED — Add GROQ_API_KEY to GitHub Actions secrets.", "not_configured"
    prompt=("You are a technical Blender pipeline helper for an adult realistic 3D character. "
        "Review this METADATA report, and propose at most 5 safe NEXT actions in Arabic. "
        "Be precise, never claim to have visually seen the model. "
        "Check T-pose, editable body mesh, rig readiness, separate garments, anatomy audit, "
        "camera inspection, and geometry errors; suggest Blender checks not executable code. "
        "Do not suggest merging clothing with body or altering old Robin. Report:\n"
        +json.dumps(report,ensure_ascii=False)[:12000])
    try:
        data=post_json("https://api.groq.com/openai/v1/chat/completions",
            {"model":os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),
             "temperature":0.2,"max_tokens":850,
             "messages":[{"role":"system","content":"Technical assistant; never execute any action."},
                         {"role":"user","content":prompt}]},
            {"Authorization":"Bearer "+key})
        return data["choices"][0]["message"]["content"],"ok"
    except (KeyError,IndexError,urllib.error.URLError,TimeoutError,ValueError) as exc:
        return "Groq helper request failed: "+safe_error(exc),"error"

def gemini_inspector(report):
    key=os.getenv("GEMINI_API_KEY","")
    if not key:
        return "NOT CONFIGURED — Add GEMINI_API_KEY to GitHub Actions secrets.", "not_configured"
    missing=[p.name for p in IMAGES if not p.is_file()]
    if missing:
        return "No inspection: images missing: "+", ".join(missing),"no_images"
    parts=[{"text":(
        "Act as the VISUAL INSPECTOR for a realistic adult 3D female character. "
        "There are three Blender preview renders, front, side, back, in that order. "
        "Write a short Arabic audit with: [A] visible geometry or silhouette concerns, "
        "[B] arm pose vs TRUE T-pose (do not assume), [C] waist/hip proportional balance "
        "without invented measurements, [D] what cannot be assessed from low-res renders, "
        "[E] 3 precise shots to capture next for better inspection. "
        "Avoid unsupported assertions about unseen mesh, anatomy, or bones. "
        "Prioritize safety: clothing must remain separate, no changes to original Robin. "
        "Technical metadata, not independently verified: "
        +json.dumps(report,ensure_ascii=False)[:6000])}]
    for i,p in enumerate(IMAGES):
        if p.stat().st_size>4_000_000:
            return "Image too large for inspector: "+p.name,"image_too_large"
        parts.append({"text":("front","side","back")[i]+" view"})
        parts.append({"inline_data":{"mime_type":"image/png","data":base64.b64encode(p.read_bytes()).decode("ascii")}})
    model=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
    url="https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent"
    try:
        data=post_json(url,{"contents":[{"role":"user","parts":parts}],
                        "generationConfig":{"temperature":0.2,"maxOutputTokens":1400}},
                        {"x-goog-api-key":key},timeout=80)
        chunks=data["candidates"][0]["content"]["parts"]
        return "\n".join(x.get("text","") for x in chunks),"ok"
    except (KeyError,IndexError,urllib.error.URLError,TimeoutError,ValueError) as exc:
        return "Gemini inspector request failed: "+safe_error(exc),"error"

def main():
    report,problem=load_report()
    if problem:
        write("TEAM_REPORT_AR.md","# فريق روبن — تعذر الفحص\n\n"+problem+"\n")
        print("TEAM_INPUT_MISSING")
        return
    assistant,assist_status=groq_helper(report)
    inspector,inspect_status=gemini_inspector(report)
    md=("# تقرير فريق استوديو روبن\n\n"
        "## 1. Groq — مساعد تطوير (تقرير البيانات فقط)\n\n"+assistant+"\n\n"
        "## 2. Gemini — مفتش بصري ومقترح زوايا تصوير\n\n"+inspector+"\n\n"
        "## 3. Blender — مصدر الحقيقة\n\n"
        "النتائج أعلاه نصائح مستقلة؛ لا تُنفّذ تعديلات تلقائية. "
        "الصور الأصلية وملف JSON هي دليل الفحص، وليست أحكام النماذج وحدها.\n")
    write("TEAM_REPORT_AR.md",md)
    write("status.json",json.dumps({"groq":assist_status,"gemini":inspect_status,
                    "input_images":[p.name for p in IMAGES if p.exists()]},indent=2))
    print("TEAM_REPORT_CREATED groq="+assist_status+" gemini="+inspect_status)

if __name__=="__main__":main()
