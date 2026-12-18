# Learnings: service workflow (VP3-15 / 15A), VP3-11B, A-203 sections (VP3-11J / 11K / 11L)

Chat: VP3-15 [4e8f60]. Dates: 17-18 Dec 2026. Facts only.

## 1. Owner rules and preferences

These came through the coordinator, mostly quoted.

- "make it clean and professional". Route clutter was the main complaint.
- "make either all straight line or flowy": routes must have ONE consistent style, never mixed (Chaikin-smoothed pieces next to sharp polylines were rejected).
- "make lines seamless and single with branches and all". Each route family is one continuous line with branches:
  - no parallel duplicate runs;
  - no gaps at joints;
  - no arrowheads at junctions.
- "not just aurelia method it should be technically correct also and make sure now every chat have to save token and work fast". This means:
  - real calculations (D11 throughput, bridge queue, wash-up);
  - one build per round, batched edits, short reports.
- "remove unnecessary write-ups, I want less write-up, legends only few important things". So:
  - at most about 5 notes per page;
  - legend rows only for symbols that are drawn;
  - key tables only.
- "fix legends of every page and enlarge layout, remove unnecessary legend": one legend per page, symbol | name, at least 2.5 mm text.
- "enlarge plans more as well as legends and all ... in print I can't read it". So:
  - whole-site plan at 1:60;
  - all text at least 2.5 mm;
  - view titles 5 mm.
- Sections, elevations and isometrics: "each on separate page with the aesthetics of portfolio"; "add 6 feet human figures in every section, elevation and isometric".
- Split rule: VP3-15 = the route plan; VP3-15A = the route, staffing, bridge, D11 and wash-up tables (owner order, 18 Dec).
- Never decide owner items; mark them OWNER OPEN:
  - bridge width (3'-0") and pod access;
  - 99 vs 100 covers (VP3-05 counts 99; owner minimum is 100);
  - guard rails at the stair landings;
  - D15 width.
- Never move structure or redesign the plan. Anything not in the DXF is marked ASSUMED.

## 2. Values and standards used

- Datum ±0 = foyer FFL; hall +0'-6" (152 mm); walkway +1'-0"; decks +2'-0"; pods +1'-6" to +2'-6"; road -1'-6". AFFL = above the hall floor.
- Owner R5 values (applied on 11J):
  - roof slab soffit 25'-0" AFFL (slab top = 152 + 7620 + 150 = 7922 mm datum);
  - GRG vault +22'-0" AFFL at the walls, rising to +24'-0" at the tree rim;
  - cove bulkhead 4'-6" W x 2'-0" D, underside +8'-0" AFFL;
  - pod canopy rim 7'-6" / crown 8'-0" above the pod floor;
  - pond 2'-0" deep (bed -0'-9", water +1'-3");
  - hood underside +6'-6".
- Covers: 99 per VP3-05; owner minimum 100 = OWNER OPEN.
- R185 key points (model mm):
  - pass pick-up (22350, -5450); drop shelf (22300, -2900); D11 double door at (22608, -8073);
  - D21 slide (18025..18925, -7419); SS-1 (24349, -7738); SS-2 (34616, -17633); D03 entry (4357, -10711);
  - D01 (2575, -3903); D05 (8539, -276); D02 (22742, -91); D04 (21714, -1263); garbage room (22700, -1100);
  - host stand (6084, -13722); bar stools from (12964, -12647) to (20559, -9399).
- Pods P1-P6: these R185 numbers are kept. Set numbering map: P1=1, P6=2, P2=3, P3=4, P5=5, P4=6. Pod seats come from `sheets_b.seat_count("VANA-POD-n")`.
- ASSUMED: SS-3 (11400, -16550); BP bar pick-up (21300, -9500); D11 leaf rule (west leaf out, east leaf in); external stair stubs; collection point.
- Operating rates (ASSUMED):
  - loaded walk 1.0 m/s; peak 60 covers/h; 4 courses; 3 plates per tray;
  - double-acting leaf 12 passes/min;
  - wash-up: 1.5 plates per course, 16 plates or 25 glasses per rack, hood dishwasher 40 racks/h.
- Results:
  - D11: 22% at peak, 33% at 1.5x;
  - bridge: 36' long, 11 s crossing, 110 crossings/h, 34% busy, 2 s mean wait (CHECK, threshold 30%);
  - wash-up: 68%;
  - longest food run 71' (W6), dirty return 79'; test: every run <= 85' (26 m).
- Staffing ratios: waiters 1 : 16.5 covers (6 waiters), runners 1 : 3 waiters, bar 1 : 50 covers.
- Scales: VP3-15 1:60; VP3-15A key plan 1:100; VP3-11J 1:40; VP3-11K and 11L 1:10; VP3-11B elevations 1:50, X-X 1:75.

## 3. Code map

- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
  - Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" -u run.py 15 15A 11J 11K 11L 11B`.
  - `run.py` imports `sheets_f` and `sheets_g1..g5` automatically; `combine.py` auto-discovers the VP3-xx[A] folders. Do not edit either.
- `sheets_f.py` (mine): VP3-15 `s15`, VP3-15A `s15a`, `SHEETS = {"15", "15A"}`.
  - `walk_grid()`: FLOOR minus the pond (bridge and deck kept), minus pod rings, minus FURN/EQPM/FIXT linework buffered 180, minus A-WALL/A-ARCH lines buffered 60. 250 mm grid.
  - `Router.tree / raw / path`: Dijkstra from one source. `path()` returns an octilinear simplified line.
  - `Router.trunk(src, lists, toward, lead)`: one spine (longest path) plus branches. Each branch starts where it really leaves its parent (points within 600 mm of the drawn line are skipped) and is snapped onto the drawn line with `nearest_points`. `_octi()` turns every leg into 0/45/90 runs that stay on the floor.
  - `compute()`: per-path lengths for the tables (`out`) plus trunk drawing (`tr`). It is cached by `_data()`, so 15 and 15A share one route computation (about 2 min).
  - `_draw_family`: one polyline per spine or branch, a mid arrow when longer than 6 m, an end arrow on away-flows. Returns (BAR, GARBAGE) branches get no arrow where they merge.
  - `_arrow` draws a hatch plus an outline lwpolyline, so the label placer sees arrowheads.
  - Station symbol: `_station`; conflict triangle: `_conflict`; padded label placer: `_tag`.
  - VP3-15 draws: guest (G1-G6), waiter (W1-W7), dirty (lobby to drop, bar glass via D21 only), bar back-up, staff, goods, garbage; SS-1/2/3, BP; C1-C3 triangles; D11 keep-clear arc; pod and BOH labels.
    - Bottom band: crossing check (computed on the drawn routes), conflict zones, stations table.
    - Right strip: legend.
  - VP3-15A draws: a 1:100 key plan of the waiter trunks with W tags (fills removed from the key block); service-runs and guest/BOH-runs tables; D11 throughput, staffing, bridge + wash-up tables.
- `sheets_g3.py` (mine): VP3-11J / 11K / 11L.
  - `_source()` sets the owner values on the source kit (sec_kit ROOF/SOFF, vana_parts ROOF/SOFF/RIBC/VAULT). It then reads `A203_sections_R185.py` (read-only), splits it into head (imports) and body (`def zone_text` up to `if ONLY`), and does text replacements: page code, notes, view scale, 2.0 mm to 2.5 mm text.
  - `_page()` makes a sheetlib sheet (S=50), runs `SK.layers`, then exec(head) and exec(body) with d, S, CODE, B and P injected. It captures the views by wrapping `d.view` and calls `section_J` or `door_stair` with px + X0/S, py + Y0/S, because the source assumes the sheet origin is at (0,0). Then it adds `K.human` figures at `v.X((u, level))` (k = 50/view scale), `d.legend`, and `K.finish`.
  - Placement:
    - J: `section_J(51+ox, 222+oy)` at 1:40.
    - K and L: `door_stair(key, 474+ox, 260+oy, ...)` at 1:10, figures k=5.
- `sheets_d.py` (shared; `s11b` and helpers):
  - `section()` cuts the plan.
  - Level-marker tags: placed at four candidates (right or left, below or above), checked against `K.own_obstacles` built once per call.
  - `_s11_grid_chain` bubbles: radius 2.2*S with 2.5 mm text.
  - Elevation key labels: label "2" placed at `M(6300, -14600)`.
- Source (read-only): `A:\AUTO CAD\projects\fine_dine_options\plan3_sections_R185\` A20x generators, `sec_kit.py`, `vana_parts.py`, `vana_kit.py`, and DXF/PDF outputs.

## 4. Traps that cost time, and their fixes

- The `sheetlib.own_obstacles` rebuild runs after every new text (minutes per tag). Fix: build it once, then patch `K.own_obstacles = lambda d_, _o=_own: _o` and restore before `finish`. It excludes HATCH and `*ANNO*`/`G-*` layers, so outline anything labels must avoid (arrowheads, key-plan blocks on a non-ANNO layer).
- QC measures bold serif (Garamond) text wider than `clear_spot` does, so labels were placed and then struck. Fix: search with a padded text (`"  " + text + "  "`) and draw the real text there (`_tag`).
- `MIN_TXT = 2.5` in sheetlib silently enlarges text drawn at 1.8, while the placer still sizes the box at 1.8. Fix: pass 2.5 to every placer call.
- The shared AutoCAD Core Console temp script can cross-contaminate jobs: one VP3-15 PDF/DWG came back containing another project's sheet (FWD-02J). Fix: after every build, check that the PDF page text contains the sheet code. Re-plot with `pipeline.finish(dxf, "A1")` plus the cream tint and rasterise if needed.
- A Core Console timeout (600 s) under a busy queue raised an exception after the DXF was saved; the DWG/PDF can be stale. Fix: re-run the plot step only on the saved DXF.
- Another chat's half-edited `sheets_c.py` (SyntaxError) breaks `run.py` for everyone. Fix: `py_compile` all sheets, wait, retry. Never leave your own file un-importable: run `import sheets_f` after every edit.
- Linemerge trunk pieces split at every junction, so per-piece Chaikin smoothing gives mixed straight and curved runs. Fix: the spine-plus-branches decomposition and octilinear legs.
- Branches from the same Dijkstra tree still run parallel to the spine for a stretch. Fix: drop leading branch points within 600 mm of the drawn line.
- Routes cut through the curved cloakroom wall, because FLOOR (room union) does not remove wall linework. Fix: add A-WALL/A-ARCH lines (buffer 60) to the obstacles, keeping 2'-4" doors open.
- `sed` with nested quotes and `\"` breaks easily. Use a small Python replace script with `assert s.count(a) == 1`.
- In `exec` of the source A-203 code, `__file__` must be provided, and the module-level `from sec_kit import ROOF...` binds at exec time, so set the kit values before exec.
- The sheetlib layout supports only 1:100 and 1:75. Use 1:60 with the local configure wrapper (as VP3-06): `K.S, K.X0, K.Y0 = 60, 394, -33417`. Restore `K.configure` afterwards.
- The frame moved left by `TB_SHIFT = 41` (title column removed): page x = P-x + 41. Keep text inside P-x of about 789.

## 5. QC and review lessons

- The "text-struck-by-line" check is the main QC killer; aim for 0. The zero-length lines in source furniture (A-EQPM, A-FURN) cap QC at 9.6. That is accepted; they are not mine.
- Reviewers' recurring asks:
  - computed pass/fail tests with stated thresholds;
  - peak-hour or throughput checks;
  - a numbered guest sequence;
  - conflict zones marked on the plan;
  - drinks and dirty routes;
  - staffing ratios;
  - ft-in units first;
  - no metric in notes;
  - a legend matching the drawn symbols;
  - no empty zones.
- Score history:
  - build 1 (17 Dec): restaurant 7.0, hospitality 6.5, drafting 6.5;
  - after the clean rebuild: 7.5 / 7.5 / 8.3;
  - after the round-2 fixes: 8.0 / 7.5 / 8.2.
  - No reviewers after the R4-R6 rounds.
- Report honestly: QC per page, AUDIT, what is left and why.

## 6. One-pass recipe

1. Read the coordinator brief and the owner values. Check that `import sheets_f` / `sheets_g3` works.
2. VP3-15 / 15A: the code exists. To change behaviour, edit only the constants:
   - `GUEST_T`, `WAITER` targets, `STY` / `RGB`, rates in `s15a`;
   - the station tuples;
   - `CONFLICTS`, `BOH_LABELS`.
3. To rebuild from scratch on a new plan:
   - (a) set the key points from a DXF probe (door blocks, equipment, server stations);
   - (b) `Router()` grid;
   - (c) `trunk()` per family from ONE source each;
   - (d) draw, then stations and triangles, then build the own-obstacles cache once, then `_tag` labels at 2.5 mm;
   - (e) tables;
   - (f) a legend of drawn symbols only;
   - (g) `K.finish`.
4. Section pages from a read-only generator: copy the `sheets_g3` pattern (exec head and body with the injected d; set the owner values on the kit before exec; pick the largest scale that fits about 800 x 560 mm; human figures at `v.X((u, level))` with k = sheet S / view scale; label=False where mullions are dense, and add a "FIGURES ARE 6'-0\" TALL" note).
5. Build everything in ONE background run, then:
   - grep QC;
   - check the PDF text for the sheet code;
   - Read the preview and a crop;
   - export the JPG (max 2400 px) to `VANA_PORTFOLIO/plan3_sheets_R185/<CODE>_<TITLE>.jpg`;
   - delete stale JPGs you made.
6. Fix struck labels in one batch, rebuild once, report one line per sheet.
