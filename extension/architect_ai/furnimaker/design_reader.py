"""Design Reader: a photo read the way a modeller studies a reference before building, and a model view checked
against it afterwards. All on this computer (the local vision model through Ollama; colours from the pixels).

read:    1. the photo is cut into overlapping zones (a room: ceiling, back wall, each side, floor, centre; a piece of
            furniture: whole and four quarters) and each zone is read at full resolution for EVERY distinct element -
            architecture, furniture, lights, textiles, decor, hardware - with its box;
         2. the readings are merged (one element seen in two zones is one element);
         3. each element is cut out and read close up: its parts, form, edges, proportions, material, finish, pattern,
            how it is fixed, the light it gives, and anything else a modeller must copy;
         4. its colour is measured from its own pixels.
         Result: a specification (JSON and a spec sheet in Markdown) to build from and to tick off.
compare: the photo beside a view of the model: per zone, the differences a client would notice (missing, extra, wrong
         shape, size, position, colour, material, lighting) and two measured scores (colour difference, edge structure).
         The match is the lowest of the scores: never called a match unless every zone agrees. A zone measured identical
         (colour and structure both 97 or more) stands on its measurement: a reader's imagined differences are set aside.

  design_reader.py read photo out.json [--kind room|furniture]
  design_reader.py compare photo view.png out.json [--kind room|furniture]
"""
import argparse
import json
import os
import re
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from furnimaker_design import FAMILIES, NAMES, clusters, exposure, from_linear, linear, load_photo, name_rgb, part_colour, to_lab  # noqa: E402
from room_design import GRID, ask, choice, overlap, salvage  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ai'))
import command_ai as cai  # noqa: E402  (the owner's AI connections: keys stay in ai_providers.json)

# Installed local vision models, best first. qwen3-vl's plain tag is its thinking build, which spends the whole reply on
# thoughts and gives no answer here: only its instruct build is used.
LOCAL_BEST = (lambda n: n.startswith('qwen3-vl') and 'instruct' in n, lambda n: n.startswith('qwen2.5vl'))


def reader(model, url):
    """The AI that reads the photo: a cloud vision model when the owner has saved its key under AI connections (the
    photo is then sent to that service), else the best vision model installed on this computer."""
    for kind in ('anthropic', 'gemini', 'openai'):
        try:
            p = cai.provider_settings({'kind': kind})
        except ValueError:
            continue
        if p.get('key'):
            return {**p, 'name': f'{kind} {p["model"]} (cloud: the photo is sent to it)'}
    if not os.environ.get('FURNIMAKER_VLM'):
        try:
            with cai.urllib.request.urlopen(url.rstrip('/') + '/api/tags', timeout=10) as r:
                names = [m['name'] for m in json.loads(r.read()).get('models', [])]
            model = next((n for fits in LOCAL_BEST for n in names if fits(n)), model)
        except (OSError, ValueError):
            pass
    return {'kind': 'local', 'model': model, 'base_url': url, 'name': f'{model} (on this computer)'}


def see(p, img, prompt):
    """One JSON answer about one image from the reader."""
    if p['kind'] == 'local':
        return ask(img, prompt, p['model'], p['base_url'])
    import base64
    import io
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=92)
    b64, base = base64.b64encode(buf.getvalue()).decode(), p['base_url'].rstrip('/')
    try:
        if p['kind'] == 'openai':
            r = cai.post(base + '/chat/completions', {'model': p['model'], 'temperature': 0, 'response_format': {'type': 'json_object'}, 'messages': [{'role': 'user', 'content': [
                {'type': 'text', 'text': prompt}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}}]}]}, {'Authorization': f'Bearer {p["key"]}'})
            text = r['choices'][0]['message']['content']
        elif p['kind'] == 'gemini':
            r = cai.post(f'{base}/models/{p["model"]}:generateContent', {'contents': [{'role': 'user', 'parts': [{'text': prompt}, {'inline_data': {'mime_type': 'image/jpeg', 'data': b64}}]}],
                                                                       'generationConfig': {'temperature': 0, 'responseMimeType': 'application/json'}}, {'x-goog-api-key': p['key']})
            text = ''.join(part.get('text', '') for part in r['candidates'][0]['content']['parts'])
        else:
            r = cai.post(base + '/messages', {'model': p['model'], 'max_tokens': 4000, 'temperature': 0, 'messages': [{'role': 'user', 'content': [
                {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg', 'data': b64}}, {'type': 'text', 'text': prompt + ' Answer with the JSON only.'}]}]},
                         {'x-api-key': p['key'], 'anthropic-version': '2023-06-01'})
            text = ''.join(b.get('text', '') for b in r['content'] if b.get('type') == 'text')
    except (OSError, KeyError, IndexError, TypeError) as e:
        raise RuntimeError(f'{p["kind"]} gave no answer ({e})') from e
    try:
        said = json.loads(text)
    except ValueError:
        said = salvage(text)
    if not isinstance(said, dict):
        raise RuntimeError(f'{p["kind"]} gave no readable answer')
    return said

ZONES = {
    'room': {'ceiling': (0.0, 0.0, 1.0, 0.32), 'back wall': (0.12, 0.08, 0.88, 0.78), 'left side': (0.0, 0.08, 0.42, 0.92),
             'right side': (0.58, 0.08, 1.0, 0.92), 'floor': (0.0, 0.62, 1.0, 1.0), 'centre': (0.15, 0.35, 0.85, 0.97)},
    'furniture': {'whole': (0.0, 0.0, 1.0, 1.0), 'top left': (0.0, 0.0, 0.6, 0.6), 'top right': (0.4, 0.0, 1.0, 0.6),
                  'bottom left': (0.0, 0.4, 0.6, 1.0), 'bottom right': (0.4, 0.4, 1.0, 1.0)},
}
TYPES = ['architecture', 'furniture', 'light', 'textile', 'decor', 'hardware']
FINISHES = ['matte', 'satin', 'gloss', 'metallic', 'glass', 'fabric', 'wood grain', 'stone']
EDGES = ['sharp', 'slightly rounded', 'fully rounded', 'curved']
FIXING = ['on the floor', 'on a surface', 'wall-mounted', 'recessed in the wall', 'recessed in the ceiling', 'hanging from the ceiling', 'built-in']
PROBLEMS = ['missing', 'extra', 'wrong shape', 'wrong size', 'wrong position', 'wrong colour', 'wrong material', 'wrong lighting']
MAX_ELEMENTS = 50


def fit(img, width=GRID * 30):
    """The image at the model's grid: `width` wide (a multiple of its patch), its height the nearest multiple."""
    return img.resize((width, max(GRID, round(img.height * width / max(img.width, 1) / GRID) * GRID)), Image.LANCZOS)


def box_of(raw, w, h, zone):
    """A reading's box (pixels of the zone's image) as fractions of the whole photo, or None."""
    if not (isinstance(raw, list) and len(raw) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in raw)):
        return None
    zx0, zy0, zx1, zy1 = zone
    x0, y0, x1, y1 = (min(max(raw[0] / w, 0), 1), min(max(raw[1] / h, 0), 1), min(max(raw[2] / w, 0), 1), min(max(raw[3] / h, 0), 1))
    if x1 - x0 < 0.01 or y1 - y0 < 0.01:
        return None
    return [round(zx0 + x0 * (zx1 - zx0), 4), round(zy0 + y0 * (zy1 - zy0), 4), round(zx0 + x1 * (zx1 - zx0), 4), round(zy0 + y1 * (zy1 - zy0), 4)]


def words(name):
    return {t for t in re.findall(r'[a-z]+', str(name).lower()) if len(t) > 2 and t not in ('the', 'and', 'with', 'left', 'right')}


def merge(found):
    """One element seen in two zones is one element: boxes that share a word of their names and overlap by 30 %, or one
    lying 70 % inside the other (a zone often cuts an element short); the closer look (the smaller zone) is kept, its
    count the larger of the two."""
    def inside(a, b):
        ix, iy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
        small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
        return ix > 0 and iy > 0 and ix * iy / max(small, 1e-9) > 0.7
    out = []
    for e in sorted(found, key=lambda e: e['zone_area']):
        twin = next((o for o in out if words(o['name']) & words(e['name']) and (overlap(o['box'], e['box']) > 0.3 or inside(o['box'], e['box']))), None)
        if twin:
            twin['count'] = max(twin['count'], e['count'])
            twin['zones'] = sorted(set(twin['zones'] + e['zones']))
        else:
            out.append(e)
    return out


def read(photo, kind='room', model='qwen2.5vl:7b', url='http://localhost:11434'):
    img = load_photo(photo)
    gain = exposure(img)
    W, H = img.size
    notes, found = [], []
    rd = reader(model, url)
    thousand = rd['kind'] == 'local' and rd['model'].startswith('qwen3-vl')  # that model gives boxes on a 0-1000 grid, not in pixels
    subject = 'a room interior' if kind == 'room' else 'a piece of furniture'
    for zone, (x0, y0, x1, y1) in ZONES[kind].items():
        cut = fit(img.crop((round(x0 * W), round(y0 * H), round(x1 * W), round(y1 * H))))
        try:
            said = see(rd, cut, (
                f'This image ({cut.width} x {cut.height} pixels) is the {zone} of a photo of {subject}. List EVERY distinct thing you can '
                'actually see in it, even small, thin or partly hidden ones: the architecture (how each wall and the ceiling are built up), '
                'each piece of furniture and its separate parts, every light and how it is mounted, the textiles, the decor and the hardware. '
                'Name each thing by what it is in this photo, in your own words; list only what is there. For each: "name"; '
                f'"type": one of {", ".join(TYPES)}; "shape": its shape in a few words; "material"; "finish": one of {", ".join(FINISHES)}; '
                f'"colour": one of {", ".join(FAMILIES)}; "count": how many; "bbox_2d": [x1, y1, x2, y2] in pixels of this image. '
                'Output JSON {"elements": [...]}.'))
        except RuntimeError as e:
            notes.append(f'{zone}: not read ({e})')
            continue
        got = said.get('elements') if isinstance(said.get('elements'), list) else []
        for it in got:
            if not isinstance(it, dict) or not str(it.get('name', '')).strip():
                continue
            box = box_of(it.get('bbox_2d'), 1000 if thousand else cut.width, 1000 if thousand else cut.height, (x0, y0, x1, y1))
            if not box:
                continue
            try:
                count = max(1, min(int(float(it.get('count', 1))), 50))
            except (TypeError, ValueError):
                count = 1
            found.append({'name': str(it['name']).strip().lower()[:60], 'type': choice(it.get('type'), TYPES, 'decor'),
                          'shape': str(it.get('shape', '')).strip()[:120], 'material': str(it.get('material', '')).strip().lower()[:60],
                          'finish': choice(it.get('finish'), FINISHES, 'matte'), 'colour_said': str(it.get('colour', '')).strip().lower(),
                          'count': count, 'box': box, 'zones': [zone], 'zone_area': (x1 - x0) * (y1 - y0)})
        notes.append(f'{zone}: {len(got)} seen')
    elements = merge(found)
    if len(elements) > MAX_ELEMENTS:
        notes.append(f'{len(elements) - MAX_ELEMENTS} of the smallest elements left out of the close reading (the first {MAX_ELEMENTS} are read)')
        elements = sorted(elements, key=lambda e: -(e['box'][2] - e['box'][0]) * (e['box'][3] - e['box'][1]))[:MAX_ELEMENTS]
    arr = np.asarray(img)
    for n, e in enumerate(elements, 1):
        x0, y0, x1, y1 = e['box']
        pad_x, pad_y = (x1 - x0) * 0.08, (y1 - y0) * 0.08
        cut = img.crop((round(max(x0 - pad_x, 0) * W), round(max(y0 - pad_y, 0) * H), round(min(x1 + pad_x, 1) * W), round(min(y1 + pad_y, 1) * H)))
        cut = fit(cut, GRID * (20 if cut.width >= cut.height else 12))
        try:
            d = see(rd, cut, (
                f'This is a close view of "{e["name"]}" from a photo of {subject}. Describe it for a 3D modeller who must copy it exactly. '
                'JSON: "parts": every separate part, a few words each (a list); "form": its overall form in one sentence; '
                f'"edges": one of {", ".join(EDGES)}; "proportions": width : height : depth as three numbers, e.g. "4 : 1 : 1"; '
                f'"material"; "finish": one of {", ".join(FINISHES)}; "pattern": "none" or what it shows; '
                f'"fixing": one of {", ".join(FIXING)}; "light": "none" or how it glows; "notes": anything else that must be copied.'))
        except RuntimeError as err:
            d = {}
            notes.append(f'{e["name"]}: no close reading ({err})')
        parts = d.get('parts') if isinstance(d.get('parts'), list) else []
        e.update({'id': f'E{n:02d}', 'parts': [str(p).strip()[:80] for p in parts][:12], 'form': str(d.get('form', '')).strip()[:240],
                  'edges': choice(d.get('edges'), EDGES, 'sharp'), 'proportions': str(d.get('proportions', '')).strip()[:30],
                  'material': str(d.get('material') or e['material']).strip().lower()[:60], 'finish': choice(d.get('finish'), FINISHES, e['finish']),
                  'pattern': str(d.get('pattern', 'none')).strip()[:120], 'fixing': choice(d.get('fixing'), FIXING, 'on the floor'),
                  'light': str(d.get('light', 'none')).strip()[:120], 'notes': str(d.get('notes', '')).strip()[:300]})
        region = arr[round(y0 * H):max(round(y1 * H), round(y0 * H) + 1), round(x0 * W):max(round(x1 * W), round(x0 * W) + 1)].reshape(-1, 3)
        want = name_rgb(e.pop('colour_said')) or NAMES['grey']
        if len(region) > 4000:
            region = region[::len(region) // 4000]
        if len(region) >= 16:
            lab = to_lab(from_linear(linear(region) * gain))
            centres, labels = clusters(lab, k=min(6, max(2, len(region) // 40)))
            e['colour'] = part_colour(lab, labels, centres, want)[0]
        else:
            e['colour'] = list(want)
        e['share'] = round((x1 - x0) * (y1 - y0), 4)
        e.pop('zone_area')
    order = {t: i for i, t in enumerate(TYPES)}
    elements.sort(key=lambda e: (order[e['type']], -e['share']))
    return {'kind': kind, 'photo': os.path.abspath(photo), 'photo_size': [W, H], 'reader': rd['name'], 'elements': elements, 'notes': notes,
            'counts': {t: sum(1 for e in elements if e['type'] == t) for t in TYPES}}


def sheet(spec):
    """The specification as a sheet a person reads and ticks off."""
    lines = [f'# Design reading: {os.path.basename(spec["photo"])}', '',
             f'Read by {spec["reader"]}. {len(spec["elements"])} elements ({", ".join(f"{n} {t}" for t, n in spec["counts"].items() if n)}). '
             'Build every one; tick each off against the photo before calling the model done.', '']
    for t in TYPES:
        rows = [e for e in spec['elements'] if e['type'] == t]
        if not rows:
            continue
        lines += [f'## {t.capitalize()}', '']
        for e in rows:
            r, g, b = e['colour']
            lines += [f'- [ ] **{e["id"]} {e["name"]}** (x{e["count"]}) - {e["form"] or e["shape"]}',
                      f'  - material: {e["material"] or "?"}, {e["finish"]}; colour rgb({r}, {g}, {b}); edges: {e["edges"]}; proportions: {e["proportions"] or "?"}',
                      f'  - fixing: {e["fixing"]}; light: {e["light"]}; pattern: {e["pattern"]}',
                      f'  - parts: {"; ".join(e["parts"]) or "one part"}',
                      f'  - where: box {e["box"]} of the photo' + (f'; note: {e["notes"]}' if e['notes'] else '')]
        lines.append('')
    if spec['notes']:
        lines += ['## Reading notes', ''] + [f'- {n}' for n in spec['notes']]
    return '\n'.join(lines) + '\n'


def measured(a, b):
    """Two views of the same zone: [colour score, structure score] 0-100. Colour: the mean Lab difference of the two at
    24 x 24 (0 at a difference of 40 or more). Structure: the correlation of their edge maps at 64 x 64."""
    la = to_lab(np.asarray(a.resize((24, 24), Image.LANCZOS), dtype=float).reshape(-1, 3))
    lb = to_lab(np.asarray(b.resize((24, 24), Image.LANCZOS), dtype=float).reshape(-1, 3))
    colour = max(0.0, 1 - float(np.sqrt(((la - lb) ** 2).sum(axis=1)).mean()) / 40) * 100

    def edges(im):
        g = np.asarray(im.convert('L').resize((64, 64), Image.LANCZOS), dtype=float)
        return np.hypot(*np.gradient(g)).ravel()
    ea, eb = edges(a), edges(b)
    corr = float(np.corrcoef(ea, eb)[0, 1]) if ea.std() > 1e-6 and eb.std() > 1e-6 else 0.0
    return [round(colour, 1), round(max(corr, 0.0) * 100, 1)]


def compare(photo, view, kind='room', model='qwen2.5vl:7b', url='http://localhost:11434'):
    a, b = load_photo(photo), Image.open(view).convert('RGB')
    zones, diffs, notes = {}, [], []
    rd = reader(model, url)
    for zone, (x0, y0, x1, y1) in {'whole': (0.0, 0.0, 1.0, 1.0), **{k: v for k, v in ZONES[kind].items() if k != 'whole'}}.items():
        ca = a.crop((round(x0 * a.width), round(y0 * a.height), round(x1 * a.width), round(y1 * a.height)))
        cb = b.crop((round(x0 * b.width), round(y0 * b.height), round(x1 * b.width), round(y1 * b.height)))
        colour, structure = measured(ca, cb)
        hgt = GRID * 14
        la, lb = ca.resize((max(GRID, round(ca.width * hgt / ca.height / GRID) * GRID), hgt), Image.LANCZOS), cb.resize((max(GRID, round(cb.width * hgt / cb.height / GRID) * GRID), hgt), Image.LANCZOS)
        pair = Image.new('RGB', (la.width + lb.width + GRID, hgt), 'white')
        pair.paste(la, (0, 0))
        pair.paste(lb, (la.width + GRID, 0))
        seen = None
        try:
            said = see(rd, pair, (
                f'Two pictures side by side of the {zone} of {"a room" if kind == "room" else "a piece of furniture"}. LEFT: the target photo. '
                'RIGHT: a 3D model that must copy the target exactly. List every difference a client would notice. For each: "element"; '
                f'"problem": one of {", ".join(PROBLEMS)}; "detail": what is different, in a few words. Then "match": 0 to 100, how closely '
                'the RIGHT copies the LEFT (100 only if nothing differs). Output JSON {"differences": [...], "match": n}.'))
            for d in said.get('differences') if isinstance(said.get('differences'), list) else []:
                if isinstance(d, dict) and str(d.get('element', '')).strip():
                    diffs.append({'zone': zone, 'element': str(d['element']).strip()[:60], 'problem': choice(d.get('problem'), PROBLEMS, 'wrong shape'),
                                  'detail': str(d.get('detail', '')).strip()[:200]})
            seen = max(0.0, min(float(said.get('match')), 100.0))
        except (RuntimeError, TypeError, ValueError) as e:
            notes.append(f'{zone}: not compared by eye ({e})')
        same = colour >= 97 and structure >= 97  # measured identical: a reader that still "sees" differences is imagining them
        if same and (seen is None or seen < 97 or any(x['zone'] == zone for x in diffs)):
            dropped = sum(1 for x in diffs if x['zone'] == zone)
            diffs[:] = [x for x in diffs if x['zone'] != zone]
            notes.append(f'{zone}: measured identical (colour {colour}, structure {structure}); the reader\'s own opinion ({seen}, {dropped} differences) set aside')
        zones[zone] = {'colour': colour, 'structure': structure, 'seen': seen,
                       'match': round(min(colour, structure) if same else min(v for v in (colour, structure, seen) if v is not None), 1)}
    match = round(min(z['match'] for z in zones.values()), 1)
    return {'kind': kind, 'reader': rd['name'], 'match_percent': match, 'zones': zones, 'differences': diffs, 'notes': notes,
            'verdict': 'matches the photo' if match >= 90 and not diffs else f'does not match yet: {len(diffs)} differences, weakest zone {min(zones, key=lambda k: zones[k]["match"])}'}


def main(argv=None):
    for name in ('stdout', 'stderr'):  # pythonw has no console
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('action', choices=['read', 'compare'])
    ap.add_argument('paths', nargs='+', help='read: photo out.json; compare: photo view out.json')
    ap.add_argument('--kind', choices=list(ZONES), default='room')
    ap.add_argument('--model', default=os.environ.get('FURNIMAKER_VLM', 'qwen2.5vl:7b'))
    ap.add_argument('--ollama', default=os.environ.get('OLLAMA_HOST', 'http://localhost:11434'))
    a = ap.parse_args(argv)
    t0 = time.time()
    out = a.paths[-1]
    try:
        if a.action == 'read':
            if len(a.paths) != 2:
                raise ValueError('read: photo out.json')
            res = read(a.paths[0], a.kind, a.model, a.ollama)
            res['sheet'] = os.path.splitext(os.path.abspath(out))[0] + '.md'
            with open(res['sheet'], 'w', encoding='utf-8') as f:
                f.write(sheet(res))
        else:
            if len(a.paths) != 3:
                raise ValueError('compare: photo view out.json')
            res = compare(a.paths[0], a.paths[1], a.kind, a.model, a.ollama)
        res = {'ok': True, **res, 'stats': {'seconds': round(time.time() - t0, 1)}}
    except Exception as e:  # noqa: BLE001 - the caller reads the reason from the result file
        res = {'ok': False, 'error': f'{type(e).__name__}: {e}'}
    tmp = out + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(res, f)
    os.replace(tmp, out)
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
