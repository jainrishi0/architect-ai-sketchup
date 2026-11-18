r"""Real-ESRGAN x4plus upscaler (BSD-3). Tiled with overlap, fp16 on CUDA, CPU fallback.
usage: upscale.py --in X|DIR --out Y|DIR (a folder in = batch) --scale 2|4 [--tile N] [--pad N] [--device auto|cuda|cpu] [--fp32]
       [--backend auto|ncnn|torch] [--long PX]
backend ncnn = official portable realesrgan-ncnn-vulkan (A:\AI_MODELS\realesrgan_ncnn, no torch, tiles inside the exe); auto = ncnn if installed, else torch.
--long PX: after upscaling, Lanczos-resize so the long side is PX (e.g. 18000 for "18K"); never enlarges beyond the model output.
Prints one JSON object (last stdout line). Exit 0 ok, 1 error."""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import emit, pick_device, WEIGHTS


def build_rrdb():
    import torch, torch.nn as nn, torch.nn.functional as F

    class RDB(nn.Module):
        def __init__(s, nf=64, gc=32):
            super().__init__()
            s.conv1 = nn.Conv2d(nf, gc, 3, 1, 1)
            s.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
            s.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1)
            s.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
            s.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1)
            s.lrelu = nn.LeakyReLU(0.2, True)

        def forward(s, x):
            x1 = s.lrelu(s.conv1(x))
            x2 = s.lrelu(s.conv2(torch.cat((x, x1), 1)))
            x3 = s.lrelu(s.conv3(torch.cat((x, x1, x2), 1)))
            x4 = s.lrelu(s.conv4(torch.cat((x, x1, x2, x3), 1)))
            return s.conv5(torch.cat((x, x1, x2, x3, x4), 1)) * 0.2 + x

    class RRDB(nn.Module):
        def __init__(s, nf, gc=32):
            super().__init__()
            s.rdb1, s.rdb2, s.rdb3 = RDB(nf, gc), RDB(nf, gc), RDB(nf, gc)

        def forward(s, x):
            return s.rdb3(s.rdb2(s.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):  # RealESRGAN_x4plus: nf=64, nb=23, gc=32, scale 4
        def __init__(s, nf=64, nb=23, gc=32):
            super().__init__()
            s.conv_first = nn.Conv2d(3, nf, 3, 1, 1)
            s.body = nn.Sequential(*[RRDB(nf, gc) for _ in range(nb)])
            s.conv_body = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_up1 = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_up2 = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_hr = nn.Conv2d(nf, nf, 3, 1, 1)
            s.conv_last = nn.Conv2d(nf, 3, 3, 1, 1)
            s.lrelu = nn.LeakyReLU(0.2, True)

        def forward(s, x):
            f = s.conv_first(x)
            f = f + s.conv_body(s.body(f))
            f = s.lrelu(s.conv_up1(F.interpolate(f, scale_factor=2, mode="nearest")))
            f = s.lrelu(s.conv_up2(F.interpolate(f, scale_factor=2, mode="nearest")))
            return s.conv_last(s.lrelu(s.conv_hr(f)))

    return RRDBNet()


def load_model(device, half):
    import torch
    m = build_rrdb()
    sd = torch.load(os.path.join(WEIGHTS, "RealESRGAN_x4plus.pth"), map_location="cpu", weights_only=True)
    m.load_state_dict(sd.get("params_ema", sd.get("params", sd)), strict=True)
    m.eval().to(device)
    return m.half() if half else m


def upscale_array(img, model, device, half, scale, tile, pad):
    """img HxWx3 uint8 -> (H*scale)x(W*scale)x3 uint8. Core tile + pad overlap; pad is discarded."""
    import numpy as np, torch, torch.nn.functional as F
    H, W, _ = img.shape
    out = np.empty((H * scale, W * scale, 3), np.uint8)
    dt = torch.float16 if half else torch.float32
    tile = tile or max(H, W)
    for y0 in range(0, H, tile):
        for x0 in range(0, W, tile):
            y1, x1 = min(y0 + tile, H), min(x0 + tile, W)
            a, b, c, d = max(y0 - pad, 0), max(x0 - pad, 0), min(y1 + pad, H), min(x1 + pad, W)
            t = torch.from_numpy(img[a:c, b:d]).to(device).permute(2, 0, 1)[None].to(dt) / 255.0
            with torch.inference_mode():
                o = model(t)
                if scale != 4:  # 2x = 4x network, then antialiased downscale
                    o = F.interpolate(o.float(), scale_factor=scale / 4, mode="bicubic", antialias=True, align_corners=False)
                o = (o.float().clamp(0, 1)[0].permute(1, 2, 0) * 255.0 + 0.5).byte().cpu().numpy()
            oy, ox = (y0 - a) * scale, (x0 - b) * scale
            out[y0 * scale:y1 * scale, x0 * scale:x1 * scale] = o[oy:oy + (y1 - y0) * scale, ox:ox + (x1 - x0) * scale]
    return out


NCNN_DIR = os.environ.get("ARCHITECT_AI_NCNN", r"A:\AI_MODELS\realesrgan_ncnn\bin")
NCNN_EXE = os.path.join(NCNN_DIR, "realesrgan-ncnn-vulkan.exe")


def ncnn_available():
    return os.path.isfile(NCNN_EXE) and os.path.isfile(os.path.join(NCNN_DIR, "models", "realesrgan-x4plus.bin"))


def run_ncnn(src, dst, scale, tile):
    """One image through the portable exe (hidden window). x4plus model; scale 2 = 4x then downscale by the caller."""
    import subprocess
    cmd = [NCNN_EXE, "-i", src, "-o", dst, "-n", "realesrgan-x4plus", "-s", "4", "-t", str(tile or 0), "-f", "png"]
    r = subprocess.run(cmd, cwd=NCNN_DIR, capture_output=True, text=True, creationflags=0x08000000, timeout=3600)
    if r.returncode != 0 or not os.path.isfile(dst):
        raise RuntimeError("realesrgan-ncnn-vulkan failed: " + (r.stderr or r.stdout)[-300:])


def finish_size(path, scale, long_px):
    """Scale 2 (model gave 4x) and --long both resize with Lanczos; returns final size."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    w, h = im.size
    if scale == 2:
        w, h = w // 2, h // 2
    if long_px and max(w, h) > long_px:
        k = long_px / max(w, h)
        w, h = round(w * k), round(h * k)
    if (w, h) != im.size:
        im = im.convert("RGB").resize((w, h), Image.LANCZOS)
        im.save(path)
    return [w, h]


def main_ncnn(a):
    import time
    t0 = time.time()
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    jobs = [(a.inp, a.out)]
    if os.path.isdir(a.inp):
        jobs = [(os.path.join(a.inp, f), os.path.join(a.out, os.path.splitext(f)[0] + ".png")) for f in sorted(os.listdir(a.inp))
                if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"))]
    res = []
    for src, dst in jobs:
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
        run_ncnn(src, dst, a.scale, a.tile)
        size = finish_size(dst, a.scale, a.long)
        res.append({"in": src, "out": dst, "in_size": list(Image.open(src).size), "out_size": size})
    r0 = res[0] if res else {}
    emit({"ok": True, "tool": "upscale", "backend": "ncnn", "model": "realesrgan-x4plus (ncnn-vulkan)", "in": a.inp, "out": a.out,
          "in_size": r0.get("in_size"), "out_size": r0.get("out_size"), "count": len(res), "results": res, "scale": a.scale,
          "tile": a.tile, "seconds": round(time.time() - t0, 2)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="auto", choices=["auto", "ncnn", "torch"])
    ap.add_argument("--long", type=int, default=0, help="final long side in px (e.g. 18000); 0 = keep the model output")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=int, default=4, choices=[2, 4])
    ap.add_argument("--tile", type=int, default=512, help="core tile size in input px; 0 = no tiling")
    ap.add_argument("--pad", type=int, default=24, help="overlap in input px, discarded after inference")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--fp32", action="store_true")
    a = ap.parse_args()
    try:
        if a.backend == "ncnn" or (a.backend == "auto" and ncnn_available()):
            if not ncnn_available():
                raise RuntimeError("realesrgan-ncnn-vulkan not installed at " + NCNN_DIR)
            return main_ncnn(a)
        import numpy as np, torch
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        t0 = time.time()
        dev = pick_device(a.device)
        half = dev == "cuda" and not a.fp32
        if dev == "cuda":
            torch.cuda.reset_peak_memory_stats()
        model = load_model(dev, half)
        if os.path.isdir(a.inp):  # batch: every image in the folder -> same name in --out folder
            jobs = [(os.path.join(a.inp, f), os.path.join(a.out, os.path.splitext(f)[0] + ".png"))
                    for f in sorted(os.listdir(a.inp)) if f.lower().endswith((".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"))]
        else:
            jobs = [(a.inp, a.out)]
        results = []
        for src, dst in jobs:
            im = Image.open(src)
            alpha = im.getchannel("A") if "A" in im.getbands() else None
            rgb = np.array(im.convert("RGB"))
            oim = Image.fromarray(upscale_array(rgb, model, dev, half, a.scale, a.tile, a.pad))
            if alpha is not None:
                oim.putalpha(alpha.resize(oim.size, Image.BICUBIC))
            os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
            oim.save(dst)
            results.append({"in": src, "out": dst, "in_size": [rgb.shape[1], rgb.shape[0]], "out_size": list(oim.size)})
        r0 = results[0] if results else {}
        emit({"ok": True, "tool": "upscale", "model": "RealESRGAN_x4plus", "in": a.inp, "out": a.out,
              "in_size": r0.get("in_size"), "out_size": r0.get("out_size"), "count": len(results), "results": results,
              "scale": a.scale, "tile": a.tile, "pad": a.pad, "device": dev, "fp16": half,
              "seconds": round(time.time() - t0, 2),
              "vram_peak_mb": round(torch.cuda.max_memory_allocated() / 2**20) if dev == "cuda" else 0})
    except Exception as e:
        emit({"ok": False, "tool": "upscale", "error": f"{type(e).__name__}: {e}"}, 1)


if __name__ == "__main__":
    main()
