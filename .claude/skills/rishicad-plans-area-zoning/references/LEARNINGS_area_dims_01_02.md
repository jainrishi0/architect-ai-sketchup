# LEARNINGS — VP3-01 Area Distribution + VP3-02 Dimensioned Plan (VANA, R185)

Session: area-dims side chat, 17–18 Dec 2026. Source: final plan R185 DXF + rooms.json. Facts only.

## 1. Owner rules (and coordinator rules passed down)

- Units are feet-inches. Areas are given in SQ FT plus M2. Everything is a block. Anything not in the DXF is marked "ASSUMED" (shown as "A" on the sheet).
- Walls, doors, windows and levels stay exactly as R185: "NOTHING MOVED". R185 DXF, rooms.py, make_r185.py and sheetlib.py are read-only for sheet chats.
- Palette: muted portfolio palette, approved by the owner 17 Dec: cream, limestone, lime plaster, timber, bronze accent, olive, charcoal. No bright or saturated colour. Round-2 scores for 01–06 still carried a penalty from the old "monochrome" brief.
- Owner (via coordinator, 18 Dec): "not just aurelia method it should be technically correct also and make sure now every chat have to save token and work fast". In practice: batch edits, one rebuild per round, no repeated reads, short reports, and reviewers only after a clean build.
- Do not decide owner items; show each as **OWNER OPEN** on the sheet:
  - D15 width (1000 leaf vs NBC Part 4 assembly exit ≥ 2000)
  - 99 vs 100 covers
  - BOH 19.6% vs the brief's 20–27%
  - pond edge barrier
  - step-free pod route
  - bridge/gate width, bar low section, pod headroom, north arrow, hood height
- Source of truth per value:
  - covers: VP3-05 count (99)
  - doors and widths: VP3-02
  - pond levels and depth: VP3-14 (water +1'-3", coping +1'-6", bed/pebble top -0'-9" A, 2'-0" deep)
  - ceilings and lighting: VP3-07
  - FCU and hood: VP3-13
- Pod numbering map, used on the services sheets: P1→1, P6→2, P2→3, P3→4, P5→5, P4→6. VP3-02's pod key carries it as a "SET No." column.
- Brief values:
  - Building area: brief 5,760 sf approx.; R184 title block 7,924; R185 measured gross 7,823.
  - Covers: ≥ 100. BOH: 20–27% ("compact kitchen", memory says 27%).
- Every height is tagged AFFL or datum. Datum: FFL ±0'-0" = foyer finished floor.
- Edit only your own functions (`s01`, `_s01_*`, `s02`, `_s02_*`, `_S02*`). Use small exact Edit replacements and never rewrite a whole file; other chats edit s03–s05 in sheets_b.py at the same time.

## 2. Values and standards used

**Area method (VP3-01)**
- Room polygons come from rooms.json: 31 rooms, each with name, zone, ffl, sf, m2, poly and centre.
- Totals: gross 7822.54, floor (net) 7491.82, walls + columns 330.72, garden 542.24, envelope 8364.78, slivers 0.56 sf.
- Reconciliation is asserted in code:
  - rooms + slivers = floor
  - floor + walls = gross
  - gross + garden = envelope
  - garden polygon area = GARDEN
- Built-up means inside the outer wall faces and the curtain wall. Garden means inside the boundary wall but outside the curtain wall.
- Pods use the kerb circle (113.4 sf each, 680 total). The pond uses the water-edge boundary including the island and bridge (1,013 sf). VP3-03 shows 114 and 1,014; round from the same unrounded numbers.
- Headline split, added in round 2:

  | Area | sf |
  |---|---|
  | Enclosed rooms (29 = 31 minus pond and walkway) | 4,678 |
  | Water + landscape (pond 1,013 + walkway/decks/planting 1,800) | 2,813 |
  | Walls + columns | 331 |
  | Slivers | 0.6 |
  | **Gross** | **7,823** |
  | Garden | 542 |
  | **Envelope** | **8,365** |

- BOH = all 14 kitchen and staff spaces = 1,536 sf = 19.6% of built-up. This is below the brief band, so it is OWNER OPEN.
- Covers: 99 (pods 46, hall 37, bar 12, walkway 4). Pods by tag: P1 8, P2 8, P3 8, P4 7, P5 9, P6 6. All parsed from the VP3-05 DXF "COVERS BY ZONE" table.
- Use one cover basis only (99); never mix per-99 and per-100.
- NBC Part 4 dining factor 1.80 m²/person (advisory): seating area 212.4 m² / 1.8 = 118 persons vs 95 seated covers.
- Percentages are formatted `%.1f%%` everywhere. Rows are rounded, and totals come from the unrounded measure (say so in the table note).

**Dimensioning (VP3-02)**
- Grid X: A 5640, B 12005, C 21631, D 28751, E 39707. Grid Y: 1 -2140, 2 -7690, 3 -15258, 4 -20699 (mm, R185 coordinates).
- W–E: one closed chain tied to the grid. Points: BOH west face 2394, west facade 4357, grids A–E, east column face 40273, east boundary wall 42539. Overall 131'-9". Keep only this one overall; round 2 flagged three different overalls.
- N–S overall: BOH north face to south wall, 20917 = 68'-8". R184 note says 68'-4": confirm.
- Service corridor wall faces measure 1480 = 4'-10" clear; the R184 note says 5'-0". Foyer: 4562→7436.
- Room size W x D must be ≥ area: use the bounding box of the same polygon as the area. The old "clear face-to-face" sizes (`_S02_FACE`) came out smaller than the polygon area for 12 rooms, because polygons include door recesses and wall bands. Clear sizes belong in the dimension strings, not the size column. An assert guards this in `s02`.
- Doors: 24 R185 door blocks, tags D01–D25 with D09 unused. 17 tags come from R185 text; 7 are proposed (A): D17–D19 and D22–D25. Pairing is greedy nearest-centre within 1800 mm. VANA-DOOR-002+003 merge into D11.
- D08 cold room: block is a panel plus track. Opening is 698 (2'-3"); the sliding panel is 1515.
- Glazing W01–W10 and CW1/CW2 are measured on A-GLAZ; W09 has 2 panes. Curved curtain-wall lengths are taken along the middle ellipse.
- Pods are 12'-0" diameter kerbs. Setting-out uses the VANA-POD-KERB insert points from grid A/1.
- ft-in values round to the nearest inch, so a chain can differ from its overall by 1" (note this on the sheet).

## 3. Code map

- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`
- `sheets.py` → `s01()` plus helpers:
  - `_S01_RGB`, `_S01_SHORT`, `_S01_BRIEF_COVERS`
  - `_s01_covers()`: VP3-05 DXF parse
  - `_s01_table()`: middle-aligned rows (vals, bold, swatch_rgb). The swatch fills column 0, so give it an empty KEY column.
  - `_s01_gauge()`, `_s01_rect`, `_s01_ln`
- `s01` views:
  1. Area plan: zone fills, dashed bronze A-AREA-BNDY lines where an edge is not wall-bounded, tags.
  2. Tables A (every space) + B (by zone).
  3. Reconciliation bar.
  4. Headline areas + circled-number key + Table D (levels) + Table E (brief vs drawing).
  5. Bar chart + Table F (covers) + Table G (functional roll-up).
  6. Gauges (BOH, NBC) + Table H (one basis) + Table C (statement).
- `sheets_b.py` → `s02()` plus helpers:
  - Tables: `_S02_DOOR` (block → nominal/type), `_S02_GLAZ`, `_S02_BETWEEN` (explicit tag → location), `_S02_FACE` (no longer used for sizes), `_S02_EQ` (equipment names)
  - Functions: `_s02_doors()`, `_s02_arc()`, `_s02_tag()`, `_s02_label_near()`, `_s02_level()` (S02-LVL block on A-ANNO-SYMB), `_s02_equip()` (labels R185 kitchen equipment on the 1:50 view), `_S02Col` (uses `sheets._s01_table`)
  - 1:50 BOH view via `K.enlarge(d, "VS-BOH-50", reg=(2300,-7700,23700,1100), 50, 30, 262, ...)`; `T()` maps source coordinates to paper.
- sheetlib (`K`) used: `sheet`, `base`, `clear_spot`, `leader_spot`, `own_obstacles`/`_own_hit`, `room_geom`, `src_inserts`, `obstacles`, `enlarge`, `finish`, `north`, `scalebar`, `mix`, `PAPER`.
- **Python:** use `A:\AUTO CAD\cadkit\.venv\Scripts\python.exe` with `PYTHONPATH=A:/AUTO CAD/cadkit`. It has fitz, shapely and ezdxf. The system Python 3.11 has no shapely; 3.12 has shapely but no fitz.
- Full build (QC, AutoCAD audit, DWG, PDF, preview, 6 crops), run from the plan3_sheets folder:
  - `python -c "import sheets; sheets.s01()"`
  - `python -c "import sheets_b; sheets_b.s02()"`
- Draft build: scratchpad `draft.py 01|02` monkeypatches `cadkit.pipeline.finish` to run QC only, then `rend.py` renders `*_ez.png` (4800 px) with crops. Run both drafts in parallel (`&` plus `wait`).
- Delivery: JPG max 2400 px from `*_preview.png` to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`, then SendUserFile.

## 4. Traps that cost time, and their fixes

- **Slow builds (15–30 min, hangs):** `own_obstacles` rebuilds after every msp addition. Fix: snapshot `_tree, _geoms = K.own_obstacles(d)`, set `K._own_hit = lambda d_, b: any(_geoms[i].intersects(b) for i in _tree.query(b))` during label placement, then restore it. Also use an adaptive `clear_spot` step: `max(50, min_dim/25)`.
- **Plot cross-talk:** a shared accoreconsole `kit_plot.scr` once put VP3-05 content into VP3-01's PDF. Always open the preview and confirm it shows the right sheet. Kill only an accoreconsole whose /i path is your own DXF, and only after it has hung more than 5 min.
- **Wrong interpreter:** the default python/py has no shapely or cadkit. See section 3.
- **Tool output truncation:** context-mode hooks truncate large Read/Bash output. Read with offset/limit, or write the output to a scratch file and read that.
- **Concurrent edits:** sheets_b.py import broke while another chat edited s05/ZONES. Wait and retry; never revert their changes.
- **Pie chart:** labels went off-frame, and the chart duplicated Table B. It was removed in round 2. Keep one chart (the bar chart).
- **Bold serif text striking table rules:** use middle-aligned text (`_s01_table`), and reuse it for VP3-02 via `_S02Col`.
- **Padded-only tag search:** many rooms fell back to bare numbers. Try padded first, then unpadded, then a narrower wrap, then a leader, and only then a circled number. List every circled-number room in a key table, or the reviewer calls the number unexplained.
- **Size vs area:** a guard on `_s02_clear` silently reverted the WC sizes; the advisor caught it. In the end, sizes come from polygon bounds (see section 2).
- **Unreliable door "between" heuristics:** probing either side of the block failed. Use the explicit `_S02_BETWEEN` table.
- **Level symbol struck its own text:** block entities on layer 0 count as obstacles. Put them on A-ANNO-SYMB, reserve "MMMM " ahead of the text, and start the text at lx + 3.9S.
- **Grid bubble struck by planting:** search the bubble position with a box the size of the text clear of LAND, and add a paper fill under the bubble.
- **Long labels in a small search area:** the 4-line pond label had no clear spot, so QC reported it as struck. Cut it to 2 lines and put the detail in the notes and schedules.
- **Text below 2 mm (QC "text-too-small"):** equipment labels drawn at 1.5 mm in the 1:50 view failed. The search height in source units is half the paper height (0.9 for 1.8 mm).
- **Long table cell vs column width:** QC reports "text-overlap" with the next cell. Shorten the text; do not widen the column into the next table.
- **Stale cross-sheet values:** rooms.json was renumbered at 17:14, so P2 is "+1'-6\" (ASSUMED)" but the R185 text reads "POD 2 +1'-6\"". s03 still hard-codes "P6 +1'-6\" ASSUMED". Read pod values from rooms.json; never hard-code them.

## 5. QC and review lessons

- **Final QC (18 Dec, round-2 fixes):**
  - VP3-01: 9.7, AUDIT [0, 0], DWG + PDF written
  - VP3-02: 9.6, AUDIT [0, 0], DWG + PDF written
  - The only items left are R185 source lines (zero-length A-FURN/A-EQPM, one duplicate). They cannot be fixed without editing the source.
- QC 9.5+ is a technical check only. Reviewer scores are separate:

  | Sheet | Self-run R1 | R2 | R3 | R4 | Coordinator R2 |
  |---|---|---|---|---|---|
  | VP3-01 | 6.0/8.6/7.0 | 7.5/9.3/7.5 | 8.0/9.4/8.0 | 8.3/9.7/8.3 | 6.0/6.5/5.5 |
  | VP3-02 | 7.0/6.5/6.0 | 6.5/6.0/6.5 | — | — | 6.0/5.0/5.5 |

  Not re-reviewed after the round-2 fixes.
- What reviewers punish most:
  - An internal contradiction: W x D smaller than the area; a door header count that does not match the tags; three overalls; a note that contradicts the plan labels; mixed cover bases.
  - Duplicated content (a pie plus a table plus a bar showing the same thing).
  - Unexplained bare numbers.
  - Owner items stated as decided.
  - Colour off the palette.
- Reviewers read the plotted PDF; the ezdxf render can differ. Judge drafts on `*_ez.png`, but check the final AutoCAD preview before delivering.
- Three lenses for these sheets: interior or restaurant architect; area specialist (01) or code/egress (02); opus-reviewer for drafting. Give reviewers the plot, not your conclusions.
- Still open for 9.5:
  - **VP3-01:** garden fill vs dotted strips; table lettering order (C last); view subtitles consistent.
  - **VP3-02:** opening chains on every wall; more 1:50 chains; hold clouds; W10 tag inside pod P3; label crowding at garbage/D04.
  - **Not in R185:** MEP, door heads, fire ratings, ramps.

## 6. One-pass recipe

1. Read the brief and fix list, the R185 values (rooms.json totals, VP3-05 covers, VP3-14 pond levels) and the OWNER OPEN list. Do not re-derive values another sheet owns.
2. Use the cadkit venv Python. Check `sheets_b` imports (another chat may be mid-edit).
3. Batch all edits in one go, as small exact Edit replacements in your own functions only. Rules while editing:
   - Every derived number has an assert: reconciliation sums, W x D ≥ area, door count = tags.
   - One cover basis (99). One W–E chain tied to the grid with one overall.
   - Sizes = polygon bounds; clear sizes = dimension strings.
   - Door schedule: count, tag range, D09 unused, R185 vs proposed (A).
   - OWNER OPEN tags on D15, covers, BOH %, pond barrier, pod steps.
   - Palette = portfolio hues only.
   - Tables have a KEY column when they carry a swatch. Plan labels ≤ 2 lines. Text ≥ 1.8 mm.
4. Draft both sheets in parallel (draft.py, QC only, then render). Fix every QC item that is not from R185 source. One more draft at most.
5. Run the full AutoCAD build (sequential, about 3–10 min each). Confirm QC ≥ 9.5, AUDIT [0, 0], DWG/PDF True, and that the preview shows the right sheet.
6. Save the JPGs (2400 px) to the portfolio folder and send them. Run three reviewers only now, on the clean plot. Fix, rebuild once, and report the scores honestly.
7. Report in a few lines: QC, AUDIT, what changed, scores (or "not re-run").
