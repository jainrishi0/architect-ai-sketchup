"""Design knowledge base: the structured rule base and the research notes, synced from the CAD/BIM generator.

The files in this folder are a copy kept in step with the central repository by `tools/sync_knowledge.py` there
(see MANIFEST.json for the source commit and file hashes). Nothing here is hand-edited.

API (all values come from the data, never from constants in code):
  rules()                 every rule, keyed by id
  rule(id) / value(id)    one rule / its value
  search(text, topic, region)   rules whose id, topic or statement contain every word
  for_room(room_type)     the rules that apply to an Architect AI room type
  answer(question)        best-matching rules with value, region and sources, plus matching note lines
  verify()                files match the manifest hashes (the copy is intact)

Planning guidance from secondary sources, not code compliance. Regions: IN Indian practice; INTL / INTL-US /
INTL-EU international; GUIDE general. Conflicting values are kept apart by region, never merged.
"""

import hashlib
import json
import os
import re
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "docs")

# Architect AI room types (design_spec.ROOM_TYPES) -> rule topics that apply to them
ROOM_TOPICS = {
    "bedroom": ("bedroom", "furniture", "electrical", "lighting", "ceiling", "space"),
    "living": ("living", "furniture", "electrical", "lighting", "ceiling", "space"),
    "dining": ("dining", "furniture", "lighting", "ceiling"),
    "kitchen": ("kitchen", "electrical", "plumbing", "ceiling", "space"),
    "bathroom": ("bathroom", "plumbing", "accessibility", "ceiling", "flooring"),
    "study": ("furniture", "electrical", "lighting"),
    "hall": ("circulation", "lighting", "ceiling"),
    "landing": ("circulation",),
    "wardrobe": ("furniture",),
    "theatre": ("living", "hvac", "electrical"),
    "utility": ("plumbing", "electrical"),
    "pantry": ("kitchen",),
    "garage": ("structure",),
}
STOP = {"the", "a", "an", "of", "for", "in", "to", "is", "what", "how", "much", "should", "be", "and", "rule", "min", "minimum"}


@lru_cache(maxsize=1)
def rules():
    out = {}
    for name in ("rules.json", "rules_cad_standards.json"):  # the second is generated from the CAD repo's data/standards.json
        path = os.path.join(HERE, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                out.update({r["id"]: r for r in json.load(f)["rules"]})
    return out


def rule(rid):
    return rules()[rid]


def value(rid):
    return rules()[rid]["value"]


def search(text="", topic=None, region=None):
    words = [w for w in re.findall(r"[a-z0-9.]+", text.lower()) if w not in STOP]
    out = []
    for r in rules().values():
        if topic and r["topic"] != topic or region and not r["region"].startswith(region):
            continue
        hay = f"{r['id']} {r['topic']} {r['statement']}".lower()
        if all(w in hay for w in words):
            out.append(r)
    return out


def for_room(room_type):
    topics = ROOM_TOPICS.get(room_type, ())
    return [r for r in rules().values() if r["topic"] in topics]


def _score(r, words):
    hay = f"{r['id']} {r['topic']} {r['statement']}".lower()
    return sum(w in hay for w in words) + 2 * sum(w in r["id"] for w in words)


def answer(question, limit=5):
    """Rules ranked by how many question words they contain, then note lines from the knowledge docs."""
    words = [w for w in re.findall(r"[a-z0-9]+", question.lower()) if w not in STOP and len(w) > 2]
    ranked = sorted(((s, r) for r in rules().values() if (s := _score(r, words))), key=lambda t: -t[0])[:limit]
    hits = [{"id": r["id"], "statement": r["statement"], "value": r["value"], "unit": r["unit"], "region": r["region"],
             "status": r["status"], "sources": r["sources"]} for _, r in ranked]
    notes = []
    if words and os.path.isdir(DOCS):
        for name in sorted(os.listdir(DOCS)):
            with open(os.path.join(DOCS, name), encoding="utf-8") as f:
                for line in f:
                    low = line.lower()
                    if sum(w in low for w in words) >= max(2, len(words) - 1):
                        notes.append({"file": name, "line": line.strip()[:400]})
                        if len(notes) >= limit:
                            break
            if len(notes) >= limit:
                break
    return {"question": question, "rules": hits, "notes": notes,
            "caveat": "planning guidance from secondary sources, not code compliance; regions kept apart"}


def verify():
    """Every file listed in MANIFEST.json exists here with the recorded sha256."""
    with open(os.path.join(HERE, "MANIFEST.json"), encoding="utf-8") as f:
        man = json.load(f)
    bad = []
    for rel, digest in man["files"].items():
        p = os.path.join(HERE, rel)
        if not os.path.isfile(p):
            bad.append(f"missing {rel}")
            continue
        with open(p, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != digest:
                bad.append(f"changed {rel}")
    return {"ok": not bad, "problems": bad, "source_commit": man.get("source_commit"), "files": len(man["files"]),
            "rules": len(rules())}
