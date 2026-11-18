"""Optional tiled detail pass AFTER the Real-ESRGAN x4 (upscale.py): SDXL + xinsir/controlnet-tile-sdxl-1.0 (Apache-2.0), img2img at LOW denoise so the
render's geometry and colours stay the same and only fine texture (fabric weave, wood grain, plaster) is sharpened. It must never invent objects:
  * denoise 0.2-0.35 (default 0.28), the tile itself is the ControlNet condition (scale 1.0), neutral prompt that names no object, low guidance;
  * low-frequency lock: the output keeps the INPUT's colours and shapes below ~sigma px and takes only the high-frequency detail from the model;
  * tiles overlap and are feather-blended (no seams); the result has the same size as the input.
usage: detail_upscale.py IN.png OUT.png [--strength 0.28] [--tile 1024] [--overlap 192] [--steps 24] [--crop x,y,w,h] [--compare CMP.png] [--device auto|cuda|cpu]   |   selftest
--crop cuts a region first (for a test); --compare writes a side-by-side (input | output) PNG. Prints one JSON line:
{"ok","out","size","strength","tiles","lowfreq_mean_abs_diff" (0-255, ~0 means colours kept),"detail_gain" (high-frequency energy output / input),"seconds"}.
Callers: detail_upscale_or_none(in, out) -> out path or None when the tool is missing (keep the Real-ESRGAN result). Weights: A:/AI_MODELS/detail_upscale/controlnet-tile-sdxl-1.0
+ the existing SDXL base in A:/SKETCHUP/ArchitectAI Models/ai_models/hf. Run with that ai_models venv python (diffusers 0.43, torch 2.6 cu124); fp16, model CPU offload."""
import argparse, json, os, subprocess, sys, time

ROOT = os.environ.get("ARCHITECT_AI_DETAIL", r"A:\AI_MODELS\detail_upscale")
CN = os.path.join(ROOT, "controlnet-tile-sdxl-1.0")
SDXL = os.environ.get("ARCHITECT_AI_SDXL", r"A:\SKETCHUP\ArchitectAI Models\ai_models\hf\stable-diffusion-xl-base-1.0")
VENV_PY = os.path.join(os.path.dirname(SDXL), "..", ".venv", "Scripts", "python.exe")
PROMPT = "sharp high resolution photograph, fine natural material texture, crisp detail"  # names no object on purpose
NEG = "blurry, noisy, jpeg artifacts, oversharpened, halo, new objects, text, watermark, distorted"


def detail_upscale_or_none(src, dst, strength=0.28):
    if not (os.path.exists(os.path.join(CN, "diffusion_pytorch_model.safetensors")) and os.path.exists(VENV_PY)):
        return None
    try:
        p = subprocess.run([VENV_PY, os.path.abspath(__file__), src, dst, "--strength", str(strength)], capture_output=True, text=True, timeout=3600,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return dst if json.loads(p.stdout.strip().splitlines()[-1]).get("ok") else None
    except Exception:
        return None


def _weights(h, w, ov):
    import numpy as np
    def ramp(n):
        r = np.ones(n, np.float32)
        k = min(ov, n // 2)
        if k > 0:
            r[:k] = np.linspace(0.02, 1, k); r[-k:] = np.minimum(r[-k:], np.linspace(1, 0.02, k))
        return r
    return ramp(h)[:, None] * ramp(w)[None, :]


def _lowpass(a, sigma):
    import cv2
    return cv2.GaussianBlur(a.astype("float32"), (0, 0), sigma)


def run(src, dst, strength=0.28, tile=1024, overlap=192, steps=24, crop=None, compare=None, device="auto", seed=7):
    import cv2, numpy as np, torch
    from PIL import Image
    t0 = time.time()
    assert 0.05 <= strength <= 0.4, "strength is a low denoise: 0.2-0.35 keeps the render's geometry and colours"
    img = cv2.cvtColor(cv2.imread(src, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    if crop:
        x, y, w, h = crop
        img = img[y:y + h, x:x + w].copy()
    H, W = img.shape[:2]
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    from diffusers import ControlNetModel, StableDiffusionXLControlNetImg2ImgPipeline
    cn = ControlNetModel.from_pretrained(CN, torch_dtype=torch.float16 if dev == "cuda" else torch.float32)
    pipe = StableDiffusionXLControlNetImg2ImgPipeline.from_pretrained(SDXL, controlnet=cn, variant="fp16" if dev == "cuda" else None,
                                                                      torch_dtype=torch.float16 if dev == "cuda" else torch.float32)
    pipe.set_progress_bar_config(disable=True)
    if dev == "cuda":
        pipe.enable_model_cpu_offload()
        pipe.vae.enable_tiling()
    else:
        pipe.to(dev)
    tile = min(tile, max(H, W), 1536)
    step = max(64, tile - overlap)
    xs = list(range(0, max(1, W - tile) + 1, step)) or [0]
    ys = list(range(0, max(1, H - tile) + 1, step)) or [0]
    if xs[-1] + tile < W: xs.append(W - tile)
    if ys[-1] + tile < H: ys.append(H - tile)
    acc = np.zeros((H, W, 3), np.float32); wsum = np.zeros((H, W), np.float32); n = 0
    gen = torch.Generator(device="cpu").manual_seed(seed)
    for y0 in ys:
        for x0 in xs:
            tw, th = min(tile, W - x0), min(tile, H - y0)
            t_in = img[y0:y0 + th, x0:x0 + tw]
            pw, ph = (-tw) % 8, (-th) % 8  # SDXL wants multiples of 8
            pin = Image.fromarray(np.pad(t_in, ((0, ph), (0, pw), (0, 0)), mode="reflect"))
            out = pipe(prompt=PROMPT, negative_prompt=NEG, image=pin, control_image=pin, strength=strength, num_inference_steps=steps, guidance_scale=3.5,
                       controlnet_conditioning_scale=1.0, control_guidance_end=1.0, generator=gen).images[0]
            o = np.asarray(out).astype(np.float32)[:th, :tw]
            sig = max(3.0, 0.006 * max(tw, th))  # keep the input's colours/shapes below this scale, take only the detail above it
            o = _lowpass(t_in, sig)[..., :3] + (o - _lowpass(o, sig))
            wgt = _weights(th, tw, overlap // 2)
            acc[y0:y0 + th, x0:x0 + tw] += o * wgt[..., None]; wsum[y0:y0 + th, x0:x0 + tw] += wgt; n += 1
    res = np.clip(acc / np.maximum(wsum, 1e-6)[..., None], 0, 255).astype(np.uint8)
    cv2.imwrite(dst, cv2.cvtColor(res, cv2.COLOR_RGB2BGR))
    if compare:
        cv2.imwrite(compare, cv2.cvtColor(np.concatenate([img, res], 1), cv2.COLOR_RGB2BGR))
    s2 = max(3.0, 0.006 * tile)
    lf = float(np.abs(_lowpass(res, 4 * s2) - _lowpass(img, 4 * s2)).mean())
    hf = lambda a: float((a.astype(np.float32) - _lowpass(a, 1.5)).std())
    return {"ok": True, "out": dst, "size": [W, H], "strength": strength, "tiles": n, "lowfreq_mean_abs_diff": round(lf, 3),
            "detail_gain": round(hf(res) / max(hf(img), 1e-6), 3), "seconds": round(time.time() - t0, 1)}


def selftest():
    import tempfile, cv2, numpy as np
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    d = tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp"))
    yy, xx = np.mgrid[0:384, 0:512]
    base = np.stack([200 - yy * 0.2, 160 + xx * 0.05, 120 + yy * 0.1], -1)
    img = cv2.GaussianBlur(base + np.random.default_rng(1).normal(0, 6, base.shape), (0, 0), 1.2).clip(0, 255).astype(np.uint8)  # a soft upscaled-looking wall
    cv2.rectangle(img, (180, 120), (330, 260), (60, 50, 40), -1)  # one object: must stay one object, in place
    cv2.imwrite(os.path.join(d, "i.png"), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    r = run(os.path.join(d, "i.png"), os.path.join(d, "o.png"), tile=512, overlap=64, steps=20)
    o = cv2.cvtColor(cv2.imread(os.path.join(d, "o.png")), cv2.COLOR_BGR2RGB)
    assert o.shape == img.shape and r["lowfreq_mean_abs_diff"] < 4.0, r
    assert abs(float(o[150:230, 210:300].mean()) - float(img[150:230, 210:300].mean())) < 12 and abs(float(o[20:60, 20:60].mean()) - float(img[20:60, 20:60].mean())) < 12, "object / wall colours moved"
    print("detail_upscale selftest ok", r)


if __name__ == "__main__":
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--strength", type=float, default=0.28)
        ap.add_argument("--tile", type=int, default=1024); ap.add_argument("--overlap", type=int, default=192); ap.add_argument("--steps", type=int, default=24)
        ap.add_argument("--crop"); ap.add_argument("--compare"); ap.add_argument("--device", default="auto")
        a = ap.parse_args()
        try:
            r = run(a.src, a.dst, a.strength, a.tile, a.overlap, a.steps, [int(v) for v in a.crop.split(",")] if a.crop else None, a.compare, a.device)
        except Exception as e:
            r = {"ok": False, "error": str(e)[:300]}
        print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)
