# Premium 3BHK: Art Deco with Neoclassical accents

This is a design exercise from 2026-11-10, designed from scratch rather than from an existing drawing.

- **Source of truth:** `tools/premium_3bhk.py`. It holds the plan data and 81 automated plan checks.
- **Build:** `tools/house_from_plan.py tmp/premium_3bhk/plan tmp/premium_3bhk/design.json`, then the SketchUp `-House` mode.
- **Concept:** `art_deco_neoclassical` in `engine/architect_engine/concepts.py`.

## 1. Brief

| Asked for | Where it is |
|---|---|
| 3 bedrooms, each with an en-suite and a walk-in wardrobe | Every suite runs corridor → dressing room → bedroom. The bath opens off the dressing room. |
| A spacious kitchen with an island and a breakfast bar | Kitchen 24.2 m². A 2.4 m island has its bar facing the family lounge through a 2.5 m opening. |
| Dedicated dining | Dining 20.2 m² on the south-east corner, with windows on two sides. It is linked to the kitchen by a 1.8 m double door. |
| An expansive living room | Living 52.9 m² plus the family lounge and bar 18.7 m², making 71.6 m² of connected living. |
| A private home theatre | Theatre 28.1 m², built room-in-room with 300 mm walls. It is entered through a sound lock off the gallery. |
| Art Deco with Neoclassical accents | See section 5. |

**Size:** carpet area 353 m² (3,803 sq ft) on a 24 × 16 m footprint. Floor to ceiling is 3.0 m.

## 2. Zoning

```
 north (y = 16 m)
 +---------------+---------------+-----------+---------+------+-----+-------+
 | Bedroom 2     | Bedroom 3     |  Foyer    | Powder  |Pantry|Util-| Staff |
 | 25.0          | 25.2          |  28.1     | Cloak   |      |ity  | WC    |
 +-----+---------+---------+-----+  (entry   +---------+------+-----+ Staff |
 |B2 bath|B2 dress|B3 dress|B3 bath  axis)   |  Family lounge  |       room  |
 +-----+---------+---------+-----+-----------+  and bar        | Kitchen     |
 | Master bath |  Corridor (private) ] Gallery                 | + island    |
 |       +-----------------+------+----------+-----------------+             |
 |       | Master dressing |Theatre  |sound  |                 +-------------+
 |       +-----------------+  28.1   |lock   |  Living 52.9    |  Dining     |
 | Master bedroom 31.9     |  room-in-room   |                 |  20.2       |
 +-------------------------+-----------------+-----------------+-------------+
 south (y = 0)          main glazing: living, dining, master
```

**Three zones, by depth from the front door.** Depth counts the rooms crossed, with the foyer at 1.

- **Public, depth 1–4.** The foyer opens on a gallery, which opens on to the living room, the family lounge and the theatre's sound lock. The powder room and the cloak store open off the foyer, so guests never enter the private wing.
- **Service, depths 4–6.** The kitchen, pantry, utility, staff room and staff WC have their own service door to the utility. Staff reach the kitchen without crossing the living or dining rooms.
- **Private, depth 3–5.** A privacy door at the gallery leads to the bedroom corridor. Each suite's dressing room is its threshold: the corridor leads to the dressing room, which leads to the bedroom. The bath opens off the dressing room only.
- **The entrance axis.** At x = 14 m the axis runs from the front door through the foyer and gallery to the living room's south window. No tall piece stands on it. This is checked.

## 3. Room schedule

All dimensions are clear interior, in mm, measured wall face to wall face.

| Room | Clear size | m² | Depth |
|---|---|---|---|
| Foyer | 3850 × 7310 | 28.1 | 1 |
| Gallery | 5350 × 1275 | 6.8 | 2 |
| Living room | 7775 × 6810 | 52.9 | 3 |
| Family lounge and bar | 3850 × 4850 | 18.7 | 3 |
| Dining | 3810 × 5310 | 20.2 | 4 |
| Powder room | 1850 × 2350 | 4.3 | 2 |
| Cloak and store | 1850 × 1310 | 2.4 | 2 |
| Kitchen | 3810 × 6350 | 24.2 | 4 |
| Pantry | 1850 × 3810 | 7.0 | 4 |
| Utility | 1650 × 3810 | 6.3 | 5 |
| Staff room | 2010 × 2150 | 4.3 | 6 |
| Staff WC | 2010 × 1510 | 3.0 | 6 |
| Home theatre | 4200 × 6700 | 28.1 | 4 |
| Theatre sound lock | 1775 × 1475 | 2.6 | 3 |
| Bedroom corridor | 7350 × 1275 | 9.4 | 3 |
| Master bedroom | 7235 × 4410 | 31.9 | 5 |
| Master dressing | 4275 × 2250 | 9.6 | 4 |
| Master bath | 2810 × 3750 | 10.5 | 5 |
| Bedroom 2 / 3 | about 5830 × 4310 | 25.0 / 25.2 | 5 |
| Bedroom 2 / 3 dressing | 3150 × 2850 | 9.0 | 4 |
| Bedroom 2 / 3 bath | about 2530 × 2850 | 7.2 / 7.3 | 5 |

Circulation (foyer, gallery, corridor and sound lock) takes 13.4 % of the carpet area. The check limit is 15 %. The foyer is deliberately generous: it is the reception hall.

## 4. Verification

### 4.1 Plan checks: 81 of 81 pass

`tools/premium_3bhk.py` writes `tmp/premium_3bhk/checks.json`. The checks cover:

- **Sizes:** the NBC 2016 minimum for every habitable room, kitchen and bath.
- **The brief:** expansive living; master bath at least 3.0 × 2.7 m; secondary baths at least 2.4 × 2.7 m; hanging runs of at least 4.5 m in the master and 3 m in the other suites; no suite lobbies.
- **Hierarchy:** the master bedroom is the largest bedroom, and the dining room is no larger than the kitchen or any bedroom.
- **Doors:**
  - widths: entrance at least 1000 mm, bedrooms 900, baths 750;
  - a nib of at least 100 mm to every corner, in both rooms;
  - 600 mm clear on both faces.
- **Windows:**
  - every window sits in the envelope;
  - every habitable room has glazing of at least 1/10 of its floor area;
  - the theatre has none, by design.
- **Zoning graph:**
  - every room is reachable from the entrance;
  - bedrooms sit deeper than every public room;
  - bedrooms are reached without crossing the living room, lounge, dining room or kitchen;
  - the theatre is reached without passing the privacy door;
  - staff reach the kitchen from the service door;
  - the powder room opens off the foyer;
  - no bathroom opens to a living space;
  - the theatre has a sound lock, with two doors in series;
  - each suite follows the corridor → dressing → bedroom sequence, with the bath off the dressing room.
- **Services:** every wet room pairs with another on a shared wall or has its own shaft.
- **Acoustics:** no bed head stands on a bedroom wall or a wet wall.
- **Beds:** at least 600 mm of access along both long sides.
- **Theatre:** 300 mm walls; a screen of at least 2.7 m; every row centred on the screen to within 400 mm.
- **Kitchen:** the aisle between the run and the island is at least 1070 mm (NKBA, one cook).
- **Structure:** every column span is 8 m or less.

### 4.2 Engine QA: 27 rules

- **Passing:** all rules except two informational ones.
- **DEC-001** (informational) lists decor the engine added: art, plants and a mirror.
- **CEL-001** (informational) reports four rooms where a cove cannot run under an open passage's beam (2.4 m head). That beam is the real structure. The cove stops and returns at the beam, which is how it is built on site.
- **Fixed along the way:**
  - the sound lock was 1.7 m² (ROM-002) and is now 2.6 m²;
  - a wardrobe sat in the master door's swing;
  - a basin sat in the powder-room door's swing;
  - the staff room and staff WC doors now swing out into the utility, because a bed and a WC left no clear swing inside.

## 5. Review and revisions

An independent reviewer (a separate AI agent) critiqued v1. Here is each finding and what v2 did about it.

| v1 problem | v2 resolution |
|---|---|
| Theatre had 150 mm walls, no sound lock, a small screen and an off-axis back row | 300 mm room-in-room walls (double stud, insulated cavity). A 2.6 m² sound lock. A 2.7 m screen, with both rows centred on it (checked). |
| Baths too small for a shower | Secondary baths are 2.5 × 2.85 m, enough for a 900 × 1200 shower beside the WC and vanity. The master bath is 2.8 × 3.75 m, with a tub and a double vanity in the specification. |
| Walk-ins had short hanging runs | Dressing rooms are 9–9.6 m². Hanging runs are 4.6 m in each secondary suite and 4.9 m in the master (checked). |
| Dining had no window | Dining is on the south-east corner, with south and east windows. |
| Kitchen was open 3.6 m to the dining room | The kitchen is closed to the dining room by a 1.8 m double door. Its open side faces the family lounge, where the breakfast bar sits. |
| Pantry opened only to the dining room | The pantry opens to the family lounge (bar stock) and to the utility (deliveries). |
| Beds had less than 600 mm access on one side | Both long sides of every double bed now have at least 600 mm (checked). |
| Bed heads backed onto wet walls | The master's bed head is on the dressing-room wall (a buffer). Bedroom 2's is on the outer wall. Bedroom 3's is on the lined foyer wall (checked). |
| Master had no sitting area | A pair of armchairs and a side table sit at the south window. |
| Living had an empty south-east quadrant | A reading chair and side table stand at the south window and a plant in the corner. The dining room is beyond the 3.2 m opening. |
| No balcony, AC ledge, staff room, pooja or foyer storage | Added a staff room and WC, a service door, a pooja console in the foyer, a 3 m shoe and coat cabinet, and a cloak store. Balcony and AC ledge: see section 9. |
| Entry axis ended on an armchair | The axis is clear to the living window (checked). |
| Transfer beams and columns needed | A 450 × 450 RCC column grid stands in the walls, with spans of 8 m or less (checked). |
| My own critique: suite lobbies wasted space | Lobbies are removed. The dressing room is now the threshold. |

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
| Living | A 3-seat sofa facing the TV wall (the theatre's acoustic wall). Two armchairs facing each other across the coffee table. Side tables, a floor lamp, and a reading chair and a plant in the south-east corner. |
| Family lounge and bar | A loveseat, an armchair and a coffee table. A 1.9 m bar unit on the north wall. |
| Dining | An 8-seat table (2.4 × 1.0 m) on the room's long axis. |
| Kitchen | A run on the east wall with the sink under the window. A 2.4 m island with a marble top and a breakfast bar for brass stools on the lounge side. |
| Foyer | A 3 m shoe and coat cabinet. A pooja console. A plant. |
| Theatre | A 2.7 m screen wall. Two 3-seat rows, the back row on a 300 mm riser. |
| Master suite | A king bed on the dressing-room wall, with bedsides. Two armchairs and a side table at the window. A full-height wardrobe on the theatre wall, which doubles as a sound buffer. 4.9 m of hanging in the dressing room. |
| Bedrooms 2 and 3 | A queen bed, bedsides, a desk and a chair under the north window. 4.6 m of hanging in the dressing room. |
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

- A freestanding tub.
- A 1.8 m double vanity. The model clamps it to the generator's 1200 mm maximum (section 9).
- A WC in its own niche.
- A walk-in shower.

**Secondary baths.** A 900 × 1200 shower, a WC, a 1200 vanity, and a high window.

### 6.7 MEP

- **Wet rooms pair across walls:**
  - the master bath sits beside the bedroom 2 bath line;
  - the kitchen sits beside the utility;
  - the utility sits beside the staff WC and pantry.
- **Shafts:** two dedicated shafts, one for the bedroom 3 bath and one for the powder room.
- **AC:** ducted, concealed in the coves. Return grilles sit in the cove face, which keeps the ceilings clean.

## 7. Structure

- **Columns:** 450 × 450 RCC, at the frame junctions on grid lines y = 0, 7, 11.5, 12 and 16 m. The longest span is 8 m (the living room).
- **Beams:** these sit over the passages and are expressed as bulkheads, which is why the cove returns there (CEL-001).
- **Theatre:** its 300 mm walls are a double stud on resilient isolation, independent of the RCC frame.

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
- **Double vanity:** the master's 1.8 m double vanity is built as 1200 mm. The engine clamps it to the generator's range and notes this in the build report.
- **Theatre riser and acoustic panels:** in the specification only, not modelled.
- **Coves:** they stop at passage beams; this is CEL-001, informational.
- **Code compliance:** the NBC figures come from secondary sources. A licensed architect must check compliance for a real project.
