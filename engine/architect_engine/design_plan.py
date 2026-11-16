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

from . import add_by_words as AW, ai4_furniture as AF, assets, intent as I, piece_edits as PE
from . import concepts as C
from . import design_spec as DS
from . import arch_treatments as AT

DRY = ("living", "dining", "hall", "landing", "study", "bedroom", "room")  # "the whole house" excludes wet rooms and the garage
CEILINGS = {"flat": {"type": "flat"}, "false": {"type": "false", "drop_mm": 120}, "cove": {"type": "cove", "width_mm": 420, "drop_mm": 220}}
FEATURE_WORDS = {"slat": "slats", "slatted": "slats", "beamed": "beams", "exposed": "beams", "batten": "slats", "beam": "beams", "baffle": "baffles", "layered": "layered", "stepped": "layered", "tray": "layered",
                 "grid": "grid", "tiled": "grid", "metal": "metal", "aluminium": "metal", "aluminum": "metal", "vault": "vault", "barrel": "vault", "curved": "vault", "raft": "raft", "floating": "raft", "coffer": "coffer", "coffered": "coffer", "caisson": "coffer"}
SHOWN = ("floor", "walls", "ceiling", "skirting", "style", "panels", "lighting", "floor_pattern", "floor_border", "wall_feature", "rails",
         "light", "furniture", "materials", "adjust")
UNSUPPORTED = {"furniture": "pieces can be added (a bed, sofa, wardrobe, desk ... where it fits), removed by name, or swapped for a model of your library; the layout stays as built",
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
        if f == "adjust":
            cur = _merge_adjust(cur, v)
        elif f == "furniture":
            for k in ("add", "remove"):
                cur[k] = [x for x in cur.get(k, []) if x not in v.get("remove" if k == "add" else "add", [])]
                cur[k] += [x for x in v.get(k, []) if x not in cur[k]]
            if v.get("use"):  # the owner's own models: one per piece, the latest ask wins
                cur["use"] = {**cur.get("use", {}), **v["use"]}
            if v.get("remove"):  # a removed piece needs no model of its own
                cur["use"] = {p: f for p, f in cur.get("use", {}).items() if p not in v["remove"]}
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


def _merge_adjust(cur, new):
    """Two asks for the same piece add up: sizes in mm add, percentages compound, a set size replaces the others on that axis, finishes replace."""
    out = copy.deepcopy(cur)
    for piece, a in new.items():
        c = out.setdefault(piece, {})
        for axis, n in (a.get("set_mm") or {}).items():
            c.setdefault("set_mm", {})[axis] = n
            c.get("delta_mm", {}).pop(axis, None)
            c.get("scale_pct", {}).pop(axis, None)
        for axis, n in (a.get("delta_mm") or {}).items():
            c.setdefault("delta_mm", {})[axis] = c.get("delta_mm", {}).get(axis, 0) + n
        for axis, n in (a.get("scale_pct") or {}).items():
            c.setdefault("scale_pct", {})[axis] = round(((1 + c.get("scale_pct", {}).get(axis, 0) / 100) * (1 + n / 100) - 1) * 100, 1)
        if a.get("params"):
            c.setdefault("params", {}).update(a["params"])
        for k in [k for k, v in c.items() if not v]:
            del c[k]
    return {k: v for k, v in out.items() if v}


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


SYNONYM = {"painting": "art", "artwork": "art", "artworks": "art", "frame": "art", "picture": "art", "plants": "plant", "greenery": "plant",
           "tv": "tv unit", "television": "tv unit", "couch": "sofa", "settee": "sofa", "loveseat": "sofa", "nightstand": "bedside",
           "cupboard": "wardrobe", "closet": "wardrobe", "bookshelf": "bookcase", "shelve": "bookcase", "sideboard": "console",
           "vanity": "dressing table", "dresser": "dressing table"}
NOISE = {"new", "another", "extra", "second", "one", "two", "three", "please", "want", "some", "also", "too", "there", "instead"}


def _furniture(a, phrase, ws, library=()):
    """(furniture value, questions, unsupported) for a furniture or decor ask: remove any piece by name; add a plant, art, a
    mirror or a main piece (bed, sofa, wardrobe, desk ...: built where it fits at build time, or refused with the reason);
    use one of the owner's own library models ('my grey sofa') for a piece."""
    low = AW.canon(phrase.lower())  # 'study table' is a desk, 'carpet' a rug, 'reading chair' an armchair ...
    ws = set(ws) | set(assets.words(low))
    where = AW.LOC.search(low) if a["action"] == "add" else None  # 'a coffee table next to the sofa': the sofa is a place, not a second piece
    head = low[:where.start()] if where and AW.named(low[:where.start()]) else low
    where = where if head != low else None
    named = AW.named(head)
    if len(named) > 1 and a["action"] == "add" and all(p in DS.ADDABLE for p in named):
        return {"add": named}, [], []  # 'a sofa and a plant': both
    if len(named) > 1:  # 'the rug near the dining table': which one is meant is asked, never guessed
        return None, [f"'{phrase}' names {' and '.join(named)}: which one should be {'removed' if a['action'] == 'remove' else 'added'}?"], []
    piece = named[0] if named else None
    piece = piece or next((SYNONYM[w] for w in ws if w in SYNONYM), None)
    if piece == "chair" and a["action"] == "add":
        piece = "armchair"  # a chair on its own is the seat of a living room; dining and desk chairs come with their table
    if not piece and a["action"] == "add" and "table" in ws:
        return None, [f"'{phrase}': which table, a coffee, side, dining or console table or a desk?"], []
    own = None
    if not piece:  # a model of the owner's named by its own words ('the Chesterfield'): its kind says the piece
        own = next((i for i in library if i.get("type") == "furniture" and (set(assets.words(i["name"])) - assets.STOP)
                    and (set(assets.words(i["name"])) - assets.STOP) <= set(ws)), None)
        piece = own and next((p for p, k in AF.USE_KIND.items() if k == own.get("kind")), None)
    if not piece:
        return None, [], [{"area": a["area"], "phrase": phrase, "reason": "no piece named that the plan knows; " + UNSUPPORTED[a["area"]]}]
    if piece == "dresser" and a["action"] != "remove":
        piece = "dressing table"
    if a["action"] == "remove":
        return {"remove": [piece]}, [], []
    kind = AF.USE_KIND.get(piece)
    cands = AF.owner_items(library, kind) if kind else []
    qual = set(assets.words(head)) - set(assets.words(piece)) - SOURCE_WORDS - NOISE - {"a", "an", "the", "add", "put", "place"}
    scored = sorted(((len(qual & (set(assets.words(i["name"])) - assets.STOP)), i["name"], i) for i in cands), key=lambda t: (-t[0], t[1]))
    top = [t for t in scored if t[0] == scored[0][0]] if scored else []
    if own is None and kind and (set(ws) & SOURCE_WORDS or (scored and scored[0][0] > 0)):  # the owner's own piece is meant
        if not cands:
            return None, [f"your library has no {piece} model to use: put a .skp in its '{kind}' folder."], []
        if len(top) > 1:
            return None, [f"which {piece} of yours: {', '.join(t[1] for t in top[:6])}?"], []
        own = top[0][2]
    if own is not None:
        val = {"use": {piece: AF.rel_of(own["id"])}}
        if a["action"] == "add" and piece in DS.ADDABLE:
            val["add"] = [piece]
        return val, [], []
    if piece in DS.ADDABLE and (a["action"] == "add" or piece in DS.DECOR_ADD):
        extra = sorted(qual - set(assets.words(" ".join(DS.ADDABLE))))
        note = [f"the added {piece} is the engine's own design: '{' '.join(extra)}' is not applied (name a model of your library to choose one)."] if extra else []
        if where:
            note.append(f"'{low[where.start():].strip()}': the {piece} stands where it fits (clear of doors, windows and furniture), not where the words say.")
        return {"add": [piece]}, note, []
    if piece in DS.MAIN_ADD:
        return None, [], [{"area": a["area"], "phrase": phrase, "reason": f"a {piece} already in a room cannot be restyled or resized yet; say 'add a {piece}', "
                                                                           f"'remove the {piece}' or 'use my <model of yours>'"}]
    return None, [], [{"area": a["area"], "phrase": phrase, "reason": f"adding a {piece} is not built (it can be removed; addable: {', '.join(DS.ADDABLE)})"}]


def _ask(a, scope, rooms, materials=(), library=()):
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
        e2, q2, s2 = _furniture(a, phrase, ws, library)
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
        p = "none" if a["action"] == "remove" else next((x for x in DS.PANELS if x in ws or x.replace("_", " ") in phrase.lower()), None) or next((v for k, v in AT.ALIASES.items() if k in ws), None)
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


def make_plan(intent_, design, rooms, materials=(), library=()):
    before = DS.complete(design)
    library = [i for i in library or [] if isinstance(i, dict) and isinstance(i.get("name"), str)]
    materials = list(materials or []) + [i["name"] for i in library if i.get("type") == "material"]  # the owner's library materials by name
    pre = []  # edits refused before the build (a piece that does not belong in that room type), with the reason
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
            e, u, q, s = _ask(a, scope, rooms, materials, library)
            cand += e
            unres += u
            qs += q
            uns += s
        if intent_.get("headboard_panel"):  # pa-behind-bed: a wooden panel on the bed wall (the longest wall is the bed wall in the builder)
            beds = [t for t in scope if t.startswith("room:") and next((r["type"] for r in rooms if r["id"] == t[5:]), "") == "bedroom" or t == "type:bedroom"]
            if "house" in scope:
                beds = ["type:bedroom"]
            cand += [{"target": t, "field": "wall_feature", "value": {"side": "longest", "finish": intent_["headboard_panel"]}, "why": "wooden panel behind the bed (rule pa-behind-bed)"} for t in beds]
            notes.append("panel behind the bed: the longest wall of the bedroom, 2400 mm high with a slim LED strip (rule pa-behind-bed)")
        for a in intent_.get("adjust") or []:  # a piece that stands in the room: "make the bed 200 mm wider"
            cand += [{"target": t, "field": "adjust", "value": {a["piece"]: a["adjust"]}, "why": f"the {a['piece']} changed as asked"} for t in scope]
        if intent_.get("variation") == "per_room_palette":
            if not style and not cid and not before.get("style"):
                qs.append("Which design language should every room share? No style is set and none was named.")
            e, q = _palette_edits(scope, rooms, intent_)
            cand += e
            qs += q
        # room-level decisions (light, furniture, model materials) live on each room, never on a room type
        cand = [x for e in cand for x in ([e] if e["field"] not in DS.AI4_ROOM or e["target"].startswith("room:") else
                                          [dict(e, target=f"room:{r['id']}") for r in _rooms_in([e["target"]], rooms)])]
        types = {r["id"]: r["type"] for r in rooms}
        ok_cand = []
        for e in cand:
            if e["field"] == "furniture" and e["target"].startswith("room:"):
                add = []
                for p in e["value"].get("add") or []:
                    bad = AF.allowed(p, types.get(e["target"][5:], "room"))
                    if bad:
                        pre.append({"edit": dict(e, value={"add": [p]}), "reason": bad})
                    else:
                        add.append(p)
                if add != (e["value"].get("add") or []):
                    v = {k: x for k, x in {**e["value"], "add": add}.items() if x}
                    if not v:
                        continue
                    e = dict(e, value=v)
            ok_cand.append(e)
        cand = ok_cand
        if keep:
            kept = sorted({e["field"] for e in cand if e["field"] in keep})
            cand = [e for e in cand if e["field"] not in keep]
            notes.append("kept as built (the request said so): " + (", ".join(kept) if kept else ", ".join(sorted(keep))))
        if not cand and not unres and not uns:
            qs.append("Nothing in the request maps to a design setting; say what to change (a finish, ceiling, style or lighting).")
    d, applied, rejected = copy.deepcopy(before), [], pre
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


def options(intent_, design, rooms, n=3, main=None, materials=(), library=()):
    """Up to n alternative plans for the same request, each with a different concept (the words' own asks, palette and
    style kept), each differing from the main plan and from every other option in at least two room settings."""
    main = main or make_plan(intent_, design, rooms, materials, library)
    if not (intent_.get("scope") and intent_.get("expressible") is not False):
        return []
    picks, seen = [], [_shown(main)]
    used = intent_.get("concept") or assets.mood_concept(intent_.get("mood") or [])
    for cid in C.CONCEPTS:
        if cid == used:
            continue
        p = make_plan(dict(intent_, concept=cid), design, rooms, materials, library)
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


def _library(raw):
    """The owner's library as sent by SketchUp, reduced to well-formed entries: [{id, type, name, kind}], names only, never contents."""
    out = []
    for i in raw if isinstance(raw, list) else []:
        if isinstance(i, dict) and isinstance(i.get("id"), str) and i["id"][:4] in ("skp:", "mat:") and isinstance(i.get("name"), str) and 1 <= len(i["name"]) <= 80:
            kind = i.get("kind") if isinstance(i.get("kind"), str) else None
            if i["id"].startswith("skp:") and (not kind or not DS.USE_FILE.match(i["id"][4:])):
                continue  # a model the library has no kind for cannot stand in for a piece
            out.append({"id": i["id"], "type": "material" if i["id"].startswith("mat:") else "furniture", "name": i["name"], "kind": kind})
    return out[:400]


PANEL_BEHIND_BED = re.compile(r"\b(panel\w*|cladding|slats?|fluted)\b.{0,40}\b(behind|back of|on|at|for)\b.{0,20}\b(bed|headboard)\b|\b(bed|headboard)\s*(wall|back)?\s*(panel\w*|cladding)\b", re.S)
WOOD_PANEL = (("walnut", "walnut_panel"), ("wood", "walnut_panel"), ("oak", "oak"), ("teak", "teak"))


def _headboard_panel(text):
    """The finish of a panel the owner wants behind the bed ('a wooden panel behind the bed'), else None."""
    low = PE.kb.normalize(text) if isinstance(text, str) else ""
    if not PANEL_BEHIND_BED.search(low):
        return None
    return next((f for w, f in WOOD_PANEL if w in low), "walnut_panel")


def _rules_followed(text):
    """The interior-design rules that fit the request, to show with the plan: [{id, title, source}]."""
    if not isinstance(text, str):
        return []
    topics = ("style", "recipe", "colour", "panelling", "ceiling", "lighting", "materials", "bedroom", "living", "kitchen", "bathroom", "study", "dining", "kids", "prayer")
    return [{"id": c["id"], "title": c["title"], "source": c["source"]} for c in PE.kb.retrieve(text, k=3, max_chars=1500) if c["topic"] in topics][:3]


def job(params, report=lambda p, m: None):
    """Engine job "design.plan": params text, design, rooms [{id, name, type}], history, optionally intent (skips the model)."""
    rooms = [r for r in params.get("rooms") or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    design = params.get("design")
    if design is not None:
        DS.validate(design)
    model, warnings = None, []
    text = params.get("text")
    pe = PE.parse(text) if isinstance(text, str) else {"edits": [], "rest": ""}
    if isinstance(params.get("intent"), dict):
        intent_, problems = I.clean(params["intent"], rooms)
        if intent_ is None or problems:
            raise ValueError("intent: " + "; ".join(problems))
        if isinstance(params["intent"].get("adjust"), list):
            pe = {"edits": [e for e in params["intent"]["adjust"] if isinstance(e, dict)], "rest": ""}
    else:
        report(0.1, "reading the request (local AI)")
        lib = _library(params.get("library"))
        rest = pe["rest"] if pe["edits"] else text
        ruled = None if pe["edits"] or not isinstance(text, str) else AW.rule_add(text, rooms, params.get("selected"))  # a plain 'add a sofa to the living room'
        if ruled:  # read by rule: the same words always give the same plan and the model cannot invent a redesign round them
            intent_, model, warnings = ruled[0], "rules", ruled[1]
        elif pe["edits"] and not re.search(r"[a-z]{4,}", re.sub(r"\b(make|put|keep|set|the|room|please|also|with|them|all|house|this|that)\b", " ", rest or "")):
            # only piece edits ("make the bed 200 mm wider"): read by rule, no model call
            intent_, model = {"expressible": True, "scope": [], "style": None, "concept": None, "mood": [], "variation": "none", "asks": [], "avoid": [], "unclear": []}, "rules"
            warnings = ["read by rule: a change to a piece that stands in the room"]
        else:
            r = I.read_intent(rest if pe["edits"] else text, rooms, design, params.get("history") or [], params.get("model"), params.get("selected"), lib)
            intent_, model, warnings = r["intent"], r["model"], r["warnings"]
        if pe["edits"] and not intent_.get("scope"):
            intent_ = dict(intent_, scope=PE.resolve_scope(text, rooms, params.get("selected")))
        if pe["edits"]:
            intent_ = dict(intent_, expressible=True)
    if pe["edits"]:
        intent_ = dict(intent_, adjust=pe["edits"])
    panel = _headboard_panel(text)
    if panel and not intent_.get("headboard_panel"):
        intent_ = dict(intent_, headboard_panel=panel, expressible=True)
        if not intent_.get("scope"):
            intent_ = dict(intent_, scope=PE.resolve_scope(text, rooms, params.get("selected")))
    if wants_options(params.get("text")) and intent_.get("scope") and intent_.get("expressible") is False \
            and not LAYOUT_RE.search(str(params.get("text")).lower()):  # options for moving a wall stay a layout request
        intent_ = dict(intent_, expressible=True)  # 'give me 3 options for the master bedroom' is a design request
        warnings = list(warnings) + ["read as a request for design options"]
    report(0.7, "planning")
    mats = [m for m in params.get("materials") or [] if isinstance(m, str) and 1 <= len(m) <= 80][:400]  # the model's own materials
    lib = _library(params.get("library"))  # the owner's own library, compact: [{id: skp:... | mat:..., name, kind}]
    plan = make_plan(intent_, design, rooms, mats, lib)
    plan["rules"] = _rules_followed(text)
    n = params["options"] if isinstance(params.get("options"), int) else wants_options(params.get("text"))
    plan["options"] = options(intent_, design, rooms, min(max(n, 0), 4), plan, mats, lib) if n else []
    return {"intent": intent_, "plan": plan, "before_after": plan["before_after"], "model": model, "warnings": warnings, "applied": False}
