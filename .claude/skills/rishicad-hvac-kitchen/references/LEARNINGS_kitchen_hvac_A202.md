# LEARNINGS: kitchen, HVAC and A-202 section pages (VP3-13 / 13A / 13B / 11F / 11G / 11H)
VANA pure-veg fine-dining restaurant, C-Scheme Jaipur, plan R185. Status 2026-12-18 (R6): QC 10 on five sheets, 9.9 on 13B; AUDIT 0 on all.

## 1. Owner rules and preferences (owner's words in quotes)
### Kitchen
- "NO DUCTING IN KITCHEN". "REMOVE AIR CONDITIONING FROM KITCHEN". The kitchen, veg prep, wash-up, stores, WCs and garbage are not air-conditioned (S13_NOAC, S13_NOCOOL).
- WCs: "NONE IN WASHROOM", so no supply there, only exhaust fans EF-1..5.
- KU-2 and KU-3 removed ("remove ku 2 and ku 3 from kitchen"). The dry store, receiving and corridor are only ventilated. KU-1 is a wall split for staff dining.
- Split the kitchen out: "make 2 seperate page add each and every dmensions ... micro otg oven tandoor etc ... length width etc".
  - 13A is the plan: every dimension, plus each room's use, L x W and area.
  - 13B is the equipment: each item's use, appliances, L x W x H, services and station, plus the cook-line section and a key plan.
- "realign drawing and content on pages, remove extra non necessary content": less write-up, few legends, plans enlarged.
- Never move equipment or walls. An aisle that fails is reported as OWNER OPEN, never fixed by moving things.
### HVAC
- "DO IT IN PROFESSIONAL WAY NOT MY WAY". "DUCT GOES ONE SIDE ONLY". "After every 2 outlets it gets shrunk by 4 inches" (stepped reducing trunk).
- "ISNT FCU LOOKING TOO BIG"; "PLACE FCU STRAIGHT" (aligned to walls). FCUs went from 6 to 8 ("Split to 8 units").
- Central tree opening: "THIS CAN NOT BE MADE AS WE HAVE CENTRAL OPENING OF TREE". No duct or slot over the tree.
- "I WANT HIDDEN LINEAR GRILLS". No visible diffusers.
- Pods: "remove pod slots", then "Tower ACs behind pods". Each pod gets a floor tower AC (TA-1..6, 2 TR each).
- Heights: "25 ft (GRG 22/24 ft)". "Supply from ceiling edge": FCUs and ducts sit in the 3'-0" plenum above the GRG edge, with slot supply in the GRG edge.
- Outdoor units: "add 3-4 vrv instead of this much outdoor units". Place "the 2 vrv above guest washroom and staff washroom as that roof is lower".
- Pairing: "attach the closest ones to closest vrv as it'll reduce the cost of copper piping".
- Asked for "more clear image and brief which connects where", which led to the VRV schematic table on 13.
- Earlier: "Turn and shift outdoor unit outside the glass glazing and remove those red grills".
### General (all sheets)
- ft-in units, every item a block, anything not in the source marked ASSUMED.
- Change only what is asked. Report scores honestly. Minimal monochrome.
- R6: "enlarge the plans and all text, legends and tables so they read in print without zooming".

## 2. Values and standards used
### Load
- Cooling 1.5 TR/100 sq ft x 1.20 buffer = S13_RATE 1.8 TR/100 sq ft (Jaipur), applied once.
- Collars = room load / 1.5 TR (owner's HUL sheet: 1 collar = 1.5 TR). UNIT TR = load + outside air.
- CFM about 400/TR. Fresh air about 15% of supply.
### Supply slots
- n_slots = min(6, max(2, ceil(cfm / length / 70))), so 50-70 CFM/ft per slot. Size 2-6 slot.
- Throw L' = L + (H - 9) = 32 ft. ADPI cap per zone: cap_sf = 1.5*32/0.19*L/304.8/400*0.85/(S13_RATE/100).
  - Cells over the cap are reassigned to the next slot that has spare throw.
- Pods are excluded from FCU zones (PODS_). Their load goes to the tower ACs.
### Return
- Bar slot in the cove soffit at +8'-0", sized at 500 FPM over the cove length net of the pods (pods buffered 457 mm).
- Bars are capped at 18"; any extra goes to a "+G" low grille. FCU-3 needs 2,620 CFM, a 7.5 sq ft grille. FCU-8 bar is 17".
- RA riser chase sits on the room face of the nearest column (_s13_chase).
### Ceiling and plenum
- Slab soffit +25'-0". GRG +22'-0" at the walls, +24'-0" at the tree.
- Plenum 3'-0" at the edge, 1'-0" at the tree. Sealed rooflight over the tree.
- Cove bulkhead 4'-6" W x 2'-0" D; underside +8'-0", top +10'-0"; stops 1'-6" short of each pod rim.
- Ducts: main 20" in the plenum, stepping down 4" every 2 outlets.
### VRV (Manhattan-distance pairing)
| Unit | Position (mm) | Location | Load |
|---|---|---|---|
| VRV-1 | (4980, -5760) | staff WC roof | 27 TR / 34 HP |
| VRV-2 | (25950, -4850) | guest WC roof | 25 TR / 32 HP |
| VRV-3 | (23700, -21700) | outside the S glazing | 35 TR / 44 HP |
| VRV-4 | (41300, -16800) | outside the E glazing | 31 TR / 39 HP |
- Total 8 FCU + 6 TA + 1 KU = 103.1 TR load, 118 unit TR, 47,200 CFM.
### Kitchen
- Hood H-01 is 22'-5" x 5'-10", underside +6'-6", with a 9,000 CFM canopy. MAU-01 is front make-up; KEF-01 exhausts through 3 rear spigots to the KE-1 riser.
- Aisle minimum 3'-6" (cook line 4'-0"). K14-K04 is 2'-9": FAIL, OWNER OPEN. No space for a combi oven.
- SS dado to 7'-0". Work top 2'-10".
### Pods, pond, levels
- Pod floors: P1/P2 +1'-6", P3 +2'-0", P4-P6 +2'-6". Canopy rim 7'-6", crown 8'-0" above each pod floor.
- Pond 2'-0" deep (bed -0'-9", water +1'-3"), 150 x 50 limestone coping. Hall FFL +0'-6", walkway +1'-0".
### Scales (R6)
| Sheet | Scale |
|---|---|
| VP3-13 | HVAC 1:60, GRG edge 1:50, VRV schematic NTS |
| VP3-13A | 1:30 |
| VP3-13B | key plan 1:30, cook line 1:20 |
| VP3-11F, 11G | 1:40 (11G details 1:20) |
| VP3-11H | 1:25 (details 1:20) |

## 3. Code map
### Folders and build
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\`.
- Build: `"A:/AUTO CAD/cadkit/.venv/Scripts/python.exe" run.py 13 13A 13B 11F 11G 11H`. Output goes to `<code>/<code>_<NAME>.{dxf,dwg,pdf}` plus `_QC.json`.
- JPG export: `fitz.open(pdf)[0].get_pixmap(dpi=150).save(jpg, jpg_quality=90)` into `Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.
- sheetlib (read-only):
  - `K.sheet(num, drawing, scale_txt, notes, status, scale=)`, `K.Mini(px, py, scale)`, `P()`.
  - `tp`, `table(d, x, y, title, headers, rows, widths, aligns, h, row_h, bold_last)`, `para`.
  - `K.finish`, `K.human(d, x, y, k, label)`, `K.north`, `K.scalebar`.
  - R6: TB_SHIFT=41 (no title column), drawing area about 811 x 574 mm, MIN_TXT 2.5 enforced.
### sheets_d.py (shared file; edit only s13*, _s13*, s13a, s13b)
- Data:
  - `S13_FCU` (tag, rooms, position, duct), `S13_FCU_PTS`, `S13_TRUNKS`, `S13_SLOT`, `S13_POD`, `S13_COLS`.
  - `S13_VRV`, `S13_SERVES`, `S13_WHERE`, `S13_SHORT`, `S13_NOAC`, `S13_NOCOOL`.
  - `S13_HOOD`, `S13_KE*`, `S13_MUA`, `S13_EF`, `S13_ROOF`.
  - Flags: `S13_GRG_SUPPLY=True`, `S13_POD_RIM=False`, `S13_COVE=True`.
- Functions:
  - `_s13_calc()` builds zones (nearest slot, pods excluded, ADPI cap) and calculates loads, CFM, slots and the return.
  - `_s13_pair_vrv()`, `_s13_vrv_tr`, `_s13_cu` (dashed copper), `_s13_chase`.
  - `_s13_blocks`, `_s13_draw(d, tf, kk, clip, labs, key)`.
  - `_s13_lab(..., h=2.5, reach=13)` is the label placer; it avoids `d._s13_boxes`.
  - `_s13_cove_section(d, ytop, yt_, ox_)` (GRG edge detail), `_s13_vrv_schematic(d, C, xs, y0)`.
- What each sheet draws:
  - `s13()`: plan via `K.Mini(-10, 568, 60)`, AC schedule `table(d, -20, 138, ...)` with 11 columns and the LOCATION column dropped (rows `r_[:2]+r_[3:]`), legend at x 672-691 (rows 7 mm apart), notes `para(d, -20, 60)`, cove section `(yn_, 527, ox_=680)`, `K.north(725, 385)`.
  - `s13a()`: 1:30 plan, `ox, oy = P(15, 566)`, `_s13a_chains` (68 chain dims), `_s13a_aisles` (6 aisles), room labels (rooms under 60 sq ft show area only), room schedule `table(0, 245)`, checks `para(290, 245)`.
  - `s13b()`: equipment `table(-20, 566)` with widths [16, 66, 110, 58, 52, 46] and row_h 4.7; key plan `P(15, 372)` with `_s13a_flow`; `_s13a_cookline(d, 395, 400, kx=600, ky=545)` (1:20, human figure, aisle dimension).
  - Data for 13A/13B: `S13A_USE`, `S13A_H`, `S13A_RUSE`, `S13A_ALL`, `S13A_STATIONS`, `S13A_ROOMS`, `S13A_HOT`.
### sheets_g2.py (mine)
- Executes the source `plan3_sections_R185\A202_sections_R185.py` (read-only) from `def zone_text` up to `if ONLY in`, after string replacements:
  - "RIBS SPRING" becomes "GRG AT WALL"; the POD 3 label moves; RCC slab, GRG and rooflight texts are updated.
  - Source details are rescaled with `x0 * (S / 20.0)` so they stay at 1:20.
- Patched constants:
  - `SK.ROOF/SOFF`, `V.VAULT`.
  - `V.SPR` = hall + 6706.
  - `V.CAB_LIP/FAS/DOME` = 2286 / 75 / 77.
  - `R.CAP_*`.
- R6: `SK.Sec.text` is wrapped once (`_g2min`) to give `max(h, 2.5)`.
- `_page(code, title, sc, main, pos, figures, details, fname)` draws 6'-0" human figures and a legend (rcc, timber, stone_cut, water, membrane); the 4 NOTES go in the title block.
- Sheets:

| Function | View | Scale | Position | Details | Output name |
|---|---|---|---|---|---|
| s11f | section_C | 40 | (71, 360) | none | SECTION_CC |
| s11g | section_E | 40 | (30, 352) | bridge (70, 158), bridge_cross (492, 158) | SECTION_EE |
| s11h | section_F | 25 | (-10, 375) | ramp_cross (61, 122), entry (430, 150) | SECTION_FF |

- `run.py` picks up the sheets_g* files automatically.

## 4. Traps that cost time, and their fixes
- **Shared sheets_d.py:** other chats edit it at the same time. Re-read before every edit, use exact-string replacements (Python `assert s.count(a)==1`), never line-number sed, never rewrite the whole file.
- **Heredoc quoting:** `\\"` inside raw strings breaks heredoc edits. Do the replacement on a slice in Python instead.
- **DXF block-lift for sections failed:** DIMENSIONs did not import, and the coordinator rejected "note only" owner values. Always use the exec-the-source method (as sheets_g1 does).
- **Memory:** run one build at a time. A MemoryError once killed a build; run long builds in the background.
- **SendMessage:** a call batched with other calls can be blocked by the auto-mode classifier. Send it alone.
- **Old background tasks:** a stale background build/sed can keep running across a context summary. Stop it, then rebuild.
- **Pod slots removed:** FCU-3 and FCU-8 slots were then overloaded. Fixed with the tower ACs plus the zone cap.
- **ADPI:** cove sidewall throw failed ADPI, so the owner moved supply to the GRG edge.
- **Short circuit:** supply and return together caused short-circuiting, so the return went low (+8'-0" cove soffit).
- **Ventilation rows:** many ventilation table rows pushed the notes off the frame. Compress them or drop the table.
- **R6 (MIN_TXT 2.5):** every old table at 1.8 mm overflowed. Widen the columns about 1.35x and set row_h 4.7. Drop columns that carry no information (LOCATION).
- **Scale bar:** at 2.5 mm the tick text is always struck by its own lines. Omit it and state the scale in the title.
- **Struck labels:** long labels in small rooms get struck. Shorten them (area only below 60 sq ft); don't move geometry.

## 5. QC and review lessons
- **QC JSON:** `<code>/<code>_<NAME>_QC.json`; the log lines start with `    ('`. Score 10 = no findings.
- **Fix order:** text-overlap, then struck-by-line, then outside-frame. Duplicate-entities costs 0.1 each.
- **13B duplicate:** one duplicate entity is left on 13B. It is not text; the source is unknown (probably the key plan block plus an overlay).
- **Look at the drawing:** a passing QC can still crowd the page. Render the PDF at 45-55 dpi, look, then fix the layout.
- **Placement:** put tables, legends and notes in reserved boxes (`d._s13_boxes`) so the plan labels avoid them.
- **Honest scores:** report open owner items (K14-K04 aisle, combi oven, WC roof structure under VRV-1/2) and never hide them.

## 6. One-pass recipe (minutes)
1. Read this file, the latest owner brief in the coordinator notes folder, and the `S13_*` data block. Change only data for owner value changes.
2. Edit the constants or dicts with an exact-string Python patch (assert count == 1).
3. Run `run.py 13 13A 13B 11F 11G 11H` in the background, one call.
4. Grep the log for `QC` and `^    ('`. Fix each finding by shortening text, moving a block's anchor, or widening a column. Never shrink text below 2.5 mm.
5. Render previews at 50 dpi and check the layout by eye.
6. Export the JPGs at 150 dpi.
7. Report one line per sheet (scale, QC, AUDIT) with the open owner items.
