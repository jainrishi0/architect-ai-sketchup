"""AI3: design concepts and room alternatives, without an AI model.

A concept is a whole design language as data: the furniture construction style plus, for each room type, the wall
finish, floor, ceiling and skirting. Applying a concept writes those into a design specification (design_spec.py);
room names, room types and anything the user decided themselves are kept.

Room alternatives come from the concepts. An alternative must be MEANINGFULLY different from the room as it is and
from the other alternatives: at least two of furniture style, ceiling type, floor material family and wall material
family must differ. A different paint colour on its own does not count (both are "Paint"). Furniture layouts are not
varied here: the furniture comes from the plan; layout alternatives need the layout assistant (later milestone).
"""

import copy

from . import design_spec as DS
from .furniture.finishes import FINISHES

_WET = {"lower": "marble_tile", "upper": "white_paint", "split_mm": 1200}
_COVE = {"type": "cove", "width_mm": 420, "drop_mm": 220}
_FALSE = {"type": "false", "drop_mm": 120}
_FLAT = {"type": "flat"}


def _wet(lower, upper):
    return {"lower": lower, "upper": upper, "split_mm": 1200}


def _rt(main_walls, bed_walls, main_floor, bed_floor, main_ceiling, bed_ceiling, skirting, kitchen=("white_paint", "terrazzo"),
        bath=(_WET, "marble_tile", _FALSE)):
    """Room-type decisions for a concept (living / dining / study / hall share the 'main' choices)."""
    main = {"walls": main_walls, "floor": main_floor, "ceiling": main_ceiling, "skirting": skirting}
    return {"living": main, "dining": main, "hall": main, "landing": {**main, "ceiling": _FLAT}, "study": {**main, "ceiling": _FLAT},
            "bedroom": {"walls": bed_walls, "floor": bed_floor, "ceiling": bed_ceiling, "skirting": skirting},
            "kitchen": {"walls": kitchen[0], "floor": kitchen[1], "ceiling": _FLAT, "skirting": skirting},
            "bathroom": {"walls": bath[0], "floor": bath[1], "ceiling": bath[2], "skirting": False},
            "room": {"walls": "paint_warm_white", "floor": main_floor, "ceiling": _FLAT, "skirting": skirting}}


CONCEPTS = {
    "warm_contemporary": {
        "name": "Warm contemporary", "style": "contemporary",
        "description": "Microcement living spaces, warm grey bedrooms, herringbone oak, cove ceilings with hidden light.",
        "room_types": _rt("microcement", "warm_grey_paint", "parquet_oak", "parquet_oak", _COVE, _COVE, {"profile": "bevel", "height_mm": 80})},  # kitchen / bath: the defaults
    "japandi_calm": {
        "name": "Japandi calm", "style": "japandi",
        "description": "Quiet warm-white walls and linen wallpaper, plank oak, flat recessed ceilings, low flat skirting.",
        "room_types": _rt("paint_warm_white", "wallpaper_linen", "oak_floor", "oak_floor", _FALSE, _FALSE, {"profile": "flat", "height_mm": 60},
                          kitchen=("paint_warm_white", "laminate_oak"), bath=(_wet("tile_grey", "paint_warm_white"), "tile_grey", _FLAT))},
    "modern_indian": {
        "name": "Modern Indian", "style": "modern",
        "description": "Sage plaster tones, polished marble floors in the living spaces, cove ceilings, rounded skirting.",
        "room_types": _rt("sage_paint", "warm_grey_paint", "marble_tile", "parquet_oak", _COVE, _COVE, {"profile": "rounded", "height_mm": 100},
                          kitchen=(_wet("ceramic_tile", "white_paint"), "marble_tile"), bath=(_wet("marble_tile", "sage_paint"), "marble_tile", _FALSE))},
    "scandinavian_light": {
        "name": "Scandinavian light", "style": "scandinavian",
        "description": "Bright white walls, pale oak laminate, simple flat ceilings, tall flat skirting.",
        "room_types": _rt("white_paint", "white_paint", "laminate_oak", "laminate_oak", _FLAT, _FLAT, {"profile": "flat", "height_mm": 100},
                          kitchen=("white_paint", "ceramic_tile"), bath=(_wet("ceramic_tile", "white_paint"), "ceramic_tile", _FLAT))},
    "industrial_loft": {
        "name": "Industrial loft", "style": "industrial",
        "description": "Raw plaster and microcement walls, polished concrete floors, exposed flat ceilings, slim skirting.",
        "room_types": _rt("plaster", "microcement", "concrete", "oak_floor", _FLAT, _FLAT, {"profile": "flat", "height_mm": 60},
                          kitchen=("microcement", "concrete"), bath=(_wet("tile_grey", "microcement"), "concrete", _FLAT))},
    "classic_elegance": {
        "name": "Classic elegance", "style": "neoclassical",
        "description": "Linen wallpaper, white marble floors, deep cove ceilings, tall rounded skirting.",
        "room_types": _rt("wallpaper_linen", "wallpaper_linen", "marble_white", "parquet_oak",
                          {"type": "cove", "width_mm": 500, "drop_mm": 260}, _COVE, {"profile": "rounded", "height_mm": 120},
                          kitchen=(_wet("ceramic_tile", "warm_grey_paint"), "marble_white"), bath=(_wet("marble_white", "white_paint"), "marble_white", _FALSE))},
}


def catalog():
    return [{"id": k, "name": c["name"], "style": c["style"], "description": c["description"]} for k, c in CONCEPTS.items()]


def apply(concept_id, design=None):
    """The design with a concept applied: style and every room type's decisions from the concept; each room's own type,
    name and user decisions are kept (other room-level decisions are cleared so the concept shows)."""
    if concept_id not in CONCEPTS:
        raise ValueError(f"concept must be one of {', '.join(CONCEPTS)}")
    c = CONCEPTS[concept_id]
    base = DS.complete(design)
    out = {"version": 1, "style": c["style"], "room_types": copy.deepcopy(base["room_types"]), "rooms": {}}
    for k, v in c["room_types"].items():
        out["room_types"][k].update(copy.deepcopy(v))
        out["room_types"][k]["style"] = None
    for rid, own in base["rooms"].items():
        src = own.get("sources", {})
        keep = {f: v for f, v in own.items() if f in ("type", "name") or (f != "sources" and src.get(f) == "user")}
        if keep:
            keep["sources"] = {f: src.get(f, "user") for f in keep}
            out["rooms"][rid] = keep
    out["concept"] = concept_id
    DS.validate({k: v for k, v in out.items() if k != "concept"})
    return out


def _family(finish):
    if finish is None:
        return "none"
    if isinstance(finish, dict):  # split wall: the lower material leads (marble wainscot vs paint)
        finish = finish["lower"]
    return FINISHES[finish]["category"]


UNSTYLED = ("bathroom", "garage")  # their fittings (WC, vanity) are fixtures: furniture style changes nothing there


def difference(a, b, kind=None):
    """Which design dimensions differ between two room decision sets (colour-only changes do not count)."""
    dims = []
    if kind not in UNSTYLED and (a.get("style") or "default") != (b.get("style") or "default"):
        dims.append("furniture style")
    if a["ceiling"]["type"] != b["ceiling"]["type"]:
        dims.append("ceiling")
    if _family(a["floor"]) != _family(b["floor"]) or (FINISHES[a["floor"]]["category"] == "Wood" and a["floor"] != b["floor"]):
        dims.append("floor")  # wood species / pattern (herringbone vs plank) counts within wood
    if _family(a["walls"]) != _family(b["walls"]):
        dims.append("walls")
    return dims


def room_alternatives(design, room_id, room_type, n=3):
    """Up to n alternatives for one room, each from a concept, each differing from the room as designed now and from
    every other alternative in at least two dimensions."""
    base = DS.complete(design)
    now = DS.room(base, room_id, room_type)
    kind = now["type"]
    picks = []
    for cid, c in CONCEPTS.items():
        rt = c["room_types"].get(kind) or c["room_types"]["room"]
        cand = {"style": c["style"], "walls": copy.deepcopy(rt["walls"]), "floor": rt["floor"], "ceiling": copy.deepcopy(rt["ceiling"]),
                "skirting": copy.deepcopy(rt["skirting"])}
        d_now = difference(cand, now, kind)
        if len(d_now) < 2 or any(len(difference(cand, p["changes"], kind)) < 2 for p in picks):
            continue
        picks.append({"concept": cid, "name": c["name"], "description": c["description"], "differs": d_now,
                      "changes": {**cand, "sources": {f: "recommended" for f in cand}}})
        if len(picks) == n:
            break
    for p in picks:
        DS.validate({"rooms": {room_id: p["changes"]}})
    return picks
