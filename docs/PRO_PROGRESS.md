# Professional quality roadmap: live progress (Q0-Q11)

Plan and acceptance criteria: `docs/PRO_QUALITY_AUDIT.md` section 3. Baseline tag: `quality-audit-baseline`.
Status values: done (tests run and pass), in progress, pending, blocked. Nothing is marked done without a test run.

| # | Milestone | Status | Evidence |
|---|-----------|--------|----------|
| Q0 | House integration test | done | engine 65 tests OK; SketchUp 5/5 incl. save-close-reopen; 328 clashes open (see below) |
| Q1 | Model organisation | done | engine 66 tests OK; SketchUp house 6/6, standard 80/80; 0 untagged of 1312 groups / instances |
| Q2 | Layered walls, reveals | done | per-wall solids (synthetic 13 + 13 = drawn pieces; real house 48 + 41, area exact); external + internal reveals at 100 % of windows; engine house tests 9/9, SketchUp house 9/9, one-click 4/4 |
| Q3 | Structure | done (visual) | corner / junction columns carved from the wall hatch (5 per storey on the test plan, 9 + 7 real), chajja over 100 % of windows, plinth, parapet + coping, roof screed 1:100; engine 10/10, SketchUp house 9/9, one-click 4/4 |
| Q4 | Profiled trims | done | architraves (70 x 15 stepped, 45-degree mitred heads) on every door face; 90 mm cove cornice in flat / false-ceiling rooms, mitred; skirting stops at architraves; engine house 11/11, SketchUp house 9/9 |
| Q5 | Door / window families | done (static) | 7 door + 7 window families, transom, mullions, glazing beads; all solid, no in-unit clash (engine), 16-family gallery solid in SketchUp with close-ups; opening schedule in the report; stopper clashes 88 -> 82 |
| Q6 | Functional components | done | kinematics on every moving part (14 opening families, 19 parts; every casework shutter / drawer); open / half / close, undoable (right-click); 9-point suite: engine poses (rigid, axis, no collision) + SketchUp (move, axis, rigid, hardware, undo, close, save / reopen) |
| Q7 | Ceilings for any room | done | coves for any outline (AI2a) + GI framing on every board ceiling, clear of every light; aluminium LED channel; 600 mm access panel in false ceilings; RCP scenes per floor (Drawings tab) |
| Q8 | Stairs and railings | done | RCC flights + oak treads (25 nosing) + landing + strings; continuous 900 mm handrail; balusters <= 100 clear; 1000 mm guard on open well edges; rise / going rules checked; clashes 91 -> 88; every stair part solid in SketchUp (exemption removed) |
| Q9 | Furniture integration | done | clash records 82 -> **0** (budget empty: any clash fails); furniture off the lining, feature panels stop at windows, decor clear of shades; circulation report (door swings vs floor items) |
| Q10 | Presentation package | done (viewport) | one click: exteriors, per floor plan / cutaway / dollhouse / RCP, eye-level views, opening schedule CSV, stair data, checklist.json with every image checked |
| Q11 | Photoreal | polished, owner visual gate pending | physical sky + sun, window portals, 89 downlight spots + lamp bulbs from the model, AgX Medium High Contrast, firefly clamp, OptiX GPU (7 views in about 1 min); 7/7 image checks pass |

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

**Clashes: 328 unresolved.** This table is superseded by the reconciled register under Q1. These are not accepted quality. Each pair is budgeted in `test_house.py` with the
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

## Q1 - model organisation, hierarchy and tags (2026-11-07)

### What changed
- **Hierarchy** (`cad_house._organise`):
  - Every part has a place: `ARCHITECT AI House / <Storey> / <Zone> / part`.
  - A storey is `Ground floor`, `First floor` or `Roof`.
  - A zone is a room (`Living`, `Bedroom 2` ...), the storey's `Shell` (walls, slabs, lintels, sill walls, doors, windows, stair) or `Roof structure`.
  - Room membership is recorded where each part is created, not guessed from geometry.
- **Tags**: one system tag per part. There are 15 system tags:
  - architecture and structure: `AI Walls`, `AI Structure`, `AI Stairs`, `AI Doors`, `AI Windows`;
  - finishes, ceilings and trim: `AI Floor finishes`, `AI Wall finishes`, `AI Ceilings`, `AI Trim`;
  - lighting: `AI Lighting`;
  - furniture, fittings and styling: `AI Furniture`, `AI Joinery`, `AI Sanitary`, `AI Soft furnishings`, `AI Decor`.

  The house group (`AI House`), storeys (`AI Storey - Ground` ...) and zones (`AI Room - Ground living`, `AI Shell - Ground`, ...) carry their own tags.
  - **Tag folders**: `ARCHITECT AI - Systems`, `- Storeys`, `- Rooms`.
  - **Visibility**: a part shows only when its system, storey and zone tags are all on, so you can show or hide by category, storey or room from the Tags panel.
  - **Nested parts**: nested component instances carry their part's system tag. Plan-symbol nodes keep `AI Plan Symbols`.
- **Names**: meaningful and unique inside each zone.
  - Openings have schedule references: `Door G-D1`, `Window F-W3`.
  - Lintels and sill walls name their opening: `Lintel over G-D1`, `Sill wall under G-W2`.
  - Curtains name their window: `Curtains - G-W1`.
  - Slabs are `Floor slab - First 2`.
  - Repeated items are numbered in build order: `Dining chair 1..4`, `Downlight 01..`.
- **Builder** (`builder.rb`):
  - `op['path']` creates the tagged containers once per build.
  - `op['tag']` and `op['tag_folder']` now tag solids and boxes.
  - Furniture item groups now carry their tag. Before, they were Untagged: these were the 200 untagged top-level parts.
- **Unchanged**: geometry, materials, dimensions, definitions and positions. The op count stays 200. The clash total stays exactly 328 with the same pairs; this is asserted in `test_house`.

### Acceptance results
- **Engine**: 66 tests OK, including the new `test_organisation`.
  - It checks the system tag set and folders, and the 9 expected zones.
  - It checks that names are unique inside each zone and that no names are auto-generated.
  - It checks that the shell holds only walls, structure, doors, windows and stairs, and the opening references.
- **SketchUp `-House`** (fresh launch): 6/6.
  - `house_hierarchy`:
    - 1312 groups / instances, **0 untagged**, 0 auto-generated names;
    - 3 storeys and 9 zones;
    - each of the 200 parts sits in its zone with its system tag;
    - tag folders hold Systems 15, Storeys 3, Rooms 9.
  - `house_hierarchy` visibility: hiding `AI Lighting` hides exactly its 85 parts, `AI Storey - First` its 94 and `AI Room - Ground living` its 31, and nothing else changes.
    - Proof renders: `tmp/synthetic/house.vis_no_first_floor.png` and `house.vis_ground_living_only.png`.
    - Hierarchy listing: `tmp/synthetic/house.hierarchy.txt`.
  - `house_reopen`: 1312 entities identical after save, close and reopen, including path, name, tag, material and geometry. Tag folder membership is also identical, and 0 groups are untagged after reopen.
  - `house_vs_ops`: names and solid bounds match the operations; all leaf solids are manifold. The stair is the known Q8 exception.
- **Standard SketchUp self-test**: 80/80, so the room pipeline is unaffected by the Builder change.
- **F0-F3 inspection**: 224 checks, 0 failed.
- **Private real house** (engine only): 476 parts, 3 storeys, 25 zones, 0 duplicate names.
  - Four rooms the plan does not identify are named `Room 1..4`. This is the existing room typing; Q1 does not reclassify rooms.

### Known gaps (not Q1 scope)
- There are no electrical points in the house pipeline yet, so there is no `AI Electrical` tag.
- Room types come from furniture blocks. Unidentified rooms stay `Room n`.
- The visibility renders show the ceiling from above, as expected. They also show downlight bodies poking through the ceiling, the open Q7 defect.

### Clash register (reconciled 2026-11-07; supersedes the Q0 table)
- 328 clash **records** are counted once each. Every pair type is in exactly one class (asserted in the test).
- The downlight records belong to one defect per fitting, "downlight not housed": 80 fittings, 160 records. In each, the body crosses both the ceiling layer and the slab above.
- In the Q0 table, the 80 body-ceiling records were wrongly listed as "intentional". They are now defects, fixed together in Q7.
- Intentional means "really built into the other part"; it is still unresolved until the cut-out or recess is modelled.

| Class | Pair | Records | Depth | Fixed by |
|-------|------|--------:|------:|----------|
| intentional | stone sill / sill wall (sill bedded in masonry; recess missing) | 8 | 20 mm | Q2 / Q4 |
| intentional | stair flight / landing slab (monolithic RCC; joint not modelled) | 1 | 200 mm | Q8 |
| defect | downlight not housed: body through the ceiling layer (80) and inside the roof / floor slab (45 + 35) | 160 (80 fittings) | 6 / 74 mm | Q7 |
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
| | **total** | **328** (9 intentional, 319 defect) | | |

Visual defects kept for their milestones:
- stair as stacked blocks with no railing (Q8);
- kitchen with one countertop per unit and no backsplash, sink or hob (Q9);
- flat skirting and no architraves (Q4);
- simple doors and windows (Q5).

## AI track - AI0: design decisions as data (2026-11-07)

Plan: `docs/AI_INTERIOR_DESIGN_AUDIT.md`. Nothing was installed and no AI model is used.

### What changed
- **`engine/architect_engine/design_spec.py`** (new): the design specification, version 1. It holds:
  - a house `style`;
  - `room_types` defaults for floor, walls (a finish, or lower/upper with a split height), ceiling (flat, or cove with width and drop), skirting and furniture style;
  - per-room overrides keyed by a stable room id (`G-R1` = ground floor, room 1, in plan order), plus room `type` and `name`;
  - a `sources` label per decision: existing, user, recommended, inferred or unresolved.
  - `validate()` is a trust boundary: unknown keys, finishes, styles, room types and out-of-range numbers are rejected with the value named.
- **`cad_house.build(..., design=None)`** reads every interior decision from the spec instead of constants (the old `PALETTE` and `COVE_W/COVE_DROP` are gone):
  - floor and wall finishes, the wall split height, cove on or off and its geometry;
  - skirting, room type and name, and the furniture construction style, which is passed to `catalog.generate`.
  - A decision marked `unresolved` is **not built**; it is listed in `report["unresolved"]`.
  - A cove asked for in a non-rectangular room is **reported** in `report["cove_unsupported"]`, not faked. Polygon coves come in AI2 (Q7).
- **`report["rooms"]`**: room inventory with id, storey, type, type source (plan furniture, drawing profile, unknown or design), name, area and vertex count.
- **`tools/house_from_plan.py <base|--synthetic> [design.json]`**.

### Acceptance results
- **Default spec = pre-AI0 house, byte for byte.** The operations are identical to commit 0fa69ab for the synthetic house (hash `9b59eb6a…`) and for the private real house (476 operations).
- **Engine**: 74 tests OK, 8 of them new in `test_design_spec`:
  - the default spec reproduces the house;
  - room inventory;
  - a one-room change alters **only** that zone (zone hashes);
  - room type and name override;
  - unresolved decisions are left out and reported;
  - style reaches the furniture generators;
  - 9 invalid specs are rejected;
  - cove-unsupported is reported.
- **SketchUp `-House`**: default 6/6; bedroom-change design (`F-R1`: sage walls, terrazzo floor, flat ceiling) 6/6.
  - Renders `tmp/synthetic/house.view_first_bedroom.png` and `tmp/synthetic_bedroom/house.view_first_bedroom.png`.
  - The walls, floor and ceiling changed as specified, the downlights re-gridded for the flat ceiling, and the furniture is unchanged.
- **Found in the real house**: two non-rectangular bedrooms (`F-R3`, `F-R9`) silently had no cove before. They are now reported as `cove_unsupported`.
- **Real house inventory**: 22 rooms. 9 are `room` of unknown type; these need a user decision (AI1 inventory confirmation).

### Not in AI0
- Panel access, conversation, alternatives and partial rebuild inside SketchUp: these are AI1 and AI3.
- Polygon coves: AI2.
- Any AI model: AI4 and later, with approval.

## AI track - AI1: house pipeline in the panel, room inventory, rebuild one room (2026-11-07)

### What changed
- **AI Design tab = house design workspace.** **Analyse plan…** reads the imported drawing plus its drawing profile and lists every room:
  - **id** (G-R1 …), **use** (editable), **name** (editable), **area**, **walls**, **floor**, **ceiling** (flat or cove);
  - rooms of unknown type are flagged with "?".

  Then:
  - **Build house** builds the whole house in one undo step, replacing an earlier house.
  - **Rebuild** on a row regenerates **only that room**, in place, in one undo step.

  The tab still states that conversational design needs a local AI model (AI4, with approval). Nothing in AI1 uses a model.
- **Engine job `house.build`** (`cad_house.job`):
  - The plan dump is read from a local file: the private plan is 11 MB, over the 5 MB request limit.
  - The design is validated, then the job returns the inventory, or the full operations with the completed design and the finish, room-type and style choices.
- **Builder**:
  - `root:` builds into an existing house, reusing its storey and zone containers by name;
  - `erase:` removes the old room in the same undo step.
- **`house.rb`** (new `House` module):
  - plan dump: moved from the test code and now skips ARCHITECT AI geometry;
  - analyse, build and rebuild_room;
  - the approved design spec and the plan file paths are stored on the house group.

  Room zones carry `room_id`.
- **Test harness**: `selftest_sketchup.ps1 -Flow <base>`. `house_from_plan.py --synthetic` also writes the plan dump and profile.

### Acceptance results
- **Engine**: 75 tests OK. The new job test checks:
  - inventory mode returns no operations;
  - the full build equals `build()`;
  - room ids sit on the zones;
  - bad paths, designs and LOD are rejected.
- **SketchUp `-Flow`** (synthetic house, through the real panel actions): **8/8**.
  - Analyse: 6 rooms. Build: 200 parts, house tag `AI House`, 9 zones, design stored.
  - **Rebuild F-R1** (sage walls, terrazzo, flat ceiling, renamed "Master bedroom"): only that zone's signature changed (9 zones compared); its cove is gone; the design is updated.
  - **One undo**: every zone equals the original build again, and the design is restored.
  - **Redo, then save, close and reopen**: zones identical, design kept.
  - Render: `tmp/synthetic/house.flow_rebuilt_bedroom.png`. The changes are visible and the furniture is unchanged. The darker look comes from the default viewport style; this test does not apply the presentation style.
- **SketchUp `-House`**: 6/6. **Standard**: 80/80. `startup_panel` now reports no unavailable modules.

### Limits (honest)
- Analysing a plan needs a **drawing profile**: storeys, the hatch component, stairs and the block map. Today it is written per drawing. Automatic profile detection is CAD recognition and not part of AI1.
- The panel table edits use, name, walls, floor and ceiling type. Cove size, wall split and style are in the spec and engine but not yet in the table (AI3 design studio).
- I checked the panel table's code paths through the SketchUp test, but not by eye with real data in the dialog.

## AI track - AI2a: ceilings for any room outline, housed downlights (roadmap Q7, part 1) (2026-11-07)

### What changed (`cad_house.py`, `detailing.surface_downlight`, `design_spec.py`)
- **Cove ceilings for any orthogonal or polygonal room**, built from the finished wall face (the lining), not the core wall:
  - a mitred inward offset of the room outline (`_offset`), checked: an edge must not reverse and the outline must not cross itself;
  - one mitred gypsum board per wall, a lip, and an LED strip in the pocket;
  - a **raised centre board** 100 mm below the slab with a **76 mm cut-out per downlight**, decomposed into board solids (`_boards`).
- **Recessed downlights now sit in a void** (cove centre or false ceiling), never in the slab. A **flat** ceiling (paint on the slab soffit) gets **surface-mounted** downlights, so no ceiling height is lost.
- New ceiling type **`false`**: gypsum board `drop_mm` below the soffit, 100-600 mm; recessed lights need at least 100 mm.
- The cove `drop_mm` minimum is now 180 mm: the ring must sit below the raised centre board.
- **Pendants** hang from the finished ceiling of their room. The shade height is unchanged.
- **Stair well**: the ceiling paint under it and the floor finish over it are now boards that stop at the well. The floor quantity excludes the well (clipped area).
  - A room containing the stair gets no cove. This is reported as `cove_unsupported` with the note "stair well in the room".
- **Light grid rule, now exact for any shape**: at most 1500 mm apart and at least 600 mm from every wall (the old grid met this only in rectangles).
  - Narrow rooms step the margin down to 450 and then 300 mm, with one centred row when the usable width is under 600 mm.
  - A room too small even for that gets one centre light.
  - Each such case is reported in `report["ceiling_notes"]`.

### Results
- **Clash records: 328 at Q0 → 138.** Removed (190 records), now 0 and **out of the budget**, so any return fails the test:
  - downlights not housed (160);
  - pendant canopies (3);
  - cove board into the lining (24);
  - cove, lip and LED over the stair (3).

  The 3 remaining stair records (Q8): the stair base sits below the floor finish, and its top step runs one going (300 mm) past the well.
- **Engine**: 76 tests OK. New tests:
  - `test_ceilings`: coves in Dining and Bedroom; recessed lights only there; Living reported for its stair well;
  - `test_geometry_for_any_room_outline`:
    - an L-shaped offset is valid with the exact area, and a ring too wide for the room is refused;
    - boards cover the region minus holes exactly, and the L-shaped cove is made of closed solids;
    - the light grid works in an L-shaped room, and a corridor gets one centred row.
- **Synthetic house**: 205 parts (2 centre boards and 4 more living-room lights; the living cove is gone because of the stair well).
- **Real house** (private): 454 parts; coves 5 → 7. The two non-rectangular bedrooms **F-R3 and F-R9 now have coves** (before, they were silently skipped). Lights 169 → 138:
  - the hall goes 23 → 13 (the old grid ignored the inner walls of its L shape);
  - small and narrow rooms follow the rule above, and are listed in `ceiling_notes`.
- **SketchUp**: synthetic house 6/6, flow 8/8, standard 80/80. **Real house 6/6**: 2278 leaf solids all manifold, 0 untagged of 3121, hierarchy and visibility correct.
- **Renders**:
  - `view_first_bedroom`: cove ring, lip, and raised centre board with recessed downlights;
  - `view_ground_living`: the ceiling now opens at the stair well, with surface downlights.
  - The polygon coves in the real house are verified by solid and clash checks, not yet by an eye-level render, because no generated view looks at those bedrooms.

### Still open (next slices)
- AI2b (Q4): profiled, mitred skirting on the lining face; skirting stops at casework.
- AI2c (Q2): layered walls with reveal returns; sill bedding; lining at openings.
- Panels and casework at the finish face (Q9). Door hardware (Q5).

### Real house check after AI2a (private plan, engine clash scan of ceiling and lighting parts against everything)
- **0** downlights in a slab and **0** coves into a lining.
- 7 coves: G-R6, G-R8, F-R1, F-R3, F-R5, F-R7, F-R9.
- **20 records found that the synthetic plan cannot show.** They are open defects, added to the register:

| Pair | Records | Cause | Fixed by |
|------|--------:|-------|----------|
| ceiling paint / lintel, wall end | 10 | the room outline runs across wide passage openings, so the soffit paint crosses the lintel footprint (pre-AI2a) | AI2c (Q2): room outlines stop at the wall line, lintels lined |
| downlight body / lintel | 4 | lights placed over the same passage footprints (the old in-slab bodies hit them too) | AI2c, with the light grid kept clear of lintels |
| pendant canopy / downlight trim | 1 | a pendant falls on a downlight grid point (both now on the same board) | AI2b: the downlight grid skips points within 300 mm of a pendant |
| dried stems / lamp shade, curtain / floor-lamp shade | 4 | decor placement (pre-existing) | Q9 |
| ceiling paint / stair | 1 | the stair's top step runs past the well | Q8 |

A real-house clash ratchet is not in the automated tests because the plan is private. This scan is a local check (`scratchpad/real_ceiling_clash.py`, about 12 minutes).

## AI track - AI2b: profiled, mitred skirting; downlights clear of pendants (roadmap Q4, part 1) (2026-11-07)

### What changed (`cad_house.py`, `design_spec.py`)
- **Skirting is a swept profile** (bevel by default; flat and rounded also available; 60-200 mm high, 12 mm oak) **on the finished wall face**: the lining offset, not the core wall.
  - It is **mitred at every corner** where two runs meet: each profile point follows the outline offset by its own depth, so inner and outer corners meet exactly.
  - It ends square at doors and wherever something blocks it.
- **The lining now runs down behind the skirting**, as it is built.
- **Skirting is built after the furniture.** It stops behind anything standing against the wall (casework, panels, benches), measured from the placed parts. Furniture positions are never moved for it. It continues **under windows** (the sill wall is below).
- Spec: `skirting` accepts `true`, `false`, or `{profile, height_mm}`.
- **Downlights keep at least 300 mm from dining pendants.** Both use the same pendant points (`_pendant_points`).
- The bill of quantities carries the skirting length in metres (basis: modelled).

### Results
- **Clash records 138 → 117.** All skirting records are gone and out of the budget:
  - casework sides into the skirting (12);
  - backing board into the skirting (1);
  - skirting into the lining (8).
- **Mitre check**: 39 run pairs in the same skirting do not overlap. 72 vertices are shared exactly: 18 mitre joints of 4 profile points each.
- **Engine**: 77 tests OK. New `test_skirting`:
  - a profile, not a box, and 80 mm high;
  - no skirting vertex inside any kitchen base unit;
  - every dining downlight at least 300 mm from every pendant.
- **SketchUp**: house 6/6 (909 leaf solids, all manifold), flow 8/8, standard 80/80 (when run alone). Known harness weakness: twice today, under heavy load from other work, a timer-driven step in the standard suite stalled; the run timed out and left the test SketchUp and engine open. Each time the same code passed 80/80 when rerun alone.
- **Renders**:
  - `view_ground_kitchen`: the skirting along the wall stops at the units;
  - `view_ground_dining`: pendants hang from the cove centre board, the downlights stay clear of them, and a mitred corner is visible.
- **Open**: in `view_ground_dining`, the vase stems still reach into the middle pendant shade (registered, Q9).

## AI track - AI2c: wall layers at openings, external render, ceilings stop at lintels (roadmap Q2, part 1) (2026-11-08)

### What changed (`cad_house.py`)
- **Each wall edge is split at the openings on it** (`_edge_gaps`, `_cut_spans`). This fixes an old bug: an edge counted as "all opening" when its midpoint fell in one, so the solid wall either side of a window got no lining.
  - The lining is now full height on solid wall, above doors, and above and below windows.
  - Skirting runs stop at the door and passage spans on an edge, and continue under windows.
- **Window reveal returns**: room-side lining on both jambs and on the head soffit, from the window frame to the room face. The depth is measured from the generated frame: every frame node, not the last of a name.
- **Window sill**: the stone sill is **bedded on** the sill wall, which now stops at the stone's underside (880 mm). The lining below the window also stops there.
- **External render**: a 12 mm cement plaster coat, painted, on every outside face of each storey.
  - It is mitred at the corners and open at the openings.
  - It sits in the storey's Shell zone with tag `AI Wall finishes`.
  - Its bill-of-quantities area is gross, with openings not deducted, and labelled as an estimate.
- **Ceilings at lintels**: where a passage lintel lies inside a room outline (real house), the ceiling paint stops at it. Lights keep 300 mm clear of it, and such a room gets no cove (reported: "passage lintel inside the room outline").

### Results
- **Clash records 117 → 91.** Removed and out of the budget:
  - sill bedding (8, an intentional pair now modelled properly);
  - lining through window sills (8);
  - door handles and tower bolts against the lining (12; the lining no longer spans the door opening).
- One pair grew: **backing board / wall lining, 3 → 5**. The wall beside the living-room window is now lined, so the slatted panel that always stood there is measured against it. The overlap was revealed, not introduced; it is a Q9 item (panels at the finish face).
- **Engine**: 78 tests OK. New `test_wall_layers`:
  - 8 sill walls stop at 880 mm;
  - 2 external renders sit in the Shell zones;
  - the living room has 9 reveal returns (3 windows × 2 jambs + head);
  - the west wall is lined either side of its window.
- **SketchUp**: house 6/6 (1019 leaf solids, all manifold), flow 8/8.
- **Renders**:
  - `view_first_study`: walls lined beside the windows, a reveal visible at the window;
  - `exterior_se`: render on all faces, with windows and doors in their openings.

### Not done in AI2c (honest)
- No door reveal linings (the door frame covers most of the jamb; it belongs to the Q5 door families).
- No external reveals.
- No separate core / plaster solids per wall segment (the core is still one solid per storey). The finish layers are separate parts, so the model is layered by finish, not by masonry element.

### AI2c: real-house verification and two further fixes
The scan now covers **ceiling, lighting, wall finish and trim parts against everything**. Compared with the committed AI2b code:
- **AI2b: 229 records. First AI2c version: 231** (46 removed; 48 added in five pairs).
- **Cause 1: opening zones.** Four "rooms" (G-R9, G-R10, G-R11, F-R11) are strips **inside thick walls** around passage openings: their outlines are 76-132 % opening footprint. They received lining, skirting, ceiling paint and lights, partly inside wall cores and lintels; this was already true before AI2c.
  - Now a room outline at least 50 % covered by opening footprints is an **opening zone**. It gets its floor finish only, and is reported in `report["opening_zones"]` and marked in the room inventory.
- **Cause 2: render normal.** The external render took its outward normal from the mitred offset edge, which tilts it at corners, so windows on corner-adjacent edges were missed. The normal is now perpendicular to the edge.
- **After the fixes: 148 records** (AI2b baseline 229). Zero records remain in:
  - lining against walls or lintels;
  - skirting against walls;
  - ceiling paint against walls or lintels;
  - render against window sills;
  - downlights against lintels;
  - door hardware against the lining.
- **Remaining real-house records** (all registered):
  - casework, shelving, the WC cistern and panels into the 6 mm lining: about 130 (Q9: furniture at the finish face);
  - stair against the lining and ceiling paint: 3 (Q8);
  - decor through shades: 4;
  - one table leg through the external render (Q9). The leg crosses the exterior wall in the plan placement; the render only makes it measurable.
- The synthetic house is unchanged by these two fixes: 91 records, and engine 78 OK.
- **SketchUp** (final): synthetic house 6/6 (1019 leaf solids), flow 8/8, **real house 6/6** (2482 leaf solids all manifold; 0 untagged of 3303; visibility correct), standard **80/80 when run alone**.
  - The standard suite stalled a third time while another session was rendering in Blender. AI2c changes no Ruby.
  - **Harness weakness registered:** under heavy load, a timer-driven step can wait forever. The harness should fail that step cleanly instead of hanging, and close its SketchUp and engine.

## Test runner fix: the stalls under load (2026-11-08)

**Cause (found, not guessed).** The runner polls `tmp/selftest_result.json` every second with a read that locks the file, while the extension rewrites the file after every check. When a write met a read, Windows raised `Errno::EACCES` in the extension. Raised inside an async callback, the error stopped that step from ever continuing, and the run hung until the 25-minute deadline, leaving the test SketchUp and engine open.
- Heavy load from other sessions made the reads slower, so collisions became likelier.
- A per-step watchdog exposed the cause: the first run with it logged the `EACCES` error 8 times.

**Fix.**
- **Extension** (`selftest.rb write`): writes a temp file and renames it over the result, retrying on sharing errors. A progress write that cannot land is skipped, because the next write carries everything. The final "done" write keeps retrying. A write never raises.
- **Runner** (`selftest_sketchup.ps1`): reads the result with full read, write and delete sharing, so it never blocks the writer.
- **Safety net** (kept):
  - every step has a watchdog (`STEP_LIMIT_S`, default 300 s; `-StepLimit` overrides it). A stalled step is recorded with the step before it, the run continues, and a late callback is ignored.
  - The result names the step in progress.
  - On a timeout the runner closes only the SketchUp and engine it started itself.
- **`-InjectStall`**: a proof mode with a step that never finishes.

**Proof.**
- `-InjectStall -StepLimit 15`: the stalled step fails at 15 s, the run continues, and SketchUp quits cleanly (40 s instead of a 25-minute hang).
- Every suite passes:
  - standard 80/80;
  - house 6/6, flow 8/8, real house 6/6;
  - review 32/32.
- **Standard 80/80 again under load**: three full engine test suites ran in parallel. They finished during the first part of the SketchUp run, where the earlier stalls happened.

## AI track - AI3a: design concepts and room alternatives, engine (2026-11-09)
- **`concepts.py`**: 6 design concepts as data: Warm contemporary, Japandi calm, Modern Indian, Scandinavian light, Industrial loft and Classic elegance.
  - Each sets the furniture construction style plus, per room type, walls, floor, ceiling (flat, false or cove) and skirting.
  - Kitchens and bathrooms are varied too.
- **`apply(concept, design)`**: keeps each room's type, name and every **user**-sourced decision, and replaces recommended values. The design records `concept`.
- **`room_alternatives`**: up to 3 per room. Each differs from the room as designed and from the other alternatives in **at least 2** of: furniture style, ceiling type, floor material family, wall material family.
  - A colour change alone is not a difference.
  - Furniture style does not count in bathrooms, whose fittings are fixtures.
  - The synthetic house gets 3 alternatives per room, except the bathroom, which gets 1. The finish palette has too few wet-room material families for 3 genuinely different bathrooms, and none are padded.
- **Engine jobs**: `design.concepts`, `design.concept`, `design.alternatives`.
- **Bug found and fixed**: since AI0 the bed generator never received the room's furniture style. Its call spans two lines and was missed. Every generated piece now carries the concept's style (tested).
- **Engine**: 83 tests, 82 OK in the full run. `test_job_progress_and_cancel` errored once under load and passes when run alone; it is timing-sensitive and pre-existing. The new `test_concepts` has 5 tests.
- **Not yet**: the panel part (concept picker, alternative cards, try / keep, history and restore) is AI3b.

## One-click house from a DWG / DXF (2026-11-09)
- **Architecture tab, "House from a CAD plan"**:
  - **Upload DWG / DXF and build house…**: imports at true size, then builds.
  - **Build house from imported drawing**.

  Both build walls with their openings, partitions, doors, windows, slabs, stairs, finishes, ceilings, lights and the plan's furniture rebuilt by the generators. The rooms then appear in the AI Design table for corrections and per-room rebuilds.
- **`cad_profile.auto_profile(dump)`**: the drawing profile is worked out from the drawing itself. It is saved as `<plan>.auto_profile.json`, never over a hand-written profile.
  - **storeys**: wall-hatch blocks, ordered left to right;
  - **alignment of the upper plans**: the shift where most wall corners coincide;
  - **stairs**: the stair-layer lines inside the ground plan, with the tread spacing as the going;
  - **room types**: room-name texts;
  - **furniture blocks**: by name, then by footprint and neighbours.

  Every decision has a stated basis; unknown blocks are listed, never guessed.
- **Accuracy on the private sample house**, compared with its hand-written profile:
  - storeys and alignment identical (dx −20960);
  - stair box and going identical; the landing is 50 mm different;
  - furniture blocks 30/31 identical (one coffee table with no seating near it is reported as unknown).
- **Tests**:
  - engine `test_cad_profile` 7/7: the synthetic plan's auto profile equals its hand profile, room names come from texts, and the job writes the profile;
  - **SketchUp `-OneClick tests\fixtures\real\house.dwg`: 4/4**. One action imports `house.dwg` and builds 425 parts over 2 storeys with stairs; 0 untagged of 3149; renders checked.
  - Engine 90 OK; standard 80/80; flow 8/8; house 6/6.
- **Test fix**: `test_concepts` (AI3a) imported the server before `test_server` set its test flag. That disabled the test-only job, and was the real cause of `test_job_progress_and_cancel` failing in full runs, not timing.

### One-click: limits fixed where possible (2026-11-09)
- **Room uses from plan context**, each labelled `inferred: …`:
  - the room holding the stair is the hall (lowest storey) or landing (upper);
  - an unfurnished room of 5-20 m² joined to the dining room by a door or opening is the kitchen.

  On the sample house this finds the kitchen (its 10 kitchen units are now built) and the landing, as in the hand profile. The summary now separates **passage zones** (4) and **small spaces of unknown use** (3, each 1.2-2.4 m²).
- **More blocks recognised**:
  - wardrobes, by name or as a long block 450-700 mm deep, built by the wardrobe generator;
  - TV units: a long low unit beside the seating, built by the TV-unit generator.

  **Stated skips**:
  - room-sized blocks of 4 m² or more are a rug or floor pattern drawn in the plan;
  - a square tray beside the WC is a shower tray (not modelled yet).

  The car rule is narrowed to 3.8-5.6 × 1.6-2.3 m. On the sample house **2 blocks are unrecognised (was 7)**, listed by name.
- **The imported drawing goes to a hidden tag**, `AI Source drawing`, in the same undo step as the build. Rebuilds still read it.
- **Not fixable here**: walls must be filled (hatched) or drawn as closed outlines on a wall layer. Line-pair wall recognition is CAD recognition, a separate milestone.
- **Asset sources** reviewed (`docs/ASSET_SOURCES.md`):
  - ambientCG and Poly Haven are CC0: automatic use is allowed with checksums and size caps;
  - WallDeco.am has no stated terms: not automatic (wall-panel generators instead);
  - SketchUcation plugins are code: per-plugin approval only;
  - sketchup.cgtips.org: not used (licence unclear).
- **Tests**:
  - engine 92 OK, including a new room-use inference test and the block-kinds test;
  - **SketchUp one-click on house.dwg 4/4**: 436 parts; source drawing hidden; joinery present;
  - flow 8/8; standard 80/80 in 2 of 2 fresh launches.
  - **Known intermittent**: `upgrade_cleanup` reported 4 → 5 entities once, run right after the one-click run. It passed in the next two launches. Its undo chain is timing-driven; to be investigated.

## AI track - AI3b: design studio in the panel (2026-11-09)
- **AI Design tab → Design studio** (shown once a house is built):
  - **concept picker** with "Apply concept to house": a whole-house restyle in one undo step. Room names, types and the user's own choices are kept.
  - **"Ideas"** on each room row: alternative cards showing which dimensions differ, plus style, walls, floor and ceiling. **Try** rebuilds that room only; **Keep** saves it as a version; **Undo** reverses it.
  - **Versions**: every build, applied concept and kept alternative, with **Restore**, one undo step each.
- **Ruby** (`house.rb`): a shared `place` stores the design, plan files, room inventory and history (last 30) on the house group, and hides the imported drawing. Functions: `rebuild_all`, `concepts`, `apply_concept`, `alternatives`, `keep`, `history`, `restore`, `undo`. Actions: `house_concepts`, `house_apply_concept`, `house_alternatives`, `house_keep`, `house_history`, `house_restore`, `house_undo`.
- **Tests**:
  - SketchUp flow **15/15**, through the panel actions:
    - the 6 concepts load;
    - applying Japandi gives every generated furniture piece the `japandi` construction, with history Built → Concept;
    - the bedroom gets 3 alternatives, each differing in at least 2 dimensions; try and keep make version 3;
    - **restoring version 1 rebuilds every zone identical to the original build** (zone signatures equal);
    - Japandi renders: living, dining, master bedroom.
  - Standard 80/80; one-click on house.dwg 4/4.
- **Seen in the renders**: the Japandi floor used the dark `oak_floor` texture, too dark for Japandi. It is fixed by the new light oak planks (next commit).

## More materials: ambientCG (2026-11-09)
- **Sources reviewed** (licences in `docs/ASSET_SOURCES.md`):
  - **ambientCG integrated** (CC0, official API).
  - cgbookcase, ShareTextures, 3DTextures.me and TextureCan are CC0 candidates, but have no API (manual pinning).
  - Poly Haven models: a candidate for decor props.
  - Quaternius, Kenney and FreePBR are not used: game style, per-asset licences, and non-commercial respectively.
- **`tools/fetch_textures.py`**: a second source with its own manifest (`textures_acg.json`).
  - One ZIP per set from `ambientcg.com/get?file=` only, with a 20 MB cap.
  - **Only the three map images are taken out of each ZIP, by exact name** (never a path, never anything else); each MD5 is pinned.
  - `--pin-acg` rebuilds the manifest. 14 sets, 42 files, 28.6 MB; with Poly Haven, **123/123 files verified**. The images are git-ignored.
- **14 new finishes** (74 in total, 51 textured), each with its real tile size and its source and licence recorded:
  - floors: light oak planks, dark parquet, white and beige porcelain;
  - stone: statuario, black and beige marble, travertine, beige terrazzo, polished concrete;
  - walls: limewash, walnut panelling (photo tinted to walnut after the visual check), exposed brick;
  - fabric: woven fabric.
- **Concepts use them**:
  - Japandi: light oak, limewash, travertine (fixes the dark Japandi floor);
  - Modern Indian: beige marble;
  - Industrial: brick and polished concrete;
  - Classic: statuario;
  - Scandinavian: porcelain;
  - **new 7th concept, Modern luxury**: walnut panelling, beige marble, dark parquet, black marble.
- **Alternatives**: a material with its own photo texture is now its own material family (marble, travertine, terrazzo; planks vs parquet). Untextured or tinted finishes (paints, tinted weaves) stay one family, so colour alone never counts. **Every room in the synthetic house now gets 3 alternatives, the bathroom included** (it had 1).
- **Tests**:
  - engine 92 OK (both manifests checked);
  - SketchUp standard 80/80 (74 materials, 51 textured, 0 problems);
  - flow 17/17 (Modern luxury applied, all four new materials in use, renders);
  - renders: the black-marble bath wainscot and walnut panelling look right. Floors look darker in the viewport than the textures are (the textures were checked and are light beige); that is viewport shading, and true tone needs the renderer.
- **Runner**: the engine-stopped check now waits up to 15 s for the engine to exit; it was a fixed 2 s. Flow runs 3 and 4 passed; one run had the engine still exiting at 2 s.

## Stages 1-3 of the master execution instruction (2026-11-09)
Details: `docs/STAGE1_INTEGRATIONS.md`.

**Stage 1, reverse-engineering and integration.** Each item is listed with its commit:
- OpenCutList data interoperability: 7dcfe8a.
- ARCHITECT AI MCP bridge, with whitelisted actions and no eval: fa39cf5.
- Ruby API tutorials conformance: every undo step now aborts on an error (9d7abab).
- OpenPlan3D and REA: **blocked**, waiting for the exact links from the owner.

**Stage 2, rendering and visual workflow:**
- D5 LiveSync readiness and the Blender Cycles renderer: bf97e27.
- Reference-photo palette and plain-language instructions: 5ac4196.
- Photoreal button: 1d03a6e.

**Stage 3, verification (all fresh SketchUp 2026 launches):**

| Suite | Result |
|-------|--------|
| Engine | 105/105 |
| Standard | 82/82 |
| House | 9/9 (twice) |
| Flow | 19/19 |
| One-click real house | 4/4 |
| Review | 32/32 |
| Cycles | 7/7 renders pass the image checks; the button render was checked end to end once |

**Seen once, not reproduced in 2 reruns.** SketchUp closed during `house_reopen` while a real (non-dry-run) Blender render it had started was still running.

**Honest limits:**
- Renders use generic daylight plus the model's emitters; they are not a lighting simulation.
- Photos give colours only, never geometry.
- Instructions understand fixed phrasing only; free conversation still needs the AI4 model approval.
- The stair still has no railing (Q8).

## Q2: walls per element, external reveals (2026-11-09)

**Walls per element.** `wall_segments` splits each storey's wall hatch into separate walls:
- Opposite parallel faces 60-700 mm apart, at any angle, bound a strip.
- Junction squares join the neighbour they share most edge with.
- Pieces in line through a T junction merge back into one wall.
- The union must equal the hatch to within 0.1 % of its area; otherwise the storey keeps one solid, so nothing is ever distorted.

The ops are named `Walls - <storey> Wnn` and are counted in `report.walls`. Results:

| Plan | Walls | Area |
|------|-------|------|
| Synthetic | 13 per storey, exactly the pieces drawn, each 150 or 300 mm thick | exact |
| Real house | 48 ground + 41 first | exact (1.00000) |

**External reveals.** The 12 mm render returns into every window: both jambs and the head soffit, from the outer face to the window frame. The test checks 100 % of windows: 4 per storey, 3 returns each, all within the wall thickness.

**Not done (honest):**
- Separate plaster and core solids per wall: finish layers remain room-side linings plus the external render.
- Doors and passages have no plaster reveal returns: the door frame and lining cover the jamb.

## Q3: structure, visual only (2026-11-09)

None of these elements is a structural design.

| Element | What it is | Category label |
|---------|------------|----------------|
| Columns | Corner and junction squares of the wall hatch (near-square, wall-sized, walls on 2 or more sides); wall height. Test plan: 4 corners + 1 partition junction per storey. Real house: 9 + 7. | "visual - not structural design" |
| Chajjas | One per window: 600 mm out from the render, 150 mm past each jamb, 100 mm thick, on the window head | RCC sunshade, visual |
| Plinth | 450 mm band, 50 mm proud of the render | visual |
| Parapet | 115 mm wide, 900 mm high, with a 50 mm coping overhanging both faces | visual |
| Roof screed | 40 mm at the low edge, rising 1:100 | visual |

The columns are carved from the hatch, so they never overlap the walls. Walls plus columns still equal the hatch exactly.

All of these are tagged AI Structure and are not skirting obstacles. The test checks that every chajja is outside the plan and so never enters an opening or a room.

**Not done:**
- Beams other than the existing lintels: a ring beam would sit inside the masonry, with no visual gain.
- Columns at T junctions where a wall runs through.
- Footings.

## Q4: profiled trims (2026-11-09)

**Architraves** (`openings.architrave`):
- Section: a stepped hardwood casing, a 70 × 10 mm back band plus a 35 × 5 mm inner bead.
- Fit: it laps the frame by 10 mm and leaves a 10 mm reveal. The jambs meet the head in 45-degree mitres.
- Placement: both room faces of an interior door, and the inside face of an exterior door. Each sits on the 6 mm lining and starts on the floor finish.
- In SketchUp, each piece is its own group, so every piece stays a solid.

**Cornice:** a 90 × 90 mm gypsum cove where the lined wall meets a flat or false ceiling. It is mitred at every corner and is built with the same mitred sweep as the skirting. It is left out of cove-ceiling rooms (the cove is the detail there) and out of bathrooms and garages.

**Skirting** (from AI2b) now stops 30 mm short of each door opening, so it butts the architrave.

**Window sill trim:** the stone sill already runs through the wall and projects on both faces, so no extra board is added.

**Tests:**
- 1 or 2 architrave faces per door;
- the head is a trapezoid, so the mitres are 45 degrees;
- the section depths are 10 and 5 mm;
- cornice: 90 mm high, finishing at the ceiling line, one run per wall, in the kitchen, living room and study;
- the clash count is unchanged.

**Not done:** window architraves, because the windows have plastered reveal returns instead.

## Q8: stairs and railings (2026-11-09)

The U-shaped dogleg is rebuilt from separate parts (`_stair`):
- **Flights:** RCC waist flights with white risers and a 150 mm waist soffit parallel to the pitch.
- **Treads:** 30 mm oak, with a 25 mm nosing.
- **Landing:** an RCC half landing with an oak finish and a nosing.
- **Strings:** closed oak strings on the well side.
- **Handrail:** one continuous 50 mm oak rail, 900 mm above the nosing line. It runs up flight 1, along the landing one going, across the well, and up flight 2. Rail points are reported; the turn is level.
- **Balusters:** 18 mm black steel, never more than 100 mm clear (centres no more than 118 mm apart).
- **Guard:** 1000 mm high on every open edge of the upper-floor well. Edges against a wall are found from the plan hatch.

**Levels** are finish to finish. The stair stands on the ground floor finish and arrives exactly at the well edge: the going is fitted, here 300 mm.

**Rules checked and reported:** riser at most 190 mm, going at least 250 mm, and 550 ≤ 2R + G ≤ 700. The test house gives 20 risers of 150 mm.

**Results:**
- The 3 stair clash records are gone (budget 91 to 88), and the stair's exemptions from the closed-solid checks are removed in the engine and in SketchUp.
- Handrail segments are separate groups, because the joints touch.
- Engine house 12/12, SketchUp house 9/9, one-click real house 4/4.

**Not done:** turned newels; a wall-side handrail; a code check against a specific jurisdiction. The 900 and 1000 mm heights are typical values.

## Q5: door and window families, static (2026-11-09)

**Doors** (`openings.door`):

| Family | What it is |
|--------|------------|
| Flush | Unchanged |
| Panelled | 40 mm leaf: stiles 110, top rail 110, lock rail 180 at 1000 mm, bottom rail 220, 18 mm panels |
| Glazed | The panelled leaf with 6 mm glass in the upper panel and 12 mm beads on both faces |
| Double | Two leaves meeting at the centre, two stoppers |
| Sliding | Top-hung leaf lapping the opening 50 mm each side, aluminium track, bar pull |
| Pivot | Top and bottom pivots 120 mm in from the jamb |
| Bi-fold | Two leaves hinged in their 3 mm joint |
| Pocket | **Refused** with a reason: it needs a stud cavity wall |

**Windows** (`openings.window`):
- New families: awning (top-hung), hopper (bottom-hung), tilt-turn, and double-hung (two sashes in two tracks, sash lock).
- New options: a casement transom bar with a fixed top light, and mullions dividing a fixed light.
- Every glazed sash has glazing beads on the room face.

**Fixes and schedule:**
- Door stoppers stand on the floor finish: 6 clash records gone, budget 88 to 82.
- The house uses a panelled entrance door.
- The build report has an **opening schedule**: reference, storey, kind, family, width, height, sill and wall thickness, 14 lines on the test house.

**Tests:**
- `test_opening_families`: every family in both swings, every part closed, no part of a unit overlapping another, section sizes in range, pocket and unknown kinds refused. The clash check is first shown to detect a planted overlap.
- SketchUp `opening_families`: the engine gallery job builds all 16 variants in wall stubs. All 289 parts are solid, with one close-up each in `tmp/opening_families/`.

**Not done:** opening and closing movement (Q6), gaskets as solids (they are counted in the BOM), and sub-frames.

## Q6: functional components (2026-11-09)

**Kinematics as data.** Each moving part is one node, holding its hardware, with a `motion` record. `Builder` stores it on the SketchUp instance.

| Motion | Fields | Parts that use it |
|--------|--------|-------------------|
| `hinge` | axis (two points, mm, in the parent frame), limits in degrees | door leaves, casement / awning / hopper / tilt-turn sashes, cabinet shutters (95°) |
| `slide` | direction, limits in mm | sliding door, sliding and double-hung sashes, drawers (full extension) |
| `coupled` | a ratio of its parent's motion | the bi-fold's second leaf, which folds by −2× the first |

**Where the axes sit:**
- **Door leaves:** each hinge axis is on the swing face at the hinge jamb, so the leaf swings clear of the frame. Leaves stop at 90°, short of the stopper at 100°. The bi-fold stops at 75°, where its guided end is still clear of the casing.
- **Windows:** casements open outwards, the awning swings out at the bottom, the hopper tilts in at the top, and the tilt-turn turns inwards. The tilt mode is not modelled.
- **Casework:** the drawer runners stay on the carcass.

**SketchUp** (`motion.rb`):
- `Motion.set` opens, half-opens or closes everything under the selection in **one undo step**. It is on the right-click menu: "ARCHITECT AI: Open / Half open / Close".
- The closed placement is kept on the instance, so closing restores it exactly.
- A copied door is made unique first, so its twin never moves.

**The 9-point suite:**

| Point | Where it is checked |
|-------|---------------------|
| Create | Every family is built |
| Open / close | Engine poses and SketchUp |
| Moves correctly | SketchUp: the transform changes; slides move by exactly their travel |
| Hardware attached | Handles and locks are inside the moving part |
| No detach | Points on the hinge line stay put (drift reported, 0.0 mm) |
| No collision | Engine: every moving part, opened halfway and fully, against the unit's static parts (frame, sill, architraves, threshold, stopper, carcass) |
| Dimensions kept | Rigid transform; edge lengths unchanged |
| Undo | SketchUp |
| Save / reopen | House: 22 moving parts after reopening; a door opens and closes |

**Results:** engine `test_opening_families` (with `test_motion`) and `test_casework_motion` pass; in SketchUp, 14 families with 19 moving parts all pass.

**Not done:**
- Dynamic Components click-to-open attributes (optional in the roadmap).
- A swept-volume clearance check against furniture placed in the room. Collision is checked inside each unit only.

## Q7: ceilings (2026-11-09)

AI2a already built coves for any room outline, boards with downlight cut-outs, and lights placed at least the margin from every wall. Q7 adds:
- **GI framing on every board ceiling** (cove centre boards and false ceilings): 80 × 26 ceiling sections at 457 mm centres, with 45 × 15 intermediate channels at 1220 mm centres on top, laid the other way. Each member is cut back 60 mm from every downlight cut-out and from the access hatch. Lengths go into the BOQ.
- **An aluminium LED channel**, with a wall either side of the cove LED strip.
- **A 600 × 600 mm access panel** in every false ceiling: a gypsum lid in a 20 mm aluminium frame, at the spot furthest from the lights, cut out of the board. Its test builds the house with a bathroom false ceiling.
- **Reflected ceiling plans:** Drawings tab, **Create ceiling plans (RCP)**, gives one scene per floor, cut 2 m up and looking up. SketchUp cannot mirror a camera, so this is the true view from below, and the scene name says so.

The test house has no clash anywhere, so the framing is clear of every light by test.

## Q9: furniture integration (2026-11-09)

| Change | Clash records removed |
|--------|-----------------------|
| In lined rooms, every item and kitchen unit stands 7 mm off the structural wall (6 mm lining + 1 mm), at the back and the sides | 42 (Back / Side / Countertop / Wall lining) |
| Feature slatted panels stand on the lining and stop 40 mm short of a window, whose stone sill projects into the room. No panel when the item stands in front of the window | 37 |
| Vases go to the end of the table away from a lamp, and between pendants on the dining table | 3 |

**Clash budget:** 82 → **0**. The budget is now empty, so any future clash fails the test. That is 328 records at Q0, now 0.

**Circulation report** (`report.circulation`): each door's swept quarter circle is checked against everything standing on the floor of the same storey below 1.9 m. Furniture positions come from the drawing and are never moved: a conflict is reported for the designer. On the test house the drawing's own dining chair stands in the swing of G-D1.

## Q10: presentation package, viewport (2026-11-09)

Drawings tab, **Create presentation package** (`Package.build`), writes a folder next to the model containing:
- 2 exterior views;
- for each floor: a plan, a cutaway, a dollhouse (cut 1.4 m up) and an RCP;
- an eye-level view of each main room;
- `opening_schedule.csv` and `stairs.json`;
- `checklist.json`, which checks every image: written, 1920 × 1200, and not blank (the brightness spread of a 32 × 24 sample).

The house stores its views, storeys, schedule and stair data, so the package is made from the model alone. Photoreal versions come from **Photoreal render** (Blender Cycles).

**Not done:** wall sections, exploded views, and a lighting-layout drawing separate from the RCP.

## Q11: photoreal polish (2026-11-09)

`tools/blender_cycles.py` (Blender 5.2, already installed; nothing downloaded) now uses:
- a physical sky (multiple scattering) and one matching sun lamp (east-south-east, 35° up), so walls show shadows from the chajjas and reveals;
- a light portal in every window pane (16 on the test house);
- a spot light under every downlight diffuser (89) and a warm bulb under each lamp or pendant shade (5);
- the AgX view with the Medium High Contrast look, an indirect-light clamp against fireflies, adaptive sampling, and denoising;
- the GPU when one is present: OptiX on the RTX 3080 Ti renders 7 views at 1600 × 1000 in about a minute, versus many minutes on the CPU.

The "Marble Floor Tile" finish used a worn mosaic texture that read as dirt; it now uses polished veined marble (`marble_01`, CC0).

**Status:** the calibration constants are at the top of the script. The renders are labelled photoreal only after the owner's visual review. A stray figure seen in exteriors is SketchUp's default template scale figure, which is part of the model.

### Q11 review round 1 (owner: "Needs changes": brighter, better exterior, fuller rooms, sharper)

**Brighter, whiter rooms:** downlights and LED glow are now 3500 K warm-neutral, downlights are brighter, and interiors are exposed +0.3 stop.

**Exterior:**
- The sky is the CC0 Poly Haven HDRI `kloofendal_48d_partly_cloudy_puresky` (2K), carrying its own sun and clouds, approved by the owner.
- The lawn uses `leafy_grass` and a 1.5 m apron round the house uses `patterned_concrete_pavers_03`, both CC0.
- All of these come from `tools/fetch_render_assets.py`: official API, MD5 pinned in `tools/render_assets.json`, 20 MB cap, cached in the git-ignored `assets/render/`.
- Only ARCHITECT AI geometry is rendered, so SketchUp's template figure is left out.
- A new eye-level exterior camera shows the house against the sky.
- Without the downloads, the physical sky and plain ground are used.

**Fuller rooms** (`_decor`):
- Every piece is placed only where it fits: inside the room, at least 1.2 m from doors, and clear of everything already there. The clash budget stays at 0.
- **Bathroom:** a walk-in corner shower (tray, glass screen, rain head, mixer), and a mirror over the vanity, shrunk or shifted to clear door casings.
- **Living, dining, bedroom, study:** a plant in a free corner, and art on the longest free wall unless the room already has art.
- Pieces that do not fit are reported in `report.decor.no_room_for`.

**On the test house:** 4 plants, 3 pieces of art and 1 shower were added. The mirror was left out because the drawing puts the vanity in a doorway.

**Circulation report:** now also lists **blocked doorways** (items within 600 mm of a door on either face). It flags 2 conflicts that come from the fixture's own drawing.

**Sharper:** `render_cycles.py` now defaults to 192 samples (`--size 3840x2400` for 4K), and the Photoreal button renders at 2560 × 1600 with 256 samples on the GPU. 8 views at 1600 × 1000 take 6 min on the RTX 3080 Ti.

**Results:** engine 117/117; SketchUp standard 83/83, house 12/12, flow 19/19; 8/8 renders pass the image checks.

## AI track - AI4a: local language model for instructions and briefs (2026-11-10)

The owner approved the local model ("you have permission ... build that AI setup").

**Setup**

- Ollama 0.40.15 was already installed, with `qwen3:8b`.
- `qwen3:14b` (9.3 GB) was pulled for AI4. It fits the RTX 3080 Ti's 16 GB.
- Nothing else was installed.

**`engine/architect_engine/llm.py`**

- `status()` reports Ollama, the installed models and the model in use. It prefers `qwen3:14b`, then `qwen3:8b`.
- Only the loopback address is ever called. `ARCHITECT_AI_OLLAMA` can move the port, but never the host, so a brief never leaves the computer.
- `interpret(clauses, design, rooms)` handles the clauses the rule parser leaves over. The model answers once per clause:
  - first it states whether the clause is expressible at all;
  - then it gives edits whose target, field and value are enums of what the engine knows (finish ids with their names, categories and colours; room types; room ids; styles; concepts).
- Each edit is then checked in code before it is applied:
  - a clause that names rooms cannot change other rooms or the whole house;
  - a clause can only touch the fields it asks about (a mood or a material alone: floor and walls only);
  - the value must suit the field (for example, no upholstery fabric as a floor);
  - the whole design must pass `design_spec.validate`.
  - Anything else is rejected and listed with the reason.
- `extract_brief(text)` turns a client's words into a form: BHK, carpet sq ft, floors, rooms by type, style, concept, must-have, avoid and unclear.
  - Values are cleaned to known enums.
  - A stated area the model misses is read by pattern, never invented.

**Panel and integration**

- `instructions.apply(..., ai=True)` sends the left-over clauses to the model.
- The rule parser no longer reads a lone mood word ("warm") as a finish ("Warm White Paint").
- Engine jobs `ai.status` and `ai.brief` are available, plus panel and MCP actions `ai_status` and `ai_brief`.
- `house_instruct` takes an `ai` flag. The Design tab has a "let the local AI read what fixed phrasing cannot" box, which shows the model in use.

**Tests:** `tests/test_llm.py` has 10 recorded-response tests and needs no model. They cover:

- model choice;
- Ollama down;
- the remote-host refusal;
- valid, invalid and out-of-scope edits;
- non-expressible clauses;
- non-JSON answers;
- brief cleaning;
- the area fallback.

**Live check (qwen3:14b, about 60 s for five clauses plus a brief)**

| Instruction | Result |
|---|---|
| "make the master bedroom feel warm and cosy" | Fabric-panelled walls; the out-of-scope ceiling edit was rejected |
| "the kitchen should look like white marble" | White marble floor and walls |
| "give the whole house a calm japanese feel" | The Japandi concept |
| "move the sofa" | Honestly reported as not understood |

The brief came back as 3 BHK, one floor, neoclassical, the Art Deco concept, and "avoid: rooms opening at the entrance".

**Not done in AI4a:** conversational follow-ups and brief → plan (both AI4b, below). Layout requests (moving furniture or walls) stay out of scope by design.

## AI track - AI4b: conversation and the room programme (2026-11-10)

**Conversation.** An instruction can now refer back to the ones before it.

- `instructions.apply(..., history)` reads the earlier turns. Each result carries a `turn`: what was said, the rooms it touched and the edits it made.
- The SketchUp model keeps the last 8 turns in the house's `conversation` attribute. It is saved in the same undo step as the rebuild. The Design tab has a "New conversation" button that forgets them.
- Without the model:
  - "cove ceiling there" means the last turn's rooms;
  - "the same in the living room" repeats the last turn's edits on the rooms it names.
- With the model, the last 4 turns go into the prompt. The scope guard lets "it" or "there" mean only the last turn's rooms; an edit to any other room is rejected.
- The history comes back from the model file, so it is untrusted. Unknown rooms, room types and fields are dropped.

**Brief → room programme** (`engine/architect_engine/programme.py`, no model).

- `from_brief(brief)` lists every room the brief implies, each with:
  - its zone and target area;
  - a minimum width and a suggested size;
  - what it opens off.
- It covers en-suites and dressing rooms, the powder room, utility, staff room and WC, pooja, theatre and so on.
- Areas are scaled so that the rooms plus 12 % circulation fill the stated carpet area. No room goes below the NBC minimum.
- Flags:
  - a programme that cannot fit;
  - a brief without an area;
  - a tight or a generous fit;
  - more than one floor.
- The planning rules and the client's "avoid" items are carried through.
- `ai.brief` now returns the brief and its programme. `ai.programme` takes a brief typed as a form.
- It does not draw walls: the plan is still the designer's. `tools/premium_3bhk.py` is a plan built from such a programme.

**Brief guard.** The model listed a study, a garage and a stair that the client never mentioned. Optional room types are now kept only when the client's words name them; otherwise they become a question in `unclear`.

**Tests:** `tests/test_llm.py` has 16 tests, with recorded responses where a model is involved:

- follow-ups without the model;
- cleaning a bad history;
- the model's prompt carrying the conversation;
- edits to a room "it" does not mean being rejected;
- the programme: fit, no fit, no area and malformed input;
- unmentioned rooms becoming questions.

**Live check (qwen3:14b)**

| Said | Result |
|---|---|
| "make the master bedroom feel warm and cosy" | Oak floor and beige fabric walls in the master bedroom; ceiling and style edits rejected as out of scope (36 s) |
| "make it a little darker" | Charcoal fabric walls in the master bedroom (4 s) |
| "the same in bedroom 2" | Bedroom 2's walls as before (no model) |
| "cove ceiling there too" | Cove ceiling in bedroom 2 (no model) |

The premium 3BHK brief (about 3000 sq ft) gave 19 rooms, 246.5 m² of rooms plus 32.2 m² of circulation in 278.7 m². It fits.

**Not done:** generating walls from the programme (a layout solver); undo of a single turn (SketchUp's Ctrl+Z undoes the rebuild).

## AI track - AI4c: a drafted plan from a brief (layout solver) (2026-11-10)

The owner: "keep upgrading and build our AI". The room programme from AI4b now becomes a plan, built in SketchUp.

**`engine/architect_engine/rect_plan.py`.** The plan model is shared by hand-made plans and the solver:

- rooms as rectangles on wall centrelines, doors, open passages, windows, columns, shafts and furniture;
- geometry, walls and the Coohom-schema output;
- the engine's build input;
- generic planning checks.

`tools/premium_3bhk.py` now delegates to it. Its outputs are byte-identical to before (verified by hash).

**Generic checks (`Plan.checks`):**

- NBC sizes;
- rooms do not overlap and tile the footprint;
- door widths and nibs;
- 600 mm clear at doorways and passages;
- no two door leaves sweep the same floor, and no leaf sweeps furniture;
- windows in outer walls, with daylight of at least 1/10 in habitable rooms;
- every room reachable;
- nothing opens off the foyer;
- bedrooms deeper than every public room, reached without crossing the living room, dining room or kitchen;
- no bath opens to the living room, dining room or kitchen;
- a closed door between kitchen or living and the bedroom wing;
- wet rooms paired or with their own shaft, and ventilation;
- 600 mm beside beds;
- circulation of 18 % or less.

**`engine/architect_engine/layout_solver.py`.** `solve(programme)` drafts a single-floor plan in the layout the premium 3BHK review converged on:

- **Bedroom wing (west):** suites stacked along a private corridor, each corridor → dressing → bedroom, dressing → bath. The master suite is on the south façade; bedrooms are on the outer wall. Baths of neighbouring suites share walls.
- **Public column:** living on the south façade, then a hall (privacy door west, kitchen door east), then a north row of theatre / study / pooja / powder / foyer. The entrance is on the north and the foyer opens only into the hall.
- **Service column:** dining on the south-east corner, the kitchen with an island when wide enough, then utility / staff room / staff WC with the service door.
- **Sizing:** depths are worked out directly from the programme's areas and minimum widths. The living room and the north row share one width.
- **Special cases:**
  - small rooms (pooja, powder) sit on the hall with an AV / store room behind them;
  - spare north-row width becomes a store;
  - a fourth suite moves into the north row beside the corridor;
  - a suite with a bath but no dressing room gets a wardrobe passage, so no bath opens from the corridor;
  - a two-suite corridor is 1.2 m wide.
- **Daylight:** windows are widened until each habitable room has 1/10 of its floor in glazing.
- **Furniture:** beds and bedsides, wardrobes, WC, basin and shower, sofa group, dining table and chairs, island, theatre screen and seats, desk, staff bed, consoles.
- **Report:** the plan's checks, the footprint, carpet against the brief, and rooms not placed.

**Sweep of 8 briefs (1BHK 650 sq ft to 4BHK 5500 sq ft):**

- Every check passes in all 8.
- 3BHK and larger come out within 5–13 % of the brief's carpet area.
- 1BHK and 2BHK come out 1.2–2 × larger: this layout has a minimum depth stack. The report says so, and suggests a compact plan.

The engine QA of the drafted premium plan flags only DEC-001 and CEL-001, both informational. It fixed:

- a console in the entrance leaf's zone;
- the service door on the kitchen run;
- a staff WC without a basin;
- two kitchen door leaves sweeping the same floor.

**App.**

- Engine job `ai.plan`: the brief as a form, or the client's text read by the local model. It returns the build input written to a folder, the checks, the report and the brief's concept as the design.
- Action and MCP tool `ai_plan`: SketchUp drafts the plan and builds the house in one undo step. The folder is beside the model and chosen by the extension, never by the caller.
- The Design tab has "Draft a plan from a client brief".
- `tools/plan_from_brief.py` does the same from the command line and adds a plan sketch (`plan.svg`).

**Tests.**

- `tests/test_layout_solver.py`, 4 tests:
  - all 8 briefs pass their checks;
  - the premium plan keeps the owner's rules (foyer, master south, suite sequence, carpet within 10 %, island);
  - a small home reports its overshoot;
  - files and concept are written.
- The SketchUp selftest has a new `ai_draft_plan` step: a 2BHK form drafted and built, with all its checks passing.

**Not done.**

- Only one layout: multi-floor, plots with a façade other than south-prime, curved or non-rectangular rooms, and balconies are not handled.
- 1–2 BHK need a compact layout.
- The theatre has no sound lock in the drafted plan.
- The designer reviews and edits the draft. The model does not move walls.

## Premium model track - P1: the un-rendered drawing (2026-11-10)

The owner sent 13 references (avadaspace, Lilmalvi.design and others) and said the SketchUp model itself must look like them, high-end before any render. Verdict on the model then: "way too basic". The lessons are in `docs/mastery/KNOWLEDGE_BASE.md` ("What makes an un-rendered SketchUp drawing look designed").

**Done**

- **Style (`style.rb`):** thin warm-dark edges, no profiles; shading Light 38 / Dark 64. Tested values:
  - 85 / 42 burnt off-white walls to pure white, with grey ceilings;
  - 62 / 66 still burnt the sun-facing wall;
  - 30 / 72 washed everything flat.
- **Views:**
  - never from behind a sofa or a bed head (within about 35° of the way it faces);
  - a view that holds the room's feature wall in frame scores higher.
- **Fittings and styling:**
  - surface downlights are slim 14 mm discs (they read flush);
  - wall art is a composed abstract on a linen mount;
  - the rug takes the whole seating group;
  - a feature wall carries no extra art.
- **Wall types (`design_spec.PANELS`):**
  - `niche`: a feature wall of full-height walnut panels alternating with stone-backed shelf niches (three shelves from 1.4 m, vases and books), slim dark strips at each junction, washed by a track light;
  - `wainscot`: timber boards and battens to a third of the wall, with a cap rail.
- **Panelling code:** `_panelling` now reads a table of styles (`PANEL_STYLES`); a feature wall deeper than 30 mm is offset by its real depth (it was buried in the masonry).
- **Concept:** in the Art Deco concept the living room uses the niche wall and the study the wainscot, so both rooms have a dark element against the pale walls.
- **Lighting:** under a lit cove the downlight count is halved (`COVE_SHARE`), as the cove carries the ambient layer.
- **Knowledge base:** paint (sheens, system, 60/30/10, LRV), partitions and screens, panelling types and layout rules, TV placement, false-ceiling designs, how many lights.

**Not done yet (the gap to the references)**

- Ceilings: island raft with rounded corners, beams, slats, peripheral band; only flat, false and cove exist.
- Bedding layers (duvet folds, bolster, two rows of pillows), drum bedsides, table lamps on every bedside, full-height sheers behind drapes.
- Floors: herringbone and patterned tile.
- Curves: rounded island ends, curved sofa, arched niches.
- TV placement rules applied by the layout solver (the rules are in the knowledge base only).
- Paint schedule (system, sheen, litres) in the BOQ.
- Slat screens, jali and glass partitions as objects.
- Labels, dimensions and a material palette on the dollhouse and axonometric views.

## Premium model track - P3: real models and reference photos (AI5) (2026-11-10)

**Model library.** The owner signed in to 3D Warehouse in Chrome and 30 models were downloaded. They are stored on the Sand Box drive, `A:\SKETCHUP\ArchitectAI Models`, with `sources.csv` (title, author, source):

- sofas, including two curved ones;
- lounge and tub chairs;
- three beds with made-up bedding;
- bedsides;
- round marble coffee and side tables;
- a glass dining table and upholstered dining chairs;
- floor and table lamps;
- plants;
- vases and pottery.

How they are used:

- `extension/architect_ai/models.rb` indexes them (size, faces). `-Models` photographs each one from the front, and `library.json` turns or skips problem files.
- `engine/architect_engine/models.py` fits each planned piece with a rule per kind of piece (`docs/MODEL_LIBRARY.md`).
- `Builder` places the file (turned, scaled per axis, centred on the plan's footprint). The generated piece stays as the fallback and as the footprint every check uses.
- In the premium 3BHK, 39 pieces became real models, including all 10 dining chairs, 7 lounge chairs, 4 sofas, 3 beds and 6 bedsides.
- The SketchUp house checks now treat a library model as one finished part and do not look inside it (its solids, tags and materials are the modeller's).

**Environment.** `Style.environment` sets SketchUp's own installed "Sky - Cloudy" image-based light (2025+) for lighting and reflections. Nothing is downloaded.

**AI5: design from a reference photo** (`engine/architect_engine/vision.py`). The local `qwen2.5vl:7b` (already installed) reads a photo into a fixed form. Its values are enums of what the engine knows:

- **Room photo:** style, concept, floor (material and tone), walls (treatment and tone), ceiling type, feature wall, the furniture pieces and their forms, and the lighting layers.
- **Furniture photo:** piece, style, arm, legs, shape, headboard, main and frame materials, tone.

From the reading:

- **Room:**
  - becomes design-spec edits for the whole house, a room type or one room;
  - finishes are picked within the material seen, by the colour measured from the pixels, never the model's guess;
  - interiors only;
  - every edit is validated;
  - what cannot be built (slatted or beamed ceilings, herringbone) is listed.
- **Furniture:** becomes a generator spec (template, arm, legs, shape, headboard, materials) built at standard size.
- Engine jobs `ai.vision` and `ai.vision_status`; action and MCP tool `ai_reference`.
- The Design tab has "Design from a reference photo" (room or furniture, and what to apply it to).

**Live test.**

- **avadaspace bedroom:** modern; dark wood floor; light paint; track and wall lights; a light fabric bed. 15 s.
- **Wood-panelled living room:** modern; dark wood-panelled sofa wall, which gives the niche wall; cove; downlights; floor and table lamps. 7 s.
- **Both photos:** the ceiling came back as "slats" and was correctly reported as not built.

**Tests.**

- `tests/test_models.py`, 5 tests: fit rules, cleaning, rotation.
- `tests/test_vision.py`, 4 recorded-answer tests: cleaning, the image sent, bad files and answers, edits, a furniture spec that builds.
- The SketchUp Flow suite has `ai_reference_furniture`: a sofa photo is read and the sofa built.

**Not done.**

- No reading of furniture placement or room layout from a photo: the plan decides those.
- Slat, beam and island-raft ceilings are not selectable from a photo.
- Herringbone floors.
- A curved-sofa generator (a curved library model is used instead).
- Pendants, rugs, art and screens are not yet fitted from the library.
- The built-in Cycles render does not show library models; render the `.skp` in D5, Enscape or V-Ray.

## Premium model track - P4: larger library, repair instead of discard (2026-11-10)

- **24 more 3D Warehouse models:** pendants, rugs, art, a mirror, consoles, TV units, benches, books, desks, office chairs, two beds, vases. The library holds 54; 42 are usable, and the reasons for the rest are in `docs/MODEL_LIBRARY.md`.
- **New kinds the engine fits:**
  - pendants: by shade width, hung from the planned top;
  - rugs: laid to the planned size, thickness kept;
  - art and mirrors: by width, height within 40 %.
- **The premium 3BHK:** 79 pieces are real models: 6 rugs, 5 artworks, 3 pendants, 11 vases, 4 consoles, 3 desks, 3 office chairs, plus the earlier sofas, chairs, beds and tables.
- **Repair instead of discard** (the owner's rule):
  - wrong units are fixed against ergonomic ranges per kind;
  - impossible proportions are rejected;
  - scale figures (including SketchUp's named people) and huge backdrop sheets are stripped into a cleaned copy.
- **Tests:** `test_models.py` has 6 tests, including the extras-versus-units cases.

## AI track - AI4 completed: an editable, conversational plan (AI4-1 to AI4-6) (2026-11-11)

The owner's master command: AI4 must become a conversational planning system, not a one-time generator. Audit before the work: [PROJECT_STATUS_2026-11-10.md](PROJECT_STATUS_2026-11-10.md).

**AI4-6 and AI4-1: editing a drafted plan in words** (`engine/architect_engine/plan_edit.py`)

- Every drafted plan is saved as `plan.json` (`Plan.to_dict`) beside its build input, so it can be edited later.
- An instruction is split into clauses. Each clause becomes one operation from a fixed set: by the rule parser, or by the local model (`qwen3:14b`, "let the local AI read") choosing from enums of this plan's rooms, pieces and sides.
- The operations:
  - **wall**: grow or shrink a room by moving one inner wall. The whole run of the wall moves, so every room on either side keeps its other walls. Doors on the wall go with it; doors and windows across it stay inside their rooms. Pieces backed onto it move with it; beds and tables stay centred. Windows grow where daylight needs it. Without a side named, the side whose move breaks no check and takes space from the roomiest neighbour is used. Outer walls are the footprint and are refused.
  - **furniture**: move to a wall, the window wall, beside a low window, the opposite wall or the centre; move by a distance; rotate by a multiple of 90 degrees; move away from the door; increase the distance from another piece; put opposite another piece (a TV unit facing the sofa); add; remove. A bed moves with its bedsides, a table with its chairs, a desk with its chair.
  - **door**: shift along its own wall, or widen.
  - **use**: change a room's use; its furniture is replaced. A wet use in a dry room is refused.
  - **open**: two rooms opened into one, an L- or T-shaped space. A bath, or a private room with a public one, keeps its wall.
  - **balcony**, **bay** (angled or curved), **chamfer** (a 45-degree corner cut), **face** (the whole plan turned to another facing).
- **Every operation runs on a copy and is then checked by `Plan.checks`.** An edit that makes a passing check fail is refused, with the check and its detail named; the plan stays as it was.
- **Questions:** a piece or room that matches more than one thing comes back as a question ("Which sofa? LIV, THR"). The selected room answers it.
- **Unsupported requests get the reason:** an L-shaped kitchen (the counters are drawn by the engine), moving the stair, "more private".
- **Conversation:** "the same in bedroom 3" replays the last turn's operations on the room named now.
- **Versions:** each edit is saved as `v<n>` beside the plan: plan.json, the build input, checks, before and after SVG drawings with the changed rooms outlined, and a room-by-room area comparison. Nothing is built until "Build this version". Building a version or an option replaces the house in one undo step, and "Versions" lists every version and option to rebuild any of them.

**AI4-2: plan options** (`layout_solver.options`, `assess`)

- Three options:
  - A: the bedroom wing on the left;
  - B: the wing on the right (mirrored);
  - C: as A with the kitchen open to the dining room.
- Each is turned to the brief's facing (`"facing": "E"`, or "east-facing" in the client's words) and fully re-checked after the turn.
- **Pros and cons come from the geometry:**
  - morning sun in bedrooms (east glazing);
  - west-only glazing (hot afternoons);
  - kitchen light, including the south-east Vastu preference;
  - the living room on the prime facade;
  - open-kitchen trade-offs;
  - carpet against the brief.
- The best option is built. All of them are saved as editable plans and shown side by side in the panel.

**AI4-5: balconies and outdoor spaces**

- A balcony on a room's outer wall: the window there becomes a glazed door, usable size at least 1500 x 1200.
- **Built:** an RCC slab 50 mm below the room, an outdoor tile and a 1000 mm metal guard with balusters at most 100 mm apart.
- The slab is modelled flat; the 1:100 fall to a spout is a site instruction.
- Visual only: not a structural or safety certification.
- A duplex's roof terrace gets the same guard.

**AI4-4: non-rectangular geometry**

- **Bays:** angled (45-degree cheeks) or curved (a circular arc in facets of about 700 mm, glazed on each facet).
- **Chamfered outer corners:** windows are trimmed clear of the cut.
- **L- and T-shaped spaces:** two rooms opened into one.
- Areas include the bay and exclude the chamfer; daylight counts bay glazing.
- The builder's wall splitter now gives tiny mitre slivers at angled bends to a neighbouring wall instead of keeping the whole hatch as one solid.

**AI4-3: multi-floor**

- A brief with floors > 1 (or "duplex", "G+1") gets a programme with a stair, a lift if asked and a family lounge.
- About half the suites are on the ground floor. The upper floor is drawn on the ground floor's own walls: suites over suites (wet over wet), lounge over living, stair and lift stacked, a reading nook over the foyer, a roof terrace over the service column.
- **The stair:** a U dogleg about 4.0 m deep. It is drawn in the plan's own frame and turned with the plan; the upper slab has the well cut.
- Options mirror and turn every floor together; each floor is placed by its origin, so walls and the stair line up.

**SketchUp side**

- **Actions:** `plan_edit` (preview), `plan_use` (build a version or option), `plan_versions`. `ai_plan` returns the options.
- **Panel:**
  - option cards with the engine-drawn plan and their pros and cons;
  - "Edit the drafted plan" with a floor choice;
  - Preview: before and after, the room table, Build;
  - Versions.
- Only folders under the house's own draft folder are ever built.

**Tests**

- `tests/test_plan_edit.py`, 16 tests:
  - wall growth and the closure;
  - stated distances;
  - refused edits with the check named;
  - outer walls;
  - furniture moves and rotation;
  - door blocking;
  - questions;
  - balcony, bay, chamfer and open plan;
  - facing;
  - versions with "the same in";
  - round trips;
  - options for 3 briefs x 4 facings;
  - duplex stacking;
  - duplex options turned and mirrored with the stair over the stair.
- `test_layout_solver.py` (4) still passes.
- Engine builds checked by hand: an edited plan (balcony, curved bay, chamfer, open plan); a duplex turned east and mirrored (2 storeys, 15 + 12 rooms, the stair turned into place, the terrace guard).

**In SketchUp** (Flow suite, 37/37, port 8775)

- `ai4_plan_edit_preview`: 5 edits in one instruction, previewed with nothing built.
- `ai4_plan_edit_build`: the house rebuilt from the version (balcony present).
- `ai4_plan_edit_undo`: Ctrl+Z restores the drafted plan.
- `ai4_plan_versions`: 5 versions listed.
- `ai4_duplex_east`: 2 storeys, the stair and the terrace railing built, 52/52 checks.
- `ai4_duplex_other_option`: option B built (765 parts, 29 rooms, 2 storeys).
- Regression: house suite 15/15 (premium 3BHK, reopen, motion, Coohom round trip); engine 192 tests OK.

**Visual review** (`tmp/ai4_review`, the engine's plan drawings). The previews render, and edits show highlighted rooms. Two defects of the drafting itself are visible:

- the 2BHK draft gives a 12.8 m² store off the hall, larger than its kitchen (8.3 m²): spare north-row width becomes a store;
- the fixture boxes of a small bath overlap (shower and basin): no check covers fixture overlap.

Both are to fix next.

**Not done**

- Moving a whole room ("the kitchen beside the dining room"): compare the options instead.
- Walk-in wardrobes carved out of a bedroom.
- Curved interior partitions.
- Irregular (non-rectangular) plots.
- A stair between the first and higher floors.
- A plan with a stair cannot be turned after drafting (choose the facing when drafting).
- The lift is a shaft only.

## AI track - AI5: AI Design, reference images to an editable design (2026-11-11)

The owner's master command, part 2: select a room (or a wall, or a piece), give one or more reference images, say what each should contribute, and get a coordinated, editable design in SketchUp. A furniture photo gives that piece as an editable component once its sizes are confirmed.

**Who does what**

- **The local vision model** (`qwen2.5vl:7b`, Ollama on this computer) only reads each image into a fixed form (`vision.read`). Readings are cached by the image's content hash, so a reference reused in another room is not read again.
- **`engine/architect_engine/ai_design.py`** decides which image contributes what, resolves clashes, adapts the result to the selected room, and turns it into design edits through `vision.room_design`. Every edit passes `design_spec.validate`.
- **The deterministic engine** builds: `rebuild_room` (only the selected room is replaced) and the furniture generator.
- **No AI-written code runs in SketchUp.**

**What it does**

- **Selection** (`extension/architect_ai/ai_design.rb`):
  - The room is the zone in the active path or selection, else the zone whose footprint holds the selection's centre.
  - A selected wall narrows the scope to the walls; a selected generated piece is the piece.
  - The whole house or a whole floor selected names no room.
- **Several references:**
  - `roles(text)` reads "take the ceiling from the first image, the wall panelling from the second, the furniture style from the third and the colour palette from the fourth"; "mix the second and third"; "use image 2 for the walls".
  - Images never mentioned contribute nothing when others are named, everything when none is.
- **Composition** (`compose`):
  - For each part (ceiling, walls with the feature wall, floor, furniture style, lighting, palette), the named image wins.
  - Two images named for one part: the first is used and the clash is listed.
  - A named image that does not show the part: another that does is used, and this is said.
  - References of different room types: only their surfaces and styles are used, and this is said.
  - Colours come from the image's pixels (the palette image), never from the model.
- **Alternatives** (`alternatives`):
  - A: closest to the references.
  - B: adapted to this room: walls a tone lighter in a small room; subtle wainscot instead of deep panelling; a slim false ceiling where height or area leaves no room for a cove; tile and washable walls in wet rooms. Each with its reason. "Same as A" when nothing needed adapting.
  - C: creative: a feature wall from another reference, a lit cove, a deeper floor tone.
  - Each changes only the selected room (or only its walls). The panel shows the changes and what cannot be built (a slatted ceiling, for one), and builds the chosen one in one undo step.
- **Design memory:**
  - An approved alternative is stored on the house (`ai_memory`: room, changes, references, time, finishes used).
  - "Use the same design in the other bedrooms" copies it to those rooms in one rebuild.
- **The mini assistant** (`assistant`): one message at a time, with the selection, the references and the last composition as context.
  - Roles: "use the first image's ceiling".
  - "Show me alternatives"; "go with option B"; "make it suitable for my room" (B).
  - Restyles: more luxurious, subtler, lighter, darker. The composed reading is edited and the three alternatives come back.
  - "Keep the layout and only change the wall" (wall scope).
  - The same design elsewhere.
  - For a selected generated piece: "reduce its width to 1800 mm" and "change its upholstery to velvet" go to `update_furniture`.
  - Anything else goes to the AI4 design instructions, scoped to the room.
  - It never builds outside the validated paths.
- **Furniture from a photo** (`furniture`):
  - The piece and its forms and materials become a generator spec.
  - The sizes a photo cannot give (a sofa's width, depth and seat height; a bed's size; a wardrobe's width, depth and height ...) are asked for. The generator's standard value is offered as a suggestion, labelled as a standard, not as measured. An out-of-range answer is asked again.
  - The piece is built only when every size is confirmed, as an editable component with its spec.
  - It can be saved to the model library (`<library>/<kind>/ai5_*.skp`), so later house builds can place it.

**Panel:** the "AI Design: from reference images" section has:

- the selection;
- Add photo / Clear;
- the instruction box and Design;
- "only the walls";
- three alternative cards with Build;
- the assistant;
- "Furniture from a photo…", with a size form when sizes are needed.

**Tests**

- `tests/test_ai_design.py`, 11 tests:
  - role reading (ordinals, "image 2", mix, nothing named);
  - composition (named parts, clashes, fallback);
  - alternatives (only the selected room changes, design valid; adapted for a small room, a low room, a wet room; wall scope);
  - furniture sizes asked, accepted and refused;
  - the read cache;
  - every assistant intent;
  - restyle.
- **In SketchUp** (Flow suite, same run):
  - `ai5_select_room`: a bedroom zone selected.
  - `ai5_add_references`: two references added.
  - `ai5_alternatives`: three alternatives, each touching only that room.
  - `ai5_build_alternative`: B built: that room rebuilt (24 parts), every other zone untouched, remembered.
  - `ai5_assistant_luxurious`: the restyle gives three new alternatives.
  - `ai5_assistant_same_in_other_bedrooms`: the design copied to the 2 other bedrooms, which match.
  - `ai5_undo`.
  - `ai5_furniture_asks_sizes`: width, depth and seat height asked, with standards 2120 / 900 / 420 labelled as standards.
  - `ai5_furniture_built_and_saved`: built at the confirmed 1900 mm width and saved into a temporary model library.
- **Live run with the local model on two project renders:** read in 43 s; ceiling from image 1, walls from image 2. A slatted ceiling was read and reported as not built.

**Not done (honest limits)**

- Furniture placement and layout are not read from a photo: the plan decides them.
- Per-wall finishes: a wall scope sets the room's wall finish and feature-wall treatment.
- Slatted and beam ceilings, herringbone floors, a curved-sofa generator.
- Cropping a region of a photo (crop the file first).
- Technical documentation per reference piece beyond what the furniture generator already gives (spec, size, parts, schedule).
- Library models cannot be resized by the assistant (generated pieces can).


## AI track - AI5 continued: lighting, per-image control, missing pieces, curved sofa, piece sheets (2026-11-11)

The owner: "First fully develop AI5, then we will do [the plan]". The plan-drafting fixes made just before this (spare north-row width becomes a daylit flexible room instead of a 12.8 m2 store; a check that sanitary fixtures never overlap; the powder-room basin moved clear of the WC; a guest room off the hall is semi-private) are kept, with all engine tests passing. The owner judged the drafted plans "totally wrong"; that rework comes after AI5.

**Lighting as a design decision**

- **The design spec** has a validated `lighting` field per room or room type:
  - `downlights`: grid, few (every other point of the designed grid) or none;
  - `pendants`: one over the room's centre, clear of the downlights;
  - `track`: the feature-wall track on or off;
  - `wall_lights`: a pair at 1800 mm on the longest wall with no opening near them.
- **The builder honours it.** Null keeps the builder's own rules, so existing houses are unchanged.
- **A reference's visible lighting becomes this decision:** pendant or chandelier, track, wall lights; downlights only if shown. Floor and table lamps stay with the furniture rules, and this is said.

**Per-image control** (panel and `ai_design_set_ref`)

- Each reference has role ticks (ceiling, walls, floor, furniture, lighting, palette), which win over the words.
- A crop lets one photo give one detail: left, right, top, bottom, centre or a box.
  - The crop is made by SketchUp's own ImageRep; no new dependency.
  - The written picture is compared with the original at test points, so it is never flipped or colour-swapped.
  - In SketchUp: 768 x 960 from 1920 x 1200.

**Before building**

- **Per-image analysis:** for each part, what the image shows and how clearly (0-100 %), its room type and style, and its measured colours.
- **Questions:** clashing references, a named image that does not show its part, styles that disagree.
- **Assumptions:** sizes are the room's own, no colours measured, parts no image shows.

**Missing pieces**

- For a drafted house, the plan room under the selection is found, and the pieces the references show that the room lacks are offered. "Add them" makes a previewed plan edit: the AI4 path with its checks and versions.

**Assistant**

- "Why this design?" explains the sources, clashes and each alternative's reasons.
- "Suggest improvements" offers a feature wall, a cove where height and area allow, layered decorative light, and lighter walls in a small dark room.
- "Check the house for consistency" reports rooms of one type that differ in style or floor, and rooms that drifted from their approved AI Design.

**Furniture**

- **A curved sofa generator** (`sofa_curved`): seat base, back band and cushions as sectors of rings, rounded end arms, legs along the arc; width across the back, depth and back radius.
  - A photo of a curved sofa now builds a curved sofa; it is no longer a straight one with a note.
  - The sizes asked for are width, depth and radius.
- **Restyle the selected piece from a photo:** same generator and sizes kept, the photo's forms and materials applied. A photo of a different kind of piece is refused.
- **Piece sheet** for the selected piece:
  - front, side, top and 3D scenes framed on it;
  - a CSV of every part (name, material, length x width x thickness), boards of 40 mm or less flagged for the cutting list.

**Right-click** in the model: "ARCHITECT AI: Design from reference images" opens AI Design on the selection.

**Tests**

- Engine: `test_ai_design.py` (15 tests: analysis, questions, missing pieces, consistency, explain and suggest, lighting validated and built); `test_vision.py` (a curved sofa builds `sofa_curved`); furniture tests with the new template.
- SketchUp flow, the run before the last fix: 42 of 43. The selected-piece check rejected generated furniture; fixed and rerun.

**Still not done**

- Exploded views.
- Joinery details: the parts CSV is the cutting list basis; joinery is not inferred from a photo.
- Reading furniture placement from a photo.
- Perspective and scale detection: sizes are always the room's, the standards' or the user's.
- Slatted and beam ceilings.


## AI track - AI6: complete house design intelligence (2026-11-11)

Plan and start-of-stage report: [AI6_PLAN.md](AI6_PLAN.md). The roadmap is in [ROADMAP_AI6_AI14.md](ROADMAP_AI6_AI14.md).

**M1: the project record and relationship engine** (`engine/architect_engine/project.py`)

- **`build(house, bundle)`:** one structured record.
  - project: type, floors, carpet, facing, brief, budget tier, constraints, and the source of each;
  - architecture: floors, rooms with rects and areas, openings, stair, and each house room matched to its plan room by the zone's centre;
  - interior: each room's resolved decisions;
  - decisions: approved and rejected designs, versions, instructions, plan edits, open questions, assumptions.
- A house built from a drawing gets a record from its build report and says so.
- **`relations`:**
  - shared walls with their lengths (open or closed, wet against wet);
  - doors and open ways;
  - rooms over rooms with the overlap area, and wet over dry flagged;
  - balconies;
  - furniture by room.
- **`impact(rooms)`:** the changed rooms, their neighbours across moved walls, the rooms above and below, the walls, finishes, skirting, ceilings and furniture to regenerate, the drawings and the quantities. Every plan-edit preview now shows it.
- **Structural stacking guard:** an edit that moves or removes a wall that lines up with a wall of another floor is refused with the reason. The automatic side choice tries the other walls first. In the duplex: "make the kitchen bigger" grows into the service row under the terrace; "make the living room bigger" is refused.
- **SketchUp:** the `project_record` action (and MCP) writes `project.json`; the panel shows the summary and the recommendations.

**M2: design languages and coherence**

- 13 concepts. New: minimalist, traditional Indian, biophilic, Mediterranean, transitional, all built from existing finishes. Each builds (`test_concepts`) and works per room ("make the bedroom minimalist").
- `coherence`: rooms open to each other on different floors or with clashing wall colours (CIELAB distance over 40), ceilings of different kinds meeting at an open way, more than two furniture styles.

**M3: project-wide recommendations** (`recommendations`), from the project's own facts:

- client must-haves the plan does not hold (balcony, walk-in, pooja, island ...);
- circulation over 15 %;
- storage over 9 m²;
- an oversized foyer;
- bedrooms without a wardrobe or dressing room;
- every failing planning check;
- the coherence findings;
- kitchens or studies without downlights.

They are sorted by severity.

**M4: budget** (`engine/architect_engine/budget.py`)

- **Tiers:** economy, standard, premium, luxury, as finish grades per room type. "Apply this grade" rebuilds in one undo step and records the tier on the house.
- **Quantities per room from the plan**, each with its basis:
  - floor and ceiling (m²);
  - walls (clear perimeter x height, openings deducted);
  - skirting (doors deducted);
  - wardrobe run;
  - furniture and fitting counts.
- **Money comes only from the owner's rates** (`%LOCALAPPDATA%/ArchitectAI/rates.json`): written empty the first time, with region, currency, source and date. Unpriced lines are listed and never filled in.
- **Tier comparison:** room by room.

**M5: design memory**

- "Reject option C" is recorded and that option is marked if proposed again for the room.
- "Use the approved walnut on the walls" or "the same marble floor" reuses an approved finish by name.
- Whole-house rebuilds now keep the house's plan folder, AI Design memory and budget tier. Before this, a concept or a restore dropped them: a hidden defect, found here and fixed.

**M6: partial regeneration**

- A furniture-only plan edit rebuilds only the changed rooms in SketchUp: 1 zone of 32 replaced, the other 31 kept, one undo step.
- Wall edits still rebuild the house: the builder unions each storey's walls into one hatch.

**Defects found by the checks and fixed:**

- **Duplex stair risers of 200 mm** (QA rule STR-001, maximum 190). The stair room is now 4.4 m deep: 20 risers of 160 mm, goings of 282 mm. A regression test is in `test_project.py`.
- **`os` shadowed** in the engine's design jobs (an import inside the function): found in SketchUp, fixed.

**Tests**

- `tests/test_project.py`: record, relations, impact, room matching, a drawing-only house, the stacking guard, furniture-only edits, coherence and recommendations, budget (no invented prices; one owner rate gives exact totals), memory intents, stair risers.
- SketchUp flow: AI6 steps for the project record, budget quantities, comparison, applying a grade and undoing it, the wall carrying the first floor refused, and the partial rebuild. The first run gave 48/50; the 2 failures (the grade lost on rebuild, and its undo) are fixed and rerun below.

**Not done in AI6**

- Partial regeneration of walls.
- Live supplier prices: there are none by design.
- Per-room budgets in money until rates are entered.
- Lighting levels in the recommendations: they need the build report's lux figures in the record.


## AI track - AI7-M1: ceiling features (2026-11-11)

Plan: [AI7_PLAN.md](AI7_PLAN.md).

**What is new**

- **`engine/architect_engine/ceilings.py`.** A feature hangs under the base ceiling (flat, false or cove):
  - slats: a timber panel inset 450 mm from the walls, 40 x 60 mm battens at 100 mm centres, along the long side;
  - baffles: 30 x 200 mm at 300 mm centres;
  - exposed beams: decorative 150 x 220 mm casings at about 1200 mm, spanning the short side wall to wall;
  - layered: two stepped gypsum boards.
- Each feature comes with its bill of materials and the zones the downlight grid keeps clear of. Rooms too small for a feature are refused.
- **The design spec** accepts `ceiling.feature` and `ceiling.feature_finish`, validated.
- **The builder** adds the feature, keeps downlights out of slat panels and off beams, runs linear lights along the long edges of a slat panel, and notes the feature per room.
- **Reference photos:** a slatted ceiling builds as a false ceiling with oak slats; a beamed one as a flat ceiling with walnut beams. Before this, both were reported as not built.
- **Plain words:** "walnut slatted ceiling in the living room", "exposed beams in the bedroom", "layered ceiling", "baffle ceiling".

**Tests**

- `tests/test_ai7.py`, 4 tests:
  - every feature is closed, counted, hung under the soffit and has its bill of materials;
  - members run along the long side and beams span the short one;
  - refusals: a small room, an unknown feature, an invalid design spec;
  - the builder adds slats with two linear lights and no downlight in the panel.
- `test_vision` is updated: slats now build.
- SketchUp flow: 52/52, including `ai7_ceiling_features` (both features built by one instruction) and `ai7_ceiling_pictures`.

**Visual review** (`tmp/ai7_review`): the walnut slatted living-room ceiling reads as a continuous timber ceiling with even gaps; the oak beams span the bedroom, with downlights between them.

**Not yet:** linear lights along a slat panel that runs north-south (the linear-light part is drawn east-west only).

## AI track - AI7-M2: herringbone floors (2026-11-11)

- **`engine/architect_engine/floors.py`** lays a herringbone floor as real geometry: 600 x 100 mm planks at 90 degrees to each other in diagonal strands, the whole pattern turned 45 degrees and clipped to the room outline. Every plank is its own closed piece. Whole and cut planks are counted for the cutting list.
- **The design spec** has a new room field, `floor_pattern` (`herringbone` or null), validated.
- **The builder** replaces the room's floor-finish slab with the plank pieces in the same finish, and notes the pattern per room (`report.floor_patterns`). A floor over the stair well keeps the plain boards for now.
- **Reference photos:** a herringbone floor in a reference is now built. It was reported as "laid as straight planks" before.
- **Plain words:** "herringbone floor in the living room". "Chevron" is laid as herringbone, and the result says so.

**Tests**

- `tests/test_ai7.py`, 3 new tests (7 in all):
  - the planks cover the room without overlapping, and every mesh is closed;
  - design spec, words and photos set the pattern;
  - the builder replaces the slab with more than 100 planks without adding operations.
- `test_vision` is updated: herringbone now builds.
- SketchUp flow: 54/54, including `ai7_herringbone_floor` (by instruction) and `ai7_herringbone_picture`.

**Visual review** (`tmp/ai7_review/floor_G-R12.png`): the living-room floor reads as a herringbone parquet, cut cleanly at the walls.

**Not yet:** chevron (mitred) planks, a border band, and herringbone over the stair well (CI-005).

## AI track - AI7-M3: glass and timber partitions (2026-11-11)

**`engine/architect_engine/partitions.py`** fills an open passage between two rooms with a framed screen, every member its own closed solid.

- **Glass:** 40 x 50 mm metal sections (matt black by default; brass or aluminium on request) and a floor channel. Mullions keep each pane at 1000 mm or less. Panes are 10 mm toughened glass: clear, fluted or frosted.
- **Glazed timber:** 60 x 90 mm hardwood stiles, rails and mullions, a 150 mm kick rail, and 8 mm toughened glass held by beads on both faces.
- **Slatted timber:** 30 x 60 mm slats at about 100 mm centres between a head rail and a floor rail.
- **Doors** (an 850 mm clear bay with a transom at 2100 mm and a fixed pane over it):
  - glass hinged: frameless leaf on patch fittings and a floor spring, with a ladder pull on both faces;
  - timber hinged: glazed leaf on three butt hinges, with a lever set;
  - sliding: the leaf hangs on a wall-fixed top track on the room face, clear of the wall finish, and parks over the fixed panes;
  - open walkway: no leaf;
  - every door moves (a hinge or slide motion) and has its plan symbol.
- **Junctions:** a 5 mm perimeter seal at both jambs and the head, where the screen meets the plaster and the lintel. The opening stops at the cross walls' faces, not their centrelines (75 mm, or 115 mm at the outer wall, shorter at each end). Before this it cut into the cross walls.
- **Bill of materials:**
  - frame metres (typical section, "to confirm with the fabricator");
  - every pane with its size and glass;
  - seal metres;
  - hardware, with the parts that are not modelled named (floor spring, floor guide, soft-close damper).
- **Refusals:** an opening too narrow or too low; a door or walkway under 750 mm clear; a slatted screen with a door; unknown types, glass or frames.

**Integration**

- **Plan:** `Plan.screens` (room a, room b, spec) is saved with the plan, turns and mirrors with it, and reaches the builder on the passage.
- **Plan checks:** a fixed partition is no way through. A glazed partition, with or without a door, keeps a closed door between the living areas and the bedroom wing. Slats and open walkways do not.
- **Plan edit:** for example "black fluted glass partition with a sliding door between the dining and the kitchen", "walnut slatted screen with a walkway between X and Y", "remove the partition between ...".
  - It replaces the shared wall, or fills an existing opening.
  - A bath keeps its wall. A wall carrying the floor above stays (the stacking guard).
  - The plan drawing shows glass in blue and timber in brown (dashed for slats).
- **Plan-edit parser fix:** in "between the foyer and the hall", "hall" no longer asks "which hall?" once the Foyer is named (`two_rooms`, also used by "open").
- **Reference photos:** the room reading has a `partition` field (type, glass, frame, door). `vision.partition_spec` turns it into a spec and the plan-edit sentence that builds it. The design result lists it as a plan change, never forced, because a photo cannot say which wall.
- **Builder:** places the screen in the passage on the floor finish, and adds a schedule family (for example "glass partition, sliding door") and a note per partition.
- **BOQ:** one "Partition" row each; the parts are in its schedule.
- **Finishes:** fluted glass, frosted glass and an EPDM black seal.

**Tests**

- `tests/test_ai7.py`, 4 new tests (11 in all):
  - 9 systems x 4 widths: every mesh closed, no two pieces overlapping (doors included), nothing in the reveals or above the lintel, door clear width of 750 mm or more, and no pane over 1000 mm;
  - every door has one motion and its handle;
  - refusals;
  - photo to spec to plan edit to builder, covering privacy and connectivity, removal, the bath refusal, the foyer and hall pair, schedule families, and openings stopped at the cross walls.
- SketchUp flow: `ai7_partition_edit` (two partitions applied, and the stacking guard holds on the third), `ai7_partition_build` (2 partitions, 1 sliding leaf, 5 panes, 9 slats, fluted glass) and `ai7_partition_pictures` (8 pictures).

**Visual review** (`tmp/ai7_review/partition_G-P3_*`, `partition_G-P4_*`, each from both rooms, in detail and from the top):

- The dining–kitchen glass screen reads as a slim black-framed glazed wall with even bays, a transom over the door bay, and the sliding leaf on its track.
- The hall–living walnut slats stand beside a clear walkway and meet the reveals cleanly.

**Not yet:**

- Fluted glass is drawn as translucent glass, without modelled ribs (CI-015).
- A plain open passage still cuts into its cross walls (CI-014).
- Partitions come from plan edits only; design instructions in the AI Design box do not add them.

## AI track - AI7-M4: floors II and room anchors (2026-11-11)

**Floors (`floors.py`)**

- **Chevron** is its own pattern. Planks with both ends mitred at 45 degrees are laid in columns that slope up and down in turn, so the joints meet in a continuous V along the room's long side. Before this, "chevron" was laid as herringbone.
- **Border band:** a band of planks along every wall, one mitred piece per wall, in its own finish (walnut on an oak floor by default, or as named). It also works round a plain floor.
- **Stair well:** a herringbone or chevron floor over the well is clipped round it. Before this, patterned floors kept plain boards there.
- `lay(pattern, face, holes, border_mm)` covers the room exactly with no overlaps, on rectangles, L-shapes and rooms with a well.
- **Design spec:** `floor_pattern` (herringbone or chevron) and `floor_border` ({width_mm 100..600, finish}), both validated.
- **Plain words:** "chevron floor with a 250 mm walnut border in the living room".
- **Reference photos:** a chevron floor is read and built.

**Floor across open passages:** before this every open passage showed the bare slab, 12 mm below the floors on either side (measured: 0 % of every passage gap covered). Every open passage now gets its floor: the rooms' own finish when both sides match, and a black granite saddle where two finishes meet. Doors already have their stone threshold.

**CI-016, fixed: room choices followed the wrong room after a plan edit.**

- Room ids (G-R12) follow the order the builder finds the rooms in, and a plan edit can change that order. A choice saved for the living room landed on a bathroom after the partition edit; the flow test showed it.
- Each room's own design now carries an anchor: a point inside the room, kept current by the builder. On the next build the choice follows its anchor to the room that holds it, and the report lists the moves (`room_remap`).
- Houses saved before this get their anchors on their next build.

**Tests**

- `tests/test_ai7.py`, 5 new tests (16 in all):
  - both patterns, with and without a border and a well, on two room shapes: exact cover, no overlap, closed meshes, nothing in the well;
  - chevron planks have 45 degree mitred ends;
  - spec, words and photo;
  - the builder on a duplex: chevron with a border, herringbone over the well, operations replaced rather than added, every passage floored;
  - an anchored choice saved under a stale id lands on the right room.
- SketchUp flow:
  - `ai7_floor_patterns`: 14 border pieces, more than 1,200 planks, 6 passage floors;
  - `ai7_floor_pictures`;
  - `ai7_partition_build` now also checks that the living room kept its herringbone through the rebuild.

**Visual review** (`tmp/ai7_review/floor_chevron_*.png`, `floor_well_top.png`, `floor_transition.png`): the chevron reads as continuous Vs inside a walnut border with clean mitres, and the landing's herringbone stops at the well.

**Not yet:** a border band mitres round convex and orthogonal rooms only (an angled bay gets a plain band, CI-017); stone inlays.

**Defect found in the M3 code, fixed in M4:** trimming a partition's opening to the cross walls assumed every end met a cross wall. The hall–living passage ends partway along a wall that carries on, so the trim left a 75 mm gap with no wall. The room outlines leaked through it, and the hall and living room were built as one 51 m² "hall". The trim now applies only where a wall really crosses the passage line. A regression test proves the room count stays the same when a partition is added; it fails on the M3 code.

## AI track - AI7-M5: walls II (2026-11-11)

- **One wall in its own finish (CI-010).** The design spec has a room field `wall_feature` ({side N/S/E/W or longest, finish}). The builder lines that wall alone in the finish and leaves the other walls in the room's palette.
  - "Longest" means the longest solid wall, net of its doors and windows. In the first SketchUp review the raw longest wall was the window wall, so the walnut sat behind the curtains.
  - The pool for a feature wall includes wood, stone and tile as well as paints.
- **Dado and picture rails.** The design-spec field `rails` ({dado, picture}) adds hardwood rails, 50 x 20 mm at 900 mm and 40 x 20 mm 300 mm under the ceiling, on the solid wall only, proud of the lining.
  - Rails stop at doors, windows and passages, and meet at corners with a butt joint.
  - They are not put on the feature wall, or in a panelled room (its panelling carries its own dado).
  - The bill of materials gives metres per rail.
- **Plain words:** "walnut feature wall in the living room", "paint the north wall sage", "dado rail and picture rail", "no dado rail". "Sage walls" still sets the whole room.
- **Reference photos:** a feature wall in stone, wood or wallpaper becomes `wall_feature` on the longest solid wall (a photo cannot say which side) in a contrasting tone.
- **CI-014, fixed:** every open passage, not only partitions, now stops at a cross wall's face, so it no longer notches the cross walls. An end on a wall that carries on is left alone (the M4 lesson).

**Tests**

- `tests/test_ai7.py`, 3 new tests (19 in all):
  - spec and words;
  - a feature wall and rails in the builder: walnut and sage linings, closed rails with no clashes, no rail on the feature wall, no rails in a panelled room;
  - passages stop at cross-wall faces with no rooms merged; the test fails on the old code, where widths equalled the centreline lengths.
- SketchUp flow: `ai7_walls` (22 rail pieces and the walnut wall) and `ai7_walls_pictures` (two opposite corners).

**Not yet:** stone and brick cladding as real tiles or bricks (moved to AI7-M9 façade, which shares the generator); mitred rail joints at outside corners (CI-018).

## AI track - AI7-M6: stairs (2026-11-12)

**`engine/architect_engine/stairs.py`**

- **Straight stair:** one flight against the stair room's wall, with a landing at its foot.
- **L stair:** two flights round a quarter landing, with a full-height newel at the landing's inner corner.
- **Both are sized to the stair room.** The fewest risers within the riser limit, and the longest going inside the tread and comfort limits.
- **A stair that does not fit is refused, with the room it would need.** For example: "a straight flight of 17 risers needs 5000 mm; the stair room is 4210 mm long".
- **Each flight has:**
  - an RCC waist under painted risers;
  - oak treads with a 25 mm nosing;
  - a handrail on the open side, on three balusters per tread (clear gaps under 100 mm), each standing on its own tread;
  - newel posts clear of the nosings.
- **Guards** run round the open edges of the upper-floor well, except where the flight arrives and along walls.

**Checks against the stair standard (`stairs.checks`)**

- Every stair type is checked for riser, tread, 2R + G, width and headroom against the knowledge base's rules (`stair.riser_max`, `stair.tread_min`, `stair.comfort`, `stair.width_min`, `stair.headroom`), each with its source.
- The headroom value in the knowledge base is an international (US) figure, so the check says it is an assumption until the NBC figure is confirmed. No requirement was invented.
- A new validation rule, **STR-005**, fails a build whose stair fails any of these checks.

**Defect found and fixed: no headroom on the U stair's half landing.**

- The upper-floor well covered only the two flights. The half landing (about 1.6 m up) sat under the first-floor slab (3.0 m): about 1.4 m of headroom, against 2030 mm.
- The well now opens over the whole stair, and the guard follows its new edge. A regression test proves it.
- A second effect, also fixed: the bigger guard stood where the upstairs decor placed a plant. Decor now treats every staircase as an obstacle on every storey it reaches.

**One stair per storey pair (CI-012):** a three-floor plan now gets a stair from each floor to the next, stacked in the stair room. Before, the stair ran from the ground floor to the first floor only.

**Plan edit:**

- "make the stair L-shaped", "make the staircase straight", "make the stair a U dogleg".
- Each is checked to fit before it is kept.
- Moving the stair still points to the drafted options.

**Tests**

- `tests/test_ai7.py`, 4 new tests (23 in all):
  - straight and L stairs at three sizes: closed, no clashes between box parts, all checks passing with sources, newel and tread counts;
  - refusals;
  - every failing check is flagged, and headroom is marked as an assumption;
  - the U landing headroom regression, and the L stair by plan edit through the builder with STR-005 passing;
  - two stairs in a three-floor plan.
- `test_validation` has a planted fault for STR-005.
- SketchUp flow: `ai7_stair_l` (the L stair by plan edit, built, with its checks) and `ai7_stair_pictures` (context, detail, top and side).
- **Test harness:** the flow suite grew past the 1500 s launch limit (60 of 63 steps done). It now has 3000 s (`tools/selftest_sketchup.ps1`, overridable with `ARCHITECT_AI_DEADLINE`).

**Not yet:** spiral, curved, floating and cantilevered stairs, and ramps; straight and L stairs at a turned plan's angle are not separately tested.

## AI track - AI8-M1/M2: furniture from a text brief, joinery from the geometry (2026-11-12)

**Furniture from a text brief (`furniture/brief.py`, engine job `furniture.brief`, SketchUp action `furniture_brief`)**

- **The owner's acceptance brief** is "a 2400 mm wide, 600 mm deep and 2700 mm high wardrobe with three shutters, two drawers, full-length hanging and adjustable shelves". It is read exactly: the size, 3 shutters, 2 drawers, full-length hanging, adjustable shelves.
- **Each shutter becomes one section:** full-length hanging, short hanging over the two drawers, and adjustable shelves.
- **Missing values** come from the standards preset and are listed as assumptions (finish, handles). A missing width is asked about.
- **A value that makes the piece unsound is asked about.** Three shutters across 2400 mm are 776 mm each, over the preset's 600 mm maximum, so the design asks "keep 3, or use 4?".
- **Three alternatives are built:** as briefed, the sound 4-shutter version, and a mirrored layout. Each has its cutting list, materials, hardware, joinery and an exploded view.
- **In SketchUp:** the chosen alternative is placed as editable components with working shutters, its exploded view beside it, and the questions and assumptions returned.
- **The words are read by fixed rules.** No AI-generated code is run, and the local model is not needed.
- **Casework:**
  - a section can set its own shutter count;
  - an adjustable shelf now sits 1 mm clear of the sides on four 32 mm-system pins, not fixed, so it lifts out.

**Joinery from the geometry (`furniture/joinery.py`, CI-006)**

- Every pair of boards that touch is a joint. Its method follows the parts' roles:
  - carcass panels: cam-lock (minifix) and dowels, one pair per 400 mm, at least two;
  - back panels: screwed at 150 mm centres;
  - drawer boxes: dowelled and glued.
- **Excluded:** hinged and sliding parts (their hinges and runners carry them), adjustable shelves (on pins), and back pieces meeting each other.
- Hardware is counted from each joint's real length (basis "calculated", and "confirm with the workshop"). Before this it was a flat estimate of 4 per joint.
- Every generated piece now reports its joinery, and `joinery.exploded(tree)` gives a static exploded view for drawings.

**Tests**

- `tests/test_ai8.py`, 6 tests:
  - the owner's brief read exactly;
  - the question about the unsound shutter, the three alternatives and their sections, shutter, drawer, rod and adjustable-shelf counts, and the mirrored layout;
  - a missing width is asked about, other pieces work, W x D x H is read, nonsense is refused;
  - the wardrobe's joint methods, no joint on shutters or on adjustable shelves, the cam-lock counts per joint length;
  - adjustable shelves 1 mm clear with pins in the bill of materials;
  - every template reports joinery and explodes, with no carcass parts touching in the exploded view.
- SketchUp flow: `ai8_furniture_brief` (the sound alternative placed: 55 parts, 52 joints, 4 working shutters, the question asked) and `ai8_furniture_pictures` (front, side, top, perspective and the exploded view).
- **Results:** engine 240 OK, flow 65/65, standard 83/83, house 15/15.

**Visual review** (`tmp/ai8_review`): four oak shutters with bar handles on a plinth; the exploded view separates the carcass, shutters, shelves, backs and hinges cleanly.

**Not yet (AI8):**

- board materials as a selectable catalogue (BWP, BWR, MDF, HDF, particle board, acrylic, ...): the thickness and material per role are configurable through the standards preset, but there is no material picker;
- opening-arc collision checks against walls and furniture (planned in AI11 interior validation);
- lift-up storage beds;
- briefs for sofas and beds take the size only.

## AI track - AI9 to AI14 (2026-11-12)

### AI9-M1: documents from the model (`documents.py`, job `documents.export`, action `house_documents`)

**Schedules**

- Rooms: area, floor finish and pattern, wall finishes with measured m2, ceiling, skirting, rails, light fittings.
- Finishes: per surface and finish, measured m2 and rooms.
- Lighting: fittings per room.
- Openings: doors, windows, passages and partitions, with their positions.

**BOQ**

- Every line has a unit and its basis: measured (summed from the geometry), calculated, schedule or estimated.
- Wastage is configurable per category. The defaults are marked as trade allowances, which are assumptions.
- Lines cover flooring, wall finishes, skirting (m), ceilings (m2), the net volumes of masonry and RCC (visual), openings by family and width, lighting, furniture (grouped) and stairs.

**Exports**

- Each exported file is re-opened and checked:
  - CSVs (row counts);
  - an XLSX workbook (6 sheets, written with the standard library, so no new dependency);
  - a DXF plan per storey (ezdxf, already installed): wall footprints, room outlines with names and areas, opening tags, and overall dimensions in millimetres.
- Labels are moved apart so none overlaps another.
- The build report now carries room outlines and opening positions.

**Fixed in review:**

- tiled walls had no wastage;
- numbered furniture was listed line by line;
- ceilings and skirting were missing from the BOQ;
- ezdxf's default dimension style printed 2245000 for 22450 mm.

### AI10-M1: materials, views and renderer adapters

- **`materials.audit()`:** all 78 finishes have colour, roughness and metallic. The 51 textured finishes have colour, normal and roughness maps at real size, with their source and licence. Glass is transparent. 0 gaps.
- **Views beyond the composed eye-level views:**
  - an axonometric per storey (parallel projection);
  - a walkthrough path from the entrance through the doorways, breadth first, skipping dead-end service rooms.
- **SketchUp action `house_scenes`** makes "AI - " scenes from all of them. Walkthrough cameras stand 600 mm back from each doorway (the first review had the jamb filling the frame). The result says these are viewport previews, not renders.
- **`docs/RENDER_ADAPTERS.md`** lists what is installed here and how far each renderer is tested: Blender 5.2 with Cycles (tested route), Enscape 4.16 and V-Ray 7.40 (installed, not tested from ARCHITECT AI), D5 and Twinmotion (not installed).

### AI11-M1: rule engine and defect register (`validation.py`)

- **Parameters and presets:** rules take parameters from an Indian or international preset, each with its source. Door minima come from the knowledge base (NBC, checked). Where the international profile has no source, it repeats the Indian value and says so. Project overrides are allowed, and every result lists the parameters it used.
- **Rule records** now carry their parameters and the project types they apply to.
- **`defects()`:** one register entry per failing evidence item, with:
  - a stable ID;
  - severity (critical, major, moderate, minor, informational);
  - location (rooms and openings read from the evidence) and component;
  - evidence, detection method and suggested correction;
  - status: new, then open, then fixed when compared with the previous register;
  - the regression test that covers it.
- **The register** is written with every documents export (`defects.json`, `defects.csv`) and kept across exports.
- **`autofix()`:** applies only the safe corrections (default names, a missing material set to "to confirm"). Everything else is returned for the designer's approval.
- **Acceptance (`tests/test_ai11.py`):** seven defects planted in a real duplex build are detected, located and classified. The register marks them fixed once they are removed. Only the two safe ones are corrected automatically.
- **The acceptance test also found a real regression from AI7-M6:** rooms wholly inside the enlarged stair well kept an empty floor and an empty ceiling. These are now dropped, and the room is reported as open to the well.

### AI12-M1: the project pipeline (`pipeline.py`, job `project.pipeline`, action `project_pipeline`)

- **Steps:** brief, options, approval, model, interiors, furniture, validation, documents, delivery.
- **Each task records:** its dependencies, an inputs hash, outputs, validation and error state, attempts, seconds, and whether it needs approval.
- **Approval is a real gate.**
- **Partial regeneration:** a task is reused when its inputs did not change and its outputs are still on disk. A new instruction reruns only the interiors and what follows them.
- **Resume after restart, cancel, and failure handling:** the state is saved after every task, a failing task is retried, and the tasks after it are marked blocked.
- **The delivery manifest holds:** the brief, the approved option, the design, the instructions applied, the documents, the furniture with its cutting lists, the assumptions, the outstanding defects and the revision history.
- **In SketchUp** the approved plan is built and saved as `delivery/model.skp`.
- **Benchmarks** (`tools/pipeline_benchmark.py`, results in `docs/PIPELINE_RUNS.md`): 1BHK to 4BHK, a larger residence, a duplex, a reference-image project and a custom-furniture project.
- **The first benchmark run found a real Windows defect:** the state file could not be replaced while another process briefly held it, and 3 of 8 projects failed. Saving now retries with a backoff and falls back to writing in place.

### AI13-M1: dashboard and health (`health.py`, job `system.health`, action `dashboard`, panel tab "Dashboard", `tools/setup_check.ps1`)

- **Health checks:** Python, packages, Ollama and its models, the vision model, textures on disk, disk space, and Ruby load errors. Each failed check comes with its fix. The local AI being down does not fail the whole check.
- **The dashboard shows:**
  - recent projects (a projects index updated every time a house is placed), searchable;
  - this project's progress and the last 10 activities;
  - warnings;
  - backups (plan versions and design states).
- **The setup check** finds what is installed and reports what is missing. It installs, downloads and replaces nothing. On this machine every item is present.

### AI14: the scorecard and the loop (`tools/scorecard.py`, `docs/SCORECARD.md`)

- Every rating is computed from evidence: the test loader's counts, the benchmark runs, the register's open and closed items, and the roadmap checklist.
- Ratings are in words (meets, partly, gap), with no invented percentages.
- The loop continues from `docs/ROADMAP_CHECKLIST.md` and the register.
