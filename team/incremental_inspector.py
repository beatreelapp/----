"""Deterministic QA gate for the latest published Robin stage.

No vision model estimates measurements. Missing values remain unverified.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT=Path("preview/v05")
STATE=Path("team/inspection_state.json")
REPORT=Path("team/inspection_latest.md")
TARGETS_CM={"height":172.0,"bust":94.0,"waist":72.0,"hips":100.0}
TOLERANCES_CM={"height":0.5,"bust":1.5,"waist":1.5,"hips":1.5}
FIELDS={"height":"height_cm_measured","bust":"bust_cm_measured",
        "waist":"waist_cm_measured","hips":"hips_cm_measured"}
NAMES=("robin_front.png","robin_back.png","robin_left.png",
       "robin_right.png","robin_three_quarter.png")

def main():
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    missing_images=[name for name in NAMES if not (ROOT/name).is_file()]
    if missing_images:
        print("PENDING_IMAGES",missing_images)
        raise SystemExit(0)
    shots=[(name,(ROOT/name).read_bytes()) for name in NAMES]
    raw=(ROOT/"qa_report.json").read_bytes() if (ROOT/"qa_report.json").is_file() else b"{}"
    try:
        qa=json.loads(raw)
    except ValueError:
        qa={}
    digest=hashlib.sha256(raw+b"".join(blob for _,blob in shots)).hexdigest()
    measured={name:qa.get(key) for name,key in FIELDS.items()}
    unmeasured=[name for name,value in measured.items()
                if not isinstance(value,(int,float)) or isinstance(value,bool)]
    out_of_tolerance={name:{"measured_cm":value,"target_cm":TARGETS_CM[name],
                            "tolerance_cm":TOLERANCES_CM[name]}
        for name,value in measured.items()
        if name not in unmeasured and abs(float(value)-TARGETS_CM[name])>TOLERANCES_CM[name]}
    reported_targets=qa.get("design_targets_cm") or {}
    stale_targets={name:{"reported_cm":reported_targets.get(name),"approved_cm":value}
        for name,value in TARGETS_CM.items()
        if isinstance(reported_targets.get(name),(int,float)) and reported_targets.get(name)!=value}
    if unmeasured:
        gate="UNVERIFIED_MISSING_MEASUREMENTS"
    elif out_of_tolerance or stale_targets:
        gate="FAIL_OUT_OF_TOLERANCE_OR_STALE_TARGETS"
    else:
        gate="PASS_MEASURED_TOLERANCES"
    status={
        "checked_at_utc":now,
        "asset_sha256":digest,
        "asset_version":qa.get("version","unknown"),
        "build_status":qa.get("build_status","unknown"),
        "inspector":"blender_report_geometry_gate_v1",
        "inspection_scope":"DETERMINISTIC_REPORT_GATE",
        "approved_targets_cm":TARGETS_CM,
        "tolerances_cm":TOLERANCES_CM,
        "measured_cm":measured,
        "unmeasured":unmeasured,
        "out_of_tolerance":out_of_tolerance,
        "stale_targets_in_report":stale_targets,
        "geometry_gate":gate,
        "reference_likeness":"PENDING_REFERENCE_IMAGE",
        "rig_ready":qa.get("rig_ready",False),
        "walk_cycle_tested":qa.get("walk_cycle_tested",False)
    }
    STATE.write_text(json.dumps(status,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=[
        "# Robin — deterministic geometry QA",
        "",
        "Checked UTC: "+now,
        "",
        "Version: "+str(qa.get("version","unknown")),
        "",
        "## Gate: "+gate,
        "",
        "Approved targets (cm): "+json.dumps(TARGETS_CM,ensure_ascii=False),
        "",
        "Measured values (cm): "+json.dumps(measured,ensure_ascii=False),
        "",
        "Missing measurements: "+(", ".join(unmeasured) if unmeasured else "none"),
        "",
        "Out of tolerance: "+json.dumps(out_of_tolerance,ensure_ascii=False),
        "",
        "Stale targets in source report: "+json.dumps(stale_targets,ensure_ascii=False),
        "",
        "This checker uses Blender-produced measurements only; it does not infer dimensions from images.",
        "Gemini's role is limited to summarizing this deterministic report in Arabic.",
        "Reference likeness remains pending until a reference image is available.",
        "Rigging and motion checks are not approved unless their tests are explicitly recorded."
    ]
    REPORT.write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("ROBIN_DETERMINISTIC_GEOMETRY_GATE_V1",gate)

if __name__=="__main__":
    main()
