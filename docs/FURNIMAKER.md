# FurniMaker: a furniture photo to a SketchUp model

**Extensions > ARCHITECT AI > FurniMaker** (also on the toolbar). Choose a photo, say what the piece is and give its real size. FurniMaker makes a SketchUp model and places it; then **Save to the model library** puts it under its kind, so every house build can use it.

It is a clean-room take on the photo-to-SketchUp loop of FurniMesh and SUAPP AIM. The study is in `replica/recon.md` and `replica/features.csv`, made from public pages only. Everything runs on this computer: no photo or model leaves it.

## Three routes

| Route | How | Best for | Result |
|---|---|---|---|
| Clean parts from the photo's design (design) | the local vision model (qwen2.5vl) chooses the style from fixed options; the photo's pixels give each part's colour; the procedural engine builds the piece from named parts | benches, side tables | a clean model like a library one: crisp parts, crowned upholstery, tinted textures (velvet, linen, boucle, leather, walnut, marble), PBR metal and glass, exact size; the choices and colours can be changed and rebuilt |
| Shape from the photo (mesh) | TripoSR (MIT) on the local GPU, from one photo | sofas, armchairs, chairs, lamps, decor | one smoothed surface, its material regions (usually 2-4), 10 000 / 25 000 / 60 000 faces |
| Built from parts (parametric) | the local vision model reads the photo; Furniture Studio builds real construction | tables, cabinets, desks, beds | editable parts and joinery at exact sizes |

**Automatic** picks the design route for the kinds that have a design (bench, side table), the mesh route for seating, lamps and decor, and the parametric route for the rest.

**A room photo:** drag a box round the piece on the photo; only the box is read (all routes). A click keeps the box; **Whole photo** clears it.

### The design route

1. **Style.** The vision model answers multiple-choice questions for the kind. It can only pick listed options; anything else falls back to the first option, with a note.
   - Bench: arms (rolled hump, square, bolster, none), set in or at the ends, base (slab legs, four legs, metal frame, plinth), sides (contrasting cheeks or upholstered), upholstery (velvet, linen, boucle, leather), frame material, metal trim.
   - Side table: style (C table, pedestal, four legs, block), square or round, top (smoked glass, clear glass, marble, wood, metal), frame, trim.
2. **Colours.** The model names each part's colour family from a fixed list; the photo's own pixels give the shade. The pixels are clustered in Lab, the cluster nearest the family wins, and its median colour is used. A dim photo is lifted a little (up to x1.15) and its haze countered (chroma x1.1). Nothing darker than a real dark finish (Lab L 14).
3. **Build.** `Procedural::Furniture.bench` / `occasional_table` build the piece at the confirmed size from named parts:
   - a bench: front and back cheeks cut to its outline, the upholstered body lofted between them with a 9 mm crown and eased edges, end caps, legs and an optional metal line (rails under the seat, a post at each leg);
   - every outline is checked for folds before building, every part is a closed solid.
4. **Edit.** The choices and colours come back to the window as menus and colour pickers. **Rebuild with these** builds again without reading the photo; a wrong choice, colour or size is refused and the last good design is kept.

### The mesh route

1. **Background.** The background is removed (rembg), unless the photo is already cut out.
2. **Shape.** TripoSR turns the photo into a coloured mesh, in about 20 s on the RTX 3080 Ti.
3. **Clean-up.**
   - Loose crumbs are dropped.
   - The piece is turned to face the front. Its backrest or headboard goes to the rear; a piece without one has its footprint squared to the axes.
   - Its surface is Taubin-smoothed (the network's ripple goes, the size stays).
   - It is reduced to the face budget.
   - Colours become material regions: clustered in Lab with lightness at half weight (light and shade change lightness more than hue); near clusters merge; labels are smoothed over neighbours; islands under 1.5 % join their neighbour; a patch enclosed by one region and of nearly its hue (glare, shadow) joins it.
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

**Design route** (`furnimaker_design_checks`), on the owner's room photo (kept on A:, never in Git):
- 162 bench and side-table variants (every arms, position, base, sides and trim combination, plus extreme sizes) build to their size from closed parts;
- the bench at the foot of the bed is read as rolled arms set in, slab legs, contrasting sides, a rose upholstery; the table as a smoked-glass C table (about 5 s each);
- built at 1600 x 460 x 540 and 400 x 380 x 480 mm to 0.5 mm, centred, velvet textured and tinted, glass translucent;
- the owner's edits rebuild (square arms, four legs, a blue); bad choices, colours, parts, sizes, edits and crop boxes are refused (6 + 4);
- a Cycles render through the Blender link: `A:\SKETCHUP\ProceduralEngine\blender_link\furnimaker_design_render.png`.

**Mesh route:**

The CC0 test photo `modern_arm_chair_01.png`, made into a 700 x 800 x 850 mm armchair in SketchUp, checked on:
- size to 1 mm;
- about 20 000 faces (from 85 000);
- 100 % soft edges;
- 2 to 5 material regions (the armchair: dark fabric and its wood frame, the backrest glare merged);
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

**Design route, 2026-11-13** (the bench and C table from the owner's bedroom photo):
- **Second-agent code review:** 7 findings, all fixed:
  - k-means crashed on photos with few colours;
  - a failed rebuild kept a bad size;
  - low or tall benches could fold their arms (now sized to fit, checked, refused when they cannot);
  - a round C table's upright floated;
  - phone photos were cropped unrotated (EXIF);
  - cut-outs' hidden pixels skewed the colours;
  - malformed crops and edits are now refused.
- **Visual scores** against the photo (independent reviewer agents; GPT and Gemini unreachable, below):
  - first build: bench 6 and 4.5 / 10, table 5 and 3.5 / 10;
  - after the fixes (the arm redrawn as the photo's rolled hump, a slimmer seat, wider legs under the humps, bronze trim, darker translucent glass): bench 6.5 / 10, table 5.5 / 10, the mesh armchair 5.5 / 10.
  - Still missing for 10: bevels and soft edges on the panels, leather or velvet grain and a matte finish, a true open C table with a tray top and mirror glass, decanters; on the mesh route, clean part boundaries and flat wooden arms.
- GPT and Gemini could not be asked: their signed-out modes do not accept images, and FurniMaker never signs in.
- The vision model read the photo's bronze trim lines as black; the picture shows them switched to bronze in the editor.

## Limits

- One photo gives a guess of the hidden back. A plain background and a front three-quarter view work best.
- Glare in the photo comes through as lighter patches; the colours are flat materials, not a texture.
- The mesh is a surface, not construction: for joinery, cut lists and exact edges, use the parametric route or Furniture Studio.
- The design route covers benches and side tables so far; other kinds use the mesh or parametric route. Its style is a choice among the builder's options, so a piece unlike any of them comes out as the nearest one.
- A small vision model misreads fine details (thin trim lines, exact colour families): the editor is the fix.
- The quality is TripoSR's. It is not FurniMesh's or SUAPP's trained models, which are proprietary.
