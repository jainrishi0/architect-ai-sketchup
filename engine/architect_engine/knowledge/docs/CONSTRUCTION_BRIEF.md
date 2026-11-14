# Design and construction brief: Indian house or Mumbai flat (owner's brief, 2026-11-14)

The owner supplied a master brief. This note keeps its substance in our own words and adds the items it left out
(marked +). It records the generator's defaults and the range each value may take. These are planning values; a
structural engineer's signed drawings and the approved plans govern construction. Sources are the owner's brief
references: IS 456, IS 13920, IS 1893:2016, IS 4326, IS 1661, IS 2572, IS 1905, MHADA/BPC Mumbai permission
conditions, NIDM seismic guidance, CPWD DSR 2021, the Indian Railways plastering handbook, and eGyanKosh lintels and arches.

## 1. Order of design

The design runs in this order:
1. Site and soil, then the foundation.
2. Columns, then beams, then slabs.
3. Infill walls, then openings and lintels.
4. Plaster and waterproofing, then partitions.
5. Finishes, then services, then furniture.

A change early in the chain (a column, beam, slab cut-out or load-bearing wall) ripples through everything after it.
Mumbai is seismic zone III (Z = 0.16, IS 1893:2016). Design follows IS 13920 ductile detailing, and work is supervised
by a structural engineer.

## 2. Structural frame

### Columns

Size comes from load, storey height, slenderness and seismic demand, and is never read off a chart alone.

| Case | Starting size (mm) | Spacing |
|---|---|---|
| Single-storey house | 230 x 300 | 3-4 m |
| G+1 / G+2 house | 230 x 300 to 300 x 450 | 3-4.5 m |
| Mumbai flat (RCC frame) | 300 x 300 and up | 3-4.5 m |
| Column-free living/dining | 300 x 450 and up | 4.5-6 m, with deeper beams and footings |
| Over 6 m / transfer | engineer-designed | - |

Placement:
- Columns go at corners, at the intersections of MAIN walls, and along the perimeter at a regular spacing.
- They stack through every floor (no floating columns).
- They sit on both sides of large openings, stairwells, lift and duct shafts, and long corridors.
- They stay within the wall thickness, with the long side along the wall.
- They follow a regular grid, so beams run straight from column to column.
- There is no column at every minor partition junction.

Detailing:
- The ductile minimum (IS 13920) is a 300 mm smaller dimension, or 20 x the largest beam-bar diameter if that is greater.
- Steel is 0.8% of the gross area at least: four bars minimum, 12 mm diameter minimum.
- Concrete is M20 at least (M25 commonly), with 40 mm cover.

### Beams

| Clear span | Starting size (mm) |
|---|---|
| up to 3 m | 230 x 300 |
| 3-4 m | 230 x 350-450 |
| 4-5 m | 300 x 450-600 |
| 5-6 m | 300 x 600-750 |
| 6-8 m+ | 450-900 deep (engineer) |

- Depth is span/12 for a continuous beam and span/10 for a simply supported or heavy one.
- In Mumbai the main beam width is 230 mm minimum (MHADA).
- Under IS 13920 the width is at least 200 mm, b/D is over 0.3, and D is at most a quarter of the clear span.
- Stirrups are spaced at no more than 0.75d or 300 mm, closer in the hinge zones.
- Beams run on the grid lines between columns, and normally under walls.
- + Plinth beam at about 230 x 300 to 230 x 450.
- + Lintel and sill bands, about 230 x 150, are continuous in seismic zones (IS 4326).

### Slabs

| Slab | Thickness (mm) |
|---|---|
| Floor | 100-125 (generator default 125-150) |
| Terrace | 125-150, laid to a 1:100 slope |
| Sunken bath | 200-300, or a sunk of 300 below the floor finish |
| Long span | 125-150+, with ribs or beams |

- + A chajja (sunshade) cantilevers 450-600 at lintel level, 75-100 mm thick, tapering.
- + The parapet is 1000-1100 high on terraces and 230 or 115 thick.

### Foundations

The type comes from the soil report (bearing capacity), the loads, the water table and neighbours:
- isolated footing;
- combined footing (close columns or a boundary);
- raft (weak soil or heavy loads);
- piles and caps.

A plinth beam always ties the columns.
- + Plinth height is 450-600 above the road or ground, and 600-900 in flood-prone Mumbai.
- + Anti-termite treatment goes under the slab and along the foundations.

## 3. Walls

| Wall | Thickness (mm) | Notes |
|---|---|---|
| External brick | 230 (9") | generator default for the exterior wall |
| Internal load-bearing | 230 | designed |
| Internal partition, brick | 115 (4.5") brick, 150 finished with plaster | the generator draws 150 (owner's standard); never load-bearing |
| Thin partition | 75-100 | stores, shafts, joinery backing |
| AAC external | 200 | |
| AAC internal | 100-150 | |
| Concrete block | 200 | IS 2572 |
| Gypsum drywall | 75-150 overall | GI studs at 600, 12.5 board (15 for impact/acoustic/fire) |

- Bricks: a 230 x 115 x 75 module with a 10 mm joint (actual about 190 x 90 x 90).
- Mortar is 1:6, or 1:4 / 1:5 for exposed, damp or load-bearing work, with 10 mm joints. Bricks are soaked before laying.
- An unsupported wall is at most 15 x its thickness high, or 4 m (IS 4326).
- Seismic bands go at plinth, sill, lintel and roof.
- Wet walls get waterproof plaster or a membrane, sealed junctions and slopes. A thin partition is not waterproofing.

## 4. Plaster

| Where | Thickness (mm) | Mix |
|---|---|---|
| Internal, smooth face | 12 | 1:4-1:6 |
| Internal, rough face | 15 | 1:4-1:6 |
| External | 15-20, two coats (10-12.5 base + 6 finish) | 1:4 |
| RCC ceiling | 6 | |
| Wet walls | 12-20 with waterproofing | 1:3-1:4 |

The rendering coat is 10-15 (IS 1661), carried continuously to natural breaks. Curing lasts at least 7 days.
- + Over every junction between RCC and brick, a chicken mesh 150 wide each side, to stop the crack.

## 5. Partitions

- **Brick, 115:** strong fixings for a TV, wardrobe, sanitary ware or kitchen cabinets. It takes more space and is
  poor acoustically. Use it for bedroom divisions, toilet walls and kitchen walls.
- **Gypsum:**
  - single layer 75-100;
  - double layer 100-150;
  - acoustic 100-150 with mineral wool;
  - moisture-resistant for dry parts of wet rooms;
  - fire-rated only as a complete tested system.
  Studs are 0.55-0.8 GI at 600 centres.
- **Others:**
  - AAC 100-150;
  - aluminium and glass 10-100 (laminated or double glazed for privacy);
  - timber or GI frame with laminate 50-150;
  - a 115-230 pony wall (it can carry a counter);
  - glass block 80-100.
- Heavy items are anchored to masonry or RCC, or to designed backing, never to the board alone.

## 6. Panelling and feature walls

Panelling is a finish. It never covers leaks, cracks or failed waterproofing.

| Material | Thickness | Fixing | Caution |
|---|---|---|---|
| Veneer on ply/MDF | 6-18 + substrate | battens or backer | moisture, termites |
| Laminate | 1-8 on ply/MDF | battens | not waterproof |
| WPC fluted | 8-25 profile | battens/clips, 3-5 expansion gap | FR grade where required |
| PVC | 5-12 | adhesive/clips | not waterproofing; keep from heat |
| Gypsum 3D | 10-18 | adhesive/mechanical | dry areas |
| Stone/porcelain slab | 3-20 | adhesive; mechanical for heavy slabs | substrate, skilled fixing |
| Brick/stone veneer | 10-40 | mechanical + adhesive | weight, anchorage |
| Charcoal/PU/acrylic | 2-12 | adhesive/battens | usually not fire-rated |

Feature walls are planned around:
- a focal point (TV, art, headboard, mandir, bar or entrance);
- lighting (cove, wall washer, spots, strips);
- services: points, data, speakers, the AC drain and concealed conduit;
- material junctions;
- acoustics;
- maintenance (nothing fussy behind a bed or near a hob).

Specific walls:
- **TV wall:** a recessed service box with conduits fixed before panelling. + The TV centre sits at 1000-1100 seated
  eye height, with a 600-900 viewing distance per 10" of screen.
- **Bed-head wall:** bedside lights, switches and sockets at 600-750 beside the bed.
- **Living wall:** coordinate the TV height, speakers, the AC indoor unit and the curtain pelmet.

## 7. Lintels

| Span | RCC lintel depth (mm) | Bearing each side |
|---|---|---|
| up to 1.2 m | 100-150 | 150 |
| 1.2-2 m | 150+ | 150-200 |
| 2-3 m | 150-230+ | 200+ (engineer) |
| over 3 m | engineer; often a beam | about the depth |

- The width equals the wall. Depth is the greater of 150 or span/12. Bearing is the greater of 100, 40 per 300 of
  span, or 150 in practice.
- Lintels are continuous over openings in a row (a seismic band). They are never cut for wardrobes, ACs, pipes or ceilings.
- + Lintel level is 2100 (the door head). Window heads match the door heads.
- + Over a window there is a chajja.

## 8. Arches

In RCC-frame homes most arches are false arches in gypsum, POP, ply or MDF, framed to a sound substrate. A true
masonry or RCC arch needs thrust design and abutments. The traditional brick ring is 200 for spans up to 1.5 m,
300 for 1.5-4 m and 400 for 4-7.5 m, as a guide only.
- + A decorative arch's rise is a quarter to a half of its span. A semi-circular arch's rise is half the span.

## 9. Openings

| Element | Size (mm) |
|---|---|
| Main door | 900-1050 x 2100-2200 |
| Internal door | 750-900 x 2100 (bedroom 825-900) |
| Bath door | 700-750 x 2100, water-resistant leaf and frame |
| Window | 1200 x 1200 to 1800 x 1500 |
| Balcony door | 1500-2400 x 2100-2400 |
| + Window sill | 750-900 (living, bedroom); 1050 over a kitchen counter; 1500-1800 bath ventilator (600 x 450) |
| + Door frame | 100 x 60 timber or 3 mm WPC/steel |
| + Threshold | wet rooms 12-25 below the adjoining floor |
| Wardrobe | 600 inside + shutters (650-700 overall), 900+ clear in front |
| Kitchen counter | 600 deep at 850; 900-1050 (1200 for two cooks) clear |
| Passage | 900-1200 (1200+ for accessibility) |

- Every opening gets a lintel or arch, wall restraint, a weathered external sill and coordinated chases.
- + Interior doors go at a corner, with the leaf opening onto the side wall (owner's rule; mid-wall only when asked).

## 10. Ceilings and services

| Item | Size (mm) |
|---|---|
| False-ceiling drop | 75-150 (lights and conduit); 250-400 with AC ducts |
| Cove | 75-150 deep, 150-300 wide |
| Electrical chase | 20-40 deep, never through steel |
| Plumbing chase | 50-100, or a boxed shaft |
| Sunken bath slab | 200-300 |
| + Ceiling height | 2700-3000 floor to slab; 2400-2600 under a false ceiling; bath 2400 |
| + Switches | 1200-1350; sockets 300 (general), 1100-1200 over counters; AC point 2100-2300 |
| + Geyser | above the bath's false ceiling, with a 600 x 600 access panel |

Smoke detectors, sprinklers, valves, drains and junction boxes always stay accessible.

## 11. Floor build-up (+)

| Floor | Build-up (mm) |
|---|---|
| Typical | RCC slab; 40-50 screed; 10-20 tile bed; 8-12 vitrified tile. FFL about 60-75 above the slab |
| Wet rooms | sunk 300; waterproofing turned up 300 (1800 at showers); brick-bat or foam fill; screed to 1:100 fall; anti-skid tile |
| Skirting | 75-100, of the floor tile |
| Dado | kitchen 600 over the counter; bath tile to 2100 or full height |

## 12. Interior checklist

1. Get the structural grid before furniture, wardrobes, partitions or ceilings.
2. Mark every column, beam, slab drop, sunk, drain, point and AC on the interior plan.
3. Keep a ceiling zone for beams, ducts, curtain pockets, coves and detectors.
4. Specify a partition or panel only after checking the wall material, damp, load and fixing.
5. Use moisture-resistant systems in wet and external-facing areas.
6. Get test certificates for fire-rated boards, panels and adhesives.
7. Leave 3-5 mm expansion gaps at PVC/WPC panels.
8. Anchor heavy items to masonry or RCC.
9. Keep valves, drains, panels, AC service points, tanks and fire equipment accessible.
10. Never remove a wall, widen a door, cut a slab or move a bath without the engineer's (and society's) approval.

## Mumbai priorities

- Zone III, Z = 0.16.
- Main beams 230 wide minimum.
- A lintel or arch over every opening.
- A soil report and structural calculations before approval.
- Cantilevers and tank-bearing columns designed for the enhanced loads.
- On the coast: cover, corrosion protection, waterproofing, drainage slopes and durable external finishes.

## What the generator uses (defaults)

- Exterior walls are 230 and internal walls 150 (owner's standard, 2026-11-14): a 115 brick partition plus
  plaster on both faces. These are residential defaults, and the brief keys `exterior_wall_mm` / `partition_mm` override them.
- Doors are 2100 high, at corners, and lintels run at 2100 as a continuous band.
- Bath floors are sunk 300 with the full build-up drawn in each bath section.
- The column grid follows section 2 (structure.py; docs/knowledge/STRUCTURAL_GRID.md).
- Beams are span/12, 230 wide minimum.

## 13. Column grid: worked rules (owner's "Grid" PDF)

- The load path runs slab, beam, column, footing, soil, continuously.
- The grid is regular and symmetric:
  - equal spacing both ways where possible;
  - columns stacked floor to floor;
  - every column tied by beams in both directions (no isolated column);
  - balanced spans (not one very long and one very short direction);
  - no large re-entrant corners;
  - openings kept away from wall corners.
- Columns also go:
  - on both sides of stairs, lift shafts, ducts and large openings;
  - at the ends and turns of long beams;
  - round column-free living areas;
  - along corridor lines, so beams run straight.
- Avoid:
  - columns on one side only;
  - heavy cores bunched at one end;
  - a long beam on one or two columns;
  - a column dropped at ground level;
  - a large opening beside a corner;
  - a column under an opening without a beam.
- A 300 x 450 column in a 230 wall projects past the face. Show it exposed, thicken the wall, or box it in.

| Building | Grid | Column (mm) | Beam (mm) |
|---|---|---|---|
| Small 1-2BHK | 3.0-3.6 m | 230 x 300 to 300 x 300 | 230 x 300-350 |
| Standard 2-3BHK | 3.0-4.0 m | 300 x 300 | 230 x 350-450 |
| Large flat / villa | 3.6-4.5 m | 300 x 300 to 300 x 450 | 230 x 450-600 |
| Column-free living | 4.5-6.0 m | 300 x 450+ | 300 x 600-750 |

Worked grids:
- 9 x 12 m house: 3 x 3 m grid, 16 columns.
- 10.5 x 12 m house: 3.5 x 3 m grid, 16 columns.
- 12 x 12 m house with open living: 4 x 4 m grid, 16 columns, with deeper beams and bigger footings.

## 14. Lintel, band and sill details

- **Lintel:**
  - width equal to the wall (115 or 230); depth 150 for spans up to 1.5 m, 200-230 for 1.5-2.4 m;
  - bottom bars 2 x 10 for spans up to 1.2 m, 2-3 x 10-12 for 1.2-2.4 m; top bars 2 x 8; stirrups 6 mm at 150-200;
  - M20, 25 cover;
  - bearing 150 at least (200 or the depth, whichever is greater, is better); length = opening + 2 x bearing
    (a 1.2 m opening needs a 1.5 m lintel).
- **Lintel band (IS 4326):** continuous through all load-bearing walls at lintel level, the full wall width, 75 deep
  at least, M15 at least (M20 usual), 2 x 10 HYSD bars (spans under 5 m), 6 mm links at 150, 20 cover. It carries on
  through corners and T-junctions.
- **Window sill:**
  - level 900-1000; projects 50-75 outside;
  - RCC 50-100 deep, 2 x 8-10 main bars, 6 mm at 150-200; bearing 150;
  - slopes outward with a drip groove and sealed frame joints.
- **Seismic masonry:**
  - 8 mm sill-level dowels 900 into each wall at corners and T-junctions (categories D/E);
  - 10-12 mm vertical jamb bars at openings, running into the lintel band.
