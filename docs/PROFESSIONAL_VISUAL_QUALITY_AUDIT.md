# Professional visual quality audit (2026-11-05, baseline `38e57aa`)

Scope: every render in `docs/review/demo/` (bd6d44c) and `docs/review/D1/` (38e57aa), plus the code that produced
them. Verdict: **the renders are technically correct but not presentation quality.** They read as a clean SketchUp
massing / coordination model. The causes are listed below in order of visual impact, each with the image that shows it
and the code that causes it.

## 1. Why the output looks basic — root causes
| # | Shortcoming | Seen in | Cause in code | Impact |
|---|-------------|---------|---------------|--------|
| V1 | **Flat colour materials.** No textures, no UV mapping, no roughness, metalness or normal maps. Oak floor, walnut, linen, sandstone and brick are each one RGB value | every image; clearest in `D1/demo_eye_level.png` (floor), `D1/demo_exterior_nw.png` (sandstone reads as tan paint) | `furniture/finishes.py`: `{name, color}` only; `builder.rb#material` sets `color` / `alpha` only | very high |
| V2 | **No lighting at all.** SketchUp's default face shading only: no sun, no shadows, no ambient occlusion, emitters are just pale faces | `D1/demo_eye_level.png` (dark grey ceiling, no light pools), `D1/demo_cove_detail.png` (cove LED invisible) | `selftest.rb#shoot` never sets `ShadowInfo` or style options; the renderer pipeline does not exist (`write_image` of the viewport) | very high |
| V3 | **Viewport capture is used as "render".** Default style with black profile edges, default background, no anti-aliased edges setting | all images | `shoot` → `View#write_image` | high: it is a modelling view, not a visualisation |
| V4 | **Hard 90° edges on joinery.** Carcass, shutters, drawer fronts, worktops and frames are sharp boxes. Edge banding exists only as a BOM figure | `D1/demo_bedside.png`, `demo/room_kitchen_perspective.png`, wardrobe in `D1/demo_interior.png` | `parts.board` → `g.box`; there is no edge profile or radius on boards | high |
| V5 | **Simplified hardware.** Handles are bars or boxes; the knob is a lathe lump. Hinges and runners are hidden boxes. The door lever is a box | `D1/demo_D1_inside.png` (lever = box), `D1/demo_bedside.png` | `parts.handle`, `openings.door` levers = `g.box` | medium-high |
| V6 | **Soft furnishings unresolved.** The duvet is a slab (known D11). Pillows are identical lozenges. No piping, seams, tufting or fabric drape. The sofa is plausible but cushion junctions are uniform | `D1/demo_eye_level.png`, `D1/demo_bedside.png` | `parts.cushion` = `rounded_box`; bed bedding = boxes | medium-high |
| V7 | **No styling layer.** No rugs, curtains or blinds, art, decor, plants, books, accessories. No accent palette; the colours are generator defaults | `D1/demo_eye_level.png` | not in scope so far; there is no "styling" generator | high for client presentation |
| V8 | **Architectural detail gaps.** No plaster return or sill tile at reveals (D1 limit). No door architraves. Window frames are rectangular bars, not extrusion profiles. Glass is one flat alpha panel with no reflection | `D1/demo_W1_inside.png`, `D1/demo_wall_layers_east.png`, `D1/demo_D2_bedroom.png` | `architecture._layers` cuts flush; `openings._frame` boxes | medium |
| V9 | **Camera composition is technical.** Bounding-sphere fit, high oblique angles, walls hidden. Only one eye-level view, at 70° FOV with converging verticals. No two-point perspective, no focal composition | `D1/demo_interior.png`, `D1/demo_eye_level.png` | `selftest.shoot` (review camera, not a presentation camera) | high for presentations |
| V10 | **Faceting and shading artefacts.** The cornice cove shows 10° facets with visible edges. The RCC beams are an exposed grey band below the ceiling. The dark ceiling comes from default shading | `D1/demo_cove_detail.png`, `D1/demo_eye_level.png` | `detailing._cornice_profile` step 10° with hard edges; no smoothing on profile runs | medium |
| V11 | **Furniture proportions mostly right, but generic.** Correct sizes; the sofa, bed and wardrobe read correctly. Turned chair legs are wavy. Tables and chairs are plain. No designer silhouettes (tapers, splayed legs, shadow gaps, reveals between fronts) | `review/` F0–F3 renders, `demo/room_dining_perspective.png` | F0–F3 generators prioritise construction over styling (approved scope) | medium |
| V12 | **Exterior.** One paint colour per wall face. No plinth band, coping, drip moulding, sill projection expression, joints or texture on the stone | `D1/demo_exterior_nw.png`, `D1/demo_exterior_se.png` | wall layers carry one material | medium |

## 2. What is already good (keep)
- **Correct construction logic:**
  - layered walls with openings through every layer;
  - lintels, beams and chajjas;
  - the cove ceiling with lip, riser and raised panel;
  - GI framing clear of fittings;
  - furniture built from real parts.
- **Watertight, outward-facing solids:**
  - 526 meshes;
  - no interpenetration;
  - one-step undo.
- **Clean organisation:**
  - groups and components per element;
  - reusable definitions;
  - tags for openings, plan symbols, lighting and ceiling.

This is the right base for texturing and rendering.

## 3. What closes the gap (proposed, in priority order; details in RENDERING_AND_MATERIAL_PIPELINE.md)
1. **PBR materials with textures and correct UV scale.**
   - SketchUp 2025+ has native PBR ("Photoreal Materials": metallic-roughness workflow, normal and AO maps) with Ruby API accessors added in 2025.0 (`Sketchup::Material` PBR section). The exact normal-map accessor name is to be verified against the 2026 reference.
   - Textures from CC0 sources (Poly Haven confirmed CC0; ambientCG reported CC0, to verify), **after your download approval**, or procedurally generated locally.
2. **Edge treatments:**
   - 1–2 mm radius or chamfer on boards and fronts;
   - real profiles for handles, levers and window sections;
   - smoothed cornice and skirting runs.
3. **A presentation-camera system.** Separate from the review cameras:
   - eye height 1.2–1.6 m;
   - two-point perspective (vertical correction);
   - named scenes;
   - curated compositions;
   - shadows and sun set per scene.
4. **Viewport presentation style.** Use it for previews only, never called a "render": no profile edges, shadows on, AO if the 2026 style supports it (to verify).
5. **A real renderer path.** Every option needs your approval to install. Glass, reflections and illumination are claimed **only after** a test render in that renderer.
   - Blender Cycles: free, via glTF export.
   - D5: free tier, LiveSync lists SketchUp 2020.1–2026.
   - Twinmotion: Datasmith 5.6.1 exporter lists SketchUp 2026; current licence to verify.
   - V-Ray / Enscape: paid; optional for users who own them.
6. **Styling generators:** rugs, curtains, bedding with drape, art, decor sets per style.
7. **Architectural finishing:** plaster returns and sill tiles at reveals, architraves, window extrusion profiles, exterior detailing.

## 4. Honest boundary
The SketchUp viewport is **not** a photorealistic renderer, and no change to it makes these images photorealistic.
Presentation-quality stills need materials (item 1) plus a real renderer (item 5). Every later render must be labelled
**"viewport preview"** or **"<renderer> render"**.
