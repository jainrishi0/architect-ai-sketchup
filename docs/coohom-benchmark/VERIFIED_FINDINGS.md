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
