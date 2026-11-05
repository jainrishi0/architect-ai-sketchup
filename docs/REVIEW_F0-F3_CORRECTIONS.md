# F0–F3 correction milestone (2026-11-05)

Scope: corrections only, as authorised after the F0–F3 review (`docs/REVIEW_F0-F3.md`, review commit `3f5c297`).
Baseline `42b6b84` / tag `furniture-f0-f3-review` is unchanged. No R1–R7, F4 or other phase work. No dependencies added.

Images: `docs/review/F0-F3-corrections/before/` (baseline) and `.../after/` (this milestone): perspective and
construction close-up for all 16 prototypes, 1600 × 1200, rendered in SketchUp 2026 by the same review run.
The full 5-view set plus contact sheet (with before and after rows) is generated locally in `tmp/review/index.html`.

## 1. Reconciled defect register
The baseline review reported **12 failed checks**: **11 real failures + 1 not applicable**. The 11 real failures are
8 defects (D1–D8); some defects failed more than one check. D9–D13 were found by eye or in the schedule, not by an
automatic check. D14 and D15 were found during this milestone.

| Failed check (baseline) | Item | Defect |
|-------------------------|------|--------|
| Boards fit a sheet | 04 platform bed | D1 |
| Boards fit a sheet | 05 upholstered bed | D1 |
| Boards fit a sheet | 06 storage bed (base + storage base) | D1 |
| Boards fit a sheet | 07 wardrobe | D2 |
| Board thicknesses | 04 platform bed | D3 |
| Board thicknesses | 06 storage bed (rails + panel headboard) | D3 |
| Every part supported | 07 wardrobe | D4 |
| Every part supported | 13 slatted chair | D5 |
| No rigid parts interpenetrate | 13 slatted chair | D6 |
| Every part supported | 12 upholstered chair | D7 |
| No rigid parts interpenetrate | 10 rectangular table | D8 |
| SketchUp: reusable definitions | 11 round table | **not a defect**: 2 parts, nothing repeated. Now reported as N/A |

| # | Defect | Found by | Status | Correction |
|---|--------|----------|--------|------------|
| D1 | Bed base board (and storage base) larger than one 2440 × 1220 sheet | check | **Fixed** | Cut into 2 pieces (1554 × 1005.5 queen, 1859 × 1005.5 king), each joint on an 80 × 40 cross batten screwed to the cleats; the storage base is split too, with a butt joint on the floor |
| D2 | Wardrobe back 1764 × 2000 larger than a sheet | check | **Fixed** | Back cut at the partition into 2 × 882 × 2000; both pieces screwed to the partition's rear edge. General rule: joints land on partitions, else on fixed shelves; if neither exists, equal strips plus an "assumed back rail" note |
| D3 | Bed rails / panel headboard 25 mm, not a preset thickness | check | **Fixed** (dimensions kept) | 25 mm is now a preset board (`boards.heavy_mm`, "25 mm plywood (BWR), veneered both sides") instead of an unexplained number. The thickness was not reduced to 18 mm, because that would change the overall bed size |
| D4 | Wardrobe hanging rod floating; supports existed only in the hardware list | check | **Fixed** | Two round end supports (8 mm flanges) modelled on the side and partition faces; rod cut length 857 mm |
| D5 | Slatted chair: slats floating 60 mm above the seat, no lower rail | check | **Fixed** | Back lower rail added; raked slats run flat-ended from lower rail to top rail (cut length includes 2 × 10 mm tenons) |
| D6 | Slatted chair: wood seat running 22 mm into the back legs | check | **Fixed** | Seat notched 38 × 40 mm around each back leg |
| D7 | Upholstered chair: back pad fixed to nothing | check | **Fixed** | Back rail between the back legs; the pad is screwed through it |
| D8 | Table aprons running 22 mm into the legs | check | **Fixed** | Aprons end at the leg faces (shoulder-to-shoulder 1610 / 710 mm); the schedule notes "+ 2 × tenon if mortise-and-tenon" |
| D9 | Turned legs thin and wavy | visual | **Improved** | Waist ≥ 0.58 r (was 0.45 r), with a full-section top block over the top 20 % for the rails. The waviness is the turned style itself |
| D10 | Storage bed shows no storage mechanism | visual | **Fixed (inside)** | Gas-lift struts with both brackets modelled under the lid. Like a real storage bed, they are not visible from outside |
| D11 | Duvet a flat slab; drapes not evident | visual | **Partly fixed, open** | The drapes went through the bed rails; they now hang in the mattress-to-rail gap. The duvet itself is still a simplified slab (soft-goods modelling not in this milestone) |
| D12 | Curved headboard top visibly faceted | visual | **Fixed** | 32 arc segments at LOD 2 (was 12), rendered as one smooth curved face |
| D13 | "Handle (knob, 180 mm)" label | schedule | **Fixed** | "Handle (knob)" |
| D14 | Slatted chair: wood seat floating 23 mm above the seat rails and front legs | visual, this milestone | **Fixed** | Legs and rails now stop at the underside of a 22 mm solid seat (they stopped at the 45 mm upholstered-seat level). A new check, "Load-bearing parts rest on a support below", fails on the baseline for this chair and passes now |
| D15 | Drawers and shutters were held only by schedule-only hardware (runners and hinges not modelled; drawer boxes 13 mm from the carcass, 20 mm above the shelf) | requirement 5, this milestone | **Fixed** | Runner pairs modelled in the 13 mm side clearance (every drawer); concealed-hinge plates modelled on the side or partition face behind each hinge edge, clear of shelves and runners |

## 2. Requirements
1. **Defect register:** reconciled in §1.
2. **Dimensions preserved:** all 16 overall sizes are identical to the baseline. This is checked twice: by the engine unit test
   `test_f0_f3_corrections_keep_sizes_and_fit_sheets` and by the review check "Overall size unchanged vs baseline"
   (16/16 pass). No component dimension the user can set was changed. Changed cut sizes are only those of pieces split
   or shortened above (D1, D2, D4, D8, D14), and are listed in the cutting list.
3. **Oversized panels:** every sheet board in the 16 prototypes now fits a 2440 × 1220 sheet. Each split piece is a
   separate cutting-list line, with its joining detail in the note.
4. **Connections and supports:**
   - Every part touches the floor or another part.
   - Seats, mattresses, tops and base boards bear on a part below.
   - No rigid parts interpenetrate.
   - The interpenetration check is now exact: an overlap is confirmed only when a point lies inside both meshes, so a
     notched seat is not a false failure. Run against the baseline, the new checker still reports all 11 original failures plus D14.
5. **Hardware:** every hardware line in the schedule now carries `modelled: true/false`.
   - The review check "Hardware marked modelled has geometry" counts the geometry for each modelled item.
   - The Studio CSV shows "modelled in 3D" or "schedule only (not modelled)".
   - Modelled: handles, hinges (except on a leaf edge with no panel behind it), drawer runners, hanging rods and their
     supports, gas lifts.
   - **Schedule only (not counted as modelled):** cam-locks and dowels, adjustable cabinet legs, bed fitting bolts, the
     bed-storage lid hinge, table corner brackets, wall cleat and wall hangers.
6. **Existing functionality:**
   - Engine tests: 45/45 (44 existing + 1 new).
   - Standard SketchUp self-test: see §4. It covers styles, standards, units, Studio design / edit / update-in-place / one-step
     undo / variations / schedule, and CAD import.
   - The Studio CSV keeps its columns. The hardware row now fills the empty "material" column with modelled / schedule only.
7. **Full 16-prototype review re-run:**
   - SketchUp review: 17/17 checks.
   - Inspection: **224 checks, 0 failed, 1 not applicable** (round table, reusable definitions).

## 3. Changes in the provisionally accepted categories
Their geometry was not redesigned; their outside appearance and sizes are unchanged:
- **Sofas, armchair, round table:** unchanged.
- **Bedside, dresser, TV unit, kitchen base:** drawer runner pairs added inside, in the existing 13 mm clearance (D15).
  The bedside schedule label is fixed (D13).
- **Kitchen wall cabinet:** 2 hinge plates added inside (D15).
- **Shared turned-leg profile (D9):** affects any item a user builds with turned legs. None of the accepted prototypes uses them.

## 4. Verification on the final code
| Run | Result |
|-----|--------|
| Engine unit tests | 45/45 OK |
| SketchUp review run (`selftest_sketchup.ps1 -Runs 1 -Review`) | 17/17; no Welcome screen; clean quit |
| Technical inspection (`tools/furniture_review.py`) | 224 checks, 0 failed, 1 N/A |
| Same checker on baseline `42b6b84` (engine side only) | 28 failed = the original 11 real failures + D14 + 16 "no SketchUp review data" (that run renders nothing) — the upgraded checks still find every baseline defect |
| Standard SketchUp self-test (`selftest_sketchup.ps1 -Runs 1`) | **60/60** — incl. undo, undo/redo, import undo, unit-change undo, Studio design / edit / update-in-place + one-step undo / variations / schedule (CSV 42 204 bytes, 319 lines) |

## 5. Still not modelled / open (honest limits of LOD 2)
- **D11:** the duvet is a simplified slab.
- **Hardware:** cam-locks, bed bolts, the storage-lid hinge, corner brackets and wall fixings are schedule only.
  Wall-hung units (TV unit, wall cabinet) have no modelled wall.
- **Upholstery:** inner frames, webbing, springs and foam layers are estimates only.
- **Materials:** one fabric per sofa; flat colours, no textures.
- **Drawings:** no dimensioned or exploded drawings.
- **Hinge rule limit:** a section with 3 or more shutter leaves has a middle leaf whose hinge edge has no panel behind it.
  Its hinges stay schedule only and are flagged "no carcass panel behind this hinge edge (confirm)". None of the 16 prototypes has this case.

## 6. Recommendation
All defects found by the automatic checks (D1–D8) are fixed, as are D12–D15. D9 and D10 are fixed within LOD 2.
D11 is partly fixed (drapes) and remains open (duvet shape).
Recommended: final approval of F0–F3 as LOD 2 prototypes, with D11 and §5 recorded as known limits.
**Decision 2026-11-05: approved** — F0–F3 accepted as LOD 2 prototypes, with D11 and §5 as known limits (tag `furniture-f0-f3-approved`). No later phase is started without a separate instruction.
