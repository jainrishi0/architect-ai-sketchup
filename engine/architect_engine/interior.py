"""Room layouts with the real furniture generators (no placeholder blocks) and rule-checked clearances.

A layout entry is placed by its real footprint (generator bounds, incl. handles) and a facing: rot 0 = front faces -y
(the generators' convention), 90 = faces +x, 180 = faces +y, 270 = faces -x."""

import math

from .materials import BY_ID as MATERIALS
from .validate import choice, room

# Insert furniture: id -> (name, generator template, params). Every item is built by its generator (no blocks).
CATALOG = {
    "bed_double": ("Double Bed", "bed", {"size": "double"}),
    "bed_single": ("Single Bed", "bed", {"size": "single"}),
    "wardrobe": ("Wardrobe", "wardrobe", {}),
    "desk": ("Desk", "desk", {}),
    "chair": ("Office Chair", "office_chair", {}),
    "sofa_3": ("3-Seat Sofa", "sofa_straight", {"seats": 3}),
    "coffee_table": ("Coffee Table", "coffee_table", {}),
    "tv_unit": ("TV Unit", "tv_unit", {}),
    "dining_table": ("Dining Table", "dining_table", {"seats": 6}),
    "bookcase": ("Bookcase", "bookcase", {}),
}

# layout items: key -> (template, params); all built by the furniture generators
GENERATED = {
    "bed": ("bed", {"size": "queen"}), "bedside": ("bedside", {}), "wardrobe": ("wardrobe", {}),
    "sofa": ("sofa_straight", {}), "tv_unit": ("tv_unit", {}), "coffee_table": ("coffee_table", {}),
    "dining_table": ("dining_table", {"seats": 6}), "dining_chair": ("dining_chair", {}),
    "kitchen_base": ("kitchen_base", {}), "kitchen_wall": ("kitchen_wall", {}),
    "desk": ("desk", {}), "chair": ("office_chair", {}), "bookcase": ("bookcase", {}),
    "armchair": ("armchair", {}), "dresser": ("dresser", {}),  # used by the demonstration room
}

CLEARANCE_MM = 600  # minimum walkway between furniture pieces
# pairs placed deliberately close: required gap (0 = may touch); None = no plan check (one is wall-hung above the other)
PAIR_GAP_MM = {frozenset({"sofa", "coffee_table"}): 400, frozenset({"desk", "chair"}): 0,
               frozenset({"bed", "bedside"}): 0, frozenset({"bedside"}): 0,
               frozenset({"dining_table", "dining_chair"}): 0, frozenset({"dining_chair"}): 0,
               frozenset({"kitchen_base"}): 0, frozenset({"kitchen_wall"}): 0, frozenset({"kitchen_base", "kitchen_wall"}): None}


class _Kit:
    """Generates each furniture type once per layout and answers footprints for a facing."""

    def __init__(self, lod):
        self.lod, self.made = lod, {}

    def get(self, key):
        if key not in self.made:
            from .furniture.catalog import generate, tree_bounds  # imported on first use

            template, params = GENERATED[key]
            r = generate(template, params, self.lod)
            r["bounds"] = tree_bounds(r["tree"])
            self.made[key] = r
        return self.made[key]

    def size(self, key, rot=0):
        lo, hi = self.get(key)["bounds"]
        w, d = hi[0] - lo[0], hi[1] - lo[1]
        return (d, w) if rot in (90, 270) else (w, d)


# Each layout: list of (key, x, y, rot) in room-interior coordinates (x, y = footprint min corner), interior W x D.
def _bedroom(W, D, k):
    bw, bd = k.size("bed")
    sw, sd = k.size("bedside")
    bx = (W - bw) / 2
    return [("bed", bx, D - bd, 0), ("bedside", bx - sw, D - sd, 0), ("bedside", bx + bw, D - sd, 0),
            ("wardrobe", 0, 0, 180), ("desk", W - k.size("desk", 90)[0], 0, 270)]


def _living(W, D, k):
    tw, td = k.size("tv_unit")
    sw, sd = k.size("sofa", 180)
    cw, _ = k.size("coffee_table")
    return [("tv_unit", (W - tw) / 2, D - td, 0), ("sofa", (W - sw) / 2, 0, 180),
            ("coffee_table", (W - cw) / 2, sd + 400, 0)]


def _office(W, D, k):
    dw, dd = k.size("desk")
    cw, cd = k.size("chair")
    bw, bd = k.size("bookcase", 90)
    return [("desk", (W - dw) / 2, D - dd, 0), ("chair", (W - cw) / 2, D - dd - cd, 180),
            ("bookcase", W - bw, 0, 270)]  # east wall, south corner: clear of a door or window mid-wall


def _dining(W, D, k):
    tw, td = k.size("dining_table")
    cw, cd = k.size("dining_chair")
    tx, ty = (W - tw) / 2, (D - td) / 2
    out = [("dining_table", tx, ty, 0)]
    for i in range(3):  # 3 chairs per long side, facing the table
        cx = tx + tw * (i + 0.5) / 3 - cw / 2
        out += [("dining_chair", cx, ty - cd, 180), ("dining_chair", cx, ty + td, 0)]
    return out


def _kitchen(W, D, k):
    bw, bd = k.size("kitchen_base")
    ww, wd = k.size("kitchen_wall")
    n = int(W // bw)
    x0 = (W - n * bw) / 2
    return ([("kitchen_base", x0 + i * bw, D - bd, 0) for i in range(n)] +
            [("kitchen_wall", x0 + i * bw + (bw - ww) / 2, D - wd, 0) for i in range(n)])


LAYOUTS = {"bedroom": _bedroom, "living": _living, "office": _office, "dining": _dining, "kitchen": _kitchen}
FINISHES = {
    "bedroom": ("oak_floor", "warm_grey_paint"),
    "living": ("oak_floor", "white_paint"),
    "office": ("concrete", "sage_paint"),
    "dining": ("ceramic_tile", "white_paint"),
    "kitchen": ("ceramic_tile", "white_paint"),
}


def _gap(a, b):
    """Clear distance between two plan rectangles (x0, y0, x1, y1); <= 0 means touching/overlapping."""
    return max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3])


def _xy(offset):  # interior origin: one wall thickness, or (west, south) thicknesses for rooms with walls_mm
    return offset if isinstance(offset, tuple) else (offset, offset)


def _generated_op(r, x, y, rot, offset):
    """Furniture op: the item group is placed by translation(at) * rotation(rot) so its rotated bounds start at x, y."""
    lo, hi = r["bounds"]
    c, s = round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))
    corners = [(px * c - py * s, px * s + py * c) for px in (lo[0], hi[0]) for py in (lo[1], hi[1])]
    ox, oy = _xy(offset)
    at = [x + ox - min(p[0] for p in corners), y + oy - min(p[1] for p in corners), 0]
    return {"op": "furniture", "tree": r["tree"], "name": r["name"], "at": [round(v, 3) for v in at], "rot": rot,
            "item": {"type": "furniture", "template": r["template"], "status": r["status"], "spec": r["spec"],
                     "schedule": r["schedule"]}}


WINDOW_CLEAR_MM = 300  # nothing taller than the sill stands within this distance of a window


def _keep_clear(openings, W, D):
    """Plan zones (interior coordinates) that furniture must leave free, with the height band they block:
    a door's swing (door width deep, full height) and the space in front of a window (above its sill)."""
    zones = []
    for o in openings or []:
        lo, hi = o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2
        depth = o["width"] if o["kind"] == "door" else WINDOW_CLEAR_MM
        z = (0.0, o["height"]) if o["kind"] == "door" else (o["sill"], o["sill"] + o["height"])
        rect = {"S": (lo, 0, hi, depth), "E": (W - depth, lo, W, hi), "N": (W - hi, D - depth, W - lo, D),
                "W": (0, D - hi, depth, D - lo)}[o["wall"]]
        zones.append((o, rect, z))
    return zones


def layout(data):
    kind = choice(data, "room_type", LAYOUTS)
    room(data)  # validates the dimensions
    from .architecture import interior

    x0, y0, W, D = interior(data["room"])
    rm = data["room"]
    # finished rooms (milestone B): furniture stands against the skirting, never through it
    inset = ((rm.get("trim") or {}).get("skirting") or {}).get("thickness_mm", 0) if rm.get("trim") else 0
    t = (x0 + inset, y0 + inset)
    kit = _Kit(int(data.get("lod", 2)))
    zones = [(o, (r[0] - inset, r[1] - inset, r[2] - inset, r[3] - inset), z) for o, r, z in _keep_clear(rm.get("openings"), W, D)]
    # wall-mounted switch plates and points (finished rooms): nothing may stand in front of them
    zones += [({"id": wi["id"], "kind": "plate"}, tuple(c - inset for c in wi["rect"]), tuple(wi["z"])) for wi in rm.get("wall_items") or []]
    W, D = W - 2 * inset, D - 2 * inset
    placed, ops, warnings, items, hard = [], [], [], [], []
    for key, x, y, rot in LAYOUTS[kind](W, D, kit):
        sw, sd = kit.size(key, rot)
        rect = (x, y, x + sw, y + sd)
        name = kit.get(key)["name"]
        if x < -0.5 or y < -0.5 or rect[2] > W + 0.5 or rect[3] > D + 0.5:
            warnings.append(f"{name} skipped: does not fit in the room")
            continue
        lo, hi = kit.get(key)["bounds"]
        zr = (lo[2], hi[2])
        blocked = next((o for o, r, z in zones if _gap(r, rect) < -0.5 and zr[0] < z[1] and zr[1] > z[0]), None)
        if blocked:
            what = {"door": "the swing of door", "plate": "the wall point"}.get(blocked["kind"], "the space in front of window")
            warnings.append(f"{name} skipped: it would block {what} {blocked['id']}")
            continue
        clash = None
        for p, r in placed:
            need = PAIR_GAP_MM.get(frozenset({p, key}), CLEARANCE_MM)
            if need is not None and _gap(r, rect) < need - 0.5:
                clash = p
                break
        if clash:
            warnings.append(f"{name} skipped: less than the required clearance to {kit.get(clash)['name']}")
            continue
        placed.append((key, rect))
        hard.append((name, rect, zr))
        ops.append(_generated_op(kit.get(key), x, y, rot, t))
        items.append({"name": name, "generated": True})
    styling = []
    if data.get("styling", True):  # milestone A5: rug + curtains (soft goods; the BOQ lists their stated areas)
        from . import styling as S

        rug_m, cur_m, rod_m = S.materials()
        rr = S.rug_rect(kind, dict(placed), W, D)
        if rr:
            ops.append(S.rug(rr, t, rug_m))
            styling.append(ops[-1]["name"])
        rects = {}
        for pk, pr in placed:  # first piece of each kind (a second bedside is left bare)
            rects.setdefault(pk, pr)
        tops = {pk: kit.get(pk)["bounds"][1][2] for pk in rects}
        dops = S.decor(kind, rects, tops, t)
        ops += dops
        styling += [o["name"] for o in dops]
        ceiling = rm.get("ceiling_mm") or rm["height_mm"]
        keep = [(f"{'the swing of door' if o['kind'] == 'door' else 'the wall point'} {o['id']}", r) for o, r, _ in zones
                if o["kind"] in ("door", "plate")]
        openings = [{**o, "offset": o["offset"] - inset} for o in rm.get("openings") or []]  # offsets inside the skirting
        cops, cw = S.curtains(openings, W, D, t, hard, keep, ceiling, cur_m, rod_m)
        ops += cops
        styling += [o["name"] for o in cops]
        warnings += cw
    if not rm.get("wall_finish"):  # finished rooms keep their own floor and wall finishes
        floor, walls = FINISHES[kind]
        ops.append({"op": "paint", "target": "Floor", "material": MATERIALS[floor]})
        # the RCC frame inside the walls (beams, columns, lintels) is plastered and painted with them, not left as concrete
        frame = [f"Beam {s}" for s in "SENW"] + [f"Column {c}" for c in ("SW", "SE", "NE", "NW")] + \
                [f"Lintel {o['id']}" for o in rm.get("openings") or []]
        for target in [f"Wall {side}" for side in ("South", "North", "West", "East")] + frame:
            ops.append({"op": "paint", "target": target, "material": MATERIALS[walls]})
    return {"operations": ops, "warnings": warnings, "room_type": kind, "items": items, "styling": styling}


def item(data):
    """Insert furniture: the real generated piece, centred in the selected room (or at the origin without a room)."""
    from .furniture.catalog import generate, tree_bounds

    key = choice(data, "item", CATALOG)
    _, template, params = CATALOG[key]
    r = generate(template, params, int(data.get("lod", 2)))
    r["bounds"] = tree_bounds(r["tree"])
    lo, hi = r["bounds"]
    w, d = hi[0] - lo[0], hi[1] - lo[1]
    if data.get("room") is None:
        return {"operations": [_generated_op(r, 0, 0, 0, 0)]}
    from .architecture import interior

    x0, y0, W, D = interior(data["room"])
    if w > W or d > D:
        raise ValueError(f"{CATALOG[key][0]} does not fit in this room")  # no units: SketchUp shows project units
    return {"operations": [_generated_op(r, (W - w) / 2, (D - d) / 2, 0, (x0, y0))]}


def catalog():
    from .furniture.catalog import generate

    def size(template, params):
        return generate(template, params, 1)["size_mm"]

    return {"items": [{"id": k, "name": v[0], "size_mm": size(v[1], v[2])} for k, v in CATALOG.items()],
            "room_types": sorted(LAYOUTS)}
