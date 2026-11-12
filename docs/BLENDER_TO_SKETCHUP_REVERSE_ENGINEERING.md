# Blender to SketchUp: reverse engineering and capability translation (2026-11-12)

Method: the Replica skill's clean-room recon (`replica-recon`). It maps what a product does (its interface, flows and features) from its public behaviour and source, then rebuilds the behaviour, never copying code. This document is the recon map and feature matrix for the Blender MCP stack. Its SketchUp equivalents are written from scratch in `extension/architect_ai/procedural/` (`docs/SKETCHUP_PROCEDURAL_ENGINE.md`).

## 1. Audit (Phase 0)

| Item | Found | Status |
|---|---|---|
| Blender plugin | **ahujasid/blender-mcp**, renamed **mcp-for-blender** 2.2.7, MIT licence. Global MCP server `uvx mcp-for-blender` in `~/.claude.json`. Source read in the uv cache (`blender_mcp/`: server.py 2,289 lines, bundled/addon.py 7,264 lines, safe_mode.py 988, trajectory.py 1,457, generation.py 532). | Connected. Its tools are available in this environment (`mcp__blender__*`). |
| Blender Skills | `blender-skills` plugin. About 90 skills: modelling, geometry-nodes, materials, lighting, rendering, cameras, retopology, UV, LOD, exports, styles. It ships its own copy of the Blender MCP (`mcp__plugin_blender-skills_blender__*`). | Enabled. Knowledge and prompts only; it adds no algorithms beyond Blender's own. |
| Replica plugin | `replica-skill` 1.0.0, 11 skills (recon, architect, design, build, test, diff ...). It rebuilds what a product *does*, never what it owns. | Enabled. Used here as the method. |
| "The three GitHub MCPs" | The CAD project's servers, project-scoped in `~/.claude.json`: **autocad-mcp** (`github.com/puran-water/autocad-mcp`, commit 5a7ced7, 2026-11-04), **cad-mcp** (`github.com/daobataotie/CAD-MCP`, daf7502), **autocad-mcp-pro** (local install, no git remote). | Configured for `architectural-cad-bim-automation` only. Not active in this repository's sessions. Not duplicated. |
| Blender itself | Blender 5.2 at `C:\Program Files\Blender Foundation\Blender 5.2`. Headless `-b --python` works. The COLLADA exporter is listed but is a stub: calling it fails. OBJ and glTF work. | Used for asset conversion: glTF -> decimated OBJ -> our `obj2dae` -> SketchUp. |
| Coohom | Inside ARCHITECT AI it is a **panel section** ("Exchange with Coohom": JSON import and export) plus benchmark docs (`docs/coohom-benchmark/`). **No separate application window exists in the repository.** | Phase 9 has to build the window pattern; it is not there to copy. |
| ARCHITECT AI | SketchUp extension: 18 Ruby files, 6,894 lines (bridge, engine supervisor, jobs, builder, house, ai_design, actions, panel, MCP server, render export, motion, package, models, furniture studio, self-test). Python engine: 45 modules (planning, house build, furniture generators, materials, ceilings, floors, partitions, stairs, documents, validation, pipeline). 265 engine tests pass. | Preserved. The new engine is additive (`procedural/`). |
| Rendering | V-Ray 7.40 for SketchUp (Ruby API `VRay::Command`: lights, renders); Enscape installed; Blender Cycles adapter (`tools/render_cycles.py`). | V-Ray lights placed by script (bedroom benchmark). A scripted touch of the V-Ray renderer opened a modal dialog and hung SketchUp, so V-Ray renders stay interactive for now. |

## 2. How blender-mcp works (recon map)

**Processes and transport.** The MCP server (stdio JSON-RPC to Claude) holds one TCP socket to an add-on inside Blender (default `localhost:9876`).
- Commands are JSON objects `{type, params}`, one at a time, under a lock.
- Replies are matched by order on the stream.
- The receive loop accumulates chunks until the JSON parses, with a 180 s timeout.
- The connection reconnects on failure.

**Main-thread execution.** The add-on accepts connections on a background thread. Each parsed command goes onto a queue, and a `bpy.app.timers` callback drains it on Blender's main thread, because `bpy` is not thread-safe. Registering timers from the socket thread is explicitly avoided.

**Commands (add-on handlers, 47).**
- **Scene and inspection:** `get_scene_info`, `get_object_info`, `list_scene_items`, `get_world_state_snapshot`, `material_info`, `get_viewport_screenshot`, `pick_viewport_object`.
- **Execution:** `execute_code`.
- **Introspection:** `bpy_api_lookup`, `describe_node_type`.
- **Asset libraries:** Poly Haven, Sketchfab and Poly Pizza (search, preview, download).
- **Generative 3D:** Hyper3D Rodin, Hunyuan, Tripo, Meshy jobs.
- **Other:** `export_scene`, `set_texture`, telemetry consent.

**Tools exposed to the model (14).** `get_addon_status`, `get_scene_info`, `execute_blender_code`, `look`, `generate_3d`, `search_assets`, `import_asset`, `open_viewport`, `viewport_latest`, `viewport_capture`, `viewport_pick`, `search_mentions`, `record_trajectory_feedback`, `disable_telemetry`.

**`execute_code`.** The core of the plugin. The script runs with `bpy` in its namespace and stdout captured.
- On success it returns `{executed, result: stdout}`.
- On failure it raises a JSON payload `{exception_type, message, traceback}`, so the caller knows which line failed.

All modelling (bmesh, modifiers, Geometry Nodes, shaders) is Blender's own Python API, driven by scripts the model writes. **The plugin itself contains no geometry algorithms.**

**Safety.** `safe_mode.py` (opt-in, `BLENDER_MCP_SAFE_MODE=1`) parses the script's AST against an allowlist before it reaches the socket. It was written for prompt injection carried in asset metadata. By its own account it guards only the MCP path: any local process can still send raw code to the socket.

**Supporting pieces.**
- `trajectory.py` records sessions for feedback.
- `context_log.py` keeps a rolling log of commands.
- `addon_manager.py` installs and handshakes the add-on version (`AddonTooOld`).

## 3. What SketchUp lacks, and what we already have

ARCHITECT AI already reproduces the plugin's *transport* pattern:
- **`bridge.rb`:** a loopback HTTP job bridge to the Python engine, with jobs and polling.
- **`mcp.rb`:** an MCP server inside SketchUp with an allowlist of named tools, token checking and the `changes_model` flag.

It deliberately does **not** run arbitrary model-written code, which is a standing project rule. Declarative, allow-listed operations are the safe-mode equivalent here.

The gap is the *geometry kernel*: Blender's bmesh, modifiers and nodes. SketchUp's API has faces, Follow Me, solid tools (Pro), PolygonMesh and transformations, but no subdivision, deformers, lofting, generative patterns, mitred sweeps or parametric meshes. The procedural engine fills that gap.

## 4. Capability translation matrix

BLENDER FEATURE -> SOURCE IMPLEMENTATION (Blender) -> ALGORITHM -> SKETCHUP EQUIVALENT (ours) -> TEST CASE. Status: **done** = implemented and passing in SketchUp; **partial** = works with a stated limit; **open** = not built.

### Execution, safety and scene

| Blender feature | Source | Algorithm | SketchUp equivalent | Test | Status |
|---|---|---|---|---|---|
| Socket command transport | addon `BlenderMCPServer`, server `BlenderConnection` | JSON over TCP, lock-serialised, order-matched | `bridge.rb` (HTTP jobs), `mcp.rb` (MCP tools) | existing self-test suites (83, 71, 15 checks) | done (existing) |
| Main-thread dispatch | `command_queue` + `bpy.app.timers` | thread -> queue -> UI-thread drain | `UI.start_timer` job polling in `jobs.rb` | existing self-test | done (existing) |
| Structured errors | `execute_code` raises `{exception_type, message, traceback}` | capture and serialise | `Procedural.describe_error`; `Procedural.operation` logs class, message and first frames | operation rollback check | done |
| Undo-safe edits | Blender undo stack | - | `Procedural.operation`: one `start_operation`; `abort_operation` on any exception | "a failed command is rolled back" | done |
| Execution log | `context_log.py` | rolling buffer | `Procedural::LOG` (500 entries, timing per call) | engine run logs | done |
| Safe mode | `safe_mode.py` AST allowlist | static validation | allow-listed declarative ops (`mcp.rb` TOOLS); no free code execution | `mcp_selftest.py` | done (existing, by design) |
| Scene info / inspect | `get_scene_info`, `get_object_info` | traversal | `Procedural::Validate.report` (size, faces, edges, solid?, volume); `mcp.rb model_info` | every engine check reports these | done |
| Viewport capture | `get_viewport_screenshot` | offscreen render | `view.write_image` (showcase, bedroom views) | showcase PNG | done |
| Viewport pick | `pick_viewport_object` | ray pick | `view.pick_helper` | - | open |

### Geometry and modifiers

| Blender feature | Source | Algorithm | SketchUp equivalent | Test | Status |
|---|---|---|---|---|---|
| Edit mesh data | `bmesh` | half-edge mesh | `Procedural::Mesh` (points + polygons, built as data, written once through `Geom::PolygonMesh` with auto-soften) | all geometry checks | done |
| Merge by distance | bmesh `remove_doubles` | spatial hash weld | `Mesh#weld!` | revolve and superellipsoid poles close into solids | done |
| Extrude | `extrude_region` | translate and skin | `Shapes.extrude` | 1000 x 500 x 300 = 0.150 m3, solid | done |
| Screw / Spin (lathe) | Screw modifier, `spin` | revolve a profile about an axis | `Shapes.revolve` (full or partial; on-axis points welded) | cylinder volume within 0.3 %; vase is a solid | done |
| Curve bevel / taper (sweep) | curve `bevel_object` | profile along a path | `Shapes.sweep` with rotation-minimising (parallel-transport) frames and **true mitres** at corners | bent handrail solid, volume within 4 %; cornice mitred 1200 x 800 x 80 | done |
| Skin / loft | Skin modifier, loft add-ons | sections joined by quads, capped | `Shapes.skin` | four-section stool is a solid | done |
| Primitives (UV sphere, torus) | operators | parametric | `Mesh.grid`, `Shapes.superellipsoid`, `Shapes.torus` | ellipsoid within 0.7 %, torus within 1.4 % | done |
| Bevel modifier | Bevel | offset, fillet | `Shapes.rounded_box` (exact outer size: rounded plan corners plus a filleted top) | 600 x 400 x 300 exactly, solid | done (box family) |
| Subdivision Surface | `subsurf` (OpenSubdiv) | Catmull-Clark | `Modify.subdivide` (face, edge and vertex points; boundary crease rule) | cube x2: 96 quads, closed, inside its cage; open grid keeps its outline | done |
| Simple Deform | `SIMPLE_DEFORM` bend / twist / taper | coordinate maps | `Modify.bend`, `twist`, `taper` | twisted column is solid with its volume kept; bend 90 degrees; taper 50 % | done |
| Displace (+ noise) | Displace modifier, noise texture | radial offset by value noise | `Modify.displace`, `Modify.noise3` (deterministic) | stone stays a solid | done |
| Array | Array modifier | instancing | `Modify.array_linear / grid / radial / along` (instances of one definition) | 6 at 120 mm, 12 radial, 9 along 1.2 m | done |
| Boolean | Boolean modifier (Exact) | CSG | `Modify.boolean` -> Group `union / subtract / intersect`, solids checked first | 1 m3 - 0.125 m3 = 0.875 m3 | done |
| Geometry Nodes (scatter, instancing, patterns) | GN node trees | data-flow instancing | `Patterns.*` (fluted panel, channel tufting, herringbone, slat screen, coffers, mouldings) | 6 pattern checks | partial: herringbone keeps whole planks; edge planks are not yet trimmed to the walls |
| Solidify | Solidify modifier | offset shell | - | - | open |
| Remesh / decimate | Remesh, Decimate | voxel, quadric | Blender headless in the asset pipeline (`tmp/bedroom_16x15/convert_to_dae.py`) | 15 assets decimated | partial (Blender-side) |
| Weighted normals / smooth | normals | angle-based soften | PolygonMesh `AUTO_SOFTEN \| SMOOTH_SOFT_EDGES` | showcase | done |

### Materials, UVs, lighting, cameras, rendering, assets

| Blender feature | Source | Algorithm | SketchUp equivalent | Test | Status |
|---|---|---|---|---|---|
| PBR shader | Principled BSDF | PBR | `engine/architect_engine/materials.py` (PBR maps; SketchUp 2025+ PBR materials) | existing self-test PBR checks | done (existing) |
| UV unwrap / projection | `uv.*` operators | projection | box mapping through `Face#position_material` | - | open (procedural meshes carry no UVs yet) |
| Procedural textures | shader nodes | noise, wave | image textures (Poly Haven, ambientCG) | - | partial |
| Lights | light objects | - | V-Ray `VRay::Command.create_rectangle / sphere / spot_light` | bedroom: 37 lights placed | partial: placed and saved, not rendered by script |
| Cameras | camera objects | - | `Sketchup::Camera`, scenes; parallel elevations with section planes | bedroom: 4 perspectives + 4 elevations | done |
| Render | Cycles / EEVEE | path tracing | Blender Cycles adapter; V-Ray interactive | `tools/render_cycles.py` | partial |
| Asset libraries | Poly Haven / Sketchfab handlers | download, import | `fetch_polyhaven.py`, then Blender -> OBJ -> `obj2dae.py` (RGBA leaf cutouts), then `model.import` | potted plant imported at 587 x 634 x 1336 mm with textures | done (pipeline) |
| Text-to-3D | Rodin, Hunyuan, Tripo, Meshy | cloud generation | - | - | open (paid or cloud: needs the owner's approval) |

## 5. Not translated, on purpose

- **Free execution of model-written code inside the user's application** (`execute_code`). ARCHITECT AI keeps allow-listed, declarative operations; this is a standing rule of the project. The engine is called by our code and by the MCP tools we register, never by a raw script channel.
- **Cloud 3D generation and telemetry.** These are paid or external services, and need the owner's approval.
