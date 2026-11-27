"""Interior-design knowledge base: local, versioned chunks (data/*.json), keyword retrieval, command normaliser, web lookup.

ARCHITECT AI is an interior-design tool first; architecture (NBC India sizes, heights, ventilation, stairs) is support
knowledge. The copilot (extension/architect_ai/ai/command_ai.py) and the AI4 design reader (intent.py) both call this
module so a 14B local model is given only the few chunks that matter for the command, never the whole base.

    retrieve(text, room=None, k=6)  -> [{id, title, text, source, region, topic, score}]   (keyword scoring, no embeddings)
    block(chunks)                   -> the prompt text for those chunks (each tagged [id])
    cite(chunks)                    -> ["[id] title - source", ...] for the answer
    normalize(text)                 -> the request with Hinglish and typos mapped to plain English
    lookup_web(question)            -> {used, source, title, text, url, query, error}: Wikipedia / DuckDuckGo, no key, question text only
    verify()                        -> data is well formed (unique ids, fields present)

Standard library only (the copilot runs it with any Python 3.10+). The data is planning guidance from secondary sources,
not code compliance; each chunk names its source and region (IN = Indian practice, INTL = international).
"""
import difflib
import glob
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
FIELDS = ('id', 'topic', 'rooms', 'tags', 'title', 'text', 'source', 'region')
WEAK = 4.0  # a best score under this means the base has little on the question: the planner may look it up on the web

# ---- the owner's words: Hinglish and common typos to plain English --------------------------------------------------
HINGLISH = {
    'thoda': 'slightly', 'thodi': 'slightly', 'thora': 'slightly', 'zyada': 'more', 'jyada': 'more', 'kam': 'less', 'bahut': 'very',
    'bada': 'bigger', 'badi': 'bigger', 'bade': 'bigger', 'chota': 'smaller', 'chhota': 'smaller', 'choti': 'smaller', 'chhoti': 'smaller',
    'lamba': 'longer', 'lambi': 'longer', 'chauda': 'wider', 'chaura': 'wider', 'chaudi': 'wider', 'ooncha': 'taller', 'uncha': 'taller', 'oonchi': 'taller',
    'neecha': 'lower', 'nichha': 'lower', 'patla': 'thinner', 'mota': 'thicker', 'karo': 'make', 'kardo': 'make', 'kar': 'make', 'banao': 'make', 'banado': 'make',
    'lagao': 'add', 'lagado': 'add', 'daalo': 'add', 'dalo': 'add', 'rakho': 'put', 'hatao': 'remove', 'hatado': 'remove', 'nikalo': 'remove', 'dikhao': 'show',
    'dikha': 'show', 'badlo': 'change', 'badal': 'change', 'badaldo': 'change', 'sajao': 'decorate', 'saaf': 'clean', 'rang': 'colour', 'rangeen': 'colourful',
    'khidki': 'window', 'darwaza': 'door', 'darwaja': 'door', 'dewar': 'wall', 'deewar': 'wall', 'diwar': 'wall', 'chhat': 'ceiling', 'farsh': 'floor',
    'bistar': 'bed', 'palang': 'bed', 'palung': 'bed', 'almari': 'wardrobe', 'alamari': 'wardrobe', 'almirah': 'wardrobe', 'rasoi': 'kitchen', 'ghar': 'house',
    'kamra': 'room', 'kamre': 'room', 'bathroom': 'bathroom', 'sofe': 'sofa', 'mez': 'table', 'mez': 'table', 'kursi': 'chair', 'roshni': 'light', 'batti': 'light',
    'pankha': 'fan', 'parda': 'curtain', 'pardey': 'curtain', 'ped': 'plant', 'paudha': 'plant', 'saaman': 'furniture', 'neeche': 'below', 'upar': 'above',
    'paas': 'near', 'pass': 'near', 'andar': 'inside', 'bahar': 'outside', 'wala': '', 'wali': '', 'wale': '', 'ko': '', 'ka': '', 'ki': '', 'ke': '', 'se': '', 'mein': '', 'me': '',
    'pe': 'on', 'par': 'on', 'aur': 'and', 'ya': 'or', 'sab': 'all', 'saare': 'all', 'sabhi': 'all', 'abhi': 'now', 'pehle': 'before', 'phir': 'then', 'kya': 'what', 'kaise': 'how',
    'kitna': 'how much', 'kitni': 'how much', 'best': 'best', 'sahi': 'right', 'achha': 'good', 'accha': 'good', 'sundar': 'beautiful', 'bataiye': 'tell', 'batao': 'tell',
    'chahiye': 'want', 'chahie': 'want', 'dena': 'give', 'do': '', 'hai': '', 'hain': '', 'ho': '', 'tha': '', 'raat': 'night', 'din': 'day', 'sone': 'sleeping',
}
TYPOS = {
    'panal': 'panel', 'pannel': 'panel', 'panels': 'panels', 'luxary': 'luxury', 'luxery': 'luxury', 'luxry': 'luxury', 'luxuary': 'luxury', 'luxurious': 'luxury',
    'bedrrom': 'bedroom', 'bedroon': 'bedroom', 'bedrom': 'bedroom', 'bed room': 'bedroom', 'bedrooom': 'bedroom', 'livingroom': 'living room', 'living rom': 'living room',
    'wardrob': 'wardrobe', 'wadrobe': 'wardrobe', 'wardrope': 'wardrobe', 'warbrobe': 'wardrobe', 'kichen': 'kitchen', 'kitcen': 'kitchen', 'kithcen': 'kitchen',
    'bathrom': 'bathroom', 'bathrum': 'bathroom', 'washroom': 'bathroom', 'toliet': 'toilet', 'wodden': 'wooden', 'woden': 'wooden', 'wooded': 'wooden', 'woodan': 'wooden',
    'celing': 'ceiling', 'ceilling': 'ceiling', 'cieling': 'ceiling', 'colur': 'colour', 'colr': 'colour', 'color': 'colour', 'colors': 'colours', 'lighing': 'lighting',
    'lightening': 'lighting', 'liting': 'lighting', 'furnitur': 'furniture', 'furnicher': 'furniture', 'firniture': 'furniture', 'tabel': 'table', 'tabal': 'table',
    'sopha': 'sofa', 'soffa': 'sofa', 'bigest': 'biggest', 'bigr': 'bigger', 'wider': 'wider', 'widder': 'wider', 'warmer': 'warmer', 'moder': 'modern', 'modren': 'modern',
    'minimlist': 'minimalist', 'minimal': 'minimal', 'scandinavien': 'scandinavian', 'japandy': 'japandi', 'japdi': 'japandi', 'mordern': 'modern', 'contempory': 'contemporary',
    'walnutt': 'walnut', 'walnt': 'walnut', 'marbel': 'marble', 'marbal': 'marble', 'granit': 'granite', 'handel': 'handle', 'handal': 'handle', 'handleless': 'handle-less',
    'rendr': 'render', 'randar': 'render', 'rander': 'render', 'resolution': 'resolution', 'k': 'k', 'dinning': 'dining', 'diningroom': 'dining room', 'studyroom': 'study room',
    'poojaroom': 'pooja room', 'pooja': 'pooja', 'puja': 'pooja', 'mandir': 'pooja', 'sqft': 'sq ft', 'sq.ft': 'sq ft', 'mm.': 'mm', 'milimeter': 'mm', 'millimeter': 'mm',
    'millimetre': 'mm', 'metre': 'm', 'meter': 'm', 'lux': 'lux', 'luxe': 'luxury', 'brighter': 'brighter', 'darker': 'darker', 'moodier': 'moodier',
}
ROOM_WORDS = {'living': 'living', 'lounge': 'living', 'hall': 'living', 'drawing': 'living', 'bedroom': 'bedroom', 'master': 'bedroom', 'kids': 'kids', 'kid': 'kids',
              'child': 'kids', 'children': 'kids', 'nursery': 'kids', 'kitchen': 'kitchen', 'pantry': 'kitchen', 'bathroom': 'bathroom', 'toilet': 'bathroom', 'wc': 'bathroom',
              'study': 'study', 'office': 'study', 'pooja': 'prayer', 'prayer': 'prayer', 'mandir': 'prayer', 'dining': 'dining', 'foyer': 'hall', 'entrance': 'hall', 'corridor': 'hall',
              'passage': 'hall', 'theatre': 'theatre', 'cinema': 'theatre', 'balcony': 'balcony', 'terrace': 'balcony', 'utility': 'utility', 'laundry': 'utility', 'wardrobe': 'wardrobe', 'closet': 'wardrobe'}
STOP = {'the', 'a', 'an', 'of', 'for', 'in', 'to', 'is', 'are', 'what', 'how', 'should', 'be', 'and', 'or', 'on', 'at', 'with', 'it', 'this', 'that', 'my', 'me', 'i', 'please',
        'can', 'you', 'do', 'does', 'make', 'want', 'need', 'give', 'tell', 'show', 'best', 'good', 'use', 'using', 'from', 'by', 'as', 'its', 'if', 'will', 'would', 'there', 'than', 'then',
        'about', 'into', 'some', 'any', 'also', 'more', 'most', 'very', 'much', 'many', 'who', 'whom', 'which', 'where', 'when', 'why', 'per', 'tell', 'standard', 'typical',
        'usual', 'normal'}


def stem(w):
    for suf in ('ing', 'ers', 'er', 'ies', 'es', 's', 'ed', 'ly'):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)] + ('y' if suf == 'ies' else '')
    return w


def words(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*|\d+(?:\.\d+)?", str(text).lower())


@lru_cache(maxsize=1)
def chunks():
    """Every chunk of data/*.json (sorted by file), each with its token weights ready."""
    out, seen = [], set()
    for path in sorted(glob.glob(os.path.join(DATA, '*.json'))):
        with open(path, encoding='utf-8') as f:
            doc = json.load(f)
        for c in doc['chunks']:
            miss = [k for k in FIELDS if k not in c]
            if miss or c['id'] in seen:
                raise ValueError(f'{os.path.basename(path)}: chunk {c.get("id")!r}: missing {miss} or duplicate id')
            seen.add(c['id'])
            tf = {}
            for field, wt in (('title', 3.0), ('text', 1.0)):
                for w in words(c[field]):
                    if w not in STOP:
                        tf[stem(w)] = tf.get(stem(w), 0) + wt
            for t in c['tags']:
                for w in words(t):
                    if w not in STOP:
                        tf[stem(w)] = tf.get(stem(w), 0) + 3.0
            out.append({**c, 'file': os.path.basename(path), '_tf': tf, '_tags': [t.lower() for t in c['tags']]})
    return out


@lru_cache(maxsize=1)
def _df():
    df = {}
    for c in chunks():
        if c.get('weight', 1.0) < 1.0:  # a broad reference must not change how rare a word is in the curated rules
            continue
        for t in c['_tf']:
            df[t] = df.get(t, 0) + 1
    return df


@lru_cache(maxsize=1)
def vocabulary():
    v = {w for c in chunks() for w in words(c['title'] + ' ' + ' '.join(c['tags']))}
    v |= set(ROOM_WORDS) | {'bed', 'sofa', 'wardrobe', 'desk', 'table', 'chair', 'window', 'ceiling', 'floor', 'wall', 'panel', 'wooden', 'walnut', 'oak', 'marble', 'render', 'night',
                            'bigger', 'smaller', 'wider', 'taller', 'higher', 'lower', 'longer', 'warmer', 'brighter', 'darker', 'material', 'colour', 'light', 'lighting', 'layer'}
    return sorted(w for w in v if len(w) > 3)


def normalize(text):
    """The request with Hinglish words and typos replaced by plain English (the original is kept by the caller)."""
    return _normalize(text)[0]


def translated(text):
    """True when normalize changed a word into another one (Hinglish or a typo), not merely dropped a filler word."""
    return _normalize(text)[1]


def _normalize(text):
    changed = False
    low = ' ' + re.sub(r'\s+', ' ', str(text).lower()) + ' '
    for k, v in sorted(TYPOS.items(), key=lambda kv: -len(kv[0])):
        if ' ' in k and k in low:
            low = low.replace(k, v)
    out, vocab = [], vocabulary()
    for w in low.split():
        core = w.strip('.,;:!?()"\'')
        if core in TYPOS:
            changed |= TYPOS[core] != core
            core = TYPOS[core]
        elif core in HINGLISH:
            changed |= HINGLISH[core] not in ('', core)
            core = HINGLISH[core]
        elif len(core) > 4 and core.isalpha() and core not in vocab and stem(core) not in vocab:
            near = [] if any(v.startswith(core) or core.startswith(v) for v in vocab) else difflib.get_close_matches(core, vocab, n=1, cutoff=0.84)
            changed |= bool(near)
            core = near[0] if near else core
        if core:
            out.append(core)
    return ' '.join(out), changed


def room_of(text):
    """The room type a request is about (living, bedroom, kids, kitchen, bathroom, study, prayer, dining ...), or None."""
    for w in words(normalize(text)):
        if w in ROOM_WORDS:
            return ROOM_WORDS[w]
    return None


def retrieve(text, room=None, k=6, max_chars=2600, min_ratio=0.45):
    """The chunks that matter for `text`: BM25-style keyword scores (title and tags count triple), a bonus for a tag phrase
    found in the request, and for chunks of the room the request is about. At most k chunks and max_chars of text."""
    norm = normalize(text)
    q = [stem(w) for w in words(norm) if w not in STOP]
    if not q:
        return []
    room = room or room_of(text)
    n, df = len(chunks()), _df()
    scored = []
    for c in chunks():
        s = 0.0
        for t in set(q):
            tf = c['_tf'].get(t)
            if tf:
                idf = math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
                s += idf * (tf * 2.2) / (tf + 1.2)
        padded = ' ' + norm + ' '
        s += sum(5.0 for tag in c['_tags'] if ' ' in tag and (' ' + tag + ' ' in padded or ' ' + stem(tag) in padded))
        if s > 0 and room and (room in c['rooms'] or 'all' in c['rooms']):
            s *= 1.35 if room in c['rooms'] else 1.05
        elif s > 0 and room and 'all' not in c['rooms'] and room not in c['rooms']:
            s *= 0.7
        if s > 0:
            scored.append((s * c.get('weight', 1.0), c))  # weight < 1: a broad reference ranks below the owner's curated rules
    scored.sort(key=lambda t: -t[0])
    out, used = [], 0
    seen = set(q)
    for s, c in scored:
        if out and s < scored[0][0] * min_ratio:
            break
        if used + len(c['text']) > max_chars and out:
            continue
        out.append({'id': c['id'], 'title': c['title'], 'text': c['text'], 'source': c['source'], 'region': c['region'], 'topic': c['topic'],
                    'score': round(s, 2), 'reference': c.get('weight', 1.0) < 1.0})
        used += len(c['text'])
        if len(out) == k:
            break
    got = set()
    for c in out:
        got |= seen & set(by_id(c['id'])['_tf'])
    for c in out:
        c['cover'] = round(len(got) / len(seen), 2)  # the share of the request's words the chunks found speak about
    return out


def is_weak(found):
    """True when the base has little on the question (no chunk, or a low best score): the planner may use the web."""
    top = found[0] if found else None  # a broad reference that misses part of the question is not an answer
    return not top or top['score'] < WEAK or top.get('cover', 1) < 0.5 or (top.get('reference') and top.get('cover', 1) < 0.75)


def block(found):
    """The chunks as prompt text; the model cites a rule by its [id]."""
    return '\n'.join(f'[{c["id"]}] {c["title"]}: {c["text"]} (source: {c["source"]})' for c in found)


def cite(found):
    return [f'[{c["id"]}] {c["title"]} - {c["source"]}' for c in found]


def by_id(cid):
    return next((c for c in chunks() if c['id'] == cid), None)


# ---- the web: free services, no key, the design question only ----------------------------------------------------------
HOSTS = ('api.duckduckgo.com', 'en.wikipedia.org')
UA = {'User-Agent': 'ArchitectAI-DesignLookup/1.0', 'Accept': 'application/json'}
LEAD = re.compile(r'^\s*(please\s+)?(look\s*up|lookup|search(\s+the)?\s*(web|internet|net|google)?(\s+for)?|google|internet\s*(pe|par|se)?|net\s*(pe|par)?|web\s*(pe|par)?)\s*[:,-]?\s*', re.I)


def clean_question(text):
    """Only the design question: no file path, URL, e-mail, long number, drive letter or quoted name goes to the web."""
    t = LEAD.sub('', str(text))
    t = re.sub(r'https?://\S+|www\.\S+', ' ', t)
    t = re.sub(r'\S+@\S+', ' ', t)
    t = re.sub(r'[A-Za-z]:[\\/]\S*|\S*[\\/]\S+', ' ', t)
    t = re.sub(r'\b\d{6,}\b', ' ', t)
    t = re.sub(r'["“”]', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip(' ?.!,')
    return t[:160]


def _fetch(url, timeout):
    host = urllib.parse.urlparse(url).hostname
    if host not in HOSTS:
        raise ValueError('host not allowed')
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read(400_000).decode('utf-8', 'replace'))


FETCH = _fetch  # tests replace this; nothing else reaches the network


def lookup_web(question, timeout=6):
    """One short answer from DuckDuckGo Instant Answer, else Wikipedia. {used: bool, source, title, text, url, query, error}.
    Never raises: offline or no hit gives used False and the reason, and the copilot answers from its own base."""
    q = clean_question(question)
    out = {'used': False, 'query': q, 'source': None, 'title': None, 'text': '', 'url': None, 'error': None}
    if len(re.findall(r'[A-Za-z]{3,}', q)) < 1:
        out['error'] = 'no design question to look up'
        return out
    quoted = urllib.parse.quote(q)
    errors = []
    try:
        d = FETCH(f'https://api.duckduckgo.com/?q={quoted}&format=json&no_html=1&skip_disambig=1&t=architectai', timeout)
        text = (d.get('AbstractText') or '').strip()
        if not text:
            for t in d.get('RelatedTopics') or []:
                if isinstance(t, dict) and t.get('Text'):
                    text = t['Text'].strip()
                    d['AbstractURL'] = d.get('AbstractURL') or t.get('FirstURL')
                    break
        if text:
            return {**out, 'used': True, 'source': 'DuckDuckGo', 'title': d.get('Heading') or q, 'text': text[:800], 'url': d.get('AbstractURL')}
    except (OSError, ValueError) as e:
        errors.append(f'DuckDuckGo: {type(e).__name__}')
    try:
        s = FETCH(f'https://en.wikipedia.org/w/rest.php/v1/search/page?q={quoted}&limit=3', timeout)
        pages = s.get('pages') or []
        if pages:
            page = FETCH('https://en.wikipedia.org/api/rest_v1/page/summary/' + urllib.parse.quote(pages[0]['key'], safe=''), timeout)
            text = (page.get('extract') or '').strip()
            if text:
                url = ((page.get('content_urls') or {}).get('desktop') or {}).get('page')
                return {**out, 'used': True, 'source': 'Wikipedia', 'title': page.get('title') or pages[0].get('title'), 'text': text[:800], 'url': url}
    except (OSError, ValueError, KeyError) as e:
        errors.append(f'Wikipedia: {type(e).__name__}')
    out['error'] = ('offline or no web answer (' + '; '.join(errors) + ')') if errors else 'the web had nothing on this'
    return out


def verify():
    """Every chunk well formed; returns {ok, chunks, files, topics}. Raises ValueError for a malformed file."""
    cs = chunks()
    bad = [c['id'] for c in cs if not c['text'] or not c['source'] or c['region'] not in ('IN', 'INTL', 'GUIDE')]
    return {'ok': not bad, 'problems': bad, 'chunks': len(cs), 'files': len({c['file'] for c in cs}), 'topics': sorted({c['topic'] for c in cs})}


if __name__ == '__main__':
    q = ' '.join(sys.argv[1:]) or 'best lux for kitchen'
    print('understood as:', normalize(q))
    for c in retrieve(q):
        print(f'{c["score"]:6.1f} [{c["id"]}] {c["title"]}')
