# AI Studio test report (2026-12-03)

Hardware: RTX 3080 Ti Laptop GPU 16 GB (shared with the owner's open SketchUp, AutoCAD and WebView windows), Windows 11.
Python: `A:\SKETCHUP\ArchitectAI Models\ai_models\.venv` (torch 2.6.0+cu124, diffusers 0.43.0).
SketchUp checks ran in a separate SketchUp 2026 on a hidden desktop. The owner's SketchUp windows were not touched.
Nothing was installed into the owner's SketchUp.

## 1. Python unit tests (CPU), `tools/ai_models/test_studio.py`

`python -m unittest test_studio.py`: **13 passed**.

| Test | What it proves |
|---|---|
| ruby lists match python | Ruby PRESET_GROUPS (category and order), MOVES, ASPECTS, MODES and DISCIPLINES equal the Python ones |
| ruby edit lists match python | OPS and EFFECTS agree |
| prompt | unknown presets are refused; photo style is added only when no style is chosen |
| warp moves smoothly | every camera move starts at the picture and moves |
| video never samples outside the picture | every move at amount 1 and 2: all sample coordinates stay inside the frame (no mirrored borders) |
| bad job value is a clear error | a bad job.json choice gives `{ok:false}` with exit 1 (exit 2 is reserved for "GPU busy") |
| edit keeps every unpainted pixel | fill pastes back only inside the mask plus a soft seam under 20 px |
| extend canvas | the original is untouched; the canvas widens or heightens to the frame; the same frame is refused |
| fit_mp keeps proportion | work sizes near 1 MP, multiples of 8 |
| weather moves and is repeatable | rain, snow and fog draw, move, and repeat for a seed |
| bad effect and op are clear errors | `--effects lava` and fill without an init picture fail with exit 1 and a message |
| step guard stops a crawling run | a step slower than the limit raises `Spilled`; step 0 (warm-up) is never judged |
| video command end to end (CPU) | job.json with SketchUp depth, an end picture and all three effects: 24 frames, H.264, status `done` |

Existing check `tools/ai_models/test_ai_render.py` (CPU helpers of the renderer): **passed** after the shared-lock and step-guard change.

## 2. GPU runs (sequential, strict timeouts)

| Run | Result | Time | VRAM peak |
|---|---|---|---|
| concept text, balanced, 2 images 16:9 | ok, looked at (jaali courtyard house) | 121 s incl. load | 10.0 GB |
| concept text, fast, 1 image (job.json, list presets) | ok | 36 s | - |
| concept text, best (40 steps + 2K), watercolour | ok, looked at; SDXL ignored "sawtooth roof" | 330 s (cause of the slowness not isolated) | 10.2 GB |
| concept op image (picture redrawn, lines held), first build | **spilled** past 16 GB at 115-175 s a step; the step guard stopped it at 92 s a step | - | - |
| concept op image, after the fix (one pipeline loaded directly) | ok, looked at: layout kept; dusk relight weak at strength 0.6 | 47 s | 8.1 GB |
| concept op fill (pool → lawn) | ok; 0 changed pixels farther than 20 px from the mask | 42 s | 5.5 GB |
| concept op extend 16:9 → 21:9 | ok, 1792×768 | 41 s | 5.5 GB |
| concept op remove (LaMa) | ok; changes only within 30 px of the paint (LaMa dilates 15 px) | 24 s | - |
| video push-in 5 s from a picture (Depth Anything) | ok, H.264 1344×768, 120 frames, progressive motion | 57 s | small |
| video orbit 6 s with end picture | ok, cross-fade | 154 s | small |
| video with SketchUp depth (job.json), pan 3 s | ok, no GPU lock taken | 4.3 s | 0 |
| video pull-out amount 2 | ok, crop 1.25, no mirrored edges (looked at the last frame) | - | 0 |
| video rain + fog, snow (after a bug fix: the weather depth lost its axis) | ok, looked at frames | 16.5 s / 11.3 s | 0 |
| ai_render after the shared lock + step guard | see §5 | | |

## 3. SketchUp load check (hidden SketchUp, every file main.rb loads, every other .rb parsed)

`tools/build_rbz.py check_load`: **0 failures** (one run caught a FurniMaker syntax error from an escaping mistake; fixed and re-run clean).

## 4. Ruby runtime check (hidden SketchUp), `tools/studio_runtime_check.py`

Jobs, presets and outputs go to a temp folder (constants redirected). The owner's `ai_jobs.json`, presets and Renders folders are not touched.

| Check | Result |
|---|---|
| catalog has the AI Studio actions | PASS |
| command check refuses a picture path the AI wrote, allows style_ref auto | PASS |
| concept refuses an empty brief, a bad op, a fill without a mask, a bad mask (and leaves no empty folder) | PASS |
| video refuses a bad effect, a bad source, a missing picture | PASS |
| window: a bad message still gets an answer | PASS |
| window: open refuses `..` and sibling-folder paths and a non-window action | PASS |
| saved presets: save, list, delete | PASS |
| state reply: groups, tab once, live jobs | PASS |
| chain rules: wait, fail with reason, ready, missing step | PASS |
| job table saved and restored | first run FAIL (a test bug: it read the table after deleting from it); see §5 for the re-run |
| scene batch: 2 scenes queued, scene 2 waits for scene 1's look, camera put back | PASS |
| day to night: 3 chained jobs; cancelling the renders fails the video with the reason | PASS |
| real jobs queued (concept, then a video waiting for it) | PASS |
| **real GPU concept, then the chained video takes its picture and finishes** | **PASS (95 s)** |
| job table file holds the jobs | PASS |

## 5. Window (HTML) checks in headless Edge with a stub bridge

- **Render, Concept, Edit, Video and Model tabs:** they render, and the controls are filled from the state reply (looked at screenshots).
- **Concept:** choosing presets and Generate gives a job card with progress and Cancel.
- **Mask brush:** synthetic pointer strokes export a PNG data URL at the picture's own size, with white only where painted.
  - A first run found a real bug: fast strokes left gaps between dabs.
  - The brush now draws joined round segments; the stroke's mid-point is white.
- **Not checked:** inside SketchUp's own HtmlDialog (CEF), the window was never opened. Thumbnails through `file://`, `window.confirm()` and pointer capture there are unverified.

## 6. Existing regression suites

- `tools/ai_models/test_ai_render.py`: passed after every change to `_common.py` and `ai_render.py`.
- **Engine suite** (`engine`, `python -m unittest discover -s tests`, 78 files):
  - First run: hit my 25-minute cap before its summary line, so no result can be claimed from it.
  - Second run, no cap: **Ran 730 tests in 5,034 s, OK (skipped 4)**.
  - No engine file was changed by this work.

## 7. ai_render.py after the shared lock and step guard (real GPU)

- `ai_render.py --preset golden --variations 1`: ok, RealVisXL + ControlNet union, 69 s, 12.6 GB peak.
- The result passed the geometry gate, and the lock was released.

## Final re-runs (after the three review rounds, on the final code)

| Check | Result |
|---|---|
| `test_studio.py` | 13 passed |
| `test_ai_render.py` | passed |
| SketchUp load check | 0 failures |
| Runtime check in a hidden SketchUp | **19 / 19 PASS**, including:<br>• scene batch with the camera and the owner's live tag put back<br>• `init: view` kept while a path in `init` is refused<br>• restored jobs recomputing what they run<br>• the real GPU concept job with a chained video that finished while the harness only read statuses (165 s; earlier runs 120 s and 130 s) |
| `git diff --check` | clean |
| Package | `dist/architect_ai-1.1.0.rbz`, 1,874,304 bytes, 144 files, built 15:31 from the final code. **Not installed** |

Bugs found by these tests and fixed during the cycle:
- **VRAM:** the `from_pipe` VRAM spill.
- **Video:** the video weather axis crash.
- **FurniMaker:** the FurniMaker hand-off syntax error, caught by the load check.
- **Mask brush:** gaps between dabs, caught by the headless probe.
- **Runtime:**
  - `each_pair` without a block in SketchUp;
  - a pump that stopped while a job was still running;
  - a test that read a table after deleting from it.

## Round 2 (after the first install: upscale, sound, describe this view, day to night per scene)

| Check | Result |
|---|---|
| `test_studio.py` | **18 passed** (new: upscale validation and the 16x limit, `pick_hd` keeps what was asked, sound added with ffprobe showing h264 + aac at the clip length, a bad sound refused before any frame is rendered) |
| Real GPU 8K upscale | 1344×768 → **7680×4389 in 137.7 s** (255 s before the model was loaded once for all passes) |
| SketchUp load check | 0 failures |
| Runtime check in a hidden SketchUp | **22 / 22 PASS**, including describe-this-view with no invented style, sound/upscale validation, and day to night for every scene (3 jobs per scene, view put back, all cancelled cleanly). The real GPU chain finished in 135 s |
| Independent review of the round | 7.5 → **9 / 10** after fixes (best mode no longer cut an 8K request to 2K; sound checked before rendering; unknown rooms not called "interior"; an empty scene list no longer means every scene; ortho/2D cameras restored; ffmpeg limited to local files) |

Bug found by the runtime check and fixed: a `gpu_busy` exit (its JSON line lists every GPU process and is longer than the
600-character log tail that was read) lost its reason, so the busy re-queue never started. The whole log is read now.

## Round 3 (board, seamless material, before/after, in-page confirm, real SketchUp window)

| Check | Result |
|---|---|
| `test_studio.py` | **22 passed** (new: the board limit matches Ruby; the seam measure scores a periodic tile under 1.5 and a ramp over 20; circular padding wraps 2 convs and is roll-equivariant; a board end to end on CPU with wide, tall and 8K pictures: 2 A3 pages at 2480×1754, a PDF, picture pixels in place, white margins, a non-picture refused with exit 1) |
| Board on CPU | an 8K picture plus a 3-picture board in 3.2 s; the pages were looked at |
| Real GPU seamless material (travertine, 2 images) | 70.5 s in all, 12.0 GB peak; load 18.9 s, about 20.6 s an image; seam ratio 1.05 and 0.93 (1.0 = the join is like any other step); a 2×2 tiling was looked at and shows no join |
| SketchUp load check | 0 failures |
| Runtime check in a hidden SketchUp | **31 / 31 PASS** (after the round-6 review fixes; 30 / 30 before), including:<br>• before/after for an edit, a render, a words-only result and an outside path<br>• seamless material added at 600 mm, then undone in one step; non-tile results and bad sizes refused<br>• board from paths, ids and last n: never a video frame, an input pass or a duplicate; it runs at once while a GPU job waits, and holds no GPU slot<br>• a loose face hidden only by a scene's hidden-geometry setting and an object hidden by a scene both come back visible<br>• the real GPU concept with a chained video (70 s)<br>• **the window in SketchUp's own browser (CEF)**: 6 tabs, a `file://` thumbnail loads at 640 px, a synthetic mask stroke exports a 640×400 mask with the stroke painted, the in-page confirm opens with Run disabled and Back closes it<br>• the owner's `Documents\ArchitectAI Renders` gained nothing |
| `git diff --check` | clean |

Bugs found by these checks and fixed: an escaping mistake in `before_of` (6 load failures), an unclosed image in the board test, a harness that never finished when the window probe threw, an 8.3 short path compared as text, and a probe that measured the mask canvas while its tab was hidden.

Not measured: why the earlier best-mode run took 330 s. Concept results now carry load, per-image and per-upscale timings, so the next best-mode run will show it.

## Round 3, last lows fixed (before install)

| Check | Result |
|---|---|
| `test_studio.py` | **22 passed**; the board test now reads the PDF back with an independent reader (PIL `PdfParser`): 2 pages |
| Best mode on the real GPU (1 image, watercolour, 2K) | **91 s** on a free GPU: model load 46 s, generation 24 s, upscale 5 s, no offload, 16 GB free at start. The earlier 330 s was the GPU being shared with other apps, not the code |
| SketchUp load check | 0 failures |
| Runtime check in a hidden SketchUp | **34 / 34 PASS**. New:<br>• board by ids takes every gallery picture of a result (final and the variation that passed the geometry gate, never the one that failed)<br>• a scene batch puts back the axes, a tag folder's visibility and a section plane active inside a group<br>• history reads only the newest date folders it needs (an old folder is skipped even when its files are newest by time) |

Changes: board pages go into the PDF one at a time (no longer all held in memory); window request ids no longer restart when the window reloads; `consent` is no longer offered to the planner at all.

## Installed (2026-12-03, at the owner's request)

- **Backup:** the round-1 copy is in `%LOCALAPPDATA%\ArchitectAI\backups\architect_ai_round1_20261203_230932` (143 files and the `architect_ai.rb` loader). To go back, copy both into the Plugins folder.
- **Install:** `tools/build_rbz.py --install` ran its own SketchUp load check first (every file loads), then replaced only the `architect_ai` folder.
- **Check:** all 144 installed files match `dist/architect_ai-1.1.0.rbz` byte for byte (SHA-256).
- **Not done:** SketchUp was not restarted. The owner's open SketchUp keeps running the old code until it restarts.

## Round 4: site tools along a run (railings, fences, boundary wall, road)

| Check | Result |
|---|---|
| SketchUp load check | 0 failures |
| Runtime check in a hidden SketchUp | **41 / 41 PASS** (after the review rewrite). New:<br>• picket fence round a 10 m square: 20 posts (none more than 2.4 m apart), every gap 60 mm or less, 1,250 mm overall, removed by one Undo<br>• balustrade (gaps 100 mm or less), glass railing (7 panels on 10 m), boundary wall (5 piers, 3.46 m³ net of the piers) build with their quantities<br>• road along an L, 2 × 50 m: 700 m² carriageway, 300 m² footpath, 200 m kerb, 10.3 m overall<br>• refused, with nothing built: a corner too tight for the road (the message says to draw it as an arc), a 300 mm fence, an unknown argument<br>• selected edges become one ordered run even when picked out of order; a selected loop is closed by itself; a branch is refused<br>• a sloped, turning road from edges inside an open, moved and rotated group lands on those edges (measured in the group's own coordinates)<br>• both tools appear in the Agent's catalog as steps that change the model (so they are confirmed first) |
| Geometry test without SketchUp (`ruby tools/test_site_geometry.rb`) | **35 / 35 PASS**: sections level across and plumb on a sloped L and a sloped loop; every part winds outward; the 10 m / 6 m L takes a 10.3 m road, a 4 m arc and a 3 m L are refused; 5 posts on a 13-point arc; 6 dashes on a 47 m arc, on the curve; glass under the rail on a 10 % slope; 164 balusters on a closed 5 m square (no double); 11 piers round 24- and 18-sided circles; a post at an 18 degree kink; a 40 km run refused in under 1 s with nothing built; 2-point loop and vertical edge refused |
| Pictures | every style and the road captured in the hidden SketchUp and looked at: piers and coping, pickets on one face of the rails, glass between posts under a top rail, kerbs and footpaths with a mitred corner |

Not covered: gates, junctions between roads, stepped fences on steep slopes; the engine's own test suite (`Procedural: Run engine tests`) was not run, only its tool count was updated.

## Installed round 4 (2026-12-04, at the owner's request)

- **Backup:** the previous install is in `%LOCALAPPDATA%\ArchitectAI\backups\architect_ai_round3_20261204_012210` (the `architect_ai` folder and the `architect_ai.rb` loader). To go back, copy both into the Plugins folder.
- **Install:** `tools/build_rbz.py --install` ran its SketchUp load check first (every file loads), then replaced the `architect_ai` folder.
- **Check:** all 145 installed files match `dist/architect_ai-1.1.0.rbz` byte for byte (SHA-256).
- **Not done:** SketchUp was not restarted. An open SketchUp keeps running the old code until it restarts.

## Round 5: construction detail on the site tools (2026-12-04, not installed)

| Check | Result |
|---|---|
| Plain-Ruby geometry test (`tools/test_site_geometry.rb`) | **53 / 53 PASS** (was 35). New: 2.5 % road camber (crown 87.5 mm on 7 m), battered kerbs, footpaths falling 1 in 40 to the kerb, edge lines and dashes sitting on the cambered top; balusters starting inside the bottom rail and ending inside the handrail on a 10 % slope; newels stopping at the handrail underside; pointed pickets and post caps; glass round r 1000 / 1500 arcs (6 edges) all glass; a 99 mm slot gets a steel filler plate; a 12-edge r 1000 glass arc warns; wall footing 1.8 m³ and foundation wall 0.59 m³ on 10 m; a U with 500 mm legs still builds (300 mm footing, piers on 600 x 600 pads); a wall run under 700 mm is refused |
| Runtime check in a hidden SketchUp | **41 / 41 PASS**. Changed checks: each fence style has exactly its parts (balustrade: newels, bottom rail, balusters, handrail; glass: posts, glass, clamps, top rail; wall: footing, foundation wall, wall, piers, pier caps, coping; picket: posts, post caps, rails, pickets), and SketchUp reports every part group manifold with positive volume; 28 clamps on the 10 m glass railing; road has edge lines (200 m on the L) and an 87.5 mm crown |
| Pictures | looked at in the hidden SketchUp: newels and bottom rail, clamps on the glass, pointed pickets and capped posts, pier caps and footing, cambered road with edge lines. The footing shows in the picture because the test model has no ground |

New fact keys (old keys keep their meaning): `newels`, `gap_under_bottom_rail_mm`, `clamps`, `filler_plates`, `warning`, `footing_m3`, `footing_width_mm`, `foundation_wall_m3`, `pier_m3`, `edge_line_m`, `camber_crown_mm`, `footpath_fall`. The balustrade's `balusters` now excludes the newels.

All dimensions (camber, kerb batter, footing, clamp positions, the 150 mm minimum pane) are defaults, not checked against NBC India, IRC or the project's MASTER_DIMENSIONS.

**Install state:** SketchUp still has round 4 installed. `dist/architect_ai-1.1.0.rbz` was rebuilt by the runtime check and now holds round 5, so it no longer matches the installed files.

Not covered: gates, junctions between roads, stepped fences on steep slopes, curved glass.

## Round 6: gates on the site fences (2026-12-04, not installed)

| Check | Result |
|---|---|
| Plain-Ruby geometry test | **76 / 76 PASS**. New: a 1.2 m gate in each of the four styles (frame 10 mm off each post face, nothing of the fence inside the opening but the post caps over it, every separate solid outward); a 3.6 m two-leaf gate in a walled loop (17 piers, leaves 10 mm apart); a gate across the start of a closed loop; each leaf level 50 mm over its higher end on a 10 % slope; picket gate tops level with the fence's; a guard-railing gate leaving over 100 mm under it warns; glass gate has no rail through the pane; two-leaf gates get a drop bolt; refused: a gate across a corner, too near an end, under 600 mm |
| Runtime check in a hidden SketchUp | **42 / 42 PASS**. New: a picket fence with a 3 m two-leaf gate. The gate's stiles, rails, infill and hardware are closed solids, the opening is clear, and one Undo removes it all. Picture looked at: two leaves, hinges on the gate posts, latch at the meeting stiles |

New `proc_fence` arguments: `gate_at` (the gate's centre, measured in plan along the run from its first point; 0 = none) and `gate_width` (600 to 5000 mm). New facts: `gate_clear_mm`, `gate_leaves`, `gate_at_m`, `gate_centre_mm`, `run_start_mm`, `gate_ground_gap_mm`, `gate_note`. The menu asks for both.

Independent review: 8.5/10. All eight findings were then fixed: a slope warning, the gate's coordinates reported, stronger tests, no rail through glass, picket tops level, a drop bolt, both warnings kept, the length note. They have not been re-reviewed.

## Round 7: drawings of ANY model (2026-12-04, not installed)

New `extension/architect_ai/model_drawings.rb`. It draws the four exterior elevations, sections and plans of any SketchUp model or of the selection, not only houses built by ARCHITECT AI:
- **Sections** along a selected edge, along `line_mm`, or looking N/E/S/W at `at_mm`.
- **Plans** 1200 mm above each floor level found.
- **The full set** comes from one reading of the model.

Each drawing gets level marks (relative to the ground level), overall dimensions and a title block. It is written as SVG and DXF (PDF optional), plus a SketchUp scene with a live section plane. The user's section display, selected scene and camera are put back afterwards.

Where to find it:
- Menu: ARCHITECT AI > Drawings of the model.
- Panel: Room drawings > Any model.
- Agent tools: `model_drawing_set`, `model_elevations`, `model_section`, `model_plan`.

| Check | Result |
|---|---|
| Plain-Ruby logic test `tools/test_model_drawings.rb` | **21 / 21 PASS**. Covers floor levels (screed, soffits, a reversed floor, a bed or counter, wall tops under a pitched roof, a 50 x 50 m site plane, a false ceiling), the choice of ground, section and elevation directions, and refused inputs |
| Runtime check in a hidden SketchUp | **46 / 46 PASS**. Covers: the full set of a two-storey block (8 drawings in 0.1 s, levels +0 / +3200 / +6250, bounds, files, scenes); the user's rendering options are unchanged; only the 4 section planes are added; a diagonal section; refusals; a selected table is drawn from its feet |
| Drawings inspected (rasterised SVG) | elevation, section and plan look right. While testing, hidden edges were found showing through the near walls; this also affected the existing room drawings. Fixed: `svg_shapes` no longer merges overlapping same-colour faces into one path |

Also fixed in `drawings_ai.rb`: faces on hidden tags, and inside hidden tag folders, are no longer drawn.

Independent review: 6.5/10, then 8/10 after the fixes. The three items it then raised (a site plane hiding floors, a false ceiling read as a level, the face limit checked too late) were fixed and tested; this was not re-reviewed.

Still open:
- The DXF keeps hidden lines.
- Soft or curved meshes are drawn as triangles.
- Cut fills can fail on loose or non-manifold geometry.
- The model's north angle is ignored.
- The scene of a selection shows the whole model.

## Round 8: cleaner drawings of any model (2026-12-04, not installed)

Changes in `drawings_ai.rb` and `model_drawings.rb`:
- **DXF without hidden lines.** Each face edge is clipped against the faces painted after it. An edge shared by two faces is written once, as the union of what they show. Mesh diagonals inside one surface are dropped.
- **Curved surfaces drawn clean.** Facets joined by soft or smooth edges (a column, a vault, terrain) are drawn as patches. A patch spans up to 45 degrees and holds at most 64 facets. Sections still cut every facet, so a column cuts as its circle, not as a chord. A patch that faces both towards and away from the view is drawn facet by facet.
- **North angle.** Elevations and sections are named by the true compass, from the model's `NorthAngle` or a `north_angle` argument (for example "NORTH-WEST (330 DEGREES) ELEVATION"). The plan's north arrow turns to match.
- **Cuts through loose geometry.** Cut outlines close across gaps up to 0.5 mm. A cut that never closes, such as a wall that is a single face, is drawn as a heavy cut line instead of vanishing.

| Check | Result |
|---|---|
| `tools/test_hidden_lines.rb` | **10 / 10 PASS** |
| `tools/test_soft_mesh.rb` (new) | **13 / 13 PASS**. Covers a 24-facet column as a few patches, hard edges kept, one-sided soft edges, colour and object boundaries, the terrain patch cap, cut gaps and open cuts |
| `tools/test_model_drawings.rb` | **25 / 25 PASS**, including north angles 0, 30, 45 and 90 |
| Runtime check in a hidden SketchUp (final code) | **47 / 47 PASS**. New: a round column with soft edges as patches and cut; an elevation titled by the north angle |

Independent code review: **6/10**. Fixed after the review, then retested (not re-reviewed):
- patch culling at the silhouette;
- patches with no size limit;
- soft-edge keys too heavy for big meshes;
- zero-length cut stubs;
- a hidden back facet removing an outline;
- stacked duplicate DXF lines;
- a bearing label of 360.

Still open:
- The hidden-line pass gets slow on very dense models (it runs on a 64 x 64 grid; the face limit is 250 000).
- A patch edge on a cylinder shows as a line where the 45-degree limit falls.
- The scene of a selection shows the whole model.
- The drawings of this round were not rasterised and inspected by eye.

## Round 9: material hatches and elevation joints, on AutoCAD patterns (2026-12-04, not installed)

- **Cut hatches are AutoCAD's own patterns.** They are read line for line from `acadiso.pat` (AutoCAD 2025). Each material uses its pattern:

  | Material | Pattern |
  |---|---|
  | Brick | ANSI31 |
  | RCC | ANSI31 + AR-CONC |
  | PCC and screed | AR-CONC |
  | Earth | EARTH |
  | Hardcore and soling | GRAVEL |
  | Sand and plaster | AR-SAND |
  | Steel | ANSI32 |
  | Block | ANSI37 |
  | Insulation | INSUL |
  | Tile | NET |

  Timber, plywood, gypsum and stone masonry have no AutoCAD section pattern. They use ARCHITECT AI patterns marked AAI-*. Hatches are sized in paper mm, so they read the same at every scale. They are drawn the same in the SVG and the DXF (layers `*-HATCH`, colour 8). The legend is titled MATERIALS and gives each pattern name.
- **Which hatch.** The words of the material, tag and names decide: what it is made of comes first, then the element. So a "steel beam" gets steel and a "Brick column" gets brick. When nothing is named, a wall gets brick and a slab gets RCC.
- **Elevation joints.** Named brick, block, stone, tile, timber, board and exposed concrete show true-size joints, for example 75 mm brick courses in stretcher bond. They are drawn only when the joints are at least 0.6 mm apart on paper. In the DXF they are on `*-PATTERN` layers, with hidden lines removed.
- **Other changes.**
  - Hatch rows on a sill or lintel line keep the wall either side.
  - Pens for hatches and joints are 0.13 mm.
  - Creases between curved patches now reach the DXF.

| Check | Result |
|---|---|
| `tools/test_hatches.rb` (new) | **26 / 26 PASS** |
| `tools/test_soft_mesh.rb` | **14 / 14 PASS** |
| `tools/test_hidden_lines.rb` | **10 / 10 PASS** |
| `tools/test_model_drawings.rb` | **25 / 25 PASS** |
| Hatch sample sheet, rendered and looked at | all patterns as AutoCAD draws them |
| Runtime check in a hidden SketchUp | see below |

Independent code review (before the AutoCAD rebuild): **6/10**. Fixed and tested; not re-reviewed.

Still open:
- No earth hatch below ground in sections.
- No DPC, plinth, sill or lintel levels.
- No material leader notes (for example "230 THK BRICK WALL IN CM 1:6").
- No grid bubbles and no scale bar.
- Level tags are not yet in the "+3.000 TOS" form.
- The R12 DXF has no HATCH entity: hatches are loose LINEs.
- An unnamed beam or column is not found from its geometry.

## Round 10: every material hatched; section or elevation on a drawn line (2026-12-04, not installed)

- **More AutoCAD patterns** (from `acadiso.pat`):

  | Material | Pattern |
  |---|---|
  | Marble, granite, stone slab | ANSI36 |
  | Aluminium | ANSI38 |
  | Brass, copper, bronze | ANSI33 |
  | Plastic, PVC, acrylic, rubber | ANSI34 |
  | Fire brick | ANSI35 |
  | Fabric, foam, upholstery | ZIGZAG |
  | Carpet | DOTS |
  | Cork | CORK |
  | Grass | GRASS |

- **Cut furniture, panelling, doors and fittings are hatched by their material.** Unnamed furniture is plywood/board. A light tone is used only when nothing names the material.
- **An unnamed column, beam or slab** is RCC when its shape says so.
- **Elevations** show these surfaces at true size on any element that names them: fluted, slats and louvres, panelling, herringbone (AR-HBONE), parquet (AR-PARQ1), shingles (AR-RROOF), and glints on mirror and glass. Joints closer than 0.6 mm on paper are left out.
- **Sections:**
  - earth hatched below the ground line, around what is cut below it;
  - notes with leaders on what is cut (for example "230 THK BRICK MASONRY", "RCC 300 x 450");
  - a scale bar on every sheet;
  - level tags in metres (`±0.000 GL`, `+3.200 FFL`, `+6.250 TOP`).
- **Section / Elevation on a line I draw** (Drawings menu):
  1. Click the start and end of the line on the plan.
  2. Move to the side to look at; arrows show the direction.
  3. Click to draw.

  The drawing covers the whole model, but only as wide as the line and only as high as what lies beyond it. The `model_section` action now takes `kind` (section or elevation) and `limit`. The plans show a mark for each drawn line: a chain line with lettered bubbles and arrows for a section, a solid line for an elevation.

| Check | Result |
|---|---|
| `tools/test_hatches.rb` | **31 / 31 PASS** |
| `tools/test_soft_mesh.rb`, `test_hidden_lines.rb`, `test_model_drawings.rb` | **14 / 14, 10 / 10, 25 / 25 PASS** |
| Runtime check in a hidden SketchUp | **49 / 49 PASS**. New: a room with a brick wall, fluted panelling and a fabric sofa, drawn as a section and as an elevation on a line; the tool's call checked with SketchUp's own Tool API calls stubbed |
| Pattern library and the line drawings, rendered and looked at | as expected |

Not yet checked:
- The line tool with a real mouse in the owner's SketchUp: it is not installed.
- The plan marks were not seen on a rendered plan.

### Round 10 review fixes (review 19: 6/10)

- Hatch thinning is estimated from the area. A dashed pattern thins by the square of the factor, and a second, sparser pass runs if the estimate was low.
- Words are cleaned before they are read (`230mmBrick`, `Concrete_block`). The element's own material and name count before its groups' names. A wall or column is not read as its finish (tile, plaster, marble). `Block A`, `Ground level`, `Bed` and `Deck slab` are no longer misread. New words: raft, foundation, stair, parapet, DPC, ACP, bamboo, cane.
- An unnamed box is guessed as RCC only when it is shaped like a real column (2.4 m or taller), a beam (above 1.5 m) or a slab (2.4 m or more each way).
- An elevation can be drawn from a line outside the model. The letter and the plan mark are kept only once the drawing is made, in one undo step. A menu item clears the marks.
- Line tool: the second point infers from the first, the side resets, and the arrows stay in view on zoom.
- Earth is painted first, and its DXF lines stop at what is cut below ground. The band is at least 6 mm deep on paper.
- A surface with too many joints is left plain. Furniture with no material keeps its light tone.
- Notes go on plain rectangles only, structure first, and none below the drawing. A wall cut along its length is named without a false thickness.
- `.pat` dots take no room along the line.
- Site scales up to 1:10000 are added, so a model hundreds of metres wide still fits the sheet.

| Check | Result |
|---|---|
| `tools/test_hatches.rb` | **43 / 43 PASS** (12 new) |
| `test_soft_mesh`, `test_hidden_lines`, `test_model_drawings` | **14 / 14, 10 / 10, 25 / 25 PASS** |
| Runtime check in a hidden SketchUp (md20) | **49 / 49 PASS**; the DXF files reopen in ezdxf with 0 audit errors |
| Rendered and looked at | plan with an elevation mark (solid line, lettered bubbles, arrows pointing the look); the legend and the scale bar no longer overlap; marks far from the drawing are left off; the materials section (RCC, brick, PCC, earth) |

Not yet checked: the line tool with a real mouse in the owner's SketchUp (not installed).

## Drawing detail + MCP gateway (2026-12-04)

| Check | Result |
|---|---|
| `tools/test_model_drawings.rb` | **41 / 41 PASS** (both review rounds' scenarios: compound wall, face-me tree, Master Bed Room / Bed 2, Ceiling design group, L plinth over site, plinth 450 over site, sill over a back-up slab, roof level, level 1.5, 750 mm selection) |
| `tools/test_model_detail.rb` | **17 / 17 PASS** |
| `engine/tests/test_gateway.py` + `test_mcp_stdio.py` (`-W error::ResourceWarning`) | **13 / 13 PASS** (adds M2: tool list with SketchUp closed, catalogue drift check against the extension code, offline row and child stderr log) (a child that stops reading, a slow call not holding ping, an unhashable reply id, bad replies, child requests, never-initialising child) |
| `gateway --check` on this machine | sketchup off, 74 tools from its catalogue (SketchUp not running, so calls fail); autocad, revit, max, blender off and resolving |
| Runtime check in a hidden SketchUp, before the review fixes (md27) | **50 / 50 PASS** |
| Runtime check after review round 2 (md29: 49/50, the reported `levels` had lost the roof level; fixed with a separate `plan_levels`), then md30 | **50 / 50 PASS** |
| Runtime check in a hidden SketchUp, after review round 1 (md28) | **50 / 50 PASS**; plan (room names, areas, CH, D1/W1 marks, opening schedule) and south elevation (W1 1200 x 1200, sill 900, +3.000 TOP) rendered and looked at |

| Full suites after review round 3 | Python **738 OK** (4 skipped); Ruby hatches 43, hidden lines 10, detail 17, drawings 41, soft mesh 14, site geometry all PASS |
| Runtime check after review round 3 (md31: 49/50, the real GPU chain ran out of graphics memory while the suite ran beside it; md32 alone) | md32 run alone: **50 / 50 PASS** |

Not checked: any live AutoCAD/Revit/Max/Blender child behind the gateway; the gateway under a real MCP client (JARVIS needs `npm install`, which waits for the owner's yes).
