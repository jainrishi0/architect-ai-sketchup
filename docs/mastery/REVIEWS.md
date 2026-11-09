# Design reviews (2026-11-09, round 1)

Reviews are written in our own words from public pages and model previews; no text or images are copied. Each entry ends with **→ lesson**: what the engine should do differently.

## A. Indian residential interiors (project write-ups)

| Project | What makes it professional | → lesson |
|---------|---------------------------|---------|
| [3BHK, The Code Studio](https://thearchitectsdiary.com/3bhk-home-with-a-sense-of-calm-and-warmth-the-code-studio/), 2200 sq ft | One tight palette (sand, earth, stone; reclaimed teak, veneers) repeated in furniture, finishes and lights. Fluted glass at the study and kitchen entries borrows light. Limestone floors in bedrooms. Statement plants placed in empty corners | **one palette per house**, repeated across rooms; fluted-glass partition as an opening type; plants as corner fillers |
| [3BHK Thane, Studio Kajal Soni](https://thearchitectsdiary.com/this-3bhk-flat-interior-design-infuses-a-touch-of-south-indian-aesthetics-studio-kajal-soni), 1200 sq ft | Daylight treated as the main material. Dark wood is set against light walls. A solid-wood mandir is the focal point of the living room. Texture comes from rugs, rattan and stone | every living room gets **one focal element** (mandir, TV wall, bar or art); textures in layers |
| [Modern Indian home, Olive Interiors](https://thearchitectsdiary.com/this-modern-indian-home-design-reflects-simplicity-and-smart-planning-olive-interiors/) | One laminate family, recoloured per room. Bare ceiling with surface track lights. Curved wall-to-ceiling junctions. A foyer with a console, an art piece and a hidden shoe store. A folding laminate and fluted-glass door splits off the parents' room. Kitchen: white plus wood, black granite, terrazzo wall tiles, concealed wooden J-handles, ventilated wooden drawers, a tall appliance unit and a pull-out pantry | **foyer zone** (console, art, shoe storage); kitchen tall unit and pantry; **handle families** (J-profile or knob), not one bar handle everywhere |
| [Mumbai 3BHK, HS Designs](https://thearchitectsdiary.com/residence-interiors-in-mumbai-stirs-a-fresh-approach-to-contemporary-interior-design-hs-designs/), 1050 sq ft | A jali pattern repeated from the entry door onto the TV back panel. One wood shade throughout, varied by grooving. A colour-blocked wall faces the bed. Kitchen goes floor to ceiling with lofts. Monochrome compact baths with a floating vanity. Restraint: curated objects, no clutter | **motif repetition** (a pattern echoed between elements); a **wall-hung vanity** in small baths; **lofts** above wall units in Indian kitchens |
| [Casa Brezza, BG Design Office](https://thearchitectsdiary.com/a-3bhk-beachside-house-with-plenty-of-natural-light-and-storage-spaces-bg-design-office), 1381 sq ft | Austere base (concrete, white, teak) with chosen pops of colour: a navy sofa echoed by a blue bar. A bed zone marked by fluted wainscot with a pseudo frame and a pair of wall lights. Mirrored wardrobe shutters enlarge a small room. A daybed by the window | **bed zone composition**: headboard panel centred on the bed, paired wall lights or pendants, bedsides both sides; **colour echo**, where an accent repeats once elsewhere |

## B. SketchUp models (3D Warehouse previews and model info)

| Model / search | Observed | → lesson |
|----------------|----------|---------|
| Modern double-height living (Tiny Space Interior): 67,946 polygons, 35 MB, 68 materials, **2 tags** | Feature wall of vertical black metal lines with a warm wall-wash; large abstract art; low sofa, rug and accent chair; tall verticals stress the height | feature wall with **vertical rhythm plus a hidden wall-wash**; poor tagging is common: our systematic tags are an advantage worth keeping |
| Modular kitchens (top results, up to 249k downloads) | Two-tone shutters (light uppers, darker lowers) on a strict 450 to 600 mm grid. Drawer stacks under the hob. Loft row to the ceiling. Hood centred and framed by wall units. Patterned tile backsplash. Tall fridge and pantry unit at one end. Window over the sink | kitchen generator: **two-tone, drawers, loft, centred hood bay, patterned backsplash, tall unit** (loop L3) |
| Contemporary TV unit (Annuraj Interiors): **1.46M polygons, 115 MB** | Full-height fluted timber panel behind the TV; arched back-lit niche shelves; floating low console with lacquered drawers; art flanking | **TV wall template**. Modelled flutes cost millions of polygons: use a normal map, or flutes only on visible faces |
| Office interiors (204k polygons / 8 MB; 3.2M polygons / 160 MB; 801k polygons / 45 MB) | Open ceilings with linear and cluster pendants; glass-block and glazed partitions; breakout bar with stools; dollhouse plan-cutaways for presenting | office typology: open ceiling plus pendants; glazed meeting rooms; **cutaway presentation view** |
| Restaurants and cafés (227k / 6 MB; 895k / 19 MB) | Perforated or jali screens; slatted timber dividers; bar counters with stools; seating mix (booths, 2-tops, 4-tops); pendant clusters; dark accent walls; murals | F&B layout: a seating mix by cover count; screens between zones |
| Villas and exteriors (524k / 17 MB; 141k / 8 MB) | Warm layered facade lighting at dusk with a reflecting pool; white volumes with dark frames; cantilevered balconies with glass rails; palms; people and dogs for scale | exterior (loop L7): **dusk render**, facade lighting, balconies and railings, landscape and entourage |

**Model hygiene benchmark.** The good models in this set land at about 50k to 250k polygons per room and 5 to 20 MB. Models over 1M polygons come from modelled flutes or upholstery: their geometry is detailed where a texture would do.

## C. Planning (Studio Matrx guides)

| Item | Value |
|------|-------|
| Four zones | **public** (entry, foyer, living, formal dining, guest bed, front verandah) / **semi-public** (family room, informal dining, study, stair lobby, courtyard) / **private** (bedrooms, attached baths, puja, terrace) / **service** (kitchen, utility, staff, service entry, store) |
| Privacy checks | visual, acoustic, olfactory and access privacy. Examples: a bedroom door must not open onto the living room; kitchen smell must not reach dining |
| Common 3BHK apartment | combined living-dining about 15 × 18 ft (4.6 × 5.5 m); kitchen about 9 × 8 ft (2.7 × 2.4 m); master with attached bath; two bedrooms share a common bath; powder room near the entry; balcony off the living; carpet about 920 sq ft |
| Duplex | floor-to-floor 3.3 m = 3.0 m clear + 200 mm slab + 100 mm finishes; plinth 600 mm; parapet 1.1 m; slab 150 to 200 mm (200 for spans of 4.5 to 6 m) |
| Circulation | corridors 1.0 to 1.2 m; main door 1.0 to 1.2 m; internal doors 800 to 900 mm |
| Stairs | 1.0 to 1.2 m wide in a house, 1.5 m in apartments; tread 280 to 300 mm; riser 150 to 175 mm; 2R + T = 600 to 640 mm; headroom 2.2 to 2.4 m |
| Apartments | wet areas locked to the plumbing shafts; chimney duct position fixed |

## D. Offices and restaurants

| Item | Value |
|------|-------|
| Offices | 7.4 to 9.3 m² per person dense, 9.3 to 14 m² typical, 14 to 23 m² spacious; circulation 15 to 25 % of the floor plate (some planners use up to 35 %); 0.6 to 0.8 desks per person in hybrid offices; focus-to-collaboration moving from 70:30 to 50:50 (sources: [Oktra](https://www.oktra.co.uk/?p=41082), [Workbox](https://www.workboxcompany.com/workspace-guides/how-much-space-is-needed-per-person-in-an-office/)) |
| Restaurants | 1.2 to 1.8 m² per guest in the dining area (fine dining about 1.8); walkways 1.2 m; kitchen and back of house 25 to 40 % of the floor; dining 40 to 60 %; about 4 to 6 m² per guest toilet (sources: [Plan7Architect](https://plan7architect.com/?p=72393), [Restaurant Times](https://www.restauranttimes.com/blogs/menu-design/restaurant-floor-plan-design)) |

## E. Archviz practice

| Source | Takeaways |
|--------|-----------|
| [Poliigon: 7 lighting mistakes](https://www.blog.poliigon.com/blog/7-mistakes-in-lighting-archviz) | Change exposure before adding lights. Light needs shadow; flat, even light is the classic amateur look. Daytime interiors keep artificial lights **off**. For day and night together, use blue hour. A physical sky often beats an HDRI for interiors. Imply exterior foliage shadows. Aim the sun at the focal point |
| [Chaos: rendering tips](https://blog.chaos.com/architectural-rendering-tips-great-results) | No distorting lenses. Keep light and colour natural. Use bold shadows to guide the eye. Post-production should be light: contrast and colour correction, or a LUT |
| [Maverick Frame: post-processing](https://www.maverickframe.com/blog/post-processing-architectural-visualization/) | Order of work: exposure and white balance first, then grading, entourage, and lens realism (vignette, grain, depth of field) |

## Coverage and gaps of this round

- **Read:** 22 pages; 7 sets of 3D Warehouse search results; 2 model pages.
- **Refused automated access (HTTP 403):** Archello, Dwell, Webstaurant, Superior Seating.
- **Unreachable:** SketchUp Help (expired TLS certificate) and one guide (404).
- **Not yet reviewed:** construction detail drawings. That is round 2: ceiling sections, wardrobe and kitchen elevations, bathroom and stair details.
