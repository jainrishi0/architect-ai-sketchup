# Zoning and space planning: houses, hospitality and offices

What a planner decides before drawing a single wall, and how the generator applies it. Figures from secondary sources are given as ranges with their basis; none is a code requirement unless marked.

## 1. Principles that apply to every building

1. **Zones by access level.** Public → semi-public / semi-private → private, plus a **service** zone that runs alongside the others and never through them.
2. **Gradient of privacy (intimacy gradient).** Each step inward is a threshold: street, entrance, foyer, common rooms, corridor or lobby, private rooms (C. Alexander, *A Pattern Language*, Pattern 127).
3. **Adjacency.** Every pair of spaces is essential, desirable, neutral or keep-apart. An adjacency matrix records it; a bubble diagram shows it without geometry.
4. **Circulation.** Keep it short and legible. Compact homes keep it to about 10–15 % of the floor; offices and hotels plan net-to-gross efficiency instead (residential 70–85 % net-to-gross, depending on corridor type).
5. **Separate flows.** Guests and residents do not cross service routes. In hotels this becomes a hard front-of-house / back-of-house split with separate lifts.
6. **Stack and cluster wet areas** round shared shafts: shorter pipes, fewer leak points, easier maintenance.
7. **Several alternatives before one.** Lay out more than one typology, score each against the brief, then develop the best.

## 2. Houses and apartments

### Zones

| Zone | Rooms | Rules |
|---|---|---|
| Public | Foyer, living, guest toilet | First space from the entrance; no view into bedrooms from the door |
| Semi-private | Dining, family lounge, puja | Between public and private; dining beside the kitchen |
| Service | Kitchen, utility, store, laundry, staff room, service entry | Kitchen bridges dining and utility; service rooms never reached through a private room |
| Private | Bedrooms, attached baths, dressing | Behind a lobby or corridor; master bedroom deepest |

### Bathrooms: how many, how big, where

| Bedrooms | Baths (common Indian practice) |
|---|---|
| 1 | One bath, attached or common |
| 2 | Master attached + one common |
| 3 | Master attached + one attached + one common (serves the third bedroom and guests) |
| 4+ | Every bedroom attached + a powder room near the entrance |

Typical sizes (width x depth): powder room (WC + basin) about 1.2 x 1.5 m, common bath 1.5 x 2.4 m, attached bath 1.8 x 2.4 m, master bath 2.1 x 3.0 m with a separate shower. NBC 2016 minimums are smaller (bath 1.8 m² and 1.2 m wide, WC 1.1 m² and 0.9 m wide); the sizes above are what clients expect, not code.

Placement rules: an attached bath opens from its bedroom or the bedroom's dressing area, never from a corridor; a common bath and the powder room open from circulation, never from a living room, dining room or kitchen; baths of neighbouring bedrooms share a wall (one shaft); a bath on an outer wall gets a ventilator, an internal one needs a duct.

Sources: [HouseYog: standard bathroom size](https://www.houseyog.com/blog/standard-bathroom-size-india/), [Studio Matrx: 3BHK design](https://www.studiomatrx.org/guides/3bhk-house-design-india), [Houzz: bathroom dimensions](https://www.houzz.in/magazine/standard-bathroom-dimensions-that-ensure-efficiency-and-comfort-stsetivw-vs~110984947), NBC 2016 Part 3.

### Plan typologies

| Typology | Organisation | Good for | Watch for |
|---|---|---|---|
| **Corridor (double-loaded)** | Common rooms on one side of a straight corridor, bedrooms on the other | Deep, narrow plots; compact apartments | Long corridor, rooms facing one way only |
| **Split bedroom** | Living, dining and kitchen in the middle; the master suite at one end, the other bedrooms at the other | Families wanting privacy between parents and children | Two bedroom lobbies |
| **Front-to-back (public front, private rear)** | Entrance and living at the road side; a service strip along one side; bedrooms at the back off a short lobby | Narrow Indian urban plots with one road frontage | The lobby must not become a long corridor |
| **Central hall / H-plan** | A central gathering hall with sleeping at both ends | Large houses; double-height living | Needs a wide plot |
| **Courtyard / atrium** | Rooms round an open court used for light, air and circulation | Hot climates, large plots, traditional Indian houses | Lost area; waterproofing and drainage of the court |
| **L-shaped** | Living in one leg, bedrooms in the other, garden in the angle | Corner plots; separating noise | Long external walls |

**What the generator does today:** corridor, service-strip (front-to-back with a service wing), split-bedroom and spine typologies (section 5). The spine is a front band of living | dining | kitchen and service, with the dining room as the hub and a spine corridor running back from it; bedrooms span from the spine to the outer wall, and the baths of neighbouring bedrooms sit back to back between them.

## 3. Hospitality (hotels)

| Item | Guidance | Basis |
|---|---|---|
| Front of house (FOH) vs back of house (BOH) | Strict separation; guest and service traffic never mix; separate guest and service lifts | Hotel planning texts (secondary) |
| Area shares | Guest rooms roughly 45–85 % of gross area depending on hotel type; BOH 15–25 % (up to a third or more in luxury hotels) | Wide ranges in secondary sources |
| Guestroom floor | Double-loaded corridor is the most economical; the core (guest lifts, service lift, stairs, linen, chutes) is planned first | Hotel design guides |
| Rooms per floor | Roughly 16–24 per floor in a tower, depending on room size and core | Secondary |
| Linen / housekeeping | A linen room about every 12–15 rooms, beside the service lift | Secondary |
| Guest room module | Bath at the corridor side (shared shaft with the neighbour), bed zone in the middle, window zone at the façade | Common practice |
| Public areas | Arrival and lobby, reception with a back office behind, F&B with the kitchen behind (BOH), function rooms with their own pre-function and service corridor | Common practice |

## 4. Offices

| Item | Guidance | Basis |
|---|---|---|
| Area per person | About 5.5–10 m² per open workstation; 10–12 m² per person overall including support | Secondary benchmarks; always state whether the figure includes circulation and support |
| Minimum (Germany ASR A1.2) | 8 m² for the first workstation, +6 m² for each further one, plus 1.5 m² movement area per workstation | National workplace rule |
| Meeting space | About 2–3 m² per meeting seat; at least about 2 m² per person office-wide in some guidance | Secondary |
| Zoning | Reception and visitor meeting rooms at the entrance (public); open work in the deep daylight zone; enclosed cabins and focus rooms on the perimeter or core edge; pantry, toilets, server, store and print round the service core | Common practice |
| Core | Toilets, pantry, risers and stairs grouped so every desk is within a short walk; the core is the service zone | Common practice |

## 5. How the generator applies this

- **Zoning rules** (all building types): public / semi-private / service / private; service never through private; master deepest; wet rooms clustered; circulation share; adjacency matrix. Checked on every plan and used to score candidate layouts.
- **Bedroom suites:** in every typology the private band is laid out as suites with module-sized baths (section 2, Bathrooms); the free treemap survives only as a scored fallback.
- **House typologies:** the generator now lays out each brief as a corridor plan, a service-strip plan, a split-bedroom plan and a spine plan. It scores every candidate on the same rules and keeps the best; the report says which typology won and why.
- **Offices and hotels:** programmes and zoning rules are encoded (section 3 and 4 figures in `standards.json` → `programmes`). Generating their plans is the next step; it is not done yet.

## 6. Privacy, sightlines, noise and climate (review of 2026-11-10)

Secondary sources (design guides and practitioner articles, not codes). Each is applied as a planning rule, never as a compliance claim.

### Sightlines
- A toilet door on view from the entry, the living room or the dining table is a common floor-plan fault; the fixes are an offset door, a short lobby as a visual buffer, or a partial wall (Coohom; Fine Homebuilding, "The seven sins of bathroom design"; Houzz, "Why sightlines matter").
- A bedroom on view from the living room or the front door reads as exposed (same sources).
- **Encoded:** `design_check.check_privacy` draws a straight line from the front door, and from the middle of the living and dining rooms, to every toilet door, and from the front door to every bedroom door. The line may pass only through rooms and door openings; if it arrives, the door is on view and the check fails. An attached bath's door inside its own bedroom is exempt.
- **Applied:** `layout._hide_private_doors` slides an exposed door along its wall, and if needed moves the lobby's door from the day rooms to the far end so the two are staggered. The 2BHK lobby row is 6 ft deep for that reason.

### Noise
- Group rooms by noise sensitivity; put bathrooms, wardrobes, stores, stairs and corridors between noisy and quiet rooms; bedrooms and baths should be reachable without crossing the living and dining rooms (BRANZ Level, "Controlling noise through design and layout"; JLC, "Sound planning for a quiet house"; Studio Matrx, "Acoustic comfort in homes").
- **Applied in the hub plans:** bath and wardrobe rows sit between the living room and bedroom 3 (4BHK) and between bedrooms; every bedroom opens off the lobby, never off the living room. Not yet a check.

### Climate and orientation (India)
- Sources agree on east or north-east light for morning rooms and on avoiding unshaded west-facing bedrooms; they disagree on the master bedroom (Vastu: south-west; climate guides: north-east or shaded south). South windows take a 450 to 600 mm overhang. Windows on one wall give daylight but little cross-flow (Studio Matrx site orientation and sun path guides; Brick&Bolt; Houseyog).
- **Applied:** every outer window has a 600 mm chajja. Orientation is not scored except in Vastu briefs: the sources conflict, so no rule is encoded.

### Fixed in this review
- The kitchen opens off the dining room (the plans keep at least 4 ft of shared wall for the door), never off the living room or a lobby beside a toilet door.
- A store opens off the kitchen, not the staircase.
- A pooja room is never placed against a toilet.
- Open terraces and sit-outs get no windows.

## 7. Plan-type study

How 1RK to 8BHK homes, hotels, resorts, restaurants, offices, shops, clinics and mixed-use buildings are zoned, with
room sizes from real plans and what professional working drawings carry: see `PLAN_TYPE_STUDY.md`.

## Sources

- C. Alexander et al., *A Pattern Language* (1977), Pattern 127 Intimacy Gradient
- [Studio Matrx: space zoning in Indian homes](https://www.studiomatrx.org/guides/space-zoning-indian-homes)
- [Detail: low-rise housing typologies](https://detail.de/de_en/low-rise-housing-typology-14520)
- [The Plan Collection: L-shaped house plans](https://www.theplancollection.com/blog/4-advantages-of-l-shaped-house-plans-and-how-they-solve-common-problems)
- [Houzz: H-shaped homes](https://www.houzz.com.au/magazine/why-do-h-shaped-homes-hold-such-fascination-stsetivw-vs~32996484)
- [ArchGyan: how to design a hotel](https://archgyan.com/how-to-design-a-hotel/)
- [Studio Matrx: hotel back of house](https://www.studiomatrx.org/students/hospitality-design/the-invisible-engine)
- [Studio Matrx: hotel space programming](https://www.studiomatrx.org/students/hospitality-design/space-programming-and-the-key-count)
- [Matterport: hotel space planning](https://matterport.com/learn/travel-and-hospitality/hotel-space-planning)
- [McGill office space standard](https://www.mcgill.ca/buildings/files/buildings/offices_standard_to_post_on_web_20240508.pdf)
- [Cornell office space guidelines](https://dbp.cornell.edu/wp-content/uploads/2024/07/Office_Space_Guidelines_July2024.pdf)
- [ASR A1.2 room dimensions](https://uni-heidelberg.de/en/node/43021)
- [Studio Matrx: workplace densities](https://www.studiomatrx.org/students/workplace-and-office-design/space-standards-and-densities)
- [Oktra: beyond m² per person](https://www.oktra.co.uk/?p=37380)
- [NCIDQ: net-to-gross efficiency](https://open-exam-prep.com/study-guides/ncidq-idfx/programming/net-to-gross-efficiency)
- [Coohom: how architects handle bathrooms near entrances](https://www.coohom.com/article/how-architects-handle-bathrooms-near-entrances-in-modern-homes)
- [Fine Homebuilding: the seven sins of bathroom design](https://www.finehomebuilding.com/project-guides/bathroom-design/the-seven-sins-of-bathroom-design)
- [Houzz: why sightlines matter](https://www.houzz.com.au/ideabooks/79181273/thumbs/lessons-in-architecture-why-sightlines-matter)
- [BRANZ Level: controlling noise through design and layout](https://www.level.org.nz/passive-design/controlling-noise/controlling-noise-through-design-and-layout/)
- [JLC: sound planning for a quiet house](https://www.jlconline.com/projects/building-with-style-sound-planning-for-a-quiet-house_o/)
- [Studio Matrx: acoustic comfort in homes](https://www.studiomatrx.org/guides/acoustic-comfort-in-homes-india)
- [Studio Matrx: site orientation explained](https://www.studiomatrx.org/guides/site-orientation-explained-india)
- [Studio Matrx: sun path analysis](https://www.studiomatrx.org/guides/understanding-sun-path-analysis-india)
- [Brick&Bolt: optimising building orientation](https://www.bricknbolt.com/blogs-and-articles/home-design-guide/optimising-building-orientation)
- [Houseyog: design mistakes that make homes hotter](https://www.houseyog.com/blog/house-design-mistakes-that-make-homes-hotter/)
