# AI Render this view (for the lead and the Render page agent)

Turns the current SketchUp camera into a photoreal interior picture. Files: `extension/architect_ai/ai_view_render.rb`
(module `AIViewRender` + `Actions` wrappers), `tools/ai_models/ai_render.py` (models), `tools/ai_models/test_ai_render.py` (CPU self-check).

## What happens on Start
1. SketchUp writes the inputs for the current camera into `<project folder or Documents>/ArchitectAI Renders/<date>/ai_view_<time>/inputs/`,
   putting back every rendering / shadow option it touched:
   - `view.png` textured view, edges off, shadows on with the mood's sun time (Morning 09:15, Golden 17:30; lamp moods: shadows off)
   - `lines.png` hidden-line view (black lines on white) for the line control
   - `depth.png` true depth: flat white faces + black fog from the nearest to the farthest ray hit (near = bright); if it comes out flat,
     ai_render.py uses Depth Anything V2 Small on the view instead
   - `seg.png` flat colour per material (no textures, no AA): material boundaries join the line control, regions feed the colour check
   - `facts.json` room type, view kind (eye / top / closeup), up to 6 materials in view by surface (32x18 ray grid), lamps in view
     (screen points: warm glows for the lamp moods), time
2. `ai_render.py --job job.json` runs window-less (HiddenSpawn, venv `pythonw.exe`), writing `status.json` (stage, progress, message).
   - checkpoint: `ai_render_choice.json` in the models folder, else RealVisXL V5 > Juggernaut XL v9 > SDXL base
   - controls: xinsir ControlNet union promax (depth + lineart together), fallback canny + depth pair
   - img2img from the (graded) view at strength 0.6 (0.4 when `init: cycles`), DPM++ 2M Karras, 32 steps, ~1344 px long side
   - optional style reference: IP-Adapter SDXL ViT-H on the style block only (mood / palette, not content); `style_ref: auto`
     picks the owner reference for the mood (and room / top / close-up)
   - geometry gate per variation: line recall vs `lines.png` (relative to the view's own), depth correlation (Depth Anything on result
     vs init), 16x9 drift blocks, colour drift per material region. Fail -> drifted blocks get the original back + a 0.35 harmonise
     pass, re-gated; all fail -> one safer re-run (strength -0.12, preserve +0.2); still failing -> status `rejected`, nothing kept as best
   - best passing result: 2x tiled refine (1024 tiles, strength 0.22) + Real-ESRGAN to 3840 px, labelled "AI-upscaled"
   - cloud: `engine: cloud | auto` + `consent: true` + an OpenAI / Gemini key in `%LOCALAPPDATA%\ArchitectAI\ai_providers.json`
     sends only the graded view picture + prompt (ai/render_ai.py gpt_enhance / gemini_enhance); same gate; the result names its engine
3. Every variation is saved (`ai_view_<hhmmss>_vN.png`, rejected ones `_rejected`), the 4K best, and a sidecar JSON. Originals never
   overwritten (new folder per job).

GPU guard: Ruby checks `nvidia-smi` (window-less) and the shared `%LOCALAPPDATA%\ArchitectAI\gpu.lock` (also used by render_ai.py) before
launching; when busy the job is `queued` with a message and re-checked every 20 s. Python re-checks and exits 2 if busy. VRAM: full GPU
when >= 15.5 GB free, else model CPU offload.

## Actions
| action | args | reply data |
|---|---|---|
| `ai_view_render_start` | `preset` morning / golden / evening / moody / bright / none (aliases night, overcast); `strength` 0.1-0.85; `preserve` 0-1 (control strength + gate strictness, default 0.6); `variations` 1-6 (default 3); `aspect` view / 16:9 / 4:5 / 3:4 / 9:16; `size` 4k / 2k / none; `init` view / cycles + `cycles_path`; `seed`; `style_ref` auto / image path, `style_scale`; `engine` local / cloud / auto + `consent`; `checkpoint`; `room_type`, `style`, `folder` | job: `id`, `status` queued / running, `dir`, `inputs`, `facts`, `message` |
| `ai_view_render_status` | `id` | job + `stage`, `progress` 0-1, `message`, `variations_done`; when finished `status` done / rejected / failed and `result` (`best`, `final` 4K path, `variations[]` {path, seed, gate{pass, score, rel_recall, depth_corr, drift_blocks, color_drift, why[]}}, `engine`, `mood`, `style_ref`, `prompt`, `timings`, `vram_peak_mb`) |
| `ai_view_render_cancel` | `id` | stops the process tree, frees the GPU lock |

Mood labels for chips: Morning sun shaft, Golden hour, Evening warm lamps, Moody luxury night, Bright airy day, As modelled.

## Registration (lead applies)
- `main.rb` load list: add `ai_view_render` before `actions` (e.g. `... render_studio render_ai ai_view_render actions ...`).
- `actions.rb` PUBLIC: add `ai_view_render_start ai_view_render_status ai_view_render_cancel`.
- `commander.rb` rows (same shape as render_ai rows):
  - `'ai_view_render_start' => ['AI Render this view: the current camera as a photoreal picture (mood preset, strength, preserve, variations, aspect, size 4k, init view|cycles, style_ref auto, engine local|cloud with consent)', true, o({ 'preset' => e('morning', 'golden', 'evening', 'moody', 'bright', 'none'), 'strength' => n, 'preserve' => n, 'variations' => n, 'aspect' => e('view', '16:9', '4:5', '3:4', '9:16'), 'size' => e('4k', '2k', 'none'), 'init' => e('view', 'cycles'), 'cycles_path' => t, 'style_ref' => t, 'engine' => e('local', 'cloud', 'auto'), 'consent' => b })]`
  - `'ai_view_render_status' => ['Progress and result of an AI view render (id)', false, o({ 'id' => t }, ['id'])]`
  - `'ai_view_render_cancel' => ['Cancel an AI view render (id)', false, o({ 'id' => t }, ['id'])]`

## UI contract (Render page)
- One big primary button "AI Render this view" at the top of the Render page (not in a menu).
- Mood chips (single choice, default Morning sun shaft). Aspect chips: View, 16:9, 4:5, 3:4, 9:16. Variations stepper 1-6 (default 3).
- Sliders: Strength (0.3-0.8, default 0.6; label "how much AI changes"), Preserve (0-1, default 0.6; "how strictly geometry is kept").
- Toggle "Use my Cycles render as the base" when a Cycles render of this view exists (sends `init: cycles`, `cycles_path`).
- Toggle "Style from a reference" (auto) - optional.
- Cloud: only shown when a key exists; a consent checkbox per job ("send this view picture to <provider>").
- While running: progress bar + `message` from status (poll every 2 s); Cancel button. Queued: show the queued message.
- Result: variations grid (pass badge / "rejected: <why>"), click = before/after slider (inputs/view.png vs the variation); "4K"
  button opens `final`; label "AI render (AI-upscaled)" + engine name under the image.
