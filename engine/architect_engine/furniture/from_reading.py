"""W4: a vision reading of a casework piece -> the right Studio template + editable parameters.

from_reading(reading, pal=None, dims=None) -> {template, params, style, notes, needs, unknown}

`reading` is the dict the vision step produces (piece, material, tone, style, ...) plus the optional casework facts a reading
can carry: width_mm / depth_mm / height_mm (or "dims": {width, depth, height}), sections, bays, columns, shutters, drawers,
shelves, door (shaker | sliding | glass | inset | overlay), handles, finish / carcass (a finish phrase or id), plinth, loft,
floating, size, headboard. Sizes the photo cannot give come back in `needs` with the generator's standard as a labelled
suggestion, never as a measurement. No AI is called here: the reading is data.

The numbers go through the same clamp and section logic as the natural-language kernel (nl.py), so a photo and a typed
command produce identical params. vision.furniture_spec calls extend() for the casework templates.
"""

import re

from . import nl
from .catalog import FIELDS, TEMPLATES

ALIAS = {"closet": "wardrobe", "almirah": "wardrobe", "cupboard": "wardrobe", "armoire": "wardrobe", "bookshelf": "bookcase",
         "shelving": "bookcase", "shelf_unit": "bookcase", "display_unit": "bookcase", "tv_stand": "tv_unit", "tv_console": "tv_unit",
         "media_unit": "tv_unit", "tv_cabinet": "tv_unit", "chest_of_drawers": "dresser", "chest": "dresser", "drawer_chest": "dresser",
         "sideboard": "dresser", "dressing_table": "dresser", "nightstand": "bedside", "night_stand": "bedside", "bedside_table": "bedside",
         "base_cabinet": "kitchen_base", "kitchen_cabinet": "kitchen_base", "base_unit": "kitchen_base", "wall_cabinet": "kitchen_wall",
         "wall_unit": "kitchen_wall", "overhead_cabinet": "kitchen_wall", "writing_desk": "desk", "study_table": "desk", "work_desk": "desk"}
CASEWORK = ("wardrobe", "bookcase", "tv_unit", "dresser", "bedside", "kitchen_base", "kitchen_wall")
KNOWN = CASEWORK + ("bed", "desk")
DIM_KEYS = {"width": ("width_mm", "width", "w"), "depth": ("depth_mm", "depth", "d"), "height": ("height_mm", "height", "h"),
            "length": ("length_mm", "length")}


def template_for(piece):
    p = str(piece or "").strip().lower().replace(" ", "_").replace("-", "_")
    p = ALIAS.get(p, p)
    return p if p in TEMPLATES else None


def _dim(reading, dims, key, notes):
    for src in (dims or {}, reading.get("dims") or {}, reading):
        for k in DIM_KEYS[key]:
            v = src.get(k)
            if v is None or isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                return float(v)
            m = re.search(nl.NUM + r"\s*" + nl.UNIT + r"?", nl._ftin(str(v).lower()))
            if m:
                return nl._to_mm(m.group(1), m.group(2), notes)
    return None


def _finish_id(text):
    if not text:
        return None
    return text if text in nl.FINISHES else nl.match_finish(str(text).lower())


def extend(reading, template, params, notes, dims=None):
    """Add the casework / desk / bed facts of a reading to `params` (in place). Returns the list of unread phrases."""
    c = nl._Ctx(params, template, None)
    # sizes (a reading dimension is millimetres; clamped to the generator's limits)
    for key in ("width", "depth", "height", "length"):
        v = _dim(reading, dims, key, c.notes)
        if v is not None and key in c.limits:
            c.length(key, v, f"{key} {round(v)} mm read from the piece")
        elif v is not None and key == "width" and "length" in c.limits:
            c.length("length", v, f"length {round(v)} mm read from the piece")
    for k in ("columns", "seats"):
        if reading.get(k) is not None and any(f[0] == k for f in FIELDS.get(template, ())):
            c.integer(k, int(reading[k]), f"{k} {reading[k]}")
    if template in CASEWORK:
        d = str(reading.get("door") or reading.get("door_style") or "").lower()
        if d in ("flush", "slab", "plain"):
            d = "overlay"
        if d in nl.DOOR_STYLES and template != "bedside":
            c.put("door_style", d, f"{d} doors")
        elif d and d not in ("none", "open"):
            c.notes.append(f"door style {d}: not one of {', '.join(nl.DOOR_STYLES)}")
        h = str(reading.get("handles") or reading.get("handle") or "").lower()
        if h in ("bar", "knob", "profile", "none"):
            c.choice("handle_style", h, f"{h} handles")
        for k in ("plinth", "loft", "floating"):
            if isinstance(reading.get(k), bool) and (k != "floating" or template == "tv_unit"):
                if k == "floating":
                    c.choice("floating", reading[k], "floating")
                else:
                    c.put(k, reading[k], f"{k}: {reading[k]}")
        mh = reading.get("mount_height_mm") or reading.get("mount_height")
        if isinstance(mh, (int, float)) and "mount_height" in c.limits:
            c.length("mount_height", float(mh), f"mounted at {round(mh)} mm")
        for role, key in (("shutter", "finish"), ("carcass", "carcass")):
            fid = _finish_id(reading.get(key))
            if fid and role in nl.ROLES.get(template, []):
                c.put(f"material_{role}", fid, f"{role} finish {fid}")
        if template == "wardrobe":
            if isinstance(reading.get("sections"), list):
                secs = []
                for s in reading["sections"]:
                    if not isinstance(s, dict) or s.get("type") not in ("hanging", "hanging_drawers", "shelves", "drawers", "open"):
                        c.notes.append(f"section {s!r}: not a known section type")
                        continue
                    secs.append({k: v for k, v in s.items() if k in ("type", "drawers", "shelves", "shutters", "width", "adjustable") and v is not None})
                if secs:
                    c.put("sections", secs, f"{len(secs)} sections read from the piece")
            elif reading.get("bays"):
                w = c.current("width") or 1800
                n = max(1, int(reading["bays"]))
                c.put("sections", [{"type": "hanging_drawers", "drawers": 2} if i % 2 == 0 else {"type": "shelves"} for i in range(n)],
                      f"{n} bays")
                if w / n < 300:
                    c.notes.append(f"{n} bays in {round(w)} mm leaves bays narrower than 300 mm")
        if reading.get("shutters") is not None and template in ("wardrobe",):
            nl._set_shutters(c, int(reading["shutters"]), f"{reading['shutters']} shutters")
        if reading.get("drawers") is not None:
            nl._drawers(c, int(reading["drawers"]), False, f"{reading['drawers']} drawers")
        if reading.get("shelves") is not None:
            nl._shelves(c, int(reading["shelves"]), False, f"{reading['shelves']} shelves")
    if template == "bed":
        for k, key in (("size", "size"), ("bed_type", "bed_type"), ("headboard", "headboard")):
            if reading.get(k) is not None:
                c.choice(key, reading[k], f"{key} {reading[k]}")
    params.update(c.params)
    notes.extend(c.notes)
    notes.extend(f"{u}" for u in c.unknown)
    return c.unknown


def from_reading(reading, pal=None, dims=None):
    from .. import ai_design as A
    from .. import vision as V
    template = "sofa_curved" if str(reading.get("piece")) == "sofa" and reading.get("shape") == "curved" else template_for(reading.get("piece"))
    if not template:
        raise ValueError(f"{reading.get('piece')!r}: no Studio template for this piece (known: {', '.join(sorted(TEMPLATES))})")
    vp = next((k for k, v in V.TEMPLATE.items() if v == template), None)
    if vp is None:
        raise ValueError(f"{template}: not mapped from a reading yet")
    r = {**reading, "piece": vp, "dims": {**(reading.get("dims") or {}), **(dims or {})}}
    out = V.furniture_spec(r, pal)  # materials / legs / arms / headboard, then the casework facts through extend()
    defaults = nl._defaults(out["template"])
    needs = []
    for k in A.SIZE_FIELDS.get(out["template"], ()):
        fld = next((x for x in FIELDS[out["template"]] if x[0] == k), None)
        if fld and k not in out["params"]:
            needs.append({"key": k, "label": fld[1], "kind": fld[2], "choices": fld[3], "suggested": defaults.get(k),
                          "why": "not measurable from a photo: the suggestion is the standard size, not the piece's"})
    return {**out, "needs": needs}
