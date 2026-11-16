"""Add (or remove) pieces "by words" without the language model: "add a sofa to the living room", "put a couch and a plant in the
drawing room", "add a study table", "I want a carpet in the bedroom". The same words always give the same plan.

    canon(text)                       -> the text with every synonym replaced by the piece's own name ("study table" -> "desk")
    named(text)                       -> [piece, ...] in the order the words name them (design_spec.ADDABLE / REMOVABLE)
    rule_add(text, rooms, selected)   -> an intent for design_plan.make_plan, or None when the words are not a plain "add ..." request
                                         (anything else in them goes to the language model as before)

A request is read here only when every word is an add verb, a piece, a room, a place word ("near the window") or filler. A word
that is not (a material, 'my model', 'instead', a size change) sends the whole request to the model: nothing is guessed.
"""
import re

from . import design_spec as DS
from .interior_kb import kb

# synonym -> the piece's own name (design_spec.ADDABLE / REMOVABLE); the first pattern that matches rewrites its words
_SYN = [(re.compile(p), n) for p, n in [
    (r"\b(?:study|reading|writing|work|office|computer|laptop|home office|working)[ -](?:table|desk)s?\b|\bwork ?stations?\b", "desk"),
    (r"\b(?:reading|accent|lounge|easy|club|wing|relaxing|comfy|comfortable|occasional|single|swivel)[ -]chairs?\b|\brecliners?\b|\b(?:single|one|1)[ -]?seater(?: sofa)?s?\b", "armchair"),
    (r"\b(?:area |floor |wool |woollen |persian |shaggy |fluffy )?(?:carpets?|dhurries|dhurrie|durries|durrie|rugs?)\b", "rug"),
    (r"\b(?:indoor |potted |house |green |flower |floor |corner )?(?:houseplants?|planters?|greenery|flower ?pots?|plants?)\b", "plant"),
    (r"\bbook ?shel(?:f|ves)\b|\bbook ?racks?\b|\bshelving(?: unit)?\b|\b(?:open |display |wall )?shel(?:f|ves)\b|\blibrary unit\b", "bookcase"),
    (r"\b(?:tv|television) (?:stands?|units?|cabinets?|consoles?|tables?|wall units?)\b|\bmedia (?:units?|consoles?)\b|\bentertainment units?\b", "tv unit"),
    (r"\b(?:centre|center|tea|cocktail) tables?\b|\bteapoy\b", "coffee table"),
    (r"\b(?:end|accent|corner|lamp|night) tables?\b", "side table"),
    (r"\bconsole tables?\b|\bentry ?way tables?\b|\bhall tables?\b|\bsideboards?\b|\bbuffet\b", "console"),
    (r"\bdining (?:set|room table)s?\b|\bdinner tables?\b|\beating tables?\b", "dining table"),
    (r"\bcouch(?:es)?\b|\bsettees?\b|\blove ?seats?\b|\bsofa sets?\b|\bsectionals?\b|\b(?:two|three|four|2|3|4)[ -]?seater(?: sofa)?s?\b|\bchesterfields?\b", "sofa"),
    (r"\bclosets?\b|\balmirahs?\b|\balmiras?\b|\bcupboards?\b|\barmoires?\b", "wardrobe"),
    (r"\bshoe (?:cabinets?|stands?|shel(?:f|ves)|storage|racks?)\b", "shoe rack"),
    (r"\bvanit(?:y|ies)\b|\bmake ?up tables?\b|\bdressers?\b", "dressing table"),
    (r"\bnight ?stands?\b|\bnight tables?\b|\bbed ?side tables?\b|\bbedside cabinets?\b", "bedside"),
    (r"\bcots?\b|\b(?:double|king|queen|single) beds?\b", "bed"),
    (r"\bpaintings?\b|\bartworks?\b|\bwall art\b|\bpictures?\b|\bphoto frames?\b|\bframes?\b|\bposters?\b", "art"),
]]
_PIECES = sorted(set(DS.REMOVABLE + DS.ADDABLE), key=len, reverse=True)
LOC = re.compile(r"\b(?:near|next to|beside|besides|by|under|below|above|over|behind|opposite|facing|against|along|close to|around|beneath|in front of|across)\b")

# room words -> the room type they mean (a room's own name is matched first, so "master bedroom" is one room)
ROOM_WORDS = {"living": "living", "drawing": "living", "lounge": "living", "sitting": "living", "family": "living", "dining": "dining",
              "kitchen": "kitchen", "bedroom": "bedroom", "bedrooms": "bedroom", "guest": "bedroom", "kids": "bedroom", "children": "bedroom",
              "nursery": "bedroom", "study": "study", "office": "study", "library": "study", "hall": "hall", "foyer": "hall",
              "entrance": "hall", "bathroom": "bathroom", "toilet": "bathroom", "washroom": "bathroom", "theatre": "theatre",
              "theater": "theatre", "cinema": "theatre", "balcony": "room"}
ADD_VERBS = {"add", "put", "place", "keep", "install", "get", "bring", "include", "insert", "fit", "have", "want", "need", "give", "build",
             "position", "create", "setup", "set", "lagao"}
BLOCK = {"remove", "delete", "replace", "swap", "change", "move", "shift", "bigger", "larger", "smaller", "wider", "narrower", "taller",
         "shorter", "longer", "slightly", "colour", "color", "paint", "painted", "finish", "material", "instead", "without", "except", "no",
         "not", "dont", "don", "my", "mine", "use", "model", "library", "style", "theme", "design", "luxury", "luxurious", "make"}
FILLER = {"a", "an", "the", "some", "one", "another", "extra", "second", "new", "more", "please", "kindly", "can", "could", "would", "will",
          "you", "i", "we", "want", "need", "like", "to", "in", "into", "inside", "at", "on", "for", "of", "it", "that", "this", "there", "here",
          "room", "rooms", "area", "space", "just", "also", "now", "ok", "okay", "hey", "hi", "lets", "let", "us", "me", "up", "and", "plus",
          "small", "big", "large", "little", "nice", "cosy", "cozy", "modern", "classic", "simple", "comfortable", "comfy", "beautiful",
          "grey", "gray", "beige", "brown", "white", "black", "green", "blue", "red", "yellow", "cream", "wooden", "wood", "leather",
          "fabric", "velvet", "glass", "marble", "metal", "cane", "rattan", "two", "three", "2", "3", "ek", "mein", "me", "mai"}
PLACE = {"near", "next", "beside", "besides", "by", "under", "below", "above", "over", "behind", "opposite", "facing", "against", "along",
         "close", "around", "beneath", "front", "across", "corner", "window", "windows", "door", "wall", "walls", "side", "bed", "tv",
         "sofa", "table", "balcony"}


def canon(low):
    """`low` with every synonym of a piece rewritten as the piece's own name."""
    for pat, name in _SYN:
        low = pat.sub(name, low)
    return low


def named(low):
    """Pieces the (canon) text names, in the order named; 'table' inside 'dining table' and 'chair' inside 'armchair' are one piece."""
    hits = [(m.start(), p) for p in _PIECES for m in [re.search(rf"\b{re.escape(p)}s?\b", low)] if m]
    hits = [h for h in hits if not any(h[1] != o[1] and h[1] in o[1] and o[0] <= h[0] <= o[0] + len(o[1]) for o in hits)]
    seen, out = set(), []
    for _, p in sorted(hits):
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def rooms_named(low, rooms, selected=None):
    """(scope, rest of the text): the rooms the words name (a room's own name or id, else the room types), else the selected room."""
    scope = []
    for r in rooms:
        nm = str(r.get("name") or "").lower()
        if nm and re.search(r"\b" + re.escape(nm) + r"s?\b", low):
            scope.append(f"room:{r['id']}")
            low = re.sub(r"\b" + re.escape(nm) + r"s?\b", " ", low)
    for r in rooms:
        if re.search(r"\b" + re.escape(r["id"].lower()) + r"\b", low):
            scope.append(f"room:{r['id']}")
            low = re.sub(r"\b" + re.escape(r["id"].lower()) + r"\b", " ", low)
    beds = [r for r in rooms if r.get("type") == "bedroom"]  # unnamed bedrooms: the planner draws the master first, then 2, 3 ...
    m = re.search(r"\b(?:master bedroom|master bed room|master|bedroom (\d))\b", low)
    if m and beds and not scope:
        k = int(m.group(1)) - 1 if m.group(1) else 0
        if 0 <= k < len(beds):
            scope.append(f"room:{beds[k]['id']}")
            low = low.replace(m.group(0), " ")
    for w, kind in ROOM_WORDS.items():
        if re.search(rf"\b{w}\b", low) and any(r.get("type") == kind for r in rooms) and f"type:{kind}" not in scope:
            scope.append(f"type:{kind}")
            low = re.sub(rf"\b{w}\b", " ", low)
    if not scope and selected and any(r["id"] == selected for r in rooms):
        scope = [f"room:{selected}"]
    return scope, low


def rule_add(text, rooms, selected=None):
    """(intent, notes): an intent {expressible, scope, asks: [{area, phrase, action: add}], ...} for a plain request to add pieces, else None."""
    if not isinstance(text, str) or not text.strip():
        return None
    low = " " + re.sub(r"[^a-z0-9 ]+", " ", canon(kb.normalize(text).lower().replace("'", " "))) + " "
    toks = low.split()
    block = BLOCK - {"make"} if {"add", "lagao"} & set(toks) else BLOCK  # 'make' is the Hinglish 'karo' once kb.normalize has read it
    if not any(t in ADD_VERBS for t in toks) or any(t in block for t in toks):
        return None
    where = LOC.search(low)
    pieces = named(low[:where.start()] if where else low)  # 'a coffee table next to the sofa': the sofa is where, not a second piece
    if not pieces:
        return None
    scope, rest = rooms_named(low, rooms, selected)
    if not scope:
        return None
    rest = re.sub(r"\b(?:" + "|".join(re.escape(p) for p in _PIECES) + r")s?\b", " ", rest)  # every piece named, here or as a place
    if [t for t in rest.split() if t not in ADD_VERBS | FILLER | PLACE | {"make"}]:
        return None
    if any(p not in DS.ADDABLE for p in pieces):
        return None
    asks = [{"area": "decor" if p in DS.DECOR_ADD else "furniture", "phrase": p, "action": "add"} for p in pieces]
    notes = ["read by rule: add " + " and ".join(pieces)]
    if where:
        notes.append(f"'{low[where.start():].strip()}': it stands where it fits (clear of doors, windows and furniture), not where the words say")
    return {"expressible": True, "scope": scope, "style": None, "concept": None, "mood": [], "variation": "none", "asks": asks,
            "avoid": [], "unclear": []}, notes
