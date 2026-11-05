# Architectural engine integration (design, not implemented)

## 1. The problem, precisely
**What already lives in the reusable engine:**
- Per-wall thickness and the plaster / finish layer stack are reusable code: `architecture.room_operations` takes
  `walls_mm`, `wall_finish` and `materials`.
- Skirting, cornice, ceilings, GI framing and the lighting / electrical fittings are reusable functions in `detailing.py`.

**What is wrong:**
- **Only `demo.py` wires them together.** The demo's partition, ceiling zones, fitting positions and furniture plan
  are hard-coded for one 5000 × 6000 room.
- **Build Room (`actions.build_room`) passes none of the D1 options,** so it builds A1 single-solid walls with no
  trim, ceiling or lighting.
- **There is no room or project specification object.** Each caller assembles its own dict.

## 2. Target architecture
```
ProjectSpec (JSON, versioned)  -> rooms[] -> RoomSpec
RoomSpec = { outline (polygon, mm), height, walls[] {thickness, core, finish{inside, outside}}, openings[],
             partitions[] {line, build-up, opening/door}, floor {build-up, finish}, ceiling {zones[], design, detail},
             trim {skirting, cornice}, lighting {layout rule or explicit points}, electrical {...},
             furniture {plan or layout rule}, materials {...}, standards, schema_version }

engine: building/room.py  build(RoomSpec) -> operations     (one pipeline for Build Room, demo, CAD, projects)
        building/walls.py  (from architecture.py)   building/ceiling.py, trim.py, fittings.py (from detailing.py)
        presets/            "plain shell" (A1 look), "finished room" (D1 defaults), "demo master bedroom"
```
- **The demo becomes a preset** (`presets/demo_master_bedroom.json` plus its fixed furniture plan). `demo.py` shrinks to
  "load preset, call build".
- **Build Room** sends a RoomSpec. The panel gets a "Construction / finish" preset selector (Plain shell, Finished
  room). The default stays "Plain shell" until you approve changing it, so existing behaviour is preserved.
- **CAD-derived rooms (milestone H)** produce RoomSpecs from recognised walls and openings. User review comes before
  building.
- **Multi-room projects:** rooms share walls. Requires polygon outlines and a wall graph, so a wall is owned once and
  referenced by both rooms. This replaces the current rectangle-only `_frames`.
- **Generic lighting and electrical layout rules** replace hard-coded points: downlight grid by area and spacing,
  switches on door latch sides, sockets by furniture.

## 3. Compatibility and migration
- **Room versions:**
  - Rooms built before this change have `schema` absent (A1) or the D1 attributes. They stay valid.
  - Furnish, BOQ and Studio read old and new attributes; `room_params` already handles `walls_mm` and `openings`.
- **Migration:**
  - "Upgrade room" rebuilds an old room from its stored parameters into a RoomSpec, as one undo step, keeping
    furniture positions.
  - It is never automatic.
- **Tests:**
  - every existing A1 / I1 / D1 test keeps passing unchanged;
  - new tests compare the demo built via the preset with the D1 baseline: same parts, same positions, the
    526-mesh clash-free result.
- **Rollback:** the old code paths stay until the preset path reproduces D1 exactly. Then the duplicate code is removed
  in a separate commit.

## 4. D1 limitations solved here (reusable, not demo patches)
| D1 limit | Reusable fix |
|----------|--------------|
| No plaster return / sill tile at reveals | wall layers generate reveal returns (plaster on jambs, head, sill) and an optional sill tile, for every opening |
| Paint above false ceiling counted | finish quantities split at the ceiling level of each zone: "visible" and "above ceiling" (unpainted by default) |
| GI members rectangular | C-profile extrusions (sections, channels, wall angle L-profile) in `ceiling.py`; layout still rule-based and labelled so; spacings from configurable standards |
| Swing symbols in all views | plan-symbol tag hidden in 3D scenes and shown in plan scenes (`Page` tag visibility), set by the drawings module |
| Build Room single-solid walls | Build Room uses RoomSpec presets |
| Wall finish demo-only | RoomSpec `walls[].finish` for every room |
