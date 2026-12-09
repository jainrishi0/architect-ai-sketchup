# Hand-over: executive-office photo match (Room Generator), 2026-12-09

Handed over from the "ECC project overview" chat on the owner's instruction ("GIVE THIS TASK TO AUTO CAD AUTOMATION CHAT"). That chat has stopped working on it.

## Owner's request (verbatim)

"KEEP FIXING UNTIL IT MATCHES SAME THIS AS WELL AS IMPORTANT IS ELEVATION AND REST UPGRADE TASK IGAVE KEEP UPGRADING THOSE ALSO SIMULTANEOUSLY AND MAKE YOUR COMETITOTR LEFT BEHIND DEVELOP THAT LEVEL OR ACCURACY PRECISION AND ALL"

"This" is the executive-office reference photo built by the Room Generator in SketchUp. The owner rejected the last round ("STILL NOT CORRECT AT ALL"). Global rule: a build from an image is the same in real 3D, measured from the photo's own viewpoint, never the photo projected on the model; scores are reported honestly.

"Elevation" was not defined. Reading used here (unconfirmed): the room's wall elevations, the back wall above all, plus the elevation drawings from the model (`model_drawings.rb` `.elevations()`, `drawings_ai.rb` `room_elevations`). It may instead mean the Aurelia Studio building elevation, which is a separate job (A:\SKETCHUP\projects\aurelia_garden).

## Where things are

- Repo: this one, branch `interior-design-expert-kb`, last commit `c26da4c`. Nothing pushed. No attribution lines in commits.
- Reference: `A:\SKETCHUP\FurniMaker\test\office\office_ref.jpg` (832 x 760) and `office_ref.spec.json`.
- Last render beside it: `replica/research/office_reference_vs_sketchup_build_round2_2026-12-09.png`.
- Run script (temporary folder, copy it somewhere durable): `C:\Users\RISHIJ~1\AppData\Local\Temp\claude\s\822045084319\scratchpad\office\run_office.rb` (writes `su/result.json`, `view.png`, `blender.png`). It still uses the old pitched camera.
- Install: `python tools/build_rbz.py --install`.
- A leftover `blender_link_server` may hold port 9878: stop only a process you started.

## Camera solved from the photo (measured)

Level camera, shifted lens. Vanishing point (468.5, 290) from 91 blind-slat line segments; verticals parallel; back-wall horizontals level (no yaw). f = 841 px (downlight ellipses give 870 and 740; desk depth agrees). Scale set by desk height 750: eye height 1750, eye 2615 from the left wall, 7107 from the back wall's face.

The photo is AI-made and not fully consistent (the low table reads 780 x 440 x 325, the executive chair about 1500 high), so one pinhole will not fit every piece. Say so with numbers.

Render a symmetric frame 937 x 940 px (vertical fov 58.44 deg), eye looking straight along +y, then crop x 0..832, y 180..940. Helper `PhotoMatch.photo_camera(spec['camera'], origin)` in `extension/architect_ai/photo_match.rb` returns camera, frame and crop. The Blender link uses vertical fov; verify by projecting 3 known points.

## Measured room (mm)

x from the left wall, z up. Room 6600 x 7750 x 3750, ceiling 3711, eye y = 293, object y = 293 + distance from camera. Back wall FACE plane at y = d - 350, shelving recessed behind it.

- Back wall, x at the face: dark upright 0-228; shelf bays 228-1157 and 1191-1985; upright to 2011; plain walnut panel 2011-3050; fluted panel 3050-3557 (pitch 21); stone 3557-4064, light slit at 4064, stone 4064-4757, joint at z 871; pier 4757-4893; niche 4893-6560 with poster frame x 5247-6207, z 1285-2722.
- Shelf tops z 601 (base), 1268, 1961, 2646; boards 50; header 3347 up to soffit 3466.
- Low cabinet x 4745 to right wall, 470 deep, 780 high; tripod lamp at x 5111, head z 1424. Wall lamp x 4453, disc z 2046 r 110, rod z 1581-2553.
- Ceiling: back bulkhead 457 deep, left bulkhead 318 wide, both underside 3466; right AC bulkhead from x 5130, underside 3372, dark grille on its inner face. Bulkhead downlights x 828, 2668, 4386; main ceiling downlights x 889, 2710, 4320 at 1217 in front of the face.
- Window wall (left): mullions at 5332 and 6212 from camera (pitch 880), end frame 6797-6862, transom/blind rail z 2180, blinds 2180-3160 (slat pitch 47, light grey), dark pelmet 3160-3466, sill ledge about 200 x 150. View outside: tree canopy below, skyline just under the horizon, sky. Planned: a real 3D backdrop (not a crop of the photo) as a separate top-level group so the room group's bounds stay the room, plus a new 'Daylight panel' fitting in `blender_link.rb` light_rig (edges only, attributes shine and watts); the server has no emission support.
- Furniture: desk top 3040 x 940 x 750, top centre (2475, 5213); pedestal 727 wide x 603 high under the right end; drawer box 1406 wide, z 246-682; pylon foot 250 and top 375 from the top's left edge. Executive chair (2658, 5893) h 1500. Visitor chairs (1561, 3693) rot 152 and (3530, 3673) rot 208, about 624 x 607 x 820. Low table (2528, 3713). Rug 3550 x 2464 centre (2500, 4948), left edge x 725, ring pattern. Dark armchair near (5330, 5743).

## Uncommitted edits left in the working tree (none tested in SketchUp, extension not reinstalled)

- `engine/architect_engine/furniture/lib_e.py`: desk_executive re-proportioned (default 3110 x 940, pedestal cabinet when depth <= 1100, pylon, drawer box).
- `tools/bake_curved.py`: armchair_tub baked 640 x 620 x 820; `extension/architect_ai/curved/*.json` re-baked.
- `extension/architect_ai/room_generator.rb`: executive-office layout honours an item's 'at', 'rot', 'size'; third armchair only with 'at'; measured rug keeps its size; calls `OfficeRoom.rug_rings(g, model, p, colour)` when finishes rug_pattern == 'rings'. THAT METHOD DOES NOT EXIST YET: the build fails until `office_room.rb` has it or the call is removed.
- `extension/architect_ai/photo_match.rb`: photo_camera helper.
- `office_ref.spec.json` (on A:): room_size, camera, items' at/rot/size, ceiling "office bulkheads" (so RoomGenerator.cove builds nothing), rug_pattern "rings". Desk 'at' x is 2510 (piece centre, not top centre).
- Rerun the engine tests: `cd engine && python -m pytest tests -q`.

## Not done

- `extension/architect_ai/office_room.rb` still has the old by-eye numbers (k = w/5400, shelving standing 350 proud, no bulkheads, opaque 'Sky' box). Rewrite to the measured numbers above.
- Walnut needs vertical grain (rotate the veneer image; `RoomGenerator.own_texture` takes a file from `extension/architect_ai/textures`).
- Desk and table dressing, palm fronds, light tuning.
- No photo-match score has been measured (`tools/photo_match/score.py`; gate 9/10, no part under 8): trace part polygons in the photo, compare flat-colour masks at the frozen camera for IoU first, then Cycles, then an independent reviewer.
- Then `graphify update .`, `git diff --check`, commit.
- Other open upgrade items from the owner's lists: AI part splitting beyond finish, free-hand texture brush, generation from several photos, learned rigging, renovation phases, LayOut output, SUAPP gaps (image to CAD, background remover, PPTX boards, video filter), cad_house using more of the curved pieces.

## Limits the owner set

Install and run are allowed (2026-12-09). No signing in, passwords, payments, pushing, or uploading the owner's photos to outside services. DWG/PDF originals are read-only. Do not install p-e-w/heretic. Do not inflate scores.

## Status (written 2026-12-09 by the photo-match agent; not at the gate)

**Score: not at the gate.** Last honest read: about 4/10 (coordinator's harsh eye). No score.py result is trustworthy yet.

**Done**
- Camera: solved (f 841, cx 468.5, horizon 290, eye 2615, 293, 1750). Projection check: desk right end 1-2 px, desk left end 3-5 px, low-table corner ~3 px (SketchUp).
- office_room.rb: measured geometry, scaled by room size; fluted/walnut/stone/bookcase/niche/cabinet/tripod/bulkheads; left wall built with a window opening; separate 'Window backdrop' group (sky, towers, canopy); daylight and sky-fill are tiny marker groups with 'size_mm' attributes; rug rings from textures/rug_rings.png.
- blender_link.rb light_rig: 'Daylight panel' and 'Sky fill' cases (AREA, size from attribute).
- Commits: f9f67cc (round 1-2 code), 9914f27 (daylight markers, rug rings, look-dev script).
- Mask pass in run scripts (flat colours, black elsewhere), tools/photo_match analysis script lives in the scratchpad (analysis.py): IoU per part and render-minus-photo lightness per part.

**Window: root cause (exported scene)**
- Backdrop is exported (Daylight_panel, Tower, Canopy meshes in sketchup_model.obj).
- No window glass material any more (removed in round 4).
- Old daylight area light sat at the sky box centre, so the box occluded it: no daylight into the room; the sky face had no light, so rendered black.

**Blocker (open)**
- Headless look-dev (tools/photo_match/lookdev.py on sketchup_model.obj + the dumped light list, lights_<stamp>.json): framing is ~200 px off the photo, and the probe (tools/photo_match/probe in test/office/lookdev/probe.py) shows imported desk coordinates ~1.8 m off in x, while the room's x scale is right. Not resolved. Until this is fixed, the Blender-only loop and the IoU masks cannot be trusted.

**Next**
1. Resolve the look-dev framing (compare bounds of each named group in the OBJ with the SketchUp room coordinates; check the room group transform in the export).
2. Re-trace polygons on overlays; fix until visibly aligned parts score >= 0.8.
3. Lift materials, exposure, light values from A:\SKETCHUP\projects\aurelia_garden\scene\ceo_office.py (READ-ONLY; never edit or run in place) into lookdev and write back into office_room.rb / blender_link.rb.
4. Generate the chair, low table, desk leg, executive chair and dressing meshes from that builder; save as an asset (OBJ/GLB + .skp component via the model-library path) and have the Room Generator place it at the measured position.

**Paths**
- Latest build (round 6): A:\SKETCHUP\FurniMaker\test\office\office_v2_20261209-154314.skp (and the _view / _blender / _masks PNGs of the same stamp).
- Look-dev: A:\SKETCHUP\FurniMaker\test\office\lookdev\ (cfg02.json, try02.png, side_try02.png).
- Photo part polygons: A:\SKETCHUP\FurniMaker\test\office\parts_polygons.json.
- Side-by-sides: side_v2b_20261209-150456.png, side_v3/v4/v5 *.png in test\office.

## Status update 2 (photo-match agent, after look-dev fix)
**Milestone 1 done: look-dev framing fixed.** Cause: the OBJ puts the room's left wall face at x=1768 mm (floor 1768..8368, y 0..7750). Room-relative coordinates need +1768 mm in x for the camera (eye_mm 4383, 293, 1750). Proof: A:\SKETCHUP\FurniMaker\test\office\lookdev\overlay_try03_v1.png (desk, chairs, low table, shelving aligned by eye; no pixel number yet).
**Milestone 2 done: first Blender-only daylight try.** A:\SKETCHUP\FurniMaker\test\office\lookdev\v_j.png (cfg v_j_cfg.json: exposure 0.3, Filmic, Daylight panel x4, wall-wash and floor-fill area lights 500/300 W x0.12).
Zone means (target from photo): ceiling 121/96/67 (98/84/73), back wall 50/31/18 (64/50/38), desk top 107/81/59 (90/66/48), floor 71/53/36 (62/50/41).
**Metric:** tools/photo_match/part_masks.py (emission-only part masks, Cycles, black world) + tools/photo_match/part_iou.py (IoU vs traced polygons, overlay). Per-part IoU, v4 mask: stone 0.87, walnut_panels 0.71, desk 0.49, chairs 0.48, window 0.43, bulkheads 0.40, rug 0.38, cabinet 0.35, low_table 0.34, niche 0.33, shelving 0.27. The traced polygons are coarse rectangles, so low values are partly the trace, not only the model. Trace fix still open.
**Open:** window backdrop not visible in the look-dev render; carpet texture noisy; pieces (tub chairs, low table, exec chair, dressing) still Room Generator's; no SketchUp build run yet; not at gate (score not computed).
**Paths:** lookdev scripts in tools/photo_match/lookdev.py and part_masks.py; overlay of masks: A:\SKETCHUP\FurniMaker\test\office\lookdev\iou_v4_overlay.png.

## Status update 3 (Blender-only loop, harsh self-score about 5.5/10; not at gate)
Done since update 2 (lookdev only, SketchUp not run):
- Real sources only: fill lights removed; daylight panel hidden from camera (visible_camera off), which had shown as a white sheet through the window.
- Walnut shelf backs, warm LED strips (per-object override); smooth warm-grey tile floor (texture unlinked, 'flat'); soft tone-on-tone ring rug (textures/rug_rings_soft.png, generated, no diamond star); stone lighter; walnut panels lighter; beige boucle seats; silver monitor.
- Window: sky plane hidden; generated equirect backplate (textures/window_view_backplate.png, procedural, not the photo) via world. The view is still mostly pale: skyline and canopy are not yet reading through the window. Direction mapping in Blender equirect: -X at u 0.5; open.
- Polygons re-traced on a grid (parts_polygons_v2.json, A:). IoU on v4 masks: desk 0.72, cabinet 0.69, walnut 0.69, stone 0.87, bulkheads 0.53, chairs 0.47, window 0.41, niche 0.33, low table 0.34, rug 0.33, shelving 0.24 (model bookcase ~20 px wider and taller than the photo's bay: real geometry difference, to fix in office_room.rb).
Files: lookdev\v_q.png, lookdev\v_u.png, lookdev\side_v_u.png (photo left, render right), lookdev\v_p_cfg.json and v_u_cfg.json (full settings).
Look-dev options added to tools/photo_match/lookdev.py: objects{ colour, roughness, emission, emission_colour, flat, image, hide }, look, env_image, light visible_camera off.
Not done: pieces built from ceo_office.py builders; one shared look module; office_room.rb / blender_link.rb write-back; SketchUp build via run_wait.ps1; score.py gate.

## Status update 4 (office_match.py, Blender-first; harsh self-score about 6/10; not at gate)
- Script: A:\SKETCHUP\FurniMaker\test\office\blender_match\office_match.py. Builders copied (read-only source) from aurelia_garden scene\ceo_office.py, re-parametrised to the photo's measured room (7.75 x 6.60 x 3.711 m), bulkheads 0.245 drop, bookcase bays 228..1985 mm, walnut/fluted/stone/pilaster/niche at the measured mm, desk 3040 x 940 at (u 2.54, v 2.475), exec chair (1.857, 2.658), visitor chairs at 152/208 deg, low table (4.037, 2.528), rug 3550 x 2464. Camera: eye (u 7.457, v 2.615, h 1.750), vfov 58.44, 937 x 940, crop 0..832 x 180..940.
- Mask pass: OM_MASK=1 writes part masks; part_iou.py gives IoU (shelving .31, walnut .51, stone .69, window .17, bulkheads .47, niche .68, desk .59, chairs .46, low table .81, rug .32, cabinet .28). score.py on these: 1.6/10 (IoU mapping; polygons are coarse).
- Window: backdrop plane at v -2.6 (must span u -8..8: sight lines through the window land at u = 2*u_w - 7.457); emissive image lives in blender_match\gen\window_backdrop.png (procedural sky, skyline, canopy).
- Latest render: A:\SKETCHUP\FurniMaker\test\office\blender_match\side_om_try09.png (photo left, render right), full frame om_try09.png. Settings: OM_SAMPLES=32, OM_EXPO=-1.3, OM_DAY=400.
- Open, ranked: (1) chairs are Room Generator-like cushions, not tall-back upholstered shells at 820 mm; (2) window canopy and skyline still read as a flat grey sheet; (3) floor still glossy/grey; rug rings not visible; (4) dressing sparse vs photo (books, reel, clapperboard, framed sign, trailing plant); (5) monitor is a flat box; (6) poster picture light and tripod head bigger; (7) blade leg not reading; (8) no SketchUp build yet.
- Not done: SketchUp export (export_skp_inputs.py method), library components, Room Generator write-back, install load check.

## Status update 5 (office_match, harsh self-score about 7/10)
- Latest: A:\SKETCHUP\FurniMaker\test\office\blender_match\side_om_try10.png (photo left, render right). Full frame om_try10.png.
- Window: CC0 Poly Haven HDRI modern_buildings_2 (2k HDR) as the world, rotation 120 deg, strength 2.5, seen through the glass; the procedural backdrop is hidden. Licence and source: A:\SKETCHUP\FurniMaker\assets\hdri\LICENCE_NOTE.txt (CC0). Blinds top band only; no palm frond yet.
- Visitor chairs: new visitor_chair() builder (one-piece shell, back about 820 mm at the rear, arms about 620, tight cushion, four slim walnut legs), rotations 152 and 208 deg.
- Decanter amber.
- Open, ranked: floor and rug warmth (floor still cool grey-brown, rug rings faint); dressing shelf-by-shelf not yet matched; palm frond at glass; monitor flat; pendant downlight warmth; part IoU not re-measured since the window change.
- Not started: step 6, SketchUp export (copy export_skp_inputs.py and build_aurelia_skp.rb method), run_wait.ps1 build, library components, Room Generator write-back, install load check.

## Status update 6 (office_match, harsh self-score about 6.5-7/10; not at gate)
- Window: the procedural high-rise canopy backdrop (rounds 11-15) read as a flat green pattern or a camouflage graphic, so the default is back to the CC0 Poly Haven HDRI modern_buildings_2 (rotation 120, strength 2.5). Still not the photo's high-rise canopy view. A CC0 HDRI or 3D canopy from a higher viewpoint is the open item.
- Palm frond added (not visible in the current crop; placement to check).
- Floor and rug warmer (floor tint 0.20/0.17/0.14, rug base 0.50/0.47/0.43).
- Open: window view; chairs (cylinder with flat cut ends); exec chair height; monitor white bezel; shelf dressing density; part IoU re-measure; step 6 SketchUp export not started.

## Status update 7 (office_match_r2, harsh self-score about 4/10 overall; not at gate)
- Script: A:\SKETCHUP\FurniMaker\test\office\blender_match\office_match_r2.py (copy of office_match.py; output gen folder gen_r2). Settings for the latest rounds: OM_SAMPLES=32 OM_EXPO=-1.3 OM_DAY=260.
- Latest side-by-side (photo left, render right): A:\SKETCHUP\FurniMaker\test\office\blender_match\side_om_r2_try07.png (full frame om_r2_try07.png).
- Window: camera rays now see a pale overcast sky (Light Path mix); the HDRI still lights the room, unchanged. Crowns are instanced (30000, 0.8-2.6 m, flattened, sight-wedge only, 160-1500 m). Towers are instanced at 0-20 px above the horizon. Still reads as pebble-like green mass and grey slabs, not a tree canopy and skyline. Open.
- Visitor chairs: rebuilt as tub shells (cosine top-edge falloff 820 to 620 mm, solidify 70 mm, bevel, subdivision 2), backs at -31 and 34.3 deg. Chair silhouettes now match the photo's width and top height; shape of the top edge still simpler than the photo.
- Exec chair: top lowered to about 1.40 m, back widened. Still a narrow column behind the desk.
- Floor: dark grey-brown, roughness 0.55-0.70. Still reads pale near the window (daylight panel and window light). Rug: darker greige base with soft lighter rings.
- Monitor: satin silver panel. Shelf dressing unchanged (sparse). Open.
- Masks: non-part meshes are now black occluders (not hidden); the visitor chairs are in the chairs mask; canopy and towers are hidden in the mask pass only.
- Part IoU (r2 masks at try06 geometry, photo polygons parts_polygons_r2.json; chairs re-traced, other parts still coarse v2 polygons): chairs 0.614, low_table 0.815, stone 0.685, niche_frame 0.683, desk 0.584, walnut_panels 0.493, bulkheads 0.461, shelving 0.314, cabinet 0.278, window 0.175, rug 0.211. score.py geometry only: 1.78/10 (fail).
- SketchUp: v20 geometry exported (skp\office_geom_v20.txt, 375 objects, evaluated meshes so chairs are solid, material name per object). Builder skp\build_office_skp_v20.rb (material names, starter person removed if present, reopen check). NOT built: another SketchUp.exe (PID 62124, not started by this work) was open from 23:49 and was never stopped. Build with run_wait.ps1 once that process is gone, then preview with skp\preview_office_skp_v20.rb.
- Not done: texture images on SketchUp materials (names and colours only), winding check (both sides carry the material), repo part_masks.py run, new polygons for the other parts.

## Status update 8 (office_match_r2, geometry score 2.28/10; not at gate)
- Script: A:\SKETCHUP\FurniMaker\test\office\blender_match\office_match_r2.py (look: OM_LOOK "High Contrast", OM_DAY 260, OM_EXPO -1.3, OM_SAMPLES 32).
- Latest render: A:\SKETCHUP\FurniMaker\test\office\blender_match\om_r2_try18.png; side-by-side side_om_r2_try18.png (photo left, render right).
- Score: score.py geometry only 2.28/10, FAIL. Part IoU (parts_polygons_r4.json): cabinet 0.751, low_table 0.818, niche_frame 0.673, stone 0.685, chairs 0.618, desk 0.586, walnut 0.481, bulkheads 0.461, shelving 0.338, rug 0.208, window 0.176. Light and colour zones not measured.
- Done: window backplate from the CC BY-SA 4.0 Kings Park panorama (source in A:\SKETCHUP\FurniMaker\assets\window_view\SOURCE.txt; plate blender_match\gen_r2\window_pano.jpg: trees-only band, thin skyline at the horizon); chairs warm oatmeal with sheen cut; shelves with 15 mm amber bar under each front edge, set back 30 mm; floor darkened by distance from the window; daylight panel narrower and higher; rug rings 0.10 amplitude; bronze rim on the low table; tripod head radius 0.13 m; picture light over the poster; decanter body is transmissive glass with an amber spirit column.
- Open: amber does not read in the decanter in SketchUp (glass material colour dominates); rug image texture not applied (rug UVs not exported); walnut/stone/boucle are procedural in Blender, so no image textures; window and rug IoU low (traces coarse); score not at gate; light/colour zones not measured.
- Correction: the try14 chair, daylight and shelf edits were not applied when try14 rendered; try15 was the first render with them.
- SketchUp: geometry A:\SKETCHUP\FurniMaker\test\office\skp\office_geom_v24.txt (401 objects). Model A:\SKETCHUP\FurniMaker\test\office\skp\office_match_v24.skp (402 groups incl. window_glass, 184,633 faces reopened of 185,078 built; starter "Sree" removed). Builder skp\build_office_skp_v24.rb (lifted face colours, soft/smooth edges under 30 deg, translucent window glass). Preview skp\office_match_v24_preview.png (edges and silhouettes off; clean shading; dark materials). Result JSONs: skp\office_result_v24.json, skp\office_preview_result_v24.json.
