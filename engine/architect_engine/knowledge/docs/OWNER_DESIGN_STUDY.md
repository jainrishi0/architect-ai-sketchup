# Batch 19: the owner's own design work, and a study of the local DWG library (2026-11-12)

## A. The owner's own designs (portfolio PDFs: a residence, plumbing, gypsum ceiling, furniture, construction, workspace)

How the owner works, to be matched by generated drawing sets:

- **Sheet set order for an interior project:** client profile and needs, design brief, area distribution (table of
  spaces with sq ft and %, circulation shown as its own share, about 28 %), hierarchy and spatial relationship
  diagram (public, semi-private, private, support zones), design programme matrix (each space: capacity and
  activities), ergonomic data sheet, concept and material palette, then civil plan, proposed plan, zoning plan
  (tones from light = public to dark = executive, grey = services), furniture layout, furniture details, flooring
  plan, partition details, raceway layout, false ceiling plan, ceiling details and dimensions, lighting layout,
  looping plan, switchboard-to-DB schematic, sections, renders.
- **Office planning (workspace project, about 5,800 sq ft for 47 people):** reception and waiting at the entrance with
  the conference room next to it; an informal meeting hub in the middle joining all departments; the CEO cabin with
  a private washroom beside the reception (executive near the front, not deep inside); department rooms round the
  hub; studio, screening, makeup and storage as one creative zone; server, electrical and powder rooms grouped in
  one service strip; washrooms and pantry together at the back. Ergonomic values used: desk 750 high, 600-750
  deep, 1200-1800 wide; executive desk 900 deep with 1200 behind it and visitor chairs 1200-1500 away; reception
  counter 1050-1100 high with a 760 accessible part; conference 750-900 per person and 1200 round the table;
  corridors 1800 main, 1200 secondary; 1500 turning circle.
- **Furniture details:** every custom piece gets a plan, two elevations and notes: TV unit with a fluted panel,
  4 x 4 mm grooves, 3" radius corners, a stone top 1½" thick, profile lights under shelves, glass shelves on a
  19 mm board, a stone skirting; a bed with an upholstered headboard, side tables with drawers, storage under the
  mattress with openable shutters at the head end and drawers at the foot. Dimensions in feet-inches.
- **Gypsum false ceiling:** layers drawn as a section (slab, GI channels, gypsum board, cove with LED strip, cornice);
  coves 6"-9" wide, drops 4"-6"; profile lights in grooves; plan shows the ceiling outline with level marks.
- **Plumbing layout:** each wet room gets its supply lines (hot and cold), the drain run to a floor trap and a
  vertical stack, fixture legend, and pipe sizes.
- **Advance construction sheets:** construction detailing of partitions and ceilings with material callouts.
- **Look of the renders:** warm and dark: walnut, fluted panels, black accents, warm cove and shelf light.

## B. Local DWG library study (136 drawings already on this machine)

All 136 DWGs in the owner's Downloads and `A:\AUTO CAD\projects` were converted to DXF with AutoCAD Core Console and
read with ezdxf (block names, sizes, use counts, text, dimensions). Study copies are on `A:\AUTO CAD\study` and
are deleted after the study; the owner's own originals are left in place. Nothing from them goes into the repository.

- Units: 72 drawings in mm, 48 in inches, 13 in metres, the rest feet / cm / unset: unit handling must read
  `$INSUNITS` and fall back to the extents.
- Most are block libraries (furniture, sanitary, lighting, people, cars, trees), 5 are full plans (2BHK, 3BHK,
  office). Room labels with sizes are rare in DWGs (one found): plans carry sizes as dimensions, not text.
- Median block sizes from the library (mm, long x short): basin / vanity 1150 x 600, sofa 1740 x 935, chair
  1020 x 900 (with arms), table 2030 x 1490, single door block 914 x 889 (leaf + swing), bed 1975 x 1275
  (single-to-queen mix). Library blocks carry 20-200 entities each (curved cushions, arms, pillows) against the
  generator's 1-6 (boxes and circles): this is why generated plans read as "squares and rectangles".

## C. Download sources checked (terms read 2026-11-12)

- **cadbull.com:** terms forbid robots / data mining and require a licence for any use of its content; 20 files a day
  for a free account, with a login. Not used for automated study.
- **cad-blocks.net:** licence is personal, non-commercial viewing only; no copying or commercial use. Not usable
  in the generator.
- **dwgmodels.com:** robots.txt disallows its download paths for all bots. Not used for automated study.
- **freecadfloorplans.com:** personal, educational and informational use only; no reproducing, copying, redistributing
  or selling its content without consent. A plan may be viewed and studied by hand for patterns (own-words notes);
  its files and blocks may not be copied into the generator or the repository.
- **firstinarchitecture.co.uk:** use for one's own personal and business purposes, but no reuse or adaptation of its
  material without permission, no commercial exploitation, no automated collection (scraping, robots), and an
  express ban on using its content to train generative AI. Not used.
- **cad-atlas.com:** site context only (building footprints, streets) built from OpenStreetMap and other open data
  under ODbL 1.0 (share-alike, attribution); the first export is free, later ones are paid. Site plans could come
  straight from OpenStreetMap under the same licence instead, with attribution.
- **arcat.com:** behind a bot check (Cloudflare); not accessed.
- Conclusion: none of the sites licenses its blocks for use inside a generator. Usable sources are the owner's own
  drawings and licence-clear libraries (CC0 / public domain), or blocks drawn here from standard dimensions.
