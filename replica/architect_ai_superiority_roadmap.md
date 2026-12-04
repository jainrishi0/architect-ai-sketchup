# ARCHITECT AI against SUAPP AI: what is better, what is level, what is left

Measured against the public SUAPP research of 2026-12-03 ([recon_suapp_full_ecosystem.md](recon_suapp_full_ecosystem.md),
[recon_suapp_ai.md](recon_suapp_ai.md)). "Better" means something SUAPP's own pages say it does not do, or does
differently, and ARCHITECT AI does with a test behind it. Test status: [implementation_status.md](implementation_status.md).

## Where ARCHITECT AI is now better

| Area | SUAPP (public pages) | ARCHITECT AI |
|---|---|---|
| Geometry faithfulness of renders | Renders from a screenshot; can change geometry; "inspiration tool" | Renders from the model's own passes (depth from fog, line-only, flat material colours, scene facts); ControlNet union holds lines and depth; a geometry gate rejects any result that moves or adds objects |
| Real renders | AI only | AI Render plus V-Ray / Cycles / Eevee Render Studio to 24K, 360 panoramas, walkthroughs |
| Video depth | Infers from the picture | Video from a SketchUp view uses the model's true depth pass, so near and far move correctly; borders never show (one crop for the clip, tested at maximum travel) |
| Multi-scene consistency | Consistent generation from 2-4 images in a project canvas | Every saved scene rendered with one mood and seed; later scenes take the first result's look automatically; the camera is put back |
| Chained workflows | Agent chains cloud tools | Jobs wait for the step they need (day to night = 2 renders, then a video; render then animate); a failed or cancelled step fails the rest with the reason; the queue survives a SketchUp restart |
| Concept control | No negative prompt, no seed | Negative prompt, seed, picture-to-concept that holds the picture's lines (strength + keep), variations from any result |
| Edits | Inpaint, outpaint, remover (cloud) | Same three locally. Replace and Extend keep every pixel beyond a soft seam (under 20 px, tested); Remove changes nothing farther than 30 px from the paint (measured) |
| 3D from a photo | Mesh at arbitrary scale; not parametric | FurniMaker: real size, separate named parts (design route), parametric route, or mesh (Hunyuan3D / TRELLIS 2); into the model library; words to model through a product picture |
| Agent safety | No documented confirmation or undo | Whitelist of 216 actions; file arguments only from attached photos; every step and its settings shown; confirmation before steps that change the model |
| Cost and privacy | Credits per image (10-300); cloud | Local GPU: no per-image cost; pictures stay on the computer (cloud only with the owner's key and consent, render only) |
| GPU safety | n/a (cloud) | One job at a time (shared lock with stale-lock recovery), memory-aware offload, and a spill guard that stops a job when VRAM overflows instead of crawling for half an hour |

## Where it is level or behind

| Area | Gap | Why / next step |
|---|---|---|
| Style presets | 6 render moods and 42 concept presets, against their 1,000+ | Their libraries are their content. Grow ARCHITECT AI's own vocabulary from the owner's reference set (style pictures already work) |
| Generative scene motion | No people, wind in trees or water | Needs a video diffusion model. Candidate: Wan2.2-TI2V-5B (Apache-2.0, ~20-34 GB). It fits 16 GB only with offload, unverified. LTX-Video 2B distilled is a faster draft option (~6-8 GB). Not downloaded without the owner's yes |
| Start/end frames between different viewpoints | Cross-fade under one move, not a morph | Same model as above (first-last-frame conditioning) |
| Video filter, sound presets, text-to-video | Missing (text to video = Concept, then Animate, two steps); the owner's own sound can be added | A video model for the filter; sound presets would need a licensed library |
| Viewpoint shift, Image to CAD, image layers, person fixer, collage | Missing | Need models not installed (novel view, vectorisation, segmentation). Image to CAD is closer to the CAD automation repo |
| Infinite canvas (AIF) | Results gallery only | Excluded: a web whiteboard does not suit a SketchUp dialog |
| Other host apps | SketchUp only | Out of scope |
| Spill guard on video | still_video uses little VRAM (Depth Anything small only for outside pictures) | Not needed today; add it if a video model arrives |

## Opportunities (beyond SUAPP), in order of value for the owner

1. **Project-aware prompts:** done for the current view (Describe this view). Next: whole-house briefs from the house model and interior KB.
2. **Render, edit, render again on the model:** partly done. A seamless material made from words goes into the model at a real size (Concept, op tile, then Add as material) and is painted with the existing Replace material. Still open: lifting a finish from an edited render (a perspective crop has light and perspective baked in, so it is not used as a texture).
3. **Batch day-to-night for every scene:** done.
4. **Fast drafts:** SDXL-Lightning LoRA (~0.4 GB, 4-8 steps) for quick looks before a full render.
5. **Generative video (after the owner's yes):** Wan2.2-TI2V-5B behind the same job contract, with the spill guard and a 16 GB offload profile measured first.
6. **Presentation:** done as A3 PNG pages + one PDF of ticked results (AI Studio board). PPTX needs `python-pptx`, which is not installed: only with the owner's yes.

## Technical limits that stay

- **16 GB VRAM:**
  - One SDXL job at a time, passes near 1 MP.
  - A larger SDXL pass, or a second model in the same process loaded the wrong way, spills (measured).
  - Picture ops offload, so they are a few seconds slower but safe.
- **Laptop GPU shared with SketchUp, AutoCAD and WebView:** free VRAM varies, so the jobs check it and the guard stops a spill.
- **SDXL prompt adherence is limited:** it ignored "sawtooth roof" in one test. Picture-to-concept with a sketch or view is the reliable route when a form matters.
- **Relighting through an image op is weak below strength 0.8:** day and night are best done with the Render moods, which is how day-to-night works.
