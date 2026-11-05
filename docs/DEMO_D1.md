# D1 — demo room professional detailing (2026-11-05)

Baseline preserved: `bd6d44c` (demo room as approved: 5000 × 6000 × 3000 mm, 230 mm walls, furniture plan).
Nothing outside the demo room's own generators changed behaviour: rooms built without the new options are identical to
A1, and the F0–F3 furniture is untouched (inspection 224 checks, 0 failed, 1 N/A). Renders: `docs/review/D1/`
(the previous demo renders stay in `docs/review/demo/` for comparison).

## 1. Audit of the existing demo (how each element was generated at bd6d44c)
| Element | Generator | State at bd6d44c |
|---------|-----------|------------------|
| Floor | `architecture.room_operations` box op | one slab, one material (oak) for the whole slab |
| Walls S/E/N/W | `architecture` + `geom.wall` (grid mesh with openings) | single solid per wall, masonry colour on both faces, one thickness for all walls |
| Columns, beams, lintels, chajjas | `architecture` boxes | wall-thickness square columns, beam on each wall |
| Doors / windows | `openings.door` / `openings.window` trees | frame, shutter, hinges, handles; no threshold, no swing symbol, stopper / lock schedule only |
| Partition | `demo.py` single `geom.wall` solid, 3400 mm, open 1140 mm gap | one gypsum solid, no door |
| False ceiling | `demo.py` one 12.5 mm box over the whole interior | flat, no framing, no fittings |
| Roof slab | `demo.py` box | as visual RCC |
| Furniture | `interior._Kit` (F0–F3 generators) placed by `demo._furniture` | 7 items with clearance / opening checks |
| Skirting, cornice, lighting, electrical | — | none |
| Tests | `test_architecture.DemoRoomTest`, SketchUp `demo_room` / undo / refuse-refurnish | element presence, solids, furniture templates |

## 2. What D1 adds
**Walls.**
- **Thickness:** set per wall (`walls_mm`). Layouts use the true interior origin, and an engine test covers 300 / 230 / 230 / 150 mm walls.
- **Layer stack** (`wall_finish`) inside the nominal thickness, so room size and furniture positions do not change:

  | Layer | Thickness | Material |
  |-------|-----------|----------|
  | Outside finish layer (stone / tiles) | as specified | its own |
  | Outside plaster | 15 mm | plaster |
  | Masonry core | the remainder | brick / AAC |
  | Inside plaster | 12 mm | plaster |
  | Inside finish layer | as specified | its own |

- **Openings:** every layer is cut by the same openings. Plaster runs over the lintel and the beam (they shrink to the core thickness).
- **Paint and wallpaper** are the material of the plaster's exposed face only, so the plaster and the paint keep independent materials.
- **Demo build-ups:**
  - Brick 203 mm core with warm-white paint inside and exterior cream paint outside.
  - The west wall has 25 mm sandstone cladding outside (178 mm core).
  - The AAC north wall has the same build-up as the brick walls.
  - Tiles are supported and covered by an engine test, but not used in the bedroom.

**Partition.**
- Build-up: 12.5 mm gypsum board, a 75 mm stud zone (studs not modelled individually) and another 12.5 mm board.
- Finishes: wallpaper on the bedroom face, paint on the dressing face.
- It now runs the full width, with door **D2** (flush, 800 × 2100, opening into the dressing area) in the former walk-through gap.
- Type, width, height, offset and swing are configurable; `door: null` leaves a plain gap.
- Furniture positions are unchanged, and a test compares them with the baseline.

**Doors (D1, D2).**
- Hardware added:
  - stone threshold between the jambs (the shutter clears it by 2 mm);
  - floor door stopper at about 100° of swing;
  - tower bolt;
  - lever handles and 3 hinges, as before.
- **Swing arc:** drawn as edges on the tag "AI Plan Symbols" (plan symbol, not a solid). Swing in or out is configurable.
- The lock body stays schedule-only, because it is concealed in the shutter.

**Windows.**
- **W1:** now a 3-track aluminium sliding window with an insect-mesh sash (`mesh: true`).
- **Unchanged:** all types and sizes.
- **New schedule lines:**
  - EPDM glazing gasket and wool-pile seals, calculated from the pane and stile lengths, not modelled;
  - rollers, schedule only.
- **Configurable materials:** frame, glass, sill and mesh.

**Interior trim.**
- **Skirting:** 100 × 12 mm, profiles flat / bevel / rounded.
- **Cornice:** 60 mm, profiles cove / step.
- **Where they run:** every wall and partition face, with corner rules so that no two profiles overlap.
- **Where skirting stops:** at door openings, and behind floor-standing furniture backed onto the wall. The furniture is never moved for it.

**False ceilings.**
- **Designs:** flat, cove or tray, set per zone.
- **Bedroom: cove ceiling.**
  - 600 mm drop band at 2700 (the baseline height is kept).
  - Upturned lip, with a cove LED strip in the pocket between the lip and a riser.
  - Raised centre panel at 2850.
  - Downlights through 76 mm cut-outs.
- **Dressing area: flat at 2700.** Two adjustable spotlights and a light pocket holding a profile light.
- **Roof slab:** unchanged.
- **GI suspension framing** (`detail: "construction"`, the demo default):
  - wall angles;
  - ceiling sections at 450 mm;
  - intermediate channels at 1200 mm;
  - 6 mm hangers to the slab soffit.
- Every framing member is cut 10 mm clear of fittings, junction boxes, the cove and the raised panel.
- `detail: "finish"` leaves the framing out and lists it as an **estimate** instead.

**Lighting.** All geometry only; each fitting is an editable component:

| Fitting | Count / where |
|---------|---------------|
| Downlights | 10 |
| Spotlights | 2 |
| Cove LED strip | 1 (driver schedule-only) |
| Profile light | 1 |
| Pendant | 1, over the armchair |
| Wall lights | 2 |
| Bedside table lamps | 2 |

- Each emitter face has the material "LED Emitter (assign light in renderer)". **No renderer light objects are created and no illumination is claimed.**
- Wattage and colour temperature are "to be specified".

**Electrical.**
- **Modular plates (7):**
  - entrance switchboard on the latch side of D1;
  - bedside switchboards with sockets on both sides;
  - dressing switchboard on the latch side of D2;
  - TV point above the TV unit;
  - AC point;
  - a dressing socket.
- **Junction boxes:** 15 on the slab soffit above the ceiling fittings.
- Wiring, conduits, circuits and the DB are **schedule only**, as "not designed".

**Materials.**
- **Set independently:**
  - each wall's inside finish, outside finish and plaster;
  - flooring (the top-face material of the slab; the slab stays concrete);
  - skirting, cornice and ceiling;
  - door frame, door shutter, door hardware and threshold;
  - window frame, glass, sill and mesh;
  - furniture materials per item (`furniture: {"bed": {"material_frame": "teak"}}`).
- **Library:** grows to 49 finishes (plaster, paints, wallpaper, wall tile, sandstone, GI steel, light fitting, emitter, switch plate, lampshade, insect mesh).

**BOQ and schedules.**
- **Stated quantities:** parts can carry a quantity `{value, unit, basis}`.
- **BOQ tab and CSV:** these now have Quantity and Basis columns, in project units (m² / m or ft² / ft).
- **Demo `schedule` bases:**
  - **modelled**: skirting and cornice lengths, framing lengths, fitting counts;
  - **calculated**: plaster, paint, wallpaper, stone, board and flooring areas (net of openings; reveals not included);
  - **estimate**: framing at the finish detail level;
  - **schedule only**: wiring and circuits.
- No manufacturing or structural specification is invented. Fittings are "to be specified", and the RCC stays "visual, not structural".

## 3. Verification (actual results)
| Run | Result |
|-----|--------|
| Engine unit tests | **51/51** |
| Engine: integrated demo, both detail levels | no warnings; all 526 meshes closed and outward; no interpenetration between any two parts from different components (exact point-in-mesh test). The checker reports a clash when the bed is moved 200 mm into the partition, so a clean result is meaningful |
| Engine: furniture positions | identical to bd6d44c for all 7 items |
| Engine: wall layers | per-wall thickness 300 / 150 mm keeps the nominal faces; the door opening sits at the same place in every layer; tile layer present; no clashes; the bedroom layout adapts to the per-wall interior |
| SketchUp self-test | **69/69**. `demo_room`: every part group and all 404 tree parts are SketchUp solids, every part has a material, 2 door swings drawn, 3 framing groups, 19 lighting and 22 electrical components. `demo_finishes`: plaster group = cement plaster with a painted face; floor = concrete with an oak top face; partition bedroom face = wallpaper; west cladding = sandstone. BOQ rows carry the quantity and basis. One undo removes the whole room; re-furnishing is refused |
| SketchUp review run | **25/25**; 16 demo renders: exterior SE / NW, interior, plan with door swings, reflected ceiling plan, GI framing, wall build-ups at the W1 and D1 reveals, D1 / D2 / W1 / W2 / W3 close-ups, bedside, cove detail, eye level |
| Furniture inspection | 224 checks, 0 failed, 1 N/A (unchanged) |

## 4. Limits and open points (honest)
- **Reveals:** layers are cut flush at openings, so a reveal shows the core between the plasters. There is no plaster return on reveals, and no sill tile.
- **Paint areas:** they count the full wall height to the slab, including the part above the false ceiling that is usually left unpainted.
- **Framing:** rule-based rectangular members, not C-profiles or an engineered suspension layout. Hangers come out at about 1 per 1.7 m².
- **Door swing arcs:** visible in every view; the "AI Plan Symbols" tag can be hidden in 3D scenes.
- **Reflected ceiling plan:** rendered from below. South is at the top of the image (not mirrored).
- **Lighting:** no photometric data and no renderer lights; illumination has not been tested in any renderer.
- **Electrical:** plates and junction boxes only. No circuits, wiring routes, earthing or load calculation.
- **Wall finishes:** only the demo uses them. Ordinary "Build room" rooms stay A1 (single-solid walls), unchanged.
- **Ceiling heights:** the 2700 mm level is kept; the 2850 mm raised cove panel is new.
