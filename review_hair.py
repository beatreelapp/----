import sys
from pathlib import Path

import bpy
from mathutils import Vector

output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
output.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
hair = scene.objects["Robin | hair"]
rig = scene.objects["Human.rig"]
dress = scene.objects["Robin | halter dress"]
assert hair.type == "CURVES" and len(hair.data.curves) == 140554
assert hair.parent == rig and hair.parent_bone == "head"
assert dress.modifiers[0].object == rig
material = hair.data.materials[0]
shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_HAIR_PRINCIPLED")
assert shader.parametrization == "COLOR" and shader.inputs["Color"].is_linked
print(f"ROBIN: previous render {scene.cycles.samples} samples, {scene.cycles.denoiser}, denoising {scene.cycles.use_denoising}")

# Run 124 E is the matching hair reference. Its geometry and shader are already in the file.
scene.cycles.samples = 40
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.denoising_prefilter = "ACCURATE"
scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
bpy.ops.wm.save_as_mainfile(filepath=str(output / "robin_full_with_dress.blend"), compress=True, copy=True)

