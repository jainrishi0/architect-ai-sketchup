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
                               part_colour, to_lab, to_rgb)

# what the vision model may call a piece -> the kind the generator builds (Models::KINDS where it has one)
KINDS = {'bed': 'bed', 'single bed': 'bed_single', 'bench': 'bench', 'side table': 'side_table', 'c table': 'side_table',
         'bedside table': 'bedside', 'nightstand': 'bedside', 'table lamp': 'table_lamp', 'floor lamp': 'floor_lamp',
         'pendant light': 'pendant', 'chandelier': 'pendant', 'lighting': 'pendant', 'ceiling light': 'pendant', 'lamp': 'table_lamp',
         'rug': 'rug', 'carpet': 'rug', 'sofa': 'sofa', 'armchair': 'armchair',
         'coffee table': 'coffee_table', 'dining table': 'dining_table', 'dining chair': 'dining_chair', 'desk': 'desk',
         'office chair': 'office_chair', 'wardrobe': 'wardrobe', 'console': 'console', 'tv unit': 'tv_unit', 'plant': 'plant',
         'vase': 'vase', 'decanter': 'decor', 'decor': 'decor', 'books': 'books', 'art': 'art', 'mirror': 'mirror',
         'tv cabinet': 'tv_unit', 'bookshelf': 'books', 'bookcase': 'books', 'dresser': 'console', 'chest of drawers': 'console',
         'sideboard': 'console', 'study table': 'desk', 'shoe rack': 'shoe_cabinet', 'shoe cabinet': 'shoe_cabinet',
         'pooja unit': 'mandir', 'mandir': 'mandir', 'temple': 'mandir', 'altar': 'mandir'}
ROLES = ['against the back wall', 'left of the main piece', 'right of the main piece', 'at the foot of the main piece',
         'beside the bench', 'on the floor under the main piece', 'on the ceiling', 'on a table', 'against the left wall',
         'against the right wall', 'in the left corner', 'in the right corner', 'in the middle of the room', 'on the back wall']
FINISHES = {
    'floor': ['herringbone wood', 'plank wood', 'marble', 'tile', 'carpet', 'concrete'],
    'walls': ['paint', 'plaster', 'wallpaper', 'wood panelling', 'stone'],
    'feature_wall': ['none', 'mural panel', 'upholstered panel', 'wood panelling', 'stone'],
    'rug_shape': ['round', 'rectangular', 'none'],
    'bed': ['upholstered headboard', 'no headboard, low platform', 'no bed'],
    'back_wall': ['plain', 'curved panels like a folding screen', 'fluted panelling', 'wood slats'],
    'side_niches': ['none', 'lit niches with shelves'],
    'room_type': ['bedroom', 'living room', 'dining room', 'study', 'kitchen', 'bathroom', 'utility', 'balcony', 'foyer', 'pooja room',
                  'dressing room', 'home theatre'],
}
# A kitchen or a bathroom is read as its fittings, not as loose pieces: each key ONE of its values, colours by family.
# a choice's words in brackets help the model choose; the answer is the words before them
KITCHEN = {'layout': ['straight (all base units along one wall)', 'L-shaped (base units along two walls that meet at a corner)',
                      'U-shaped (base units along three walls)', 'galley (base units along two facing walls)',
                      'island (a free-standing island in the middle)'], 'wall_units': ['yes', 'no'],
           'tall_unit': ['yes (a full-height cupboard)', 'no'],
           'fridge': ['built in', 'freestanding', 'none seen']}
BATHROOM = {'shower': ['walk-in shower', 'shower with tray', 'none'], 'bathtub': ['yes', 'no'], 'wc': ['wall-hung', 'close-coupled', 'none'],
            'vanity': ['single basin', 'double basin', 'none'], 'washer': ['yes', 'no']}
FITTING_COLOURS = {'kitchen': ('base_unit', 'wall_unit', 'worktop', 'splashback'), 'bathroom': ('vanity', 'stone'),
                   'utility': ('vanity', 'stone')}  # a utility room: a bathroom's washer and basin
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
    low = {o.lower(): o for o in options}  # case-blind: "l-shaped" is "L-shaped"
    if v in low:
        return low[v]
    inside = [o for o in options if re.search(rf'\b{re.escape(o.lower())}\b', v)]  # whole words: "bedroom rug" is a rug
    if inside:
        return max(inside, key=len)
    part = [o for o in options if v in o.lower()]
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


# A second look, for what a long list misses: a count per key, then each piece still missing located on its own.
# (answer key, what it is, the kind, its place: None = left or right of the main piece by its box)
CHECKS = [('pendant_lights', 'each light hanging from the ceiling', 'pendant', 'on the ceiling'),
          ('table_lamps', 'each table lamp', 'table_lamp', None),
          ('floor_lamps', 'each floor lamp standing on the floor', 'floor_lamp', None),
          ('bedside_tables', 'each bedside table or nightstand', 'side_table', None),
          ('tables_by_the_bench', 'the small table standing by or over the bench at the foot of the bed (not a bedside table)', 'side_table',
           'beside the bench'),
          ('benches', 'the bench', 'bench', 'at the foot of the main piece')]


def recount(sent, w, h, items, model, url, notes):
    """The pieces the list missed: [(reading, kind, role)], each located in the photo with its own box and colour."""
    said = ask(sent, 'Count in this room photo. Answer JSON with an integer for each: '
               + '; '.join(f'"{k}": {what}' for k, what, _, _ in CHECKS), model, url)
    main = next((i for i in items if i['kind'] in ('bed', 'bed_single', 'sofa', 'dining_table', 'desk') and i['box']), None)
    mx = (main['box'][0] + main['box'][2]) / 2 if main else 0.5
    out = []
    for key, what, kind, role in CHECKS:
        try:
            want = min(int(said.get(key, 0)), CAP.get(kind, 4))
        except (TypeError, ValueError):
            continue
        have = [i for i in items if i['kind'] == kind and (role != 'beside the bench' or i['role'] in ('beside the bench', 'at the foot of the main piece'))]
        if kind == 'side_table' and role is None:  # bedside tables: the side tables left or right of the main piece
            have = [i for i in items if i['kind'] in ('side_table', 'bedside') and i['role'] in ('left of the main piece', 'right of the main piece')]
        if want <= len(have):
            continue
        try:
            got = ask(sent, f'This photo is {w} x {h} pixels. Locate {what}. Output JSON {{"items": [{{"bbox_2d": [x1, y1, x2, y2], '
                      f'"colour": one of {", ".join(FAMILIES)}}}]}} in pixels of this photo.', model, url)
        except RuntimeError:
            continue
        boxes = [g for g in (got.get('items') or []) if isinstance(g, dict) and isinstance(g.get('bbox_2d'), list) and len(g['bbox_2d']) == 4]
        added = 0
        for g in boxes:
            if len(have) + added >= want:
                break
            frac = [float(v) / s for v, s in zip(g['bbox_2d'], (w, h, w, h))]
            if any(overlap(i['box'], frac) > 0.3 for i in have):
                continue  # one already listed
            r = role or ('left of the main piece' if (frac[0] + frac[2]) / 2 < mx else 'right of the main piece')
            out.append(({'bbox_2d': g['bbox_2d'], 'colour': g.get('colour')}, kind, r))
            added += 1
        if added:
            notes.append(f'{added} {kind.replace("_", " ")} found on a second look')
    return out


def read_room(photo, model='qwen2.5vl:7b', url='http://localhost:11434', room_type=None, out_dir=None):
    """room_type: the space being furnished (from the project), which wins over the photo's own reading."""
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
    try:  # the architecture on its own: a long question loses its boxes
        arch = ask(sent, (f'This photo of a room is {w} x {h} pixels. Answer JSON: "back_wall_bbox_2d": [x1, y1, x2, y2], the whole back wall '
                          'from its left corner to its right corner; "feature_bbox_2d": [x1, y1, x2, y2], the decorated or '
                          'patterned wall panel behind the bed or sofa (from its top to the floor), or null; "panels": how many separate vertical '
                          'panels that wall is made of (a number); "pilasters": "yes" if rounded columns stand either side of it, else "no"; '
                          '"ceiling_cove": "yes" if the ceiling curves down into the back wall, else "no"; "ceiling_slots": "yes" if thin '
                          'linear slot lights run along the ceiling, else "no"; "linear_light": "yes" if a thin horizontal bar light hangs on '
                          'wires beside the bed, else "no".'), model, url)
    except RuntimeError as e:
        arch = {'error': str(e)}
    fin['feature_bbox_2d'] = arch.get('feature_bbox_2d')

    small = img.copy()
    small.thumbnail((240, 240))
    px = np.asarray(small).reshape(-1, 3)
    sw, sh = small.size
    notes, items = [], []

    def item(it, kind=None, role=None):
        """One reading as a piece: its kind, place, box (fractions) and colour (its family's cluster inside its box)."""
        kind = kind or KINDS.get(choice(it.get('kind'), list(KINDS), ''), None)
        if not kind:
            notes.append(f'"{it.get("kind")}" is not a kind the generator builds: left out')
            return None
        box = it.get('bbox_2d')
        box = [min(max(float(v) / s, 0.0), 1.0) for v, s in zip(box, (w, h, w, h))] if isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in box) else None
        if box and (box[2] - box[0] < 0.01 or box[3] - box[1] < 0.01):
            box = None
        colour = None
        want = name_rgb(str(it.get('colour', '')))
        if box and want:
            x0, y0, x1, y1 = (round(box[0] * sw), round(box[1] * sh), round(box[2] * sw), round(box[3] * sh))
            region = np.asarray(small)[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)].reshape(-1, 3)
            if len(region) >= 16:
                lab = to_lab(from_linear(linear(region) * gain))
                centres, labels = clusters(lab, k=min(6, max(2, len(region) // 40)))
                colour = part_colour(lab, labels, centres, want)[0]
        role = role or choice(re.sub(r'\bthe (bed|sofa|dining table|desk)\b', 'the main piece', str(it.get('role', '')).lower()), ROLES,
                              'in the middle of the room')  # "left of the bed" is left of the main piece
        return {'kind': kind, 'role': role, 'box': box, 'colour': colour or list(want or NAMES['grey']),
                'said': {k: it.get(k) for k in ('kind', 'role', 'colour')}}

    for it in inv.get('items', []) if isinstance(inv.get('items'), list) else []:
        if isinstance(it, dict) and (got := item(it)):
            items.append(got)
    items = distinct(items, notes)
    try:  # a second look: optional, so a failed one is a note, not a failed reading
        found = recount(sent, w, h, items, model, url, notes)
    except RuntimeError as e:
        found = []
        notes.append(f'the second look for missed pieces failed: {e}')
    items = distinct(items + [x for x in (item(r, k, ro) for r, k, ro in found) if x], notes)
    # the whole photo's colours for the finishes, each found by its family as for a piece
    lab = to_lab(from_linear(linear(px) * gain))
    centres, labels = clusters(lab)
    finishes = {k: choice(fin.get(k), v, v[0]) for k, v in FINISHES.items() if k != 'room_type'}
    arr = np.asarray(small)

    def strip(x0, y0, x1, y1, skip=None):
        """The photo's pixels in a box (fractions), less those inside skip (a box), as Lab; None when too few."""
        ys, xs = np.mgrid[round(y0 * sh):round(y1 * sh), round(x0 * sw):round(x1 * sw)]
        keep = np.ones(ys.shape, bool) if not skip else ~((xs >= skip[0] * sw) & (xs < skip[2] * sw) & (ys >= skip[1] * sh) & (ys < skip[3] * sh))
        a = arr[ys[keep], xs[keep]]
        return to_lab(from_linear(linear(a) * gain)) if len(a) >= 48 else None

    rug = next((i['box'] for i in items if i['kind'] == 'rug' and i['box']), None)
    where = {'floor': strip(0, 0.88, 1, 1, rug), 'wall': np.vstack([r for r in (strip(0, 0.25, 0.1, 0.6), strip(0.9, 0.25, 1, 0.6)) if r is not None] or [np.zeros((0, 3))])}
    for part in ('floor', 'wall', 'feature', 'rug'):  # the floor at the photo's foot, the walls at its sides, the rest anywhere
        want = name_rgb(str(fin.get(f'{part}_colour', ''))) or NAMES['grey']
        region = where.get(part)
        if region is not None and len(region) >= 48:
            c, lb = clusters(region, k=4)
            finishes[f'{part}_colour'] = part_colour(region, lb, c, want)[0]
        else:
            finishes[f'{part}_colour'] = part_colour(lab, labels, centres, want)[0]
    if 'error' in arch:
        notes.append(f'the architecture question failed ({arch["error"]}): plain walls and ceiling built')
    yes = lambda k: str(arch.get(k, '')).strip().lower().startswith('y')  # noqa: E731
    finishes['pilasters'] = 'round pilasters beside the feature wall' if yes('pilasters') else 'none'
    finishes['linear_light'] = 'yes' if yes('linear_light') else 'no'
    finishes['ceiling'] = ' with '.join(t for t, k in (('curved cove down to the back wall', 'ceiling_cove'), ('slot lights', 'ceiling_slots')) if yes(k)) or 'flat'
    try:
        finishes['feature_panels'] = str(min(max(int(float(arch.get('panels'))), 1), 6))
    except (TypeError, ValueError):
        finishes['feature_panels'] = '1'
    lamp = next((i for i in items if i['kind'] == 'floor_lamp' and i['box']), None)
    finishes['floor_lamp'] = 'none'
    if lamp:  # the lamp's own crop, asked what it is
        x0, y0, x1, y1 = lamp['box']
        W, H = img.size
        cut = img.crop((round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H)))
        cut = cut.resize((GRID * 8, max(GRID, round(cut.height * GRID * 8 / max(cut.width, 1) / GRID) * GRID)), Image.LANCZOS)
        try:
            said = ask(cut, 'This is a floor lamp. Answer JSON {"style": one of "glass column with a globe", "metal stand with a shade", "arc lamp"}.', model, url)
            finishes['floor_lamp'] = choice(said.get('style'), ['glass column with a globe', 'metal stand with a shade', 'arc lamp'], 'metal stand with a shade')
        except RuntimeError as e:
            notes.append(f'the floor lamp could not be read closely ({e})')
    main = next((i for i in items if i['kind'] in ('bed', 'bed_single', 'sofa') and i['box']), None)
    fb = fin.get('feature_bbox_2d')
    if main and isinstance(fb, list) and len(fb) == 4 and all(isinstance(v, (int, float)) for v in fb) and fb[2] - fb[0] > 0:
        ratio = (fb[2] - fb[0]) / w / max(main['box'][2] - main['box'][0], 0.05)  # the panel's width, in widths of the main piece
        finishes['feature_width'] = round(min(max(ratio, 0.8), 3.0), 2)
        if out_dir:  # the mural itself: the feature wall's crop above the bed, for its texture
            W, H = img.size
            top, bottom = fb[1] / h, min(fb[3] / h, main['box'][1] - 0.01)  # above the pillows
            if bottom - top > 0.05:
                crop = img.crop((round(fb[0] / w * W), round(top * H), round(fb[2] / w * W), round(bottom * H)))
                # the mural's own columns: those near its colour; plain columns trimmed off either side are pilasters or wall
                lab_c = to_lab(np.asarray(crop.convert('RGB').resize((160, 60)), dtype=float).reshape(-1, 3)).reshape(60, 160, 3).mean(axis=0)
                near = np.sqrt(((lab_c - to_lab(np.array([finishes['feature_colour']], dtype=float))[0]) ** 2).sum(axis=1)) < 18
                runs, k = [], 0
                while k < 160:
                    if near[k]:
                        j = k
                        while j < 160 and near[j]:
                            j += 1
                        runs.append((k, j))
                        k = j
                    else:
                        k += 1
                if runs:
                    a0, a1 = max(runs, key=lambda r: r[1] - r[0])
                    if a1 - a0 > 60:
                        cw = crop.width
                        if a0 > 8 and 160 - a1 > 8:
                            finishes['pilasters'] = 'round pilasters beside the feature wall'
                        crop = crop.crop((round(a0 / 160 * cw), 0, round(a1 / 160 * cw), crop.height))
                        fb = [fb[0] + (fb[2] - fb[0]) * a0 / 160, fb[1], fb[0] + (fb[2] - fb[0]) * a1 / 160, fb[3]]
                bw = arch.get('back_wall_bbox_2d')
                if isinstance(bw, list) and len(bw) == 4 and all(isinstance(v, (int, float)) for v in bw) and bw[2] - bw[0] > (fb[2] - fb[0]):
                    finishes['feature_share'] = round((fb[2] - fb[0]) / (bw[2] - bw[0]), 3)  # its share of the back wall's width
                finishes['feature_image'] = os.path.join(out_dir, 'feature.jpg')
                crop.convert('RGB').save(finishes['feature_image'], quality=92)
                try:  # a mural cropped from a photo is small: enlarged four times when the upscaler is installed (its fine detail is the network's, not more of the artwork)
                    import upscale
                    if upscale.enlarge(finishes['feature_image'], os.path.join(out_dir, 'feature_x4.jpg')).get('ok'):
                        finishes['feature_image'] = os.path.join(out_dir, 'feature_x4.jpg')
                except Exception:  # the crop itself stays
                    pass
                g = np.asarray(crop.convert('L').resize((240, 120)), dtype=float).mean(axis=0)  # the folds: sharp steps across the wall
                step = np.abs(np.diff(np.convolve(g, np.ones(5) / 5, mode='same')))[3:-3]
                peaks = [i for i in range(1, len(step) - 1) if step[i] > max(6.0, step.mean() * 3) and step[i] >= step[i - 1] and step[i] >= step[i + 1]]
                folds = [x for k, x in enumerate(peaks) if k == 0 or x - peaks[k - 1] > 18]
                if 1 <= len(folds) <= 5 and finishes['feature_panels'] == '1':
                    finishes['feature_panels'] = str(len(folds) + 1)
                finishes['feature_image_from'] = round(max(0.0, 1 - (bottom - top) / max(fb[3] / h - top, 1e-3)), 2)  # height fraction it starts at
    if main and main['kind'] != 'sofa':  # the bedding: the middle of the bed's upper half (its foot is behind a bench)
        bx0, by0, bx1, by1 = main['box']
        a = np.asarray(small)[round((by0 + (by1 - by0) * 0.15) * sh):round((by0 + (by1 - by0) * 0.5) * sh), round((bx0 + (bx1 - bx0) * 0.3) * sw):round((bx1 - (bx1 - bx0) * 0.3) * sw)]
        if a.size >= 48:
            finishes['bedding_colour'] = to_rgb(np.median(to_lab(from_linear(linear(a.reshape(-1, 3)) * gain)), axis=0)[None, :])[0].tolist()
    if main and finishes['feature_wall'] != 'none':  # the feature wall is what stands above the bed or sofa: measured there
        x0, y0, x1, y1 = main['box']
        top = max(0.0, y0 - (y1 - y0) * 1.5)
        a = np.asarray(small)[round(top * sh):max(round(y0 * sh), round(top * sh) + 1), round((x0 + (x1 - x0) * 0.2) * sw):round((x1 - (x1 - x0) * 0.2) * sw)]
        if a.size >= 48:
            region = to_lab(from_linear(linear(a.reshape(-1, 3)) * gain))
            finishes['feature_colour'] = to_rgb(np.median(region, axis=0)[None, :])[0].tolist()
    if gain > 1.05:
        notes.append(f'exposure x{gain:.2f}: the brightest areas of the photo taken as near white')
    rt = room_type if room_type in FINISHES['room_type'] else choice(inv.get('room_type'), FINISHES['room_type'], 'bedroom')
    out = {'room_type': rt, 'items': items, 'finishes': finishes, 'photo_size': list(img.size), 'notes': notes,
           'said': {'inventory': inv, 'finishes': fin}}
    if rt in FITTING_COLOURS:  # the fittings, asked as choices; their colours measured like the finishes
        keys = KITCHEN if rt == 'kitchen' else BATHROOM  # (a utility room's sink is read as a basin)
        try:
            said = ask(sent, (f'This photo shows a {rt}. Answer JSON with exactly these keys, each ONE of the listed values: '
                          + '; '.join(f'"{k}": ' + ', '.join(f'"{o}"' for o in v) for k, v in keys.items())
                          + '; ' + ', '.join(f'"{c}_colour"' for c in FITTING_COLOURS[rt]) + f': each one of {", ".join(FAMILIES)}.'), model, url)
        except RuntimeError as e:  # the room is read: its fittings fall back to the usual ones, noted
            said = {}
            notes.append(f'the {rt} fittings could not be read ({e}): the usual ones are built')
        fit = {k: choice(said.get(k), v, v[0]).split(' (')[0] for k, v in keys.items()}
        for c in FITTING_COLOURS[rt]:
            fit[f'{c}_colour'] = part_colour(lab, labels, centres, name_rgb(str(said.get(f'{c}_colour', ''))) or NAMES['grey'])[0]
        out[rt] = fit
        out['said'][rt] = said
    return out


def main(argv=None):
    for name in ('stdout', 'stderr'):  # pythonw has no console
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('photo')
    ap.add_argument('out')
    ap.add_argument('--model', default=os.environ.get('FURNIMAKER_VLM', 'qwen2.5vl:7b'))
    ap.add_argument('--ollama', default=os.environ.get('OLLAMA_HOST', 'http://localhost:11434'))
    ap.add_argument('--type', choices=FINISHES['room_type'], help="the project space's type, which wins over the photo's")
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        out = {'ok': True, **read_room(a.photo, a.model, a.ollama, a.type, os.path.dirname(os.path.abspath(a.out))), 'stats': {'seconds': round(time.time() - t0, 1)}}
    except Exception as e:  # noqa: BLE001 - the caller reads the reason from the result file
        out = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    tmp = a.out + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(out, f)
    os.replace(tmp, a.out)
    return 0 if out['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
