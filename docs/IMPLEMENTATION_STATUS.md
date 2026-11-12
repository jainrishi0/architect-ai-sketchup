# Implementation status: master command "Blender-to-SketchUp reverse engineering and procedural design engine"

The command is in `docs/MASTER_COMMAND_PROCEDURAL_ENGINE.md`. Status words:
- **done:** implemented, tested in SketchUp, evidence recorded;
- **partial:** works, with a stated limit;
- **open:** not built;
- **blocked:** needs the owner (licence, account, approval).

Updated 2026-11-12.

| Phase | Item | Status | Evidence / limit |
|---|---|---|---|
| P0 | Audit: Blender plugin, Skills, Replica, three GitHub MCPs, Blender, Coohom, ARCHITECT AI, rendering | done | `BLENDER_TO_SKETCHUP_REVERSE_ENGINEERING.md` section 1. Coohom is a panel section, not a window. |
| P1 | Reverse-engineer the Blender plugin (source read: server, add-on, safe mode, transport, dispatch, errors) | done | section 2 |
| P2 | Translation matrix (feature -> source -> algorithm -> SketchUp equivalent -> test) | done | section 4: 40 rows with status |
| P3 | Engine architecture | done (first version) | `SKETCHUP_PROCEDURAL_ENGINE.md`, `ARCHITECT_AI_ENGINE_ARCHITECTURE.md` |
| P4 | Procedural geometry: extrude, revolve, sweep (mitred), loft, superellipsoid, rounded box, torus, Catmull-Clark, bend/twist/taper, displace, arrays, booleans, weld, transactions, validation | done | 24/24 SketchUp checks (`TEST_REPORT.md`) |
| P4 | UV mapping of procedural meshes; solidify; trimmed herringbone; swept profiles with holes | done (holes open) | `Modify.box_map!` (box projection at world scale, `to_group(uv_tile:)`), `Modify.solidify` (vertex-normal offset, side walls on boundary edges), herringbone `trim:` (planks clipped to the room); 49/49. Open: swept profiles with holes |
| P5 | Architectural patterns: mouldings (4 profiles), fluted panels, channel tufting, slat screens, coffered ceilings, herringbone | done / partial | herringbone keeps whole planks only |
| P5 | Architecture generators (layered walls, doors and windows with frames, stairs, railings, roofs, facades, pergolas) as engine functions | partial | `procedural/architecture.rb` on the kernel: straight stair (treads with nosing, risers, stringers; fewest risers under the limit, 2R+G reported), spiral stair (walk-line going, headroom), railing (clear gaps <= 100), door (lining, architraves both faces, clickable leaf on 3 hinges), window (frame, mullions, transoms, glass, sill); tools proc_stair, proc_opening; 58/58. Open: layered walls, roofs, facades, pergolas, balconies on the kernel |
| P5 | Parametric casework on the kernel (`procedural/casework.rb`): 18 mm carcass, grooved 6 mm back, partitions, plinth, shelves, drawer boxes on runners, flat, reeded and glass shutters on cup hinges, bar handles, cut list with banding, clickable doors and drawers, exploded copy | done | 5 casework checks, 29/29 in SketchUp. Open: joinery details (dowels, cam locks), CNC drawings, sizes beyond one-depth carcasses |
| P5 | Furniture intelligence with real construction (carcasses, hardware, joinery, exploded views, manufacturing data) | partial (existing) | `furniture/` generators and joinery (AI8); interactive shutters, drawers and bed lift proved on the bedroom benchmark; parametric construction-grade assemblies on the new kernel are open |
| P6 | Drawing engine first slice (`procedural/drawings.rb`, `benchmark.rb`): section-cut orthographic scenes, dimension chains, elevation and section markers, door swings, leader labels, LayOut sheets with viewports at true scale, border, title block, notes, cut list on the joinery sheet, PDF and PNG export | done | 33/33; 5-sheet benchmark set |
| P6 | Drawing engine slice 2: reflected ceiling plan (walls cut below the ceiling, cornice, downlights, light-point dimensions), G-001 sheet index and schedules as ruled LayOut tables read from the model, sheet labels in LayOut placed clear of the drawing | done | 35/35; 7-sheet set |
| P6 | Drawing engine slice 3: section hatches (model sliced by each sheet's cut plane, LayOut material symbols: brick walls, concrete slab) and line-weight classes (stacked full-view and objects viewports, heavy cut outline), on class tags | done | 37/37; hatched plan area equals the wall cut area. Open: holes in cut regions |
| P6 | Drawing engine slice 4: J-501 joinery details at 1:5 (multi-view sheets, cropped viewports, clipped hatches, column labels, annotation viewport); fronts overlay the bottom board | done | 39/39; board sizes read back by slicing the model. Open: groove not cut |
| P6 | Drawing engine slice 5: services layouts - E-101 electrical (switches, sockets, USB, TV, data, AC) and E-102 lighting and switching (downlights and lamps from the model, switching arcs, 2-way strapper), symbols and legend drawn in LayOut | done | 47/47. Open: circuit schedules, services in elevations |
| P6 | Construction drawing engine (plans, elevations, sections, RCP, services, schedules, details, title blocks, scales) | partial | DXF plans and schedules (AI9); procedural engine (slices 1-5 above): LayOut sheets at true scale, title blocks, plans, RCP, elevations, section, schedules, hatches, line weights, 1:5 details, services layouts. Open: markers drawn in LayOut, staircase/false-ceiling/junction details, plumbing and flooring layouts, CNC drawings |
| P7 | Materials, lighting, rendering | partial | PBR materials (AI10); V-Ray lights placed by script (37 on the bedroom); script-driven V-Ray renders blocked (a modal dialog hung SketchUp). Procedural engine: UV box mapping (P4); Blender link renders with a light rig read from the model (downlight spots 3000K, lamp points 2700K, window area light) and PBR presets by material name, sRGB colours linearised; 73/73. Open: IES, procedural textures, coves/LED strips, photometric calibration |
| P8 | Claude design director connected to the engine (allow-listed MCP tools for each generator) | done | `procedural/tools.rb`: proc_cabinet, proc_shape, proc_pattern, proc_moulding, proc_cut_list, proc_check, each with a closed JSON schema checked in Ruby (types, ranges, enums, NaN, feasibility); listed and dispatched by `mcp.rb`, schemas passed to clients by `mcp_stdio.py`. 7 checks in SketchUp incl. the bridge handler in-process. Open: the socket round trip runs in the official self-test, not yet re-run with these tools |
| P9 | Blender as a separate application window | done (core) | `procedural/blender_link.rb` + `blender_link_server.py`: Blender in its own window or headless, token-protected allow-listed command socket (no code execution), send model, camera sync, Cycles render, save/open .blend, status, crash isolation, restart, clean quit; panel in the Procedural menu; 72/72 in both modes. Open: non-blocking renders, panel not covered by automated checks |
| P10 | Cross-engine exchange (SKP, IFC, GLB, FBX, OBJ, DXF) | done (core) | `procedural/exchange.rb` + `blender_exchange.py`: IFC classification, export to IFC/DAE/OBJ/FBX/STL/DWG/DXF/3DS, each file read back; IFC and DAE re-imported at size and orientation with IFC classes; OBJ -> Blender -> GLB -> Blender and SketchUp at size, orientation and names; 64/64. Open: binary FBX, USD, IFC property sets |
| P11 | Benchmarks A-G | partial | A (luxury bedroom) in progress in its own session; B-G open |
| P12 | Docs and GitHub milestones | in progress | this file, `TEST_REPORT.md`; commits listed below |

## Commits

- *(this milestone)* procedural engine 0.1.0 plus the reverse-engineering, engine and status docs. The hash is recorded in `docs/PRO_PROGRESS.md` after the push.

## Honest scope note

The master command spans twelve phases and seven benchmark projects. It was received on 2026-11-12 with a request to finish it the same day, which is not possible to the standard it sets ("no placeholders; every feature tested in SketchUp with evidence"). Work proceeds milestone by milestone in the stated order. Nothing above is marked done without a SketchUp run and recorded numbers.
