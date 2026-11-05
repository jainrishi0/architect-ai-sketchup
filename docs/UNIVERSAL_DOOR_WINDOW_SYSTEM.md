# Universal door and window system (design, not implemented)

## 1. Current state (38e57aa)
| | Implemented | Partial | Missing |
|---|-------------|---------|---------|
| Doors | flush hinged (frame, shutter, 3 hinges, levers, threshold, stopper, tower bolt, swing symbol, in / out) | lock body schedule-only; no architrave; lever is a box | double, French, sliding, pocket, folding / bi-fold, pivot, barn, louvered, concealed, main entrance, fire / acoustic, automatic, panelled / glazed shutters |
| Windows | 2/3-track sliding (mesh optional), double casement, fixed | sections are rectangular bars; rollers / stays schedule-only | tilt-and-turn, awning, hopper, pivot, folding / bi-fold, louvered / jalousie, single / double-hung, bay, bow, corner, skylight / roof, clerestory (sill-height variant only), curtain wall |
| Both | stone sill, lintel, chajja, layers cut through, modelled vs schedule-only hardware | | operation (none moves), reveal finishing, profiles |

## 2. Architecture: a system, not 40 generators
An opening is composed from five interchangeable parts:

| Part | Choices |
|------|---------|
| Frame system | timber 60 × 100, aluminium series, uPVC chamber profile, steel section. Each is a 2D profile extruded along the frame path (rectangular, arched, circular, polygonal) |
| Leaf layout | count, widths, mullions, transoms, fixed vs operable per leaf |
| Mechanism per leaf | hinged, sliding, tilt-turn, awning, hopper, pivot, fold-pair, louvre blade set, vertical slide. Each mechanism provides geometry rules (track, hinge, stay) **and** its motion definition (INTERACTIVE_COMPONENT_ENGINE.md) |
| Infill | glass (single or IGU with spacer), mesh, panel, louvres |
| Hardware set | per mechanism: hinges, rollers, stays, locks, handles, closers. Each item is marked modelled or schedule-only, as today |

**Types are presets of these parts:**
- French door = 2 hinged glazed leaves, no mullion.
- Bay window = 3 window units on a polygonal plan with a projecting sill and roof.
- Curtain wall = a mullion / transom grid of fixed and operable infills.

New types are mostly data, so they stay testable.

## 3. Geometry quality (fixes V5 / V8)
- **Profile extrusion:** a 2D section library per frame system (rebates, beads, gasket grooves) via `g.extrude` along the path. Mitred corners use exact miter cuts, kept closed solids.
- **Glass:**
  - modelled thickness;
  - IGU option (2 panes + spacer);
  - separate glass material, so a renderer can treat it as glass.
- **Door shutters:** flush, panelled (stile / rail / panel construction with profiles), glazed, louvered.
- **Hardware:** architraves, hinge knuckles, real lever profiles.
- **Reveals:** plaster returns and sill tiles from the wall engine.

## 4. Validation
Per type:
- closed solids;
- no clashes, closed and at every motion state;
- leaves inside frame clearances (e.g. 3 mm);
- the frame inside the structural opening;
- sizes exactly as specified;
- the hardware count equals the schedule;
- opening alignment with every wall layer (already tested for flush / sliding).

Visual review per type before it is called professional.
