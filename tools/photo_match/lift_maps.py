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
# round 9: V-Ray now gets the same relief (bump from the picture), so both renderers sit near the Cycles std of round 8; each finish is scaled by photo std / that std (texture.py per part)
FINISH_CONTRAST = {'duvet_white': 2.0, 'duvet_skirt': 2.0, 'bolster_greige': 14.0, 'throw_charcoal': 3.0, 'mattress_cover': 5.8, 'velvet_cream': 1.2, 'velvet_greige': 0.8, 'velvet_back': 0.8, 'velvet_deep': 0.8, 'boucle_oat': 3.8, 'bench_pad': 3.8,
                   'pillow_greige': 0.7, 'pillow_greige_r': 0.7}
CONTRAST['poly_wool_fine'] = 8.0
# round 10: measured on the v9 renders (render std / photo std): runner .37 -> x2.7, rug .31-.42 -> x2.3, coverlet too contrasty -> x0.72, head_inner x2.3 too busy -> x0.45
# (the round-10 x2.7 / x2.3 contrast changes were tried and did not raise texture sims in the A/B: not applied)
# round 9: real height maps. Each scan's own CC0 normal map (Poly Haven, 2k, A:\SKETCHUP\FurniMakerssetsabric_pbr\polyhaven; ambientCG Fabric061 in assets/textures) is integrated to a height picture
# (Frankot-Chellappa) at 1024 px: bump_<finish>.jpg, same tiling as the diffuse, used as the Cycles bump height. Manifest with source URL and licence: engine/architect_engine/assets/bed_cloth/fabric_pbr_manifest.json
PBR_DIR = os.environ.get('FABRIC_PBR_DIR', 'A:/SKETCHUP/FurniMaker/assets/fabric_pbr/polyhaven')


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


# round 10 (texture ceiling REPORT.md): finish -> (streak angle deg in the map, streak length px, share of the streaked high-pass); the weave's high-pass is smeared along that line and
# renormalised to its own std, so the orientation histogram moves toward the photo's (throw: near-horizontal + diagonal creases; bolster: lengthwise crinkle; head back: horizontal streaks)
ANISO = {}  # round 10 tried streak filters on throw/bolster/head back/coverlet; no gain in the A/B, so empty (set entries to re-enable)


def streak(rel, ang, ln, share):
    k = np.zeros((ln * 2 + 1, ln * 2 + 1), np.float32)
    c = ln
    cv2.line(k, (int(round(c - ln * np.cos(np.radians(ang)))), int(round(c + ln * np.sin(np.radians(ang))))), (int(round(c + ln * np.cos(np.radians(ang)))), int(round(c - ln * np.sin(np.radians(ang))))), 1.0, 1)
    k /= k.sum()
    low = cv2.GaussianBlur(rel, (0, 0), 2.5)
    hp = rel - low
    sm = np.stack([cv2.filter2D(hp[:, :, i], -1, k, borderType=cv2.BORDER_WRAP) for i in range(3)], 2)
    sm *= hp.std() / max(sm.std(), 1e-6)
    return np.clip(low + (1 - share) * hp + share * sm, 0.0, None)


def lift(im, tgt, c=1.0, aniso=None):
    x = im.astype(np.float32) / 255.0
    rel = x / np.maximum(x.reshape(-1, 3).mean(0), 1e-3)          # neutral, mean 1 per channel
    if aniso:
        rel = streak(rel, *aniso)
    rel = np.clip(1 + (rel - 1) * c, 0.0, None)
    sc = tgt
    for _ in range(6):
        y = shoulder(rel * sc)
        sc *= tgt / max(float(y.mean()), 1e-3)
    return shoulder(rel * sc)


def normal_path(raw):
    b = os.path.basename(raw)
    if b.startswith('Fabric061'):
        return os.path.join(os.path.dirname(raw), 'Fabric061_1K-JPG_NormalGL.jpg')
    name = b.split('_diff')[0]
    p = os.path.join(PBR_DIR, name, name + '_nor_2k.jpg')
    return p if os.path.exists(p) else None


def height_from_normal(path, size=1024):
    n = cv2.imread(path)[:, :, ::-1].astype(np.float32) / 127.5 - 1.0     # RGB -> x right, y up (OpenGL)
    n = cv2.resize(n, (size, size), interpolation=cv2.INTER_AREA)
    nz = np.maximum(n[:, :, 2], 0.2)
    gx, gy = -n[:, :, 0] / nz, -n[:, :, 1] / nz                          # dh/dx, dh/dy (y up)
    k = np.fft.fftfreq(size) * 2 * np.pi
    kx, ky = np.meshgrid(k, k)
    den = kx ** 2 + ky ** 2; den[0, 0] = 1
    h = np.fft.ifft2((-1j * kx * np.fft.fft2(gx) + 1j * ky * np.fft.fft2(gy)) / den).real   # image rows run down, so y up = -row
    h -= h.mean()
    return np.clip(0.5 + h / (6 * h.std() + 1e-6), 0, 1)


if __name__ == '__main__':
    for fid, raw in BF.RAW_DIFF.items():
        st = BF.FINISHES[fid]['texture']['set']
        tgt = target_mean(BF.FINISHES[fid]['color'])
        y = lift(cv2.imread(raw), tgt, FINISH_CONTRAST.get(fid, CONTRAST.get(st, 1.0)), ANISO.get(fid))
        cv2.imwrite(os.path.join(OUT, f'lift_{fid}.jpg'), (y * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 95])
        npth = normal_path(raw)
        if npth:
            cv2.imwrite(os.path.join(OUT, f'bump_{fid}.jpg'), (height_from_normal(npth) * 255 + .5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(fid, 'bump' if npth else 'no bump', 'tint', BF.FINISHES[fid]['color'], 'map mean %.3f' % y.mean(), 'std/mean %.3f' % (y.mean(2).std() / y.mean()))
