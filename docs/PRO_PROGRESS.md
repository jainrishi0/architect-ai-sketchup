# Professional quality roadmap: live progress (Q0-Q11)

Plan and acceptance criteria: `docs/PRO_QUALITY_AUDIT.md` section 3. Baseline tag: `quality-audit-baseline`.
Status values: done (tests run and pass), in progress, pending, blocked. Nothing is marked done without a test run.

| # | Milestone | Status | Evidence |
|---|-----------|--------|----------|
| Q0 | House integration test | done | engine 65 tests OK; SketchUp 5/5 incl. save-close-reopen; 328 clashes open (see below) |
| Q1 | Model organisation | done | engine 66 tests OK; SketchUp house 6/6, standard 80/80; 0 untagged of 1312 groups / instances |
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
