# Gap analysis (Phase 2, 2026-11-09)

Benchmarks:
- Coohom's documented public API (see `coohom-benchmark/`);
- openPlan3D's documented model (MIT);
- the brief's capability list (A-G).

Status values: have (tested), partial, missing.

| Capability (brief) | Status | Evidence / gap |
|--------------------|--------|----------------|
| **A.** Floor plan from CAD / DXF | have | one-click DWG; profile inference (storeys, stair, rooms, blocks) |
| **A.** Floor plan from PDF / JPG / PNG / sketch | missing | needs a vectorisation pipeline (raster to walls). An AI vision model needs owner approval |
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
| **8.** Rule engine with IDs | missing | about 200 assertions across the test suites, not an ID'd rule catalogue |
| **9.** Natural-language commands | partial | rule-based instructions; free language needs a model (owner approval) |

## Highest-value gaps, in dependency order

1. **Validation rule engine (V1).** IDs, categories, severity and evidence. The existing checks (clashes, circulation, door swings, lux, solids, tags) are migrated into it. Everything else reports through it.
2. **Drawing engine (DR1).** Dimension chains and annotations as SketchUp entities (`Entities#add_dimension_linear`, `add_text`) on plan scenes; a title block. Then LayOut, through its Ruby API (`Layout::Document`), which is available in SketchUp 2026.
3. **Room-level BOQ (B1).** Areas per finish from the built faces, wastage factors, a rate table, CSV / XLSX output.
4. **Floor-plan interchange (I1).** Import and export of a documented JSON plan (walls, holes, rooms, pillars, beams), modelled on Coohom's public schema and openPlan3D's MIT model. This is the input route for PDF and image vectorisation later.
5. **MEP layouts (M1).** Switch and power points per room type, as plan symbols on tags.
6. Space planning, exterior architecture, styling: the professional programme P4-P8.
