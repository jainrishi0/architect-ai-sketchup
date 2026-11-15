# Render AI actions (for the panel / UI agent)
Backend: `extension/architect_ai/render_ai.rb` (module `RenderAI`, Actions wrappers at its end) + `extension/architect_ai/ai/render_ai.py` (the maths and the models; unit tests in `ai/test_render_ai.py`).
It sits on top of `RenderStudio` (ARCHITECT AI Render = Blender Cycles + OIDN) and only calls its public methods. Same shape as every action: `args` in, `done.call(ok, text, data)` out.
Long jobs answer at once with an AI job id; poll `render_ai_status {id}` every 2 s. Real 3D rule: nothing here projects or pastes a picture onto the model; enhancers act on the output picture only and are rejected when its edges (the geometry) moved.
Until the registration lines at the end are applied, call `ArchitectAI::RenderAI.<name>(args) { |ok, text, data| ... }` (after `load`ing `render_ai.rb`).

## render_ai_caps {}
`data`: `art_director` (vision model from Ollama or `available:false` + statistics fallback), `render_engine`, `camera_planner`, `camera_director`, `fast`, `manifest {path, models}`,
`enhance {provider_modes, local_enhancer, local_upscaler, depth, gpt_image_edit, gemini_image_edit, protection, gpu}` (each `{available, model}` or `{available:false, reason:"not available: needs owner approval for ..."}`),
`native_lighting_knobs` (does the renderer read sun / sky / interior strength yet), `missing_renderer_hooks[]`, `busy`, `gpu_queue`, `gpu_busy`.

## render_ai_direct {camera?, type?, settings?, rounds?, mode?, ...}  (art director; answers at once)
| arg | meaning |
|---|---|
| `camera` | the view, as `render_start` `settings.camera`: `{source: current|scene|room|custom, scene, room_id, eye, target, fov}`; default the current view (an AI scene such as "AI Living hero" is a `scene`) |
| `type` | `photo` (default) or `panorama` |
| `settings` | the FINAL render's `render_start` settings: `resolution` (to 16k / 18k), `aspect`, `quality` (default `high`; `fast` mode default `draft`), `lighting`, `post`, `name` ... |
| `rounds` | draft rounds (default 2, 0-6; fast mode 0). Each round: draft render (quality draft, 1280 wide, 16 samples, OIDN) -> critique -> new parameters |
| `mode` | `directed` (default) or `fast` (see below) |
| `use_model` | `false` = image statistics only (no vision model) |
| `draft_samples`, `samples`, `upscale` | draft samples; fast-mode samples (default 6); fast mode `upscale: true|false|auto` (auto = 4K and above) |
Per round the vision model (qwen3-vl, local) answers a fixed rubric (exposure, white balance, windows, dark corners, noise, materials, composition, verticals + overall 0-10); the answer is checked against the measured picture (median luma, clipped %, red/blue cast, noise, texture, edge tilt) and a claim the numbers contradict is replaced (`overrides`). No usable answer -> the measured verdicts (`source: statistics`).
Findings map to: `post.exposure` (stops, from the measured median, damped each round), `post.white_balance_k`, `post.contrast`, `post.bloom`, camera `focal_mm`, back-off, `two_point`, `dof`, samples; and `lighting.sun_strength / sky_strength / interior_gain` (see Hooks). The best rendered round (highest score) gives the parameters of the final render.
Job (`render_ai_status`): `id, kind, status running|done|failed|cancelled, stage, mode, rounds[{round, render_id, image, params, score, verdicts, source, model, model_error, overrides, stats, changes[{param, from, to, why}]}], best_round, final {render_id, status, progress, eta_s}, output, native_output, output_label ("native render" | "AI-upscaled"), native_render, before (first draft), enhance, notes[], seconds`.
**Fast mode** (`mode: fast`): cycles at 6 samples + OIDN with albedo and normal guides (the renderer already sets `RGB_ALBEDO_NORMAL`), one pass. For 4K and above, with `upscale` on, it renders at half size and enlarges x2 with the local upscaler; the picture is labelled `AI-upscaled`, the native half-size render is kept (`native_output`), the geometry gate must pass or the native picture is returned.

## render_ai_status {id} / render_ai_cancel {id}
Status of any AI job (direct, storyboard). Cancel also cancels the render it is waiting on.

## render_ai_cameras {rooms?, scenes?, walk?, pano?, speed_mm_s?, eye_mm?}  (creates scenes in ONE undo step: `Builder.operation "AI cameras"`)
Plans from the house (`RenderStudio.room_cameras`, `walk_route`, windows = leaf instances on the `AI Windows` tag). Per room: **hero** (best corner at 1.3 m, focal 18-24 mm by room width, two-point, aimed so a window is in view and the door is not), **corner** (a second view at least 70 degrees away, 1.35 m), **pano** (the open middle at 1.4 m). Walkthrough: from the house door route; crosses each door square on, kept 280 mm from walls (rerouted around corners when a straight leg leaves the room), Chaikin-smoothed as far as the walls allow, constant speed (default 1.1 m/s), keyframes every 0.9 m or denser until the Catmull curve RenderStudio draws through the scenes is also wall-clear.
Scenes made (flagged `render_ai`, replaced on re-plan; the owner's own scenes are never touched): `AI <room> hero|corner|pano`, `AI path 001 ...`. The model camera is restored.
`data`: `rooms[{id, name, hero {name, scene, eye, target, focal_mm, hfov, two_point, windows_in_view, doors_in_view, score}, corner, pano {name, eye, clearance_mm, scene}}]`, `walk {length_m, duration_s, speed_mm_s, keyframes[], scenes[], points_mm, smoothing, checks {collision_free, keyframes_collision_free}, notes}`, `scenes[]`, `pano_points[]`, `render_args` (ready `render_start` arguments: `photos[]`, `panoramas[]`, `tour`, `video`).

## render_ai_walkthrough {type?, duration_s?, fast?, settings?, replan?}
`type`: `video` (default: the AI path, as scene keyframes, plans first when needed), `tour` (a 360 panorama at every planned room, `render_start type tour`), `walkthrough` (the house's own door route). `fast: true` = quality draft, 6 samples (tour 8). `settings` = `render_start` settings (resolution, fps, lighting, quality). Answers with the `render_start` job (poll `render_status`) plus `path`.

## render_ai_storyboard {text, settings?, use_model?} -> proposal;  {id, approve: true, settings?} -> render
The AI camera director. `text` e.g. "90-second walkthrough, start aerial, entrance, living, kitchen, master bedroom, terrace, end sunset". Read by the local text model (qwen3 / qwen2.5), else by keywords; a duration the owner typed always wins.
Proposal (nothing rendered, nothing created in the model): `data` = `id, status "proposed", reading, requested_s, planned_s, fps, frames, shots[{kind, room, name}], segments[{kind aerial|interior|static, seconds, rooms, transition_in cut|dissolve, lighting, keyframes[{eye, target}], length_m, speed_m_s, checks}], speed_m_s, end_lighting, estimate {text, seconds, engine}, notes[]` (a walking speed outside 0.5-1.6 m/s is said in `notes`).
Approve (`approve: true` + `id`): scenes are created (one undo step), each segment is rendered with `render_start type video`, ffmpeg joins them with 0.8 s dissolves; job `kind storyboard` in `render_ai_status` (`segments[]`, `output` = `<id>_storyboard.mp4`). Interior segments walk through doors only; aerial and upper-storey (terrace) shots are separate segments (no stairs route exists).

## render_ai_enhance {image | id, mode?, consent?, scale?, blend?, stages?, enhance?, strength?, output?}  (queued behind renders)
Pipeline for a finished render picture (the renderer already made the PBR picture and denoised it with OIDN): [optional realism enhancer] -> region protection -> controlled upscale -> validate -> save BOTH.
Recommended chain (per docs/LOCAL_AI_MODELS.md): render -> denoise -> (optional enhance) -> upscale x2. The default is the upscale only; `enhance: true` (or `stages` containing `enhance`) adds the enhancer, because it flattens plaster / fabric texture a little and warms walls slightly (seen on the living-room test: the book cover text was garbled). Keep `strength` low (default 0.3).
* `mode`: `local` (default): the models of `A:\SKETCHUP\ArchitectAI Models\ai_models\manifest.json`, called as subprocesses with that folder's python: `tools/ai_models/enhance.py` (SDXL + canny and depth ControlNet; a depth map from `vision.py depth` and an edge map from `vision.py edges` are made first), `upscale.py` (Real-ESRGAN x4plus, run at x2 or x4, then resized to the exact size and blended with a plain enlargement); `hybrid` (local first, then GPT / Gemini only with `consent: true` and a key); `cloud` (GPT or Gemini only, key + `consent: true`; only the picture is sent; implies the enhance stage).
* The manifest has no CLI field: entries are found by `role` (`upscaler`, `depth`, `enhancer`). The CLIs are found in `ARCHITECT_AI_TOOLS`, the repo `tools/ai_models`, or beside the engine folder from `%LOCALAPPDATA%\ArchitectAI\config.json`. NOTE: `tools/` is not inside the .rbz, so an installed copy finds them only through that engine config. An entry may carry its own `cli` list with `{input} {output} {scale} {scale2} {depth} {edges} {strength} {prompt}` placeholders.
* GPU: one big model at a time (a lock file across processes + the Ruby queue); never beside a render. A tool that exits 2 (it saw the GPU busy) is retried every 20 s for up to 10 minutes and never run with `--force`; the enhancer gets `--lowvram` when Ollama holds a model.
* Protection: the render and the result are compared block by block (edge layout, brightness); blocks whose edges moved are put back from the render; more than 40 % of the edge blocks moved = rejected. The whole result must then pass the edge gate against the original (recall >= 0.80, precision >= 0.80, SSIM of edge-density >= 0.55) after each stage. A failed result is deleted and reported (`tried[].rejected`); the render is never touched.
* Saves `<name>_ai.png` beside the original plus `<name>_ai.enhance.json` (`label` "AI-enhanced" / "AI-upscaled", `native_render:false`, `original`, `original_size`, `enhanced_size`, `provider`, `steps` with gate numbers). The original is never overwritten (`output` equal to the image is refused). Show the label wherever the picture is shown: it is not a native render.
`stages` default `[upscale]`; `scale` default 2; `blend` (0..1 network share of the upscale, built-in upscaler only, default 0.75).
Measured on the living-room render (1920x1080, RTX 3080 Ti): enhance + upscale x2 in 1 min 44 s, gates recall 0.957 / 0.948, precision 0.961 / 0.971, 17 % of edge blocks put back from the render.

## Hooks wanted in render_studio.rb / render_studio_blender.py (not edited by this layer)
1. `lighting.sun_strength`, `lighting.sky_strength`, `lighting.interior_gain` (multipliers, default 1) read in `render_studio_blender.py` (`LIGHT.get(...)`): world strength, sun energy, interior lamp energy. Until they exist (`native_lighting_knobs:false`) the director puts their effect into exposure / contrast and says so in `changes[].why`. The check is a text search for `sun_strength` in the script.
2. A `render_start` option to take a custom camera path (`settings.camera.path = [{eye, target}]`) so `walkthrough` need not go through scene keyframes.
3. `quality: fast` for cycles with explicit `samples` + a way to skip metering (the fixed per-megapixel cost 3.5 s/MP dominates a 4-sample 4K render: about 65 s by the calibration), or a `post_only` entry for the picture the director already measured.
4. Per-frame cost for video (calibrated 5 s/frame overhead) makes a 5 s cycles film long; a persistent Blender session would remove it.

## Registration lines (not applied by this agent)
`main.rb` load list: `... render_studio render_ai actions panel ...` (after `render_studio`, before `actions`).
`actions.rb`: add to `PUBLIC` after `render_cameras`:
`render_ai_caps render_ai_direct render_ai_status render_ai_cancel render_ai_cameras render_ai_walkthrough render_ai_storyboard render_ai_enhance`
and to `NEEDS_UNITS` (they create scenes): `render_ai_cameras render_ai_walkthrough render_ai_storyboard`.
`commander.rb` catalogue rows (same shape as `render_start`; `t`, `n`, `b`, `e`, `o` are the file's helpers):
```ruby
'render_ai_caps' => ['What the AI render layer can do here: art director model, camera planner, local enhancers and upscalers, cloud keys, missing renderer hooks', false, o],
'render_ai_direct' => ['Art-directed render of a view: draft rounds judged by the local vision model and tuned (exposure, white balance, contrast, lens, verticals), then the final; mode fast = low samples + OIDN + local upscale. camera (scene / room / current), settings (resolution, quality, lighting), rounds', false, o({ 'camera' => { 'type' => 'object' }, 'settings' => { 'type' => 'object' }, 'rounds' => n, 'mode' => e('directed', 'fast'), 'type' => e('photo', 'panorama') })],
'render_ai_status' => ['Progress and result of an AI render or storyboard job (id)', false, o({ 'id' => t }, ['id'])],
'render_ai_cancel' => ['Cancel an AI render job (id)', false, o({ 'id' => t }, ['id'])],
'render_ai_cameras' => ['Plan interior cameras per room (hero, corner, 360 panorama point) and a smooth walkthrough path through the doors; creates SketchUp scenes (AI ...)', true, o({ 'rooms' => { 'type' => 'array' }, 'scenes' => b, 'walk' => b, 'pano' => b })],
'render_ai_walkthrough' => ['Render the AI walkthrough path as a video (or a 360 tour, or the house route): type video | tour | walkthrough, duration_s, fast, settings (resolution, fps, lighting)', true, o({ 'type' => e('video', 'tour', 'walkthrough'), 'duration_s' => n, 'fast' => b, 'settings' => { 'type' => 'object' } })],
'render_ai_storyboard' => ['Camera director: text like "90-second walkthrough, start aerial, entrance, living, kitchen, master bedroom, terrace, end sunset" -> a storyboard (shots, path, duration, speed, transitions, estimate) to approve; then { id, approve: true } renders it', true, o({ 'text' => t, 'id' => t, 'approve' => b, 'settings' => { 'type' => 'object' } })],
'render_ai_enhance' => ['Enhance a finished render picture with the local models (hybrid / cloud only with a key and consent), geometry-gated; saves a separate AI-enhanced / AI-upscaled file, the render is never overwritten', false, o({ 'image' => t, 'id' => t, 'mode' => e('local', 'hybrid', 'cloud'), 'consent' => b, 'scale' => n })],
```
`mcp.rb` needs nothing if it reads the Commander catalogue.
