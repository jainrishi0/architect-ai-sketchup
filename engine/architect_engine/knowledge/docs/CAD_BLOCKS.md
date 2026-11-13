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
