"""Autonomous Robin production manager: zero paid APIs, fail-closed QA, bounded daily run.

Checks published v0.4 assets and tracks actual engineering readiness. Does not
pretend to have produced v0.5. The Gemini inspector is a separate worker.
"""
import datetime as dt
import json
from pathlib import Path
import struct
import zlib

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"team"/"manager_status.json"
SRC=ROOT/"preview"/"v04"
SPEC=ROOT/"team"/"ROBIN_V05_STRICT_BODY_BRIEF.md"
def png_info(p):
    raw=p.read_bytes()
    if len(raw)<33 or raw[:8]!=b"\x89PNG\r\n\x1a\n" or raw[12:16]!=b"IHDR":
        raise ValueError("Invalid PNG: "+p.name)
    w,h=struct.unpack(">II",raw[16:24])
    if not (200<=w<=4096 and 200<=h<=4096): raise ValueError("Invalid dimensions")
    return {"width":w,"height":h,"bytes":len(raw)}
def main():
    checks={}
    errors=[]
    for name in ("body_front.png","body_side.png","body_back.png"):
        try: checks[name]=png_info(SRC/name)
        except Exception as e: errors.append(str(e))
    try:
        glb=(SRC/"human_body_base_v04.glb").read_bytes()
        if len(glb)<10000 or glb[:4]!=b"glTF": raise ValueError("Invalid GLB")
        checks["glb"]={"bytes":len(glb),"valid_header":True}
    except Exception as e: errors.append("GLB: "+str(e))
    try:
        report=json.loads((SRC/"body_report_v04.json").read_text())
        checks["geometry"]={"vertex_count":report["vertex_count"],"face_count":report["face_count"],
            "height_m":report["height_m"],"t_pose_verified":report.get("t_pose_verified"),
            "rig_ready":report.get("rig_ready")}
        if report["vertex_count"]<10000: errors.append("Insufficient vertices")
    except Exception as e: errors.append("Geometry report: "+str(e))
    if not SPEC.is_file():errors.append("Missing v0.5 specification")
    previous={}
    try: previous=json.loads(OUT.read_text())
    except Exception:pass
    # This workflow may check daily; it never spins or consumes Modal credits.
    status={
        "version":"autonomous-manager-v1",
        "checked_utc":dt.datetime.now(dt.timezone.utc).isoformat(),
        "source":"v0.4",
        "v04_asset_checks":checks,
        "errors":errors,
        "workers":{
            "director":"ACTIVE",
            "source_asset_integrity":"PASS" if not errors else "FAIL",
            "geometry_qa":"UNVERIFIED_NO_V05_METRICS",
            "blender":"WAITING_FOR_VERSIONED_V05_IMPLEMENTATION",
            "gemini":"INDEPENDENT_INSPECTION_WORKFLOW",
            "publisher":"V04_PREVIEW_AVAILABLE" if not errors else "BLOCKED"
        },
        "approved_design_cm":{"height":172,"bust":94,"waist":72,"hips":100},
        "v05":"NOT_BUILT",
        "approval_policy":"Autonomous technical fixes allowed only in versioned files; no paid compute, no source overwrite.",
        "free_budget":{"modal_runs_per_day":0,"paid_api_calls":0,"github_manager_checks_per_day":1},
        "next_action":"Use the authorized Robin_Slim source for the next versioned candidate; measure from verified Blender landmarks before geometry PASS.",
        "gemini_must_review":True,
        "user_can_override":True
    }
    OUT.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n")
    print("ROBIN_MANAGER",status["workers"],"errors",errors)
    if errors:raise SystemExit(1)
if __name__=="__main__":main()
