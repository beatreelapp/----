"""Produce the specialist handoff from the actual Blender scene and exported GLB."""
import hashlib
import json
import struct
from pathlib import Path

import bmesh
import bpy

out = Path("preview/v06")
body = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
mesh = bmesh.new()
mesh.from_mesh(body.data)
geometry = {
    "vertices": len(mesh.verts),
    "faces": len(mesh.faces),
    "boundary_edges": sum(e.is_boundary for e in mesh.edges),
    "non_manifold_edges": sum(not e.is_manifold for e in mesh.edges),
    "zero_area_faces": sum(f.calc_area() <= 1e-12 for f in mesh.faces),
}
mesh.free()
glb = (out / "robin_v06.glb").read_bytes()
magic, version, total, length, kind = struct.unpack_from("<4sIII4s", glb)
if (magic, version, total, kind) != (b"glTF", 2, len(glb), b"JSON"):
    raise ValueError("Invalid GLB header")
asset = json.loads(glb[20:20 + length])
if not asset.get("meshes"):
    raise ValueError("Missing exported mesh")
materials = [s.material.name for s in body.material_slots if s.material]
report = {
    "glb_sha256": hashlib.sha256(glb).hexdigest(), "body": body.name,
    "geometry": geometry, "body_material_slots": materials,
    "export_inventory": {k: len(asset.get(k, [])) for k in ("meshes","skins","animations","materials")},
    "measurement_evidence": json.loads((out / "metrics.json").read_text()),
    "motion_evidence": json.loads((out / "motion_readiness.json").read_text()),
    "assignments": json.loads(Path("team/character_team.json").read_text()),
    "artistic_approval": "pending human review",
}
(out / "character_review.json").write_text(json.dumps(report, indent=2))
print(json.dumps(geometry), report["export_inventory"])
