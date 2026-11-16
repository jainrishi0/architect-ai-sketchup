# Architectural design and CAD drafting reference

**Purpose.** Give the project a consistent, evidence-led starting point for developing briefs, building geometry, interior layouts, and coordinated drawing sets. This is a design and drafting reference, not a substitute for a licensed local architect, structural engineer, fire consultant, or code review.

**Status labels used here**

- **Code rule:** applies only when the cited jurisdiction, building type, adopted edition, and scope apply.
- **Assembly example:** a real manufacturer's tested build-up; use the exact assembly and limitations, not just its total thickness.
- **Design assumption:** a selectable project input that must be confirmed by the client/team.
- **Coordination check:** a consistency or usability check that can be automated.

Never turn an example into a universal minimum. Before code-sensitive design, record the project location, authority having jurisdiction, occupancy, construction type, height/storeys, accessibility scope, climate, adopted code editions, and any client standards. India has the BIS National Building Code (NBC 2016) organized across administration, planning, fire/life safety, materials, structural design, glass, building services, plumbing, sustainability, and other parts; applicability and local adoption must be verified for the actual project. [BIS: National Building Code of India](https://www.bis.gov.in/standards/national-building-code/?lang=en)

## 1. Start with people, place, and a source model

1. **Brief:** users, activities, furniture/equipment, privacy, storage, accessibility, maintenance, budget, quality, phasing, deliverables, and approval needs.
2. **Site/context:** survey, boundary/setbacks, north, sun, wind, views/noise, access, levels, drainage, adjacent buildings, utilities, hazards, and climate.
3. **Regulatory profile:** jurisdiction and adopted codes/standards. Keep code checks traceable by rule ID, scope, result, and reviewer.
4. **Building system:** structural grid and load paths, floor/roof build-ups, exterior enclosure, partitions, openings, and building services.
5. **Source of truth:** stable IDs for levels, grids, spaces, wall types, wall segments, doors, windows, fixtures, furniture, and systems. Plans, sections, elevations, schedules, 3D views, and quantities must be projections of that model, not separate drawings that drift apart.
6. **Decision log:** every unconfirmed dimension or material is an assumption with an owner and status. Do not silently convert missing inputs into design facts.

For the current apartment benchmark, the footprint, one level, nominal level height, ceiling datum, and room rectangles are known. Actual wall objects and assemblies, structural system, doors, windows, façade orientation, wet-area build-ups, reflected ceiling, MEP routes, sheet scales/layouts, location/code profile, and construction details are still missing. Current output should remain marked schematic until these are resolved.

## 2. Wall thickness and partition design

### Measure the full assembly

In a plan, wall thickness is the **finished face-to-face build-up**. Store its layers and core separately:

`exterior finish + drainage/vent cavity + water/air-control layers + sheathing + framing/structure + insulation + service cavity (if any) + interior board/finish`

For an interior partition, record finish layers on both faces, board type/layers, stud or masonry core, insulation/cavity, fire/acoustic rating, and finish tolerance. A centreline alone is insufficient when clear room size, door jambs, joinery, or net area matters.

### Useful examples (not default requirements)

- A light steel partition using 92 mm (3-5/8 in.) steel studs with 15.9 mm (5/8 in.) gypsum board on each side totals about **124 mm before finish/tolerance**. A USG/CGC handbook gives this as a specific fire-rated system example. Other tested systems use different board layers, stud gauges, spacing, insulation, fastening and sealants, and therefore have different thickness and performance. [USG/CGC system design handbook](https://www.usg.com/content/dam/USG_Marketing_Communications/canada/product_promotional_materials/finished_assets/cgc-construction-handbook-ch10-system-design-considerations-can-en.pdf)
- A “100 mm partition” is not self-defining. It might mean a nominal block unit, a structural core, or finished thickness. Masonry unit size, render/plaster, tile, waterproofing, and installation tolerances change the final dimension.
- The benchmark's **200 mm exterior wall** is only an assumed outline. It does not describe a buildable enclosure or prove thermal, acoustic, water, fire, or structural performance.

### What each wall type needs

Use a wall-type schedule with ID, function, structural status, overall finished thickness, layer order and material, fire/acoustic/thermal performance targets, height/deflection criteria, wet-area suitability, finish, junction details, and source/approval. Separate load-bearing walls, shear walls, shafts/fire barriers, exterior envelope, wet-area partitions, acoustic partitions, and ordinary dividers. A partition thickness never establishes that a wall can carry a floor, roof, cabinet, handrail, or door closer.

Detail wall junctions at base, head, corners, T-intersections, slab/roof, façade, shafts, and changes of material. Include head-of-wall movement where required; fire/smoke/acoustic seal continuity; door/window jambs and lintels/headers; backing for cabinets and accessories; service penetrations; skirting; wet-area waterproofing; and window/door flashing. Exterior walls must control bulk rain, air leakage, heat flow, and vapor/moisture in a climate-appropriate way. The control layers must be continuous at corners, openings, floor edges, roof edges, and penetrations; a generic vapor barrier detail is unsafe across climates. [DOE: continuous air barrier](https://bsesc.energy.gov/energy-basics/continuous-air-barrier-exterior-walls), [DOE: moisture performance of high-R walls](https://www.energy.gov/cmei/buildings/moisture-performance-high-r-wall-systems)

## 3. Doors, windows, and glazing

### Doors

Schedule the door mark, room pair, leaf count, operation/type, leaf size, frame/jamb, material, rating, hardware, threshold, handing/swing, clear opening, and finish. Draw the swing arc and verify furniture/fixture/circulation conflicts on both sides. Distinguish **leaf width**, **rough opening**, **frame opening**, and **clear opening with the door in its required position**. Check egress direction/operation, fire/smoke rating, accessible maneuvering, privacy, acoustic seals, and door closer requirements where applicable.

Door families include side-hinged, sliding, pocket, folding/multi-panel, pivot, revolving, overhead, and rated/service doors. Pick by circulation, acoustic/privacy, accessibility, structure, hardware, maintenance, and fire strategy; do not choose on appearance alone.

**Cited accessibility example only:** the U.S. 2010 ADA Standards require 815 mm (32 in.) minimum clear width for applicable accessible doorways, measured between the open door face and stop; deeper openings may require 915 mm (36 in.). This is not a universal residential door size and must not be applied outside its scope without checking the adopted rule. [U.S. Access Board: doors and gates](https://www.access-board.gov/ada/chapter/ch04/)

### Windows and glazing

Schedule opening mark, wall/room, frame material/system, operation, rough opening, frame size, sill/head, glass make-up, safety-glazing status, screens, hardware, shading, finish, and tested performance. Coordinate window head/sill with elevation datums, structure, lintels, waterproofing, interior furniture, privacy, cleaning access, shading, and façade proportions. Window types include fixed, casement, awning, hopper, horizontal/vertical sliding, tilt-turn, louver, and multi-panel systems; each has different clear opening, ventilation, water, insect-screen, cleaning, and hardware consequences.

There is **no universal safe glass thickness**. Select glass type and thickness for pane dimensions/aspect ratio, support conditions, design wind pressure, building height/exposure, impact/human-safety location, thermal stress, acoustic target, insulating-unit configuration, edge quality, and applicable code/manufacturer engineering. Specify annealed, heat-strengthened, tempered, laminated, insulating glass, coatings, interlayers, spacer/seal, and safety markings as engineered. Large, low, door-adjacent, guard/railing, shower, and overhead glazing can trigger safety-glazing rules. Codes define hazardous locations; product design still needs project loads and tested data. [2021 IRC Chapter 3: safety glazing and emergency openings](https://codes.iccsafe.org/content/IRC2021P1/chapter-3-building-planning), [2025 California Building Code Chapter 24: glass and glazing](https://codes.iccsafe.org/content/CABC2025P1/chapter-24-glass-and-glazing)

**Cited egress example only:** the 2021 U.S. IRC requires an emergency escape and rescue opening in each sleeping room within its scope; it specifies net-clear dimensions/area and a maximum sill height. The actual operable clear opening—not nominal frame size—must meet that adopted rule. Other jurisdictions differ. [2021 IRC R310](https://codes.iccsafe.org/content/IRC2021P1/chapter-3-building-planning)

## 4. Human factors: ergonomics and anthropometry

- **Anthropometry** describes body measurements; **ergonomics** designs the task, space, controls, furniture, and environment to fit real users.
- Choose population-appropriate data and the right percentile. Reach/controls often need to work for smaller-reach users; clearances and accommodation often need to fit larger users and mobility devices. These are not one “average person.” Design ranges, adjustability, user testing, and accessibility rules matter.
- Test seated/standing postures, forward/lateral reach, turning, transfer, approach, sightlines, headroom, grip, door operation, and carrying tasks. Include children, older adults, mobility aids, sensory needs, and the actual user group where relevant.
- Use anthropometry as a method, not a made-up table of universal body sizes. ISO 7250-1 standardizes measurement definitions and landmarks; ISO/TR 7250-2 provides population statistical summaries. These sources help define the population and measurements; they do not directly prescribe room sizes. [ISO 7250-1](https://www.iso.org/standard/65246.html), [ISO/TR 7250-2](https://www.iso.org/obp/ui?_escaped_fragment_=iso%3Astd%3Aiso%3Atr%3A7250%3A-2%3Aed-2%3Av1%3Aen)
- **Accessibility example only:** ADA turning space is 1525 mm (60 in.) diameter minimum, or a compliant T-shaped alternative; a clear floor space commonly shown for forward approach is 760 x 1220 mm (30 x 48 in.). These apply only to specified spaces/elements under the ADA. [U.S. Access Board: clear floor and turning space](https://www.access-board.gov/ada/guides/chapter-3-clear-floor-or-ground-space-and-turning-space/)

For interiors, plan furniture at real manufacturer dimensions when available. Check pull-out/drawer arcs, chair push-back, bed-making sides, wardrobe door/rail use, appliance doors, shower entry, toilet/lavatory use, cleaning access, and overlapping circulation. A dimension between walls is not a usable clearance if a door, handle, chair, or cabinet occupies it.

## 5. How to make coordinated architectural views

### Floor plans

Cut horizontally through the building at a consistent conventional level, adjusting for the project standard so openings and relevant elements read clearly. Show cut elements with the strongest poche/lineweight; show items below/above the cut with a documented convention. Include structure, partitions, door/window openings, fixed joinery, plumbing fixtures, stairs/ramps, grids, room names/IDs, key dimensions, levels, north/orientation, section/elevation markers, overhead lines, and notes as appropriate. Dimension in an intentional chain: grid/structural set-out, opening locations, room/clear dimensions, and overall extents; avoid duplicate/conflicting dimensions. State whether dimensions are to structural faces, finish faces, grid, or centreline.

### Sections

Derive sections by intersecting the same 3D/source geometry with a named cut plane. A section must show what is cut (heavy), what is beyond (lighter), and relevant levels: foundation/floor build-up, structural frame, wall assemblies, door/window heads and sills, stair/ramp geometry, ceiling, roof, parapet, and site datum. Label level elevations and vertical dimensions. Add material hatches only when they clarify assembly. Sections must coordinate to plan openings, grids, elevations, and details; a silhouette cannot substitute for a section.

### Elevations

Project façades from the same model and orientation as the plan. Coordinate grids, floor/roof datums, openings, sill/head heights, shading, cladding transitions, joints, parapets, and visible site grade. Identify materials/finishes and key dimensions. Do not invent windows, doors, or façade articulation absent from the source brief.

### Isometric/axonometric views

Generate from model coordinates using a stated projection and orientation. Use it to explain spatial relationships, wall/roof layering, and coordination; keep geometry, openings, and levels tied to the model. Distinguish hidden/removed elements and phase/state. A line projection of room rectangles can be a concept view, but it is not a BIM model or construction axon.

### Details and schedules

Call out actual locations at plan/section/elevation scale. Detail interfaces: wall-to-slab, roof-to-wall, window sill/head/jamb, door jamb/head/threshold, wet-area floor/wall, parapet, stair edge/handrail, and service penetration. Each detail needs assembly layers, dimensions, material keys, waterproofing/air/fire/acoustic continuity where applicable, and references. Door, window, wall, finish, room, and equipment schedules must read from the same model and pass a mark/count consistency check.

## 6. Drawing quality and interiors

- Establish a project CAD standard before drawing: sheet sizes, scale, title block, layer/object naming, colors/lineweights, linetypes, text/dimension styles, annotation scale, hatches, blocks, coordinate origin, units, xref policy, plot style, revision/status, and file naming.
- Draw model geometry 1:1 in millimetres; use layouts/viewports for paper scale. Keep annotations legible at the intended printed scale. A common lineweight hierarchy might distinguish cut profile, primary geometry, secondary geometry, and hatches/underlays, but numeric weights must be a project standard and tested in the actual PDF/plot.
- Review a print at physical size. Check hierarchy, contrast, lineweight, text, dimension readability, symbols, north arrow, scale, crop, overlap, clipping, missing fonts, external references, and color-to-plot mapping. A DWG header check is not a drawing-quality check.
- Interior design should begin with use and constraints: adjacency, circulation, light/glare, ventilation, acoustics, privacy, storage, ergonomics, maintenance, durability, cleaning, slip/moisture, tactile/visual contrast, and budget. Then develop a coherent material/color palette, lighting layers (ambient/task/accent), furniture/equipment plan, reflected ceiling, power/data, and finish schedule.
- Coordinate lighting and daylight with surfaces, glare control, shading, ceiling heights, switching/control zones, and maintenance access. Coordinate HVAC supply/return, plumbing access/vent/drain routes, electrical clearances, and joinery. Do not add decorative elements that block egress, access, ventilation, service access, or safety devices.

## 7. Automated checks the project should grow toward

1. Validate project profile, units, levels, footprint, grid, and source hashes before generation.
2. Validate non-overlapping rooms where required, wall/opening hosts, opening fit/clearances, door swings, window safety tags, furniture circulation, accessible routes/turning where in scope, and stair geometry.
3. Generate all views/schedules from stable model IDs; compare dimensions, room areas, opening marks/counts, levels, grids, and wall types across views.
4. Run discipline coordination: architectural/structural conflicts, wet-area drainage/falls, MEP access/clearances, ceiling coordination, penetrations and rated-wall sealing, and façade water-control continuity.
5. Validate exported DXF structure independently, open/re-save DWG in target AutoCAD, inspect layers/units/extents/blocks/xrefs, and plot PDFs. Render every sheet and run human visual review before claiming a professional set.
6. Record passed/failed/skipped checks with tool/version, file hash, timestamp, logs, and named reviewer. Do not upgrade `partial` to `passed` based on file existence or a single smoke test.

## 8. Primary references

- India: [BIS National Building Code of India](https://www.bis.gov.in/standards/national-building-code/?lang=en) — confirm current adopted/local requirements and edition with the authority.
- United States: [2021 International Residential Code](https://codes.iccsafe.org/content/IRC2021P1/chapter-3-building-planning) and [2021 IRC wall construction](https://codes.iccsafe.org/content/IRC2021P2/chapter-6-wall-construction) — model codes; confirm local adoption/amendments and building scope.
- United States accessibility: [2010 ADA Standards](https://www.access-board.gov/ada/) and [Access Board guides](https://www.access-board.gov/ada/guides/) — apply only to covered facilities and elements.
- International human measurement vocabulary: [ISO 7250-1:2017](https://www.iso.org/standard/65246.html) and [ISO/TR 7250-2:2024](https://www.iso.org/obp/ui?_escaped_fragment_=iso%3Astd%3Aiso%3Atr%3A7250%3A-2%3Aed-2%3Av1%3Aen).
- Example tested wall construction: [USG/CGC system design handbook](https://www.usg.com/content/dam/USG_Marketing_Communications/canada/product_promotional_materials/finished_assets/cgc-construction-handbook-ch10-system-design-considerations-can-en.pdf) — product-system-specific, not a universal detail.
- Building enclosure science: [DOE continuous air barriers](https://bsesc.energy.gov/energy-basics/continuous-air-barrier-exterior-walls) and [DOE wall moisture research](https://www.energy.gov/cmei/buildings/moisture-performance-high-r-wall-systems).
- Government design criteria example: [WBDG/UFC 3-101-01 Architecture](https://legacy.wbdg.org/dod/ufc/ufc-3-101-01) — U.S. Department of Defense scope only; useful as a coordinated-documentation example, not a residential code.

Check publication/adoption dates at project start. Where codes or product systems change, store the selected edition and source document in the project record. Standards text may be copyrighted; link to and cite official sources rather than copying tables wholesale.

## Machine-readable standards

The checkable subset of this guidance (room minimums, heights, daylight, drafting line widths, lettering, scales, layer naming, kitchen/dining ergonomics) lives in `src/archcad/data/standards.json` and is applied by `src/archcad/design_check.py`. See `docs/knowledge/DESIGN_AND_DRAFTING_STANDARDS.md`.
