# Learnings: VP3-10 / 10A plumbing + VP3-14 / 14A pond (VANA Plan 3 R185), 18 Dec 2026

## 1. Owner rules and preferences
- Colours (owner, from his Aurelia ws2 F3 plumbing drawing): "BLUE COLD WATER RED HOTWATER PURPLE SOIL PIPE GREEN WASTE PIPE". Kitchen waste is a third system, drawn orange.
- "WASTE PIPE ARE SEPERATE SOIL PIPE SEPERATE AND COLD AND HOT". Soil, washroom waste and kitchen waste never mix above ground. They join only in MH / IC / GT.
- "Purple pipe only from wc and urinals".
- "WASHRROM WASTE PIPES WILL BE DIFFERENT FROM KITCHEN BOTH WILL BE DIFFREMT".
- "IN KITCHEN SEPEARTE DISH WASHING AND FOOD MAKING PIPELINES SEPERATE WASTE PIPE". Two pipes, each with its own inlet to GT-1.
- "SEPERATE MALE FEMALE AND ACCESSIBLE SOIL PIPE LINE". Accessible soil may run through the wall chase.
- Nahani trap rules:
  - At every WC, every basin and each urinal.
  - "DOUBLE VANITY BASIN SHARE NAHANI TRAP".
  - "1st place nahani trap under the basins".
  - "WC AND SHOWER NAHANI TRAP ARE IN CORNER OF VERY SPACE".
  - Urinal traps go below the urinal.
  - "YOU CAT GIVE WASTE PIPE NAHANI TRAP INSIDE WALL": a trap is always on the floor, never in a wall.
  - Owner asked for trap-to-trap chaining with "MAXIMUM 3 INLETS ... ONE OUTLET". For code compliance (one trap per fixture, NBC Part 9 / IS 1742) this is drawn as each trap outlet joining by a WYE on the next trap's outlet pipe, max 3 per group. Never trap into trap.
- "CONNECT COMMON WASHBASIN AND WOMEN WASHROOM WASTE PIPE TO WOMEN WASHROOM GULLY TRAP".
- Water supply:
  - "Hot and cold water supply will also come separate from roof outside building and travel through wall".
  - One CW + HW down-take pair per zone: DT-1 guest WCs, DT-2 BOH, DT-3 kitchen.
  - "STAFF WASHROOM SOIL AND WASTE PIPE WIL ALSO EXIST WHERE BLUE AND RED WATER SUPPY IS THERE": stacks sit beside the zone's down-takes on the same outside face.
- Nothing may block the ramp. Owner asked "WHY 1 FLOAT VALVE COMING IN THE WAY OF RAMOP".
- Pond:
  - "make the pond boundraris seamlessly flowy not like this breaking on every point".
  - The edge wraps the water arm between the two south pods in a U (owner's red sketch).
  - "make the border thin". Coping narrowed to 150 (owner: "Narrow to 150").
- Sheets (round orders R3–R6):
  - Split two-drawing sheets onto two pages (xx / xxA).
  - Less write-up: max ~5 short notes per page.
  - One legend per page, listing only the symbols used.
  - Drop non-essential tables.
  - Enlarge the drawings; text ≥ 2.5 mm.
  - A 6'-0" figure in every section.
  - Monochrome portfolio palette; plumbing colours are the only accents.
- General: ft-in units; everything a block; mark ASSUMED / OWNER OPEN. R185 DXF is read-only.

## 2. Values and standards used (all ASSUMED unless R185)
- Pipe sizes:
  - CW/HW down-takes 25, fixture drops 15.
  - Soil 100 (WC 100, urinal 50 branch).
  - Branches: basin 40 (uPVC/PP, no bottle trap), shower 50.
  - Nahani 100 x 75 outlet; washroom waste collectors 75.
  - Kitchen waste 75-100 (PP-HT).
  - Vents 75, terminating 600 above the roof. Site sewer 150.
- Falls and inverts:
  - Falls 1:40 for 50-100 mm pipes, 1:80 for the 150 sewer.
  - Invert at each run head -450 below FFL; IL = head - L/40.
  - GT-1 out = in - 75.
  - The drainage-runs table is computed in s10 (inv_rows).
- Traps: 18 nahani + 3 kitchen gullies (KG) = 21. Water seal 50 min (IS 1742). Wet floors fall 1:100 to the nahani. Waterproofing up 150 at walls, 1800 in showers.
- Water:
  - Mains -> UG sump 10,000 L -> transfer pumps 1W + 1S -> OHT 5,000 L (float cut-off).
  - HW from a roof solar / heat-pump store.
  - Wash-up HW = DT-3; VP3-09 geyser K10 to be dropped (one source).
- Chambers:
  - MH-1 (1200,-8250) and IC-1 (1200,-7870) west of the BOH block.
  - MH-2 (19000,900), MH-3 (26200,-1100), GT-1 1000 L (16500,900), IC-3 (25600,-1100).
  - Pond drainage goes to new MH-4 (civil); MH-3 is too high.
- Stacks (model mm):
  - SVP-1 (26050,-1650), SVP-3 (26350,-1650), SVP-4 (23800,-1800), WP-1 (25600,-1450).
  - SVP-2 (4030,-7750), WP-2 (2803,-7750), KP-1 (16500,150).
  - DT pairs (CW, HW): G (28150,-1700)/(28400,-1700); B (3400,-7750)/(3700,-7750); K (18200,150)/(18500,150).
- Materials: CW/HW CPVC SDR 11 (HW insulated 13); soil uPVC SWR Type B; waste Type A; kitchen PP-HT; site sewer uPVC SN8 / RCC NP2.
- Colours: SOIL_RGB (150,72,160), WASTE_RGB (78,170,72), KWASTE_RGB (204,112,36). Pond drainage is brown (150,98,58).
- Pond levels and geometry:
  - Water +1'-3" and coping +1'-6" (R185 NOTE). Bed -0'-9" (pebble top). Depth 2'-0" (610). VP3-14 is the source for pond levels.
  - WF-01 lip +2'-9", step +2'-0". Island cap +2'-0".
  - Edge build-up: 150 RCC upstand with a cast 75 W x 150 channel, 25 open slot, SS 316 lip angle, 150 x 50 limestone coping. Shell RCC M30 to IS 3370, 250 raft.
  - Balance tank 1.8 x 0.9 m plan (R185) x 1.5 m deep (ASSUMED).
  - Make-up CW 15 float valve ~0.3 L/s, ~1.1 m³/day; air gap 30 (≥ 2 x bore, NBC Part 9).
  - Pump 11 L/s; 2 sand filters 900 dia; UV 40 m³/h. WF-01 sheet 9 mm at 17 head, 6 L/s.
- Scales (R6):
  - VP3-10 plan 1:60, via a configure wrapper: S=60, X0=394, Y0=-31780 (sewer route kept on the sheet).
  - VP3-10A views 1:20, D1 1:10.
  - VP3-14 plan 1:30 (R crop (18800,-21950,35000,-8300), PA (-20,122)).
  - VP3-14A sections S1/S2 1:20, S3/S4 1:25, details D1/D2 1:5, D3/D5 1:10, D4/D6 1:25. 1:10 sections do not fit: about 925 mm needed vs 811 available.

## 3. Code map
- Folder: `A:\AUTO CAD\projects\fine_dine_options\plan3_sheets`. Python: `A:/AUTO CAD/cadkit/.venv/Scripts/python.exe`. The system python has no ezdxf.
- `sheets_c.py` (shared file):
  - `FIXT_TYPE`, `MH`, `S10_OBS`.
  - `_s10_tag`: clear-spot label plus leader.
  - `_s10_enlarge(d, reg, key, at, src=None, sc=50)`: copies the P- network from the src msp into a block, scaled. const_width x sc/50.
  - `_s10_blocks`: blocks VS-NT, VS-CO, VS-TUN, VS-AAV, VS-GT, VS-VENT.
  - `_s10_schematic`: no longer called.
  - `S10A_VIEWS`, `S10A_TAGS`, `_s10_d1(d, px, py, sc)`: nahani detail.
  - `_s10a(src, fix, rgb)`: builds VP3-10A.
  - `S10_NOTES`.
  - `s10()`: builds VP3-10, then calls `_s10a`, so one call gives both pages. SHEETS "10" and "10A" both map to s10.
- `sheets_e.py` (VP3-14 only, owned):
  - `_smooth(poly, sigma=2.5)`: Gaussian ring smoothing, max drift about 190 mm.
  - `_spl`: closed C1 SPLINE via ezdxf `global_bspline_interpolation`.
  - `_pond_raw()`: R185 room outline unioned with the L-WATR-EDGE arm hatch between the pods.
  - `_pond()`, `plan()`, `plan_text()`.
  - Section and detail functions: `s1_edge`, `s2_cascade`, `s3_island`, `s4_tank`, `d1_slot`..`d6_sump`. All use `Sec(d, px, py, scale)`.
  - Data: `SPEC`, `PEN`, `ELEC`, `legend()`, `S14_NOTES`.
  - `s14()` builds the plan page (scale 30, global PA/R). `s14a()` builds sections and details (scale 50).
- Build (run in the background; s10 takes about 4-5 min including the AutoCAD pass):
  - `cd plan3_sheets && python -c "import sheets_c; sheets_c.s10()"`
  - `python -c "import sheets_e; sheets_e.s14(); sheets_e.s14a()"`
  - Output goes to the VP3-xx/ folders: DXF, DWG, PDF, `*_QC.json`, `*_preview.png`.
- JPG export: PIL, thumbnail (2400,2400), quality 92, to `C:\Users\RISHI JAIN\Videos\raw & rested\VANA_PORTFOLIO\plan3_sheets_R185\`.
- What each sheet draws:
  - VP3-10: plan with CW/HW/soil/waste/kwaste, NT/KG, stacks, MH/IC/GT, sewer to the outfall. Fixtures table, drainage runs (inverts), stacks table, materials, notes, legend, BOH riser.
  - VP3-10A: guest WC block, BOH change + WC and wash-up enlarged 1:20, each with a points table. D1 nahani trap section, legend, notes.
  - VP3-14: pond plan (smooth spline edge, 150 coping band, slot, CJ, bays B1-B6, OL/RI/UW, cuts S1-S3, tank). Legend, penetrations, D6 sump, notes, spec schedule.
  - VP3-14A: S1-S4 with 6'-0" figures (K.human, k = 50/section scale), D1-D5, levels table, notes.
- sheetlib (do not edit): `K.sheet`, `K.finish`, `table` (min text MIN_TXT = 2.5), `para`, `tp`, `t`, `K.human`, `K.north`, `K.scalebar`, `K.base`, `K.base_block`, `K.src_inserts`, `K.clear_spot`. The title column has been removed (R6), so notes must be drawn on the sheet itself.

## 4. Traps that cost time
- A name clash between a helper `s10_out` and the dict `s10_out`. Fixed by renaming the helper to `s10_setoj`.
- `S10_DT` is local to s10 and gave a NameError in `_s10a`. Pass static coordinates instead (`S10A_TAGS`).
- Python splice and replace edits:
  - Always assert count == 1.
  - Do not compute offsets before another edit changes the string.
  - Use a unique end marker (`r_ = K.finish(d, "VP3-10"`). `return r_` occurs earlier inside s10 helpers.
- Removing a K.sheet notes list leaves a dangling `])`. Delete the whole list.
- `notes=notes=...` from a regex splice is a syntax error. Always run `import` after an edit.
- Other chats edit sheets_c.py at the same time. Re-read before each edit, use small exact edits, never rewrite the file.
- `_s10_enlarge` copies only LINE, LWPOLYLINE and INSERT. Stack and DT circles must be redrawn on 10A.
- R185 pond room polygon has about 3,900 vertices in 1 mm steps, so a mitred buffer breaks at every point. Smooth first, buffer with join_style=1, then draw as SPLINE. Overall dims must use the raw R185 bounds, not the smoothed ones.
- Text bumped to 2.5 mm needs:
  - `_s10_tag` h=2.5;
  - tag spreading with `text_width(..., 2.5 * K.S) + 4`;
  - wider table columns;
  - shortened table cells, e.g. "uPVC / PP", and "NAHANI FLOOR TRAP" via `.split(" (")[0]`.
- After R6, K.RIGHT_X and TITLE_Y no longer match the frame. Use explicit paper x: right column at 708 for 1:60, 665 for 10A, 535-630 for 14. North arrow text overflows past about x 760, so place the north arrow at x ≤ 705.
- With scale changes PA/R are module globals in sheets_e. Set them inside s14 (`global PA, R`).

## 5. QC and review lessons
- QC 9.5 on VP3-10 is the floor: 2 zero-length lines + 1 duplicate come from the R185 base import and cannot be fixed in the sheet.
- Typical QC hits:
  - text-overlap (table columns, tag rows);
  - text-struck-by-line (labels on pipe runs; move the `near` point);
  - leader-through-text;
  - text-outside-frame (title / north near the right edge);
  - layer-without-lineweight (set K.layer for L-WATR / L-WATR-EDGE on 14A).
- Always look at a downscaled preview (about 1100-1400 px) after each build; QC alone misses crowded tags.
- Earlier reviewer rounds flagged double trapping, missing sizes, stacks away from down-takes, the bar fixtures HOLD, RWP scope, pond depth and level consistency (VP3-02/06 still need -0'-9" bed) and the tank PD-14 dimensions.

## 6. One-pass recipe
1. Check memory `owner-plumbing-convention.md` and this file. Do not edit the R185 DXF.
2. VP3-10:
   - Keep the s10 routing as is: nahani placement rules, wye chaining, collectors, stacks, chambers, invert rows.
   - Sheet via the 1:60 configure wrapper.
   - Bottom band at y 132: fixtures (0), runs (212), stacks (405), materials (555), notes (405,60).
   - Right column x 708: legend (filtered by used INSERT names / line layers), BOH riser. Title at (665,118), scalebar (668,92), north (700,45).
3. VP3-10A comes from the same call:
   - Views from `S10A_VIEWS` at 1:20, points table each, tags spread above or below the frame, overall dims.
   - D1 at 1:10 at (2,90). Legend at (665,560), notes at (665,440).
4. VP3-14 at scale 30:
   - plan() then plan_text().
   - Legend at (535,575); penetrations at (630,575), with D6 below it; notes at (535,392).
   - Spec table at (-20,112); title at (595,172); north at (705,60).
5. VP3-14A at scale 50:
   - S1 (77,463), S2 (329,463), S3 (612,456), each with K.human.
   - D1-D5 on row y≈300 (titles at 250); S4 at (8,150).
   - Levels table (300,160), notes (520,160).
6. Build once per module in the background. Read `*_QC.json`, fix overlaps, look at the preview, export JPGs and send them. Report scale + QC per sheet in one line.
