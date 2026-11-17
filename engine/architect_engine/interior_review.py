"""Interior review checks distilled from the archtmpl skills (MIT, archtmpl registry): design-ceiling, design-millwork and the
senior-lighting-consultant agent. Pure functions, no model access; every number comes from knowledge/rules.json (India), nothing
here supplies a value of its own. Planning guidance, not code compliance. See docs/knowledge/ARCHTMPL_SKILLS.md.

    ceiling_check(slab_mm, drop_mm, beam_mm=0, duct_mm=0, room="living", wet=False)   the governing crossing and the height it leaves
    lighting_layers(kinds, room)                                                        ambient / task / accent present for the room
    millwork_check(kind, mount_mm, height_mm, counter_mm=None, door_open_into=None)     wall-unit clearance over the counter, reach
    review_room(room)                                                                   the three above for one room dict
"""

from . import knowledge as K

AMBIENT = {"downlight", "cove", "pendant", "chandelier", "fan_light", "panel", "flush"}
TASK = {"task", "under_cabinet", "desk", "bedside", "vanity", "mirror", "reading"}
ACCENT = {"wall_light", "spotlight", "track", "niche", "strip", "picture", "uplight"}
NEEDS = {"kitchen": ("ambient", "task"), "bathroom": ("ambient", "task"), "study": ("ambient", "task"), "living": ("ambient", "accent"),
         "bedroom": ("ambient", "task"), "dining": ("ambient", "accent")}


def _v(rid):
    return K.value(rid)


def ceiling_check(slab_mm, drop_mm, beam_mm=0, duct_mm=0, room="living", wet=False):
    """design-ceiling: stack what hangs below the slab in installation order and name the governing crossing (the deepest of the false
    ceiling, a beam, a duct run) rather than the room's average. Habitable height floor is knowledge room.height_min (smallest value)."""
    stack = {"false ceiling": max(drop_mm, _v("ceil.wet_drop") if wet else 0), "beam": beam_mm, "duct": duct_mm}
    gov = max(stack, key=stack.get)
    left = slab_mm - stack[gov]
    hmin = min(_v("room.height_min"))
    void = _v("ceil.services_void")
    notes = []
    if left < hmin:
        notes.append(f"{gov} {stack[gov]} mm leaves {left} mm, below the {hmin} mm habitable minimum: move the {gov} or drop only that strip")
    if duct_mm and drop_mm < duct_mm + void[0]:
        notes.append(f"false ceiling drop {drop_mm} mm cannot hide a {duct_mm} mm duct plus the {void[0]} mm services void")
    if beam_mm > drop_mm > 0:
        notes.append(f"beam {beam_mm} mm is deeper than the {drop_mm} mm drop: the beam governs, run the ceiling into it or box it")
    return {"ok": not notes, "governing": gov, "height_mm": left, "stack_mm": stack, "notes": notes, "source": "archtmpl:design-ceiling, MIT"}


def lighting_layers(kinds, room="living"):
    """senior-lighting-consultant: ambient, task and accent as one layered scheme per room; reports the layers a room is missing."""
    k = set(kinds)
    have = {"ambient": bool(k & AMBIENT), "task": bool(k & TASK), "accent": bool(k & ACCENT)}
    need = NEEDS.get(room, ("ambient",))
    missing = [x for x in need if not have[x]]
    return {"ok": not missing, "have": have, "missing": missing, "source": "archtmpl:senior-lighting-consultant, MIT",
            "fix": [f"add {x} light for the {room}" for x in missing]}


def millwork_check(kind, mount_mm, height_mm, counter_mm=None, door_open_into=None):
    """design-millwork: a wall unit clears the counter by the India wall_unit_gap; the top shelf above the everyday hanging-rod height is
    seldom-used storage, not shelf space; a shutter must not swing into a neighbouring shutter's handle zone (door_open_into names it)."""
    gap_need = _v("std.interiors_kitchen.wall_unit_gap_mm")
    rod = _v("std.joinery.wardrobe.rod_height_mm")
    notes = []
    if kind == "wall unit" and counter_mm is not None and mount_mm - counter_mm < gap_need:
        notes.append(f"wall unit bottom is {mount_mm - counter_mm} mm over the counter, under the {gap_need} mm gap")
    top = mount_mm + height_mm
    if top > rod:
        notes.append(f"top at {top} mm is above the {rod} mm everyday reach (hanging-rod height): plan it as loft / seldom-used storage")
    if door_open_into:
        notes.append(f"shutter swings into {door_open_into}: hinge it the other way or use a flap / sliding shutter")
    return {"ok": not [n for n in notes if "swings" in n or "gap" in n], "notes": notes, "source": "archtmpl:design-millwork, MIT"}


def review_room(room):
    """room: {type, slab_mm, drop_mm, beam_mm, duct_mm, wet, light_kinds, units: [{kind, mount_mm, height_mm, counter_mm, door_open_into}]}."""
    t = room.get("type", "living")
    out = {"room": t}
    if room.get("slab_mm"):
        out["ceiling"] = ceiling_check(room["slab_mm"], room.get("drop_mm", 0), room.get("beam_mm", 0), room.get("duct_mm", 0), t, bool(room.get("wet")))
    if "light_kinds" in room:
        out["lighting"] = lighting_layers(room["light_kinds"], t)
    out["millwork"] = [millwork_check(u["kind"], u.get("mount_mm", 0), u.get("height_mm", 0), u.get("counter_mm"), u.get("door_open_into")) for u in room.get("units", [])]
    out["ok"] = all(x["ok"] for x in (out.get("ceiling"), out.get("lighting")) if x) and all(m["ok"] for m in out["millwork"])
    return out
