"""Import the owner's Interior Design Master Bible (RAG .jsonl, 2026-11-27) into the interior knowledge base.

    python tools/import_master_bible.py [path/to/Interior_Design_Master_Bible_RAG.jsonl]

Writes engine/architect_engine/interior_kb/data/master_bible.json in the kb chunk format: one chunk per chapter
(specification + critical rules) and one per entry of the lookup tables (formulas, standards, dimensions, style fusion,
Vastu engine, costing). Values are the Bible's own; they are design guidance to verify, not code compliance.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'engine', 'architect_engine', 'interior_kb', 'data', 'master_bible.json')
SRC = os.path.join(os.path.expanduser('~'), 'Downloads', 'Interior_Design_Master_Bible_RAG.jsonl')
WEIGHT = 0.75  # broad reference: ranks below the owner's curated chunks on the same question
SOURCE = 'Owner reference: Interior Design Master Bible 2026 (NBC 2016 / SP 7 / IS based); verify against the code edition in force'

# first match wins: words in the chapter title -> kb topic
TOPICS = [('vastu', 'vastu'), ('lighting', 'lighting'), ('colou?r', 'colour'), ('ceiling', 'ceiling'), ('style', 'style'),
          ('panel', 'panelling'), ('kitchen', 'kitchen'), ('bathroom|wet-area|plumbing', 'bathroom'), ('stair', 'architecture'),
          ('accessib|anthropometr|ergonom', 'ergonomics'), ('millwork|furniture|joinery|closet', 'furniture'),
          ('fenestration|window|door', 'windows'), ('material|stone|flooring|adhesive|textile|rug', 'materials'),
          ('planning|zoning|typolog', 'planning'), ('drawing|cad|bim', 'drafting'), ('fire|bye-law|code|hvac|electrical|smart', 'architecture'),
          ('boq|costing|business|studio|site|snag|quality|sourcing|client', 'process')]
ROOMS = {'kitchen': 'kitchen', 'bathroom': 'bathroom', 'wet': 'bathroom', 'toilet': 'bathroom', 'bedroom': 'bedroom', 'closet': 'wardrobe',
         'wardrobe': 'wardrobe', 'living': 'living', 'dining': 'dining', 'study': 'study', 'pooja': 'prayer', 'mandir': 'prayer',
         'kids': 'kids', 'theater': 'theatre', 'theatre': 'theatre', 'balcon': 'balcony', 'terrace': 'balcony', 'utility': 'utility', 'foyer': 'hall'}


def topic_of(title):
    t = title.lower()
    return next((topic for pat, topic in TOPICS if re.search(pat, t)), 'interior')


def rooms_of(text):
    t = text.lower()
    found = sorted({room for w, room in ROOMS.items() if w in t})
    return found or ['all']


def tags_of(title):
    words = [w for w in re.split(r'[^a-z0-9]+', title.lower()) if len(w) > 3]
    return list(dict.fromkeys(words))[:12] + ['master bible']


def flat(v):
    if isinstance(v, dict):
        return '; '.join(f'{k.replace("_", " ")}: {flat(x)}' for k, x in v.items())
    if isinstance(v, list):
        return '; '.join(flat(x) for x in v)
    return str(v)


def build(path):
    rows = [json.loads(line) for line in open(path, encoding='utf-8') if line.strip()]
    chunks = []
    for r in rows:
        if r.get('type') == 'chapter':
            title = f'Ch {r["chapter_id"]}: {r["title"]}'
            text = r['specification'].strip() + ' Critical rules: ' + ' '.join(r['critical_rules'])
            chunks.append({'id': f'mb-ch{r["chapter_id"]:02d}', 'topic': topic_of(r['title']), 'rooms': rooms_of(r['title'] + ' ' + text),
                           'tags': tags_of(r['title']), 'title': title, 'region': 'IN', 'source': f'{SOURCE}, {r["volume"]}', 'text': text})
        elif r.get('type') != 'system_guide':
            for key, val in r['content'].items():  # one chunk per lookup-table entry: exact retrieval of a formula / dimension set
                name = key.replace('_', ' ')
                chunks.append({'id': f'mb-{r["chunk_id"].lower()}-{key}'.replace('_', '-'), 'topic': topic_of(name + ' ' + r['domain']),
                               'rooms': rooms_of(name), 'tags': tags_of(name) + [r['domain'].replace('_', ' ')],
                               'title': f'{r["chunk_id"].replace("_", " ").title()}: {name}', 'region': 'IN', 'source': SOURCE, 'text': flat(val)})
        else:  # the guide's hard constraints are rules too
            g = r['content']['ai_agent_usage_guide']
            chunks.append({'id': 'mb-hard-constraints', 'topic': 'architecture', 'rooms': ['all'],
                           'tags': ['hard constraints', 'structure', 'wc shaft', 'rccb', 'vastu tier', 'master bible'],
                           'title': 'Master Bible hard engineering constraints', 'region': 'IN', 'source': SOURCE,
                           'text': ' '.join(g['hard_engineering_constraints'])})
    # where the owner's own references differ, they govern (memory: hvac-reference-hul)
    for c in chunks:
        if c['id'] == 'mb-formulas-all-ac-tonnage-india':
            c['text'] += ' OWNER RULE GOVERNS: the HUL ducting sheet of the owner uses 1 TR per 100 sq ft (1 collar = 1.5 TR); use that, not 115.'
    out = []
    for c in chunks:  # the kb keeps chunks 60..1400 chars: long ones split at sentence ends, a too-short one is padded with its title
        c['weight'] = WEIGHT
        if len(c['text']) < 80:
            c['text'] = f'{c["title"]}: {c["text"]}'
        if len(c['text']) < 60:  # a bare number (e.g. the style count) says nothing on its own
            continue
        parts, cur = [], ''
        for sent in re.split(r'(?<=[.;])\s+', c['text']):
            if cur and len(cur) + len(sent) > 1200:
                parts.append(cur)
                cur = ''
            cur = (cur + ' ' + sent).strip()
        parts.append(cur)
        out += [c] if len(parts) == 1 else [{**c, 'id': f'{c["id"]}-{i + 1}', 'title': f'{c["title"]} ({i + 1}/{len(parts)})', 'text': t}
                                           for i, t in enumerate(parts)]
    return {'domain': 'master_bible', 'version': '2026-11-27', 'chunks': out}


if __name__ == '__main__':
    doc = build(sys.argv[1] if len(sys.argv) > 1 else SRC)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f'{len(doc["chunks"])} chunks -> {OUT}')
