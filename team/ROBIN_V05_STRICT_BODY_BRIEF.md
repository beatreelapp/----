# ROBIN v0.5 — STRICT 3D ART DIRECTION / GEMINI REVIEW TASK
Status: SPECIFICATION ONLY. NOT EXECUTED. Never claim the body is built or approved.

## Inputs
- Source: v0.4 MakeHuman connected CC0 mesh, see modal/build_makehuman_v04.py and preview/v04/human_body_base_v04.glb.
- User-approved artistic reference: mature adult, red high ponytail, fuller natural hourglass figure. Three-view front/side/back image was generated in conversation on 2026-11-25; NOT YET uploaded to this repository. Do not pretend it is available to Gemini until explicitly transferred.
- Target circumference values (DESIGN INTENT, NOT IMAGE MEASUREMENTS): standing height 172.0 cm; bust 108.0 cm; natural waist 76.0 cm; fullest hip 116.0 cm. Tolerance for measured finished mesh: height ±0.5 cm, circumferences ±1.5 cm. Report actual values with mesh section methodology and coordinate frame. If measurement unavailable: UNMEASURED, not fabricated.
- Reference is conceptual; orthographic image pixels cannot establish real-world 3D volume, precise anatomy or measured circumference.

## Non-negotiable production constraints
1. Keep source v0.4 immutable. Work on new versioned v0.5 output. Never modify unrelated BeatReel projects.
2. One continuous deformation-friendly skin mesh, no fused clothes, no disconnected body segments, no collapsed topology, no mesh intersections. Eyes, teeth, nails may be separate rigid pieces later.
3. Rigging rest pose: arms horizontal T (shoulder abduction ~90 degrees), elbows straight but not locked, palms down; legs in symmetric modest A separation via hip abduction, thighs visibly separated in the rest pose without changing desired hip/thigh fullness; knees forward and ankles not crossing. Do not prescribe a universal thigh gap as anatomical truth: quantify actual minimum mesh-to-mesh clearance on the rest mesh and check collisions during motion.
4. Preserve realistic curvy bust, waist, pelvis, glutes and thigh volume. No crude scaling of entire limbs or accidental arm/leg elongation. Use controlled morph targets / vertex-group deformation preserving topology, symmetry and smooth transitions. Prefer native MPFB/MakeHuman targets if installed and compatible; verify installation, versions and licensing before use. Never claim MPFB is installed based only on MakeHuman OBJ.
5. Full 360-degree QA: orthographic FRONT, BACK, LEFT, RIGHT, 3/4 FRONT, 3/4 BACK, TOP as useful, plus close-ups pelvis/thigh, knees, shoulders and wireframe. Same camera scale and neutral lighting where comparable. Save renders and machine-readable JSON measurements.
6. Rigging readiness QA: manifold/connectivity, normals, symmetry, no self-intersections, sufficient edge loops around hips/knees/shoulders, bone joint positions. When rigged, test walk cycle and hip flexion/extension, knee flexion, leg adduction and arm motion for penetrations/tears. Do not call mesh animation-ready until tests pass.
7. Never bake garment geometry into body, never turn entire body into rigid statue, never apply remesh that destroys animation topology.

## Gemini inspector: required structured report
- SOURCE VERSION and FILE SHA
- MODEL/MPFB availability: VERIFIED or UNVERIFIED
- VISUAL observations for each provided view, with uncertainty
- Measured H/B/W/H in cm from Blender mesh (or UNMEASURED), exact landmark definitions and cross-section method
- Actual T-arm pose and A-leg pose angles measured on rig or geometric landmarks (or UNMEASURED)
- Minimum rest-pose thigh clearance and animation collision counts (or UNTESTED)
- Mesh vertex/face count, connectivity, non-manifold and self-intersection checks
- Five largest deviations, one prioritized fix per deviation
- PASS/FAIL/PENDING; default PENDING until numeric and motion QA verified
- Do NOT estimate precise dimensions from an AI-generated reference image. Do NOT modify Blender assets without explicit separate implementation approval.

## Implementation sequence
A. Gemini audit v0.4 actual mesh and availability of MPFB.
B. Produce measurable v0.5 morph plan (no editing yet).
C. Build v0.5 in a separate versioned workflow after plan approval.
D. Run automated geometry tests, export .blend/.glb and orthographic multi-view renders.
E. Gemini reviews rendered v0.5 + JSON and rejects if criteria fail.

IMPORTANT: Current team/status.json reports Gemini 'no_compatible_model'. Fix and verify Gemini API connectivity before claiming the inspector received or accepted this task. This document alone does not trigger any worker.
