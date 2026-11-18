# SketchUp to 3ds Max bridge

`tools/max_bridge.py` + `tools/max_bridge_export.rb`. Install and security of the Max side: `A:\3DSMAX\mcp\3dsmax-mcp\` (INSTALL.md, PATCHES.md, SECURITY_REVIEW.md).

## Use
    python tools/max_bridge.py export <model.skp> --name N --formats fbx --preview --launch-max
    python tools/max_bridge.py import A:\3DSMAX\exchange\N\N.bridge.json --camera "Scene" | --camera-json photo_match camera.json
    python tools/max_bridge.py selftest [--live]

Use the venv python `A:\3DSMAX\mcp\venv\Scripts\python.exe`. A copy of the .skp is exported by a hidden SketchUp (`run_wait.ps1`); the original is never opened. Output in `A:\3DSMAX\exchange\N\`: `N.fbx`, `textures\`, `N.bridge.json` (materials, cameras, bounds), `N.su_view.png`, `N.max_view.png` (Arnold check render), `N.max`, `bridge_report.json`. Max is reached only through the token-protected loopback listener (127.0.0.1:47731) with fixed snippets; no execute tool is used. `--launch-max` starts Max minimized and closes only that process (unless `--keep-max`).

## What it does
FBX import (SketchUp writes Z-up numbers in inches but labels them Y-up/cm, so the importer's unit and axis conversion are off; verified against SketchUp's bounds, other combinations are tried if they do not match). Each SketchUp material is rebuilt as a Physical Material by name: base colour or texture, roughness and metalness (only where SketchUp has the channel enabled), roughness and normal maps, glass from alpha, emission for `LED Emitter`. Camera: the scene named like photo/measured/match, else the current view, or `--camera-json` (photo_match, mm). Saves `N.max`.

## Lights
The export side reuses `ArchitectAI::Procedural::BlenderLink.light_rig(model)` (the classification `vray_lights.rb` uses) and writes it to `bridge.json`. Each fitting becomes a photometric Max light: SPOT -> `Free_Light` (spot distribution, hotspot/falloff from the beam angle), POINT -> `Free_Sphere`, other -> `Free_Area` (size from `size_mm`), pointing along the fitting's direction, lumens = watts x 22 x the same per-fitting share as `vray_lights.rb`, Kelvin from the record, positions in the model's inches. Window fittings are skipped (daylight comes from Max's own sun/sky, as in `vray_lights.rb`). `FIT_SCALE` (1) and the per-class gain/Kelvin from the fit file (`--light-fit` or env `ARCHITECT_AI_LIGHT_FIT`, same format as `vray_lights.rb`, gain clamped 0.25-4) are applied; no fit file exists on this PC, so gain is 1. V-Ray's soft fill lights, white balance and exposure (-1.3) are V-Ray-render tuning and are not exported.

## Result on bedroom39_final_v2.skp (copy)
- Geometry: 118 meshes and 162 component nodes; bounds identical to SketchUp to 0.01 m. Camera framing identical to SketchUp's current view (check images `bedroom39.su_view.png` and `bedroom39.max_view.png`).
- Materials: 51 of 51 placed materials rebuilt as Physical Materials with their SketchUp names (19 textures, roughness and normal maps, 11 transparent ones as glass). The 21 to 25 unmatched materials (the `Sree_*` figure; the count was 72 materials in one run and 76 in the last, SketchUp adds a few when the extension loads) are used only by unplaced component definitions, so the SketchUp exporters never write them and nothing in the scene carries them; their names cannot survive because the geometry does not exist in the exported model. 25 stray "NN - Default" OpenPBR materials sit unassigned in the Max file (created by the FBX importer; no geometry holds them).
- Lights: the light rig of this model holds 5 recessed downlights (28 W each); 5 `Free_Light` created, 616 lm and 3000 K each (read back in Max). The rig holds no LED strips, pendants or windows for this model. The Arnold check render from outside is dark (the room is lit only by those five lamps; the exterior wall faces away), with a warm glow visible through the opening.
- Not transferred or not compared: the model has no measured-camera scene (only the current view was placed); tinted-texture handling is unconfirmed on this model; the floor looks darker than in SketchUp (not tuned); triangle counts and per-material UV scale not compared; V-Ray is not installed, so Physical was used; brightness uses the rig's own watts (no fit file exists), so it is an estimate, not a measured match.

## Selftest
`selftest` (no Max/SketchUp): material mapping, glass/mirror rules, fov conversion, camera pick, photo_match camera.json, bounds check, write guard. `--live` also replaces a Standard material with a Physical one in Max. All pass.
