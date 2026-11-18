"""Albedo, roughness and metallic maps from one photo: Marigold IID Appearance v1-1 (prs-eth) through diffusers' MarigoldIntrinsicsPipeline.
Licence: CreativeML Open RAIL++-M (commercial use allowed, with the use restrictions in that licence; not gated). No remote code.
usage: intrinsics.py IMAGE --out-dir DIR [--steps 4] [--ensemble 1] [--zones MASKDIR] [--device auto|cuda|cpu]   |   intrinsics.py selftest
Writes DIR/albedo.png (sRGB), DIR/roughness.png, DIR/metallic.png (8-bit grey, 0..255 = 0..1), DIR/intrinsics.json (also the last stdout line):
{"ok","size","mean_albedo_srgb":[r,g,b 0-255],"mean_roughness","mean_metallic","zone_albedo_linear":{"floor":[r,g,b 0-1]},"seconds"}.
--zones MASKDIR: every *.png in it (0/255, picture size; e.g. room_parse.py's DIR/masks) gets its mean albedo in LINEAR 0-1; paste it as "albedo" into an
inverse_light.py spec material (tools/photo_match/inverse_light.py) so the light fit does not trade colour for brightness.
Marigold works at ~768 px; bigger photos are processed at 768 and the maps are resized back. Weights: A:/AI_MODELS/intrinsics/hf (HF_HOME is set there).
Run with the ai_models venv python (diffusers 0.43, torch 2.6 cu124). Optional: when it is missing callers keep the colours they already read."""
import argparse, glob, json, os, sys, time

ROOT = os.environ.get("ARCHITECT_AI_INTRINSICS", r"A:\AI_MODELS\intrinsics")
MODEL = "prs-eth/marigold-iid-appearance-v1-1"
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def srgb_to_linear(c):
    import numpy as np
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def zone_albedo(albedo_srgb01, masks_dir):
    """albedo HxWx3 float 0-1 sRGB, dir of 0/255 masks -> {name: [r,g,b] linear 0-1}. Masks are resized to the albedo size."""
    import numpy as np
    from PIL import Image
    h, w = albedo_srgb01.shape[:2]
    out = {}
    for p in sorted(glob.glob(os.path.join(masks_dir, "*.png"))):
        m = np.asarray(Image.open(p).convert("L").resize((w, h), Image.NEAREST)) > 127
        if m.sum() >= 16:
            out[os.path.splitext(os.path.basename(p))[0]] = [round(float(v), 4) for v in srgb_to_linear(albedo_srgb01[m]).mean(0)]  # mean in linear light
    return out


def decompose(image_path, out_dir, steps=4, ensemble=1, zones=None, device="auto"):
    import numpy as np, torch, diffusers
    from PIL import Image
    t0 = time.time()
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    dt = torch.float16 if dev == "cuda" else torch.float32
    pipe = diffusers.MarigoldIntrinsicsPipeline.from_pretrained(MODEL, variant="fp16" if dt == torch.float16 else None, torch_dtype=dt).to(dev)
    pipe.set_progress_bar_config(disable=True)
    im = Image.open(image_path).convert("RGB")
    with torch.inference_mode():
        out = pipe(im, num_inference_steps=steps, ensemble_size=ensemble, processing_resolution=768, match_input_resolution=True, output_uncertainty=False)
    vis = pipe.image_processor.visualize_intrinsics(out.prediction, pipe.target_properties)[0]
    os.makedirs(out_dir, exist_ok=True)
    maps = {"albedo": vis["albedo"], "roughness": vis["roughness"].convert("L"), "metallic": vis["metallicity"].convert("L")}
    for k, v in maps.items():
        v.resize(im.size, Image.LANCZOS).save(os.path.join(out_dir, k + ".png"))
    alb = np.asarray(maps["albedo"].resize(im.size, Image.LANCZOS)).astype(np.float32) / 255.0
    res = {"ok": True, "size": list(im.size), "mean_albedo_srgb": [round(float(v) * 255, 1) for v in alb.reshape(-1, 3).mean(0)],
           "mean_roughness": round(float(np.asarray(maps["roughness"]).mean()) / 255, 3), "mean_metallic": round(float(np.asarray(maps["metallic"]).mean()) / 255, 3)}
    if zones:
        res["zone_albedo_linear"] = zone_albedo(alb, zones)
    res["seconds"] = round(time.time() - t0, 1)
    json.dump(res, open(os.path.join(out_dir, "intrinsics.json"), "w"), indent=1)
    return res


def selftest():
    import tempfile
    import numpy as np
    from PIL import Image
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    d = tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp"))
    a = np.zeros((32, 32, 3)); a[:16] = 0.5  # zone mean + sRGB->linear unit test (0.5 sRGB = 0.214 linear)
    mm = np.zeros((32, 32), np.uint8); mm[:16] = 255; Image.fromarray(mm).save(os.path.join(d, "top.png"))
    z = zone_albedo(a, d)
    assert abs(z["top"][0] - 0.2140) < 1e-3, z
    t = np.zeros((384, 512, 3), np.uint8); t[:] = (200, 190, 170); t[250:] = (110, 75, 45)  # beige wall over a brown floor
    Image.fromarray(t).save(os.path.join(d, "t.png"))
    fm = np.zeros((384, 512), np.uint8); fm[260:] = 255; os.makedirs(os.path.join(d, "masks"), exist_ok=True); Image.fromarray(fm).save(os.path.join(d, "masks", "floor.png"))
    r = decompose(os.path.join(d, "t.png"), os.path.join(d, "o"), zones=os.path.join(d, "masks"))
    assert r["ok"] and r["size"] == [512, 384] and all(os.path.exists(os.path.join(d, "o", n + ".png")) for n in ("albedo", "roughness", "metallic")), r
    assert 0 < min(r["zone_albedo_linear"]["floor"]) and max(r["zone_albedo_linear"]["floor"]) < 1, r
    print("intrinsics selftest ok", r["mean_albedo_srgb"], r["zone_albedo_linear"], r["seconds"], "s")


if __name__ == "__main__":
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--out-dir", required=True); ap.add_argument("--steps", type=int, default=4)
        ap.add_argument("--ensemble", type=int, default=1); ap.add_argument("--zones"); ap.add_argument("--device", default="auto")
        a = ap.parse_args()
        try:
            r = decompose(a.image, a.out_dir, a.steps, a.ensemble, a.zones, a.device)
        except Exception as e:
            r = {"ok": False, "error": str(e)[:300]}
        print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)
