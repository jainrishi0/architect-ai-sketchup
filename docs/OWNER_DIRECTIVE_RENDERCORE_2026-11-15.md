# Owner master directive, 15 Nov 2026: AI intelligence, RenderCore, hybrid AI rendering, cinematic production

Condensed from the owner's message (full text in the ARCHITECT AI chat, 15 Nov ~14:10 IST). Status column kept current.

## Rules the owner set
- One integrated environment, not disconnected AI demos. Keep every working feature, Ruby integration, MCP link, CAD workflow. Audit and reuse before building.
- No decorative controls without working actions; never alter geometry silently; never replace real rendering with image-generation simulations.
- Never send private renders to cloud providers without consent; local inference stays local.
- Never claim superiority, integration or a resolution without reproducible tests. Label native vs AI-upscaled output; upscaling does not create genuine detail.
- Never overwrite original project files or original renders; save original and enhanced versions.
- GPU serves SketchUp and active rendering first; never run two large GPU models at once by default; the realism enhancer never loads during GPU-heavy rendering.
- External engines (V-Ray, Vantage, D5, Cycles): native, live-link and file-based integration kept distinct and described truthfully. (Earlier the same day: the default renderer is built in, no V-Ray needed.)

## Approvals in the directive
- Local upscaler (~64 MB): install and configure (offline, batch, CPU/GPU).
- Realism enhancer (~7-10 GB): optional, install only when the GPU / dependencies are compatible; benchmark against the upscaler.
- Local vision models (depth, segmentation, edges, comparison, material ID): investigate; verify licence, provenance, integrity, commercial use.
- Gemini, OpenAI and Claude as optional providers (the owner adds keys); a provider router by complexity, speed, cost, privacy, availability, image capability, local resources; key management and usage estimates. Claude does not generate images.

## Subsystems (16 sections of the directive)
| # | Subsystem | Status 15 Nov |
| --- | --- | --- |
| 2 | Universal AI engine: 15 specialist agents sharing project context; operations Analyse / Critique / Improve / Enhance / Optimise / Correct / Complete / Redesign / Detail / Verify / Automate / Compare / Recover; modes Suggest / Assist / Auto Improve / Expert; protected dimensions and decisions | copilot + interior KB + AI4 exist; agents and modes queued |
| 3 | RenderCore: unified engine adapters (V-Ray, Vantage, D5, Cycles) + own PBR path tracer features (GI, glass, caustics, displacement, volumetrics, SSS, HDRI, IES, sun/sky, DOF, motion blur, passes) | ARCHITECT AI Render = Cycles adapter being upgraded; others queued |
| 4 | Hybrid AI rendering pipeline (render -> masks -> denoise -> AI critique -> region-aware enhance -> compare/reject distortion -> upscale -> validate -> save both) | render_ai.rb agent building; models agent installing |
| 5 | Local AI + Gemini + GPT + Claude orchestration, provider router | local models in progress; router queued |
| 6 | Resolutions 1080p, 2K 2560x1440, 4K, 8K, 16K, 18K, 24K 23040x12960, custom, other aspects; tiles with seam correction, VRAM-aware, EXR/HDR, colour management | up to 18K measured; 24K + EXR + passes requested |
| 7 | AI camera director + path editor (Bezier, keyframes, dolly, orbit, pan, tilt, crane, tracking, fly-through, speed curves, preview; natural-language storyboard for approval) | render_ai agent: planner + storyboard; editor UI queued |
| 8 | Cinematic video studio (timeline, tracks, transitions, day-to-night, weather, animated water/plants/doors, construction sequence, exploded view, motion blur, audio, titles, interpolation, recovery; 1080p-8K) | walkthrough mp4 works; studio queued |
| 9 | 360 panorama + VR (equirect, cubemap, stereo, tours with hotspots, floor navigation, dollhouse, web viewer, QR, headset mode, optional Gaussian splats) | panoramas + 3-room tour work; rest queued |
| 10 | Material + lighting lab (PBR maps, AI material generation, reference ID, seamless textures, UV check, replacement, schedules; HDRI, sun/sky, IES, area/spot/point, emissive, daylight, weather, seasons) | material editor + finish schedule exist; lab queued |
| 11 | AI quality supervisor (noise, fireflies, artefacts, light leaks, clipping, exposure, distorted geometry, furniture changes, missing openings, camera collisions, panorama seams, video flicker) with reports and safe auto-retry | part of render_ai critique; supervisor queued |
| 12 | GPU / CPU / cloud resource manager (monitoring, VRAM budget, priority, tile sizing, queues, pause/resume, retries) | queued |
| 13 | AI Improve in every module (plan, 3D, interior, CAD, render, video, docs) protecting approved decisions | plan review + AI4 + copilot exist; unify queued |
| 14 | Render Studio UI: queue, stills, AI enhancement, camera studio, video timeline, panorama, VR, material/light lab, quality inspection, gallery; Local only / Hybrid / Cloud quality modes, provider choice, presets, resolution, GPU priority, enhancement strength, preservation controls, cost estimates, progress; silver-white Liquid Glass look, viewport first | render page being built; full studio queued |
| 15 | Benchmarks vs V-Ray, Vantage, D5, Coohom on identical scenes (quality, time, noise, materials, light, geometry preservation, GPU/CPU, enhancement, video, panorama); test scenes for bedroom, kitchen, bath, living, villa, high-rise, glass, reflective, landscape | queued; no superiority claims until measured |
| 16 | Deliver working code, install scripts, dependency + model management, config screens, tests, benchmarks, docs | ongoing |
