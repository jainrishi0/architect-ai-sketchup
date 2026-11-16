"""AI Render: a SketchUp view (textured capture + line + depth + material images) to a photoreal interior picture.
SDXL photoreal checkpoint img2img at a high denoise + ControlNet (line + depth) so the geometry and camera stay; a geometry gate
rejects results that add / move objects (and re-injects the original where structure drifted); best result tiled-refined and
AI-upscaled to 4K. Optional cloud route (OpenAI / Gemini image edit with the owner's key + consent), same gate.

usage: ai_render.py --in view.png --out-dir DIR [--lines lines.png] [--depth depth.png] [--seg seg.png] [--facts facts.json]
         [--init cycles.png] [--preset morning|overcast|golden|night|none] [--strength 0.6] [--preserve 0.6] [--variations 3]
         [--seed 1] [--steps 32] [--work 1344] [--aspect view|16:9|4:5|9:16] [--final 4k|2k|none] [--checkpoint auto|NAME]
         [--control auto|union|pair] [--engine local|cloud|auto] [--consent] [--status status.json] [--job job.json] [--force]
--job: a JSON object whose keys are these option names (dashes as underscores); command-line options win.
Prints one JSON object (last stdout line). Exit 0 ok (incl. 'all rejected' which says so), 1 error, 2 GPU busy."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _common import emit, HF, ROOT, gpu_status


def _read_weights():
    """mmap page faults on the A: drive crash (access violation) when RAM is short: read the weight files with plain reads, retrying."""
    try:
        import safetensors.torch as st
    except ImportError:
        return
    orig = st.load_file

    def load_file(path, device="cpu"):
        for _ in range(5):
            try:
                with open(path, "rb") as f:
                    out = st.load(f.read())
                return out if device == "cpu" else {k: v.to(device) for k, v in out.items()}
            except BaseException:  # MemoryError or a pyo3 panic
                time.sleep(8)
        return orig(path, device=device)
    st.load_file = load_file


_read_weights()

CHECKPOINTS = [("realvisxl-v5", "RealVisXL_V5.0"), ("juggernaut-xl-v9", "Juggernaut-XL-v9"), ("sdxl-base", "stable-diffusion-xl-base-1.0")]
UNION = "controlnet-union-sdxl-1.0-promax"
CHOICE = os.path.join(ROOT, "ai_render_choice.json")  # {"checkpoint": name} written after the evaluation; first installed wins otherwise
LOCK = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ArchitectAI", "gpu.lock")  # shared with ai/render_ai.py

# Moods named after the owner's render references (warm motivated light, rich materials, filmic grade).
PRESETS = {
    "morning": dict(label="Morning sun shaft", light="raking morning sun shafts through sheer curtains, crisp dappled sun patches on the floor and walls, "
                    "warm highlights, soft cool shadows", wb=(1.05, 1.0, 0.94), exp=1.0, con=1.12, sat=1.0),
    "golden": dict(label="Golden hour", light="golden hour, low warm amber sun through the window, long light shafts and long shadows, warm glow",
                   wb=(1.12, 1.0, 0.82), exp=0.9, con=1.1, sat=1.05),
    "evening": dict(label="Evening warm lamps", light="evening, warm glowing table lamps and pendant lights, warm cove lighting and backlit panels, "
                    "soft pools of warm light, dusk outside", wb=(1.10, 0.98, 0.82), exp=0.62, con=1.06, sat=1.0),
    "moody": dict(label="Moody luxury night", light="moody low-key luxury interior at night, dark rich materials, glowing hidden LED coves, backlit panels, "
                  "warm practical lights, deep shadows, filmic contrast", wb=(1.08, 0.97, 0.84), exp=0.45, con=1.15, sat=0.95),
    "bright": dict(label="Bright airy day", light="bright airy high-key daylight, large windows with sheer curtains, soft even light, light beige palette",
                   wb=(1.0, 1.0, 1.0), exp=1.08, con=0.92, sat=0.95),
    "none": dict(label="As modelled", light="natural daylight, soft shadows", wb=(1, 1, 1), exp=1.0, con=1.0, sat=1.0),
}
ALIASES = {"night": "evening", "overcast": "bright"}
LAMP_MOODS = ("evening", "moody")
STYLE_DIR = os.environ.get("ARCHITECT_AI_STYLE_REFS", r"A:\SKETCHUP\ArchitectAI Models\_references\owner_refs_2026-11-15_renders")
# Owner references per mood (used only to steer mood / palette through IP-Adapter style layers; their content is never copied).
STYLE_PICKS = {"morning": ["07_", "04_", "21_", "05_", "51_"], "golden": ["05_", "01_", "33_", "23_", "47_"],
               "evening": ["19_", "12_", "57_", "58_", "31_", "26_", "09_", "59_"], "moody": ["15_", "54_", "53_", "03_", "16_", "20_", "40_"],
               "bright": ["30_", "17_", "46_", "52_", "38_", "32_", "11_"]}
KIND_PICKS = {"top": ["48_", "51_", "41_"], "closeup": ["55_", "56_"]}  # top-down room renders, joinery close-ups
IPA = "IP-Adapter"
PHOTO = ("professional interior design photograph, photorealistic, global illumination, real materials with fine texture, "
         "architectural digest, 35mm lens, f/8, sharp focus, high dynamic range")
NEG = ("cartoon, cgi, 3d render, sketchup, illustration, painting, sketch, drawing, flat shading, plastic, toy, distorted, warped lines, "
       "deformed, extra furniture, clutter, people, text, watermark, logo, blurry, lowres, oversaturated, noise")
ROOMS = {"living": "living room", "dining": "dining room", "kitchen": "kitchen", "bedroom": "bedroom", "bathroom": "bathroom",
         "toilet": "bathroom", "hall": "hallway", "utility": "utility room", "wardrobe": "walk-in wardrobe", "study": "home office",
         "balcony": "balcony", "pooja": "prayer room", "foyer": "entrance foyer"}


# ---------- small helpers ----------
def status(path, **kv):
    if path:
        kv["time"] = time.strftime("%H:%M:%S")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf8") as f:
            json.dump(kv, f)
        os.replace(tmp, path)


def pick_checkpoint(name):
    have = [(n, d) for n, d in CHECKPOINTS if os.path.isfile(os.path.join(HF, d, "unet", "diffusion_pytorch_model.fp16.safetensors"))]
    if not have:
        raise RuntimeError("no SDXL checkpoint installed under " + HF)
    if name in (None, "", "auto"):
        try:
            name = json.load(open(CHOICE, encoding="utf8")).get("checkpoint")
        except (OSError, ValueError):
            name = None
    return next(((n, d) for n, d in have if n == name), have[0])


def aspect_box(W, H, aspect):
    """centre crop box (l, t, r, b) for aspect 'view' | '16:9' | '4:5' | '9:16'."""
    if aspect in (None, "", "view"):
        return (0, 0, W, H)
    a, b = map(float, aspect.split(":"))
    r = a / b
    if W / H > r:
        w = round(H * r)
        return ((W - w) // 2, 0, (W - w) // 2 + w, H)
    h = round(W / r)
    return (0, (H - h) // 2, W, (H - h) // 2 + h)


def work_size(W, H, long_side):
    s = long_side / max(W, H)
    return max(64, round(W * s / 8) * 8), max(64, round(H * s / 8) * 8)


def build_prompt(facts, preset, extra=""):
    """Prompt from the scene facts the SketchUp side read (room type, style, materials in view, lights, time of day)."""
    f = facts or {}
    room = ROOMS.get(str(f.get("room_type") or "").lower(), str(f.get("room_type") or "interior").replace("_", " "))
    style = f.get("style") or "modern"
    mats = []
    for m in (f.get("materials") or [])[:5]:
        words = m.get("words") or m.get("name")
        if words:
            mats.append(f"{words} {m.get('surface', '')}".strip())
    lights = f.get("lights") or []
    kind = f.get("view_kind") or "eye"
    head = {"top": f"top-down overhead view of a {style} {room}, plan view photograph",
            "closeup": f"close-up detail photograph of {style} {room} joinery and materials, shallow depth of field"}.get(kind, f"photo of a {style} {room}")
    p = [head, PRESETS[preset]["light"]]
    if mats:
        p.append(", ".join(mats))
    if preset in LAMP_MOODS and lights:
        p.append("lamps switched on")
    p.append(PHOTO)
    if extra:
        p.insert(1, extra)
    return ", ".join(p)


def grade(img, preset, lights=None):
    """Init-image grading for a lighting preset (white balance, exposure, contrast, saturation) + warm glows at lamps at night."""
    import numpy as np
    from PIL import Image
    g = PRESETS[preset]
    a = np.asarray(img, dtype=np.float32) / 255
    a = a * np.array(g["wb"], np.float32) * g["exp"]
    m = a.mean(axis=(0, 1), keepdims=True)
    a = (a - m) * g["con"] + m
    lum = a.mean(axis=2, keepdims=True)
    a = lum + (a - lum) * g["sat"]
    if preset in LAMP_MOODS and lights:
        H, W = a.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        glow = np.zeros((H, W, 1), np.float32)
        for L in lights[:12]:
            x, y = L.get("x"), L.get("y")
            if x is None or not (0 <= x <= 1 and 0 <= y <= 1):
                continue
            r = (L.get("r") or 0.12) * max(W, H)
            glow[..., 0] += np.exp(-(((xx - x * W) ** 2 + (yy - y * H) ** 2) / (2 * r * r)))
        a = a + np.clip(glow, 0, 1.5) * np.array([0.55, 0.38, 0.18], np.float32)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype("uint8"))


def line_map(lines_img, seg_img, size):
    """White-on-black line control: SketchUp hidden-line edges (black on white) + material boundaries from the flat-colour image."""
    import cv2, numpy as np
    from PIL import Image
    w, h = size
    out = np.zeros((h, w), np.uint8)
    if lines_img is not None:
        g = np.asarray(lines_img.convert("L").resize((w, h), Image.LANCZOS))
        out = np.maximum(out, ((255 - g) > 60).astype(np.uint8) * 255)
    if seg_img is not None:
        s = np.asarray(seg_img.convert("RGB").resize((w, h), Image.NEAREST)).astype(np.int32)
        lab = s[..., 0] * 65536 + s[..., 1] * 256 + s[..., 2]
        b = np.zeros((h, w), bool)
        b[:, 1:] |= lab[:, 1:] != lab[:, :-1]
        b[1:, :] |= lab[1:, :] != lab[:-1, :]
        out = np.maximum(out, b.astype(np.uint8) * 255)
    return Image.fromarray(out)


# ---------- the geometry gate ----------
def canny(rgb):
    import cv2, numpy as np
    g = cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2GRAY)
    g = cv2.GaussianBlur(g, (0, 0), 1.0)
    v = float(np.median(g))
    return cv2.Canny(g, int(max(10, 0.5 * v)), int(min(255, max(40, 1.2 * v))))


def gate(ref_lines, init_rgb, out_rgb, d_in, d_out, seg, preserve):
    """Structure checks vs the line image and the depth: rel_recall (line edges still present in the result, relative to the
    init picture's own recall), depth_corr (relative depth of result vs init), blocks that drifted, colour drift per material.
    Returns dict with pass + a bad-block mask (for re-injection)."""
    import cv2, numpy as np
    k = np.ones((7, 7), np.uint8)  # 3 px tolerance
    L = np.asarray(ref_lines) > 127
    if L.sum() < 200:  # no line image: use the init picture's own edges
        L = canny(init_rgb) > 0
    eo, ei = cv2.dilate(canny(out_rgb), k) > 0, cv2.dilate(canny(init_rgb), k) > 0
    rec_o = float((L & eo).sum() / max(L.sum(), 1))
    rec_i = float((L & ei).sum() / max(L.sum(), 1))
    rel = min(1.0, rec_o / max(rec_i, 0.25))
    small = lambda d: cv2.resize(d.astype(np.float32), (96, 54), interpolation=cv2.INTER_AREA)
    a, b = small(d_in), small(d_out)
    a, b = (a - a.mean()) / (a.std() + 1e-6), (b - b.mean()) / (b.std() + 1e-6)
    corr = float((a * b).mean())
    # block drift: 16 x 9 blocks; a block drifts when its line recall falls or its depth moved
    H, W = L.shape
    by, bx = 9, 16
    bad = np.zeros((by, bx), bool)
    dd = np.abs(cv2.resize(a, (W, H)) - cv2.resize(b, (W, H)))
    for j in range(by):
        for i in range(bx):
            sl = (slice(j * H // by, (j + 1) * H // by), slice(i * W // bx, (i + 1) * W // bx))
            n = L[sl].sum()
            r_o = (L[sl] & eo[sl]).sum() / max(n, 1)
            r_i = (L[sl] & ei[sl]).sum() / max(n, 1)
            bad[j, i] = (n > 40 and r_i > 0.3 and r_o < 0.45 * r_i) or float(dd[sl].mean()) > 1.1
    # colour drift per material region (Lab, chroma weighted), informational + a loose reject
    lab_i = cv2.cvtColor(np.asarray(init_rgb), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab_o = cv2.cvtColor(np.asarray(out_rgb), cv2.COLOR_RGB2LAB).astype(np.float32)
    if seg is not None:
        s = np.asarray(seg.convert("RGB").resize((W, H), 0)).astype(np.int32)
        lab = s[..., 0] * 65536 + s[..., 1] * 256 + s[..., 2]
    else:
        lab = (np.arange(H)[:, None] * by // H) * 100 + (np.arange(W)[None, :] * bx // W)
    ids, cnt = np.unique(lab, return_counts=True)
    drift, area = 0.0, 0
    for i, c in zip(ids, cnt):
        if c < 0.01 * H * W:
            continue
        m = lab == i
        dl = lab_i[m].mean(0) - lab_o[m].mean(0)
        drift += float(np.sqrt(0.3 * dl[0] ** 2 + dl[1] ** 2 + dl[2] ** 2)) * c
        area += c
    drift /= max(area, 1)
    frac = float(bad.mean())
    t_rec, t_corr, t_frac = 0.55 + 0.25 * preserve, 0.55 + 0.3 * preserve, 0.22 - 0.12 * preserve
    ok = rel >= t_rec and corr >= t_corr and frac <= t_frac and drift <= 40
    score = 0.45 * rel + 0.35 * max(corr, 0) + 0.2 * max(0.0, 1 - drift / 50)
    why = [w for w, c in (("lines lost", rel < t_rec), ("depth changed", corr < t_corr), ("objects moved/added", frac > t_frac),
                          ("colours changed", drift > 40)) if c]
    return {"pass": bool(ok), "score": round(score, 4), "line_recall": round(rec_o, 3), "line_recall_init": round(rec_i, 3),
            "rel_recall": round(rel, 3), "depth_corr": round(corr, 3), "drift_blocks": round(frac, 3), "color_drift": round(drift, 1),
            "thresholds": {"rel_recall": round(t_rec, 3), "depth_corr": round(t_corr, 3), "drift_blocks": round(t_frac, 3), "color_drift": 40},
            "why": why}, bad


# ---------- models ----------
def pick_style(ref, preset, room, kind="eye"):
    """'' -> None; a path -> that image; 'auto' -> the owner reference for this mood (same room type first)."""
    if not ref:
        return None
    if ref != "auto":
        return ref if os.path.isfile(ref) else None
    try:
        files = sorted(os.listdir(STYLE_DIR))
    except OSError:
        return None
    picks = [f for p in KIND_PICKS.get(kind, []) + STYLE_PICKS.get(preset, []) for f in files if f.startswith(p)]
    if kind in KIND_PICKS:
        room = ""  # a top / close-up reference matters more than the room word
    room = str(room or "").lower()
    same = [f for f in picks if room and room[:4] in f]
    f = (same or picks or [None])[0]
    return os.path.join(STYLE_DIR, f) if f else None


class Models:
    def __init__(self, ckpt_dir, control, lowvram, style=None, style_scale=0.6):
        import torch
        from diffusers import DPMSolverMultistepScheduler
        self.torch = torch
        self.lowvram = lowvram
        kw = dict(torch_dtype=torch.float16, variant="fp16", use_safetensors=True)
        union_dir = os.path.join(HF, UNION)
        self.union = control in ("auto", "union") and os.path.isfile(os.path.join(union_dir, "diffusion_pytorch_model.safetensors"))
        if self.union:
            from diffusers import ControlNetUnionModel, StableDiffusionXLControlNetUnionImg2ImgPipeline as P
            cn = ControlNetUnionModel.from_pretrained(union_dir, torch_dtype=torch.float16, use_safetensors=True)
        else:
            from diffusers import ControlNetModel, StableDiffusionXLControlNetImg2ImgPipeline as P
            cn = [ControlNetModel.from_pretrained(os.path.join(HF, n), **kw) for n in ("controlnet-canny-sdxl-1.0", "controlnet-depth-sdxl-1.0")]
        self.pipe = P.from_pretrained(ckpt_dir, controlnet=cn, **kw)
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(self.pipe.scheduler.config, use_karras_sigmas=True,
                                                                      algorithm_type="dpmsolver++")
        self.style = None
        ipa = os.path.join(HF, IPA)
        if style and os.path.isfile(os.path.join(ipa, "sdxl_models", "ip-adapter_sdxl_vit-h.safetensors")):
            from PIL import Image
            from transformers import CLIPVisionModelWithProjection
            enc = CLIPVisionModelWithProjection.from_pretrained(os.path.join(ipa, "models", "image_encoder"), torch_dtype=torch.float16)
            self.pipe.image_encoder = enc
            self.pipe.load_ip_adapter(ipa, subfolder="sdxl_models", weight_name="ip-adapter_sdxl_vit-h.safetensors", image_encoder_folder=None)
            # InstantStyle: only the style block of the up path takes the reference -> mood / palette, not its objects or layout
            self.pipe.set_ip_adapter_scale({"up": {"block_0": [0.0, float(style_scale), 0.0]}})
            self.style = Image.open(style).convert("RGB")
            self.style_path = style
        if lowvram == "seq":  # under ~9 GB free: layer-by-layer offload (about 3 GB, slower)
            self.pipe.enable_sequential_cpu_offload()
        elif lowvram:
            self.pipe.enable_model_cpu_offload()
        else:
            self.pipe.to("cuda")
        self.pipe.vae.enable_tiling()
        self.depth = None

    def gen(self, init, lines, depth, prompt, neg, strength, seed, steps, preserve, guidance=5.5):
        cs = 0.45 + 0.5 * preserve  # control strength from the preserve slider
        g = self.torch.Generator("cpu").manual_seed(int(seed))
        args = dict(prompt=prompt, negative_prompt=neg, image=init, strength=strength, num_inference_steps=steps,
                    guidance_scale=guidance, generator=g, control_guidance_end=min(1.0, 0.7 + 0.3 * preserve))
        if self.style is not None:
            args["ip_adapter_image"] = self.style
        if self.union:
            args.update(control_image=[depth.convert("RGB"), lines.convert("RGB")], control_mode=[1, 3], controlnet_conditioning_scale=cs)
        else:
            args.update(control_image=[lines.convert("RGB"), depth.convert("RGB")], controlnet_conditioning_scale=[cs, cs * 0.8])
        return self.pipe(**args).images[0]

    def depth_of(self, img):
        """relative depth (near = large), float HxW, Depth Anything V2 Small."""
        import numpy as np
        torch = self.torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation
        if self.depth is None:
            p = os.path.join(HF, "Depth-Anything-V2-Small-hf")
            self.depth = (AutoImageProcessor.from_pretrained(p), AutoModelForDepthEstimation.from_pretrained(p).to("cuda").eval())
        proc, model = self.depth
        with torch.inference_mode():
            x = proc(images=img, return_tensors="pt").to("cuda")
            d = model(**x).predicted_depth
            d = torch.nn.functional.interpolate(d[None] if d.ndim == 3 else d, size=img.size[::-1], mode="bicubic", align_corners=False)[0, 0]
        d = d.float().cpu().numpy()
        return (d - d.min()) / max(float(d.max() - d.min()), 1e-6)

    def free(self):
        self.pipe, self.depth = None, None
        import gc
        gc.collect()
        self.torch.cuda.empty_cache()


def tiled_refine(M, img, lines, depth, prompt, neg, strength, seed, steps, preserve, tile=1024, overlap=192):
    """img2img over overlapping 1024 px tiles of a 2x picture (adds real detail), feather-blended (no seams)."""
    import numpy as np
    from PIL import Image
    W, H = img.size
    acc = np.zeros((H, W, 3), np.float32)
    wsum = np.zeros((H, W, 1), np.float32)
    xs = list(range(0, max(W - tile, 0) + 1, tile - overlap)) or [0]
    ys = list(range(0, max(H - tile, 0) + 1, tile - overlap)) or [0]
    if xs[-1] + tile < W:
        xs.append(W - tile)
    if ys[-1] + tile < H:
        ys.append(H - tile)
    t = min(tile, W, H)
    ramp = np.minimum(np.linspace(0, 1, t)[:, None] * t / overlap, 1)
    feather = np.minimum(ramp, ramp[::-1])
    wmask = (feather * feather.T)[..., None].astype(np.float32) + 1e-3
    for y in ys:
        for x in xs:
            box = (x, y, x + t, y + t)
            out = M.gen(img.crop(box), lines.crop(box), depth.crop(box), prompt, neg, strength, seed, steps, preserve)
            acc[y:y + t, x:x + t] += np.asarray(out.resize((t, t)), np.float32) * wmask
            wsum[y:y + t, x:x + t] += wmask
    return Image.fromarray((acc / np.maximum(wsum, 1e-6)).clip(0, 255).astype("uint8"))


def esrgan_to(img, long_side):
    import numpy as np, torch
    from PIL import Image
    import upscale as U
    m = U.load_model("cuda", True)
    a = U.upscale_array(np.asarray(img.convert("RGB")), m, "cuda", True, 2, 512, 24)
    del m
    torch.cuda.empty_cache()
    out = Image.fromarray(a)
    W, H = out.size
    s = long_side / max(W, H)
    return out.resize((round(W * s), round(H * s)), Image.LANCZOS) if s < 1 else out


# ---------- cloud route ----------
def cloud_engines(ai_dir):
    """[(name, fn)] for providers with a key (OpenAI / Gemini image edit via ai/render_ai.py)."""
    try:
        sys.path.insert(0, ai_dir)
        import render_ai as RA
        out = []
        if RA.gemini_key():
            out.append(("gemini:" + RA.GEMINI_IMAGE, RA.gemini_enhance))
        if RA.openai_key()[0]:
            out.append(("openai:gpt-image-1", RA.gpt_enhance))
        return out
    except Exception as e:  # noqa: BLE001 - the cloud route is optional
        return [("unavailable", str(e))]


CLOUD_PROMPT = ("Turn this SketchUp interior view into a photorealistic interior photograph. Keep EXACTLY the same camera, walls, openings, "
                "furniture, objects, their positions, sizes and colours; add nothing, remove nothing. Make the materials real (wood grain, "
                "stone, fabric, metal), with {light}. Interior design magazine photo, 35 mm, natural global illumination.")


# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job")
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--out-dir")
    ap.add_argument("--name", default="ai_render")
    ap.add_argument("--lines"); ap.add_argument("--depth"); ap.add_argument("--seg"); ap.add_argument("--facts"); ap.add_argument("--init")
    ap.add_argument("--preset", default="morning", choices=list(PRESETS) + list(ALIASES))
    ap.add_argument("--style-ref", default="", help="an image whose mood / palette steers the result (IP-Adapter style layers); auto = owner reference for the mood")
    ap.add_argument("--style-scale", type=float, default=0.6)
    ap.add_argument("--strength", type=float)
    ap.add_argument("--preserve", type=float, default=0.6)
    ap.add_argument("--variations", type=int, default=3)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--steps", type=int, default=32)
    ap.add_argument("--work", type=int, default=1344)
    ap.add_argument("--aspect", default="view")
    ap.add_argument("--final", default="4k", choices=["4k", "2k", "none"])
    ap.add_argument("--refine-strength", type=float, default=0.22)
    ap.add_argument("--checkpoint", default="auto")
    ap.add_argument("--control", default="auto", choices=["auto", "union", "pair"])
    ap.add_argument("--engine", default="local", choices=["local", "cloud", "auto"])
    ap.add_argument("--consent", action="store_true", help="the owner agreed to send the view picture to the cloud provider")
    ap.add_argument("--ai-dir", default=os.path.join(HERE, "..", "..", "extension", "architect_ai", "ai"))
    ap.add_argument("--prompt-extra", default="")
    ap.add_argument("--status")
    ap.add_argument("--lowvram", default="auto", choices=["auto", "on", "off"])
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-reinject", action="store_true")
    a = ap.parse_args()
    if a.job:
        job = json.load(open(a.job, encoding="utf8"))
        given = {x.lstrip("-").split("=")[0].replace("-", "_") for x in sys.argv[1:] if x.startswith("--")}
        for k, v in job.items():
            k = {"in": "inp"}.get(k, k)
            if k not in given and hasattr(a, k):
                setattr(a, k, v)
    t0 = time.time()
    st = a.status
    lock_held = False
    try:
        if not a.inp or not a.out_dir:
            raise ValueError("--in and --out-dir are needed")
        hybrid = bool(a.init)
        a.preset = ALIASES.get(a.preset, a.preset)
        if a.strength is None:
            a.strength = 0.4 if hybrid else 0.6
        if not 0.1 <= a.strength <= 0.85:
            raise ValueError("strength must be 0.1..0.85")
        a.preserve = min(1.0, max(0.0, float(a.preserve)))
        a.variations = min(6, max(1, int(a.variations)))
        os.makedirs(a.out_dir, exist_ok=True)
        import numpy as np
        from PIL import Image, ImageFilter
        facts =json.load(open(a.facts, encoding="utf8")) if a.facts and os.path.isfile(a.facts) else {}
        view = Image.open(a.inp).convert("RGB")
        box = aspect_box(*view.size, a.aspect)
        crop = lambda im, mode="RGB": im.convert(mode).resize(view.size, Image.LANCZOS).crop(box)  # noqa: E731
        src = crop(Image.open(a.init)) if hybrid else view.crop(box)
        w, h = work_size(src.size[0], src.size[1], a.work)
        rs = lambda im: im.resize((w, h), Image.LANCZOS)  # noqa: E731
        lights = []
        for L in facts.get("lights") or []:  # lamp screen points move with the crop
            if L.get("x") is not None:
                x, y = L["x"] * view.size[0], L["y"] * view.size[1]
                lights.append({**L, "x": (x - box[0]) / (box[2] - box[0]), "y": (y - box[1]) / (box[3] - box[1])})
        init = grade(rs(src), a.preset, lights)
        lines_img = Image.open(a.lines).convert("L") if a.lines else None
        seg_img = Image.open(a.seg).convert("RGB") if a.seg else None
        lines = line_map(crop(lines_img, "L") if lines_img else None, crop(seg_img) if seg_img else None, (w, h))
        prompt = build_prompt(facts, a.preset, a.prompt_extra)
        init.save(os.path.join(a.out_dir, f"{a.name}_init.png"))
        lines.save(os.path.join(a.out_dir, f"{a.name}_lines.png"))
        seg_w = crop(seg_img).resize((w, h), Image.NEAREST) if seg_img else None
        results, engines = [], []
        want_local = a.engine in ("local", "auto")
        clouds = cloud_engines(os.path.abspath(a.ai_dir)) if a.engine in ("cloud", "auto") else []
        cloud_note = None
        if a.engine in ("cloud", "auto"):
            if not a.consent:
                cloud_note = "cloud not used: the owner has not agreed to send this view"
                clouds = []
            elif not clouds or clouds[0][0] == "unavailable":
                cloud_note = "cloud not used: no OpenAI / Gemini key is set" + (f" ({clouds[0][1]})" if clouds else "")
                clouds = []
        if not want_local and not clouds:
            raise RuntimeError(cloud_note or "no engine")
        M, vram, gpu = None, None, None
        timings = {}
        if want_local:
            import torch
            gpu = gpu_status()
            if not gpu.get("free", True) and not a.force:
                emit({"ok": False, "tool": "ai_render", "error": "gpu_busy", "gpu": gpu}, 2)
            os.makedirs(os.path.dirname(LOCK), exist_ok=True)
            try:
                fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode()); os.close(fd); lock_held = True
            except FileExistsError:
                try:  # a lock whose process is gone (crash) is stale; never os.kill(pid, 0): on Windows that terminates it
                    import ctypes
                    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(open(LOCK).read().strip() or 0))
                    stale = not h
                    if h:
                        ctypes.windll.kernel32.CloseHandle(h)
                except (OSError, ValueError, AttributeError):
                    stale = False
                if time.time() - os.path.getmtime(LOCK) < 1800 and not a.force and not stale:
                    emit({"ok": False, "tool": "ai_render", "error": "gpu_busy", "gpu": {"lock": LOCK}}, 2)
                open(LOCK, "w").write(str(os.getpid())); lock_held = True  # took over a stale / forced lock
            free_mb = (gpu.get("mem_total_mb", 16384) - gpu.get("mem_used_mb", 0))
            lowvram = a.lowvram == "on" or (a.lowvram == "auto" and free_mb < 15500)
            if lowvram and a.lowvram == "auto" and free_mb < 9500:
                lowvram = "seq"
            ck_name, ck_dir = pick_checkpoint(a.checkpoint)
            status(st, stage="loading", progress=0.05, message=f"Loading {ck_name}" + (" (low-VRAM mode)" if lowvram else ""))
            t1 = time.time()
            style = pick_style(a.style_ref, a.preset, facts.get("room_type"), facts.get("view_kind") or "eye")
            M = Models(os.path.join(HF, ck_dir), a.control, lowvram, style, a.style_scale)
            torch.cuda.reset_peak_memory_stats()
            timings["load_s"] = round(time.time() - t1, 1)
            d_in = M.depth_of(init)
            if a.depth:
                dimg = crop(Image.open(a.depth), "L").resize((w, h), Image.LANCZOS)
                if np.asarray(dimg).std() < 8:  # flat: the true-depth capture failed
                    dimg = Image.fromarray((d_in * 255).astype("uint8"))
            else:
                dimg = Image.fromarray((d_in * 255).astype("uint8"))
            dimg.save(os.path.join(a.out_dir, f"{a.name}_depth.png"))
            engines.append(ck_name + ("+union" if M.union else "+canny+depth"))

            def run_one(seed, strength, preserve, tag):
                t = time.time()
                out = M.gen(init, lines, dimg, prompt, NEG, strength, seed, a.steps, preserve)
                g, bad = gate(lines, init, out, d_in, M.depth_of(out), seg_w, a.preserve)
                r = {"engine": engines[0], "seed": seed, "strength": round(strength, 3), "preserve": round(preserve, 3), "gate": g,
                     "seconds": round(time.time() - t, 1), "tag": tag}
                if not g["pass"] and not a.no_reinject and g["drift_blocks"] <= 0.4 and g["rel_recall"] >= 0.4:
                    # region-aware: put the (graded) original back where structure drifted, then harmonise at a low strength
                    m = Image.fromarray((bad * 255).astype("uint8")).resize((w, h), Image.BILINEAR)
                    m = np.asarray(m.filter(ImageFilter.GaussianBlur(w / 40)), np.float32)[..., None] / 255
                    mix = Image.fromarray((np.asarray(out, np.float32) * (1 - m) + np.asarray(init, np.float32) * m).astype("uint8"))
                    out2 = M.gen(mix, lines, dimg, prompt, NEG, 0.35, seed, a.steps, min(1.0, preserve + 0.2))
                    g2, _ = gate(lines, init, out2, d_in, M.depth_of(out2), seg_w, a.preserve)
                    r["reinjected"] = {"blocks": int(bad.sum()), "gate_before": g}
                    if g2["score"] >= g["score"]:
                        out, g = out2, g2
                        r["gate"] = g
                r["image"] = out
                return r

            seeds = [a.seed + i for i in range(a.variations)]
            for i, s in enumerate(seeds):
                status(st, stage="generating", progress=0.1 + 0.6 * i / len(seeds), message=f"Variation {i + 1} of {len(seeds)}",
                       done=[{k: v for k, v in r.items() if k != "image"} for r in results])
                results.append(run_one(s, a.strength, a.preserve, "first"))
            if not any(r["gate"]["pass"] for r in results):  # all rejected: one re-run, gentler and more held
                status(st, stage="retry", progress=0.7, message="All variations moved the geometry: running a safer one")
                results.append(run_one(seeds[0] + 100, max(0.25, a.strength - 0.12), min(1.0, a.preserve + 0.2), "retry"))
            timings["generate_s"] = round(sum(r["seconds"] for r in results), 1)
        for name, fn in clouds:
            status(st, stage="cloud", progress=0.72, message=f"Asking {name}")
            t = time.time()
            p_in = os.path.join(a.out_dir, f"{a.name}_cloud_in.png")
            p_out = os.path.join(a.out_dir, f"{a.name}_cloud_raw.png")
            init.save(p_in)
            try:
                rr = fn(p_in, p_out, CLOUD_PROMPT.format(light=PRESETS[a.preset]["light"]))
                if not rr.get("ok"):
                    raise RuntimeError(rr.get("error"))
                out = Image.open(p_out).convert("RGB").resize((w, h), Image.LANCZOS)
                d_o = M.depth_of(out) if M else None
                if M:
                    g, _ = gate(lines, init, out, d_in, d_o, seg_w, a.preserve)
                else:  # no local depth model loaded: gate on lines and colours only
                    z = np.zeros((h, w), np.float32)
                    g, _ = gate(lines, init, out, z + np.linspace(0, 1, w)[None], z + np.linspace(0, 1, w)[None], seg_w, a.preserve)
                    g["note"] = "depth not checked (local models not loaded)"
                results.append({"engine": name, "seed": None, "strength": None, "gate": g, "seconds": round(time.time() - t, 1),
                                "tag": "cloud", "image": out})
                engines.append(name)
            except Exception as e:  # noqa: BLE001
                cloud_note = f"{name} failed: {e}"
        # save every variation (never overwrite: the folder is per job), best first
        stamp = time.strftime("%H%M%S")
        results.sort(key=lambda r: (r["gate"]["pass"], r["gate"]["score"]), reverse=True)
        for i, r in enumerate(results):
            r["path"] = os.path.join(a.out_dir, f"{a.name}_{stamp}_v{i + 1}{'' if r['gate']['pass'] else '_rejected'}.png")
            r["image"].save(r["path"])
        best = next((r for r in results if r["gate"]["pass"]), None)
        final = None
        if best and a.final != "none":
            status(st, stage="final", progress=0.8, message="Refining the best result at 2x and AI-upscaling")
            t = time.time()
            img = best["image"]
            if M and best["engine"] == engines[0]:
                up = img.resize((w * 2, h * 2), Image.LANCZOS)
                img = tiled_refine(M, up, lines.resize(up.size, Image.NEAREST), dimg.resize(up.size, Image.BICUBIC), prompt, NEG,
                                   a.refine_strength, best["seed"], a.steps, a.preserve)
            if M:
                vram = round(M.torch.cuda.max_memory_allocated() / 2 ** 20)
                M.free()
            target = 3840 if a.final == "4k" else 2048
            img = esrgan_to(img, target) if max(img.size) < target else img
            final = os.path.join(a.out_dir, f"{a.name}_{stamp}_best_{a.final}.png")
            img.save(final)
            timings["final_s"] = round(time.time() - t, 1)
        elif M:
            vram = round(M.torch.cuda.max_memory_allocated() / 2 ** 20)
        out = {"ok": True, "tool": "ai_render", "engine": best["engine"] if best else None, "engines_tried": engines,
               "cloud_note": cloud_note, "label": "AI render (AI-upscaled)" if final else "AI render",
               "prompt": prompt, "negative": NEG, "mood": PRESETS[a.preset]["label"],
               "style_ref": os.path.basename(getattr(M, "style_path", "") or "") or None, "preset": a.preset, "aspect": a.aspect, "init": "cycles" if hybrid else "view",
               "work_size": [w, h], "best": best["path"] if best else None, "final": final, "final_label": a.final.upper() if final else None,
               "final_note": "AI-upscaled: generated at %dx%d, refined at 2x, Real-ESRGAN to 4K" % (w, h) if final else None,
               "variations": [{k: v for k, v in r.items() if k != "image"} for r in results],
               "passed": sum(r["gate"]["pass"] for r in results), "rejected": sum(not r["gate"]["pass"] for r in results),
               "all_rejected": best is None, "vram_peak_mb": vram, "lowvram": bool(M and M.lowvram), "timings": timings,
               "seconds_total": round(time.time() - t0, 1), "gpu_at_start": gpu}
        with open(os.path.join(a.out_dir, f"{a.name}_{stamp}.json"), "w", encoding="utf8") as f:
            json.dump(out, f, indent=2)
        status(st, stage="done", progress=1.0, message="Done" if best else "Every result changed the geometry; nothing kept", result=out)
        emit(out)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback
        err = {"ok": False, "tool": "ai_render", "error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}
        status(st, stage="failed", progress=1.0, message=err["error"], result=err)
        emit(err, 1)
    finally:
        if lock_held:
            try:
                os.remove(LOCK)
            except OSError:
                pass


if __name__ == "__main__":
    main()
