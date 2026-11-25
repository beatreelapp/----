"""Robin autonomous director. Free-first, bounded, idempotent, no paid cloud calls.\nInitial activation: 2026-11-25.\n"""
import datetime as dt, json, os, pathlib, urllib.request, urllib.error
REPO=os.environ["GITHUB_REPOSITORY"]
TOKEN=os.environ["GH_TOKEN"]
ROOT=pathlib.Path("team")
NOW=dt.datetime.now(dt.timezone.utc)
def api(method,path,data=None):
    body=None if data is None else json.dumps(data).encode()
    req=urllib.request.Request("https://api.github.com"+path,data=body,method=method,headers={
      "Authorization":"Bearer "+TOKEN,"Accept":"application/vnd.github+json",
      "X-GitHub-Api-Version":"2022-11-28","User-Agent":"Robin-Autonomous-Director",
      **({"Content-Type":"application/json"} if body else {})})
    with urllib.request.urlopen(req,timeout=25) as resp:
        return json.loads(resp.read() or b"{}")
def get_file(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
def put(path,content):
    endpoint=f"/repos/{REPO}/contents/{path}"
    try: sha=api("GET",endpoint)["sha"]
    except urllib.error.HTTPError as e:
        if e.code!=404: raise
        sha=None
    import base64
    payload={"message":"Robin autonomous director: daily status and bounded actions",
       "content":base64.b64encode((json.dumps(content,ensure_ascii=False,indent=2)+"\n").encode()).decode()}
    if sha: payload["sha"]=sha
    api("PUT",endpoint,payload)
def main():
    cfg=get_file(ROOT/"director_config.json")
    previous=get_file(ROOT/"director_state.json")
    report=get_file(ROOT/"status.json")
    date=NOW.date().isoformat()
    result={"checked_at":NOW.isoformat(),"date":date,"mode":"autonomous",
       "gemini_status":report.get("gemini_status","unknown"),
       "source_build":"v0.4","target_build":"v0.5","target_built":False,
       "actions":[],"safety":"No automatic paid Modal builds or original-mesh overwrite"}
    if not cfg.get("enabled"):
        result["actions"].append("director_paused")
    else:
        if not pathlib.Path("preview/v04/body_front.png").is_file():
            result["actions"].append("missing_v04_preview: human_review_required")
        if report.get("gemini_status")!="ok":
            # At most one Gemini inspector dispatch per UTC day; previous action recorded BEFORE dispatch.
            # Do not dispatch if this is already a fresh inspector attempt from today.
            last=previous.get("last_inspector_dispatch_date")
            if last!=date and cfg.get("daily_gemini_dispatch_limit",0)>=1:
                result["actions"].append("dispatch_gemini_inspector_once")
                previous["last_inspector_dispatch_date"]=date
                previous["last_inspector_dispatch_at"]=NOW.isoformat()
                put("team/director_state.json",previous)
                try:
                    api("POST",f"/repos/{REPO}/actions/workflows/robin-supervisor.yml/dispatches",{"ref":"main"})
                except Exception as exc:
                    result["actions"].append("inspector_dispatch_failed:"+type(exc).__name__)
            else:
                result["actions"].append("inspector_retry_budget_exhausted_or_recent")
        else:
            result["actions"].append("gemini_report_ready_for_review")
        # Never initiate a paid build. Human has approved artistic autonomy, not spending.
        result["actions"].append("v05_geometry_build_waiting_for_free_worker_and_verified_QA")
    put("team/director_report.json",result)
    print("ROBIN_DIRECTOR",json.dumps(result,ensure_ascii=False))
if __name__=="__main__":main()
