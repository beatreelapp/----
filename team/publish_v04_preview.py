"""Pre-publish safety and basic geometry check for public CC0 preview.

The old Robin project and personal reference assets never enter this folder.
"""
from pathlib import Path
import json
root=Path("preview/v04")
wanted=["human_body_base_v04.blend","human_body_base_v04.glb",
 "body_report_v04.json","body_front.png","body_side.png","body_back.png"]
for name in wanted:
    path=root/name
    if not path.is_file() or path.stat().st_size < (30 if name.endswith(".json") else 10000):
        raise RuntimeError("Missing output "+name)
metadata=json.loads((root/"body_report_v04.json").read_text())
assert metadata["source_license"].startswith("CC0"),"Not verified CC0"
assert metadata["vertex_count"]>=10000,"Missing anatomical mesh"
assert metadata["face_count"]>=10000,"Incomplete geometry"
assert 1.7<=metadata["height_m"]<=1.74,"Incorrect height"
width,depth,height=metadata["dimensions_m"]
assert width<height,"Exploded human mesh"
assert metadata["garments_fused"] is False,"Garments fused into model"
assert (root/"human_body_base_v04.glb").read_bytes()[:4]==b"glTF"
print("V04_CC0_HUMAN_PREVIEW_VERIFIED",metadata["vertex_count"],"vertices")
