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
| Staircases: spiral, curved, floating, cantilevered, ramps | Partial: spiral done in the engine (`stairs.plan("spiral")`, wedge treads round a column, every stair rule checked on the walk line, built by `cad_house`, asked for in words; `test_elevations`); curved, floating, cantilevered, ramps open | CI-019 |
| Roofs: flat, sloped, gable, hip, curved, terraces, drainage | Partial | Flat roof slab, parapet and terraces; gable and hip roofs (`roofs.py`: closed meshes, clay tile pitch and eaves checks, built in place of the parapet, drawn on the elevations, asked for in words; `test_elevations`); curved roofs and drainage open |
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
| Architectural drawings: plans, dimensioned and setting-out plans, elevations, sections, stairs, roof | Partial: a DXF floor plan per storey with walls, rooms, areas, tags and overall dimensions (AI9-M1); exterior elevations (four facades: openings at sill and head, balconies, pilasters, levels, sloped roofs) and a cross-section drawn as sheets from the planner's floors (`elevations.building_sheet`); no setting-out plan |
| Interior drawings: furniture, flooring, wall finishes, RCP, lighting, electrical, joinery elevations | Partial: RCP and room views (package); flooring, finish and lighting **schedules** (AI9-M1); no electrical or switch layouts |
| Construction details | Partial: one sheet of typical details (`details.detail_sheet`): D1 external wall section from the apron to the coping, D2 floor and skirting, D3 bathroom floor, D4 stair tread and handrail, D5 eaves when the roof is sloped; scale bars, levels, title block; reviewer scores 8 and 8.5/10 (`test_elevations`). Open: intermediate floor junction, text size and break lines, stair proportion (2R+G) from `stairs.py` |
| Annotation without overlaps: dimensions, levels, grids, labels, tags, scales, north, legends | Partial: room labels, areas, opening tags and overall dimensions, with overlaps prevented (tested); levels, grids, north arrow, scale and legends open |
| Schedules: rooms, doors, windows, furniture, materials, finishes, lighting, electrical, hardware, joinery, cutting lists | Partial: rooms, openings, finishes, lighting, furniture, cutting lists and joinery done; electrical and hardware schedules open |
| BOQ from geometry with deductions and wastage; each quantity's basis marked | Done (AI9-M1: measured, calculated, schedule; configurable wastage) |
| Validated exports: PDF, DWG/DXF, CSV, XLSX, images, SKP | Partial: CSV, XLSX, DXF (re-opened and checked), images, SKP; PDF of the planner's sheets (`pdf_export.export`: one A3 landscape page per sheet, printed by the installed Chrome or Edge, page count and size checked); DWG open |

## AI10: materials, lighting, rendering

| Item | Status |
|---|---|
| PBR materials: roughness, metal, normal, bump, scale, rotation, grain, UVs | Done for every finish (`materials.audit`, 0 gaps); displacement and IOR are left to the renderer |
| Daylight, sun studies, every fitting type | Partial: sun and sky plus spot and bulb lights in Cycles; no sun-study animation; track and wall lights are emissive only |
| Cameras: eye level, wide, details, axonometric, exploded, exterior, walkthrough | Partial: eye level (composed), axonometric, walkthrough (AI10-M1), exploded furniture (AI8), exterior (package); no detail close-up composer |
| Renderer adapters documented (Enscape, V-Ray, D5, Twinmotion, Blender/Cycles) | Done as documentation (`RENDER_ADAPTERS.md`); only Cycles tested; V-Ray adapter open (needs a licensed session) |
| Render quality control; renders and previews labelled | Partial: labelling done; automatic render quality control open |

## AI11: validation

| Item | Status |
|---|---|
| Geometry, architectural, interior and documentation checks | Partial: 29 rules; schedule and BOQ consistency checks in the export; drawing-to-model consistency open |
| Configurable rule engine with presets, sources and no invented requirements | Done (AI11-M1) |
| Defect register: severity, location, evidence, status, regression test | Done (AI11-M1; kept across exports) |
| Acceptance: seeded defects detected, located and classified; safe fixes; approval for the rest | Done (`test_ai11`) |

## AI12: end-to-end production

| Item | Status |
|---|---|
| Pipeline from new project to delivery | Done for a structured brief (AI12-M1); CAD or PDF intake and rendering are not in the pipeline yet |
| Orchestrated tasks: dependencies, status, retry, cancel, resume | Done (`test_ai12`) |
| Partial regeneration, versioning, rollback, delivery package | Done: inputs-hash reuse, plan versions, manifest and `model.skp` |
| Acceptance runs: apartment, larger house, multi-floor, reference-image project, custom furniture, with times and failures | Done: 8 projects, 8 delivered (`PIPELINE_RUNS.md`) |

## AI13: application and dashboard

| Item | Status |
|---|---|
| Dashboard: projects, progress, activity, errors, backups, search | Done (AI13-M1); "new project" and "open project" buttons are open |
| Workspace navigators and managers | Partial: the panel's tabs; floor and room navigators open |
| Central AI interface and contextual assistant | Partial: the AI5 assistant and selection actions |
| Health checks, logs, recovery, backups, one-click setup | Done: health, setup check (installs nothing), load-error log, pipeline resume; automatic backups open |

## AI14: continuous improvement

| Item | Status |
|---|---|
| Module audit, evidence-based scorecard | Done (`tools/scorecard.py`, `SCORECARD.md`) |
| Benchmark projects: 1–4 BHK, villa, duplex, irregular plot, multi-floor, styles | Partial: 1–4 BHK, a larger residence, a duplex, reference-image and furniture projects; villa and irregular plot open |
| Performance measurement | Partial: times per pipeline task; RAM, VRAM and SketchUp responsiveness not measured |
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

## Master command 2026-11-12: procedural design engine (status in `docs/IMPLEMENTATION_STATUS.md`)

- [x] P0 audit (Blender plugin, Skills, Replica, the three GitHub MCPs, Blender, Coohom, ARCHITECT AI)
- [x] P1 reverse-engineer blender-mcp (source) - `docs/BLENDER_TO_SKETCHUP_REVERSE_ENGINEERING.md`
- [x] P2 capability translation matrix (40 rows with status)
- [x] P3 engine architecture (first version) - `docs/SKETCHUP_PROCEDURAL_ENGINE.md`, `docs/ARCHITECT_AI_ENGINE_ARCHITECTURE.md`
- [x] P4 procedural geometry kernel 0.1.0 - 24/24 checks in SketchUp (`docs/TEST_REPORT.md`)
- [x] P4 UVs (box projection, world scale), solidify, trimmed herringbone (49/49); swept profiles with holes open
- [x] P5 parametric casework with construction, cut list, clickable doors and drawers, exploded copy (29/29)
- [x] P5 slice: stairs (straight, spiral), railings, doors, windows, dining table, dining chair, sofa on the kernel with checks and tools (58/58)
- [x] P5 modular kitchen on the kernel: runs of casework units, worktop with boolean cut-outs, sink, hob, hood, tap, corner blind panel and filler, splashback and floor tiles, NKBA planning checks (85/85)
- [x] P5 structure and envelope on the kernel: RC frame with wells, dog-leg stair, curtain wall with fins and spandrels, glass balustrade, parapet, pergola (112/112)
- [ ] P5 pitched roofs, layered walls; TV units, beds and further families on the kernel (open)
- [x] P6 drawing engine first slice: section-cut scenes, dimension chains, markers, LayOut sheets at true scale, title block, PDF (33/33)
- [x] P6 drawing engine slice 2: RCP, schedules and sheet index as tables, sheet labels clear of the drawing (35/35)
- [x] P6 drawing engine slice 3: section hatches and line-weight classes (37/37)
- [x] P6 drawing engine slice 4: joinery details at 1:5 (39/39)
- [x] P6 services layouts: E-101 electrical, E-102 lighting and switching (47/47)
- [x] P7 slice: light rig from the model + PBR presets + Cycles render through the Blender link (73/73)
- [x] P7 LED strips as area lights in the Blender light rig; render exposure (85/85)
- [ ] P7 IES, procedural textures, coves, photometric levels; V-Ray scripted renders blocked (open)
- [x] P8 engine functions as allow-listed Claude tools: 6 proc_* tools with closed schemas (46/46)
- [x] P8 proc_kitchen: a kitchen from a brief (planner + builder, chimney unit with shutters over every hood); 10 tools (87/87)
- [x] P9 Blender as a separate application: own window or headless, allow-listed socket, model/camera/render/save, crash isolation (72/72, both modes); non-blocking renders open
- [x] P10 cross-engine exchange: IFC classes, 8 export formats validated, IFC/DAE/GLB round trips incl. Blender (64/64); binary FBX, USD, IFC property sets open
- [x] P11 benchmark B: modular kitchen built, checked against the planning guidelines, documented (7 sheets) and rendered (85/85)
- [x] P11 benchmark C: neo-classical living room - panelling by rule, fireplace, tray ceiling, chandelier, furniture group; 6 sheets; render (98/98)
- [x] P11 benchmark D: biophilic restaurant - green wall, grown tree, baffle ceiling, seating; IBC occupant load and egress measured; 4 sheets; render (105/105)
- [x] P11 benchmark E: complex architecture - RC frame, stacked dog-legs to the roof, guards, curtain wall, parapet, head room, pergola; headroom by rays; 7 sheets; render (112/112)
- [x] P11 benchmark F: furniture manufacturing - machining from the model, nesting, banding, hardware, DXF per panel, CNC and nesting sheets (122/122)
- [x] P11 benchmark G: complete residence - two storeys, 19 rooms, kitchen + utility, 5 baths, stair, balcony, site; rooms, fittings, doors, stair and setbacks measured; 11 sheets; renders; GPT round 2 8.0 / 10 (133/133)
- [ ] P11 benchmark A (in progress in its own session)
