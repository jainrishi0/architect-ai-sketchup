"""AI5: a reference image (a room or one piece of furniture) read by the local vision model and turned into a design.

    read(image, kind="room" | "furniture")      -> {reading, model}: what the image shows, as a fixed form
    room_design(reading, design, target, pal)    -> {design, applied, not_applied}: design-spec edits for a room / type / house
    furniture_spec(reading, pal)                 -> {template, params, style, notes}: a generator spec for the piece

Trust boundary, as for llm.py: the model answers in a JSON schema whose values are enums of what the engine knows; the
answer is cleaned again here and every design edit passes design_spec.validate. Colours never come from the model: they
are measured from the image's pixels (reference.palette), and finishes are chosen from the engine's finishes by colour
within the material the model saw. Sizes never come from the image: the plan's dimensions and the standards win.

Privacy: only Ollama on this computer is called (llm._base), so a client's photo never leaves it.
"""

import base64
import copy
import os

from . import concepts as C
from . import design_spec as DS
from . import llm
from .furniture.finishes import FINISHES
from .furniture.styles import STYLES

VISION_MODELS = ("qwen2.5vl:7b", "qwen2.5vl:3b", "llava:13b", "llava:7b")
MAX_BYTES = 15 * 1024 * 1024
IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

FLOORS = ("wood_planks", "herringbone", "chevron", "marble", "stone_tile", "ceramic_tile", "terrazzo", "concrete", "carpet")
WALLS = ("paint", "wallpaper", "wood_panels", "fluted_panels", "mouldings", "stone", "wainscot", "niche_shelves",
         "upholstered_panels", "brick")
CEILINGS = ("flat", "false", "cove", "island", "beams", "slats")
TONES = ("light", "mid", "dark")
FEATURE = ("bed_wall", "tv_wall", "sofa_wall", "dining_wall", "none")
PIECES = ("sofa", "armchair", "bed", "bedside", "coffee_table", "side_table", "console", "dining_table", "dining_chair",
          "desk", "office_chair", "tv_unit", "wardrobe", "bookcase", "bench", "floor_lamp", "table_lamp", "pendant", "rug",
          "plant", "art")
ARMS = ("track", "rounded", "none")
LEGS = ("tapered_round", "tapered_square", "block", "turned", "metal_round", "splayed", "pedestal", "plinth", "hidden")
SHAPES = ("rectangular", "round", "oval", "curved")
MATERIALS = ("fabric", "boucle", "velvet", "leather", "wood_light", "wood_dark", "metal_black", "brass", "stone", "glass", "rattan")
LIGHTS = ("downlights", "cove", "track", "pendant", "chandelier", "floor_lamp", "table_lamp", "wall_light")
PARTITION = {"type": ("none", "glass", "timber", "slats"), "glass": ("clear", "fluted", "frosted"),
             "frame": ("black_metal", "brass", "wood_light", "wood_dark"), "door": ("none", "hinged", "sliding", "open")}  # AI7-M3

ROOM_SCHEMA = {"type": "object", "required": ["room_type", "style", "floor", "walls", "ceiling", "feature_wall", "furniture", "lighting"],
               "properties": {
                   "room_type": {"type": "string", "enum": list(DS.ROOM_TYPES)},
                   "style": {"type": "string", "enum": list(STYLES)},
                   "concept": {"type": ["string", "null"], "enum": list(C.CONCEPTS) + [None]},
                   "floor": {"type": "object", "required": ["material", "tone"], "properties": {
                       "material": {"type": "string", "enum": list(FLOORS)}, "tone": {"type": "string", "enum": list(TONES)}}},
                   "walls": {"type": "object", "required": ["treatment", "tone"], "properties": {
                       "treatment": {"type": "string", "enum": list(WALLS)}, "tone": {"type": "string", "enum": list(TONES)}}},
                   "ceiling": {"type": "object", "required": ["type"], "properties": {
                       "type": {"type": "string", "enum": list(CEILINGS)}, "tone": {"type": "string", "enum": list(TONES)}}},
                   "feature_wall": {"type": "object", "required": ["where", "treatment"], "properties": {
                       "where": {"type": "string", "enum": list(FEATURE)}, "treatment": {"type": "string", "enum": list(WALLS)}}},
                   "furniture": {"type": "array", "maxItems": 20, "items": {"type": "object", "required": ["piece"], "properties": {
                       "piece": {"type": "string", "enum": list(PIECES)}, "arm": {"type": "string", "enum": list(ARMS)},
                       "legs": {"type": "string", "enum": list(LEGS)}, "shape": {"type": "string", "enum": list(SHAPES)},
                       "material": {"type": "string", "enum": list(MATERIALS)}, "tone": {"type": "string", "enum": list(TONES)}}}},
                   "lighting": {"type": "array", "items": {"type": "string", "enum": list(LIGHTS)}},
                   "partition": {"type": "object", "properties": {k: {"type": "string", "enum": list(v)} for k, v in PARTITION.items()}},
                   "notes": {"type": "string"}}}
PIECE_SCHEMA = {"type": "object", "required": ["piece", "material", "tone"], "properties": {
    "piece": {"type": "string", "enum": list(PIECES)}, "style": {"type": "string", "enum": list(STYLES)},
    "arm": {"type": "string", "enum": list(ARMS)}, "legs": {"type": "string", "enum": list(LEGS)},
    "shape": {"type": "string", "enum": list(SHAPES)}, "headboard": {"type": "string", "enum": ["panel", "upholstered", "curved", "none"]},
    "material": {"type": "string", "enum": list(MATERIALS)}, "frame": {"type": "string", "enum": list(MATERIALS)},
    "tone": {"type": "string", "enum": list(TONES)}, "notes": {"type": "string"}}}

ROOM_PROMPT = ("You are an interior designer reading a reference photo of a room. Fill the form with what the photo shows, "
               "using only the listed values. style: the furniture style it reads as. concept: the closest whole-house concept, "
               "or null if none is close. floor / walls / ceiling: the main surface and its tone. feature_wall: the one wall the "
               "design is built around and its treatment, or none. furniture: each main piece you can see, with its form. "
               "lighting: every kind of light visible. partition: a glass, glazed timber or slatted screen dividing the space, "
               "its glass, frame and door, or type none. Do not guess sizes or colours; describe only what is visible.")
PIECE_PROMPT = ("You are a furniture designer reading a reference photo of one piece of furniture. Fill the form with its "
                "type, style, arm and leg form, shape, headboard (beds), main material and frame material, and tone, using "
                "only the listed values. Describe only what is visible; never invent sizes.")


def status():
    """{available, model, models}: the vision model this computer has (None when none is installed)."""
    s = llm.status()
    model = next((m for m in VISION_MODELS if m in s.get("models", [])), None)
    return {"available": s.get("available", False), "model": model, "models": s.get("models", []),
            "note": None if model else f"install one of {', '.join(VISION_MODELS)} (ollama pull qwen2.5vl:7b) to read images"}


def _image(image):
    """Base64 of an image file (or base64 passed in), checked for type and size."""
    if isinstance(image, (bytes, bytearray)):
        data = bytes(image)
    elif isinstance(image, str) and os.path.isfile(image):
        if not image.lower().endswith(IMAGE_TYPES):
            raise ValueError(f"image: one of {', '.join(IMAGE_TYPES)}")
        with open(image, "rb") as f:
            data = f.read()
    elif isinstance(image, str) and len(image) > 100:
        data = base64.b64decode(image, validate=True)
    else:
        raise ValueError("image: a file path, bytes or base64")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("image: up to 15 MB")
    if not (data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"RIFF" or data[:2] == b"BM"):
        raise ValueError("image: not a JPEG, PNG, WebP or BMP file")
    return base64.b64encode(data).decode("ascii")


def read(image, kind="room", model=None):
    """The image read by the local vision model into ROOM_SCHEMA / PIECE_SCHEMA, cleaned. Returns {reading, model}."""
    if kind not in ("room", "furniture"):
        raise ValueError("kind: room or furniture")
    model = model or status()["model"]
    if not model:
        raise RuntimeError("no local vision model: start Ollama and install qwen2.5vl:7b")
    schema, prompt = (ROOM_SCHEMA, ROOM_PROMPT) if kind == "room" else (PIECE_SCHEMA, PIECE_PROMPT)
    r = llm._post("/api/chat", {"model": model, "stream": False, "format": schema, "options": {"temperature": 0, "seed": 7},
                                "messages": [{"role": "user", "content": prompt, "images": [_image(image)]}]})
    import json
    text = (r.get("message") or {}).get("content", "")
    try:
        out = json.loads(text)
    except ValueError as e:
        raise ValueError(f"the vision model did not answer in JSON: {text[:200]!r}") from e
    return {"reading": clean(out, kind), "model": model}


def _pick(v, allowed, default=None):
    return v if v in allowed else default


def clean(out, kind="room"):
    """The model's answer reduced to known values (anything else is dropped, never repaired by guesswork)."""
    if not isinstance(out, dict):
        raise ValueError("the vision model's reading is not a form")

    def piece(p):
        if not isinstance(p, dict) or p.get("piece") not in PIECES:
            return None
        return {"piece": p["piece"], "arm": _pick(p.get("arm"), ARMS), "legs": _pick(p.get("legs"), LEGS), "shape": _pick(p.get("shape"), SHAPES),
                "material": _pick(p.get("material"), MATERIALS), "tone": _pick(p.get("tone"), TONES)}
    if kind == "furniture":
        p = piece(out)
        if not p:
            raise ValueError("the vision model did not name a piece of furniture")
        return {**p, "style": _pick(out.get("style"), STYLES), "frame": _pick(out.get("frame"), MATERIALS),
                "headboard": _pick(out.get("headboard"), ("panel", "upholstered", "curved", "none")), "notes": str(out.get("notes") or "")[:300]}
    sec = lambda k: out.get(k) if isinstance(out.get(k), dict) else {}  # noqa: E731
    return {"room_type": _pick(out.get("room_type"), DS.ROOM_TYPES, "room"), "style": _pick(out.get("style"), STYLES),
            "concept": _pick(out.get("concept"), C.CONCEPTS),
            "floor": {"material": _pick(sec("floor").get("material"), FLOORS), "tone": _pick(sec("floor").get("tone"), TONES)},
            "walls": {"treatment": _pick(sec("walls").get("treatment"), WALLS), "tone": _pick(sec("walls").get("tone"), TONES)},
            "ceiling": {"type": _pick(sec("ceiling").get("type"), CEILINGS), "tone": _pick(sec("ceiling").get("tone"), TONES)},
            "feature_wall": {"where": _pick(sec("feature_wall").get("where"), FEATURE, "none"),
                             "treatment": _pick(sec("feature_wall").get("treatment"), WALLS)},
            "furniture": [p for p in (piece(x) for x in (out.get("furniture") or [])[:20]) if p],
            "lighting": sorted({x for x in out.get("lighting") or [] if x in LIGHTS}),
            "partition": {k: _pick(sec("partition").get(k), v) for k, v in PARTITION.items()} if _pick(sec("partition").get("type"), PARTITION["type"], "none") != "none" else None,
            "notes": str(out.get("notes") or "")[:300]}


# ---- from a reading to finishes, panels, ceilings ---------------------------------------------------------------------
FLOOR_CATEGORY = {"wood_planks": ("Wood", "Laminate"), "herringbone": ("Wood", "Laminate"), "chevron": ("Wood", "Laminate"), "marble": ("Stone",), "stone_tile": ("Stone", "Tile"),
                  "ceramic_tile": ("Tile",), "terrazzo": ("Stone", "Tile"), "concrete": ("Concrete", "Plaster"), "carpet": ("Fabric",)}
WALL_CATEGORY = {"paint": ("Paint",), "wallpaper": ("Wallpaper",), "stone": ("Stone",), "brick": ("Masonry",), "wood_panels": ("Wood",),
                 "fluted_panels": ("Wood",), "mouldings": ("Paint",), "wainscot": ("Paint",), "niche_shelves": ("Paint",),
                 "upholstered_panels": ("Fabric",)}
PANELS = {"mouldings": "neoclassical", "upholstered_panels": "art_deco", "wainscot": "wainscot", "niche_shelves": "niche",
          "wood_panels": "niche", "fluted_panels": "niche"}
CEILING = {"flat": {"type": "flat"}, "false": {"type": "false", "drop_mm": 120},
           "cove": {"type": "cove", "width_mm": 420, "drop_mm": 220}, "island": {"type": "cove", "width_mm": 420, "drop_mm": 220},
           "slats": {"type": "false", "drop_mm": 120, "feature": "slats", "feature_finish": "oak"},
           "beams": {"type": "flat", "feature": "beams", "feature_finish": "walnut"}}  # AI7-M1
TONE_L = {"light": 82, "mid": 58, "dark": 32}  # CIELAB lightness a tone stands for, when no pixel colour is given


def _lab(rgb):
    from .reference import lab
    return lab([rgb])[0]


def _finish(categories, rgb=None, tone=None, pool=None):
    """The engine finish in these categories closest to the measured colour (or, without one, to the tone's lightness)."""
    ids = [f for f, m in FINISHES.items() if m.get("category") in categories and (pool is None or f in pool)
           and "_ext" not in f and "exterior" not in m.get("name", "").lower()]  # interiors only
    if not ids:
        return None
    if rgb is not None:
        t = _lab(rgb)
        return min(ids, key=lambda f: float(((_lab(FINISHES[f]["color"]) - t) ** 2).sum()))
    if tone in TONE_L:
        return min(ids, key=lambda f: abs(float(_lab(FINISHES[f]["color"])[0]) - TONE_L[tone]))
    return None


def _surface_colour(pal, tone, used=()):
    """The palette colour for a surface of this tone: the largest-share colour whose lightness matches it."""
    if not pal:
        return None
    lo, hi = {"light": (68, 101), "mid": (40, 75), "dark": (0, 48)}.get(tone, (0, 101))
    fits = [c for c in pal if lo <= float(_lab(c["rgb"])[0]) < hi and tuple(c["rgb"]) not in used]
    return max(fits, key=lambda c: c["share"])["rgb"] if fits else None


def room_design(reading, design=None, target="house", pal=None):
    """Design-spec edits from a room reading. target: "house", "type:<room type>" or "room:<id>". Returns
    {design, applied, not_applied}; every edit is validated, and what the engine cannot express is listed, not forced."""
    from .instructions import _set
    d = DS.complete(design)
    applied, missed = [], []
    if target == "house":
        tgts = [("type", t) for t in ("living", "dining", "hall", "landing", "study", "bedroom", "room")]
        if reading.get("concept"):
            d = DS.complete(C.apply(reading["concept"], d))
            applied.append(f"house: {C.CONCEPTS[reading['concept']]['name']} concept")
    else:
        kind, _, key = target.partition(":")
        if kind not in ("type", "room") or not key:
            raise ValueError("target: house, type:<room type> or room:<id>")
        tgts = [(kind, key)]
    edits = []
    if reading.get("style"):
        edits.append(("style", reading["style"], f"furniture style {reading['style']}"))
    fl, wl = reading.get("floor") or {}, reading.get("walls") or {}
    used = set()
    frgb = _surface_colour(pal, fl.get("tone"))
    if frgb:
        used.add(tuple(frgb))
    f_id = _finish(FLOOR_CATEGORY.get(fl.get("material"), ()), frgb, fl.get("tone"))
    if f_id:
        edits.append(("floor", f_id, f"floor {FINISHES[f_id]['name'][3:]} ({fl['material']}, {fl.get('tone')})"))
    elif fl.get("material"):
        missed.append(f"floor {fl['material']}: no engine finish of that kind")
    if fl.get("material") in ("herringbone", "chevron"):  # AI7-M2 / M4: laid as real planks
        edits.append(("floor_pattern", fl["material"], f"{fl['material']} pattern"))
    w_id = _finish(WALL_CATEGORY.get(wl.get("treatment"), ()), _surface_colour(pal, wl.get("tone"), used), wl.get("tone"))
    if w_id:
        edits.append(("walls", w_id, f"walls {FINISHES[w_id]['name'][3:]} ({wl['treatment']}, {wl.get('tone')})"))
    elif wl.get("treatment"):
        missed.append(f"walls {wl['treatment']}: no engine finish of that kind")
    feat = (reading.get("feature_wall") or {}).get("treatment")
    panel = PANELS.get(feat) or PANELS.get(wl.get("treatment"))
    if feat and not PANELS.get(feat) and (reading.get("feature_wall") or {}).get("where") not in (None, "none"):
        ff = _finish(WALL_CATEGORY.get(feat, ()), None, "dark" if wl.get("tone") != "dark" else "light")  # contrast with the walls
        if ff:  # AI7-M5: a feature wall in its own finish (the photo cannot say which side: the room's longest wall)
            edits.append(("wall_feature", {"side": "longest", "finish": ff}, f"feature wall {FINISHES[ff]['name'][3:]} ({feat}, longest wall)"))
    if panel:
        edits.append(("panels", panel, f"panelling {panel} (from {feat or wl.get('treatment')})"))
    ct = (reading.get("ceiling") or {}).get("type")
    if ct in CEILING:
        edits.append(("ceiling", copy.deepcopy(CEILING[ct]), f"{ct} ceiling" + (" (built as a cove; an island raft where a cove cannot run)" if ct == "island" else "")))
    elif ct:
        missed.append(f"{ct} ceiling: not built yet")
    lights = set(reading.get("lighting") or [])
    if lights:  # what the photo shows lit: pendants (or a chandelier), a track, wall lights; a grid only if it shows downlights
        lt = {"downlights": "grid" if "downlights" in lights else "few", "pendants": bool(lights & {"pendant", "chandelier"}),
              "track": "track" in lights, "wall_lights": "wall_light" in lights}
        edits.append(("lighting", lt, "lighting " + ", ".join(f"{k} {v}" if isinstance(v, str) else k for k, v in lt.items() if v)))
        if lights & {"floor_lamp", "table_lamp"}:
            missed.append("floor and table lamps: placed with the furniture by the room's own rules (the model library)")
    for field, value, label in edits:
        trial = copy.deepcopy(d)
        for t in tgts:
            _set(trial, t, field, value)
        try:
            DS.validate({k: v for k, v in trial.items() if k != "concept"} | ({"concept": trial["concept"]} if trial.get("concept") else {}))
        except ValueError as e:
            missed.append(f"{label}: {e}")
            continue
        d = trial
        applied.append(f"{target}: {label}")
    part = partition_spec(reading)
    if part:  # a plan element: it needs the two rooms it divides, so it is offered as a plan edit, not forced
        missed.append(f"{part['phrase']}: a plan change; add it in Plan edit (\"{part['phrase']} between <this room> and <the next room>\")")
    return {"design": d, "applied": applied, "not_applied": missed, "partition": part}


def partition_spec(reading):
    """AI7-M3: the partition a room photo shows, as a partitions.py spec and the plan-edit phrase that builds it (or None)."""
    r = reading.get("partition") or {}
    if r.get("type") in (None, "none"):
        return None
    spec = {"type": r["type"], "door": None if r.get("door") in (None, "none") else r["door"]}
    if spec["type"] == "slats" and spec["door"] in ("hinged", "sliding"):
        spec["door"] = "open"
    if r.get("glass") in ("fluted", "frosted") and spec["type"] != "slats":
        spec["glass"] = r["glass"] + "_glass"
    fr = {"black_metal": "black_metal", "brass": "brass", "wood_light": "oak", "wood_dark": "walnut"}.get(r.get("frame"))
    if fr and (spec["type"] == "glass") == (fr in ("black_metal", "brass")):
        spec["frame"] = fr
    phrase = " ".join(w for w in ((spec.get("frame") or "").replace("_metal", ""),
                                  (spec.get("glass") or "").replace("_glass", ""),
                                  {"glass": "glass partition", "timber": "timber glass partition", "slats": "slatted screen"}[spec["type"]],
                                  {"hinged": "with a door", "sliding": "with a sliding door", "open": "with a walkway"}.get(spec["door"], "")) if w)
    return {"spec": spec, "phrase": phrase}


# ---- from a reading to a furniture generator ----------------------------------------------------------------------------
TEMPLATE = {"sofa": "sofa_straight", "armchair": "armchair", "bed": "bed", "bedside": "bedside", "coffee_table": "coffee_table",
            "side_table": "coffee_table", "console": "coffee_table", "dining_table": "dining_table", "dining_chair": "dining_chair",
            "desk": "desk", "office_chair": "office_chair", "tv_unit": "tv_unit", "wardrobe": "wardrobe", "bookcase": "bookcase",
            "dresser": "dresser", "kitchen_base": "kitchen_base", "kitchen_wall": "kitchen_wall"}  # W4: casework kinds beyond the schema enum come from from_reading
FABRICS = {"fabric": ("Fabric",), "boucle": ("Fabric",), "velvet": ("Fabric",), "leather": ("Leather",)}
SOLIDS = {"wood_light": ("Wood",), "wood_dark": ("Wood",), "metal_black": ("Metal",), "brass": ("Metal",), "stone": ("Stone",),
          "glass": ("Glass",), "rattan": ("Wood",)}
FIXED = {"boucle": "fabric_boucle", "brass": "brass", "metal_black": "black_metal", "glass": "clear_glass"}
LEG_MAP = {"splayed": "tapered_round", "pedestal": "pedestal", "plinth": "none", "hidden": "none"}


def _material(word, tone, rgb=None):
    if word in FIXED:
        return FIXED[word]
    cats = FABRICS.get(word) or SOLIDS.get(word)
    if not cats:
        return None
    if word in ("wood_light", "wood_dark") and rgb is None:
        tone = "light" if word == "wood_light" else "dark"
    return _finish(cats, rgb, tone)


def furniture_spec(reading, pal=None):
    """{template, params, style, notes} for a furniture reading: the generator and the parameters the photo implies.
    Sizes are left to the generator's standards (or to the planned slot)."""
    piece = reading.get("piece")
    template = "sofa_curved" if piece == "sofa" and reading.get("shape") == "curved" else TEMPLATE.get(piece)
    if not template:
        raise ValueError(f"{piece}: no generator for this piece yet (lamps, plants, rugs and art come from the model library)")
    from .furniture.catalog import catalog
    fields = {f["key"]: f for t in catalog()["templates"] if t["id"] == template for f in t["fields"]}
    params, notes = {}, []

    def choose(key, value, label):
        f = fields.get(key)
        if not f or value is None:
            return
        if f["choices"] and value not in f["choices"]:
            notes.append(f"{label} {value}: not offered by the {template} generator")
            return
        params[key] = value
    choose("arm_style", reading.get("arm"), "arm")
    legs = LEG_MAP.get(reading.get("legs"), reading.get("legs"))
    choose("leg_style", legs, "legs")
    if reading.get("legs") == "splayed":
        notes.append("splayed legs: built as tapered round legs")
    if piece in ("dining_table",):
        choose("shape", "round" if reading.get("shape") == "round" else "oval" if reading.get("shape") == "oval" else "rectangular" if reading.get("shape") else None, "shape")
    if piece == "bed":
        choose("headboard", reading.get("headboard"), "headboard")
        if reading.get("material") in FABRICS:
            choose("bed_type", "upholstered", "bed type")

    rgb = max(pal, key=lambda c: c["share"])["rgb"] if pal else None
    main = _material(reading.get("material"), reading.get("tone"), rgb)
    frame = _material(reading.get("frame"), None)
    if main:
        key = "material_fabric" if reading.get("material") in FABRICS else "material_top" if piece.endswith("table") or piece in ("desk", "console") else "material_shutter"
        params[key] = main
        if piece == "bed":
            params["material_headboard"] = params["material_frame"] = main
    if frame:
        params["material_legs" if piece in ("sofa", "armchair", "coffee_table", "side_table", "dining_table", "dining_chair") else "material_frame"] = frame
    unknown = []
    if template in ("wardrobe", "bookcase", "tv_unit", "dresser", "bedside", "kitchen_base", "kitchen_wall", "bed", "desk"):
        from .furniture import from_reading as FR  # W4: sections, shutters / drawers / shelves counts, door style, finish, W / D / H
        unknown = FR.extend(reading, template, params, notes)
    return {"template": template, "params": params, "style": reading.get("style"), "notes": notes, "unknown": unknown}
