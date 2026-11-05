"""Architecture: rectangular room shell v2 (A1), millimetres.

RCC frame with masonry infill, as a VISUAL representation (sizes are preset starting values, not structural design):
floor slab, 4 corner columns (wall-thickness square, flush with both faces), a beam on each wall, infill walls between
the columns cut by real openings, lintels over openings, chajjas over windows, doors and windows as component trees.

Walls are numbered counter-clockwise around the interior: S (west to east), E (south to north), N (east to west),
W (north to south). Each wall has its own frame: x along the wall from its start corner (inner face of the column),
y = 0 outside face, y = t inside face. An opening is given by wall, offset (centre, measured along that wall from its
start), width, height and, for windows, sill height."""

from . import openings as O
from .furniture import geom as g
from .furniture.finishes import FINISHES
from .furniture.schedule import schedule
from .furniture.spec import load_standards
from .validate import box, room

FLOOR_MM = 100
DEFAULTS = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}
WALLS = ("S", "E", "N", "W")
WALL_NAMES = {"S": "Wall South", "E": "Wall East", "N": "Wall North", "W": "Wall West"}
VISUAL = "visual representation; sizes are preset starting values, not structural design (engineer to size)"
# infill wall constructions: id -> (label, finish). Thickness is the room wall thickness (one value per room in A1).
WALL_TYPES = {"brick": ("Brick masonry", "brick_red"), "aac": ("AAC block masonry", "aac_block"), "rcc": ("RCC wall", "rcc")}


def _frames(w, d, t):
    """Wall -> (origin x, y, rotation, length) so that local x runs along the interior from the start corner."""
    return {"S": (t, 0, 0, w - 2 * t), "E": (w, t, 90, d - 2 * t), "N": (w - t, d, 180, w - 2 * t), "W": (0, d - t, 270, d - 2 * t)}


def default_openings(w, d, t, a):
    """A door in the middle of the west wall, a sliding window in the middle of the east wall and a casement window
    on the south wall, 70 % along it (clear of a wardrobe in the south-west corner)."""
    dr, wn = a["door"], a["window"]
    return [{"id": "D1", "kind": "door", "type": "flush", "wall": "W", "offset": (d - 2 * t) / 2,
             "width": dr["width_mm"], "height": dr["height_mm"]},
            {"id": "W1", "kind": "window", "type": "sliding", "wall": "E", "offset": (d - 2 * t) / 2,
             "width": wn["width_mm"], "height": wn["height_mm"], "sill": wn["sill_mm"]},
            {"id": "W2", "kind": "window", "type": "casement", "wall": "S", "offset": (w - 2 * t) * 0.7,
             "width": 900, "height": wn["height_mm"], "sill": wn["sill_mm"]}]


def _opening(o, frames, wall_h, a):
    """Validated opening with its wall-local hole, lintel and chajja extents."""
    if not isinstance(o, dict):
        raise ValueError("each opening must be an object")
    kind, typ, wall = o.get("kind"), o.get("type"), o.get("wall")
    if kind not in O.TYPES or typ not in O.TYPES[kind]:
        raise ValueError(f"opening {o.get('id')}: kind/type must be one of {O.TYPES}")
    if wall not in WALLS:
        raise ValueError(f"opening {o.get('id')}: wall must be one of {', '.join(WALLS)}")
    num = {}
    for k in ("offset", "width", "height") + (("sill",) if kind == "window" else ()):
        v = o.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"opening {o.get('id')}: {k} must be a number of mm")
        num[k] = float(v)
    L = frames[wall][3]
    x0, x1 = num["offset"] - num["width"] / 2, num["offset"] + num["width"] / 2
    z0 = 0.0 if kind == "door" else num["sill"] - a["window"]["sill_stone_mm"]
    top = num["height"] if kind == "door" else num["sill"] + num["height"]
    if x0 < 100 or x1 > L - 100 or num["width"] < 300:
        raise ValueError(f"opening {o.get('id')} ({num['width']:.0f} mm) does not fit wall {wall} ({L:.0f} mm) with 100 mm piers")
    if top > wall_h or z0 < 0:
        raise ValueError(f"opening {o.get('id')}: top at {top:.0f} mm is above the wall under the beam ({wall_h:.0f} mm)")
    lb, lt = a["lintel_bearing_mm"], a["lintel_mm"]
    lintel = (max(0.0, x0 - lb), min(L, x1 + lb), top, top + lt) if top + lt <= wall_h else None  # else the beam spans it
    return {**o, **num, "x0": x0, "x1": x1, "z0": z0, "top": top, "lintel": lintel}


def room_operations(data):
    std = load_standards("india")[0]
    a = std["architecture"]
    w, d, h, t = room({"room": {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}})
    col = a["column_mm"] or t
    bd = min(a["beam_depth_mm"], h / 3)
    wall_h = h - bd
    frames = _frames(w, d, t)
    raw = data.get("openings")
    raw = default_openings(w, d, t, a) if raw is None else raw
    if not isinstance(raw, list):
        raise ValueError("openings must be a list")
    ops_open = [_opening(o, frames, wall_h, a) for o in raw]
    for wl in WALLS:  # openings on one wall must keep their lintels apart
        spans = sorted((o["lintel"] or (o["x0"], o["x1"]))[:2] for o in ops_open if o["wall"] == wl)
        if any(b[0] < a_[1] for a_, b in zip(spans, spans[1:])):
            raise ValueError(f"openings on wall {wl} are too close together (their lintels overlap)")

    concrete = FINISHES["rcc"]
    kinds = data.get("walls") or {}
    if not isinstance(kinds, dict) or any(k not in WALLS or v not in WALL_TYPES for k, v in kinds.items()):
        raise ValueError(f"walls must map {", ".join(WALLS)} to one of {", ".join(WALL_TYPES)}")
    ops = [box("Floor", [0, 0, -FLOOR_MM], [w, d, FLOOR_MM], "Floor")]

    def solid(name, category, mesh, at, rot, mat, note=None):
        op = {"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True,
              "at": [round(c, 3) for c in at], "rot": rot, "material": mat}
        if note:
            op["note"] = note
        ops.append(op)

    for name, (x, y) in (("Column SW", (0, 0)), ("Column SE", (w - col, 0)), ("Column NE", (w - col, d - col)),
                         ("Column NW", (0, d - col))):
        solid(name, "Column (RCC, visual)", g.box(0, 0, 0, col, col, h), (x, y, 0), 0, concrete, VISUAL)
    for wl in WALLS:
        ox, oy, rot, L = frames[wl]
        mine = [o for o in ops_open if o["wall"] == wl]
        holes = [(o["x0"], o["x1"], o["z0"], o["top"]) for o in mine] + [o["lintel"] for o in mine if o["lintel"]]
        label, fin = WALL_TYPES[kinds.get(wl, "brick")]
        solid(WALL_NAMES[wl], f"Wall - {label}", g.wall(L, t, wall_h, holes), (ox, oy, 0), rot, FINISHES[fin],
              f"{label} infill, {t:.0f} mm; net of openings")
        solid(f"Beam {wl}", "Beam (RCC, visual)", g.box(0, 0, wall_h, L, t, h), (ox, oy, 0), rot, concrete, VISUAL)
        for o in mine:
            if o["lintel"]:
                lx0, lx1, lz0, lz1 = o["lintel"]
                solid(f"Lintel {o['id']}", "Lintel (RCC, visual)", g.box(lx0, 0, lz0, lx1, t, lz1), (ox, oy, 0), rot, concrete, VISUAL)
            if o["kind"] == "window":  # chajja: cantilevered sunshade on the outside face at lintel level
                cz = o["lintel"][3] if o["lintel"] else wall_h
                ov = a["chajja_overhang_mm"]
                mesh = g.box(max(-col, o["x0"] - ov), -a["chajja_projection_mm"], cz - a["chajja_mm"], min(L + col, o["x1"] + ov), 0, cz)
                solid(f"Chajja {o['id']}", "Chajja (RCC, visual)", mesh, (ox, oy, 0), rot, concrete, VISUAL)
            tree = O.door(o["type"], o["x0"], o["x1"], o["top"], t, a) if o["kind"] == "door" else \
                O.window(o["type"], o["x0"], o["x1"], o["sill"], o["height"], t, a)
            ops.append({"op": "furniture", "tree": tree, "name": f"{o['id']} - {tree['name']}", "at": [ox, oy, 0], "rot": rot,
                        "tag": "AI Openings",
                        "item": {"type": "opening", "kind": o["kind"], "template": o["type"], "status": "A1 prototype",
                                 "opening": {k: o[k] for k in ("id", "kind", "type", "wall", "offset", "width", "height", "sill") if k in o},
                                 "schedule": schedule(tree, std)}})
    resolved = [{k: o[k] for k in ("id", "kind", "type", "wall", "offset", "width", "height", "sill") if k in o} for o in ops_open]
    return {"operations": ops,
            "room": {"width_mm": w, "depth_mm": d, "height_mm": h, "wall_mm": t, "openings": resolved,
                     "walls": {wl: kinds.get(wl, "brick") for wl in WALLS},
                     "structure": {"column_mm": col, "beam_depth_mm": bd, "note": a["note"]}}}
