import bpy, hashlib, json, sys
from array import array
from pathlib import Path
folder = Path(sys.argv[sys.argv.index("--") + 1])
def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    body = bpy.data.objects["Robin | MPFB body"]
    rig = body.find_armature()
    keys = {}
    for key in body.data.shape_keys.key_blocks:
        coords = array("f", [0]) * (3 * len(body.data.vertices))
        key.data.foreach_get("co", coords)
        keys[key.name] = (key.value, hashlib.sha256(coords.tobytes()).hexdigest())
    return {
        "polygons": [tuple(p.vertices) for p in body.data.polygons],
        "edges": [tuple(e.vertices) for e in body.data.edges],
        "weights": [[(g.group, g.weight) for g in v.groups] for v in body.data.vertices],
        "bones": [(b.name, tuple(b.head_local), tuple(b.tail_local), b.roll if hasattr(b, "roll") else tuple(tuple(row) for row in b.matrix_local), b.parent.name if b.parent else None) for b in rig.data.bones],
        "modifiers": [(m.name, m.type, m.show_viewport, m.show_render) for m in body.modifiers],
        "camera": (tuple(bpy.context.scene.camera.location), tuple(bpy.context.scene.camera.rotation_euler)),
        "keys": keys,
    }
before = snapshot(folder / "Robin_Source_Backup.blend")
after = snapshot(folder / "Robin_Groq_Calf_Test.blend")
original = before.pop("keys")
new = after.pop("keys")
assert before == after
assert all(new[name] == value for name, value in original.items())
assert set(new) - set(original) == {"measure-calf-circ-incr", "l-lowerleg-muscle-incr", "r-lowerleg-muscle-incr"}
report = folder / "Robin_Calf_Measurements.json"
data = json.loads(report.read_text())
data["verified_after_reopening"] = ["mesh polygons and edges", "skin weights", "armature bone transforms and hierarchy", "modifier stack", "original camera transform", "original shape key coordinates and weights"]
report.write_text(json.dumps(data, indent=2) + "\n")
print("Saved Blender file verified:", ", ".join(data["verified_after_reopening"]))
