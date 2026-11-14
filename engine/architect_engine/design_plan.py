"""AI4 natural-language design, stage 3: a design intent -> a structured plan of design-specification edits.

    make_plan(intent, design, rooms) -> {version, edits, rejected, unresolved, questions, unsupported, summary, design, before_after}
    job(params, report)              -> engine job "design.plan": {intent, plan, before_after, model, applied: False}
    options(intent, design, rooms, n)-> alternative plans, one concept each ("give me 3 options"; plan["options"] in the job)

An edit is {target, field, value, why}. target: "house", "type:<room type>" or "room:<id>"; field: any design_spec field,
plus "concept" (a whole concept, house target only). Every edit is applied to a COPY of the design and the copy is checked
by design_spec.validate (the engine's trust boundary); an edit that fails goes to `rejected` with the validator's message
and the design is left as it was. Words that name no asset go to `unresolved` with candidates and to `questions`. Nothing
here touches walls, openings or any structure, and nothing changes the model: the plan is data for the existing builder.
"""

import copy
import json
import re

from . import assets, intent as I
from . import concepts as C
from . import design_spec as DS

DRY = ("living", "dining", "hall", "landing", "study", "bedroom", "room")  # "the whole house" excludes wet rooms and the garage
CEILINGS = {"flat": {"type": "flat"}, "false": {"type": "false", "drop_mm": 120}, "cove": {"type": "cove", "width_mm": 420, "drop_mm": 220}}
FEATURE_WORDS = {"slat": "slats", "slatted": "slats", "beamed": "beams", "exposed": "beams", "batten": "slats", "beam": "beams", "baffle": "baffles", "layered": "layered", "stepped": "layered", "tray": "layered",
                 "grid": "grid", "tiled": "grid", "metal": "metal", "aluminium": "metal", "aluminum": "metal", "vault": "vault", "barrel": "vault", "curved": "vault"}
SHOWN = ("floor", "walls", "ceiling", "skirting", "style", "panels", "lighting", "floor_pattern", "floor_border", "wall_feature", "rails",
         "light", "furniture", "materials")
UNSUPPORTED = {"furniture": "pieces can be removed by name and a plant, art or mirror added; adding or swapping other furniture is not built yet, and the layout stays as built",
               "decor": "a plant, art or a mirror can be added and any piece removed; other decor is not built yet"}


def _rooms_in(scope, rooms):
    """Rooms (dicts) the scope reaches: house = every dry room, type = rooms of that type, room = that room."""
    out = []
    for t in scope:
        kind, _, key = t.partition(":")
        for r in rooms:
            if (t == "house" and r["type"] in DRY) or (kind == "type" and r["type"] == key) or (kind == "room" and r["id"] == key):
                if r not in out:
                    out.append(r)
    return out


def _apply(d, e):
    """The edit applied in place to design `d` (a complete design)."""
    t, f, v = e["target"], e["field"], copy.deepcopy(e["value"])
    kind, _, key = t.partition(":")
    if f == "concept":
        if t != "house":
            raise ValueError("a concept applies to the whole house")
        new = DS.complete(C.apply(v, d))
        d.clear()
        d.update(new)
    elif t == "house":
        if f == "style":
            d["style"] = v
        else:
            for ty in DRY:
                d["room_types"][ty][f] = v
    elif kind == "type":
        if key not in d["room_types"]:
            raise ValueError(f"unknown room type {key!r}")
        d["room_types"][key][f] = v
    elif kind == "room" and f in DS.AI4_ROOM:  # AI4 room-level fields merge (two asks: add a plant, remove the rug)
        r = d["rooms"].setdefault(key, {})
        cur = copy.deepcopy(r.get(f) or {})
        if f == "furniture":
            for k in ("add", "remove"):
                cur[k] = [x for x in cur.get(k, []) if x not in v.get("remove" if k == "add" else "add", [])]
                cur[k] += [x for x in v.get(k, []) if x not in cur[k]]
            cur = {k: x for k, x in cur.items() if x}
        else:
            cur.update(v)
        r[f] = cur
    elif kind == "room":
        r = d["rooms"].setdefault(key, {})
        r[f] = v
        r.setdefault("sources", {})[f] = "user"
    else:
        raise ValueError(f"target {t!r}")


def _concept_edits(cid, scope, rooms):
    c = C.CONCEPTS[cid]
    if "house" in scope:
        return [{"target": "house", "field": "concept", "value": cid, "why": f"{c['name']} concept"}]
    out = []
    for t in scope:
        kind, _, key = t.partition(":")
        ty = key if kind == "type" else next((r["type"] for r in rooms if r["id"] == key), "room")
        src = c["room_types"].get(ty) or c["room_types"]["room"]
        for f in ("walls", "floor", "ceiling", "skirting"):
            out.append({"target": t, "field": f, "value": copy.deepcopy(src[f]), "why": f"{c['name']} concept"})
        out.append({"target": t, "field": "panels", "value": c.get("panels", {}).get(ty), "why": f"{c['name']} concept"})
        out.append({"target": t, "field": "style", "value": c["style"], "why": f"{c['name']} concept"})
    return out


KELVIN_WORDS = (("candle", 2200), ("amber", 2200), ("extra warm", 2400), ("very warm", 2400), ("warm white", 3000), ("warm", 2700),
                ("soft white", 3000), ("neutral", 4000), ("natural white", 4000), ("cool white", 4500), ("cool", 4500), ("daylight", 5500),
                ("cold", 6000))
LEVEL_WORDS = (("dim", "dim"), ("dimmer", "dim"), ("darker", "dim"), ("softer", "dim"), ("soft", "dim"), ("low", "dim"), ("cosy", "dim"),
               ("cozy", "dim"), ("moody", "dim"), ("bright", "bright"), ("brighter", "bright"), ("well lit", "bright"), ("more light", "bright"),
               ("lighter", "bright"))
LAYOUT_RE = re.compile(r"\b(mov\w*|shift\w*|demolish\w*|knock\w*|extend\w*|enlarg\w*|layout|partition\w*|doors?|windows?|columns?|beams?|stairs?|"
                       r"bigger room|smaller room|add a room|new room|split\w*)\b")
LIGHT_MOODS = {"warm", "cool", "cold", "dim", "dimmer", "bright", "brighter", "soft", "softer", "cosy", "cozy", "moody", "amber", "daylight"}
SOURCE_WORDS = {"architextures", "ambientcg", "cosmos", "imported", "downloaded", "my", "model", "own", "texture", "material", "library"}


def _light(low, ws):
    """{kelvin, level} from lighting words ('warm light', '3000 K', 'dimmer', 'brighter'); {} when they name neither."""
    out = {}
    m = re.search(r"(\d{4})\s*k\b", low)
    if m and 2200 <= int(m.group(1)) <= 6500:
        out["kelvin"] = int(m.group(1))
    else:
        k = next((k for w, k in KELVIN_WORDS if re.search(rf"\b{w}\b", low)), None)
        if k and ws & {"light", "lights", "lighting", "lamp", "lamps", "glow", "white", "bulb", "bulbs", "led"}:
            out["kelvin"] = k
    lv = next((lv for w, lv in LEVEL_WORDS if re.search(rf"\b{w}\b", low)), None)
    if lv:
        out["level"] = lv
    return out


def _model_material(phrase, materials):
    """The name of a model material the phrase points at ('the Architextures oak herringbone', 'my imported travertine'):
    two of its name words, or one with a word saying it is the owner's own material. None otherwise."""
    if not materials:
        return None
    ws = set(assets.words(phrase)) - assets.STOP
    best = None
    for name in materials:
        nw = set(assets.words(name)) - assets.STOP
        hit = len((ws - SOURCE_WORDS) & nw)
        src = bool(ws & SOURCE_WORDS) or bool(ws & nw & SOURCE_WORDS)
        if hit >= 2 or (hit >= 1 and src):
            if not best or hit > best[0]:
                best = (hit, name)
    return best and best[1]


def _furniture(a, phrase, ws):
    """(furniture value, questions, unsupported) for a furniture or decor ask: remove any piece by name, add plant, art or mirror."""
    low = phrase.lower()
    named = [p for p in sorted(set(DS.REMOVABLE + DS.DECOR_ADD), key=len, reverse=True) if re.search(rf"\b{p}s?\b", low)]
    named = [p for p in named if not any(p != q and p in q for q in named)]  # 'table' inside 'dining table' is one piece
    if len(named) > 1:  # 'the rug near the dining table': which one is meant is asked, never guessed
        return None, [f"'{phrase}' names {' and '.join(named)}: which one should be {'removed' if a['action'] == 'remove' else 'added'}?"], []
    piece = named[0] if named else None
    word = {"painting": "art", "artwork": "art", "artworks": "art", "frame": "art", "picture": "art", "plants": "plant", "greenery": "plant",
            "tv": "tv unit", "television": "tv unit"}
    piece = piece or next((word[w] for w in ws if w in word), None)
    if not piece:
        return None, [], [{"area": a["area"], "phrase": phrase, "reason": "no piece named that the plan knows; " + UNSUPPORTED[a["area"]]}]
    if a["action"] == "remove":
        return {"remove": [piece]}, [], []
    if piece in DS.DECOR_ADD:
        return {"add": [piece]}, [], []
    return None, [], [{"area": a["area"], "phrase": phrase, "reason": f"adding a {piece} is not built yet (only {', '.join(DS.DECOR_ADD)} can be added; any piece can be removed)"}]


def _ask(a, scope, rooms, materials=()):
    """(edits, unresolved, questions, unsupported) for one ask."""
    area, phrase, ws = a["area"], a["phrase"], set(assets.words(a["phrase"]))
    why = f"'{phrase}'"
    edits, unres, qs, uns = [], [], [], []

    def put(field, value, basis=None):
        for t in scope:
            edits.append({"target": t, "field": field, "value": copy.deepcopy(value), "why": why + (f" ({basis})" if basis else "")})

    def fail(reason, cands=()):
        unres.append({"area": area, "phrase": phrase, "reason": reason, "candidates": list(cands)})
        qs.append(f"{reason}" + (f" Options: {', '.join(cands)}." if cands else ""))

    own = _model_material(phrase, materials) if area in ("floor", "walls", "feature_wall") else None
    if own:  # a material the owner brought into the model (Architextures, AmbientCG, Cosmos ...), by its name
        put("materials", {area: own}, f"model material '{own}'")
    elif area in ("furniture", "decor"):
        e2, q2, s2 = _furniture(a, phrase, ws)
        if e2:
            put("furniture", e2)
        qs += q2
        uns += s2
    elif area in ("floor", "walls"):
        r = assets.resolve(area, phrase)
        put(area, r["id"], r["basis"]) if "id" in r else fail(r["reason"] + ".", r["candidates"])
    elif area == "feature_wall":
        r = assets.resolve("feature_wall", phrase)
        if "id" in r:
            side = next((s[0].upper() for s in ("north", "south", "east", "west") if s in ws), "longest")
            put("wall_feature", {"side": side, "finish": r["id"]}, r["basis"])
        else:
            fail(r["reason"] + ".", r["candidates"])
    elif area == "floor_pattern":
        p = "chevron" if "chevron" in ws else "herringbone" if "herringbone" in ws else None
        put("floor_pattern", None if a["action"] == "remove" else p) if (p or a["action"] == "remove") else fail(f"'{phrase}' is not herringbone or chevron.")
    elif area == "floor_border":  # a band of planks along the walls: width from the words (100..600, default 200), finish if named
        if a["action"] == "remove":
            put("floor_border", None)
        else:
            mm = next((int(w) for w in re.findall(r"\d+", phrase) if 100 <= int(w) <= 600), 200)
            names = [w for w in ws if w not in {"border", "band", "inlay", "floor", "mm", "wide", "edge", "a", "with"} and not w.isdigit()]
            r = assets.resolve("floor", " ".join(names)) if names else {}
            put("floor_border", {"width_mm": mm, "finish": r.get("id")}, r.get("basis"))
            if names and "id" not in r:
                qs.append(f"the border's finish '{' '.join(names)}' is not in the library; the border uses the room's floor.")
    elif area == "ceiling":
        k = "cove" if "cove" in ws else "false" if ws & {"false", "recessed", "dropped", "drop"} else "flat" if ws & {"flat", "plain"} else None
        put("ceiling", CEILINGS[k]) if k else fail(f"'{phrase}' is not a cove, false or flat ceiling.", list(CEILINGS))
    elif area == "ceiling_feature":
        k = next((FEATURE_WORDS[w] for w in ws if w in FEATURE_WORDS), None)
        if k:
            from .ceilings import KINDS
            val = {"type": "false", "drop_mm": 120} if k in ("slats", "layered") else {"type": "flat"}
            val["feature"] = k if k in KINDS else None
            wood = next((f for f in ("walnut", "teak", "oak", "rosewood") if f in ws), None)
            if wood and k != "layered":
                val["feature_finish"] = wood
            put("ceiling", val) if val["feature"] else fail(f"ceiling feature {k!r} is not built.", KINDS)
        else:
            from .ceilings import KINDS
            fail(f"'{phrase}' is not a known ceiling feature.", KINDS)
    elif area == "panels":
        p = "none" if a["action"] == "remove" else next((x for x in DS.PANELS if x in ws or x.replace("_", " ") in phrase.lower()), None)
        put("panels", None if p == "none" else p) if p else fail(f"'{phrase}' is not one of the panelling styles.", DS.PANELS)
    elif area == "skirting":
        put("skirting", a["action"] != "remove")
    elif area == "rails":
        keys = [k for k in ("dado", "picture") if k in ws]
        put("rails", {k: a["action"] != "remove" for k in keys}) if keys else fail(f"'{phrase}' is not a dado or picture rail.", ["dado", "picture"])
    elif area == "lighting":
        v, low = {}, phrase.lower()
        if "downlight" in ws or "recessed" in ws:
            v["downlights"] = "none" if a["action"] == "remove" else "few" if "few" in ws else "grid"
        if "pendant" in ws:
            v["pendants"] = a["action"] != "remove"
        if "track" in ws:
            v["track"] = a["action"] != "remove"
        if ws & {"sconce", "wall"} and ("light" in ws or "sconce" in ws):
            v["wall_lights"] = a["action"] != "remove"
        if v:
            put("lighting", v)
        lt = _light(low, ws)  # lamp colour and level: 'warm light', '3000K', 'dimmer', 'brighter'
        if lt:
            put("light", lt)
        if not v and not lt:
            fail(f"'{phrase}' is not a lighting setting the design plan has.", ["downlights", "pendants", "track", "wall lights", "warm / cool light", "dim / bright"])
    return edits, unres, qs, uns


def _palette_edits(scope, rooms, intent_):
    """Different wall palettes for the rooms of the scope; style, floor and ceiling stay one shared language."""
    targets = _rooms_in(scope, rooms)
    if len(targets) < 2:
        return [], ["each room a different palette needs at least two rooms in the request"]
    pals = assets.palettes(len(targets))
    qs = [f"{len(targets)} rooms but only {len(assets.PALETTES)} palettes: some repeat"] if len(targets) > len(assets.PALETTES) else []
    return [{"target": f"room:{r['id']}", "field": "walls", "value": p["walls"], "why": f"{r.get('name') or r['id']}: {p['name']} palette (rooms differ in colour only)"}
            for r, p in zip(targets, pals)], qs


# words of an "avoid" (what the request says to leave alone) -> the design fields it protects
AVOID_FIELDS = (("floor", ("floor", "floor_pattern", "floor_border")), ("flooring", ("floor", "floor_pattern", "floor_border")),
                ("wall", ("walls", "wall_feature", "panels", "rails")), ("paint", ("walls",)), ("colour", ("walls",)), ("color", ("walls",)),
                ("ceiling", ("ceiling",)), ("skirting", ("skirting",)), ("panel", ("panels",)), ("light", ("lighting",)),
                ("style", ("style",)), ("furniture", ("style", "furniture")), ("decor", ("furniture",)), ("material", ("materials",)))
RELATIVE_FILLER = {"a", "bit", "little", "lot", "more", "much", "slightly", "make", "it", "them", "the", "tone", "shade", "floor", "flooring",
                   "wall", "paint", "colour", "color", "finish", "one", "step", "touch"}


def avoided(intent_):
    """The design fields the request says not to change ('without changing the floor' -> floor, pattern, border)."""
    out = set()
    for a in intent_.get("avoid") or []:
        ws = set(assets.words(a))
        for w, fields in AVOID_FIELDS:
            if w in ws:
                out.update(fields)
    return out


def _relative(a, scope, rooms, before):
    """('darker walls', 'a bit lighter floor'): each room's own finish moved one step, or None when the phrase names a material."""
    if a["area"] not in ("floor", "walls") or not assets.relative_words(a["phrase"]):
        return None
    rest = [w for w in assets.words(a["phrase"]) if w not in assets.RELATIVE and w not in RELATIVE_FILLER]
    if rest:
        return None  # 'darker oak' names a material: resolved as one
    edits, qs = [], []
    for r in _rooms_in(scope, rooms):
        cur = DS.room(before, r["id"], r["type"]).get(a["area"])
        new = assets.relative(a["area"], cur, a["phrase"])
        if new:
            edits.append({"target": f"room:{r['id']}", "field": a["area"], "value": new, "why": f"'{a['phrase']}': {cur} -> {new}"})
        else:
            qs.append(f"{r.get('name') or r['id']}: no {a['area']} finish of the same kind is '{a['phrase']}' than {cur}; name one instead.")
    return edits, qs


def make_plan(intent_, design, rooms, materials=()):
    before = DS.complete(design)
    rooms = [r for r in rooms or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    rooms = [{"id": r["id"], "name": r.get("name"), "type": r.get("type") or "room"} for r in rooms]
    intent_ = copy.deepcopy(intent_)
    scope = intent_.get("scope") or []
    cand, unres, qs, uns, notes = [], [], list(intent_.get("unclear") or []), [], []
    if intent_.get("expressible") is False:
        qs.append("This request is not about finishes, ceilings, lighting or style, so the design plan cannot do it.")
    elif not scope:
        qs.append("Which rooms is this for? (the whole house, a room type, or a named room)")
    else:
        keep = avoided(intent_)
        asks_ = intent_.get("asks") or []
        moods = [m.lower() for m in intent_.get("mood") or []]
        lighting_only = asks_ and all(a["area"] == "lighting" for a in asks_) and set(moods) <= LIGHT_MOODS
        if lighting_only and moods:  # 'warm dim light here': the mood words describe the light, not a whole new design
            intent_["asks"] = [dict(a, phrase=" ".join(moods + [a["phrase"]])) for a in asks_]
            notes.append("the mood words describe the light: " + ", ".join(moods))
        cid = intent_.get("concept") or (None if lighting_only else assets.mood_concept(moods))
        if cid:  # with fields to keep, a house concept goes room type by room type so those fields can stay
            cand += _concept_edits(cid, [f"type:{t}" for t in DRY] if keep and "house" in scope else scope, rooms)
            notes.append(f"concept {cid}" + ("" if intent_.get("concept") else " (from the mood words)"))
        style = intent_.get("style")
        if style:
            cand += [{"target": t, "field": "style", "value": style, "why": f"style {style}"} for t in scope]
        for a in intent_.get("asks") or []:
            rel = _relative(a, scope, rooms, before)
            if rel is not None:
                cand += rel[0]
                qs += rel[1]
                continue
            e, u, q, s = _ask(a, scope, rooms, materials)
            cand += e
            unres += u
            qs += q
            uns += s
        if intent_.get("variation") == "per_room_palette":
            if not style and not cid and not before.get("style"):
                qs.append("Which design language should every room share? No style is set and none was named.")
            e, q = _palette_edits(scope, rooms, intent_)
            cand += e
            qs += q
        # room-level decisions (light, furniture, model materials) live on each room, never on a room type
        cand = [x for e in cand for x in ([e] if e["field"] not in DS.AI4_ROOM or e["target"].startswith("room:") else
                                          [dict(e, target=f"room:{r['id']}") for r in _rooms_in([e["target"]], rooms)])]
        if keep:
            kept = sorted({e["field"] for e in cand if e["field"] in keep})
            cand = [e for e in cand if e["field"] not in keep]
            notes.append("kept as built (the request said so): " + (", ".join(kept) if kept else ", ".join(sorted(keep))))
        if not cand and not unres and not uns:
            qs.append("Nothing in the request maps to a design setting; say what to change (a finish, ceiling, style or lighting).")
    d, applied, rejected = copy.deepcopy(before), [], []
    for e in cand:
        trial = copy.deepcopy(d)
        try:
            _apply(trial, e)
            DS.validate(trial)
        except (ValueError, KeyError, TypeError) as err:
            rejected.append({"edit": e, "reason": str(err)})
            continue
        d = trial
        applied.append(e)
    ba = before_after(before, d, rooms)
    summary = f"{len(applied)} edit(s) over {len(ba)} room(s)" + (f"; {len(rejected)} rejected" if rejected else "") + \
              (f"; {len(unres)} unresolved" if unres else "") + (f"; {len(uns)} not supported yet" if uns else "") + "; structure and layout untouched"
    return {"version": 1, "edits": applied, "rejected": rejected, "unresolved": unres, "questions": qs, "unsupported": uns,
            "notes": notes, "summary": summary, "design": d, "before_after": ba}


OPTIONS_RE = re.compile(r"\b(options?|alternatives?|ideas|choices|variations|suggest\w*|show me (?:a few|some|\d+|two|three))\b")
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "2": 2, "3": 3, "4": 4}


def wants_options(text):
    """How many options a request asks for (0 when it asks for one design): 'give me 3 options' -> 3, 'some ideas' -> 3."""
    t = str(text or "").lower()
    if not OPTIONS_RE.search(t):
        return 0
    m = re.search(r"\b(two|three|four|2|3|4)\b", t)
    return NUMBER_WORDS[m.group(1)] if m else 3


def _shown(plan):
    return {(r["id"], f): json.dumps(c["after"], sort_keys=True) for r in plan["before_after"] for f, c in r["changes"].items()}


def options(intent_, design, rooms, n=3, main=None, materials=()):
    """Up to n alternative plans for the same request, each with a different concept (the words' own asks, palette and
    style kept), each differing from the main plan and from every other option in at least two room settings."""
    main = main or make_plan(intent_, design, rooms, materials)
    if not (intent_.get("scope") and intent_.get("expressible") is not False):
        return []
    picks, seen = [], [_shown(main)]
    used = intent_.get("concept") or assets.mood_concept(intent_.get("mood") or [])
    for cid in C.CONCEPTS:
        if cid == used:
            continue
        p = make_plan(dict(intent_, concept=cid), design, rooms, materials)
        s = _shown(p)
        if not p["before_after"] or any(len(set(s.items()) ^ set(o.items())) < 4 for o in seen):  # < 2 settings apart (each side counts)
            continue
        seen.append(s)
        c = C.CONCEPTS[cid]
        picks.append({"concept": cid, "name": c["name"], "description": c["description"], **p})
        if len(picks) == n:
            break
    return picks


def before_after(before, after, rooms):
    """Per room, the decisions that differ: [{id, name, type, changes: {field: {before, after}}}]."""
    out = []
    for r in rooms:
        a, b = DS.room(before, r["id"], r["type"]), DS.room(after, r["id"], r["type"])
        ch = {f: {"before": a.get(f), "after": b.get(f)} for f in SHOWN if a.get(f) != b.get(f)}
        if ch:
            out.append({"id": r["id"], "name": r.get("name"), "type": b["type"], "changes": ch})
    return out


def job(params, report=lambda p, m: None):
    """Engine job "design.plan": params text, design, rooms [{id, name, type}], history, optionally intent (skips the model)."""
    rooms = [r for r in params.get("rooms") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    design = params.get("design")
    if design is not None:
        DS.validate(design)
    model, warnings = None, []
    if isinstance(params.get("intent"), dict):
        intent_, problems = I.clean(params["intent"], rooms)
        if intent_ is None or problems:
            raise ValueError("intent: " + "; ".join(problems))
    else:
        report(0.1, "reading the request (local AI)")
        r = I.read_intent(params.get("text"), rooms, design, params.get("history") or [], params.get("model"), params.get("selected"))
        intent_, model, warnings = r["intent"], r["model"], r["warnings"]
    if wants_options(params.get("text")) and intent_.get("scope") and intent_.get("expressible") is False \
            and not LAYOUT_RE.search(str(params.get("text")).lower()):  # options for moving a wall stay a layout request
        intent_ = dict(intent_, expressible=True)  # 'give me 3 options for the master bedroom' is a design request
        warnings = list(warnings) + ["read as a request for design options"]
    report(0.7, "planning")
    mats = [m for m in params.get("materials") or [] if isinstance(m, str) and 1 <= len(m) <= 80][:400]  # the model's own materials
    plan = make_plan(intent_, design, rooms, mats)
    n = params["options"] if isinstance(params.get("options"), int) else wants_options(params.get("text"))
    plan["options"] = options(intent_, design, rooms, min(max(n, 0), 4), plan, mats) if n else []
    return {"intent": intent_, "plan": plan, "before_after": plan["before_after"], "model": model, "warnings": warnings, "applied": False}
