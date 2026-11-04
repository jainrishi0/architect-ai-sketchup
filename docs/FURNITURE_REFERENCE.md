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

## 6. Dedicated materials for every component (requirement of 2026-11-04)
Every component carries its own material assignment, both for display and for the schedule:
- **Visible finishes per component**, not per role group: e.g. sofa seat-cushion fabric, back-cushion fabric, arm
  fabric, piping fabric, leg finish; wardrobe carcass, shutter face, shelf, back panel, edge band, handle, hinge,
  runner, glass insert.
- **Internal / structural materials** recorded on the component even when not visible: hardwood or engineered-wood
  frame, structural plywood, foam type and density, webbing / springs, drawer-box board.
- Each assignment: material record (library id), texture scale, grain direction (along the component's long axis
  by default, or as you set it), gloss/roughness, source + licence, and a flag **exact / approximation / assumed**.
- Your instructions win over image-derived choices; image-derived choices win over style defaults.

## 7. Does the current architecture support this? (assessment against commit 42b6b84)

| Needed | Present today | Gap |
|--------|---------------|-----|
| Authoritative user dimensions | Spec provenance; `user` values always win; generators refuse invalid sizes | Component-level dimensions (arm width, cushion thickness, drawer heights…) only where a recipe exposes them; no generic constraint solver |
| Per-component materials | Builder already paints each component instance separately | Recipes use coarse roles (sofa: `fabric`, `legs`; casework: `carcass`, `shutter`, `hardware`); internal materials exist only as BOM text |
| Texture scale / grain direction | Flat colours | SketchUp UV placement per face (`Face#position_material`) + material records with physical size |
| Recognisable construction | Closed-solid part library, nested reusable components, panel-built casework | Free-form composition for designs no recipe covers; profile sweeps; piping, tufting, channels, mouldings |
| Image understanding | — | Vision-language analysis, silhouette tracing, scale from your dimensions |
| Material matching | 14 + 22 flat finishes | Material library (LIBRARY.md L1), colour/finish matching, approved-source search (L5) |
| Documentation | Spec, cutting list, hardware, upholstery estimates, CSV | Dimensioned views, exploded view, component-wise material schedule |
| Deviation report | Engine checks overall width; SketchUp checks parts and solids | Per supplied dimension: expected / built / difference |

Conclusion: the core (spec with provenance → engine generators → component tree → SketchUp builder → schedule) is
the right foundation and does not need replacing. The work is additive: finer component roles, a constraint layer,
a composition layer for new designs, image analysis, a material library and drawings.

## 8. How the pieces work together
```
Reference image(s) + your dimensions + material instructions
  │ A  Image analysis (local VLM): category, components, materials per surface, style, visible joints
  │ B  Geometry extraction: silhouettes / profiles from near-orthographic views (OpenCV), scaled by your dimensions
  │ C  Spec draft: recipe match (or free-form part graph), every value user / measured / inferred / assumed
  │ D  Constraint check: your dimensions fixed; derived sizes solved; conflicts -> question to you
  │ E  Material matching: per component -> library -> approved sources -> alternatives; exact/approx flags
  │ F  Review: preview + spec + questions -> your approval
  │ G  Generation: parts (incl. traced profiles, sweeps) -> component tree -> SketchUp builder (one undo step)
  │ H  Verification: deviation report, solids, component/material checklist, render beside the reference
  ▼ I  Outputs: model, views, dimensioned drawings, exploded view, schedules, BOQ
```

## 9. What runs locally on the RTX 3080 Ti (16 GB)
| Stage | Local | Footprint | Needs approval |
|-------|-------|-----------|----------------|
| C, D, G, H, I (spec, constraints, procedural geometry, SketchUp build, checks, schedules) | yes | CPU, existing install | no |
| B profile tracing | yes | OpenCV ~60 MB, CPU | install |
| A image analysis | yes | 7B vision-language model, 4-bit, ~6–8 GB VRAM; 5–8 GB disk (drive A:) | install + model download |
| E material matching against library | yes | SQLite, CPU | no (library L1) |
| E online texture search | yes (allow-listed CC0 sources) | a few MB per texture | source allow-list + storage budget |
| Optional image-to-mesh for sculptural pieces | possible | 6–16 GB VRAM, licences vary | research + licence check |
One heavy model at a time; SketchUp stays responsive because analysis runs as engine jobs (Phase 2).

## 10. Implementation phases (each after your approval; F0–F3 review first)
| Phase | Content | Local-only? |
|-------|---------|-------------|
| R1 | Per-component material model: finer roles in every recipe, internal materials, component-wise material schedule, texture scale + grain direction fields | yes |
| R2 | Component-dimension inputs for every recipe + constraint layer + conflict questions + deviation report | yes |
| R3 | Free-form part-graph composition, profile sweeps, piping / channels / mouldings; dimensioned views + exploded view | yes |
| R4 (= F4) | Text commands mapped to spec edits (local parser) | yes |
| R5 | Profile tracing from your orthographic photos | OpenCV install |
| R6 (= F5 core) | Image analysis with a local vision model; spec draft from image + dimensions | model install |
| R7 | Material library + matching + approved-source textures (with LIBRARY.md L1/L5) | downloads |
Test set throughout: your private reference photos + true dimensions; acceptance = every supplied dimension within
0.5 mm, every component with a dedicated material, and your visual approval beside the reference.

## 11. Place in the roadmap
This becomes the core of **F5** (it was "reference images"); it depends on F4 (text edits for refinement), F6
(textures, technical drawings, LOD 3 detailing) and the material library L1/L5. Order after your F0–F3 approval:
F4 → F5 (this) with F6 drawing/texture parts as needed. Approvals needed: vision model + OpenCV install (F5),
texture downloads (F6/L5).
