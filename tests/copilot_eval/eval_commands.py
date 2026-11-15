"""Copilot command-understanding eval: 47 owner-style commands (plain English, Hinglish, typos) planned by the local model
(qwen3:14b through ai/command_ai.py with the interior knowledge base) against the real catalogue (catalog.json, dumped by
A:/SKETCHUP/FurniMaker/review/copilot_test.rb). Each command must give the right action(s) with the right arguments, or a
cited answer, or ONE clear question. The web is a fake here (no network).

    py tests/copilot_eval/eval_commands.py [--only N,M] [--out result.json]      prints "PASS k/47"
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'extension', 'architect_ai', 'ai'))
import command_ai as C  # noqa: E402

ROOMS = [{'id': 'F-R1', 'name': 'Master bedroom', 'type': 'bedroom', 'area_m2': 14.2}, {'id': 'F-R2', 'name': 'Bathroom', 'type': 'bathroom', 'area_m2': 4.1},
         {'id': 'F-R3', 'name': 'Study', 'type': 'study', 'area_m2': 9.0}, {'id': 'G-R1', 'name': 'Dining', 'type': 'dining', 'area_m2': 12.0},
         {'id': 'G-R2', 'name': 'Kitchen', 'type': 'kitchen', 'area_m2': 9.5}, {'id': 'G-R3', 'name': 'Living room', 'type': 'living', 'area_m2': 22.0}]
BASE = {'title': 'House', 'house': True, 'storeys': ['Ground', 'First'], 'rooms': ROOMS, 'selection': [], 'attached': []}
LIVING = {'id': 'G-R3', 'name': 'Living room', 'type': 'living'}
STUDY = {'id': 'F-R3', 'name': 'Study', 'type': 'study'}
BED = {'id': 'F-R1', 'name': 'Master bedroom', 'type': 'bedroom'}


def fake_web(q):
    return {'used': True, 'source': 'Wikipedia', 'title': 'Bauhaus', 'url': 'https://en.wikipedia.org/wiki/Bauhaus', 'query': q,
            'text': 'The Staatliche Bauhaus was a German art school (1919-1933) that combined crafts and fine arts.', 'error': None}


def step(res, *names):
    return next((s for s in res['steps'] if s['action'] in names), None)


def args_text(s):
    return json.dumps(s['args'], ensure_ascii=False).lower()


def design(room=None, words=()):
    def t(res):
        s = step(res, 'house_design')
        return bool(s) and (room is None or s['args'].get('room_id') == room or (room == 'any' and s['args'].get('room_id'))) and all(w in args_text(s) for w in words)
    return t


def answer(*pats):
    return lambda res: not res['steps'] and any(re.search(p, res['reply'], re.I) for p in pats)


def asks(res):
    return not res['steps'] and bool(res['question'])


def either(*tests):
    return lambda res: any(t(res) for t in tests)


def act(name, **has):
    def t(res):
        s = step(res, name)
        return bool(s) and all(re.search(str(v), json.dumps(s['args'], ensure_ascii=False), re.I) for v in has.values())
    return t


# (command, context additions, test)
CASES = [
    ('make bedroom more luxury with wooden panal behind bed', {}, design('F-R1', ['pane'])),
    ('sofa thoda bada karo', {'selected_room': LIVING}, either(design('G-R3', ['sofa']), act('object_set'), asks)),
    ('add study table near window', {'selected_room': STUDY}, design('F-R3', ['study table'])),
    ('what is the best lux for kitchen', {}, answer(r'\b(200|300|500)\b')),
    ('render this room at night in 4k', {}, either(act('render_start', x='night'), act('render_start', x='2160p|4k'))),
    ('make the bed 200 mm wider', {'selected_room': BED}, design('F-R1', ['200 mm wider'])),
    ('make the wardrobe walnut and handle-less', {'selected_room': BED}, design('F-R1', ['walnut'])),
    ('hide the roof', {}, act('layers_toggle', a='roof', b='false')),
    ('show only the furniture', {}, act('layers_isolate', a='furniture')),
    ('show everything again', {}, lambda r: bool(step(r, 'layers_show_all'))),
    ('give me the furniture list', {}, lambda r: bool(step(r, 'furniture_schedule', 'schedules_furniture'))),
    ('save the furniture schedule as csv', {}, lambda r: bool(step(r, 'furniture_schedule_export'))),
    ('paint the selected wall sage green', {'selection': ['Wall']}, act('apply_material', a='sage|green|156')),
    ('where is the sun at 4 pm on 21 december in pune', {}, either(act('site_sun'), act('site_lookup'))),
    ('add a floor above', {}, either(act('floor_add', a='above'), answer(r'floor|storey'))),
    ('rooms ka naap batao', {}, lambda r: bool(step(r, 'floor_info', 'navigator', 'model_info', 'catalog'))),
    ('make the living room japandi', {}, either(design('G-R3', ['japandi']), act('house_apply_concept', a='japandi', b='G-R3'))),
    ('all bedrooms warm and minimal', {}, design(None, ['minimal'])),
    ('kitchen mein granite counter lagao', {}, design('G-R2', ['granite'])),
    ('false ceiling with cove light in living', {}, design('G-R3', ['cove'])),
    ('bedroom ka floor oak karo', {}, design('F-R1', ['oak'])),
    ('furnish the study', {'selected_room': STUDY}, either(act('furnish_room', a='study'), design('F-R3'))),
    ('build the house from the drawing', {}, lambda r: bool(step(r, 'house_from_drawing'))),
    ('check the house against the rules', {}, lambda r: bool(step(r, 'house_qa'))),
    ('undo the last design change', {}, lambda r: bool(step(r, 'house_undo'))),
    ('make it warmer', {'selected_room': BED}, design('F-R1', ['warm'])),
    ('can you make this bigger', {}, asks),
    ('change the colour', {}, asks),
    ('how wide should a corridor be', {}, answer(r'1000|1\.0 ?m|1200|900')),
    ('dining table kitne seater ka hona chahiye 6 logo ke liye', {}, answer(r'1800|1500|900')),
    ('what is vastu for kitchen', {}, answer(r'south-east|south east|\bSE\b|fire|east')),
    ('look up what is Bauhaus', {}, lambda r: not r['steps'] and bool(r.get('web')) and re.search(r'web', r['reply'], re.I)),
    ('kya japandi me rang konse hote hain', {}, answer(r'sage|sand|grey|oak|off-white|charcoal')),
    ('tv unit ka height kitna rakhna chahiye', {}, answer(r'1000|1100|eye|450|400')),
    ('render a walkthrough video 1080p', {}, act('render_start', a='walkthrough', b='1080p')),
    ('export the model for AR', {}, lambda r: bool(step(r, 'ar_export'))),
    ('make the walls 50 percent transparent', {}, act('floor_opacity', a='50')),
    ('set the room height to 3 metre', {}, act('floor_set', a='3000')),
    ('isolate the lighting layer', {}, act('layers_isolate', a='lighting')),
    ('rotate the selected chair by 90 degrees', {'selected_object': 'Dining chair 1', 'selection': ['Dining chair 1']}, act('object_rotate', a='90')),
    ('flip the selected sofa', {'selected_object': '3-seat sofa', 'selection': ['3-seat sofa']}, lambda r: bool(step(r, 'object_flip'))),
    ('apply the japandi bedroom preset', {}, lambda r: bool(step(r, 'presets_apply', 'presets_list'))),
    ('bathroom me wet dry zone kaise banaye', {}, answer(r'wet|dry|shower|900|1000')),
    ('luxary bedrrom with marbel floor', {}, design('F-R1', ['marb'])),
    ('make section of this bedroom', {'selected_room': BED}, act('drawings_space_section')),
    ('elevations of living room', {}, act('drawings_room_elevations', a='G-R3|living')),
    ('finish schedule of master bedroom', {}, act('schedules_finish', a='F-R1|master')),
]


def run(only=None, out=None, catalog=None, quiet=False):
    with open(catalog or os.path.join(HERE, 'catalog.json'), encoding='utf-8') as f:
        cat = json.load(f)
    rows, ok = [], 0
    for i, (text, extra, test) in enumerate(CASES, 1):
        if only and i not in only:
            continue
        ctx = {**BASE, **extra}
        t0 = time.time()
        try:
            res = C.plan({'text': text, 'catalog': cat, 'context': ctx, 'provider': {'kind': 'local'}}, lookup=fake_web)
            good = bool(test(res))
            detail = {'steps': [[s['action'], s['args']] for s in res['steps']], 'reply': res['reply'][:300], 'question': res['question'], 'rules': res['rules']}
        except Exception as e:  # noqa: BLE001 (a failing case is reported, never hides the others)
            good, detail = False, {'error': f'{type(e).__name__}: {e}'}
        ok += good
        rows.append({'n': i, 'text': text, 'pass': good, 'seconds': round(time.time() - t0), **detail})
        if not quiet:
            print(f'{"PASS" if good else "FAIL"} {i:2d} {text!r} {time.time() - t0:.0f}s {json.dumps(detail, ensure_ascii=False)[:260]}', flush=True)
    total = len(rows)
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            json.dump({'pass': ok, 'total': total, 'rows': rows}, f, indent=1, ensure_ascii=False)
    print(f'PASS {ok}/{total}')
    return ok, total


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    ap.add_argument('--out')
    ap.add_argument('--catalog')
    a = ap.parse_args()
    run({int(x) for x in a.only.split(',')} if a.only else None, a.out, a.catalog)
