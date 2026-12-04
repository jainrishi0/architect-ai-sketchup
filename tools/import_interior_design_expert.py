"""Import the CAD repo's advisory note INTERIOR_DESIGN_EXPERT.md (the MIT `interior-design-expert` skill, IES / Munsell /
anthropometrics / style DNA) into the interior knowledge base.

    python tools/import_interior_design_expert.py [path/to/INTERIOR_DESIGN_EXPERT.md]
    (default: the synced copy in engine/architect_engine/knowledge/docs, else ~/Documents/Codex/architectural-cad-bim-automation)

Writes engine/architect_engine/interior_kb/data/interior_design_expert.json: one chunk per leaf section of the note.
International advisory reference, weight 0.6 (0.5 for the style guide), below the owner's curated chunks (1.0) and the
Master Bible (0.75). On a question both cover, the curated chunk ranks first. A word that only this reference uses
(e.g. "tunable white", "circadian") can still put it first, so the note carries [owner value governs] flags where its
numbers differ. Values are the note's own; nothing is invented. VERSION is the skill commit the note was built from.
"""
import json
import os
import re
import sys

from import_master_bible import rooms_of, topic_of  # same topic and room vocabulary as the Master Bible import

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'engine', 'architect_engine', 'interior_kb', 'data', 'interior_design_expert.json')
SYNCED = os.path.join(ROOT, 'engine', 'architect_engine', 'knowledge', 'docs', 'INTERIOR_DESIGN_EXPERT.md')  # after import_cad_automation
CAD_REPO = os.path.join(os.path.expanduser('~'), 'Documents', 'Codex', 'architectural-cad-bim-automation', 'docs', 'knowledge',
                        'INTERIOR_DESIGN_EXPERT.md')
SRC = SYNCED if os.path.isfile(SYNCED) else CAD_REPO
WEIGHT = 0.6
STYLE_WEIGHT = 0.5  # its rich style write-ups otherwise outrank the curated st-* chunks (e.g. "industrial style cafe")
VERSION = 'f3688811a5be'
LIGHTING = re.compile(r'light|circadian|colou?r temperature|cct', re.I)
SOURCE = ('Reference: interior-design-expert skill (curiositech/some_claude_skills, MIT, (c) 2025 Erich Owens), '
          'US IES / ADA based; advisory, verify against NBC and the owner\'s values')


def clean(lines):
    """Note lines -> one plain-text string: code fences and tree glyphs dropped, one item per '; '."""
    out = []
    for ln in lines:
        ln = re.sub(r'[├└│─]+', ' ', ln).replace('**', '').strip()
        if ln and not ln.startswith('```'):
            out.append(ln)
    return '; '.join(out)


def sections(text):
    """(heading path, body lines) for every leaf section below the note's '## ' parts."""
    path, body, found, fence = {}, [], [], False
    for ln in text.splitlines():
        fence ^= ln.startswith('```')
        m = None if fence else re.match(r'^(#{2,4}) (.+)', ln)
        if m:
            if body and len(path) > 0:
                found.append((dict(path), body))
            level = len(m.group(1))
            path = {k: v for k, v in path.items() if k < level}
            path[level] = re.sub(r'^\d+\.\s*', '', m.group(2)).strip()
            body = []
        elif path:
            body.append(ln)
    if body:
        found.append((dict(path), body))
    return found


def build(path):
    chunks = []
    for heads, body in sections(open(path, encoding='utf-8').read()):
        if heads.get(2, '').startswith('Licence'):  # the MIT notice travels as the file's 'licence' field instead
            continue
        text = clean(body)
        if len(text) < 60:  # a heading with no content of its own (e.g. "Style DNA Breakdown")
            continue
        title = ' - '.join(heads[k] for k in sorted(heads) if k > 2) or heads[2]  # leaf headings only: titles weigh 3x
        slug = re.sub(r'[^a-z0-9]+', '-', ' '.join(heads[k] for k in sorted(heads) if k > 2).lower() or title.lower()).strip('-')
        base = {'id': f'ide-{slug}'[:80], 'topic': topic_of(title), 'rooms': rooms_of(title + ' ' + text),
                'tags': list(dict.fromkeys(w for w in re.split(r'[^a-z0-9]+', title.lower()) if len(w) > 3))[:12] + ['interior design expert'],
                'title': title, 'region': 'INTL', 'source': SOURCE}
        if LIGHTING.search(title):
            base['topic'] = 'lighting'
        if heads.get(2, '').startswith('Style'):
            base['topic'] = 'style'
        base['weight'] = STYLE_WEIGHT if base['topic'] == 'style' else WEIGHT
        parts = split(text)
        chunks += [{**base, 'text': parts[0]}] if len(parts) == 1 else [
            {**base, 'id': f'{base["id"]}-{i + 1}', 'title': f'{title} ({i + 1}/{len(parts)})', 'text': t} for i, t in enumerate(parts)]
    ids = [c['id'] for c in chunks]
    assert len(ids) == len(set(ids)), 'duplicate chunk ids'
    assert all(60 < len(c['text']) < 1400 for c in chunks), 'chunk outside the kb size range'
    lic = re.search(r'## Licence of the source text\s+```\r?\n(.+?)\r?\n```', open(path, encoding='utf-8').read(), re.S)
    if not lic or 'Permission is hereby granted' not in lic.group(1):
        raise ValueError('the note lost its MIT notice: the chunks may not be shipped without it')
    return {'domain': 'interior_design_expert', 'version': VERSION, 'licence': lic.group(1), 'chunks': chunks}


def split(text, size=1200, limit=1400):
    """Text -> parts under `limit` chars, cut between '; ' items near `size`; a short tail joins the part before it when
    that still fits; a single item longer than `limit` is cut at a space."""
    items = []
    for item in text.split('; '):
        while len(item) >= limit:
            cut = item.rfind(' ', 0, size) if ' ' in item[:size] else size
            items.append(item[:cut])
            item = item[cut:].strip()
        items.append(item)
    parts, cur = [], ''
    for item in items:
        if cur and len(cur) + len(item) + 2 > size:
            parts.append(cur)
            cur = ''
        cur = f'{cur}; {item}' if cur else item
    parts.append(cur)
    if len(parts) > 1 and len(parts[-1]) < 300 and len(parts[-2]) + len(parts[-1]) + 2 < limit:
        parts[-2:] = [f'{parts[-2]}; {parts[-1]}']
    return parts


if __name__ == '__main__':
    doc = build(sys.argv[1] if len(sys.argv) > 1 else SRC)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(f'{len(doc["chunks"])} chunks -> {OUT}')
