# Graph Report - architect-ai-sketchup  (2026-11-09)

## Corpus Check
- 149 files · ~188,343 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: .dxf 2, (none) 1, .css 1)

## Summary
- 1683 nodes · 3703 edges · 97 communities (64 shown, 33 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 157 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `384a42a6`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- ArchitectAI::Actions
- Room Shell & Openings Docs
- SketchUp Self-Test Harness
- Engine Job Bridge (Ruby)
- Casework Generators
- test_building.py
- Engine Server Tests
- Architecture Shell Code
- Ceiling & Trim Detailing
- CAD Inventory
- box
- Finishes & Sofas
- Beds & Mesh Geometry
- server.py
- Building Pipeline
- Engine Job Manager
- Interior Layouts
- generate
- test_design_spec.py
- Furniture Parts
- test_cad_intake.py
- SketchUp Builder
- Wall Finish Specs
- validation.py
- Phase 3 CAD Plan
- Styling (Rugs, Curtains)
- Python Jobs
- test_opening_families.py
- Mesh
- Furniture Review Tool
- ArchitectAI::Engine
- PBR Materials & Textures
- sys
- ArchitectAI::House
- Visual Quality Audit
- rounded_box
- cad_quality.py
- Engine Design Decisions
- F0-F3 Furniture Review
- build
- Small group 40
- Small group 41
- json
- Small group 43
- Small group 44
- cad_house.py
- Small group 46
- test_house.py
- Small group 48
- Small group 49
- 1. Findings
- Professional quality roadmap: live progress (Q0-Q11)
- coohom_plan.py
- JobManager
- ArchitectAI::Units
- HouseTest
- dump
- ArchitectAI::Actions
- concepts.py
- Integrated AI Interior Design & Architectural Generation: audit and plan (2026-11-07)
- _offset
- fetch_textures.py
- Coohom API reference: extracted facts
- _room_kinds
- design_spec.py
- _render
- finishes.py
- reference.py
- .get
- ValidationTest
- instructions.py
- CoohomPlan
- test_reference.py
- render_cycles.py
- _kitchen_fit_out
- InstructionsTest
- Verified findings (read from the documentation pages, 2026-11-09)
- ArchitectAI::Package
- Test results (latest run: 2026-11-09)
- Professional design programme (started 2026-11-09)
- _Kit
- External asset sources: policy (2026-11-09)
- API_CATALOGUE.md
- OVERVIEW.md
- PUBLIC_CAPABILITIES.md
- UNKNOWN_FINDINGS.md
- WORKFLOW_ANALYSIS.md
- LICENCES_AND_PROVENANCE.md
- OPENCUTLIST.md
- OPENPLAN3D.md
- REA.md
- RENDERER_COMPATIBILITY.md
- SKETCHUP_MCP2.md
- SKETCHUP_RUBY_API.md

## God Nodes (most connected - your core abstractions)
1. `build()` - 61 edges
2. `ArchitectAI::Actions` - 60 edges
3. `ArchitectAI::SelfTest` - 55 edges
4. `generate()` - 39 edges
5. `box()` - 39 edges
6. `world_meshes()` - 35 edges
7. `ArchitectAI::House` - 30 edges
8. `rule()` - 26 edges
9. `_fail()` - 26 edges
10. `_pass()` - 26 edges

## Surprising Connections (you probably didn't know these)
- `Q2: walls per element, external reveals (2026-11-09)` --references--> `wall_segments()`  [INFERRED]
  docs/PRO_PROGRESS.md → engine/architect_engine/cad_house.py
- `Q8: stairs and railings (2026-11-09)` --references--> `_stair()`  [INFERRED]
  docs/PRO_PROGRESS.md → engine/architect_engine/cad_house.py
- `What changed` --references--> `_organise()`  [INFERRED]
  docs/PRO_PROGRESS.md → engine/architect_engine/cad_house.py
- `Q11 review round 1 (owner: "Needs changes": brighter, better exterior, fuller rooms, sharper)` --references--> `_decor()`  [INFERRED]
  docs/PRO_PROGRESS.md → engine/architect_engine/cad_house.py
- `12. Integrated end-to-end testing strategy (P)` --references--> `generate()`  [INFERRED]
  docs/AI_INTERIOR_DESIGN_AUDIT.md → engine/architect_engine/furniture/catalog.py

## Import Cycles
- 2-file cycle: `engine/architect_engine/building.py -> engine/architect_engine/presets.py -> engine/architect_engine/building.py`

## Hyperedges (group relationships)
- **CAD interpretation flow** — docs_phase3_cad_pipeline, docs_phase3_common_cad_model, docs_phase3_recognition_rules, docs_phase3_oda_file_converter [EXTRACTED 1.00]
- **Quality gates for milestone acceptance** — docs_quality_acceptance_criteria_technical_gate, docs_quality_acceptance_criteria_visual_gate, docs_quality_acceptance_criteria_interactive_gate [EXTRACTED 1.00]
- **Furniture design-to-implementation docs chain** — docs_furniture_furniture_engine_plan, docs_furniture_f0_f3_furniture_engine_report, docs_furniture_interaction_system_design, docs_furniture_reference_image_to_furniture, docs_interactive_component_engine_design [INFERRED 0.85]
- **Room build milestones I1, A1, D1, demo room** — docs_i1_one_pipeline, docs_a1_a1_architectural_shell, docs_demo_room_integrated_demo_room, docs_demo_d1_d1_detailing, docs_architectural_engine_integration_design [INFERRED 0.85]
- **Visual quality gap-closing plan** — docs_professional_visual_quality_audit_gap_closers, docs_rendering_and_material_pipeline_material_record, docs_rendering_and_material_pipeline_presentation_cameras, docs_rendering_and_material_pipeline_blender_cycles [INFERRED 0.85]

## Communities (97 total, 33 thin omitted)

### Community 1 - "Room Shell & Openings Docs"
Cohesion: 0.05
Nodes (50): A1 architectural shell v1, D1 flush door, W1 sliding window, W2 casement window, Openings model (wall, offset, width, height, sill), Architectural engine integration (design), Room presets (plain shell, finished room, demo master bedroom), ProjectSpec / RoomSpec, Implementation matrix (T/I/P/H/D/N/U), Repository audit and integration findings 2026-11-05 (+42 more)

### Community 2 - "SketchUp Self-Test Harness"
Cohesion: 0.09
Nodes (6): ArchitectAI, ArchitectAI::Motion, ArchitectAI, ArchitectAI::RenderExport, ArchitectAI, ArchitectAI::SelfTest

### Community 3 - "Engine Job Bridge (Ruby)"
Cohesion: 0.09
Nodes (6): ArchitectAI, ArchitectAI::Jobs, ArchitectAI, ArchitectAI::AppObserver, ArchitectAI, ArchitectAI::Panel

### Community 4 - "Casework Generators"
Cohesion: 0.11
Nodes (19): _backs(), _bbox(), bedside(), bookcase(), cabinet(), add(), _drawer(), dresser() (+11 more)

### Community 5 - "test_building.py"
Cohesion: 0.12
Nodes (8): room_job(), demo_room(), demo_master_bedroom(), finished_room(), _merge(), _room(), PipelineTest, UpgradeTest

### Community 6 - "Engine Server Tests"
Cohesion: 0.12
Nodes (4): EngineServer, main(), make_server(), EngineTest

### Community 7 - "Architecture Shell Code"
Cohesion: 0.11
Nodes (16): default_openings(), _frames(), _layers(), _opening(), _returns(), room_operations(), out_in(), solid() (+8 more)

### Community 8 - "Ceiling & Trim Detailing"
Cohesion: 0.08
Nodes (21): _box(), ceiling(), cornice(), _cornice_profile(), _cut(), downlight(), _fitting(), framing() (+13 more)

### Community 9 - "CAD Inventory"
Cohesion: 0.14
Nodes (12): _geometry_key(), inventory(), _key(), _nesting(), walk(), summary(), _units(), _zero_length() (+4 more)

### Community 10 - "box"
Cohesion: 0.16
Nodes (12): Q5: door and window families, static (2026-11-09), plate_on_wall(), box(), door(), _frame(), gallery(), _leaf(), _mat() (+4 more)

### Community 11 - "Finishes & Sofas"
Cohesion: 0.15
Nodes (12): resolve(), l_shape(), _section(), straight(), coffee_table(), desk(), dining_chair(), dining_table() (+4 more)

### Community 12 - "Beds & Mesh Geometry"
Cohesion: 0.10
Nodes (15): bed(), duvet(), scatter_cushion(), arc_points(), area(), _axis_samples(), bounds(), _cross() (+7 more)

### Community 13 - "server.py"
Cohesion: 0.15
Nodes (6): boq(), catalog(), list_materials(), _furniture(), _furniture_catalog(), _slow()

### Community 14 - "Building Pipeline"
Cohesion: 0.09
Nodes (13): auto_fittings(), _bounds(), build(), item(), solid(), _ceiling(), _door_faces(), Kit (+5 more)

### Community 16 - "Interior Layouts"
Cohesion: 0.10
Nodes (14): Architecture as built, Environment (verified on this machine), Feature status, Project baseline (Phase 0, read-only audit, 2026-11-09), Repository, Test baseline (all run 2026-11-09, latest code), interior(), _gap() (+6 more)

### Community 17 - "generate"
Cohesion: 0.19
Nodes (8): generate(), variations(), walk(), catalog(), size(), _furniture_variations(), FurnitureTest, roles()

### Community 18 - "test_design_spec.py"
Cohesion: 0.19
Nodes (3): DesignSpecTest, _ops(), _zones()

### Community 19 - "Furniture Parts"
Cohesion: 0.24
Nodes (9): board(), cushion(), eased(), handle(), hardware(), key(), leg(), node() (+1 more)

### Community 20 - "test_cad_intake.py"
Cohesion: 0.13
Nodes (9): compare(), _diff_counts(), _mm(), plan(), PreviewAndIntakeTest, QualityTest, RobustnessTest, tmp() (+1 more)

### Community 22 - "Wall Finish Specs"
Cohesion: 0.15
Nodes (5): _flatten(), load_standards(), _set(), Spec, _gallery()

### Community 23 - "validation.py"
Cohesion: 0.06
Nodes (40): _align(), auto_profile(), _bbox(), _classify(), _stairs(), _storeys(), _bth1(), _by_room() (+32 more)

### Community 24 - "Phase 3 CAD Plan"
Cohesion: 0.18
Nodes (11): CAD interpretation pipeline (validate to build), Common CAD model (Drawing, Layer, Block, Entity, Element), ODA File Converter (DWG to DXF), Profile-driven recognition rules with confidence, Project measurement system (Units), DXF import scale verification, Per-project unit marker (mm, cm, ft+in, m), Engine requirements.txt (+3 more)

### Community 25 - "Styling (Rugs, Curtains)"
Cohesion: 0.20
Nodes (6): curtains(), fit(), _overlap(), pleats(), rug(), rug_rect()

### Community 27 - "test_opening_families.py"
Cohesion: 0.11
Nodes (14): clashes(), DemoDetailingTest, world_parts(), CaseworkMotionTest, _norm(), _all(), OpeningFamiliesTest, pose() (+6 more)

### Community 28 - "Mesh"
Cohesion: 0.10
Nodes (11): _loft(), _merge(), _validate(), check(), extrude(), Mesh, volume(), wall() (+3 more)

### Community 29 - "Furniture Review Tool"
Cohesion: 0.23
Nodes (5): inside(), inspect(), main(), overlap(), parts()

### Community 30 - "ArchitectAI::Engine"
Cohesion: 0.10
Nodes (4): ArchitectAI, ArchitectAI::Engine, ArchitectAI, ArchitectAI::MCP

### Community 32 - "sys"
Cohesion: 0.13
Nodes (8): build(), install(), _ours(), write_engine_config(), get(), main(), openapi(), tables()

### Community 34 - "Visual Quality Audit"
Cohesion: 0.22
Nodes (9): Professional visual quality audit, V1 flat colour materials, Gap closers: PBR, edge treatments, presentation cameras, renderer, styling, V2/V3 no lighting, viewport capture used as render, Rendering and material pipeline, Material record and SketchUp 2025+ PBR, Presentation cameras and viewport preview style, Texture sources (Poly Haven, ambientCG, procedural) (+1 more)

### Community 35 - "rounded_box"
Cohesion: 0.09
Nodes (15): basin_vanity(), bench(), books(), floor_lamp(), mirror(), _oval(), plant(), shower() (+7 more)

### Community 36 - "cad_quality.py"
Cohesion: 0.14
Nodes (12): read(), sha256(), _colour(), _flatten(), preview_svg(), _centre(), _ends(), quality() (+4 more)

### Community 37 - "Engine Design Decisions"
Cohesion: 0.25
Nodes (5): GPU budget (16 GB VRAM, one model at a time), Engine security: 127.0.0.1 only, Host and JSON checks, Local Python AI engine, Universal door and window system, Opening = frame system + leaf layout + mechanism + infill + hardware set

### Community 38 - "F0-F3 Furniture Review"
Cohesion: 0.20
Nodes (11): Quality acceptance criteria, Interactive gate (10-step moving assembly test), Technical gate (closed solids, no clashes, one-step undo), Visual gate (human review), F0-F3 furniture review package, 16 furniture prototypes (12 templates), F0-F3 corrections milestone, Approval of F0-F3 as LOD 2 prototypes (+3 more)

### Community 39 - "build"
Cohesion: 0.07
Nodes (22): 3. Room generation and furniture integration (V), What changed (`cad_house.py`, `design_spec.py`), _axes(), build(), _circulation(), _decor(), footprint(), _floor_obstacles() (+14 more)

### Community 40 - "Small group 40"
Cohesion: 0.24
Nodes (8): App, DesignStudio, esc(), fill(), HouseUI, showBoq(), showQa(), Studio

### Community 41 - "Small group 41"
Cohesion: 0.33
Nodes (7): Milestone B report, D1 limits fixed (reveal returns, full-depth sills, GI C/L profiles), Room presets (plain_shell, finished_room, demo_master_bedroom), RoomSpec universal build pipeline (building.py), Upgrade room, One undo step per action with rollback, Architecture tab (Build room, Upgrade room, demo room)

### Community 42 - "json"
Cohesion: 0.13
Nodes (11): s(), BridgeError, call(), handle(), main(), _recv(), fake_bridge(), serve() (+3 more)

### Community 43 - "Small group 43"
Cohesion: 0.20
Nodes (8): Master Product Roadmap, Milestones B,A,F,C,D,E,G,H,I,J,K,L, Phase 3 CAD intelligence plan, ARCHITECT AI Architecture and Roadmap (PLAN), Phases 0 to 11, Blender Cycles reference renderer, SketchUp 2026 API and plugin ecosystem research, Native SketchUp 2026 Ruby API capabilities

### Community 44 - "Small group 44"
Cohesion: 0.40
Nodes (4): Phase 2 Reliable bridge, Engine supervisor (health check, restart), Engine job system (/v1/jobs, progress, cancel), Ruby SketchUp extension (thin layer)

### Community 45 - "cad_house.py"
Cohesion: 0.10
Nodes (21): System architecture: the brief's modules mapped to what exists (2026-11-09), _apply_standard(), _area(), _balusters(), boundary(), _gap_quad(), in_wall(), _inside_tri() (+13 more)

### Community 46 - "Small group 46"
Cohesion: 0.67
Nodes (3): BOQ volume_factor fix for scaled groups, Independent code audit 2026-11-04 (commit 1315224), Project unit handling (UnitsOptions, marker, undo)

### Community 48 - "Small group 48"
Cohesion: 1.00
Nodes (3): ARCHITECT AI (README), Local Python engine (engine/, 127.0.0.1:8765), SketchUp Ruby extension (extension/)

### Community 52 - "1. Findings"
Cohesion: 0.15
Nodes (12): 1.1 What is genuinely modelled vs primitive (measured), 1.2 Functional vs static, 1.3 Architecture generators: built, but bypassed by the house pipeline, 1.4 Furniture generators: integrated, 1.5 Incomplete openings and construction details (defects), 1.6 Missing tests, 1.7 Why the renders look basic, 1.8 What professional quality requires (measurable) (+4 more)

### Community 53 - "Professional quality roadmap: live progress (Q0-Q11)"
Cohesion: 0.05
Nodes (40): Acceptance results, Acceptance results, AI2c: real-house verification and two further fixes, AI track - AI0: design decisions as data (2026-11-07), AI track - AI2a: ceilings for any room outline, housed downlights (roadmap Q7, part 1) (2026-11-07), AI track - AI2b: profiled, mitred skirting; downlights clear of pendants (roadmap Q4, part 1) (2026-11-07), AI track - AI2c: wall layers at openings, external render, ceilings stop at lintels (roadmap Q2, part 1) (2026-11-08), AI track - AI3b: design studio in the panel (2026-11-09) (+32 more)

### Community 54 - "coohom_plan.py"
Cohesion: 0.10
Nodes (14): Implementation roadmap (2026-11-09), Acceptance results, AI track - AI1: house pipeline in the panel, room inventory, rebuild one room (2026-11-07), Limits (honest), What changed, job(), _centreline(), export() (+6 more)

### Community 58 - "dump"
Cohesion: 0.14
Nodes (3): dump(), _rects(), AutoProfileTest

### Community 60 - "concepts.py"
Cohesion: 0.15
Nodes (9): AI track - AI3a: design concepts and room alternatives, engine (2026-11-09), apply(), catalog(), difference(), _family(), room_alternatives(), _rt(), _design() (+1 more)

### Community 61 - "Integrated AI Interior Design & Architectural Generation: audit and plan (2026-11-07)"
Cohesion: 0.12
Nodes (15): 10. Image-based design workflow (P), 11. Plugin and external tool research (R; nothing installed), 12. Integrated end-to-end testing strategy (P), 13. Development milestones and dependencies (P), 14. Risks, limitations and unresolved decisions, 1. Current architecture and interior design capabilities (V), 2. Existing AI Design functionality (V), 4. What is already reusable (V) (+7 more)

### Community 62 - "_offset"
Cohesion: 0.12
Nodes (8): What changed (`cad_house.py`, `detailing.surface_downlight`, `design_spec.py`), _band(), _boards(), _cove(), _offset(), _self_crossing(), _skirting(), _skirting_profile()

### Community 63 - "fetch_textures.py"
Cohesion: 0.24
Nodes (8): fetch(), get(), pin(), fetch(), fetch_acg(), get(), pin(), pin_acg()

### Community 64 - "Coohom API reference: extracted facts"
Cohesion: 0.13
Nodes (14): API Reference: 3D Model Viewer, API Reference: Advanced, API Reference: Basic, API Reference: Bill of Material, API Reference: Construction Drawings, API Reference: Coohom Drawing Process, API Reference: Coohom Open API, API Reference: Data Services (+6 more)

### Community 65 - "_room_kinds"
Cohesion: 0.15
Nodes (7): _bbox(), _clip(), inside(), _light_points(), _opening_cover(), _overlap(), _room_kinds()

### Community 66 - "design_spec.py"
Cohesion: 0.26
Nodes (6): complete(), _decision(), _finish(), _range(), room(), validate()

### Community 67 - "_render"
Cohesion: 0.20
Nodes (8): What changed (`cad_house.py`), strip(), _cut_spans(), _edge_gaps(), _framing(), _render(), plate(), slab()

### Community 68 - "finishes.py"
Cohesion: 0.17
Nodes (7): Conformance audit against the official Ruby API tutorials (2026-11-09), D5 Render readiness and the independent Cycles renderer (integrated 2026-11-09), MCP bridge: how to use it (integrated 2026-11-09), Next actions (in order), Stage 1: reverse-engineering and integration of six technologies (started 2026-11-09), Stage 2: reference photos and plain-language instructions (integrated 2026-11-09, no AI model), _ocl()

### Community 69 - "reference.py"
Cohesion: 0.32
Nodes (6): _colour(), lab(), match(), _nearest(), palette(), _used()

### Community 71 - "ValidationTest"
Cohesion: 0.20
Nodes (4): Status (2026-11-09), Validation engine (design, V1), result(), ValidationTest

### Community 72 - "instructions.py"
Cohesion: 0.33
Nodes (5): apply(), _finish(), _set(), _targets(), _words()

### Community 74 - "test_reference.py"
Cohesion: 0.27
Nodes (3): photo(), ReferenceTest, best()

### Community 76 - "_kitchen_fit_out"
Cohesion: 0.29
Nodes (4): Against Coohom's public workflow and API (2026-11-09), Gap analysis (Phase 2, 2026-11-09), Highest-value gaps, in dependency order, _kitchen_fit_out()

### Community 78 - "Verified findings (read from the documentation pages, 2026-11-09)"
Cohesion: 0.33
Nodes (5): Bill of Materials, Construction drawings (`/design/{designId}/cd`), Floor-plan import data model (`/floorplan/import/for/partner`), How ARCHITECT AI uses this schema (`engine/architect_engine/coohom_plan.py`), Verified findings (read from the documentation pages, 2026-11-09)

### Community 80 - "Test results (latest run: 2026-11-09)"
Cohesion: 0.40
Nodes (4): Not tested (and why), Suites, Test results (latest run: 2026-11-09), Validation engine (V1, 27 rules)

### Community 81 - "Professional design programme (started 2026-11-09)"
Cohesion: 0.40
Nodes (4): Known knowledge gaps (stated, not hidden), Order of work and status, Professional design programme (started 2026-11-09), Why the output still reads as amateur (honest critique, 2026-11-09)

### Community 83 - "External asset sources: policy (2026-11-09)"
Cohesion: 0.50
Nodes (3): External asset sources: policy (2026-11-09), More sources reviewed (2026-11-09, second pass), Rules for any automatic download

## Knowledge Gaps
- **23 isolated node(s):** `D1 flush door, W1 sliding window, W2 casement window`, `False ceilings (cove/tray/flat) with GI framing`, `Lighting and electrical fittings (geometry only)`, `Skirting and cornice trim`, `Furniture Studio panel` (+18 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 584 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **33 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `System architecture: the brief's modules mapped to what exists (2026-11-09)` connect `cad_house.py` to `ArchitectAI::Actions`, `_room_kinds`, `ArchitectAI::House`, `build`, `Interior Layouts`?**
  _High betweenness centrality (0.206) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `build()` (e.g. with `3. Room generation and furniture integration (V)` and `Q0 - house integration test (2026-11-07)`) actually correct?**
  _`build()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **What connects `D1 flush door, W1 sliding window, W2 casement window`, `False ceilings (cove/tray/flat) with GI framing`, `Lighting and electrical fittings (geometry only)` to the rest of the system?**
  _23 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `ArchitectAI::Actions` be split into smaller, more focused modules?**
  _Cohesion score 0.09371980676328502 - nodes in this community are weakly interconnected._
- **Why does `_decor()` connect `build` to `Professional quality roadmap: live progress (Q0-Q11)`, `cad_house.py`, `validation.py`?**
  _High betweenness centrality (0.077) - this node is a cross-community bridge._
- **Should `Room Shell & Openings Docs` be split into smaller, more focused modules?**
  _Cohesion score 0.050816696914700546 - nodes in this community are weakly interconnected._
- **Why does `ArchitectAI::Actions` connect `ArchitectAI::Actions` to `Engine Job Bridge (Ruby)`, `.get`, `.collect_parts`, `SketchUp Builder`, `ArchitectAI::Units`, `ArchitectAI::Actions`, `ArchitectAI::Engine`?**
  _High betweenness centrality (0.058) - this node is a cross-community bridge._