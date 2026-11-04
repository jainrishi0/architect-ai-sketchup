# Image + dimensions → complete professional furniture (permanent core feature; not implemented)

You upload one or more photos of a furniture piece and give its dimensions. ARCHITECT AI builds the complete,
editable, correctly materialised SketchUp model, with documentation and BOQ — using your dimensions as hard
constraints and saying clearly what was seen, what was inferred and what was estimated.

## Workflow
1. Upload image(s) (front / side / top / perspective when available) in Furniture Studio.
2. Enter overall W × D × H and any component dimensions you know (any project unit).
3. Analysis → a draft **furniture spec** in the existing spec format (every value: user / measured / inferred /
   assumed), mapped onto the closest recipe(s) and parts, or a new composition of parts when no recipe fits.
4. Missing *critical* information only is asked (e.g. seat height when the photo is side-less); everything else
   uses inferred values, labelled as such.
5. Materials chosen per component (§3), each named and labelled exact or approximate.
6. Preview + spec for your review → approve → model built (one undo step) → documentation + BOQ.
7. Afterwards edited with Studio controls or text commands (F4), regenerating only the touched components.

## 1. Understanding the reference
| Step | Method | Local / extra |
|------|--------|---------------|
| Category, style, component list, materials, colours, gloss, visible joints | vision-language model on your GPU (7B class, 6–8 GB VRAM) | needs approval (install + model download) |
| Silhouettes and profiles (arm curves, headboard outline, leg taper, top edge profile) | contour extraction on near-orthographic views (OpenCV), scaled by your dimensions | needs approval (pip, ~60 MB) |
| Proportions between components | measured in image pixels, converted with your overall dimensions as the scale | local |
| Hidden construction (frame, carcass interior, back, joinery) | practical default for the identified construction, marked **inferred** | local |

Perspective photos distort proportions; ratios from them are `inferred`, ratios from near-orthographic views are
`measured`. Single-image reconstructions never claim the hidden sides are known.

## 2. Dimensions are authoritative
- Your overall and component dimensions are `user` values; generators may not change them (enforced by the existing
  spec — user values always win).
- Validation after building: overall W/D/H, every supplied component size, thicknesses, clearances, angles and radii
  you specified, symmetry. A **deviation report** lists each supplied dimension, built value and difference;
  acceptance tolerance 0.5 mm for modelled sizes.
- Conflicts (e.g. drawers taller than the carcass, seat depth larger than overall depth) **stop the build and ask**;
  nothing is stretched to a standard size.

## 3. Material selection (per component, never one material for everything)
1. Image analysis gives, per visible surface: material type, colour (sampled, in sRGB), grain/texture class,
   gloss/matte, roughness estimate.
2. Search the ARCHITECT AI material library (LIBRARY.md) by type + colour distance + finish; best match wins.
3. If nothing in the library is close enough, search approved free sources under the library's safe-update policy
   (quarantine, licence check); no paid sources.
4. Assign per component role (veneer on panels, fabric/boucle/leather on upholstery, metal on legs, stone on tops,
   laminate/acrylic on cabinetry), each a named, editable SketchUp material.
5. Label every assignment **exact** (identified product or exact colour/finish) or **approximation** (closest
   available) in the spec and schedule.

## 4. Construction and outputs
Built from the same parts system as F0–F3 (frames, carcasses, panels, cushions, legs, drawers, shutters, shelves,
handles, hinges, profiles, edge treatments), extended with: custom profile extrusion and sweeps from traced
outlines, custom cushion shapes, mouldings and edge profiles. Outputs from the one model: spec sheet; dimensioned
front / side / top views and an exploded view (technical drawing engine, F6); material & finish schedule; board,
hardware and cutting lists; furniture BOQ (fabrication vs estimate, as today); assumptions and notes.

## 5. Quality and tests
- A reference test set (your photos + true dimensions; private, git-ignored like CAD samples).
- Per case: deviation report (must be within tolerance for every supplied dimension); side-by-side image of the
  reference and a render from the same angle; component and material checklist; your visual approval.
- Never reported as an exact photographic reconstruction when views cannot establish the hidden geometry.

## 6. Place in the roadmap
This becomes the core of **F5** (it was "reference images"); it depends on F4 (text edits for refinement), F6
(textures, technical drawings, LOD 3 detailing) and the material library L1/L5. Order after your F0–F3 approval:
F4 → F5 (this) with F6 drawing/texture parts as needed. Approvals needed: vision model + OpenCV install (F5),
texture downloads (F6/L5).
