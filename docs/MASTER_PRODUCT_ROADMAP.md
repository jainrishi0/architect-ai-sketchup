# Master product roadmap (proposal for approval, 2026-11-05)

Baselines preserved:
- `42b6b84` / tag `furniture-f0-f3-review`;
- tag `furniture-f0-f3-approved`;
- I1 `473afcd`, A1 `8955b86`, demo `bd6d44c`, D1 `38e57aa`.

**Rules for every milestone:**
- a git tag before it starts;
- a separate commit;
- tests never weakened;
- visual review before the next milestone starts.

## 1. Implementation status (what is real today)
| Area | Implemented and tested | Incomplete | Disconnected | Missing |
|------|------------------------|------------|--------------|---------|
| Platform | engine, jobs, cancel, supervisor, units, packaging, one-step undo | | | installer, dashboard |
| Architecture | rectangular room, RCC frame (visual), wall layers + per-wall thickness, flush door, 3 window types, lintels, chajjas, partition with door, cove / flat ceilings + GI framing, skirting, cornice | reveal returns, sill tiles, C-profiles, swing symbols per scene | D1 features only via the demo (Build Room = A1) | polygon / multi-room plans, wall graph, curved / angled walls, stairs, roofs, slabs build-ups, most door / window types |
| Interior | layouts for 5 room types using F0–F3, keep-clear zones | layouts fixed per room type | | circulation analysis, accessibility, layout options |
| Furniture | F0–F3: 12 templates, approved as LOD 2 | soft furnishings (D11), edge treatments | | ~25 categories from the brief (desk, bookshelf, vanity, pantry, sectional, …), image-to-model |
| Interaction | — | | | everything (nothing moves) |
| Materials / rendering | 49 flat finishes, per-part and per-face assignment, viewport captures | | | PBR, textures, UVs, presentation cameras, any renderer integration, real lights |
| Lighting / electrical | fitting geometry, plates, junction boxes, schedules (modelled vs schedule-only) | | | renderer lights, circuits (engineering, out of scope without a validated workflow) |
| Drawings / BOQ | 4 scenes, BOQ with quantity + basis, furniture schedule, CSV | | | dimensioned plans, elevations, sections, RCP sheets, door / window schedules, LayOut sheets, cost estimates |
| CAD | DXF inventory, quality, compare, preview, native import with unit check | | not in the panel | recognition (waits for your DXF samples), DWG reading (ODA approval) |
| AI / images | — | | | vision model, image-to-model (approval needed) |
| Library | flat finishes, F0–F3 presets | | | asset library, texture sources (approval needed) |

## 2. Milestones (in order; each depends on the previous being reviewed)
| # | Milestone | Scope | Depends on | Approval needed before start |
|---|-----------|-------|------------|------------------------------|
| **B** | Universal architectural generator integration | RoomSpec + `building/` pipeline; demo as preset; Build Room presets (Plain shell default, Finished room); D1 limits: reveal returns + sill tiles, paint split at the ceiling, GI C-profiles, swing symbols per scene; backwards compatibility + "upgrade room" | D1 | none (no installs) |
| **A** | Professional visual quality & material pipeline | PBR material records + SketchUp 2025+ PBR, UV mapping, edge treatments (boards, handles, profiles), presentation cameras + viewport preview style, styling set (rugs, curtains, bedding drape, decor) | B | texture download source (Poly Haven etc.) **or** procedural-only; Pillow (optional) |
| **F** | Lighting & rendering integration | Blender Cycles adapter (glTF + script): materials, emitters → lights, cameras, sun; test renders; D5 / Twinmotion export guidance | A | **Blender install** |
| **C** | Interactive doors & windows | motion system (INTERACTIVE_COMPONENT_ENGINE.md) + the universal door / window system (types in data presets), collisions, UI, tests | B | none |
| **D** | Interactive furniture & joinery | regroup drawers / shutters / lids into assemblies (sizes unchanged), mechanisms, envelopes in layouts | C | none |
| **E** | Advanced furniture & manufacturing | new categories, LOD 3 detailing, joinery, presets, exploded views | D | none |
| **G** | Technical documentation & BOQ | dimensioned plans, elevations, sections, RCP, schedules, LayOut export, cost rates (user-entered) | B (+C for swings) | none |
| **H** | CAD recognition | walls / openings / rooms from your DXF samples, confidence + review, RoomSpec output | B | **your DXF / DWG samples**; ODA only if you approve |
| **I** | Image + dimensions → editable model | R1–R7 (FURNITURE_REFERENCE.md) | E | **vision model + OpenCV install** |
| **J** | Permanent asset library | LIBRARY.md L1–L7 with licensing | A | download policy |
| **K** | Plugin ecosystem compatibility | optional exports (DC attributes, Skalp / OpenCutList friendliness), verified compatibility table | C, G | none |
| **L** | Complete project workflow | multi-room projects, brief → plan → approve → build → furnish → document → render | B–H | AI model (Phase 4) |

Why **B before A**: the material and visual work must apply to every room, not only to the demo. If A came first, the
work would have to be redone after the pipeline is unified. A follows immediately and includes the first
client-presentation renders.

## 3. Per-milestone template
Every milestone delivers:
- scope and dependencies;
- technical design;
- implementation;
- engine tests;
- SketchUp integration tests;
- visual review;
- documentation;
- a separate commit;
- a rollback plan (tag before start; old code paths kept until the new path reproduces the baseline).

Acceptance criteria are in `QUALITY_ACCEPTANCE_CRITERIA.md`.

## 4. Honest constraints
- **No photoreal claim from the SketchUp viewport.** Real renders need an approved renderer install (F).
- **No structural or electrical engineering calculations:** the frame is visual and circuits are "not designed",
  unless a validated engineering workflow is approved later.
- **CAD recognition (H) cannot start** without your real drawings.
- **Image-to-model (I)** needs vision-model approval.
- **Scale:** this is a multi-month programme; each milestone is sized to one reviewable change.
