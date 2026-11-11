# Plan reference data: houses, flats, offices, restaurants, hotels

Collected 2026-11-09 from published plans and planning guides. Every figure gives its source. These are the planning numbers a designer starts from, not code requirements, unless a figure says otherwise.

**How this was collected, honestly:** I read published reference plans and guides with their dimensions, about 25 pages in all. I could not open real AutoCAD files of other people's projects:
- dimensioned plan pages on ongrid.design blocked automated reading (HTTP 403);
- two developer brochures (Arvind) are image PDFs, with no text to read;
- the Sampoorna Dzines plans are images.

Reading DWGs or image plans would need either drawings you supply, or a reviewed download of each file plus text recognition (OCR) on the images.

## 1. Houses and flats: room sizes from reference plans

| Plan | Room sizes (ft) | Source |
|---|---|---|
| 2BHK apartment, 600 sq ft | Living-dining 12 × 18; L-kitchen 8 × 8; master 12 × 11 with attached bath; bedroom 2 10 × 9 with common bath; one balcony | [Studio Matrx 2BHK](https://www.studiomatrx.org/guides/2bhk-house-plan-india) |
| 2BHK independent house, 800 sq ft | Separate living and dining; parallel kitchen 8 × 10 with utility behind; master SW with attached bath; bedroom 2 NW; common bath between | same |
| 2BHK on a 40 × 30 ft plot | Front living 15 × 13; dining in the centre; kitchen at the side; master 13 × 13 and bedroom 2 12 × 13 along the rear wall | same |
| 3BHK apartment | Living-dining 15 × 18; kitchen 9 × 8; master with attached bath; bedrooms 2 and 3 share a common bath; powder room near the entry; balcony off the living | [Studio Matrx 3BHK](https://www.studiomatrx.org/guides/3bhk-house-design-india) |
| 3BHK house, 1,400 sq ft (30 × 50 plot) and 1,700 sq ft (50 × 30 plot) | Bedroom hierarchy: master at least 50 sq ft larger than bedroom 3; powder room at least 3 × 5 ft; dressing alcove at least 4 × 6 ft between bedroom and bath | same |
| Duplex 3BHK + study, 30 × 40 plot (~2,100 sft built) | 24 × 26 ft = 624 sft per floor; L-stair with 16 risers of 175 mm × 280 mm treads, on the south side, rising clockwise | [Studio Matrx duplex](https://www.studiomatrx.org/guides/duplex-house-plans) |
| Duplex premium 2BHK | GF: living, dining, kitchen, guest bedroom with attached bath; FF: master suite with attached bath, family/study, small terrace; stair at the kitchen-bath party wall | same |
| Duplex 4BHK reference | GF: foyer with pooja 6 × 8; living 18 × 14; dining 14 × 11; kitchen 12 × 10 with pantry and utility; guest bedroom 12 × 11 with attached bath; powder room by the foyer; car porch 18 × 10. FF: master 16 × 14 with attached bath, walk-in wardrobe and balcony; two kids' bedrooms 12 × 11 with attached baths; family lounge 14 × 9; home office 14 × 11 | same (indexed page text) |
| Duplex 3BHK reference | GF: foyer 8 × 6 with pooja niche; living 17 × 13; dining 12 × 10; kitchen 10 × 9 (SE) with utility 6 × 8; guest bedroom 11 × 11 with attached bath and common WC; L-stair; car porch 14 × 10. FF: master 14 × 13 (SW) with attached bath and walk-in wardrobe; two kids' bedrooms 11 × 10 sharing a Jack-and-Jill bath; family lounge 11 × 13; study 8 × 7. Setbacks 15 ft front, 8 ft rear, 6 ft each side | same |
| G+1 30 × 40 sample | Master 13 × 12 with attached bath 8 × 5; bedroom 2 11 × 10; separate toilet 8 × 5; stair about 9 × 5 with a 6 × 5 landing | search summaries of ongrid.design / Brick&Bolt plans |

**Patterns repeated across plans:**
- Public rooms are at the front.
- The kitchen sits beside the dining room, with the utility behind it.
- The master bedroom takes the SW, with an attached bath.
- Secondary bedrooms share a common bath placed between them.
- The powder room is by the entry.
- Baths sit back to back on one wet wall, so one shaft serves two.
- The stair is at the kitchen-bath party wall or the plan's centre.
- In duplexes, the public floor is downstairs and the bedrooms are upstairs.

**Common builder fault:** the master attached bath is cut to 4 × 5 ft, which fits a WC and a shower but no vanity or storage ([Studio Matrx 2BHK](https://www.studiomatrx.org/guides/2bhk-house-plan-india)). The generator's 1800 × 2400 attached module avoids it.

**Stairs** ([Studio Matrx duplex](https://www.studiomatrx.org/guides/duplex-house-plans)):

| Type | Footprint | Notes |
|---|---|---|
| Straight | 3 × 14 ft = 42 sq ft, 16 risers | Needs 35+ ft of plot depth |
| L | About 60 sq ft, 8 + 8 risers | Fits a 6 × 10 ft core; the most common type |
| U (dog-leg) | About 70 sq ft | |
| Spiral | 1.8 m diameter, 32 sq ft | Secondary stair only: furniture cannot be carried up it |
| Scissor | About 120 sq ft | |

The minimum stair width is 900 mm, because 750 mm fails the first king-size mattress.

**Storey heights:** about 3.0 m clear + 200 mm slab + 100 mm finishes. Plinth 600 mm, parapet 1,100 mm ([Studio Matrx duplex](https://www.studiomatrx.org/guides/duplex-house-plans)).

**Future lift:** leave a 1.2 × 1.4 m shaft, used as a store until the lift is installed. The shaft costs about ₹1.5 L, against ₹18–20 L to retrofit one later (same source).

## 2. Structure (preliminary sizes)

| Item | Figure | Source |
|---|---|---|
| Column, G+1 | 230 × 230 mm for spans up to 3.5 m; go to 230 × 450 once bays exceed 4 m or the house reaches 3 storeys | [infralens](https://infralens.in/thumbrules/rcc-column-size-by-storey) |
| Column, G+3 / G+5 | 230 × 450 / 400 × 600 mm; tributary area 12–25 m² per column; M25 concrete, Fe500 steel | same |
| Typical column | About 30 × 30 cm; the engineer decides | [BMTPC](https://hindi.bmtpc.org/DataFiles/CMS/file/aam%20admi%20serise/construction%20specification.pdf) |
| Slab | 125 mm for spans up to 3.5 m; 150 mm for 3.5–4.5 m; 100–125 mm for baths (1.5–2.5 m spans); 150 mm for balconies at the support; IS 456 minimum 125 for floors and roofs | [UltraTech](https://www.ultratechcement.com/for-homebuilders/home-building-explained-single/descriptive-articles/slab-thickness-for-residential-building) |
| Slab, longer spans | 200 mm is the safer default for spans of 4.5–6.0 m | [Studio Matrx duplex](https://www.studiomatrx.org/guides/duplex-house-plans) |
| Grid | Keep a clean column grid with straight beams, coordinated with the walls | Sampoorna Dzines, Studio Matrx |

## 3. Plumbing, shafts, OTS and ventilation

| Item | Figure | Source |
|---|---|---|
| Soil stack | 110 mm. Waste stack 75 mm, with 40–50 mm branches. Vent 50–75 mm or the stack extended full bore. Trap seal about 50 mm | [Studio Matrx SWV stack](https://www.studiomatrx.org/guides/soil-waste-vent-stack-india) |
| WC soil branch | Reach the stack within 1.5–2 m. Place the WC first; arrange the basin and shower round it. Tank the wet wall to at least 1.8 m | [Studio Matrx efficient layout](https://www.studiomatrx.org/guides/plumbing-efficient-bathroom-layout-india) |
| Shaft width | A token 300 mm shaft does not fit a 110 soil stack, a 50 vent and two water risers with clamps and access. Common plumbing shaft width is 450–900 mm | [Studio Matrx building plumbing](https://www.studiomatrx.org/guides/building-plumbing-services-guide-india); search summary |
| Back-to-back baths | One shaft instead of two saves ₹30,000–60,000 and halves slab penetrations | [Studio Matrx 2BHK](https://www.studiomatrx.org/guides/2bhk-house-plan-india) |
| Bath ventilation | Habitable rooms get openable area of at least 1/10 of the floor. Baths get a ventilator of about 0.30 m² to outside air or a shaft. Internal baths need mechanical exhaust of 6–8 ACH ducted to the shaft or facade, never into the false ceiling | [Studio Matrx ventilation](https://www.studiomatrx.org/guides/bathroom-ventilation-standards-india), [apartment bath](https://www.studiomatrx.org/guides/apartment-bathroom-design-india) |
| OTS / ventilation shaft (combined kitchen and toilet) | Buildings up to 12.5 m: 3.0 m², 1.5 m minimum width. Up to 15.5 m: 6.5 m², 2.5 m. Local bye-laws govern | NBC-derived table quoted in secondary sources (search summary); not verified against the NBC text |
| OTS size in a house | No single size: it depends on the plot, the number of floors, room use, window size and the bye-laws | [Brick&Bolt OTS](https://www.bricknbolt.com/blogs-and-articles/construction-guide/ots-in-house) |
| Water | About 135 lpcd domestic demand. A full 1,000 L tank weighs over a tonne, so tell the structural engineer. A tank 6–7 m above a shower gives about 0.6–0.7 bar | [Studio Matrx plumbing planning](https://www.studiomatrx.org/guides/plumbing-planning-new-homes-india) |

## 4. AC outdoor units

| Item | Figure | Source |
|---|---|---|
| Clearances | 500 mm or more in front for maintenance if a wall faces the unit; 30 mm or more on the wall side | [Fujitsu installation space](https://webstore.uk.fujitsu-general.com/product/attachment/AJY108LALDH/installation%20space.pdf) |
| Service side | About 600 mm on the service (pipe) side; about 150 mm on the other sides | [PickHVAC](https://www.pickhvac.com/central-air-conditioner/dimensions/) |
| Mounting | Take the foot spacing per model from the manual; check the ledge depth and load | [Midea manual](https://www.manualslib.com/manual/2913647/Midea-18k.html?page=32) |
| Ledge | 1000 × 600 mm on the room's own outer wall. This is a planning allowance, not a standard: verify it against the chosen model | this project's assumption |
| Approvals | Adding an outdoor unit to an existing facade usually needs society, and sometimes municipal, approval | [Studio Matrx apartment bath](https://www.studiomatrx.org/guides/apartment-bathroom-design-india) |

## 5. Offices

| Item | Figure | Source |
|---|---|---|
| Workstation | Standard 1500 × 750 mm; 1200 × 600 for laptop-only staff; 1500–1600 wide for dual monitors | [Arcedior workstation sizes](https://arcedior.com/blog/workstation-sizes-india-guideline) |
| Clearances | 900–1100 behind the chair; internal aisle 1050–1200; main aisle 1200–1500; back-to-back desks 1980–2440 mm | same; [Arcedior open office](https://arcedior.com/blog/open-office-layout-standards-clearances-2025) |
| Area per seat | Open-plan seat 25–30 sq ft; cabin seat 60–100 sq ft; 4-seat clusters are the most common Indian corporate layout | [Infralens BOQ](https://infralens.in/boq/office-workstation-cluster) |
| Office types | Open plan, cellular, group/team, combi, activity-based | IBA office types (page title; text not readable) |
| Germany ASR A1.2 | 8 m² for the first workstation, then 6 m² for each further one | already in `standards.json` |

## 6. Restaurants

| Item | Figure | Source |
|---|---|---|
| Area per seat (sq ft) | Banquet 10–11; fast food 11–14; full service 12–15; table service / hotel 15–18; fine dining 18–20 | [restaurant-furniture.com](https://www.restaurant-furniture.com/restaurant-design/) |
| Area split | Dining 60 %, kitchen and storage 40 %. Example: 200 seats × 15 sq ft = 3,000 sq ft of dining in a 5,000 sq ft restaurant | same; [Designing Buildings](https://www.designingbuildings.co.uk/wiki/Structuring_a_restaurant_floor_plan) |
| Kitchen | About 5 sq ft of kitchen per dining seat (sources conflict with the 60/40 split) | search summary (Kitchen CUT, Toast) |
| Chair spacing | At least 18 in between chairs at neighbouring tables. Wait stations 6–10 sq ft per 20 diners | same |
| Kitchen flow | Receiving, storage, pre-preparation, cooking line, plating and pass, dishwash | [ArchGyan hotel guide](https://archgyan.com/how-to-design-a-hotel/) |

## 7. Hotels

| Item | Figure | Source |
|---|---|---|
| Room sizes | Economy 18–22 m² (bath 3.0–3.5 m²); midscale 22–28 m² (bath 4.0–5.5 m²); upscale 28–36 m²; junior suite 36–48 m² | [Homestyler](https://www.homestyler.com/article/essential-dimensions-for-hotel-guest-rooms) |
| Room zones | About 30 % entry and service core (bath, wardrobe), 30 % circulation, 40 % bed and lounge. Circulation spine 900–1000 mm; 900 mm beside a queen bed; wardrobe 600 deep; desk 1200–1400 | same |
| King room | Midscale 28–30 m²; upper upscale 32–38 m²; luxury 40+ m² | [ArchGyan](https://archgyan.com/how-to-design-a-hotel/) |
| Corridors and efficiency | Corridors 1.5–1.8 m clear. Net-to-gross 65–72 %; a double-loaded corridor is the most efficient | same |
| Back of house | 15–25 % of GFA. Laundry: 4–6 kg per occupied room per day, 200–300 m² for 200 keys. Kitchen ceiling at least 3.0 m. Loading dock with 12 m clear approach | same |
| Meeting space | Convention hotels: 6–8 m² of meeting space per room. Ballroom seats 50–70 % of the key count | same |

## Where this is used

- **Encoded in `standards.json`:**
  - `structure` (column, beam and slab rules);
  - `services` (stacks, ducts, OTS, AC outdoor units);
  - `programmes.office`, `programmes.restaurant` and `programmes.hotel`.
- **Drawn and checked:**
  - `archcad.structure`: columns at the junctions of the main walls, beams over the walls, spans of 6 m or less, and a framing plan sheet;
  - `archcad.services`: one stack per bath cluster, ducts for internal baths, AC outdoor-unit ledges on each room's own wall.
- **Generated (`archcad.commercial`):** offices, restaurants and cafés, and a typical hotel guestroom floor, from plain English (for example `.un.ps1 -AutoCAD -Describe "office for 40 people with 3 cabins"`). Each plan goes through the same sheet set, frame, services and checks as the houses.
- **Assumptions:**
  - office WC counts use the commonly quoted NBC ratios (1 per 25 men, 1 per 15 women);
  - hotels are assumed sprinklered;
  - lift sizes are allowances;
  - restaurants get a 4-top table grid, which may seat a few more than asked.
