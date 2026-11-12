# Test report

## 2026-11-12: Procedural engine, milestone 4: drawing engine slice 2

**35 of 35 checks pass, 23.3 s.** The benchmark set is now 7 LayOut sheets (PDF 1.5 MB, `.layout` reopens with 7 pages). Outputs are at `A:\SKETCHUP\ProceduralEngine\drawing_set*`, outside the repository.

| Check | Measured |
|---|---|
| 7 sheets at true scale | G-001 schedules (no viewport); A-101 plan, A-102 RCP, A-201, A-202, A-301 at 1:25; J-101 at 1:20 (scales read back) |
| G-001 tables read from the model | sheet index 7 rows; door and window schedule 2 rows (window size measured from the glazing); furniture, joinery and lighting 5 lines with quantities and sizes from group bounds |
| Sheet labels | 13 labels in LayOut on 4 sheets; every text box inside the drawing area, clear of the drawing's extent and of the other labels |
| Boolean keeps identity | the subtract result keeps operand A's name and tag |
| Dimensions | 53 dimensions; every displayed value equals its measured distance |

**Faults found and fixed on the way:**
- **Labels in the model** were either hidden by LayOut (their text lay behind the section poché, so only leaders printed) or collided with dimensions. Labels are now LayOut text in the viewport corners, mapped from model points through the scene camera, with leaders to the point.
- **Boolean results lost their names,** so the cut S and E walls were filed with the furniture and vanished from the RCP. The boolean now keeps operand A's name and tag; a check covers it.
- **RCP showed the floor and furniture.** Floor, furniture and joinery sit on a `FLOOR AND FF&E` tag, hidden only in the RCP scene.
- **Schedule sizes** read the rotated wardrobe as 659 wide; sizes now list the longer plan side first.

**Open (visual):** LayOut-native hatches and lineweight classes; markers drawn in LayOut; 1:5/1:10 details; services layouts.

## 2026-11-12: Procedural engine, milestone 4: drawing engine slice 2

**35 of 35 checks pass, 23.3 s.** The benchmark set is now 7 LayOut sheets (PDF 1.5 MB, `.layout` reopens with 7 pages). Outputs are at `A:\SKETCHUP\ProceduralEngine\drawing_set*`, outside the repository.

| Check | Measured |
|---|---|
| 7 sheets at true scale | G-001 schedules (no viewport); A-101 plan, A-102 RCP, A-201, A-202, A-301 at 1:25; J-101 at 1:20 (scales read back) |
| G-001 tables read from the model | sheet index 7 rows; door and window schedule 2 rows (window size measured from the glazing); furniture, joinery and lighting 5 lines with quantities and sizes from group bounds |
| Sheet labels | 13 labels in LayOut on 4 sheets; every text box inside the drawing area, clear of the drawing's extent and of the other labels |
| Boolean keeps identity | the subtract result keeps operand A's name and tag |
| Dimensions | 53 dimensions; every displayed value equals its measured distance |

**Faults found and fixed on the way:**
- **Labels in the model** were either hidden by LayOut (their text lay behind the section poché, so only leaders printed) or collided with dimensions. Labels are now LayOut text in the viewport corners, mapped from model points through the scene camera, with leaders to the point.
- **Boolean results lost their names,** so the cut S and E walls were filed with the furniture and vanished from the RCP. The boolean now keeps operand A's name and tag; a check covers it.
- **RCP showed the floor and furniture.** Floor, furniture and joinery sit on a `FLOOR AND FF&E` tag, hidden only in the RCP scene.
- **Schedule sizes** read the rotated wardrobe as 659 wide; sizes now list the longer plan side first.

**Open (visual):** LayOut-native hatches and lineweight classes; markers drawn in LayOut; 1:5/1:10 details; services layouts.

## 2026-11-12: Procedural engine, milestone 3: drawing engine (first slice)

**33 of 33 checks pass, 18.5 s.** The suite now builds a bedroom with the kernel in a clean model:
- walls with a door and window cut by boolean;
- a herringbone floor, a mitred skirting and cornice;
- a fluted panel, a channel bed and nightstands;
- the joinery wardrobe.

It then documents the room as 5 LayOut sheets with PDF and PNG exports. The PDF, PNGs and `.layout` are at `A:\SKETCHUP\ProceduralEngine\drawing_set*`, outside the repository.

| Check | Measured |
|---|---|
| 5 sheets, model viewports at true scale | A-101 plan, A-201 and A-202 elevations, A-301 section at 1:25; J-101 joinery at 1:20 (scale read back from the viewports) |
| LayOut file reopens; PDF exported | 5 pages on reopen; PDF 1.1 MB |
| dimensions are the model's own | 45 dimensions; room 4660 x 4060, door 900, window 1500, bed 1830, wardrobe 1200 + 1200, 2300, ceiling 2750 all present; every displayed value equals its measured distance |

**Faults found and fixed on the way:**
- **Scene changes animated**, so exports were caught mid-move; transitions are now off.
- **Units:** the template's imperial units made the dimensions read `4' 2 3/8"`. Drawings now use whole millimetres with no suffix; the check failed correctly until then.
- **Elevation cut:** the cut plane passed through the bed, filling it black; it now sits in front of the bed.
- **Style not kept:** loose rendering options were not saved into the style, so the scenes kept a grey sky; the style is now updated.

**Open (visual), at the time:** two plan labels outside the viewport, and schedules as tables (both done in milestone 4); hatches and lineweights; markers in LayOut.

## 2026-11-12: Procedural engine, milestone 2: parametric casework

**29 of 29 checks pass, 2.0 s** (the 24 geometry checks plus 5 casework checks). The first casework run passed 27 of 29 and found two faults, fixed before this run:
- right-hinged shutters' hinge arms pointed outward, so the wardrobe measured 2422 wide;
- adjacent bays both overlaid the full partition, so neighbouring shutters overlapped. Shared partitions are now half-overlay.

| Check | Measured |
|---|---|
| 2400 x 2400 x 600 three-bay wardrobe as joinery | exactly 2400 wide and 2400 high; 47 parts: 2 sides, 2 partitions, back 2280 x 2380 (the 8 mm groove tongues included), 9 shelves, 2 drawers on 4 runners, 6 shutters (flat, aluminium-framed fluted glass, reeded) |
| cut list read back from the model | 47 rows with board, thickness, length, width, banding and grain; 23.33 m2 of board |
| every shutter and drawer opens (Dynamic Component attribute -> formula) | 8 of 8 moved and returned |
| exploded copy | 3591 x 949 x 3571 mm; the original is unchanged |
| 600 base unit (drawer, shutter, shelf) | 600 wide, 16 parts |

## 2026-11-12: Architect AI Procedural Design Engine 0.1.0 (first milestone)

**Environment:**
- SketchUp 2026 on Windows 11, a fresh model from the default template.
- The engine was loaded from `extension/architect_ai/procedural/` by a test hook gated by an environment variable.
- A separate SketchUp instance was used, so nothing open was disturbed.

**Result:** **24 of 24 checks pass, 2.6 s.** The first run passed 21 of 24 and found three real faults, fixed before this run:
- an array along a path placed duplicates at corners;
- swept mouldings pinched at corners (now mitred);
- the herringbone lattice was wrong (now the exact staircase tiling).

| Check | Measured | Expected |
|---|---|---|
| extrude: solid box | solid, 0.1500 m3 | 0.15 m3 |
| revolve: cylinder r 200 h 500, 48 segments | solid, 0.06265 m3 | 0.06283 m3 (-0.3 %, polygon) |
| revolve: vase profile | solid, 300 x 300 x 470 mm | closed |
| sweep: r 25 tube along a bent path | solid, 0.003278 m3 | 0.003402 m3 (-3.6 %, mitre and polygon) |
| loft: 4 rounded sections | solid, 600 x 540 x 450 | closed |
| superellipsoid e = 1 | solid, 0.03743 m3 | 0.03770 m3 (-0.7 %) |
| superellipsoid e = 0.25 cushion | solid, 600 x 500 x 180 | closed |
| rounded box | solid, 600.0 x 400.0 x 300.0 | exact |
| torus R 250 r 50 | solid, 0.012162 m3 | 0.012337 m3 (-1.4 %) |
| Catmull-Clark cube x 2 | 96 quads, solid, inside its cage, 0.0224 m3 | 96, closed, < 0.064 |
| Catmull-Clark open grid | outline 0..600 kept | boundary rule |
| twist 90 degrees | solid, 0.0464 m3 | about 0.047 m3 (volume kept) |
| taper 50 % | solid, 200 x 200 x 1200 | closed |
| bend 90 degrees over 1.2 m | solid, 804 x 804 x 60 | closed |
| displace (noise) | solid, 386 points | closed |
| boolean subtract | 0.875 m3 | 0.875 m3 |
| arrays | 6 linear, 12 radial, 9 along 1.2 m | 6, 12, 9 |
| cornice swept round a corner | solid, 1200 x 800 x 80 | mitred, 80 high |
| fluted panel 900 x 2400 | solid, 900 x 26 x 2400 | exact |
| channel tufting | 9 channels, 1802 x 90 x 1100 | 9 |
| herringbone 2.0 x 1.4 m | 40 whole planks | about 47 for full cover: edge planks are not yet trimmed to the walls (open) |
| slat screen 1200 | 18 slats | at least 17 |
| coffered ceiling 4 x 3 | 9 beams | 9 |
| failed operation rolled back | entities 2 -> 2 | unchanged |

**Visual check:** the showcase picture and model are at `A:\SKETCHUP\ProceduralEngine\procedural_showcase.png` and `.skp`, outside the repository. Every piece is real geometry with smooth shading, laid out in rows by check.

**Not run in this milestone:**
- **The full ARCHITECT AI SketchUp self-test suites** (standard 83, flow 71, house 15). They need every SketchUp closed, and a bedroom benchmark session had SketchUp open.
- **The engine suite under the official harness**, `tools/selftest_sketchup.ps1`; it is not wired yet.

`main.rb` now also loads `procedural/procedural`. The extension's own loading of that file is covered only by the next full self-test run, and is **not yet verified**.

## Earlier

Engine suite (Python): 265 tests OK (CI-001 session, commit 33a3fda). Earlier milestone results are in `docs/PRO_PROGRESS.md` and `docs/SCORECARD.md`.
