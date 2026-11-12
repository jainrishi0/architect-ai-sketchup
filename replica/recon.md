# Replica recon: FurniMesh and SUAPP AIM, for ARCHITECT AI FurniMaker

Clean-room study, made on 2026-11-13 from public pages only. No login, no paid content, no app code, no private APIs.
Nothing either product owns is copied: no models, textures, branding or text.

## Scope

- **Apps:**
  - FurniMesh (web): image to 3D, image to SKP, a free model library, AI render.
  - SUAPP AIM: a SketchUp plugin for AI modelling.
- **Slice (the core loop users pay for):** one furniture photo becomes an editable SketchUp model, which goes into a library.
- **For:** ARCHITECT AI, the owner's SketchUp extension. Local AI only.
- **Target:** a new menu, **FurniMaker**: photo to `.skp` to the model library, so every build can use the result.

## Sources

| Source | URL | What it gives |
|---|---|---|
| FurniMesh full corpus | https://furnimesh.com/llms-full.txt | pipeline stages, formats, specs, FAQ, pricing |
| FurniMesh summary | https://furnimesh.com/llms.txt | products, library licence, account rules |
| Image to SKP | https://furnimesh.com/image-to-skp/ | the SketchUp flow, SKP output rules |
| SketchUp export blog (2026-06-02) | https://furnimesh.com/blog/sketchup-models-lighter-and-editable/ | decimation, edge smoothing, file size targets |
| Terms | https://furnimesh.com/terms/ | downloads of generated models are paid; nothing forbids studying public pages |
| SUAPP AIM | https://suapp.ai/aim | the image-to-model plugin pitch |
| SUAPP blog | https://suapp.ai/blog/article-1-1.html | 20 s generation, PBR, Part Mode, multi-view |
| SketchUcation listing | https://sketchucation.com/plugin/2807-suapp_aim | the plugin form, version |

## Screens

| ID | Screen | How you get there | Purpose | Key components | States seen |
|---|---|---|---|---|---|
| S01 | Upload | FurniMesh image-to-3D, AIM dialog | choose one photo (AIM: several angles, or text) | drop zone, format hint (JPG/PNG/WebP, up to 4096 px), tips ("plain background, even light") | empty, file chosen, rejected format |
| S02 | Generating | after Generate | progress | progress bar, time estimate ("a few minutes"; AIM "about 20 s") | running, failed, queued (paid: priority queue) |
| S03 | Preview | done | spin the model, check it | 3D viewer, format buttons (GLB, OBJ, SKP, BLEND), part mode (paid / AIM) | ready, download locked (free plan) |
| S04 | Download / load | preview | take the file, or load it into SketchUp in one click (AIM) | format list, "load into SketchUp" | locked, ready |
| S05 | Library | furnimesh.com/library | browse free models by category and format | category tree, format filter, model cards | list, empty filter |
| S06 | Converter | furnimesh.com/convert | GLB to optimised SKP | file in, format out | done |
| S07 | AI render | furnimesh.com/ai-render | a viewport screenshot made photoreal | view type (interior, exterior, product), mask edit | done |

## User flows

- **F01: photo to SketchUp model** (the core loop)
  - Steps: S01 upload, then S02 generate, then S03 preview, then S04 download `.skp` (or load it in AIM), then place it in SketchUp.
  - Happy path: about 5 clicks; a few minutes on FurniMesh, about 20 s claimed for AIM.
  - Edge cases: a busy background or poor light gives a worse mesh; multi-part pieces take longer; non-furniture objects are outside the trained domain; downloads need a paid plan.
- **F02: several photos to a model** (AIM): upload several angles; the views are fused into one shape.
- **F03: edit after import:** components grouped logically, faces oriented, centimetre scale; re-material parts (AIM Part Mode, FurniMesh parts separation).
- **F04: library:** browse the free models, then download.
- **F05: render:** a screenshot made photoreal with the geometry kept (S07).

## Pipeline, as the public pages describe it

1. **Input.**
   - One photo: JPG, JPEG, PNG or WebP, up to 4096 x 4096. It works best on a plain background with even light.
   - AIM also takes several angles, or text.
2. **Background removal.**
3. **Depth and geometry inference**, then mesh generation by a model trained on furniture (FurniMesh v2, 71K models).
4. **Texture baking.**
   - FurniMesh bakes the diffuse texture at up to 2048 x 2048.
   - AIM applies PBR textures automatically.
5. **Part segmentation.** FurniMesh calls it parts separation (paid); AIM calls it Part Mode. Parts become groups, so they can be re-materialed.
6. **SketchUp export** (FurniMesh rebuilt this in June 2026):
   - A UV-aware decimation cuts about 290K triangles to about 70K, a 76 % cut.
   - **Edge smoothing:** soft, smooth edges, so the model opens as continuous surfaces, not "triangle soup".
   - Files about 70 % smaller.
   - Centimetre scale, groups, faces oriented.
   - The GLB master is kept at full resolution for viewing and rendering.
7. **Delivery:** the formats, a converter, one-click load into SketchUp (AIM), a library.

## Components to build (the FurniMaker dialog)

- photo picker
- reading (what the AI saw)
- size confirmation fields
- type choice
- route choice: parametric or mesh
- progress
- preview of the generated piece in the model
- save to library (with its kind)
- variations
- log

## Inferred data model

- **Job:** id, photos[], text, kind, route (parametric | mesh), status (queued | running | done | failed), reading, spec, out_path.
  - Evidence: S01-S04.
  - Confidence: high.
- **Model:** kind, path, w x d x h (mm), faces, parts[], materials[], licence (own: generated locally), source photo.
  - Evidence: library cards, ARCHITECT AI `index.json`.
  - Confidence: high.
- **Reading:** piece, style, arms, legs, material, tone, proportions.
  - This is ARCHITECT AI's own local vision reading, not a guess about theirs.

## Feature matrix

See `features.csv`.

## What cannot be cloned

- **FurniMesh v2 and SUAPP's trained models**, and their training data (71K furniture models): proprietary. FurniMaker uses:
  - **Parametric route (no download):** the local vision model qwen2.5vl:7b reads the photo, and ARCHITECT AI's Furniture Studio builds real, editable construction at confirmed sizes. It is a different method from a mesh, often better for editing and joinery, but limited to its templates.
  - **Mesh route (needs the owner's approval to download):** an open-source single-image-to-3D model running on this RTX 3080 Ti (16 GB). Candidates: TripoSR (MIT), TRELLIS (MIT), Stable Fast 3D (Stability community licence). Background removal: rembg (MIT). Then Blender does the SketchUp-side steps above: decimate, smooth, scale to the confirmed size, export, SketchUp import, soften edges.
- **Their libraries, renders, accounts and pricing:** out of scope. The free FurniMesh library is linked from the Library tab (owner's own downloads).
- **Cloud speed claims** (20 s): not a target. A local GPU run is measured instead.

## Size

- 1 dialog, 5 flows, 3 entities.
- Hard parts:
  - a mesh model that runs locally (needs approval and a CUDA PyTorch install);
  - good geometry from one view (single-image 3D guesses the back);
  - turning a mesh into a clean, light SketchUp model (decimation, smoothing, real scale).
- Size: **M**. The parametric route is S (most of it exists). The mesh route is M once approved.
