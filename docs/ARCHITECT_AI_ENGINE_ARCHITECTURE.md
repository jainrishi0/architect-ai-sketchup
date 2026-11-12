# ARCHITECT AI engine architecture (target and current)

The owner's target, from the master command (section 8), with what exists today and the file each part lives in. "Exists" means built and tested; "planned" means the file is named here before it is written.

```
ARCHITECT AI
|-- AI design intelligence
|     Claude Code sessions            exists  (this repository's working mode)
|     design reasoning, briefs         exists  engine/architect_engine/ai_design.py, programme.py, planner.py (CI-001)
|     spatial intelligence             exists  rect_plan.py (checks, privacy, sight lines), plan_quality.py, validation.py
|     code generation -> engine calls  exists  allow-listed tools in extension/architect_ai/mcp.rb; no free code channel
|     project intelligence             exists  project.py, pipeline.py (task graph, manifests)
|-- SketchUp super-engine
|     procedural geometry              exists  extension/architect_ai/procedural/ (0.1.0, 24/24 checks)
|     architectural modelling          exists  engine cad_house.py, ceilings.py, floors.py, partitions.py, stairs.py; builder.rb, house.rb
|     furniture intelligence           exists  engine furniture/ (generators, joinery); extension furniture_studio.rb
|     interactive components           exists  Dynamic Component pattern (bedroom benchmark): swing / slide / lift / len -> formulas
|     construction detailing           planned procedural/detail.rb (sections, junctions) on the kernel
|     technical drawings               partial engine documents.py (DXF, schedules, BOQ); planned procedural/drawings.rb (scenes, dimensions, markers, LayOut sheets)
|     materials                        exists  engine materials.py, textures (Poly Haven, ambientCG)
|     rendering integration            partial V-Ray lights (VRay::Command), Blender Cycles adapter, Enscape installed
|-- Blender application
|     Blender MCP                      exists  mcp-for-blender 2.2.7 (global), blender-skills
|     Python automation                exists  headless Blender for asset conversion and Cycles
|     separate window                  planned (P9)
|-- Coohom application                 exists  panel section + JSON import/export (house.rb coohom_*), docs/coohom-benchmark
|-- CAD engine                         exists  sibling repo architectural-cad-bim-automation, 3 AutoCAD MCPs
`-- Shared project intelligence
      dimensions, specs                exists  project bundle (plan.json, profile, design), knowledge/rules.json
      material and furniture library   exists  models.py, Documents\ArchitectAI Models, textures.json
      asset library                    partial A:\SKETCHUP asset folders (downloads stay out of Git)
      export system                    partial DXF, CSV/XLSX, Coohom JSON, SKP; GLB/FBX/IFC planned (P10)
```

## Process isolation

Each application runs in its own process, which already holds today:
- **SketchUp:** the Ruby extension.
- **Python engine:** loopback HTTP, started and restarted by a supervisor.
- **Blender:** a separate executable, MCP over a socket.
- **AutoCAD tools:** in the CAD project.

A crash in the engine or in Blender is reported, not propagated: `engine.rb` has a supervisor, and Blender runs headless per job. The Blender window (P9) keeps this rule.

## File-by-file plan (next milestones)

| Milestone | Files | Proof |
|---|---|---|
| M2 UVs + solidify + trimmed herringbone | `procedural/mesh.rb` (UV channel), `procedural/modify.rb` (solidify), `procedural/patterns.rb` | engine checks (UV range, shell volume, plank edges inside the walls) |
| M3 Parametric casework on the kernel | `procedural/casework.rb`: carcass, shelves, drawers on runners, hinged shutters as Dynamic Components, hardware components, edge banding; cut list | build a 2400 wardrobe and a 600 base unit; count parts; open and close every door and drawer by DC redraw; cut list sums the board area |
| M4 Drawing engine, first slice | `procedural/drawings.rb`: elevation and section scenes (section planes, parallel cameras), dimension chains, labels, markers; `procedural/sheets.rb` (LayOut API: title block, scale, sheet numbers) | export one elevation sheet for the bedroom benchmark; dimensions equal the model's sizes |
| M5 Engine as Claude tools | `extension/architect_ai/mcp.rb`: allow-listed tools for each generator, with argument schemas and limits | MCP self-test calls each tool and validates the result |
| M6 Blender window | `extension/architect_ai/blender_app.rb` (process launch, status, job queue), panel tab | launch, run a job, survive a Blender crash |
| M7 Exchange | `engine/architect_engine/exchange.py` (glTF/OBJ via Blender, IFC later) | round trip of a model: dimensions, names and materials kept |
