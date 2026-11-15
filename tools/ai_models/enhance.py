"""Realism enhancer: SDXL base 1.0 img2img + SDXL ControlNet (canny, optional depth), low denoise strength.
Licence: CreativeML OpenRAIL++-M (SDXL + ControlNets). Optional, separately installed (~9.6 GB fp16 + ~2.5 GB/ControlNet).
usage: enhance.py --in render.png [--depth depth.png] [--edges edges.png] [--strength 0.25] --out Y
         [--prompt P] [--neg N] [--steps 30] [--work 1280] [--seed 1] [--cn-scale 0.7] [--min-ssim 0.85]
         [--lowvram] [--force]
Refuses to start while another process is using the GPU (renderer) unless --force.
Prints one JSON object (last stdout line), incl. edge_ssim guard. Exit 0 ok, 1 error, 2 GPU busy."""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, HF, gpu_status

DEFAULT_PROMPT = ("photorealistic interior architecture photograph, natural materials, accurate realistic lighting, "
                  "soft global illumination, fine material texture detail, sharp, high quality")
DEFAULT_NEG = "blurry, distorted, warped lines, extra objects, text, watermark, oversaturated, cartoon, deformed"


def canny_map(rgb, lo=100, hi=200):
    import cv2
    return cv2.Canny(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), lo, hi)


def edge_ssim(a_rgb, b_rgb):
    """SSIM between Canny edge maps of two same-size RGB uint8 images; edges thickened (3x3 dilate) and
    softened (gaussian 1.2) so 1-2 px edge jitter is tolerated. Returns (tolerant, raw)."""
    import cv2, numpy as np
    from skimage.metrics import structural_similarity as ssim
    ea, eb = canny_map(a_rgb), canny_map(b_rgb)
    k = np.ones((3, 3), np.uint8)
    soft = lambda e: cv2.GaussianBlur(cv2.dilate(e, k), (0, 0), 1.2)
    return float(ssim(soft(ea), soft(eb), data_range=255)), float(ssim(ea, eb, data_range=255))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--depth")
    ap.add_argument("--edges")
    ap.add_argument("--strength", type=float, default=0.25)
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--neg", default=DEFAULT_NEG)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--work", type=int, default=1280, help="long side (px) the model runs at; result is resized back")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cn-scale", type=float, default=0.7)
    ap.add_argument("--min-ssim", type=float, default=0.85)
    ap.add_argument("--lowvram", action="store_true", help="model CPU offload: slower, ~6 GB VRAM")
    ap.add_argument("--force", action="store_true", help="run even if the GPU is busy")
    a = ap.parse_args()
    try:
        st = gpu_status()
        if not st.get("free", True) and not a.force:
            emit({"ok": False, "tool": "enhance", "error": "gpu_busy", "gpu": st}, 2)
        if not 0.05 <= a.strength <= 0.6:
            raise ValueError("--strength must be 0.05..0.6 (recommended 0.15-0.35)")
        import numpy as np, torch
        from PIL import Image
        from diffusers import (StableDiffusionXLControlNetImg2ImgPipeline, ControlNetModel, AutoencoderKL)
        t0 = time.time()
        im = Image.open(a.inp).convert("RGB")
        W, H = im.size
        s = a.work / max(W, H)
        w, h = max(64, round(W * s / 8) * 8), max(64, round(H * s / 8) * 8)
        work = im.resize((w, h), Image.LANCZOS)
        warr = np.asarray(work)

        ctrl, cimgs, scales = [], [], []
        sdxl = os.path.join(HF, "stable-diffusion-xl-base-1.0")
        cn = lambda n: ControlNetModel.from_pretrained(os.path.join(HF, n), torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
        if a.edges:
            e = Image.open(a.edges).convert("L").resize((w, h), Image.LANCZOS)
        else:
            e = Image.fromarray(canny_map(warr))
        ctrl.append(cn("controlnet-canny-sdxl-1.0")); cimgs.append(e.convert("RGB")); scales.append(a.cn_scale)
        if a.depth:
            ctrl.append(cn("controlnet-depth-sdxl-1.0"))
            cimgs.append(Image.open(a.depth).convert("RGB").resize((w, h), Image.LANCZOS)); scales.append(a.cn_scale)
        pipe = StableDiffusionXLControlNetImg2ImgPipeline.from_pretrained(
            sdxl, controlnet=ctrl if len(ctrl) > 1 else ctrl[0], torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
        if a.lowvram:
            pipe.enable_model_cpu_offload()
        else:
            pipe.to("cuda")
        pipe.vae.enable_tiling()
        torch.cuda.reset_peak_memory_stats()
        t1 = time.time()
        g = torch.Generator("cuda" if not a.lowvram else "cpu").manual_seed(a.seed)
        res = pipe(prompt=a.prompt, negative_prompt=a.neg, image=work,
                   control_image=cimgs if len(cimgs) > 1 else cimgs[0],
                   controlnet_conditioning_scale=scales if len(scales) > 1 else scales[0],
                   strength=a.strength, num_inference_steps=a.steps, guidance_scale=5.0, generator=g).images[0]
        gen_s = time.time() - t1
        vram = round(torch.cuda.max_memory_allocated() / 2**20)
        out = res.resize((W, H), Image.LANCZOS)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        out.save(a.out)
        tol, raw = edge_ssim(np.asarray(im), np.asarray(out))
        emit({"ok": True, "tool": "enhance", "model": "sdxl-base-1.0+controlnet", "in": a.inp, "out": a.out,
              "size": [W, H], "work_size": [w, h], "strength": a.strength, "steps": a.steps, "seed": a.seed,
              "controlnets": ["canny"] + (["depth"] if a.depth else []),
              "edge_ssim": round(tol, 4), "edge_ssim_raw": round(raw, 4), "min_ssim": a.min_ssim,
              "guard_pass": tol >= a.min_ssim, "seconds_total": round(time.time() - t0, 1),
              "seconds_generate": round(gen_s, 1), "vram_peak_mb": vram, "lowvram": a.lowvram})
    except Exception as e:
        emit({"ok": False, "tool": "enhance", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
