"""Incremental Robin QA: inspect every new published body version, not only final art."""
import datetime as dt
import hashlib
import json
from pathlib import Path
from auto_supervisor import gemini_check

ROOT=Path("preview/v05")
STATE=Path("team/inspection_state.json")
REPORT=Path("team/inspection_latest.md")
names=("robin_front.png","robin_back.png","robin_left.png","robin_right.png","robin_three_quarter.png")
now=dt.datetime.now(dt.timezone.utc).isoformat()
missing=[n for n in names if not (ROOT/n).is_file()]
if missing:
    print("PENDING_IMAGES",missing)
    raise SystemExit(0)
shots=[(n,(ROOT/n).read_bytes()) for n in names]
raw=(ROOT/"qa_report.json").read_bytes() if (ROOT/"qa_report.json").is_file() else b"{}"
try: qa=json.loads(raw)
except ValueError: qa={}
digest=hashlib.sha256(raw+b"".join(b for _,b in shots)).hexdigest()
old=json.loads(STATE.read_text()) if STATE.is_file() else {}
if old.get("asset_sha256")==digest and old.get("gemini_status")=="ok":
    print("NO_NEW_ASSET_SKIP_GEMINI")
    raise SystemExit(0)
# An incomplete mesh is a valid inspection target; it is never an automatic approval.
review,state=gemini_check("success","",[],shots,qa)
status={
    "checked_at_utc":now,"asset_sha256":digest,
    "asset_version":qa.get("version","unknown"),
    "build_status":qa.get("build_status","unknown"),
    "gemini_status":state,
    "inspection_scope":"CURRENT_PARTIAL_WORK_ONLY",
    "reference_image_available":False,
    "measured_height_cm":qa.get("height_cm_measured"),
    "measured_bust_cm":qa.get("bust_cm_measured"),
    "measured_waist_cm":qa.get("waist_cm_measured"),
    "measured_hips_cm":qa.get("hips_cm_measured"),
    "geometry_pass":qa.get("pass") is True,
    "gemini_approved":False
}
STATE.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n")
REPORT.write_text(
    "# Robin — incremental Gemini inspector\n\n"
    +"Checked: "+now+"\n\n"
    +"Source version: "+str(qa.get("version","unknown"))+"\n\n"
    +"Gemini connection: "+state+"\n\n"
    +"## Current-stage observations and corrective orders\n\n"
    +review+"\n\n"
    +"## Non-negotiable limits\n"
    +"- Inspect the work that exists now; never wait for the finished character.\n"
    +"- User's actual reference image is not in this repository; do not claim visual comparison with it.\n"
    +"- Missing circumference and motion tests are UNMEASURED / UNTESTED, not PASS.\n"
    +"- Only a later validated mesh and motion test can be approved.\n",
    encoding="utf-8"
)
print("INCREMENTAL_INSPECTION",state,digest[:12])
