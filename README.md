# ARCHITECT AI

AI architectural design assistant for SketchUp 2026 (Windows), powered by a local engine.

It turns DWG/DXF plans into SketchUp houses, restyles interiors from plain-language instructions, builds ceiling plans and cut lists, and renders photoreal images with Blender Cycles. Everything runs locally.

**Requirements:** Windows, SketchUp 2026, Python 3 (`py`), Blender (optional, for photoreal renders).

- `extension/`: the SketchUp Ruby extension (toolbar, panel, builder). `tools/build_rbz.py` packages it as `.rbz`.
- `engine/`: the local Python engine on `127.0.0.1:8765` (architecture, interiors, materials, BOQ).
- `docs/PLAN.md`: architecture, phased roadmap, dependencies, and build and test steps.
- `docs/STAGE1_INTEGRATIONS.md`: the MCP bridge, OpenCutList, the D5 and Blender rendering paths, reference photos and instructions.

## Install

1. Create the engine's virtual environment once: `cd engine`, then `py -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`.
2. Install the extension: `py tools/build_rbz.py --install`. This copies it into SketchUp 2026's Plugins folder and writes the engine config.
3. Start SketchUp 2026. The extension starts the engine itself. Open the panel from **Extensions > ARCHITECT AI**.

## Use

| Goal | Where |
|------|-------|
| House from a DWG / DXF | Architecture tab: **Upload DWG / DXF and build house** (one click), or analyse first, then build |
| Restyle | AI Design tab: pick a concept; **Ideas** on a room gives 3 alternatives; Keep / Undo / Versions |
| Change in plain words | AI Design tab: type an instruction, e.g. "cove ceiling in the bedrooms; dark parquet floor in G-R1" |
| Match a photo's colours | AI Design tab: **Choose photo…** (colours only; the geometry is never changed by a photo) |
| Open doors, windows, drawers | Select them, right-click, then **ARCHITECT AI: Open / Half open / Close** (one Ctrl+Z undoes it) |
| Ceiling plans | Drawings tab: **Create ceiling plans (RCP)**, one scene per floor, looking up |
| Viewport image | Rendering tab: **Export 4K image** |
| Photoreal image | Rendering tab: **Photoreal render**. It runs Blender Cycles in the background, using the Blender already installed, and saves the images next to the saved model. From the command line: `py tools/render_cycles.py <base>` |
| D5 Render | Use D5's own **LiveSync** plugin. ARCHITECT AI materials (PBR, real-size textures) and scenes are ready for it. |
| Cut lists | OpenCutList, if installed, reads ARCHITECT AI materials directly: sheet goods, solid wood and hardware |
| AI assistants (MCP) | **Extensions > ARCHITECT AI > MCP Bridge**, then add the stdio server `python engine/architect_engine/mcp_stdio.py` to your MCP client. Only whitelisted actions are available: there is no code execution and no file arguments. |

## Test

| Suite | Command |
|-------|---------|
| Engine | `cd engine`, then `.venv\Scripts\python -m unittest discover -s tests` |
| SketchUp, standard | `powershell -ExecutionPolicy Bypass -File tools\selftest_sketchup.ps1 -Runs 1` |
| SketchUp, other modes | Add `-House tmp\synthetic\house.house_ops.json`, `-Flow tmp\synthetic\house`, `-OneClick <drawing.dwg>` or `-Review` |
| Test house | `py tools/house_from_plan.py --synthetic` makes the test house |

## Contributing

Issues and pull requests are welcome. Run the engine tests (see **Test**) before opening a PR, and keep changes focused. Good first areas: new furniture generators, material and texture mappings, and test coverage for the engine.

## License

[MIT](LICENSE) © 2026 Rishi Jain. The license covers the source code in this repository. Reference notes under `engine/architect_engine/knowledge` summarise facts from third-party publications and are not covered by it.
