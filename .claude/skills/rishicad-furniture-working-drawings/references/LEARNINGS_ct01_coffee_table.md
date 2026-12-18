# LEARNINGS: CT-01 coffee table shop drawings (FWD-04A..E)
Written by the parent furniture session from the CT-01 files, reviews (REVIEW_R4..R15, R26_DECISIONS.md) and my own fix rounds.
Folder: `A:\AUTO CAD\projects\furniture_working_drawings\04_coffee_table`.
Status on 17 Dec 2026: PAUSED. Last fresh score 8.2/10. The R44 items are partial (backups `*_pre_R44.py`).

## 1) Owner rules
- "REACH AND TARGET IS 10 OUT OF 10 AND THEN SHARE ALL 4 SPECAILLY COFFEE TABLE": CT is the lead deliverable; send it first.
- "coffe table i feell is wrong it has joinery to fit": every joint must physically go together. That means:
  - the clearances are stated;
  - glue vs dry is stated;
  - the assembly order is buildable;
  - wood movement is allowed for.
- Build from the photo (`ref/04_coffee_table.jpg`): match the L-plank supports, thick slabs and glass top. Do not redesign them.
- Never write "OWNER TO CONFIRM", "DRAFTING ASSUMPTION" or "SIZES ASSUMED" on a sheet. Use sensible defaults and list the defaults in the report (R26).
- Global rules apply: blocks, true arcs, black linework, editable DWG, no overlaps, honest scores.

## 2) Values and standards (ct_model.py: single source)
- **Frame:** L x W x H = 1200 x 700 x 380.
  - 4 MITRED teak rails, 40 wide x 60 deep (RW, RD).
  - The front and end supports project 40 beyond the frame.
- **Glass G1:** 10 toughened (GT), on silicone pads 2 (PAD).
  - Rebate 17 wide x 12 deep: REB_W 17, REB_D = GT + PAD.
  - GAP 2 all round, so the glass bears 15 on the ledge. Glass top flush with the rail top.
- **Levels:**
  - rail underside 320;
  - ledge 368;
  - glass underside 370;
  - Z_CLEAR = 2 (board top below the glass, NO pad on the boards).
- **Supports:** each is an L-plank = outer LEG (40 x 70, floor to 375) + inner BOARD (40 thick, 240 long, z 168..368).
  - The board is notched over the rail: notch 40.3 wide (NOTCH_CLR 0.3) x 48.
  - The rail is not cut. The rail bears on the notch floor; glue the notch floor and sides.
- **Slabs:**
  - S1 front-right: x 910..1195, y -40..495. S1_GAP 5 to the end leg, for cross-grain movement.
  - S2 left: full depth, 360 x 700.
  - Both 75 finished. Rough 90: 2 layers of 45 rough, boards ≤100 wide, rings alternated, PVA D3.
- **Blocks B1/B2** (from the photo): 200 x 90 and 190 x 90.
  - B1 to S2: 2 Dominos per foot, glued.
  - B2 to S2: DRY slots (S2_SLOT 10 x 30), so S2 can move.
- **Loose tongues:**
  - K1 29.5 x 20 x 70: 15 in the rail housing + 14.5 in the block mortise.
  - K2 29.5 x 20 x 80.
  - Mortise depth 15.5 (MORT_D). Housing 0.2 over height and 2.5 over length. Back housing 88 long for the 80 tongue.
  - K1 glued in B1 and in the left rail housing R2b.
  - K2 glued in B2, dry in the back rail housing, plus 1 pan-head screw 4x40 + washer up through the K2_SLOT 5 x 13 into R1b, "SNUG NOT TIGHT" (CH10).
  - K set 15.0 proud using a gauge block.
- **Dominos (DF500):**
  - Mitre: 2 x 5x30x19, laid flat, centres z 330/352 (7.5 to the rail underside, 17 between, 13.5 to the ledge). Plan wall ≥9 asserted.
  - Board to leg: rows at z 200/290.
  - Leg to S1: centre z 47.5.
  - Depths: 8x40 = 25/20, 10x50 = 25/28.
- **Leg to rail:** face glue + 2 screws 4x50, counterbore 10x10 + teak plug 10 (CH8/CH9).
- **Glides (12):** felt leveller Ø30, M8 x 15 stem, 0-5 adjust, in an M8 hammer-in insert 13 x 15. Leg end-grain insert Ø12x16, wall ≥8-9.
- **Engineering gates (asserts):**
  - every joint touches;
  - every part is tension-tied (JOINED_T == JOINED);
  - tip ≥60 kg (now 79 kg at back-right);
  - rail about 8 MPa; glass about 19 MPa.
- **Tolerances and finish:**
  - "GENERAL TOLERANCE: JOINERY ±0.5, OVERALL SIZES ±1, UNLESS NOTED"; diagonal ±1.
  - Finish: Osmo Polyx-Oil 3032 clear satin, 2 coats. Pads go on after oiling.
- **Title block:** REV B FOR CONSTRUCTION + "SITE-MEASURE BEFORE CUTTING". Tables ≥2.0 mm text, notes ≥2.5 mm.

## 3) Code map and build
- `ct_model.py`:
  - constants;
  - PARTS (+ PART_BOX), RAIL_FOOT (mitred footprints), NOTCH, GRAIN per part;
  - JOINTS, DRY_JOINTS, TENSION_JOINTS, `_reach` connectivity;
  - GLIDES_BY;
  - the tip calculation (`_TIP_M`, TIP_GATE_OK / TIP_GATE_TEXT);
  - CUT rows and assembly-step text (steps 8, 9a, 9b).
- `ct_draw.py`: part drawing, iso, and a CT-only title block hook (pattern from wr_draw.py: a Drawing.frame monkeypatch scoped to FWD-04).
- The sheet masters: the part key lives only on 04A and the cut list only on 04D; 04C and 04E refer to them.

| Sheet | Contents |
|---|---|
| 04A | GA: plan, front and end elevations, sections A-A / B-B, iso, part key, checks |
| 04B | Joinery details: glass/rebate det 3, leg/board det 4, tongue/housing det 6, det 9 leg-S1, det 12 |
| 04C | Exploded assembly + det 17 / 17A (K mortises) |
| 04D | Cut list (grain length = L) + hardware schedule |
| 04E | Joint schedule, assembly steps, det 21 leg-rail, det 25 Domino |

- Build: `cd "A:/AUTO CAD/projects/furniture_working_drawings" && "C:/Program Files/Git/bin/sh.exe" build.sh 04_coffee_table/FWD-04A`, then `fwd_lint.py 04_coffee_table/FWD-04A`.
  Pass = `QC 10 {} | AUDIT [0, 0] | DWG True PDF True` and `LINT TOTAL 0`.

## 4) Traps that cost time
- **Agents changed engineering silently.** Marking the K tongues dry dropped the tip from 79 to 49 kg. Re-run the model after each edit; `assert TIP_GATE_OK` is now in place.
- **K1/K2 glue wording flip-flopped** over 3 rounds across 04B/C/D/E. Final:
  - K1 "GLUED IN B1 + LEFT RAIL HOUSING";
  - K2 "GLUED IN B2; SCREW 4x40 IN SLOT TO RAIL".
  - Keep one model string and reuse it everywhere.
- **Assembly order was unbuildable** (R8): the frame was set before the tongues. Working order:
  1. L-planks Domino'd to S1.
  2. K1/K2 glued into the block mortises.
  3. Blocks Domino'd to S2.
  4. Frame lowered LAST onto the notches + tongues.
  5. K2 screw from below.
- **Contradictory pad text:** "on pads" vs "no pad". Boards sit 2 below the glass with NO pad; pads are only on the rail ledge and block tops.
- "GLASS 4 MM UNDER REBATE" was read as "drop 4". Write "4 SMALLER THAN OPENING (2 EACH SIDE); TOP FLUSH".
- **Cut list:**
  - L must be the grain length (S1 535 x 290, not 290 x 535);
  - tongue T is computed from the model, not typed (K was wrong at 15 vs 30).
- `1/L^3` renders as "1/L": `^` is an MText control code. Write "L CUBED" or escape it.
- **Floating labels:** labels pushed off the frame or into the air in 04E det 21 / 04C det 17 were moved into the view's ptitle subtitle.
- **Exploded view (04C):**
  - explode along the assembly axes;
  - explode glued sub-assemblies (S1 + T1 + T3) as one unit;
  - draw the glass if G1 is ballooned;
  - fill the empty lower half.
- **A-A dims:** "10" and "20" overlapped. The B cut line ran through the "70" dim. Extension lines ran through the block and read as edges. Keep cut lines at the view ends only and dims outside the frame.

## 5) QC and review lessons
- **Scores by round:** R7 7.0 (capped by B2 glue), R8 7.0 (capped by assembly order), R9 8.0, R31 8.1, latest 8.2.
  - Caps come from buildability, not drafting. Fix the joinery logic before polishing.
- **Recurring reviewer finds:**
  - the same value differs between views (det 12 Y291 vs A-A 290; 29 vs 29.5);
  - unhatched cut parts (rails, K1 end grain);
  - leaders ending mid-solid or in the air;
  - no detail for a joint the tip check relies on (leg-S1 Dominos);
  - butt rails drawn where the frame is mitred;
  - a fill colour not in the legend.
- **Open at pause (R44):**
  - det 25 B2 Domino width direction;
  - 29 vs 29.5 text;
  - det 17 "15.5" in the title;
  - det 14 chain reading 61 (should be 7.5/13.5);
  - K2 slot position/driver note;
  - draw det 17A K2.
- A joinery fit audit (owner request) found zero-clearance housings and slab cross-grain restraint. Fixes:
  - housing +0.2/+2.5;
  - notch +0.3;
  - S1_GAP 5;
  - B2 dry slots.

## 6) One-pass recipe
1. Read the photo zone by zone. Fix the sizes in ct_model.py.
2. Choose joints for buildability first. Write JOINTS, DRY_JOINTS, clearances, assembly order and asserts before any drawing:
   - all joints touch;
   - tension-tied;
   - tip ≥60 kg;
   - mitre and insert walls;
   - glass and rail stress.
3. Put every shared phrase in the model (glue/dry per part, glide, finish, tolerance, glass text). The sheets only quote it.
4. Draw 04A..E from the model. The cut list and schedules are computed. The part key lives on 04A only, the cut list on 04D only.
5. Build in sequence, lint, then render with fitz (110 dpi + 200 dpi quarters). Check:
   - every value across views;
   - leaders;
   - hatches;
   - that the exploded view follows the assembly order.
6. Get an opus-reviewer score. Fix MUST items (caps first). Rebuild. Run pack.py to refresh FINAL_CT-01 + the FULL_SET pdf. Send first, with an honest score.
