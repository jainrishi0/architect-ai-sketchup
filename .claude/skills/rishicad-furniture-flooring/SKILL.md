---
name: rishicad-furniture-flooring
description: Furniture layout, seating clearances, schedules, flooring and finish-detail sheets for owner restaurant plans (VANA VP3-05, 05A, 06, 06A) and the FWD-V01..V06 furniture working drawings (pod, booth, host stand, server station). Use when laying out seating and tables with 10-12 in clearances, dimensioning furniture L x W, building the finish/flooring plan and detail sheets, or drawing pod and booth furniture in CAD style.
---

# rishicad-furniture-flooring

Full learnings: `references/LEARNINGS_furniture_flooring_fwd.md` (seating, finishes, FWD-V sheets, code map, traps).

## Owner rules
- CAD style, not diagrams. Never plain circles or rectangles. Real profiles: bullnose cushions, tapered or raked legs, plinths with toe recesses, kick plates, caps, piping, channels. "Never every use circle rectangle only."
- Dimension everything: every item on VP3-05 gets L x W along its own axes; aisles dimensioned.
- Overlaps are blunders. Inspect every plotted PNG, not only the QC score.
- Clearances: seat front to table edge 10"-12", uniform at every seat, knee zone under table. Pod kerb and banquette ring are fixed: get clearance by shrinking tables.
- Pod canopy: rim U/S 7'-6", crown 8'-0" above pod floor; pendant bottom 2'-6" above table; note "verify headroom vs NBC Part 3 (authority), OWNER OPEN".
- Covers counted 1 per cushion, chair or stool; host-stand chair is staff seating. 99 covers (owner min 100 OPEN).
- Aisles at least 3'-0" (house rule, ASSUMED); residual at least 1'-6" where a loose chair faces.
- Human 6'-0" figures in sections, elevations, isometrics; not in 1:2 to 1:10 build-ups.

## Values
- R185 block scale 1.15 on every pod and booth INSERT.
- Pods P1-P6 (VANA-POD-n), block-local radii: seat front 720, back 1251, rail 1327; model radii seat front 828, back shell 1439, rail 1526; table model r 654 reduced to r 571.5 (3'-9" dia); span 276 deg; P5 has 9 cushions.
- Booths B2-B4 (VANA-BOOTH-n): seat front model 741; table about 4'-0" reduced to 3'-2" (965 dia); span about 176 deg; 5 cushions plus 3 loose chairs. Booth B1 as pod radii, table 3'-9".
- Clearance rule in code: `_S05_CLEAR = 254` (10"); `_s05_new_rt(rf) = round(2*(rf-254)/25.4)*25.4/2` (table diameter to whole inch).
- Item sizes: VANA-CHAIR 562 x 580; VANA-BARSTOOL 472 x 480 (base 470 dia); HOST-STAND 1829 x 762; SERVER-STATION 1219 x 457 (2 nos).
- Assumed heights: seat +470 chair / +460 banquette; table +762; banquette back +865; chair top rail +845; bar stool seat +760, short back top +1015, footring +300; host stand top +1050, staff shelf +900; server station top +900, upstand +1000.
- B3 and B4 shifted 150 mm east (SHIFT_X) so B2-B3 clears 3'-0" (OWNER OPEN).

## Finishes
- Micro-concrete with PU throughout (owner); bar engineered oak to the curve; decks and bridge FSC teak 140 x 21; pond bed pebble in resin.
- Codes: F1 FOH MC; F2 oak; F3 wet MC R12/R11; F4 deck; F5 cold room; F6 pond bed.
- Finish zone 63 mm (2+6+2+53); wet rooms 103 (slab recessed 40).
- Slip: BOH R12, WCs R11, FOH PTV >= 36.
- Gullies: one per bay of 5 m x 5 m or less, falls 1:100.

## Scales
- Whole-site plans 1:60 (VP3-05, 06): `K.S, K.X0, K.Y0 = 60, 394, -33417`.
- 05A: pod and booth part plans 1:20, bar 1:50, minis 1:30. 06A: D1-D8 at 1:5; D5 pond edge at 1:5.
- FWD: V01/V02 1:5 (detail 1:2); V03 booth 1:15 (detail 1:5, iso 1:15); V04 pod 1:25 (detail 1:5, iso 1:30); V05 host stand 1:10 (iso 1:12); V06 server station 1:10 (iso 1:8). Height checks at 1:25.

## Code map (VANA)
- `sheets_b.py` s05 ("plan" = VP3-05, "parts" = 05A): helpers `_s05_seatgeo`, `_s05_retable`, `_s05_part`, `_s05_mini`, `_s05a_local_box`, `_S05_TAGS`. `_s05_retable(d)` edits the table circle radius inside the sheet's own copy of pod and booth blocks (R185 untouched); call before K.finish.
- `sheets_c.py` s06 (plan) and `_s06_detail_page` (06A): `_s06_details`, `_s06_pond_edge`, `_s06_tag`, FINISHES list.
- FWD engine: `furniture_wd\vs_geom.py` (solids, painter's algorithm, slice_x), `vs_items.py` (chair, stool, banquette, table, booth, pod, host_stand, server_station), `vs_sheet.py` build(cfg), `gen_chair/stool/booth/pod/host/server.py`. Shared `fwd_common.py` in `A:\AUTO CAD\projects\furniture_working_drawings`.
- FWD build: `python gen_X.py` (5 s DXF); `python prev.py <dxf> <png> <dpi>` quick preview; `python qc_all.py chair stool booth pod host server` for AutoCAD pipeline. Take `furniture_working_drawings\.build.lock` (mkdir) first.
- Build 05: `run.py 05` (8-10 min). Use `bash scratchpad/rb.sh 05` retry wrapper if other chats break the import.

## Traps
- Hidden-line by piece depth gave see-through parts; use face-level culling with plane-depth comparison.
- Cushion crown loop twisted: resample from a fixed start point east of the centroid.
- Spline overshoot on long straight runs: split runs where a segment is over 3x median; spline only when the run bends over 3 deg.
- GEOS TopologyException on unions: `make_valid(...).buffer(0)` fallback.
- Canopy in plan hid seating: mark part "overhead" and draw dashed.
- Slow builds: `_s05_freeze` / `_s06_freeze` cache own_obstacles once.
- AR-SAND dots do not plot: use custom USER stipple.
- Text growth to 2.5 mm: widen table columns, increase leader pitch, size tag boxes from real text height.
- Shared sheets_b/c are edited concurrently: exact replacements only.

## Recipe
1. Check owner values (clearance 10", canopy 7'-6"/8'-0", 2.5 mm text, no title column).
2. VP3-05: 1:60 wrapper; K.base for structure and furniture (grey); shift B3/B4; L x W dims for every item; furniture tags then cover tags; one schedule (2 columns, 2.5 mm); aisle table; `_s05_retable(d)`; K.finish.
3. VP3-05A: pod P5, booth B2 at 1:20 with clearance dims; bar 1:50; minis 1:30; finish schedule; retable.
4. VP3-06: finish fills, brass edges, joints, skirting, gullies; band with finish schedule, one legend, thresholds table; north at (740, 62).
5. VP3-06A: D1-D4 at 165 mm pitch, D6-D8 at x 42/235/450, all 1:5; D5 pond edge at (145, 235); build-up schedule at (520, 250).
6. FWD per item: model in vs_items with real profiles, gen cfg from an existing gen file, `gen_X.py`, `prev.py`, `qc_all.py X`, fix overlaps, export JPG.
7. Report one line per sheet: scale and QC.
