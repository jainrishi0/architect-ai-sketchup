# CI-001: why the drafted plans are "totally wrong" (Phase 1 investigation, 2026-11-12)

The owner judged the drafted plans "totally wrong" (2026-11-11). This investigation reproduces that judgement with numbers, traces each failure to the code that causes it, and separates planning-intelligence faults from geometry faults. **No planning code was changed for it.**

## 1. How the failures were reproduced

`engine/architect_engine/plan_quality.py` measures a drafted plan against a reference:

- **The reference** is the medians of 825 published Indian builder unit plans (about 2,100 dimensioned rooms, 12 cities), from `FLAT_ROOM_STATISTICS.md` in the CAD project's knowledge base.
- **Planning practice** comes from `PLAN_TYPE_STUDY.md`: 22 Indian house plans, 71 guide pages and about 55 Scribd plan documents.
- **The tolerances are this investigation's own assumption, stated:**
  - room area within 35 % of the median for that room and flat size;
  - proportion up to 1.35 times the median ratio;
  - carpet area within 10 % of the brief.

**Benchmarks:** the solver's own test briefs, 1BHK (650 sq ft) to 4BHK (5,500 sq ft), drafted by `layout_solver.from_brief`.

| Brief | Carpet drafted / brief | Rooms in range | Worst findings |
|---|---|---|---|
| 1BHK 650 sq ft | **118.5 / 60.4 m2 (+96 %)** | 2 of 8 | Bedroom 3.41 x 9.07 m (1:2.66, real flats 1:1.10); wardrobe passage 1.95 x 7.21 m |
| 2BHK 1,100 | 137.7 / 102.2 (+35 %) | 7 of 12 | Hall 1.95 x 5.10 m; utility 7.8 m2 (median 2.3) |
| 2BHK walk-in | 152.7 / 130.1 (+17 %) | 6 of 12 | Hall 1.95 x 5.90 (1:3.0) |
| 3BHK 1,800 | 188.9 / 167.2 (+13 %) | 9 of 16 | Dining 3.26 x 7.01 m (1:2.15); powder room 1.35 x 3.11 m |
| 3BHK premium | 297.5 / 278.7 (+7 %) | 5 of 17 | Hall 1.88 x 8.75 m (1:4.7); foyer 1.27 x 6.36 m (1:5.0); staff WC 1.01 x 3.96 m |
| 4BHK | 407.6 / 371.6 (+10 %) | 3 of 20 | **Living 4.01 x 15.45 m (1:3.85)**; hall 1.88 x 15.45 m (1:8.2); foyer 1.27 x 7.96 m; staff WC 1.06 x 5.31 m |

For the large briefs, "area" findings partly reflect premium sizes above the market median, so the area reference must be scaled to the brief (corrected in Phase 3). The **proportion** findings and the **small-flat overshoot** do not depend on that, and they are what makes the plans read as wrong.

## 2. Root causes in the code

### Planning-intelligence faults: what the planner decides

| # | Cause | Where | Effect |
|---|---|---|---|
| P1 | **One fixed parti for every brief.** Bedroom wing on the west, a full-width hall strip, the living room south, a "north row" of foyer, study, pooja and powder side by side, and a dining / kitchen / service column on the east. | `layout_solver.py` docstring, `_layout`, `solve` | A 1BHK, a 3BHK and a 4BHK get the same arrangement. The study's own patterns (1BHK with no passage, 2BHK and 3BHK with the bedrooms off one short lobby, suites as chains on a side wall) cannot occur. |
| P2 | **The "options" are not alternatives.** A, B and C are the same solved plan: mirrored, or with the kitchen opened. | `options()` / `VARIANTS` | "Multiple layouts" offers no real choice. |
| P3 | **No plot, road or north.** The brief has a facing direction only. The footprint is whatever the parti needs, never the plot's buildable area; there are no setbacks, no road side and no entrance side. | `programme.from_brief`, `solve` | A plan cannot fit a real site; an irregular plot is impossible. |
| P4 | **Circulation is fixed, not designed.** A 2.1 m hall (`HH = 2100`) always runs the full width of the public column, and a 1.2 to 1.5 m corridor (`CW`) runs the full depth of the wing. | constants `HH`, `CW` | Circulation is 15 to 30 % of small plans (1BHK: hall plus wardrobe passage is about 21.5 m2 of 118). The study says 10 to 15 %, and over 20 % is waste. |
| P5 | **Rooms are placed in the wrong relationships for Indian homes.** A 1BHK gets a foyer, a hall and a corridor; the bedroom is reached through a wardrobe passage; a common bath is skipped (`by["skipped"]`). | `_rooms_of` | The flat feels like a corridor building, not a home. |

### Geometry faults: how the planner sizes and draws

| # | Cause | Where | Effect |
|---|---|---|---|
| G1 | **Rooms are stretched to the footprint depth.** `hs_ = _fit(strips, D)` scales every suite strip so the wing fills the whole depth D. D is set by the public column's minimums (4.2 m living, 2.1 m hall, 3.0 to 4.4 m north row). | `solve`, `_layout` line 105 | With one suite (1BHK), the bedroom takes the whole 9.3 m depth: **3.4 x 9.07 m**. |
| G2 | **The public column width is the sum of the north-row widths.** Foyer, study, pooja, powder, theatre and stair are placed side by side, and the living room and the hall take the same width. | `_layout` lines 113-114 | The 4BHK living room is 4.0 x 15.5 m, the hall 1.9 x 15.5 m. |
| G3 | **Service rooms take the leftover depth of their column.** Utility, staff room and staff WC are as deep as the service row, and their width is area divided by that depth. | `_layout` line 130 | Slivers: a staff WC of 1.01 x 6.91 m, a utility of 1.35 x 6.91 m. |
| G4 | **Leftover width is filled, not removed.** Spare north-row width becomes a "Flexible room" or a "Store". | `_layout` lines 115-122 | The carpet overshoots the brief (CI-002), worst on small plans, where the fixed minimums dominate. |
| G5 | **Proportion is never checked.** `Plan.checks` tests widths, doors, clearances and privacy, but not the long-to-short ratio or the area against the brief. | `rect_plan.Plan.checks` | A 1:8 hall passes every check. |

### Downstream (not causes)

- The SketchUp build (`cad_house`) reproduces whatever rectangles it is given. The walls, openings, finishes and furniture there were reviewed in AI7 to AI10 and are not the source of CI-001.
- The plan editor (AI4) can move walls, but it starts from the wrong parti.

## 3. What the rebuild must change (Phase 2 scope)

1. **A plot model:** plot width, depth or polygon; setbacks; road side; north. The footprint is the buildable area, not the parti's need.
2. **Typologies, not one parti**, chosen by size and plot, each a genuinely different arrangement drawn from the study:
   - compact (1BHK: no passage, bath between living and bedroom);
   - front-public / rear-private with one short lobby (2BHK and 3BHK);
   - a side bedroom wing with a core at mid-depth (3BHK and 4BHK);
   - split bedrooms (master at one end);
   - G+1, public below and private above (villa and duplex).
3. **Room sizing from the programme with proportion limits**, so no room is ever stretched to fill a band. Leftover space becomes a balcony, a terrace or a smaller footprint, never a stretched room.
4. **Circulation as a measured result,** kept to 10 to 15 % of the carpet area, with the lobby only as long as the doors on it need.
5. **An evaluation on every alternative:** room sizes and proportions against market references scaled to the brief, adjacency, circulation share, privacy, daylight, wet-room grouping, structural spans and alignment, furniture fit, and the existing rule checks. The comparison shows why one alternative is better.

## 4. Baselines kept

- The current solver stays as it is (`layout_solver.py`). Its tests, the AI4 to AI6 plan-edit tests and the approved test houses are not changed.
- The rebuild adds a new planner beside it. The pipeline and the panel move to the new planner only when it is measurably better on the same benchmarks.
