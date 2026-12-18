---
name: rishicad-hemmerle
description: Hemmerle exhibition stall (jewellery gallery, 45 ft x 72 ft room, v1 to v15 SketchUp Ruby build) - brief and layout rules, 72 in circulation rule, version history with what each version fixed, V-Ray, Blender and Enscape render settings, the owner-figure likeness limits, and owner decisions. Use when editing or rebuilding the Hemmerle exhibition model, its renders or walkthrough, or when a task is a stall or gallery layout with an owner-drawn plan.
---

# rishicad-hemmerle

Sources (read-only): `A:\SKETCHUP\Hemmerle_Exhibition\` (hemmerle_build_v1..v15.rb, hemmerle_run_v15.rb, hemmerle_enscape_v14/15.rb, hemmerle_vray_*.rb, hemmerle_render_v10.rb, ENSCAPE_LIGHTS steps, result JSON, notes). v15 is the final build. Full research (method, settings, traps): `references/HEMMERLE_LANDSCAPE_SOURCES.md` (Hemmerle sections 1-3).
Memory: exhibition-aisles-6ft.md; owner-likeness-figure-limits.md. The `hemmerle` chat set (claude-mem search for "Hemmerle") was not available in this session.

## Owner rules
- The owner's drawn layout is the design. Keep every console, shape, count and arrangement exactly. Never delete or reshape displays to gain space.
- Every walking path and console-to-console gap is at least 72 in (6 ft). If it does not fit, grow the room, never change the centre. (v2 met 72 in by deleting an inner vitrine ring; rejected.)
- Report a measured aisle table with the build.
- Plan references: owner plan 3e351680 (v3), elevations 7118b2fa, plan 922d2d8f (v7 onward: security locker room, VIP pantry-bar lounge, ellipse craft table, aimed lighting).
- Room v15: 45'-0" x 72'-0", ceiling 10'-0" (W=540, D=864, CH=120 in).
- Layers (16 tags): Facade, Wall Left, Wall Right, Wall Back, Rooms, Floor, Lattice, Lattice Right, Vitrines, Plinths, Central, Furniture, Ceiling, Lighting, Planters, Graphics.
- Materials: real scanned library (Poly Haven CC0 under `_materials/polyhaven`, baked tints). Jewels: claw-set gems, cut stones; owner rejected slender mounts (v9) and cream marble drum (v11 render).
- Owner-figure (likeness 3D) work was stopped by the owner on 2026-12-05 after about 24 hours. Final kept file: `A:\SKETCHUP\Hemmerle_Exhibition\owner_figure\img3d_v17\Owner_Figure_v17.skp` (build_v17.ps1). Do not restart it without new inputs.

## Version history (what each fixed)
- v1: one-run generator, 25 x 40 x 10 ft, inches, origin front-left outer corner, entry Y=0.
- v2: 72 in circulation rule (rejected: reshaped the centre).
- v3: owner plan and elevations reproduced; room enlarged so every gap is 72 in or more.
- v4: plan lattice restored; lit cases.
- v5: richer collection, cut gems, risers, engraved plaques.
- v6: set stones; left-wall heritage; free plinths and screens; darker palette.
- v7: owner plan 922d2d8f (security locker room, VIP pantry-bar lounge, ellipse craft table).
- v8: jewellery display scale, contrast and light.
- v9: fixes from Gemini review 4.2/10: slender mounts, claw-set gems, glare strips.
- v10: fixes from Gemini review 4.6/10: dark velvet, seamless malachite, smoked walnut.
- v11: LIGHTS layer, lighting-plan sheet, scene data for Blender and V-Ray.
- v12: cones; V-Ray tint fix (tinted textures written with tint; cream-marble drum was the bug); LED strips and coves as self-illuminated V-Ray materials with GI.
- v13: same material and glow fixes as v12 (header copied; other changes ASSUMED).
- v14: best-effort Enscape data; V-Ray lights saved in model.
- v15: room 45 x 72 ft; V-Ray lights as components on two tags; V-Ray auto exposure on; ARCHITECT AI render hook stands down on this model; baked textures (`textures_v15/index.json`).

## Build method (v15)
- Module HemmerleV15; constants block lines 11-52 (paths, radii, INNER/OUTER vitrine arcs, PLINTHS, SCREENS, DESK, CRAFT, MIN_AISLE = 72.0, TAGS).
- `run(done)`: erase, tags, one start_operation; each step through `stage(name)` logs ok or FAILED and continues. Order: materials, components, shell, lattices, vitrines, plinths, central, furniture, rooms, planters, graphics, headers, layers, lighting, ceiling, hero jewellery, commit, views, closeups, lighting plan, LIGHTS view, scene data, slab probe.
- Helpers: grp, place (instance with transform), defn (softens curves), hood_box and hood_ring (glass as 0.4 in walls).
- Launch hidden via run_wait.ps1; hemmerle_run_v15.rb uses UI.start_timer(8) and writes errors to JSON with no dialog.
- Checks in result JSON (verified): min aisle 72.5 in ("Rooms front wall <-> Lattice - Right Wall (behind plinths 1, 4)"), gate MIN_AISLE = 72.0, key all_aisles_ge_72 (build_result_v15.json:982-985). Back-room clearance: minimum 6.7 in (door leaf clear of furniture), knee 18.4 in; entries have no pass/fail field, only clear_in.
- Ring check ok false: CONFIRMED check bug, not geometry. Only failing clause is pierce == 1; pierces_other_disc = 0. Rings are concentric and level (design says "no tilted interlock"). Other clauses pass: surface clearance 9.26 in (>= 1.0), lowest 96.8 in (>= 84), extent 33.2 in (<= RC 72), top 105.2 in (< CH+SLAB 126). Source: build_result_v15.json:2189-2202; hemmerle_build_v15.rb:559-575, 521. Stale: the compliance row is hard-coded 'PASS' (rb:3495) and a comment still says "interlocking rings" (rb:1981).
- Labels stale: build_result_v15.json says "v10 - Gemini v9 fixes on v9"; rb title says "Installation v14". The build is v15 (file names and outputs).
- Enscape: CONFIRMED data written, NOT rendered. v15_enscape_result.json: saved; 18 LightRectangle, 18 LightSpot, 2 LightOmni, 5 self-illuminated materials. Steps say Enscape cannot run without its window and licence (ENSCAPE_LIGHTS_v15_steps.txt:18-19).
- V-Ray proofs ran (CONFIRMED): render_v15_central_elevC_vray.png (1,920,320 B, 2026-12-04 22:28) and render_v15_central_elevC_NIGHT_vray.png (1,797,834 B, 22:40). Caveat: lights_in_renderer empty and definitions_known_to_vray = 0 in v15_vray_result.json and v15_vray_lights_result.json: the lights may not be in the renderer. Check the PNG before claiming lit results.
- Owner figure file CONFIRMED: owner_figure\img3d_v17\Owner_Figure_v17.skp, 99,301,309 B, 2026-12-06 12:05.
- Walkthrough CONFIRMED: walkthrough_v15\hemmerle_v15_walkthrough.mp4, 68,811,366 B, 2026-12-10 14:59; also _A_piano.mp4 (74.4 MB) and _B_color_violet.mp4; per-scene clips in walkthrough_v15\clips\. Duration not checked (ffprobe would settle it).
- Cameras CONFIRMED in code: fov = min(fov, 53) for interior shots and fov = 16 for detail (hemmerle_build_v15.rb:749, 756-762). The 24 mm and 85 mm names are comments only (2*atan(12/24) = 53.1 deg; 2*atan(12/85) = 16.0 deg).
- Never overwrite earlier .skp; each version a new file name.
- Headers are stale copy-paste (trust code).

## Render settings
- V-Ray: auto_exposure = 1; spot colour temperature 2900 K; interior false so saved camera and exposure apply; proof 1600 x 900 (about 12 min); denoiser on; progressive threshold 0.004. Sun off on the renderer only (never disable /SunLight in the model; SketchUp freezes). Save VFB with apply_color_corrections true.
- Blender Cycles (hemmerle_render_v10.rb): 240 samples, 1600 x 900, view Standard; spots 4.5x watts for beams of 16 deg or less at 3500 K; 12 deg beams on jewels.
- Enscape: light data written into the model (see above); NOT rendered (needs its window and licence). Glow materials get emissive 400 general, 800 signs, 150 exit and biometric. Fallback: spot 16 deg about 2000 cd; downlights 400-800 lm.
- Architect default renderer is ARCHITECT AI Render (Cycles); Hemmerle used V-Ray and Blender.

## Traps
- Deleting elements to fix an aisle was rejected: grow the room.
- Plain save_vfb_image gives linear output: use colour corrections.
- Colour-tinted textures lost their tint in the V-Ray exporter (v11): fixed in v12.
- Disabling /SunLight freezes SketchUp.
- Ruby: no apostrophes inside single-quoted strings; ship only after load check.
- (The faces 0 counter bug is in the Aurelia verify script, not Hemmerle: it counts top-level faces only; see rishicad-landscape.)

## Recipe for a change
1. Check owner decision and the 72 in rule; read the affected version code.
2. Make a new version file (vNN+1) from the latest build; keep old .skp.
3. Run build; read result JSON aisle table, clearances and `ok` flags; fix failures by growing space.
4. Render V-Ray proof from saved camera; compare with the owner's reference; list what differs.
5. Report: measured aisle table, check results, what still differs, owner items.
