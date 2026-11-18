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
