"""Runs only if the chat job failed, timed out or was cancelled: the user must never be left without an answer."""
import json, os, pathlib, urllib.request

event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
repo = os.environ["GITHUB_REPOSITORY"]
base = "https://api.github.com/repos/" + repo
ack_file = pathlib.Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "robin_ack.json"
info = json.loads(ack_file.read_text()) if ack_file.exists() else {}
if info.get("done"):
    raise SystemExit(0)
try:
    worker = json.JSONDecoder().raw_decode(event["comment"]["body"].lstrip())[0].get("worker", "")
except ValueError:
    worker = ""
names = {"gemini": "Gemini", "groq": "Groq", "openrouter": "OpenRouter", "blender": "Blender", "custom": "الخادم الخاص"}
text = ("🔴 " + names.get(worker, "العامل") + " — توقف قبل أن يكمل (انتهى الوقت أو تعطل الخادم). لم يُنفَّذ شيء. أعد إرسال الطلب، "
        "وإذا كان فيه صور فاطلب زاوية واحدة.\nhttps://github.com/" + repo + "/actions/runs/" + os.environ["GITHUB_RUN_ID"])
result = {"kind": "robin-result", "text": text, "files": [], "status": "error",
          "health": {"worker": worker, "state": "stopped", "color": "red", "reason": "توقف قبل أن يكمل"}}
if worker == "openrouter":
    result.update(reply_to=event["comment"]["id"], openrouter_health={"state": "error", "code": None}, openrouter_check=False)
def gh(path, body, method):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method=method,
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)
payload = {"body": json.dumps(result, ensure_ascii=False)}
if info.get("id"):
    gh("/issues/comments/" + str(info["id"]), payload, "PATCH")
else:
    gh("/issues/" + str(event["issue"]["number"]) + "/comments", payload, "POST")
