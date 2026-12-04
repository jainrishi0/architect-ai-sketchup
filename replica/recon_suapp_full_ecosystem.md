# Replica recon: the whole SUAPP ecosystem, mapped onto ARCHITECT AI

Clean-room study, 2026-12-03, from public pages only. Raw notes with every source URL are in
[research/ecosystem.md](research/ecosystem.md), [research/five_tools.md](research/five_tools.md) and
[research/local_models.md](research/local_models.md). The five AI tools are covered in depth in [recon_suapp_ai.md](recon_suapp_ai.md).

## Method and access

- **Browser:** Obscura (headless, `A:\TOOLS\obscura\bin\obscura.exe`, robots.txt obeyed) through its command line.
  - Its MCP tools were not exposed in this session, so they were not used.
  - Backed up by WebSearch and WebFetch.
  - About 110 page reads in total, across three parallel research agents.
- **What was not used:** no login, no paid content, no installers or plugin code (the owner offered the zip; it was not opened), no private APIs.
- **Blocked:**
  - `www.suapp.com` (the plugin library) showed a human-verification page to the headless browser. It was not bypassed; its public list pages were read through WebFetch.
  - `ai.suapp.com` timed out.
  - SketchUp Extension Warehouse search returned 403.
  - YouTube and Bilibili video descriptions were not read.
  - About 5 of the library's 52 list pages were sampled.
- **Claims:** vendor figures (users, speed, "95 % similarity", "unlimited") are recorded as claims, not facts.

## Product inventory and disposition

Columns: what the product is, then what ARCHITECT AI has today and the disposition.

| # | Product | Official source | Purpose and core features | In / out | Plan / dependency | ARCHITECT AI equivalent | Disposition |
|---|---|---|---|---|---|---|---|
| 1 | SUAPP AI hub | https://suapp.ai/ | Cloud AI design suite: six tools, gallery, blog, help, release notes to 2026-11-13 | text, images, viewport, CAD → images, video, 3D, PPT, CAD | account + credit plan | AI Studio (one window, local GPU) | **Replicated, improved:** local, no credits, one shared queue |
| 2 | AIR, AI render | https://suapp.ai/air | Viewport or image to styled render; 1,000+ styles; creativity weight; lock style, massing, material; 50+ edit tools; up to 8K; model routing (Lingxi, Nano Banana, GPT Image, Seedream) | screenshot, upload, sketch, massing, plan → image, DWG, PSD/PPT, 360 | Standard plan for plugins | AI Render this view (SDXL + ControlNet union, geometry gate, moods, 4K); Render Studio (V-Ray / Cycles to 24K, panorama 360, walkthrough); AI Studio Render and Edit tabs | **Partly replicated, partly better.** See [features](features_suapp_ai.csv). Better: true depth and line passes from the model, a geometry gate that rejects changed geometry, real ray-traced renders and 360 panoramas. Missing: 1,000-style library, Image to CAD, viewpoint shift, image layers |
| 3 | AIC, concept images | https://suapp.ai/aic | Brief to concept image; 1,000+ presets in 14 categories; 8 aspect ratios; 1K/2K; 1 or 4 images; reference image; idea variations; HD enhance; send to AIR/AIA | text, reference image → image | Pro plan | AI Studio Concept: words, or a picture redrawn (ControlNet union keeps its lines), 42 presets in 7 groups, 8 frames, 3 modes, HD 2K/4K, style picture, negative prompt, seed, variations, send to Video/Edit/Model | **Replicated, improved:** picture-to-concept with line holding, negative prompt and seed (SUAPP has neither). Fewer presets |
| 4 | AIA, image to video | https://suapp.ai/aia | Still to motion in ~3 min; 4 motion engines; 83 presets (day to night, season, build progress…); start/end frames; camera moves; weather and particle effects; video filter; audio; text-to-video | image, start/end frames, prompt → video | Pro plan, 100 credits/video | AI Studio Video: depth-parallax camera moves (8), true SketchUp depth, start/end cross-fade, procedural rain/snow/fog, render-then-animate, day-to-night chain | **Partly replicated:** camera moves, transitions, weather, day-to-night. **Blocked:** generative scene motion (people, foliage, water) needs a video model (Wan2.2-TI2V-5B, ~20-34 GB, not downloaded without the owner's yes). Video filter and audio missing |
| 5 | AIM, image/text to 3D | https://suapp.ai/aim | Text, image, multi-view to 3D; Fast/Fine/Part modes; PBR; mesh reduction; SKP and GLB with component grouping; agent mode | text, images → mesh model | Pro plan, 20-300 credits | FurniMaker (photo to editable model at real size: parametric, design-read or mesh via Hunyuan3D / TRELLIS 2, into the model library), Room Generator, Design Reader, Photo Match; AI Studio Model tab: words → product picture → FurniMaker | **Replicated, better for SketchUp:** FurniMaker builds real-size, editable SketchUp parts, not only meshes. Missing: multi-view input in the hub |
| 6 | AIT, agent | https://suapp.ai/ait | Chat hub; reads the viewport; @-agents (AIR, AIM, AIC, AIA, code, PPT, CAD, SU modelling); multi-step planning; memory | text, viewport, images, DWG/PDF/SKP → any | Pro plan | Command bar + AI Studio Agent tab: plans whitelisted steps over ~200 actions (model, drawings, renders, AI jobs), shows every step and its settings, asks before steps that change the model, project rules, history | **Replicated, safer:** whitelisted actions, previewed steps. Missing: PPT agent in the hub (Present board exists), CAD assistant (the CAD automation repo covers DWG work separately) |
| 7 | AIF, AI Flow canvas | https://suapp.ai/aif | Infinite canvas linking images, video, 3D, PPT, CAD; parallel branches; version compare; 10 cloud models | any → any | Pro plan, web only | AI Studio results gallery with per-result actions (Animate, Edit, Variations, Make model), earlier results restored | **Partly:** chaining and history yes. No infinite canvas: **excluded** for now (a web whiteboard does not fit SketchUp's dialog well) |
| 8 | AIFlow Elf | https://suappelf.com/product/aiflowElf | Text to image, video and 3D inside SketchUp | text → media | free download | AI Studio | Covered |
| 9 | SUAPP Elf plugins | https://suappelf.com/ | Road, Sunlight, Material, CleanUp, MakeFace, Selection, HouseLayout (walls, openings, beams, columns from a plan) | SketchUp geometry | free | Sunlight: site_sun, sim_shadow_study. Material: assets library, object_material_replace. CleanUp: modelling tool cleanup, solid_repair. HouseLayout: house_from_drawing, house_build. Selection: layers_select, object_selected | Covered except **Road** (missing, low priority) and MakeFace (cleanup covers part) |
| 10 | SUAPP plugin library (Free / Pro 2026) | https://www.suapp.com/ | ~400-tool SketchUp library in 11 categories; many third-party authors (Curic, LSS, Modelur, LU) | SketchUp geometry, CAD | client install, Pro membership | Modelling tools: wall, opening, roof, stair, array along path, mirror, align, distribute, smart offset, round corner, edge profile, groove, rabbet, drill, panel from face, room areas, solid check / repair, cleanup; site terrain; drawings and CAD sheets (DXF); BOQ | **Partly covered.** Library-scale breadth is out of scope; the architect-relevant categories (walls, openings, roofs, stairs, areas, drafting) exist. Missing: railings/fences, Bezier surfaces, true bend, terrain eroder, road |
| 11 | Desktop clients and host plugins | https://suapp.ai/ (download dialog) | AIR for Windows, Windows ARM, macOS; plugins for Rhino, Revit, 3ds Max, Blender, Photoshop, AutoCAD, Archicad | - | account | SketchUp only (plus Blender / AutoCAD bridges used by the engine) | **Excluded:** other host apps are not this product's scope |
| 12 | Plans and credits | https://suapp.ai/member | Basic $99/3 mo to Max $799/yr; credits per operation | - | - | none needed: local GPU, no per-image cost | **Not applicable** (service) |
| 13 | Gallery, help, release notes | https://suapp.ai/gallery, /help | showcase; AIR help; notes 2023-2026 | - | - | `replica/` docs, `docs/` | Reference only |
| 14 | Cloud models (Nano Banana, GPT Image, Seedream, Wan 3.0, Flux.2, HY3D, Tripo…) | https://suapp.ai/air, /aif | Licensed cloud services | - | per-use | Local SDXL family; optional OpenAI / Gemini image edit with the owner's key and consent (render only) | **Excluded:** licensed services; owner-key route kept |

## What this means for the build

The five core loops plus the ecosystem's most useful AI extras are now one AI Studio. These were built this cycle:

- **Edit tab:** inpaint (Replace), magic remover (Remove) and outpaint (Extend).
- **Render:** all scenes in one batch, with a matched look.
- **Concept:** concept from a picture, variations, and negative prompt plus seed.
- **Video:** weather effects, render-then-animate and day-to-night chains.
- **Model:** words → model picture → FurniMaker.
- **Shared:** saved presets, history, a persistent job queue and a spill guard.

See [implementation_status.md](implementation_status.md) for what is tested, and
[architect_ai_superiority_roadmap.md](architect_ai_superiority_roadmap.md) for what is better and what is left.
