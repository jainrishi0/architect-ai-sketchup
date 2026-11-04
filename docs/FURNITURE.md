# Furniture Intelligence & Generation Engine — audit, architecture, plan (for approval)

Status: nothing in this document is implemented. Current furniture remains as is until a replacement passes
validation (code tests **and** your visual sign-off per category).

## 1. Audit of the existing furniture engine (commit 1c9d5df)

| Where | What exists | Consequence |
|-------|-------------|-------------|
| `engine/architect_engine/interior.py:7` `CATALOG` | 10 items, each a tuple `(name, width, depth, height, material)` | No components, construction, style, LOD or parameters exist anywhere |
| `interior.py:62` `_furniture_op` → `validate.py:31` `box()` | every item becomes **one** `box` operation | A "Double Bed" is a 1600 × 2000 × 500 mm block |
| `extension/architect_ai/builder.rb:61` `OPS` | only `box` (rectangle + push-pull) and `paint` | The builder cannot make curves, profiles, cushions, legs or reusable parts |
| `builder.rb:40` `box` | each piece is a plain Group with one material | No component definitions (no reuse), no tags, no stored spec, no edit-in-place |
| `interior.py` `LAYOUTS` | 4 rule-based room layouts with clearance checks | Worth keeping: placement logic is independent of furniture geometry |
| `materials.py` | 14 flat colours | No textures, no finish specifications |
| `actions.rb` BOQ | furniture counted as box volume | Not a furniture schedule (no item / finish / hardware lines) |

**Why it is box-like:** the data model only has bounding sizes, and the geometry vocabulary only has boxes.
No amount of tuning the existing functions can fix that; it needs a spec model and a richer geometry vocabulary.

**Reusable, keep as is:** Jobs (progress, cancel), Builder's one-undo-step / rollback pattern, the units system,
room layout + clearance rules, panel and action plumbing, the self-test harness, materials-by-name.

**Honesty fix (first thing after approval):** until real models exist, the panel and catalogue label current
items "Placeholder block (space only)", so a block is never presented as furniture.

SketchUp 2026 APIs checked for the new design (all available since 2019 or earlier): `Geom::PolygonMesh` +
`Entities#add_faces_from_mesh` with soft/smooth edges (cushions, rounded forms), `Entities#add_curve` +
`Face#followme` (profiles, mouldings, piping), `DefinitionList#add` / `add_instance` (reusable components),
`Layers`/tags, attribute dictionaries (store the spec on the instance), `Material#texture=` (textures).

## 2. Gap analysis

| Requirement | Today | Gap |
|-------------|-------|-----|
| Category-specific construction | none | everything |
| Extensive catalogue | 10 bounding boxes | spec templates per category |
| Components / sub-components | no | component tree + reusable SketchUp definitions |
| LOD 1–3 | no | per-generator detail levels + polygon budgets |
| Styles | no | style rules (proportions, legs, edges, profiles), not colours |
| Text-to-furniture, iterative edits | no | parser + spec patches + partial regeneration |
| Reference-image reconstruction | no | image analysis + user scale + spec review |
| Specification sheets, cutting lists | no | spec model with provenance; panel-based casework |
| Textured materials | flat colours | licensed PBR library |
| Furniture schedule in BOQ | volume only | item / finish / hardware schedule |
| Visual QA | none | rendered test sheets + your sign-off |

## 3. Recommended architecture

```
Text command ─┐                     ┌─ Catalogue template (category + style defaults)
Reference img ┼─► Furniture Spec ◄──┤
Studio editor ┘   (JSON, versioned) └─ User edits / approvals
                     │  every value: {value, source: user|standard|measured|inferred|assumed, confidence}
                     ▼
        Category generator (engine, Python)  ──  shared parts library
        sofa · sectional · bed · casework (wardrobe, dresser, kitchen, vanity, TV unit) · table · chair · desk ...
        parts: frame, seat/back cushion (rounded mesh), arm profiles, legs (tapered/turned/sled/plinth/metal),
               panels with edge profiles, doors, drawers, hinges/runners, handles, mattress, pillows, bedding
                     │  geometry ops: mesh · profile_extrude · sweep · component(definition, instances) · box
                     ▼
        Builder (SketchUp Ruby): one component definition per item, nested reusable sub-components,
        tags "AI Furniture/<category>", spec stored as attributes, one undo step, rollback on error
                     ▼
        Outputs: model in SketchUp · spec sheet · cutting list (casework) · material & hardware schedule · BOQ lines
```
- **Engine owns design logic** (testable in Python); Ruby only builds. Same split as today.
- **Provenance on every value** is how "never pretend" is enforced: the spec sheet prints source and confidence;
  anything `inferred`/`assumed` is highlighted and must be confirmed before "final".
- **Partial regeneration:** each component has an id and a parameter hash; an edit ("add two drawers") patches
  the spec, and only components whose hash changed are rebuilt inside the existing definition.
- **Casework is panel-based** (sides, top, bottom, back, shelves, rails at real board thicknesses), so cutting
  lists and board schedules are computed from the model, not invented.
- **LOD:** LOD1 recognisable silhouette (low segments); LOD2 real components and materials; LOD3 bevels,
  seams, piping, stitching lines, handles in detail. Polygon budgets per LOD and category are test limits.

## 4. Reference-image reconstruction strategy
1. You upload 1+ images (front/side/rear/top/perspective) and give **one** scale: overall width, a standard size
   ("queen bed"), or a reference object.
2. Analysis (local vision-language model, §10): category, style, component list, materials/colours, proportion
   ratios, visible details. Front/side views also get silhouette tracing (OpenCV) for real profiles — armrest
   curves, headboard outlines, leg tapers — which keeps the distinctive design.
3. The system writes a **draft spec**: each value marked `measured` (from a traced profile + your scale),
   `inferred` (estimated from the image) or `assumed` (hidden construction, e.g. back panel, frame inside).
4. You review/correct; then the procedural generator builds it, editable per component.
5. Optional, only if licences check out (§6): image-to-mesh models for sculptural forms that parametric parts
   cannot express — inserted as a clearly labelled non-parametric mesh, never as an editable parametric model.

Limits stated up front: one photo cannot give true dimensions or hidden construction; perspective distortion
limits profile accuracy unless the view is near-orthographic; organic carved ornament is approximated.

## 5. Text-to-furniture strategy
- **Deterministic parser first (free, offline):** dimensions in any unit ("7-foot", "2100 mm", "for eight
  people" → standard seat widths), category, configuration (L-shaped, king), materials and counts. Covers your
  examples' measurable parts without any AI.
- **Local LLM for free-form wording (optional, §10):** turns text into a spec patch **validated against the
  schema**; it can only choose from catalogue parts and styles, so it cannot invent geometry.
- **Iterative commands** become spec patches: "make it wider" → width +10 % (asks if you want a value),
  "replace the legs with a metal base" → swap leg part, "three alternatives" → three style-rule variants.
  Ambiguous commands ask a question instead of guessing.

## 6. Asset library and licensing strategy (nothing downloaded without approval)

| Source | Licence (to verify per item before use) | Use |
|--------|------------------------------------------|-----|
| ambientCG, Poly Haven textures | CC0 | fabrics, woods, metals, stone (small downloads per texture) |
| Poly Haven models | CC0 | few furniture models; reference only |
| SketchUp 3D Warehouse | 3D Warehouse terms (use in your projects; not redistribution in our catalogue) | you insert per project; never bundled |
| Manufacturer BIM/SketchUp objects | per manufacturer | specific products in client work |
| Sketchfab / others | per model (CC-BY, CC-BY-NC, paid) | only CC0/CC-BY with attribution recorded |
| Image-to-mesh models (e.g. TripoSR, TRELLIS, Hunyuan3D) | differ: some MIT, some with commercial or regional restrictions | research only until each licence is checked and you approve |

Every asset records source, licence and attribution in its attributes; nothing pirated or unlicensed.

## 7. Catalogue roadmap (expandable: new item = new template + generator options, no code change for variants)
1. Core: straight / L / U / modular sofas, armchair, coffee & side tables, beds (single→king, platform,
   upholstered, panel, storage) with mattress/pillows/bedding, bedside tables, wardrobes (hinged/sliding,
   internal fittings), dining tables (rect/round/oval, capacity) and chairs.
2. Casework system: dressers, TV/media units, bookshelves, consoles, crockery/buffets, kitchen base/wall/tall,
   islands, pantry/corner units, countertops, vanities, shoe racks, study tables.
3. Office and commercial: executive desks, workstations, conference tables, office/visitor chairs, reception,
   retail displays and counters.
4. Children's, outdoor, hospitality, institutional; custom built-in joinery.

## 8. Development phases and dependencies

| Phase | Content | Needs approval for |
|-------|---------|-------------------|
| F0 | Honesty relabel; furniture spec schema with provenance; Builder ops `mesh`, `profile_extrude`, `component` | — |
| F1 | Generators: sofa (straight/L), bed (+mattress, pillows, bedding), wardrobe (panel casework) at LOD1–2; visual QA harness | — |
| F2 | Tables, dining chairs, casework family (dresser, TV unit, kitchen modules), cutting lists, spec sheet | — |
| F3 | Furniture Studio UI: catalogue, search/filters, dimension/material/style/LOD editors, component editor, variations, preview → approve → insert | — |
| F4 | Text-to-furniture: deterministic parser; iterative edit patches | local LLM install (§10) for free-form text |
| F5 | Reference images: upload, silhouette tracing, scale, draft spec review | OpenCV (pip, ~60 MB); local vision model (5–8 GB) |
| F6 | CC0 texture library, LOD3 detailing, furniture schedule in BOQ, exploded views | texture downloads |
| F7 | Catalogue expansion (§7 groups 3–4) | — |

Runs in parallel with CAD Phase 3 (which waits for your drawings). F0–F3 are fully local and free.

## 9. Testing and visual quality assurance
- **Code tests (engine):** required components present per category, overall and component dimensions within
  tolerance, proportion rules (seat height, depth, arm height, mattress fit), hierarchy, materials assigned,
  polygon count within LOD budget, spec provenance present, edits rebuild only the touched components.
- **SketchUp tests (fresh launches):** build each test item, check solids where expected, face orientation,
  component reuse (e.g. 4 legs = 1 definition), tags, undo/rollback, unit display, BOQ lines.
- **Visual QA:** the self-test renders every test item from front / side / perspective at fixed cameras to PNG
  and writes a contact sheet; I inspect them before reporting, and **you sign off per category**. Only signed-off
  categories lose the "placeholder" label. Test set: sofas and sectionals, beds and headboards, dining table +
  chairs, wardrobes and modular cabinetry, office furniture, text-created items, image-reconstructed items,
  iterative edits.

## 10. Local hardware and what is free vs. extra

Your machine: RTX 3080 Ti Laptop 16 GB VRAM, 32 GB RAM, i9-12900H, 563 GB free on A:.

| Capability | Runs locally free | Extra install / model | Notes |
|------------|------------------|-----------------------|-------|
| Procedural furniture, all LODs, catalogue, spec sheets, cutting lists, Studio UI | yes | none | CPU-light; LOD3 sofa ≈ 20–50k faces, fine in SketchUp |
| Text commands (structured: sizes, materials, counts, configurations) | yes | none | deterministic parser |
| Free-form text understanding | yes, after install | Ollama + 7–14B model, 5–9 GB VRAM, 5–10 GB disk | optional; offline |
| Reference-image analysis | yes, after install | vision-language model 7B, 6–8 GB VRAM; OpenCV | one heavy model at a time |
| Image-to-mesh for sculptural forms | maybe | 6–16 GB VRAM models; licences vary | research only |
| Photo-real textures | yes, after download | CC0 libraries, a few MB each | approval per batch |
| Paid APIs | not needed | — | none proposed |

## 11. What I need from you
1. Approval of this architecture and phase order (F0 → F3 are local and free).
2. Your house standards, if any: preferred board thicknesses, typical sofa seat heights, hardware brands.
3. 2–3 reference photos of furniture you want recreated first (for F5 planning; not needed for F0–F3).
