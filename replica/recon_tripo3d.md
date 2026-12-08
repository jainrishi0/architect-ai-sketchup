# Recon: Tripo3D / Tripo Studio (clean-room, 2026-12-08)

## Sources
- Tripo Studio tutorial (official blog): https://www.tripo3d.ai/blog/tripo-studio-tutorial-english
  - Seven tabs: generate, segment, retopology (Smart Low Poly; quad or triangle), texture (text or image to texture, Magic Brush), rigging (Auto Rig, then animation presets, for "creature-like" models), stylization (voxel, brick-style, figurine), export (.fbx / .glb).
  - Batch generation of up to 10 images.
- Reviews (secondary sources, export lists disagree):
  - https://www.outlookindia.com/xhub/featured-insights/beyond-generation-the-key-features-that-make-tripo-studio-a-powerful-ai-3d-workspace
  - https://techshark.io/tools/tripo3d-ai/
  - https://www.technology.org/2026/06/01/the-future-of-3d-creation-how-tripo-studios-ai-automates-modeling-texturing-and-rigging/
  - One review lists USD, FBX, OBJ, STL, GLB and 3MF. The rigging model is reported as the open-source UniRig.

## What ARCHITECT AI does differently
Generation already existed locally: FurniMaker with TRELLIS 2, Hunyuan3D, TripoSR, plus clean-part design and parametric routes at real size. The gap was everything after generation. That is now **Studio 3D** (`tools/ai_models/studio3d.py`), one headless-Blender engine with three front ends:
- the FurniMaker window (card 5, `studio3d.rb`);
- the `studio3d` skill;
- scripted runs.

Where it goes past Tripo, measured or by construction:
- **Real size:** every result can be stood at W x D x H mm. Tripo exports at arbitrary scale.
- **Furniture motion:** doors swing on their real hinge edge and drawers slide. Tripo's rigging targets creatures.
- **Tests:** the self-test proves the motion distances and the GLB round trip.
- **Local and private:** everything runs on this computer, with no credits.

## Not matched yet (stated plainly)
- **Character rigging** is a heuristic, not a learned model: a two-legged upright figure in a T or A pose gets 12 bones from its proportions, automatic weights and an idle, wave or walk clip. No four-legged or odd creatures, no fingers or face. Tested on a blocky synthetic figure only. A learned rigging model would be better; downloading one needs the owner's yes.
- **Multi-view input:** the installed TRELLIS 2 pipeline takes one image (`run` in `trellis2_image_to_3d.py`). It needs a sampler change tested on the GPU, or a multi-view model download.
- **Semantic part segmentation:** only geometric (loose pieces, materials, inward creases, or a box the owner gives). Crease splitting is tested on a clean one-piece mesh only, not on a generated one.
- **Texture brush repaint:** not started.
- **3MF:** geometry only, and read back only by this script.
- **Ground plate:** removed on the real TRELLIS 2 chair (job 20261117-052241-358, preview checked), along with a rug and whatever lay within the plate's thickness. One real model is not proof for every generator.

Status per feature: `features_tripo3d.csv`.
