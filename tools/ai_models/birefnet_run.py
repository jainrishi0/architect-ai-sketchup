"""BiRefNet background removal (MIT weights, on this computer, nothing uploaded): a picture -> the subject's soft mask.

    python birefnet_run.py --in PICTURE --out MASK.png [--weights DIR] [--size 1024]

Weights: A:/AI_MODELS/trellis2/weights/birefnet (the folder TRELLIS.2 already uses; BIREFNET_WEIGHTS overrides). Needs torch,
transformers, timm, kornia and einops: the TRELLIS.2 environment has them (A:/AI_MODELS/trellis2/.venv). The last line of
stdout is JSON: {"ok": true, "mask": path, "seconds": s, "device": "cuda"} or {"ok": false, "error": "..."}.
The mask is the picture's size, 0-255 (soft edge kept).
"""
import argparse
import json
import os
import sys
import time

DEFAULT = os.environ.get("BIREFNET_WEIGHTS") or os.path.join(os.environ.get("TRELLIS2_ROOT") or "A:/AI_MODELS/trellis2", "weights", "birefnet")
_MODEL = {}
SCALES = (768, 1024)


def load(weights=DEFAULT):
    import torch
    from transformers import AutoModelForImageSegmentation

    if weights not in _MODEL:
        if not os.path.isfile(os.path.join(weights, "model.safetensors")):
            raise FileNotFoundError(f"BiRefNet weights not found in {weights}")
        m = AutoModelForImageSegmentation.from_pretrained(weights, trust_remote_code=True)
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        m = m.to(dev).eval()
        if dev == "cuda":
            m = m.half()
        _MODEL[weights] = (m, dev)
    return _MODEL[weights]


def _one(img, weights, size):
    """One pass: PIL RGB image -> float mask 0-1 the image's size."""
    import numpy as np
    import torch
    from PIL import Image

    model, dev = load(weights)
    rgb = img.convert("RGB")
    x = np.asarray(rgb.resize((size, size), Image.BILINEAR), dtype=np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    t = torch.from_numpy(x.transpose(2, 0, 1)).unsqueeze(0).to(dev)
    if dev == "cuda":
        t = t.half()
    with torch.inference_mode():
        pred = model(t)[-1].sigmoid().float().cpu()[0, 0].numpy()
    m = Image.fromarray((np.clip(pred, 0, 1) * 255).astype("uint8"), "L")
    return np.asarray(m.resize(rgb.size, Image.BILINEAR)).astype(np.float32) / 255.0


def mask_of(img, weights=DEFAULT, size=None, boost=True):
    """PIL image -> PIL 'L' mask the image's size. The picture is looked at at two scales (768 and 1024 pixels: the model errs
    differently at each, one keeps a part the other loses) and the masks joined; size sets a single scale instead. boost: also
    a look at the contrast-stretched picture, so a subject close to its backdrop in tone (a dark slab on grey, leather, pale
    wood) is not left half transparent. Then the haze below 10 % and above 90 % is flattened (a faint ghost of a shadow goes)."""
    import numpy as np
    from PIL import Image, ImageOps

    rgb = img.convert("RGB")
    sizes = (size,) if size else SCALES
    looks = [rgb] + ([ImageOps.autocontrast(ImageOps.equalize(rgb), cutoff=1)] if boost else [])
    m = np.maximum.reduce([_one(look, weights, sz) for look in looks for sz in sizes])
    t = np.clip((m - 0.1) / 0.8, 0, 1)
    return Image.fromarray((np.clip(t * t * (3 - 2 * t), 0, 1) * 255).astype("uint8"), "L")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--weights", default=DEFAULT)
    ap.add_argument("--size", type=int, default=0, help="one scale instead of 768 + 1024")
    ap.add_argument("--plain", action="store_true", help="one pass, no contrast boost")
    a = ap.parse_args(argv)
    t = time.time()
    try:
        from PIL import Image

        m = mask_of(Image.open(a.inp), a.weights, a.size, boost=not a.plain)
        m.save(a.out)
        res = {"ok": True, "mask": a.out, "seconds": round(time.time() - t, 1), "device": load(a.weights)[1]}
    except Exception as e:
        res = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
