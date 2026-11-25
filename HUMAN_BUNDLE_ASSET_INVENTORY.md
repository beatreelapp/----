# Inventory of Human Base Meshes Bundle v1.4.1

User-provided Blender asset library inspected locally on 2026-11-25. The ZIP holds:
- `human_base_meshes_bundle.blend` (~49.4 MB uncompressed)
- `blender_assets.cats.txt`
- 26 thumbnails. No README or license file was found in the ZIP.

## Useful candidate assets
- `realistic_body_female`: base mesh reference.
- `realistic_skeleton`: detailed *geometry* of skeleton, not confirmed to be an armature/rig.
- `realistic_skull`: skull geometry.
- `realistic_jaw`: jaw reference; **teeth are not established as an independent asset**.
- `realistic_head_anim`: head with useful facial topology.
- `realistic_eye`: base eye mesh.
- `realistic_hand`, `realistic_foot`: optional detailed starting parts.

## Important: no unsafe assumptions
- The actual .blend datablocks have NOT yet been inspected in Blender. Listed names were inferred from provided thumbnails.
- Teeth, a bone-based armature, weights, topology quality and proportions are **not yet verified**.
- The ZIP does not state a license. Do not upload the original bundle or derivatives to the PUBLIC repository until the rights are verified.
- Do not add skeleton geometry inside the visible body by default: use anatomy as a guide; animation requires armature rigging.
- Preserve original ZIP untouched. If licensed, stage a private copy for Blender/Modal, and perform a separate inspection prior to merging into the new character.

## Requested inspection process
1. Inspect actual asset datablocks and license.
2. Pick adult realistic female base mesh, reference skeleton, skull and jaw, inspect for tooth objects.
3. Check separation of garments, T-pose, scale, hands and face.
4. Generate a visual comparison sheet and a JSON audit.
5. Never conflate this library with the old Robin character asset.
