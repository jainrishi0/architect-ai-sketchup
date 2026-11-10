# Premium 3BHK: Art Deco with Neoclassical accents (plan v5)

This is a design exercise from 2026-11-10, designed from scratch rather than from an existing drawing, on a single floor.

- **Source of truth:** `tools/premium_3bhk.py`. It holds the plan data and 105 automated plan checks.
- **Build:** `tools/house_from_plan.py tmp/premium_3bhk/plan tmp/premium_3bhk/design.json`, then the SketchUp `-House` mode.
- **Concept:** `art_deco_neoclassical` in `engine/architect_engine/concepts.py`.

## 1. Brief

| Asked for | Where it is |
|---|---|
| 3 bedrooms, each with an en-suite and a walk-in wardrobe | Every suite runs corridor → dressing room → bedroom, with the bath off the dressing room. The master bath also opens from the bedroom. |
| A spacious kitchen with an island and a breakfast bar | Kitchen 32.7 m², closed. A 3 m island has its breakfast bar inside the kitchen, and a hob wall stands between the two windows. |
| Dedicated dining | Dining 23.9 m² on the south-east corner, with windows on two sides. It has glazed doors to the living room, a service door to the kitchen, and a sideboard wall. It seats 10. |
| An expansive living room | Living 56.9 m², closed to the gallery. A solid west feature wall with the formal group facing it, a reading corner and a bar console. |
| A private home theatre | Theatre 25.2 m², built room-in-room with 300 mm walls. It sits on the north side behind a sound lock. |
| Art Deco with Neoclassical accents | See section 6. |
| The owner's rules: no room opening at the entrance, no lobbies for the bedrooms, a single floor | The foyer has only the front door and the open way into the reception hall. There are no lobbies. The plan is one floor. |

**Size:** carpet area 368 m² (3,958 sq ft) on a 25 × 16 m footprint. Floor to ceiling is 3.0 m.

## 2. Zoning

```
 north (y = 16 m): entry from the lift lobby at x = 18.4 m; service door at x = 20.65 m
 +-----------+-------------+---------------+-----+-------+-----+------+--------+
 | Bedroom 2 | Bedroom 3   | Home theatre  | AV  | Foyer |Util-|Store |Staff WC|
 | 25.0      | 24.9        | 25.2          +-----+  8.8  |ity  +------+--------+
 +--+---+----+---+---+-----+  (screen N)   |Pwdr |       |     | Staff room 8.6 |
 |B2|B2 |Corr|B3 |B3 |     |               +-----+-------+-----+----------------+
 |ba|dr |idor|dr |ba |     +--+ sound lock | Reception hall    |                |
 +--+---+    +---+---+-----+--+------------+ 15.1  (pooja)    | Kitchen 32.7   |
 |Master|dr  |] Gallery (glazed doors to reception)  ]          | island + bar   |
 | bath |+vty+---------+-------------------------------+--------+----------------+
 |      |    | Library | Living room 56.9               | Dining 23.9           |
 +------+----+  26.2   | (west feature wall)             | 10 seats              |
 | Master bedroom 32.8 |                                |                        |
 +---------------------+--------------------------------+------------------------+
 south (y = 0): living, dining, library and master bedroom all face south
```

**Zones, by depth from the front door.** Depth counts the rooms crossed, with the foyer at 1.

- **Public (depths 1–4).** The foyer opens on the reception hall, which distributes to:
  - the living room (south, open);
  - the gallery (glazed doors);
  - the kitchen (a solid door);
  - the powder room.

  The dining room is off the living room.
- **Service (depths 3–6).** The kitchen opens to the utility, which has its own service door from the lobby. The staff room has its own WC.
- **Semi-private (depths 4–6).** Off the gallery: the library (beside the master suite, a quiet buffer), and the theatre through its sound lock.
- **Private (depths 4–6).** A privacy door at the gallery leads to the bedroom corridor. It has no dead ends: the south end became the master's vanity room.
- **Separation.** There is no all-open path from the kitchen or living room to the bedroom wing; a door is always closed between them (checked).
- **The entrance axis.** At x = 18.4 m the axis runs from the front door through the foyer, the reception hall and the living room to the south window. No tall piece stands on it.

## 3. Room schedule

All dimensions are clear interior, in mm.

| Room | Zone | Clear size | m² | Depth |
|---|---|---|---|---|
| Foyer | public | 2050 × 4310 | 8.8 | 1 |
| Reception hall | public | 3475 × 4350 | 15.1 | 2 |
| Powder room | public | 1275 × 2150 | 2.7 | 3 |
| Gallery | public | 8650 × 1275 | 11.0 | 3 |
| Living room | public | 8350 × 6810 | 56.9 | 3 |
| Dining | public | 5310 × 4510 | 23.9 | 4 |
| Library | semi-private | 3850 × 6810 | 26.2 | 4 |
| Kitchen | service | 5310 × 6150 | 32.7 | 3 |
| Utility | service | 1650 × 4810 | 7.9 | 4 |
| Staff room | service | 3510 × 2450 | 8.6 | 5 |
| Staff WC | service | 1810 × 2210 | 4.0 | 6 |
| Store | service | 1550 × 2210 | 3.4 | 5 |
| Home theatre | semi-private | 3500 × 7200 | 25.2 | 5 |
| Theatre sound lock | semi-private | 1575 × 1475 | 2.3 | 4 |
| AV and store room | semi-private | 1275 × 2010 | 2.6 | 6 |
| Bedroom corridor | private | 1350 × 4550 | 6.1 | 4 |
| Master bedroom | private | 6810 × 4810 | 32.8 | 6 |
| Master dressing + vanity | private | 2350 × 3350 + 1350 × 1650 | 7.9 + 2.2 | 5–6 |
| Master bath | private | 2810 × 3350 | 9.4 | 6 |
| Bedroom 2 / dressing / bath | private | 5810 × 4310 / 2350 × 2850 / 2810 × 2850 | 25.0 / 6.7 / 8.0 | 6 / 5 / 6 |
| Bedroom 3 / dressing / bath | private | 5775 × 4310 / 2150 × 2850 / 2475 × 2850 | 24.9 / 6.1 / 7.1 | 6 / 5 / 6 |

Circulation (foyer, reception, gallery, corridor and sound lock) takes 11.8 % of the carpet area.

## 4. Verification

### 4.1 Plan checks: 105 of 105 pass

`tools/premium_3bhk.py` writes `tmp/premium_3bhk/checks.json`. The checks cover:

- **Sizes:**
  - NBC minimums for habitable rooms, kitchen and baths;
  - the staff room at 7.5 m² or more and 2.1 m wide or more.
- **The brief:**
  - living room of 50 m² or more;
  - master bath fits a tub and a double vanity (room size only; the tub is not modelled, see section 9);
  - every bath has a WC, a basin and a shower drawn in it;
  - secondary baths fit a shower;
  - walk-in hanging runs: master 4.75 m (at least 4.5 m), bedroom 2 3.95 m and bedroom 3 3.1 m (at least 3.0 m).
- **Hierarchy:** the master bedroom is the largest bedroom; dining is no larger than the kitchen or any bedroom.
- **Doors:**
  - widths;
  - a nib of at least 100 mm to every corner;
  - 600 mm clear on both faces.
- **Windows:** in the envelope; daylight of at least 1/10 of the floor area in every habitable room.
- **Zoning:**
  - reachability; bedrooms deeper than every public room;
  - bedrooms reached without crossing the living room, dining room or kitchen;
  - the theatre reached without passing the privacy door, through a sound lock;
  - the staff route to the kitchen through the service door;
  - the powder room off the reception hall;
  - **no room opens off the foyer**;
  - **the theatre is off the prime south façade**;
  - **a closed door between the kitchen or living room and the bedroom wing**;
  - no bathroom opens to a living room, dining room or kitchen.
- **Planning:**
  - no suite lobbies;
  - **no corridor dead ends**;
  - **the gallery does not open into the living room**;
  - **the kitchen is a closed room**.
- **Services:** every wet room pairs with another or has its own shaft.
- **Acoustics:** bed heads only on outer or buffer walls.
- **Beds:** at least 600 mm on both long sides.
- **Theatre:**
  - 300 mm walls;
  - rows centred on the screen;
  - **front row at least 1.1 × the screen width away (2.4 m for a 2.2 m screen; seated eyes at 2.7 m and 4.6 m)**;
  - **at least 900 mm of legroom between rows**;
  - **an aisle of at least 900 mm (1.1 m)**.
- **Kitchen:** an aisle of at least 1070 mm.
- **Structure:** spans of 8 m or less, along both axes.
- **Doors (v5):** an open passage also keeps 600 mm clear on both faces; no two leaves sweep the same floor; no leaf sweeps furniture.
- **Kitchen (v5):** at least 1000 mm round both ends of the island.
- **Ventilation (v5):** every bath without a window has its own shaft for a mechanical exhaust.
- **Circulation:** at most 15 %.

The checks in bold were added in v3 to v5 for faults found in review.

### 4.2 Engine QA: 27 rules

Every rule passes except two informational notes:

- **DEC-001** lists the decor the engine added.
- **CEL-001** reports where a cove stops at a passage beam, and two rooms too narrow for a cove. Both are by design.

Fixed along the way:

- A sound lock that was too small.
- Door swings blocked by a wardrobe, a WC and a dining chair.
- The vanity room's lighting: the engine now gives a room too small for its light count brighter downlights.
- **An engine bug:** two columns at mid-wall T-junctions split the theatre in two (a false opening detected between the column nubs). The engine now trusts a plan's own complete list of openings.

## 5. Review and revisions

**v2, from the owner** ("still issues with layout and space planning") **and my own critique, became v3:**

- The windowless theatre took the middle of the south façade. It moved to the north side, behind the gallery.
- The 28 m² foyer was a dead hall with rooms opening off it. Now a compact foyer has no side doors.
- The staff room was 4.3 m², below the NBC minimum for a habitable room. It is now 8.6 m² with its own WC.
- The breakfast bar looked into the lounge across an open 2.5 m gap. The kitchen is now closed.
- A buffer room now separates the master suite from the living room.

**v3, after an independent planner's review (15 points), became v4:**

| Review point | v4 |
|---|---|
| Kitchen smell and noise path through the open reception and gallery to the bedrooms | A solid 900 mm kitchen door; glazed doors between reception and gallery (checked: no all-open path) |
| Gallery open 3.9 m into the living room: no focal wall, and the bedroom doors visible from the sofa | The opening is closed. The living room is entered only from the reception hall. Its solid west wall is the Art Deco feature wall, with the formal group facing it. |
| Bedroom corridor had two dead ends, and the dressing-room doors faced each other | The south stub became the master's vanity room. Bedroom 2's door moved north. Checked: no dead end. |
| Theatre front row 2.3 m from a 2.7 m screen, 650 mm aisles | A 2.2 m screen. Seated eyes at 2.7 m and 4.6 m from it. A 1.1 m aisle. The sound lock is in the corner. |
| Theatre plumbing on the theatre walls | The bedroom 3 basin moved to the south wall. A full-height duct serves the internal bath. |
| Staff WC without a window, and the store reached through the staff room | The staff WC is the staff room's own and is on the façade with a window. The store opens off the utility. |
| No hob wall in the kitchen, and the island too small for the room | Windows re-sited to leave a 2.35 m hob wall. The island is 3 m. The dining door is off the island line. |
| Living room had one seating group, with its TV back to back with the lounge TV | A formal group on the feature wall, a reading corner and a bar console. No TV (the theatre carries it). |
| Dining not dedicated: open 2.9 m, a chair on the service axis, no sideboard | Glazed 1.5 m doors. A 10-seat table. The service door is off the table axis. A sideboard wall. |
| Master suite not premium enough: bath only through the dressing room | The bath also opens from the bedroom. A vanity room is added. (v5: its wardrobe blocked the way in; fixed.) |
| The lounge beside the master bedroom was noisy | It became a library, a quiet buffer. |
| Columns off grid, and a column in the corridor | (15.5, 0) moved to (15.8, 0) on its grid line. The corridor column moved to the corner at (5.5, 11.5). |
| No balcony or deck | Not modelled: the engine has no balcony object. Specified in section 9. |

**v4, after a second independent review (18 points), became v5.** The reviewer recomputed the geometry from the plan data; the points that held up:

| Review point | v5 |
|---|---|
| The master vanity room was unreachable: a wardrobe stood 100 mm in front of its open way | The wardrobe is cut to 600 mm, the way in is 900 mm clear, and a second wardrobe stands inside the vanity room. A check now keeps 600 mm clear in front of open passages too. |
| The island left a 525 mm dead-end aisle at its north end | The island moved 1 m south: 1.6 m and 1.5 m round its ends (checked). |
| Baths drawn with only a WC and a basin; three showers failed to fit | A shower is drawn in every bath (the engine builds the plan's own shower), and each bath is checked for WC, basin and shower. |
| Internal baths without ventilation | Every bath without a window has its own exhaust shaft (checked). The powder room was rearranged: WC on the shaft wall, basin off the theatre wall, door opening out. |
| Theatre rows 550 mm apart | 950 mm of legroom (checked). |
| Door leaves sweeping each other (master bath; utility and staff room) | Master bath door from the bedroom moved west; the staff room door now opens inward, clear of the bed. Checked for every pair of leaves. |
| Bedroom 2 and 3 dressing-room doors facing each other | Bedroom 3's door moved south and narrowed to 800 mm; the openings no longer overlap. |
| Library seating did not fit (50 mm between chairs and table) | Sofa and coffee table moved: 400 mm and 450 mm clear. |
| Living armchairs in front of the French windows; the group too spread | Armchairs pulled to 250 mm from the coffee table, clear of the windows. The reading corner moved 1.1 m in from the glass. |
| Sideboard and pooja console overlapping the wall finish | Pulled clear; the pooja console shortened so the powder room door has room. |
| Foyer with no arrival moment | A console on the west wall facing the shoe cabinet. |
| Structural grid irregular; doc claimed an 8 m span | Columns added on the x = 7 m line; spans checked along both axes; section 7 rewritten. |
| Doc claims that were wrong (hanging 4.6 m, "independent of the frame", utility beside the staff WC) | Corrected. |

Not taken: the utility is still a passage (no washer generator), and there is still no balcony (section 9). The kitchen work triangle depends on where the generator puts the fridge, so it is not checked.

## 6. Interior specification: Art Deco with Neoclassical accents

### 6.1 Palette and materials

**Neoclassical base.** Warm white walls (`paint_warm_white`) with applied mouldings: a dado rail at 900 mm, and framed lower and upper panels with 30 mm frames standing 12 mm proud.

**Art Deco layer.** One feature wall per main room:

- full-height upholstered panels about 600 mm wide, 25 mm proud, with 12 mm reveals;
- a polished brass inlay strip in every vertical reveal;
- a horizontal joint at two-thirds of the height.

**Floors.**

- Beige marble in the public rooms (warmer than Statuario, after the owner's reference); Statuario in the kitchen.
- Dark parquet in the bedrooms.
- Black marble in the bathrooms, with Statuario walls to 1200 mm.

**Theatre.** Charcoal fabric walls and wool carpet.

**Accents.**

- Ivory bouclé and beige linen upholstery; a tan leather throw on the beds.
- Walnut joinery.
- Brushed brass: inlays, bar stools, handles.
- Black-metal track lights.

**Skirting.** Rounded, 150 mm, painted to match the wall.

### 6.2 Wall panelling elevations

The engine places panelling with these rules:

- every free wall span of 1 m or more gets panelling;
- panelling stops 100 mm short of corners;
- it stops 120 mm short of doors, windows and passages;
- it stops 50 mm short of tall joinery;
- low pieces (sofas, beds, consoles) stand in front of it.

Typical elevation, from the floor up:

1. 150 mm skirting.
2. Lower framed panels.
3. 50 mm dado rail at 900 mm.
4. A 150 mm gap.
5. Tall upper framed panels.
6. A 200 mm cornice zone.

The feature wall is chosen per room. In a bedroom it is the span behind the bed head; elsewhere it is the longest free span.

### 6.3 False ceilings

| Room | Ceiling |
|---|---|
| Living, dining, foyer, gallery | A perimeter cove 500 mm wide with a 260 mm drop. It holds a warm 2700 K LED strip and lights the centre field. |
| Bedrooms | A 420 mm cove with a 220 mm drop. A magnetic track 1 m in front of the feature wall washes the panels, as in the reference. |
| Theatre | A 200 mm acoustic false ceiling on a resilient-channel GI frame, with fabric-wrapped absorber panels. A star-field fibre optic is an option. |
| Bathrooms | A flat 120 mm drop: moisture-resistant board on a GI frame, with an access panel at the exhaust and the trap. |
| Corridor, kitchen | Flat. Downlights on the kitchen run and pendants over the island. |

### 6.4 Bespoke furniture schedule

| Room | Pieces |
|---|---|
| Living | A formal group facing the west feature wall: a 3 m sofa, a coffee table, two armchairs facing each other, side tables, a floor lamp. A reading chair and side table at the south-east window. A 2 m bar console on the east wall. No TV. |
| Library | A reading sofa, two armchairs and a coffee table. A desk under the south window. A full-height book wall on the west wall. |
| Reception hall | The pooja unit (a console) on the theatre wall, facing east. |
| Dining | A 10-seat table (3.0 × 1.1 m) on the room's long axis. A 1.8 m sideboard on the north wall. |
| Kitchen | A run on the east wall, with the hob between the windows and the sink under one. A 3 m island with a marble top and brass stools on its west side. Tall units on the west wall. |
| Foyer | A shoe and coat cabinet on the east wall, clear of the entrance axis. |
| Theatre | A 2.2 m screen on the north wall. Two rows of 3 recliners, the back row on a 300 mm riser. A 1.1 m aisle on the east side. |
| Master suite | A king bed on the outer (west) wall, with bedsides. Two armchairs and a side table at the south window. 4.75 m of hanging across the dressing room and the vanity room. |
| Bedrooms 2 and 3 | A queen bed on an outer wall, bedsides, a desk and a chair under the north window. 3.95 m (bedroom 2) and 3.1 m (bedroom 3) of hanging in the dressing room. |
| Staff room | A single bed. |

### 6.5 Lighting layers

1. **Ambient:** coves, plus downlights where there is no cove.
2. **Accent:** tracks washing the feature walls, and LED strips in shelf niches.
3. **Task:** pendants over the island and the dining table, reading lamps, and vanity mirror lights.
4. **Decorative:** table and floor lamps.
5. **Theatre:** dimmable step lights and a cove only, with no light on the screen wall.

### 6.6 Kitchen and baths

**Kitchen.**

- A 600 mm deep run with a 1070 mm aisle to the island.
- Tall units at the ends of the run.
- The sink under the 1050 mm sill window.
- The hob on the run with a hood. The island carries no hob.

**Master bath.**

- A freestanding tub (specified, not modelled: no tub generator yet).
- A 1.8 m double vanity. The model clamps it to the generator's 1200 mm maximum (section 9).
- A WC in its own niche.
- A 1.0 m walk-in shower in the north-west corner (modelled).

**Secondary baths.** A 900 mm walk-in shower, a WC and a vanity, all modelled. Bedroom 2's bath has a high window; bedroom 3's bath and the powder room are internal, with mechanical exhaust up their own shafts. The staff WC has an 800 mm shower and a window.

### 6.7 MEP

- **Wet rooms pair across walls:**
  - the master bath sits beside the bedroom 2 bath line;
  - the kitchen sits beside the utility;
  - the utility sits beside the store and the staff room; the staff WC stacks with the store wall.
- **Shafts:** two dedicated shafts, one for the bedroom 3 bath and one for the powder room.
- **AC:** ducted, concealed in the coves. Return grilles sit in the cove face, which keeps the ceilings clean.

## 7. Structure

- **Columns:** 450 × 450 RCC on lines y = 0, 7, 11.5 and 16 m. The longest span is 7 m. The south bays are a regular grid (x = 0, 7, 11, 15.8, 19.5, 25 m). The north bays are not: x = 5.5 / 6 and 12 m follow the bedroom and theatre walls, so beams there transfer onto the x = 7 m line (added in v5) and the 11 m line ends at y = 7 m. A structural engineer must confirm the frame.
- **Living room:** the 15.8 m line puts a 7 m beam across the living ceiling. It is expressed as a coffer between the two seating zones, not hidden.
- **Beams:** these sit over the passages and are expressed as bulkheads, which is why the cove returns there (CEL-001).
- **Theatre:** its 300 mm walls are two leaves. Four columns stand in the outer leaf; the inner leaf, the ceiling and the riser sit on resilient mounts and never touch the frame.

## 8. Viewport and render target

The owner's reference is a bedroom by avadaspace, drafted in SketchUp and rendered in D5.

**The SketchUp draft should:**

- show no edge lines (the style now turns edges off; see `VIEWPORT_NOTES.md` for the four passes);
- show real textures on every surface;
- use soft shadows.

**Renders should be warm and moody:**

- LED niches;
- daylight through sheer curtains;
- a dark ceiling;
- a rich timber floor.

## 9. Limitations (honest)

- **Balcony and AC ledge:** not modelled, because the engine has no balcony object. They belong on the south face off the living room and the master bedroom.
- **Tub, washer and laundry sink:** no generator for them; the utility is drawn as a passage with its service door, and the laundry fit-out is in the specification only.
- **Kitchen run:** the generator places the sink, hob, fridge and tall units, so the work triangle is not checked by the plan.
- **Double vanity:** the master's 1.8 m double vanity is built as 1200 mm. The engine clamps it to the generator's range and notes this in the build report.
- **Theatre riser and acoustic panels:** in the specification only, not modelled.
- **Coves:** they stop at passage beams; this is CEL-001, informational.
- **Code compliance:** the NBC figures come from secondary sources. A licensed architect must check compliance for a real project.
