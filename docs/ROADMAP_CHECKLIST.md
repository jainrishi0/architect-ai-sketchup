# Roadmap checklist: every item of the AI6–AI14 command, with its status

This checklist is updated after every milestone. **Done** means it works from the instruction to an editable SketchUp result, with tests and a visual review. **Partial** says what exists and what is missing. **Open** means not started. Nothing is left out silently: an item that is not done stays here as open.

Source: [ROADMAP_AI6_AI14.md](ROADMAP_AI6_AI14.md), the owner's command, condensed. Evidence: [PRO_PROGRESS.md](PRO_PROGRESS.md). Gaps: [CONTINUOUS_IMPROVEMENT_REGISTER.md](CONTINUOUS_IMPROVEMENT_REGISTER.md).

## AI4 and AI5 (before this checklist)

| Item | Status | Evidence |
|---|---|---|
| AI4: local LLM brief extraction, conversation, brief to programme to drafted plan | Done | `llm.py`, `programme.py`, `layout_solver.py`; `test_llm`, `test_layout_solver`, `test_plan_edit` (recorded fixtures; invalid model output rejected). The drafted plans were judged wrong by the owner (CI-001): replaced by `planner.py`, `test_planner` |
| AI5: vision, reference images to design parameters | Done | `vision.py`; `test_vision` (visible and inferred labels; user dimensions authoritative) |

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
| Ceilings: grid / metal, curved, irregular | Partial | M7 (2026-11-14, engine): a 600 x 600 grid ceiling (lay-in tiles, main and cross tees, no sliver tile at a wall, lights fitted in the tiles), a linear aluminium strip ceiling on carriers, a curved barrel-vault ceiling; asked for in words ("grid ceiling", "metal ceiling", "vaulted ceiling"); quantities from the geometry (`test_ai7.SuspendedAndCurvedCeilings`). Not yet built and reviewed in SketchUp. Open: irregular (non-orthogonal) rooms: every ceiling feature needs an orthogonal room |
| Floors: herringbone, chevron, border band, around the stair well, across passages | Done | M2 2be2ca8, M4 2b5aac0 |
| Glass, glazed-timber and slatted partitions with doors, hardware and motion | Done | M3 27a7c07 |
| Wall finish per wall, dado and picture rails, passages trimmed at cross walls | Done | M5 d200dae |
| Layered wall systems by material (brick, AAC, concrete, gypsum, cavity, insulated) | Partial | 2026-11-14: `wall_systems.py` build-ups for brick 230 / 115, AAC, RCC, gypsum drywall, cavity and insulated brick, with U-values (typical conductivities, to confirm) and per-layer quantities of the model's walls in the BOQ (`documents.wall_layers`, `test_ai7.WallSystems`). Open: the layers drawn as separate solids in SketchUp (walls stay one solid at their drawn thickness) |
| Door and window families with hardware and real movement | Partial | 18 families, 16 with motion: French (true divided lights, three panes a leaf) and louvred (glass blades turning on their own axes, a lever) added 2026-11-14 (`test_opening_families`, `test_ai7.FrenchAndLouvredWindows`). Open: corner windows (they need two walls meeting at a glazed corner: a change in the builder's opening model, not a family) |
| Façade: stone and brick cladding, screens, louvres, fins, pergolas, canopies, gates | Partial | Chajjas, render, plinth band, balcony and terrace railings; 2026-11-14 (`facade.py`, AI7-M9): coursed stone or brick-slip cladding cut round the openings, vertical aluminium fins between openings, louvres over the windows (in place of their chajjas), a perforated jaali screen, a glass entrance canopy on steel arms, a timber pergola; the design's `facade` (per side N/S/E/W: cladding, fins, louvres; a canopy) builds them on the render line (`test_ai7.Facade`, `FacadeInTheBuild`; elevation projection checked). Open: screens and pergolas are not yet placed by the builder (no terrace / screen position in the design), asked for in words (the NL engine is the main session's), gates (site.py, CI-001 session) |
| Staircases: straight, L, U, dogleg, checked against standards, one per storey pair | Done | M6 (`stairs.py`, STR-005) |
| Staircases: spiral, curved, floating, cantilevered, ramps | Partial: spiral done in the engine (`stairs.plan("spiral")`, wedge treads round a column, every stair rule checked on the walk line, built by `cad_house`, asked for in words; `test_elevations`); since 2026-11-14 the plan sheet draws the stair type that is built (spiral, L, straight; a type that does not fit the room is drawn as the dogleg the builder falls back to; `test_elevations.SpiralStair`); ramps (2026-11-14, `ramps.py`: straight or switchback at 1:12, landings at both ends and every 9 m, handrails both sides on posts, refused with the space it needs; values from the Harmonised Guidelines 2021 held as assumptions to confirm; `test_ai7.Ramps`; not yet placed by the builder at an entrance); curved, floating and cantilevered stairs open | CI-019 |
| Roofs: flat, sloped, gable, hip, curved, terraces, drainage | Partial | Flat roof slab, parapet and terraces; gable and hip roofs (`roofs.py`: closed meshes, clay tile pitch and eaves checks, built in place of the parapet, drawn on the elevations, asked for in words; `test_elevations`); roof drainage (`drainage.py`: the terrace falls across its shorter side to the west or the rear, outlets on every low edge of an L or U plan, at least two, a long terrace falling both ways; eaves gutters on sloped and curved roofs; 100 mm down pipes slid clear of chajjas and balconies, drawn on the elevations; checks on area per pipe, run, screed depth and clearance, all stated assumptions); a curved barrel roof (RCC shell springing at the wall lines on upstand edge beams, sloped lips, rise 1/8-1/5 of the span, asked for in words); reviewer drainage 8, barrel 7.5 before the last fixes. Open: rainwater heads, lower-storey terraces, a roof over an L plan |
| Site: boundary, levels, plinth, foundations, retaining walls, paving, ramps, steps | Partial | `site.py`: a house on its plot (from the brief's plot, or "the plot is 30 x 60 ft") gets a boundary wall with piers, a vehicle and a pedestrian gate, a paver drive and parking bay, a path, entry steps with a 1 m landing at the real entrance (front or side), lawn and site levels, built by `cad_house` and drawn on a site plan sheet (setbacks, areas, coverage, north, scale bar, checks); checks for setbacks, parking, steps, gates and balcony clearance, all stated assumptions (`test_elevations`). The planner now fits a plot house at its outer faces, enters it from the road and keeps the front setback clear (CI001_PHASE2 milestone 18). Open: foundations, retaining walls, site ramps, services (septic, sump, rainwater pit), parking on short front setbacks (porch or stilt) |
| Structure (visual): columns, beams, lintels, slabs, plinth beams, parapets | Partial | Columns, lintels, slabs, parapet; plinth beams (2026-11-14): under every ground-floor wall and opening, 300 mm below the ground slab, in the BOQ structure volumes (`test_ai7.PlinthBeams`; engine only, SketchUp run not repeated). Open: floor and roof beams (the wall solids rise to the slab, so a beam needs the wall top split off: not done) |
| Every object: dimensions, names, tags, hierarchy, materials, parameters, provenance, LOD | Partial | Uneven LOD across families |
| Room choices survive plan edits | Done | M4 room anchors |

## AI8: furniture and joinery engineering

| Item | Status |
|---|---|
| Full catalogue: living, bedroom, dining, kitchen, bathroom, office | Partial: 17 studio templates; gaps per room are listed in AI8 |
| Manufacturing parts: panels, shelves, backs, shutters, drawers, rods, hinges, runners, plinths, edge banding; bed rails, slats, lift-up; sofa frames, seats, piping | Partial: casework boards and cutting lists exist |
| Board materials and thicknesses: BWP, BWR, MDF, HDF, particle board, solid wood, veneer, laminate, acrylic, glass, metal, stone, upholstery | Done in the engine (2026-11-14): `furniture/boards.py` catalogue (Indian standard, moisture class, stock thicknesses), the carcass / shutter / back board chosen per piece (`board_carcass`, `carcass_thickness`, ...), checked against the board's stock sizes, BWP by default in a sink base, an interior board in a wet place flagged; the choice reaches the cutting list (`test_ai8.Boards`). Not re-checked in SketchUp (no geometry change beyond a chosen thickness) |
| Working mechanisms with arc, collision and clearance checks | Done in the engine (2026-11-14): every front moves rigidly and clear of its own carcass (`test_casework_motion`); now also the area each shutter sweeps (rotated about its hinge) and each drawer pulls out into is checked against the other items at its height and the walls (`cad_house.front_sweeps`, rule CLR-003, `test_ai8.FrontClearance`). On the 2BHK benchmark it reports a basin vanity shutter opening into a wall and a shower screen (real: a filler is needed). Not shown in SketchUp yet |
| Custom furniture from a text brief: spec, questions, alternatives, preview, components, views, schedules, cutting list, BOQ | Done for casework (AI8-M1); beds and sofas take size only |
| Joinery and exploded views (CI-006) | Done (AI8-M2) |
| Procedural library, saved approved designs, licence-checked sources | Partial |

## AI9: drawings and documentation

| Item | Status |
|---|---|
| Architectural drawings: plans, dimensioned and setting-out plans, elevations, sections, stairs, roof | Partial: a DXF floor plan per storey with walls, rooms, areas, tags and overall dimensions (AI9-M1); exterior elevations (four facades: openings at sill and head, balconies, pilasters, levels, sloped roofs) and a cross-section drawn as sheets from the planner's floors (`elevations.building_sheet`); no setting-out plan |
| Interior drawings: furniture, flooring, wall finishes, RCP, lighting, electrical, joinery elevations | Partial: RCP and room views (package); flooring, finish and lighting schedules (AI9-M1); electrical points schedule and an electrical layout on each DXF plan (2026-11-14, layer E-POWER: switchboards by the doors, 6 A sockets round the rooms, all inside their rooms and matching the schedule; `test_ai9.ElectricalLayout`). Open: joinery elevations as plan-set sheets; AC, appliance and geyser points are scheduled but not positioned |
| Construction details | Done: two A3 sheets of typical details (`details.detail_sheets`): D-01 the external wall section from the apron to the coping, floor and skirting, bathroom floor; D-02 the stair tread and handrail, the eaves (sloped roof) and the intermediate floor at the wall (two storeys and more). Levels on one 3000 floor to floor, scale bars, break lines, text 2.5 mm at A3, title block; reviewer 9.1/10 (`test_elevations`). Not a structural design |
| Annotation without overlaps: dimensions, levels, grids, labels, tags, scales, north, legends | Done for the DXF plans (2026-11-14): room labels, areas, opening tags, overall dimensions, plus the structural grid from the modelled columns (bubbles, numbered / lettered, a grid dimension chain), the storey's FFL, a north arrow, a 0-5 m scale bar and a layer legend, no text on another (`test_ai9`). North is the drawing's +y (the planner's frame), not a surveyed north |
| Schedules: rooms, doors, windows, furniture, materials, finishes, lighting, electrical, hardware, joinery, cutting lists | Done (2026-11-14): electrical points (light points counted from the model; switchboards per door and sockets by knowledge-base rules, each row with its rule id and basis; assumptions marked; circuits stated as not designed) and hardware (every hardware line of the model's bills by category, modelled or schedule-only) join the rest, in CSV, XLSX (8 sheets) and the BOQ (`test_ai9`) |
| BOQ from geometry with deductions and wastage; each quantity's basis marked | Done (AI9-M1: measured, calculated, schedule; configurable wastage) |
| Validated exports: PDF, DWG/DXF, CSV, XLSX, images, SKP | Partial: CSV, XLSX, DXF (re-opened and checked), images, SKP; PDF of the planner's sheets (`pdf_export.export`: one A3 landscape page per sheet, printed by the installed Chrome or Edge, page count and size checked); DWG open |

## AI10: materials, lighting, rendering

| Item | Status |
|---|---|
| PBR materials: roughness, metal, normal, bump, scale, rotation, grain, UVs | Done for every finish (`materials.audit`, 0 gaps); displacement and IOR are left to the renderer |
| Daylight, sun studies, every fitting type | Partial: sun and sky plus spot and bulb lights in Cycles; no sun-study animation; track and wall lights are emissive only |
| Cameras: eye level, wide, details, axonometric, exploded, exterior, walkthrough | Done in the engine (detail close-ups added 2026-11-14): eye level (composed), axonometric, walkthrough (AI10-M1), exploded furniture (AI8), exterior (package), and detail close-ups of the key pieces (bed, kitchen counter, wardrobe, sofa, dining table, vanity, desk, stair: square-on to the front, 1.3 m eye height, inside the room, 40 degree lens; `test_ai10.DetailViews`), made into SketchUp scenes by the Scenes action (self-test `ai10_scenes` counts them; not yet run in SketchUp) |
| Renderer adapters documented (Enscape, V-Ray, D5, Twinmotion, Blender/Cycles) | Done as documentation (`RENDER_ADAPTERS.md`); only Cycles tested; V-Ray adapter open (needs a licensed session) |
| Render quality control; renders and previews labelled | Done in the engine (2026-11-14): `render_qc.check` / `python -m architect_engine.render_qc <folder>` measures blank, size, exposure, clipped highlights, crushed shadows and grain (stdlib + numpy PNG reader, `test_ai10.RenderQC`). Run on the existing Cycles renders: 13 pass, the premium theatre view warns (too dark, 37 % crushed), the white-background axonometrics warn on highlights. Open: called automatically after each render (the render adapters are being changed in another session) |

## AI11: validation

| Item | Status |
|---|---|
| Geometry, architectural, interior and documentation checks | Done (2026-11-14): 30 rules (CLR-003 added); schedule and BOQ consistency in the export; drawing-to-model consistency: every written DXF plan is read back and matched to the model (room outlines and areas, opening tags at their openings, overall dimensions) and the BOQ flooring to the finish schedule; a tampered drawing fails (`test_ai9.DrawingModelConsistency`) |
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
| Workspace navigators and managers | Done (2026-11-14): the panel's tabs, and a floor and room navigator on the Floor plan tab: lists the house's floors and rooms, shows one floor or one room on its own (the rest hidden, one Ctrl+Z restores), zooms to it, shows everything again (`House.navigator` / `navigator_show`; SketchUp self-test `ai13_navigator` passed, flow run 72/72) |
| Central AI interface and contextual assistant | Partial: the AI5 assistant and selection actions |
| Health checks, logs, recovery, backups, one-click setup | Done: health, setup check (installs nothing), load-error log, pipeline resume; automatic backups open |

## AI14: continuous improvement

| Item | Status |
|---|---|
| Module audit, evidence-based scorecard | Done (`tools/scorecard.py`, `SCORECARD.md`) |
| Benchmark projects: 1–4 BHK, villa, duplex, irregular plot, multi-floor, styles | Partial: 1–4 BHK, a larger residence, a duplex, a villa (4BHK G+1) and a narrow-plot house (30 x 80 ft), reference-image and furniture projects, all 10 delivered with times and peak memory (`docs/PIPELINE_RUNS.md`, 2026-11-14). Found: the pipeline drafts with the old solver (the narrow plot is ignored). Switched to the new planner and measured: its plans pass every planning check but the builder closes only some of their rooms (a 3BHK built 8 of 17 rooms: open living, dining and passages stay open), so the pipeline stays on the old solver until the builder handles the planner's plans (CI-001 session). Open: that switch; irregular (non-rectangular) plots |
| Performance measurement | Partial: times per pipeline task; the engine's memory per task (working set and peak, `pipeline.memory_mb`, `test_ai12.Memory`) in the pipeline state and the benchmark table. VRAM and SketchUp responsiveness not measured (renders and the build run in SketchUp or Blender) |
| A regression test for every fixed defect | Done since AI5 (the register's closed items name their tests) |

## System-wide

| Item | Status |
|---|---|
| Indian and international profiles: units, boards, NBC-related checks, accessibility, climate | Partial: the knowledge base rules (NBC 2016, IS 1742) |
| Sustainability: daylight, ventilation, orientation, shading, water | Partial: sun-based plan assessment, the window check |
| Ergonomic profiles | Partial |
| Offline collaboration: revisions, approvals, notes, change tracking | Partial: versions and history |
| Interoperability: DXF/DWG, IFC, PDF, CSV/XLSX, Blender, LayOut, tested with real files | Partial: DXF, PDF, CSV/XLSX, Blender; IFC4 (2026-11-14, `ifc_export.py`: project, site, building, storeys with elevations, a space per room, walls, slabs, columns, beams and lintels, doors, windows, the stair, coverings, furniture, sanitary and light fittings as faceted B-reps; written with the standard library, re-read and checked: schema, every reference defined, entity counts; in every delivery package; `test_ai9.IfcExport`, `test_ai12`). Not yet opened in a third-party IFC viewer (none installed; uploading the model to a web viewer was not done for privacy). LayOut (2026-11-14): one A3 page per AI scene, each a live viewport of a saved copy of the model, titled, re-opened and its pages counted (SketchUp self-test `interop_layout`: 25 pages). DWG waits for the ODA File Converter (the owner is installing it) |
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
