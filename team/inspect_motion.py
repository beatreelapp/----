"""Read-only inventory of animation evidence at the current modeling stage."""
import json
from pathlib import Path
import bpy

scene = bpy.context.scene
body = max((o for o in scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
rig = body.find_armature()
keys = body.data.shape_keys
controls = [k.name for k in keys.key_blocks if k != keys.reference_key] if keys else []
bones = [b.name for b in rig.data.bones if b.use_deform] if rig else []
tests = {
    "jaw_open": "Identify upper/lower inner lip rims and corners. Inspect for cross-lip bridges. Test jaw opening on a copy; verify lower teeth follow the jaw and the upper teeth stay with the head.",
    "blink": "Mark upper/lower eyelid borders and eyeballs. Test left and right closure separately and inspect for penetration.",
    "smile": "Mark mouth corners and cheeks; test neutral, half and full smile. Check lip corners for tears.",
    "limbs": "Test shoulder elevation, elbow and knee flexion; check weights, penetration and volume loss."
}
report = {
    "object": body.name, "deform_bones": bones, "shape_controls": controls,
    "motion_approval": "PENDING",
    "tests": {name: {"status": "UNTESTED", "next_action": action} for name, action in tests.items()},
}
out = Path("preview/v06")
out.mkdir(parents=True, exist_ok=True)
(out/"motion_readiness.json").write_text(json.dumps(report, indent=2))
print("Animation inventory:", len(bones), "deform bones,", len(controls), "shape controls")
