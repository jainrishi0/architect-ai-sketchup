"""AI5: AI Design, reference images to an editable design for a selected room, wall or piece of furniture.

    roles(text, n)                                   -> {image index: {roles}} read from the user's words
    compose(readings, roles, pals)                   -> {reading, sources, conflicts, notes}: one coherent reading
    alternatives(readings, roles, pals, room, design, scope) -> [{key, title, design, applied, not_applied, changes, why}]
    furniture(reading, pal, dims)                    -> {spec, needs}: a generator spec, and the sizes still to confirm
    assistant(context, message)                      -> {action, ...}: the mini assistant's next step

Division of work (the owner's master command): the vision model only *reads* each image into a fixed form
(vision.read); this module decides which image contributes what, resolves conflicts by the user's words, adapts the
result to the selected room (its size, use, height), and turns it into design-spec edits through vision.room_design,
so every change passes design_spec.validate and is built by the deterministic geometry engine. Sizes never come from
a photo: they come from the room, the standards, or the user (and estimated ones are labelled as such).
"""

import copy
import hashlib
import json
import os
import re

from . import design_spec as DS
from . import vision as V

ROLE_WORDS = {"ceiling": ("ceiling", "false ceiling", "cove", "tray"),
              "walls": ("wall", "walls", "panel", "panels", "panelling", "paneling", "cladding", "wallpaper", "fluted", "moulding",
                        "moldings", "mouldings", "feature wall"),
              "floor": ("floor", "flooring", "tiles", "marble floor", "parquet"),
              "furniture": ("furniture", "sofa", "bed", "chairs", "style", "furniture style"),
              "palette": ("colour", "color", "colours", "colors", "palette", "tones", "colour palette", "color palette"),
              "lighting": ("light", "lights", "lighting", "lamps", "pendant"),
              "layout": ("layout", "arrangement", "furniture arrangement")}
ALL = set(ROLE_WORDS)
ORDINALS = {"first": 0, "1st": 0, "one": 0, "second": 1, "2nd": 1, "two": 1, "third": 2, "3rd": 2, "three": 2, "fourth": 3,
            "4th": 3, "four": 3, "fifth": 4, "5th": 4, "five": 4, "sixth": 5, "6th": 5, "six": 5, "last": -1}
FIELD_ROLE = {"style": "furniture", "floor": "floor", "walls": "walls", "feature_wall": "walls", "ceiling": "ceiling",
              "lighting": "lighting", "furniture": "furniture", "concept": "furniture"}
CACHE = os.path.join(os.path.expanduser("~"), "AppData", "Local", "ArchitectAI", "reference_cache")


# ---- which image contributes what -----------------------------------------------------------------------------------
def roles(text, n):
    """{image index: roles} from the user's words: "take the ceiling from the first image, the wall panelling from the
    second, the furniture style from the third and the colour palette from the fourth"; "mix the second and third";
    "use image 2 for the walls". Images the words do not mention contribute everything (they are merged)."""
    low = " " + re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()) + " "
    out = {}
    # clauses: "<role words> from the <ordinal> (image|photo|reference)" or "the <ordinal> image's <role>" or "image 2 for the walls"
    clauses = re.split(r"\b(?:and|then|also|but)\b|,|;", (text or "").lower())
    for c in clauses:
        c = " " + re.sub(r"[^a-z0-9 ]+", " ", c) + " "
        idx = None
        m = re.search(r"\b(image|photo|picture|reference|ref|pic)\s*(\d+)\b", c)
        if m:
            idx = int(m.group(2)) - 1
        else:
            m = re.search(r"\b(" + "|".join(ORDINALS) + r")\b(\s+(image|photo|picture|reference|ref|one|pic))?", c)
            if m and (m.group(2) or re.search(r"\bfrom\b|\bof\b|\buse\b|\btake\b", c)):
                idx = ORDINALS[m.group(1)]
        if idx is None:
            continue
        idx = idx % n if idx < 0 else idx
        if not 0 <= idx < n:
            continue
        got = {r for r, words in ROLE_WORDS.items() if any(f" {w} " in c for w in words)}
        if got:
            out.setdefault(idx, set()).update(got)
    m = re.search(r"\b(mix|combine|blend|merge)\b(.*)", low)
    if m:
        for w, i in ORDINALS.items():
            if re.search(rf"\b{w}\b", m.group(2)) and 0 <= (i % n if i < 0 else i) < n:
                out.setdefault(i % n if i < 0 else i, set()).update(ALL)
        for d in re.findall(r"\b(\d)\b", m.group(2)):
            if 0 < int(d) <= n:
                out.setdefault(int(d) - 1, set()).update(ALL)
    named = bool(out)
    rest = re.search(r"\b(the rest|everything else|the others|other images)\b", low)
    for i in range(n):  # an image the words never mention: everything (merged) when no image was named, else unused
        out.setdefault(i, set(ALL) if not named or rest else set())
    return out


def _confidence(reading, role):
    """How much an image says about a role (0..1): an image with no visible ceiling says little about ceilings."""
    if role == "ceiling":
        return 0.0 if not (reading.get("ceiling") or {}).get("type") else 0.6 if reading["ceiling"]["type"] == "flat" else 1.0
    if role == "walls":
        w = reading.get("walls") or {}
        f = reading.get("feature_wall") or {}
        return 1.0 if f.get("treatment") and f["treatment"] != "paint" else 0.7 if w.get("treatment") and w["treatment"] != "paint" else 0.4 if w.get("treatment") else 0.0
    if role == "floor":
        return 0.9 if (reading.get("floor") or {}).get("material") else 0.0
    if role == "furniture":
        return min(1.0, 0.3 + 0.15 * len(reading.get("furniture") or [])) if reading.get("style") else 0.0
    if role == "lighting":
        return min(1.0, 0.3 * len(reading.get("lighting") or []))
    return 0.5


def compose(readings, roles_, pals=None):
    """One reading made of the images' contributions. For each part (ceiling, walls, floor, furniture style, lighting,
    palette) the image the user named wins; with two named for one part, the first named is used and the clash is
    listed; with none named, the image that shows that part most clearly (its confidence) is used. Returns
    {reading, palette, sources: {part: image}, conflicts, notes}."""
    n = len(readings)
    pals = pals or [None] * n
    out = {"room_type": None, "style": None, "concept": None, "floor": {}, "walls": {}, "ceiling": {}, "feature_wall": {"where": "none"},
           "furniture": [], "lighting": [], "notes": ""}
    sources, conflicts, notes = {}, [], []
    for role in ("ceiling", "walls", "floor", "furniture", "lighting", "palette"):
        named = [i for i in range(n) if role in roles_.get(i, set())]
        explicit = [i for i in named if roles_.get(i) != ALL]
        if len(explicit) > 1:
            conflicts.append(f"{role}: images {', '.join(str(i + 1) for i in explicit)} were all named; image {explicit[0] + 1} used (named first)")
        pool = explicit or named or list(range(n))
        if role == "palette":
            best = next((i for i in pool if pals[i]), None)
        else:
            if explicit and _confidence(readings[explicit[0]], role) == 0.0:  # the named image does not show it
                others = [i for i in range(n) if i not in explicit and _confidence(readings[i], role) > 0]
                if others:
                    notes.append(f"{role}: image {explicit[0] + 1} does not show a {role}; image {others[0] + 1} used instead")
                pool = others or pool
            best = max(pool, key=lambda i: (_confidence(readings[i], role), -pool.index(i)))
            if _confidence(readings[best], role) == 0.0:
                notes.append(f"{role}: no image shows it clearly; the room keeps its current {role}")
                continue
        if best is None:
            continue
        sources[role] = best
        r = readings[best]
        if role == "ceiling":
            out["ceiling"] = dict(r.get("ceiling") or {})
        elif role == "walls":
            out["walls"] = dict(r.get("walls") or {})
            out["feature_wall"] = dict(r.get("feature_wall") or {"where": "none"})
        elif role == "floor":
            out["floor"] = dict(r.get("floor") or {})
        elif role == "furniture":
            out["style"], out["concept"], out["furniture"] = r.get("style"), r.get("concept"), list(r.get("furniture") or [])
            out["room_type"] = r.get("room_type")
        elif role == "lighting":
            out["lighting"] = list(r.get("lighting") or [])
    pal = pals[sources["palette"]] if "palette" in sources else None
    types = {r.get("room_type") for r in readings if r.get("room_type")}
    if len(types) > 1:
        notes.append(f"the references show different rooms ({', '.join(sorted(types))}): only their surfaces and styles are used")
    return {"reading": out, "palette": pal, "sources": {k: v + 1 for k, v in sources.items()}, "conflicts": conflicts, "notes": notes}


# ---- three alternatives, adapted to the actual room -----------------------------------------------------------------
WET = ("bathroom", "kitchen", "utility")
TONE_UP = {"dark": "mid", "mid": "light", "light": "light"}


def _adapt(reading, room):
    """The reading fitted to the user's room: what a reference's bigger, higher or drier room allows and this one
    does not. Returns (reading, reasons)."""
    r, why = copy.deepcopy(reading), []
    area, kind, height = room.get("area_m2") or 0, room.get("type"), room.get("height_mm") or 3000
    if area and area < 12 and (r.get("walls") or {}).get("tone") == "dark":
        r["walls"]["tone"] = "mid"
        why.append(f"walls a tone lighter: a {area:.0f} m2 room reads smaller in dark walls")
    if area and area < 12 and (r.get("feature_wall") or {}).get("treatment") in ("niche_shelves", "wood_panels", "fluted_panels"):
        r["feature_wall"]["treatment"] = "wainscot"
        why.append("panelling made subtle (wainscot): a deep panelled wall would take floor space in a small room")
    if (r.get("ceiling") or {}).get("type") in ("cove", "island") and (height < 2750 or (area and area < 9)):
        r["ceiling"]["type"] = "false"
        why.append(f"a slim false ceiling instead of a cove: {height} mm high / {area:.0f} m2 leaves no room for a cove's drop")
    if kind in WET:
        if (r.get("floor") or {}).get("material") in ("wood_planks", "herringbone", "carpet"):
            r["floor"]["material"] = "stone_tile"
            why.append("stone tile instead of a wood or carpet floor: a wet room")
        if (r.get("walls") or {}).get("treatment") in ("wallpaper", "upholstered_panels", "wood_panels"):
            r["walls"]["treatment"] = "paint" if kind == "kitchen" else "stone"
            why.append("washable walls instead of paper, fabric or timber: a wet room")
    return r, why


def _creative(reading, readings, sources):
    """A bolder combination: the feature wall from the second-best image, a richer ceiling, the floor a tone darker."""
    r, why = copy.deepcopy(reading), []
    used = sources.get("walls")
    other = next((x for i, x in enumerate(readings, 1) if i != used and (x.get("feature_wall") or {}).get("treatment") not in (None, "paint")), None)
    if other:
        r["feature_wall"] = dict(other["feature_wall"])
        why.append(f"feature wall {other['feature_wall']['treatment'].replace('_', ' ')} from another reference")
    elif (r.get("feature_wall") or {}).get("treatment") in (None, "paint"):
        r["feature_wall"] = {"where": "tv_wall", "treatment": "fluted_panels"}
        why.append("a fluted feature wall added")
    if (r.get("ceiling") or {}).get("type") in (None, "flat", "false"):
        r["ceiling"] = {"type": "cove", "tone": "light"}
        why.append("a lit cove ceiling")
    fl = r.get("floor") or {}
    if fl.get("tone") == "light":
        r["floor"] = dict(fl, tone="mid")
        why.append("floor a tone deeper for contrast")
    return r, why


def changes(before, after, room_id, room_type):
    """The room's design fields that differ (what the user approves)."""
    def room_view(d):
        d = DS.complete(d)
        out = dict((d.get("types") or {}).get(room_type) or {})
        out.update((d.get("rooms") or {}).get(room_id) or {})
        return out
    b, a = room_view(before), room_view(after)
    return {k: a[k] for k in a if a.get(k) != b.get(k)}


def alternatives(readings, roles_, pals, room, design=None, scope="room"):
    """Option A closest to the references, B adapted to the actual room, C a creative combination; each a full design
    with only the selected room changed (scope "room") or only its walls (scope "wall"). Returns the list and the
    composition (sources, conflicts, notes)."""
    comp = compose(readings, roles_, pals)
    target = f"room:{room['id']}"
    base = comp["reading"]
    adapted, why_b = _adapt(base, room)
    creative, why_c = _creative(adapted, readings, comp["sources"])
    out = []
    for key, title, rd, why in (("A", "Closest to the references", base, ["as the references show it"]),
                                ("B", "Adapted to this room", adapted, why_b or ["the references already suit this room"]),
                                ("C", "A creative combination", creative, why_c)):
        if scope == "wall":  # only the wall treatment: floor, ceiling and furniture style stay
            rd = {"walls": rd.get("walls"), "feature_wall": rd.get("feature_wall")}
        r = V.room_design(rd, design, target, comp["palette"])
        out.append({"key": key, "title": title, "design": r["design"], "applied": r["applied"], "not_applied": r["not_applied"],
                    "changes": changes(design or {}, r["design"], room["id"], room.get("type")), "why": why})
    # B is the same as A when nothing needed adapting: say so rather than show a duplicate
    if out[1]["changes"] == out[0]["changes"]:
        out[1]["why"] = ["the references already suit this room: same as A"]
    return out, comp


# ---- a reading cache (the same photo is never read twice) and the project's design memory ----------------------------
def cached_read(image_path, kind="room"):
    """vision.read, cached by the image's content hash: a reference reused in another room is not read again."""
    with open(image_path, "rb") as f:
        h = hashlib.sha256(f.read()).hexdigest()
    path = os.path.join(CACHE, f"{h}_{kind}.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f) | {"cached": True}
    r = V.read(image_path, kind)
    os.makedirs(CACHE, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(r, f)
    return r


# ---- furniture from a photo: the sizes the user must confirm ----------------------------------------------------------
SIZE_FIELDS = {"sofa_straight": ("width", "depth", "seat_height"), "sofa_curved": ("width", "depth", "radius"), "armchair": ("width", "depth"), "bed": ("size",),
               "wardrobe": ("width", "depth", "height"), "bedside": ("width", "height"), "dining_table": ("length", "depth", "seats"),
               "desk": ("width", "depth", "height"), "tv_unit": ("width", "height"), "bookcase": ("width", "height", "depth"),
               "coffee_table": ("length", "depth", "height"), "dining_chair": ("seat_height",), "office_chair": ("seat_height",),
               "dresser": ("width", "height")}


def furniture(reading, pal=None, dims=None):
    """The generator spec for a furniture photo and the sizes still needed. `dims`: what the user confirmed
    ({width: 2100, ...}). Missing sizes come back in `needs` with the standard value as a suggestion, labelled as a
    standard (never as measured from the photo); the piece is built only when nothing is missing."""
    from .furniture.catalog import catalog
    spec = V.furniture_spec(reading, pal)
    t = next(x for x in catalog()["templates"] if x["id"] == spec["template"])
    fields = {f["key"]: f for f in t["fields"]}
    defaults = _defaults(spec["template"])
    dims = {k: v for k, v in (dims or {}).items() if k in fields}
    needs = []
    for k in SIZE_FIELDS.get(spec["template"], ()):
        if k in dims:
            v = dims[k]
            f = fields[k]
            if f["kind"] == "length" and not (100 <= float(v) <= 6000):
                needs.append({"key": k, "label": f["label"], "kind": f["kind"], "suggested": defaults.get(k), "why": f"{v} mm is outside 100 to 6000 mm"})
                continue
            spec["params"][k] = int(v) if f["kind"] in ("length", "int") else v
        else:
            f = fields[k]
            needs.append({"key": k, "label": f["label"], "kind": f["kind"], "choices": f.get("choices"), "suggested": defaults.get(k),
                          "why": "not measurable from a photo: the suggestion is the standard size, not the piece's"})
    return {"spec": spec, "needs": needs, "template_name": t["name"]}


def _defaults(template):
    """The generator's standard values (the suggestion offered, labelled as a standard, never as measured)."""
    try:
        from .furniture.catalog import generate
        params = generate(template, {}, lod=1)["spec"]["params"]
        return {k: v.get("value") for k, v in params.items() if isinstance(v, dict)}
    except Exception:  # noqa: BLE001  no suggestion rather than a wrong one
        return {}


# ---- the mini assistant -----------------------------------------------------------------------------------------------
LUXURY = {"ceiling": "cove", "walls": "mouldings", "feature": "upholstered_panels", "floor": ("marble", "light")}


def assistant(ctx, message):
    """The next step for one message in the AI Design workflow. `ctx`: {room, piece, references: [{roles}], memory,
    alternatives, history}. Returns {action, ...}; the caller (SketchUp) runs it through the same jobs as the panel:
        roles        new roles for the references, then recompose          {roles: {i: [..]}}
        alternatives show A / B / C again
        apply        build an alternative                                  {key}
        restyle      a reading edit (luxurious, subtle, lighter ...)       {edit: {...}, why}
        copy_to      reuse the approved design of this room in other rooms {rooms: [ids]}
        furniture    rebuild the selected piece with new params             {params}
        instruct     a plain design instruction for the room (AI4 instructions)
        ask          a question back                                       {question}
    Nothing is built here."""
    low = " " + re.sub(r"[^a-z0-9 ]+", " ", (message or "").lower()) + " "
    n = len(ctx.get("references") or [])
    room = ctx.get("room") or {}
    if n and re.search(r"\b(first|second|third|fourth|fifth|last|image|photo|mix|combine|blend)\b", low):
        r = roles(message, n)
        if any(v != ALL for v in r.values()) or re.search(r"\b(mix|combine|blend)\b", low):
            return {"action": "roles", "roles": {i: sorted(v) for i, v in r.items()},
                    "say": "; ".join(f"image {i + 1}: {', '.join(sorted(v)) or 'not used'}" for i, v in sorted(r.items()))}
    m = re.search(r"\b(reject|don t like|dont like|do not like|not)\b.*\boption\s+([abc])\b", low)
    if m:
        return {"action": "reject", "key": m.group(2).upper(), "say": f"option {m.group(2).upper()} recorded as rejected"}
    m = re.search(r"\b(approved|same|reuse|re use)\b\s+(.+?)\s*(floor|flooring|walls?|finish|panelling|paneling)?\s*$", low.strip() + " ")
    if m and (ctx.get("memory") or {}).get("finishes") and not re.search(r"\b(design|look|style)\b", low):
        hit = reuse_finish(message, (ctx.get("memory") or {}).get("finishes") or [])
        if hit:
            return {"action": "reuse_finish", **hit, "say": f"the approved {hit['name']} on the {hit['field']}"}
    if re.search(r"\b(why|explain|reason)\b", low):
        return {"action": "explain", "say": "why the design is what it is"}
    if re.search(r"\b(suggest|improve|improvement|ideas|what else|better)\b", low):
        return {"action": "suggest", "say": "improvements worth considering"}
    if re.search(r"\b(consistent|consistency|match the house|clash|check the house)\b", low):
        return {"action": "consistency", "say": "a design check across the house"}
    if re.search(r"\b(alternative|alternatives|options|show me)\b", low):
        return {"action": "alternatives", "say": "A: closest, B: adapted to this room, C: a creative combination"}
    m = re.search(r"\b(apply|build|use|go with|choose|pick)\b\s+(option\s+)?([abc])\b", low)
    if m:
        return {"action": "apply", "key": m.group(3).upper()}
    if re.search(r"\b(luxur|premium|rich|opulent|grand)", low):
        return {"action": "restyle", "edit": {"ceiling": {"type": "cove"}, "feature_wall": {"where": "bed_wall" if room.get("type") == "bedroom" else "tv_wall", "treatment": "upholstered_panels"},
                                              "walls": {"treatment": "mouldings"}, "floor": {"material": "marble", "tone": "light"}},
                "why": "more luxurious: a lit cove, moulded walls, an upholstered feature wall, a light marble floor"}
    if re.search(r"\b(subtle|softer|quieter|simpler|minimal|less busy)\b", low):
        return {"action": "restyle", "edit": {"feature_wall": {"where": "none", "treatment": "wainscot"}, "walls": {"treatment": "paint"}},
                "why": "subtler: a low wainscot instead of full panelling, plain painted walls"}
    if re.search(r"\b(lighter|brighter|airier)\b", low):
        return {"action": "restyle", "edit": {"walls": {"tone": "light"}, "floor": {"tone": "light"}}, "why": "lighter walls and floor"}
    if re.search(r"\b(darker|moodier|deeper)\b", low):
        return {"action": "restyle", "edit": {"walls": {"tone": "dark"}, "floor": {"tone": "mid"}}, "why": "darker walls, a mid floor"}
    if re.search(r"\b(same|this) (finish|design|look|style)\b.*\b(in|for|to)\b", low) or re.search(r"\bapply (it|this) to\b", low):
        rooms = [r_["id"] for r_ in ctx.get("rooms") or [] if r_["id"] != room.get("id") and (
            f" {r_['id'].lower()} " in low or (r_.get("name") and f" {r_['name'].lower()} " in low) or
            (re.search(r"\bother (bedroom|bedrooms)\b", low) and r_.get("type") == "bedroom") or
            (re.search(r"\ball (the )?(bedrooms)\b", low) and r_.get("type") == "bedroom"))]
        if not rooms:
            return {"action": "ask", "question": "Which room should get the same design? (name it, or say 'the other bedrooms')"}
        return {"action": "copy_to", "rooms": rooms, "say": f"the approved design of {room.get('id')} copied to {', '.join(rooms)}"}
    if ctx.get("piece"):
        m = re.search(r"\b(width|wide|length|long|depth|deep|height|high)\b\D{0,20}(\d{3,4})\s*(mm)?\b", low) or \
            re.search(r"\b(\d{3,4})\s*(mm)?\s*(wide|long|deep|high)\b", low)
        if m:
            g = m.groups()
            word, val = (g[0], g[1]) if not g[0].isdigit() else (g[2], g[0])
            key = {"wide": "width", "long": "length", "deep": "depth", "high": "height"}.get(word, word)
            return {"action": "furniture", "params": {key: int(val)}, "say": f"{key} {val} mm"}
        m = re.search(r"\b(leather|velvet|boucle|linen)\b", low) or re.search(r"\b(upholstery|fabric|cover)\b", low)
        if m:
            fid = {"leather": "leather_tan", "velvet": "fabric_green", "boucle": "fabric_boucle", "linen": "fabric_beige"}.get(m.group(1))
            if not fid:
                return {"action": "ask", "question": "Which upholstery? (leather, velvet, boucle or linen)"}
            return {"action": "furniture", "params": {"material_fabric": fid}, "say": f"upholstery changed to {m.group(1)}"}
    if re.search(r"\b(keep|only)\b.*\b(wall|walls)\b", low):
        return {"action": "scope", "scope": "wall", "say": "only the wall treatment will change; floor, ceiling and furniture stay"}
    if re.search(r"\b(suitable|suit|fit)\b.*\b(room|space)\b", low):
        return {"action": "apply", "key": "B", "say": "option B is the one adapted to this room"}
    if message and message.strip():
        return {"action": "instruct", "text": message, "say": "a design instruction for this room"}
    return {"action": "ask", "question": "What should change? (a reference's ceiling or walls, 'more luxurious', 'show me alternatives', a size for the selected piece)"}


def restyle(reading, edit):
    """The reading with the assistant's edit merged in (each part replaced or updated, never the whole reading)."""
    r = copy.deepcopy(reading)
    for k, v in edit.items():
        if isinstance(v, dict) and isinstance(r.get(k), dict):
            r[k] = {**r[k], **v}
        else:
            r[k] = v
    return r


# ---- what each image says, what to ask before building, what the room lacks ---------------------------------------
PART_WORDS = {"ceiling": lambda r: (r.get("ceiling") or {}).get("type"),
              "walls": lambda r: " / ".join(x for x in ((r.get("walls") or {}).get("treatment"), (r.get("feature_wall") or {}).get("treatment")) if x),
              "floor": lambda r: " ".join(x for x in ((r.get("floor") or {}).get("tone"), (r.get("floor") or {}).get("material")) if x),
              "furniture": lambda r: ", ".join([r.get("style") or ""] + [p["piece"] for p in r.get("furniture") or []]).strip(", "),
              "lighting": lambda r: ", ".join(r.get("lighting") or [])}


def analyse(readings, pals=None):
    """Per image: what it shows for each part and how clearly (0..1), its room type and its main colours: the user sees
    what each reference can contribute before choosing roles."""
    pals = pals or [None] * len(readings)
    out = []
    for i, (r, pal) in enumerate(zip(readings, pals), 1):
        parts = {k: {"shows": f(r) or None, "confidence": round(_confidence(r, k), 2)} for k, f in PART_WORDS.items()}
        colours = [{"rgb": c["rgb"], "share": round(c["share"], 2)} for c in (pal or [])[:5]]
        best = max(parts, key=lambda k: parts[k]["confidence"])
        out.append({"image": i, "room_type": r.get("room_type"), "style": r.get("style"), "parts": parts, "colours": colours,
                    "best_for": best if parts[best]["confidence"] > 0 else None})
    return out


def questions(comp, room, readings):
    """What to confirm before building: clashing references, parts no image shows, assumptions the design makes."""
    qs, assume = [], []
    for c in comp["conflicts"]:
        qs.append(c.replace("used (named first)", "used (named first): keep it, or name the other image?"))
    for n in comp["notes"]:
        if "does not show" in n:
            qs.append(n + ": is that right?")
        else:
            assume.append(n)
    if not comp.get("palette"):
        assume.append("no colours measured: the finishes follow the tones the model read (light / mid / dark)")
    assume.append(f"sizes are this room's own ({room.get('area_m2', '?')} m2, {room.get('height_mm', '?')} mm high): nothing is scaled from a photo")
    styles = {r.get("style") for r in readings if r.get("style")}
    if len(styles) > 1 and "furniture" not in comp["sources"]:
        qs.append(f"the references show different styles ({', '.join(sorted(styles))}): which should the furniture follow?")
    return {"questions": qs, "assumptions": assume}


PIECE_BLOCK = {"sofa": "sofa", "armchair": "armchair", "coffee_table": "coffee table", "side_table": "side table", "console": "console",
               "tv_unit": "tv unit", "desk": "desk", "office_chair": "office chair", "bed": "bed", "bedside": "bedside",
               "wardrobe": "wardrobe", "dining_table": "dining table", "dining_chair": "dining chair"}


def missing_pieces(reading, present):
    """The pieces the composed reference shows that the room has none of (plan block names in `present`), as the
    plan-edit words to add them; lamps, rugs, plants and art are placed by the builder's own rules."""
    have = " ".join(present)
    out = []
    for p in reading.get("furniture") or []:
        w = PIECE_BLOCK.get(p["piece"])
        if w and w.split()[0] not in have and w not in out:
            out.append(w)
    return out


def consistency(design, rooms, memory=None):
    """House-wide checks of the design: rooms of one type that disagree (style, floor), and rooms that drifted from an
    approved AI Design. Returns findings, each with the rooms concerned."""
    d = DS.complete(design)
    by_type, out = {}, []
    for r in rooms or []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        dec = DS.room(d, r["id"], r.get("type") or "room")
        by_type.setdefault(dec["type"], []).append((r["id"], dec))
    for t, lst in by_type.items():
        if t in ("bathroom", "hall", "landing", "shaft", "garage", "utility", "pantry", "wardrobe") or len(lst) < 2:
            continue
        for field in ("style", "floor"):
            vals = {}
            for rid, dec in lst:
                vals.setdefault(json.dumps(dec.get(field), sort_keys=True), []).append(rid)
            if len(vals) > 1:
                out.append({"finding": f"{t} rooms differ in {field}", "rooms": vals, "fix": f"use the same design in the other {t}s"})
    for rid, m in ((memory or {}).get("rooms") or {}).items():
        own = (d.get("rooms") or {}).get(rid) or {}
        drift = sorted(k for k, v in (m.get("changes") or {}).items() if k != "sources" and own.get(k) != v)
        if drift:
            out.append({"finding": f"{rid} no longer matches its approved AI Design ({', '.join(drift)})", "rooms": {rid: [rid]},
                        "fix": "rebuild its approved alternative"})
    return out


def explain(comp, alts):
    """Why the alternatives are what they are, in plain words."""
    lines = [f"{k}: from image {v}" for k, v in comp["sources"].items()]
    lines += comp["conflicts"] + comp["notes"]
    for a in alts:
        lines.append(f"{a['key']} ({a['title']}): " + "; ".join(a["why"]) + (f"; not built: {'; '.join(a['not_applied'])}" if a["not_applied"] else ""))
    return lines


def suggest(reading, room):
    """Improvements worth offering for this room (never applied without the user's yes)."""
    out = []
    fw = (reading.get("feature_wall") or {}).get("treatment")
    if not fw or fw == "paint":
        out.append("a feature wall (fluted or upholstered panels) behind the " + ("bed" if room.get("type") == "bedroom" else "sofa or TV"))
    if (reading.get("ceiling") or {}).get("type") in (None, "flat") and (room.get("height_mm") or 0) >= 2900 and (room.get("area_m2") or 0) >= 12:
        out.append("a lit cove ceiling: the room is high and large enough for one")
    if not set(reading.get("lighting") or []) & {"pendant", "chandelier", "wall_light"}:
        out.append("a decorative light (a pendant or a pair of wall lights) to layer the downlights")
    if (reading.get("walls") or {}).get("tone") == "dark" and (room.get("area_m2") or 99) < 12:
        out.append("lighter walls: a dark finish closes in a small room")
    return out



def reuse_finish(message, approved):
    """The approved finish the words name ("the approved walnut", "the same marble floor"), and the field it goes on."""
    from .furniture.finishes import FINISHES
    words = set(re.findall(r"[a-z]+", (message or "").lower())) - {"the", "approved", "same", "use", "reuse", "in", "on", "this", "room", "a"}
    best, score = None, 0
    for f in approved:
        if f not in FINISHES:
            continue
        name = set(re.findall(r"[a-z]+", (FINISHES[f]["name"] + " " + f.replace("_", " ")).lower()))
        sc = len(words & name)
        if sc > score:
            best, score = f, sc
    if not best:
        return None
    low = (message or "").lower()
    field = "floor" if re.search(r"\bfloor", low) else "walls" if re.search(r"\bwall|panel", low) else \
        ("floor" if FINISHES[best]["category"] in ("Tile", "Stone", "Laminate", "Concrete") else "walls")
    return {"finish": best, "field": field, "name": FINISHES[best]["name"].removeprefix("AI ")}
