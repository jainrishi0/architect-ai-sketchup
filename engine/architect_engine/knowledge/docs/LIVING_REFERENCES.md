# Living and dining references: what the owner's set teaches

On 2026-11-15 the owner sent 34 living, dining and foyer images.
- **Where they are:** `A:\AUTO CAD\references\living-dining\2026-11-15\liv_01..liv_34.jpg`. They stay on the owner's drive and are never committed.
- **What this file holds:** our own notes. No drawing from the set is copied.

Read this before generating any living, dining, foyer or pooja drawing.

## 1. Plan conventions

- The furniture plan of a full house:
  - Every room is labelled with its name and size in mm and in feet and inches (for example "3600 x 3400 mm, 12'-0" x 11'-4"").
  - The plan also shows a dimension chain of every bay, the outer chain, and furniture drawn as real blocks (chairs with their seats, a rug fringe).
- **Dining:**
  - The table is 900–1050 wide × 1800–2400 long, with 750 chairs on both sides.
  - It needs 900 or more clear behind the chairs.
  - A buffet or crockery unit 450–525 deep runs along the side wall.
  - A pendant hangs over the table at 750–900 above its top.
- **Living:**
  - The sofa faces the TV wall, about 3000–3500 apart for a 55–65" TV.
  - Coffee table 400–450 from the sofa.
  - A rug under the front legs.
  - Lounge chairs and a side table or floor lamp in a corner.
  - Curtains along the window wall, drawn as a wavy line.
- **Foyer:**
  - A console or shoe unit 300–450 deep, a mirror, a bench, and a key niche.
  - A main switch board and the distribution board on the foyer wall.
- **Pooja unit:** 750–900 wide, with an arch or CNC jali on its shutters.
- **Open plan:** the kitchen island has stools on one side, with a 1000–1200 aisle between it and the base run.

## 2. Elevation conventions (the main lesson)

- **Every wall gets its own elevation.**
  - Elevations are numbered 1–N, and a marker on the plan points to each one.
  - Several sets draw all 4–6 walls of the living room, including the walls with doors.
  - The walls on each side are drawn cut and hatched, with the slab and beam drawn cut above (RCC hatch) and a ceiling "drywall 12.5 mm" line.
- **Dimensions:** a height chain runs on both sides, and an overall width chain plus a width chain of every element runs below.
  - Height chain, from the floor: skirting 100–150, then the unit, the TV bottom, the TV top, and the false ceiling at 2400–2700.
- **Electrical marks on every elevation:**
  - Sockets are drawn as small double rectangles with their heights:
    - TV sockets at 1000–1200 behind the TV, and 3 more at 100–250 in the unit;
    - a switch board at 1100–1200 beside the door;
    - a socket at 300 on plain walls;
    - an AC outlet near the ceiling.
  - LED strips are drawn as dots or dashed lines with leaders.
- **Material callouts:** each item has a leader to a note, in a column at the side ("TEXTURE PAINT AS/SELECTION", "VENEER LOUVERS 18 x 38 MM", "METAL STRIP", "COVE LIGHT"). Some sets add a code (L1, P1, W1) that points to a finish legend.
- **TV wall:**
  - A stone or marble panel, or a fluted or louvered panel, 2000–2600 wide.
  - Open shelving or a crockery unit at the sides, shelves every 385–400 with LED.
  - A floating unit 300–450 high at +200–350.
  - The TV is 1440 × 810 (65") at a bottom of +1000–1200.
- **Sofa wall:**
  - Moulding panels or a vertical profile ("shadow black profile 10 mm" lines at 700–1500 bays).
  - Art centred over the sofa, wall lights at 1500–1800.
- **Dining wall:**
  - A crockery or bar unit with glass shutters.
  - A mirror or art panel.
  - The chandelier drop shown.
- **Paired views:** each elevation sits next to its plan strip ("cut plan XX") and a section AA through the joinery. Detail bubbles at 1:5 show the shutter edge, a 4 mm groove, the profile light, a concealed handle, and the shelf with LED.

## 3. Superhatch (rendered) version

Most of the sets give a coloured twin of each line elevation. It uses:
- wood grain on veneer;
- marble veining on stone;
- woven texture on fabric;
- glass in pale blue-grey;
- paint as a flat warm white;
- brick and RCC drawn cut;
- curtains in linen.

The line version and the coloured version always carry the same dimensions and callouts.

## 4. What the generator takes from this

1. **4-wall elevations** for every living and dining room and every bedroom, each in two versions: line, and superhatch. *(Done 2026-11-15:* `feature_walls.wall_elevation` *and* `drawing._superhatch`*.)*
2. **Electrical marks** on every wall: switch board +1100 at the door latch, socket +300, TV sockets.
3. **Still to add:**
   - the dining wall's crockery unit and chandelier;
   - a height chain on the side of every elevation;
   - room size labels in feet and inches on the furniture plan;
   - the foyer and pooja elevations;
   - cut-plan strips under the TV wall.
