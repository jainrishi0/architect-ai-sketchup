---
name: rishicad
description: Router and owner rules for the rishicad CAD drawing-set system (architecture and interior sheets, AutoCAD via cadkit, VANA / Aurelia / Amara / Kuch Bhi projects). Use first for any request to produce, fix, check or package a CAD drawing set, a portfolio, furniture working drawings or SketchUp model for this owner, to choose the right sub-skill, and to run the one-pass workflow with few tokens.
---

# rishicad - router and owner rules

Start here for any owner CAD set. Pick the sub-skill below, then follow its recipe.
Detail lives in each sub-skill's `references/` folder (the full learnings files). Read a reference only for the lines you need.

## Sub-skills (what to use for what)

| Need | Skill |
|---|---|
| Build, combine, crop, zip and send sheets; AutoCAD run rules; messaging | rishicad-sheet-pipeline |
| Area schedule, dimension chains, zoning, adjacency, flows | rishicad-plans-area-zoning |
| Fire, exit, travel distance, occupancy, extinguishers | rishicad-fire-life-safety |
| Furniture plan, clearances, flooring and finish details | rishicad-furniture-flooring |
| Furniture working drawings (joinery, gas springs, bracket stress) | rishicad-furniture-working-drawings |
| Reflected ceiling, lighting, lux, electrical, DB, raceway | rishicad-rcp-lighting-electrical |
| Plumbing colours, falls, traps, pond | rishicad-plumbing-water |
| HVAC (VRV, FCU, ducts), kitchen equipment | rishicad-hvac-kitchen |
| Section pages, sectional elevations, isometric | rishicad-sections-iso |
| Service route analysis, waiter/guest flow sheets | rishicad-service-workflow |
| Portfolio A3 and Canva split, JPG/PDF delivery | rishicad-portfolio |
| SketchUp / 3D model from owner plans and photos (general method) | rishicad-sketchup-3d |
| Hemmerle exhibition stall (v1-v15, 72 in aisles, render settings) | rishicad-hemmerle |
| Garden, pool, pond, fountain, waterfall sets (sections, levels, services, planting) | rishicad-landscape |
| Sun path, shadow study, climate, facade solar exposure, shading depths | rishicad-sunpath-climate |
| Architect AI repo: FurniMaker, cut-out, extension install, push rules | rishicad-architect-ai |
| VANA restaurant (all fixed values, sheet list, open items) | rishicad-vana |
| Aurelia garden and portfolio conventions | rishicad-aurelia |
| Amara presentation conventions | rishicad-amara |
| Kuch Bhi / 3BHK residential interiors and locked sheets | rishicad-residential-interiors |
| Low-level CAD engine (cadkit API, blocks, QC) | cad-drafting (existing skill; do not duplicate) |

## Owner rules (apply to every set)

1. Technically correct first. The reference look (Aurelia / owner PDFs) sets detail level; it never excuses skipped engineering. Every value and code check must be right.
2. Save tokens, work fast. One build per sheet. Edit only the sheets a change touches. No review rounds unless asked. Batch edits.
3. Heights (VANA values; confirm per project): slab soffit 25'-0" AFFL; GRG vault +22'-0" at walls, +24'-0" at tree; cove bulkhead 4'-6" x 2'-0", underside +8'-0"; pod canopy rim 7'-6", crown 8'-0" above pod floor, flagged "verify vs NBC Part 3 (authority)".
4. Pods: renumber to the isometric (P1->1, P6->2, P2->3, P3->4, P5->5, P4->6) everywhere.
5. Human figure: a 6'-0" owner figure in every section, elevation and isometric (solid-filled casual_people blocks).
6. One drawing per page. Legends list only symbols drawn on that page. At most about 5 one-line notes per page. No paragraphs, no commentary tables, no % charts.
7. Plans fill the page. Whole-site plans at 1:60 (1:50 does not fit A1 width of 811 mm). Text minimum 2.5 mm on the plot; legend swatches at least 8 x 5 mm; view titles 5 mm.
8. No title column, no sheet number, no revision block on sheets. Border only, layout centred (frame shifted TB_SHIFT = 41 mm). Portfolio pages show the inner drawing area only.
9. Units: ft-in in text (with mm or m in brackets where stated), mm for construction build-ups. Area written "SQ FT".
10. Walls: 230 mm external, 150 mm internal (115 fallback on tight plots). Keep walls, doors and windows fixed; never add pocket doors to fix a plan.
11. Every CAD item is a block (no loose rects or circles). Curves are true arcs, bulges or splines, never chords. DWG must stay editable (no image-as-hatch, no pictures in DWG).
12. Doors swing inward; the open leaf rests flat on a wall. Vastu check against the DWG north arrow (SIDCA: 32 deg ACW from plan-right).
13. Mark anything not in the source as ASSUMED. Mark owner decisions as OWNER OPEN, one line each. Never decide them.
14. Read-only sources: never edit the owner's DWG/PDF, the R185 plan, or another chat's folder. Build new files.
15. Change only what is asked. Lock finished sheets (copy to a FINAL_ folder, read-only). Never resend a locked sheet.
16. Report honestly: QC per sheet and audit result in one line; reviewer scores only from a fresh review; never claim 10/10 or code compliance that was not measured.
17. Clean plans: no tags, markers or section lines on plan sheets; black linework except windows (blue); owner plumbing colours are the only accents on services sheets.
18. Mobile/phone viewing: JPGs about 1600-2400 px; zip DWG per sheet to 27 MB or less (30 MB send limit).

## One-pass workflow

1. Constants block: one file holding the owner values, room list and areas (rooms.json or equivalent). Check against the owner's source (area sheet PDF text, never memory).
2. Sheet list from the sub-skills (area, dims, zoning, adjacency, flows, furniture, schedule, flooring, RCP, lighting, electrical, raceway, schedules, plumbing, sections one per page, isometric, fire/exit, HVAC, kitchen, pond, service workflow, furniture working drawings).
3. Build every sheet with sheetlib (border only, MIN_TXT 2.5, figures, 1:60 wrapper). Builds run one at a time per shared Core Console (or private TEMP per build, max 2 in parallel).
4. Combine: combine.py (set PDF, JPGs, portfolio crop) and combine_dwg.py (one DWG, renamed dimstyles, layers, blocks). Re-run combine after any late build.
5. Check: read each QC JSON (score and issues), look at each plotted preview and crop. QC is necessary, not sufficient.
6. Send batches for page-by-page approval. Owner says OK or fix per page; fix only the named items.

## Token-saving rules

- One build per sheet; edit-not-rebuild; full rebuild only when shared code (frame, figures, min text) changes.
- Use ctx_execute or grep-style filters for long logs; read only QC lines and errors.
- Never run two AutoCAD plots at once against the same temp files.
- Parallel chats: each edits only its own functions, with exact unique string replacements (assert count == 1), re-reading before each edit. Never rewrite a shared file.

## Messaging

Address other chats by exact ListAgents name "Title [ref]". local_ ids fail from the session. A session holding messages for approval never acts on them.
