---
name: rishicad-sketchup-3d
description: Build SketchUp 3D models from owner plans, elevations and photos using the Hemmerle exhibition method (v1 to v15 Ruby build scripts, stage-wrapped runs, 72 in aisles, V-Ray and Blender render settings) and the landscape method (Aurelia garden, infinity pool terrace, garden_dl) - real scanned materials, library models, aisle and clearance checks, photo match score gate. Use when modelling in SketchUp, writing or fixing a SketchUp Ruby build, rendering a model, or matching a model to an owner photo. Not for the VANA model (see rishicad-vana).
---

# rishicad-sketchup-3d

Source-of-truth report (read-only research, all paths and facts): `references/HEMMERLE_LANDSCAPE_SOURCES.md`.
Scope: Hemmerle exhibition (`A:\SKETCHUP\Hemmerle_Exhibition\`), landscape (`A:\SKETCHUP\projects\aurelia_garden\`, `infinity_pool_terrace\`, `A:\SKETCHUP\garden_dl\`). VANA SketchUp notes are in `rishicad-vana`.

## Owner rules (apply to every model)
- Read first: zone-by-zone spec with sizes from known objects, before any geometry. Check what is absent as well as present (analyse-image-first).
- Every element real: real scanned materials from the texture library (Poly Haven CC0 under `ArchitectAI Models/_materials/polyhaven`), folds in geometry, cloth on curved or creased meshes via `Procedural::Furniture.lay_cloth!`. Each material checked in SketchUp, V-Ray and Blender.
- No placeholder blocks as furniture. Each item needs a real generator. A wrong-sized or flawed model is rebuilt and used, not discarded.
- Never project or paste the photo onto geometry. Photo is for measuring and comparing only.
- Exact same standing order: same objects, positions and framing as the owner's reference; only materials and light may change. AI photoreal images drifted from geometry on 2026-12-15 (rock layout, pond shape, ground cover changed): reject any image that changes geometry.
- Exhibition circulation: every circulation path 72 in (6'-0") clear. Fix a short aisle by growing the room, never by deleting elements (deleting a vitrine ring was rejected).
- Exhibition room v15: 45'-0" x 72'-0", ceiling 10'-0" (owner plan 922d2d8f).
- Infinity pool: pool 9'-0" x 52'-0" x 4'-0" deep; deck 17'-0"; terrace 29'-4" x 56'-8"; three open pool sides with catch gutters and 1100 mm frameless glass; vertical garden only at the near end. SketchUp match gate 9.5.
- Aurelia garden: north wall 15'-0", door 8'-0" above floor, CEO window head on 8'-0" line, sill 1'-6" (owner confirmed 2026-12-08). East wall 15'-0" ASSUMED. Garden 45'-3" x 29'-5" clear. One dark Kota stone; path slabs 4'-6" x 2'-6" with 4 in planted joints; lawn dwarf mondo; 2700 K; no bollards. Approved exterior: pass 9.
- Aurelia plants missing from free sources (checked 2026-12-08): areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily. Never substitute silently.
- Downloads: approved to `A:\` only; no sign-in, EULA or paid items. Source order for assets: Chaos Cosmos, then FurniMesh, then 3D Warehouse; materials Architextures or AmbientCG (CC0); identic.ai last.
- Default renderer is ARCHITECT AI Render (Cycles). V-Ray and Blender were used for Hemmerle; prove quality with images.

## Hemmerle method (v15 pattern)
- Module with a constants block: output and library paths; room and ring radii; vitrine arcs; PLINTHS, SCREENS, DESK, CRAFT; `MIN_AISLE = 72.0`; `TAGS` (Facade, Wall Left, Wall Right, Wall Back, Rooms, Floor, Lattice, Lattice Right, Vitrines, Plinths, Central, Furniture, Ceiling, Lighting, Planters, Graphics).
- Units inches. Origin front-left outer corner; X across, Y deep, entry on Y=0.
- `run(done)`: clears entities and pages, creates tags, one `start_operation`. Each step through `stage(name)` logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, category headers, layers, lighting, ceiling, hero pieces, commit, then views, closeups, lighting plan, scene data, slab probe.
- Helpers: `grp(name, tag, parent)` names group and sets layer; `place(d, x, y, z, tag, rot)` instances a definition with transform; `defn` builds a definition and softens curves; `hood_box` and `hood_ring` build glass as 0.4 in walls.
- Every run clears and rebuilds; each version gets a new file name; earlier .skp kept (for example `_pre_vrayfix`).
- Launch: a runner script calls `UI.start_timer(8)`, loads the build, runs it, writes errors to JSON with no dialog; launch hidden through run_wait.ps1.
- Result JSON checks: `aisles_between_visitor_elements` (minimum shown 72.5 in), `back_room_clearances` (need 36 in), `rings`. The `rings` ok:false is a CONFIRMED check bug (only the pierce == 1 clause fails; rings are concentric, 0 crossings expected). Compliance row is hard-coded PASS (hemmerle_build_v15.rb:3495).
- Cameras: interior 24 mm lens, vertical FOV at most 53 deg; detail 85 mm macro at 16 deg.
- Trap: headers are copy-pasted and stale (v15 header says v14; build_result_v15.json says "v10"). Trust the code.

## Render settings
- V-Ray (Hemmerle v15): lights come from the model; `/SettingsCamera` auto_exposure = 1; spot colour temperature 2900 K; render with interior false so saved camera and exposure apply; proof 1600 x 900; denoiser on; progressive threshold 0.004. Sun off on the renderer only, never disable /SunLight in the model (freezes SketchUp).
- Save VFB with `apply_color_corrections: true` (plain save_vfb_image gives linear, washed output).
- V-Ray exporter ignores SketchUp tint for textures: colour-tinted textures must be written with their tint (fixed in v12).
- Blender Cycles (Hemmerle): 240 samples, 1600 x 900; spots 4.5x watts for beams of 16 deg or less at 3500 K; 12 deg jewel beams.
- Aurelia Cycles (GPU OptiX): 2560 px, 512 spp, AgX Medium High Contrast, warm late-afternoon sun from SSW 38 deg, 2700 K.
- Enscape: cannot run headless; glowing materials (LED, Cove, glow, sign, exit) get emissive strength (400 general, 800 signs, 150 exit and biometric). Data written as spot, point or rectangle with lumens. Data written but not rendered (Enscape needs its window and licence).
- Infinity: photo viewpoint, 24 mm, eye 1.6 m, soffit downlights 3000 K. No render yet.

## Traps
- Disabling /SunLight in model freezes SketchUp.
- Ruby: no apostrophes inside single-quoted strings; ship only after the load check (`never-ship-unloadable-extension`).
- Copy the model to a new name each run; a killed SketchUp leaves a lock.
- `skp_verify_v9.json` faces 0 is a CONFIRMED counter bug: the script counts top-level faces only (top level holds 16 groups; build reports 457,041 faces).
- Sliver faces: 778 faces skipped in v5, all invisible (Aurelia PLAN pass 5).
- Reviewers misread the pond as having two walls and 4'-6" as weir width: brief them with context. An anchored reviewer stalls at the same score: use a fresh reviewer.
- Rhapis clump and T2 trunk blocked the door view (Aurelia pass 3).
- Infinity review rounds cost about 1.6M tokens each: remaining blockers are engineer and owner items.

## Recipe for a new model
1. Inputs: owner plan or DWG, elevations, target photo or approved render, owner dimensions. Mark assumed values ASSUMED.
2. Read first: zone-by-zone spec with sizes; list what is absent.
3. Constants block (inches for Hemmerle style; mm with SW origin for garden style): room, ceiling, levels, MIN_AISLE 72 in, ring radii.
4. Build order with `stage` wrap: materials, definitions, shell, fixed elements, furniture, rooms, graphics, lighting, ceiling, hero pieces, commit, views.
5. Tags and names: one tag per element group; name every group; never overwrite an earlier .skp.
6. Verify: aisle table 72 in or more; rings and clearances ok; six orbit views for jewels and falls; per-part IoU at least 0.85 at the photo camera; photo score gate at least 9 (target 9.5) via `tools\photo_match\score.py`; render compared with the photo from the same viewpoint line by line; fresh reviewer.
7. Render: V-Ray with colour correction and auto exposure; Cycles 240-512 spp; Enscape data as an extra (not rendered).
8. Outputs: `Name_vN.skp` with .skb; `build_result_vN.json` with per-check ok flags; render PNGs; light-scene JSON; log; short notes file.
