---
name: rishicad-service-workflow
description: Restaurant service-workflow analysis and drawings - guest, waiter, dirty-return, bar, staff, goods and garbage route families, D11 pass throughput, bridge queue and wash-up capacity, staffing ratios, conflict zones, route tables (VANA VP3-15, 15A) and the A-203 section pages (VP3-11B, 11J, 11K, 11L). Use when drawing or checking service routes, throughput and queueing numbers, staffing ratios, or the A-203 service sections and elevations.
---

# rishicad-service-workflow

## Section-sheet learnings (folded 18 Dec)
Full text: `references/LEARNINGS_sections_11A_11B.md`. VP3-11A is superseded by VP3-11C to 11P (use the sections-iso rules for the page set).
- Callouts 4 words or less; spec text to the assumption register; one notes column; horizontal dim chains; no earth hatch, no footings.
- Values: slab soffit 25'-0" AFFL hall; GRG +22'-0" at walls, +24'-0" at tree (datum +22'-6"/+24'-6"); cove 8'-0" to 10'-0"; hood underside 6'-6" AFFL; pods 7'-6" rim, 8'-0" crown above each pod floor.
- Anything not in R185 is ASSUMED and listed in the register. Units ft-in for levels; mm for members.
- Build the section cut with a dry run (no plot, about 1 min) before the 5-minute full build; check asserts first.
- Traps: shared kit values set before exec; re-read the file before Edit (other chats edit the same file); keep per-view notes off the key plan.

Full learnings: `references/LEARNINGS_service_sections_A203.md`.

## Owner rules
- "Make it clean and professional." Route clutter was the main complaint.
- One consistent route style: either all straight (octilinear) or all flowing. Never mixed (Chaikin-smoothed pieces beside sharp polylines were rejected).
- Each route family is one continuous line with branches: no parallel duplicate runs, no gaps at joints, no arrowheads at junctions.
- Technically correct, not just styled: real calculations (D11 throughput, bridge queue, wash-up), stated thresholds, pass/fail tests.
- Less write-up: about 5 notes per page; legend rows only for drawn symbols; key tables only.
- Split: VP3-15 = route plan; VP3-15A = key plan at 1:100 with W tags plus service-runs, guest/BOH-runs, D11, staffing, bridge and wash-up tables.
- Never decide owner items: bridge width and pod access; 99 vs 100 covers; guard rails at stair landings; D15 width.
- Sections: each on a separate page in portfolio look; 6'-0" human figures in every section, elevation and isometric; a one-row legend.

## Numbers (ASSUMED rates unless noted)
- Datum: foyer +/-0; hall +0'-6" (152 mm); walkway +1'-0"; decks +2'-0"; pods +1'-6" to +2'-6"; road -1'-6"; AFFL above hall floor.
- Owner R5 section values: roof soffit 25'-0" AFFL; GRG +22'-0" walls, +24'-0" tree; cove underside +8'-0"; pod canopy rim 7'-6", crown 8'-0"; pond 2'-0" deep (bed -0'-9", water +1'-3"); hood underside +6'-6".
- Covers 99 (VP3-05); owner minimum 100 OWNER OPEN.
- R185 key points (model mm): pass pick-up (22350,-5450); drop shelf (22300,-2900); D11 double door (22608,-8073); D21 slide (18025..18925,-7419); SS-1 (24349,-7738); SS-2 (34616,-17633); D03 entry (4357,-10711); D01 (2575,-3903); D05 (8539,-276); D02 (22742,-91); D04 (21714,-1263); garbage room (22700,-1100); host stand (6084,-13722); bar stools (12964,-12647) to (20559,-9399).
- ASSUMED: SS-3 (11400,-16550); BP bar pick-up (21300,-9500); D11 leaf rule (west out, east in); external stair stubs; collection point.
- Operating rates (ASSUMED): loaded walk 1.0 m/s; peak 60 covers/h; 4 courses; 3 plates per tray; double-acting leaf 12 passes/min; wash-up 1.5 plates per course, 16 plates or 25 glasses per rack; hood dishwasher 40 racks/h.
- Results: D11 22% busy at peak, 33% at 1.5x; bridge 36 ft long, 11 s crossing, 110 crossings/h, 34% busy, 2 s mean wait (threshold 30% flagged CHECK); wash-up 68%; longest food run 71 ft (W6); dirty return 79 ft; every run <= 85 ft (26 m).
- Staffing: waiters 1 : 16.5 covers (6 waiters); runners 1 : 3 waiters; bar 1 : 50 covers.
- Scales: VP3-15 1:60; 15A key 1:100; 11J 1:40; 11K and 11L 1:10; 11B elevations 1:50, X-X 1:75.

## Code map (VANA)
- `sheets_f.py` (own): `walk_grid()` (FLOOR minus pond, minus pod rings, minus FURN/EQPM/FIXT buffered 180, minus A-WALL/A-ARCH buffered 60; 250 mm grid). `Router.tree / raw / path` (Dijkstra; octilinear path). `Router.trunk(src, lists, toward, lead)` (spine plus branches; branches start where they leave the parent; points within 600 mm skipped). `_octi()`. `compute()` cached by `_data()` (about 2 min). `_draw_family`, `_arrow`, `_station`, `_conflict`, `_tag`. `s15()`, `s15a()`; SHEETS {"15","15A"}.
- `sheets_g3.py`: VP3-11J/11K/11L. `_source()` sets owner values on kit (sec_kit ROOF/SOFF, vana_parts ROOF/SOFF/RIBC/VAULT) then reads A203 read-only, splits head and body, replaces page code, notes, scale, 2.0 to 2.5 mm text. `_page()` exec's head and body with injected d, S, CODE, B, P; captures views by wrapping d.view; places J at 1:40 and K/L at 1:10; adds K.human figures (k = 50/view scale).
- `sheets_d.py` s11b helpers: section cut, level-marker tags (four candidates vs own obstacles built once), grid bubbles.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -u run.py 15 15A 11J 11K 11L 11B` (background). Check `import sheets_f` and `import sheets_g3` after any edit.

## Traps
- `sheetlib.own_obstacles` rebuilds per text (minutes per tag). Build once, then patch `K.own_obstacles = lambda d_, _o=_own: _o` and restore before finish. It excludes HATCH and ANNO/G- layers, so outline anything labels must avoid (arrowheads, key-plan blocks).
- QC measures bold serif (Garamond) wider than clear_spot: search with padded text ("  " + text + "  ") and draw the real text there (`_tag`).
- MIN_TXT silently enlarges 1.8 mm text while the placer still sizes at 1.8: pass 2.5 to every placer call.
- Shared Core Console temp can mix jobs: one VP3-15 PDF/DWG came back with another project's sheet (FWD-02J). After every build check the PDF text contains the sheet code; re-plot the saved DXF with pipeline.finish if needed.
- Core Console timeout (600 s) after the DXF is saved: DWG/PDF may be stale; re-run only the plot step.
- Linemerge trunk pieces split at junctions, so per-piece smoothing mixes straight and curved runs. Use spine-plus-branches with octilinear legs.
- Routes cut through curved walls because room union ignores wall linework: add A-WALL/A-ARCH lines buffered 60 to obstacles; keep 2'-4" doors open.
- Source exec: set kit values before exec; `__file__` must be provided; from sec_kit imports bind at exec time.
- sheetlib supports 1:100 and 1:75 natively; use 1:60 with the local configure wrapper and restore K.configure afterwards.
- The frame shifts left by TB_SHIFT 41 mm (page x = P-x + 41); keep text inside P-x of about 789.
- Zero-length A-EQPM and A-FURN lines in source cap QC at 9.6: accepted; they are not yours.

## Recipe
1. Read the brief and owner values; check numbers against the sources (covers VP3-05, areas VP3-01).
2. VP3-15: edit only constants (`GUEST_T`, waiter targets, STY/RGB, rates in s15a, station tuples, CONFLICTS, BOH_LABELS). To rebuild on a new plan: key points from a DXF probe; Router grid; trunk per family from ONE source each; draw; stations and triangles; own-obstacle cache once; 2.5 mm tags; tables; legend of drawn symbols; K.finish.
3. VP3-15A: key plan 1:100, tables through the band; compute throughput with stated thresholds.
4. A-203 sections: copy the sheets_g3 pattern; set owner values on the kit before exec; pick the largest scale fitting about 800 x 560 mm; figures at v.X((u, level)); add "FIGURES ARE 6'-0" TALL" note.
5. Build all in one background run; grep QC; check PDF text for sheet code; read preview crop; export JPGs; fix struck labels in one batch; rebuild once; report per sheet.
