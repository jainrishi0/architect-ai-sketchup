# Gap analysis (Phase 2, 2026-11-09)

Benchmarks:
- Coohom's documented public API (see `coohom-benchmark/`);
- openPlan3D's documented model (MIT);
- the brief's capability list (A-G).

Status values: have (tested), partial, missing.

| Capability (brief) | Status | Evidence / gap |
|--------------------|--------|----------------|
| **A.** Floor plan from CAD / DXF | have | one-click DWG; profile inference (storeys, stair, rooms, blocks) |
| **A.** Floor plan from PDF / JPG / PNG / sketch | v1 (2026-12-10): PNG / JPEG, straight strokes | `cad_from_image`: horizontal and vertical walls and lines to an editable DXF, local, no AI; arcs, text, hatching and diagonals are boxed, not read; PDF and hand sketches still open. Spec: specs/001-image-to-cad |
| **A.** Written requirements | partial | plain-language edits (fixed phrasing); no programme-to-plan |
| **A.** User correction before build | partial | Analyse (room table, design spec) before Build; no wall-level correction UI |
| **B.** Walls, junctions, openings, frames | have | walls per element, columns at junctions, 14 opening families |
| **B.** Roofs other than flat / parapet | missing | pitched roofs |
| **B.** Niches, cladding, mouldings | partial | cornice, skirting, architrave, slatted panel; no niches or stone / wood cladding |
| **C.** Interiors by room type | partial | furniture from plan blocks plus decor; no auto space-planning for whole houses, no commercial interiors |
| **C.** Styles as rules | partial | 7 concepts mapped to materials and construction (`styles.py`); not geometry or proportion systems |
| **D.** Parametric furniture with parts | have | generators build real part trees with schedules |
| **D.** Exploded views, furniture drawings | missing | |
| **E.** Joinery intelligence | partial | carcass, shutters, drawers, back, shelves, edge band, hinges, runners; no fastener layout or material-specific rules (MDF, HDF, particle board) |
| **F.** Drawings with dimensions and annotations | missing | scenes exist without dimension or annotation entities and without LayOut |
| **F.** Electrical, plumbing, HVAC | missing | Coohom produces switch and power circuit plans (enums 6, 7) |
| **G.** BOQ room-level, paint / tile / wastage / cost | partial | model-part BOQ and furniture cut list; no area take-off per finish, wastage or cost |
| **4.** Renderers | partial | Blender Cycles (own); D5 readiness check; others not installed |
| **8.** Rule engine with IDs | have | 27 rules with IDs, categories, severity, evidence and fix (`validation.py`); shown in the Check tab |
| **9.** Natural-language commands | partial | rule-based instructions; free language needs a model (owner approval) |

## Highest-value gaps, in dependency order

1. **Validation rule engine (V1).** IDs, categories, severity and evidence. The existing checks (clashes, circulation, door swings, lux, solids, tags) are migrated into it. Everything else reports through it.
2. **Drawing engine (DR1).** Dimension chains and annotations as SketchUp entities (`Entities#add_dimension_linear`, `add_text`) on plan scenes; a title block. Then LayOut, through its Ruby API (`Layout::Document`), which is available in SketchUp 2026.
3. **Room-level BOQ (B1).** Areas per finish from the built faces, wastage factors, a rate table, CSV / XLSX output.
4. **Floor-plan interchange (I1).** Import and export of a documented JSON plan (walls, holes, rooms, pillars, beams), modelled on Coohom's public schema and openPlan3D's MIT model. This is the input route for PDF and image vectorisation later.
5. **MEP layouts (M1).** Switch and power points per room type, as plan symbols on tags.
6. Space planning, exterior architecture, styling: the professional programme P4-P8.

## Against Coohom's public workflow and API (2026-11-09)

Sources: Coohom's public product pages and its public API reference (60 pages, 48 endpoints, extracted as facts by
`tools/coohom_reference.py` into `coohom-benchmark/API_REFERENCE.md`). No Coohom code, assets or private APIs were used.

Coohom's workflow is: floor plan (draw, upload or template), AI layout, furnish from a model catalogue, render,
then construction drawings and a bill of materials. The panel now follows the same order as numbered steps:
1 Floor plan, 2 Design, 3 Catalog, 4 Furnish, 5 Materials, 6 Check, 7 Drawings, 8 Quantities, 9 Render.
The CAD Import tab was folded into Floor plan; Check is new.

| Coohom module (public API group) | Ours | Status / what is missing |
|----------------------------------|------|--------------------------|
| Floor Plan import (Plan / Room / Wall / Hole / Pillar / Flue / Beam) | `coohom_plan.py`, Floor plan tab "Save Coohom floor plan" | **have, partial.** Export of every built house, and the whole house built *from* a Coohom plan (Floor plan tab, "Build house from Coohom plan"); round trip tested on the test house and checked on the owner's house. Missing: curved walls (ARC / Bézier, listed and not built), flues and beams |
| Enterprise floor-plan library (search / add / edit) | none | **missing.** A local plan library (saved plans, search by area / rooms) |
| AI layout | `_room_kinds`, plan furniture, decor | **partial.** No whole-room space planning from scratch (programme P4) |
| Product catalogue (categories, tags, brands, prices, favourites, replaceable materials) | Furniture Studio generators, 74 materials | **partial.** No tags, brands, favourites, prices or currency on items; no "replaceable materials" list per item |
| Kitchen and closet customisation | `_kitchen_fit_out`, casework | **partial.** Kitchen only on plan blocks; no wardrobe / closet planner |
| Rendering (list, delete) | Blender Cycles, 4K viewport export | **have** (local). No render gallery listing past renders in the panel |
| Construction drawings (17 types, async) | drawing scenes, RCP, presentation package | **partial.** Have: plan, elevations (views), RCP. Missing: dimensioned wall layout (1), ceiling and lighting dimensions (4, 5), switch and power circuit plans (6, 7), cabinet and wardrobe drawings (14-16), CAD (DWG) floor-plan output (20) |
| Bill of materials (furniture + finishes + total) | BOQ (parts), furniture schedule | **partial.** Missing: finishes area take-off per room, wastage, rates and a total |
| 360 tours, real-time viewer (KooViewer) | none | **missing.** Out of scope for a SketchUp extension; panorama renders from Cycles would be the route |
| Projects (list, copy, rename, delete), SSO, roles, dashboard statistics | SketchUp files, version history | **n/a.** These are Coohom's cloud account features |
| Check / QA | Check tab, 27 rules | **ours only.** Coohom's public API documents no rule engine |
