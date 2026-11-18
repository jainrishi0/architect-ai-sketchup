"""Smoke selftest: portable Real-ESRGAN (ncnn) upscales a small synthetic render 4x; size exact, sharper than bicubic.
usage: python test_upscale_ncnn.py   (skips with exit 0 + 'SKIP' when the tool is not installed)"""
import json, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import upscale


def lap_var(im):
    g = np.asarray(im.convert("L"), np.float64)
    l = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return float(l.var())


def main():
    if not upscale.ncnn_available():
        print("SKIP: realesrgan-ncnn-vulkan not installed"); return 0
    d = tempfile.mkdtemp(dir=os.environ.get("ARCHITECT_AI_TMP", r"A:\AI_MODELS\realesrgan_ncnn"))
    src, dst = os.path.join(d, "in.png"), os.path.join(d, "out.png")
    im = Image.new("RGB", (320, 200), (200, 180, 150)); dr = ImageDraw.Draw(im)
    dr.rectangle([20, 20, 150, 120], fill=(90, 60, 40)); dr.line([0, 150, 320, 130], fill=(30, 30, 30), width=2)
    dr.ellipse([200, 40, 290, 130], outline=(250, 250, 240), width=3)
    im = im.filter(ImageFilter.GaussianBlur(0.8)); im.save(src)
    r = subprocess.run([sys.executable, os.path.join(HERE, "upscale.py"), "--in", src, "--out", dst, "--backend", "ncnn", "--scale", "4"], capture_output=True, text=True)
    j = json.loads(r.stdout.strip().splitlines()[-1]); assert j["ok"], j
    out = Image.open(dst); assert out.size == (1280, 800), out.size
    bic = im.resize(out.size, Image.BICUBIC)
    a, b = lap_var(out), lap_var(bic); print(f"size {out.size} laplacian_var esrgan={a:.1f} bicubic={b:.1f}")
    assert a > b, "not sharper than bicubic"
    # --long clamps the long side
    dst2 = os.path.join(d, "out2.png")
    r = subprocess.run([sys.executable, os.path.join(HERE, "upscale.py"), "--in", src, "--out", dst2, "--backend", "ncnn", "--long", "1000"], capture_output=True, text=True)
    assert Image.open(dst2).size == (1000, 625), Image.open(dst2).size
    for f in (src, dst, dst2): os.remove(f)
    os.rmdir(d); print("PASS"); return 0


if __name__ == "__main__":
    sys.exit(main())
