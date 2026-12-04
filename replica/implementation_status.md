# AI Studio implementation status (2026-12-03)

Evidence for every "tested" item is in [test_report.md](test_report.md). Per-feature dispositions are in [features_suapp_ai.csv](features_suapp_ai.csv).
The build is **not installed**: `dist/architect_ai-1.1.0.rbz` only. The owner's installed ARCHITECT AI is unchanged. Nothing is committed.

## Implemented and tested

| What | Files | Tests |
|---|---|---|
| **AI Studio window:**<br>• six tabs (Render, Concept, Edit, Video, Model, Agent)<br>• saved settings<br>• jobs and results gallery with Open, Folder, Animate, Edit, Variations, Make model<br>• earlier results | `extension/architect_ai/ai_studio.rb`, `ui/ai_studio.html` | load check; runtime check (handler, state, presets, open checks); headless Edge screenshots; mask brush probe |
| **Shared job table:**<br>• one GPU job at a time, oldest ready first<br>• chains (`after`)<br>• cancel cascade<br>• persistence and restore (`ai_jobs.json`)<br>• dead-process detection | `ai_view_render.rb` | runtime check: chain rules, real GPU chain, batch, day-to-night cancel cascade, job table file, save and restore (re-run) |
| **GPU lock** shared by all three tools: stale and empty-pid handling, takeover by replace and confirm | `tools/ai_models/_common.py`, `ai_render.py`, `concept.py`, `still_video.py` | contention and stale takeover script; real runs |
| **Spill guard:** stops a job whose step takes over 25 s (90 s in layer-by-layer offload) | `_common.step_guard`; `concept.py`, `ai_render.py` | unit test; caught a real spill at 92 s a step |
| **Concept: words**<br>• 42 presets in 7 groups<br>• 8 frames<br>• fast / balanced / best<br>• HD 2K / 4K<br>• style picture, negative prompt, seed | `concept.py` | GPU runs (balanced, fast, best) |
| **Concept: picture redrawn** (lines held by ControlNet union) | `concept.py` op image | GPU run 47 s, 8.1 GB, looked at |
| **Edit:** replace a painted part, extend the frame, remove a painted part (LaMa) | `concept.py` ops fill, extend, remove; Edit tab | unit tests (unpainted pixels, canvas); GPU runs; pixel diffs measured |
| **Video:**<br>• 8 camera moves with SketchUp depth or Depth Anything<br>• border-safe crop<br>• end-picture cross-fade<br>• procedural rain, snow and fog<br>• H.264 | `still_video.py` | unit tests incl. an end-to-end CPU run; GPU runs; frames looked at |
| **Concept, then a chained video** inside SketchUp, end to end | Ruby + Python | runtime check: real GPU, 95 s |
| **Agent:**<br>• new actions in the catalog (concept, video, day to night, all scenes, open studio)<br>• file arguments only from attached photos (style_ref included)<br>• steps with their settings shown; confirm before model changes | `commander.rb`, `actions.rb`, Agent tab | runtime check: catalog, check refusals |

## Round 2 (after the first install, 2026-12-03 evening)

| What | Files | Tests |
|---|---|---|
| **Upscale any result** to 2K / 4K / 8K (Real-ESRGAN 2× passes until long enough, then an exact resize); HD 8K for concepts | `concept.py` op upscale, `upscale_to`; gallery Upscale | unit test (validation); GPU 8K run, see the test report |
| **Sound on videos:** the owner's file, trimmed or padded to the clip, faded, volume, AAC | `still_video.py --audio`; Video tab | unit test: ffprobe shows h264 + aac at the clip's length; a non-sound file is refused |
| **Describe this view:** a concept brief written from the model itself (room type, stored style only, materials by surface, lamps, view kind) | `ai_studio.rb describe_view`; Concept tab | runtime check: a brief, and no invented style |
| **Day to night for every scene:** 3 chained jobs per saved scene (up to 6), each scene applied, live view put back | `ai_studio.rb day_night_start(scenes)`, `each_scene` (shared with the scene batch) | runtime check: 3 jobs per scene, view put back, all cancelled cleanly |

Runtime check: **22 / 22 PASS** in a hidden SketchUp. Python tests: **18 passed**. Real GPU 8K upscale 137.7 s. Review of the round: **9 / 10**.

## Round 3 (gaps closed, then three features), 2026-12-03 night

| What | Files | Tests |
|---|---|---|
| **Seamless material from words:** op `tile`, 1024 px. Every UNet/VAE convolution wraps round (circular padding), so the picture tiles with no join; `seam_ratio` is measured on each result. **Add as material** puts it in the model at a real tile size (mm), in one undo step; painting it stays with the Paint Bucket / Inspector Replace material | `concept.py` (`make_circular`, `seam_ratio`, `tile_prompt`), `ai_studio.rb add_material`, gallery | unit tests: circular convs commute with a wrap shift; seam score tells a tile from a ramp. GPU: travertine x2, seam 1.05 / 0.93, 70 s, 12.0 GB, looked at 2x2 tiled (no join). Runtime check: added at 600 mm, one Undo removes it, a non-tile result and a 10 mm size refused |
| **Presentation board:** ticked results (or the Agent's ids / last n) on A3 landscape pages, 1/2/4 per page, captions from each result only, footer "AI-generated pictures, not to scale"; PNG pages and one PDF. CPU job: never waits for or holds the GPU queue | `tools/ai_models/board.py`, `ai_studio.rb board_start` / `caption` / `outputs_of`, action `ai_board_start` | unit test end to end with an 8K picture (page size, pixels, PDF, a non-picture refused); runtime check: only results (no input passes, no video frames, no duplicates), runs while a GPU job waits; looked at the pages |
| **Before / after compare** on every picture result: an edit against its own picture, a render against the SketchUp view it came from; words-only results say so | `ai_studio.rb before_of`, window `compare()` | runtime check (render, edit, words, outside path) |
| **In-page confirm** for Agent steps that change the model (no `window.confirm`); a late plan reply can no longer change what "Yes" runs | window | real SketchUp window check (below) |
| **Scene batches put back hidden geometry and hidden objects** (two scene settings since 2020.1), and say when SketchUp leaves the scene tab on the last scene | `each_scene`, `hidden_now` / `hidden_back` | runtime check: an object and a loose face hidden by a scene come back visible |
| **No `nvidia-smi` on SketchUp's UI thread while a job runs**; otherwise at most every 15 s (the GPU lock is still read every time) | `ai_view_render.rb gpu_state` | code + review |
| Timings in every concept result (load, each image, each upscale, offload, free VRAM) to explain slow runs | `concept.py` | GPU runs |

Round-3 runtime check in a hidden SketchUp: **31 / 31 PASS** (board, a plan never carrying cloud consent, compare, seamless material with undo, hidden-geometry restore, the real GPU chain in 70 s, the real SketchUp window, and nothing written to the owner's Documents).

## Implemented, partly verified

| What | Verified | Not verified |
|---|---|---|
| Render all scenes with a matched look | queued correctly in SketchUp; each scene applied; scene 2 waits for scene 1's look (skipped if scene 1 fails); camera, live view and hidden geometry/objects put back in one undo step | a full batch rendered on the GPU (renders were cancelled in the check); tag-folder visibility is not part of the snapshot |
| Day to night | 3 chained jobs; cancel cascade | the full chain rendered on the GPU |
| Render then animate (video source "AI-render this view first") | uses the same chain mechanism as the tested real chain | not run end to end |
| Variations and Make model buttons, words → model picture → FurniMaker | actions and hand-off load; FurniMaker `show_photo` path | not run inside SketchUp's window |
| Result history | code reviewed | the scan of the Renders folders not exercised by a test |
| Window inside SketchUp (CEF) | the window opened in SketchUp's own browser (CEF) on a hidden desktop: 6 tabs, a `file://` thumbnail loads (640 px), a synthetic mask stroke exports a mask at the picture's size, the in-page confirm opens with Run disabled and Back closes it | the tab hand-off from FurniMaker; the compare slider and board ticks were not driven inside SketchUp's window |
| ai_render after the shared lock and step guard | CPU helper test; real GPU run 69 s, 12.6 GB, gate passed, lock released | - |

Independent review: 6.5 → 7.5 → **8.5 / 10** over three rounds, with nothing high or medium left ([independent_review.md](independent_review.md)).

## Blocked (dependency) and missing

| What | Blocker / reason | Best feasible alternative now |
|---|---|---|
| Generative scene motion (people, foliage, water), true start-to-end morphs, video filter, text to video in one step | needs a video diffusion model: Wan2.2-TI2V-5B (Apache-2.0, ~20-34 GB, 16 GB fit with offload unverified) or LTX-Video 2B distilled (~6-8 GB); a large download, not made without the owner's yes | camera moves, weather, day-to-night chain, Concept then Animate |
| Viewpoint shift, Image to CAD, image layers (PSD/PPT), person fixer, collage | models not installed; Image to CAD belongs with the CAD automation repo | Render Studio cameras; the CAD repo |
| 1,000+ style library | SUAPP's content | style picture + own presets; grow from the owner's references |
| Road generator, railings, Bezier surfaces | not built (ecosystem library tools) | existing modelling tools |
| Infinite canvas (AIF), other host apps, cloud model routing, credits | excluded by scope or licence | - |
