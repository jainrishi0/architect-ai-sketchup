# Bathroom references from the owner (2026-11-14)

The owner shared 18 reference images: 11 plans and 7 renders. The image files stay on the owner's drive at
`A:\AUTO CAD\references\bathrooms\2026-11-14`, and are not committed. These notes are in our own words. The bath planner
(`interiors.bathroom`) follows these notes. The owner will send more references; add them here.

## What every reference agrees on

1. **The door sits at a corner** and its leaf opens back against the side wall. None of the references has a door in mid-wall.
2. **The wet zone is at the far end from the door.** It is a shower or a tub behind glass, or behind a stub wall, usually under the window.
   The basin or vanity is nearest the door. The WC sits between them or in its own alcove.
3. **The WC and the shower share a wall only where the wall is long.**
   - Minimum line along one 2.3 m wall: basin 0.77, WC 0.77, shower 0.70.
   - Ideal: a 1.5 x 2.9 m bath, with the shower 0.9 deep across the far end, the WC in the middle (0.97 of length) and the basin by the door (0.98).
   - In shorter rooms the shower goes on another wall or across the end.
4. **The glass partition runs straight across the bath's width** at the wet zone's edge. It is full height and frameless, with a
   walk-in gap or a hinged door.
5. **The WC's centre is 0.45 m or more from a side wall.**
6. **There is clear floor in front of every fitting.** Nothing sits under the door swing.

## Small baths (5 x 8 to 5.5 x 10 ft; 1.5-1.65 x 2.4-3.05 m)

- The line goes along one long wall, door end to far end: basin (or a 600-900 vanity), WC, then the shower across the end.
- The shower zone is 0.9-1.12 m deep and behind glass, with the window over it.
- The opposite wall stays free for towel rails or a radiator ladder.

## Master baths (2.9 x 2.75 m up to 3.5 x 3.6 m)

- **Double vanity**, 1.8-2.1 m (72-84 in), two basins, on the wall nearest the door or opposite the shower.
- **WC in its own alcove**: a partition about 0.9 m wide (3 ft clear) with a stub wall or its own door, so the WC is not seen from the bedroom door.
- **Shower enclosure**: 0.9 x 1.8 m (36 x 72 in), 1.07 x 1.52 m (42 x 60 in), or a walk-in 1.2 m deep across the room behind glass.
  Usually there is a niche shelf in the back wall and a rain shower head.
- **Bathtub**: only when the brief asks for one. It is a freestanding oval, 0.9 x 1.83 m (36 x 72 in), the room's focal point:
  centred in the room, along a wall or under the window.
- **Linen cupboard**: about 0.6 m deep, in a leftover corner by the door or beside the WC alcove.

## Public toilets (commercial plans)

- WC cubicles are about 0.9-1.0 x 1.5-1.8 m with an accessible stall at the end.
- Basins stand in a row at about 0.6 m centres, with urinals in a separate row.
- The entry is a lobby or a turn, so no one sees in from outside.

## Finishes (the renders)

- **WC**: wall-hung, with a concealed cistern and a flush plate. Above it, a tall cabinet or a lit niche with a shelf.
- **Vanity**: floating, in wood (often fluted) with a stone top. The basin is a vessel or set into the counter, with a
  wall-mounted mixer.
- **Mirror**: oval or arched, back-lit, over the basin.
- **Shower**: full-height clear glass with a black or brass frame. It has a rain head, a hand shower, a lit niche, and a
  linear drain at the wall with no step.
- **Tiles**: large-format stone-look tiles on the floor and walls. Vertical stack tiles or terrazzo are an alternative.
- **Lighting**: a cove or a recessed downlight over the wet zone, and a pendant or wall light beside the mirror.

## How the planner uses this

- `interiors._bathroom_line`: a line on one wall only where the wall is at least 2.55 m. The basin or vanity is by the door,
  then the WC, then a 0.9-1.2 m wet zone across the far end behind glass. Two basins go on a 1.2-1.5 m counter only in
  baths of 6 m2 or more. The bathtub is added only on request (`brief["fittings"]`, from "bathtub" / "jacuzzi" in the
  description).
- `interiors._bathroom_search`: shorter rooms. The shower goes in a corner or across an end, and the WC on another wall.
- `layout._openings`: doors at a corner, with the hinge at the side wall. A mid-wall door only with `door_position: "mid"`.
- To do from these references: a WC alcove with a stub wall in master baths, a linen cupboard, shower niches on the toilet
  detail, and a wall-hung WC with a concealed cistern as the default style.

## Second and third batches (2026-11-14, 33 new images; `...\2026-11-14b`, `...\2026-11-14c`)

### Plans

- **WC and shower as separate small rooms.** A 1.7 x 3.3 m bath can have a WC room 1.1 deep with its own door at the far
  end. The basin stands in the middle zone, about 1.0 m long, and a 1.05 m shower room sits behind glass or its own door.
  A 4.2 x 3.2 m suite gives each of the WC (1.3 x 1.0) and the shower (1.1 x 1.0) a small room with a door off a vanity hall
  2.5 x 2.1, which has two basins on a 2.5 m counter. The walk-in closet sits beside it.
- **WC compartment in a corner.** A 0.95 x 1.4 m room with a door. Full-height glass separates the vanity zone from the
  shower zone.
- **Small line baths, measured.**
  - 2.53 m wide: shower 900, WC 900, vanity 732.
  - 2.8 m: vanity 1100, WC 750, shower 950.
  - 3.1 x 1.75 m: basin counter 0.75 at the door end, WC 0.8, then glass and a 1.55 m shower with a bench.
  - 2.59 x 1.52 m (102 x 60 in): WC 0.76, basin 0.95, tub 0.76 across the end. The door is on the long wall between
    the WC and the basin.
- **1.85 x 3.54 m with a corner door.** A basin counter by the door with a curved end, then the WC (a hygiene shower at
  650 beside it). A stub wall (0.85) separates them from a built-in shower 0.93 deep at the far end, with a niche and the
  mixer at 1000.
- **Master baths of about 4 x 5 m (13 x 17 ft), "concepts".** These have two separate vanities facing each other on
  opposite walls, each with shelves and a bench. The rest varies:
  - a central freestanding tub by the windows;
  - a WC room, or two WC rooms ("his and hers", 2.5 x 4.75 ft each, with a hygiene shower);
  - a shower room with two heads behind glass.
- **His and hers, mirrored** (3.6 x 2.75 m). A U-shaped wet wall in the middle: a tub at the head, two showers back to back.
  Each side has its own WC behind the U, and a basin and storage on the side wall.
- **T-wall.** A central wall carries the double basin on one face, with the WC and the shower behind it on the other side.
- **Wet room** (master, 10.2 m2). The freestanding tub sits inside the glazed walk-in shower zone. A double vanity (1.8 m)
  stands opposite, the WC at the far end with a full-height mirror, and the doors are hidden. Niches are left in the thickness
  of the end wall.
- **Shower-and-tub room** (8 x 5.5 ft) behind a 48-inch pony wall and glass, with a tub bench at 20 in (500), a niche and a
  rain head. The rest is outside: a double vanity, cabinets and the WC in its own room.

### Elevations and details (the toilet-detail and elevation sheets should carry these)

- **Vanity:** top 850 (a 450 cabinet on a 150 open or LED toe-kick, or a 460 cabinet over 150-250 clear). Counter
  500-520 deep, vessel basins about 500 x 380.
  - The mixer is wall-mounted 120-250 above the counter. The mirror bottom is at 1030-1130 and the mirror is 580-700 wide
    x 1100-1300 high, oval or arched, back-lit.
  - Two basins sit at about 650 centres on a 2.0 m vanity.
- **WC:** wall-hung, rim at 400, 360-380 wide. The flush plate is at 1000-1150 (a 240 x 150 plate) and the concealed
  cistern is in a stud wall 150-200 thick.
  - The hygiene (health) shower is at 650 beside the WC, about 100-230 off its side. The paper holder is at 750.
  - Above the WC goes a tall fluted cabinet (850-950 high, 750-900 wide) over a 300-320 lit niche.
- **Shower:** head at 2100-2200 (ceiling-mounted rain head, 250 across). The mixer or diverter is at 1000-1200, with a hand
  shower on a rail.
  - The niche is 250-300 wide x 300-1050 high, its bottom at 900-1200, lit. A bench is optional at about 500.
  - The floor runs to a linear drain at the wall, with no step. Frameless 10 mm glass runs from the floor to 2100, black or
    brass framed.
- **Ceiling:** a false ceiling or waterproof drywall at 2400-2600, an LED cove or strip around it, and pendants by the
  mirror. A geyser sits above the false ceiling.
- **Walls:** the drawing calls up stone-look large-format tile or slab to 2100-2600 (or to full height), fluted panels or
  vertical stack tiles behind the WC, and a stone nosing on niche edges.
- **Sink detail sheet:** the supply line comes down the wall to a T-junction, with a bottle trap and a drain line below the
  counter. The countertop edge, backsplash and skirting are each drawn as a detail. The waste line falls at 1:50.
- **Drawing set per bath:** a plan at 1:20-1:25 with section markers, every wall elevation (A-D) and a reflected ceiling
  plan. Joinery details: a finger-groove profile, V-grooves, a slatted door. A material palette and notes complete the set.

### What the planner takes from these

- In medium and large baths (about 1.7 x 3.0 and up), the WC goes in its own compartment with a door or stub wall, and the
  shower gets its own compartment or glass. The vanity stays in the open middle zone by the entry. A line layout is only for
  the narrowest baths.
- Every WC gets a hygiene shower (Indian practice). Every shower gets a wall niche. Concealed cisterns and wall-hung WCs are
  the default.
- Large masters may have two vanities on opposite walls, or a T-wall or U-wall core. The bathtub is placed only on request,
  under the window or as the focal point.
