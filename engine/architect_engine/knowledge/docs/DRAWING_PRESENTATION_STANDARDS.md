# Drawing and presentation standards (online references, 2026-11-12)

These notes are gathered from web sources, summarised in my own words, to bring ARCHITECT AI's sheets up to the owner's visual references (`OWNER_REFERENCE_PLANS.md`, and the memory note on the owner's visual target). Most sources are design-school pages, CAD guidelines and vendor blogs: they record common practice, not one authoritative standard.

## 1. The set of sheets

A client presentation for an interior project runs from the general to the particular:

1. cover;
2. floor plan;
3. furniture plan;
4. concept or mood board;
5. materials and finishes board with a legend;
6. lighting and ceiling plan;
7. elevations;
8. millwork and joinery details.

- **Plans in black and white, elevations in colour.** One school brief asks for a black-and-white floor plan and a rendered colour elevation that shows materials and lighting.
- **Finish plans come with a legend sheet.** A change of finish is made on the legend, and the drawing refers to it.
- **Every sheet has a title block:**
  - job title and location;
  - a key plan;
  - project number and firm;
  - sheet number and title;
  - revision table, drawn and checked by;
  - scale and north point.

Sources: [Design Files](https://blog.designfiles.co/interior-design-presentations/), [Rayon](https://www.rayon.design/blog/how-to-make-a-great-interior-design-presentation), [Cedreo](https://cedreo.com/blog/interior-design-presentation/), [VDCI material boards](https://vdci.edu/learn/interior-design/material-boards-design-storytelling), [VDCI finish plans](https://vdci.edu/learn/blueprint-reading/interior-design-drawings-lobby-level-ceiling-and-wall-finish-plans), [UMD Understanding Floor Plans](https://4service.umd.edu/sites/default/files/2024-02/Understanding-Floor-Plans.pdf), [Studio Matrx working drawings](https://www.studiomatrx.org/students/interior-graphics-2/working-drawings), [ArchiCGI drawing list](https://drawings.archicgi.com/interior-design-drafting-cad/).

## 2. Plan graphics

- **Use at least three line weights:**
  - cut walls, the heaviest, at 0.4 mm or more;
  - doors and furniture, medium, at 0.2-0.25 mm;
  - dimensions, door swings and floor patterns, light, at about 0.1 mm.
- **Overhead items are dashed:** beams, lintels over open ways, upper cabinets.
- **Walls cut by the plane are poched:** solid, or a continuous hatch on a wall-pattern layer.
- **Doors:** the leaf is a solid line; the swing is a thinner arc.
- **Windows:** three parallel lines in the opening, or one line with a break.
- **Standard hatches and symbols** let every discipline read the drawing without a key.

Sources: [UCR CAD standards](https://pdc.ucr.edu/media/386/download), [Columbia CAD deliverable guidelines](https://designconstruct.cufo.columbia.edu/sites/default/files/content/Design%20Requirements/SPECIAL%20SECTION%2000_00_03_-_CAD_DELIVERABLE_GUIDELINES.pdf), [Board & Vellum on line types](https://www.boardandvellum.com/?p=21968), [NKBA drafting conventions](https://elearning.nkba.org/topics/drafting-conventions-line-types-symbols-and-techniques/), [SFP architectural symbols](https://sfponline.org/Uploads/14/architecturalsymbolsandconventions.pdf), [learnarchitecture line weights](https://learnarchitecture.net/articles/39292-architectural-line-weights.html), [Triton layer names](https://academics.triton.edu/faculty/fheitzman/layname.html).

## 3. SketchUp model look

- **Styles** are sets of edge, face and background settings, edited in the Styles panel.
- **For a clean, professional look:**
  - thin dark edges;
  - no hand-drawn jitter or extensions;
  - restrained profiles.
- **Cove and LED glow** come from the render engine (D5, Enscape, V-Ray), not from SketchUp styles.

Sources: [SketchUp edge styles](https://help.sketchup.com/en/sketchup/edge-styles), [SketchUp choosing a style](https://help.sketchup.com/sv/sketchup/choosing-style).

## 4. Indian luxury bedroom practice (vendor sources: typical, not measured)

- **Wardrobes:** floor to ceiling, with a matte or glossy shutter. Design them with the ceiling as one plane.
- **False ceilings:** gypsum, with LED cove lighting, either perimeter or raft.
- **Bed wall:** fabric or fluted panel at the headboard, with an LED strip behind it.
- **Lighting is layered:** cove, recessed downlights on a dimmer, bedside pendants, and wardrobe lights.
- **Cost (Livspace):** a gypsum ceiling with cove and wiring is about ₹150-200 per sq ft, and 20-40 % more with laminate or wood. This is reference only; the engine never invents supplier prices.

Sources: [Livspace 2BHK interiors](https://www.livspace.com/in/magazine/2bhk-interiors-bangalore), [Interior Company bedroom ideas](https://www.interiorcompany.com/in/interior-design-ideas/master-bedroom/modern-master-bedroom-design-with-luxurious-interiors-br-pid-10851), [Design Cafe bedroom trends](https://www.designcafe.com/blog/bedroom-interiors/bedroom-interior-design-trends-gurgaon/), [Spacewood bedroom ideas](https://spacewood.in/blog/modern-bedroom-interior-design-ideas/), [Livspace 2BHK cost breakup](https://www.livspace.com/in/magazine/breakup-of-2-bhk-interior-design-cost).

## 5. Applied to the engine

- **`plan_edit.svg`, done (83c8c29 and the commit with this note):**
  - poched walls;
  - door leaf and swing arc;
  - three glazing lines;
  - dashed lintels over open ways;
  - finish legend and title block;
  - north point and scale bar.
- **Still to do:**
  - a key plan and revision table in the title block;
  - a separate reflected ceiling and lighting plan;
  - coloured elevation sheets with callouts and AFFL levels, like the owner's reference board;
  - a materials board.
