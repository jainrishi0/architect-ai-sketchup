# Project baseline (Phase 0, read-only audit, 2026-11-09)

## Environment (verified on this machine)

| Item | Value | How it was verified |
|------|-------|---------------------|
| OS | Windows 11 Home Single Language 10.0.26300 | session environment |
| SketchUp | **2026, 26.1.189** (also installed: 2025 25.0.660 and Pro 2022). LayOut 2026 is present | `SketchUp.exe` file version; uninstall registry |
| Ruby in SketchUp | **3.2.2p53** (`x64-ucrt-ruby320.dll`) | DLL FileVersion, `rbconfig.rb` PATCHLEVEL 53 |
| CPU / RAM | i9-12900H / 31.7 GB | WMI |
| GPU | RTX 3080 Ti Laptop, 16384 MiB | `nvidia-smi` |
| Renderers | V-Ray **for Blender** 7.40, Chaos Cosmos Browser 2026.7.8, Chaos Unified Login, Blender 5.2.3. **No** V-Ray for SketchUp, Enscape, D5, Twinmotion, Lumion or Thea | uninstall registry, Program Files |
| Other SketchUp extensions | Dynamic Components, Sandbox, Extension Migrator, Revit importer installer, `su_pcp`, SketchUp Assistant, SketchUp Diffusion, 1001bit freeware, Habitat site context | Plugins folder |

At audit time the GPU was 98 % busy with another job (3.2 GB in use). No GPU work was started during the audit.

## Repository

| Item | Value |
|------|-------|
| Remote | `github.com/jainrishi0/architect-ai-sketchup` (private), branch `main`, the only branch |
| Commits / tags | 72 commits. Milestone tags `q0`-`q10-complete`, `ai0`-`ai3-complete` and others |
| Working tree | clean, apart from the untracked `graphify-out/` |
| Size | Ruby extension: 15 files, 4,770 lines. Python engine: 38 modules, about 8,200 lines. 19 engine test files. 34 docs before this audit |

## Architecture as built

**SketchUp extension** (Ruby, `extension/architect_ai/`):

| Module | Role |
|--------|------|
| `main.rb` | registration, menus, toolbar, startup |
| `panel.rb` + `ui/` | HtmlDialog UI with 9 tabs |
| `actions.rb` | whitelisted command dispatcher (`PUBLIC`, unit gating) |
| `bridge.rb` / `engine.rb` / `jobs.rb` | async HTTP to the engine, engine lifecycle, background jobs with progress |
| `builder.rb` | operations to geometry: groups and components, tags in folders, PBR materials, OpenCutList attributes, motion attributes; one undo step |
| `house.rb` | house pipeline, design studio, reference photos, instructions, RCP |
| `furniture_studio.rb` | parametric furniture UI |
| `motion.rb` | open / close kinematics |
| `package.rb` | presentation package |
| `render_export.rb` | OBJ, PBR records and cameras for Blender; D5 readiness |
| `mcp.rb` | MCP bridge |
| `units.rb` | units |
| `selftest.rb` | in-SketchUp test suites |

**Local engine** (Python, `engine/architect_engine/`, HTTP on `127.0.0.1:8765`), by group:

| Group | Modules | What they do |
|-------|---------|--------------|
| CAD intake | `cad_inventory`, `cad_quality`, `cad_compare`, `cad_preview`, `cad_profile` | intake of DWG / DXF imported by SketchUp |
| House pipeline | `cad_house` | walls per element, openings, structure, finishes, ceilings, stair, kitchen, decor, lighting design, views, circulation |
| Room pipeline | `architecture`, `building`, `detailing`, `interior`, `styling`, `presets` | rectangular-room builder |
| Openings | `openings` | 7 door families and 7 window families, with kinematics |
| Furniture | `furniture/*` | parametric generators (bed, sofa, table, chair, casework), parts tree, schedule (cut list, boards, edge band, hardware), styles, standards presets with provenance |
| Design data | `design_spec`, `concepts`, `reference`, `instructions` | design decisions, 7 concepts, photo palette, plain-language edits |
| Infrastructure | `server`, `jobs`, `validate`, `boq`, `mcp_stdio` | HTTP engine, job queue, input validation, BOQ, MCP server |

## Test baseline (all run 2026-11-09, latest code)

| Suite | Result |
|-------|--------|
| Engine | 117/117 (unittest) |
| SketchUp standard | 83/83 |
| House | 12/12 |
| Flow | 19/19 |
| One-click real house | 5/5 |
| Opening families | 16 variants, 292 parts all solid, 14 moving families pass the 9-point check |
| Clash budget on the test house | 0 |

## Feature status

**Done** (tested):
- DWG / DXF to house in one click: walls per element, openings, structure (visual), finishes, coves and false ceilings with GI framing, stair with balustrade, kitchen fit-out, furniture rebuilt from the plan's blocks, decor.
- Tags and hierarchy (House / Storey / Zone / part).
- Undo-safe operations.
- Save / reopen fidelity.
- Kinematics.
- BOQ and furniture cut list.
- OpenCutList material data.
- MCP bridge.
- Presentation package (viewport).
- RCP scenes.
- Blender Cycles photoreal.
- Design concepts and alternatives.
- Plain-language instructions.

**Partial:**
- Technical drawings: plan, elevations, RCP and dollhouse scenes, but no dimensions, annotations, title blocks or LayOut.
- BOQ: model parts and furniture, but no room-level paint / tile / wastage / cost.
- Room inference: from text and blocks; image and PDF input not supported.
- Space planning: furniture comes from the drawing's blocks. Auto-layout exists only for single rooms (`interior.py`).

**Missing:**
- PDF, JPG and PNG floor-plan understanding.
- Hand sketches.
- Electrical, plumbing and HVAC layouts.
- Sections and details with annotation.
- LayOut automation.
- Validation rule engine with IDs (checks are currently spread across tests).
- Coohom-style floor-plan JSON interchange.
- Renderer integrations other than Blender.
