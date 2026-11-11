# Roadmap checklist: every item of the AI6–AI14 command, with its status

This checklist is updated after every milestone. **Done** means it works from the instruction to an editable SketchUp result, with tests and a visual review. **Partial** says what exists and what is missing. **Open** means not started. Nothing is left out silently: an item that is not done stays here as open.

Source: [ROADMAP_AI6_AI14.md](ROADMAP_AI6_AI14.md), the owner's command, condensed. Evidence: [PRO_PROGRESS.md](PRO_PROGRESS.md). Gaps: [CONTINUOUS_IMPROVEMENT_REGISTER.md](CONTINUOUS_IMPROVEMENT_REGISTER.md).

## AI6: house intelligence (done, e192514)

| Item | Status | Evidence |
|---|---|---|
| Project context (`project.py`), relations, impact, coherence, recommendations | Done | `test_project`, flow `ai6_*` |
| Budget tiers and estimate without invented prices (`budget.py`) | Done | `test_project.Budget` |
| Design memory | Done | AI5 / AI6 flow |

## AI7: architectural modelling

| Item | Status | Evidence / what is missing |
|---|---|---|
| Ceilings: gypsum false, cove, island raft, slats, baffles, beams, layered | Done | M1 1331d15 |
| Ceilings: grid / metal, curved, irregular | Open | M7 |
| Floors: herringbone, chevron, border band, around the stair well, across passages | Done | M2 2be2ca8, M4 2b5aac0 |
| Glass, glazed-timber and slatted partitions with doors, hardware and motion | Done | M3 27a7c07 |
| Wall finish per wall, dado and picture rails, passages trimmed at cross walls | Done | M5 d200dae |
| Layered wall systems by material (brick, AAC, concrete, gypsum, cavity, insulated) | Partial | Brick plus plaster and paint linings exist; material-typed assemblies are open (M7) |
| Door and window families with hardware and real movement | Partial | 16 families, 14 with motion; French, louvred and corner windows are open (M8) |
| Façade: stone and brick cladding, screens, louvres, fins, pergolas, canopies, gates | Partial | Chajjas, render, plinth band, balcony and terrace railings exist; the rest is M9 |
| Staircases: straight, L, U, dogleg, checked against standards, one per storey pair | Done | M6 (`stairs.py`, STR-005) |
| Staircases: spiral, curved, floating, cantilevered, ramps | Open | CI-019 |
| Roofs: flat, sloped, gable, hip, curved, terraces, drainage | Partial | Flat roof slab, parapet and terraces exist; sloped roofs are M10 |
| Site: boundary, levels, plinth, foundations, retaining walls, paving, ramps, steps | Partial | Plinth band only; the rest is M11 |
| Structure (visual): columns, beams, lintels, slabs, plinth beams, parapets | Partial | Columns, lintels, slabs and parapet exist; beams and plinth beams are open |
| Every object: dimensions, names, tags, hierarchy, materials, parameters, provenance, LOD | Partial | Uneven LOD across families |
| Room choices survive plan edits | Done | M4 room anchors |

## AI8: furniture and joinery engineering

| Item | Status |
|---|---|
| Full catalogue: living, bedroom, dining, kitchen, bathroom, office | Partial: 17 studio templates; gaps per room are listed in AI8 |
| Manufacturing parts: panels, shelves, backs, shutters, drawers, rods, hinges, runners, plinths, edge banding; bed rails, slats, lift-up; sofa frames, seats, piping | Partial: casework boards and cutting lists exist |
| Board materials and thicknesses: BWP, BWR, MDF, HDF, particle board, solid wood, veneer, laminate, acrylic, glass, metal, stone, upholstery | Open |
| Working mechanisms with arc, collision and clearance checks | Partial: motion exists, checks are open |
| Custom furniture from a text brief: spec, questions, alternatives, preview, components, views, schedules, cutting list, BOQ | Done for casework (AI8-M1); beds and sofas take size only |
| Joinery and exploded views (CI-006) | Done (AI8-M2) |
| Procedural library, saved approved designs, licence-checked sources | Partial |

## AI9: drawings and documentation

| Item | Status |
|---|---|
| Architectural drawings: plans, dimensioned and setting-out plans, elevations, sections, stairs, roof | Partial: the presentation package has plans, cutaways and RCP views (viewport) |
| Interior drawings: furniture, flooring, wall finishes, RCP, lighting, electrical, joinery elevations | Partial |
| Construction details | Open |
| Annotation without overlaps: dimensions, levels, grids, labels, tags, scales, north, legends | Open |
| Schedules: rooms, doors, windows, furniture, materials, finishes, lighting, electrical, hardware, joinery, cutting lists | Partial: doors, windows, partitions, stair, furniture cutting lists |
| BOQ from geometry with deductions and wastage; each quantity's basis marked | Partial: BOQ rows with basis |
| Validated exports: PDF, DWG/DXF, CSV, XLSX, images, SKP | Partial: CSV, images, SKP |

## AI10: materials, lighting, rendering

| Item | Status |
|---|---|
| PBR materials: roughness, metal, normal, bump, scale, rotation, grain, UVs | Partial |
| Daylight, sun studies, every fitting type | Partial |
| Cameras: eye level, wide, details, axonometric, exploded, exterior, walkthrough | Partial: package views |
| Renderer adapters documented (Enscape, V-Ray, D5, Twinmotion, Blender/Cycles) | Partial: Cycles export exists (CI-004) |
| Render quality control; renders and previews labelled | Partial |

## AI11: validation

| Item | Status |
|---|---|
| Geometry, architectural, interior and documentation checks | Partial: `validation.py`, 27 rules |
| Configurable rule engine (id, category, description, source, project types, parameters, severity, method, result, correction); Indian and international presets | Partial |
| Defect register: severity, location, evidence, status, regression test | Partial: the CI register (manual) |
| Acceptance: seeded defects detected, located and classified | Open |

## AI12: end-to-end production

| Item | Status |
|---|---|
| Pipeline from new project to delivery | Partial: steps exist as separate actions |
| Orchestrated tasks: dependencies, status, retry, cancel, resume | Open |
| Partial regeneration, versioning, rollback, delivery package | Partial |
| Acceptance runs: apartment, larger house, multi-floor, reference-image project, custom furniture, with times and failures | Open |

## AI13: application and dashboard

| Item | Status |
|---|---|
| Dashboard: projects, progress, activity, errors, backups, search | Open |
| Workspace navigators and managers | Partial: panel |
| Central AI interface and contextual assistant | Partial: the AI5 assistant |
| Health checks, logs, recovery, backups, one-click setup | Partial |

## AI14: continuous improvement

| Item | Status |
|---|---|
| Module audit, evidence-based scorecard | Open |
| Benchmark projects: 1–4 BHK, villa, duplex, irregular plot, multi-floor, styles | Open |
| Performance measurement | Open |
| A regression test for every fixed defect | Done since AI5 (the register's closed items name their tests) |

## System-wide

| Item | Status |
|---|---|
| Indian and international profiles: units, boards, NBC-related checks, accessibility, climate | Partial: the knowledge base rules (NBC 2016, IS 1742) |
| Sustainability: daylight, ventilation, orientation, shading, water | Partial: sun-based plan assessment, the window check |
| Ergonomic profiles | Partial |
| Offline collaboration: revisions, approvals, notes, change tracking | Partial: versions and history |
| Interoperability: DXF/DWG, IFC, PDF, CSV/XLSX, Blender, LayOut, tested with real files | Partial |
| Searchable knowledge library with provenance | Partial: the knowledge rules |
| Security: no AI-generated code run; validated operations only | Done (by design, tested in AI4 and AI5) |
