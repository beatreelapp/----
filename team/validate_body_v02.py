"""Strict artistic delivery gate: reject technically successful but unusable bodies.

Checks generated JSON and Blender preview files before reporting success.
Does not require Blender, Modal, Gemini, or any billing.
"""
import json, pathlib, struct, sys

root=pathlib.Path("official_body_v02_output")
fail=[]
report=root/"body_report_v02.json"
if not report.is_file():fail.append("Missing Blender audit JSON")
else:
    try:
        data=json.loads(report.read_text(encoding="utf-8"))
        dims=data.get("bounds_m",[])
        if len(dims)!=3:fail.append("Missing bounding-box measurements")
        else:
            width,depth,height=map(float,dims)
            if not (1.3<=height<=2.2):fail.append(f"Unexpected body height: {height:.3f} m")
            if width/height>0.95:fail.append(
              f"Likely exploded model: width {width:.3f} m vs height {height:.3f} m")
            if depth/height>0.85:fail.append("Model depth inconsistent with standing human")
        if not data.get("body_mesh_objects"):fail.append("No human body mesh objects")
        if data.get("garments_fused") is not False:fail.append("Garment separation not guaranteed")
    except (OSError,ValueError,TypeError) as exc:
        fail.append("Invalid audit JSON: "+type(exc).__name__)
for view in ("front","side","back"):
    file=root/f"body_{view}.png"
    if not file.is_file() or file.stat().st_size<40_000:
        fail.append("Missing or suspicious render "+file.name)
glb=root/"character_base_v02.glb"
if not glb.is_file():fail.append("Missing export GLB")
else:
    data=glb.read_bytes()[:20]
    if len(data)<12 or data[:4]!=b"glTF":fail.append("Invalid GLB header")
    if glb.stat().st_size<100_000:fail.append("GLB unusually small; likely empty or incomplete")
(root/"quality_gate.json").write_text(
    json.dumps({"accepted":not fail,"failures":fail},ensure_ascii=False,indent=2),encoding="utf-8")
print("BODY_QA_ACCEPTED" if not fail else "BODY_QA_REJECTED")
for item in fail:print("QA_ERROR",item)
sys.exit(0 if not fail else 2)
