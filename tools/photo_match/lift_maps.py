"""Per-finish neutral copies of the library fabric scans used by the bed's tinted finishes.
usage: lift_maps.py   -> engine/architect_engine/assets/bed_cloth/lift_<finish>.jpg, read by bedroom_furn._reg.
Why: SketchUp's tint (COLORIZE_TINT) takes the hue and saturation from the finish colour but the LIGHTNESS from the picture, so V-Ray sees
a finish as dark or light as its map, whatever its colour value; the Cycles driver (render_studio_blender.tint_normalise) divides the scan's own
per-channel mean out and multiplies the finish colour back in, so there the colour value is the albedo. Each finish therefore gets its own copy:
every channel divided by its mean (a neutral weave), set to the finish colour's own luminance (sRGB) as its mean, contrast kept (CONTRAST per scan set),
soft shoulder above 0.9 (no clipping). Both renderers then see the same albedo and the scan only adds the weave. Re-run after changing colour_fit.json."""
import os, sys, numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'engine'))
from architect_engine import bedroom_furn as BF
OUT = os.path.join(os.path.dirname(BF.__file__), 'assets', 'bed_cloth')
CONTRAST = {'poly_wool_fine': 3.2, 'curly_teddy_natural': 2.2, 'Fabric061': 1.25, 'cotton_jersey': 3.5}  # the loop pile / boucle / weave must read at render size
# round 6 (owner: textures missing): the cotton_jersey scan has ~2 % relative contrast, so velvet / bolster / mattress / throw / tray renders were flat colour; per-finish overrides below are matched to the photo's measured high-pass std (texture.py)
FINISH_CONTRAST = {'duvet_white': 3.2, 'bolster_greige': 6.0, 'throw_charcoal': 2.4, 'mattress_cover': 5.0, 'velvet_cream': 1.6, 'velvet_greige': 1.3, 'velvet_back': 1.3, 'velvet_deep': 1.3, 'boucle_oat': 2.4, 'bench_pad': 2.4}


def lin(v):
    v = np.asarray(v, float) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def enc(l):
    l = np.clip(l, 0, 1)
    return np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055)


def target_mean(rgb):
    y = float(lin(rgb) @ np.array([0.2126, 0.7152, 0.0722]))
    return float(np.clip(enc(y), 0.05, 0.96))


def shoulder(y):
    return np.where(y <= 0.9, y, 0.9 + 0.1 * (1 - np.exp(-(y - 0.9) / 0.1)))


def lift(im, tgt, c=1.0):
    x = im.astype(np.float32) / 255.0
    rel = x / np.maximum(x.reshape(-1, 3).mean(0), 1e-3)          # neutral, mean 1 per channel
    rel = np.clip(1 + (rel - 1) * c, 0.0, None)
    sc = tgt
    for _ in range(6):
        y = shoulder(rel * sc)
        sc *= tgt / max(float(y.mean()), 1e-3)
    return shoulder(rel * sc)


if __name__ == '__main__':
    for fid, raw in BF.RAW_DIFF.items():
        st = BF.FINISHES[fid]['texture']['set']
        tgt = target_mean(BF.FINISHES[fid]['color'])
        y = lift(cv2.imread(raw), tgt, FINISH_CONTRAST.get(fid, CONTRAST.get(st, 1.0)))
        cv2.imwrite(os.path.join(OUT, f'lift_{fid}.jpg'), (y * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
        print(fid, 'tint', BF.FINISHES[fid]['color'], 'map mean %.3f' % y.mean(), 'std/mean %.3f' % (y.mean(2).std() / y.mean()))
