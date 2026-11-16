"""AI0: the design specification. Every interior decision the house pipeline makes is data here, not code: floor, wall
and ceiling finishes, cove geometry, skirting and furniture style, per room type and per room. An AI (or a form, or the
user) changes the design only by changing this data. The engine validates it (trust boundary) and the generators build
it deterministically. With DEFAULT the house is identical, byte for byte, to the pre-AI0 output.

Every per-room value may say where it came from (SOURCES). A value marked "unresolved" is never guessed: the element
it controls is left out and listed in the build report until the user decides.
"""

import copy
import re

from .furniture.finishes import FINISHES
from .furniture.styles import STYLES

SOURCES = ("existing", "user", "recommended", "inferred", "unresolved")
ROOM_TYPES = ("living", "dining", "kitchen", "bedroom", "bathroom", "study", "hall", "landing", "garage", "shaft", "room",
              "wardrobe", "theatre", "utility", "pantry")  # walk-in wardrobe, home theatre, utility / laundry, pantry
FIELDS = ("type", "name", "floor", "walls", "ceiling", "skirting", "style", "panels", "lighting", "floor_pattern", "floor_border", "wall_feature", "rails")
LIGHTING = {"downlights": ("grid", "few", "none"), "pendants": (True, False), "track": (True, False), "wall_lights": (True, False)}
# lighting (AI5): null = the builder's own rules (a lumen-method downlight grid, pendants over a dining table, a track on a
# feature wall); a dict overrides any of: downlights grid | few (half) | none, pendants (one over the room's centre, or
# none over a dining table), track (the feature-wall track), wall_lights (a pair on the longest free wall)
from .arch_treatments import TREATMENTS as _AT  # noqa: E402
PANELS = ("neoclassical", "art_deco", "wainscot", "niche") + tuple(_AT)  # wall panelling: neoclassical = dado rail, framed lower and upper panels (mouldings);
# art_deco = the same mouldings plus one feature wall (bed head, else the longest span) of upholstered panels with metal inlays
ROOM_ID = re.compile(r"^[A-Z0-9]{1,3}-R\d{1,3}$")  # G-R1 = ground floor, room 1 (plan order)

_COVE = {"type": "cove", "width_mm": 420, "drop_mm": 220}
_FLAT = {"type": "flat"}
_WALL_TYPES = {  # the pre-AI0 PALETTE, floor map, cove rule and skirting rule, as data
    "living": "microcement", "hall": "paint_warm_white", "landing": "paint_warm_white", "dining": "sage_paint",
    "bedroom": "warm_grey_paint", "study": "sage_paint", "kitchen": "white_paint", "room": "paint_warm_white", "garage": None, "shaft": None,
    "wardrobe": "paint_warm_white", "theatre": "fabric_charcoal", "utility": "white_paint", "pantry": "white_paint",
    "bathroom": {"lower": "marble_tile", "upper": "white_paint", "split_mm": 1200},
}
DEFAULT = {
    "version": 1,
    "style": None,  # furniture construction style for the whole house (furniture/styles.py); None = template defaults
    "room_types": {k: {"floor": {"bathroom": "marble_tile", "kitchen": "terrazzo", "garage": "concrete", "shaft": "concrete",
                                 "theatre": "rug_wool", "utility": "porcelain_white", "pantry": "terrazzo"}.get(k, "parquet_oak"),
                       "walls": _WALL_TYPES[k],
                       # the theatre: a dark acoustic false ceiling over a carpeted floor
                       "ceiling": dict(_COVE) if k in ("living", "dining", "bedroom") else {"type": "false", "drop_mm": 200} if k == "theatre" else dict(_FLAT),
                       "skirting": k not in ("bathroom", "garage", "shaft", "utility"),
                       "style": None, "panels": None} for k in ROOM_TYPES},
    "rooms": {},  # per room id: any of FIELDS, plus "sources": {field: one of SOURCES}
}


def _finish(v, where):
    if v not in FINISHES:
        raise ValueError(f"{where}: unknown finish {v!r}")


def _range(v, lo, hi, where):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
        raise ValueError(f"{where}: {v!r} must be a number from {lo} to {hi}")


def _decision(field, v, where):
    if field == "type":
        if v not in ROOM_TYPES:
            raise ValueError(f"{where}: room type must be one of {', '.join(ROOM_TYPES)}")
    elif field == "name":
        if not isinstance(v, str) or not 1 <= len(v.strip()) <= 40:
            raise ValueError(f"{where}: name must be 1 to 40 characters")
    elif field == "floor":
        _finish(v, where)
    elif field == "walls":
        if v is None:
            return
        if isinstance(v, str):
            _finish(v, where)
        elif isinstance(v, dict) and set(v) == {"lower", "upper", "split_mm"}:
            _finish(v["lower"], where + ".lower")
            _finish(v["upper"], where + ".upper")
            _range(v["split_mm"], 300, 2400, where + ".split_mm")
        else:
            raise ValueError(f"{where}: a finish id, null, or {{lower, upper, split_mm}}")
    elif field == "ceiling":
        # flat: paint on the slab soffit (surface lights); false: gypsum board drop_mm below it (recessed lights);
        # cove: perimeter ring drop_mm below the soffit around a raised centre board (recessed lights)
        if not isinstance(v, dict) or v.get("type") not in ("flat", "false", "cove"):
            raise ValueError(f"{where}: ceiling type must be flat, false or cove")
        keys = {"cove": {"type", "width_mm", "drop_mm"}, "false": {"type", "drop_mm"}, "flat": {"type"}}[v["type"]]
        extra = set(v) - keys - {"feature", "feature_finish"}  # AI7: slats / baffles / beams / layered over the base type
        from .ceilings import KINDS as _CK
        if "feature" in v and v["feature"] not in _CK:
            raise ValueError(f"{where}: ceiling feature must be one of {', '.join(_CK)}")
        if "feature_finish" in v:
            _finish(v["feature_finish"], where + ".feature_finish")
        if extra:
            raise ValueError(f"{where}: unknown ceiling keys {sorted(extra)}")
        if v["type"] == "cove":
            _range(v.get("width_mm", 420), 200, 900, where + ".width_mm")
            _range(v.get("drop_mm", 220), 180, 400, where + ".drop_mm")  # below the raised centre board and its lip
        if v["type"] == "false":
            _range(v.get("drop_mm", 100), 100, 600, where + ".drop_mm")  # >= 100: void for a recessed downlight body
    elif field == "skirting":  # true (oak, bevel, 80 mm), false, or {profile, height_mm}
        if isinstance(v, dict):
            if set(v) - {"profile", "height_mm"} or v.get("profile", "bevel") not in ("flat", "bevel", "rounded"):
                raise ValueError(f"{where}: skirting profile must be flat, bevel or rounded")
            _range(v.get("height_mm", 80), 60, 200, where + ".height_mm")
        elif not isinstance(v, bool):
            raise ValueError(f"{where}: skirting is true, false or {{profile, height_mm}}")
    elif field == "panels":
        if v is not None and v not in PANELS:
            raise ValueError(f"{where}: panels must be one of {', '.join(PANELS)} or null")
    elif field == "floor_pattern":  # AI7-M2: laid as real planks (floors.py); null = laid plain
        if v is not None and v not in ("herringbone", "chevron"):
            raise ValueError(f"{where}: floor_pattern must be herringbone, chevron or null")
    elif field == "wall_feature":  # AI7-M5 (CI-010): one wall in its own finish; side N/S/E/W or the longest wall
        if v is not None:
            if not isinstance(v, dict) or v.get("side") not in ("N", "S", "E", "W", "longest") or v.get("finish") not in FINISHES:
                raise ValueError(f"{where}: wall_feature must be {{side: N|S|E|W|longest, finish}} or null")
    elif field == "rails":  # AI7-M5: a dado rail at 900 mm and / or a picture rail 300 mm under the ceiling
        if v is not None and (not isinstance(v, dict) or set(v) - {"dado", "picture"} or not all(isinstance(x, bool) for x in v.values())):
            raise ValueError(f"{where}: rails must be {{dado: bool, picture: bool}} or null")
    elif field == "floor_border":  # AI7-M4: a band of planks along the walls, mitred at the corners; null = none
        if v is not None:
            if not isinstance(v, dict) or not isinstance(v.get("width_mm"), int) or isinstance(v.get("width_mm"), bool) \
                    or not 100 <= v["width_mm"] <= 600:
                raise ValueError(f"{where}: floor_border must be {{width_mm: 100..600, finish}} or null")
            if v.get("finish") is not None and v["finish"] not in FINISHES:
                raise ValueError(f"{where}: floor_border finish {v['finish']} is not a known finish")
    elif field == "lighting":
        if v is None:
            return
        if not isinstance(v, dict) or set(v) - set(LIGHTING) or any(v[k] not in LIGHTING[k] for k in v):
            raise ValueError(f"{where}: lighting is null or {{downlights: grid|few|none, pendants, track, wall_lights: true|false}}")
    elif field == "style":
        if v is not None and v not in STYLES:
            raise ValueError(f"{where}: style must be one of {', '.join(sorted(STYLES))} or null")


# ---- AI4 NL: room-level decisions read from the owner's words (rooms only, never room types) --------------------------
# light: {kelvin: 2200..6500, level: dim | normal | bright}   (colour of every lamp in the room; level scales its target lux)
# furniture: {add: [piece], remove: [piece], use: {piece: "kind/file.skp"}}  (add: a decor piece or a main piece, built where it fits
#            or refused with the reason; remove: any piece the room was given; use: the owner's own library model that stands
#            in for the room's piece of that kind, the path below the model library folder)
# materials: {floor | walls | feature_wall: "<a SketchUp material in the model>"} (Architextures, AmbientCG, Cosmos ...)
# adjust: {piece: {delta_mm | set_mm | scale_pct: {width | length | depth | height: n}, params: {handle_style | material_*: ...}}}
#         a piece the room has is regenerated from its template with those changes and put back where it stood, or refused
#         with the reason (piece_edits.py reads the owner's words into it; ai4_furniture.adjust applies it)
AI4_ROOM = ("light", "furniture", "materials", "adjust")
LIGHT_LEVELS = ("dim", "normal", "bright")
DECOR_ADD = ("plant", "art", "mirror")
MAIN_ADD = ("bed", "sofa", "armchair", "wardrobe", "desk", "tv unit", "bedside", "dressing table", "console", "shoe rack", "bookcase",
            "side table", "coffee table", "dining table", "rug")  # = ai4_furniture.MAIN (a test keeps them equal)
ADDABLE = DECOR_ADD + MAIN_ADD
REMOVABLE = ("sofa", "armchair", "coffee table", "side table", "tv unit", "bookcase", "rug", "plant", "art", "mirror", "console",
             "dining table", "chair", "bed", "bedside", "wardrobe", "dresser", "desk", "curtains", "pendant", "wall light",
             "dressing table", "shoe rack")
USE_PIECES = ("sofa", "armchair", "bed", "bedside", "coffee table", "side table", "tv unit", "console", "dining table", "chair", "desk",
              "plant", "art", "mirror", "rug")  # pieces a model-library kind exists for (models.KINDS)
USE_FILE = re.compile(r"^(?!.*\.\.)[\w .()\-]+(/[\w .()\-]+)*\.skp$", re.I)  # kind/file.skp: never an absolute or parent path


ADJUST_AXES = ("width", "length", "depth", "height")
ADJUST_RANGE = {"delta_mm": (-3000, 3000), "set_mm": (100, 6000), "scale_pct": (-60, 200)}


def _adjust(v, where):
    from .furniture.catalog import HANDLES

    if not isinstance(v, dict) or not v:
        raise ValueError(f"{where}: {{piece: {{delta_mm | set_mm | scale_pct | params}}}}")
    for piece, a in v.items():
        if piece not in MAIN_ADD or not isinstance(a, dict) or not a or set(a) - {"delta_mm", "set_mm", "scale_pct", "params"}:
            raise ValueError(f"{where}.{piece}: a piece of {', '.join(MAIN_ADD)} with delta_mm, set_mm, scale_pct or params")
        for k, (lo, hi) in ADJUST_RANGE.items():
            for axis, n in (a.get(k) or {}).items():
                if axis not in ADJUST_AXES:
                    raise ValueError(f"{where}.{piece}.{k}: axis must be one of {', '.join(ADJUST_AXES)}")
                _range(n, lo, hi, f"{where}.{piece}.{k}.{axis}")
        for name, val in (a.get("params") or {}).items():
            if name == "handle_style":
                if val not in HANDLES:
                    raise ValueError(f"{where}.{piece}.params.handle_style: one of {', '.join(HANDLES)}")
            elif not (name.startswith("material_") and val in FINISHES):
                raise ValueError(f"{where}.{piece}.params.{name}: handle_style or material_<part> with a known finish")


def _ai4(field, v, where):
    if field == "adjust":
        _adjust(v, where)
    elif field == "light":
        if not isinstance(v, dict) or set(v) - {"kelvin", "level"} or not v:
            raise ValueError(f"{where}: light is {{kelvin: 2200..6500, level: dim|normal|bright}}")
        if "kelvin" in v:
            _range(v["kelvin"], 2200, 6500, where + ".kelvin")
        if "level" in v and v["level"] not in LIGHT_LEVELS:
            raise ValueError(f"{where}.level: one of {', '.join(LIGHT_LEVELS)}")
    elif field == "furniture":
        if not isinstance(v, dict) or set(v) - {"add", "remove", "use"}:
            raise ValueError(f"{where}: furniture is {{add: [...], remove: [...], use: {{piece: 'kind/file.skp'}}}}")
        for k, allowed in (("add", ADDABLE), ("remove", REMOVABLE)):
            if not isinstance(v.get(k, []), list) or any(x not in allowed for x in v.get(k, [])):
                raise ValueError(f"{where}.{k}: a list of {', '.join(allowed)}")
        use = v.get("use", {})
        if not isinstance(use, dict) or any(p not in USE_PIECES or not isinstance(f, str) or not USE_FILE.match(f) for p, f in use.items()):
            raise ValueError(f"{where}.use: {{piece: 'kind/file.skp' (a model of your library)}} for a piece of {', '.join(USE_PIECES)}")
    elif field == "materials":
        if not isinstance(v, dict) or set(v) - {"floor", "walls", "feature_wall"} or \
                any(not isinstance(x, str) or not 1 <= len(x) <= 80 or not x.isprintable() for x in v.values()):
            raise ValueError(f"{where}: materials is {{floor | walls | feature_wall: a material name (1..80 characters)}}")
# ---- end AI4 NL ---------------------------------------------------------------------------------------------------


def validate(design):
    """Raises ValueError (naming the bad value) unless `design` is a valid specification. Unknown keys are errors:
    a misspelt decision must never be ignored silently."""
    if not isinstance(design, dict):
        raise ValueError("design: an object")
    extra = set(design) - {"version", "style", "room_types", "rooms", "concept", "facade"}
    if extra:
        raise ValueError(f"design: unknown keys {sorted(extra)}")
    if "facade" in design:  # AI7-M9: {"sides": {"S": {"cladding": "stone" | "brick", "fins": bool, "louvres": bool}}, "canopy": bool}
        from .facade import CLAD
        fa = design["facade"]
        if not isinstance(fa, dict) or set(fa) - {"sides", "canopy"}:
            raise ValueError("design.facade: an object with sides and canopy")
        for side, v in (fa.get("sides") or {}).items():
            if side not in ("N", "S", "E", "W") or not isinstance(v, dict) or set(v) - {"cladding", "fins", "louvres"}:
                raise ValueError(f"design.facade.sides.{side}: a side N, S, E or W with cladding, fins, louvres")
            if "cladding" in v and v["cladding"] not in CLAD:
                raise ValueError(f"design.facade.sides.{side}.cladding: one of {', '.join(CLAD)}")
    if design.get("version", 1) != 1:
        raise ValueError("design.version: only version 1 is supported")
    _decision("style", design.get("style"), "design.style")
    if "concept" in design and not (isinstance(design["concept"], str) and re.match(r"^[a-z_]{1,40}$", design["concept"])):
        raise ValueError("design.concept: a concept id")
    for k, d in (design.get("room_types") or {}).items():
        if k not in ROOM_TYPES:
            raise ValueError(f"design.room_types: unknown room type {k!r}")
        for f, v in d.items():
            if f not in FIELDS or f in ("type", "name"):
                raise ValueError(f"design.room_types.{k}: unknown key {f!r}")
            _decision(f, v, f"design.room_types.{k}.{f}")
    for rid, d in (design.get("rooms") or {}).items():
        if not ROOM_ID.match(str(rid)):
            raise ValueError(f"design.rooms: room id {rid!r} is not like G-R1")
        for f, v in d.items():
            if f == "sources":
                for sf, src in v.items():
                    if sf not in FIELDS or src not in SOURCES:
                        raise ValueError(f"design.rooms.{rid}.sources.{sf}: must be one of {', '.join(SOURCES)}")
            elif f == "anchor":  # CI-016: a point inside the room (x, y mm, storey initial); the builder keeps it current
                if not (isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in v[:2])
                        and isinstance(v[2], str) and re.match(r"^[A-Z0-9]{1,3}$", v[2])):
                    raise ValueError(f"design.rooms.{rid}.anchor: [x, y, storey initial]")
            elif f in AI4_ROOM:  # AI4 NL
                _ai4(f, v, f"design.rooms.{rid}.{f}")
            elif f not in FIELDS:
                raise ValueError(f"design.rooms.{rid}: unknown key {f!r}")
            else:
                _decision(f, v, f"design.rooms.{rid}.{f}")
    return design


def complete(design=None):
    """The validated specification with every room type filled in from DEFAULT (a partial spec changes only what it
    names)."""
    d = copy.deepcopy(DEFAULT)
    if design:
        validate(design)
        d["version"] = design.get("version", 1)
        d["style"] = design.get("style", d["style"])
        if design.get("concept"):
            d["concept"] = design["concept"]
        for k, v in (design.get("room_types") or {}).items():
            d["room_types"][k].update(copy.deepcopy(v))
        d["rooms"] = copy.deepcopy(design.get("rooms") or {})
        if design.get("facade"):
            d["facade"] = copy.deepcopy(design["facade"])
    return d


def room(design, rid, kind):
    """Decisions for one room: room-type defaults, then the room's own values; plus each value's source and the list
    of decisions left unresolved. `design` must come from complete()."""
    own = design["rooms"].get(rid, {})
    kind = own.get("type", kind)
    rt = design["room_types"].get(kind) or design["room_types"]["room"]  # a drawing profile may name a type we have no rules for
    out = {"type": kind, **copy.deepcopy(rt), "style": own.get("style", rt["style"] or design["style"])}
    for f in ("name", "floor", "walls", "ceiling", "skirting", "panels", "lighting", "floor_pattern", "floor_border", "wall_feature", "rails"):
        if f in own:
            out[f] = copy.deepcopy(own[f])
    for f in AI4_ROOM:  # AI4 NL: room-level only
        if f in own:
            out[f] = copy.deepcopy(own[f])
    if out["ceiling"]["type"] == "cove":
        out["ceiling"] = {"type": "cove", "width_mm": out["ceiling"].get("width_mm", 420), "drop_mm": out["ceiling"].get("drop_mm", 220)}
    src = own.get("sources", {})
    out["sources"] = {f: src.get(f, "user" if f in own else "recommended") for f in FIELDS if f in out}
    out["unresolved"] = sorted(f for f, s in src.items() if s == "unresolved")
    return out
