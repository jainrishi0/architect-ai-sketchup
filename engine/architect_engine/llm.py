"""AI4: the local language model (Ollama on this computer) for what fixed phrasing cannot read.

    status()                          -> is Ollama running, which models are installed, which one AI4 uses
    interpret(clauses, design, rooms, history) -> design-specification edits for instruction clauses the rule parser
                                      left over, reading follow-ups ("make it darker") against the conversation so far
    extract_brief(text)               -> a structured brief (BHK, rooms, style, must-haves) from a client's words

Trust boundary. The model never edits anything itself. It must answer in a JSON schema whose values are enums of
what the engine knows (finish ids, room types, room ids, styles, concepts); every edit is then applied one by one and
the whole design is validated by design_spec, exactly as a form edit would be. An edit that is malformed, names
something unknown or fails validation is rejected and listed with the reason, never guessed or repaired.

Privacy. Only Ollama on the loopback address is ever called (ARCHITECT_AI_OLLAMA may move the port, never the host),
so a client brief never leaves the computer. No model is downloaded here: `status` reports what is installed.
"""

import copy
import json
import os
import re
import urllib.parse
import urllib.request

from . import concepts as C
from . import design_spec as DS
from .furniture.finishes import FINISHES
from .furniture.styles import STYLES

PREFERRED = ("qwen3:14b", "qwen3:8b")  # the AI4 roadmap's models; the larger one when installed
TIMEOUT_S = 180
HISTORY_TURNS = 4  # earlier turns shown to the model (a short prompt keeps a local 14B model fast and on topic)
CEILINGS = {"flat": {"type": "flat"}, "false": {"type": "false", "drop_mm": 120}, "cove": {"type": "cove", "width_mm": 420, "drop_mm": 220}}


def _base():
    url = os.environ.get("ARCHITECT_AI_OLLAMA", "http://127.0.0.1:11434")
    host = urllib.parse.urlparse(url).hostname
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("ARCHITECT_AI_OLLAMA must point at this computer (127.0.0.1): briefs never leave it")
    return url.rstrip("/")


def _post(path, body, timeout=TIMEOUT_S):
    """One HTTP call to Ollama. Tests replace this function with recorded responses."""
    req = urllib.request.Request(_base() + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def status():
    """{available, version, models, model}: `model` is the one AI4 will use (None when no preferred model is installed)."""
    try:
        version = _post("/api/version", None, timeout=3).get("version")
        models = [m["name"] for m in _post("/api/tags", None, timeout=5).get("models", [])]
    except (OSError, ValueError) as e:
        return {"available": False, "version": None, "models": [], "model": None, "error": str(e)}
    model = next((m for m in PREFERRED if m in models), None)
    return {"available": True, "version": version, "models": models, "model": model,
            "note": None if model else f"install one of {', '.join(PREFERRED)} (ollama pull qwen3:8b) to use AI4"}


def _chat(system, user, schema, model=None):
    """The model's JSON answer to one request, constrained to `schema` (Ollama structured outputs), deterministic."""
    model = model or status().get("model")
    if not model:
        raise RuntimeError("no local model: start Ollama and install qwen3:8b or qwen3:14b")
    r = _post("/api/chat", {"model": model, "stream": False, "think": False, "format": schema,
                            "options": {"temperature": 0, "seed": 7},
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
    text = (r.get("message") or {}).get("content", "")
    try:
        return json.loads(text), model
    except json.JSONDecodeError as e:
        raise ValueError(f"the model did not answer in JSON: {text[:200]!r}") from e


def _pools():
    # fabric floors are rugs and carpet only (the model chose upholstery boucle for a "cosy" floor)
    floors = sorted(f for f, m in FINISHES.items() if m["category"] in ("Wood", "Stone", "Tile", "Concrete")
                    or (m["category"] == "Fabric" and ("rug" in f or "carpet" in f)))
    walls = sorted(f for f, m in FINISHES.items() if m["category"] in ("Paint", "Plaster", "Wallpaper", "Masonry", "Stone", "Wood", "Fabric"))
    return floors, walls


def _named(ids):
    """Finish ids with what they are ("parquet_dark = Dark Parquet, Wood, rgb 96 64 44"): the model judges a mood
    ("warm", "calm") from names and colours, not from bare ids."""
    return "; ".join(f"{f} = {FINISHES[f]['name'][3:].strip() or f}, {FINISHES[f]['category']}, rgb {' '.join(str(c) for c in FINISHES[f]['color'][:3])}"
                     for f in ids)


def _edit_schema(rooms):
    # one answer per clause, deciding first whether the fields can express it at all (a model that must give an edit
    # invents one: "move the sofa" became a furniture style)
    return {"type": "object", "required": ["clauses"], "properties": {"clauses": {"type": "array", "items": {
        "type": "object", "required": ["clause", "expressible", "edits"], "properties": {
            "clause": {"type": "string"}, "expressible": {"type": "boolean"},
            "edits": {"type": "array", "items": _edit_item(rooms)}}}}}}


def _edit_item(rooms):
    floors, walls = _pools()
    targets = ["house"] + [f"type:{t}" for t in DS.ROOM_TYPES] + [f"room:{r['id']}" for r in rooms]
    return {"type": "object", "required": ["target", "field", "value"], "properties": {
            "target": {"type": "string", "enum": targets},
            "field": {"type": "string", "enum": ["concept", "floor", "walls", "ceiling", "skirting", "style", "panels"]},
            "value": {"type": "string", "enum": sorted(set(floors) | set(walls) | set(CEILINGS) | set(STYLES) | set(C.CONCEPTS)
                                                       | set(DS.PANELS) | {"on", "off", "none"})}}}


def _value(field, v):
    """The design value for one edit, or a ValueError naming what is wrong."""
    floors, walls = _pools()
    if field == "floor" and v in floors:
        return v
    if field == "walls" and v in walls:
        return v
    if field == "ceiling" and v in CEILINGS:
        return copy.deepcopy(CEILINGS[v])
    if field == "skirting" and v in ("on", "off"):
        return v == "on"
    if field == "style" and v in STYLES:
        return v
    if field == "panels" and (v in DS.PANELS or v == "none"):
        return None if v == "none" else v
    raise ValueError(f"{v!r} is not a {field}")


HOUSE_WORDS = {"house", "home", "whole", "everywhere", "everything", "all", "apartment", "flat", "villa"}
FIELD_WORDS = {"floor": {"floor", "flooring"}, "walls": {"wall", "paint", "wallpaper", "panelling", "paneling", "cladding"},
               "ceiling": {"ceiling", "cove", "false", "recessed"}, "skirting": {"skirting", "skirt", "baseboard"},
               "style": {"furniture", "style", "sofa", "chair", "bed", "table"}, "panels": {"panel", "panelling", "paneling", "moulding", "molding"}}


def _out_of_scope(clause, target, field, rooms, previous=()):
    """Why an edit reaches beyond its clause (None when it does not). The model may only touch the rooms the clause
    names (or, for "it" / "there", the previous turn's rooms) and the fields it asks about; a clause naming no field
    (a mood, a material) may set floor and walls only."""
    from .instructions import _targets, _words
    words = set(_words(clause))
    named = _targets(clause, rooms, previous)
    if field == "concept" or target == "house":
        return None if words & HOUSE_WORDS and not named else "a whole-house change needs a whole-house instruction"
    if named and tuple(target.split(":", 1)) not in {(k, v) for k, v in named}:
        return f"the instruction names {', '.join(v for _, v in named)}, not {target}"
    asked = {f for f, ws in FIELD_WORDS.items() if words & ws}
    if field not in (asked or {"floor", "walls"}):
        return f"the instruction does not ask about the {field}"
    return None


def interpret(clauses, design=None, rooms=(), model=None, history=(), previous=()):
    """Edits for the clauses the rule parser did not understand. Returns {design, applied, rejected, edits, model}.
    `history`: earlier turns (instructions._history), shown to the model so a follow-up can refer back; `previous`:
    the last turn's targets, the only rooms "it" / "there" may mean."""
    clauses = [c for c in clauses if isinstance(c, str) and c.strip()][:20]
    d = DS.complete(design)
    if not clauses:
        return {"design": d, "applied": [], "rejected": [], "edits": [], "model": None}
    floors, walls = _pools()
    room_lines = "\n".join(f"- room:{r['id']} = {r.get('name') or r['type']} ({r['type']})" for r in rooms) or "- (no rooms named)"
    system = (
        "You turn an interior designer's instructions into edits of a design specification. Answer only with JSON.\n"
        "Each edit: target (house, type:<room type>, or room:<id>), field, value.\n"
        "- concept (target house): one of " + ", ".join(C.CONCEPTS) + "\n"
        "- floor: a finish id from " + _named(floors) + "\n"
        "- walls: a finish id from " + _named(walls) + "\n"
        "- ceiling: flat, false (dropped, recessed) or cove (hidden light trough)\n"
        "- skirting: on or off\n- style (furniture style): " + ", ".join(STYLES) + "\n"
        "- panels (wall panelling): " + ", ".join(DS.PANELS) + " or none\n"
        "Answer every instruction clause once. First decide `expressible`: true only if the clause asks for a finish, "
        "ceiling, skirting, furniture style, panelling or concept change. Moving or adding furniture, walls, doors, "
        "sizes, prices or anything else is NOT expressible: then edits must be empty. A mood ('warmer', 'cosy') is "
        "expressible as finishes that create it (warm woods, linen, cove light). Pick the closest id for a material "
        "named in words (oak flooring -> an oak floor id).\n"
        "Rooms in this house:\n" + room_lines)
    said = "".join(f"- said: {h['said']}\n  applied: {'; '.join(h['applied']) or 'nothing'}\n" for h in history[-HISTORY_TURNS:])
    if said:
        system += ("\nEarlier in this conversation (oldest first):\n" + said + "An instruction saying it / there / that "
                   "room / again means the rooms of the last turn: " + (", ".join(f"{k}:{v}" for k, v in previous) or "none")
                   + ". 'darker' / 'lighter' / 'warmer' change what the last turn set, in the same field.")
    out, model = _chat(system, "Instructions:\n" + "\n".join(f"- {c}" for c in clauses), _edit_schema(rooms), model)
    applied, rejected, done = [], [], []
    from .instructions import _set
    edits = [dict(e, clause=c.get("clause", "")) for c in (out.get("clauses") or [] if isinstance(out, dict) else [])
             if isinstance(c, dict) and c.get("expressible") is True for e in c.get("edits") or [] if isinstance(e, dict)]
    for e in edits:
        try:
            tgt, field = e["target"], e["field"]
            why = _out_of_scope(e.get("clause", ""), tgt, field, rooms, previous)
            if why:
                raise ValueError(why)
            if field == "concept":
                if tgt != "house" or e["value"] not in C.CONCEPTS:
                    raise ValueError("a concept applies to the whole house")
                trial = DS.complete(C.apply(e["value"], d))
            else:
                trial = copy.deepcopy(d)
                kind, _, key = tgt.partition(":")
                targets = [("type", t) for t in ("living", "dining", "hall", "landing", "study", "bedroom", "room")] if tgt == "house" else \
                    [("room" if kind == "room" else "type", key)]
                for t in targets:
                    _set(trial, t, field, _value(field, e["value"]))
            DS.validate({k: v for k, v in trial.items() if k != "concept"} | ({"concept": trial["concept"]} if trial.get("concept") else {}))
            d = trial
            applied.append(f"{tgt}: {field} {e['value']} (AI, from: {e.get('clause', '')[:80]})")
            if field != "concept":
                done.append({"target": tgt, "field": field, "value": _value(field, e["value"])})
        except (KeyError, TypeError, ValueError) as err:
            rejected.append({"edit": e, "reason": str(err)})
    return {"design": d, "applied": applied, "rejected": rejected, "edits": done, "model": model}


BRIEF_SCHEMA = {"type": "object", "required": ["bhk", "rooms", "style", "must_have", "avoid", "unclear"], "properties": {
    "bhk": {"type": "integer", "minimum": 0, "maximum": 10},
    "carpet_sqft": {"type": ["integer", "null"], "minimum": 0, "maximum": 50000},
    "floors": {"type": ["integer", "null"], "minimum": 1, "maximum": 5},
    "rooms": {"type": "array", "items": {"type": "object", "required": ["type", "count"], "properties": {
        "type": {"type": "string", "enum": list(DS.ROOM_TYPES)}, "count": {"type": "integer", "minimum": 1, "maximum": 10},
        "note": {"type": "string"}}}},
    "style": {"type": ["string", "null"], "enum": list(STYLES) + [None]},
    "concept": {"type": ["string", "null"], "enum": list(C.CONCEPTS) + [None]},
    "must_have": {"type": "array", "items": {"type": "string"}},
    "avoid": {"type": "array", "items": {"type": "string"}},
    "unclear": {"type": "array", "items": {"type": "string"}}}}


# optional room types the model may only list when the client's words name them (the core rooms follow from the BHK)
MENTION = {"study": ("study", "office", "library", "den", "work from home"), "garage": ("garage", "parking", "car "),
           "landing": ("stair", "landing", "duplex", "floors", "storey", "level"), "theatre": ("theatre", "theater", "cinema", "media"),
           "utility": ("utility", "laundry", "wash"), "pantry": ("pantry", "store"), "shaft": ("shaft",),
           "room": ("staff", "maid", "servant", "guest", "pooja", "puja", "spare")}


def extract_brief(text, model=None):
    """A client's brief in their words -> {brief, model}. Numbers the client did not give stay null; anything ambiguous
    goes to `unclear` for the designer to ask about (nothing is invented)."""
    if not isinstance(text, str) or not text.strip() or len(text) > 6000:
        raise ValueError("brief: 1 to 6000 characters of text")
    system = ("You read a home-design brief and fill a JSON form. Use only what the text says: a number not stated is "
              "null (an approximate number IS stated: 'about 3000 sq ft' -> carpet_sqft 3000), a wish is a must_have, a "
              "dislike or a rule against something goes to avoid, and anything ambiguous goes to unclear as a short "
              "question. style is the furniture style the words name or clearly imply (Art Deco, classical, neoclassical "
              "-> neoclassical; Japanese-Scandinavian -> japandi; null if none is named). Room types: " + ", ".join(DS.ROOM_TYPES) + ". Styles: " + ", ".join(STYLES) + ". Concepts: " +
              ", ".join(f"{k} ({c['name']})" for k, c in C.CONCEPTS.items()) + ".")
    try:
        out, model = _chat(system, text, BRIEF_SCHEMA, model)
    except (OSError, TimeoutError):
        # the local model is busy or gone (a GPU shared with a render): the numbers the words state are read by rule, so the plan still drafts
        m = re.search(r"\b(\d{1,2})\s*-?\s*bhk\b", text, re.I)
        out, model = {"bhk": int(m.group(1)) if m else 2, "rooms": [], "unclear": ["the local AI did not answer in time: the brief was read by rule; check the rooms"]}, None
    if not isinstance(out, dict) or not isinstance(out.get("rooms"), list) or not isinstance(out.get("bhk"), int):
        raise ValueError(f"the model's brief is malformed: {str(out)[:200]}")
    rooms = [r for r in out["rooms"] if isinstance(r, dict) and r.get("type") in DS.ROOM_TYPES and isinstance(r.get("count"), int)]
    low, unclear = text.lower(), [str(s)[:200] for s in out.get("unclear") or []][:30]
    for r in [r for r in rooms if r["type"] in MENTION and not any(w in low for w in MENTION[r["type"]])]:
        rooms.remove(r)  # a room the client never mentioned is a question for them, not part of the brief
        unclear.append(f"add a {r['type']}? (not in the brief)")
    sqft = out.get("carpet_sqft") if isinstance(out.get("carpet_sqft"), int) else None
    if sqft is None:  # the model misses "about 3000 sq ft" at times: an area stated in the text is read, never invented
        m = re.search(r"(\d[\d,]{2,})\s*(?:sq\.?\s*ft|sqft|sft|square\s*feet)", text, re.I)
        sqft = int(m.group(1).replace(",", "")) if m else None
    floors = out.get("floors") if isinstance(out.get("floors"), int) and 1 <= out["floors"] <= 5 else None
    if floors is None and re.search(r"\b(duplex|two[- ]stor(e)?y|2[- ]stor(e)?y|g\s*\+\s*1|two floors|2 floors)\b", text, re.I):
        floors = 2  # stated in words the model may miss: read, never invented
    m = re.search(r"\b(north|south|east|west)[- ]?(facing|face)\b|\bfacing (the )?(north|south|east|west)\b", text, re.I)
    facing = ((m.group(1) or m.group(4)) or "").upper()[:1] if m else None
    brief = {"bhk": out["bhk"], "carpet_sqft": sqft, "floors": floors, "facing": facing, "rooms": rooms,
             "style": out.get("style") if out.get("style") in STYLES else None,
             "concept": out.get("concept") if out.get("concept") in C.CONCEPTS else None,
             "must_have": [str(s)[:200] for s in out.get("must_have") or []][:30],
             "avoid": [str(s)[:200] for s in out.get("avoid") or []][:30],
             "unclear": unclear}
    plot = read_plot(text)  # the model drops "plot 30x40 ft" at times: a plot stated in the text is read, never invented
    if plot:
        brief[plot[0]] = plot[1]
    return {"brief": brief, "model": model}


def read_plot(text):
    """('plot_ft' | 'plot_m', [width, depth]) for a plot the text states ("plot 30x40 ft", "40 by 60 feet plot", "site 9 x 12 m"),
    else None. Only sizes next to plot / site / land are read: a room size ("bedroom 12x14") is never a plot."""
    num = r"(\d+(?:\.\d+)?)"
    unit = r"(ft|feet|foot|'|m|mtrs?|metres?|meters?)?"
    size = num + r"\s*(?:ft|feet|'|m)?\s*(?:x|by|\*|×)\s*" + num + r"\s*" + unit + r"\b"
    m = re.search(r"\b(?:plot|site|land)\b(?:\s+(?:size|area|of|is|measuring|dimensions?))*[\s:=-]*" + size, text, re.I) \
        or re.search(size + r"\s*(?:plot|site|land)\b", text, re.I)
    if not m:
        return None
    w, d, u = float(m.group(1)), float(m.group(2)), (m.group(3) or "ft").lower()
    key = "plot_m" if u.startswith("m") else "plot_ft"
    lo, hi = (3, 300) if key == "plot_m" else (10, 1000)
    return (key, [w, d]) if lo <= w <= hi and lo <= d <= hi else None
