# Robin halter evening dress: handoff (2026-12-01)

This file is for the next worker (Codex / ChatGPT / Gemini).

## Goal
The goal is a heavy, fitted halter dress as real cloth (gravity + collision), and it must stay animatable.
- **Neck and straps:** a band behind the neck, and wide straps like Kim K's halter (straight edges).
- **Front:** a plunge V. The nipples must ALWAYS be covered (TikTok).
- **Fit:** the fabric is glued to the skin from about 4 cm under the breast fold down to the hem.
- **Back:** an open V back.
- **Hem and slit:** the hem is about 30 cm from the floor, with a slit on her left leg (+x).
- **Colour:** grey for now; it can change later.

## Files
- **team/halter/halter.py:** builds the dress rest shape.
  - It makes a tube of convex-hull rings around Robin and cuts it.
  - The cut uses the user's lines (strap_v2_lines.py) plus a smooth field made from his filled area.
- **team/halter/run_local.py:** runs locally with bpy 4.3 (`/tmp/bpyenv/bin/python run_local.py -- 50`). It needs robin_base.blend from branch face-runs/125. Its steps:
  1. A smooth "soft cup" collision proxy, so the nipples never show through.
  2. Shrinkwrap glues the strap onto the skin.
  3. The strap is shortened (vertex_group_shrink).
  4. The bodice is stiffer.
  5. Tape pins hold the edges.
  6. A cloth sim of 50 frames.
  7. The hem is cut at z 0.296 m.
  8. It renders 4 views to /tmp/hl_*.png.
- **team/halter/fillfield.py:** turns the painter's filled area into a smooth signed field (mm) on the skin.
- **team/halter/fabric_runs.txt:** THE USER'S APPROVED FABRIC AREA, saved 12:35. These are vertex index runs on tools/dresspaint/body.json.
  - Painter frame: x = pos[0], y = pos[2] (up, from 0.7955 m), z = -pos[1] (front), in mm.
- **team/halter/strap_v2_lines.py:** the user's strap lines (Kim style) and the under-bust glue line.
- **tools/dresspaint/:** the painter tool (artifact "رسام الفستان").
  - It has a body pen, a straight line tool, an eraser, symmetry, and **auto fill** (fabric = skin that his lines separate from the head, hands, feet, cleavage and upper back).
  - It saves to the artifact db docs `dress/body` (strokes) and `dress/fabric` (fill runs only).
- **refs/dress_halter_latest.png:** the latest render. The cleavage is wrongly covered (see below).
- **refs/dress_halter_best_old_strap.png:** the best earlier result (old strap shape).

## What is wrong now
1. **Cutting a hull tube is the root problem.**
   - The new strap climbs over the shoulder to behind the neck, and the tube does not exist there, so the edges come out jagged.
   - The tube also bridges the cleavage, so mapping the fill onto it covers the cleavage (latest render).
2. **Wrinkles on the bust** come from the excess tube fabric.

## Next step (agreed with the user)
Make the **bodice from Robin's own skin**, the way the hairline was done on the scalp:
1. **Take the skin.** Take the evaluated `Human` mesh (MASK on, so helpers are hidden) or `Human.high-poly`. Map each vertex to body.json by nearest point in painter coordinates, and read fabric_runs.txt.
2. **Make the field.** Build a smooth signed field (fillfield.py logic), then clip the triangles exactly at field = 0 so the edges come out clean on his line.
3. **Offset.** Offset the bodice 2.5 mm along the normals. Use it only ABOVE the under-bust glue line (strap_v2_lines.UNDER_BUST, y ≈ 230 mm). Under the bust it must bridge (not go into the fold).
4. **Keep the tube below.** Keep the existing tube (halter.py) below the glue line. The user LIKES the fabric on the waist, hips and legs. Sew the two parts at the glue line by welding the ring to the clipped edge.
5. **Cloth sim.** Use a light sim for gravity only. Then bind to the armature with weights copied from the body (Data Transfer), so it is animatable.
6. **Check before showing.** Render close-ups and check that the nipples are covered and the edges are clean BEFORE showing the user.

## Hair
Robin with hair comes from the GitHub Actions build (face-tune.yml, variants like `E: ... hair-style=4 ...`). robin_base.blend has NO hair and NO dress. To get a full Robin, add a `dress=11` path in build_mpfb_request.py that runs this halter dress after the hair.

## User rules
- Reply in short Arabic.
- Show labelled pictures before locking anything.
- Never put secrets in the repo.
- Keep it non-explicit (nipples always covered).
- Meeting rule: he draws and explains; you say what you understood; apply only after he says "تمام" or "أبدا".

## Update 13:58: first try of the skin bodice (refs/dress_halter_skin_try1.png), NOT good yet
run_local.py now:
- deletes the tube above SEAM = 240 mm;
- adds a bodice clipped from the `Human` skin (skinpiece.py, exact clip on the field);
- sews the bodice to the skirt with cloth sewing springs.

Problems seen:
1. **The bodice is too coarse (768 verts).** The Human mesh is low-poly on the torso. Subdivide the skin triangles 2-3 times BEFORE clipping, or use `Human.high-poly`.
2. **The upper strap and the neck band are missing.** The bodice ends around y 480 mm, so it is not held by the neck pins (yp > 545) and it falls. Check the field sample above 480 (the fabric area includes the strap up to the neck), and pin the band.
3. **There is a gap between the bodice and the skirt.** The sewing springs did not close it. Weld instead: clip the skirt top at exactly the same SEAM and merge by distance, or bridge the two boundary loops.
The skirt part (tube below 240 mm) is good. Keep it.
