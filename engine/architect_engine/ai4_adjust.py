"""AI4 by words: change a piece that already stands in a room (design.rooms[rid].adjust, read from the owner's words by piece_edits).

    adjust(ops, zone, room_pts, openings, adj, lod, style, out)

Each piece named is generated again from its own template with the changes (a size, or a finish / handle), stays against its wall
(centred where it was; a table keeps its centre), and is kept only when it still fits: inside the room, clear of every door swing
and of other furniture. Otherwise it stays as built and out["not_applied"] says why. A bed's bedsides move with its width.
Nothing structural is touched. out["adjusted"] lists what changed (old -> new).
"""
import math

from shapely.geometry import Polygon

from .ai4_furniture import KIND_ITEMS, PIECES, _NOT_BLOCKS, door_swings, op_footprint

FAMILY = {  # piece -> generator templates its op may come from
    "bed": ("bed", "bed_queen_storage", "bed_king_storage", "bed_single_storage"), "wardrobe": ("wardrobe", "wardrobe_sliding"),
    "sofa": ("sofa_straight", "sofa_l", "sofa_curved", "sofa_sectional"), "armchair": ("armchair",),
    "desk": ("desk", "l_desk", "study_desk_kids", "gaming_desk"), "tv unit": ("tv_unit", "tv_wall_unit"), "bedside": ("bedside",),
    "dressing table": ("dresser", "dressing_table"), "console": ("console_table",), "shoe rack": ("bookcase", "shoe_cabinet_seat"),
    "bookcase": ("bookcase",), "side table": ("coffee_table",), "coffee table": ("coffee_table",),
    "dining table": ("dining_table", "dining_set_4", "dining_set_6", "dining_set_8")}
AXIS_PARAMS = {"width": ("width", "mattress_width", "length"), "length": ("mattress_length", "length", "width"), "depth": ("depth",), "height": ("height",)}
SOFT = ("rug", "plant", "vase", "art", "mirror", "books", "lamp", "curtain", "cushion", "throw", "dining chair", "office chair")


def _named(op, word):
    return word in op["name"].lower()


def family_ops(ops, zone, piece):
    """The furniture ops of this room that are a `piece` (a bedside is not a bed, a side table is not a coffee table)."""
    out = []
    for o in ops:
        t = (o.get("item") or {}).get("template")
        if o.get("_zone") != zone or o.get("op") != "furniture" or "tree" not in o or t not in FAMILY[piece] or not (o["item"].get("spec") or {}).get("params"):
            continue
        if (piece == "shoe rack") != _named(o, "shoe") and piece in ("shoe rack", "bookcase"):
            continue
        if piece == "side table" and not _named(o, "side table"):
            continue
        if piece == "coffee table" and _named(o, "side table"):
            continue
        if piece == "bed" and _named(o, "bedside"):
            continue
        out.append(o)
    return out


def new_values(params, adj):
    """{generator parameter: new value} from set_mm / scale_pct / delta_mm on the abstract axes (width, length, depth, height).
    An axis whose parameter another axis already took (a sofa's length is its width) is skipped."""
    out, taken = {}, set()
    for axis in ("width", "length", "depth", "height"):
        name = next((p for p in AXIS_PARAMS[axis] if p in params), None)
        if not name or name in taken or not any(axis in (adj.get(k) or {}) for k in ("set_mm", "scale_pct", "delta_mm")):
            continue
        taken.add(name)
        cur = float(params[name]["value"])
        if axis in (adj.get("set_mm") or {}):
            new = float(adj["set_mm"][axis])
        else:
            new = cur * (1 + float((adj.get("scale_pct") or {}).get(axis, 0)) / 100) + float((adj.get("delta_mm") or {}).get(axis, 0))
        out[name] = round(new)
    return out


def _regenerate(op, changes, lod, style):
    from . import cad_house as CH
    from .furniture import fixtures as FX
    from .furniture.catalog import tree_bounds

    spec = op["item"]["spec"]
    params = spec["params"]
    keep = {k: v["value"] for k, v in params.items() if v.get("source") == "user"}
    keep.update(changes)
    if "size" in params and ("mattress_width" in changes or "mattress_length" in changes):
        keep["size"] = "custom"
    r, item = CH._gen(spec["template"], keep, spec.get("lod", lod), spec.get("style") or style)
    tree = r["tree"]
    old = {c.get("name") for c in op["tree"].get("children", [])}
    if "Scatter cushion" in old and spec["template"] in ("bed", "sofa_straight"):
        tree = CH._decorate(tree, "bed" if spec["template"] == "bed" else "sofa", spec.get("lod", lod), spec.get("style") or style)
    if "Screen" in old:
        tree = FX.with_screen(tree, 1450)
    return tree, item, tree_bounds


def adjust(ops, zone, room_pts, openings, adj, lod, style, out):
    from .furniture.catalog import tree_bounds

    room = Polygon(room_pts).buffer(0)
    swings = door_swings(openings or [], room)
    for piece, a in (adj or {}).items():
        mine = family_ops(ops, zone, piece)
        if not mine:
            out.setdefault("not_applied", []).append(f"{piece}: this room has no {piece} to change")
            continue
        for op in mine:
            params = op["item"]["spec"]["params"]
            changes = {**new_values(params, a), **(a.get("params") or {})}
            if not changes:
                out.setdefault("not_applied", []).append(f"{piece}: the {op['item']['spec']['template']} has no parameter for that change")
                continue
            try:
                tree, item, _ = _regenerate(op, changes, lod, style)
            except (ValueError, KeyError) as e:
                out.setdefault("not_applied", []).append(f"{op['name']}: {e}")
                continue
            olo, ohi = tree_bounds(op["tree"])
            nlo, nhi = tree_bounds(tree)
            floor_mode = PIECES[piece]["mode"] == "floor"
            a_old = ((olo[0] + ohi[0]) / 2, (olo[1] + ohi[1]) / 2 if floor_mode else ohi[1])
            a_new = ((nlo[0] + nhi[0]) / 2, (nlo[1] + nhi[1]) / 2 if floor_mode else nhi[1])
            c, s = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
            dx, dy = a_old[0] - a_new[0], a_old[1] - a_new[1]
            trial = {**op, "tree": tree, "at": [round(op["at"][0] + dx * c - dy * s, 2), round(op["at"][1] + dx * s + dy * c, 2), op["at"][2]]}
            fp, zl, zh = op_footprint(trial)
            was = op_footprint(op)[0]
            moved = []
            if piece == "bed" and abs((nhi[0] - nlo[0]) - (ohi[0] - olo[0])) > 1:  # the bedsides follow the bed's width
                grow = ((nhi[0] - nlo[0]) - (ohi[0] - olo[0])) / 2
                for b in family_ops(ops, zone, "bedside"):
                    bc = op_footprint(b)[0].centroid
                    side = 1 if (bc.x - was.centroid.x) * c + (bc.y - was.centroid.y) * s > 0 else -1
                    moved.append((b, [round(b["at"][0] + side * grow * c, 2), round(b["at"][1] + side * grow * s, 2), b["at"][2]]))
            why = ""
            if not room.buffer(5).contains(fp):
                why = "it would stand outside the room"
            elif any(fp.intersects(p) and not was.intersects(p) for p in swings):
                why = "it would meet a door swing"
            else:
                skip = {id(op)} | {id(b) for b, _ in moved}
                for o in ops:
                    if id(o) in skip or o.get("_zone") != zone or o.get("op") != "furniture" or "tree" not in o or o["name"].startswith(_NOT_BLOCKS) \
                            or (o.get("item") or {}).get("kind") in KIND_ITEMS or any(w in o["name"].lower() for w in SOFT):
                        continue
                    f2, l2, h2 = op_footprint(o)
                    if l2 < zh and h2 > zl + 60 and fp.buffer(20).intersects(f2) and not was.buffer(20).intersects(f2):
                        why = f"it would meet the {o['name'].lower()}"
                        break
                for b, at in moved:
                    if not why and not room.buffer(5).contains(op_footprint({**b, "at": at})[0]):
                        why = f"the {b['name'].lower()} would no longer fit beside it"
            if why:
                out.setdefault("not_applied", []).append(f"{op['name']}: not changed, {why}")
                continue
            old_vals = {k: round(float(params[k]["value"])) for k in changes if k in params and not isinstance(changes[k], str)}
            op.update(trial)
            op["item"] = item
            for b, at in moved:
                b["at"] = at
            out.setdefault("adjusted", []).append(f"{op['name']}: " + ", ".join(f"{k} {old_vals[k]} -> {v} mm" if k in old_vals else f"{k} {v}" for k, v in changes.items()))
