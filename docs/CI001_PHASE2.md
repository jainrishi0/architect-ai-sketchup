# CI-001 Phase 2: the rebuilt planner (2026-11-12, in progress)

`engine/architect_engine/planner.py`, beside the baseline `layout_solver.py` (unchanged; reached through `layout_solver.from_brief(..., options_fn=planner.options)` or `planner.from_brief`).

## What changed and why

1. **The first approach was rejected.** It was a random search over guillotine trees with hard rules and soft costs. Tested on the benchmark briefs and reviewed by the owner and by an independent critic agent, it passed the rule checks but produced plans that did not read as designed:
   - foyers as 7 to 17 m2 walk-through bands;
   - full-depth corridors coming back;
   - baths as 1.1 x 6 m tunnels;
   - the front door facing the bedroom lobby;
   - 3BHK briefs with no plan, falling back silently to the old solver.

   Owner: "only 1 or 2 plans are better", "no direct views for bedroom entry", "waste space in foyer".
2. **The reference typology replaces it.** It is learnt from the owner's reference plans (2026-11-12: Mumbai 1BHK and 2BHK builder flats, a wing of 2BHK and 3BHK flats, a 60 x 40 ft two-flat floor, a G+1 house) and from `PLAN_TYPE_STUDY.md`:
   - the front door opens into a small entrance zone, then into one living-dining room on the facade;
   - the kitchen sits beside the entrance and the dining end, with the utility beside it;
   - a short passage off the living-dining room, out of the front door's line of sight, serves the bedrooms, the common toilet and the powder room;
   - toilets and wardrobes sit between the bedrooms and the passage; bedrooms take the outer walls;
   - a lone suite puts its bath and wardrobe across the rear wall.

   The zoning is fixed by the tree. Only the mirror and stacking choices, the footprint proportion and the room areas are solved. Each room's area can flex within a band, the living room absorbing slack as in the reference flats. A coordinate-descent refinement sets the sizes.
3. **Every candidate is drawn in full** (doors, open ways no wider than an arch, windows, fixtures, furniture tried at every position along every wall, shafts, columns), checked and measured. Gates:
   - all rule checks pass;
   - circulation at or under 15 %;
   - carpet within 10 % of the brief;
   - every room furnished clear of its openings;
   - no span over 6.5 m.

   A plan that fails a gate is returned last, with the failing gates named. A programme the planner cannot draw falls back to the old solver, and the fallback is labelled as such, never silently.

## Rule changes in `rect_plan.Plan.checks` (deliberate, owner-directed)

- **Privacy depth counts doors passed, not rooms.** An open living-dining is one space. The room count had forced the foyer to touch every public room and grow into a hall.
- **"Bedrooms reached without crossing living, dining or kitchen"** became **"bedrooms reached without crossing the kitchen; none opens directly off living, dining or kitchen"**. The owner's references reach the bedroom passage from the living-dining room.
- **New: "front door: no direct view of a bedroom door or the bedroom lobby"** (`Plan.entry_view`). Owner: "there should be no direct views for bedroom entry".

## Results (benchmark briefs, seed-independent: the same plans under PYTHONHASHSEED 1 and 2)

| Brief | Old solver | New planner |
|---|---|---|
| 1BHK 650 sq ft | carpet +96 %, bedroom 3.4 x 9.1 m, 9.3 m corridor | all gates pass; 26/26 checks; carpet 0.98; circulation 11 % |
| 2BHK 1,100 | carpet +35 %, 9.6 m corridor | all gates pass; 28/28; carpet 1.05-1.08; circulation 8 % |
| 2BHK walk-in | carpet +17 % | all gates pass; carpet 0.96; circulation 9 % |
| 3BHK 1,800 | 12.6 m corridor, dining 3.3 x 7.0 m | all gates pass; 31/31; carpet 1.00; circulation 6 % |
| 3BHK study, 3BHK premium, 4BHK | as before | **not drawn yet**: one bedroom without an outer wall and a study below NBC width; labelled fallback to the old solver |

Visual review: `tmp/ci001_plans/index.html` (old and new side by side; not in Git).

## Known limits (not hidden)

- **Room sizes.** Living and dining absorb the slack: 3BHK living 36 m2 and dining 22 m2 against the programme's 29.5 and 16.5. Only 4-5 of 12-16 rooms fall within the market-median band. Next: a balcony or a smaller footprint takes the slack.
- **Arrangements.** Only one arrangement ("bands") passes the gates so far. The "wing" arrangement never meets the hard rules, so there are not yet genuinely different alternatives for one brief.
- **Utility ventilation.** A utility beside the kitchen can have no window and no shaft (critic finding 6).
- **Larger programmes.** 3BHK with a study, the premium 3BHK, 4BHK, villas, duplexes and irregular plots are not drawn by the new planner.
- **Models and approval.** No SketchUp model of the new plans has been built or reviewed. CI-001 stays open until the owner accepts the plans.

## Milestone 2 (2026-11-12, commit c145f86)

- **Balcony.** 1.5 m deep and up to 3 m long, off the living room on the prime facade. The living room's glazing becomes a French door. Every gate still passes for 1BHK, 2BHK, 2BHK walk-in and 3BHK.
- **Slack.** The living room may now grow by at most 30 % (was 60 %) and the dining room by 25 %. A living, dining or kitchen room longer than 1:2, or a bedroom longer than 1:1.6, costs heavily (the 1BHK bedroom went from 1:1.78 to 1:1.59).
- **Ventilation.** Every windowless wet room gets a shaft, including a utility beside the kitchen (critic finding 6).
- **Columns.** A span that cannot take a column on a wall is skipped and reported, instead of ending the search; "between" is now tested along the column line. The worst span is 5.65-5.85 m on the benchmarks.
- **plan_quality.** Lobbies, passages, corridors and halls are judged as circulation (1.0 m clear minimum), not against foyer medians.
- **Kitchen block.** A two-column end stack is available: foyer and pooja at the outer end, kitchen and services beside the dining room.
- **Still open:**
  - the 3BHK dining room is 2.85 x 7.4 m, because the band depth is set by the bedroom band;
  - wardrobe alcoves are measured against walk-in medians;
  - 3BHK study, premium 3BHK and 4BHK still fall back to the old solver (labelled);
  - only the "bands" arrangement passes;
  - no SketchUp model has been built.

## Milestone 3 (83c8c29, 501fa75, ed6a7c4): owner corrections and drawings

- **Plan rules (owner's in-session reviews):**
  - the foyer leads first into the living room: foyer, living, dining, kitchen;
  - bedroom, open walk-in, then one door into the toilet;
  - bed heads on solid walls, turned for foot space;
  - the TV on a solid, unglazed wall, with the sofa facing it;
  - bedside tables;
  - a 1BHK common bath off the passage.
- **Sheets:**
  - plan as a presentation sheet: poche, symbols, finish legend, title block, key plan, revisions;
  - reflected ceiling and lighting plan (`plan.rcp.svg`);
  - interior elevation boards (`sheets.elevation_sheet`).

## Milestone 4 (2026-11-12): larger programmes (checklist item 2d)

- **3BHK with study and premium 3BHK now draw on the new planner and pass every gate.** They had fallen back to the old solver. The changes:
  - a suite may be entered through its walk-in (lobby, dressing, bedroom), so a stacked bedroom keeps its outer wall;
  - big service blocks may set the kitchen over a row of utility, staff room and staff WC, with the staff room at the row's end so it keeps a window;
  - a tight living room takes a 1.8 m two-seater.
- **4BHK still falls back to the old solver (labelled).** Its best single-floor tree fails three rules at once: the living room does not reach the lobby, the powder room does not reach the lobby, and a staff room has no window. The plan-type study says a 4BHK is usually G+1, so it moves to item 2e (G+1 typology).
- **The "wing" arrangement** draws but fails the furniture gate and one corridor-width check: item 2d stays partial.
- **Speed:** a premium 3BHK takes about 2 minutes to plan (bands arrangement), against seconds for 1-2BHK. The pipeline benchmark should be re-run (`tools/pipeline_benchmark.py`).

## Milestone 5 (2026-11-12): 4BHK on the new planner (checklist item 2d)

- **4BHK (4,000 sq ft, study, theatre, staff room, pooja, powder room) now draws on the new planner and passes every gate.** It no longer falls back to the old solver.
  - New "bands" variant for four suites: one passage, 1.2 m wide, runs the width of the flat behind the living-dining band, and every suite sits on the rear facade off it. A short passage between two bedroom columns could not reach four suites and still open off the living room.
  - The powder room sits on the passage, back to back with the end suite's toilet.
  - The staff room may sit at either end of the service row, so it keeps a window whichever way the plan is mirrored.
  - The size refinement now also tries the best tree of each kind of variant beyond the top 40, so a family that only works once sized gets its chance.
- **Self-critique of the drawn 4BHK (`tmp/ci001_plans/4bhk_bands/plan.svg`), honest:**
  - the living room is 4.6 x 11.6 m (1:2.5), because the foyer column stacks foyer, pooja, study and theatre and sets a deep front band;
  - the kitchen is oversized (7.25 x 4.25 m);
  - the passage is 17 m long; circulation is still 7.3 %;
  - a reference luxury 4BHK would put the bedrooms in two wings round the living-dining room. That typology is not built yet.
- **4BHK large (5,500 sq ft)** draws but fails two gates: the living room cannot be furnished clear of its openings, and one span is over 6.5 m. It is shown with the failing gates named, never as good.
- The fallback test now uses the two-storey duplex brief: multi-storey programmes still go to the old solver (item 2e).
