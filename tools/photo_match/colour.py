"""Per-part colour check: mean CIELAB inside the photo's SAM mask (eroded) for the photo and a render at the photo camera, and dE2000.

usage: colour.py render.png [render2.png ...] [--json out.json] [--photo content_crop.png] [--masks dir] [--parts a,b,c]
The render is cropped to the photo's aspect (1080x1349) and resized to the photo, like the light zones. Feeds score.py as {"colors": {part: dE}}.
"""
import json, sys, numpy as np, cv2

PHOTO = 'A:/SKETCHUP/FurniMaker/review/model_proof/bedroom39/ai_tools/content_crop.png'
MASKS = 'A:/SKETCHUP/FurniMaker/review/photo_match_bed39/sam2/'
PARTS = ['pillowL', 'pillowR', 'bolster', 'coverlet', 'runner', 'mattress', 'frame', 'head_inner', 'head_outer', 'bench_body', 'rug']
# rug has its own wall-set mask
ALT = {'rug': 'A:/SKETCHUP/FurniMaker/review/model_proof/bedroom39/ai_tools/sam_wall/'}


def lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255.0, cv2.COLOR_BGR2Lab)  # float32 BGR 0..1 -> L 0..100, a/b signed


def de2000(l1, l2):
    L1, a1, b1 = l1; L2, a2, b2 = l2
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2); Cb = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1 = np.degrees(np.arctan2(b1, a1p)) % 360; h2 = np.degrees(np.arctan2(b2, a2p)) % 360
    dL = L2 - L1; dC = C2p - C1p
    dh = h2 - h1
    dh = dh - 360 if dh > 180 else dh + 360 if dh < -180 else dh
    dH = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lb = (L1 + L2) / 2; Cbp = (C1p + C2p) / 2
    hs = h1 + h2
    hb = hs / 2 if abs(h1 - h2) <= 180 else (hs + 360) / 2 if hs < 360 else (hs - 360) / 2
    T = 1 - 0.17 * np.cos(np.radians(hb - 30)) + 0.24 * np.cos(np.radians(2 * hb)) + 0.32 * np.cos(np.radians(3 * hb + 6)) - 0.20 * np.cos(np.radians(4 * hb - 63))
    dth = 30 * np.exp(-(((hb - 275) / 25) ** 2))
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lb - 50) ** 2 / np.sqrt(20 + (Lb - 50) ** 2); Sc = 1 + 0.045 * Cbp; Sh = 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    return float(np.sqrt((dL / Sl) ** 2 + (dC / Sc) ** 2 + (dH / Sh) ** 2 + Rt * (dC / Sc) * (dH / Sh)))


def load_render(p):
    i = cv2.imread(p); h, w = i.shape[:2]
    return cv2.resize(i[:int(round(w * 1349 / 1080))], (1080, 1349), interpolation=cv2.INTER_AREA)


def part_mask(k, masks=MASKS, erode=7):
    m = cv2.imread((ALT.get(k, masks)) + k + '.png', 0)[:1349] > 127
    return cv2.erode(m.astype(np.uint8), np.ones((erode, erode), np.uint8)) > 0


def mean_lab(img, m):
    return lab(img)[m].mean(0)


def measure(render, photo=PHOTO, parts=PARTS, masks=MASKS):
    ph = cv2.imread(photo)[:1349]; r = load_render(render); out = {}
    for k in parts:
        m = part_mask(k, masks)
        if m.sum() < 50: continue
        p, q = mean_lab(ph, m), mean_lab(r, m)
        out[k] = {'photo': [round(float(x), 1) for x in p], 'render': [round(float(x), 1) for x in q], 'dE': round(de2000(p, q), 2)}
    return out


if __name__ == '__main__':
    a = sys.argv[1:]; js = None; parts = PARTS; ph = PHOTO
    if '--json' in a: i = a.index('--json'); js = a[i + 1]; del a[i:i + 2]
    if '--parts' in a: i = a.index('--parts'); parts = a[i + 1].split(','); del a[i:i + 2]
    if '--photo' in a: i = a.index('--photo'); ph = a[i + 1]; del a[i:i + 2]
    res = {}
    for f in a:
        res[f] = measure(f, ph, parts)
        print(f)
        for k, v in res[f].items(): print(f"  {k:11s} photo L{v['photo'][0]:5.1f} a{v['photo'][1]:5.1f} b{v['photo'][2]:5.1f} | render L{v['render'][0]:5.1f} a{v['render'][1]:5.1f} b{v['render'][2]:5.1f} | dE2000 {v['dE']:5.2f}")
    if js: json.dump(res, open(js, 'w'), indent=1)
