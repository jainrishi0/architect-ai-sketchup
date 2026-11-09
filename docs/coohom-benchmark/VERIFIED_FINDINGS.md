# Verified findings (read from the documentation pages, 2026-11-09)

## Floor-plan import data model (`/floorplan/import/for/partner`)

Units are **metres**. +Y points to the top of the screen, and the plan faces north.

| Object | Fields |
|--------|--------|
| **Plan** | `name`, `communityName`, `city`, `province`, `height` (default 2.8), `rooms`, `walls`, `holes`, `pillars`, `flues`, `beams` |
| **Room** | `name`, `roomTypeId`, `position`. The position is any point inside the room; rooms are constructed automatically from the walls, pillars and holes |
| **Wall** | `start`, `end`, `type` (`LINE`, `ARC`, `QUADRATIC_BEZIER_C...`), `bulge` (arcs), `control` (Bézier), `height`, `thickness` (default 0.12) |
| **Hole** | `start`, `end`, `openSide` (`LEFT` / `RIGHT`), `height`, `groundClearance`, `type` (`DOOR`, `DOUBLE_DOOR`, `SLIDE_DOOR`, `WINDOW`, `BAY_WINDOW`, `FRENCH_WIN...`) |
| **Pillar** | `polygon` |
| **Flue** | `id`, `polygon` |
| **Beam** | `start`, `end`, `height`, `thickness` |
| **Point** | `x`, `y` |

Room types (`roomTypeId`):

| Id | Type | Id | Type | Id | Type |
|----|------|----|------|----|------|
| 1 | living room | 9 | multifunctional room | 18 | storage room |
| 2 | corridor | 10 | second bedroom | 19 | walk-in closet |
| 3 | dining room | 11 | guest bedroom | 20 | outdoor |
| 4 | bedroom | 12 | elderly room | 21 | lounge |
| 5 | children room | 13 | balcony | 22 | guest dining room |
| 6 | study | 14 | entrance | 23 | terrace |
| 7 | kitchen | 16 | entrance hall | | |
| 8 | bathroom | 17 | custom | | |

## Construction drawings (`/design/{designId}/cd`)

Generation is **asynchronous**: the response gives `timeRemaining` (minutes) and `queueSize`. The obtain call returns the ids of the successful and the failed drawings, with links to them.

Drawing types:

| Id | Drawing | Id | Drawing |
|----|---------|----|---------|
| 1 | Wall layout plan | 10 | Elevation |
| 2 | Layout plan | 11 | Colored layout plan |
| 3 | Ceiling plan | 12 | Colored elevation key plan |
| 4 | Ceiling dimension | 13 | Colored elevation |
| 5 | Lighting dimension | 14 | Cabinet plan |
| 6 | Switch circuit plan | 15 | Cabinet elevation |
| 7 | Power circuit plan | 16 | Wardrobe plan |
| 8 | Terrace layout plan | 20 | CAD floor plan |
| 9 | Elevation key plan | | |

## Bill of Materials

The BOM is a workflow: initialisation gives a listing id, then state, then synchronisation. Details are split into **furniture** and **finishes**, plus a total.

## How ARCHITECT AI uses this schema (`engine/architect_engine/coohom_plan.py`)

- **Export** (Floor plan tab, "Save Coohom floor plan"): each wall solid becomes a centreline wall. A solid that is not
  one strip gives one wall per pair of parallel faces, run on through its junctions. Any part of the hatch the walls
  cannot express is written as a pillar polygon, so no wall area is lost. Doors and windows become holes on a wall
  across the gap. Open passages have no Coohom hole type: they go in our own `passages` list, outside the plan bodies.
- **Build from a plan** (Floor plan tab, "Build house from Coohom plan"): the walls and pillars become the wall hatch.
  The holes are passed to the build as its openings, not re-detected from the geometry. Room types go in at the
  room positions. The plan has no stairs or furniture, so none are built. Curved walls are listed, not built.
- **`openSide`**: the documentation names it as the open direction (LEFT / RIGHT, default LEFT) but does not define
  the reference. We use: the leaf swings to the left of start -> end for LEFT. It holds one bit, so the door's hinge
  side (handing) is not carried: the build chooses it.
- **Round trip on the owner's house:**

  | | Original | Rebuilt |
  |---|---|---|
  | Walls | 57 + 1 | 55 + 1 |
  | Doors | 16 | 16 |
  | Windows | 15 | 15 |
  | Rooms | 22 | 21 |

  Every large room keeps its area and type. The differences are small passage zones inside thick walls.
