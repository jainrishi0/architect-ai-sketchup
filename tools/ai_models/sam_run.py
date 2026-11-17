"""SAM 2.1 (Meta, Apache-2.0) promptable image segmentation. usage:
  sam_run.py --in photo.jpg --prompts prompts.json --out-dir DIR [--device auto|cuda|cpu]
  sam_run.py --selftest                          (no GPU / no weights)
prompts.json: {"prompts":[{"name":"headboard","box":[x0,y0,x1,y1],"points":[[x,y,1],[x,y,0]]}, ...]}  (pixels; point label 1 = in,
0 = out; box and/or points). Writes DIR/<name>.png (0/255 mask), DIR/overlay.png; prints one JSON object (last stdout line)."""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, pick_device
import _photomatch as PM

CKPT = os.path.join(PM.WEIGHTS, "sam2.1_hiera_large", "sam2.1_hiera_large.pt")
CFG = "configs/sam2.1/sam2.1_hiera_l.yaml"


def parse_prompts(obj):
    """Validate prompts json -> list of dict(name, box [4] or None, points [[x,y,label]] or None)."""
    items = obj["prompts"] if isinstance(obj, dict) else obj
    out = []
    for i, p in enumerate(items):
        box, pts = p.get("box"), p.get("points")
        if box is None and not pts:
            raise ValueError(f"prompt {i}: needs box and/or points")
        if box is not None and (len(box) != 4 or box[2] <= box[0] or box[3] <= box[1]):
            raise ValueError(f"prompt {i}: box must be [x0,y0,x1,y1] with x1>x0, y1>y0")
        if pts and any(len(q) != 3 or q[2] not in (0, 1) for q in pts):
            raise ValueError(f"prompt {i}: points must be [x,y,label 0|1]")
        out.append({"name": str(p.get("name", f"mask{i}")), "box": [float(v) for v in box] if box else None,
                    "points": [[float(v) for v in q] for q in pts] if pts else None})
    return out


def selftest():
    r = parse_prompts({"prompts": [{"name": "a", "box": [1, 2, 30, 40]}, {"points": [[5, 5, 1], [9, 9, 0]]}]})
    assert r[0]["box"] == [1.0, 2.0, 30.0, 40.0] and r[1]["name"] == "mask1" and len(r[1]["points"]) == 2
    for bad in ({"prompts": [{}]}, {"prompts": [{"box": [5, 5, 1, 1]}]}, {"prompts": [{"points": [[1, 2, 3]]}]}):
        try:
            parse_prompts(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    print("sam_run selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp")
    ap.add_argument("--prompts")
    ap.add_argument("--out-dir")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not (a.inp and a.prompts and a.out_dir):
        ap.error("--in, --prompts and --out-dir are required")
    PM.reexec_in_venv()
    try:
        import numpy as np, torch
        from PIL import Image, ImageDraw
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
        t0 = time.time()
        with open(a.prompts, encoding="utf-8") as f:
            prompts = parse_prompts(json.load(f))
        dev = pick_device(a.device)
        im = Image.open(a.inp).convert("RGB")
        arr = np.asarray(im)
        pred = SAM2ImagePredictor(build_sam2(CFG, CKPT, device=dev))
        os.makedirs(a.out_dir, exist_ok=True)
        ov = arr.astype(np.float32).copy()
        rng = np.random.default_rng(3)
        res = []
        with torch.inference_mode():
            pred.set_image(arr)
            for p in prompts:
                pc = np.array([q[:2] for q in p["points"]], np.float32) if p["points"] else None
                pl = np.array([q[2] for q in p["points"]], np.int32) if p["points"] else None
                bx = np.array(p["box"], np.float32) if p["box"] else None
                m, sc, _ = pred.predict(point_coords=pc, point_labels=pl, box=bx, multimask_output=False)
                mk = m[0] > 0
                path = os.path.join(a.out_dir, p["name"] + ".png")
                Image.fromarray((mk * 255).astype(np.uint8)).save(path)
                col = rng.integers(60, 255, 3).astype(np.float32)
                ov[mk] = ov[mk] * 0.45 + col * 0.55
                ys, xs = np.nonzero(mk)
                res.append({"name": p["name"], "mask": path, "score": float(sc[0]), "area_px": int(mk.sum()),
                            "bbox": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if xs.size else None})
        oi = Image.fromarray(ov.clip(0, 255).astype(np.uint8))
        dr = ImageDraw.Draw(oi)
        for p, r in zip(prompts, res):
            if p["box"]:
                dr.rectangle(p["box"], outline=(255, 255, 0), width=2)
            if r["bbox"]:
                dr.text((r["bbox"][0] + 3, r["bbox"][1] + 3), r["name"], fill=(255, 255, 255))
        ovp = os.path.join(a.out_dir, "overlay.png")
        oi.save(ovp)
        emit({"ok": True, "tool": "sam", "model": "sam2.1_hiera_large", "device": dev, "size": list(im.size), "masks": res,
              "overlay": ovp, "seconds": round(time.time() - t0, 2)})
    except Exception as e:
        emit({"ok": False, "tool": "sam", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
