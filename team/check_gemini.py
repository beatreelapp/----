"""One-shot Gemini credential check. No secrets logged or saved.

The token stays in GitHub Actions secrets, never in the public HTML.
"""
import json,os,urllib.request,urllib.error,pathlib
out=pathlib.Path("gemini_check_output")
out.mkdir(exist_ok=True)
result={"provider":"gemini","connected":False,"status":"unknown"}
key=os.environ.get("GEMINI_API_KEY","")
if not key:
    result["status"]="missing_actions_secret"
else:
    req=urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
        data=json.dumps({"contents":[{"parts":[{"text":"Reply with exactly READY."}]}],
                         "generationConfig":{"maxOutputTokens":16}}).encode(),
        headers={"Content-Type":"application/json","x-goog-api-key":key},
        method="POST")
    try:
        with urllib.request.urlopen(req,timeout=30) as response:
            payload=json.load(response)
        result["connected"]=bool(payload.get("candidates"))
        result["status"]="ok" if result["connected"] else "empty_response"
    except urllib.error.HTTPError as exc:
        result["status"]="http_"+str(exc.code)
    except (urllib.error.URLError,TimeoutError,ValueError):
        result["status"]="connection_or_response_error"
(out/"gemini_status.json").write_text(json.dumps(result,indent=2),encoding="utf8")
print("GEMINI_CHECK",result["status"])
