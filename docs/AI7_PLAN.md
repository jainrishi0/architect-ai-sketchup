# AI7: professional architectural modelling (start-of-stage report, 2026-11-11)

## 1. What exists (verified in code)

**Walls**

- A storey's wall hatch is split into one solid per wall, with RCC corner columns at the junctions (Q2, Q3).
- The project's wall standard: exterior 230, interior 150, plus plaster.
- Layered linings (plaster, paint, panelling) are built per room (`architecture._layers`).
- External render.
- Since AI4: angled and curved bay facets, chamfers.

**Openings**

- Opening families (`openings.py`, Q5): 16 built, 14 with real motion.
  - Doors: flush, panelled, glazed, double, sliding, pivot, bifold.
  - Windows: sliding, casement, fixed, awning, hopper, tilt-and-turn, double-hung, transom and mullion variants.
- Architraves, lintels, sills, chajjas.

**Structure (visual only)**

- Corner columns, the floor slab per storey with the stair well cut, the roof slab, a 900 mm parapet with coping and screed, a 450 mm plinth band.

**Stairs**

- One U dogleg, with RCC waist flights, oak treads, a half landing and balustrades (Q8).
- Drawn between the ground and first floors only (CI-012).

**Ceilings**

- Flat (paint on the soffit), false (gypsum on a GI frame, access hatch), cove (ring, raised centre, LED).
- An island raft where a cove cannot run.
- Cornices, downlights from the lumen method.
- Since AI5: lighting decisions.

**Outdoors (since AI4)**

- Balconies (slab, tile, guard) and terrace guards.

## 2. What is missing

| Area | Missing |
|---|---|
| Ceilings | Slatted and baffle ceilings, exposed beams, layered (two-step), grid and metal ceilings. The tray look is the cove. Reference photos already ask for slats (CI-005). |
| Floors | Patterns (herringbone, chevron, borders); stone inlays. |
| Walls | Typed assemblies by material (brick / AAC / gypsum / glass / timber partitions, cavity, insulated); glass partitions; cladding. |
| Stairs | Straight, L, spiral and curved stairs; a stair per storey pair; validation of headroom and landings against configurable standards. |
| Roofs | Sloped, gable and hip roofs (villas), pergolas, canopies, drainage. |
| Site | Plot boundary, compound wall and gate, paving, ramps and steps, landscape edges. |
| Façade | Stone and brick cladding, screens, louvres, fins. |
| Every object | Level of detail (low / medium / high) is uneven across families. |

## 3. Risks

- **The builder is one large module** (`cad_house.py`, about 2,600 lines). New families go into their own modules (`ceilings.py`, `stairs.py`, `roofs.py`, `site.py`), called from the builder, so it does not grow further.
- **Structure stays visual.** No structural claims are made.

## 4. Milestones

| Milestone | What it delivers |
|---|---|
| AI7-M1 | Ceiling features: slats, baffles, exposed beams, a layered two-step board, each with a finish. A design-spec `ceiling.feature`; reference photos map to it; downlights keep clear and linear lights run along slat panels. |
| AI7-M2 | Floor patterns: herringbone and chevron parquet, and a border band, as geometry with the finish (no image texture needed). |
| AI7-M3 | Glass and timber partitions: an opening between two rooms filled with a framed glass or slatted screen (plan-edit operation "a glass partition between X and Y"). |
| AI7-M4 | Straight and L stairs; one stair per storey pair; validation of riser, going, landing and headroom. |
| AI7-M5 | Sloped roofs: gable and hip over a storey footprint, eaves, gutter line. |
| AI7-M6 | Site: plot boundary from the brief, a compound wall with a gate, a paved approach, steps up to the plinth. |

## 5. Acceptance

For every family:

- several sizes, both unit systems and different room shapes;
- solids, intersections, materials, hierarchy and tags;
- undo, save and reopen;
- a visual review from the front, the side, the top and in perspective;
- regression of the house, standard and flow suites.

## 6. Gap audit after M3 (2026-11-11) and the revised milestone order

The audit read the builder (`cad_house.py`, `openings.py`, `detailing.py`, `architecture.py`, `ceilings.py`, `floors.py`, `partitions.py`) and the improvement register. The owner's priorities come first; items found in the code are added.

| Milestone | Delivers | Found where |
|---|---|---|
| AI7-M3 (done) | Glass, glazed-timber and slatted partitions with hinged, sliding or open doors (`partitions.py`) | AI7 plan |
| AI7-M4 (done) | Floors II: a real chevron pattern (mitred planks, not herringbone), a border band, a marble saddle at every door between two finishes, and herringbone round the stair well (CI-005) | register CI-005; `cad_house` floor finish |
| AI7-M5 (done) | Walls II: a per-wall finish (CI-010), stone and brick cladding as tiles or bricks, a dado rail and a picture rail, and the plain-passage notch into cross walls (CI-014) | register; `detailing.py` has skirting and cornice only |
| AI7-M6 | Stairs: straight and L stairs, one per storey pair (CI-012), checks on riser, going, landing and headroom, and a glass balustrade option | register; `_stair` is a U dogleg only |
| AI7-M7 | Openings II: French doors, a louvred door, a corner window, a pocket door in a stud partition, a ventilator over the bath | `openings.py` refuses pocket doors |
| AI7-M8 | Roofs: gable and hip over a storey footprint, eaves, gutters, a pergola | AI7 plan |
| AI7-M9 | Façade: stone and brick cladding, louvres and fins, and a screen wall | AI7 plan |
| AI7-M10 | Site: a plot boundary, a compound wall with a gate, paving, steps up to the plinth | AI7 plan |
