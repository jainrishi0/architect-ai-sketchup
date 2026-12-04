# Replica recon: the five SUAPP AI tools (AIT, AIA, AIC, AIM, AIR), for ARCHITECT AI "AI Studio"

Clean-room study. First pass 2026-12-03 (public product pages); deep pass the same day: six product pages, the plans page,
the help centre, release notes 2023-2026 and about 16 blog articles, read with Obscura (robots obeyed) and WebSearch.

- **Not done:** no login, no paid content, no plugin code or binaries, no private APIs.
- **Not copied:** none of SUAPP's names, preset lists, prompts, images or text.
- **Sources:** every fact, with its URL and a confidence, is in [research/five_tools.md](research/five_tools.md).
- **Also covered:** the whole ecosystem (plugin library, Elf plugins, AIF, host plugins) is in [recon_suapp_full_ecosystem.md](recon_suapp_full_ecosystem.md).

## Scope

- **App:** SUAPP AI, five AI tools sold as SketchUp plugins (AIR also as desktop and web), plus AIF (a web canvas). All run on cloud GPUs and are paid per credit.
- **Slice:** the five core loops plus their most useful extras, in one SketchUp window, on the owner's 16 GB GPU:
  - render: viewport to photoreal;
  - concept: words or a picture to a concept image;
  - edit: replace, remove or extend part of a picture;
  - video: a still to a moving shot;
  - model: a photo or words to an editable model;
  - agent: plain words to checked steps.
- **For:** ARCHITECT AI. Local AI first; the cloud is used only with the owner's own key and consent (render only).

## What each tool does (deep pass)

### AIT, the agent

- **Inputs:** one chat that reads the active SketchUp viewport, briefs, sketches, photos and renders, and DWG/DXF/PDF/SKP uploads.
- **Agents:** called with @ (AIR, AIM, AIC, AIA, building-code standard assistant, image interpreter, PPT, GPT, Banana, SU modelling, and a CAD assistant since 2026-11-13).
- **Behaviour:**
  - It splits a compound brief into steps and feeds each output into the next.
  - It keeps user memory (area targets, setbacks, style rules).
  - It gives design reasoning, comparisons and critique.
- **Not found:** no public statement on confirmation before acting, on undo, or on rollback.

### AIA, image to video

- **Speed and cost:** about 3 minutes and 100 credits a clip.
- **Engines:** four motion engines (SenseMotion V3, ViewMotion, FlowMotion, World Motion).
- **Presets:** 83 presets in 5 domains (day to night, season timelapse, build progress, fit-out stages, plant growth, exploded view…).
- **Controls:** start and end frames, camera moves (push-in, orbit, cutaway, transitions), motion strength, prompt, custom presets.
- **Effects:** weather and particles (rain, snow, fireworks, neon), foliage, water and cloud motion.
- **Other:** a Video Filter that restyles footage (1,000+ looks), sound presets and custom audio, and text to video (2026-11).
- **Not published:** duration, fps, resolution.
- **Vendor's own caveat:** geometry can warp; treat clips as conceptual.

### AIC, concept images

- **Input:** a brief plus an optional reference image.
- **Presets:** 1,000+ in 14 categories.
- **Output:** 1K or 2K, 1 or 4 images, 8 aspect ratios (1:1, 2:3, 3:4, 9:16, 16:9, 4:3, 3:2, 2:1).
- **Models:** Free Creative, Free Banana, GPT Image.
- **Helpers:** prompt helpers, idea variations, HD enhance, send to AIR or AIA.
- **Not offered:** no negative prompt and no seed.

### AIM, image or text to 3D

- **Inputs:** text, a single image, multi-view, or image plus reference.
- **Modes:** Fast (PBR), Fine, and Part (separately editable components).
- **Backends:** Default, SEED 3D, HY3D, Tripo, Hunyuan.
- **Editing:** colour, material and UV, plus mesh reduction.
- **Export:** SKP (keeps component grouping) and GLB.
- **Agent mode (2026-09):** walk mode, build and explosion animation.
- **Limits:**
  - Output is a mesh at arbitrary scale; the vendor advises checking scale and non-manifold faces.
  - Not parametric.

### AIR, AI render

- **Input:** a screenshot of the SketchUp view (or an upload).
  - It never uses the model's geometry.
- **Controls:** five input modes; creativity weight (0.5); 1,000+ styles.
- **Locks:** style, massing and material.
- **Edit tools (about 20):** inpaint, outpaint, collage, sketch, material replacer, magic remover, person fixer, background remover, space lighting, ambiance transfer, style reference, enhancer to 8K.
- **Other tools:** viewpoint shift, Image to CAD, Plan to 3D, panorama, image layers to PSD/PPT, a project canvas.
- **Models:** several cloud models, routed automatically.
- **Vendor's own caveat:** it can change geometry; it is an inspiration tool, not a photoreal renderer.

### AIF, AI Flow

An infinite web canvas (images, video, 3D, PPT, CAD) with branches and version comparison, and 10 cloud models. No SketchUp plugin.

## Screens (ARCHITECT AI AI Studio)

| ID | Screen | Purpose | States |
|---|---|---|---|
| S01 | Hub: tabs Render, Concept, Edit, Video, Model, Agent | one window for every AI tool | idle, job running, queued, waiting on an earlier step, models missing |
| S02 | Render | this view to a photoreal picture; all scenes with one matched look | ready, running, done, rejected (geometry changed) |
| S03 | Concept | words, or a picture redrawn (lines held), presets, frame, mode, HD, style picture, negative, count | empty brief, running, done |
| S04 | Edit | paint a mask over a picture: replace, remove, extend | no picture, nothing painted, running, done |
| S05 | Video | camera move through the view, a render or a picture; weather; end picture; day to night | running, waiting, done (mp4 + poster) |
| S06 | Model | FurniMaker, Room Generator, words → product picture → FurniMaker | - |
| S07 | Agent | words → visible, checked plan → run (confirm before model changes) | planning, plan shown, running, done |
| S08 | Saved settings | name and reuse any tab's settings | empty, list |
| S09 | Jobs and results | progress, cancel, gallery with Open, Folder, Animate, Edit, Variations, Make model; earlier results | empty, list |

## User flows

```
F01 Render the view            Render > mood > Render > results                          (2 clicks)
F02 All scenes, one look       Render > Render all scenes (match first)                  (1 click)
F03 Concept from words         Concept > brief, presets > Generate
F04 Concept from a view/sketch Concept > Start from a picture > choose > brief > Generate
F05 Variations                 result > Variations (same picture redrawn lightly, 3)     (1 click)
F06 Replace / remove / extend  result > Edit > paint > operation > Apply
F07 Still to video             result > Animate > move, weather > Make video
F08 Day to night               Video > Make day-to-night video (2 renders, then the shot) (1 click)
F09 Words to model             Model > describe the piece > Draw > result > Make model > FurniMaker
F10 Ask in words               Agent > plan > read every step > Run (confirm model changes)
```

## Inferred data model (as built)

```
Job      id, kind (render | concept | video), status (queued | running | done | failed | cancelled | rejected), progress,
         message, dir, job (job.json path), after {option: earlier job id}, result {ok, outputs[] | final, best, variations}
         stored: %LOCALAPPDATA%/ArchitectAI/ai_jobs.json (24 h)
Preset   name, tab, settings {input id: value, presets[]}   stored: studio_presets.json
Output   <project or Documents>/ArchitectAI Renders/<date>/<kind>_<time>/ (status.json, job.json, outputs, sidecar JSON)
```

## What cannot be cloned

- **Cloud models and their routing** (Nano Banana, GPT Image, Seedream, Wan 3.0, HY3D, Tripo): licensed services.
- **Their preset libraries, prompts, galleries and video filter looks:** their content.
- **Generative scene motion** (people walking, trees in wind, water): needs a local video model. The best fit, Wan2.2-TI2V-5B (Apache-2.0), is 20-34 GB and is not downloaded without the owner's yes; its fit on 16 GB with offload is unverified.
- **Image to CAD and viewpoint shift:** need models not installed.
