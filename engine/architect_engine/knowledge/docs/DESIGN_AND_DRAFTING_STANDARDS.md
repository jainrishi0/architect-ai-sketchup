# Design and drafting standards: what the generator knows and checks

`docs/architectural-design-reference.md` is the narrative guide: wall
assemblies, glazing, ergonomics method, and how coordinated views are made.
This document covers the **machine-readable** part:

- **Data:** `src/archcad/data/standards.json`
- **Checker:** `src/archcad/design_check.py`

Every run writes `design-check.json` and a `design_check` summary in the
manifest. The layout generator also scores candidate plans against the same
rules.

All checks are **advisory**. Each value records its source and a confidence
level. "secondary" means several published summaries agree, but the official
code text was not read here. Before approval drawings, confirm values against
the adopted code edition and local bye-laws.

## Encoded rules

### India, NBC 2016 Part 3: residential minimums (profile `IN-NBC-2016`)

| Rule | Value | Confidence |
|---|---|---|
| First (largest) habitable room | ≥ 9.5 m², width ≥ 2.4 m | high |
| Other habitable rooms (living, dining, bedroom) | ≥ 7.5 m², width ≥ 2.4 m | high |
| Kitchen | ≥ 5.0 m², width ≥ 1.8 m | medium: one source gives 3.3 m²; the stricter majority value is used |
| Bathroom | ≥ 1.8 m², width ≥ 1.2 m | medium |
| WC | ≥ 1.1 m², width ≥ 0.9 m | medium |
| Combined bath + WC | ≥ 2.8 m², width ≥ 1.2 m | medium (data only; not yet checked) |
| Habitable floor-to-ceiling height | ≥ 2750 mm | high |
| Bath / WC height | ≥ 2100 mm | low: sources give 2100, 2200 or 2400 |
| Daylight: habitable window area / floor area | ≥ 1/10 | medium: state rules may require 1/8; climate guidance ranges 1/6 to 1/12 |
| Stairs | riser ≤ 190 mm, tread ≥ 250 mm, width ≥ 900 mm (house) or ≥ 1250 mm (apartments) | medium (data only; no stairs in the model yet) |

### Drafting (applied to every generated sheet)

| Rule | Value | Source |
|---|---|---|
| Line widths | 0.13, 0.18, 0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0 mm. Construction drawings use narrow, wide and extra-wide in ratio 1:2:4. | ISO 128-23 / ISO 128-24 |
| Lettering heights | 1.8, 2.5, 3.5, 5, 7, 10, 14, 20 mm. **No plotted text below 1.8 mm** (enforced in `Sheet.text`). | ISO 3098-1 |
| Scales | ISO 5455 preferred scales: 1:1, 2, 5, 10, 20, 50, 100, 200, 500, 1000. 1:75, 1:125 and 1:250 are allowed as common practice. | ISO 5455 |
| Layer names | Discipline-Major-Minor-Status, for example `A-WALL-FULL-N`. Disciplines A, I, S, M, E, P, F, C, L, G. Status N, E, D, F, T, X. | US National CAD Standard / AIA guidelines |

### Ergonomics and interiors (data for planning tools)

| Rule | Value | Source |
|---|---|---|
| Kitchen work triangle | Total ≤ 7.9 m; each leg 1.2–2.7 m | NKBA (a recommendation, not code) |
| Kitchen work aisle | ≥ 1067 mm (one cook); ≥ 1219 mm (several cooks) | NKBA |
| Dining table to wall | 813 mm with no traffic; 914 mm for someone to edge past; 1118 mm to walk past | NKBA (secondary summaries disagree on 813 vs 914) |
| Accessibility example (US ADA-covered spaces only) | Door clear width ≥ 815 mm; turning circle 1525 mm; clear floor space 760 × 1220 mm | U.S. Access Board |

## What the checks found and fixed

| Finding | Action |
|---|---|
| Both plans had 2700 mm ceilings, below the 2750 mm habitable minimum | Default changed to 2750 mm (in the benchmark, `building.py` and the layout generator) |
| Some sheet text plotted at 1.6 mm, below the 1.8 mm minimum | `Sheet.text` now enforces 1.8 mm |
| Benchmark Dining is 2200 mm wide, below 2400 | Still reported, because the benchmark geometry is pinned by tests. `.\run.ps1 -Edit "Dining.depth_mm=2400@N"` fixes it and passes every check. |
| Generated plans | Candidates below a minimum get a heavy score penalty, so the generator prefers compliant plans. The 3BHK sample passes every rule. |

## Adding a jurisdiction or office standard

Add a profile under `profiles` in `standards.json` with the same keys
(`rooms`, `heights`, `daylight`, `stairs`), plus `sources` and `confidence`.
Then call `check_building(b, profile="YOUR-PROFILE")`. The test suite fails
any profile without sources or confidence.

## Not covered (by design or not yet)

- **Fire, structure, accessibility scope, energy and MEP sizing.** These need
  project-specific engineering, not a lookup table.
- **Exact code text.** The NBC is sold by BIS. The values here are the widely
  reported minimums, labelled as such.

## Interiors (`src/archcad/interiors.py`, finish schedule and interior elevations)

Fixtures and joinery are model objects: a plan footprint plus a height band.
The furniture plan, the plumbing plan, the interior elevations and the
joinery schedule all read the same objects, so they cannot disagree. Values
are in the `interiors` section of `standards.json`.

| Item | Value | Basis | Confidence |
|---|---|---|---|
| Kitchen counter | 850 mm high, 600 mm deep | Indian modular-kitchen guides (housing.com, Asian Paints, HouseYog) | Medium |
| Wall units | 600 mm above the counter, 700 mm high, 330 mm deep; skipped over windows | Same sources | Medium |
| Fridge space | 1800 mm high | Common appliance size | Medium |
| Basin rim | 820 mm | Bathroom design guides (Free Press Journal, Studio Matrx) | Medium |
| WC seat | 480 mm (wall-hung typical 400–480) | Same sources | Medium |
| Mirror | 1200–1900 mm | Same sources | Medium |
| Shower head | 2000 mm | Same sources | Medium |
| Wet-room tile dado 2100, skirting 100, wet false ceiling 2400 | — | Office defaults, labelled as such on the sheet | Assumption |
| Wardrobe | 600 mm deep, 2100 mm high | Common practice | Medium |

Elevations are drawn as seen from inside the room (the viewer's left is the
start of each wall). Shutters are divided at 600 mm modules. Confirm
appliance and sanitaryware sizes against manufacturer cut-sheets.

## MEP engineering (`src/archcad/mep.py`, sheets A-18 to A-20)

The point counts (lights, fans, sockets) feed both the plan sheets and the
schedules, so a plan and its schedule cannot disagree. Rules and sources are
in the `mep` section of `standards.json`.

| Area | What is calculated | Basis | Confidence |
|---|---|---|---|
| Electrical | Lighting circuits | ≤ 10 points and ≤ 800 W per circuit, 1.5 mm² cable, 6 A breaker | High (CPWD general specification, citing IS 732) |
| Electrical | 6 A socket circuits | One circuit per room, 2.5 mm² | Medium |
| Electrical | Dedicated circuits (16 A kitchen sockets, geysers, ACs) | 4 mm², 20 A | Power-wiring minimum high (CPWD); breaker ratings medium-low |
| Electrical | 30 mA RCCB on socket, kitchen and geyser circuits | Common practice | Medium |
| Electrical | Connected load, demand (factor 0.6), main breaker sized at 1.25 × demand current, single- or three-phase advice | Point loads and demand factor are **assumptions**, stated on the sheet | Assumption |
| Plumbing | Drainage fixture units: private WC 3, basin 1, shower 2, kitchen sink 2 | US International Plumbing Code, Table 709.1 | Medium |
| Plumbing | Trap and branch sizes; 100 mm soil and vent stack | Common minimums | Medium |
| Plumbing | Slopes: 2% for pipes up to 65 mm, 1% for 75 mm and larger | Common practice | Medium |
| Plumbing | Water demand: 135 L per person per day (the NBC reduced figure; 150–200 general); occupants = 2 per bedroom; one day of overhead storage | NBC 2016 Part 9 for demand; occupancy and storage are assumptions | Medium (demand); assumption (occupancy, storage) |
| HVAC | Split AC size by room area: ≤ 120 ft² 1 TR, ≤ 180 ft² 1.5 TR, ≤ 260 ft² 2 TR | Manufacturer charts (LG, Haier) | Low-medium |
| HVAC | +0.5 TR for roof-exposed rooms, reported separately from the base size | Single source | Low |
| HVAC | Exhaust fans in wet rooms and kitchens | Common practice | Medium |

The schedules are a **design aid**. Final electrical, plumbing and HVAC design
needs a licensed engineer. For AC selection that means a proper heat-load
calculation (ISHRAE or ASHRAE method). Every schedule sheet says this.

## Zoning and the intimacy gradient (`check_zoning`)

Rules are in the `zoning` section of `standards.json`. They are planning convention, not code.

| Rule | Check |
|---|---|
| Zones | Public: living, foyer. Semi-private: dining, kitchen. Private: bedrooms, baths. |
| Entrance | The main door opens into the public zone, never into a bedroom passage. |
| Privacy distance | No bedroom or bath door within 3000 mm of the entrance door (office default). |
| Master bedroom | The deepest bedroom: its door is the farthest from the entrance. |
| Adjacency matrix | Essential (2): living–dining and dining–kitchen share a wall. Keep apart (−1): no direct door from kitchen or living to a bedroom, or from kitchen or dining to a WC. |

Sources: C. Alexander et al., *A Pattern Language* (1977), Pattern 127 "Intimacy Gradient"; illustrarch zoning and bubble-diagram guides; ARE adjacency-matrix study guide; Studio Matrx "space zoning for Indian homes".

## Kitchen checks (`check_kitchens`)

| Rule | Value | Source |
|---|---|---|
| Work-triangle legs (sink–hob, hob–fridge, fridge–sink) | 1200–2700 mm each, measured centre to centre | NKBA |
| Triangle total | ≤ 7900 mm | NKBA |
| Work aisle in front of each counter run | ≥ 1067 mm (one cook) | NKBA |

## Vastu Shastra (`src/archcad/vastu.py`, optional)

**Traditional Indian planning guidance, not a building code and not an engineering requirement.** It is enabled per project with `"vastu": true` (and `"north_deg"`, true north measured clockwise from plan up) in a brief. Rules are in the `vastu` section of `standards.json`.

**Method.** The footprint is read as the Vastu Purusha Mandala's 3 × 3 grid: eight directional zones plus the centre (Brahmasthan). Each room's zone is the zone of its centroid.

**Checks:**
- Main entrance direction, and its pada (32 perimeter divisions, numbered clockwise).
- Each room's zone.
- Brahmasthan clear of wet rooms, the kitchen and stairs.
- More glazing on the north and east faces than on the south and west.

**Generator.** A Vastu brief also tries the day zone facing each of the four sides. Vastu findings weigh less than function and privacy, and more than shape and area.

**Output.** An A3 analysis sheet with the mandala overlay and a findings table. It is drawn only for Vastu projects.

| Room | Preferred | Avoid | Agreement between sources |
|---|---|---|---|
| Kitchen | SE (Agni) | NE, SW, centre | High |
| Master bedroom | SW (Nairutya) | NE, SE, centre | High |
| Pooja | NE (Ishanya) | S, SW, SE, centre | High |
| Centre (Brahmasthan) | open | toilets, kitchen, stairs | High |
| Living | N, NE, E | SW | Medium |
| Toilet, bath | NW, W | NE, SW, centre | Low: sources disagree |
| Entrance | N, NE, E | SW | Low: sources disagree; south-facing entrances are debated |
| Stairs | S, W, SW | NE, centre | Medium |

Sources: housing.com (main door; Vastu Purusha Mandala), Studio Matrx (Vastu house plans; Vastu in modern homes), L&T Realty, JK Cement, Bajaj Finserv, and Free Press Journal (south-facing entrances). Full URLs are in `standards.json`.

## Fire and life safety (`src/archcad/fire.py`)

Values are NBC 2016 Part 4 as reported by secondary summaries; the BIS text was not read. Sources disagree on residential travel distance (22.5 m or 30 m); the stricter value is used unless the project is sprinklered.

| Check | Value | Confidence |
|---|---|---|
| Travel distance, farthest corner to the exit door along the door-to-door route | ≤ 22.5 m (30 m sprinklered) | Low |
| Exit door clear width | ≥ 1000 mm | Medium |
| Corridor clear width | ≥ 1000 mm | Medium |
| Stair flight width, dwelling | ≥ 1000 mm (1250 apartments, 1500 high-rise) | Medium |
| Detectors | Smoke in living, dining, bedrooms and corridors; heat in kitchens | Medium (common practice; IS 2189 governs) |
| Extinguishers | ABC unit near the exit, fire blanket in the kitchen | Medium (IS 2190 governs) |

On upper floors the exit is the door into the stair.

## Lighting and false ceiling

Fittings per room by the lumen method: fittings = lux × area / (lumens × UF × MF), with a 12 W, 1000 lm downlight, UF 0.5 and MF 0.8 (assumptions; replace them with the chosen fitting's data). Target lux are mid values of NBC 2016 Part 8 / IS 3646 summaries: living and dining 150, bedrooms 100, kitchen 300, baths 150, corridors 100. The GI ceiling framework follows the British Gypsum MF system: ceiling sections at 450 mm maximum, primary channels and hangers at 1200 mm, perimeter fixings at 600 mm, 12.5 mm board.

## Electrical voltage drop

Run length is estimated from the distribution board (beside the entrance) to the farthest room corner served, × 1.25 for routing, plus 3 m of drops. Voltage drop = mV/A/m × current × length; limits 3 % for lighting and 5 % for other circuits (BS 7671 convention; IS 732 limits not verified). A failing circuit gets the next cable size.

## Joinery

Base carcass 720 high × 560 deep in 18 mm plywood, 100 mm plinth and 30 mm top (850 counter); wall units 700 × 300; wardrobes 2100 high with a rod at 1750, shelves at 350 pitch and two 200 mm drawers. Modules up to 600 mm wide; hinges by door height (2 up to 900, 3 up to 1600, 4 up to 2000, 5 up to 2400; confirm with the hinge maker).

## Accessibility (HGSUA 2021, optional)

Enabled with `"accessible": true` (or words such as "wheelchair" in a description). Main door ≥ 900, internal doors ≥ 800, a 1500 mm turning circle in the living room, a bedroom and a bath, one toilet of 2200 × 2000 mm (sources disagree on this size). Accessible briefs get 900 mm wet-room doors. Mandatory for public buildings; advisory for homes.

## Severity of findings

| Severity | Rules |
|---|---|
| Critical | Fire and life safety |
| Major | NBC room minimums, entrance into the private zone, private doors near the entrance, kitchen work aisle |
| Moderate | Other zoning rules, kitchen triangle, duplicate drawing lines |
| Minor | Vastu, drafting presentation |
| Informational | Every passed check |

## Dimension database

`standards.json` → `dimensions` lists beds, clearances, counters, doors, corridors, stairs, ceilings, ramps and fixtures in min / standard / comfortable / premium / accessible tiers, each with its basis (code minimum or recommendation). Search it with `python -m archcad.cli dims <term>`.
