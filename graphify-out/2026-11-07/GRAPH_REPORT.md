# Graph Report - architect-ai-sketchup  (2026-11-07)

## Corpus Check
- 89 files · ~93,285 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: .dxf 2, (none) 1, .css 1)

## Summary
- 899 nodes · 1991 edges · 52 communities (42 shown, 10 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 98 edges (avg confidence: 0.84)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- SketchUp Actions Layer
- Room Shell & Openings Docs
- SketchUp Self-Test Harness
- Engine Job Bridge (Ruby)
- Casework Generators
- Room Pipeline & Demo
- Engine Server Tests
- Architecture Shell Code
- Ceiling & Trim Detailing
- CAD Inventory
- Lighting Fittings
- Finishes & Sofas
- Beds & Mesh Geometry
- BOQ & Materials
- Building Pipeline
- Engine Job Manager
- Interior Layouts
- Furniture Catalog
- Engine Supervisor (Ruby)
- Furniture Parts
- CAD Intake Tests
- SketchUp Builder
- Wall Finish Specs
- Furniture Spec & Presets
- Phase 3 CAD Plan
- Styling (Rugs, Curtains)
- Python Jobs
- CAD Read & Quality
- Pendant & Mesh Core
- Furniture Review Tool
- CAD Compare
- PBR Materials & Textures
- Extension Build Script
- Rounded Geometry
- Visual Quality Audit
- Solid Checks & Demo Tests
- CAD Preview
- Engine Design Decisions
- F0-F3 Furniture Review
- Insert Furniture & Server Tests
- Small group 40
- Small group 41
- Small group 42
- Small group 43
- Small group 44
- Small group 45
- Small group 46
- Small group 47
- Small group 48
- Small group 49

## God Nodes (most connected - your core abstractions)
1. `ArchitectAI::SelfTest` - 43 edges
2. `ArchitectAI::Actions` - 40 edges
3. `generate()` - 30 edges
4. `room_operations()` - 26 edges
5. `box()` - 25 edges
6. `EngineTest` - 24 edges
7. `inventory()` - 21 edges
8. `rounded_box()` - 19 edges
9. `cabinet()` - 17 edges
10. `resolve()` - 17 edges

## Surprising Connections (you probably didn't know these)
- `inspect()` --calls--> `load_standards()`  [INFERRED]
  tools/furniture_review.py → engine/architect_engine/furniture/spec.py
- `clashes()` --calls--> `overlap()`  [INFERRED]
  engine/tests/test_architecture.py → tools/furniture_review.py
- `intake()` --calls--> `sha256()`  [EXTRACTED]
  tools/cad_intake.py → engine/architect_engine/cad_inventory.py
- `intake()` --calls--> `inventory()`  [EXTRACTED]
  tools/cad_intake.py → engine/architect_engine/cad_inventory.py
- `intake()` --calls--> `summary()`  [EXTRACTED]
  tools/cad_intake.py → engine/architect_engine/cad_inventory.py

## Import Cycles
- 2-file cycle: `engine/architect_engine/building.py -> engine/architect_engine/presets.py -> engine/architect_engine/building.py`

## Hyperedges (group relationships)
- **CAD interpretation flow** — docs_phase3_cad_pipeline, docs_phase3_common_cad_model, docs_phase3_recognition_rules, docs_phase3_oda_file_converter [EXTRACTED 1.00]
- **Quality gates for milestone acceptance** — docs_quality_acceptance_criteria_technical_gate, docs_quality_acceptance_criteria_visual_gate, docs_quality_acceptance_criteria_interactive_gate [EXTRACTED 1.00]
- **Furniture design-to-implementation docs chain** — docs_furniture_furniture_engine_plan, docs_furniture_f0_f3_furniture_engine_report, docs_furniture_interaction_system_design, docs_furniture_reference_image_to_furniture, docs_interactive_component_engine_design [INFERRED 0.85]
- **Room build milestones I1, A1, D1, demo room** — docs_i1_one_pipeline, docs_a1_a1_architectural_shell, docs_demo_room_integrated_demo_room, docs_demo_d1_d1_detailing, docs_architectural_engine_integration_design [INFERRED 0.85]
- **Visual quality gap-closing plan** — docs_professional_visual_quality_audit_gap_closers, docs_rendering_and_material_pipeline_material_record, docs_rendering_and_material_pipeline_presentation_cameras, docs_rendering_and_material_pipeline_blender_cycles [INFERRED 0.85]

## Communities (52 total, 10 thin omitted)

### Community 0 - "SketchUp Actions Layer"
Cohesion: 0.07
Nodes (6): ArchitectAI, ArchitectAI::Actions, ArchitectAI, ArchitectAI::Bridge, ArchitectAI, ArchitectAI::Actions

### Community 1 - "Room Shell & Openings Docs"
Cohesion: 0.05
Nodes (50): A1 architectural shell v1, D1 flush door, W1 sliding window, W2 casement window, Openings model (wall, offset, width, height, sill), Architectural engine integration (design), Room presets (plain shell, finished room, demo master bedroom), ProjectSpec / RoomSpec, Implementation matrix (T/I/P/H/D/N/U), Repository audit and integration findings 2026-11-05 (+42 more)

### Community 2 - "SketchUp Self-Test Harness"
Cohesion: 0.11
Nodes (4): ArchitectAI, ArchitectAI::SelfTest, ArchitectAI, ArchitectAI::Units

### Community 3 - "Engine Job Bridge (Ruby)"
Cohesion: 0.09
Nodes (6): ArchitectAI, ArchitectAI::Jobs, ArchitectAI, ArchitectAI::AppObserver, ArchitectAI, ArchitectAI::Panel

### Community 4 - "Casework Generators"
Cohesion: 0.10
Nodes (20): _backs(), _bbox(), bedside(), bookcase(), cabinet(), add(), _drawer(), dresser() (+12 more)

### Community 5 - "Room Pipeline & Demo"
Cohesion: 0.12
Nodes (9): room_job(), demo_room(), _room(), clashes(), DemoDetailingTest, world_parts(), PipelineTest, UpgradeTest (+1 more)

### Community 6 - "Engine Server Tests"
Cohesion: 0.12
Nodes (3): EngineServer, make_server(), EngineTest

### Community 7 - "Architecture Shell Code"
Cohesion: 0.11
Nodes (14): default_openings(), _frames(), _layers(), _opening(), _returns(), room_operations(), out_in(), solid() (+6 more)

### Community 8 - "Ceiling & Trim Detailing"
Cohesion: 0.10
Nodes (15): _box(), ceiling(), cornice(), _cornice_profile(), _cut(), framing(), along(), junction_box() (+7 more)

### Community 9 - "CAD Inventory"
Cohesion: 0.14
Nodes (12): _geometry_key(), inventory(), _key(), _nesting(), walk(), summary(), _units(), _zero_length() (+4 more)

### Community 10 - "Lighting Fittings"
Cohesion: 0.12
Nodes (13): downlight(), _fitting(), profile_light(), table_lamp(), wall_light(), box(), door(), _frame() (+5 more)

### Community 11 - "Finishes & Sofas"
Cohesion: 0.14
Nodes (11): resolve(), l_shape(), _section(), straight(), coffee_table(), desk(), dining_chair(), dining_table() (+3 more)

### Community 12 - "Beds & Mesh Geometry"
Cohesion: 0.17
Nodes (12): bed(), duvet(), arc_points(), area(), _axis_samples(), _cross(), extrude(), frustum() (+4 more)

### Community 13 - "BOQ & Materials"
Cohesion: 0.12
Nodes (8): boq(), catalog(), list_materials(), _furniture(), _furniture_catalog(), _health(), main(), _slow()

### Community 14 - "Building Pipeline"
Cohesion: 0.14
Nodes (11): auto_fittings(), _bounds(), build(), item(), solid(), _ceiling(), _door_faces(), Kit (+3 more)

### Community 16 - "Interior Layouts"
Cohesion: 0.15
Nodes (7): interior(), _gap(), _generated_op(), _keep_clear(), layout(), _xy(), choice()

### Community 17 - "Furniture Catalog"
Cohesion: 0.23
Nodes (6): generate(), walk(), catalog(), size(), FurnitureTest, roles()

### Community 19 - "Furniture Parts"
Cohesion: 0.23
Nodes (10): translate(), board(), cushion(), eased(), handle(), hardware(), key(), leg() (+2 more)

### Community 20 - "CAD Intake Tests"
Cohesion: 0.21
Nodes (5): plan(), PreviewAndIntakeTest, RobustnessTest, tmp(), VersionsTest

### Community 22 - "Wall Finish Specs"
Cohesion: 0.17
Nodes (4): _side(), wall_finishes(), _get(), Spec

### Community 23 - "Furniture Spec & Presets"
Cohesion: 0.21
Nodes (6): _flatten(), load_standards(), _set(), demo_master_bedroom(), finished_room(), _merge()

### Community 24 - "Phase 3 CAD Plan"
Cohesion: 0.16
Nodes (13): Phase 3 CAD intelligence plan, CAD interpretation pipeline (validate to build), Common CAD model (Drawing, Layer, Block, Entity, Element), ODA File Converter (DWG to DXF), Profile-driven recognition rules with confidence, Phases 0 to 11, Project measurement system (Units), DXF import scale verification (+5 more)

### Community 25 - "Styling (Rugs, Curtains)"
Cohesion: 0.16
Nodes (6): curtains(), fit(), _overlap(), pleats(), rug(), rug_rect()

### Community 27 - "CAD Read & Quality"
Cohesion: 0.26
Nodes (7): read(), sha256(), _centre(), _ends(), quality(), _quantile(), QualityTest

### Community 28 - "Pendant & Mesh Core"
Cohesion: 0.24
Nodes (4): pendant(), lathe(), Mesh, mesh()

### Community 29 - "Furniture Review Tool"
Cohesion: 0.23
Nodes (5): inside(), inspect(), main(), overlap(), parts()

### Community 30 - "CAD Compare"
Cohesion: 0.24
Nodes (6): compare(), _diff_counts(), _mm(), dwg_release(), intake(), write()

### Community 31 - "PBR Materials & Textures"
Cohesion: 0.26
Nodes (4): PbrRecordsTest, fetch(), get(), pin()

### Community 32 - "Extension Build Script"
Cohesion: 0.29
Nodes (4): build(), install(), _ours(), write_engine_config()

### Community 33 - "Rounded Geometry"
Cohesion: 0.22
Nodes (5): bounds(), rounded_box(), grid(), project(), GeometryTest

### Community 34 - "Visual Quality Audit"
Cohesion: 0.22
Nodes (9): Professional visual quality audit, V1 flat colour materials, Gap closers: PBR, edge treatments, presentation cameras, renderer, styling, V2/V3 no lighting, viewport capture used as render, Rendering and material pipeline, Material record and SketchUp 2025+ PBR, Presentation cameras and viewport preview style, Texture sources (Poly Haven, ambientCG, procedural) (+1 more)

### Community 35 - "Solid Checks & Demo Tests"
Cohesion: 0.22
Nodes (4): _validate(), check(), DemoRoomTest, D1LimitsTest

### Community 36 - "CAD Preview"
Cohesion: 0.36
Nodes (3): _colour(), _flatten(), preview_svg()

### Community 37 - "Engine Design Decisions"
Cohesion: 0.25
Nodes (5): GPU budget (16 GB VRAM, one model at a time), Engine security: 127.0.0.1 only, Host and JSON checks, Local Python AI engine, Universal door and window system, Opening = frame system + leaf layout + mechanism + infill + hardware set

### Community 38 - "F0-F3 Furniture Review"
Cohesion: 0.29
Nodes (8): Technical gate (closed solids, no clashes, one-step undo), F0-F3 furniture review package, 16 furniture prototypes (12 templates), F0-F3 corrections milestone, Approval of F0-F3 as LOD 2 prototypes, Sheet-fit board splitting and modelled hardware, Review defects D1-D13, Furniture Studio tab

### Community 40 - "Small group 40"
Cohesion: 0.32
Nodes (5): App, esc(), fill(), showBoq(), Studio

### Community 41 - "Small group 41"
Cohesion: 0.33
Nodes (7): Milestone B report, D1 limits fixed (reveal returns, full-depth sills, GI C/L profiles), Room presets (plain_shell, finished_room, demo_master_bedroom), RoomSpec universal build pipeline (building.py), Upgrade room, One undo step per action with rollback, Architecture tab (Build room, Upgrade room, demo room)

### Community 42 - "Small group 42"
Cohesion: 0.33
Nodes (5): Master Product Roadmap, ARCHITECT AI Architecture and Roadmap (PLAN), Quality acceptance criteria, Interactive gate (10-step moving assembly test), Visual gate (human review)

### Community 43 - "Small group 43"
Cohesion: 0.33
Nodes (4): Milestones B,A,F,C,D,E,G,H,I,J,K,L, Blender Cycles reference renderer, SketchUp 2026 API and plugin ecosystem research, Native SketchUp 2026 Ruby API capabilities

### Community 44 - "Small group 44"
Cohesion: 0.40
Nodes (4): Phase 2 Reliable bridge, Engine supervisor (health check, restart), Engine job system (/v1/jobs, progress, cancel), Ruby SketchUp extension (thin layer)

### Community 46 - "Small group 46"
Cohesion: 0.67
Nodes (3): BOQ volume_factor fix for scaled groups, Independent code audit 2026-11-04 (commit 1315224), Project unit handling (UnitsOptions, marker, undo)

### Community 48 - "Small group 48"
Cohesion: 1.00
Nodes (3): ARCHITECT AI (README), Local Python engine (engine/, 127.0.0.1:8765), SketchUp Ruby extension (extension/)

## Knowledge Gaps
- **23 isolated node(s):** `D1 flush door, W1 sliding window, W2 casement window`, `BOQ volume_factor fix for scaled groups`, `Project unit handling (UnitsOptions, marker, undo)`, `False ceilings (cove/tray/flat) with GI framing`, `Lighting and electrical fittings (geometry only)` (+18 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 244 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **10 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `generate()` connect `Furniture Catalog` to `Solid Checks & Demo Tests`, `Casework Generators`, `Insert Furniture & Server Tests`, `Small group 45`, `Building Pipeline`, `Small group 47`, `Interior Layouts`, `BOQ & Materials`, `Wall Finish Specs`, `Furniture Review Tool`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **What connects `D1 flush door, W1 sliding window, W2 casement window`, `BOQ volume_factor fix for scaled groups`, `Project unit handling (UnitsOptions, marker, undo)` to the rest of the system?**
  _23 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `SketchUp Actions Layer` be split into smaller, more focused modules?**
  _Cohesion score 0.06947996589940324 - nodes in this community are weakly interconnected._
- **Why does `EngineTest` connect `Engine Server Tests` to `Insert Furniture & Server Tests`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `Room Shell & Openings Docs` be split into smaller, more focused modules?**
  _Cohesion score 0.050816696914700546 - nodes in this community are weakly interconnected._
- **Why does `room_operations()` connect `Architecture Shell Code` to `Casework Generators`, `Room Pipeline & Demo`, `Lighting Fittings`, `BOQ & Materials`, `Building Pipeline`, `Furniture Parts`, `Wall Finish Specs`, `Furniture Spec & Presets`, `Pendant & Mesh Core`?**
  _High betweenness centrality (0.027) - this node is a cross-community bridge._
- **Should `SketchUp Self-Test Harness` be split into smaller, more focused modules?**
  _Cohesion score 0.10651629072681704 - nodes in this community are weakly interconnected._