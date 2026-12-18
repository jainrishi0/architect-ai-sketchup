# LEARNINGS: VANA Plan 3 (R185) lighting, electrical, raceway, isometric

Sheets: VP3-08 lighting layout, VP3-08A looping to light, VP3-09 looping to DB, VP3-09B DB schedule (new in R6),
VP3-09A raceway + power points, VP3-11P isometric. Session date 2026-12-18. Facts only.

## 1) Owner rules and preferences

### Lighting
- VP3-07 RCP is the lighting source of truth. 08, 08A and 09 read the built VP3-07 DXF; they never re-place fittings.
- Booths: "only 1 light on the seating" was rejected. Fix: 2 × 10 W 36° flush downlights per booth, in the C1-B
  bulkhead soffit over the bench. 6 total.
- Pods: "why only 1 down light in pod". The single off-centre downlight was replaced by a ring of 3 × 5 W pinholes
  (type PH, block S07-PH) at r 1000 mm. "Not 6 downlight in pods": 3, not 6.
- Pods use three layers: "should have ambient direct and task light". Ambient = rim cove (10 W/m). Direct = 3
  pinholes. Task = pendant, its bottom 2'-6" above the table.
- Pod height: "total height of pods should remain between 7 to 8 feet". "Its a private space": keep it intimate.
  Used: rim 7'-6", crown 8'-0" above each pod floor. The bulkhead stops 1'-6" short of each pod rim.
- "All light are flushed in GRG like pop lights". Labels say flush trimless in GRG.
- "Few dark areas are there fix and arrange few lights in line or rhythm so the ceiling looks good". Done in VP3-07
  (the RCP chat); the dark check now passes.
- "Fix walkway". The walkway lux check must count the soffit DLs as well as the vault DLs.

### Electrical
- "Separate DB for kitchen and restaurant".
  - KDB = kitchen + BOH lighting, BOH emergency, kitchen power, BOH sockets, EF fans.
  - LDB = restaurant lighting.
  - FDB = restaurant power.
  - MDB = incomer + IT / fire alarm / HW back-up.
- HVAC: 4 VRV systems, 118 TR total.
  - VRV-1 27 TR, staff WC roof (4980,-5760).
  - VRV-2 25 TR, guest WC roof (25950,-4850).
  - VRV-3 35 TR, south glazing (23700,-21700).
  - VRV-4 31 TR, east glazing (41300,-16800).
  - Roof units: IP65 isolator, +9 m riser added to the voltage-drop length.

### Sheet look (owner + coordinator)
- "Less write-up, legends only few important things". At most 5 short notes per page. A legend shows only the
  symbols on the page. No commentary tables.
- R6: "enlarge plans more as well as legends and all ... can't read it".
  - Plans at 1:60. MIN text 2.5 mm everywhere, view titles 5 mm, legend text 2.5–3 mm.
  - Essential tables only. Never shrink text to make a table fit: drop the table and say so.
- Units ft-in. Every item a block. Curves are arcs. Mark anything not derivable as ASSUMED.
- Mobile viewing: send JPGs around 1600 px, plus a zoomed crop of the plan, not full-size previews.

## 2) Values and standards

### Lighting
| Code | Fitting | Load |
|---|---|---|
| DLV | vault downlight | 30 W, 3000 lm, 30° beam, mounted S07_MH['C1'] = 7.0 m |
| DL | soffit downlight | 10 W, 900 lm, 60° at 2.44 m (36° only for booth DLs) |
| PH | pinhole | 5 W, 400 lm, 18°, 2.39 m |
| PD | pendant | 8 W |
| PNL | LED panel 600×600 | |
| VP | vapour-proof | |
| MIR | mirror light | |
| TL | table lamp, cordless | 0 W, not circuited |
| LANT | lantern | |
| UPL | uplight | |
| UW | underwater spot, 12 V SELV | |
| DECK | deck marker | |
| STEP | step light | |
| EML | emergency light | |
| EXIT | exit sign | |

- Cove loads (COVE07 classes): COVE 12 W/m, UP 14 W/m, POD 10 W/m, STRIP 6 W/m.
- Circuits: at most 10 points and 800 W per circuit, even split. DECK + STEP are one group; handrail is sub 3.
- Totals: 224 ceiling fittings, matching the VP3-07 DXF. LDB 32 circuits, KDB 9 lighting circuits, 5962 W lighting.
- Dark check (direct light on walkable floor; share of floor below half the target):

| Area | Below half target |
|---|---|
| Hall | 0.1 % |
| Bar | 1.8 % |
| Walkway | 2.1 % |
| Foyer | 0 % |
| Lounge | 0 % |

### Electrical
- Maximum demand 146 kW. Incomer 320 A, 3.5C 300 sq mm Al.
- VRV_KW_TR = 1.0, IDU_KW = 5.0, HVAC_TR = 118, VRV_RISE = 9.0 m.
- Voltage-drop limits: 5 % power, 3 % lighting.
- Protection: RCBO 30 mA on BOH, WC and landscape circuits. Emergency MCBs locked ON. Pond pump IP68, 16 A RCBO.
  SELV transformer in the pump pit.
- MDB own-ways imbalance 3.0 / 1.5 / 0.7 kW (one 3 kW HW heater). Overall balanced, within 4 %.
- Raceway: floor raceway 4"×2" with ≥ 1" screed over the lid. Ceiling tray 12"×2" for sub-mains.
- Mounting: WC socket 3'-11" AFFL, IP44. Bar point under the counter at 1'-6". Floor box flush, lid inlaid.
- Wi-Fi AP: on the ceiling with PoE; on the rib soffit at IP65 near the pond.

### Scales
- R6 plan scale 1:60: K.S, K.X0, K.Y0 = 60, 394, -33417.
  - PLAN_BOX (1500,-23000,43000,1600) maps to paper x 18..710, y 174..584.
  - Free bottom band: py 14..160, px -16..788.
  - Free right strip: x 716..788 (used for legends).
- Isometric VP3-11P comes out at 1:50 (picked from 50/60/75/100/125 to fit W 800 × H 525 mm).

## 3) Code map
- `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets\sheets_c.py` (shared file; edit only own functions, with
  small exact edits). Later `def`s override earlier ones: the live functions are the last definitions.
  - `_s08_src()` reads the VP3-07 DXF and filters by `box(*K.PLAN_BOX)`, which drops the legend samples.
  - `_s09_circuits()` groups fittings into circuits and balances phases per DB with `_balance`.
  - `_s09_schedule()` builds the rows and asserts the phase table against them.
  - `_s08_vault_check()` gives direct lux from DLV plus soffit DL and returns the table bottom.
  - `_feeder`, `_prot`, `_tpn`, `_kw` size feeders.
  - `_s09a_vd` returns vmax and sets `d._vd_bottom`. `_s09a_pod` draws the pod raceway section.
  - R6 helpers:
    - `_s60_sheet(code, title, notes)`: 1:60 sheet.
    - `_s60_titles(d, num, name)`: view title 5 mm, scalebar, north at (712,60).
    - `_S60Flow`: band flow; `.put(w, draw->bottom)`, `.new_col()`, `.low`.
    - `_s60_legend(d, x, py, items, title)`: legend in the right strip.
    - `_s60_nozero(d)`: removes zero-length LINEs.
  - Sheet functions:
    - `s08`: lighting plan, schedule, MCB groups, vault check.
    - `s08a`: home runs, circuit list, KDB/LDB board.
    - `s09(page="plan")`: VP3-09 plan with SLD, boards table and max demand.
    - `s09("sched")`: VP3-09B with DB schedule, phase balance, sub-main voltage drop, VRV feeders.
    - `s09a`: raceway and power plan, with floor box / socket / bar / VD / AP / mounting tables and the pod section.
  - SHEETS keys: "08", "08A", "09", "09B", "09A".
- `sheets_g5.py`: `s11p()`, the VP3-11P isometric.
  - Runs `A205_isometric_R185.py` in-process with `V.CAB_LIP, V.CAB_FAS = 2286, 152`.
  - Imports `VP3-11P/_a205_owner.dxf` with the ezdxf Importer, then applies a Matrix44 transform.
  - `_keep()` drops G-* layers, A-ANNO-SYMB, the old titles, north and two struck labels.
  - `_unstrike()` moves struck labels using the cadkit `qc.obstacles`, `qc._text_box` and `qc.CORE`.
  - The second pass drops labels the QC still flags (`_DROP`).
  - `K.human()` adds 6'-0" figures on the terrace, the path and pod 1.
- Build one sheet with a private TEMP:
  `export TMP="$S\kt_09" TEMP="$S\kt_09"; .venv/Scripts/python.exe -u $S/runc.py 09` (runc imports sheets_c only).
  - For the isometric: `python -c "import sheets_g5 as G; G.s11p()"`.
  - Each build takes 1.5–5 min. Run at most 2 in parallel.
- Outputs: `<code>/<code>_<NAME>.dxf/.dwg/.pdf/_preview.png/_QC.json`.
  JPGs go to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185` (PIL, 2400 px, q90).
- Read-only: sheetlib.py, run.py, combine*.py, rooms.py, make_r185.py, the plan3_sections_R185 folder and the R185 DXF.

## 4) Traps and fixes
- VP3-07 legend sample fittings (for example a 7th pendant at x 45525) got counted. Filter by the PLAN_BOX.
  A FLOOR_G+1500 filter dropped 8 uplights.
- Parallel builds raised MemoryError and corrupted kit_plot.scr. Fix: a private TEMP per build, 2 at a time.
- A TEMP dir that does not exist → AutoCAD accoreconsole hangs 600 s (TimeoutExpired). Fix: `mkdir kt_<key>` first.
- An edit made while a build runs gets half-applied. Stop the build (TaskStop + kill runc.py) and rebuild.
- The DB split left a table placed before its rows existed (UnboundLocalError `vrows`). Define the rows first.
- The dark map used 36° for every DL. Use the VP3-07 spec: 60° general, 36° booth only.
- The vault check first counted in-room DLV only and included planting beds. Count every DLV on the walkable floor,
  plus the soffit DLs.
- `tag()` tested collisions at h 1.8 while t() draws at least MIN_TXT. Clamp `h = max(h, K.MIN_TXT)` in tag.
- A flow restarted from `fl.y` overlapped a longer column. Use `fl.low` (the lowest bottom of any block).
- Isometric:
  - `M.transform(...)[:2]` raises TypeError; use `.x/.y`.
  - Track entities by an id() set, not by slicing msp.
  - Masks hid text: re-append the texts so they draw on top.
  - Figures landed on the roof or in water: use path / terrace / pod points and buffer out the pond.
  - An empty hall polygon raised GEOSException.
  - Turned labels: QC tests axis-aligned boxes; laying the labels flat did not clear them.
  - Only a placer that uses the QC's own obstacles and text box works; hand-made boxes kept failing.
  - Labels sitting on dense lines (ramp, deck, boardwalk) have no free spot. They are dropped; the levels are on the
    sections.
- Two zero-length LINEs sit in the shared R185 base (A-FURN at 19425,-8775 and A-EQPM at 12371,-9774). They cost
  QC 0.2–0.4 on every plan. `_s60_nozero(d)` before `K.finish`.
- The north arrow at 760,30 fell outside the frame. Use 712,60.

## 5) QC and review lessons
- The `K.finish` QC score must be 10 and the AUDIT [0, 0]. Read the issues in `_QC.json`, not only the score.
  - text-struck-by-line: weight 0.3 each.
  - text-overlap and text-outside-frame: weight 1.0 each.
- Check every preview PNG yourself. Tables that fill half a page get bigger text (VP3-09B uses 3.5 mm, row 7.4).
- Reviewer scores (R3, before the later fixes): MEP 6.5–7, interior architect 6.5–7, drafting 6.5–7. Their flags:
  - booth and pod under-lighting (fixed);
  - DALI scenes vs MCB-only control (owner decision still open);
  - emergency count to match VP3-12;
  - bar CW and drain on VP3-10;
  - fire pump feeder (owner decision still open).
- Report honestly. List dropped tables and labels: R6 dropped the 09A generic floor-box section and 5 isometric
  level/ramp labels.

## 6) One-pass recipe
1. Make sure VP3-07 is built; it is the fitting source.
2. Use `_s60_sheet` and `_s60_titles` for every plan sheet. Put band tables through `_S60Flow` at 2.5 mm text,
   row 5.2. Put the legend in the right strip with `_s60_legend(d, 716, 580, ...)` using short labels.
   Call `_s60_nozero(d)` before `K.finish`.
3. Make `mkdir kt_08 kt_08A kt_09 kt_09B kt_09A kt_11p`. Build in pairs in the background.
   Grep `QC|Traceback|text-` in each log.
4. Fix the flags: move the struck tag or table, or drop the non-essential one. Rebuild only the failing sheet.
5. Check the previews. Export JPGs to plan3_sheets_R185 (09B and 11P by hand with PIL). Send ~1600 px copies.
6. Report one line per sheet with its scale and QC. Ask the coordinator to add "09B" to the combine.py ORDER.
