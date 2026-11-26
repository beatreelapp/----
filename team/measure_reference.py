"""Convert verified orthographic Robin image landmarks to Blender-compatible cm widths.
Usage: python team/measure_reference.py
Does not infer hidden geometry or pretend 2D widths are circumferences.
"""
import json
from pathlib import Path
p=Path("team/robin_image_measurements.json")
d=json.loads(p.read_text(encoding="utf-8"))
ref=d["reference"]
front=ref["landmarks"]["front"]
side=ref["landmarks"]["side"]
def distance(a,b):
    if not (isinstance(a,list) and isinstance(b,list) and len(a)==len(b)==2):
        return None
    return ((a[0]-b[0])**2+(a[1]-b[1])**2)**0.5
def scale(view):
    h=distance(view.get("top_head"),view.get("ground"))
    return 172.0/h if h and h>0 else None
sf,ss=scale(front),scale(side)
if sf is None or ss is None:
    print("PENDING: supply head/ground pixel coordinates for BOTH front and side views.")
    raise SystemExit(0)
if abs(sf-ss)/max(sf,ss)>0.02:
    raise SystemExit("STOP: front and side image scales disagree by over 2%.")
pairs={
 "waist_frontal_width":(front,"left_waist","right_waist",sf),
 "waist_side_depth":(side,"front_waist","back_waist",ss),
 "hip_frontal_width":(front,"left_hip","right_hip",sf),
 "hip_side_depth":(side,"front_hip","back_hip",ss),
 "bust_frontal_width":(front,"left_bust","right_bust",sf),
 "bust_side_depth":(side,"front_bust","back_bust",ss)
}
for name,(view,a,b,s) in pairs.items():
    px=distance(view.get(a),view.get(b))
    d["derived_image_measurements_cm"][name]=round(px*s,3) if px is not None else None
ref["scale_cm_per_pixel"]={"front":round(sf,7),"side":round(ss,7)}
d["validation"]["pixel_landmarks_verified"]=all(x is not None for x in d["derived_image_measurements_cm"].values())
d["validation"]["front_side_scale_consistent"]=True
d["validation"]["reference_image_present"]=bool(ref["front_image"] and ref["side_image"])
d["validation"]["ready_for_blender_morph"]=d["validation"]["pixel_landmarks_verified"] and d["validation"]["reference_image_present"]
d["validation"]["gemini_image_comparison_ready"]=d["validation"]["reference_image_present"]
p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("MEASUREMENTS_UPDATED",json.dumps(d["derived_image_measurements_cm"]))
print("Note: image widths and depths are NOT mesh circumferences.")
