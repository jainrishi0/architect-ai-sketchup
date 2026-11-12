# FurniMaker: a furniture photo to a SketchUp model

**Extensions > ARCHITECT AI > FurniMaker** (also on the toolbar). Choose a photo, say what the piece is and give its real size. FurniMaker makes a SketchUp model and places it; then **Save to the model library** puts it under its kind, so every house build can use it.

It is a clean-room take on the photo-to-SketchUp loop of FurniMesh and SUAPP AIM. The study is in `replica/recon.md` and `replica/features.csv`, made from public pages only. Everything runs on this computer: no photo or model leaves it.

## Two routes

| Route | How | Best for | Result |
|---|---|---|---|
| Shape from the photo (mesh) | TripoSR (MIT) on the local GPU, from one photo | sofas, armchairs, chairs, lamps, decor | one smooth surface, the photo's colours as up to 5 materials, 10 000 / 25 000 / 60 000 faces |
| Built from parts (parametric) | the local vision model (qwen2.5vl) reads the photo; Furniture Studio builds real construction | tables, cabinets, desks, beds | editable parts and joinery at exact sizes |

**Automatic** picks the mesh route for seating, lamps and decor, and the parametric route for the rest.

### The mesh route

1. **Background.** The background is removed (rembg), unless the photo is already cut out.
2. **Shape.** TripoSR turns the photo into a coloured mesh, in about 20 s on the RTX 3080 Ti.
3. **Clean-up.**
   - Loose crumbs are dropped.
   - The piece is turned to face the front. Its backrest or headboard goes to the rear; a piece without one has its footprint squared to the axes.
   - It is reduced to the face budget.
   - Colours are grouped into materials and smoothed across neighbouring faces.
4. **Size.** It is scaled to the width, depth and height you confirm (a photo has no scale).
5. **SketchUp.** SketchUp builds it as one component with soft, smooth edges, standing on the floor, front to -Y.

## Setup (done 2026-11-13, approved by the owner)

`A:\SKETCHUP\FurniMaker\` holds:
- `TripoSR\`: the source, MIT;
- `venv\`: Python 3.12, PyTorch 2.6 with CUDA 12.4, transformers 4.46 (TripoSR's weights need 4.x), rembg, trimesh, PyMCubes, fast-simplification;
- `hf\`: the TripoSR weights, about 1.7 GB, from Hugging Face `stabilityai/TripoSR`;
- `u2net\`: rembg's model;
- `jobs\`: one folder per run, with its log;
- `test\`: three CC0 photos from Poly Haven, for the self-test.

`torchmcubes` (a CUDA build) is replaced by a PyMCubes shim in `extension/architect_ai/furnimaker/furnimaker_mesh.py`.

Set `ARCHITECT_AI_FURNIMAKER` to use another folder.

## Tested (procedural self-test `furnimaker_checks`)

The CC0 test photo `modern_arm_chair_01.png`, made into a 700 x 800 x 850 mm armchair in SketchUp, checked on:
- size to 1 mm;
- about 20 000 faces (from 85 000);
- 100 % soft edges;
- at least 3 colours;
- facing the front: the backrest is in the rear quarter (rear top 786 mm against front top 534 mm);
- saved to the library and indexed at its size;
- a non-photo or an out-of-range size refused.

The run takes about 18 s on the GPU.

## Reviews (2026-11-13)

**Code review (second agent):** 8 findings, all fixed:
- a failed build now always answers the dialog;
- a process that stops without a result is reported at once;
- the photo and size are checked for both routes;
- normals are oriented by signed volume, also on meshes with holes;
- collapsed triangles are skipped;
- the preview path is URL-encoded;
- the undo operation stays safe;
- the model is checked when the job finishes.

**Gemini 6.8 / 10.** Next round, in its order:
1. a baked texture atlas instead of vertex colours (xatlas);
2. a stronger local shape model: TRELLIS (MIT), or Hunyuan3D-2 (its licence excludes the EU, UK and South Korea);
3. quad remeshing (QuadriFlow, MIT);
4. part segmentation into nested components (SAM 2);
5. a mesh and parametric hybrid;
6. multi-view generation (Zero123++);
7. flat surfaces and hard edges for tabletops and panels;
8. materials matched to a library (CLIP against ambientCG / Poly Haven).

## Limits

- One photo gives a guess of the hidden back. A plain background and a front three-quarter view work best.
- Glare in the photo comes through as lighter patches; the colours are flat materials, not a texture.
- The mesh is a surface, not construction: for joinery, cut lists and exact edges, use the parametric route or Furniture Studio.
- The quality is TripoSR's. It is not FurniMesh's or SUAPP's trained models, which are proprietary.
