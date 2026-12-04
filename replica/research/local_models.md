# Local models for RTX 3080 Ti Laptop 16 GB (Windows, torch 2.6/cu124, diffusers 0.43)

Method: HF model cards fetched via Obscura plus HF API and web search. Sizes are HF repo `usedStorage` (whole repo, often several precisions, so an upper bound), except LoRA files, which are exact. "NOT VERIFIED" marks facts I could not confirm from a primary page. No 3080 Ti benchmarks were found for any video model; expect slower than the 4090 figures quoted.
Caveats: Windows needs no flash-attn (use sdpa). Diffusers 0.43 is newer than every minimum below.

## 1. Image-to-video (and first/last frame)

| Model | ID / URL | Licence (commercial?) | Size on disk | Documented VRAM / 16 GB? | Speed | diffusers class, min version | Architecture notes |
|---|---|---|---|---|---|---|---|
| Wan2.2 TI2V-5B (text+image, 720p 24fps, 121 frames) | Wan-AI/Wan2.2-TI2V-5B-Diffusers https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers | Apache-2.0, commercial OK | repo ~34 GB (bf16 DiT ~10 GB, T5 ~11 GB, VAE). FP8 mirror: unsloth/Wan2.2-TI2V-5B-FP8 | Card: "at least 24 GB (4090)" with --offload_model --convert_model_dtype --t5_cpu. 16 GB should work with `enable_model_cpu_offload()`/T5 on CPU and VAE tiling; one diffusers issue (https://github.com/huggingface/diffusers/issues/12097) reports a late-denoise VRAM spike 8 to 26 GB without care. Likely OK at 832x480, risky at 1280x704. | No 3080 figure; the card's time/VRAM table is an image I could not read. | `WanPipeline` (handles I2V via image arg per card; 0.35+). Requires `AutoencoderKLWan` fp32 VAE. | Best quality-per-VRAM open I2V; good for camera moves, foliage, water, people. Highest-priority pick. |
| Wan2.1 I2V-14B-480P | Wan-AI/Wan2.1-I2V-14B-480P-Diffusers https://huggingface.co/Wan-AI/Wan2.1-I2V-14B-480P-Diffusers | Apache-2.0, OK | ~90 GB repo (fp32 shards); real need is ~28 GB bf16 + T5 11 GB | 14B bf16 does not fit; needs offload (--offload_model) or fp8/GGUF Q4-Q6 (NOT VERIFIED for diffusers). Slow, RAM heavy (~48 GB+). | Card quotes 1.3B T2V: 5 s 480p ~4 min on a 4090; 14B much slower. | `WanImageToVideoPipeline` (0.33+) | Strong but heavy; skip unless 5B quality is insufficient. |
| Wan2.1 FLF2V-14B-720P (first+last frame) | Wan-AI/Wan2.1-FLF2V-14B-720P-Diffusers https://huggingface.co/Wan-AI/Wan2.1-FLF2V-14B-720P-Diffusers | Apache-2.0 | ~90+ GB repo (size API call failed) | Same as I2V-14B: only with offload/quant, very slow at 720p | no data | `WanImageToVideoPipeline(image=first, last_image=last)` (0.34 docs https://huggingface.co/docs/diffusers/v0.34.0/en/api/pipelines/wan) | Day-to-night, empty-to-furnished morphs. Heavy; try LTX keyframe conditioning first. |
| LTX-Video 0.9.8 13B distilled (+fp8) | Lightricks/LTX-Video-0.9.8-13B-distilled https://huggingface.co/Lightricks/LTX-Video-0.9.8-13B-distilled | "other": LTX open-weights licence (free commercial use below a revenue threshold; text of threshold NOT VERIFIED, read LICENSE before shipping) | repo ~48 GB (13B bf16 ~26 GB; fp8 ~13 GB file) | Card says "Faster, less VRAM"; fp8 variants exist. 16 GB: fp8 13B plus offload plausible, NOT VERIFIED | Card: real-time 30 fps 1216x704 on high-end GPU; distilled needs few steps | `LTXConditionPipeline` (+`LTXLatentUpsamplePipeline`); `LTXImageToVideoPipeline` for older; 0.33+ | Fast; supports multiple conditioning frames (start AND end keyframes via `LTXVideoCondition`). Motion weaker than Wan, more artefacts on people. |
| LTX-Video 2B 0.9.6 distilled | Lightricks/LTX-Video (https://huggingface.co/Lightricks/LTX-Video) | same family licence | 2B bf16 ~4-6 GB + T5 | Comfortable on 16 GB, no offload | Card: "15x faster, real-time capable", no CFG | `LTXImageToVideoPipeline`/`LTXConditionPipeline` | Cheapest preview-quality motion. Best quick drafts. |
| CogVideoX-5B-I2V | THUDM/CogVideoX-5b-I2V https://huggingface.co/THUDM/CogVideoX-5b-I2V | CogVideoX licence (model weights: free commercial under conditions; NOT VERIFIED) | ~20 GB repo | Card: diffusers BF16 from 5 GB with `enable_sequential_cpu_offload` + VAE tiling/slicing; 15 GB "multi-GPU"; fits 16 GB | A100 ~180 s/50 steps; 3080 Ti with offload several-fold slower. 720x480, 49 frames, 8 fps | `CogVideoXImageToVideoPipeline` (0.30.3+) | Older, 6 s clips at 8 fps, lower realism. Fallback only. |
| HunyuanVideo-I2V | tencent/HunyuanVideo-I2V https://huggingface.co/tencent/HunyuanVideo-I2V | Tencent Hunyuan community licence (excludes EU/UK/Korea; not Apache) | very large (HunyuanVideo 13B+) | Card minimum 60 GB (720p), 79 GB (360p) | n/a | HunyuanVideo diffusers pipelines exist; I2V diffusers support NOT VERIFIED | Does NOT fit 16 GB realistically. Reject. |
| FramePack (F1) | lllyasviel/FramePack_F1_I2V_HY_20250503 https://github.com/lllyasviel/FramePack | Apache-2.0 | ~25.7 GB repo plus >30 GB total auto-download (HunyuanVideo base) | README: min 6 GB, laptop GPUs OK; RTX 30/40/50 | 4090: 2.5 s/frame (1.5 with teacache); 3070 Ti/3060 laptop 4-8x slower. A 3080 Ti laptop is maybe 3-5x slower than 4090 | Own Gradio repo, not a stock diffusers pipeline | Long clips (up to 60 s) at 30 fps, I2V only, motion is conservative/drifty on architecture; slow. Third choice. |

First/last frame summary: Wan2.1-FLF2V-14B (heavy) or LTX conditioning (light). No small dedicated FLF model verified.

## 2. SDXL inpainting / outpainting

| Option | ID / URL | Licence | Size | VRAM | Speed | diffusers | Notes |
|---|---|---|---|---|---|---|---|
| Dedicated SDXL inpaint | diffusers/stable-diffusion-xl-1.0-inpainting-0.1 https://huggingface.co/diffusers/stable-diffusion-xl-1.0-inpainting-0.1 | CreativeML OpenRAIL++-M, commercial OK | UNet fp16 ~5 GB (repo 20.8 GB all precisions; download only fp16 variant) | ~8-10 GB fp16, fine on 16 GB | 1024px, 15-30 steps, strength 0.99 (card) | `AutoPipelineForInpainting` -> `StableDiffusionXLInpaintPipeline` (0.21+) | Trained from SDXL base: good for objects, not tuned to RealVis/Juggernaut style. Match style by compositing at the end. |
| Existing checkpoints via inpaint pipeline | RealVisXL V5 / Juggernaut XL v9 loaded into `StableDiffusionXLInpaintPipeline.from_pipe` (no download) | as each checkpoint (check CivitAI/HF cards) | 0 | same as SDXL | same | same | Works with strength <~0.85 (non-inpaint UNet, 4-ch), poorer edge blend than dedicated. Pair with ControlNet. |
| ControlNet-union promax inpaint/outpaint | xinsir/controlnet-union-sdxl-1.0 (already installed) | Apache-2.0 | 0 extra | +~2.5 GB | like ControlNet | `StableDiffusionXLControlNetUnionInpaintPipeline` / `...UnionImg2ImgPipeline` (0.32+). Pass `control_mode` index for inpaint/outpaint from the card | Union pipeline accepts mask; best no-download route. Check which promax checkpoint ids map to inpaint modes before relying on it (NOT VERIFIED here). |

Recommendation: no download needed to start; add the dedicated SDXL-inpaint fp16 UNet (~5 GB) as quality baseline and compare.

## 3. Fast text-to-image

| Model | ID / URL | Licence | Size | VRAM | Speed | diffusers | Notes |
|---|---|---|---|---|---|---|---|
| SDXL-Lightning LoRA (2/4/8 step) | ByteDance/SDXL-Lightning https://huggingface.co/ByteDance/SDXL-Lightning | OpenRAIL++, OK | LoRAs 394 MB each; full UNets ~5 GB | same as SDXL | 4 steps (vs 25-30) | `load_lora_weights` + `EulerDiscreteScheduler(timestep_spacing="trailing")`, any diffusers | LoRA applies to RealVis/Juggernaut; quality dip, low CFG. Cheap win. |
| Hyper-SDXL LoRA (1/2/4/8, CFG-preserved 8/12) | ByteDance/Hyper-SD https://huggingface.co/ByteDance/Hyper-SD | repo licence field absent in API; treat as OpenRAIL++ following base, NOT VERIFIED | LoRAs 787 MB each | same | 4-8 steps; CFG-LoRA keeps negative prompts and ControlNet use | any diffusers; use TCD/DDIM per card | The CFG-preserved 8-step LoRA works better with ControlNet than Lightning. |
| FLUX.1-schnell | black-forest-labs/FLUX.1-schnell https://huggingface.co/black-forest-labs/FLUX.1-schnell | Apache-2.0, OK | 12B DiT ~24 GB bf16 + T5 ~9.5 GB (repo 58 GB) | bf16 does not fit; fp8/nf4 (bitsandbytes via `PipelineQuantizationConfig`) + `enable_model_cpu_offload()` fits 16 GB | 1-4 steps; no 3080 Ti diffusers figure found | `FluxPipeline` (0.30+); ControlNet via `FluxControlNetPipeline` (needs new Flux ControlNets, not the installed SDXL ones) | Realistic as a quality jump but ControlNet/IP-Adapter ecosystem differs from SDXL. Gated (accept terms). |
| FLUX.1-dev | black-forest-labs/FLUX.1-dev https://huggingface.co/black-forest-labs/FLUX.1-dev | FLUX.1-dev Non-Commercial licence; outputs may be used commercially per card, weights not | 12B, ~24 GB | nf4/fp8 + offload fits | ~20-30 steps; one forum report of 20 min for 512px nf4 on 3090 is a misconfig warning | `FluxPipeline` | Licence risk for a shipped tool. Prefer schnell. |
| SD3.5 Medium (2.5B) | stabilityai/stable-diffusion-3.5-medium https://huggingface.co/stabilityai/stable-diffusion-3.5-medium | Stability Community Licence: free commercial under $1M annual revenue | ~5 GB DiT + encoders (repo 36 GB) | ~10 GB; fits 16 GB | 40 steps | `StableDiffusion3Pipeline` (0.30+); SD3 ControlNets exist | Fits easily; image quality for architecture not clearly above RealVis. Low priority. |
| SD3.5 Large (8B) | stabilityai/stable-diffusion-3.5-large | same licence | ~16 GB bf16 | needs nf4/offload | slow | `StableDiffusion3Pipeline` | Not worth it on this GPU. |

Realistic: Lightning/Hyper LoRAs (do first), FLUX.1-schnell nf4 (optional, separate ecosystem). Skip FLUX dev, SD3.5 Large.

## 4. Relighting / day-to-night

| Model | ID / URL | Licence | Size | VRAM | diffusers | Notes |
|---|---|---|---|---|---|---|
| IC-Light V1 SD1.5 (fc, fcon, fbc) | lllyasviel/ic-light https://huggingface.co/lllyasviel/ic-light, code https://github.com/lllyasviel/IC-Light | Code Apache-2.0; weights are SD1.5-derived (likely CreativeML OpenRAIL-M per third-party sources, NOT VERIFIED on card) | 3 files, repo 5.2 GB total (fc alone ~1.7 GB) | ~6-8 GB, fits | Not a stock diffusers pipeline; official repo uses diffusers modules with custom UNet patch (gradio_demo.py) | SD1.5 only; no SDXL IC-Light released (HF discussion #2 still open). V2 (Flux) is online-only/non-commercial. Needs a foreground matting step (the repo uses BRIA RMBG 1.4 which is non-commercial; swap BiRefNet). Works best on objects/people; for whole interiors results are modest. |
| Alternatives | SDXL img2img + canny/depth ControlNet-union with a "night, warm lights" prompt (no download) | as base | 0 | fits | existing | Pragmatic day-to-night path: low strength img2img at 0.45-0.6 with depth+canny control keeps the geometry. Recommended before adding IC-Light. |

## 5. Multi-view consistency for renders (no new weights needed)
- IP-Adapter SDXL vit-h (installed): feed the first approved render as the reference image at scale 0.5-0.8 for all other views; add depth/canny ControlNet-union from the SketchUp view per camera.
- Fixed seed + identical prompt/material text + same checkpoint/LoRA; low img2img strength (0.35-0.5) from the SketchUp viewport render rather than text-to-image.
- Multi-reference IP-Adapter (several images with weights) for material/palette lock; per-region IP-Adapter masks supported in diffusers (`ip_adapter_masks`).
- "Reference-only" style attention sharing is an A1111 feature; in diffusers use mutual self-attention community pipelines (NOT VERIFIED), so prefer IP-Adapter.
- Whole-room consistency via a video model: Wan/LTX I2V orbit and pick frames (heavy, drifts).

## Recommendation (download order, this hardware)
1. SDXL-Lightning 4-step LoRA + Hyper-SDXL 8-step CFG LoRA: 0.4 + 0.8 = **1.2 GB**. Big speed win, zero risk.
2. Wan2.2-TI2V-5B-Diffusers (bf16 only, skip fp32 duplicates): about **20-24 GB** (verify with `allow_patterns`; repo total 34 GB). The one I2V model worth having; test 832x480 first with CPU offload.
3. LTX-Video 2B 0.9.6 distilled (fast drafts + start/end keyframes): about **6-8 GB** incl. T5 (shared text encoder with other models is not guaranteed).
4. diffusers/stable-diffusion-xl-1.0-inpainting-0.1 fp16 UNet only: **~5 GB** (try existing checkpoints and union-inpaint first, may be unnecessary).
5. Optional: IC-Light fc (1.7 GB) only if relighting people/objects; FLUX.1-schnell nf4 (~17 GB) only if SDXL quality is the limit.

Total for items 1-4: roughly **33-38 GB**. Skip: HunyuanVideo-I2V (60 GB VRAM), Wan 14B variants, FLUX dev (licence), SD3.5 Large, FramePack (slow, 55+ GB total).
Not verified: all per-3080 Ti speeds, exact downloaded sizes after allow_patterns, LTX/CogVideoX licence thresholds, controlnet-union inpaint mode ids. Run a 5-minute local smoke test before committing to a model.
