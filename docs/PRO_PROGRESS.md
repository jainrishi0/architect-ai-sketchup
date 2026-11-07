# Professional quality roadmap: live progress (Q0-Q11)

Plan and acceptance criteria: `docs/PRO_QUALITY_AUDIT.md` section 3. Baseline tag: `quality-audit-baseline`.
Status values: done (tests run and pass), in progress, pending, blocked. Nothing is marked done without a test run.

| # | Milestone | Status | Evidence |
|---|-----------|--------|----------|
| Q0 | House integration test | done | engine 65 tests OK; SketchUp 5/5 incl. save-close-reopen; 328 clashes open (see below) |
| Q1 | Model organisation | pending | |
| Q2 | Layered walls, reveals | pending | |
| Q3 | Structure | pending | |
| Q4 | Profiled trims | pending | |
| Q5 | Door / window families | pending | |
| Q6 | Functional components | pending | |
| Q7 | Ceilings for any room | pending | |
| Q8 | Stairs and railings | pending | |
| Q9 | Furniture integration | pending | |
| Q10 | Presentation package | pending | |
| Q11 | Photoreal (research only) | pending | no install without approval |

## Q0 - house integration test (2026-11-07)
Added:
- `engine/tests/house_fixture.py`: a synthetic two-storey plan in the exact SketchUp intake format (no private data).
  Each storey is 10 x 8 m with 3 rooms, 7 openings and a dog-leg stair.
- `engine/tests/test_house.py`: runs the real `cad_house.build` and checks:
  - rooms, openings by kind, room types and storey heights;
  - furniture by category, finishes per room, stair rise and going, and the stair well in the upper slab;
  - that every part is a closed solid;
  - a repeatable operation hash;
  - a **clash ratchet**.
- `tools/house_from_plan.py --synthetic`: writes `tmp/synthetic/house.house_ops.json` for the SketchUp `-House` run.
- SketchUp `-House` step `house_reopen`: saves, closes and reopens, then compares the group, tag and material counts and reports untagged parts.

### Q0 acceptance report

**Engine**
- Suite: 65 tests OK.
- `test_house`: 5/5 OK.
- F0-F3 inspection: 224 checks, 0 failed, 1 not applicable.

**SketchUp 2026, fresh launch** (`selftest_sketchup.ps1 -House tmp\synthetic\house.house_ops.json`): 5/5 passed. SketchUp quit cleanly.

| Check | Result |
|-------|--------|
| `house_build` | 200 operations -> 200 parts, built in 4 s |
| `house_renders` | 16 renders; model saved as `house.house_3d.skp` |
| `house_vs_ops`: built model vs the operations | part names identical to the op names; every solid op's bounds equal its group's bounds within 0.5 mm (walls, slabs, lintels, sills, finishes); 6 rooms = 6 floor finishes; 931 leaf solids all manifold (+6 door-swing plan symbols, edges only by design) |
| `house_reopen`: save, close, reopen | full signature identical before and after (`tmp/synthetic/house.reopen_signature.json`): 1300 entities by path, definition, tag, material, face count, edge count, area, face materials and world bounds; 200 parts, 9 tags, 60 materials, 1069 definitions; **0 differences** |

**Defects found and fixed during Q0**
- *Wall art frame* was 4 touching bars in one group. These are closed in the engine but merge into a non-solid in SketchUp. It is now 4 mitred rails, each its own solid (`fixtures.art`).
- The reopen check pairs repeated names (one lintel per opening) one-to-one by bounds, not first-by-name.

**Known exceptions, not passes**
- *Staircase*: the stair is not a single closed solid; its treads are stacked boxes. Q8 rebuilds it.
- *Q1 baseline*: all 200 top-level parts are on Untagged. Q1 must bring this to 0.

**Visual inspection** (`tmp/synthetic/*.png`; viewport renders, not photoreal):
- Rooms, finishes, furniture and lighting appear where the plan puts them, and the kitchen units sit along the east wall.
- Still basic, all assigned to later milestones:
  - stair as stacked blocks, no railing (Q8);
  - each kitchen unit has its own countertop, with no backsplash, sink or hob (Q9);
  - flat skirting and no architraves (Q4);
  - doors and windows are simple (Q5).

**Clashes: 328 unresolved.** These are not accepted quality. Each pair is budgeted in `test_house.py` with the
milestone that must bring it to zero. Any new pair type, or a higher count, fails. Pairs are split into two classes:
- *Intentional*: in a real building, one part is built into the other. These still need a cut-out or recess so the solids stop overlapping.
- *Defect*: parts in the wrong place, or a missing void.

Soft furnishings (cushions, bedding, rugs, upholstery) and plan symbols are excluded from the check by design (`SOFT`).

| Class | Pair | Count | Depth | Fixed by |
|-------|------|------:|------:|----------|
| intentional | downlight body / ceiling paint layer (recessed fitting; cut-out missing) | 80 | 6 mm | Q7 |
| intentional | stone sill / sill wall (sill bedded in masonry; recess missing) | 8 | 20 mm | Q2 / Q4 |
| intentional | stair flight / landing slab (monolithic RCC; joint not modelled) | 1 | 200 mm | Q8 |
| defect | downlight body inside the roof slab or floor slab (no false-ceiling void) | 80 | 74 mm | Q7 |
| defect | pendant canopy inside the ceiling finish | 3 | 6 mm | Q7 |
| defect | slatted panel / backing board through window sills | 32 | 12-18 mm | Q4 / Q9 |
| defect | cove board into the wall lining | 24 | 6 mm | Q7 |
| defect | casework (sides, back, countertop, backing) into the wall lining | 45 | 6 mm | Q9 |
| defect | casework / backing board into the skirting | 13 | 12 mm | Q4 / Q9 |
| defect | skirting into the lining; lining through the sill | 16 | 6 mm | Q2 / Q4 |
| defect | door handles / tower bolt into the lining | 12 | 6 mm | Q5 |
| defect | door stopper sunk through the floor finish | 6 | 12 mm | Q5 |
| defect | dried stems through a lamp shade | 3 | 14-44 mm | Q9 |
| defect | floor finish, ceiling, cove, cove lip, LED strip crossing the stair | 5 | 6-12 mm | Q7 / Q8 |
| | **total** | **328** (89 intentional, 239 defect) | | |
