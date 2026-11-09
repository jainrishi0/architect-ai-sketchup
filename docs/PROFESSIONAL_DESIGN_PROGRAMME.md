# Professional design programme (started 2026-11-09)

The owner approved the Q11 renders "for now" with the verdict that the output still looks amateur. This file records an
honest critique of the real house (the one-click build of the owner's drawing, rendered in Cycles), and the order in
which each gap is closed. Every item is measured and tested, like the Q milestones.

## Why the output still reads as amateur (honest critique, 2026-11-09)

| # | Gap | What a professional does instead |
|---|-----|----------------------------------|
| 1 | **Camera views** looked at blank walls and dark corners | Composes every view around a focal point (feature wall, furniture group): level two-point perspective at about 1.3 m with a 24 mm lens |
| 2 | **Lighting** was an office-like downlight grid | Layered lighting (ambient, task, accent) sized to lux targets per room, with fittings arranged around the furniture |
| 3 | **Kitchen** had no appliances, sink or backsplash | Builds a working kitchen: a sink / hob / fridge triangle, a hood, a backsplash and task light |
| 4 | **Materials**: microcement read as stained concrete, the art was flat coloured rectangles, the furniture was boxy | Uses a curated palette of real finishes, real artwork, and furniture with proportion and detail (tapered legs, upholstery seams, shadow gaps) |
| 5 | **Exterior** is a white box with grey stripes, small dark windows, a bare portico and no site | Designs the facade (material contrast at the entrance, frame colour, proportions), the site (boundary wall, gate, driveway, planting) and the entrance |
| 6 | **Bathrooms** are oversized, with fittings standing in the middle of walls | Zones the bathroom (wet and dry), with full-height tiles in the wet zone, a niche, a mirror with light, and a towel rail |
| 7 | **Styling** is thin | Layers rugs under seating, cushions, throws, books, plants, lamps and art at eye level |
| 8 | **Planning intelligence** (public, semi-private, private and service zones; adjacencies; circulation) | Checks and reports zoning and adjacency. The layout comes from the owner's drawing and is never moved silently |
| 9 | **Technical drawings**: sections, elevations, details, annotations and dimensions | Produces a full drawing set to industry conventions |

## Known knowledge gaps (stated, not hidden)

- Detailed codes (NBC 2016 parts, IS standards) have been used only for typical values: stair rise and going, guard heights, lux targets. They have not been checked clause by clause.
- Construction details beyond the current generators:
  - waterproofing build-ups;
  - plumbing isometrics;
  - HVAC coordination;
  - electrical circuit design (the light layout is not a circuit design).
- Professional CAD documentation: annotation standards, dimension chains, sheet layouts. YQArch is not available in this environment.

## Order of work and status

| # | Item | Status |
|---|------|--------|
| P1 | Lighting design by the lumen method: N = E·A / (lm·UF·MF), 850 lm downlights, UF 0.5, MF 0.8. Lux targets: kitchen 300, study 200, bath 200, living and dining 150, bedroom and hall 100. Cove rooms −30 %. Lux design reported per room | **done**: the test house goes from 84 grid downlights to 60, with `report.lighting` |
| P2 | Kitchen fit-out: sink, hob, chimney hood (replacing the wall unit), fridge (replacing the last module), tiled backsplash, under-cabinet LED | **done**, with 0 clashes |
| P3 | Composed camera views: free-floor eye points × 36 headings, scored by framed pieces (principal 3, accent 1), depth ≥ 2.5 m, 1.3 m eye, level camera, 55° vertical field | **done** |
| P4 | Materials: microcement on the smooth limewash set, tinted (done). Next: real CC0 artwork images and furniture form detail | in progress |
| P5 | Exterior: facade material palette, entrance canopy, dark frames, boundary wall, gate, driveway, planting | next |
| P6 | Bathroom zoning: wet zone, full-height tiles, niche, mirror light, towel rail | next |
| P7 | Styling layers per room type | planned |
| P8 | Zoning and adjacency report: public, semi-private, private, service | planned |
| P9 | Technical drawing set: sections, elevations, details, dimensions, annotations | planned |
