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

## Milestone 6 (2026-11-12): 4BHK in two wings, reviewed by two independent AI critics

- **New "wings" arrangement for four suites.** The living-dining room sits in the middle on the facade. Each side has a bedroom wing off its own 1.5 m passage (LOB2 and LOB), and the passages open off the living and dining rooms. The back band runs along the rear wall:
  - an entrance foyer that leads into the living room;
  - the pooja over the staff room, clear of every toilet;
  - the kitchen behind the dining room;
  - a service block: staff WC and powder room (on the passage) over a utility with the rear window and a service door.
- **The wings plan is now the first option for 4BHK.** Score 2430 against 4222 for the passage-across-the-flat plan of milestone 5. Every gate passes. Circulation is 12.5 % and the largest span is 5.45 m.
- **Independent review loop.** Two critic agents on different models read the room table and the rendered sheet.
  - **First round, 4.5/10 and 5/10.** Their shared findings:
    - bedrooms were entered through their walk-ins;
    - there was no service entrance;
    - three baths and the utility had no window;
    - the foyer was a 1.6 m tube;
    - the lobbies were 1.2 x 13 m tunnels.
  - **Fixes:**
    - the bedroom stands on its passage with its own door, and the walk-in and bath sit outboard on the facade, so every attached bath has a window;
    - walk-ins are open to their bedrooms (owner's suite rule), with one door into the toilet;
    - a service door into the utility;
    - wider wing passages (1.5 m) and a wider foyer.
  - **Second round, 6.5/10 and 6/10.**
  - **Rounds 3-5 fixed:**
    - lobby openings are now 1.5 m portals at the foyer end of each passage, not open along their full length;
    - the foyer is 2.5 m wide, with the front door at one end and the opening to the living room at the other (no straight view);
    - the utility sits against the kitchen on the rear wall, with the service door;
    - the staff WC is on the rear wall, with a window;
    - the powder room is on the passage, with a shaft;
    - a window never shares a stretch of wall with an outside door.
  - **Final scores: 9/10 (architect reviewer) and 8/10 (second critic).** Both confirm that every owner rule and code check passes.
- **Still open, from the final review (not fixed):**
  - the column grid: the living room is 7.75 x 6.9 m with no column, and back-band walls do not line up with front-band walls;
  - the home theatre is 8.1 x 3.8 m, between two bedrooms, with no sound lock;
  - the study is 1:2.1;
  - the utility and staff WC are about 1.5 x 4.45 m;
  - the foyer is 1:2.6;
  - the staff room is entered through the kitchen;
  - dead-end passage stubs; circulation is 14 %;
  - glazing is at the 1/10 minimum;
  - the dressing rooms have no window;
  - the plan is about 8 % over the 4,000 sq ft brief.
  - These need a column-grid layer and room subdivision (a store, a sound-lock vestibule) that the planner does not have yet.
- **4BHK large (5,500 sq ft)** still fails gates in both arrangements. Wings fails on dining-kitchen adjacency, because the living room is wide and the kitchen lands under it.

## Milestone 7 (2026-11-12): 1-3BHK through the same two-critic review loop

- **First-round scores:**
  - 1BHK: 5.5-6/10;
  - 2BHK: 6-6.5/10;
  - 3BHK: 5-6/10.
  - Shared findings: bedrooms entered through their walk-ins, a single bed in the 1BHK master, the front door looking straight into the living room, glazing at the 1/10 minimum, and the 3BHK kitchen unable to carry its glazing.
- **Fixes, all generator-level:**
  - **Bedroom doors.** Every bedroom now has its own door on its passage. Entry through the walk-in remains only as a heavily penalised last resort, and no current brief uses it. Tested for 1BHK to 4BHK.
  - **New 3BHK variant.** Every bedroom sits on the rear facade off one passage, with its walk-in and bath beside it, baths on the rear wall with windows, and baths paired back to back. The powder room is at the head of the first suite's strip.
  - **Hard rule.** A kitchen, bedroom or study whose outer wall cannot carry glazing of 1/10 of its floor is rejected. Windows are now sized to 1/8 of the floor.
  - **Front door.** It sits at the end of its wall away from the living room, and the opening into the living room is at the other end, so the way in turns a corner.
  - **Passage openings.** A passage over 9 m opens from both the living and the dining room. Openings are 1.5 m portals.
  - **Beds.** A 1.5 m Indian double bed (60 x 78 in) goes where a queen does not fit, never a single in a master bedroom. A bed head avoids a wall backing the living room, dining room or kitchen when another solid wall allows it.
- **Second-round scores:**
  - 1BHK: 6.5-7/10;
  - 2BHK: 6-6.5/10;
  - 3BHK: 6.5-7.5/10.
- **Still open, from the reviewers, not fixed:**
  - 2BHK has no common toilet. Both baths are attached, as the brief's programme gives.
  - Wardrobe runs are 0.9-1.5 m against a 2.4 m norm.
  - Passages are 10-14 % of the plan against a builder norm of about 7 %.
  - 1BHK has no utility, and its bedroom band is 2.95 m deep, so the bed head sits on the window wall.
  - Spans and a shared column grid.
  - No AC ledge. A balcony off the living room is drawn (`p.balconies`); the reviewers missed it because the data handed to them left it out.
  - Plans are 5-8 % off the carpet brief.

## Milestone 8 (2026-11-13): review loop to 8-8.5/10

The owner asked for at least 9/10. Two AI critics re-scored all four plans each round, about eight rounds in all.

**Final scores:**

| Plan | Critic 1 | Critic 2 |
|---|---|---|
| 1BHK | 7.5 | 8.0 |
| 2BHK | 8.0 | 8.5 |
| 3BHK | 8.0 | 8.0 |
| 4BHK | 8.5 | 8.5 |

**Rules added** (all in `planner.py`, each tagged "reviewers" in the code):
- **Toilets and service rooms:**
  - a common toilet off the passage when there is no powder room (hard rule);
  - a utility in every flat, 1BHK included (`programme.py`).
- **Doors and openings:**
  - passage doors keep 1 m (in plan) from passage openings, and are staggered 900 mm where they can be;
  - the foyer's front door sits at the far end from the living room's opening, so there is no straight view in;
  - a 1BHK may put a short foyer in the back band.
- **Beds:**
  - a bed head never goes on a glazed wall, a wall backing the living, dining, kitchen, theatre, bath or utility, or another bedroom's bed-head wall, when any solid wall takes it;
  - placement searches the whole wall;
  - every bed keeps 600 mm on both sides;
  - a 1.5 m double bed where a queen does not fit;
  - bedrooms at least 2.85 m clear.
- **Living and theatre:**
  - a corner living room keeps its side wall solid for the TV;
  - the sofa faces the TV at 2.4 m where possible, and stays clear of the balcony door;
  - living rooms at least 3.6 m clear;
  - theatre seating 3.5 m from the screen.
- **Dining:** the table tries both orientations, and every chair keeps 300 mm to pull out.
- **Wardrobes:** walk-in alcoves of 3.0-3.6 m², with a 1.5 m clear depth preferred; wardrobe runs up to 3 m.
- **Kitchen:** an island with 1.07 m aisles where the brief asks for one.
- **Daylight:** windows at both ends of a passage that meets a facade; attached baths on the facade.

**Not reaching 9, honestly:**
- **No column grid:** living rooms of 7.5 m and a theatre of 8.4 m span without a column, and walls in different bands do not line up.
- **Proportions:** the 4BHK study and theatre are 1:2.1, and the utility and staff WC are strips.
- **Wardrobes:** runs of 0.9-1.5 m in small bedrooms, and a 1.3 m master walk-in.
- **Circulation:** 10-14 %, with dead-end stubs.
- **Forced by room size:**
  - bed heads on the dining or TV wall in the 1BHK and 2BHK;
  - two doors facing each other across the 1BHK passage.

These need a grid layer and room subdivision (stores, sound-lock vestibules, linen cupboards) that the planner does not have yet.

## Milestone 9 (2026-11-13): G+1 stacked duplex on the new planner (checklist item 2e, part 1)

- **Two-storey programmes now draw on the new planner** (the duplex brief: 3BHK, 2,600 sq ft, lift). Each floor stands on the same walls.
  - **Ground floor:** the foyer, a U-dogleg stair (2.7 x 3.6 m, with a facade window) and a 1.8 m home-lift shaft beside the foyer, the living, dining room and kitchen, the utility and half the suites.
  - **First floor:** the master suite takes the largest suite position. The living room becomes the family lounge, with the lift door off it, so the lift is step-free on both floors. The space over the foyer is a reading nook, the dining room a library, the kitchen a home office, the utility a laundry. A spare suite becomes a study suite with its own wardrobe and bath.
  - **Rules:** each floor takes half the brief's carpet, and the ground rooms are scaled to fit. Every gate and check passes on both floors. The first floor is checked from its stair head.
- **The sheet draws the stair** as two flights with 280 mm goings, a spine wall, a landing, a cut line and an UP arrow (`plan_edit._stair_svg`).
- **Reviews:**
  - first try: 6.5/10 and 6.5/10 (oversized, empty upper rooms, lift off the half-landing, a 15 m² stair hall);
  - round 2: 7.5/10.
- **Still open:**
  - the bedroom lobby is small and its doors face each other;
  - wardrobe runs are 0.9 m;
  - the upper floor is a relabelled ground floor rather than a plan of its own;
  - the living room is the only route through the ground floor.
- **Not yet:** three or more storeys (they fall back, labelled, to the old solver), narrow-plot houses with a setback, and multi-flat floors round a stair and lift core.

## Milestone 10 (2026-11-13): typical floor round a core, and a narrow-plot house (checklist item 2e, part 2)

**Typical floor** (`floorplate.plate`):
- Two flats mirrored about a stair and lift core. The flat is drawn once by the planner (every gate passed on its own), placed twice, and both front doors open onto one lift lobby across the front of the core. Behind the lobby are a 1.8 x 2.1 m lift and a U-dogleg stair; the stair runs along the core or across it, whichever keeps every room lit. Behind the core, an open court lights the stair.
- Core checks: both front doors on the lobby, the lobby at least 2 m clear, the stair flights at least 1.2 m, no window on a wall the core covers, every habitable room keeps a window.
- Results:
  - 3BHK: passes every core check.
  - 2BHK: fails, honestly. The master bedroom's only window is on the wall the core needs.
  - 1BHK and 4BHK: refused with `Unsupported`, because their front doors are on the front or rear wall.
- Reviewed 7.5/10 by both critics. Open:
  - the two front doors face each other across the lobby;
  - the court lights only the stair;
  - a single stair limits the block's height (fire);
  - the pooja shares a wall with the lift.

**Narrow-plot house** (new `deep` arrangement):
- A brief may give `plot_ft` or `plot_m`. The programme takes the buildable box after assumed margins: 3 m front (parking or a lawn), 1.5 m rear, 1 m each side, flagged in the warnings as byelaw-dependent.
- Layout: the drawing room and foyer across the road front (the front door on the road), then the dining, kitchen and utility, then the suites. A side passage starts behind the drawing room and has a window every 3 m.
- The width is fixed to the plot, and a plan off the plot breaks a hard rule. A house passage may take up to 18 % of the carpet (`Plan.checks`' own limit).
- A 2BHK of 1,100 sq ft on a 30 x 80 ft plot passes every gate.
- Reviews: 5.5/10 and 6.5/10 before the road entrance and passage windows were added. Open:
  - bedrooms are entered through their dressing room (the bedroom-on-the-passage option is generated, but a 5.7 m wide row makes small bedrooms too shallow);
  - the utility is a strip;
  - no stair to the terrace.
- A 3BHK of 1,500 sq ft on 35 x 90 ft does not draw yet: the dining room and kitchen cannot both reach a facade without a light court.

## Milestone 11 (2026-11-13): column grid and room splitting

**Grid:**
- Wall lines of different bands closer than 300 mm merge onto one grid line (`planner._snap`), so the frame runs straight through the plan. A merge that would squeeze a room under 1 m is skipped.

**Columns** (`planner._columns`, rebuilt on `_wall_lines`):
- a column at each end of every straight wall line and at every junction of three or more rooms, none closer than 1.2 m;
- along every wall line, no beam longer than 6 m: the extra column goes at the nearest wall junction, else at mid-span;
- spans are measured only along walls (`_spans`); two columns that merely share a line are not a span.

**Room splitting** (`planner._split_long`):
- A home theatre or study longer than 1:1.5-1.6 carries its far end as its own room: an AV and equipment store, or a store, with a door from the room. The room keeps the end on its passage.
- A study lit from its far end is not split, so it keeps its window.
- The 4BHK theatre is now 5.9 x 3.95 m.

**Reviews:**

| | 1BHK | 2BHK | 3BHK | 4BHK |
|---|---|---|---|---|
| Critic 1 | 7.5 | 7.5 | 8 | 8.5 |
| Critic 2 | 8.25 | 7.75 | 7.25 | 8.5 |

- These scores came before the column rewrite. Both critics found long band lines with columns only at their ends, which the rewrite fixes and a test now checks.
- Still open:
  - the theatre door opens straight onto the passage (no true sound lock);
  - doors facing across small lobbies;
  - 1.2-1.5 m wardrobes;
  - the utility windows in the 2BHK and 4BHK.

## Milestone 12 (2026-11-13): reviewer pass after the grid

**Fixes:**
- **Frame:** columns never stand in a window or balcony door; they move to the jamb.
- **Beds:** a bed takes a smaller size on a solid wall before a bigger size under a window, on the TV wall or back to back with another bed.
- **Wardrobes:**
  - a second wardrobe run only as an L, never facing the first;
  - walk-in alcoves of 4.0 m² (master) and 3.6 m², so most runs are 2.4-2.7 m.
- **Services and passages:**
  - a utility without a window costs more;
  - windowless baths get an 800 x 600 mm ventilation shaft where a corner allows (400 mm only as a last resort);
  - passage doors keep 0.8-1 m from openings before they give up the stagger.

**Scores:**

| | 1BHK | 2BHK | 3BHK | 4BHK |
|---|---|---|---|---|
| Critic 1 | 8 | 8.5 | 8.5 | 8.5 |
| Critic 2 | 8.5 | 8.75 | 8.5 | 8.75 |

Both critics verified that the structure is resolved in all four: every wall line has columns at most 6 m apart, and no column stands in an opening.

**Still below 9:**
- **1BHK:** its 1.2 m passage cannot stagger two doors; the bed head sits on the dining wall because no other wall is long enough for a double with 600 mm each side.
- **2BHK:** the foyer is 1:3.4.
- **3BHK:**
  - the living room is 4.1 m clear, so the sofa is 1.8 m from the TV;
  - Bedroom 3's wardrobe is 1.2 m.
- **4BHK:**
  - the theatre door opens straight onto the passage;
  - the study is 1:2.2;
  - the utility is a 1.5 m strip;
  - the living slab is 7.5 x 7 m with no intermediate beam.

## Milestone 13 (2026-11-14): CI-001 phase 3 scores, and the first roadmap items

- **Phase 3, four explained scores** (`plan_quality.scores`). Each score is 0-10, and every point rests on a measured fact listed beside it:
  - **adjacency:** the reference links, and every bedroom off a passage;
  - **privacy:** `Plan.checks`' zoning rules;
  - **daylight:** glazing against floor area, with 1/8 earning full marks;
  - **structure:** the longest beam along a wall line.
- `docs/CI001_SCORES.md` compares the old solver and the new planner on every benchmark brief. The new planner scores 10 on all four, because these are the rules it was built to meet. The scores are no verdict on design quality; the critics' 8-8.75 are that.
- **Elevations and section** (`elevations.building_sheet`):
  - four exterior elevations with every window and outside door at its sill and head, balcony rails, pilasters where columns meet a facade, FFL and roof levels, and the overall dimension;
  - a cross-section through the middle of the plan: cut walls in poché, slabs, room names, the stair cut;
  - a title block;
  - heights are standards: 450 plinth, 3000 floor to floor.
- **PDF** (`pdf_export.export`): the sheets print into one multi-page A3 landscape PDF through the installed Chrome or Edge, headless and with its own temporary profile. Nothing new is installed. Checked: the duplex prints to 3 pages of 1191 x 842 pt.
- **Spiral stair:** `stairs.plan("spiral")` and `build`.
  - Wedge oak treads round a 220 mm steel column, balusters, and a handrail approximated by segments between treads.
  - The going is measured on the walk line (two thirds of the way out), and every stair rule is checked. A 2.2 m room takes 17 x 185 mm risers, a 250 mm going and a 331 deg sweep, and passes. A room under 1.5 m is refused with the size it needs.
  - Asked for in words ("make the staircase a spiral"). The plan sheet still draws a stair room's flights as a dogleg.
- **Sloped roofs** (`roofs.py`):
  - **Gable:** two sloped 150 mm RCC slabs under clay tiles (a new terracotta finish), masonry gable ends and a ridge.
  - **Hip:** one tiled mass with four slopes; a square plan gives a pyramid.
  - Every mesh is closed and faces outward (tested).
  - Pitch is checked at 22-45 deg and eaves at 450-900 mm; these are stated assumptions from tile practice, not a code.
  - `cad_house` builds the roof in place of the parapet and terrace screed, and the elevations draw its outline.
  - Asked for in words ("give it a hip roof at 30 degrees"); a 15 deg pitch is refused.

## Milestone 14 (2026-11-14): construction details

- **Sheets** (`details.detail_sheets(name, roof=None, stair=None, floors=1)`): typical details drawn from the engine's own standards, two SVG sheets (D-01, D-02) that print to two A3 pages through `pdf_export`.
  - **D1 external wall section**, ground to coping: apron falling away at GL, foundation stub, plinth masonry and filling, RCC plinth beam 200, DPC at FFL -0.040, splayed plinth band, PCC 100 with anti-termite treatment, tile on a bed; sloped sill with a drip, window head and sill members, lintel 150 with 150 bearing, chajja with a sloped top and drip groove; roof slab, screed (coba) to a 1:100 fall, membrane on a 75 fillet turned 300 into a chase, protective screed and china mosaic, scupper; parapet 115 x 1000 flush with the wall face (stiffener posts noted), coping falling to the roof with drips. Levels GL to slab top.
  - **D2 floor and skirting:** wall on the slab, plaster both faces, bed and tile stopping at the plaster.
  - **D3 bathroom floor:** membrane on the slab, up 300 (1800 in the shower), corner fillet, 1:50 falls to the trap from the wall and the threshold, trap pipe in a sleeve, stone threshold on a bed with a true 20 drop, wall layer order.
  - **D4 stair:** the given stair's riser and going, waist square to the pitch, oak treads with anti-slip nosings, rail 1000 above the nosing line, three balusters a tread.
  - **D5 eaves** (sloped roof only): ring beam following the slope, sloped slab, membrane, counter-battens and battens, clay tiles oversailing the fascia into a gutter on brackets.
  - Scale bars instead of ratios (the sheet is fitted to the paper), sheet number, date, revision, "not checked".
- **Parapet:** `cad_house` now builds the terrace parapet 1000 high (was 900), matching the detail.
- **D6 intermediate floor** (`floors > 1`): RCC beam 230 x 450 cast with the slab, walls above and below, render grooves at the brick/RCC joints, floor build-up, soffit plaster, first-floor FFL. All levels follow one 3000 floor to floor: the clear height under the slab is 2750 once the 200 slab and the 50 floor build-up sit in it (the model builds 2800 walls on 200 slabs).
- **Stairs** (`stairs.plan`, straight and L): the fewest risers and up to four more are tried; the layout kept is the one whose 2R+G is nearest 630 (an assumption: the middle of the 600-640 band guides prefer, inside the knowledge base's 550-700 rule). A 5.6 m straight room now gives 17 x 176 with a 288 going (2R+G 640, was 16 x 188 / 300 = 676). The U dogleg in `cad_house` keeps its own going-led count.
- **Reviews** (two reviewer agents, five rounds): 5.5 and 6 at first; 8 (round 2, second reviewer) and 8.8/10 (round 4, first reviewer); the round-4 items are fixed since (levels on one floor to floor, an open scupper with a spout, trap and pipe at real sizes, the beam and slab drawn as one pour, a downstand dimension), not re-scored.
- **Round 5:** two sheets so every text is 2.5 mm or more on A3; callouts wrap; break lines at every cut edge; level labels inside the drawing on a white halo; plaster behind the parapet's membrane and under the lintel. Reviewer: **9.1/10**.
- **Open, honestly:** hatch cells are a fixed size on the sheet (as paper-space hatching is); the eaves pitch is not drawn as an angle; D4 draws three steps; the anti-slip insert is too small to read.

## Milestone 15 (2026-11-14): roof drainage

- **`drainage.py`:** `plan(footprint, roof=None)` and `build(dr, z_top, z_ground)`.
  - **Flat terrace:** scuppers through the parapet at the screed's low edge, spread evenly, as many as the roof area needs.
  - **Long terrace:** when a one-way 1:100 fall would make the screed thicker than 150 mm at its high end, the screed falls both ways from a ridge at the middle, with outlets on both edges. `cad_house._screed(two_way=True)` builds it as one closed solid, and the sides follow the ridge.
  - **Sloped roof:** eaves gutters (gable two, hip four), with down pipes along each one.
  - **Down pipes:** 100 mm, from the outlet or eaves down to the ground, 100 mm off the wall face (clear of the plinth band), in the model, the report and the BOQ.
- **Checks**, all stated assumptions, none a code claim:
  - one 100 mm pipe for every 40 m2 of roof (regional practice for about 100 mm an hour of rain; NBC Part 9 and the site's rainfall govern);
  - water runs at most 9 m to an outlet;
  - the screed is at most 150 mm deep at its high end.
- **Tests:** a flat terrace by area; a 16 m deep terrace falling both ways; a two-way screed that is closed and rises to 120 at the middle; gable and hip gutters and pipes, with closed meshes; and the built duplex carries the drainage and passes its checks.
- **Open:** the elevations do not yet draw the down pipes; the scupper is not cut in the model's parapet (the detail D1 draws it). Not a structural design; nothing here claims code compliance.

## Milestone 16 (2026-11-14): drainage review fixes, down pipes on the elevations, a curved roof

- **Drainage after review (6.5 to 8):**
  - The terrace falls across its shorter side: to the west, or to the rear on a wide plan, never to the prime facade.
  - Outlets go on every low-facing edge, so an L or U notch gets its own; there are at least two outlets.
  - `drainage.clear` slides each pipe along its own wall, off chajjas and balconies, 600 apart. Any it cannot place fail the check `drainage.clear`.
  - A sloped or curved roof over a non-rectangular plan fails the check `roof.footprint`.
- **Elevations:** every down pipe is drawn on its facade, from the same plan and clearance as the model, with a shoe at the ground.
- **Barrel roof** (`roofs.plan("barrel", rect, rise_pct)`): a 100 mm RCC shell springing at the wall lines on upstand edge beams, with lips falling 1:10 out to the eaves and masonry ends cut to the same curve.
  - The rise is checked at 1/8-1/5 of the span (an assumption), and 5-50% is a hard bound.
  - The top slab stays as the ceiling below.
  - It is drawn on the elevations with a crown level, and asked for in words ("curved roof", "barrel vault", "rising 18%"). A pitch in degrees is refused with the reason.
- **Reviews:** drainage 8/10 and barrel 7.5/10 in round 2. Round 3's fixes (rear fall, own-wall sliding with spacing, edge beams, sloped lips, refusing degrees) are not re-scored.
- **Open:** rainwater heads and swan-necks, terraces on lower storeys, rainfall intensity as a parameter, and a roof split over an L plan.

## Milestone 17 (2026-11-14): the site

- **`site.py`:** `plot_from_brief`, `plan(plot_mm, house, door, plinth, avoid, facing)`, `build`, `sheet`.
  - A house with a plot (the brief's `plot_ft`/`plot_m`, or "the plot is 30 x 60 ft" in words, with a too-small plot refused with the size it needs) gets:
    - a 230 boundary wall, 1.2 m at the street and 1.8 m at the sides and rear, with piers at the gates and every 3 m;
    - a 3 m vehicle gate and a 1 m pedestrian gate, with a pier between them;
    - a paver drive with a 2.5 x 5 m car bay, and a stone path to the entrance;
    - entry steps of 150 risers with a 1 m landing at the real entrance (a front door straight out; a side door on a narrow margin down along the wall);
    - lawn round the house.
  - The house build carries it (`report["site"]`); the site plan sheet shows the setbacks, areas and coverage, a north point from the facing, a scale bar and the checks.
- **Checks** (assumptions, the city's byelaws govern): setbacks (3 m front, 1 m sides, 1.5 m rear at the outer faces), parking, steps, gates, pedestrian gate in place, and drive, path and steps clear of ground-floor balconies.
- **Findings, reported rather than hidden:**
  - On the 30 x 80 ft narrow-plot 2BHK the side margins are 872 mm, not 1000, and the rear 1084 mm, not 1500, because the planner fits wall centres to the buildable box. A plan fitted to the outer faces did not fit the plot at all. Ground coverage is 67%, against a 60% assumption.
  - The 3 m front setback cannot park a 5 m car: inside the wall and the gate's swing it needs about 5.6 m.
  - The side entrance's steps are under 1.2 m wide.
  - The front balcony leaves no 3 m clear for the drive.
- **Review:** 6.5/10, then 7.5/10 after the rework (entrance on any side, balconies, landing, piers, honest parking, sheet). Round 3 is not re-scored: the path ends at the flight's foot, parking is measured inside the gate swing, the gate piers are drawn once and stand above the leaves, RCC copings are back, and there is a coverage check.
- **Open:**
  - the planner should fit outer faces, put the foyer door on the front when the side margin is under 1.5 m, and keep a front balcony clear of a 3 m drive;
  - the entrance is chosen by wall, not by room;
  - foundations and retaining walls;
  - an entrance ramp (ramps.py exists);
  - services (septic, sump, rainwater pit).

## Milestone 18 (2026-11-14): the planner fixed for the site's findings

The site's checks found the narrow-plot 2BHK over its setbacks, entered from a side wall, and with a front balcony in the drive's way. Each is fixed in the planner, not hidden in the site:

- **Outer faces:** the planner fitted wall centrelines to the buildable box, but the model's outer face stands 225 mm out of the plan line on every side (measured). The plan now fits the box less that.
  - When the plot is tight, the rooms are scaled down, at most to 80 %, enough to clear the side margins. A squeeze of 1.12-1.24 was tried; 1.24 is the least that clears 1 m.
  - The "deep" arrangement now tries the full buildable width, not width less 400 (the old allowance double-counted).
  - If no plan fits at the outer faces, the planner plans on the wall centres instead, its setback gate failing with the shortfall named (`setback_shortfall_mm`). That is better than an unrelated fallback plan. A plan inside the setbacks always ranks before one outside them.
- **The entrance on the road:** a house on its plot keeps its foyer, and so its front door, on the road facade.
- **No front balcony on a plot house:** the living room opens on the front garden; a 1.5 m balcony slab would take half the 3 m setback the drive and steps need. Flats and houses without a plot keep it.
- **Result, the 30 x 80 ft 2BHK:**
  - a 6.5 x 18.7 m plan, entered from the front;
  - side margins 1097, rear 2234, ground coverage 60 %;
  - every site check passes except parking, which is real: a 5 m car needs about 5.6 m inside the gate, and an 80 ft plot cannot give both that and the rear margin. It needs a porch or a stilt.
  - Circulation is 18.3 %, just over its 18 % gate, and is reported as such. It is the cost of the narrower plan: the planner cannot meet both the 1 m margins and 18 % here, and the setbacks rank first.

## Milestone 19 (2026-11-14): the planner's plans build every room in SketchUp

- **Found by the roadmap session:** with the pipeline on the planner, the 3BHK built only 8 of its 17 rooms. Living, dining, kitchen, foyer and passages never closed, and their furniture was skipped as "outside any room".
- **Cause** (`cad_house.storey`): rooms are the inner loops of the wall hatch with every opening closed. `boundary()` cancels only identical triangle edges, so a closing quad set against a wall end that a junction vertex splits left stray edges, and the loop never closed. The 31 stated openings were all right.
- **Fix:** `_union_loops`, a shapely union of the same triangles and quads, finds every loop. It is used when it finds more rooms, so plans that already closed keep their exact loops.
- **Result:**
  - the 3BHK builds 17/17 rooms with nothing outside a room (was 8);
  - the planner's 2BHK and 3BHK premium build every room (`test_planner.BuildsEveryRoom`).
- The pipeline can go back to `planner.from_brief`, which is the roadmap session's switch. The SketchUp flow checks written for old-solver plans still need updating for planner plans.

## Milestone 20 (2026-11-14): up to three options for the owner

- **Before:** the AI4 panel lets the owner choose between drafted options, but `planner.options` gave one per arrangement that met the hard rules. That was often just one: a 2BHK of 1400 sqft got 1 option, and a G+1 3BHK with a lift got 1.
- **`_pick`:**
  - every arrangement's best that passes its gates comes first;
  - then runners-up that pass and differ;
  - then the best that fail, titled "Does not meet every rule".
  - A runner-up of the same arrangement is titled "a variant of A". Fewer than three, or all from one arrangement, is said in each option's `options_note`.
- **`_differs`:** another plan has another footprint (over 600 mm), or at least 30 % of its main rooms (living, dining, kitchen, bedrooms, foyer) moved over 600 mm. That must hold against the plan as drawn and against its left-right and front-back mirror images, so a flipped copy is never offered as another option.
- **The runners-up used to fail only the carpet gate** (82-89 % of the brief). The search now prices carpet against the brief: steeply under 92 %, and over 108 % as the owner's cost overrun.
- **Result:**
  - the 2BHK brief: 3 options, all passing (29/29), variants of one arrangement in proportion, as its note says;
  - the G+1 3BHK with a lift: 2 options, 60/60. Its third candidate was too close to the first; the note gives the reason.
- **Review:** the reviewer read the code (it could not run it) and found the mirror loophole, unweighted rooms, no oversize penalty, failing options untitled, and the variant labels and stale docstring. All are fixed.

