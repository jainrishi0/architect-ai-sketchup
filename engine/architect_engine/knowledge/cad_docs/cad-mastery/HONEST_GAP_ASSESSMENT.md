# Honest gap assessment (2026-11-09)

This is a frank comparison of what the generator and I actually do against what a senior architect, interior architect and CAD specialist would produce. "Verified" means tested and plotted through AutoCAD. Everything else is a gap, however confident it may sound elsewhere.

## Where the work is weakest

### 1. Planning logic (the most serious gap)

| Topic | Professional expectation | What I do today | Gap |
|---|---|---|---|
| Zoning | Four zones: public, semi-private, private **and service** (kitchen, utility, store, staff, service entry). The kitchen bridges service and social space; service circulation runs parallel to, never through, public or private space. | Three zones; the kitchen is filed as semi-private; no service zone, no service entry. | Fixed in this round (see below), but only as rules and checks: the generator still cannot draw a separate service entry. |
| Plan typology | Many typologies: courtyard, split-bedroom, L-, U- and T-shaped plans, open plan, double-height spaces, staggered levels. | **Improved 2026-11-09:** four typologies are generated and scored for every brief: corridor, service strip, split bedroom, and spine (living | dining hub | kitchen and service at the front; a spine corridor to bedrooms that span to the outer wall, with back-to-back baths). | Still rectangular footprints and rooms only; no courtyard, L or U plans, no open plan; deep plots too narrow for a two-sided spine still fall back to the corridor plan (a one-sided spine is the next step). |
| Circulation | Circulation kept to roughly 10–15 % of the floor in a compact home; corridors short; no dead space. | A full-width corridor in every plan, often 10–14 % of the floor; never questioned until now. | Now measured and reported; not yet designed out. |
| Functional adjacency | Kitchen beside dining **and** utility; wet rooms clustered round one stack; master bath attached; guest toilet near the living room; puja, store and shoe rack placement. | Kitchen beside dining and utility; service rooms in the day band with the kitchen. **Fixed 2026-11-09:** baths follow a count rule and standard modules (below). | Baths are rectangles at module size, but the fixtures inside them are still placed by search, not drawn from a fixture-layout library per module. |
| Daylight and ventilation | Cross-ventilation (openings on two faces), a window in every habitable room and kitchen, shafts or ventilators for internal toilets. | Window ratio checked; cross-ventilation not checked; internal baths can end up windowless. | Open. |
| Structure | A column and beam grid or load-bearing walls on a coherent grid; spans checked; walls stacked between floors. | No structure at all. Walls are drawn from room edges. Upper-floor walls do not line up with the floor below. | Large. Grid lines are added in this round as an annotation, not as a structural system. |

### 2. Drawing content

| Item | Professional sheet | Mine |
|---|---|---|
| Grid lines with bubbles and grid dimensions | Always on plans and sections | **Added in this round** (derived from wall centre lines) |
| Room tag: name, **number**, area | Standard | Name and area only (numbers added in this round) |
| Floor level marks (FFL, wet room −12) | Standard | **Added in this round** |
| Interior elevation markers cross-referenced to sheet numbers | Standard | **Added in this round** |
| Section markers cross-referenced to sheet numbers | Standard | Letters only (sheet reference added in this round) |
| Scale bar, drawn / checked / approved, revision table | Standard | Status and revision only (scale bar and drawn/checked added in this round; a revision table is still open) |
| Real CAD entities: blocks with attributes, DIMENSION objects, HATCH, polylines, layers with line weights | Standard | **Improved 2026-11-09:** DWGs carry native DIMLINEAR dimensions (own dimension style, measured by AutoCAD), ANSI31 HATCH objects and attribute blocks for room tags, room numbers and grid bubbles; verified per sheet. Still plain lines: walls (no LWPOLYLINE), doors, windows, furniture and fixtures (no blocks), and no line-weight layer template. | Medium |
| Wall types (230 brick, 115 brick, block), plaster lines, material hatches by type | Standard | One wall type, one hatch | Open |
| Door and window details (frame sections, sills, lintels, chajja) | Standard | One generic wall-and-window section | Open |
| Kitchen sections with services, wardrobe internal elevations with dimensions | Standard | Shop drawings at 1:20 with partial dimensions | Partial |
| Coves, profiles, ceiling level changes, access panels | Standard in interior sets | Plain ceilings only | Open |
| Electrical: switchboards with heights, conduit routing, DB schedule per floor | Standard | Points and circuits; no switch positions or heights | Open |
| Plumbing: hot water, isometrics with fittings, inspection chambers, rainwater | Standard | Cold water and drainage schematic | Partial |
| Coordination (MEP clashes against beams, ceiling and furniture) | Standard on any real project | None | Open |

### 3. Knowledge sources

- **NBC 2016 and IS codes:** every value comes from secondary summaries. I have not read the official text, because it is sold by BIS. Every rule says so.
- **Styles, materials and aesthetics** (Japandi, Art Deco, Modern Indian, and so on): no working knowledge encoded. My renders and finishes are generic.
- **YQArch:** inventoried and tested. It is a manual drafting tool; I cannot drive most of its commands.
- **3D:** IFC boxes only; no furniture or detail in 3D from this pipeline.

## What was fixed in this round

1. **Service zone** added to the zoning rules. The kitchen, utility, store and laundry are service rooms. New checks:
   - service rooms must not be reached through a private room;
   - the kitchen must adjoin the utility when there is one;
   - wet rooms must cluster round one plumbing stack (no wet room more than 6 m from the stack).
2. **Circulation ratio** is measured on every plan (corridor area ÷ carpet area) and flagged above 15 %.
3. **Floor plan content:** grid lines with bubbles and grid dimensions, room numbers, floor level marks, interior elevation markers and section markers cross-referenced to sheet numbers, a scale bar, and drawn/checked/approved fields.

4. **Bathroom fixtures:** the shower used to be placed without looking at the WC and basin and could overlap them; it now takes the first corner clear of both (plus 600 mm in front of each) and of the door swing, and the floor trap sits in the shower zone. A test checks every bath in every sample.
5. **Layout scoring:** privacy rules keep a heavy weight; efficiency rules (wet clustering, circulation, essential adjacency) weigh less than Vastu, so a Vastu brief can trade them, and the trade is reported.

Still visible on the plots after this round: labels crowd each other in small rooms (bath tags, level marks and elevation markers overlap), and grid lines are drawn for every wall line rather than a deliberate structural grid.

## Bathrooms (fixed 2026-11-09)

Before: baths came out of the treemap at whatever size was left (1450 x 3100, 1950 x 3550, 1150 x 1700), the master bedroom often had no attached bath, and common baths opened from bedrooms.

Now (`standards.json` → `bathrooms`, sources listed there):

- **Count rule:** 1 BHK one bath; 2 BHK master attached + common; 3 BHK master + one attached + common; 4 BHK and up every bedroom attached + a powder room near the entrance. A brief with fewer baths than bedrooms gets the master's attached and the rest common.
- **Modules (width x depth, mm):** powder 1200 x 1500, common 1500 x 2400, attached 1800 x 2400, master 2100 x 3000; ratio at most 1.8.
- **Placement:** every typology lays the private band out as suites. Where the band is long, attached baths sit at the outer wall between bedrooms, back to back for two neighbouring bedrooms, with a dressing room filling the row. Where the band is deep and the corridor short (apartments), the bath and an entry/dressing lobby sit in front of the bedroom at the corridor, and neighbouring suites are mirrored so baths share a wall. Common baths open from the corridor or hall, never from a room; the powder room sits off the hall with a linen store behind it.
- **Doors:** an attached bath opens only from its own bedroom; a dressing room from its bedroom (or from the corridor when it is the bedroom's entry lobby); service rooms never through a private room.
- **Checks** (`check_bathrooms`, scored in layout): master attached, every bedroom attached at 4+, a common toilet off circulation, short side and ratio.

Still open: the treemap remains as a scored fallback (`corridor-treemap`), and on plots too small for the programme (for example a 3 BHK on a 30 x 50 ft plot) it wins and produces undersized rooms and odd baths; the warnings say so, and the right answer there is a second storey, which the generator does not yet suggest by itself. Internal baths have no ventilation shaft drawn. Seen on the AutoCAD plot of the 3 BHK on 40 x 60 ft (35/35 DWGs verified): the dressing lobbies are drawn empty (no wardrobe placed in them yet), and room labels still overlap in the small suite rooms.

## Layers (fixed 2026-11-09)

Every layer now comes from one office layer standard (`standards.json` → `layers`): NCS-style name, purpose, colour and ISO line weight. Walls, furniture, fixtures, flooring, ceiling, plumbing, electrical, HVAC and fire each have their own layers, with labels on matching `-IDEN` layers. Door and window tags and level marks have their own layers. Line weights are applied to the DWG during export, so walls plot heavier than furniture. A check fails any unknown layer or any text on a geometry layer.

## How I will keep closing gaps

For each gap: research the professional source, encode the rule with its source and confidence, draw it, test it, plot it through AutoCAD, and look at the plot critically before calling it done. The phase tracker in [README.md](README.md) records the status.
