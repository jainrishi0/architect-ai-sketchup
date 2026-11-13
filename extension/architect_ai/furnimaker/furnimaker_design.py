"""FurniMaker design route: one furniture photo -> a design for a clean parametric model (style choices and the colour
of each part), so SketchUp builds the piece from proper parts like a library model instead of a scanned surface.

Local only: the style is read by the vision model in Ollama (qwen2.5vl), the colours are measured from the photo's own
pixels (the vision model only names the colour family, which picks the matching pixel cluster). Nothing is uploaded.

    python furnimaker_design.py PHOTO KIND OUT.json [--crop X0 Y0 X1 Y1] [--model qwen2.5vl:7b]

OUT.json: {"ok", "kind", "design": {choice: value}, "colours": {part: [r, g, b]}, "said": {...}, "notes": [...], "stats"}.
--crop: the piece's box in the photo as fractions 0-1 (a room photo with several pieces).
"""
import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.request

import numpy as np
from PIL import Image

# Per kind: the choices the builder understands (first = default) and the parts whose colour is measured.
QUESTIONS = {
    'bench': {
        'choices': {
            'arms': ({'scroll': 'the ends curl over into a rolled scroll', 'square': 'upholstered block arms',
                      'bolster': 'a round cushion lying across each end', 'none': 'a flat bench without arms'}),
            'arm_position': {'set_in': 'the arms stand in from the ends and the seat runs on past them',
                             'ends': 'the arms are at the very ends'},
            'base': {'slab_legs': 'one wide flat leg or panel under each end', 'four_legs': 'four separate legs',
                     'metal_frame': 'a thin metal frame or sled', 'plinth': 'a solid base down to the floor'},
            'upholstery': {'velvet': 'velvet with a soft sheen', 'linen': 'flat woven linen or cotton', 'boucle': 'looped boucle',
                           'leather': 'leather'},
            'sides': {'contrast': 'the front and back faces of the seat are a different, darker frame material',
                      'upholstered': 'the front and back faces are covered in the same upholstery'},
            'frame_material': {'lacquer': 'a smooth solid colour (painted, lacquered or black) with no wood grain',
                               'wood': 'natural wood with clearly visible grain lines', 'metal': 'metal', 'leather': 'leather'},
            'accent': {'none': 'no metal trim', 'brass': 'bright brass or gold trim lines', 'bronze': 'bronze, champagne or dark gold trim lines',
                       'chrome': 'silver or chrome trim lines', 'black': 'black metal trim lines'},
        },
        'colours': {'upholstery': 'the upholstery (seat and arms)', 'frame': 'the frame, legs and side faces'},
    },
    'side_table': {
        'choices': {
            'style': {'c_table': 'a C shape: a top, one upright side and a base plate on the floor',
                      'pedestal': 'one central column on a foot', 'four_legs': 'four legs', 'block': 'a solid cube or drum'},
            'shape': {'square': 'square or rectangular top', 'round': 'round top'},
            'top': {'smoked_glass': 'dark tinted or mirrored glass', 'clear_glass': 'clear glass', 'marble': 'marble or stone',
                    'wood': 'wood', 'metal': 'metal'},
            'frame_material': {'metal': 'metal', 'wood': 'wood', 'glass': 'glass'},
            'accent': {'none': 'no metal trim', 'brass': 'brass or gold edges', 'bronze': 'bronze edges',
                       'chrome': 'silver or chrome edges', 'black': 'black metal edges'},
            'styling': {'none': 'nothing standing on the top', 'decanters': 'decanters, bottles or drinking glasses standing on the top'},
        },
        'colours': {'top': 'the table top', 'frame': 'the frame or base'},
    },
}

# The colour families the vision model chooses from (a small model answers a list far better than an open question).
FAMILIES = ('red', 'burgundy', 'pink', 'dusty rose', 'terracotta', 'orange', 'mustard', 'yellow', 'olive', 'green', 'teal',
            'blue', 'navy', 'purple', 'brown', 'tan', 'beige', 'cream', 'white', 'light grey', 'grey', 'charcoal', 'black',
            'brass', 'bronze', 'chrome')

# Colour words the vision model may use -> sRGB of a typical piece in that colour (the family that picks the cluster).
NAMES = {
    'burgundy': (110, 25, 35), 'maroon': (110, 30, 35), 'wine': (115, 30, 45), 'dark red': (120, 30, 35),
    'dusty rose': (185, 115, 115), 'dusty pink': (195, 130, 130), 'rose': (190, 105, 110), 'blush': (230, 190, 185),
    'pink': (225, 150, 165), 'terracotta': (190, 95, 70), 'coral': (230, 120, 100), 'red': (175, 45, 45),
    'rust': (165, 75, 40), 'orange': (220, 120, 40), 'mustard': (200, 160, 40), 'yellow': (230, 200, 60),
    'gold': (190, 150, 70), 'brass': (181, 148, 82), 'bronze': (140, 100, 60), 'copper': (180, 100, 60),
    'olive': (110, 110, 60), 'sage': (150, 165, 135), 'emerald': (20, 110, 80), 'green': (60, 120, 70),
    'teal': (30, 110, 110), 'navy': (30, 40, 80), 'light blue': (150, 180, 210), 'blue': (50, 90, 160),
    'lavender': (180, 160, 200), 'purple': (100, 60, 120), 'dark brown': (60, 40, 30), 'walnut': (95, 65, 45),
    'chocolate': (75, 50, 35), 'brown': (110, 75, 50), 'camel': (180, 140, 90), 'tan': (190, 150, 110),
    'oak': (180, 140, 95), 'taupe': (150, 135, 120), 'beige': (215, 200, 175), 'cream': (235, 225, 205),
    'ivory': (240, 235, 220), 'off white': (236, 232, 224), 'white': (242, 242, 240), 'silver': (200, 200, 205),
    'chrome': (200, 200, 205), 'light grey': (190, 190, 190), 'light gray': (190, 190, 190), 'charcoal': (60, 60, 62),
    'dark grey': (70, 70, 72), 'dark gray': (70, 70, 72), 'grey': (128, 128, 128), 'gray': (128, 128, 128),
    'black': (25, 25, 25),
}


def linear(rgb):
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    return np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)


def from_linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c) * 255.0


def exposure(img):
    """A moody or dim photo darkens every material: the gain (linear light, 1-1.15) toward bringing the whole photo's
    brightest 1 % (bedding, walls, highlights) to near white. Capped low: a dim interior is often dim by design, and
    lifting it far washes deep colours out to pastels."""
    s = img.copy()
    s.thumbnail((400, 400))
    lum = linear(np.asarray(s).reshape(-1, 3)) @ [0.2126, 0.7152, 0.0722]
    return float(np.clip(0.8 / max(np.percentile(lum, 99), 1e-3), 1.0, 1.15))


def to_lab(rgb):
    """sRGB 0-255 (n x 3) -> CIE Lab (D65)."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz /= [0.95047, 1.0, 1.08883]
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1)


def to_rgb(lab):
    """CIE Lab (n x 3) -> sRGB 0-255 ints."""
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[:, 0] + 16) / 116
    f = np.stack([fy + lab[:, 1] / 500, fy, fy - lab[:, 2] / 200], axis=1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * [0.95047, 1.0, 1.08883]
    c = xyz @ np.array([[3.2406, -0.9689, 0.0557], [-1.5372, 1.8758, -0.2040], [-0.4986, 0.0415, 1.0570]])
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return (np.clip(c, 0, 1) * 255).round().astype(int)


def name_rgb(text):
    """The longest colour word in the text (the vision model's answer) -> its sRGB, or None."""
    t = str(text).lower().replace('_', ' ').replace('-', ' ')
    hits = [k for k in NAMES if k in t]
    return NAMES[max(hits, key=len)] if hits else None


def clusters(lab, k=8, iters=25, seed=3):
    """k-means on Lab pixels, seeded k-means++ style: (centres, labels). Fewer centres when the points have fewer
    distinct colours; a centre left without points is dropped, so every label has points."""
    rng = np.random.default_rng(seed)
    c = [lab[rng.integers(len(lab))]]
    for _ in range(1, k):
        d = np.min(((lab[:, None, :] - np.array(c)[None]) ** 2).sum(-1), axis=1)
        if d.sum() <= 1e-9: # every distinct colour already a centre
            break
        c.append(lab[rng.choice(len(lab), p=d / d.sum())])
    c = np.array(c)
    for _ in range(iters):
        lab_i = ((lab[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        new = np.array([lab[lab_i == i].mean(0) if (lab_i == i).any() else c[i] for i in range(len(c))])
        if np.allclose(new, c, atol=0.05):
            break
        c = new
    lab_i = ((lab[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
    used = np.unique(lab_i)
    return c[used], np.searchsorted(used, lab_i)


def part_colour(lab, labels, centres, want_rgb):
    """The pixel cluster that matches a colour family, as the part's base colour: hue and chroma count most for a
    coloured part (lighting changes lightness more than hue), lightness for a neutral one; a tiny cluster (< 2 % of
    the pixels: a highlight, a reflection) never wins. The colour: the cluster's median hue and lightness (the
    percentile lightness: 50, the median - a higher one washed deep colours out to pastels)."""
    want = to_lab([want_rgb])[0]
    neutral = np.hypot(want[1], want[2]) < 15
    share = np.bincount(labels, minlength=len(centres)) / len(labels)
    wl = 1.0 if neutral else 0.45
    d = np.sqrt((wl * (centres[:, 0] - want[0])) ** 2 + (centres[:, 1] - want[1]) ** 2 + (centres[:, 2] - want[2]) ** 2)
    d = np.where(share < 0.02, np.inf, d - 6 * np.log(np.maximum(share, 1e-6) / 0.1))
    i = int(np.argmin(d))
    px = lab[labels == i]
    # never darker than a real dark finish (L 14, about sRGB 36): a photo's deepest shadow is not a material
    # chroma x1.1: a photo's haze and grading grey colours a little
    est = np.array([[max(np.median(px[:, 0]), 14.0), 1.1 * np.median(px[:, 1]), 1.1 * np.median(px[:, 2])]])
    return to_rgb(est)[0].tolist(), {'cluster_share': round(float(share[i]), 3), 'delta': round(float(np.sqrt(
        ((centres[i] - want) ** 2).sum())), 1)}


def load_photo(photo):
    """The photo as the owner sees it: turned by its EXIF orientation (a phone photo), transparent areas on mid grey (a
    cut-out's hidden pixels are often black and would skew the colours)."""
    from PIL import ImageOps
    img = ImageOps.exif_transpose(Image.open(photo))
    if img.mode in ('RGBA', 'LA', 'P'):
        img = img.convert('RGBA')
        bg = Image.new('RGBA', img.size, (128, 128, 128, 255))
        img = Image.alpha_composite(bg, img)
    return img.convert('RGB')


def ask(img, kind, model, url):
    """The vision model's reading of the photo: one choice per question, a colour word per part (JSON)."""
    q = QUESTIONS[kind]
    lines = [f'The photo shows a {kind.replace("_", " ")} (if there are several pieces, the {kind.replace("_", " ")}).',
             'Answer in JSON with exactly these keys. For each key choose ONE of the listed values:']
    for key, opts in q['choices'].items():
        lines.append(f'"{key}": ' + '; '.join(f'"{v}" = {d}' for v, d in opts.items()))
    for part, d in q['colours'].items():
        lines.append(f'"{part}_colour": the colour of {d}, ONE of: ' + ', '.join(f'"{c}"' for c in FAMILIES))
    buf = io.BytesIO()
    im = img.copy()
    if max(im.size) < 896: # a small crop: enlarged, so the model sees the piece in enough detail
        k = 896 / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    im.thumbnail((1024, 1024))
    im.save(buf, 'JPEG', quality=92)
    body = {'model': model, 'stream': False, 'format': 'json', 'options': {'temperature': 0},
            'messages': [{'role': 'user', 'content': '\n'.join(lines), 'images': [base64.b64encode(buf.getvalue()).decode()]}]}
    req = urllib.request.Request(url.rstrip('/') + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            said = json.loads(json.loads(r.read())['message']['content'])
    except OSError as e:
        raise RuntimeError(f'the local vision model did not answer ({e}); start Ollama and pull {model}') from e
    except (ValueError, KeyError) as e:
        raise RuntimeError(f'the local vision model gave no readable answer ({e}); try again') from e
    if not isinstance(said, dict):
        raise RuntimeError('the local vision model gave no readable answer; try again')
    return said


def design(photo, kind, crop=None, model='qwen2.5vl:7b', url='http://localhost:11434'):
    if kind not in QUESTIONS:
        raise ValueError(f'no design for {kind}: designs exist for {", ".join(QUESTIONS)}')
    img = load_photo(photo)
    gain = exposure(img)
    if crop:
        x0, y0, x1, y1 = crop
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError(f'crop {crop}: fractions 0-1, left < right, top < bottom')
        w, h = img.size
        img = img.crop((round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h)))
    said = ask(img, kind, model, url)
    q, notes = QUESTIONS[kind], []
    chosen = {}
    for key, opts in q['choices'].items():
        v = str(said.get(key, '')).strip().lower().replace(' ', '_').replace('-', '_')
        if v not in opts:
            v = next(iter(opts))
            notes.append(f'{key}: "{said.get(key)}" is not a choice, used {v}')
        chosen[key] = v
    small = img.copy()
    small.thumbnail((200, 200))
    lin = linear(np.asarray(small).reshape(-1, 3)) * gain
    lab = to_lab(from_linear(lin))
    centres, labels = clusters(lab)
    colours, how = {}, {}
    for part in q['colours']:
        word = said.get(f'{part}_colour', '')
        want = name_rgb(word)
        if want is None:
            notes.append(f'{part} colour "{word}" not understood: grey family used')
            want = NAMES['grey']
        colours[part], how[part] = part_colour(lab, labels, centres, want)
        how[part]['word'] = word
    # wood grain cannot show on a near-black frame: a small model calls any dark frame "wood"; built as black lacquer
    if chosen.get('frame_material') == 'wood' and 'frame' in colours and to_lab(np.array([colours['frame']], float))[0][0] < 18:
        chosen['frame_material'] = 'lacquer'
        notes.append('frame: read as wood, but it is near black with no grain to see: built as black lacquer (choose wood to change)')
    if gain > 1.05:
        notes.append(f'exposure x{gain:.2f}: the brightest areas of the photo taken as near white')
    options = {key: list(opts) for key, opts in q['choices'].items()}
    return {'kind': kind, 'design': chosen, 'options': options, 'colours': colours, 'said': said, 'colour_match': how, 'notes': notes}


def main(argv=None):
    for name in ('stdout', 'stderr'): # pythonw has no console
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('photo')
    ap.add_argument('kind')
    ap.add_argument('out')
    ap.add_argument('--crop', type=float, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'))
    ap.add_argument('--model', default=os.environ.get('FURNIMAKER_VLM', 'qwen2.5vl:7b'))
    ap.add_argument('--ollama', default=os.environ.get('OLLAMA_HOST', 'http://localhost:11434'))
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        url = a.ollama if a.ollama.startswith('http') else 'http://' + a.ollama
        out = dict(design(a.photo, a.kind, a.crop, a.model, url), ok=True)
    except Exception as e: # the extension shows the reason
        out = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    out['stats'] = {'seconds': round(time.time() - t0, 1)}
    tmp = a.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(out, fh)
    os.replace(tmp, a.out) # the extension sees the file only when it is complete
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
