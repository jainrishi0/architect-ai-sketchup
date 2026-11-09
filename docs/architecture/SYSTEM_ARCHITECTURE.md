# System architecture: the brief's modules mapped to what exists (2026-11-09)

| Brief module | Existing module(s) | Status |
|--------------|--------------------|--------|
| AI Command Engine / NL interpreter | `instructions.py`, `actions.rb` dispatcher, MCP bridge | partial (rule-based) |
| Project Manager | `house.rb` (history, versions), `units.rb` | partial |
| Floor Plan Interpreter | `cad_inventory`, `cad_profile`, `cad_house.storey()` | CAD yes; raster / PDF no |
| Architectural Geometry / Wall / Door-Window engines | `cad_house` (`wall_segments`, openings), `openings.py`, `architecture.py` | have |
| Room Recognition | `cad_house` loops + `_room_kinds` | have |
| Interior Design Engine | `design_spec`, `concepts`, `interior`, `styling`, `_decor` | partial |
| Furniture / Parametric / Cabinetry engines | `furniture/*` (catalog, casework, parts, schedule) | have; joinery depth partial |
| Material Engine | `furniture/finishes.py` (PBR, textures, OpenCutList) | have |
| Lighting Engine | `cad_house` lumen method, `detailing.py` fittings | partial (no circuits) |
| Technical Drawing Engine | `actions.make_drawings`, `house.rcp`, `package.rb` | partial (no dimensions) |
| BOQ / Cut List | `boq.py`, `furniture/schedule.py`, OpenCutList data | partial |
| Rendering Integration | `render_export.rb`, `tools/blender_cycles.py` | Blender integrated |
| QA / Model Validation | spread across tests (clashes, circulation, solids, tags) | **missing as an engine** (V1) |
| Export Engine | OBJ, CSV BOQ, PNG package | partial |
| MCP Integration | `mcp.rb` + `mcp_stdio.py` | have |

**Boundaries kept:**
- The engine (Python) holds all design logic and returns data only (operations).
- The extension (Ruby) owns the model: it builds, tags, applies undo and tests.
- New engines follow the same split.
