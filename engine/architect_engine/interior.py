"""Furniture catalogue, single-item placement and rule-checked room layouts."""

from .materials import BY_ID as MATERIALS
from .validate import box, choice, room

# id: (name, width_x, depth_y, height_z, material id). Front faces -y; rotated swaps x/y.
CATALOG = {
    "bed_double": ("Double Bed", 1600, 2000, 500, "fabric_charcoal"),
    "bed_single": ("Single Bed", 900, 2000, 500, "fabric_charcoal"),
    "wardrobe": ("Wardrobe", 1800, 600, 2200, "laminate_white"),
    "desk": ("Desk", 1200, 600, 750, "walnut"),
    "chair": ("Chair", 450, 500, 900, "fabric_charcoal"),
    "sofa_3": ("3-Seat Sofa", 2100, 900, 850, "fabric_charcoal"),
    "coffee_table": ("Coffee Table", 1100, 600, 450, "walnut"),
    "tv_unit": ("TV Unit", 1800, 450, 500, "walnut"),
    "dining_table": ("Dining Table", 1800, 900, 750, "walnut"),
    "bookcase": ("Bookcase", 900, 350, 2000, "laminate_white"),
}

CLEARANCE_MM = 600  # minimum walkway between furniture pieces
PAIR_GAP_MM = {frozenset({"sofa_3", "coffee_table"}): 400, frozenset({"desk", "chair"}): 0}


def _size(item, rotated):
    _, w, d, h, _ = CATALOG[item]
    return (d, w, h) if rotated else (w, d, h)


# Each layout: list of (item, x, y, rotated) in room-interior coordinates, given interior W, D.
def _bedroom(W, D):
    return [("bed_double", (W - 1600) / 2, D - 2000, False), ("wardrobe", 0, 0, False), ("desk", W - 600, 0, True)]


def _living(W, D):
    return [("tv_unit", (W - 1800) / 2, D - 450, False), ("sofa_3", (W - 2100) / 2, 0, False),
            ("coffee_table", (W - 1100) / 2, 1300, False)]


def _office(W, D):
    return [("desk", (W - 1200) / 2, D - 600, False), ("chair", (W - 450) / 2, D - 1100, False),
            ("bookcase", 0, (D - 900) / 2, True)]


def _dining(W, D):
    return [("dining_table", (W - 1800) / 2, (D - 900) / 2, False)]


LAYOUTS = {"bedroom": _bedroom, "living": _living, "office": _office, "dining": _dining}
FINISHES = {
    "bedroom": ("oak_floor", "warm_grey_paint"),
    "living": ("oak_floor", "white_paint"),
    "office": ("concrete", "sage_paint"),
    "dining": ("ceramic_tile", "white_paint"),
}


def _gap(a, b):
    """Clear distance between two plan rectangles (x0, y0, x1, y1); <= 0 means touching/overlapping."""
    return max(b[0] - a[2], a[0] - b[2], b[1] - a[3], a[1] - b[3])


def _furniture_op(item, x, y, rotated, offset):
    name, *_, mat = CATALOG[item]
    w, d, h = _size(item, rotated)
    return box(f"Furniture - {name}", [x + offset, y + offset, 0], [w, d, h], "Furniture", MATERIALS[mat])


def layout(data):
    kind = choice(data, "room_type", LAYOUTS)
    w, d, _, t = room(data)
    W, D = w - 2 * t, d - 2 * t
    placed, ops, warnings = [], [], []
    for item, x, y, rotated in LAYOUTS[kind](W, D):
        sw, sd, _ = _size(item, rotated)
        rect = (x, y, x + sw, y + sd)
        name = CATALOG[item][0]
        if x < 0 or y < 0 or rect[2] > W or rect[3] > D:
            warnings.append(f"{name} skipped: does not fit in the room")
            continue
        clash = next((p for p, r in placed if _gap(r, rect) < PAIR_GAP_MM.get(frozenset({p, item}), CLEARANCE_MM)), None)
        if clash:
            warnings.append(f"{name} skipped: less than the required clearance to {CATALOG[clash][0]}")
            continue
        placed.append((item, rect))
        ops.append(_furniture_op(item, x, y, rotated, t))
    floor, walls = FINISHES[kind]
    ops.append({"op": "paint", "target": "Floor", "material": MATERIALS[floor]})
    for side in ("South", "North", "West", "East"):
        ops.append({"op": "paint", "target": f"Wall {side}", "material": MATERIALS[walls]})
    return {"operations": ops, "warnings": warnings, "room_type": kind}


def item(data):
    key = choice(data, "item", CATALOG)
    w, d, _ = _size(key, False)
    if data.get("room") is None:
        return {"operations": [_furniture_op(key, 0, 0, False, 0)]}
    rw, rd, _, t = room(data)
    W, D = rw - 2 * t, rd - 2 * t
    if w > W or d > D:
        raise ValueError(f"{CATALOG[key][0]} does not fit in this room")  # no units: SketchUp shows project units
    return {"operations": [_furniture_op(key, (W - w) / 2, (D - d) / 2, False, t)]}


def catalog():
    return {"items": [{"id": k, "name": v[0], "size_mm": list(v[1:4])} for k, v in CATALOG.items()],
            "room_types": sorted(LAYOUTS)}
