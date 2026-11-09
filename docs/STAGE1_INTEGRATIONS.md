# Stage 1: reverse-engineering and integration of six technologies (started 2026-11-09)

Owner instruction: the "Master execution instruction" (2026-11-09), Stage 1 first, then Stage 2 (rendering and visual
workflow), Stage 3 (verification), Stage 4 (resume the AI work).

**Rules applied throughout**:
- licences are verified before any code is adapted;
- no code is copied from GPL projects, so we interoperate through the data formats they read;
- nothing is installed without approval;
- licensing, DRM or authentication is never bypassed;
- only the supported SketchUp Ruby API is used, on Windows with SketchUp 2026.

**Status values**:
- *researched*: facts gathered from the repository or official documentation, with links;
- *designed*: integration architecture decided;
- *integrated*: code merged and tested;
- *blocked*: needs the owner (named below).

| # | Technology | What it is (verified) | Licence | Integration decision | Status |
|---|------------|-----------------------|---------|----------------------|--------|
| 1 | **SketchUp MCP2** ([zinin/sketchup-mcp2](https://github.com/zinin/sketchup-mcp2)) | Python MCP server (FastMCP) ↔ TCP, JSON-RPC 2.0 with 4-byte big-endian length framing, 64 MiB cap ↔ Ruby extension on SketchUp's UI thread (`UI.start_timer` polling). Tools cover geometry, materials, introspection, export (skp/obj/dae/stl/png) and an **`eval_ruby` escape hatch: arbitrary Ruby, enabled by default per its README** | MIT | **Adopt the architecture, not the extension.** ARCHITECT AI gets its own MCP bridge with the same transport idea (own code). Its tools are **only ARCHITECT AI's validated actions** (house analyse / build / rebuild, concepts, BOQ, scenes, export), plus read-only model introspection. **No eval**; localhost only, with a per-session token. Installing MCP2 itself stays the owner's choice, because of its arbitrary-code tool. Integrated 2026-11-09: `extension/architect_ai/mcp.rb` + `engine/architect_engine/mcp_stdio.py` (see below). | integrated |
| 2 | **OpenCutList** ([lairdubois/…-extension](https://github.com/lairdubois/lairdubois-opencutlist-sketchup-extension)) | Cut-list, cutting-diagram and estimate extension. It reads material attributes in the dictionary `ladb_opencutlist`: `type` (1 solid wood, 2 sheet good, 3 dimensional, 4 edge, 5 hardware, 6 veneer), `thickness`, `std_thicknesses`, `grained`, …. JSON-like strings are parsed. It also reads component definition attributes | GPL-3.0 | **Interoperate by data, no code reuse.** Every ARCHITECT AI material carries `ladb_opencutlist` attributes from its finish category (sheet goods with Indian-standard thicknesses, solid wood, hardware). Generated furniture is real component definitions, so OpenCutList lists our parts directly. Our own BOQ and schedule stay primary. Integrated 2026-11-09: 13 finishes carry records (`finishes.py` `_ocl`); `Builder.opencutlist` writes them only when `type` is absent; SketchUp check `house_opencutlist` passes (10 materials in the test house, user value kept). | integrated |
| 3 | **OpenPlan3D** | **Not found** on GitHub, the Extension Warehouse, SketchUcation or the web (searched 2026-11-09). Closest: [Draupr Studio](https://forums.sketchup.com/t/draupr-studio-open-source-parametric-architectural-tools-for-sketchup-developers-welcome/350359) (GPL-3.0 parametric walls, roofs, stairs) and a forum "DWG to 3D" extension | - | **Blocked: needs the exact link from the owner.** Meanwhile ARCHITECT AI already has DWG / DXF to 3D (one-click house). Draupr is noted for stair and roof ideas; it is GPL, so only its ideas, never its code. | blocked |
| 4 | **Official SketchUp Ruby API tutorials** ([SketchUp/sketchup-ruby-api-tutorials](https://github.com/SketchUp/sketchup-ruby-api-tutorials)) | 27 Ruby files: hello cube, custom tool, press-drag-release tool, VCB (typed values) tool, inference lock, selection, licensing sample | MIT | **Use as the reference for conformance.** Audit the extension against the tutorials' patterns (extension registration, one undoable operation, Tool lifecycle, VCB input, inference). Adopt the custom-tool pattern for interactive tools. | researched |
| 5 | **D5 Render** ([docs](https://docs.d5render.com/workflow/sketchup)) | Real-time renderer. Official SketchUp route: the **D5 LiveSync** plugin (SketchUp 2020.1-2026), which syncs model, materials and the scene list, plus direct `.skp` import. **No public API or SDK found** (2026-11-09) | proprietary (D5 licence) | **No unofficial automation.** (a) Make every ARCHITECT AI model **D5-ready**: PBR materials with real tile sizes, named scenes per room, tags; LiveSync then syncs them. (b) **Independent photoreal path** with Blender Cycles (Blender 5.2.3 already installed; open source): SketchUp exports the model as OBJ, with a PBR and camera record; Blender renders the cameras headless. Integrated 2026-11-09 (see below). | integrated |
| 6 | **REA (reverse-engineering toolkit)** | **Not found under that name.** Closest: *skppy* ([forum](https://blenderartists.org/t/skppy-and-sketchup-skp-import-export/1649961)), a reverse-engineered `.skp` reader / writer for Blender | unknown | **Blocked: needs the exact link.** ARCHITECT AI runs inside SketchUp and uses the supported API, so a reverse-engineered `.skp` reader is not needed. A third-party reverse-engineered format library would also carry legal and stability risk. | blocked |

## Next actions (in order)
1. OpenCutList data compatibility, with a SketchUp test that reads the attributes back the way OpenCutList does.
2. The ARCHITECT AI MCP bridge (Ruby TCP server plus a stdlib Python MCP stdio server), with security tests: wrong token, unknown action, eval refused.
3. Ruby API conformance audit against the tutorials; fix the gaps found.
4. D5 readiness check and the Blender Cycles renderer (Stage 2).

## MCP bridge: how to use it (integrated 2026-11-09)
1. In SketchUp: **Extensions > ARCHITECT AI > MCP Bridge** (off by default; the choice is remembered).
2. In the MCP client (Claude Desktop `claude_desktop_config.json`, or `claude mcp add`), add a stdio server:
   ```json
   {"mcpServers": {"architect-ai": {"command": "python",
     "args": ["C:\\...\\architect-ai-sketchup\\engine\\architect_engine\\mcp_stdio.py"]}}}
   ```
   It uses only the Python standard library.

**Security model**:
- 127.0.0.1 only, port 9877 (MCP2 uses 9876).
- A fresh 64-hex token per start, in `%LOCALAPPDATA%\ArchitectAI\mcp.json`, deleted on stop.
- Constant-time token check; 1 MiB request cap.
- 20 whitelisted tools (`MCP::TOOLS`): read-only status, catalogue and model summary, plus the house design actions (each one undoable).
- No eval or Ruby execution of any kind.
- Any argument whose name contains path, file or dir is refused, so no file is read or written that the user did not pick.

**Tests**:
- `engine/tests/test_mcp_stdio.py`: the protocol against a fake bridge.
- SketchUp step `mcp_bridge` (`tools/mcp_selftest.py`) checks, against the real bridge:
  - the MCP session and the model summary;
  - refusals: `eval_ruby`, a file argument, an unlisted action, a wrong token, no token, a 64 MiB frame, garbage;
  - the bind address;
  - the token file being removed on stop.

## Conformance audit against the official Ruby API tutorials (2026-11-09)
| Tutorial pattern | ARCHITECT AI | Result |
|------------------|--------------|--------|
| Extension loader: `SketchupExtension` + `Sketchup.register_extension`, `file_loaded?` guard, everything in one module | `architect_ai.rb`, `main.rb`; all code in `module ArchitectAI` | conforms |
| Hello cube: every model change in one `start_operation` / `commit_operation`, `abort_operation` on error | 4 operations had no abort, so an exception would have left the undo stack open: the import rescale, furniture replace, house tagging and keep version | **fixed**: shared `Builder.operation` (abort on error); SketchUp check `operation_aborts` |
| Menus and toolbars created once; toolbar state restored | `main.rb` (`TB_NEVER_SHOWN` / `restore`) | conforms |
| Custom tool, press-drag-release, VCB input, inference lock (`Sketchup::Tool` lifecycle) | ARCHITECT AI has no interactive drawing tool: input comes through the panel, with units parsed by `Units.parse` | not applicable yet. The pattern is noted for a future interactive placement tool (activate / deactivate / onCancel / draw / getExtents / `onUserText` for typed values). |
| Selection handling | `Actions.selected_room`, the selection preserved across `Builder.apply` | conforms |
| Licensing sample (`Sketchup::Licensing`) | free, private extension | not applicable |
| Timers and callbacks never raise | engine HTTP, jobs and MCP poll all rescue and report | conforms |

## D5 Render readiness and the independent Cycles renderer (integrated 2026-11-09)

**D5 (official route only).** D5 LiveSync reads the SketchUp model directly. `RenderExport.d5_readiness` checks what it reads:
- every ARCHITECT AI material has SketchUp 2025+ PBR (roughness, metallic);
- textured finishes are at their real tile size and have a normal map;
- the scenes, the tags and the LED emitter materials.

The SketchUp check `house_render_export` has no problems on the test house: 39 materials, 25 textured. D5 itself is not automated: it has no public API, and nothing bypasses its licence.

**Independent photoreal path (open source, nothing installed).** Blender 5.2 was already on the machine.
1. `RenderExport.export(model, base, cameras)` writes `<base>.obj`, plus `<base>.render.json` with the material records and the cameras.
2. `py tools/render_cycles.py <base> [--samples 64] [--size 1600x1000] [--camera NAME …]` runs `tools/blender_cycles.py` in Blender, in the background:
   - imports the OBJ, scaled by the unit named in the OBJ header (SketchUp 2026 writes inches whatever the export option says);
   - rebuilds every material as Principled BSDF, from our records: roughness and normal maps, metallic, glass as transmission, LED emitters as warm light;
   - adds a ground plane, a sun and a sky;
   - renders every camera with Cycles and denoising (interiors at +1.5 stops);
   - checks each image (not black, not blown out, not flat) and writes `<base>.cycles_report.json`.

**What a render is, and is not:**
- The geometry is exactly the SketchUp model's; the renderer adds nothing.
- Lighting is generic daylight plus the model's emitters. It is not a lighting simulation, and the sky is not a site-specific HDRI.
- Poly Haven HDRIs (CC0) can be added later as pinned assets.

## Stage 2: reference photos and plain-language instructions (integrated 2026-11-09, no AI model)

**Reference photo (AI Design > Match a reference photo):**
1. SketchUp's own `Sketchup::ImageRep` decodes the photo (any format SketchUp reads) and samples 80 × 60 pixels.
2. `engine/architect_engine/reference.py` runs a deterministic k-means in CIELAB (greedy k-means++ seeding, no randomness).
3. The result: the palette with each colour's share, the nearest wall and floor finish per colour, and all 7 concepts ranked; the closest one is pre-selected.

Only colours are read. The photo's layout, furniture and dimensions are never inferred, and the geometry stays as built from the drawing. A photo is never claimed to have become 3D geometry.

**Instructions (AI Design > Tell it what to change, also the MCP tool `house_instruct`):** `engine/architect_engine/instructions.py` maps fixed phrasing to design-spec edits:
- room by id or name, or room type;
- finish by name;
- ceiling cove / false / flat;
- skirting on / off;
- a concept for the house or for a room.

Edits by a user are marked `user`, so later concepts keep them. Clauses not understood are listed, never guessed. Everything is validated by `design_spec`, then the house is rebuilt in one undo step. Open-ended requests ("make it warmer") still need a local AI model (milestone AI4, owner approval).

**Tests:**
- engine: `test_reference.py` (determinism, shares, concept ranking, real finishes, bad input) and `test_instructions.py`;
- SketchUp flow: `studio_instruct` (2 applied, "build me a pool" reported) and `studio_reference` (real render as the photo);
- results: flow 19/19, standard 82/82, engine 105/105.
