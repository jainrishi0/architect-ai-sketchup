"""Room Generator: a whole-room photo read into a room design, on this computer.

    python room_design.py PHOTO OUT.json [--model qwen2.5vl:7b] [--ollama http://localhost:11434]

The local vision model (Ollama) answers fixed questions: the room type; every piece it sees, each as a kind from a list,
its place in the room (a role from a list, e.g. "left of the bed") and its box in the photo; and the finishes (floor,
walls, the feature wall behind the bed or sofa, the rug's shape). Colours are measured from the photo's pixels, as in
FurniMaker (furnimaker_design.py): each piece's colour family chooses the colour cluster inside its box. Nothing is
uploaded. Output (atomic): {ok, room_type, items: [{kind, role, box, colour, said}], finishes, notes, stats}.
"""

import argparse
import base64
import io
import json
import os
import re
import sys
import time
import urllib.request

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from furnimaker_design import (FAMILIES, NAMES, clusters, exposure, from_linear, linear, load_photo, name_rgb,  # noqa: E402
                               part_colour, to_lab)

# what the vision model may call a piece -> the kind the generator builds (Models::KINDS where it has one)
KINDS = {'bed': 'bed', 'single bed': 'bed_single', 'bench': 'bench', 'side table': 'side_table', 'c table': 'side_table',
         'bedside table': 'bedside', 'nightstand': 'bedside', 'table lamp': 'table_lamp', 'floor lamp': 'floor_lamp',
         'pendant light': 'pendant', 'chandelier': 'pendant', 'lighting': 'pendant', 'ceiling light': 'pendant', 'lamp': 'table_lamp',
         'rug': 'rug', 'carpet': 'rug', 'sofa': 'sofa', 'armchair': 'armchair',
         'coffee table': 'coffee_table', 'dining table': 'dining_table', 'dining chair': 'dining_chair', 'desk': 'desk',
         'office chair': 'office_chair', 'wardrobe': 'wardrobe', 'console': 'console', 'tv unit': 'tv_unit', 'plant': 'plant',
         'vase': 'vase', 'decanter': 'decor', 'decor': 'decor', 'books': 'books', 'art': 'art', 'mirror': 'mirror'}
ROLES = ['against the back wall', 'left of the main piece', 'right of the main piece', 'at the foot of the main piece',
         'beside the bench', 'on the floor under the main piece', 'on the ceiling', 'on a table', 'against the left wall',
         'against the right wall', 'in the left corner', 'in the right corner', 'in the middle of the room', 'on the back wall']
FINISHES = {
    'floor': ['herringbone wood', 'plank wood', 'marble', 'tile', 'carpet', 'concrete'],
    'walls': ['paint', 'plaster', 'wallpaper', 'wood panelling', 'stone'],
    'feature_wall': ['none', 'mural panel', 'upholstered panel', 'wood panelling', 'stone'],
    'rug_shape': ['round', 'rectangular', 'none'],
    'room_type': ['bedroom', 'living room', 'dining room', 'study'],
}
GRID = 28  # the vision model's patch size: a photo sent at a multiple of it keeps its boxes in the photo's own pixels


def salvage(text):
    """A JSON answer cut off part way through its list (the model ran on): everything up to the last whole item, closed."""
    try:
        return json.loads(text)
    except ValueError:
        pass
    cut = text.rfind('},')
    while cut > 0:
        for tail in (']}', ']}}'):
            try:
                return json.loads(text[:cut + 1] + tail)
            except ValueError:
                pass
        cut = text.rfind('},', 0, cut)
    raise ValueError('no whole item in the answer')


def ask(img, prompt, model, url, tries=2):
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=92)
    for attempt in range(tries):  # a second try with another seed when the first answer is unreadable
        body = {'model': model, 'stream': False, 'format': 'json', 'options': {'temperature': 0, 'seed': 7 + attempt, 'num_predict': 3000, 'repeat_penalty': 1.15},
                'messages': [{'role': 'user', 'content': prompt, 'images': [base64.b64encode(buf.getvalue()).decode()]}]}
        req = urllib.request.Request(url.rstrip('/') + '/api/chat', json.dumps(body).encode(), {'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                said = salvage(json.loads(r.read())['message']['content'])
        except OSError as e:
            raise RuntimeError(f'the local vision model did not answer ({e}); start Ollama and pull {model}') from e
        except (ValueError, KeyError) as e:
            if attempt + 1 < tries:
                continue
            raise RuntimeError(f'the local vision model gave no readable answer ({e}); try again') from e
        if isinstance(said, dict):
            return said
    raise RuntimeError('the local vision model gave no readable answer; try again')


def choice(v, options, default):
    """The option the answer names: itself, else the longest option inside it ("bedside table lamp" -> "table lamp", not
    "bed"), else the one option it is part of; an answer that fits several is the default."""
    v = str(v or '').strip().lower()
    if not v:
        return default
    if v in options:
        return v
    inside = [o for o in options if re.search(rf'\b{re.escape(o)}\b', v)]  # whole words: "bedroom rug" is a rug
    if inside:
        return max(inside, key=len)
    part = [o for o in options if v in o]
    if len(part) == 1:
        return part[0]
    return choice(v[:-1], options, default) if v.endswith('s') and len(v) > 3 else default  # "dining chairs" 


CAP = {'bed': 1, 'bed_single': 2, 'sofa': 2, 'dining_table': 1, 'desk': 2, 'rug': 2, 'bench': 2, 'pendant': 4, 'table_lamp': 4,
       'floor_lamp': 2, 'bedside': 2, 'side_table': 4, 'armchair': 4, 'dining_chair': 12}


def overlap(a, b):
    """Intersection over union of two boxes (fractions)."""
    if not a or not b:
        return 0.0
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = w * h
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def distinct(items, notes):
    """One item per piece: a repeat of a kind over the same box (the model can run on, listing one lamp many times) is
    dropped, and no kind beyond what a room holds (CAP), 24 pieces at most."""
    kept = []
    for it in items:
        same = [k for k in kept if k['kind'] == it['kind']]
        if any(overlap(k['box'], it['box']) > 0.5 or (not k['box'] and not it['box']) for k in same) or len(same) >= CAP.get(it['kind'], 6):
            continue
        kept.append(it)
    if len(kept) < len(items):
        notes.append(f'{len(items) - len(kept)} repeated readings dropped')
    return kept[:24]


def read_room(photo, model='qwen2.5vl:7b', url='http://localhost:11434'):
    img = load_photo(photo)
    gain = exposure(img)
    w = GRID * 30
    h = max(GRID, round(img.height * w / img.width / GRID) * GRID)
    sent = img.resize((w, h), Image.LANCZOS)
    inv = ask(sent, (
        f'This photo of a room is {w} x {h} pixels. List every separate piece of furniture, lighting, rug and decor, '
        f'each as its own item (two lamps are two items), each item once. For each: "kind": one of {", ".join(KINDS)}; '
        f'"role": where it is, one of {"; ".join(ROLES)} (the main piece is the bed, sofa or dining table); '
        f'"colour": its main colour, one of {", ".join(FAMILIES)}; "bbox_2d": [x1, y1, x2, y2] in pixels of this photo. '
        'Output JSON {"room_type": "...", "items": [...]}.'), model, url)
    fin = ask(sent, (
        'Describe this room\'s finishes. Answer JSON with exactly these keys, each ONE of the listed values: '
        + '; '.join(f'"{k}": ' + ', '.join(f'"{o}"' for o in v) for k, v in FINISHES.items() if k != 'room_type')
        + f'; "floor_colour", "wall_colour", "feature_colour", "rug_colour": each one of {", ".join(FAMILIES)}.'), model, url)

    small = img.copy()
    small.thumbnail((240, 240))
    px = np.asarray(small).reshape(-1, 3)
    sw, sh = small.size
    notes, items = [], []
    for it in inv.get('items', []) if isinstance(inv.get('items'), list) else []:
        if not isinstance(it, dict):
            continue
        kind = KINDS.get(choice(it.get('kind'), list(KINDS), ''), None)
        if not kind:
            notes.append(f'"{it.get("kind")}" is not a kind the generator builds: left out')
            continue
        box = it.get('bbox_2d')
        box = [min(max(float(v) / s, 0.0), 1.0) for v, s in zip(box, (w, h, w, h))] if isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box) else None
        if box and (box[2] - box[0] < 0.01 or box[3] - box[1] < 0.01):
            box = None
        colour, how = None, {}
        want = name_rgb(str(it.get('colour', '')))
        if box and want:
            x0, y0, x1, y1 = (round(box[0] * sw), round(box[1] * sh), round(box[2] * sw), round(box[3] * sh))
            region = np.asarray(small)[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)].reshape(-1, 3)
            if len(region) >= 16:
                lab = to_lab(from_linear(linear(region) * gain))
                centres, labels = clusters(lab, k=min(6, max(2, len(region) // 40)))
                colour, how = part_colour(lab, labels, centres, want)
        role = re.sub(r'\bthe (bed|sofa|dining table|desk)\b', 'the main piece', str(it.get('role', '')).lower())  # "left of the bed"
        items.append({'kind': kind, 'role': choice(role, ROLES, 'in the middle of the room'), 'box': box,
                      'colour': colour or list(want or NAMES['grey']), 'said': {k: it.get(k) for k in ('kind', 'role', 'colour')}})
    # the whole photo's colours for the finishes, each found by its family as for a piece
    lab = to_lab(from_linear(linear(px) * gain))
    centres, labels = clusters(lab)
    finishes = {k: choice(fin.get(k), v, v[0]) for k, v in FINISHES.items() if k != 'room_type'}
    for part in ('floor', 'wall', 'feature', 'rug'):
        want = name_rgb(str(fin.get(f'{part}_colour', ''))) or NAMES['grey']
        finishes[f'{part}_colour'] = part_colour(lab, labels, centres, want)[0]
    items = distinct(items, notes)
    if gain > 1.05:
        notes.append(f'exposure x{gain:.2f}: the brightest areas of the photo taken as near white')
    return {'room_type': choice(inv.get('room_type'), FINISHES['room_type'], 'bedroom'), 'items': items, 'finishes': finishes,
            'notes': notes, 'said': {'inventory': inv, 'finishes': fin}}


def main(argv=None):
    for name in ('stdout', 'stderr'):  # pythonw has no console
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('photo')
    ap.add_argument('out')
    ap.add_argument('--model', default=os.environ.get('FURNIMAKER_VLM', 'qwen2.5vl:7b'))
    ap.add_argument('--ollama', default=os.environ.get('OLLAMA_HOST', 'http://localhost:11434'))
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        out = {'ok': True, **read_room(a.photo, a.model, a.ollama), 'stats': {'seconds': round(time.time() - t0, 1)}}
    except Exception as e:  # noqa: BLE001 - the caller reads the reason from the result file
        out = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    tmp = a.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f)
    os.replace(tmp, a.out)
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
