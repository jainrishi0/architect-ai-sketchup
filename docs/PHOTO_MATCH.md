# Bringing a model to its photo: the method

How the owner's bedroom photo (`A:\SKETCHUP\FurniMaker\test\bench\bedroom_ref.jpg`) was turned into a real 3D SketchUp room that renders like it, 13-14 November 2026, written so it can be repeated for any photo. The rule throughout: **real 3D only** — the photo is read, measured and compared against, never pasted on the model (a mural's own artwork crop is the one exception).

## 1. Read before building

- **Design Reader** (Claude skill `design-reader`, extension `furnimaker/design_reader.py`): cut the photo into zones and read each enlarged; write one line per element (form, size from a known size, material, colour measured from the pixels, how it is fixed, its light).
- **Enlarge a doubtful part 4x with the contrast raised before deciding.** A dropped ceiling band was "seen" for many rounds; at 4x the ceiling was one flat plane meeting a curved wall.
- **Solve curves and depths from the camera** (eye 1400 high, 40° lens, the photo's width at the back wall gives mm per pixel), not by eye. The owner's stated sizes were right when the eye's guesses were not.
- **Save the reading as `<photo>.spec.json`** beside the photo. The Room Generator then builds the same room from the photo alone, every time.

## 2. Build in real geometry, real materials

- Every line of the specification becomes geometry: folds and creases are in the mesh (`Sanitary.fold`), not painted on.
- **Real cloths:** the texture library's scanned sets (`rough_linen`, `cotton_jersey`, `velour_velvet`, `wool_boucle`, `curly_teddy_natural`), tinted to the photo's colour. Generated cloth images read as paper or plastic and were dropped.
- **A cloth on a creased mesh is laid as one cloth** (`Procedural::Furniture.lay_cloth!`), or SketchUp places the image face by face and it shows in splinters.
- **A small artwork crop** is enlarged with the local upscaler (`furnimaker/upscale.py`, Real-ESRGAN). Its fine detail is invented from the crop; say so.

## 3. Render with the room's own lights

- **V-Ray** (`vray_lights.rb`): at export the named fittings (downlights, LED strips, backlight strips, pendant shades, lamp globes) become V-Ray lights. The interior look: the fittings carry the light; the soft fills are weak, so shadows and falloff show. One soft light comes from one side of the camera, another washes the far wall from under the ceiling. The camera's white balance is set for the lamps, and colour carried between surfaces is reduced. The picture is saved **with V-Ray's display correction** (`apply_color_corrections: true`); saved without it, every colour's contrast and saturation is about squared.
- **Blender** (`BlenderLink.picture`): the same room as OBJ with its images, each material's relief and roughness images wired in, the same fittings as lights, soft daylight-white lights under the ceiling, Cycles with the Standard view.
- **SketchUp's own view:** ambient occlusion and an environment for reflections (`RoomGenerator.light_view`). It cannot show lamp light.

## 4. Measure, then change one thing

- **Render and compare** (Room Generator and FurniMaker, step 4; `photo_match.rb` + `furnimaker/photo_match.py`): renders from the scene "Photo's viewpoint" and writes the photo beside the render, plus a light map (red: the render is brighter; blue: darker). It also gives the numbers (difference, contrast, saturation, warmth, an 8 x 8 grid) and advice in words.
- Read the advice in order: overall brightness (exposure), contrast (fills against lamps), warmth (white balance), saturation (materials), then the worst cells. A cell that stays wrong whatever the light is a shape or material difference: go back to step 1 for that part.
- **Change one thing at a time and measure again.** Review tools used on the bedroom: `A:\SKETCHUP\FurniMaker\review\tune2.sh` (set the V-Ray look's constants, render small, measure), `basis.sh` + `fit_lights.py` (each light group alone, then the mix that best fits the photo by least squares).

## 5. The owner's corrections are law

- "Change this" changes only that. A circled light is removed as light; a fitting the photo shows stays, unlit.
- "Behind" means out of sight, lighting nothing in front.
- The room's structure (walls, windows, doors, beams) is never moved to fit a design.

## What this does not do

It does not measure shape, only light and colour. The numbers mean something only when the render is taken from the photo's own viewpoint. The V-Ray look's constants are a look tuned against one photo, not photometry.


## Measured fitting loop (tools/photo_match, 2026-11-17)


Rule from the owner: a model built from a photo must be measured against it, not judged by eye. Use `tools/photo_match/`.

## Steps
1. Read the photo (design-reader skill), fit the camera (eye, target, true vertical fov, picture size).
2. Trace every visible part as a pixel polygon. Painter order, back to front. Keep the photo and traces on A: (private, not in git).
3. Expose the generator's dimensions in a dict (see `BED`, `BENCH`, `BUST`, `DRUM`, `LAMP` in `engine/architect_engine/bedroom_furn.py`), so a fit script can change them without editing code.
4. Rasterise the generator meshes at the camera with `photo_match.render` (about 5-10 s, no SketchUp), score with `part_iou`, draw `overlay`.
5. Fit (coordinate descent with bounds works for sizes and positions; it cannot fix a wrong shape, so look at the overlay and change the profile). Check the final geometry by forward projection of known points.
6. Surface: compare `patch_stats` of photo and model render per surface (colour, contrast, texture pitch).
7. Only then render in SketchUp / V-Ray for the visual proof.

## Traps found
- Back-projecting pixels near a grazing angle (floor contact far to one side) gives large errors along the view axis. Verify a guess by projecting it forward.
- Painter-sorted triangles are noisy; use the z-buffer in `render`.
- Score only the visible part of each traced polygon (trace `order`), and clip to the real picture area.

## Any photo to 9.5/10: the recipe that worked on bedroom 39 (2026-11-19)

The owner's bar: every room or piece built from a photo scores **9.5/10 as the target and 9/10 as the minimum**, measured, never judged by eye. `py tools/photo_match/score.py metrics.json` gives the score and the verdict:
- part IoU 0.95 scores 10 and 0.905 scores 9;
- light |dL| 5 scores 9;
- the overall is 70 % geometry and 30 % light;
- the room PASSES only when the overall is at least 9 AND no part is below 8.

`fix_first` lists the weakest items in order. Do not show the owner a room that FAILS without saying its score.

What took bedroom 39 from "nothing same" to "way better" (furniture IoU 0.25 to 0.84, walls 0.89):
1. **Camera first, from the lines.** Use `tools/photo_match/level_camera.py` (vanishing points give the focal length, horizon row and yaw) and MoGe-2 for metric scale. A hand-guessed camera put every piece in the wrong place. SketchUp trap: with `aspect_ratio` set, `fov` is HORIZONTAL. V-Ray reads the fov along the long side.
2. **Walls and layout from measured 3D** (MoGe points plus SAM masks), not from a guessed plan. Read every wall zone's width at the photo's camera, and check that the side walls really are what they look like (mirror, wardrobe return, pillar).
3. **One SAM 2.1 mask per piece**, then fit each generator's parameters by coordinate descent on that piece's IoU. Reshape profiles (U notch, bust neck, bench lobes), not only sizes. Count small things (3 balls on the lamp rod, not 2).
4. **Check the proof tool agrees with SketchUp** (the raster must bake child rotations and triangulate concave faces) before trusting any number.
5. **Retune light per zone** (bed, panelling, wardrobe glow, ceiling, floor) against the photo's mean colour. Change one light at a time.
6. **Look at every piece from 6 orbit views** before showing it. A model that matches only at the photo's camera looked unfinished to the owner.
7. **Never break structure.** The wardrobe return, pillar and side mirror keep clear of doors, windows and door swings, and say so in the recipe notes.

Known limits (what still keeps rooms under 9):
- soft cloth drapes (coverlet IoU 0.61): parametric folds cannot reach it; next is a real cloth simulation;
- mirror walls: the SAM mask leaves out dark reflections; the renderers still need a true mirror material;
- light balance in the AI render;
- one photo shows only the front of a free-form object. The terracotta chandelier front scores 0.95 silhouette, but its back is designed, not measured. TRELLIS.2 gives a nicer back, but its own proportions (0.70).

## Three more tools (installed 2026-11-19, owner-approved): when to use each

All three live in the photo_match venv on A: (`A:\AI_MODELS\photo_match\.venv`, pip cache on A:). numpy 2.5.4 and torch 2.6.0+cu124 are unchanged. Licences, sizes and sha256 are in `A:\AI_MODELS\photo_match\manifest.json` (`packages_added_2026-11-19`, and the Grounding DINO entry under `models`); `freeze.txt` is the new pip freeze, `freeze_before_2026-11-19.txt` the old one.

| tool | licence | size | where |
|---|---|---|---|
| Mitsuba 3.9.1 + drjit 1.5.0 | BSD-3-Clause | 45 MB + 4 MB wheels | venv; variant `cuda_ad_rgb` works, the `llvm_*` variants do not (no LLVM DLL) |
| Open3D 0.20.0 | MIT | 77 MB wheel | venv; installed `--no-deps`, then plotly and dash (and their Flask/Werkzeug deps) because `open3d.visualization` imports them. ipywidgets, nbformat and configargparse are NOT installed (`pip check` notes them; the mesh functions do not need them) |
| Grounding DINO tiny (`IDEA-Research/grounding-dino-tiny`) via transformers 5.23.0 | Apache-2.0 (model card front-matter) | 689 MB `model.safetensors` (the duplicate `pytorch_model.bin` was not fetched) | `A:\AI_MODELS\photo_match\hf` |

`transformers` (Apache-2.0) came with Grounding DINO: that is the "through HF transformers" route. In all 32 packages were added to the venv: the four above plus 28 permissive-licence dependencies (all listed with licence, URL, size and sha256 in the manifest; regenerate it with `mk_manifest.py`).

**Grounding DINO + SAM 2.1: `tools/ai_models/gdino_run.py`.** Use it when you know what a thing is called but not where it is: `python tools/ai_models/gdino_run.py --in photo.png --prompt "white sheet . mirror reflection . throw blanket . lamp shade" --out-dir DIR`. It finds boxes from the text, then runs `sam_run.py` on each box, and writes `DIR/<label>_<n>.png` (0/255, the same format as sam_run), `boxes.json`, `overlay.png`. Limits: the tiny checkpoint gives loose, overlapping boxes and labels (on bedroom 39 it called the whole bed "bed" and also found a "duvet" inside the mirror), the mask follows the box, and a mirror's dark reflections stay out of the SAM mask. Look at `overlay.png` before using a mask.

**Mitsuba inverse light: `tools/photo_match/inverse_light.py`.** Use it to set the strength balance and colour temperature of the lights, and the base colour of the main materials, from the photo's mean colour in each zone. Run it with the venv's python: `inverse_light.py spec.json fit.json` (spec format in the file's docstring; `--selftest` recovers a known light in a synthetic box room: power 6.00 from 2.0, 2697 K from a 4500 K start, zone error under 0.2 of 255). It renders a coarse PROXY scene (box room plus furniture blocks, area lights), not the SketchUp model: the exporter for a full scene was not built. The result is only as good as the proxy and the zone masks, and with a few zones albedo and light trade off, so the materials are held near the spec colour by a prior (`fit.prior`) and roughness is not fitted unless asked. Output: `{"lights": {class: {"gain", "kelvin"}}, "materials": {name: {"rgb", "roughness", "match"}}}`. `gain` is a balance between lights (geometric mean 1); overall strength stays with each renderer's own exposure.
Hooks (both default to the current behaviour with no file): set `ARCHITECT_AI_LIGHT_FIT=path\fit.json` (Blender also reads `lighting.fit_file` in the job). `render_studio_blender.py` applies a light's gain (held to 0.25-4) and kelvin by rig tag (`dl strip globe sconce shade pend`) or lamp kind (`spot point area`), and the material colour/roughness by name regex. `vray_lights.rb` applies gain and kelvin per class (`strip`, `spot`, `point`, `area`). Do not apply a fit whose gains sit far from 1 (the bedroom 39 proxy fit has a fill about 50 times the strips): that is the proxy talking.

**Open3D: `tools/ai_models/mesh_tools.py`.** `process(v, f, faces=N, floaters=0.02, smooth=3, cluster=voxel)`: quadric decimation, floater removal (pieces under 2 % of the largest), Taubin smoothing, vertex-clustering re-mesh (Open3D has no isotropic remesher; clustering is the nearest). `process_in_venv` runs it through the venv for callers without Open3D. Wired in two places, both off by default: `OL_DECIMATE=N python tools/organic_lattice_build.py ...` (through `OL.mesh_from_field(..., decimate_faces=N)` / `OL.decimate_mesh`; measured on the terracotta chandelier: at voxel 0.0098, 111,862 -> 45,000 faces with silhouette IoU 0.9565 -> 0.956; the useful way is a FINER voxel with the same budget: `OL_DECIMATE=120000 python tools/organic_lattice_build.py 0.006 WORKDIR` against the same voxel without it (which grows the voxel to fit 120k): silhouette IoU 0.9575 -> 0.958 and the six see-through holes 0.965/0.969/0.890/0.945/0.919/0.547 -> 0.979/0.985/0.917/0.971/0.933/0.620. Rim jaggedness itself was not measured separately; the hole IoUs are the evidence. A failed Open3D step prints a warning and leaves the mesh unchanged), and `FURNIMAKER_OPEN3D=1` for the FurniMaker mesh clean-up (`furnimaker_mesh.open3d_decimate`, used only when open3d imports there; the TripoSR environment does not have it).

Tests: `python tools/ai_models/test_photomatch.py` runs the gdino_run, mesh_tools and inverse_light selftests.

## Extra tools (2026-11-19): upscale, vision AI, Poly Haven, labels, IFC

Five free tools the owner approved. Each was checked against its licence page / model card before download. Every one is optional and off or silent when missing. Folders and manifests (licence, source URL, sha256, size) are under `A:\AI_MODELS\<tool>\manifest.json` (Poly Haven: `_materials\polyhaven\manifest.json`). Smoke selftests are listed per tool.

### 1. Real-ESRGAN, portable (4x upscale; 18K finals from ~4.5K renders)
- What: the official `realesrgan-ncnn-vulkan` 20220424 Windows release (no Python, no torch, Vulkan GPU), model `realesrgan-x4plus`. Licence: Real-ESRGAN BSD-3-Clause, ncnn wrapper MIT. Size 94 MB on disk (45 MB zip). Path: `A:\AI_MODELS\realesrgan_ncnn\bin` (override `ARCHITECT_AI_NCNN`).
- Run: `py tools\ai_models\upscale.py --in render.png --out render_x4.png --backend auto|ncnn|torch [--scale 2|4] [--long 18000]`. `auto` uses ncnn when installed, else the older torch path (same file, weights in `ARCHITECT_AI_MODELS`). The exe tiles inside (`--tile`, default 512), so a 4.5K image becomes 18K without running out of VRAM. `--long` (ncnn only) Lanczos-clamps the long side.
- In ARCHITECT AI: `render_studio.rb` has an optional "Upscale to 18K" step after a finished still: setting `upscale_x4: true` writes `<stem>_x4.png` beside the render (the render is kept, labelled AI-upscaled in the job notes, `output_x4` in the job). Off by default; ignored when the tool is not installed. It runs the exe hidden, no Python.
- Selftest: `py tools\ai_models\test_upscale_ncnn.py` (output exactly 4x, Laplacian variance 49 vs 0.9 for bicubic, `--long` clamp). Run with `A:\SKETCHUP\ArchitectAI Models\ai_models\.venv\Scripts\python.exe` (needs numpy and Pillow).
- Limit: Real-ESRGAN invents plausible detail; it is an enlargement, not a render at that size. Do not use it for photo-match scoring.

### 2. Qwen2.5-VL-7B-Instruct through Ollama (local vision reader)
- What: Apache-2.0 (model card front-matter `license: apache-2.0`). Ollama tag `qwen2.5vl:7b` (6.0 GB) was already pulled earlier; nothing was downloaded or changed. Ollama stores models in the default `C:\Users\RISHI JAIN\.ollama\models`. A future pull to A: needs one setting the owner approves: `OLLAMA_MODELS=A:\AI_MODELS\ollama` (not set by us).
- Run: `py tools\ai_models\vision_read.py read photo.jpg --out photo.spec.md [--kind room|furniture]` writes a zone-by-zone specification DRAFT in the design-reader format (ceiling, back wall, left, right, floor, centre; each zone: form, edges, proportions, material, colour, fixing, light, absent items). `vision_read.py compare photo.jpg render.png --out diff.md` lists differences. Needs the Ollama server running and the model pulled, otherwise prints `{"ok": false, "error": ...}`; it never pulls and never changes Ollama settings. Env: `ARCHITECT_AI_VISION_MODEL`, `ARCHITECT_AI_OLLAMA_URL`.
- In ARCHITECT AI: a first draft for the design-reader step and a cheap difference list between photo and render. The 7B model reads coarsely: every line is still checked against the photo and measured (score gate); it never replaces the measured fit.
- Selftest: `py tools\ai_models\vision_read.py selftest` (a red and a blue rectangle are named correctly; skips when Ollama or the model is missing).

### 3. Poly Haven (CC0): 8 HDRIs + 20 PBR textures
- What: CC0 1.0 (polyhaven.com/license). Official API only, one id at a time, md5 verified, host pinned to dl.polyhaven.org. 282 MB (limit 5 GB). Path: `A:\SKETCHUP\ArchitectAI Models\_materials\polyhaven\` with `manifest.json` (sha256, size, authors, source URLs), `hdri\<id>_<res>.hdr` and `<id>\<id>_{diff,nor_gl,rough,ao}_2k.jpg`.
- HDRIs: lythwood_lounge 4k, cayley_interior 4k, anniversary_lounge, kiara_interior, wooden_lounge, warm_reception_dinner, lythwood_room, relax_inn_seaview_suite (2k). Textures: oak_wood_planks, wood_floor, rectangular_parquet, herringbone_parquet, oak_veneer_01, white_oak_veneer, washed_grey_oak_veneer, mocha_oak_veneer, rough_linen, velour_velvet, wool_boucle, curly_teddy_natural, polar_fleece, crepe_satin, marble_01, terrazzo_tiles, grey_cartago_01, beige_wall_001, white_plaster_02, clay_plaster.
- Not on Poly Haven (full list checked): travertine and brushed bronze/brass. Use Architextures or ambientCG for those.
- Run: `py tools\polyhaven_library.py --fetch | --register | --check`. `--register` adds `mat:polyhaven/<id>` entries (name, category, tile size in mm, mean RGB, texture path, `pbr` map paths) to `_assets\assets.json` (backup `assets.json.before_polyhaven`), so the Library tab lists them as the owner's materials and Assets places them (SketchUp loads the diffuse at the real tile size).
- Renderers: `render_studio_blender.py studio_hdri(name)` now also finds a Poly Haven HDRI by id in the library folder (Blender's own studio lights still win). The PBR maps (normal, roughness, AO) sit beside each diffuse for the Blender material builders. Not yet wired: Room Generator (its file was off limits) and the Blender material builders do not read the `pbr` maps yet.
- Selftest: `py tools\polyhaven_library.py --check` (every file's size and md5, every Library entry points at a real image, total under 5 GB).

### 4. Florence-2 (OCR and labels on plans and photos)
- What: Florence-2-base, MIT. Uses the transformers-NATIVE class `Florence2ForConditionalGeneration` on the converted checkpoint `florence-community/Florence-2-base` (safetensors); `trust_remote_code` is never passed and no model-repo code runs (the original microsoft repo needs remote code, so it is not used). 448 MB. Path: `A:\AI_MODELS\florence2\hf` (HF_HOME set there by the script). Runs in the existing `ai_models\.venv` (transformers 5.23, torch cu124); nothing was installed into any venv.
- Run: `py tools\ai_models\read_labels.py plan.png --out labels.json [--tile 1024]` gives `rooms` (words), `dimensions` (3600 x 4200, 12'-6"), `other`, boxes in image pixels. Large plans are tiled with overlap (the model reads at 768 px) and merged.
- In ARCHITECT AI: reading room names and dimension text from a plan image or a photographed drawing, as a cross-check for the CAD intake. It reads text only; it does not trace geometry.
- Selftest: `py tools\ai_models\read_labels.py selftest` (a generated plan with BEDROOM, KITCHEN, `3600 x 4200`, `12'-6" x 10'-0"` is read back).

### 5. IfcOpenShell (IFC4 / BIM export)
- What: IfcOpenShell 0.9.0.post1, LGPL-3.0-or-later. Used only as a separate tool in its own venv `A:\AI_MODELS\ifcopenshell\.venv` (275 MB); none of its code is in the repo. It sits beside the existing stdlib writer `engine/architect_engine/ifc_export.py` (which exports the built 3D model); the new tool exports a plan JSON with proper voids and fillings.
- Run: `A:\AI_MODELS\ifcopenshell\.venv\Scripts\python.exe tools\ifc_export.py plan.json out.ifc [--name Residence]`. Input is the engine's `plan.json` (floors[].plan: rooms, doors, windows, passages) or one bare plan. Output: IfcProject > Site > Building > Storey per floor; IfcWall (230 external / 150 internal), IfcOpeningElement voids, IfcDoor, IfcWindow, IfcSlab, one named IfcSpace per room. Not exported: furniture, columns, stairs, shafts.
- Checked on `tmp/ai12_review/project_061549/plans/options/A/plan.json`: 15 walls, 7 doors, 9 windows, 12 named spaces, 21 openings; geometry builds for every element in IfcOpenShell. Not opened in a third-party viewer (Revit, BlenderBIM) here. A door that overran a wall end by 150 mm in that generated plan is pulled back onto the wall.
- Selftest: `A:\AI_MODELS\ifcopenshell\.venv\Scripts\python.exe tools\ifc_export.py selftest` (two-floor plan: export, re-open, count walls, doors, windows, slabs, spaces, voids, fills).

**Bedroom 39 re-mask (2026-11-19, `photo_match_bed39/layout_moge/rescore_gdino.py`, tables in `layout_moge/rescore/`).** Geometry score by `score.py` (29 parts, no light zones): before 7.90, after re-masking 7.92 (the mirror wall's SAM mask unioned with Grounding DINO's "mirror reflection": IoU 0.65 -> 0.68). Grounding DINO's "white sheet" is the existing coverlet region (IoU 0.90 with the old coverlet mask, 2,093 extra px; other phrases found the mattress cover, also an existing mask), so it adds no new part; scored as a 30th part it only double-counts the weak coverlet (7.76). The "mirror reflection" of the bronze strip was not unioned: its box reaches x = 981 (the LED wash). Still FAIL. No light score was measured on a real render, because the fit was not rendered through Blender or V-Ray; the proxy fit (`photo_match_bed39/inverse_light/`) reaches zone errors of 9, 5, -4, -8 (of 255) on the proxy itself only.

## Seven more tools (2026-11-19, owner-approved): camera, room parse, intrinsics, normals, inpaint, detail pass, Hunyuan3D
Each licence was read on the model card / LICENSE before download. All are optional: when a tool is missing the caller keeps its current behaviour. Folders, licence quotes, source URLs, sha256 and sizes: `A:\AI_MODELS\<tool>\manifest.json` (regenerate with `A:\AI_MODELS\mk_manifest_new7.py`). Everything lives on A: (HF / torch / pip caches inside each folder). The scripts in `tools/ai_models` run with the existing `ai_models` venv (`A:\SKETCHUP\ArchitectAI Models\ai_models\.venv`, nothing installed into it) unless the section names another venv. Each has a `selftest`.

### 1. GeoCalib (focal, gravity, roll from one photo)
- What: cvg/GeoCalib, code Apache-2.0, weights CC-BY-4.0 (commercial use with attribution: cvg/GeoCalib, Veicht et al., ECCV 2024). 116 MB (`geocalib-pinhole.tar`). Own venv `A:\AI_MODELS\geocalib\.venv`.
- Run: `py tools\photo_match\geocalib_camera.py photo.png` prints `{"f","cx","horizon","roll_deg","pitch_deg","vfov_deg","yaw_deg":null}`, the same f / cx / horizon names as `level_camera.py`. `estimate(path)` returns None when missing. Selftest: `py tools\photo_match\geocalib_camera.py --selftest`.
- When: a second opinion on f and roll for any photo; a first guess when `level_camera.py` finds no two vanishing points. It assumes the principal point is at the picture centre, so a lens-shifted render (bedroom 39) is read as a pitched camera: do NOT prefer it over `level_camera.py` for such shots.
- Bedroom 39 (content_crop.png, 1080 x 1349): GeoCalib f 1244.7, horizon row 681.6, roll 0.13 deg; measured f 861-862, horizon 794-795, roll 0. Difference: focal +383 px (+44 %), horizon 112 px higher (it sits 7 px under the picture centre row 674.5: the 120 px lens shift is invisible to it). Roll agrees (0.13 vs 0.18 deg).

### 2. Room parse (OneFormer ADE20K Swin-L: wall / floor / ceiling / window / curtain / bed / lamp ... masks)
- What: shi-labs/oneformer_ade20k_swin_large, MIT, transformers-native, no `trust_remote_code`. 0.84 GB at `A:\AI_MODELS\room_parse\hf`. (Mask2Former-ADE was not used: its card licence is "other".) ADE20K itself is research-oriented data; the card licenses the weights MIT.
- Run: `"A:\SKETCHUP\ArchitectAI Models\ai_models\.venv\Scripts\python.exe" tools\ai_models\room_parse.py photo.png --out-dir DIR` writes `DIR\masks\<group>.png` (wall floor ceiling window curtain door bed lamp light cabinet sofa chair table art mirror rug plant shelf pillow), `labels.png`, `room_parse.json`. About 5 s on bedroom 39. Selftest: `... room_parse.py selftest`.
- When: Room Maker automatic zone reading (`room_parse.json` areas and masks); the masks are also valid `zones[].mask` files for `inverse_light.py` and the `--zones` input of intrinsics.

### 3. Intrinsics (Marigold IID Appearance v1-1: albedo, roughness, metallic)
- What: prs-eth/marigold-iid-appearance-v1-1 through diffusers `MarigoldIntrinsicsPipeline`. Licence CreativeML Open RAIL++-M (commercial use allowed, with use restrictions that must pass on to users; not gated). 2.7 GB fp16 at `A:\AI_MODELS\intrinsics\hf`.
- Run: `... intrinsics.py photo.png --out-dir DIR [--zones DIR_OF_MASKS]` writes `albedo.png` (sRGB), `roughness.png`, `metallic.png`, `intrinsics.json` with `zone_albedo_linear` per mask. About 15 s. Selftest: `... intrinsics.py selftest`.
- When: FurniMaker textures and Room Maker finishes (albedo is the colour with the light taken out; roughness and metallic seed the material). Hook in `inverse_light.py`: a spec material may carry `"albedo": [r,g,b]` (linear 0-1, from `zone_albedo_linear`); the fit then pins the base colour (weight `fit.albedo_weight`, default 10 x the prior) so light strength cannot trade against colour. Absent: unchanged behaviour. Marigold works at 768 px; use its maps for colour and roughness levels, not for fine texture.

### 4. Normals (Lotus-G normal v1-1)
- What: jingheya/lotus-normal-g-v1-1, Apache-2.0 on the card (SD2-base lineage is OpenRAIL++). StableNormal was not used (needs torch.hub and extra repos); Lotus is plain diffusers, one deterministic step, no remote code, the Lotus repo is not imported. 3.5 GB at `A:\AI_MODELS\normals\hf`.
- Run: `... normals.py photo.png --out-dir DIR [--max-edge 1024]` writes `normal.png` (camera space, y up: floor green, ceiling purple on bedroom 39), `normal_dx.png` (y flipped), `normals.json`. About 17 s. Selftest: `... normals.py selftest`.
- When: panelling and fabric relief for the renderers. A flat panel or cloth seen square-on can use it as a tangent-space map; a wall seen at an angle needs the camera-space map converted first.

### 5. Inpaint (LaMa big-lama)
- What: advimman/lama, Apache-2.0, official weights `smartywu/big-lama` (the repo the LaMa README links). 0.36 GB at `A:\AI_MODELS\inpaint`, own venv `.venv` (torch 2.6 cu124, kornia, omegaconf, pytorch-lightning), code in `src`.
- Run: `A:\AI_MODELS\inpaint\.venv\Scripts\python.exe tools\ai_models\inpaint.py photo.png mask.png --out out.png [--dilate 15]`; white mask = remove; pixels outside the dilated mask are returned unchanged. `inpaint_or_none()` for callers. Selftest: `... inpaint.py selftest` (hole error 1.3/255 on a gradient wall, outside identical).
- When: read the wall or floor hidden behind a bed or lamp (then feed the result to room_parse). FurniMaker: `furnimaker_mesh.py photo out --size W D H --occluder occluder_mask.png` paints out whatever crosses the piece before the cut-out (mask has the photo size). No mask or no tool: exactly the old path.

### 6. Detail upscale (SDXL + xinsir/controlnet-tile-sdxl-1.0)
- What: ControlNet tile, Apache-2.0, 2.5 GB at `A:\AI_MODELS\detail_upscale\controlnet-tile-sdxl-1.0`, on the existing SDXL base. Optional, run AFTER the Real-ESRGAN x4.
- Run: `... detail_upscale.py in.png out.png [--strength 0.28] [--crop x,y,w,h] [--compare cmp.png]`. Denoise 0.2-0.35 (the tool refuses outside 0.05-0.4), the tile is its own ControlNet condition, the prompt names no object, and a low-frequency lock keeps the input colours and shapes (only detail above about 6 px comes from the model). Tiles overlap and are feather-blended. `detail_upscale_or_none()` for callers. Selftest: `... detail_upscale.py selftest`.
- Measured on bedroom 39 `final_vray.png`, crop 700,1500,1024,1024: low-frequency difference 0.5/255 (colours and geometry kept, no new objects), 40 s per 1024 tile. It cleans render grain and keeps fabric structure but is slightly smoother, not sharper (detail gain 0.87). Decide per render whether the cleaner look is wanted; for more crispness raise `--strength` to 0.35 and re-check. Crop and compare: `A:\AI_MODELS\detail_upscale\out_bed39\crop_compare.png` (left input, right output).

### 7. Hunyuan3D-2.1 (FurniMaker backend alternative, shape only, licence gate)
- Licence read (Tencent Hunyuan 3D 2.1 Community Licence): India is inside the Territory (world except the EU, UK and South Korea); above 1 million monthly active users a licence from Tencent is needed; the Acceptable Use Policy applies; the output must not be used outside the Territory (so not for EU / UK / South Korea users); the output must not be used to improve another AI model. Some code headers still say "NON-COMMERCIAL", but the LICENSE files in the repo and on the model card are the Community Licence. Using the weights means agreeing to it, so `tools/ai_models/hunyuan3d_run.py` refuses to run until the owner passes `--accept-licence`.
- Shape only: the PBR texture stage needs MSVC and nvcc to build `custom_rasterizer`; neither is on this PC. Colour comes from the photo as on the TripoSR route.
- Run (after the owner accepts): `A:\AI_MODELS\hunyuan3d\.venv\Scripts\python.exe tools\ai_models\hunyuan3d_run.py --in in.png --mask mask.png --out-dir DIR --accept-licence`, then `silhouette_iou.py DIR\piece.glb mask.png` (any venv with trimesh and cv2). Reference TRELLIS.2 run on the same input (FurniMaker job 20261117-052241-358: an armchair with a side table in front, so the mask is poor): 81.5 s load + 45.9 s generate + 38.1 s bake, peak 2709 MB (low-VRAM 512 pipeline), silhouette IoU 0.46. Hunyuan numbers: not measured (owner licence acceptance pending).

## Cloth sim for duvet and throw (2026-11-19)
- `tools/bed_cloth_sim.py` drops the duvet and throw in windowless Blender (`--factory-startup`, or the V-Ray add-on crashes a headless start). It steps frame by frame, with a floor collider and high friction.
- `tools/bed_cloth_bake.py` decimates each sheet to about 15k triangles (Open3D). It writes `engine/architect_engine/assets/bed_cloth/{duvet,throw}.npz`.
- `platform_bed` uses those assets when they exist. `ARCHITECT_AI_NO_CLOTH=1` forces the parametric cloth.
- Bedroom 39 result: coverlet IoU went from 0.61 to 0.64, runner 0.76 to 0.78, mattress 0.78 to 0.80. A free physical drop does not give the photo's diagonal fold. To reach 0.86, pin the cloth to the photo's fold lines first, then simulate.
- Light-stat trap: the old `stats39.py` cropped the photo 157 px too high because it included the black band. Always compare against `content_crop.png`, as `v2/stats2.py` does.
- Mirror in Cycles: a proof room with no wall behind the camera reflects the sky. Close the room with all 4 walls.
## Bedroom 39 round 3 (2026-11-19): traps that cost the most score
- **Never build the "Mirror reflection" copy for a V-Ray / Cycles model** (`make_ops2.py out.json noreflect`). The copy is a mirrored duplicate of the wardrobe and feature wall for SketchUp's alpha-glass look. It lands INSIDE the room (it is mirrored across the mirror plane while the wardrobe sits beyond the mirror's end), so it stood in front of the swirl panel and turned it into a dark column in the SketchUp view and in every V-Ray render (swirl dL -28). The id-raster proof tool leaves it out, so IoU never showed it. A probe (`model.raytest` from the camera through a pixel, printing the hit chain) found it in one run. When a render disagrees with the raster, raytest a few pixels in SketchUp before touching lights.
- Keep the plaster box behind a mirror 25 mm behind the glass plane (coplanar faces can win the V-Ray hit).
- The mirror target mask: the SAM mask drops everything reflected (bed, pendants, drapes). `mirror_wall_filled.png` = SAM mask plus convex-hull fill; IoU 0.65 -> 0.92 with the model unchanged. The mask used is named in `evalall.py`.
- `bedroom39_iso.rb` leaves the built model as `bedroom39_iso_tmp.skp` when SketchUp is stopped right after "saved"; copy that file (see `v3/build_model.sh`).
- Fast fitting loop: `v3/fastev.py` renders only bed, bedsides, bench and rug at half scale (about 3 s) and agrees with the full eval to 0.01 IoU. Do not use the 16 s full-scene eval inside a coordinate descent.
- `bedroom_furn.cloth_warp` + `assets/bed_cloth/fit.json`: per-sheet affine (shift, scale, rotate, shear) plus an n x n free-form grid applied to the baked cloth; fitted by coordinate descent on IoU (`v3/optcloth.py`).
- **Result (bedroom 39, round 3): overall 7.22 -> 8.48 (V-Ray), FAIL.** Geometry 7.90 -> 8.57, light 5.62 -> 8.28 (V-Ray zones bed -10, panelling +12, wardrobe +9, ceiling -9, floor -4, swirl +9, pillar +15, frame +1). Cycles light 6.58 (floor +59 unsolved). Weak: head_inner 0.74, frame 0.75, mattress 0.81, pillowL 0.81, bust 0.83, coverlet 0.83. Parametric fits plateau there; the rest needs profile changes (new generator shapes), not more coordinate descent.
- **Fit the generator through the FULL build, not a bed-only render.** The bed is re-placed against the wall from its own bounds, and the bedsides, bust and bench follow it, so a bed-only eval (`fastev.py`) accepted BED changes (fm_y, fm_yb, hb_y0) that made the full proof worse (bench 0.86 -> 0.60). Use `fastev` only for cloth (the bed's placement does not change) and the full pipeline (`optbed6.py`, 15 s per eval) for BED/BUST/RUG.
- Cloth: affine fit then a 4 x 4 free-form grid per sheet, coordinate descent, objective = coverlet + runner + 0.8 mattress + guards. coverlet 0.64 -> 0.83, runner 0.78 -> 0.90, bust_pad 0.77 -> 0.90 (it was the duvet overhang). The grid leaves a frayed edge visible from orbit views; trim the cloth boundary to a smooth curve next.
- V-Ray mirror: isolated, not solved. The override takes effect (a red test colour paints the panels). With a pure mirror (diffuse black, reflect white, no fresnel), the panels render one flat pale value: reflection rays do not see the scene. Ruled out: SketchUp alpha, `option_reflect_on_back`, the Fill light, the environment reflection override, the plaster box behind. A SketchUp raytest through the mirror shows the reflected rays do hit the bed, pendants and lamp, so the geometry is right. Cycles (AI render) mirrors correctly. Next: test a V-Ray GPU/RTX switch or a V-Ray Mtl without the wrapper, in a scene with only the mirror and a coloured box.
- Light fit hooks added to `vray_lights.rb`: `ARCHITECT_AI_LIGHT_FIT` may carry `"soft": {fittings,front,top,up,wash,ambient}` multipliers and `"exposure"` (stops); `ARCHITECT_AI_LIGHT_GROUP=n` renders one soft-light group alone (boost per group built in; 8-bit linear). A per-zone NNLS fit on the group renders did not reach the photo (bed -27, wardrobe +26): zone errors come from materials, not the light mix. What worked: glass opacity (wardrobe interior was lit through clear glass: wardrobe +59 -> +9 with the reflection copy removed and alphas 0.5/0.7), light bed/rug/tray colours, strip gain 0.35, wash 0.15, fittings 0.7, exposure -0.12. Pillow and pillar colour changes have almost no effect in V-Ray (the baked texture dominates the colour): to dim them, edit the texture, not `color`.
- Cycles floor: `lighting.fit_file` with a material override did not change the floor zone; the floor name/texture path in the Blender job was not found in this session.

## Bedroom 39 round 4 (2026-11-19): V-Ray mirror solved, profile params, cloth edges, light levers
- **V-Ray mirror, root cause: `option_use_roughness`.** The exported `BRDFVRayMtl` has `option_use_roughness = true` with a roughness that makes the surface fully diffuse, so `reflect_glossiness` (0.995 in our override) is IGNORED: a "pure mirror" renders as a flat, blurred tint of the environment. Fix in `vray_lights.rb`: the mirror override also sets `option_use_roughness: false`. Found with a scratch scene (one mirror panel in a closed coloured room, `v4/mirtest.rb` + `runmir.sh`, 50 s per run, hidden SketchUp), not the full model: dump the Mtl (`pl.dump`), compare with the default, change one parameter per run. Things that did NOT matter: face orientation (back face + `option_reflect_on_back`), wall face orientation, settings (`SettingsOptions` reflection/refraction, depth, GI engines). The plugin API returns `nil` for a plain colour (`pl[:diffuse]`); read it from `pl.dump`.
- Test hooks in `vray_lights.rb` (env only, no effect when unset): `AAI_MIR=skip`, `AAI_MIR_JSON='{"param": value}'`, `AAI_MIR_DUMP=1`, `AAI_MAT_DUMP=1` (lists every V-Ray Mtl and the class of its diffuse).
- **Material gains for V-Ray** (`fit_materials` in `vray_lights.rb`): fit file `"materials": {"regex": gain | [r,g,b]}`, regex against the material name. A plain diffuse colour is scaled; a textured one is wrapped in a `TexAColorOp` (`mult_a`). This is the lever that moves a zone whose colour comes from a picture (pillar travertine, pillows, ceiling paint). Zone map for bedroom 39 (the `stats2.ZONES` names mislead: "swirl" and "panelling" are pillow / headboard areas at the photo's y 640-900, "bed" is rug 44 % + tray 19 %): `v4/zparts.py` lists which parts and materials fill each zone; use it before touching a material.
- **Cycles floor: why the override "did nothing".** `apply_fit_materials` only knew `rgb` / `roughness`; the floor's Base Color is a LINKED plank picture (`plank_floor_pass` grades it x1.6) and the fit file used an unknown key `mult`. `render_studio_blender.py` now supports `"mult": [r,g,b]` (a Mix MULTIPLY node on a linked colour, a scale on a plain one). Floor zone +59 -> +3 with `mult` 0.39. Cycles has no fixed exposure: darkening one big surface (floor) raises every other zone, so refit all zones together (linear interpolation between two runs worked: ceiling mult between 1.0 and (1.3,1.6,1.9) at 0.69).
- **Profile parameters in `bedroom_furn.platform_bed`** (all default to the old shape; fit them with `v4/fit.py` / `v4/es.py` through `fastev`): tray `tz0`, `tr_lean` (walls lean in), plinth `pl_in` / `pl_ib` / `pl_rfd` (corner radius offset); mattress `mxl mxr myf myb` (deltas to its plan), `mrb`, `mzb`, `mt_lean`; headboard `ip_rb ip_er ip_rtr` (right top radius differs from the left) and `hb_rb hb_er`; pillows `p_se` (plan superellipse exponent), `p_ear`, `p_ew`, `p1rot` / `p2rot` (turn in plan). `_pad` got `lean` and `rl` (left-side radii), `_vpad` got `r_top_r`.
- **Never let a fit push the inner pad through the pillows.** With free `ip_y0`, the fit moved the pad's front face in front of the pillows' backs: at the 0.5 scale of `fastev` it was invisible, at the 1.0 scale of the real eval the pad showed through the pillows (about 900 px each, `v4/holes.py`). The generator now clamps the pad's front face to the pillows' rear edge (`pil_back`).
- **Cloth edges:** `cloth_smooth_boundary` (Taubin smoothing of each boundary loop, the 3 rings inside follow) is applied when `fit.json` has `"smooth": n` for a sheet (40: IoU unchanged +-0.003). `cloth_warp` also reads a second, finer grid `g2` (any n x n) next to `g`. A snapping tool that pushed outline vertices along the SAM-mask distance field through the camera Jacobian (`v4/snap.py`) DIVERGED (coverlet 0.83 -> 0.71 in 4 steps): the visible outline is mostly set by occluders, so vertex moves there are noise. Coordinate descent on g2 nodes (`v4/cdgrid.py`) gained only +0.01 coverlet per hour.
- **Search tools:** `v4/es.py` is a parallel random-subset (1+lambda)-ES (16 workers on 20 cores, ~50 s per generation of 32 candidates); it beats sequential coordinate descent once parameters are correlated (the inner pad's right edge and its right corner radius must move together: a 2-D scan found +0.04 that one-at-a-time steps never reached). Both need `SC=1.0` checks against the real eval before use.

### Round 4 close (2026-11-20): measured result and what worked
- **Score (score.py, same SAM masks):** V-Ray overall 9.04 (geometry 8.83, light 9.53), Cycles 9.07 (geometry 8.83, light 9.62); round 3 was 8.48 / 7.97. Verdict still FAIL: parts under IoU 0.855 (rounded 0.85): frame 0.84, head_inner 0.85, coverlet 0.85, pillowL 0.85, black_glass 0.85.
- **head_outer regression root cause:** the back pad (`Headboard back pad`) started at z 36 and showed through the U-shaped gap of the bedside lamp (a blob 975-1050 x 890-945 px, +217 px bbox bottom). New param `hb_z0` (default 36; baked 650) lifts its lower edge behind the inner pad: head_outer 0.80 -> 0.91, no other part moved. Found with `v4/viz.py` + `v4/dbg.py` (names at a pixel) and a 5-value scan (`v4/scan1.py`). Rule: when a bbox edge is hundreds of px off, look at which part owns that pixel before fitting.
- **fastev at SC 0.5 overstates IoU by 0.01-0.02 (frame, mattress).** Run the last ES stage at `SC=1.0` (about 2.5 min per generation); `es.py` takes `CLOTH=file` for the cloth state.
- **Cloth state:** fit the cloth with frame and mattress weighted too (`v4/cloth_es2.py`): coverlet-only weights lifted coverlet to 0.858 but cost frame -0.006 and mattress -0.02.
- **Duvet skirt (tried, dropped):** a closed shell hanging over the mattress's right side raised mattress 0.837 -> 0.906 but cut coverlet 0.858 -> 0.78 (0.75 if classed as coverlet); the SAM labels there do not match it. The frayed notches in the frame mask at the right end are fray of the photo's duvet, not fixable by a band.
- **Bust:** fit at SC 1.0 (`v4/optbust4.py`, finer steps) 0.852 -> 0.86.
- **Light:** V-Ray zones all within +-6; Cycles within +-4 (floor +59 -> +4) with `fit_ai_final.json` (`mult` on the floor/ceiling/rug) and `fit_vray_final.json`. V-Ray mirror verified in the full render (the left mirror shows the bed, pendants and lamp).
- Waiting in agent runs: foreground commands are moved to the background after 180 s; use `python -c "import time;time.sleep(170)"` for short waits, `run_in_background` for fits/renders.

## Colour and texture terms (round 5, 2026-11-21)
The IoU and light-zone score only check outlines and zone lightness, so wrong fabric colours passed (owner: "colours, especially pillows and bedsheets, are wrong"). `score.py` now takes two optional dicts:
- `"colors": {part: dE2000}` from `py tools/photo_match/colour.py render.png [--json out.json]`: mean CIELAB inside each part's eroded SAM mask, photo vs render at the photo camera. Colour score = clamp(10 - dE/2) (dE 2 -> 9, 20 -> 0). Overall = 0.6 geometry + 0.2 light + 0.2 colour (0.8 / 0.2 with no zones).
- `"texture": {part: sim 0..1}` from `py tools/photo_match/texture.py render.png`: luminance high-pass (sigma 2.5 px) contrast ratio and fold-direction histogram inside the same mask. Texture score = clamp(10 * (sim - 0.5) / 0.4). With texture too the weights are geometry 0.5, light 0.2, colour 0.15, texture 0.15 (0.6 / 0.2 / 0.2 with texture but no colour). The weight of texture is a judgement call: it is the least reliable of the three (one render sample, no true reference of the same cloth), so it carries less than colour.
- Any colour or texture part score below 8 fails the room and is listed in `fix_first` as `colour:<part>` / `texture:<part>`. Without `colors` and `texture` the old formulas are unchanged (tests in `test_photo_match.py`).
- Fabric colour is set in the model, not in the renderer: `engine/architect_engine/assets/bed_cloth/colour_fit.json` holds each finish's tint (the library scan stays the weave); `tools/photo_match/lift_maps.py` writes `lift_<finish>.jpg` (the scan raised with 1-(1-x)^p so a pale duvet's tint does not clip at 255). Iterate: render both, `colour.py`, adjust the tints in `colour_fit.json` by photo/render in linear light, rebuild.

## Round 6 (2026-11-21): teal fix and bed-cloth geometry
- **Teal Cycles headboard / left pillow / bust block, root cause:** not `tint_normalise` or the lift maps (the lift maps are neutral grey, equal gain per channel; a render with `fit_ai_neutral.json` has no teal). The Cycles run used the stale `v4/fit_ai_r11.json`, whose per-channel `mult` for `vel` [0.807, 2.079, 2.179] and `pilL` [1.242, 1.868, 2.0] was fitted in round 11 against an older albedo (colour_fit velvet_greige then [73,38,20]); on today's [86,69,56] velvet it gives about (69,143,122). `render_studio_blender.apply_fit_materials` now keeps only the grey part (geometric mean) of any `mult` whose channel spread exceeds 2.5, so a stale fit can no longer shift hue. Cycles fits start from `fit_ai_neutral.json`.
- **Pillows:** `bedroom_furn._plump_pillow` replaces the wedge height field (`BED['pil_old']=1` brings it back). A closed slab in the pillow's tilted frame: thickness H*sqrt(1-a^4)*sqrt(1-b^4) (flat plump face, elliptic rim), drooping upper corners, 40 mm matelasse diamonds, crossed-wave rumples. Params `p_th`, `p_sag`, `p_rum`; footprint still `pd/ph/p1x/p1w/p2x/p2w/py` and `p?rot`.
- **Bolster:** `_ruched_radial` now gathers well into the body (0.17 r pleats, 16 per turn, 72 x 48 samples) with soft body creases.
- **Duvet / throw:** `_cloth_detail` adds height-only crinkle (duvet, `BED['crinkle']` mm) and soft parallel folds (throw, `BED['tfold']`) on the baked sim, so the fitted silhouette and IoU hold. A fresh Blender re-sim (`tools/bed_cloth_sim.py`) invalidates `fit.json` and was not done.
- **Bench ball:** `vray_lights.rb` turns the "Polished Bronze" V-Ray material into a dark smoked chrome metal (it rendered as a brown matte ball).
- Run all of it: `v6/chain6.sh TAG [vr|ai|both]` (build + V-Ray + Cycles, absolute paths), then `v5/final5.py VR AI OUT cands.json`, `v5/crops.py VR AI OUT/crops`.
- **Textures missing (owner), root cause:** the lift maps (`lift_<finish>.jpg`, what SketchUp, V-Ray and Cycles use as the diffuse picture) kept only ~2 % relative contrast for every `cotton_jersey` finish (velvets, bolster, mattress, throw, tray), so those fabrics rendered as flat colour. Jacquard / rug maps carry 21-25 % and do reach the render (scene/AI_*.jpg checked in the exported OBJ). `tools/photo_match/lift_maps.py` now has `FINISH_CONTRAST` (bolster 6, throw 9, mattress 5, tray 5, velvet 2, boucle 2.4, bench 2.4) and higher set contrasts (rug 3.2, cotton_jersey 3.5); regenerate with `py tools/photo_match/lift_maps.py`. Measure with `texture.py`.
- **Pillow IoU trade-off:** the plump pillow trades silhouette IoU (pillowL/R about 0.77-0.80, head_inner 0.80) for form; the old wedge had 0.846 but read as a flat slab. A 15-parameter coordinate search (`v6/psearch.py`) plateaus there; `BED['pil_old']=1` restores the wedge.
- **Cycles colour fit:** `v6/fitai.py` (fast 375x552 Blender loop on an exported scene) and `v6/fitstep.py` (one step from a full-render colour.py json). A fit is only valid for the albedo (colour_fit.json) it was measured against; refit after every tint or lift-map change.

## Round 7 (2026-11-21): bed cloth relief, fabric scans, rug
- **Duvet** reads as cotton, not fur: `TINT['duvet_white']` = `fabric_grey` (rough_linen scan, lift contrast 3.2); `_cloth_detail` adds ridged creases (34-120 mm waves) and billows (`BED['crinkle']`, `billow`), `BED['duvet_th']` 30 mm loft. The baked sim and fit.json are unchanged (silhouette/IoU hold); a Blender re-sim was not done.
- **Throw / velvets** use the velour_velvet scan (`fabric_green` base). Runner folds: `tfold` 19 mm at `tfold_wl` 84 mm pitch; 30 mm at 62 mm made scallops, do not go there. V-Ray velvet sheen in `vray_lights.rb` (reflect 0.085, glossiness 0.42); Cycles already had Sheen Weight.
- **Rug**: tile 480 mm (`BED_RUG_TILE`, textures.json `poly_wool_fine`; 135 mm grain was sub-pixel = felt), 104 straight rows instead of 44 wavy ribs. Photo also has a dark olive edge band and wavy corner border: not built.
- **Plinth** `pl_h` 46, `bz0/bz1` 28-52 (IoU neutral). Pillow `p_th` 70, `p_sag` 30 (+0.01-0.02 IoU). Smaller pillows or bolster cost 0.05-0.2 IoU: the fitted footprints stay.
- **Cycles colour fit** after any texture change: `v7/fitstep.py` needs a base with `_m`; `fit_ai_neutral.json` has none, so reset `_m` and `mult` of a fit_ai_r*.json to 1.0 first, then step twice (frame dE 8.4 -> 4.8).
- Method files: `v7/chain7.sh TAG`, `v7/finish.py`, `v7/orbit7.sh`. Run unittest from `engine` as `python -m unittest tests.test_x` (test_house needs `-s tests -p test_house.py`).
