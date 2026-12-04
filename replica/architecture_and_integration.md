# AI Studio: architecture and integration

How the six AI tools in ARCHITECT AI connect: the shared job queue, the GPU rules, the files, and how the agent reaches all of them.

## Layers

```
SketchUp (Ruby, one process)                                  Python (one process per job, window-less, local GPU)
--------------------------------------------------------      -------------------------------------------------------
ui/ai_studio.html   tabs: Render Concept Edit Video            tools/ai_models/ai_render.py   view -> photoreal (SDXL +
                    Model Agent; saved settings; jobs            ControlNet union, geometry gate, ESRGAN 4K)
                    and results gallery                        tools/ai_models/concept.py     ops text | image | fill |
      |  sketchup.st(JSON)  <->  ST.reply(JSON)                  extend | remove (SDXL, ControlNet union, SDXL inpaint,
ai_studio.rb        AIStudio: validation, masks, chains,          LaMa via inpaint.py)
                    history, presets, scenes, FurniMaker hand-off tools/ai_models/still_video.py  2.5D depth-parallax
      |                                                          camera moves, procedural weather, ffmpeg H.264
ai_view_render.rb   AIViewRender: capture passes, job table,   tools/ai_models/_common.py     shared: GPU lock, status
                    queue, chains, launch, status, cancel,       file, job.json parsing (validated by argparse)
                    persistence (ai_jobs.json)
      |                                                       Files per job: <project or Documents>/ArchitectAI Renders/
actions.rb PUBLIC   216 actions (buttons, MCP, Command bar)      <date>/<kind>_<time>/ job.json  status.json  log.txt
commander.rb        plain words -> checked steps -> actions      outputs (png / mp4)  <name>_<time>.json (sidecar)
furnimaker.rb       photo -> editable model (show_photo hand-off)
```

## The job contract (all three tools)

- **Input:** `--job job.json`, whose keys are the tool's option names. Every value goes through argparse, so a bad choice or
  type fails with `{"ok": false, "error": ...}` and exit 1. Exit 2 means only "GPU busy". Command-line options win.
- **Progress:** `status.json` holds `{stage, progress, message, done?, result?}` and is replaced atomically. Ruby reads it on every status call.
- **Result:** the last stdout line, and `status.json` `result` when the stage is `done` or `failed`.
  - Render: `final`, `best`, `variations` (with a geometry `gate`), `all_rejected`.
  - Concept and video: `outputs[] {path, poster?, size, seed?}`.
  - A sidecar JSON sits next to the outputs.

## Shared job table (AIViewRender)

- **One table** for render, concept and video jobs: `jobs[id] = {id, kind, status, dir, job, after?, result?, _pid, _py, _sc}`.
- **Persistence:** saved to `%LOCALAPPDATA%\ArchitectAI\ai_jobs.json` at every change (written to a temp file, then renamed), kept 24 h.
  - The table is picked up 15 s after SketchUp starts.
  - Running jobs are followed through their `status.json`.
  - A restored job counts as alive only while its pid is a python process (`tasklist`, whole-field match, checked at most every 30 s), so a pid reused after a reboot is never trusted or killed.
  - The interpreter and script are worked out again from this install, never read from the file.
  - Queued jobs are queued again.
- **Chains:** `after = {job option: earlier job id}`.
  - Only `in`, `end` and `style_ref` are accepted, and only ids of existing jobs.
  - At launch the earlier job's picture (`final`, `best` or first output) is written into that option of job.json.
  - A job waits while its step runs, and fails with the reason if the step fails or is cancelled.
  - The exception is `style_ref` (a look to match): the job then runs without it, so one rejected scene does not stop a batch.
- **Queue:** every 5 s the pump reads every running job, so chains move on even with no window open. Then the oldest ready job starts once the GPU is free.
  - A new job never jumps the queue.
  - If nvidia-smi or tasklist fail, the state stays busy, never free.
  - A job that exits with `gpu_busy` goes back into the queue (3 times at most) instead of failing its chain.
  - When a process is gone, `status.json` is read once more, so a job that finished just before exiting is not lost.
  - A short log keeps its whole error text.
- **Cancel:** kills the process tree. The venv `python.exe` is a launcher, so the real worker is its child. The GPU lock is removed when its pid is no longer alive.

## GPU rules (16 GB laptop RTX 3080 Ti)

| Rule | Where | Why |
|---|---|---|
| One GPU job at a time: `gpu.lock` (O_EXCL create; an empty pid younger than 5 s counts as held; a stale lock is taken over by replace-then-confirm; touched at every SDXL step so a long job never looks stale) | `_common.take_gpu_lock`, `step_guard`, used by all three tools | two SDXL jobs at once exceed 16 GB |
| Start only when GPU use is under 30 % | `_common.gpu_status`, Ruby `gpu_state` | an active renderer or game would be slowed |
| Exactly one pipeline per op, loaded straight from the checkpoint (never `from_pipe`) | `concept.load_pipe` | a `from_pipe` ControlNet pipeline took 16 GB and ran at 115 s a step; loaded directly it peaks at 8.1 GB |
| Picture ops always use model CPU offload; text-to-image only below 12 GB free | `concept.py` | peaks measured: text 10 GB, image 8.1 GB, fill/extend 5.5 GB |
| Spill guard: a step slower than 25 s stops the job with a clear message | `concept.step_guard` | Windows falls back to shared system memory silently, so a job crawls for half an hour |
| SDXL passes stay near 1 MP; larger output comes from ESRGAN | `concept.fit_mp`, MODES best = 40 steps + 2K | a 1.25-1.5x second pass spilled |
| ESRGAN tiles 512 px | `upscale.py` | fits beside other apps |
| Video work is CPU only when a depth pass is given; Depth Anything (small) only for outside pictures | `still_video.py` | no GPU lock needed for SketchUp views |

`ai_render.py` uses the same lock and step guard (90 s limit in layer-by-layer offload). Remaining cost: each queue tick runs `nvidia-smi` on SketchUp's UI thread (10 s timeout), as AI Render already did.

## Trust boundaries

- **Window to Ruby (`st` callback):**
  - The JSON is parsed inside the handler, so a bad message still gets an answer.
  - Only the listed `ACTIONS` and the window's own cases run.
  - `open` accepts only a result file (png, jpg, webp, mp4, json) inside a known job folder, after `File.expand_path`, so `..` and a sibling folder are refused.
  - Masks must be PNG data URLs, 20 MB at most.
- **Agent:**
  - Only catalogued actions run.
  - Internal keys (`_after`…) are dropped from plans.
  - A file-like argument (path, file, folder, dir, photo, image, ref, style_ref, init, mask) must be a photo the owner attached.
  - The window shows every step and its settings, and asks before steps flagged as changing the model.
- **Python:** never runs model code from the network; weights are local; cloud image editing only with the owner's key and consent (render).

## How the tools reach each other

| From | To | How |
|---|---|---|
| any result | Video | Animate sets the picture for a video |
| any picture result | Edit | loads it under the brush |
| any picture result | Concept | Variations: op image, strength 0.35, keep 0.8, ×3 |
| any picture result | FurniMaker | `model_from` → `FurniMaker.show_photo` (FurniMaker opens with the photo chosen) |
| Render | Video | source "AI-render this view first": render job → video job `after {in}` with the same camera's SketchUp depth |
| Render ×2 | Video | day to night: day render, evening render (same seed) → video `after {in, end}` |
| Render ×N | Render | all scenes: scene 2..N `after {style_ref: scene 1}` |
| Agent | all | `ai_view_render_start`, `ai_concept_start`, `ai_video_start`, `ai_day_night_start`, `ai_render_batch`, `ai_studio_open`, plus the other 210 actions |

## Dependencies (all local)

| What | Where | Licence |
|---|---|---|
| Python venv (torch 2.6 cu124, diffusers 0.43, transformers, opencv, PIL) | `A:\SKETCHUP\ArchitectAI Models\ai_models\.venv` | various OSS |
| SDXL checkpoints: RealVisXL V5, Juggernaut XL v9, SDXL base 1.0 | `…\ai_models\hf` | OpenRAIL++ / model cards |
| ControlNet union promax, canny, depth; IP-Adapter SDXL; Depth Anything V2 Small | `…\ai_models\hf` | Apache-2.0 / model cards |
| Real-ESRGAN x4plus | `…\ai_models\weights` | BSD-3 |
| LaMa (big-lama) in its own venv | `A:\AI_MODELS\inpaint` | Apache-2.0 |
| ffmpeg (H.264); OpenCV mp4v fallback | PATH (WinGet) | LGPL/GPL build |
| Obscura (research only, not shipped) | `A:\TOOLS\obscura` | - |

Optional, not downloaded: Wan2.2-TI2V-5B for generative video (Apache-2.0, ~20-34 GB, 16 GB fit unverified), SDXL-Lightning LoRAs (~0.4 GB each). See [research/local_models.md](research/local_models.md).
