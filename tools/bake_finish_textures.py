"""Bakes each textured finish's colour map so it shows the finish's own colour (SketchUp, previews and renders alike).

The CC0 photos keep their grain, veining and weave but rarely their finish's colour: walnut_veneer_02 is a pale wood (mean
sRGB 169,137,114 for a 104,70,46 walnut), rough_linen is blue and serves every linen colour. SketchUp's own colourise either
keeps the photo's lightness (tint: walnut stays pale) or washes it out, so the colour is baked into a copy here instead:
  tint finishes (one weave, many colours): the photo's grain as luminance around 1.0, times the finish colour;
  photo finishes: each channel scaled (in linear light) so the photo's mean becomes the finish colour.
Writes assets/textures/_baked/<finish id>.jpg (gitignored with the textures) and _baked/manifest.json; finishes.py uses a
baked file when it is there and newer than its source. Needs Pillow (system Python); the engine itself only reads files.
Run after tools/fetch_textures.py:  py tools/bake_finish_textures.py [finish ids...]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
from architect_engine.furniture import finishes as F  # noqa: E402

OUT = ROOT / "assets" / "textures" / "_baked"
ACROSS = {"walnut_veneer_02", "teak_veneer", "plywood"}  # wood photos whose grain runs left-right (checked on the baked-map sheet)
LUT_LIN = [((v / 255) / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4) for v in range(256)]


def shoulder(x):
    """Linear up to 0.8, then rolls off smoothly to 1.0: a brightened white marble keeps its veins instead of clipping."""
    import math
    return x if x <= 0.8 else 0.8 + 0.2 * (1 - math.exp(-(x - 0.8) / 0.2))


def to_srgb(x):
    x = min(max(shoulder(x), 0.0), 1.0)
    return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def lin_mean(img):
    """Mean of each channel in linear light, from a 256-bin histogram (fast, exact for 8-bit)."""
    h = img.histogram()
    out = []
    for c in range(3):
        bins = h[c * 256:(c + 1) * 256]
        n = sum(bins) or 1
        out.append(sum(b * LUT_LIN[v] for v, b in enumerate(bins)) / n)
    return out


def bake(fid, m, src, dst):
    img = Image.open(src).convert("RGB")
    col = [LUT_LIN[int(c)] for c in m["color"][:3]]
    if F.PBR[fid][3]:  # the set's tint flag (the finish record says false once a baked map exists)
        g = img.convert("L")  # the grain only: the photo's own hue is dropped
        hist = g.histogram()
        n = sum(hist)
        mean = sum(b * LUT_LIN[v] for v, b in enumerate(hist)) / n
        acc, p95 = 0, 255
        for v, b in enumerate(hist):
            acc += b
            if acc >= 0.95 * n:
                p95 = v
                break
        ref = mean  # the grain around 1.0; the shoulder in to_srgb keeps the lit part of a block wall from burning out
        bands = [g.point([round(255 * to_srgb(LUT_LIN[v] / ref * c)) for v in range(256)]) for c in col]
    else:
        mean = lin_mean(img)
        gains = [min(max(c / max(mu, 1e-4), 0.2), 3.0) for c, mu in zip(col, mean)]
        bands = [band.point([round(255 * to_srgb(LUT_LIN[v] * k)) for v in range(256)]) for band, k in zip(img.split(), gains)]
    out = Image.merge("RGB", bands)
    turn = F.PBR[fid][2] in ACROSS
    if turn:  # the grain runs across this photo: turned so it runs along V, as Builder.grain lays it (along the part)
        out = out.transpose(Image.Transpose.ROTATE_90)
        maps = m["texture"]["maps"]
        if maps.get("rough"):
            Image.open(maps["rough"]).transpose(Image.Transpose.ROTATE_90).save(dst.with_name(f"{fid}_rough.jpg"), quality=92)
        if maps.get("nor_gl"):  # a normal map turned 90 deg anticlockwise: (x, y) becomes (-y, x)
            r, g, b = Image.open(maps["nor_gl"]).convert("RGB").transpose(Image.Transpose.ROTATE_90).split()
            Image.merge("RGB", (g.point(lambda v: 255 - v), r, b)).save(dst.with_name(f"{fid}_nor_gl.jpg"), quality=95)
    out.save(dst, quality=92)
    return [round(255 * to_srgb(v)) for v in lin_mean(out)]


def main(only):
    OUT.mkdir(parents=True, exist_ok=True)
    man_file = OUT / "manifest.json"
    man = json.loads(man_file.read_text(encoding="utf-8")) if man_file.exists() else {}
    for fid, m in F.FINISHES.items():
        tex = m.get("texture")
        if not tex or not tex.get("available") or (only and fid not in only):
            continue
        src = Path(tex["maps"].get("diff_src") or tex["maps"]["diff"])
        if src.parent == OUT:
            continue
        dst = OUT / f"{fid}.jpg"
        got = bake(fid, m, src, dst)
        man[fid] = {"source": str(src.relative_to(ROOT / "assets" / "textures")), "tint": bool(F.PBR[fid][3]), "colour": m["color"][:3], "baked_mean": got}
        print(fid, m["color"][:3], "->", got)
    man_file.write_text(json.dumps(man, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
