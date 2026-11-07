# Professional quality roadmap: live progress (Q0-Q11)

Plan and acceptance criteria: `docs/PRO_QUALITY_AUDIT.md` section 3. Baseline tag: `quality-audit-baseline`.
Status values: done (tests run and pass), in progress, pending, blocked. Nothing is marked done without a test run.

| # | Milestone | Status | Evidence |
|---|-----------|--------|----------|
| Q0 | House integration test | in progress | engine side done; SketchUp reopen check written, not yet run |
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

Results:
- Engine suite: 65 tests OK (183 s).
- F0-F3 furniture inspection: 224 checks, 0 failed, 1 not applicable.
- SketchUp reopen check: **not run yet**. A SketchUp window was already open that the test harness did not start, so it was left alone.

The exact clash check found real coordination defects in the current house output. They are budgeted in
`CLASH_BUDGET`, each tagged with the milestone that must bring it to zero. Any new clash type, or a higher count, fails the test:

| Defect | Clashes | Fixed by |
|--------|--------:|----------|
| Downlight bodies inside the slab or ceiling (no false-ceiling void) | 163 | Q7 |
| Slatted panels hit window sills | 32 | Q4 / Q9 |
| Cove boards cut into the wall lining | 24 | Q7 |
| Casework cuts into the 6 mm lining or skirting | 61 | Q9 |
| Skirting / lining / sill overlaps | 24 | Q2 / Q4 |
| Door hardware touching the lining / floor | 18 | Q5 |
| Stair touching slab, floor, ceiling and cove | 6 | Q8 |
