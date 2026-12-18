---
name: rishicad-plumbing-water
description: Plumbing, drainage and water-feature sheets for owner restaurant plans - owner colour convention (blue CW, red HW, purple soil, green waste, orange kitchen waste), nahani trap placement and wye chaining, stacks and down-takes, chambers and inverts, falls, pipe sizes, pond levels and edge geometry (VANA VP3-10, 10A, 14, 14A). Use when drawing plumbing layouts, drainage runs with inverts, trap details, the pond plan and sections, or checking owner plumbing rules.
---

# rishicad-plumbing-water

Full learnings: `references/LEARNINGS_plumbing_pond.md`. Related owner memory: owner-plumbing-convention (WC stubs go to outside stacks; Aurelia ws2 F3 colours).

## Owner rules
- Colours (from Aurelia ws2 F3 drawing): BLUE cold water, RED hot water, PURPLE soil pipe, GREEN waste pipe; kitchen waste is a third system, drawn orange. "Purple pipe only from WC and urinals."
- Soil, washroom waste and kitchen waste never mix above ground; they join only in MH / IC / GT. Washroom waste differs from kitchen waste. Kitchen: dish-washing and food-making waste pipes separate, each with its own inlet to GT-1.
- Accessible soil line separate from male and female soil lines; may run through the wall chase.
- Nahani traps: at every WC, basin and urinal. Double vanity basin shares one nahani. First place nahani under the basins. WC and shower nahani in the corner of the space. Urinal traps below the urinal. Never inside a wall: a trap is always on the floor.
- Trap-to-trap chaining (owner asked max 3 inlets, one outlet): drawn as each trap outlet joining by a WYE on the next trap's outlet pipe, max 3 per group. Never trap into trap (one trap per fixture, IS 1742 / NBC Part 9).
- Washbasin and women's washroom waste connect to the women's washroom gully trap.
- Water supply: hot and cold come separate from roof outside the building and travel through the wall. One CW + HW down-take pair per zone: DT-1 guest WCs, DT-2 BOH, DT-3 kitchen. Staff washroom soil and waste stacks sit beside the zone's down-takes on the same outside face.
- Nothing may block the ramp (a float valve in the ramp path was rejected).
- Pond: boundary seamlessly flowing, not breaking at every point; edge wraps the water arm between the two south pods in a U; border thin; coping 150 mm.

## Values (ASSUMED unless R185 says otherwise)
- Pipe sizes: CW/HW down-takes 25; fixture drops 15; soil 100 (WC 100; urinal branch 50); basin branch 40 (uPVC/PP, no bottle trap); shower 50; nahani outlet 100 x 75; washroom waste collectors 75; kitchen waste 75-100 (PP-HT); vents 75, terminating 600 above roof; site sewer 150.
- Falls: 1:40 for 50-100 mm pipes; 1:80 for 150 sewer. Invert at each run head -450 below FFL; IL = head - L/40. GT-1 out = in - 75. Wet floors fall 1:100 to nahani.
- Traps: 18 nahani + 3 kitchen gullies = 21. Water seal 50 min. Waterproofing up 150 at walls, 1800 in showers.
- Water: mains to UG sump 10,000 L; transfer pumps 1 working + 1 standby; OHT 5,000 L with float cut-off. HW from roof solar or heat-pump store. Wash-up HW = DT-3; geyser K10 dropped (one source).
- Chambers: MH-1 (1200,-8250), IC-1 (1200,-7870) west of BOH; MH-2 (19000,900); MH-3 (26200,-1100); GT-1 1000 L (16500,900); IC-3 (25600,-1100). Pond drainage to new MH-4 (civil); MH-3 too high.
- Stacks (model mm): SVP-1 (26050,-1650), SVP-3 (26350,-1650), SVP-4 (23800,-1800), WP-1 (25600,-1450), SVP-2 (4030,-7750), WP-2 (2803,-7750), KP-1 (16500,150). DT pairs CW/HW: G (28150,-1700)/(28400,-1700); B (3400,-7750)/(3700,-7750); K (18200,150)/(18500,150).
- Materials: CW/HW CPVC SDR 11 (HW insulated 13); soil uPVC SWR Type B; waste Type A; kitchen PP-HT; site sewer uPVC SN8 / RCC NP2.
- Colours: soil (150,72,160); waste (78,170,72); kitchen waste (204,112,36); pond drainage brown (150,98,58).
- Pond: water +1'-3", coping +1'-6", bed -0'-9" (pebble top), depth 2'-0" (610); VP3-14 is the level source. WF-01 lip +2'-9", step +2'-0"; island cap +2'-0". Edge build-up: 150 RCC upstand with cast 75 x 150 channel, 25 open slot, SS 316 lip, 150 x 50 limestone coping. Shell RCC M30 to IS 3370, 250 raft.
- Balance tank 1.8 x 0.9 m plan x 1.5 m deep (ASSUMED). Make-up CW 15 float valve ~0.3 L/s; air gap 30 (2 x bore, NBC Part 9). Pump 11 L/s; 2 sand filters 900 dia; UV 40 m3/h.
- Pond depth conflict to resolve: VP3-02/06 show 3'-3" bed, VP3-14 shows 2'-0". Pond depth is OWNER OPEN.

## Scales
- VP3-10 plan 1:60 via configure wrapper S=60, X0=394, Y0=-31780 (sewer route kept). VP3-10A views 1:20, D1 1:10.
- VP3-14 plan 1:30. VP3-14A sections S1/S2 1:20, S3/S4 1:25, details D1/D2 1:5, D3/D5 1:10, D4/D6 1:25. 1:10 sections do not fit (about 925 mm needed vs 811).

## Code map (VANA)
- `sheets_c.py` (shared): `FIXT_TYPE`, `MH`, `S10_OBS`, `_s10_tag`, `_s10_enlarge(d, reg, key, at, src, sc)`, blocks VS-NT, VS-CO, VS-TUN, VS-AAV, VS-GT, VS-VENT, `S10A_VIEWS`, `S10A_TAGS`, `_s10_d1`, `_s10a`, `S10_NOTES`, `s10()` (builds VP3-10 and 10A). `_s10_schematic` no longer called.
- `sheets_e.py` (owned by pond chat): `_smooth` (Gaussian ring smoothing, sigma 2.5), `_spl` (closed C1 SPLINE), `_pond_raw` (R185 room unioned with L-WATR-EDGE arm), `plan()`, `plan_text()`, sections `s1_edge`, `s2_cascade`, `s3_island`, `s4_tank`, details `d1_slot`..`d6_sump`, `SPEC`, `PEN`, `ELEC`, `legend()`, `S14_NOTES`; `s14()` plan (global PA, R) and `s14a()` sections and details.
- Build: `cd plan3_sheets && python -c "import sheets_c; sheets_c.s10()"` and `python -c "import sheets_e; sheets_e.s14(); sheets_e.s14a()"` (background; s10 about 4-5 min).
- Export JPG: PIL thumbnail (2400, 2400), quality 92.

## Traps
- Pond room polygon has about 3,900 vertices in 1 mm steps: mitred buffer breaks at every point. Smooth first, buffer with join_style=1, draw as SPLINE. Overall dims use raw R185 bounds, not smoothed.
- `_s10_enlarge` copies only LINE, LWPOLYLINE, INSERT: redraw stack and DT circles on 10A.
- Name clash between helper `s10_out` and dict `s10_out`: renamed `s10_setoj`.
- S10_DT local to s10 gave NameError in _s10a: pass static coordinates.
- Python splice edits: assert count == 1; use unique end marker; delete a whole notes list if removing it (dangling `])`).
- Text at 2.5 mm needs tag h=2.5, spreading with text_width + 4, wider columns, short cells ("uPVC / PP").
- North arrow text overflows past about x 760: place at x <= 705.
- PA and R are module globals in sheets_e: set them inside s14 with `global PA, R`.
- QC 9.5 is the floor on VP3-10 (2 zero-length lines and 1 duplicate come from the R185 base).
- Layer lineweight: K.layer for L-WATR and L-WATR-EDGE on 14A.

## Recipe
1. Check the owner colour and trap rules above; do not edit the R185 DXF.
2. VP3-10: keep s10 routing (nahani rules, wye chaining, collectors, stacks, chambers, invert rows). Bottom band at y 132: fixtures, runs, stacks, materials, notes. Right column x 708: legend and BOH riser. Title (665,118), scale bar (668,92), north (700,45).
3. VP3-10A from the same call: views at 1:20, points table each, D1 at 1:10 at (2,90), legend (665,560), notes (665,440).
4. VP3-14 at scale 30: plan and plan_text; legend (535,575); penetrations (630,575) with D6 below; notes (535,392); spec table (-20,112); title (595,172); north (705,60).
5. VP3-14A at 50: S1 (77,463), S2 (329,463), S3 (612,456) with human figures; D1-D5 row near y 300; S4 (8,150); levels table (300,160); notes (520,160).
6. Build, read QC JSON, fix overlaps, look at preview, export JPGs, one-line report per sheet.
