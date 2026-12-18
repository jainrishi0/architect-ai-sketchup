# Learnings: VP3-01 area, VP3-02 / 02A dimensions, VP3-12 fire + exit (VANA Plan 3, R185)

Written 18 Dec 2026 by the VP3-12 fire chat. Facts only.

## 1. Owner rules and preferences

### Plan is frozen
- Never move structure, walls or doors. Never touch `sheetlib.py`, `rooms.json`, `make_r185.py` or the R185 DXF (R184 is read-only too).
- Code fails whose cure needs a plan change are drawn as FAIL* with the proposed cure in a table. The cure is never drawn.
- **D15** garden exit is 1000 against 2000 required. It stays as drawn by owner decision.
- **Bridge** is 3'-0" (914) and the **gardener gate D17** is 2'-11" (900), against 1000. Both stay.

### Owner-open items
Show each as one OWNER OPEN line. Never decide them:
- D15, bridge and gate widths;
- pond barrier;
- pond depth (3'-3" on VP3-02/06, 2'-0" on VP3-14);
- step-free route to the pods;
- covers 99 (VP3-05) against the owner's minimum of 100;
- the north arrow;
- hood height.

### Units and marking
- Units are ft-in with mm or metres in brackets, e.g. `3'-0" (914)` and `100'-6" (30.63 M)`.
  - Metres to 2 decimals, so the ft-in and metric figures agree.
  - Area unit is "SQ FT", written that way everywhere (not "SF").
- Every CAD item is a block (symbols, APs, LPG cage, DG, arrows, dots).
- Anything not in the R185 DXF is marked ASSUMED.

### Palette and style
- Muted portfolio palette: cream, limestone, lime plaster, timber, bronze, olive, charcoal. No bright saturated colour.
- On VP3-12:
  - red only on FAIL tags, FAIL leaders and FAIL table cells (not on table titles);
  - routes charcoal dashed;
  - assembly points olive.
- The owner's words: "remove unnecessary write-ups, I want less write-up, legends only few important things".
  - At most about 5 short notes per page.
  - Legend rows only for symbols on that page.
  - Tables cut to essentials. On VP3-12: exit doors, exit width by group, fail items.
- The owner's words (R4): "fix legends of every page and enlarge layout, remove unnecessary legend". The plan should be 65-70 % of the drawing area, with one legend per page.
- The owner's words (R6): "enlarge plans more as well as legends and all ... in print I can't read it".
  - Text is at least 2.5 mm on the A1 plot (`sheetlib.MIN_TXT`).
  - Whole-site plans are at 1:60.
- Technically correct, not just styled: every value, calculation and code reference must be right.
- Work lean: one build per round, reviewers only after a clean build, short reports.

### Cross-sheet sources of truth (coordinator, 18 Dec)
| Item | Source |
|---|---|
| Covers | VP3-05 (99) |
| Doors and widths | VP3-02 (D02 915, gate D17 900) |
| Pond | VP3-14 |
| Lighting and emergency lights | VP3-07 |
| FCU and hood | VP3-13 |

- Pod map: P1->1, P6->2, P2->3, P3->4, P5->5, P4->6.
- **DB split:**
  - KDB = kitchen and BOH lighting, plus BOH emergency lights.
  - LDB = restaurant lighting.
  - Emergency lights are self-contained 3 h, not DG-fed. The DG + ATS feeds only the FACP and the fire pump.

## 2. Values and standards

### NBC 2016 Part 4
Verified from the PDF; the copy is in this session's tool-results folder (webfetch-...dy6zbp.pdf).
- **Occupancy:** a restaurant is Group D, assembly, sub-division D-4 (< 300 persons). It is not "Group A". The building is single storey, under 10 m.
- **Table 7** row "D-1 to D-5, < 10 m, <= 300 P":

  | Item | Requirement |
  |---|---|
  | Extinguisher | R |
  | First-aid hose reel | R |
  | Down-comer | R |
  | MOEFA | R |
  | Wet riser | NR |
  | Yard hydrant | NR |
  | Automatic detection | NR |
  | Terrace tank | 20 000 L |
  | Pump | 450 L/min |
  | Sprinkler | R, but Note 4 = only in a basement over 200 m2. No basement here, so not required (CFO to confirm). |

- Table 1 is fire-resistance ratings. Do not cite it for occupancy.
- **Owner values:**
  - Table 3: dining 1.80 m2/p. Table 3 has no kitchen row, so BOH uses 10 m2/p, labelled ASSUMED.
  - Table 4: 6.5 mm/p, rounded up.
  - Table 5: travel <= 30 m = 98'-5".
  - 4.4.2.4.1: exit door >= 1000; assembly exit door >= 2000.
  - 6.2.2: a room over 45 persons needs 2 doorways.
- **3.4.7:** emergency light on within 5 s, lasting 90 min; no point more than 30 m from an exit sign (3.4.7.4).
- **4.7.3 / 4.7.4:** LPG manifold detached and ventilated, away from intakes, exhausts and windows. Annex G covers kitchen hood suppression.
- **Design practice, not NBC:**
  - exit separation >= 1/2 plate diagonal;
  - extinguisher <= 15 m (ASSUMED);
  - AP area 0.5 m2/p (ASSUMED);
  - LPG cage >= 3 m from exits (ASSUMED; PESO / IS 6044 to confirm).

### Clear width
Clear width = leaf - 50 (stops and hinge side, ASSUMED). Door minimums and capacity are checked on the clear width.

### VP3-12 results (R185)
- **Loads:** FOH 161 (area basis) + BOH 15 = 176 design load.
  - Interim, hall capped at 45 P (6.2.2): 166.
  - Event case: walkway loaded, +93 = 269 P, still D-4.
  - Groups: D03 115, D15 46, BOH split D01 3 / D05 4 / D02 8.
- **Assembly points:**
  - AP-1 = 115 + 7 = 122.
  - AP-2 = 46 + 8 = 54.
  - Interim: AP-1* 158 + AP-2* 8 = 166.
  - AP-3? = pods 5-6 (15), part of the D15 group, not extra.
- **Travel:**
  - FOH worst 72'-3" (22.01 M) to D15; on to open ground via the gate 100'-6" (30.63 M) = FAIL*.
  - BOH worst 33'-5" (10.19 M).
  - D15 to the gate 28'-3".
  - Assisted route, pods 1-4 to D03: 116'-10" (35.61 M) = FAIL*.
  - Hose reach 21.4 m.
- **Fail items:**
  - D15 + gate*;
  - bridge*;
  - guest exits + hall* (one compliant exit, hall capped at 45);
  - D15 group discharge*;
  - D15 route length* (cure: a release gate in the east boundary to an AP-3);
  - D02 garbage exit 915 (cure by schedule: a 3'-5" (1050) leaf, no plan change);
  - assisted route*;
  - pond edge*;
  - covers (OWNER OPEN).
- **North arrow:** it points plan-RIGHT. So plan-left = SOUTH (road side, AP-1), plan-top = WEST (service lane, LPG, DG), plan-right = NORTH (garden, D15, AP-2).

### Scales and placement
Frame: border only (title column removed in R6), drawing area about 811 x 574 mm on A1, frame drawn TB_SHIFT = 41 mm left of X0.

| Sheet | Scale | Wrapper (`K.S, K.X0, K.Y0`) |
|---|---|---|
| VP3-01 | 1:60 | 60, 394, -33417 (as VP3-06) |
| VP3-02 | 1:60 | 60, 146, -30400 (fits its dimension chains: model x -694..44574, y -25350..4400) |
| VP3-12 | 1:60 | 60, 394, -32500 (annotation above the plan up to y about +2000) |
| VP3-02A | 1:35 plan + 1:400 key | unchanged |

1:50 does not fit A1.

## 3. Code map
Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets`.

**Build:** `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe run.py 12` (also 01, 02, 02A).
- Run it in the background; one sheet takes 3-7 min.
- The output line is `VP3-xx QC n {...} | AUDIT [..] | DWG True PDF True`.
- Outputs go to `VP3-xx/` (dxf, dwg, pdf, `_preview.png`, crops, `_QC.json`).
- The JPG goes to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`. Use PIL thumbnail to 2400 px, quality 92.

**`sheetlib.py` (read-only):** `sheet`, `configure`, `P`, `t` / `tp`, `table`, `para`, `tag`, `clear_spot`, `obstacles`, `leader_spot`, `base`, `blocks`, `finish`, `apply_style` (STYLE palette), `MIN_TXT = 2.5`, `PLAN_BOX`, `TB_SHIFT`.

**`sheets.py`:**
- `s01()`: zone fills, room tags, Table A (`_s01_table`) and the envelope reconciliation bar.
- `room_label()` is shared by many sheets; it now sizes its box at `MIN_TXT`.

**`sheets_b.py`:**
- `s02()`: dimension chains, grid, door / glazing / FFL tags (`_s02_tag`, `_s02_level`, `_s02_label_near`), and the door schedule in 3 columns. The room-size table was dropped at 1:60.
- `s02a()`: kitchen + BOH at 1:35, with a key plan.

**`sheets_d.py`, VP3-12 code:**
- Module helpers: `S12_*` constants, `_s12_w` / `_s12_ft` (ft-in plus mm / M), `_s12_pod_seats`, `_s12_blocks`.
- `_s12_skip` stands in for a dropped table.
- `_s12_table` wraps cells inside their column at `MIN_TXT`.
- `class _S12Kit` proxies sheetlib with a width-aware `tag()`. A label spot is rejected if it lies on wall poché, on planting or on a drawn route, or if its leader crosses labels, devices, walls, columns or routes.
- **`s12()` routing:**
  - walk-grid Dijkstra, with the pond excluded and the bridge and decks walkable;
  - nodes near curved walls and loose furniture are removed;
  - `dist_g` = guest routing to D03 / D15; `dist_a` = staff exits only.
- **`s12()` drawing:**
  - worst paths heavy (0.70) with a start dot; the route tree at 0.30 dashed; arrows at the exits;
  - emergency lights and exit signs read from the VP3-07 DXF (`S07-EML` / `S07-EXIT` inside `PLAN_BOX` only);
  - devices placed by `sym(free=True)`, nudged off routes and walls;
  - also extinguishers, detectors, FACP, MCPs, sounders, hose reels, hood nozzles, LPG cage + SOV + MV, BOH / FOH separation, fire tank (dotted), DG, AP-1 / 2 / 3, FAIL tags.
- **Layout:** local `configure` wrapper for 1:60; legend in 4 columns in the band; tables in the band.
- **Finish:** `K.finish(d, "VP3-12", "FIRE_EXIT_PLAN")`, with `apply_style` wrapped so that F-EGRS layers print charcoal and F-EGRS-AP prints olive; restored in `finally`.
- **Dead functions:** `_pod_seats`, `_s12_r6`, `_s12_b1` are old s12 versions. Nothing calls them; they are safe to delete.
- **Notes:** this chat's round history is in `side-session-notes/local_90329079.../VP3-12_round7_status.md`.

## 4. Traps (cost time) and fixes
- **CRLF files.** `sheets*.py` are CRLF. Multi-line `str.replace` patches fail silently or assert. Normalise with `.replace("\r\n","\n")` and write back with `newline="\r\n"`.
- **Shared files.** Other chats edit `sheets_b`, `sheets_c` and `sheets_d` at the same time.
  - Patch by exact-string replace inside your own function's slice, asserting `count == 1`.
  - Re-read before each patch and never rewrite the file.
  - Two lines identical across functions (e.g. `hs = 1.8 if T is None else 0.9`) give count 2.
- **Text height.** `MIN_TXT` raises printed text to 2.5, but code that sizes search boxes with `h=1.8` places labels too small. That produces struck or overlapping labels and hexagon tags whose text spills over the outline.
  - Fix: `h = max(h, K.MIN_TXT)` wherever a label box is computed.
  - Line spacing too: `1.8 * 1.45 * K.S` becomes 2.5.
- **`clear_spot`** ignores HATCH and the sheet's own drawn routes. Planting and routes must be checked separately (`d._s12_plant`, `d._s12_rr`).
- **`K.tag` fallback.** It used to fall back to the anchor when no spot was clear, putting the label on its own line. Keep a last-resort clear spot instead.
  - The Pod 3 seat label is still flagged (QC 9.7); the cause was not found.
- **Colour.** sheetlib STYLE makes every F- layer red (`F-EGRS` red 0.50). Override per sheet by wrapping `apply_style`; never edit sheetlib.
- **Degenerate lines.** Two zero-length A-FURN / A-EQPM lines in R185 trip QC. Delete zero-length LINEs right after `K.base`.
- **Layer lineweight.** Every new layer needs `K.layer(d, name, 7, lw)`, including leader / IDEN layers and layers that only a key-plan copy uses (02A: `A-ANNO-GRID`, `A-ANNO-ENLG`).
- **VP3-07 legend samples.** VP3-07's model space holds legend samples (EM, EXIT) outside the plan. Filter by `PLAN_BOX`, or they land in your tables.
  - The counts change when VP3-07 is rebuilt (42/6, then 43/7, then 42/6).
- **Compass words.** They were wrong for rounds; the R185 north is plan-right.
- **Covers.** 100 vs 99: use VP3-05 (99). D02 955 was the block box including the frame; the VP3-02 schedule leaf is 915.
- **Peer messaging.** `SendMessage` to a `local_` id fails in this app ("session messaging not available"). Results reach the coordinator through the wrap-up and the closing message instead.
- **Old outputs.** A renamed finish file name leaves an old `_preview.png` behind (VP3-01 `AREA_DISTRIBUTION` vs `AREA_PLAN`). Pick the newest file, not the first glob match.

## 5. QC and review lessons
- **QC weights** (`cadkit/qc.py`):

  | Check | Weight |
  |---|---|
  | text-overlap | 1.0 |
  | text-outside-frame | 1.0 |
  | text-over-outline | 0.5 |
  | text-struck-by-line | 0.3 |
  | layer-without-lineweight | about 0.2 |
  | zero-length | about 0.6 |

  - text-over-outline checks closed `A-ANNO-SYMB` / `P-EQPM` / `L-ROCK` polylines (tag hexagons).
  - Table overflow past the frame shows as text-outside-frame. Wrap cells, cut rows, or move the table.
- **Reviewers (3, in parallel, on the plotted PNG plus crops):** a fire consultant (general-purpose, NBC Part 4), restaurant-architect, and opus-reviewer for drafting.
  - Fresh reviewers each round re-score from scratch, so scores fall (9.3 to 7.5) when the prompt is stricter. Compare like with like.
  - The fire reviewer catches attribution: never cite NBC for an ASSUMED or owner value; say "design practice".
  - The drafting reviewer catches labels on planting, long leaders, unexplained symbols (R185 round columns were the "black discs"; they are now in the legend), and line hierarchy.
  - The restaurant reviewer asks for the LPG / staff route, D21 release, and an interim marshal point.
- **Plateau.** Wording and placement items plateau around 8.3-9.3. Reaching 9.5 needs the owner decisions (D15, bridge, pond, covers), not more rounds.

## 6. One-pass recipe
1. Read this file plus the coordinator's latest round brief. Take shared values from their source sheets (section 1). Use VP3-07's DXF for EM and EXIT.
2. Use a 1:60 configure wrapper with the placement values above. Plan only in the top area; one band at paper y 10..135 for the legend and tables.
3. **VP3-12 order of work:**
   1. base;
   2. delete degenerate lines;
   3. declare every layer;
   4. EXITS from door blocks, using the VP3-02 widths (`S12_DOOR`) and clear width = leaf - 50;
   5. walk grid + Dijkstra, then worst paths and the route tree;
   6. devices;
   7. LPG, separation, tank, DG, APs;
   8. FAIL tags;
   9. legend in 4 columns at 5.5 mm pitch;
   10. tables: exit doors (-15, 70), exit width (162, 70), fail items (358, 126), all through `_s12_table` at `MIN_TXT`;
   11. labels last (`later` + `later_g`) through `_S12Kit.tag`.
4. **VP3-01:** zone fills + room tags at `MIN_TXT`. Table A at (560, 146); the bar at bx0 20, byy 92; north at (722, 190); scalebar at (330, 162, scale=60).
5. **VP3-02:**
   - chains + grid + tags (`_s02_tag` and the others at `MIN_TXT`);
   - door schedule in 3 columns at x 120 + 192·i, y 80, widths [14, 16, 96, 60];
   - view title (-15, 76), scalebar (-15, 56), north (20, 28), legend one line at (120, 14).
6. **VP3-02A:** keep 1:35. Declare `A-ANNO-GRID` and `A-ANNO-ENLG`.
7. **Check and export:**
   - One build per sheet; read the QC line, then look at the preview.
   - Fix overlaps with position or size changes only; values stay unchanged.
   - PDF text must contain the sheet number.
   - Export the JPG; write a one-line status in the notes.
