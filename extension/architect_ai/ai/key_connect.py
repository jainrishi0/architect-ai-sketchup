"""One pasted API key -> a working cloud AI connection, with nothing else asked.

    py key_connect.py reply.json        the key comes in the environment variable AAI_KEY (never on the command line, never written)

The provider is read from the key's own shape (Anthropic sk-ant-, OpenRouter sk-or-, Groq gsk_, Google AIza, OpenAI sk- / sk-proj-);
a key of no known shape is tried on each provider's cheap "list models" call in turn and the one that answers is kept. That call
also proves the key. The text model (the best the account lists) and, where the provider has one, the image model are chosen
from the same list. reply.json: {ok, kind, label, base_url, model, image_model, models_seen, message}; the key is never in it.
AAI_KEY_BASES (JSON {kind: base_url}) points a provider at another server: tests use a local stub.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

# kind: the command_ai provider the key is saved under (OpenRouter and Groq are OpenAI-compatible: kind openai with their base URL)
PROVIDERS = {
    'anthropic': {'label': 'Anthropic Claude', 'kind': 'anthropic', 'base_url': 'https://api.anthropic.com/v1'},
    'openai': {'label': 'OpenAI', 'kind': 'openai', 'base_url': 'https://api.openai.com/v1'},
    'gemini': {'label': 'Google Gemini', 'kind': 'gemini', 'base_url': 'https://generativelanguage.googleapis.com/v1beta'},
    'openrouter': {'label': 'OpenRouter', 'kind': 'openai', 'base_url': 'https://openrouter.ai/api/v1'},
    'groq': {'label': 'Groq', 'kind': 'openai', 'base_url': 'https://api.groq.com/openai/v1'},
}
# best first; an entry matches a listed model whose id is it, or starts with it
TEXT = {
    'anthropic': ['claude-opus-5', 'claude-sonnet-5', 'claude-opus-4', 'claude-sonnet-4', 'claude-3-7-sonnet', 'claude-3-5-sonnet', 'claude'],
    'openai': ['gpt-5.5', 'gpt-5', 'gpt-4.1', 'gpt-4o', 'gpt-4o-mini', 'gpt-4', 'gpt-3.5'],
    'gemini': ['gemini-3-pro', 'gemini-2.5-pro', 'gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-1.5-pro', 'gemini'],
    'openrouter': ['anthropic/claude-sonnet', 'openai/gpt-5', 'openai/gpt-4o', 'google/gemini-2.5-pro', 'meta-llama/llama-3.3-70b'],
    'groq': ['llama-3.3-70b', 'llama-3.1-70b', 'qwen', 'llama'],
}
IMAGE = {
    'openai': ['gpt-image-1', 'dall-e-3'],
    'gemini': ['gemini-2.5-flash-image', 'gemini-2.0-flash-preview-image', 'imagen'],
    'openrouter': ['google/gemini-2.5-flash-image', 'openai/gpt-image'],
}
SKIP = re.compile(r'embed|whisper|tts|audio|realtime|moderation|transcribe|search|guard|vision-preview|davinci|babbage', re.I)


def shape(key):
    """The provider a key's shape names, else None."""
    for prefix, kind in (('sk-ant-', 'anthropic'), ('sk-or-', 'openrouter'), ('gsk_', 'groq'), ('AIza', 'gemini'), ('sk-', 'openai')):
        if key.startswith(prefix):
            return kind
    return None


def _get(url, headers, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'ArchitectAI', **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b'{}')


def list_models(name, base, key):
    """The model ids the key may use (raises urllib.error.HTTPError when the key is refused)."""
    if name == 'anthropic':
        d = _get(base + '/models?limit=100', {'x-api-key': key, 'anthropic-version': '2023-06-01'})
        return [m['id'] for m in d.get('data', [])]
    if name == 'gemini':
        d = _get(base + '/models?pageSize=200', {'x-goog-api-key': key})
        return [m['name'].split('/', 1)[-1] for m in d.get('models', []) if 'generateContent' in m.get('supportedGenerationMethods', ['generateContent'])]
    auth = {'Authorization': f'Bearer {key}'}
    if name == 'openrouter':  # its model list is public: the key is proved on its own key endpoint
        _get(base + '/key', auth)
    d = _get(base + '/models', auth)
    return [m['id'] for m in d.get('data', [])]


def pick(prefs, models):
    ok = [m for m in models if not SKIP.search(m)]
    for p in prefs:
        hit = sorted((m for m in ok if m == p or m.startswith(p)), key=lambda m: (m != p, '-mini' in m or '-lite' in m, len(m)))
        if hit:
            return hit[0]
    return None


def _why(err, key):
    """The provider's own words for a refusal, without the key in them."""
    try:
        body = err.read()[:600].decode('utf-8', 'replace')
        j = json.loads(body)
        e = j.get('error', j)
        msg = e.get('message') if isinstance(e, dict) else str(e)
    except (ValueError, AttributeError, OSError):
        msg = getattr(err, 'reason', '') or str(err)
    msg = str(msg or f'HTTP {getattr(err, "code", "")}').replace(key, '***')
    return re.sub(r'(sk-|AIza|gsk_)[A-Za-z0-9_\-*]{6,}', '***', msg)[:300]


def connect(key, bases=None):
    key = (key or '').strip()
    if not key or len(key) < 12 or re.search(r'\s', key):
        return {'ok': False, 'message': 'That does not look like an API key: paste the whole key, with no spaces.'}
    bases = bases or {}
    first = shape(key)
    order = [first] if first else ['openai', 'anthropic', 'gemini', 'groq', 'openrouter']
    refused = None
    for name in order:
        prov = PROVIDERS[name]
        base = bases.get(name, prov['base_url']).rstrip('/')
        try:
            models = list_models(name, base, key)
        except urllib.error.HTTPError as e:
            refused = refused or f"This key was refused by {prov['label']}: {_why(e, key)}"
            continue
        except (urllib.error.URLError, OSError, ValueError) as e:
            refused = refused or f"{prov['label']} could not be reached to check the key: {str(getattr(e, 'reason', e)).replace(key, '***')[:200]}"
            continue
        model = pick(TEXT[name], models) or next((m for m in models if not SKIP.search(m)), None)
        if not model:
            refused = refused or f"{prov['label']} accepted the key but lists no text model for it."
            continue
        image = pick(IMAGE.get(name, []), models)
        return {'ok': True, 'provider': name, 'kind': prov['kind'], 'label': prov['label'], 'base_url': base if base != PROVIDERS[name]['base_url'] or name in ('openrouter', 'groq') else '',
                'model': model, 'image_model': image, 'models_seen': len(models),
                'message': f"{prov['label']} connected: {model} for text" + (f", {image} for images" if image else '') + '.'}
    return {'ok': False, 'message': refused or 'No AI service accepted this key.'}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 1:
        print('usage: key_connect.py reply.json   (the key in AAI_KEY)', file=sys.stderr)
        return 2
    try:
        bases = json.loads(os.environ.get('AAI_KEY_BASES') or '{}')
    except ValueError:
        bases = {}
    out = connect(os.environ.get('AAI_KEY', ''), bases if isinstance(bases, dict) else {})
    with open(argv[0] + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(out, f)
    os.replace(argv[0] + '.tmp', argv[0])  # whole or nothing: SketchUp polls for this file
    return 0


if __name__ == '__main__':
    sys.exit(main())
