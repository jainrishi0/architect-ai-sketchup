# Hand-over: the CI-001 side session (planner, drawings, roofs, drainage, site)

Written 2026-11-14 when the owner consolidated the work into the main chat. The full history is in
[CI001_PHASE2.md](CI001_PHASE2.md) milestones 5-20; this note is the short version: what exists, what is still open,
where the evidence is.

## What was built (all pushed to main)

| Area | Code | Tests | Commits (latest) |
|---|---|---|---|
| Planner (rule-based floor plans from a brief, 1-4 BHK, G+1 duplex, floor plate round a core, narrow plot) | `engine/architect_engine/planner.py`, `floorplate.py`, `plan_quality.py` | `tests/test_planner.py`, `test_floorplate.py` | c332c21, the 3-options commit |
| Elevations and section sheet | `elevations.py` (down pipes and barrel roofs drawn) | `test_elevations.Elevations` | a89586e |
| PDF of the sheets (headless Chrome/Edge, A3) | `pdf_export.py` | `test_elevations.PdfExport` | |
| Spiral stair; riser count chosen for a comfortable 2R+G | `stairs.py` | `test_elevations.SpiralStair`, `test_ai7` | 8d1929b |
| Sloped and curved roofs (gable, hip, barrel) | `roofs.py` | `test_elevations.SlopedRoof` | a89586e |
| Roof drainage (scuppers or gutters, down pipes, two-way screed) | `drainage.py`, `cad_house._screed` and its drainage block | `test_elevations.RoofDrainage` | a89586e |
| Construction details, two A3 sheets D-01/D-02 (D1-D6) | `details.py` (`detail_sheets`) | `test_elevations.ConstructionDetails` | be6fed8 |
| Site (boundary, gates, drive, steps, lawn, site plan sheet) | `site.py`, `cad_house` site block, `plan_edit.op_site` | `test_elevations.Site` | aa2408d |
| Planner plans build every room in the model | `cad_house._union_loops` | `test_planner.BuildsEveryRoom` | c332c21 |
| Up to three options for the owner | `planner._pick`, `_differs`, carpet term in `_cost` | `test_planner.ThreeOptions` | the 3-options commit |

## Scores (independent reviewer agents; none is 10/10)

- Plans: flats 8-8.75/10, duplex 7.5/10 (CI001_SCORES.md has the phase-3 rule scores).
- Construction details: 9.1/10.
- Drainage: 8/10. The round-3 fixes are not re-scored.
- Barrel roof: 7.5/10. Not re-scored after its edge beams, sloped lips and degree refusal.
- Site: 7.5/10. Not re-scored after round 3.
- Three options: the reviewer read the code only; its findings are fixed, and no plan-quality score was given.

## Open findings, with numbers

1. **Narrow-plot 2BHK, 30 x 80 ft:**
   - circulation is 18.3 % against the 18 % gate (the plan inside 1 m side margins needs the 1.05 m side passage);
   - parking fails: a 5 m car needs about 5.6 m inside the gate, and the 3 m front setback cannot give it (it needs a porch or a stilt);
   - ground coverage is 60 %.
2. **Options:**
   - the 1400 sqft 2BHK's three options are variants of one arrangement ("bands"), as its options_note says;
   - the G+1 3BHK with a lift gets 2 options; the deep, wing and wings arrangements find no plan meeting the hard rules for these briefs.
3. **Drainage:** no rainwater heads or swan-necks (visual only), no drainage of lower-storey terraces, and rainfall intensity is fixed (about 100 mm/h, 40 m2 a pipe; an assumption).
4. **Barrel roof:** it is built over the flat top slab (a void between); no ties are modelled (the structural engineer's); the BOM has no lips or end walls.
5. **Site:**
   - the entrance is chosen by wall, not by room;
   - there are no foundations, retaining walls, entrance ramp (`ramps.py` exists) or services (septic, sump, rainwater pit);
   - the elevations plan drainage on the plan rectangle, so an L-shaped top storey would draw different pipes from the model.
6. **Planner:**
   - room scaling for tight plots goes at most to 80 %, with a 1.24 squeeze factor, tuned on the 30 x 80 ft case only;
   - `OUTSIDE = 225` was measured from cad_house's footprint. If cad_house's wall build changes, re-measure it.
7. **The SketchUp flow checks** written for old-solver plans (ai4_plan_edit_preview, ai4_plan_versions, ai4_duplex_other_option, ai7_partition_*, ai7_floor_pictures) need rewriting for planner plans. The main session owns those and the server.py "ai plan" switch.
8. **Roadmap items not started:**
   - CI-013 premium visuals;
   - DWG export;
   - curved, floating and cantilevered stairs;
   - villa benchmarks;
   - RAM/VRAM measurement;
   - SketchUp models of the planner's plans, checked in SketchUp itself; only the engine build was checked.

## Evidence and scratch

- Generated sheets (not in Git): `tmp/ci001_plans/`. That holds:
  - plans per brief and arrangement (`plan.svg` and `plan_data.txt`);
  - the duplex sheets: `details_1.svg`, `details_2.svg`, `details.pdf`, `elev_barrel.svg`;
  - `site.svg`.
- Session scratch (not in Git; may be cleared by the OS): `C:\Users\RISHIJ~1\AppData\Local\Temp\claude\89e6b751e6f2b01b\e0381a94-d193-4691-a89a-24e6eb8736e3\scratchpad\`. It has `regen.py` (regenerates the plan dumps for the reviewers), `regen_details.py` (the detail sheets) and the `patch_*.py` scripts applied during the work.
- Room-closing evidence (the roadmap session's): `...\b5f3d085-4d79-4d79-8259-964008f9930e\scratchpad\bench2\3bhk_apartment\plans\`.
- Shared notes: `C:\Users\RISHI JAIN\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_c95a357d-1954-400b-bfc0-d7615c6127fe\planner-session-status.md`.

## Half-done

Every change of this session is committed and pushed, but the **full engine suite had not finished** when the 3-options change was committed: the owner closed the session first. Last results: the full suite was 396 OK on c332c21, before the options change; `test_planner.ThreeOptions` passed, and so did the planner tests (12 OK) with the first version of `_pick`. The review fixes (mirror check, main rooms, oversize penalty, titles, one-arrangement note) passed `ThreeOptions` but were not run against the rest of the suite. The main chat re-runs it.
