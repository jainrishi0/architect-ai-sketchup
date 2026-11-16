# A to Z curriculum: architecture, interiors, services, drawings

Written 2026-11-09. An honest map of what a professional architect, interior designer and services engineer must know, set against what this project knows today.

**Status key**
- **Encoded:** rules are in `standards.json`, used by the generator or the checks, and tested.
- **Partial:** some rules are encoded; important parts are missing.
- **None:** nothing is encoded.

"Learning" a topic means five steps:
1. Read professional sources and cite them.
2. Encode the rules with a confidence level.
3. Make the generator and the checks use them.
4. Test them.
5. Plot the result through AutoCAD and review it critically.

Reading alone does not count.

## A. Architecture

| # | Topic | What a professional knows | Status | Missing |
|---|---|---|---|---|
| A1 | Site and bye-laws | FAR/FSI, ground coverage, setbacks by plot size and road width, height limits, parking, open space; these vary by city | Partial: setbacks only, fixed values | FAR/coverage checks; city-specific bye-law tables (Delhi, Mumbai, Bengaluru…); parking |
| A2 | Zoning and space planning | Zones, intimacy gradient, adjacency, typologies, circulation share | Encoded (houses); Partial (offices, hotels) | Office and hotel plan generation; courtyard, L and U plans; open plan |
| A3 | Room standards | Minimum areas and widths (NBC Part 3), good-practice sizes, proportions | Encoded (NBC minimums, bath modules) | Good-practice size tables for every room type; furniture-driven sizing |
| A4 | Structure | Column grid (3–6 m RCC spans), beam depth ≈ span/12, slab by span, column sizes by storeys, columns aligned across floors, no column in a door or the middle of a room | **Partial (2026-11-09):** columns at main-wall junctions, extra columns on long walls, beams over the walls, spans of 6 m or less, slab and column sizes by thumb rule, framing plan sheet, grid from the column lines | Column alignment across floors (multi-storey); footings; structural sections; real design to IS 456 |
| A5 | Stairs | Riser ≤ 190 mm, tread ≥ 250 mm, 2R+T ≈ 600–640, headroom 2.1 m, landing ≥ stair width, handrail 900 mm | Partial: stair detail sheet | Dog-leg, U and L stairs fitted to the plan; headroom check through the slab |
| A6 | Envelope | Wall build-ups (230 brick, 200 AAC), lintels, chajjas, DPC, roof waterproofing and slope, parapets, expansion joints | None | Wall section detail; roof drainage plan; lintel and chajja schedule |
| A7 | Daylight and ventilation | Window ≥ 1/10 floor (NBC), cross-ventilation, room depth ≤ 2.5 × window head height, shafts and ducts for internal baths | Partial: window ratio | Cross-ventilation check; internal-bath duct; daylight depth rule |
| A8 | Climate-responsive design | Orientation, shading by facade (overhang = window height × tan), hot-dry versus warm-humid strategies | None | Shading rules by orientation; climate-zone profile |
| A9 | Fire and life safety | Travel distance, exits, stair width, compartments (NBC Part 4) | Partial: residential checks | Occupancy-based rules for offices and hotels; refuge areas; fire tender access |
| A10 | Accessibility | Harmonised Guidelines 2021: ramps, door widths, accessible toilet, turning circle | Partial | Accessible-unit generation; lift requirements |
| A11 | Vertical transport | Lift count by occupancy, lift lobby, machine room or MRL, shaft sizes | None | Lift core sizing |

## B. Drawings and CAD

| # | Topic | Status | Missing |
|---|---|---|---|
| B1 | Layers, line weights, colours (NCS-style) | Encoded | Office-specific CTB/STB plot styles |
| B2 | Plans, sections, elevations, site plan | Partial | Sections cut through stairs and baths with real slab and beam depths; elevations with materials |
| B3 | Dimensioning (chains, overall, grid, openings) | Encoded (native DIMLINEAR) | Dimensions on a structural grid; levels in section |
| B4 | Native objects: blocks, attributes, hatches | Encoded | Dynamic blocks; a furniture block library with attributes for the BOQ |
| B5 | Details: door and window, wall section, toilet, kitchen, stair, ceiling | Partial | Door and window details; wall section; skirting; threshold; waterproofing |
| B6 | Schedules: door, window, finish, fixture, electrical | Partial | Finish schedule per room and surface; ironmongery |
| B7 | Sheet sets, numbering, title block, revision clouds and table | Partial | Revision workflow; issue register; transmittal |
| B8 | BIM/IFC | Partial (spaces, walls, quantities) | Doors, windows and furniture in IFC; MEP elements |
| B9 | Annotation quality: no clashes, readable at scale | Partial | Label collision avoidance in small rooms (known open issue) |

## C. Interior design

| # | Topic | Status | Missing |
|---|---|---|---|
| C1 | Anthropometrics and ergonomics (clearances, reach, heights) | Partial | Full clearance table per furniture item; circulation paths through rooms |
| C2 | Furniture layout per room (living, bedroom, dining, study, kids) | Partial: searched placement | Layout patterns per room type (conversation zone, TV wall distance 1.5–2.5 × screen diagonal) |
| C3 | Kitchen (work triangle, modular 600 grid, heights 850–900, chimney, appliances) | Encoded | Tall units, corner solutions, appliance garage |
| C4 | Wardrobes and joinery (modules, hardware, shutters, cutting list) | Encoded | Hardware schedule; laminate/veneer edge rules |
| C5 | Materials and finishes (tiles, stone, wood, laminate, paint, wallpaper; specs and wastage) | Partial | Finish selection rules by room and use; wastage %; laying patterns |
| C6 | Lighting design (ambient, task, accent; lux, CCT, CRI, UGR; circuits and scenes) | Partial: lumen method | Layered lighting plan; CCT by room; dimming circuits |
| C7 | False ceiling (gypsum and grid systems, coves, levels, services coordination) | Encoded (framing) | Cove details; ceiling against AC and lights; access panels |
| C8 | Colour and style (Modern Indian, Japandi, contemporary, classic) | None | A style rule set: palette, materials, forms |
| C9 | Acoustics (STC of walls, home theatre, office privacy) | None | Partition ratings; reverberation targets |
| C10 | Soft furnishings, art, rugs, curtains (sizes and placement) | None | Rug and curtain sizing rules |
| C11 | BOQ, costing, specifications | Partial: quantities | Rate database by city; specification clauses |

## D. Services (MEP)

| # | Topic | Status | Missing |
|---|---|---|---|
| D1 | Water supply (overhead tank, pipe sizing by fixture units, hot water) | Partial | Fixture-unit pipe sizing; tank sizing (135 lpcd, NBC Part 9); geyser points |
| D2 | Drainage (soil and waste stacks, traps, gully, slopes 1:40–1:60, inspection chambers, vent) | **Partial (2026-11-09):** one stack per bath cluster on its outer wall; 600 × 450 ducts for internal baths; 2 m reach check | External drainage layout with chambers; OTS courts carved into multi-storey plans |
| D3 | Electrical (points per room, circuits, DB schedule, MCB/RCCB, load and diversity, earthing, voltage drop) | Encoded | Diversity factors; earthing layout; backup/inverter circuits |
| D4 | HVAC (heat load, split/VRF/ducted, outdoor unit placement, condensate drain, fresh air) | **Partial (2026-11-09):** heat load; outdoor-unit ledges on each room's own outer wall, beside the window | Condensate routing to rainwater pipes; ducted ceiling coordination |
| D5 | Fire services (detection, sprinklers, hydrants, extinguishers) | Partial | Sprinkler layout for commercial |
| D6 | Low voltage (data, TV, CCTV, intercom, Wi-Fi coverage, home automation) | None | LV point layout and schedule |
| D7 | Renewables and sustainability (solar PV and water heating, rainwater harvesting, STP, GRIHA/IGBC points) | None | RWH pit sizing; rooftop solar sizing |
| D8 | Services coordination (clash avoidance: beams versus ducts, ceiling void, shafts stacked) | None | Coordination check across disciplines |

## E. Other building types

| # | Topic | Status |
|---|---|---|
| E1 | Offices (workstations, cabins, meeting rooms, core, pantry, densities) | **Partial (2026-11-09):** open-plan office generated from 'office for N people': reception, meeting rooms and director in front; 4-seat clusters (1500 × 750 desks, 1200 aisles) in the middle; cabins, toilets, pantry, server and store at the back; free-standing columns in the hall; second and third exits; checks for area per person, meeting area per seat and WC count |
| E2 | Hospitality (key count, guestroom module, FOH and BOH, linen) | **Partial (2026-11-09):** typical guestroom floor generated from 'hotel floor with N rooms': double-loaded corridor, bath and entry at the corridor, lift core with housekeeping and linen, stairs every 44 m or less; checks for room size by class, corridor width, net-to-gross and two or more stairs. Lobby, restaurant and back-of-house floors are not generated |
| E3 | Retail, restaurants, clinics, schools | **Restaurants partial (2026-11-09):** 'N seat restaurant' / 'cafe': entry and guest toilets in front, dining hall with a 4-top grid, kitchen with a pass behind, stores, cold room and staff room at the back with a service entrance; checks for area per seat, kitchen share, kitchen beside the hall and toilets apart. Retail, clinics and schools: none |

## F. Practice

| # | Topic | Status |
|---|---|---|
| F1 | Construction sequence and tolerances | None |
| F2 | Tender package: drawings, BOQ, specifications, conditions | Partial |
| F3 | Site coordination: RFIs, revisions, as-built drawings | None |

## Order of work

I chose this order because each topic fixes something visible on the plans you have already seen, or unlocks later topics:

1. **A4 Structure:** done in a first version. See [PLAN_REFERENCE_DATA.md](../knowledge/PLAN_REFERENCE_DATA.md) for the sources.
2. **D2 + A7 Drainage, shafts and ventilation:** stacks, ducts and AC ledges done in a first version. OTS courts in multi-storey plans are still to do.
3. **B5 + A6 Details:** wall section, door and window details.
4. **C2 + C1 Furniture layout patterns** per room, with clearances.
5. **A1 Bye-laws** for the major cities.
6. **C6 + C8 Layered lighting and styles.**
7. **E1 Office, E3 restaurant and E2 hotel-floor plans:** first versions done. Lobby and back-of-house floors, retail, clinics and schools are next.
8. **D6–D8 Low voltage, renewables, coordination.**

Every topic ends with a commit, an AutoCAD plot review, and an update to this table.
