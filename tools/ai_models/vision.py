"""Vision helpers. usage:
  vision.py depth --in X --out depth.png [--device auto|cuda|cpu]   Depth Anything V2 Small (Apache-2.0), near = bright, 8-bit
  vision.py edges --in X --out edges.png [--lo 100 --hi 200]        OpenCV Canny (BSD), white edges on black
Prints one JSON object (last stdout line)."""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, HF, pick_device


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["depth", "edges"])
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--lo", type=int, default=100)
    ap.add_argument("--hi", type=int, default=200)
    a = ap.parse_args()
    try:
        import numpy as np
        from PIL import Image
        t0 = time.time()
        im = Image.open(a.inp).convert("RGB")
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        if a.mode == "edges":
            import cv2
            e = cv2.Canny(cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY), a.lo, a.hi)
            Image.fromarray(e).save(a.out)
            emit({"ok": True, "tool": "edges", "out": a.out, "size": list(im.size), "seconds": round(time.time() - t0, 2)})
        import torch
        from transformers import AutoImageProcessor, AutoModelForDepthEstimation
        dev = pick_device(a.device)
        p = os.path.join(HF, "Depth-Anything-V2-Small-hf")
        proc, model = AutoImageProcessor.from_pretrained(p), AutoModelForDepthEstimation.from_pretrained(p).to(dev).eval()
        with torch.inference_mode():
            x = proc(images=im, return_tensors="pt").to(dev)
            d = model(**x).predicted_depth
            d = torch.nn.functional.interpolate(d[None] if d.ndim == 3 else d, size=im.size[::-1], mode="bicubic",
                                                align_corners=False)[0, 0].float().cpu().numpy()
        d = (d - d.min()) / max(d.max() - d.min(), 1e-6)  # relative depth: larger = nearer
        Image.fromarray((d * 255).astype(np.uint8)).save(a.out)
        emit({"ok": True, "tool": "depth", "model": "Depth-Anything-V2-Small", "out": a.out, "size": list(im.size),
              "device": dev, "seconds": round(time.time() - t0, 2)})
    except Exception as e:
        emit({"ok": False, "tool": a.mode, "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
