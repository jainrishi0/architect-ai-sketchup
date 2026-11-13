# CAD blocks: how the generator draws furniture, fixtures and entourage (2026-11-13)

Before this pass the plans drew most items as primitives: a WC as two circles, a shower as a crossed box, a basin as
a circle in a box, beds, sofas, tables and wardrobes as rectangles with a line or two. The library study (batch 19,
`OWNER_DESIGN_STUDY.md`) measured why that reads as amateur: office block libraries carry 20 to 200 entities per item
against the generator's 1 to 6. No downloadable library licenses its blocks for use inside a generator, so every
block here is drawn from standard dimensions in `src/archcad/symbols.py`.

## Conventions

- One drawing per block, in the item's own frame: width along u, depth along v, the back (wall, headboard, cistern,
  bay end) at the top. `Pen` turns the frame to the wall the item stands against (N/S/E/W), so one drawing serves
  every orientation. Sizes follow the footprint the planner gave; proportions follow trade sizes.
- Curves: rounded corners as lines plus arcs; ellipses (WC bowl, basin) as fine polylines, since DXF R12 has no
  ELLIPSE entity.
- Each placed item stays one AutoCAD block reference (`_as_block`); identical geometry shares one definition.
- Layers: furniture `A-FURN`, sanitary and kitchen `A-FIXT`, cars and people `A-ENTR`, trees and shrubs `L-PLNT`
  (both new in the layer standard, thin and grey or green so they never compete with the building).

## The blocks

| Plan | Detail drawn |
|---|---|
| Bed | headboard, mattress with rounded corners, one or two pillows with their seam, the duvet turned back, a folded corner |
| Side table | top and a lamp (shade, base, cross) |
| Wardrobe | carcass, shutter face, shutters about 600 wide, dashed hanging rail, a few hangers clear of the label |
| Sofa / armchair | frame, rounded arms, back cushions, seat cushions |
| Dining chair | seat with rounded front, back rail and posts |
| Office chair | round seat, backrest band, armrests |
| Table / coffee table | top with edge band (round when square and small); coffee table with a glass inset and a tray |
| TV unit, rug | unit with shutters, screen and stand; rug with border and fringes at the short ends |
| Desk / workstation | top, modesty line, drawer pedestal; workstation with partition, screen and keyboard |
| Kitchen sink, hob, range, fridge | bowls with wastes, drainer grooves and tap; burners as two rings with pan supports; range with knob strip; fridge with door line, hinge and handle |
| WC, basin, urinal, shower, bathtub | cistern with push button, elongated bowl and seat, hinge; oval basin with waste, overflow and pillar tap; urinal bowl; shower tray with falls to the waste and the rose; tub with inner shell and waste |
| Car | top view: body with curved ends, wheels, windscreen, rear glass, roof, door lines, bonnet crease, mirrors |
| Lift | car with handrail (crossed by convention), counterweight and guide rails at the back, two-panel landing door |

| Elevation / section | Detail drawn |
|---|---|
| Person | standing figure 1750 high (scale) |
| Tree | tapering trunk, irregular crown of foliage bumps, inner arcs for depth |
| Shrub | a row of foliage bumps on the ground |
| Car (side) | body, cabin glass and B-pillar, wheels with hubs |

## Where they are used

- Plans: every fixture and the living and dining groups (`drawing._draw_fixture_geometry`, `_symbol`, `_furnish`).
- Elevations (`_entourage`): a figure beside the entrance, a tree in front of the far end, shrubs along the plinth
  clear of low openings, a car in a stilt floor. Stilt floors are drawn open (columns, beam soffit, "OPEN STILT
  PARKING") instead of showing the flats' doors.
- Sections: one figure per floor in the widest space the cut crosses.
- Cutaway isometric: walls cut at 1.2 m (as a plan cuts them) with shaded tops and real door gaps, window sills and
  glass where the cut crosses them, fixtures as boxes at their real heights, names placed clear of each other.

## Drafting fixes made with the blocks (review of 5 generated sets, 2026-11-13)

- A bath or toilet whose fixtures cannot clear an inward-opening door gets its door hung to open outward
  (`building._wet_doors_out`); `door_swings` now follows the swing direction.
- Door, window and room tags are left off rather than printed over another label, or cut short with "..." (a tag
  left off is still in the schedules).
- Scales 1:300 and 1:400 are on the ladder, so an 87 m hotel plan is drawn at 1:300, not 1:500.
- One pair of section cuts per multi-storey project, chosen on a typical floor and preferring the lived-in rooms
  and the stair; lift shafts are drawn without floor finishes.
- The single-pair apartment core keeps two 2.2 m lifts and widens only the stair for a city's flight width.

## Review rounds 2-4 (2026-11-13)

Four independent subagent reviews and one ChatGPT review of five generated sets (3BHK and 2BHK houses, a stilt + 4
Mumbai block, a 40-room hotel, an office). Scores moved from 3-5.5 (round 1) to about 6.5 (round 3); a stricter
round-4 reviewer sampling 21 sheets gave 4.7. Not 10/10.

Fixed across the rounds: room tag groups placed clear of door swings; staggered grid bubbles; section bubbles beyond
the chains, sections numbered 1-1 / 2-2; curved, chained switching circuits; sockets off door swings and dedicated 16A
points with their own symbol; plumbing runs along walls with hot water; sliding doors where small-room swings clash;
toilet and stair details drawn from the real geometry; site plan with compound wall, gate leaves, path and trees;
entourage kept off windows; hub plans use the plot's depth; a common balcony replaces the oversized Mumbai lobby.

Still open (largest first):
- plumbing isometric: draw the fixtures and risers, not only runs and traps;
- the hotel at 1:300-1:400 needs part plans on more sheets (1:100/1:200) to be legible;
- interior elevations of kitchens and baths: truncated labels, small drawings;
- structural framing: beam and column tags overlap, no schedules;
- office toilets need cubicle partitions and urinals; reception and pantry furniture;
- labels still crossed by grid lines in some rooms; a few door tags on porch steps;
- some sheets leave much of the frame empty (toilet detail, structural, plumbing isometric).

Older items still open: the hub-plan house rooms are under their area targets on some plots; section and elevation
dimension chains still crowd at small openings.

## Sections and isometric with blocks (2026-11-13)

**Sections now show what lies beyond the cut** (`_section_beyond`). For each room the cut crosses, the section draws:
- the far wall's doors: frame, shutter, two panels and a handle;
- the far wall's windows: frame, glazed sashes and sill;
- the fittings and furniture between the cut and that wall, as elevation blocks (`_elev_item`):
  - bed: base, mattress, headboard and pillow;
  - wardrobe: shutters, loft line and handles;
  - sofa and armchair: seat, back cushions and arms;
  - table and desk: top and legs;
  - dining chairs: seat, back and legs;
  - TV unit, with the screen above it;
  - kitchen units, sink, hob, fridge, WC and basin.
- parked cars in the stilt parking, seen from the side.

How a section is read: the north-south cut looks west and the east-west cut looks north.

Room names sit under the ceiling, above the tallest thing beyond. The clear-height note is left off where it would cross a window. The stair's riser note stays below the name. The scale figure stands clear of furniture.

**The isometric is a true hidden-line solid view** (`_isometric`, no extra dependency). Walls, window sills, floors and furniture are prisms, split into tiles of at most 1.2 m.
- **Hidden lines:** an edge is hidden only where a face lies in front of it at that exact point. The face's plane depth is compared with the edge's depth at the midpoint of each covered interval, not the face's average depth.
- **Tile seams:** gaps under 60 mm and pieces under 60 mm are dropped, so seams leave no specks.
- **Walls:** a window whose sill is above the 1.2 m cut is solid wall at the cut.
- **Furniture:** wardrobes, wall units and kitchen base units are built as 600 shutters side by side, so their joints show.
- **Room names:** each name goes where the floor under its box is visible and crosses the fewest lines.

**Review of round 7 (sonnet reviewer):** isometric 4/10, sections 6.5/10, scored before the shutter joints, dining set and car/person fixes.

**Round 8 (2026-11-14):**
- **Isometric doors:** door leaves stand open at 90 degrees, cut with the walls; sliding doors run along the wall.
- **Isometric windows:** glazed sashes with a mullion, from the sill to the cut.
- **Isometric walls:** the cut wall tops are poched with close hatching.
- **Isometric labels:** a room whose name finds no clear visible floor gets a number, keyed under the drawing.
- **Sections:** at 1:150 and coarser, the width chain runs from the outer faces to the inner wall centres, with a note saying so, and the notes sit below the chain.
- **Stair:** the stair is named only on the floor without a flight drawn, so the name never sits on the flight.

**Scores:** reviewer re-scored isometric 6/10 and sections 7.5/10. That was before the numbered tags, the stair label fix and the denser poche.

**Round 9 (2026-11-14): the isometric uses shaped blocks, not boxes.** The hidden-line engine draws any vertical solid on a convex plan outline (`solid`). It draws:
- the top;
- the sides facing the viewer;
- upright edges only at the silhouette and at sharp turns, so curved forms read smooth.

The block library (`_iso_blocks`) builds each item from rounded and round parts:
- **Bed:** a base on its plinth, a rounded mattress, the headboard, two soft pillows and the duvet over the foot.
- **Sofa:** a plinth, rounded arms, and a seat and back cushion per place.
- **Tables and chairs:** tables on round legs; chairs with legs, seat pad and back.
- **WC:** an elongated bowl on its pedestal, a seat lid and the cistern.
- **Basin:** an oval bowl on a round pedestal, with a pillar tap.
- **Kitchen:** a hob with four round burners; a sink with its rounded rim and tap.
- **Fridge and units:** a fridge with freezer door and handles; units and wardrobes as 600 shutters with bar handles; base units on a set-back plinth.
- **Living room:** a TV unit with shutters and the screen.

The isometric also adds:
- door swing arcs on the floor;
- two flat scale figures standing on clear visible floor, hiding what is behind them.

The speck filter now drops only short fragments of longer cut lines, so the short facets of curves survive.

**Still open:**
- the riser note touches the flight at 1:200;
- no roof build-up layer in sections.

## Real CAD blocks from the AutoCAD install (2026-11-14)

The owner asked for proper CAD blocks rather than drawn shapes. AutoCAD 2025 ships the DesignCenter sample libraries with the owner's licence:
- Home - Space Planner;
- House Designer;
- Kitchens;
- Landscaping.

Together they hold 78 blocks in plan, front and side views. `src/archcad/cadlib.py` handles them in four steps:
1. It finds the libraries in the install.
2. It exports each library once to DXF R12 with Core Console. The cache is `A:\AUTO CAD\blocks\designcenter`, or `%LOCALAPPDATA%\archcad\blocks` on another machine. The cache is never committed.
3. It reads the BLOCKS section: lines, arcs, circles, bulged polylines, solids and nested inserts, flattened to polylines.
4. It fits each block into an item's footprint through `symbols.Pen`, so the block is turned to its wall and stays one block reference.

Where AutoCAD is missing, or `ARCHCAD_DESIGNCENTER=0` is set, the generator falls back to its own blocks in `symbols.py`.

| Where | DesignCenter block used |
|---|---|
| Plans | Bed - Queen; Sofa - Roundback 7 ft / Loveseat; Chair - Desk; Table - Rectangular / Square Woodgrain; Entertainment Center; Desk 30 x 60; Sink-double / single top; Range-Oven top (hob, range); Refrigerator top; Toilet - top; Sink - Oval top; Bath Tub |
| Sections and interior elevations | Toilet - front (with its cistern); Sink - Pedestal elevation with Faucet - Bathroom front; Refrigerator front; Base Cabinet 1 Door front (one per 600 shutter); Wall Cabinet 18 x 36 front; Faucet - kit sink front; Door - Plain 36 in. (doors seen beyond the cut) |
| Elevations and site | Tree - Type 2 deciduous / Type 3 evergreen elevation; Shrub elevation; Car - sedan side; Tree - deciduous plan |

Our own blocks remain for:
- dining chairs, armchairs, wardrobes, rugs and side tables;
- showers, urinals, cubicles, lifts and cars in plan;
- people;
- windows.

The library has no equivalent for these, or its block does not fit Indian practice (it has double-hung windows only). The isometric keeps its 3D shaped solids, because the libraries are 2D only.
