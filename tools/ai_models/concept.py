"""Concept: a design brief (words) to concept images on the local GPU (SDXL), with an optional style reference (IP-Adapter style
layers: mood and palette only), three modes (best = 40 steps + 2K), eight aspect ratios and HD upscale to 2K / 4K. Operations (--op):
  text    words to new images
  image   a picture (SketchUp view, sketch, photo, earlier result) redrawn from the brief; --keep holds its lines (ControlNet union,
          canny) and --strength sets how far it may move (low strength + keep = variations of a result)
  fill    only the white part of --mask redrawn from the brief (replace a material, add or change an object); the rest is untouched
          apart from a soft seam (under 20 px) that blends the edge
  extend  the picture widened / heightened to --aspect, the new margin painted to match (outpainting); the original is untouched
  remove  the white part of --mask erased and the background behind rebuilt (LaMa, tools/ai_models/inpaint.py); no brief needed
  tile    words to a seamless material picture (1024 px, wraps round with no join: circular convolutions); seam_ratio measured
  upscale the picture made larger (Real-ESRGAN, repeated 2x passes) to --hd 2k | 4k | 8k long side; no brief needed

usage: concept.py --brief "..." --out-dir DIR [--presets id,id] [--discipline architecture|interior|landscape|urban|product]
         [--aspect 16:9] [--mode fast|balanced|best] [--hd none|2k|4k|8k] [--count 2] [--seed 1] [--style-ref img] [--style-scale 0.6]
         [--checkpoint auto|NAME] [--status status.json] [--job job.json] [--force] [--list-presets]
Prints one JSON object (last stdout line). Exit 0 ok, 1 error, 2 GPU busy.
The preset vocabulary is ARCHITECT AI's own (short phrases), not any other product's library."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _common import emit, gpu_status, take_gpu_lock, release_gpu_lock, write_status, load_job, step_guard

ASPECTS = {"1:1": (1024, 1024), "4:3": (1152, 896), "3:4": (896, 1152), "3:2": (1216, 832), "2:3": (832, 1216),
           "16:9": (1344, 768), "9:16": (768, 1344), "21:9": (1536, 640)}
MODES = {"fast": dict(steps=20, cfg=5.0), "balanced": dict(steps=30, cfg=6.0),
         "best": dict(steps=40, cfg=6.0, hd="2k")}  # best: more steps + at least 2K (an SDXL pass above ~1.3 MP spills 16 GB VRAM)
DISCIPLINES = {
    "architecture": "architectural concept visualisation of a building",
    "interior": "interior design concept visualisation",
    "landscape": "landscape architecture concept visualisation",
    "urban": "urban design and masterplan concept visualisation",
    "product": "product and furniture design concept visualisation",
}
# id -> (category, phrase). Categories: style, light, weather, view, mood, material, place.
PRESETS = {
    "photo": ("style", "photorealistic architectural photograph, sharp, natural colours"),
    "watercolour": ("style", "loose watercolour concept sketch, soft washes, white paper"),
    "pencil": ("style", "hand-drawn pencil concept sketch, confident linework, light hatching"),
    "marker": ("style", "architect marker rendering, bold strokes, limited palette"),
    "clay": ("style", "white clay massing model render, soft studio light"),
    "collage": ("style", "architectural collage, cut-out textures, flat composition"),
    "diagram": ("style", "clean axonometric diagram, flat colours, thin lines, white background"),
    "cinematic": ("style", "cinematic still, anamorphic lens, filmic grade"),
    "dawn": ("light", "soft dawn light, pale sky"),
    "noon": ("light", "bright midday sun, crisp shadows"),
    "golden": ("light", "golden hour, warm low sun, long shadows"),
    "dusk": ("light", "blue hour dusk, warm interior lights glowing"),
    "night": ("light", "night scene, artificial lighting, deep sky"),
    "overcast": ("light", "soft overcast daylight, even shadows"),
    "rain": ("weather", "light rain, wet reflective ground"),
    "fog": ("weather", "morning mist, atmospheric depth"),
    "snow": ("weather", "fresh snow cover"),
    "monsoon": ("weather", "monsoon clouds, lush wet greenery"),
    "eye": ("view", "eye-level view, human perspective"),
    "aerial": ("view", "aerial bird's-eye view"),
    "worm": ("view", "low worm's-eye view looking up"),
    "section": ("view", "sectional perspective cut through the building"),
    "closeup": ("view", "detail close-up of materials and joints"),
    "wide": ("view", "wide establishing shot with context"),
    "calm": ("mood", "calm, serene, minimal"),
    "lively": ("mood", "lively, people, everyday activity"),
    "luxury": ("mood", "refined luxury, rich materials"),
    "raw": ("mood", "raw and honest, brutalist character"),
    "playful": ("mood", "playful, colourful, light-hearted"),
    "biophilic": ("mood", "biophilic, abundant plants, natural light"),
    "timber": ("material", "warm timber"),
    "concrete": ("material", "exposed board-formed concrete"),
    "brick": ("material", "handmade brick"),
    "stone": ("material", "natural stone"),
    "glass": ("material", "glass and slender steel"),
    "terracotta": ("material", "terracotta and lime plaster"),
    "tropical": ("place", "tropical setting, palms and dense planting"),
    "desert": ("place", "arid desert setting"),
    "waterfront": ("place", "waterfront setting with reflections"),
    "dense_city": ("place", "dense city street context"),
    "hillside": ("place", "hillside site with terraces"),
    "indian": ("place", "Indian context, jaali screens, courtyards, local materials"),
}
NON_PHOTO = {"watercolour", "pencil", "marker", "collage", "diagram"}
QUALITY = "high quality, detailed, coherent architecture, correct perspective"
NEG = ("blurry, lowres, distorted perspective, warped lines, deformed, duplicate, text, watermark, logo, signature, "
       "oversaturated, jpeg artifacts, cropped")


def build_prompt(brief, presets, discipline):
    bad = [p for p in presets if p not in PRESETS]
    if bad:
        raise ValueError("unknown preset(s): " + ", ".join(bad))
    parts = [DISCIPLINES.get(discipline, DISCIPLINES["architecture"]), brief.strip()]
    parts += [PRESETS[p][1] for p in presets]
    if not presets or not any(PRESETS[p][0] == "style" for p in presets):
        parts.append(PRESETS["photo"][1])
    parts.append(QUALITY)
    return ", ".join(x for x in parts if x)


LONG_SIDE = {"2k": 2048, "4k": 3840, "8k": 7680}


def pick_hd(asked, mode):
    """the output size: what was asked, but at least the mode's own (best = 2K); never less than was asked."""
    order = ["none"] + list(LONG_SIDE)
    return max(asked, MODES[mode].get("hd", "none"), key=order.index)


def upscale_to(img, long_side, max_passes=4):
    """Real-ESRGAN 2x passes (the model loaded once) until the long side reaches long_side, then an exact resize down to it
    (one pass is not enough for 8K from an SDXL-size picture). Raises when the picture is too small to get there."""
    import math
    import numpy as np, torch
    from PIL import Image
    import upscale as U
    passes = max(0, math.ceil(math.log2(long_side / max(img.size)))) if max(img.size) < long_side else 0
    if passes > max_passes:
        raise ValueError(f"the picture is {max(img.size)} px long: too small to reach {long_side} px ({passes} doublings; at most {max_passes})")
    if passes:
        m = U.load_model("cuda", True)
        for _ in range(passes):
            img = Image.fromarray(U.upscale_array(np.asarray(img.convert("RGB")), m, "cuda", True, 2, 512, 24))
        del m
        torch.cuda.empty_cache()
    s = long_side / max(img.size)
    return img.resize((round(img.size[0] * s), round(img.size[1] * s)), Image.LANCZOS) if s < 1 else img


def fit_mp(W, H, mp=1.05e6, step=8):
    """a work size near mp pixels with the picture's own proportions (SDXL works best near one megapixel)."""
    import math
    k = math.sqrt(mp / (W * H))
    return max(step * 64 // 8, round(W * k / step) * step), max(step * 64 // 8, round(H * k / step) * step)


def paste_back(orig, gen, mask, feather=6):
    """the generated picture only where the mask is white (soft edge); every other pixel is the original's."""
    from PIL import Image, ImageFilter
    gen = gen.resize(orig.size, Image.LANCZOS)
    m = mask.convert("L").resize(orig.size, Image.BILINEAR).point(lambda v: 255 if v > 127 else 0)
    soft = m.filter(ImageFilter.MaxFilter(2 * feather + 1)).filter(ImageFilter.GaussianBlur(feather))
    return Image.composite(gen, orig, soft)


def extend_canvas(img, aspect):
    """the picture centred on a canvas of the target aspect: (canvas pre-filled from its edges, mask of the new margin, box of the original)."""
    import cv2, numpy as np
    from PIL import Image
    W, H = img.size
    a, b = map(float, aspect.split(":"))
    r = a / b
    CW, CH = (max(W, round(H * r)), H) if W / H < r else (W, max(H, round(W / r)))
    if (CW, CH) == (W, H):
        raise ValueError(f"the picture is already {aspect} or wider in that direction: choose another aspect to extend to")
    x0, y0 = (CW - W) // 2, (CH - H) // 2
    canvas = np.zeros((CH, CW, 3), np.uint8)
    canvas[y0:y0 + H, x0:x0 + W] = np.asarray(img.convert("RGB"))
    hole = np.full((CH, CW), 255, np.uint8)
    hole[y0:y0 + H, x0:x0 + W] = 0
    k = min(1.0, 640 / max(CW, CH))  # a rough start, so the margin is not black: filled small, then scaled up (fast)
    sw, sh = max(8, round(CW * k)), max(8, round(CH * k))
    small = cv2.inpaint(cv2.resize(canvas, (sw, sh), interpolation=cv2.INTER_AREA), cv2.resize(hole, (sw, sh), interpolation=cv2.INTER_NEAREST), 5,
                        cv2.INPAINT_TELEA)
    filled = np.where(hole[..., None] > 0, cv2.resize(small, (CW, CH), interpolation=cv2.INTER_CUBIC), canvas)
    return Image.fromarray(filled), Image.fromarray(hole), (x0, y0, x0 + W, y0 + H)


def load_pipe(a, ck_dir, torch, HF):
    """exactly one pipeline for the operation, loaded straight from the checkpoint (as ai_render.py does: a pipeline derived from
    another with from_pipe spilled past 16 GB in tests)."""
    import diffusers as D
    kw = dict(torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
    if a.op == "image" and a.keep > 0:
        cn = D.ControlNetUnionModel.from_pretrained(os.path.join(HF, "controlnet-union-sdxl-1.0-promax"), torch_dtype=torch.float16,
                                                    use_safetensors=True)
        return D.StableDiffusionXLControlNetUnionImg2ImgPipeline.from_pretrained(ck_dir, controlnet=cn, **kw)
    cls = {"text": D.StableDiffusionXLPipeline, "tile": D.StableDiffusionXLPipeline,
           "image": D.StableDiffusionXLImg2ImgPipeline}.get(a.op, D.StableDiffusionXLInpaintPipeline)
    return cls.from_pretrained(ck_dir, **kw)


TILE_NEG = "perspective, horizon, vanishing point, room, object, furniture, shadow, vignette, border, frame, seam, text, watermark, people"


def tile_prompt(brief):
    return (f"seamless tileable texture of {brief.strip()}, flat orthographic view straight onto the surface, even diffuse light, "
            "no shadows, no perspective, uniform scale across the whole picture, high detail material scan")


def make_circular(*models):
    """every convolution wraps round at the picture's edges, so the generated picture tiles without a seam (UNet and VAE)"""
    import torch
    n = 0
    for mdl in models:
        for m in mdl.modules():
            if isinstance(m, torch.nn.Conv2d) and m.padding != (0, 0):
                m.padding_mode = "circular"
                n += 1
    return n


def seam_ratio(img):
    """how visible the wrap-round join is: the colour step across the left/right and top/bottom joins divided by the typical
    step between neighbouring pixels inside the picture (about 1 = no visible seam; a picture that does not tile scores far above)"""
    import numpy as np
    x = np.asarray(img.convert("RGB"), dtype=np.float32)
    inner = (np.abs(np.diff(x, axis=1)).mean() + np.abs(np.diff(x, axis=0)).mean()) / 2
    join = (np.abs(x[:, 0] - x[:, -1]).mean() + np.abs(x[0] - x[-1]).mean()) / 2
    return float(join / max(inner, 1e-6))


def prepare(a, pipe):
    """the inputs for image / fill / extend; returns {"run": kw -> PIL image at the output size}."""
    from PIL import Image
    src = Image.open(a.init).convert("RGB")
    if a.op == "image":
        w, h = fit_mp(*src.size)
        init = src.resize((w, h), Image.LANCZOS)
        p = pipe
        if a.keep > 0:
            import cv2, numpy as np
            edges = cv2.Canny(cv2.cvtColor(np.asarray(init), cv2.COLOR_RGB2GRAY), 80, 180)
            ctl = Image.fromarray(edges).convert("RGB")
            return {"run": lambda kw: p(**kw, image=init, strength=a.strength, control_image=[ctl], control_mode=[3],
                                       controlnet_conditioning_scale=0.3 + 0.7 * a.keep, control_guidance_end=0.5 + 0.5 * a.keep).images[0]}
        return {"run": lambda kw: p(**kw, image=init, strength=a.strength).images[0]}
    p = pipe
    if a.op == "fill":
        mask = Image.open(a.mask).convert("L").resize(src.size, Image.NEAREST)
        w, h = fit_mp(*src.size)
        return {"run": lambda kw: paste_back(src, p(**kw, image=src.resize((w, h), Image.LANCZOS), mask_image=mask.resize((w, h)), width=w,
                                                     height=h, strength=0.99).images[0], mask)}
    canvas, hole, box = extend_canvas(src, a.aspect)
    w, h = fit_mp(*canvas.size)

    def run(kw):
        from PIL import ImageFilter
        grow = hole.filter(ImageFilter.MaxFilter(17))  # repaint a thin seam into the original so the join blends
        gen = p(**kw, image=canvas.resize((w, h), Image.LANCZOS), mask_image=grow.resize((w, h)), width=w, height=h, strength=1.0).images[0]
        out = paste_back(canvas, gen, grow, feather=8)
        out.paste(src.crop((10, 10, src.size[0] - 10, src.size[1] - 10)), (box[0] + 10, box[1] + 10))  # the original itself never changes
        return out
    return {"run": run}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job"); ap.add_argument("--out-dir"); ap.add_argument("--status")
    ap.add_argument("--brief", default=""); ap.add_argument("--presets", default="")
    ap.add_argument("--discipline", default="architecture", choices=list(DISCIPLINES))
    ap.add_argument("--aspect", default="16:9", choices=list(ASPECTS))
    ap.add_argument("--mode", default="balanced", choices=list(MODES))
    ap.add_argument("--hd", default="none", choices=["none", "2k", "4k", "8k"])
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--style-ref", default="")
    ap.add_argument("--style-scale", type=float, default=0.6)
    ap.add_argument("--checkpoint", default="auto")
    ap.add_argument("--name", default="concept")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list-presets", action="store_true")
    ap.add_argument("--op", default="text", choices=["text", "image", "fill", "extend", "remove", "upscale", "tile"])
    ap.add_argument("--init", default="", help="the picture for image / fill / extend / remove")
    ap.add_argument("--mask", default="", help="white = the part to fill or remove")
    ap.add_argument("--strength", type=float, default=0.7, help="image: how far the picture may change (0.15 - 0.95)")
    ap.add_argument("--keep", type=float, default=0.6, help="image: how strongly its lines are held (0 - 1)")
    ap.add_argument("--negative", default="", help="things to keep out, added to the default list")
    a = load_job(ap, sys.argv[1:], "concept")
    if a.list_presets:
        emit({"ok": True, "tool": "concept", "presets": {k: v[0] for k, v in PRESETS.items()}, "aspects": list(ASPECTS),
              "modes": list(MODES), "disciplines": list(DISCIPLINES)})
    st, t0, locked = a.status, time.time(), False
    try:
        presets = [p.strip() for p in (a.presets if isinstance(a.presets, list) else str(a.presets).split(",")) if p.strip()]
        if a.op not in ("remove", "upscale") and not a.brief.strip():
            raise ValueError("a brief is needed")
        if not a.out_dir:
            raise ValueError("--out-dir is needed")
        if a.op not in ("text", "tile") and not os.path.isfile(a.init):
            raise ValueError(f"--init: a picture is needed for {a.op}")
        if a.op in ("fill", "remove") and not os.path.isfile(a.mask):
            raise ValueError(f"--mask: a mask is needed for {a.op} (white = the part to change)")
        if not 0.15 <= a.strength <= 0.95 or not 0 <= a.keep <= 1:
            raise ValueError("strength must be 0.15 to 0.95 and keep 0 to 1")
        if a.op == "upscale" and a.hd == "none":
            raise ValueError("upscale needs --hd 2k, 4k or 8k")
        prompt = tile_prompt(a.brief) if a.op == "tile" else build_prompt(a.brief, presets, a.discipline) if a.op not in ("remove", "upscale") else ""
        neg = (TILE_NEG if a.op == "tile" else NEG) + (", " + a.negative.strip() if a.negative.strip() else "")
        a.count = 1 if a.op in ("remove", "upscale") else min(4, max(1, int(a.count)))
        os.makedirs(a.out_dir, exist_ok=True)
        gpu = gpu_status()
        if not gpu.get("free", True) and not a.force:
            emit({"ok": False, "tool": "concept", "error": "gpu_busy", "gpu": gpu}, 2)
        if not take_gpu_lock(a.force):
            emit({"ok": False, "tool": "concept", "error": "gpu_busy", "gpu": {"lock": True}}, 2)
        locked = True
        stamp = time.strftime("%H%M%S")
        if a.op == "remove":  # LaMa in its own venv; pixels outside the mask come back unchanged
            from inpaint import inpaint_or_none
            write_status(st, stage="generating", progress=0.3, message="Removing the marked part")
            p = os.path.join(a.out_dir, f"{a.name}_{stamp}_1.png")
            if not inpaint_or_none(a.init, a.mask, p):
                raise RuntimeError("the remover (LaMa, A:/AI_MODELS/inpaint) is not installed or failed")
            from PIL import Image
            out = {"ok": True, "tool": "concept", "op": "remove", "outputs": [{"path": p, "size": list(Image.open(p).size)}],
                   "init": a.init, "mask": a.mask, "engine": "lama", "seconds_total": round(time.time() - t0, 1)}
            with open(os.path.join(a.out_dir, f"{a.name}_{stamp}.json"), "w", encoding="utf8") as f:
                json.dump(out, f, indent=2)
            write_status(st, stage="done", progress=1.0, message="Done", result=out)
            emit(out)
        if a.op == "upscale":  # no SDXL: only the upscaler
            from PIL import Image
            src = Image.open(a.init).convert("RGB")
            target = LONG_SIDE[a.hd]
            if max(src.size) >= target:
                raise ValueError(f"the picture is already {max(src.size)} px long: choose a larger size than {a.hd}")
            write_status(st, stage="upscaling", progress=0.2, message=f"Upscaling to {a.hd.upper()}")
            img = upscale_to(src, target)
            p = os.path.join(a.out_dir, f"{a.name}_{stamp}_1.png")
            img.save(p)
            out = {"ok": True, "tool": "concept", "op": "upscale", "outputs": [{"path": p, "size": list(img.size)}], "init": a.init,
                   "hd": a.hd, "engine": "real-esrgan x4plus (2x passes)", "seconds_total": round(time.time() - t0, 1)}
            with open(os.path.join(a.out_dir, f"{a.name}_{stamp}.json"), "w", encoding="utf8") as f:
                json.dump(out, f, indent=2)
            write_status(st, stage="done", progress=1.0, message="Done", result=out)
            emit(out)
        import torch
        from diffusers import DPMSolverMultistepScheduler
        from ai_render import pick_checkpoint, esrgan_to, HF, IPA  # also patches safetensors reads for the A: drive
        ck = a.checkpoint
        if ck in ("", "auto") and set(presets) & NON_PHOTO:
            ck = "sdxl-base"  # the photoreal checkpoints fight sketch / watercolour styles
        ck_name, ck_dir = pick_checkpoint(ck)
        write_status(st, stage="loading", progress=0.05, message=f"Loading {ck_name}")
        timings = {}
        tl = time.time()
        pipe = load_pipe(a, os.path.join(HF, ck_dir), torch, HF)
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True, algorithm_type="dpmsolver++")
        style = None
        if a.style_ref and os.path.isfile(a.style_ref):
            from PIL import Image
            from transformers import CLIPVisionModelWithProjection
            ipa = os.path.join(HF, IPA)
            pipe.image_encoder = CLIPVisionModelWithProjection.from_pretrained(os.path.join(ipa, "models", "image_encoder"), torch_dtype=torch.float16)
            pipe.load_ip_adapter(ipa, subfolder="sdxl_models", weight_name="ip-adapter_sdxl_vit-h.safetensors", image_encoder_folder=None)
            pipe.set_ip_adapter_scale({"up": {"block_0": [0.0, float(min(1.0, max(0.0, a.style_scale))), 0.0]}})
            style = Image.open(a.style_ref).convert("RGB")
        free_mb = gpu.get("mem_total_mb", 16384) - gpu.get("mem_used_mb", 0)
        # parts move to the GPU only while they run: plain text-to-image fits in ~12 GB, so it offloads only when less is free; the
        # picture ops carry a second model (ControlNet union / inpaint) and spilled past 16 GB at 15.7 GB free (115 s a step,
        # measured 2026-12-03), so they always offload (a few seconds slower per image, never a spill)
        offload = a.op not in ("text", "tile") or free_mb < 12000
        if offload:
            pipe.enable_model_cpu_offload()
        else:
            pipe.to("cuda")
        if a.op == "tile":
            make_circular(pipe.unet, pipe.vae)  # VAE tiling would cut the wrap-round: left off for a tile (1 MP decodes fine)
        else:
            pipe.vae.enable_tiling()
        timings["load_s"] = round(time.time() - tl, 1)
        m = MODES[a.mode]
        w, h = (1024, 1024) if a.op == "tile" else ASPECTS[a.aspect]
        hd = pick_hd(a.hd, a.mode)
        if a.op in ("fill", "extend", "tile"):
            hd = "none"  # an edit keeps the source picture's own size; a tile stays 1024 (an upscaler does not wrap round)
        job = prepare(a, pipe) if a.op not in ("text", "tile") else None
        outs = []
        for i in range(a.count):
            seed = a.seed + i
            write_status(st, stage="generating", progress=0.1 + 0.8 * i / a.count, message=f"Image {i + 1} of {a.count}", done=i)
            kw = dict(prompt=prompt, negative_prompt=neg, num_inference_steps=m["steps"], guidance_scale=m["cfg"],
                      generator=torch.Generator("cpu").manual_seed(seed), callback_on_step_end=step_guard())
            if style is not None:
                kw["ip_adapter_image"] = style
            tg = time.time()
            img = pipe(**kw, width=w, height=h).images[0] if job is None else job["run"](kw)
            timings.setdefault("generate_s", []).append(round(time.time() - tg, 1))
            if hd != "none":
                write_status(st, stage="upscaling", progress=0.1 + 0.8 * (i + 0.8) / a.count, message=f"Upscaling image {i + 1} to {hd.upper()}")
                tu = time.time()
                img = upscale_to(img, LONG_SIDE[hd])
                timings.setdefault("upscale_s", []).append(round(time.time() - tu, 1))
            p = os.path.join(a.out_dir, f"{a.name}_{stamp}_{i + 1}.png")
            img.save(p)
            outs.append({"path": p, "seed": seed, "size": list(img.size)})
            if a.op == "tile":
                outs[-1]["seam_ratio"] = round(seam_ratio(img), 2)
        out = {"ok": True, "tool": "concept", "op": a.op, "outputs": outs, "brief": a.brief, "prompt": prompt, "negative": neg,
               "init": a.init or None, "mask": a.mask or None, "strength": a.strength if a.op == "image" else None,
               "keep": a.keep if a.op == "image" else None, "checkpoint": ck_name,
               "mode": a.mode, "aspect": a.aspect, "hd": hd, "style_ref": a.style_ref or None, "presets": presets,
               "discipline": a.discipline, "seconds_total": round(time.time() - t0, 1), "timings": timings, "offload": offload,
               "free_mb_at_start": free_mb,
               "vram_peak_mb": round(torch.cuda.max_memory_allocated() / 2**20)}
        with open(os.path.join(a.out_dir, f"{a.name}_{stamp}.json"), "w", encoding="utf8") as f:
            json.dump(out, f, indent=2)
        write_status(st, stage="done", progress=1.0, message="Done", result=out)
        emit(out)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback
        err = {"ok": False, "tool": "concept", "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}
        write_status(st, stage="failed", progress=1.0, message=err["error"], result=err)
        emit(err, 1)
    finally:
        if locked:
            release_gpu_lock()


if __name__ == "__main__":
    main()
