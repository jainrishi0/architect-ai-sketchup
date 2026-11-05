"""Integrated demonstration room: one master bedroom built by every working generator together.

Room 5000 x 6000 mm, 230 mm walls, 3000 mm to the slab soffit:
- **Walls:** brick on south, east and west; AAC block on north. A 100 mm gypsum partition separates a dressing area
  at the north end.
- **Openings:** flush door (west); sliding window (east); casement window (south); fixed high window (north,
  dressing area).
- **Frame and ceiling:** RCC columns, beams, lintels and chajjas (visual only); a gypsum false ceiling at 2700 mm and
  an RCC roof slab.
- **Furniture:** F0–F3 furniture placed with the same clearance and opening rules as the room layouts. Bed against the
  partition with bedside tables, TV unit opposite, armchair by the east window; wardrobe and dresser in the dressing area.

The furniture plan is fixed for this room size. It is a test and demonstration of integration, not a layout
generator."""

from . import architecture as A
from . import interior as I
from .furniture import geom as g
from .furniture.finishes import FINISHES

ROOM = {"width_mm": 5000, "depth_mm": 6000, "height_mm": 3000, "wall_mm": 230}
WALLS = {"S": "brick", "E": "brick", "N": "aac", "W": "brick"}
PARTITION = {"y": 4000, "length": 3400, "thickness": 100}  # interior coords: runs east from the west wall, south face at y
CEILING_MM, CEILING_T, SLAB_MM = 2700, 12.5, 125


def _openings(W, D):
    return [
        {"id": "D1", "kind": "door", "type": "flush", "wall": "W", "offset": D - 1000, "width": 900, "height": 2100},
        {"id": "W1", "kind": "window", "type": "sliding", "wall": "E", "offset": 2000, "width": 1500, "height": 1200, "sill": 900},
        {"id": "W2", "kind": "window", "type": "casement", "wall": "S", "offset": 3500, "width": 900, "height": 1200, "sill": 900},
        {"id": "W3", "kind": "window", "type": "fixed", "wall": "N", "offset": 700, "width": 900, "height": 600, "sill": 1500},
    ]


def _furniture(W, D, kit):
    bw, bd = kit.size("bed")
    sw, sd = kit.size("bedside")
    py = PARTITION["y"]
    x0 = (PARTITION["length"] - (bw + 2 * sw)) / 2  # bed and bedsides centred on the partition
    tw, _ = kit.size("tv_unit")
    aw, _ = kit.size("armchair", 270)
    ww, wd = kit.size("wardrobe")
    dw, dd = kit.size("dresser")
    return [("bed", x0 + sw, py - bd, 0), ("bedside", x0, py - sd, 0), ("bedside", x0 + sw + bw, py - sd, 0),
            ("tv_unit", x0 + sw + (bw - tw) / 2, 0, 180), ("armchair", W - aw, 200, 270),
            ("wardrobe", 0, D - wd, 0), ("dresser", ww + 600, D - dd, 0)]


PAIRS = {frozenset({"bed", "bedside"}): 0, frozenset({"bedside"}): 0}


def demo_room(data=None):
    data = data or {}
    w, d, h, t = ROOM["width_mm"], ROOM["depth_mm"], ROOM["height_mm"], ROOM["wall_mm"]
    W, D = w - 2 * t, d - 2 * t
    r = A.room_operations({**ROOM, "walls": WALLS, "openings": _openings(W, D)})
    ops, room = r["operations"], r["room"]
    ops[0]["material"] = FINISHES["oak_floor"]  # the floor slab op: finished floor for the demo

    def solid(name, category, mesh, at, mat, note):
        ops.append({"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True,
                    "at": [round(c, 3) for c in at], "rot": 0, "material": FINISHES[mat], "note": note})

    pt, pl, py = PARTITION["thickness"], PARTITION["length"], PARTITION["y"]
    solid("Partition P1", "Wall - Gypsum partition", g.wall(pl, pt, CEILING_MM), (t, t + py, 0), "gypsum",
          f"gypsum board on metal studs, {pt} mm, floor to false ceiling (studs not modelled)")
    solid("False ceiling", "Ceiling - Gypsum false ceiling", g.box(0, 0, 0, W, D, CEILING_T), (t, t, CEILING_MM), "gypsum",
          "12.5 mm gypsum board, rests on the wall and partition edges; GI suspension framing not modelled")
    solid("Roof slab", "Slab (RCC, visual)", g.box(0, 0, 0, w, d, SLAB_MM), (0, 0, h), "rcc", A.VISUAL)

    # furniture: real generators, checked against each other, the partition and the door / window zones
    kit = I._Kit(int(data.get("lod", 2)))
    zones = I._keep_clear(room["openings"], W, D)
    obstacles = [("partition", (0, py, pl, py + pt))]
    placed, warnings, items = [], [], []
    for key, x, y, rot in _furniture(W, D, kit):
        fw, fd = kit.size(key, rot)
        rect = (x, y, x + fw, y + fd)
        res = kit.get(key)
        lo, hi = res["bounds"]
        problems = []
        if x < -0.5 or y < -0.5 or rect[2] > W + 0.5 or rect[3] > D + 0.5:
            problems.append("outside the room")
        problems += [f"overlaps the {n}" for n, o in obstacles if I._gap(o, rect) < -0.5]
        problems += [f"blocks {o['id']}" for o, z_rect, z in zones if I._gap(z_rect, rect) < -0.5 and lo[2] < z[1] and hi[2] > z[0]]
        problems += [f"too close to {p}" for p, pr in placed if I._gap(pr, rect) < PAIRS.get(frozenset({p, key}), I.CLEARANCE_MM) - 0.5]
        if problems:
            warnings.append(f"{res['name']} skipped: {', '.join(problems)}")
            continue
        placed.append((key, rect))
        ops.append(I._generated_op(res, x, y, rot, t))
        items.append({"name": res["name"], "template": res["template"], "rect": [round(c, 1) for c in rect]})
    room.update({"demo": True, "partition": {**PARTITION}, "ceiling_mm": CEILING_MM, "slab_mm": SLAB_MM})
    return {"operations": ops, "room": room, "items": items, "warnings": warnings}
