# Structural grid for Indian houses (G to G+3): rules the generator follows

Preliminary layout only. A structural engineer designs and signs off to IS 456 and IS 1893/IS 13920. Confidence: low to medium, because most public pages are secondary summaries of the codes, not the codes.

## Rules adopted (and where they come from)

| Topic | Rule used in `structure.py` | Basis |
|---|---|---|
| Where columns go | Corners of the footprint, and T/L/cross junctions of MAIN walls (exterior walls, and partitions of at least 3.0 m on both legs). Never at a short bath/wardrobe partition junction. | Common practice; walls carry load to column lines, so minor partitions need no column |
| Never in a room or opening | A column centre must lie in a wall and clear of any door or window opening. | Practice; a column in a door is not buildable |
| Hidden in walls | Footprint 230 wide (wall thickness) by the long side along the wall. | Practice: a 230 mm column hides in a 230 mm brick wall |
| Spacing | 3.0 to 4.5 m preferred; 6.0 m hard limit. Gap above 4.5 m gets an extra column at a wall junction or a clear point in the wall. | Thumb rule from Indian guides; slab and beam size grow quickly above 4.5 m |
| Grid alignment | Column coordinates within one wall thickness snap onto one grid line (x and y), so columns line up and beams run straight and continuous. | Continuity of beams (IS 456 continuous members stiffer than simple spans); columns that float off the axis give kinks and load eccentricity |
| Floating columns | A column on an upper floor must land on a column or a beam below. The generator copies upper-floor columns straight down (no transfer beams) and checks it. | IS 1893 irregularity guidance: avoid floating columns in seismic areas |
| Column size | G+1: 230x300 minimum (never 230x230 in the seismic zones; 300x300 where the small side must reach 300). G+2: 230x450. G+3: 300x450. Long spans (over 4.5 m): step up one size. Taller than G+3: 400x600. | IS 13920:2016 cl. 7.1 asks the shorter side to be at least 300 mm for ductile frames in Zones III to V (secondary summary). Indian thumb charts show 230x230 for G+1 light spans only, 230x450 for G+3. 230 mm is a practical 9-inch wall figure, not a code number. A 230 wide column on a wall-hidden grid is common but below the code's ductile minimum: flagged as a note, an engineer decides |
| Beam width | 230 (wall thickness) so the beam hides in the wall. IS 13920 asks width >= 200 mm and width/depth >= 0.3, which limits depth to about 760 mm at 230 wide. | IS 13920:2016 cl. 6.1 (secondary summary) |
| Beam depth | span / 12 rounded up to 50 mm, minimum 300 mm up to G+1, 380 mm for G+2, 450 mm from G+3 (owner brief: 230x300-350 small flats, 230x350-450 standard, 230x450-600 large). Thumb range is span/10 to span/15. | Indian thumb rules; IS 456 cl. 23.2.1 basic span/depth 20 simply supported, 26 continuous, 7 cantilever (before modification factors) |
| Slab | 125 mm to 3.5 m short span, 150 mm to 4.5 m, 200 mm above. | Guides; unchanged from the existing table |
| Cantilever | Balcony/chajja cantilevers keep within 1.2 to 1.5 m for a house; depth at least L/7 at the root (IS 456 basic ratio 7). | IS 456 cl. 23.2.1; thumb rule |

## Sources (public pages read, summarised in my own words)

- InfraLens thumb rules, column size by storeys: https://infralens.in/thumbrules/rcc-column-size-by-storey
- InfraLens, IS 13920:2016 clause 7.1 (column minimum dimension) and clause 6.1 (beam width, width/depth): https://infralens.in/code/IS-13920-2016
- BMTPC construction specification (aam admi series), as already cited in `standards.json`
- NICEE EQ Tips on RC frame columns and beams: https://nicee.org/ebook/EQTips_Eng/files/basic-html/page39.html
- DDMA EQ Tips, same series: https://ddma.delhi.gov.in/sites/default/files/ddma/EQT/eqtip19.pdf

## Not confirmed

- The 3 to 4.5 m and span/12 thumb ranges came from several guides, not one clause.
- The IS 456 cantilever ratio of 7 comes from my knowledge of cl. 23.2.1; a search did not surface it.
- No page confirmed "230x230 is not allowed"; the reasoning is the 300 mm minimum in IS 13920 for Zones III to V.

## Owner brief additions (CONSTRUCTION_BRIEF.md, via coordinator)

Regular grid, balanced spans, columns stacked and tied by beams both ways; also columns beside stairs, lifts, shafts and large openings, and at ends/turns of long beams. Not yet implemented in `frame()`: stair/lift/shaft columns and equal-spacing grid fitting. Walls are now 230 exterior / 115 partition, so 300-wide columns project past the wall face.
