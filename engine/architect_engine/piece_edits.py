"""AI4 by words, part 2: change a piece that already stands in a room ("make the bed 200 mm wider", "sofa thoda bada karo",
"make the wardrobe walnut and handle-less") without the language model: a deterministic reader of the owner's words.

    parse(text) -> {"edits": [{"piece", "adjust"}], "rest": "the clauses that are not piece edits"}
    resolve_scope(text, rooms, selected) -> ["room:G-R1", ...]   (named room, else a room type word, else the selected room)

`adjust` is design_spec's AI4 field "adjust": {piece: {delta_mm, set_mm, scale_pct: {axis: n}, params: {handle_style | material_*}}}
with axes width (the front span; a bed's mattress width), length (a bed's mattress length; for other pieces the same as width),
depth and height. ai4_furniture.adjust() regenerates the piece from its template with those changes and puts it back where it
stood (back against its wall, centred), or says why it cannot (no room, a door swing).

Hinglish and typos go through interior_kb.kb.normalize first ("palang thoda chauda karo" = "bed slightly wider").
"""
import re

from .furniture.finishes import FINISHES
from .interior_kb import kb

PIECE_WORDS = {  # phrase -> the piece (ai4_furniture.PIECES key); the longest phrase in a clause wins
    "bed": "bed", "double bed": "bed", "king bed": "bed", "queen bed": "bed", "cot": "bed", "bedside table": "bedside", "bedside": "bedside",
    "night stand": "bedside", "nightstand": "bedside", "wardrobe": "wardrobe", "closet": "wardrobe", "sofa": "sofa", "couch": "sofa", "settee": "sofa",
    "armchair": "armchair", "arm chair": "armchair", "desk": "desk", "study table": "desk", "study desk": "desk", "writing table": "desk", "work table": "desk",
    "tv unit": "tv unit", "tv cabinet": "tv unit", "tv stand": "tv unit", "media unit": "tv unit", "dressing table": "dressing table", "dresser": "dressing table",
    "console": "console", "console table": "console", "shoe rack": "shoe rack", "shoe cabinet": "shoe rack", "bookcase": "bookcase", "bookshelf": "bookcase",
    "book shelf": "bookcase", "side table": "side table", "coffee table": "coffee table", "centre table": "coffee table", "center table": "coffee table",
    "dining table": "dining table",
}
JOINERY = ("wardrobe", "tv unit", "bedside", "bookcase", "dressing table", "shoe rack")
TABLES = ("desk", "coffee table", "dining table", "side table", "console")
UNITS = {"mm": 1.0, "millimetre": 1.0, "cm": 10.0, "m": 1000.0, "metre": 1000.0, "in": 25.4, "inch": 25.4, "inches": 25.4, "ft": 304.8, "feet": 304.8, "foot": 304.8}
SIGN = {"wider": ("width", 1), "broader": ("width", 1), "narrower": ("width", -1), "slimmer": ("width", -1), "longer": ("length", 1), "shorter": ("length", -1),
        "deeper": ("depth", 1), "taller": ("height", 1), "higher": ("height", 1), "lower": ("height", -1), "thinner": ("depth", -1)}
BIGGER = {"bigger": 1, "larger": 1, "smaller": -1}
BED_SIZES = {"single": (900, 2000), "double": (1370, 2000), "queen": (1520, 2000), "king": (1830, 2000)}
WOODS = {"walnut": "walnut", "oak": "oak", "teak": "teak", "rosewood": "rosewood"}
SHUTTER = {**WOODS, "white": "laminate_white", "grey": "laminate_grey", "gray": "laminate_grey", "charcoal": "charcoal_paint", "black": "charcoal_paint",
           "navy": "navy_paint", "sage": "sage_paint", "cream": "cream_paint", "beige": "cream_paint", "terracotta": "terracotta_paint"}
FABRIC = {"grey": "fabric_grey", "gray": "fabric_grey", "beige": "fabric_beige", "green": "fabric_green", "charcoal": "fabric_charcoal", "boucle": "fabric_boucle",
          "leather": "leather_tan", "tan": "leather_tan", "brown": "leather_tan"}
FABRIC_WORD = re.compile(r"\b(fabric|velvet|leather|boucle|upholster\w*|cloth|linen|headboard)\b")
HANDLE_NONE = re.compile(r"\b(handle[- ]?less|no handles?|without (?:any )?handles?|push[- ]to[- ]open|j[- ]?pull|gola)\b")
HANDLE = re.compile(r"\b(bar|knob|profile) handles?\b")
NUM = r"(\d+(?:\.\d+)?)"
UNIT = r"(mm|millimet\w*|cm|metres?|meters?|m|inch(?:es)?|in|ft|feet|foot)"
COMPARATIVE = "|".join(list(SIGN) + list(BIGGER))
DELTA = re.compile(NUM + r"\s*" + UNIT + r"?\s*(?:more\s+|extra\s+)?(" + "|".join(SIGN) + r")\b")
PCT = re.compile(NUM + r"\s*(?:%|percent|per cent)\s*(?:more\s+)?(" + COMPARATIVE + r")\b")
ABSOLUTE = re.compile(NUM + r"\s*" + UNIT + r"?\s*(wide|long|deep|high|tall)\b")
ABSOLUTE2 = re.compile(r"\b(width|length|depth|height)\s*(?:of|to|=|:)?\s*" + NUM + r"\s*" + UNIT + r"?")
RELATIVE = re.compile(r"\b(?:(slightly|a bit|a little|little|bit|much|a lot|lot|very|way)\s+)?(" + COMPARATIVE + r")\b")
AXES_ALL = {"width": ("width",), "length": ("length",), "depth": ("depth",), "height": ("height",)}


def _mm(num, unit):
    u = (unit or "mm").lower()
    key = "metre" if u.startswith(("meter", "metre")) else "millimetre" if u.startswith("millimet") else u
    return float(num) * UNITS.get(key, 1.0)


def _piece(clause):
    best = None
    for phrase, piece in PIECE_WORDS.items():
        if re.search(r"\b" + re.escape(phrase) + r"s?\b", clause) and (best is None or len(phrase) > len(best[0])):
            best = (phrase, piece)
    return best[1] if best else None


def _size(a, clause, piece):
    m = DELTA.search(clause)
    if m:
        axis, sign = SIGN[m.group(3)]
        a.setdefault("delta_mm", {})[axis] = a.get("delta_mm", {}).get(axis, 0) + round(sign * _mm(m.group(1), m.group(2)))
        return True
    m = PCT.search(clause)
    if m:
        w = m.group(2)
        axes, sign = (("width", "length", "depth"), BIGGER[w]) if w in BIGGER else ((AXES_ALL[SIGN[w][0]], SIGN[w][1]))
        for ax in axes:
            a.setdefault("scale_pct", {})[ax] = round(sign * float(m.group(1)), 1)
        return True
    m = ABSOLUTE.search(clause)
    if m:
        axis = {"wide": "width", "long": "length", "deep": "depth", "high": "height", "tall": "height"}[m.group(3)]
        a.setdefault("set_mm", {})[axis] = round(_mm(m.group(1), m.group(2)))
        return True
    m = ABSOLUTE2.search(clause)
    if m:
        a.setdefault("set_mm", {})[m.group(1)] = round(_mm(m.group(2), m.group(3)))
        return True
    m = RELATIVE.search(clause)
    if m:
        amount = {"slightly": 10, "a bit": 10, "a little": 10, "little": 10, "bit": 10, "much": 30, "a lot": 30, "lot": 30, "very": 30, "way": 30}.get(m.group(1), 15)
        w = m.group(2)
        if w in BIGGER:
            axes, sign = ("width", "length", "depth"), BIGGER[w]
        else:
            axes, sign = AXES_ALL[SIGN[w][0]], SIGN[w][1]
        for ax in axes:
            a.setdefault("scale_pct", {})[ax] = sign * amount
        return True
    if piece == "bed":
        m = re.search(r"\b(single|double|queen|king)(?: size| sized)?\b", clause)
        if m:
            w, ln = BED_SIZES[m.group(1)]
            a.setdefault("set_mm", {}).update({"width": w, "length": ln})
            return True
    return False


def _look(a, clause, piece):
    """finish and handle words -> generator parameters of that piece."""
    hit = False
    if HANDLE_NONE.search(clause):
        a.setdefault("params", {})["handle_style"] = "none"
        hit = True
    else:
        m = HANDLE.search(clause)
        if m:
            a.setdefault("params", {})["handle_style"] = m.group(1)
            hit = True
    words = set(re.findall(r"[a-z]+", clause))
    fabric = bool(FABRIC_WORD.search(clause))
    prm = a.setdefault("params", {})
    if piece in ("sofa", "armchair"):
        for w in words:
            if w in FABRIC:
                prm["material_fabric"], hit = FABRIC[w], True
            elif w in WOODS and not fabric:
                prm["material_legs"], hit = WOODS[w], True
    elif piece == "bed":
        for w in words:
            if fabric and w in FABRIC:
                prm["material_headboard"], hit = FABRIC[w], True
            elif w in WOODS:
                prm["material_frame"], prm["material_legs"], hit = WOODS[w], WOODS[w], True
    elif piece in TABLES:
        for w in words & set(WOODS):
            prm["material_top"], prm["material_legs"], hit = WOODS[w], WOODS[w], True
    elif piece in JOINERY:
        for w in words & set(SHUTTER):
            prm["material_shutter"], hit = SHUTTER[w], True
        if re.search(r"\b(brass|gold)\b", clause):
            prm["material_hardware"], hit = "brass", True
        elif re.search(r"\bchrome\b", clause):
            prm["material_hardware"], hit = "chrome", True
    if not prm:
        a.pop("params", None)
    return hit


def _clauses(norm):
    return [c.strip() for c in re.split(r"[;,]|\.(?!\d)|\band\b|\bthen\b|\balso\b", norm) if c.strip()]


def parse(text):
    """{"edits": [{piece, adjust}], "rest": text of the clauses that are not piece edits}. A clause with no piece word
    continues the last piece named ("the wardrobe walnut and handle-less")."""
    norm = " " + kb.normalize(text).replace("handle-less", "handleless") + " "
    norm = norm.replace("handleless", "handle-less")
    merged, order, rest, last = {}, [], [], None
    for clause in _clauses(norm):
        piece = _piece(clause)
        use = piece or last
        a = {}
        library_or_new = re.search(r"\b(use|my|add|replace|swap|remove|new|another|put)\b", clause)  # adding / swapping is not changing what stands there
        did = bool(use) and not library_or_new and (_size(a, clause, use) | _look(a, clause, use))
        if did and use:
            last = use
            cur = merged.setdefault(use, {})
            for k, v in a.items():
                cur.setdefault(k, {}).update(v)
            if use not in order:
                order.append(use)
        else:
            rest.append(clause)
            last = piece or last
    return {"edits": [{"piece": p, "adjust": merged[p]} for p in order if merged[p]], "rest": " and ".join(rest)}


def resolve_scope(text, rooms, selected=None):
    """Rooms the request is about: a room named in it (name or id), else the rooms of a room type it names, else the selected room."""
    low = " " + kb.normalize(text) + " "
    named = [f"room:{r['id']}" for r in rooms if r.get("name") and re.search(r"\b" + re.escape(str(r["name"]).lower()) + r"\b", low)]
    if named:
        return named
    ids = [f"room:{r['id']}" for r in rooms if re.search(r"\b" + re.escape(r["id"].lower()) + r"\b", low)]
    if ids:
        return ids
    kinds = {"bedroom": "bedroom", "living": "living", "dining": "dining", "study": "study", "kitchen": "kitchen", "bathroom": "bathroom", "hall": "hall"}
    for word, kind in kinds.items():
        if re.search(r"\b" + word + r"s?\b", low) and any(r["type"] == kind for r in rooms):
            return [f"type:{kind}"]
    return [f"room:{selected}"] if selected and any(r["id"] == selected for r in rooms) else []


def check_finishes():
    """Every finish id used above exists in the engine's finish library (a test calls this)."""
    used = set(WOODS.values()) | set(SHUTTER.values()) | set(FABRIC.values()) | {"brass", "chrome"}
    return sorted(u for u in used if u not in FINISHES)
