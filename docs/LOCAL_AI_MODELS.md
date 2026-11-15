# Local AI models (hybrid renderer)

Approved by the owner, 15 Nov 2026. Everything lives on A: (never C:). Not committed.

- Root: `A:\SKETCHUP\ArchitectAI Models\ai_models\`
- Python (dedicated venv, torch 2.6.0+cu124, diffusers 0.43, transformers 5.23, opencv-headless):
  `A:\SKETCHUP\ArchitectAI Models\ai_models\.venv\Scripts\python.exe`
  FurniMaker's venv (transformers 4.46.3) was not touched; its import was re-tested OK.
- Scripts: `tools\ai_models\` in the repo (`upscale.py`, `enhance.py`, `vision.py`, `models.py`, `_common.py`).
- Manifest: `A:\SKETCHUP\ArchitectAI Models\ai_models\manifest.json` (name, file, sha256, size, licence, source, installed, device, per-file published-hash check).
- Override root with env `ARCHITECT_AI_MODELS`.

Call every CLI as `"<venv python>" "<repo>\tools\ai_models\<script>.py" args`. Each prints human noise on stderr and
exactly one JSON object as the **last stdout line**. Exit codes: 0 ok, 1 error (`{"ok":false,"error":...}`), 2 GPU busy (enhance only).

## Installed

| Model | Role | Size | Licence | Source | sha256 |
|---|---|---|---|---|---|
| Real-ESRGAN x4plus | A. upscaler | 63.9 MB | BSD-3-Clause | github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth | `4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1` (no published checksum; recorded from the official download, identical to FurniMaker's copy) |
| SDXL base 1.0 (fp16 unet, 2 text encoders, vae) | B. enhancer | 6.46 GB | CreativeML OpenRAIL++-M | huggingface.co/stabilityai/stable-diffusion-xl-base-1.0 (ungated) | all 4 files match HF-published LFS sha256 |
| ControlNet canny SDXL 1.0 fp16 | B. structure | 2.33 GB | OpenRAIL++-M | huggingface.co/diffusers/controlnet-canny-sdxl-1.0 (ungated) | matches HF-published |
| ControlNet depth SDXL 1.0 fp16 | B. structure | 2.33 GB | OpenRAIL++-M | huggingface.co/diffusers/controlnet-depth-sdxl-1.0 (ungated) | matches HF-published |
| Depth Anything V2 **Small** | C. depth | 94.6 MB | Apache-2.0 | huggingface.co/depth-anything/Depth-Anything-V2-Small-hf | matches HF-published |

Edges: OpenCV Canny (BSD-3 / Apache-2.0 for opencv >= 4.5), no model file.
OpenRAIL++ is permissive incl. commercial use, with use-based restrictions (no illegal/harmful use); outputs are the user's. Keep the licence notice if models are redistributed (do not redistribute without that).

## CLIs

### upscale.py (A, always available offline)
```
upscale.py --in FILE|DIR --out FILE|DIR --scale 2|4 [--tile 512] [--pad 24] [--device auto|cuda|cpu] [--fp32]
```
Folder in = batch (model loaded once; outputs `<name>.png` in the out folder). Tiled with `--pad` px overlap that is discarded (no seams); `--tile 0` = single pass. fp16 on CUDA; `--device cpu` (or no CUDA) = fp32 CPU fallback. Alpha preserved. 2x = 4x network then antialiased bicubic downscale.
```
{"ok":true,"tool":"upscale","model":"RealESRGAN_x4plus","in":..,"out":..,"in_size":[w,h],"out_size":[w,h],"count":1,"results":[{in,out,in_size,out_size}],
 "scale":2,"tile":512,"pad":24,"device":"cuda","fp16":true,"seconds":9.26,"vram_peak_mb":2638}
```
Measured (RTX 3080 Ti Laptop, GPU idle, tile 512, includes model load, PNG write):

| Job | Time | VRAM peak |
|---|---|---|
| 1080p -> 4K (x2), GPU | 9.3 s | 2.6 GB |
| 4K -> 8K (x2, tiled), GPU | 35.6 s | 2.6 GB |
| 1080p -> 8K (x4), GPU (measured while SketchUp/Ollama shared the GPU) | 17.2 s | 2.6 GB |
| 1080p -> 4K (x2), CPU fp32, tile 256 | 684 s | - |

Look: lines/edges are cleaned (jaggies gone, crisp), flat shading stays flat. It softens fine procedural noise (wall plaster texture is smoothed), so it adds no new material detail.

### vision.py (C, depth + edges)
```
vision.py depth --in X --out depth.png [--device auto|cuda|cpu]   -> 8-bit, near = bright (relative depth)
vision.py edges --in X --out edges.png [--lo 100 --hi 200]        -> Canny, white on black
```
JSON: `{"ok":true,"tool":"depth","model":"Depth-Anything-V2-Small","out":..,"size":[w,h],"device":"cuda","seconds":..}` (edges: no model/device). Edges 0.3 s at 1080p. Depth ~37 s at 1080p measured with SketchUp/Ollama sharing the GPU (first-call model load dominated); expect a few seconds when idle (not re-timed).

### enhance.py (B, optional, GPU-heavy)
```
enhance.py --in render.png --out Y [--depth depth.png] [--edges edges.png] [--strength 0.25] [--prompt P] [--neg N]
           [--steps 30] [--work 1280] [--seed 1] [--cn-scale 0.7] [--min-ssim 0.85] [--lowvram] [--force]
```
SDXL img2img + canny ControlNet (canny taken from `--edges`, else computed from the input) and, if `--depth` is given, a depth ControlNet. Runs at `--work` px long side, result Lanczos-resized to the input size. `--strength` 0.05-0.6 (use 0.15-0.35). **Never loads while the GPU is busy**: it samples nvidia-smi utilisation for ~3 s and exits with code 2 and `{"ok":false,"error":"gpu_busy","gpu":{...}}` if >= 30 % (a renderer is working); `--force` overrides. The caller must retry later, and must not call it during a Blender/SketchUp/V-Ray render. `--lowvram` = model CPU offload (peak ~8 GB canny / ~10.5 GB canny+depth, slower).
```
{"ok":true,"tool":"enhance","model":"sdxl-base-1.0+controlnet","in":..,"out":..,"size":[1920,1080],"work_size":[1280,720],
 "strength":0.35,"steps":30,"seed":1,"controlnets":["canny","depth"],
 "edge_ssim":0.9291,"edge_ssim_raw":0.9014,"min_ssim":0.85,"guard_pass":true,
 "seconds_total":60.3,"seconds_generate":17.7,"vram_peak_mb":14765,"lowvram":false}
```
Guard: SSIM of Canny edge maps (input vs output at input size; edges dilated 3x3 and blurred sigma 1.2 so 1-2 px jitter is tolerated). `edge_ssim` is the one to test; `guard_pass` compares it with `--min-ssim`. Calibration on the test render: ESRGAN round trip 0.973, enhanced 0.93, same image shifted 6 px 0.81, a different camera view of the same room 0.76. So 0.85 passes faithful output and fails real drift. If `guard_pass` is false the caller should discard the output and keep the plain render/upscale.

Measured, 1080p living-room render (model_photo_1920x1080_071747.png), seed 1, 30 steps, work 1280x720:

| Run | Time (generate / total) | VRAM peak | edge_ssim |
|---|---|---|---|
| s=0.25 canny, lowvram, GPU shared with SketchUp + Ollama | 207 s / 218 s | 8.0 GB | 0.932 |
| s=0.25 canny+depth, lowvram, GPU idle | 49.7 s / 59.2 s | 10.5 GB | 0.932 |
| s=0.35 canny+depth, full on GPU, GPU idle | 17.7 s / 60.3 s | 14.8 GB | 0.929 |

(Total includes ~40 s loading 11 GB of weights.) For comparison the upscaler does the same image in 9 s with 2.6 GB. Use `--lowvram` whenever anything else holds VRAM (Ollama keeps ~8 GB resident when loaded); full mode needs ~15 GB free.

Look (read the images): architecture, camera, furniture, TV, rug and edges are preserved. Gains: floor gets believable gloss/reflection, marble table veining and wood read more natural, SketchUp outline look is softened. Losses: it flattens the plaster-wall texture and the sofa fabric, drifts wall colour slightly warmer, and drops fine line weight. At 0.25-0.35 it is a mild "photo-ification", not a transformation; it does not add detail the way the upscaler adds resolution. For final output the expected pipeline is enhance (at work res) then upscale.py x2.

### models.py
```
models.py status [--verify]   # JSON: per-model installed/size/licence/device/problems, gpu {util_pct, mem_used_mb, procs, free}, gpu_free
models.py scan                # re-hash files, compare with Hugging Face published sha256, rewrite manifest.json
```
`status` checks file existence and size (fast); `--verify` re-hashes sha256 (about 1 min for the SDXL set). `gpu_free` is true when sampled utilisation is under 30 %.

## C. Candidates investigated (not installed unless listed above)

| Model | Use | Size | Licence | Verdict |
|---|---|---|---|---|
| Depth Anything V2 Small | depth | 95 MB | Apache-2.0 | **installed** |
| Depth Anything V2 Base/Large/Giant | depth | 372 MB+ | CC-BY-NC-4.0 | skipped: non-commercial |
| SAM 2.1 hiera-tiny (facebook/sam2.1-hiera-tiny) | segmentation (instances/masks) | 149 MB | Apache-2.0 | candidate, ungated, not installed (not requested by renderer yet) |
| MobileSAM / SAM ViT-base | segmentation | 39 / 358 MB | Apache-2.0 | candidate |
| UperNet ConvNeXt-tiny ADE20K (openmmlab/upernet-convnext-tiny) | semantic: wall/floor/ceiling/door/window | 230 MB | MIT code+weights, but trained on ADE20K whose data terms are research-oriented | candidate; check dataset terms before commercial use |
| SegFormer-B0 ADE20K (nvidia) | semantic, tiny | 14 MB | NVIDIA "other" (non-commercial) | skipped |
| Mask2Former swin-tiny ADE (facebook) | semantic/panoptic | 181 MB | "other" (CC-BY-NC for weights) | skipped |
| CLIP ViT-B/32 (openai) | zero-shot material ID | 577 MB | MIT (untagged on HF) | over 500 MB limit; DINOv2-small (Apache-2.0, 84 MB) is a lighter option for image comparison / similarity |
| LPIPS / SSIM (scikit-image) | image comparison | - | BSD | SSIM already used by the guard |
| lllyasviel/Annotators (HED, MLSD, normals...) | edges/lines | 3.5 GB | "other" | skipped (large, unclear) |

Structural preservation is covered today by: Canny + depth ControlNets, low strength, and the edge-SSIM guard.

## Skipped / not done
- No gated model was needed; nothing requiring login or licence click-through was touched.
- Segmentation and material-ID models not installed (no renderer call needs them yet; list above).
- Depth idle timing not re-measured; hybrid-renderer integration (render_ai.rb / render_ai.py) is another agent's work.
- Real-ESRGAN publishes no checksum; sha256 above is what the official release returned (the first two curl attempts were interrupted by timeouts and resumed; the final hash matches the pre-existing FurniMaker copy).
