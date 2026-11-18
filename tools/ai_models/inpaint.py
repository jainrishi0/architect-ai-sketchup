"""Remove masked objects from a photo so the wall / floor behind can be read: LaMa big-lama (advimman/lama, Apache-2.0), official weights
(HF smartywu/big-lama, the repo the LaMa README points to). Own venv: A:/AI_MODELS/inpaint/.venv (torch 2.6 cu124, kornia, omegaconf); code: A:/AI_MODELS/inpaint/src.
usage: inpaint.py IMAGE MASK --out OUT.png [--dilate 15] [--max-edge 1536]   |   inpaint.py selftest
MASK: white (>127) = remove. Pixels outside the (dilated) mask are returned unchanged, byte for byte. Prints one JSON line {"ok","out","size","seconds"}.
From other code (no torch needed in the caller):   from inpaint import inpaint_or_none ;  out = inpaint_or_none(img, mask, out_png)   -> path, or None when
LaMa is not installed / fails, and the caller keeps its current behaviour (FurniMaker: cut-out of an item crossed by an occluder; Room Maker: read the wall behind a bed)."""
import argparse, json, os, subprocess, sys, time

ROOT = os.environ.get("ARCHITECT_AI_INPAINT", r"A:\AI_MODELS\inpaint")
VENV_PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
SRC = os.path.join(ROOT, "src")


def inpaint_or_none(image, mask, out, dilate=15, max_edge=1536):
    if not os.path.exists(VENV_PY):
        return None
    try:
        p = subprocess.run([VENV_PY, os.path.abspath(__file__), image, mask, "--out", out, "--dilate", str(dilate), "--max-edge", str(max_edge)],
                           capture_output=True, text=True, timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return out if json.loads(p.stdout.strip().splitlines()[-1]).get("ok") else None
    except Exception:
        return None


def _model(device):
    import glob, torch
    sys.path.insert(0, SRC)
    from omegaconf import OmegaConf
    from saicinpainting.training.modules import make_generator
    d = glob.glob(os.path.join(ROOT, "hf", "hub", "models--smartywu--big-lama", "snapshots", "*"))
    d = d[0] if d else os.path.join(ROOT, "big-lama")
    if not os.path.exists(os.path.join(d, "models", "best.ckpt")):  # the HF repo ships big-lama.zip
        import zipfile
        z = os.path.join(d, "big-lama.zip")
        out = os.path.join(ROOT, "big-lama")
        if not os.path.exists(os.path.join(out, "models", "best.ckpt")):
            zipfile.ZipFile(z).extractall(ROOT)
        d = out
    cfg = OmegaConf.load(os.path.join(d, "config.yaml"))
    gcfg = OmegaConf.to_container(cfg.generator, resolve=True)  # only the generator: the rest of config.yaml needs env vars (training losses)
    gen = make_generator(cfg, **gcfg)
    sd = torch.load(os.path.join(d, "models", "best.ckpt"), map_location="cpu", weights_only=False)["state_dict"]
    gen.load_state_dict({k[len("generator."):]: v for k, v in sd.items() if k.startswith("generator.")})
    return gen.to(device).eval()


def run(image, mask, out, dilate=15, max_edge=1536, device="auto"):
    import cv2, numpy as np, torch
    t0 = time.time()
    dev = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
    img = cv2.cvtColor(cv2.imread(image, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    m = cv2.imread(mask, cv2.IMREAD_GRAYSCALE)
    assert img is not None and m is not None and m.shape == img.shape[:2], "image and mask must exist and have the same size"
    m = (m > 127).astype(np.uint8)
    if dilate > 0:
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * dilate + 1, 2 * dilate + 1)))
    h0, w0 = m.shape
    s = min(1.0, max_edge / max(h0, w0))
    h, w = int(round(h0 * s)), int(round(w0 * s))
    ims, ms = (cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST)) if s < 1 else (img, m)
    ph, pw = (-h) % 8, (-w) % 8  # LaMa wants sizes that are a multiple of 8
    x = torch.from_numpy(np.pad(ims, ((0, ph), (0, pw), (0, 0)), mode="symmetric")).permute(2, 0, 1)[None].float().div(255).to(dev)
    mk = torch.from_numpy(np.pad(ms, ((0, ph), (0, pw)), mode="symmetric"))[None, None].float().to(dev)
    with torch.inference_mode():
        pred = _model(dev)(torch.cat([x * (1 - mk), mk], 1))
        res = (mk * pred + (1 - mk) * x)[0].permute(1, 2, 0)[:h, :w].clamp(0, 1).mul(255).byte().cpu().numpy()
    if s < 1:
        res = cv2.resize(res, (w0, h0), interpolation=cv2.INTER_CUBIC)
    final = np.where(m[..., None] > 0, res, img)  # outside the mask: the original pixels
    cv2.imwrite(out, cv2.cvtColor(final, cv2.COLOR_RGB2BGR))
    return {"ok": True, "out": out, "size": [w0, h0], "seconds": round(time.time() - t0, 1)}


def selftest():
    import tempfile, cv2, numpy as np
    os.makedirs(os.path.join(ROOT, "tmp"), exist_ok=True)
    d = tempfile.mkdtemp(dir=os.path.join(ROOT, "tmp"))
    yy, xx = np.mgrid[0:256, 0:256]
    img = np.stack([120 + xx * 0.3, 100 + yy * 0.2, 80 + xx * 0.1 + yy * 0.1], -1).clip(0, 255).astype(np.uint8)  # smooth gradient wall
    bad = img.copy(); bad[100:150, 100:150] = (255, 0, 255)  # a magenta "object"
    mk = np.zeros((256, 256), np.uint8); mk[100:150, 100:150] = 255
    cv2.imwrite(os.path.join(d, "i.png"), cv2.cvtColor(bad, cv2.COLOR_RGB2BGR)); cv2.imwrite(os.path.join(d, "m.png"), mk)
    r = run(os.path.join(d, "i.png"), os.path.join(d, "m.png"), os.path.join(d, "o.png"))
    o = cv2.cvtColor(cv2.imread(os.path.join(d, "o.png")), cv2.COLOR_BGR2RGB).astype(int)
    err = np.abs(o[100:150, 100:150] - img[100:150, 100:150].astype(int)).mean()
    outside = np.abs(o[:60] - bad[:60].astype(int)).max()
    assert r["ok"] and err < 25 and outside == 0, (err, outside)
    print("inpaint selftest ok: hole error vs truth %.1f/255, outside unchanged, %.1fs" % (err, r["seconds"]))


if __name__ == "__main__":
    if sys.argv[1:2] == ["selftest"]:
        selftest()
    else:
        ap = argparse.ArgumentParser(); ap.add_argument("image"); ap.add_argument("mask"); ap.add_argument("--out", required=True)
        ap.add_argument("--dilate", type=int, default=15); ap.add_argument("--max-edge", type=int, default=1536); ap.add_argument("--device", default="auto")
        a = ap.parse_args()
        try:
            r = run(a.image, a.mask, a.out, a.dilate, a.max_edge, a.device)
        except Exception as e:
            r = {"ok": False, "error": str(e)[:300]}
        print(json.dumps(r)); sys.exit(0 if r["ok"] else 1)
