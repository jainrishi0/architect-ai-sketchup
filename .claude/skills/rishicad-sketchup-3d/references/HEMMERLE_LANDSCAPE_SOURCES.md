# Source report: Hemmerle and landscape SketchUp work (read-only research, 2026-12-18)

Paths are the owner's source files. Nothing in them was edited.

## Hemmerle version history (`A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_vN.rb`)
- v1: one-run generator, 25 ft x 40 ft x 10 ft, inches, origin front-left outer corner, entry on Y=0.
- v2: owner rule every circulation path 72 in clear. Later rejected: it deleted a vitrine ring and reshaped the centre.
- v3: owner plan 3e351680 and elevations 7118b2fa reproduced as drawn; room enlarged so every gap is at least 72 in.
- v4: plan lattice restored; lit cases.
- v5: richer collection; cut gems; risers; engraved plaques.
- v6: set stones; left-wall heritage; free plinths and screens; darker palette.
- v7: owner plan 922d2d8f: security locker room, VIP pantry-bar lounge, ellipse craft table, aimed lighting.
- v8: jewellery display scale, contrast and light.
- v9: fixes from a Gemini review scoring 4.2/10 (slender mounts, claw-set gems, glare strips).
- v10: fixes from a Gemini review scoring 4.6/10 (dark velvet, seamless malachite, smoked walnut).
- v11: LIGHTS layer; lighting-plan sheet; scene data for Blender and V-Ray (`hemmerle_vray_v11.rb`).
- v12: cones (`hemmerle_v12_cones.rb`). V-Ray fix: colour-tinted textures written with tint (the drum rendered cream marble in v11). LED strips and coves become self-illuminated V-Ray materials with GI.
- v13: same material and glow fixes as v12 (header copied; other changes ASSUMED).
- v14: best-effort Enscape data (`hemmerle_enscape_v14.rb`); V-Ray lights saved in the model.
- v15: room 45 ft x 72 ft, ceiling 10 ft (W=540, D=864, CH=120 in, line 17). V-Ray lights saved as components on two tags; V-Ray camera auto exposure on; the ARCHITECT AI render hook stands down on this model; baked textures via `textures_v15/index.json`.
- Trap: headers are copy-pasted and stale (v15 header says v14; v15 Enscape header repeats v14; `build_result_v15.json` says "v10"). Trust code. Many .skb backups are 0 bytes; only v12, v14 and v15 have content.

## Hemmerle build method (v15)
- Module `HemmerleV15` (line 8). Constants lines 11-52: output and library paths; room and ring radii; INNER/OUTER vitrine arcs; PLINTHS; SCREENS; DESK; CRAFT; MIN_AISLE = 72.0; TAGS (16 layers).
- Units inches; origin front-left outer corner; X across, Y deep, entry Y=0.
- `run(done)` (line 1228): erase entities and pages; create tags; one start_operation. Each step through `stage(name)` (line 59) logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, category headers, luxury and v6 to v15 layers, lighting, ceiling, hero jewellery, commit, look, views, closeups, lighting plan, LIGHTS view, scene data, slab probe. Writes `Hemmerle_Exhibition_v15.skp` and result JSON.
- Helpers: `grp(name, tag, parent)` (line 254); `place(d, x, y, z, tag, rot)` (line 279); `defn` (line 266); `hood_box` and `hood_ring` (lines 299-318) build glass as 0.4 in walls.
- Re-run clears and rebuilds; new file name per version; earlier .skp kept.
- Launch: `hemmerle_run_v15.rb` calls `UI.start_timer(8)`, loads and runs the build, writes errors to JSON with no dialog; launched hidden via `run_wait.ps1`.
- Result checks: `aisles_between_visitor_elements` (minimum shown 72.5 in), `back_room_clearances` (need 36 in), `rings`. One ring check is `ok: false` (tube ring clearance, about line 2201), unexplained: open.
- Cameras: interior 24 mm, vertical FOV at most 53 deg (`shoot`, line 749); details 85 mm macro at 16 deg (line 756).

## Render settings
- V-Ray: lights from the model; `/SettingsCamera` auto_exposure = 1 (`hemmerle_vray_lights_v15.rb` about line 213); spot SPOT_K = 2900 (build_v15 line 2827); interior false so saved camera and exposure apply (`hemmerle_vray_proof_v15.rb` line 37); proof 1600 x 900, about 12 min; denoiser on, progressive_threshold 0.004 (`hemmerle_vray_fix_v15.rb` line 90). Sun switched off on the renderer only, because disabling /SunLight in the model freezes SketchUp.
- Blender Cycles (`hemmerle_render_v10.rb`): 240 samples, 1600 x 900, view "Standard", per-view exposure; spots 4.5x watts for beams of 16 deg or less, 3500 K; 12 deg beams on jewels (lines 51-61).
- Enscape (`hemmerle_enscape_v15.rb`, `ENSCAPE_LIGHTS_v15_steps.txt`): CONFIRMED data written (18 rectangle, 18 spot, 2 omni lights; 5 self-illuminated materials) but NOT rendered; the steps say Enscape needs its window and licence. Glow materials (LED, Cove, glow, Sign Gold, Exit, Biometric, lamp shade): emissive 400 general, 800 signs, 150 exit and biometric. Light data: spot, point or rectangle with luminosity from lumens. Manual fallback: spot 16 deg about 2,000 cd; downlights 400-800 lm.
- Aurelia (`projects\aurelia_garden\PLAN.md`, `scene\build_scene.py`): Blender Cycles GPU (OptiX); 2560 px; 512 spp; AgX Medium High Contrast; warm late-afternoon sun SSW 38 deg; day and dusk cameras; 2700 K.
- Infinity (`projects\infinity_pool_terrace\PLAN.md`): photo viewpoint, 24 mm, eye 1.6 m, soffit downlights 3000 K. No render yet.
- Owner memory: default renderer ARCHITECT AI Render (Cycles) (`memory\built-in-renderer.md`).

## Materials and assets
- Real scanned materials only; cloth from the texture library via `finish(..., set:)`, tinted to photo; folds in geometry; cloth on curved or creased mesh via `Procedural::Furniture.lay_cloth!`; checked in SketchUp, V-Ray, Blender (`memory\real-materials-every-renderer.md`).
- Hemmerle material library: `ArchitectAI Models/_materials/polyhaven` (Poly Haven, CC0) with baked tints (build_v15 lines 13-14).
- Library models: `Documents\ArchitectAI Models\<kind>\` (`memory\model-library.md`). Wrong-sized or flawed models rebuilt and used (`memory\fix-not-discard-models.md`).
- Source order: Chaos Cosmos, FurniMesh, 3D Warehouse; materials Architextures or AmbientCG (CC0); identic.ai last (`memory\asset-sources.md`). Owner 2026-11-17: Enscape, V-Ray and Cosmos libraries may be used without asking; never sign in or accept EULAs for the owner.
- Forbidden: placeholder blocks as furniture (`memory\no-placeholder-blocks.md`); photo projected onto geometry (`memory\match-photo-100-percent.md`).
- Aurelia plants missing from free sources (checked 2026-12-08): areca, rhapis, plumeria, heliconia, philodendron, alocasia, iris, water lily. Never substitute silently (`projects\aurelia_garden\PLAN.md`).
- `garden_dl\`: Wikimedia Commons reference images; licences in `garden_dl\options\credits.txt` (CC0, CC BY, CC BY-SA). Attribution required if used.

## Landscape method
Aurelia garden (`projects\aurelia_garden\PLAN.md`, `garden_geom.json`, LG-02 rev P9):
- Units mm; origin garden inner SW corner; x east, y north, z up from garden FGL. Garden 45'-3" x 29'-5" clear (13787 x 8966 mm).
- Owner-confirmed 2026-12-08 (`_meta.north_facade_owner_confirmed`): north wall 15'-0"; door 8'-0" above its floor; CEO window head on 8'-0" line; sill 1'-6". Landing FFL +152 mm; pond water -75 mm; pond depth 457 mm; rock top 1676 mm; main fall lips 1372/965/533/203 mm.
- East screening wall 15'-0": ASSUMED.
- Pipeline: CAD in `A:\AUTO CAD\projects\aurelia_garden\` (cadkit) -> `garden_geom.json` -> `scene\build_scene.py` (Blender) -> `skp\build_aurelia_skp.rb` via run_wait -> `Aurelia_Garden_vN.skp`. Approved exterior: pass 9 (`memory\aurelia-garden-lg01.md`, 2026-12-10).
- SketchUp groups in v9: BUILDING, CEO_OFFICE, BEDS, LIGHTS, KOTA, FEATURE_PLANTS, WALLS, LAWN, WATER, ROCKS, SOIL, V1, PLANTS, PEBBLES, PLANT_POINTS (`skp_verify.json`).
- Photoreal AI audit 2026-12-15 (`AI_ultrareal_2026-12-15\audit_2026-12-15.md`): hero, fall, bench, top and door views failed; geometry changed. Rule: same objects, positions and framing.

Infinity pool terrace (`projects\infinity_pool_terrace\PLAN.md`): sizes per the owner (2026-11-22): pool 9'-0" x 52'-0" x 4'-0" deep; deck 17'-0"; terrace 29'-4" x 56'-8". Three open sides with catch gutters and 1100 mm frameless glass. Vertical garden at near end only. Score gate 9.5.

## Traps and fixes
- Stale headers and result labels (above).
- Plain save_vfb_image writes linear output: use apply_color_corrections true (`memory\vray-ruby-api.md`, commit 671c324).
- Disabling /SunLight freezes SketchUp.
- V-Ray exporter ignored SketchUp tint: fixed in v12.
- Aisle fix by deleting elements rejected: grow the room (`memory\exhibition-aisles-6ft.md`).
- `skp_verify_v9.json` faces 0 while groups exist: settled, not a model fault. The verify script (aurelia_garden `skp/verify_aurelia_skp.rb`, line 7) counts Faces only in top-level `m.entities`; all geometry sits inside groups and component definitions. Count faces recursively to check geometry.
- Anchored reviewer stalls at one score: use a fresh reviewer (`memory\aurelia-garden-lg01.md`).
- Sliver faces: 778 invisible faces skipped in v5 (PLAN.md pass 5).
- Ruby apostrophe inside single quotes; ship only after load check (`memory\never-ship-unloadable-extension.md`).
- Copy the model to a new name each SketchUp launch; killed SketchUp leaves a lock (`memory\photo-match-method.md`).

## One-pass recipe (summary)
Inputs and assumptions marked; read first (`memory\analyse-image-first.md`); constants block; stage-wrapped build order; tags and names; verify (aisles 72 in, clearances ok, six orbit views, IoU at least 0.85, photo score at least 9 target 9.5 via `tools\photo_match\score.py`, fresh reviewer); render (V-Ray or Cycles with colour correction); outputs (named .skp with .skb, build_result JSON with ok flags, PNGs, light JSON, log, notes).

## Source files used
- `A:\SKETCHUP\Hemmerle_Exhibition\hemmerle_build_v1.rb` .. `v15.rb` (headers; v15 lines 8-67, 226-320, 1228-1270); `hemmerle_run_v15.rb`; `hemmerle_enscape_v14.rb`, `v15.rb`; `hemmerle_vray_lights_v15.rb`, `proof_v15.rb`, `fix_v15.rb`, `hemmerle_vray_v12.rb`, `v11.rb`; `hemmerle_render_v10.rb`; `ENSCAPE_LIGHTS_v14/v15_steps.txt`; `build_result_v15.json`, `v15_vray_result.json`, `v15_enscape_result.json`, `hemmerle_v15_log.txt`.
- `A:\SKETCHUP\projects\aurelia_garden\PLAN.md`, `garden_geom.json`, `skp_verify.json`, `AI_ultrareal_2026-12-15\audit_2026-12-15.md`.
- `A:\SKETCHUP\projects\infinity_pool_terrace\PLAN.md`; `A:\SKETCHUP\garden_dl\options\credits.txt`.
- Owner memory: exhibition-aisles-6ft, infinity-pool-terrace-project, aurelia-garden-lg01, photo-match-method, real-materials-every-renderer, built-in-renderer, model-library, asset-sources, vray-ruby-api, match-photo-100-percent, analyse-image-first, exact-same-standing-order, never-ship-unloadable-extension.
- Not read in full: Hemmerle `scene_v15\`, `jewels_v15\`, `textures_v15`; Aurelia `scene\build_scene.py` and `ref\`.
