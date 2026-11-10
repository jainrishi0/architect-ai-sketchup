# Knowledge base: professional standards in use

These are facts the engine uses, or will use. Each entry gives its source and how sure we are of it:
- **verified**: from a primary source (manufacturer or code text);
- **secondary**: consistent across several secondary sources;
- **practice**: common Indian trade practice, to be confirmed per project.

Codes and guidelines are design aids, not compliance. Local bye-laws govern.

## Space standards (India)

| Item | Value | Status |
|------|-------|--------|
| Habitable room minimum | 9.5 m², width 2.4 m, clear height 2.75 m | secondary: NBC 2016 Part 3 cl. 12.3.1 as summarised by [infralens](https://infralens.in/knowledge/nbc-2016-part-3-development-control). State bye-laws can differ (one quoted 6.0 m²) |
| Kitchen minimum | 5.0 m², width 1.8 m | secondary: same source |
| Bathroom minimum | 1.8 m², width 1.2 m | secondary: same source, and [studiomatrx](https://www.studiomatrx.org/guides/bathroom-building-regulations-india) |
| Doors | main 900 to 1000 mm, rooms 750 to 900 mm, toilets 700 to 750 mm, height 2100 mm | practice (see `standards/india.json`) |

## Zoning and adjacency (planning logic)

| Zone | Rooms |
|------|-------|
| Public | entrance, foyer, living, guest toilet |
| Semi-private | dining, family lounge, kitchen front |
| Private | bedrooms, attached baths, dressing, study |
| Service | kitchen work zone, utility, store, servant / staircase core, shafts |

Adjacency and circulation rules:
- The entrance opens to public space, never straight into a bedroom.
- The kitchen is next to dining, with a service route to utility.
- Each bedroom reaches its bath without crossing the living room.
- No toilet opens straight into the kitchen or dining room.
- Circulation is 900 mm minimum, 1000 to 1200 mm preferred.

These are design aids, enforced as QA warnings (loop L2).

## Kitchen (NKBA planning guidelines; Indian practice for heights)

| Item | Value | Status |
|------|-------|--------|
| Work aisle | 42 in (1070 mm) for one cook, 48 in (1220 mm) for two; walkway 36 in (915 mm) | secondary: [NKBA guidelines](https://kb.nkba.org/uploads/2022/05/Kitchen-Planning-Guidelines.pdf), [inspectapedia](https://inspectapedia.com/BestPractices/Kitchen_Design_Principles.php) |
| Sink landing | 24 in (610 mm) one side, 18 in (460 mm) the other | secondary |
| Cooktop landing | about 12 to 15 in (300 to 380 mm) each side | secondary, **not confirmed** against the NKBA text |
| Work triangle | total 26 ft (7.9 m) or less; each leg 4 to 9 ft (1.2 to 2.7 m) | secondary; a guideline, not a code |
| Counter and cabinets | counter 850 mm, base cabinets 600 mm deep, wall cabinets 350 mm deep, plinth 100 mm | practice (`standards/india.json`) |

## False ceilings: GI framing (British Gypsum / Gyproc MF system)

| Item | Value | Status |
|------|-------|--------|
| Primary channels (MF7) | 1200 mm centres maximum | verified: [British Gypsum White Book, GypCeiling MF](https://www.british-gypsum.com/documents/white-book/british-gypsum-wb-gypceiling-mf.pdf) |
| Suspension | 1200 mm centres | verified: same |
| Ceiling sections (MF5) | 450 mm centres maximum | verified: [corridor detail](https://www.british-gypsum.com/documents/white-book/british-gypsum-wb-gypceiling-corridor.pdf) |
| Board | 12.5 mm gypsum board (Indian market 12.5 mm) | practice |
| Perimeter | perimeter channel on the wall; access panel at every serviceable fitting | practice |

## Lighting design

- **Lux targets:** in the engine (`LUX`); planned by the lumen method.
- **Layers:** ambient (downlights or cove), task (under-cabinet, reading), accent (art, niche, slat wall), decorative (pendants, lamps).
- **Colour:**
  - homes 2700 to 3000 K;
  - task light in kitchens 3000 to 4000 K;
  - never mix colour temperatures within one layer.

## Interior photography and archviz composition

| Item | Value | Status |
|------|-------|--------|
| Level camera | verticals vertical, two-point perspective, never tilt | secondary, agreed by all sources: [Hasselblad](https://store-na.hasselblad.com/pages/architecture-photography), [photoephemeris](https://photoephemeris.com/en-GB/articles/architectural-photography-part-3-fixing-converging-verticals) |
| Lens | 24 mm full-frame equivalent typical; 16 to 35 mm range; under 16 mm distorts | secondary: [diyphotography](https://www.diyphotography.net/wide-angle-lens-distortion-fix/), [Institute of Photography](https://www.institute-of-photography.com/guide-architectural-photography/) |
| Camera height | 1.2 to 1.5 m, chest height; lower for furniture-led shots | secondary (sources differ) |
| Position | back the camera away rather than widen the lens; corner shots; cross light, not flat light | secondary |

## Paint (walls, ceilings, joinery)

| Item | Value | Status |
|------|-------|--------|
| Ceiling sheen | flat / matt: it hides unevenness. Satin only in wet rooms | secondary: [Homes & Gardens](https://www.homesandgardens.com/interior-design/paint/paint-sheen-levels), [Behr](https://www.behr.com/consumer/how-to/interior/how-to-choose-an-interior-sheen/) |
| Wall sheen | eggshell / low-sheen by default; satin where walls are washed (kitchen, bath, corridor, children's rooms) | secondary: same |
| Trim, doors, mouldings | satin to semi-gloss, one step glossier than the wall so mouldings read crisp | secondary: same |
| Gloss units (60°) | flat 0–10, eggshell 10–25, satin 25–40, semi-gloss 40–70, gloss 70+ | secondary; brands differ, use the product's data sheet |
| Indian product families | interior emulsion (economy / premium / luxury), acrylic distemper (budget), enamel or PU on wood and metal, texture paints for feature walls | practice |
| System on new plaster | putty 2 coats → primer 1 coat → emulsion 2 coats; plaster cured 4 weeks or more, moisture under about 12 % | practice |
| Coverage | emulsion about 10–12 m² per litre per coat on a smooth primed wall | practice (data sheets vary) |
| Wet areas | moisture-resistant (anti-fungal) emulsion above the tile line; tiles to 2.1 m or the ceiling in the shower | practice |

**Colour planning**

- **60 / 30 / 10:** about 60 % dominant (walls, large floor), 30 % secondary (joinery, upholstery, curtains), 10 % accent (cushions, art, metal). The engine's `ACCENTS` carries the 10 %.
- **Light reflectance value (LRV):**
  - ceilings 80 or more;
  - main walls 60–80 in dark or north-lit rooms;
  - feature walls can drop to 10–30;
  - floors 20–40 sit well under light walls.

  Status: practice.
- **White is never pure white.** A warm off-white (LRV about 82–88, a touch of yellow or red) reads white beside warm woods and brass. A pure white wall looks blue and flat next to them, and it blows out in the SketchUp viewport.
- **Undertone:** warm whites with warm woods (oak, walnut, teak) and brass; cool whites with grey stone, chrome and black steel. Never mix a cool white wall with a warm white ceiling.
- **Ceiling:** the wall white or one tone lighter; darker than the walls only on purpose (a moody bedroom, a theatre).
- **Small rooms:** walls, ceiling and trim in one colour at different sheens (colour-drenching) removes the lines that make a room read small.

## Partitions and screens

| Type | Build | Use | Status |
|------|-------|-----|--------|
| Masonry | 115 mm brick or 100–150 mm AAC block, plastered both sides | wet rooms, anything carrying wall units or stone | practice |
| Drywall, standard | 70 mm GI C-studs at 600 mm centres in 72 mm head and floor channels, one 12.5 mm gypsum board each side, 50 mm mineral wool: 97 mm thick, about Rw 47 dB with acoustic board, heights to 3.6 m | bedrooms, studies | verified: [British Gypsum GypWall Single Frame](https://www.british-gypsum.com/specification/white-book-specification-selector/internal-partitions-walls) |
| Drywall, acoustic | two 12.5 mm boards each side, joints staggered, resilient bars, 50 mm wool: Rw 55 dB or more | theatre, master bedroom to living room | verified: same family (GypWall Resilient) |
| Board fixing | screws at 300 mm centres; a 10–15 mm deflection head under the slab; never carry boards across a structural movement joint | verified: same |
| Loads on drywall | wall cabinets, TVs and basins need a plywood or metal pattress between the studs, planned before boarding | practice |
| Glass | 10–12 mm toughened, floor channel and head channel or patch fittings; fluted (reeded) glass for privacy with light; film or ceramic frit for manifestation at 850–1000 and 1400–1600 mm | wet-dry bathroom split, study, pooja | practice (safety glazing: IS 2553) |
| Timber slat screen | 20 × 40 to 30 × 60 mm slats, the gap equal to the slat width or less, fixed floor to ceiling into a concealed channel | foyer screen, living–dining, bed backdrop | practice |
| Jali (CNC or cast) | 12–18 mm MDF, metal or stone lattice in a frame; 40–60 % open | pooja, foyer, balcony | practice |
| Sliding or pocket | top-hung track with a floor guide; a pocket needs double the leaf width of clear wall with no services | kitchen, dressing room | practice |

**Choosing:** a screen (slat, jali, fluted glass) divides without closing: use it where light and air must pass and privacy is only visual (foyer, pooja, dining). A partition for sound must be full height to the slab, sealed at the perimeter and mass-heavy: a slat screen does nothing for sound.

## Wall panelling

| Type | Dimensions | Where | Status |
|------|-----------|-------|--------|
| Wainscot (dado panelling) | height about 1/3 of the wall, cap included: 810–900 mm under a 2.7 m ceiling, 900–1200 mm under 3.0 m and above; never at the window-sill line (keep 75 mm or more apart) | dining, corridor, stair, foyer | secondary: [Bob Vila](https://www.bobvila.com/articles/wainscoting-height.md), [Metrie](https://www.metrie.com/the-finished-space/en-blog-how-high-should-wainscoting-be) |
| Picture-frame mouldings (boiserie) | 20–40 mm PU or timber moulding; frames 75–100 mm in from corners, skirting and cornice; upper frames tall, lower frames about 1/3; equal gaps of 75–100 mm between frames; frames centred on doors and windows | neoclassical living, dining, bedroom | practice |
| Board and batten | battens 40–70 mm wide at 300–450 mm centres on a flat board, a top rail at 1.2–1.5 m or full height | bedroom, children's room, corridor | practice |
| Fluted / reeded | half-round or square flutes 15–30 mm wide, MDF or solid timber, full height or behind the bed / TV; PU-lacquered or veneered | TV wall, bed back, reception | practice |
| Slatted timber (acoustic) | 27–40 mm slats with 13–15 mm gaps on black acoustic felt, panels 600 × 2400 mm | TV wall, study, theatre | practice |
| Veneer or laminate panels | 8–12 mm ply or MDF with 0.5–3 mm veneer, grooves of 4–6 mm between panels, panel widths 600–1200 mm, book-matched or sequence-matched grain | bed back, wardrobe wall, lobby | practice |
| Upholstered panels | 12 mm ply + 25–50 mm foam + fabric or leatherette, panels 400–600 mm wide, metal inlay strips 6–10 mm between | bed back, theatre | practice (in the engine: `FX.deco_panels`) |
| Stone or large-format tile | 15–20 mm stone on adhesive or mechanical clamps; book-matched slabs behind TV or in the foyer | feature wall, bath, lift lobby | practice |
| Louvered charcoal / WPC panels | 2900 × 120–160 mm planks, moisture-proof | damp walls, balconies, budget feature walls | practice |

**Rules that make panelling look designed**

- **One feature wall per room:** the bed head, the TV wall or the wall you see on entering. Never the window wall.
- **Align to the architecture:** joints land on door heads (2100), window heads and sills, switch plates (1200–1350) and socket lines (300), or clear them by 75 mm or more.
- **Odd number of bays;** a joint is never on the centre line of the bed or the TV: a panel is.
- **Skirting and cornice** continue across or die into the panelling cleanly: a 10 mm shadow gap is the modern detail.
- **Services first:** panelling goes on a 12 mm ply or 25 × 50 mm batten sub-frame, with conduits, AV backboxes and LED drivers reachable.
- **Lighting:** a grazing wash (a track or linear light 150–300 mm off the wall) makes fluting, mouldings and fabric read; flat frontal light kills them.

## Drawing presentation in the SketchUp viewport (without rendering)

- **Shading balance (tested here, 2026-11-10):** with the sun used for all shading, Light 85 / Dark 42 burnt off-white walls to pure white and left ceilings grey; 62 / 66 still burnt the sun-facing wall; 30 / 72 washed everything flat. Light 38 / Dark 64 with thin warm-dark edges (no profiles) keeps mouldings, panel joints and joinery readable. See `extension/architect_ai/style.rb`.
- **Materials:** no surface is pure white (255) or pure black; walls at about 235–242 warm, ceilings 245–248.
- **Texture scale** is real-world: a floor plank 120–190 mm wide, a marble vein spanning 600–1200 mm, a fabric weave under 5 mm.
- **Recessed fittings are recessed:** a downlight is a 75–90 mm disc flush with the ceiling, not a puck hanging under it.
- **Styling carries the drawing:** a rug anchoring every seating group (front legs on it), art sized 55–75 % of the furniture below it and centred 1450–1500 mm above the floor, sheers plus drapes, plants in corners, books and vessels in threes.
- **Camera:** eye 1.2–1.4 m, field of view 55–65°, two-point perspective, from a corner or doorway looking across the room's long diagonal toward the feature wall and the window. Never from behind a sofa back.
- **Scenes:** one per room, with the section cut and tags saved, so the model opens on a composed view.

## TV placement

| Item | Value | Status |
|------|-------|--------|
| Wall | the solid wall the main sofa (or the bed foot) faces; never the window wall (glare behind the screen) and never opposite a window without sheers (reflection) | practice |
| Not above | a door swing, a pooja unit or a cooking hob; over a fireplace only with a low mantel | practice |
| Screen centre height | living: 1000–1150 mm above the floor (seated eye about 1050); bedroom: 1200–1350 mm (viewed reclined, tilt 5–10°); never above 1500 mm | secondary (SMPTE / THX seated-eye rule) |
| Viewing distance | 1.5–2.5 × the screen diagonal for 4K; under 1.2 × is too near | secondary |
| Size from distance | 2.4 m → 55"; 3.0 m → 65"; 3.6 m → 75"; 4.3 m or more → 85" | practice (from the row above) |
| Horizontal angle | every main seat within 30° of the screen's axis | secondary |
| Wall composition | the TV centred on a panel (never on a joint), its panel or niche 200–300 mm wider than the screen on each side; a low floating console 300–450 mm high, 1.3–1.6 × the screen's width; storage or niches balance either side | practice |
| Services | a recessed back box behind the screen: 2 power + HDMI / data conduit to the console, 600 × 300 mm ply pattress in a drywall | practice |
| Living room without TV | a formal living room has none: the feature wall carries art or a niche wall, and the TV goes to the family lounge or theatre | practice |

## False ceilings: designs and when to use each

Clear height matters first: a habitable room needs 2.75 m (NBC); a full false ceiling costs 100–150 mm, a cove or tray 200–300 mm at its lowest edge. Under 2.75 m of slab height, use a perimeter-only or a part ceiling.

| Design | Build | Use | Status |
|--------|-------|-----|--------|
| Plain / flat | one level, 100–150 mm below the slab, recessed downlights, shadow gap (10–15 mm) at the wall instead of a cornice | corridors, kitchens, baths, modern rooms | practice |
| Peripheral (border / bulkhead) | a 450–750 mm wide band dropped 150–250 mm round the walls, the centre at slab height; downlights and AC grilles in the band | low rooms; rooms with a fan or chandelier in the centre | practice |
| Cove (tray) | the border as above with an upturned or recessed lip hiding an LED strip that washes the higher centre; lip 75–100 mm, cove width 150 mm or more for an even wash | living, dining, bedrooms: the default premium ceiling | practice (engine: `cove`) |
| Island (floating raft) | a central panel dropped 100–200 mm, held 300–600 mm off the walls, LED on its top edge washing the slab; rounded corners for a soft look | over a bed, a dining table or a seating group | practice |
| Coffered / grid | beams 100–150 mm deep at 900–1500 mm centres forming squares; a light in each coffer or a wash in each | large formal living and dining rooms with 3.0 m or more | practice |
| Rafters / slats | timber or MDF battens 40–60 × 60–100 mm at 150–300 mm centres on a dark painted soffit | a feature strip over a bed head, a dining table, a foyer | practice |
| Timber or veneer panel | veneered boards in a tray or over a zone | study, lounge, a bed-head band running up the wall onto the ceiling | practice |
| Stretch / backlit | translucent membrane or acrylic with LED behind | pooja, bath, a windowless foyer | practice |
| Curved / organic | flexible board on a curved frame, cove on the curve | a feature foyer or lounge | practice |

**Rules**

- **One idea per room:** the ceiling zones the plan below (a tray over the seating, a raft over the dining table), it does not decorate.
- **Align:** ceiling edges line up with walls, beams, the bed or the table. A raft is the size of the group below plus 150–300 mm.
- **Hide:** AC units and ducts (250–300 mm deep bulkhead), curtain pelmet pockets (150–200 mm wide at the window wall), sprinkler and speaker cut-outs.
- **Access:** a 600 × 600 mm panel at every AC unit and driver.
- **Colour:** white by default; a dark or timber ceiling only with 3.0 m or more and strong daylight.

## How many lights

**Method (lumen method):** fittings = area × target lux ÷ (lumens per fitting × 0.5 to 0.6). The 0.5–0.6 covers the room's utilisation and maintenance.

| Room | Target lux (ambient) | Rule of thumb with 7–9 W (600–800 lm) downlights |
|------|---------------------|--------------------------------------------------|
| Living, dining | 100–150 | 1 per 2.0–2.5 m², fewer with a cove |
| Bedroom | 50–100 | 1 per 3–4 m²: mostly cove and lamps |
| Kitchen | 300 (500 on the counter) | 1 per 1.2–1.5 m², plus under-cabinet strip |
| Bathroom | 150–200 (300 at the mirror) | 1 per 1.5 m², plus mirror light |
| Corridor, foyer | 100 | one every 1.2–1.5 m along the run |
| Study | 300 on the desk | 1 per 1.5–2 m² plus a desk lamp |

Status: secondary (IS 3646 / CIBSE-style targets as commonly quoted; verify per project).

**Layout rules**

- **Spacing:** downlight spacing about equal to (ceiling height − 0.75 m) × 1.0 to 1.2; the first row 450–600 mm off the wall (closer, 300 mm, to graze a feature wall).
- **Never a grid for its own sake:** place lights for what is below: over the coffee table, the counter edge (not behind the cook), the wardrobe doors, the art.
- **A cove counts:** a perimeter LED cove (8–14 W/m) gives the ambient layer of a living room or bedroom on its own; downlights then drop to accents (4–8 in a living room).
- **Layers in every room:** ambient (cove or downlights), task (pendant over the table or island, bedside, desk, mirror, under-cabinet), accent (track or wall washer on the feature wall, niche strip), decorative (chandelier, floor and table lamps).
- **Pendants:** 750–900 mm above a dining table top, 700–800 mm above an island; three small pendants or one linear over a 2.4 m table; bedside pendants 450–550 mm above the bedside top.
- **Circuits:** each layer on its own switch; dimmers in living, dining and bedrooms; 2700–3000 K throughout, CRI 90 or more.

## What makes an un-rendered SketchUp drawing look designed (the owner's 13 references, 2026-11-10)

- **Line and tone:** thin dark edges, no profiles, textured faces, a strong ambient with a soft sun, shadows on in axonometrics.
- **Section cuts:** clean white or solid black poche on thick walls; dollhouse and axonometric views beside eye-level ones.
- **Contrast in the palette:** a dark element in every view (walnut panelling, black frames, a charcoal ceiling or a dark stone) against the pale walls: beige on beige reads empty.
- **Wall rhythm:** panels divided by slim dark strips; recessed niches with shelves, a stone or mirror back and a few objects; half-height timber wainscot under paint; arches; one mural or textured panel behind the bed.
- **Ceiling:** a cove line, a raft with rounded corners, beams or a track: never a bare plane with a grid of spots.
- **Layered soft goods:** bed with duvet, runner, two rows of pillows and a bolster; a bench or ottomans at the foot; full-height sheers behind drapes; a rug large enough to take the whole group.
- **Objects:** books, vessels and branches in groups of three; a table lamp on every bedside; one large plant.
- **Floors with pattern:** herringbone timber, large-format stone with visible joints, a patterned tile in a study or foyer.
- **Curves:** rounded island ends, curved sofa, drum bedside tables, arched niches soften a rectilinear plan.
- **Drawing layers:** labels with leaders, overall dimensions, a material palette strip beside the view.

## Reading a reference image (room or furniture) into a design

What a designer reads from a photo, in order. A picture is reliable for **style, materials, colours, forms and composition**; it is never reliable for **sizes**, so the plan's dimensions always win and sizes come from the standards below.

**1. Style cues** (secondary: [Homes & Gardens](https://www.homesandgardens.com/interior-design/interior-design-styles-that-everyone-needs-to-know-about), [Apartment Therapy](https://apartmenttherapy.com/interior-design-styles-267905), [Planner 5D](https://planner5d.com/blog/interior-design-styles/)):

| Style (engine `style` / concept) | What gives it away in a photo |
|---|---|
| `modern` / modern_luxury | low track-arm sofas on plinths or hidden legs, large-format stone, black metal, big glass, no ornament; luxury adds marble, brass, fluting and a dark feature wall |
| `contemporary` / warm_contemporary | soft rounded forms, curved sofas, bouclé, warm greige, mixed woods, arches, layered neutrals |
| `scandinavian` / scandinavian_light | light oak, white walls, tapered round legs, wool and linen, plain flat ceilings, plants |
| `japandi` / japandi_calm | very low furniture, oak and dark-stained wood together, slatted screens, paper or linen lamps, irregular ceramics, muted earth tones, nothing on the walls |
| `industrial` / industrial_loft | exposed concrete, brick, black steel, leather, metal legs, open ducts and track lights |
| `mid_century` | splayed tapered legs, walnut, tufted seats, mustard / teal / rust accents, sputnik or globe lamps |
| `neoclassical` / classic_elegance / art_deco_neoclassical | symmetry, picture-frame mouldings, cornices, turned or fluted legs, marble, brass; Art Deco adds chevrons, fans, velvet, lacquer and mirror |
| modern_indian | warm wood, jali screens, brass, carved panels, rich jewel accents, a pooja niche |

**2. Surfaces:** floor (wood planks, herringbone, marble, large-format tile, concrete, carpet) and its tone; wall treatment (paint, wallpaper, wood or fluted panels, mouldings, stone, wainscot, niche shelving, upholstered panels); ceiling (flat, false, cove, island raft, beams, slats).

**3. The feature wall:** which wall carries the design (bed wall, TV wall, sofa wall) and its treatment. One per room.

**4. Furniture forms:** for each piece, its type, arm (track / rounded / none), base (legs or plinth) and leg style, shape (rectangular / round / curved), main material and tone.

**5. Lighting layers:** downlights, cove, track, pendant, floor lamp, table lamp, wall lights, chandelier.

**6. Colour:** measured from the pixels, never guessed: a 3–5 colour palette with shares (60 / 30 / 10).

**Standard sizes used in place of the photo's** (mm; secondary: [Bassett](https://www.bassettfurniture.com/standard-furniture-dimensions.html), [Castlery](https://www.castlery.com/us/blog/sofa-sizes-and-dimensions), [Asian Paints](https://www.beautifulhomes.asianpaints.com/blogs/furniture-standard-size)):

| Piece | Size | Notes |
|---|---|---|
| 3-seat sofa | 2100–2300 × 900–1000, seat 420–450 high | 2-seat 1500–1800 |
| Armchair | 750–950 × 750–950 | |
| Coffee table | ½–⅔ of the sofa length, 400–450 high | 360–460 from the sofa edge |
| Side table | 400–550, about arm height | |
| Dining table | 750 high; 6 seats 1500–1800 × 900; 8 seats 2100–2400 × 1000 | 250–300 seat-to-top |
| Dining chair | 450–550 wide, seat 450 high | 600 per diner along the table |
| Beds (India) | queen 1500 × 2000 mattress, king 1800 × 2000 | 600 or more beside each long side |
| Bedside | 450–550 wide, top 50–100 above the mattress | |

**Layout rules** (secondary: [Homes & Gardens: clearances](https://www.homesandgardens.com/interior-design/living-rooms/a-guide-to-living-room-clearances-measurements-and-spacing), [Apartment Therapy: layout measurements](https://www.apartmenttherapy.com/living-room-layouts-the-ideal-measurements-for-everything-in-the-room-206734)):

- main walkways 900;
- seats in a group 2.4–3.0 m apart;
- the rug takes at least the front legs of every seat, with 200 mm or more past the coffee table on every side.

**How the engine uses a reading** (`engine/architect_engine/vision.py`, AI5):

- **The local vision model reads the image:**
  - into a fixed form whose values are enums of what the engine knows;
  - the pixels give the colours;
  - the reading becomes design-spec edits (style, concept, floor, walls, ceiling, panels), validated like any other edit.
- **For a single piece of furniture:** a generator template with parameters (arm, legs, shape, headboard, materials), built at standard size.
- **Whatever the form or the engine cannot express** (a curved island ceiling, a chevron floor) is reported, not invented.

## Sources not yet studied (next loops)

- SketchUp official help: Solid Tools, Outliner, Tags, Scenes, Section Planes, LayOut.
- YQArch workflow: plugin documentation.
- Blender Cycles manual: light paths, exposure, AgX.
- Poly Haven texture scale data.
