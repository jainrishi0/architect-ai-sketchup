"""ARCHITECT AI command planner: a request in plain words becomes a short list of steps, each one whitelisted
ARCHITECT AI action from the catalog SketchUp sends. It only plans: SketchUp checks every step again and runs it
(Commander in commander.rb); nothing here runs code or touches the model.

    py command_ai.py request.json reply.json          (SketchUp)
    py command_ai.py --ask "furnish bedroom 3" [--provider local] [--catalog catalog.json]   (prints the plan)

The AI: the local model by default (Ollama on this computer). Cloud models only when the owner chose one and set its
key (in %LOCALAPPDATA%/ArchitectAI/ai_providers.json from the panel, or OPENAI_API_KEY, GEMINI_API_KEY / GOOGLE_API_KEY,
ANTHROPIC_API_KEY). Keys are never printed or written to the reply. Standard library only.
"""
import argparse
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
        r = post(base + '/api/chat', {'model': p['model'], 'stream': False, 'format': 'json', 'options': {'temperature': 0, 'seed': 7, 'num_predict': 1500},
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


def prompts(text, catalog, context):
    lines = '\n'.join(f'- {c["name"]}: {c.get("description", "")}{" [changes the model]" if c.get("changes_model") else ""}'
                      + (f' args schema {json.dumps(c["schema"])}' if c.get('schema') else '') for c in catalog)
    n = len(context.get('attached') or [])
    system = (f'You are ARCHITECT AI\'s command planner inside SketchUp. Turn the request into at most {MAX_STEPS} steps, each ONE action '
              f'from this catalog (name: what it does):\n{lines}\n'
              'Answer ONLY with JSON {"reply": "one or two sentences to the user", "steps": [{"action": "catalog name", "args": {}, "why": "short"}]}. '
              'Use only catalog names; never invent an action; never write code. Args are plain JSON values as the description says. '
              + (f'The user attached {n} file(s): write them as "@photo1"' + (f' to "@photo{n}"' if n > 1 else '') + ' in args; never write a file path. '
                 if n else 'No file is attached: plan no step that needs a photo, and say in reply that one must be attached. ')
              + 'If nothing in the catalog does it, give no steps and say so in reply. Do not ask questions; plan with what you have.')
    return system, f'Request: {text}\nThe open model: {json.dumps(context, ensure_ascii=False)}'


def check(answer, catalog, attached):
    """The answer as {reply, steps, notes}: unknown actions, missing photos and steps past the cap dropped, with a note."""
    if not isinstance(answer, dict):
        raise ValueError('the AI answer is not a JSON object')
    names, notes, steps = {c['name'] for c in catalog}, [], []
    for s in answer.get('steps') or []:
        if not isinstance(s, dict) or not isinstance(s.get('action'), str):
            notes.append('a step that was not an action was dropped')
            continue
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
    return {'reply': str(answer.get('reply', ''))[:1000], 'steps': steps, 'notes': notes}


def plan(req):
    catalog = [c for c in req.get('catalog', []) if isinstance(c, dict) and isinstance(c.get('name'), str)]
    if not catalog:
        raise ValueError('no action catalog in the request')
    context = req.get('context') or {}
    p = provider_settings(req.get('provider'))
    system, user = prompts(str(req.get('text', '')).strip()[:4000], catalog, context)
    out = check(salvage(chat(p, system, user)), catalog, len(context.get('attached') or []))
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
