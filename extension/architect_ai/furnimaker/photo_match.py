"""A render of a model set against the photo it was built from: how far apart they are, where, and what to change.

    python photo_match.py photo.jpg render.png out_dir [--crop x0 y0 x1 y1]
    python photo_match.py --selftest

Writes out_dir/compare.jpg (photo | render), out_dir/lightmap.jpg (the photo's brightness, the render's, and where the
render is brighter (red) or darker (blue)), and prints one JSON object: the mean difference (of 255, on blurred colour,
so a few pixels of misalignment do not count), an 8 x 8 grid of brightness and warmth differences, contrast, saturation
and mean brightness of each, and advice in words. The render is resized to the photo (or its crop); the two must be
taken from the same viewpoint for the numbers to mean anything. Measures colour and light only: never the model's shape.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

N = 8


def _blur(im):
    return np.asarray(im.filter(ImageFilter.GaussianBlur(max(2, im.width // 120)))).astype(float)


def measure(photo, render):
    """photo, render: PIL RGB of the same size. Returns the numbers and the advice."""
    p, m = _blur(photo), _blur(render)
    lum = lambda a: a @ [0.2126, 0.7152, 0.0722]
    pl, ml = lum(p), lum(m)
    d = ml - pl
    warm = (m[..., 0] - m[..., 2]) - (p[..., 0] - p[..., 2])
    H, W = pl.shape
    cell = lambda a: [[round(float(a[r * H // N:(r + 1) * H // N, c * W // N:(c + 1) * W // N].mean()), 1) for c in range(N)] for r in range(N)]
    sat = lambda a: float((a.max(-1) - a.min(-1)).mean())
    out = {
        'difference': round(float(np.abs(m - p).mean()), 1),
        'brightness': {'photo': round(float(pl.mean()), 1), 'render': round(float(ml.mean()), 1)},
        'contrast': {'photo': round(float(pl.std()), 1), 'render': round(float(ml.std()), 1)},
        'saturation': {'photo': round(sat(p), 1), 'render': round(sat(m), 1)},
        'warmth': round(float(warm.mean()), 1),
        'brightness_grid': cell(d), 'warmth_grid': cell(warm),
    }
    out['advice'] = advice(out)
    return out, d


def advice(r):
    """What to change, in the order it matters (thresholds in grey levels of 255, judged by eye on the bedroom)."""
    tips = []
    b = r['brightness']['render'] - r['brightness']['photo']
    if abs(b) > 8:
        tips.append(f"the render is {abs(b):.0f} {'brighter' if b > 0 else 'darker'} overall: {'lower' if b > 0 else 'raise'} the exposure")
    c = r['contrast']['render'] - r['contrast']['photo']
    if c < -4:
        tips.append(f"its light is flatter than the photo's (contrast {r['contrast']['render']} against {r['contrast']['photo']}): weaker soft fills, stronger lamps, so shadows and falloff show")
    elif c > 4:
        tips.append(f"its light is harsher than the photo's (contrast {r['contrast']['render']} against {r['contrast']['photo']}): more soft fill")
    w = r['warmth']
    if abs(w) > 6:
        tips.append(f"it is {'warmer (yellower)' if w > 0 else 'cooler (bluer)'} than the photo: {'lower' if w > 0 else 'raise'} the camera's white balance kelvin")
    s = r['saturation']['render'] - r['saturation']['photo']
    if abs(s) > 5:
        tips.append(f"its colours are {'stronger' if s > 0 else 'paler'} than the photo's: {'less' if s > 0 else 'more'} colour in the materials or the light")
    g = np.array(r['brightness_grid'])
    worst = sorted(((abs(g[i, j]), i, j) for i in range(N) for j in range(N)), reverse=True)[:3]
    where = lambda i, j: f"{['top', 'upper', 'middle', 'lower', 'bottom'][min(4, i * 5 // N)]} {['left', 'left of centre', 'centre', 'right of centre', 'right'][min(4, j * 5 // N)]}"
    for v, i, j in worst:
        if v > 25:
            tips.append(f"{where(i, j)}: the render is {v:.0f} {'brighter' if g[i, j] > 0 else 'darker'} there (a light, a material, or the shape differs)")
    return tips or ['the render and the photo agree within the thresholds']


def run(photo_path, render_path, out_dir, crop=None):
    photo = Image.open(photo_path).convert('RGB')
    if crop:
        W, H = photo.size
        photo = photo.crop((round(crop[0] * W), round(crop[1] * H), round(crop[2] * W), round(crop[3] * H)))
    render = Image.open(render_path).convert('RGB').resize(photo.size, Image.LANCZOS)
    os.makedirs(out_dir, exist_ok=True)
    res, d = measure(photo, render)
    h = 760
    a, b = (im.resize((round(im.width * h / im.height), h)) for im in (photo, render))
    side = Image.new('RGB', (a.width + b.width + 10, h), 'white')
    side.paste(a, (0, 0))
    side.paste(b, (a.width + 10, 0))
    side.save(os.path.join(out_dir, 'compare.jpg'), quality=90)
    lum = lambda im: np.clip(_blur(im) @ [0.2126, 0.7152, 0.0722], 0, 255).astype(np.uint8)
    rgb = np.zeros(d.shape + (3,))
    rgb[..., 0] = np.clip(d / 60, 0, 1)
    rgb[..., 2] = np.clip(-d / 60, 0, 1)
    rgb[..., 1] = np.clip(1 - np.abs(d) / 60, 0, 1) * 0.5
    maps = [Image.fromarray(lum(photo)).convert('RGB'), Image.fromarray(lum(render)).convert('RGB'), Image.fromarray((rgb * 255).astype(np.uint8))]
    W, H = photo.size
    lm = Image.new('RGB', (W * 3 + 20, H), 'white')
    for i, im in enumerate(maps):
        lm.paste(im, (i * (W + 10), 0))
    lm.save(os.path.join(out_dir, 'lightmap.jpg'), quality=88)
    res.update({'ok': True, 'compare': os.path.join(out_dir, 'compare.jpg'), 'lightmap': os.path.join(out_dir, 'lightmap.jpg')})
    return res


def selftest():
    rng = np.random.default_rng(1)
    base = (rng.random((120, 160, 3)) * 120 + 60).astype(np.uint8)
    same, _ = measure(Image.fromarray(base), Image.fromarray(base))
    bright = np.clip(base.astype(int) + 30, 0, 255).astype(np.uint8)
    lit, _ = measure(Image.fromarray(base), Image.fromarray(bright))
    cool = base.copy()
    cool[..., 0] = (cool[..., 0] * 0.8).astype(np.uint8)
    blue, _ = measure(Image.fromarray(base), Image.fromarray(cool))
    ok = same['difference'] == 0 and 'agree' in same['advice'][0] and any('brighter overall' in t for t in lit['advice']) and \
        any('cooler' in t for t in blue['advice']) and len(lit['brightness_grid']) == N
    return {'ok': bool(ok), 'same': same['difference'], 'brighter': lit['advice'][:1], 'cooler': [t for t in blue['advice'] if 'cooler' in t][:1]}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('photo', nargs='?')
    ap.add_argument('render', nargs='?')
    ap.add_argument('out_dir', nargs='?')
    ap.add_argument('--crop', nargs=4, type=float)
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    try:
        res = selftest() if a.selftest else run(a.photo, a.render, a.out_dir, a.crop)
    except Exception as e:  # the caller reads one JSON line
        res = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    print(json.dumps(res))
    sys.exit(0 if res.get('ok') else 1)
