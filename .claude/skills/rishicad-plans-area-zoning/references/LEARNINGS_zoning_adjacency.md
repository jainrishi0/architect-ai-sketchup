# Learnings: zoning, adjacency + flows, walk section (VP3-03 / 03A / 03B / 04 / 04A / 11M / 11N)

Chat: "VP3-03/04" (17-18 Dec 2026). Facts only.

## 1. Owner rules and preferences
- Palette: muted portfolio palette (owner 17-Dec, after "ZONING PLAN LOOK OFF"). No bright red, blue or purple fills. Owner approved it with "Looks right".
  - Guests: bronze, sand and limestone. Pods: deeper bronze. Pond and WC: water-grey.
  - BOH: timber. Service: soft charcoal. Staff: olive.
  - Code: `_S03_ZONES` in sheets_b.py.
- "Remove unnecessary write-ups, I want less write-up, legends only few important things."
  - At most 4-5 one-line notes per page.
  - One legend per page, showing only symbols that are drawn on it.
  - No explanatory paragraphs.
- "Divide both drawing on 2 separate pages with proper detailing": one main drawing per page; the second page is the same code + A/B.
- "Fix legends of every page and enlarge layout, remove unnecessary legend": drop commentary tables, % charts and duplicate summaries.
- "Enlarge plans more as well as legends and all ... in print I can't read it" (R6):
  - Text 2.5 mm minimum; legend swatches at least 8 x 5 mm.
  - Whole-site plans at 1:60. The title column is gone.
- Marked deletions on VP3-03:
  - "In 3rd image delete the plan". This was then corrected to: move FOH/BOH doors to its own sheet (VP3-03B), not delete.
- Marked deletions on VP3-03A: "delete this and make the chart shorter and smaller and enlarge plan".
  - Privacy gradient removed; floor-levels table = FFL + space only, one line each.
- Marked deletions on VP3-04 ("remove these"): adjacency matrix, schematic diagram, and the notes in the title column. Bubble plan only, plus checks + key.
- Marked deletions on VP3-04A ("delete this"): the 1:30 bridge-lanes view.
- Owner: "missing guest workflow via bridge" and "waiters can also go through the bridge ramp". Flows must show:
  - guests to P4-P6 over the timber bridge ramp;
  - waiters food-out + dirty-return over the bridge, in both directions.
- Owner: "this look incomplete or unprofessional". The flows plan needs the furnished R185 underlay (furniture, planting, pond, bridge) in grey, not bare walls.
- "Technically correct also, not just Aurelia method." Every value, calc and code check must be right.
- Work lean: batch edits, one build per round, short reports.
- Never decide owner items. Show them as OWNER OPEN, one line each:
  - D15 width;
  - D11 trolley ramp + shared pass lobby (health authority);
  - step-free entry, pod route and accessible-WC route;
  - bridge width 3'-0" + pond barrier;
  - 99 vs 100 covers;
  - pod headroom.
- Pod numbering is the R185 tags, POD 1..6 (rooms.json renumbered 17-Dec 17:14). Map, once: P1->1, P6->2, P2->3, P3->4, P5->5, P4->6.

## 2. Values and standards
- Areas: R185 rooms.json, 31 rooms. Built-up 7,823 SQ FT = 726.8 M2.
  - Pod 113 each; pod zone 6 x 113 = 678.
  - Pond 1,013. Kitchen + stores (B1 + B2) 1,013.
  - BOH = B1 + B2 + S1 + T1, measured 1,536 (the room rows round to 1,537; say so in a note).
  - Dining (F2 + F3) 2,284-2,286. Per cover: 99 covers, 23.1 SQ FT = 2.14 M2, against NBC 1.80 M2/p.
- Rounding:
  - Room SQ FT is rounded as VP3-01.
  - Zone and category SQ FT = sum of the room rows shown.
  - M2 and % are converted per row (sums within +/- 0.1).
  - The earlier largest-remainder method was rejected by the reviewers (113 shown as 10.6 and 10.5 m2).
- Levels (datum +/-0 = foyer FFL; AFFL = above the hall floor +0'-6"):
  - road -1'-6"; foyer +/-0;
  - hall, bar, WCs and BOH +0'-6"; walkway +1'-0";
  - P1, P2 +1'-6"; P3, bridge, decks +2'-0"; P4, P5, P6 +2'-6";
  - pond water +1'-3", bed -0'-9" (2'-0" deep), coping +1'-6" (VP3-14).
  - Riser 6" = 152 mm is over the NBC 2016 Part 4 assembly-stair limit of 150 mm: set 150 mm when the levels are fixed.
- Section values (owner 18-Dec):
  - Roof soffit 25'-0" AFFL.
  - GRG vault +22'-0" AFFL at the walls, +24'-0" at the tree.
  - Cove bulkhead underside +8'-0", top +10'-0".
  - Pod canopy rim 7'-6", crown 8'-0" above the pod floor. Note: "verify 7'-6" clear vs NBC Part 3".
  - Hood underside +6'-6".
- Doors (R185 tags):
  - D03 is the only guest entry. D15 is the garden exit; NBC assembly exit >= 6'-7" (2000 mm) is OWNER OPEN.
  - D11 is the pass lobby -> walkway pair of leaves, 2 x 2'-3" (from the R185 blocks). Rule 2A: west leaf OUT (food), east leaf IN (dirty).
  - D21 is a 3'-0" slider, kitchen -> bar. D20 is the guest WC.
  - D01 staff, D05 goods 5'-0" double, D02 garbage, D04 wash-up -> garbage.
  - D07, D08, D16 are stores off the corridor; D12, D13 staff change.
- Measured distances:
  - D11 -> hall 19'-5"; D11 -> bar 2'-11"; D11 -> D20 18'-0".
  - Garbage -> nearest guest floor 17'-11"; D02 -> D03 69'-8"; D05 -> kitchen 18'-10"; D01 -> D03 28'-8".
  - Farthest pod from D11 = P4, 54'-11" straight line (not P3), 3 risers.
- Adjacency matrix (17 spaces, 136 pairs, 44 with a criterion): 38 met, 6 partly, 0 not met.
  - Avoid-pair rule: >= 10'-0" apart = met; shared wall < 300 = partly.
  - Desirable via one space = met.
- Scales:
  - R6: whole-site plans 1:60 (50 does not fit: 830 mm wide).
  - Sections: N-N' 1:40, W-W' 1:60. D11 detail 1:20.

## 3. Code map
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 03 03A 03B 04 04A 11M 11N`. Run it in the background; about 2-4 min per sheet.
- sheets_b.py (shared with other chats; my functions only):
  - Data:
    - `_S03_ZONES` (10 zones: key, label, full label, tint, category, rooms). `_S03_CATS`, `_S03_ZONE_OF`, `LEVELS` (shared with sheets_d), `LEVEL_RGB`, `_PODS`.
    - `_S03_CONTROL` (door, offset, from>to, role). `_S04_SPACES` (17 bubbles at real positions). `_S04_LINKS` (R185 doors/openings). `_S04_CRIT` (2 required, 1 desirable, -1 avoid).
    - `_S04_FLOWS` (8 flows: name, rgb, linetype, runs, text; the bridge runs for guests, waiters out + dirty return). `_S04_POD_ROUTE`, `_S04_OPEN` (7 owner-open lines).
  - Helpers:
    - `_s03_areas`, `_s03_sum`, `_s03_row`, `_s03_table` (bold rows, returns bottom + row tops), `_s03_swatch`.
    - `_s03_doors()` (tag -> door centre; D11 = pair midpoint). `_s04_far()` (farthest pod from D11). `_s04_status`, `_s04_link`, `_s04_arrow`, `_s04_data()`, `_s04_open()`.
    - `_s03_sheet60()` (K.sheet with 1:60 config: S, X0, Y0 = 60, 394, -33417). `_s03_titles()` (title P(25,168), scalebar (300,170), north (712,120)).
  - Sheets:
    - `s03` = VP3-03: zoning plan + zone schedule/legend.
    - `s03a` = VP3-03A: level zoning + level diagram + floor-levels table.
    - `s03b` = VP3-03B: FOH/BOH separation + control doors table.
    - `s04` = VP3-04: bubble plan + adjacency checks + bubble key.
    - `s04b` = VP3-04A: operational flows on the furnished plan + 2A rule + pod service + D11 1:20 + flow key + owner open.
    - `_s04_prev` (old combined sheet) is kept for reference.
  - `SHEETS` keys: 03, 03A, 03B, 04, 04A.
- sheets_g4.py (mine): A-204 walk section as `s11m` (N-N') and `s11n` (W-W').
  - It reads `plan3_sections_R185/A204_walk_R185.py` as TEXT: it slices from "# ---- chainage" to "section_N(150, 635)", applies exact string replacements, and execs the result in a namespace with this sheet's `d`.
  - Owner values are patched in: sec_kit.ROOF, vana_parts.ROOF, VAULT, CAB_LIP, CAB_DOME.
  - `d._t` is wrapped to enforce MIN_TXT.
  - Placement: pass px + SL.X0 / SL.S, py + SL.Y0 / SL.S. Figures: `SL.human(d, *v.X((u, z)), k=sheetS / viewS)`.
- sheetlib.py (the coordinator's; do not edit):
  - `sheet()`, `finish()` (QC + AutoCAD audit + DWG + PDF + crops), `Mini` (key plans), `base_block`, `clear_spot`, `tag`, `obstacles`, `human`.
  - MIN_TXT = 2.5. TB_SHIFT = 41 (no title column).
- Outputs: `VP3-xx/VP3-xx_TITLE.{dxf,dwg,pdf,_preview.png,_r0c0..r1c2.png,_QC.json}`.
  - JPG copy (2400 px) to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`. Superseded JPGs go to `_superseded/`.

## 4. Traps and fixes
- Other chats edit sheets_b/c/d concurrently. Rules:
  - Re-read just before each Edit, and make only exact unique replacements.
  - Never sed-replace a line that also exists in another chat's function: the `K.north(d, 700, 40)` / scalebar lines are shared with s05.
  - Before each build, loop `py_compile` until all of sheets*.py compile; another chat's mid-edit gives a transient SyntaxError.
- Shared AutoCAD Core Console queue:
  - An empty or locked PDF ("EmptyFileError", "PermissionError ... .tmp.pdf") means another plot or a viewer holds the file. Delete *.tmp.pdf and rebuild that one sheet.
  - A hung accoreconsole holding your DXF: kill it by PID.
- A long heredoc + Python patch in Bash can hang the shell (2-min timeout). Write the patch file with Write, then run it.
- Bash `&` parallel launches are blocked. Use `run_in_background`, or a single `run.py` with several keys.
- Label placement:
  - The box size used for the clear-spot search must match the real text height (MIN_TXT 2.5, not 2.0). Otherwise you get struck labels.
  - Use obstacles = STRUCT | FURN | A-FURN-SEAT | L-WATR-EDGE | A-FLOR-PATH plus the flow-line buffers.
- Text enlarged to 2.5 mm creates new clashes in source-generated sections:
  - Drop non-essential source labels (GARDEN GLASS, EAST GARDEN DOOR, RAMP STARTS, deck tag).
  - Merge "POD n" + "FLOOR x" into one label.
- Removing one tuple from a loop literal can leave `((a, b, c))`, which is not a tuple: keep the trailing comma.
- `K.tag` / `clear_spot` take MODEL layers; `tp()` takes PAPER coordinates; `t()` takes MODEL coordinates. Both use h in paper mm.
- At sheet scale 75 or 60, P() changes with the config: always place via P(), never hard-coded model numbers.
- Keep the source folder plan3_sections_R185 read-only: never import A204 as a module (its top level saves a DXF there).

## 5. QC and review lessons
- The QC score (struck / overlap / outside-frame) is technical only; reviewer scores are separate. Report both honestly.
  - Reached: R2 restaurant/interior/opus 8.5/8.3/8.8 (03) and 8.0/7.8/8.4 (04). Never 9.5.
- Reviewers caught real errors:
  - Pod 114 vs 113, pond 1,014 vs 1,013.
  - BOH term inconsistent with VP3-01.
  - Covers 100 vs 99.
  - Farthest pod P3 vs P4.
  - Matrix "partly" pairs missing from the checks table.
  - Staff/foyer: matrix vs table contradiction.
  - 726.7 vs 726.8 m2.
  - Arithmetic of the zone subtotals.
- Always re-check against VP3-01 (area source), VP3-05 (covers), VP3-14 (pond), VP3-02 (doors) and VP3-07 (ceilings).
- Look at the plotted PNG myself after every build: crops plus the full sheet. Fix empty zones and clashes before sending.
- The north-arrow "N" side comes from the R185 block (sheetlib); do not redraw it.

## 6. One-pass recipe (all seven sheets)
1. Read rooms.json and the R185 DXF via sheetlib. Confirm the shared values above against VP3-01/05/14/02/07.
2. In sheets_b.py create each sheet with `_s03_sheet60(code, drawing, "PLAN 1:60 @ A1", status="FOR REVIEW - OWNER ITEMS OPEN\nNOT FOR CONSTRUCTION", scale=75, notes=[<= 5 one-liners])`, then `_s03_titles()`. Put every table and legend in the bottom band: top y 158, x 25..790.
   - 03: zone fills (`_S03_ZONES`) + dashed zone edges + category outlines + labels via clear_spot; band = zone schedule (zone rows, walls, total) with swatches as the legend.
   - 03A: LEVELS fills (stepped tints) + deck fill + K.tag level labels; band = level diagram (x 30, base 100, segment 60, kz 1.7) + floor-levels table at x 470.
   - 03B: guest/BOH fills + timber boundary + red door dots + K.tag door tags; band = doors table (x 25) + legend (x 400).
   - 04: grey STRUCT base + ring bubbles (fill only the outer 26%) + required/desirable/partly link lines + garbage separation; band = checks table (x 25) + bubble key (x 400).
   - 04A: furnished grey underlay (STRUCT | FURN | EDGES | LAND) + `_S04_FLOWS` polylines with mid-arrows + door/room labels via clear-spot (2.6 mm boxes); band = 2A table + pod table + owner open (x 25), D11 1:20 detail (x0 400), flow key (x 590).
3. sheets_g4.py: exec the A-204 functions with the owner values patched, N at view 40 (pW0 62, z0 219) and W at view 60 (X0 at 109, z0 249), + figures + a 4-row legend at PANEL_X.
4. Build once: `run.py 03 03A 03B 04 04A 11M 11N`. Fix any struck label in a single pass. Export the JPGs and send them.
