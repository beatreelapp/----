import base64
import json
import mimetypes
import os
import pathlib
import re
import subprocess
import tempfile
import urllib.request
import urllib.error

event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
repo = os.environ["GITHUB_REPOSITORY"]
base = "https://api.github.com/repos/" + repo
comments = "/issues/" + str(event["issue"]["number"]) + "/comments"
request = json.loads(event["comment"]["body"])
def call(url, headers, body=None):
    payload = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=payload, headers={**headers, "Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=100) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if "generativelanguage.googleapis.com" in url:
            try:
                detail = json.loads(exc.read()).get("error", {}).get("status", "UNKNOWN")
            except Exception:
                detail = "UNKNOWN"
            stage = url.split("?")[0].rsplit("/", 1)[-1]
            raise RuntimeError(f"Gemini API {exc.code}: {stage} ({detail})") from None
        raise
def gh(path, body=None):
    return call(base + path, {"Authorization":"Bearer " + os.environ["GH_TOKEN"]}, body)
def read_blob(file):
    sha = file["sha"]
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Invalid attachment")
    return gh("/git/blobs/" + sha)["content"].replace("\n", "")
def send_file(path):
    content = base64.b64encode(path.read_bytes()).decode()
    sha = gh("/git/blobs", {"content":content, "encoding":"base64"})["sha"]
    return {"name":path.name,"type":mimetypes.guess_type(path.name)[0] or "application/octet-stream","sha":sha}
def answer():
    current = event["comment"]["id"]
    history, source = [], None
    for page in range(1, 1001):
        batch = gh(comments + "?per_page=100&page=" + str(page))
        for comment in batch:
            if comment["id"] > current:
                continue
            try:
                msg = json.loads(comment["body"])
            except ValueError:
                continue
            if msg.get("kind") not in ("robin-request","robin-result"):
                continue
            history.append(str(msg.get("text",""))[:6000])
            for file in msg.get("files",[]):
                if file["name"].lower().endswith(".blend"):
                    source = file
        if len(batch)<100:
            break
    modeling = request["worker"] == "blender"
    instruction = ("Answer the user's latest message in Arabic. Available Blender actions: front, side, three_quarter (orthographic studio preview), copy (save a new blend), inspect (mesh counts). Choose only the requested actions. For a requested existing relative shape key adjustment, provide shape_key (exact name), value (0..1) and include copy. inspect lists available controls. Ask for clarification if no named control is specified. Freehand sculpting is unavailable. Never claim an action ran. Return JSON with text (string) and actions (array)." if modeling else "Reply in Arabic as Robin's visual reviewer. Inspect supplied images and documents. State which image you reviewed. Return JSON with text (string) and actions (empty array).")
    parts = [{"text":"Conversation, oldest first:\n" + "\n".join(history[-12:])}]
    for file in request["files"]:
        mime = mimetypes.guess_type(file["name"])[0]
        if mime in ("image/jpeg","image/png","image/webp","application/pdf","text/plain","application/json"):
            data = read_blob(file)
            if mime in ("text/plain","application/json"):
                parts.append({"text":base64.b64decode(data).decode(errors="replace")[:100000]})
            else:
                parts.append({"inlineData":{"mimeType":mime,"data":data}})
    headers = {"x-goog-api-key":os.environ["GEMINI_API_KEY"]}
    payload = {"systemInstruction":{"parts":[{"text":instruction}]},"contents":[{"role":"user","parts":parts}],"generationConfig":{"responseMimeType":"application/json"}}
    errors = []
    response = None
    for version in ("v1beta", "v1"):
        google = "https://generativelanguage.googleapis.com/" + version + "/"
        available = []
        try:
            models = call(google + "models?pageSize=100", headers).get("models", [])
            available = [m["name"] for m in models if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in m["name"] and not any(x in m["name"] for x in ("image","audio","tts","live","robotics"))]
        except RuntimeError as exc:
            errors.append(str(exc))
        candidates = list(dict.fromkeys(available + ["models/gemini-3-flash-preview","models/gemini-2.5-flash","models/gemini-2.5-flash-lite"]))
        for model in candidates[:6]:
            try:
                response = call(google + model + ":generateContent", headers, payload)
                break
            except RuntimeError as exc:
                errors.append(str(exc))
                if not str(exc).startswith(("Gemini API 404:", "Gemini API 400:")):
                    raise
        if response is not None:
            break
    if response is None:
        raise RuntimeError("Gemini API unavailable: " + "; ".join(errors[-4:]))
    result = json.loads("".join(p.get("text","") for p in response["candidates"][0]["content"]["parts"]))
    text = str(result["text"])
    actions = [a for a in ("inspect","front","side","three_quarter","copy") if a in result.get("actions",[])]
    key = result.get("shape_key") if modeling else None
    if key:
        if not isinstance(key,str) or len(key)>120 or not isinstance(result.get("value"),(float,int)) or not 0<=result["value"]<=1:
            raise ValueError("Invalid shape key")
        actions = list(dict.fromkeys(actions+["copy"]))
    if not modeling or not actions:
        return text, []
    if not source:
        return text + "\nأرفقي ملف .blend لتنفيذ الطلب.", []
    with tempfile.TemporaryDirectory() as folder:
        root = pathlib.Path(folder)
        root.chmod(0o755)
        out = root/"out"
        out.mkdir(mode=0o777)
        out.chmod(0o777)
        (root/"input.blend").write_bytes(base64.b64decode(read_blob(source)))
        script = pathlib.Path("team/chat_render.py").resolve()
        dockerfile = root/"Dockerfile"
        dockerfile.write_text("FROM ubuntu:24.04\nRUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y blender xvfb xauth && rm -rf /var/lib/apt/lists/*\n")
        subprocess.run(["docker","build","-t","robin-chat-render","-"],input=dockerfile.read_bytes(),check=True)
        subprocess.run(["docker","run","--rm","--network=none","--user","65534:65534","--cap-drop=ALL","--security-opt=no-new-privileges","--memory=4g","--pids-limit=256","-e","HOME=/tmp","-v",f"{root}/input.blend:/input.blend:ro","-v",f"{script}:/worker.py:ro","-v",f"{out}:/out","robin-chat-render","xvfb-run","-a","blender","-b","-Y","/input.blend","--python-exit-code","1","--python","/worker.py","--",*actions,json.dumps({"key":key,"value":result.get("value")})],check=True,timeout=300)
        files = [send_file(p) for p in sorted(out.iterdir()) if p.name in {"front.png","side.png","three_quarter.png","Robin-copy.blend","metrics.json"}]
        return text+"\nأكمل Blender العملية المطلوبة.", files
try:
    text, files = answer()
except Exception as error:
    text, files = "تعذّر إكمال الطلب. تفاصيل التشغيل: " + type(error).__name__ + " " + (str(error) if isinstance(error, RuntimeError) and str(error).startswith("Gemini API ") else str(getattr(error,"code",""))) + (" (Gemini API)" if "generativelanguage.googleapis.com" in str(getattr(error,"url","")) else " (GitHub API)" if "api.github.com" in str(getattr(error,"url","")) else "") + "\nhttps://github.com/"+repo+"/actions/runs/"+os.environ["GITHUB_RUN_ID"], []
gh(comments, {"body":json.dumps({"kind":"robin-result","text":text[:14000],"files":files},ensure_ascii=False)})
