"""ARCHITECT AI command planner: a request in plain words becomes a short list of steps, each one whitelisted
ARCHITECT AI action from the catalog SketchUp sends. It only plans: SketchUp checks every step again and runs it
(Commander in commander.rb); nothing here runs code or touches the model.

    py command_ai.py request.json reply.json          (SketchUp)
    py command_ai.py --ask "furnish bedroom 3" [--provider local] [--catalog catalog.json]   (prints the plan)

The AI: the local model by default (Ollama on this computer). Cloud models only when the owner chose one and set its
key (in %LOCALAPPDATA%/ArchitectAI/ai_providers.json from the panel, or OPENAI_API_KEY, GEMINI_API_KEY / GOOGLE_API_KEY,
ANTHROPIC_API_KEY). Keys are never printed or written to the reply. Standard library only.

Interior design first (architecture is support knowledge): the request is read against the local interior-design knowledge
base (engine/architect_engine/interior_kb: clearances, ergonomics, room rules, styles, colour, lighting, materials, ceilings,
panelling, storage, Vastu, NBC support); only the few chunks that fit go to the model, and the answer cites the rule ids it
used. The model may choose the tool web_lookup (Wikipedia / DuckDuckGo, no key, the design question only); the reply says
when the web was used.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.request

MAX_STEPS = 8
HOME = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'ArchitectAI')
SETTINGS = os.path.join(HOME, 'ai_providers.json')
CATALOG = os.path.join(HOME, 'catalog.json')  # the last catalog SketchUp sent, for the command line
DEFAULTS = {
    'local': {'base_url': 'http://localhost:11434'},
    'openai': {'base_url': 'https://api.openai.com/v1', 'model': 'gpt-4o-mini'},  # any OpenAI-compatible server
    'gemini': {'base_url': 'https://generativelanguage.googleapis.com/v1beta', 'model': 'gemini-2.5-flash'},
    'anthropic': {'base_url': 'https://api.anthropic.com/v1', 'model': 'claude-sonnet-5-5'},
}
ENV_KEYS = {'openai': ('OPENAI_API_KEY',), 'gemini': ('GEMINI_API_KEY', 'GOOGLE_API_KEY'), 'anthropic': ('ANTHROPIC_API_KEY',)}
PREFER = ('qwen2.5', 'qwen3', 'llama3', 'mistral', 'gemma')  # local text models, best first
PHOTO = re.compile(r'@photo(\d+)')


def salvage(text):
    """The JSON object in an answer: fences and prose round it dropped; an answer cut off part way through its step
    list closed after the last whole step."""
    text = re.sub(r'^\s*```(?:json)?|```\s*$', '', text.strip())
    start = text.find('{')
    if start < 0:
        raise ValueError('no JSON object in the answer')
    text = text[start:]
    for end in (len(text), text.rfind('}') + 1):
        try:
            return json.loads(text[:end])
        except ValueError:
            pass
    cut = text.rfind('},')
    while cut > 0:
        for tail in (']}', '}]}'):
            try:
                return json.loads(text[:cut + 1] + tail)
            except ValueError:
                pass
        cut = text.rfind('},', 0, cut)
    raise ValueError('no readable JSON in the answer')


def provider_settings(provider):
    """The provider to ask: its defaults, the owner's settings, then the request's model / base_url. Key never logged."""
    kind = (provider or {}).get('kind') or 'local'
    if kind not in DEFAULTS:
        raise ValueError(f'unknown AI provider {kind!r}: local, openai, gemini or anthropic')
    try:
        with open(SETTINGS, encoding='utf-8') as f:
            saved = json.load(f)
        saved = saved.get(kind, {}) if isinstance(saved, dict) else {}
        saved = saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        saved = {}
    p = {**DEFAULTS[kind], **{k: v for k, v in saved.items() if v}, **{k: v for k, v in (provider or {}).items() if k in ('model', 'base_url') and v}}
    p['kind'] = kind
    p['key'] = saved.get('key') or next((os.environ[k] for k in ENV_KEYS.get(kind, ()) if os.environ.get(k)), None)
    local_host = re.match(r'https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/|$)', p['base_url'])
    if kind != 'local' and not p['key'] and not local_host:
        raise ValueError(f'no key set for {kind}: add it under AI connections (it stays on this computer)')
    return p


def post(url, body, headers, timeout=300):
    req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'the AI service answered {e.code}: {e.read()[:300].decode("utf-8", "replace")}') from e


def local_model(base):
    """The installed Ollama model to plan with: a text model of a preferred family, else any non-embedding one."""
    try:
        with urllib.request.urlopen(base.rstrip('/') + '/api/tags', timeout=10) as r:
            names = [m['name'] for m in json.loads(r.read()).get('models', [])]
    except (OSError, ValueError) as e:
        raise RuntimeError(f'the local AI (Ollama) is not running at {base}: start Ollama') from e
    names = [n for n in names if 'embed' not in n]
    if not names:
        raise RuntimeError('no model installed in Ollama: pull one, e.g. "ollama pull qwen2.5:7b"')
    vision = lambda n: any(v in n for v in ('vl', 'vision', 'llava'))  # noqa: E731
    for pool in ([n for n in names if not vision(n)], names):
        for fam in PREFER:
            hit = next((n for n in pool if n.startswith(fam)), None)
            if hit:
                return hit
    return names[0]


def chat(p, system, user):
    """One answer (text) from the provider."""
    base = p['base_url'].rstrip('/')
    if p['kind'] == 'local':
        p['model'] = p.get('model') or local_model(base)
        r = post(base + '/api/chat', {'model': p['model'], 'stream': False, 'think': False, 'format': 'json', 'options': {'temperature': 0, 'seed': 7, 'num_predict': 1800, 'num_ctx': 16384},
                                      'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}, {}, timeout=600)
        return r['message']['content']
    if p['kind'] == 'openai':
        body = {'model': p['model'], 'temperature': 0, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
        auth = {'Authorization': f'Bearer {p["key"]}'} if p['key'] else {}
        try:
            r = post(base + '/chat/completions', {**body, 'response_format': {'type': 'json_object'}}, auth)
        except RuntimeError as e:  # some compatible servers refuse response_format: ask again without it
            if 'answered 400' not in str(e):
                raise
            r = post(base + '/chat/completions', body, auth)
        return r['choices'][0]['message']['content']
    if p['kind'] == 'gemini':
        r = post(f'{base}/models/{p["model"]}:generateContent', {'systemInstruction': {'parts': [{'text': system}]}, 'contents': [{'role': 'user', 'parts': [{'text': user}]}],
                                                                 'generationConfig': {'temperature': 0, 'responseMimeType': 'application/json'}}, {'x-goog-api-key': p['key']})
        return ''.join(part.get('text', '') for part in r['candidates'][0]['content']['parts'])
    r = post(base + '/messages', {'model': p['model'], 'max_tokens': 1500, 'temperature': 0, 'system': system, 'messages': [{'role': 'user', 'content': user}]},
             {'x-api-key': p['key'], 'anthropic-version': '2023-06-01'})
    return ''.join(b.get('text', '') for b in r['content'] if b.get('type') == 'text')


MODES = {
    'generate': 'The owner pressed Generate: create something new (a plan from a brief, a room design, furniture, drawings or a render) from the request.',
    'modify': 'The owner pressed Modify: change what already exists. If an object is selected use the object_* actions; for a room or the house use house_design '
              '(room_id when a room is selected) or plan_edit / plan_tool_apply for plan changes.',
    'optimise': 'The owner pressed Optimise: improve what exists. Turn the findings in the request into the steps that fix them.',
    'comply': 'The owner pressed Comply: fix the failing rules named in the request with the steps that change the plan or the design.',
}


KB_ENV = 'ARCHITECT_AI_KB_DIR'
_KB = {}


def load_kb(kb_dir=None):
    """The interior knowledge module (kb.py), loaded from the engine folder SketchUp names, else the repo layout. None when absent."""
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (kb_dir, os.environ.get(KB_ENV), os.path.join(here, '..', '..', '..', 'engine', 'architect_engine', 'interior_kb')):
        path = os.path.join(d, 'kb.py') if d else ''
        if path and os.path.isfile(path):
            if path not in _KB:
                spec = importlib.util.spec_from_file_location('architect_interior_kb', path)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                _KB[path] = mod
            return _KB[path]
    return None


WEB_TOOL = ('web_lookup: look a design question up on the internet (Wikipedia / DuckDuckGo, free, only this question is sent). '
            'Use it ONLY when the knowledge below does not cover the question (a named designer, product, style or standard) or the owner says look up / search / google. '
            'Args {"query": "the plain design question, no names or file paths"}. Its result comes back in a second round.')

# (what the owner types, the action it needs or None for an answer, the plan) - only examples whose action is in the catalog are shown
EXAMPLES = (
    ('make bedroom more luxury with wooden panal behind bed', 'house_design', 'house_design {"text": <the whole request>, "room_id": <the bedroom id from the context rooms>, "apply": false}'),
    ('sofa thoda bada karo', 'house_design', 'house_design {"text": "make the sofa bigger", "room_id": <selected room>, "apply": false}; a loose selected object: object_set'),
    ('add study table near window', 'house_design', 'house_design {"text": <the request>, "room_id": <room named or selected>, "apply": false}'),
    ('make the bed 200 mm wider', 'house_design', 'house_design {"text": "make the bed 200 mm wider", "room_id": <room of the bed>, "apply": false}'),
    ('what is the best lux for kitchen', None, 'NO step: answer in reply from the knowledge with the number, and list its [id] in rules'),
    ('kitchen ka layout kaisa hona chahiye', None, 'NO step: answer from the knowledge (work triangle), or ask one question if the kitchen shape is needed'),
    ('render this room at night in 4k', 'render_start', 'render_start {"type": "photo", "settings": {"resolution": "2160p", "lighting": "night", "camera": "current"}}'),
    ('show only the furniture', 'layers_isolate', 'layers_isolate {"layer": "furniture"} (one step; layers_toggle hides or shows ONE layer)'),
    ('rooms ka naap batao', 'floor_info', 'floor_info {} (rooms, areas, heights; read-only)'),
    ('dining table kitne seater ka hona chahiye', None, 'NO step: a size question (what size / kitna / how many seater); answer with the size and the rule'),
    ('bathroom me wet dry zone kaise banaye', None, 'NO step: a how-question; answer from the knowledge with the sizes, cite the rule'),
    ('luxary bedrrom with marbel floor', 'house_design', 'house_design {"text": <the request>, "room_id": <the only bedroom>}; apply_material is only for a selected object'),
    ('make the walls 50 percent transparent', 'floor_opacity', 'floor_opacity {"walls_pct": 50} (see-through walls or floors; layers_toggle only hides a whole layer)'),
    ('set the room height to 3 metre', 'floor_set', 'floor_set {"room_height_mm": 3000} (it applies to every storey: never ask which room)'),
    ('hide the roof', 'layers_toggle', 'layers_toggle {"layer": "roof", "visible": false}'),
    ('give me the furniture list', 'schedules_furniture', 'schedules_furniture {"all": true} (furniture_schedule only for pieces made by the Furniture Studio)'),
    ('paint the selected piece sage green', 'apply_material', 'apply_material {"material": {"name": "Sage paint", "color": [156, 175, 136]}}'),
)


def room_type(context):
    r = context.get('selected_room')
    return str(r.get('type') or '') if isinstance(r, dict) else None


def prompts(text, catalog, context, rules='', history=None, mode='', kb=None, found=(), web=None, lookup_ok=True):
    names = {c['name'] for c in catalog}
    lines = chr(10).join(f'- {c["name"]}: {c.get("description", "")}{" [changes the model]" if c.get("changes_model") else ""}'
                      + (f' args {json.dumps(c["schema"].get("properties", c["schema"]), separators=(",", ":"))}' if c.get('schema') else '') for c in catalog)
    n = len(context.get('attached') or [])
    norm = kb.normalize(text) if kb else ''
    shown = ' | '.join(f'"{q}" -> {plan_}' for q, act, plan_ in EXAMPLES if act is None or act in names)
    system = (f"You are ARCHITECT AI's copilot inside SketchUp: an INTERIOR DESIGN specialist first (space planning, furniture, finishes, colour, lighting, ceilings, panelling, "
              f'storage, styles); architecture (NBC India sizes, heights, ventilation) is supporting knowledge. You understand every command: what to do, how to do it, and what rules to follow. '
              f'Turn the request into at most {MAX_STEPS} steps, each ONE action from this catalog (name: what it does):\n{lines}\n'
              + (f'- {WEB_TOOL}\n' if lookup_ok else '')
              + 'Answer ONLY with JSON {"reply": "one or two sentences to the user", "steps": [{"action": "catalog name", "args": {}, "why": "short"}], '
              '"question": null, "rules": ["ids of the knowledge entries you used"]}. '
              'Use only catalog names; never invent an action; never write code. Args are plain JSON values as the description says. '
              'The owner writes in plain English, Hinglish and with typos: read the meaning ("thoda bada karo" = make slightly bigger, "panal" = panel). '
              'Steps that take text (ai_plan, house_design, plan_edit, house_instruct): put the WHOLE instruction in args.text, word for word, '
              'with every how / what-to-follow detail (wall thickness, Vastu, style, codes, positions): never shorten it. '
              'A change to a room, piece, finish, style, panelling, ceiling, lighting or furniture is house_design (apply false previews it, true builds it) with room_id of the room named or selected. '
              'A relative size change of a piece ("200 mm wider", "bigger", "thoda bada", "shorter") or a restyle of it ("walnut", "handle-less") is house_design with the words in args.text (the engine builds the piece again): never object_set, which only sets an absolute size of the selected loose object. '
              'When only one room of the named type exists in the context rooms, use it: never ask which one. A floor, wall or ceiling finish of a ROOM is house_design; apply_material only paints the selected objects. '
              'A design QUESTION (what / which / how much / why / kaise) gets NO step: answer it in reply from the knowledge below, with the number, and list the ids in rules. '
              'Never claim a rule that is not in the knowledge; when it does not cover the question say so' + (' or use web_lookup' if lookup_ok else '') + '. '
              'Read-only actions (floor_info, plan_tools, presets_list, object_selected, assets_list) may come first to look things up, but give the '
              'changing action itself with the arguments you can already know. '
              + (f'The user attached {n} file(s): write them as "@photo1"' + (f' to "@photo{n}"' if n > 1 else '') + ' in args; never write a file path. '
                 if n else 'No file is attached: plan no step that needs a photo, and say in reply that one must be attached. ')
              + 'Plan with sensible defaults; never ask what you can decide. Only when an essential fact is missing (which room, which object, how many floors '
                'with no way to guess), give no steps and set "question": {"text": "one short question", "options": ["answer", "answer"]} (2 to 5 options). '
              'If nothing in the catalog does it, give no steps and say so in reply. '
              'Short requests ("make it warmer", "bigger", "change this") apply to the context: selected_object first, else selected_room, else active_material, else the whole house. '
              'Examples (request -> plan): ' + shown)
    if found:
        system += '\nINTERIOR DESIGN KNOWLEDGE (follow these numbers and rules; cite by [id] in the rules list):\n' + kb.block(found)
    elif kb:
        system += '\nThe design knowledge base has nothing close to this request.'
    if rules:
        system += f'\nProject rules the owner set for every request (follow them in every step and keep them in args.text of the steps that take text): {rules[:2000]}'
    if mode in MODES:
        system += '\n' + MODES[mode]
    user = f'Request: {text}\n' + (f'Understood as: {norm}\n' if norm and kb.translated(text) else '') + f'The open model: {json.dumps(context, ensure_ascii=False)}'
    if web:
        user += '\nWeb result (' + str(web.get('source')) + '): ' + str(web.get('text'))[:800] + '\nUse it in reply and say it came from the web. Do not call web_lookup again.'
    elif web is not None:
        user += '\nThe web lookup gave nothing (' + str(web.get('error')) + '): answer from the knowledge and say the web was not reachable. Do not call web_lookup again.'
    if history:
        user = 'Earlier in this conversation: ' + json.dumps([{'who': h.get('role'), 'said': str(h.get('text', ''))[:400]} for h in history], ensure_ascii=False) + '\n' + user
    return system, user


def check(answer, catalog, attached, found=()):
    """The answer as {reply, steps, notes, rules}: unknown actions, missing photos and steps past the cap dropped, with a note."""
    if not isinstance(answer, dict):
        raise ValueError('the AI answer is not a JSON object')
    names, notes, steps = {c['name'] for c in catalog}, [], []
    for s in answer.get('steps') or []:
        if not isinstance(s, dict) or not isinstance(s.get('action'), str):
            notes.append('a step that was not an action was dropped')
            continue
        if s['action'] == 'web_lookup':
            continue  # a tool of this planner, answered before SketchUp sees the plan
        if s['action'] not in names:
            notes.append(f'"{s["action"]}" is not an ARCHITECT AI action: dropped')
            continue
        args = s.get('args') if isinstance(s.get('args'), dict) else {}
        missing = [int(m) for m in PHOTO.findall(json.dumps(args)) if not 1 <= int(m) <= attached]
        if missing:
            notes.append(f'{s["action"]} needs photo {missing[0]}, which is not attached: dropped')
            continue
        steps.append({'action': s['action'], 'args': args, 'why': str(s.get('why', ''))[:200]})
    if len(steps) > MAX_STEPS:
        notes.append(f'only the first {MAX_STEPS} of {len(steps)} steps kept')
        steps = steps[:MAX_STEPS]
    q = answer.get('question')
    if isinstance(q, dict) and str(q.get('text', '')).strip() and not steps:
        q = {'text': str(q['text'])[:300], 'options': [str(o)[:80] for o in (q.get('options') or [])[:5] if str(o).strip()]}
    else:
        q = None
    known = {c['id'] for c in found}
    used = [r.strip('[] ') for r in answer.get('rules') or [] if isinstance(r, str)]
    return {'reply': str(answer.get('reply', ''))[:1000], 'steps': steps, 'notes': notes, 'question': q, 'rules': [r for r in used if r in known][:6]}


def wants_web(answer):
    """The query when the model chose web_lookup, else None."""
    for s in (answer.get('steps') or []) if isinstance(answer, dict) else []:
        if isinstance(s, dict) and s.get('action') == 'web_lookup':
            a = s.get('args') if isinstance(s.get('args'), dict) else {}
            return str(a.get('query') or a.get('q') or a.get('text') or '')
    return None


def plan(req, lookup=None):
    """lookup(query) -> web result dict; tests give a fake, SketchUp's run uses kb.lookup_web."""
    catalog = [c for c in req.get('catalog', []) if isinstance(c, dict) and isinstance(c.get('name'), str)]
    if not catalog:
        raise ValueError('no action catalog in the request')
    context = req.get('context') or {}
    p = provider_settings(req.get('provider'))
    text = str(req.get('text', '')).strip()[:4000]
    kb = load_kb(req.get('kb_dir'))
    rt = room_type(context)
    found = kb.retrieve(text, room=kb.room_of(rt) if rt else None) if kb else []
    look = lookup or (kb.lookup_web if kb else None)
    args = (text, catalog, context, str(req.get('rules') or ''), req.get('history') or [], str(req.get('mode') or ''))
    web = look(text) if kb and look and kb.LEAD.match(text) else None  # "look up ..." / "google ...": the owner asked for the web
    system, user = prompts(*args, kb=kb, found=found, web=web, lookup_ok=bool(look) and web is None)
    answer = salvage(chat(p, system, user))
    query = wants_web(answer)
    if query is not None and look and web is None:  # the model chose the tool: one lookup, then one more answer
        web = look(query or text)
        system, user = prompts(*args, kb=kb, found=found, web=web, lookup_ok=False)
        answer = salvage(chat(p, system, user))
    out = check(answer, catalog, len(context.get('attached') or []), found)
    by = {c['id']: c for c in found}
    out['sources'] = kb.cite([by[r] for r in out['rules']]) if kb else []
    if out['sources']:
        out['reply'] += '\n\nRule used: ' + '; '.join(out['sources'])
    if web is not None:
        out['web'] = {k: web.get(k) for k in ('used', 'source', 'title', 'url', 'query', 'error')}
        out['reply'] += (f'\n\nThe web was used: {web["source"]}' + (f' ({web["url"]})' if web.get('url') else '') + ' answered this.') if web.get('used') else \
            f'\n\nThe web could not be used ({web.get("error")}): answered from the built-in design knowledge.'
    out['kb'] = [c['id'] for c in found]
    out['provider_used'] = f'{p["kind"]}: {p.get("model") or "?"}'
    return out


def write(path, data):
    tmp = path + '.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)  # SketchUp polls for the file: it appears whole or not at all


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('request', nargs='?')
    ap.add_argument('reply', nargs='?')
    ap.add_argument('--ask', help='plan this request and print the steps (planning only; SketchUp runs them)')
    ap.add_argument('--provider', default='local', choices=sorted(DEFAULTS))
    ap.add_argument('--model')
    ap.add_argument('--catalog', default=CATALOG, help='catalog JSON (default: the last one SketchUp saved)')
    a = ap.parse_args(argv)
    if a.ask:
        try:
            with open(a.catalog, encoding='utf-8') as f:
                catalog = json.load(f)
            out = plan({'text': a.ask, 'catalog': catalog, 'provider': {'kind': a.provider, 'model': a.model}})
        except OSError:
            print(f'no catalog at {a.catalog}: use the Command bar in SketchUp once (it saves the action list), or pass --catalog', file=sys.stderr)
            return 2
        except (ValueError, RuntimeError, KeyError, IndexError) as e:
            print(f'error: {e}', file=sys.stderr)
            return 1
        print(out['reply'])
        for i, s in enumerate(out['steps'], 1):
            print(f'{i}. {s["action"]} {json.dumps(s["args"], ensure_ascii=False)}  - {s["why"]}')
        for n in out['notes']:
            print(f'note: {n}')
        print(f'({out["provider_used"]})')
        return 0
    if not (a.request and a.reply):
        ap.error('give request.json and reply.json, or --ask "text"')
    try:
        with open(a.request, encoding='utf-8') as f:
            out = plan(json.load(f))
    except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError) as e:
        out = {'error': str(e)}
    write(a.reply, out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
