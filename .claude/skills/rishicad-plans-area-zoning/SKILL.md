---
name: rishicad-plans-area-zoning
description: Area schedule, dimension chains, zoning plan, level diagram, FOH/BOH separation, adjacency matrix checks and operational flow plans for owner restaurant or interior plans (VANA VP3-01, 02, 02A, 03, 03A, 03B, 04, 04A). Use when producing or checking area tables (SQ FT and m2 rounding), dimension sheets, zoning colours, levels, adjacency pass/partly/fail, or guest/waiter/dirty flow drawings.
---

# rishicad-plans-area-zoning

Full learnings: `references/LEARNINGS_zoning_adjacency.md` (zoning, adjacency, flows, walk section). Area and dimension traps are also in `../rishicad-fire-life-safety/references/LEARNINGS_fire_area_dims.md` (VP3-01/02 section).

## Owner rules
- Palette: muted portfolio palette. No bright red, blue or purple fills. Guests bronze, sand, limestone; pods deeper bronze; pond and WC water-grey; BOH timber; service soft charcoal; staff olive. Code: `_S03_ZONES` in sheets_b.py.
- Less write-up: at most 4-5 one-line notes per page; one legend per page showing only drawn symbols.
- Marked deletions are final: VP3-03A privacy gradient removed; floor-levels table = FFL + space only; VP3-04 bubble plan only plus checks and key; VP3-04A 1:30 bridge-lanes view deleted.
- Flows must show: guests to P4-P6 over the timber bridge ramp; waiters food-out and dirty-return over the bridge in both directions. Flows sit on the furnished grey underlay (furniture, planting, pond, bridge), never bare walls.
- Technically correct: every value, calc and code check re-checked against VP3-01 (area), VP3-05 (covers), VP3-14 (pond), VP3-02 (doors), VP3-07 (ceilings).
- OWNER OPEN (show, never decide): D15 width; D11 trolley ramp and shared pass lobby (health authority); step-free entry, pod route, accessible WC route; bridge width 3'-0" plus pond barrier; 99 vs 100 covers; pod headroom.

## Area values (VANA R185)
- 31 rooms, built-up 7,823 SQ FT = 726.7 m2 (7,822.54 sq ft x 0.092903; verified in sheets.py Table A from rooms.json).

## Area and dimension rules (VP3-01, VP3-02; learnings folded 18 Dec)
Full text: `references/LEARNINGS_area_dims_01_02.md`.
- Units ft-in; areas SQ FT plus m2. Everything is a block. Anything not in the DXF is marked ASSUMED ("A").
- Walls, doors, windows, levels stay exactly as R185 (NOTHING MOVED). Sheet chats never edit rooms.py, make_r185.py, sheetlib.py or R185 DXF.
- Totals (rooms.json): gross 7,822.54, floor 7,491.82, walls + columns 330.72, garden 542.24, envelope 8,364.78, slivers 0.56. Asserted: rooms + slivers = floor; floor + walls = gross; gross + garden = envelope.
- Headline split: enclosed rooms 4,678 (29 rooms); water + landscape 2,813 (pond 1,013 + walkway/decks/planting 1,800); walls + columns 331; gross 7,823; garden 542; envelope 8,365.
- One cover basis only: 99 (pods 46, hall 37, bar 12, walkway 4). Never mix 99 and 100.
- Sizes = polygon bounding box (W x D >= area). Clear face-to-face sizes belong in dimension strings only. Guard asserts this in s02.
- One W-E chain tied to grid A 5640, B 12005, C 21631, D 28751, E 39707 (mm); overall 131'-9". Keep only one overall. N-S overall 68'-8" (R184 note 68'-4": confirm).
- Doors: 24 R185 door blocks, tags D01-D25, D09 unused. 17 from R185 text, 7 proposed (A): D17-D19, D22-D25. D08 cold-room opening 698 (2'-3"); panel 1515.
- Percentages `%.1f%%`; rows rounded, totals from unrounded values (say so in the note).
- OWNER OPEN, shown never decided: D15 width, 99 vs 100 covers, BOH 19.6% vs brief 20-27%, pond edge barrier, step-free pod route, bridge/gate width, bar low section, pod headroom, north arrow, hood height.
- Traps: `level or HALL` treats 0 as falsy (use explicit None); own_obstacles rebuilds per text (snapshot the tree, restore after); cross-chat shared files: re-read before Edit and grep-verify after; ft-in rounding can differ from overall by 1 inch (note it).
- Reviewer punishments: W x D smaller than area; door count not matching tags; three overalls; unexplained bare numbers; owner items stated as decided; colour off palette.
- Pod 113 SQ FT each (zone 6 x 113 = 678); pond 1,013; kitchen plus stores (B1 + B2) 1,013.
- BOH = B1 + B2 + S1 + T1 = 1,536 measured (room rows round to 1,537; say so in a note).
- Dining (F2 + F3) 2,284-2,286. Covers 99 (VP3-05): 23.1 SQ FT = 2.14 m2 per cover against NBC 1.80 m2/person (owner target 100 is OWNER OPEN).
- Rounding: room SQ FT rounded as VP3-01; zone and category SQ FT = sum of rows shown; m2 and % converted per row (sums within +/- 0.1). Do not use largest-remainder rounding (reviewers rejected it).

## Levels (datum +/-0 = foyer FFL; AFFL = above hall floor +0'-6")
- Road -1'-6"; foyer +/-0; hall, bar, WCs and BOH +0'-6"; walkway +1'-0"; P1, P2 +1'-6"; P3, bridge, decks +2'-0"; P4, P5, P6 +2'-6".
- Pond: water +1'-3", bed -0'-9" (2'-0" deep), coping +1'-6".
- Riser: 6" (152 mm) exceeds NBC 2016 Part 4 assembly-stair limit of 150 mm: set 150 mm when levels are fixed.
- Section values per owner 18-Dec: roof soffit 25'-0" AFFL; GRG vault +22'-0" at walls, +24'-0" at tree; cove underside +8'-0", top +10'-0"; hood underside +6'-6".

## Doors and measured distances (R185 tags)
- D03 is the only guest entry. D15 garden exit (1000 against 2000 needed; OWNER OPEN). D11 pass lobby to walkway, 2 x 2'-3" pair: west leaf OUT (food), east leaf IN (dirty).
- D21 3'-0" slider kitchen to bar; D20 guest WC; D01 staff; D05 goods 5'-0" double; D02 garbage; D04 wash-up to garbage; D07, D08, D16 stores; D12, D13 staff change.
- Distances: D11 to hall 19'-5"; D11 to bar 2'-11"; D11 to D20 18'-0"; garbage to nearest guest floor 17'-11"; D02 to D03 69'-8"; D05 to kitchen 18'-10"; D01 to D03 28'-8". Farthest pod from D11 = P4 at 54'-11" straight line, 3 risers.

## Adjacency
- 17 spaces, 136 pairs, 44 with a criterion: result 38 met, 6 partly, 0 not met.
- Avoid-pair rule: 10'-0" or more apart = met; shared wall under 300 mm = partly. Desirable via one space = met.
- Checks table must list every "partly" pair (a reviewer caught missing ones).

## Pod numbering (VANA)
- P1->1, P6->2, P2->3, P3->4, P5->5, P4->6. Renumber on whole tokens with a two-step mapping (temp names first), not regex (P1 matches inside P10).

## Code map (VANA)
- Folder `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- `sheets_b.py` (shared): `_S03_ZONES`, `_S03_CATS`, `_S03_CONTROL`, `_S04_SPACES`, `_S04_LINKS`, `_S04_CRIT`, `_S04_FLOWS`, `_S04_POD_ROUTE`, `_S04_OPEN`; helpers `_s03_areas`, `_s03_table`, `_s03_doors`, `_s04_far`, `_s03_sheet60`, `_s03_titles`. Sheets `s03`, `s03a`, `s03b`, `s04`, `s04b`. Keys 03, 03A, 03B, 04, 04A.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 03 03A 03B 04 04A` (background, 2-4 min per sheet).
- `sheets_g4.py`: A-204 walk section as s11m (N-N' 1:40) and s11n (W-W' 1:60). Exec the A204 source text with owner values patched; never import it.
- Area and dims sheets: `sheets.py` s01 (zones, Table A), `sheets_b.py` s02 (chains, door schedule in 3 columns) and s02a (kitchen at 1:35).

## One-pass recipe
1. Freeze plan DXF, rooms JSON and owner values in one constants block.
2. Sheet 03 zoning: zone fills from `_S03_ZONES`, dashed zone edges, labels via clear_spot; band = zone schedule with swatches.
3. Sheet 03A levels: level fills, K.tag level labels; band = level diagram plus floor-levels table.
4. Sheet 03B FOH/BOH: guest and BOH fills, timber boundary, door tags; band = doors table plus legend.
5. Sheet 04 bubbles: grey structural base, ring bubbles (outer 26% filled), link lines; band = checks table plus key.
6. Sheet 04A flows: furnished grey underlay, `_S04_FLOWS` polylines with mid-arrows, 2A rule table, pod table, D11 1:20 detail, flow key, OWNER OPEN list.
7. One build, grep QC, check previews, export JPGs. Report one line per sheet with scale and QC.
