---
name: rishicad-vana
description: VANA pure-veg fine-dining restaurant project (C-Scheme Jaipur, plan R185, Plan 3 sheet set VP3-01..VP3-15, sections A201-A205, VANA SketchUp model) - all fixed values, sheet list with status, owner decisions, OWNER OPEN items, file locations and the do-not-change list. Use for any VANA task before touching its sheets, model or portfolio.
---

# rishicad-vana

Project folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`. Plan source: `VANA_PLAN3_v3_CAD_R185.dxf` (read-only; built by make_r185.py from R184). Portfolio: `Videos\raw & rested\VANA_PORTFOLIO\`. Plan 3 SketchUp: `A:\SKETCHUP\projects\vana_plan3\`.

## Frozen (never change)
- Walls, doors, windows, levels, structure. R184 and R185 DXF read-only. Code failures needing a plan change are drawn as FAIL* with the cure in a table; the cure is not drawn.
- Covers reference: 99 (VP3-05). Owner minimum 100: OWNER OPEN.

## Owner-open items (one line each, never decide)
D15 width (1000 vs 2000 needed); bridge 3'-0" and gardener gate D17 2'-11" (vs 1000); pond barrier; pond depth (3'-3" on VP3-02/06 vs 2'-0" on VP3-14); step-free route to pods; 99 vs 100 covers; north arrow; hood height; pod headroom 7'-6" vs NBC Part 3 (authority); D11 trolley ramp and shared pass lobby (health authority); DALI scenes vs MCB-only control; fire pump feeder; combi oven and K14-K04 aisle 2'-9"; receiving aisle 2'-9".

## Owner values (source of truth)
- Pod map (final): P1->1, P6->2, P2->3, P3->4, P5->5, P4->6. Set by isometric; applied to plan, VP3 sheets and sections.
- Heights: slab soffit 25'-0" AFFL; GRG +22'-0" walls, +24'-0" tree; cove underside +8'-0", top +10'-0" (4'-6" W x 2'-0" D); pod canopy rim 7'-6", crown 8'-0" above pod floor; hood underside +6'-6"; pond 2'-0" deep (bed -0'-9", water +1'-3", coping 150 x 50 limestone, top +1'-6").
- Levels: foyer +/-0; hall, bar, WCs, BOH +0'-6"; walkway +1'-0"; P1/P2 +1'-6"; P3, bridge, decks +2'-0"; P4-P6 +2'-6"; road -1'-6".
- Brief and size: The brief started at 5,760 sq ft; the owner enlarged it; R185 governs.
- Table A (R185, computed in sheets.py from rooms.json, checked 18 Dec): envelope 8,365 sq ft (777.1 m2); gross BUA 7,823 (726.7 m2); net 7,492; walls + columns 331; open garden 542 (outside the curtain wall, not built-up). Covers 99 (owner minimum 100 is OWNER OPEN).
- Zones (sq ft, R185): dining hall 1,048; pods 680 (6 x about 113); bar, lounge, foyer and cloak 1,127; pond, island and bridge 1,013; guest WC 287; kitchen + BOH 1,536 (19.6% of gross, below the brief's 20-27% band: OWNER OPEN); walkway, decks and planting 1,800. Sum with walls and garden reconciles to gross and envelope. Full detail: `references/VANA_PLAN_DESIGN.md`.
- Materials: micro-concrete with PU throughout; bar engineered oak; decks and bridge FSC teak 140 x 21; pond bed pebble in resin; slip R12 BOH, R11 WCs, PTV 36 FOH.
- Palette: muted portfolio (sage/olive, bronze, sand, limestone, timber, water-grey, charcoal). No bright red, blue or purple fills. Plumbing colours are the only accents.
- Renumbering and naming: pods P1..P6 as above; doors D01 staff, D02 garbage, D03 only guest entry, D04 wash-up to garbage, D05 goods 5'-0" double, D07/D08/D16 stores, D11 pass lobby pair 2 x 2'-3" (west leaf OUT, east leaf IN), D12/D13 staff change, D15 garden exit, D20 guest WC, D21 3'-0" slider kitchen to bar.
- Fire: occupancy Group D-4; design load 176 (FOH 161 + BOH 15); interim hall cap 45 persons (166); assembly points AP-1 122, AP-2 54.

## Sheet list and status (R185 sheet set)
| Sheet | Content | Owner skill |
|---|---|---|
| VP3-01 | Area distribution, Table A, envelope bar | plans-area-zoning |
| VP3-02, 02A | Dimensions, doors, schedule; kitchen 1:35 | plans-area-zoning |
| VP3-03, 03A, 03B | Zoning, level zoning, FOH/BOH | plans-area-zoning |
| VP3-04, 04A | Adjacency bubbles; operational flows | plans-area-zoning |
| VP3-05, 05A | Furniture and seating; parts | furniture-flooring |
| VP3-06, 06A | Flooring and finish details | furniture-flooring |
| FWD-V01..V06 | Furniture working drawings (pod, booth, host, server) | furniture-flooring |
| VP3-07, 07A | RCP and ceiling details | rcp-lighting-electrical |
| VP3-08, 08A | Lighting and looping | rcp-lighting-electrical |
| VP3-09, 09B, 09A | DB looping, DB schedule, raceway | rcp-lighting-electrical |
| VP3-10, 10A | Plumbing and nahani detail | plumbing-water |
| VP3-11A..11P | Section pages (A-201, A-202, A-203, A-204 walk, A-205 iso) | sections-iso |
| VP3-12 | Fire and exit plan | fire-life-safety |
| VP3-13, 13A, 13B | HVAC, kitchen plan, equipment | hvac-kitchen |
| VP3-14, 14A | Pond plan and sections | plumbing-water |
| VP3-15, 15A | Service workflow and key plan | service-workflow |
Superseded (do not combine): VP3-05B, VP3-11A (set in combine.py SUPERSEDED). Note: VP3-11A is the level source for 05/07 values.

## Build and combine
- Python: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`. Build: `run.py <keys>` from plan3_sheets; keys from sheets.py, sheets_b..f, sheets_g1..g5.
- Combine: `combine.py` (set PDF, JPGs, portfolio PDF) then `combine_dwg.py` (one DWG, about 9 min; send per-sheet zips of 27 MB or less).
- Each build takes 1-10 min; one plot at a time; private TEMP dir per parallel build (max 2).

## SketchUp VANA model (`A:\SKETCHUP\projects\vana_plan3\`)
- Owner: vault = curved dense walnut fans; picture's warm mood first; single storey; bridge, boardwalk and ramp are step-free timber slopes over water; dark = cut only (concept v2 ribbed plaster vaults).
- Pipeline and lessons: see `references/LEARNINGS_sketchup_3d_model.md` (VANA SketchUp model learnings, the only VANA SketchUp source). Do not use the Hemmerle or landscape method for the VANA model except the general rules in `rishicad-sketchup-3d`.

## Portfolio
- A3 portfolio pipeline and Canva split: `rishicad-portfolio`. Section pages and drawing-page history: `rishicad-sections-iso`.

## Recipe for any VANA change
1. Check the frozen list and owner-open list; if the change touches a frozen item, stop and ask.
2. Find the sheet in the table above; edit only its owner skill's functions (shared files: exact edits).
3. Push the owner value to every sheet that carries it the same day (plan, sections, isometric, services, portfolio).
4. Rebuild only affected sheets; combine; check previews; report one line per sheet with QC and open items.

**Status 18 Dec 2026 (late):** the owner approved the whole R185 Plan 3 set ("everything goes") after round 6: 48 sheets, plans at 1:60, text 2.5 mm and up, no title column, solid casual_people figures. Locked: change a sheet only when the owner asks.
