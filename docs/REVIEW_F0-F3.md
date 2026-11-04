# F0–F3 furniture review package (2026-11-04)

Baseline: commit `42b6b84`, tag `furniture-f0-f3-review`. The furniture engine was **not changed** for this review;
only review tooling was added (`tools/furniture_review.py`, review mode in `extension/architect_ai/selftest.rb`,
`-Review` switch in `tools/selftest_sketchup.ps1`).

## How it was produced
1. `powershell -ExecutionPolicy Bypass -File tools\selftest_sketchup.ps1 -Runs 1 -Review` — fresh SketchUp 2026 launch,
   builds the 16 prototypes at LOD 2 in the startup model, renders 5 views each at 1600 × 1200
   (front, side, top, three-quarter perspective, construction close-up) and records SketchUp facts
   (parts built, solids, definitions, materials, built size). Result: 17/17 checks passed.
2. `engine\.venv\Scripts\python tools\furniture_review.py` — engine-side inspection (sizes, board thicknesses against
   the India preset, sheet fit, interpenetration of rigid parts, support of every part, materials) merged with the
   SketchUp facts. Result: **176 checks, 12 failed** (11 real defects + 1 check that does not apply).
3. Visual inspection of all 80 images by eye (findings below).

Outputs (local only, git-ignored under `tmp/review/`): `index.html` (contact sheet, grouped by category, with check
tables), 80 PNGs `NN_<template>_<view>.png`, `inspection.json`, `inspection.md`, `sketchup_facts.jsonl`.

Camera framing: every view fits the item's bounding sphere with margin; close-ups show a ≤ 350 mm region at the front-right-top
corner of a chosen part. Section planes are switched off while rendering.

## Technical inspection — summary
| # | Item | Size W×D×H mm | Parts | Faces | Checks | Failed |
|---|------|---------------|-------|-------|--------|--------|
| 01 | 3-seat sofa | 2120 × 900 × 820 | 16 | 5184 | 11/11 | — |
| 02 | Armchair | 1040 × 900 × 820 | 10 | 3116 | 11/11 | — |
| 03 | L-shaped sofa | 2700 × 1700 × 820 | 27 | 9802 | 11/11 | — |
| 04 | Queen bed - platform | 1604 × 2121 × 1050 | 19 | 3642 | 9/11 | Board thicknesses, Boards fit a sheet |
| 05 | Queen bed - upholstered | 1674 × 2191 × 1050 | 14 | 5135 | 10/11 | Boards fit a sheet |
| 06 | King bed - storage | 1909 × 2086 × 1050 | 15 | 3114 | 9/11 | Board thicknesses, Boards fit a sheet |
| 07 | Wardrobe 1800 mm | 1800 × 634 × 2100 | 33 | 350 | 9/11 | Boards fit a sheet, Every part supported |
| 08 | Bedside table | 450 × 430 × 500 | 13 | 122 | 11/11 | — |
| 09 | Dresser 1200 mm | 1200 × 484 × 760 | 43 | 474 | 11/11 | — |
| 10 | Dining table (6 seats, rectangular) | 1800 × 900 × 750 | 9 | 518 | 10/11 | No rigid parts interpenetrate |
| 11 | Dining table (4 seats, round) | 900 × 900 × 750 | 2 | 172 | 10/11 | Reusable definitions (not applicable) |
| 12 | Dining chair (upholstered) | 450 × 509 × 902 | 12 | 1092 | 10/11 | Every part supported |
| 13 | Dining chair (slats, wood seat, turned legs) | 450 × 509 × 902 | 15 | 262 | 9/11 | No rigid parts interpenetrate, Every part supported |
| 14 | TV unit 1800 mm | 1800 × 418 × 450 | 31 | 186 | 11/11 | — |
| 15 | Kitchen base cabinet 600 mm | 600 × 620 × 850 | 25 | 150 | 11/11 | — |
| 16 | Kitchen wall cabinet 600 mm | 600 × 368 × 700 | 8 | 48 | 11/11 | — |

Checks per item: overall size; board thicknesses vs preset; boards fit a 2440 × 1220 sheet; no rigid parts
interpenetrate (> 1 mm in every axis); every part touches the floor or another part; material on every part (engine);
SketchUp: every designed part built, all parts closed solids, reusable definitions, material on every part, built size
= engine size (±1 mm).

Passed for all 16: every designed part built; every part a closed solid (`manifold?`); a material on every part;
built size equal to the engine size; hierarchy (item group → furniture component → sub-assemblies → parts, depth 2–4).
Repeated parts (legs, handles, shutters, drawer fronts, slats, cushions) share one definition.

Undo and in-place update: tested by the standard self-test (Studio flow — design a sofa, change width in place, one
Ctrl+Z restores it; plus undo/redo, import undo). Result of the re-run on this tooling: see the end of this document.
Only the sofa is exercised by that test; in-place update of the other 15 items is **not separately verified**.

## Defects (none hidden; numbered for fixing)
| # | Item(s) | Defect | Evidence | Recommended fix |
|---|---------|--------|----------|-----------------|
| D1 | Beds 04, 05, 06 | Bed base board (and storage base) is one piece larger than a 2440 × 1220 sheet | sheet-fit check | Split into 2 boards with a centre support batten; cutting list lists both |
| D2 | Wardrobe 07 | Back panel 1764 × ~1982 mm is larger than one sheet | sheet-fit check | Split back at the fixed shelf / centre rail, or 2 panels with a joining batten |
| D3 | Beds 04, 06 | Rails and panel headboard are hard-coded 25 mm, not the preset `rail_mm` (18 mm) | thickness check | Read thickness from the preset (or add a bed-rail preset value) |
| D4 | Wardrobe 07 | Hanging rod floats 2 mm from the sides; rod supports exist only in the hardware list | support check | Model the rod supports (or run the rod into the sides) |
| D5 | Chair 13 | Back slats float ~60 mm above the seat; no lower back rail | support check, perspective image | Add a lower back rail; slats run rail to rail |
| D6 | Chair 13 | Wood seat runs 22 mm into each back leg | interpenetration check | Notch the seat around the back legs (or stop the seat at the legs) |
| D7 | Chair 12 | Upholstered back pad has a 2 mm gap to the posts; no fixing modelled | support check, close-up | Seat the pad on a back rail or between the posts with zero gap |
| D8 | Table 10 | Aprons run 22 mm into the legs (tenon simplification, but overlapping geometry) | interpenetration check | Stop aprons at the leg faces; record mortise-and-tenon or bracket in the schedule only |
| D9 | Chair 13 | Turned legs look thin and wavy at review distance | perspective image | Thicker turning profile with a square top block where rails join |
| D10 | Bed 06 | Storage bed shows no storage mechanism or lid split; looks like a plain box | images | Visible lift-up lid line and gas-lift positions (hardware already in the schedule) |
| D11 | Beds 04–06 | Duvet is a flat slab; drape over the sides not visible | images | Rounded duvet with side drape (soft geometry) |
| D12 | Bed 05 | Curved headboard top edge visibly faceted | perspective image | More segments on the arc (face budget allows) |
| D13 | Bedside 08 | Hardware list says "Handle (knob, 180 mm)" — a knob has no 180 mm length | schedule | Knob entries without a length |

Not a defect: item 11 (round table) fails "reusable definitions" only because it has no repeated parts (top + pedestal).

## Category reviews
**Sofas and armchairs (01–03)** — Proportions, cushions, arms and legs read correctly in all views; all checks pass.
L-sofa corner seat cushion is shorter than the others (by design of the corner module, but visible). Limits: one
fabric per sofa (coarse material roles), no inner frame, webbing or springs modelled (BOQ estimate only), no piping or
tufting. **Ready for approval as LOD 2 prototypes, with these limits noted.**

**Beds (04–06)** — Sizes match Indian queen/king mattress standards; headboards, rails, slats/base and mattress read
correctly. Defects D1, D3, D10, D11, D12. **Not ready**: fix D1 and D3 (manufacturing) first; D10–D12 are visual.

**Wardrobes (07)** — Carcass, shutters, shelves, hanging section, handles, plinth/legs correct; close-up shows shutter
gaps and edge set-backs. Hinges, cam-locks and rod supports are schedule only (no geometry). Defects D2, D4.
**Not ready**: fix D2 and D4.

**Dressers and bedside tables (08, 09)** — Drawers, fronts, handles, plinth and open shelf read correctly; all checks
pass. Runners and cam-locks are schedule only. D13 (label). **Ready for approval, with D13 noted.**

**TV units (14)** — Wall-hung unit with drawers and an open centre bay; all checks pass; wall brackets in the schedule.
**Ready for approval.**

**Kitchen cabinets (15, 16)** — Base: carcass, 3 drawers, countertop overhang, recessed plinth; wall: shutter, handle,
hanger in schedule; all checks pass. No sink/hob cut-outs, no backsplash (not in scope of F0–F3).
**Ready for approval.**

**Dining tables (10, 11)** — Rectangular table with tapered legs and aprons; round pedestal table. Defect D8 (overlap).
**Round table ready; rectangular table needs D8.**

**Dining chairs (12, 13)** — Upholstered chair reads well apart from D7; slatted chair has D5, D6, D9.
**Not ready**: fix D5–D7, D9.

## Implemented vs missing
| Implemented (F0–F3) | Missing / not modelled |
|---------------------|-------------------------|
| 12 templates, 16 test variants, 7 styles, variations | Hinges, runners, cam-locks, rod supports, brackets as geometry (schedule only) |
| Spec with provenance (user > style > project > standard > design > assumed), India preset | Upholstery inner frame, webbing, springs, foam layers (estimate only) |
| Closed-solid parts, nested reusable components, one undo step, edit in place | Per-component materials (R1); one fabric per sofa |
| Panel-built casework from preset board thicknesses | Textures, UV mapping, grain direction (flat colours only) |
| Cutting list, hardware list, upholstery estimate, CSV export, fabrication vs estimate basis | Piping, tufting, channels, mouldings, profile sweeps (R3) |
| Finishes library (flat colours) and Studio UI with project units | Dimensioned views, exploded views, drawings (F6 / R3) |
| | Sheet-size splitting for oversized boards (D1, D2) |

## Recommendation
**Not ready for full approval.** Recommended decision:
- **Approve now** (LOD 2 prototypes, limits above): sofas and armchair (01–03), bedside and dresser (08, 09),
  TV unit (14), kitchen base and wall (15, 16), round dining table (11).
- **Fix first, then re-review**: beds (D1, D3; visual D10–D12), wardrobe (D2, D4), rectangular dining table (D8),
  dining chairs (D5–D7, D9). D13 is a one-line label fix.

The fixes touch the furniture engine, so they wait for your approval; nothing in R1–R7 or F4+ has been started.

## Standard self-test re-run (after adding the review tooling)
`tools\selftest_sketchup.ps1 -Runs 1`: **60/60 checks passed**, fresh launch, no Welcome screen, clean quit, engine
stopped. It includes `studio_update_in_place_and_undo` (sofa 2400 → 2600 mm in place, one Ctrl+Z restores 2400 mm),
`undo_redo`, `import_undo_one_step`, all 16 furniture builds and the furniture schedule.
