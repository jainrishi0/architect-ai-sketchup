"""AI4 NL: main furniture the owner's words add to a room (bed, sofa, wardrobe, dining table ...) and the owner-library names.

    PIECES                      piece name -> how it is built and where it may stand
    sizes(piece)                the generator calls to try, largest first
    fit(piece, w, d, ...)       -> (centre, back, None) or (None, None, reason): a spot that clears doors, windows and furniture
    allowed(piece, room_type)   -> None or the reason the piece does not belong in that room
    owner_items(library, kind)  the owner's library furniture of a kind

Pure geometry on millimetres (shapely): cad_house builds the trees, calls fit and places them. A piece is placed only where
it fits: inside the room, clear of every door swing (the square the leaf sweeps), of windows when it is as
tall as a sill, of everything that stands there (50 mm) and of its own working space in front (and beside a bed). Nothing is
moved to make room: a piece that does not fit is refused, with the reason.
"""

import math
import re
from collections import Counter

from shapely.affinity import rotate, translate
from shapely.geometry import Point, Polygon, box

DRY = ("living", "dining", "hall", "landing", "study", "bedroom", "room", "theatre", "wardrobe")


def _sofa(w, d):
    return {"template": "sofa_straight", "params": {"width": w, "depth": d}}


# piece -> template sizes (largest first), mode, working space in front / beside (mm), tall (blocks a window), room types
PIECES = {
    "bed": {"mode": "wall", "front": 800, "side": 450, "tall": True, "rooms": ("bedroom", "room"),
            "sizes": [{"template": "bed", "params": {"size": "custom", "mattress_width": w, "mattress_length": 2000}} for w in (1500, 1200)]},
    "sofa": {"mode": "wall", "front": 700, "rooms": ("living", "bedroom", "study", "room", "theatre", "hall", "dining"),
             "sizes": [_sofa(2100, 950), _sofa(1700, 900), _sofa(1400, 900)]},
    "armchair": {"mode": "wall", "front": 500, "rooms": ("living", "bedroom", "study", "room", "theatre", "hall", "dining"),
                 "sizes": [{"template": "armchair", "params": {"width": w, "depth": w}} for w in (850, 750)]},
    "wardrobe": {"mode": "wall", "front": 700, "tall": True, "rooms": ("bedroom", "room", "hall", "study", "wardrobe"),
                 "sizes": [{"template": "wardrobe", "params": {"width": w, "depth": 600}} for w in (1800, 1500, 1200, 900)]},
    "desk": {"mode": "wall", "front": 900, "rooms": ("study", "bedroom", "living", "room", "hall"), "chair": "office_chair",
             "sizes": [{"template": "desk", "params": {"width": w, "depth": 700}} for w in (1400, 1200, 1000)]},
    "tv unit": {"mode": "wall", "front": 0, "tall": True, "rooms": ("living", "bedroom", "theatre", "room", "study"),
                "sizes": [{"template": "tv_unit", "params": {"width": w, "depth": 450}} for w in (1800, 1500, 1200)]},
    "bedside": {"mode": "beside_bed", "front": 300, "rooms": ("bedroom", "room"),
                "sizes": [{"template": "bedside", "params": {"width": 500, "depth": 400}}]},
    "dressing table": {"mode": "wall", "front": 700, "rooms": ("bedroom", "room", "wardrobe"), "rename": "Dressing table",
                       "sizes": [{"template": "dresser", "params": {}}]},
    "console": {"mode": "wall", "front": 500, "rooms": ("hall", "living", "dining", "landing", "room"), "rename": "Console table",
                "sizes": [{"template": "dresser", "params": {}}]},
    "shoe rack": {"mode": "wall", "front": 600, "rooms": ("hall", "landing", "living", "room"), "rename": "Shoe rack",
                  "sizes": [{"template": "bookcase", "params": {"width": 900, "depth": 300, "height": 1000}}]},
    "bookcase": {"mode": "wall", "front": 600, "tall": True, "rooms": ("living", "study", "bedroom", "hall", "dining", "room", "theatre"),
                 "sizes": [{"template": "bookcase", "params": {"width": w, "depth": 300, "height": 2000}} for w in (1200, 900)]},
    "side table": {"mode": "wall", "front": 300, "rename": "Side table", "rooms": ("living", "bedroom", "study", "hall", "room", "theatre", "dining", "landing"),
                   "sizes": [{"template": "coffee_table", "params": {"length": 450, "depth": 450, "height": 500}}]},
    "coffee table": {"mode": "floor", "front": 0, "rooms": ("living", "room", "theatre", "study"),
                     "sizes": [{"template": "coffee_table", "params": {"length": l, "depth": d_}} for l, d_ in ((1100, 600), (900, 500))]},
    "dining table": {"mode": "floor", "front": 0, "rooms": ("dining", "living", "kitchen", "room"), "chair": "dining_chair",
                     "sizes": [{"template": "dining_table", "params": {"seats": 6, "length": 1800, "depth": 900}},
                               {"template": "dining_table", "params": {"seats": 4, "length": 1400, "depth": 800}}]},
    "rug": {"mode": "rug", "front": 0, "rooms": ("living", "bedroom", "dining", "study", "room", "theatre", "hall"), "sizes": []},  # laid by _add_rug
}
MAIN = tuple(PIECES)
# piece -> the model-library kind (models.KINDS) the owner's .skp files of it are filed under
USE_KIND = {"sofa": "sofa", "armchair": "armchair", "bed": "bed", "bedside": "bedside", "coffee table": "coffee_table",
            "side table": "side_table", "tv unit": "tv_unit", "console": "console", "dining table": "dining_table", "chair": "dining_chair",
            "desk": "desk", "plant": "plant", "art": "art", "mirror": "mirror", "rug": "rug"}


# where "use my <model>" adds the piece when the room has none (house / room-type scopes must not put a sofa in every room)
HOME = {"bed": ("bedroom",), "sofa": ("living", "theatre"), "armchair": ("living",), "desk": ("study",), "tv unit": ("living", "theatre"),
        "bedside": ("bedroom",), "console": ("hall",), "coffee table": ("living", "theatre"), "dining table": ("dining",),
        "side table": ("living",)}


def allowed(piece, room_type):
    """None when `piece` may stand in a room of this type, else the reason it may not."""
    spec = PIECES.get(piece)
    if spec and room_type not in spec["rooms"]:
        return f"a {piece} does not belong in a {room_type} (it goes in: {', '.join(spec['rooms'])})"
    return None


def owner_items(library, kind):
    """The owner's library furniture of one model-library kind, as given by the SketchUp side: [{id, name, kind}]."""
    return [i for i in library or () if i.get("type", "furniture") == "furniture" and i.get("kind") == kind]


def rel_of(item_id):
    """'skp:sofa/grey.skp' -> 'sofa/grey.skp' (the path below the library folder)."""
    return str(item_id)[4:] if str(item_id).startswith("skp:") else str(item_id)


def footprint(w, d, centre, back):
    """The w x d rectangle of a piece whose back (+y) points along `back`, centred on `centre`."""
    ang = math.degrees(math.atan2(back[1], back[0])) - 90
    return translate(rotate(box(-w / 2, -d / 2, w / 2, d / 2), ang, origin=(0, 0)), centre[0], centre[1])


def _strip(w, d, centre, back, front=0.0, side=0.0):
    """The piece's working space: `front` mm before it (-y), `side` mm along each long side."""
    ang = math.degrees(math.atan2(back[1], back[0])) - 90
    parts = []
    if front > 0:
        parts.append(box(-w / 2, -d / 2 - front, w / 2, -d / 2))
    if side > 0:
        parts += [box(-w / 2 - side, -d / 2, -w / 2, d / 2), box(w / 2, -d / 2, w / 2 + side, d / 2)]
    return [translate(rotate(p, ang, origin=(0, 0)), centre[0], centre[1]) for p in parts]


def door_swings(openings, room):
    """The square each door leaf sweeps: as wide as the opening and as deep as the leaf is long, on whichever side is this room.
    (A leaf hinged at either jamb turns from the opening to a right angle: its quarter disc lies inside that square.)"""
    out = []
    for o in openings:
        if o.get("kind") not in ("door", "passage"):
            continue
        q = [o["a"], o["b"], o["c"], o["d"]]
        edges = sorted(((math.dist(q[i], q[(i + 1) % 4]), q[i], q[(i + 1) % 4]) for i in range(4)), reverse=True)
        L, p0, p1 = edges[0]
        u = ((p1[0] - p0[0]) / (L or 1), (p1[1] - p0[1]) / (L or 1))
        c, W = o["centre"], o["width"]
        depth = W if o["kind"] == "door" else 600  # a passage has no leaf: only the walking space through it
        sw = footprint(W, 2 * depth + 200, c, (-u[1], u[0])).intersection(room)  # both sides of the wall; only this room's side is left
        if not sw.is_empty:
            out.append(sw)
    return out


def window_polys(openings):
    return [Polygon([o["a"], o["b"], o["c"], o["d"]]).buffer(0).buffer(100) for o in openings if o.get("kind") == "window"]


def _wall_spots(room_pts, w, d, inset, step=100):
    """(centre, back, wall length, edge index) for the piece's back on every stretch of every wall."""
    n = len(room_pts)
    ccw = sum(room_pts[i][0] * room_pts[(i + 1) % n][1] - room_pts[(i + 1) % n][0] * room_pts[i][1] for i in range(n)) > 0
    for i in range(n):
        a, b = room_pts[i], room_pts[(i + 1) % n]
        L = math.dist(a, b)
        if L < w + 2 * inset:
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nn = (-u[1], u[0]) if ccw else (u[1], -u[0])
        t = w / 2 + inset
        while t <= L - w / 2 - inset + 1e-6:
            c = (a[0] + u[0] * t + nn[0] * (inset + d / 2 + 1), a[1] + u[1] * t + nn[1] * (inset + d / 2 + 1))
            yield c, (-nn[0], -nn[1]), L, abs(t - L / 2), i
            t += step
        c = (a[0] + u[0] * L / 2 + nn[0] * (inset + d / 2 + 1), a[1] + u[1] * L / 2 + nn[1] * (inset + d / 2 + 1))
        yield c, (-nn[0], -nn[1]), L, 0.0, i


RANK = {"outside the room": 0, "no room for the chairs and walking space": 1, "a door swing": 2, "a window": 3, "furniture already there": 4,
        "its working space would meet a door swing": 5, "no working space in front (or beside) it": 6}


def _blocked(rect, zones, blocks, swings, wins, tall, zr):
    """The first rule the placed rectangle breaks ('' when none). zr: the piece's (floor, top) in mm; a block is in its way only
    where their heights overlap (wall art above a bedside table is no clash)."""
    for p in swings:
        if rect.intersects(p):
            return "a door swing"
    if tall:
        for p in wins:
            if rect.intersects(p):
                return "a window"
    for fp, zl, zh in blocks:
        if zl < zr[1] and zh > zr[0] + 60 and rect.buffer(50).intersects(fp):
            return "furniture already there"
    for z in zones:
        for fp, zl, zh in blocks:
            if zl < zr[0] + 1800 and zh > zr[0] + 250 and z.intersects(fp):
                return "no working space in front (or beside) it"
        for p in swings:
            if z.intersects(p) and z.intersection(p).area > 1e4:
                return "its working space would meet a door swing"
    return ""


def fit(piece, w, d, room_pts, openings, blocks, inset=1.0, anchor=None, zr=(0, 900), trace=None):
    """(centre, back, None) of the best free spot for a w x d piece, or (None, None, reason).
    blocks: [(polygon, z_low, z_high)] of everything standing in the room (mm); zr the piece's (floor, top). anchor: the footprint polygon and back of the bed
    (a bedside) or the sofa (a coffee table); without one these go to a wall / the room's middle."""
    spec = PIECES[piece]
    room = Polygon(room_pts).buffer(0)
    inner = room.buffer(-inset + 0.5)
    swings, wins = door_swings(openings, room), window_polys(openings)
    doors = [o["centre"] for o in openings if o.get("kind") in ("door", "passage")]
    tall, front, side = spec.get("tall", False), spec.get("front", 0), spec.get("side", 0)
    why = Counter()
    cands = []
    mode = spec["mode"]
    if mode == "beside_bed" and anchor:
        bfp, bback = anchor
        perp = (-bback[1], bback[0])
        c0 = bfp.centroid
        half_w = max(abs((v[0] - c0.x) * perp[0] + (v[1] - c0.y) * perp[1]) for v in bfp.exterior.coords)
        half_d = max(abs((v[0] - c0.x) * bback[0] + (v[1] - c0.y) * bback[1]) for v in bfp.exterior.coords)
        for sgn in (1, -1):
            off = half_w + 40 + w / 2
            c = (c0.x + perp[0] * sgn * off + bback[0] * (half_d - d / 2), c0.y + perp[1] * sgn * off + bback[1] * (half_d - d / 2))
            cands.append((c, bback, 0.0, 0.0, 99))
    elif mode == "floor":
        mx0, my0, mx1, my1 = inner.bounds
        cx, cy = room.centroid.x, room.centroid.y
        if anchor and piece == "coffee table":  # in front of the sofa
            sfp, sback = anchor
            sc = sfp.centroid
            half_d = max(abs((v[0] - sc.x) * sback[0] + (v[1] - sc.y) * sback[1]) for v in sfp.exterior.coords)
            for gap in (450, 350, 550):
                c = (sc.x - sback[0] * (half_d + gap + d / 2), sc.y - sback[1] * (half_d + gap + d / 2))
                cands.append((c, sback, 0.0, 0.0, 99))
        x = mx0
        grid = []
        while x <= mx1:
            y = my0
            while y <= my1:
                grid.append(((x, y), math.dist((x, y), (cx, cy))))
                y += 150
            x += 150
        for c, dist in sorted(grid, key=lambda g: g[1]):
            cands += [(c, (0, 1), 0.0, dist, 98), (c, (1, 0), 0.0, dist, 98)]
    else:
        cands = list(_wall_spots(room_pts, w, d, inset))
        if anchor and piece in ("side table", "armchair"):  # next to the sofa, not across the room
            sc = anchor[0].centroid
            cands.sort(key=lambda s: math.dist(s[0], (sc.x, sc.y)))
        else:
            def score(s):
                c, _, L, off, _i = s
                dd = min((math.dist(c, p) for p in doors), default=3500)
                return -(min(dd, 3500) / 1000 + L / 2500 - off / 3000)
            cands.sort(key=score)
    for c, back, _L, _off, _i in cands:
        rect = footprint(w, d, c, back)
        if not inner.contains(rect):
            why["outside the room"] += 1
            continue
        if mode == "floor" and piece == "dining table":  # chairs and walking space all round
            zones = [footprint(w + 1200, d + 1200, c, back)]
            if not room.buffer(-inset + 0.5).contains(zones[0]):
                why["no room for the chairs and walking space"] += 1
                continue
        else:
            zones = _strip(w, d, c, back, front, side)
        bad = _blocked(rect, zones, blocks, swings, wins, tall, zr)
        if bad:
            why[bad] += 1
            continue
        return c, back, None
    if trace is not None:
        trace.update(why)
    # the reason from the spots that got furthest through the rules (a scan of the whole room mostly fails on "outside")
    top = max(why.items(), key=lambda kv: (RANK.get(kv[0], 0), kv[1]), default=None)
    return None, None, f"no free place: {top[0]} ({sum(why.values())} spots tried)" if top else "no free place: the room is too small"


def chair_spots(table_c, table_back, w, d, n, gap=60):
    """Chair centres and backs round a table w x d (back = its long axis direction): n/2 a side on the long sides."""
    ang = math.radians(math.degrees(math.atan2(table_back[1], table_back[0])) - 90)
    ux, uy = math.cos(ang), math.sin(ang)  # table x
    vx, vy = -math.sin(ang), math.cos(ang)  # table y (its back)
    per = max(n // 2, 1)
    out = []
    for sgn in (1, -1):
        for k in range(per):
            x = (k + 0.5) * w / per - w / 2
            y = sgn * (d / 2 + gap + 230)
            out.append(((table_c[0] + ux * x + vx * y, table_c[1] + uy * x + vy * y), (vx * sgn, vy * sgn)))
    return out


def phrase_key(text):
    return re.sub(r"[^a-z0-9 ]+", " ", str(text).lower()).split()


# ---- the builder side: trees, placement, report ---------------------------------------------------------------------------
_NOT_BLOCKS = ("Wall finish", "Floor finish", "Ceiling", "Cove", "False ceiling", "Skirting", "Cornice", "Rug", "Downlight", "Pendant", "Track")
KIND_ITEMS = ("lighting", "light", "finish", "ceiling", "trim")


def op_footprint(op):
    """(polygon, z low, z high) of a furniture op in model mm."""
    from .furniture.catalog import tree_bounds

    lo, hi = tree_bounds(op["tree"])
    c, s = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
    pts = [(x * c - y * s + op["at"][0], x * s + y * c + op["at"][1]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
    return Polygon(pts), lo[2] + op["at"][2], hi[2] + op["at"][2]


def _blocks(ops, zone):
    out = []
    for o in ops:
        if o.get("op") != "furniture" or "tree" not in o or o["name"].startswith(_NOT_BLOCKS) or (o.get("item") or {}).get("kind") in KIND_ITEMS:
            continue
        if o.get("_zone") == zone or o["name"].startswith(("Staircase", "Column")):
            out.append(op_footprint(o))
    return out


def has_piece(ops, zone, piece):
    """True when the room (zone) already has a piece of this kind."""
    from . import models as M

    return any(o.get("_zone") == zone and o.get("op") == "furniture" and "tree" in o and M.kind_of(o) == USE_KIND.get(piece) for o in ops)


def _find(ops, zone, pattern):
    return next((o for o in ops if o.get("_zone") == zone and o.get("op") == "furniture" and "tree" in o and re.search(pattern, o["name"], re.I)), None)


def _anchor(ops, zone, pattern):
    b = _find(ops, zone, pattern)
    return b and (op_footprint(b)[0], (math.cos(math.radians(b["rot"] + 90)), math.sin(math.radians(b["rot"] + 90))))


_RUG_GROUP = re.compile(r"\bsofa\b|\bcoffee table\b|\bdining table\b|^(?:custom )?(?:single )?bed\b(?!side)", re.I)


def _add_rug(ops, zone, room_pts, z0, out):
    """A rug under the room's group (bed, sofa and coffee table, or dining table: its bounds plus 500 mm), else in the middle of the room;
    300 mm clear of the walls like the styling pass's rugs. A room that has a rug already is told so (never a second one on top of it)."""
    from shapely.ops import unary_union

    from . import styling as S

    if any(o.get("_zone") == zone and o.get("op") == "furniture" and o["name"].startswith("Rug") for o in ops):
        out.setdefault("not_applied", []).append("rug: this room already has one")
        return
    room = Polygon(room_pts).buffer(0).buffer(-S.RUG_EDGE_MM)
    grp = [op_footprint(o)[0] for o in ops if o.get("_zone") == zone and o.get("op") == "furniture" and "tree" in o and _RUG_GROUP.search(o["name"])]
    if grp:
        x0, y0, x1, y1 = unary_union(grp).bounds
        want = box(x0 - 500, y0 - 500, x1 + 500, y1 + 500)
    else:
        c = room.centroid
        want = box(c.x - 1200, c.y - 850, c.x + 1200, c.y + 850)
    rect = want.intersection(room)
    for _ in range(14):  # a room that is not a rectangle: shrink until the box lies inside
        if rect.is_empty:
            break
        x0, y0, x1, y1 = rect.bounds
        if room.buffer(1).contains(box(x0, y0, x1, y1)):
            break
        rect = box(x0 + 100, y0 + 100, x1 - 100, y1 - 100)
    if rect.is_empty or rect.bounds[2] - rect.bounds[0] < 1200 or rect.bounds[3] - rect.bounds[1] < 900:
        out.setdefault("refused", []).append({"piece": "rug", "reason": "no free floor of 1.2 x 0.9 m, 300 mm clear of the walls"})
        return
    op = S.rug(rect.bounds, (0, 0), S.materials()[0])
    op["at"][2] = z0
    op["_zone"] = zone
    ops.append(op)
    out.setdefault("added", []).append(op["name"])


def add_pieces(ops, s, zone, room_pts, room_type, pieces, lined, fin, lod, style, out):
    """Place each piece of `pieces` in the room where it fits; ops are appended, `out` gets added / refused (with the reason)."""
    from . import cad_house as CH
    from .furniture import fixtures as FX
    from .furniture.catalog import tree_bounds

    room = Polygon(room_pts).buffer(0)
    inset = CH.PLASTER_IN + 1 if lined else 1
    z0 = s["z"] + fin
    blocks = [b for b in _blocks(ops, zone) if b[0].intersects(room)]

    def refuse(piece, reason):
        out.setdefault("refused", []).append({"piece": piece, "reason": reason})

    for piece in pieces:
        spec = PIECES[piece]
        bad = allowed(piece, room_type)
        if bad:
            refuse(piece, bad)
            continue
        if piece == "rug":
            _add_rug(ops, zone, room_pts, z0, out)
            continue
        got, why = None, None
        for size in spec["sizes"]:
            r, item = CH._gen(size["template"], size["params"], lod, style)
            tree = r["tree"]
            lo, hi = tree_bounds(tree)
            w, d, h = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
            anchor = None
            if spec["mode"] == "beside_bed":
                anchor = _anchor(ops, zone, r"\b(custom )?bed\b(?! ?side)")
            elif piece in ("coffee table", "side table", "armchair"):
                anchor = _anchor(ops, zone, r"sofa")
            c, back, why = fit(piece, w, d, room_pts, s["openings"], blocks, inset, anchor, (z0, z0 + h))
            if c:
                got = (c, back, tree, item, w, d, h, size)
                break
        if not got:
            refuse(piece, why)
            continue
        c, back, tree, item, w, d, h, size = got
        if piece == "bed":
            tree = CH._decorate(tree, "bed", lod, style)
        if piece == "tv unit":
            tree = FX.with_screen(tree, 1450)
        op = CH.place(tree, c, back, z0)
        if spec.get("rename"):
            op["name"] = spec["rename"]
        op["item"], op["_zone"] = item, zone
        ops.append(op)
        blocks.append((footprint(w, d, c, back), z0, z0 + h))
        out.setdefault("added", []).append(op["name"])
        if spec.get("chair") == "office_chair":
            cr, ci = CH._gen("office_chair", {}, lod, style)
            cop = CH.place(cr["tree"], (c[0] - back[0] * (d / 2 + 250), c[1] - back[1] * (d / 2 + 250)), (-back[0], -back[1]), z0)
            cop["item"], cop["_zone"] = ci, zone
            ops.append(cop)
            out["added"].append(cop["name"])
        elif spec.get("chair") == "dining_chair":
            seats = size["params"].get("seats", 4)
            for k, (cc, cb) in enumerate(chair_spots(c, back, w, d, seats), 1):
                cr, ci = CH._gen("dining_chair", {}, lod, style)
                cop = CH.place(cr["tree"], cc, cb, z0)
                cop["name"] = f"Dining chair {k}"
                cop["item"], cop["_zone"] = ci, zone
                ops.append(cop)
            out["added"].append(f"{seats} dining chairs")


def apply_use(ops, zone, use, out):
    """Tag the room's pieces the owner's own library models stand in for: op["_use"] = 'sofa/grey.skp' (models.apply swaps them in)."""
    from . import models as M

    for piece, rel in (use or {}).items():
        kind = USE_KIND.get(piece)
        hit = [o for o in ops if o.get("_zone") == zone and o.get("op") == "furniture" and "tree" in o and M.kind_of(o) == kind]
        for o in hit:
            o["_use"] = rel
        if hit:
            out.setdefault("use", {})[piece] = rel
        else:
            out.setdefault("not_applied", []).append(f"{piece}: this room has no {piece} for your model {rel} to stand in for")
