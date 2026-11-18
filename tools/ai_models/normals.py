"""Normal map from one photo: Lotus-G normal v1-1 (EnVision-Research, Apache-2.0), single-step. Plain diffusers components (UNet, VAE, CLIP text);
no remote code, no code from the Lotus repo is imported (the one-step recipe of its LotusGPipeline is reimplemented below: timestep 999, empty prompt, task embedding [sin 1, sin 0, cos 1, cos 0]).
Why Lotus-G and not StableNormal: one deterministic step (about a second), plain diffusers files, Apache-2.0 on the card; StableNormal needs torch.hub + extra repos.
usage: normals.py IMAGE --out-dir DIR [--max-edge 1024] [--seed 0] [--device auto|cuda|cpu]   |   normals.py selftest
Writes DIR/normal.png (RGB = n * 0.5 + 0.5, CAMERA space: x right, y up, z toward the camera; flat wall facing the camera = (128,128,255)), DIR/normal_dx.png
(same with y flipped, DirectX style; for a flat panel or fabric seen square-on it can be used as a tangent-space map, NOT for a wall seen at an angle), DIR/normals.json (last stdout line):
{"ok","size","mean_normal":[x,y,z],"seconds"}. Weights: A:/AI_MODELS/normals/hf (HF_HOME is set there). Run with the ai_models venv python (diffusers 0.43, torch 2.6 cu124).
Optional: when missing, renderers keep the bump/normal they already use."""
import argparse, json, os, sys, time

ROOT = os.environ.get("ARCHITECT_AI_NORMALS", r"A:\AI_MODELS\normals")
MODEL = "jingheya/lotus-normal-g-v1-1"
os.environ.setdefault("HF_HOME", os.path.join(ROOT, "hf"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def predict(image_path, max_edge=1024, seed=0, device="auto"):
    """-> HxWx3 float32 unit normals (camera space) at the input size."""
    import numpy as np, torch
    from PIL import Image
    from diffusers import AutoencoderKL, UNet2DConditionModel
    from transformers import CLIPTextModel, CLIPTokenizer
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    dt = torch.float16 if dev == "cuda" else torch.float32
    kw = dict(torch_dtype=dt)
    unet = UNet2DConditionModel.from_pretrained(MODEL, subfolder="unet", **kw).to(dev).eval()
    vae = AutoencoderKL.from_pretrained(MODEL, subfolder="vae", **kw).to(dev).eval()
    tok = CLIPTokenizer.from_pretrained(MODEL, subfolder="tokenizer")
    te = CLIPTextModel.from_pretrained(MODEL, subfolder="text_encoder", **kw).to(dev).eval()
    im = Image.open(image_path).convert("RGB")
    w0, h0 = im.size
    s = min(1.0, max_edge / max(w0, h0))
    w, h = max(64, int(round(w0 * s / 8)) * 8), max(64, int(round(h0 * s / 8)) * 8)
    x = torch.from_numpy(np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32)).permute(2, 0, 1)[None] / 127.5 - 1.0
    with torch.inference_mode():
        ids = tok("", padding="max_length", max_length=tok.model_max_length, truncation=True, return_tensors="pt").input_ids.to(dev)
        emb = te(ids)[0]
        rgb_lat = vae.encode(x.to(dev, dt)).latent_dist.sample() * vae.config.scaling_factor
        g = torch.Generator(device="cpu").manual_seed(seed)
        noise = torch.randn(rgb_lat.shape, generator=g).to(dev, dt)
        t = torch.tensor([999], device=dev).long()
        te_ = torch.tensor([[1.0, 0.0]], device=dev)
        task = torch.cat([torch.sin(te_), torch.cos(te_)], dim=-1).to(dt)
        lat = unet(torch.cat([rgb_lat, noise], dim=1), t, encoder_hidden_states=emb, class_labels=task, return_dict=False)[0]  # x0 prediction
        out = vae.decode(lat / vae.config.scaling_factor, return_dict=False)[0].float().clamp(-1, 1)  # [-1,1], already the normal vector
    n = out[0].permute(1, 2, 0).cpu().numpy()
    if (w, h) != (w0, h0):
        n = np.stack([np.asarray(Image.fromarray(n[..., c]).resize((w0, h0), Image.BILINEAR)) for c in range(3)], -1)
    return (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)).astype(np.float32)


def run(image_path, out_dir, max_edge=1024, seed=0, device="auto"):
    import numpy as np
    from PIL import Image
    t0 = time.time()
    n = predict(image_path, max_edge, seed, device)
    os.makedirs(out_dir, exist_ok=True)
    enc = ((n * 0.5 + 0.5) * 255 + 0.5).clip(0, 255).astype(np.uint8)
    Image.fromarray(enc).save(os.path.join(out_dir, "normal.png"))
    dx = enc.copy(); dx[..., 1] = 255 - dx[..., 1]  # y flipped = DirectX style, for engines that want it
    Image.fromarray(dx).save(os.path.join(out_dir, "normal_dx.png"))
    res = {"ok": True, "size": [n.shape[1], n.shape[0]], "mean_normal": [round(float(v), 3) for v in n.reshape(-1, 3).mean(0)], "seconds": round(time.time() - t0, 1)}
    json.dump(res, open(os.path.join(out_dir, "normals.json"), "w"), indent=1)
    return res


def selftest():
    import tempfile
    import numpy as np
    from PIL import Image
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    d = tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp"))
    yy, xx = np.mgrid[0:256, 0:320]
    sph = np.clip(1 - ((xx - 160) ** 2 + (yy - 128) ** 2) / 100.0 ** 2, 0, 1) ** 0.5  # shaded ball on a flat ground
    Image.fromarray((np.stack([sph] * 3, -1) * 200 + 40).astype(np.uint8)).save(os.path.join(d, "t.png"))
    r = run(os.path.join(d, "t.png"), os.path.join(d, "o"))
    n = np.asarray(Image.open(os.path.join(d, "o", "normal.png"))).astype(float) / 255 * 2 - 1
    assert r["ok"] and n.shape == (256, 320, 3) and abs(np.linalg.norm(n, axis=-1).mean() - 1) < 0.1, r
    print("normals selftest ok", r)


if __name__ == "__main__":
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("--out-dir", required=True); ap.add_argument("--max-edge", type=int, default=1024)
        ap.add_argument("--seed", type=int, default=0); ap.add_argument("--device", default="auto")
        a = ap.parse_args()
        try:
            r = run(a.image, a.out_dir, a.max_edge, a.seed, a.device)
        except Exception as e:
            r = {"ok": False, "error": str(e)[:300]}
        print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)
