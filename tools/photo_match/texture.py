"""Per-part detail/texture similarity: photo vs render inside the same eroded SAM mask, both at the photo's 1080x1349.

Two statistics of the luminance high-pass (image minus its Gaussian blur, sigma 2.5 px): the std (contrast of the weave/wrinkles) and the
magnitude-weighted gradient-orientation histogram (direction of the folds/quilting, 12 bins over 180 deg). similarity in 0..1:
  sim = 0.5 * min(std_r/std_p, std_p/std_r) + 0.5 * (1 - 0.5 * L1(hist_p, hist_r))
Feeds score.py as {"texture": {part: sim}}.  usage: texture.py render.png [render2.png ...] [--json out.json]
"""
import json, sys, numpy as np, cv2
sys.path.insert(0, __import__('os').path.dirname(__file__))
import colour as C


def stats(img, m):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hp = g - cv2.GaussianBlur(g, (0, 0), 2.5)
    gx, gy = cv2.Sobel(hp, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(hp, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)[m]; ang = (np.degrees(np.arctan2(gy, gx)) % 180)[m]
    h, _ = np.histogram(ang, bins=12, range=(0, 180), weights=mag); h = h / max(h.sum(), 1e-9)
    return float(hp[m].std()), h


def similarity(ph, r, m):
    sp, hp_ = stats(ph, m); sr, hr = stats(r, m)
    s = min(sr / max(sp, 1e-6), sp / max(sr, 1e-6))
    return {'std_photo': round(sp, 2), 'std_render': round(sr, 2), 'hist_L1': round(float(np.abs(hp_ - hr).sum()), 3),
            'sim': round(0.5 * s + 0.5 * (1 - 0.5 * float(np.abs(hp_ - hr).sum())), 3)}


def measure(render, parts=C.PARTS, photo=C.PHOTO):
    ph = cv2.imread(photo)[:1349]; r = C.load_render(render)
    return {k: similarity(ph, r, C.part_mask(k)) for k in parts if C.part_mask(k).sum() >= 50}


if __name__ == '__main__':
    a = sys.argv[1:]; js = None
    if '--json' in a: i = a.index('--json'); js = a[i + 1]; del a[i:i + 2]
    res = {}
    for f in a:
        res[f] = measure(f); print(f)
        for k, v in res[f].items(): print(f"  {k:11s} std photo {v['std_photo']:5.2f} render {v['std_render']:5.2f} | hist L1 {v['hist_L1']:.3f} | sim {v['sim']:.3f}")
    if js: json.dump(res, open(js, 'w'), indent=1)
