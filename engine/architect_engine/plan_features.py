"""Floor-plan screen tools beyond doors, windows and wall moves, as plan data and operations on it:

    column        a free column at a room corner or a point on a wall (size, grid snap)
    beam          a beam along a room's wall, or between the columns at its two ends (width, depth)
    cut           a doorway (open or framed), an unglazed window opening, a custom opening in an outer wall
    door style    sliding / unequal double doors; window style: french / unglazed
    flue          an enclosed shaft through every storey (slabs cut), at a room corner
    split         a new wall that divides a room in two (and a rectangular room carved off one side)

What a tool writes is kept in `Plan.extras` (rect_plan.py saves and turns it with the plan) and built from there:
    posts   [x0, y0, x1, y1]                      a column's outline (wall hatch, like the engine's own columns)
    beams   [x0, y0, x1, y1, width, depth]        the centreline of a beam and its section; built under the slab
    dstyle  {door id: [style, park side]}         "sliding" (the leaf parks on that side: E, W, N, S) or "unequal"
    wstyle  [[x, y, style]]                       the window at (x, y): "french" or "open" (an unglazed opening)
    pframes [x0, y0, x1, y1]                      a passage (doorway) that has a door frame without a leaf
    niches  [x, y, side, w, h, sill, depth, room] a furred-out niche on the room's `side` wall, centred on (x, y) on its centreline
    flues   [x0, y0, x1, y1]                      the clear void of a shaft (its walls are ring pillars)
Every operation runs on a copy of the plan; plan_edit.edit() then keeps it only if no plan check that passed fails."""

import math

from .rect_plan import EXT, INT, Plan

FLUE_WALL = 115  # a brick shaft wall (half brick)
OPS = frozenset({"column", "beam", "cut", "flue", "split", "dstyle", "wstyle", "niche"})
NICHE_BORDER = 100  # the furred border round a niche opening


def _E():
    from . import plan_edit
    return plan_edit


def snap(v, g=50):
    return int(round(v / g) * g)


def _num(op, key, lo=None, hi=None, what=None):
    v = op.get(key)
    if v is not None and lo is not None and not lo <= v <= hi:
        raise _E().Refuse(f"{what or key}: {v:.0f} mm is outside {lo} to {hi} mm")
    return v


def blank(extras):
    """Extras as saved (any older plan has none) with every key present."""
    e = dict(extras or {})
    for k in ("posts", "beams", "wstyle", "pframes", "flues", "voids", "niches"):
        e[k] = [list(x) for x in e.get(k, [])]
    e["dstyle"] = {k: list(v) for k, v in (e.get("dstyle") or {}).items()}
    return e


# ---- geometry helpers ------------------------------------------------------------------------------------------------
def open_boxes(p):
    """(x0, y0, x1, y1, label, head) of every door, window, passage and bay of the plan, as the wall it cuts."""
    out = []
    for did, a, b, x, y, w in p.doors:
        t = (EXT if "OUT" in (a, b) else INT) / 2
        box = (x - w / 2, y - t, x + w / 2, y + t) if p.door_horiz(x, y) else (x - t, y - w / 2, x + t, y + w / 2)
        out.append((*box, did, 2400 if w >= 1400 else 2100))
    for r, x, y, w, sill, head in p.windows:
        t = EXT / 2
        box = (x - w / 2, y - t, x + w / 2, y + t) if y in (0, p.D) else (x - t, y - w / 2, x + t, y + w / 2)
        out.append((*box, f"the window of {p.rooms[r][0]}", head))
    for a, b, x0, y0, x1, y1 in p.passages:
        t = EXT / 2
        out.append(((x0, y0 - t, x1, y1 + t) if y0 == y1 else (x0 - t, y0, x1 + t, y1)) + (f"the opening {a}-{b}", 2400))
    for r, side, a, b, *_ in p.bays:
        t = EXT / 2
        line = {"S": 0, "N": p.D, "W": 0, "E": p.W}[side]
        out.append(((a, line - t, b, line + t) if side in ("S", "N") else (line - t, a, line + t, b)) + (f"the bay of {p.rooms[r][0]}", 2400))
    return out


def _hit(a, b, pad=0):
    return a[0] - pad < b[2] and b[0] < a[2] + pad and a[1] - pad < b[3] and b[1] < a[3] + pad


def _ring(f):
    """A flue's void grown by its brick walls."""
    return (f[0] - FLUE_WALL, f[1] - FLUE_WALL, f[2] + FLUE_WALL, f[3] + FLUE_WALL)


def beam_rect(q):
    """The outline of a beam [x0, y0, x1, y1, width, depth]."""
    return (q[0] - q[4] / 2, q[1], q[2] + q[4] / 2, q[3]) if q[0] == q[2] else (q[0], q[1] - q[4] / 2, q[2], q[1] + q[4] / 2)


def _stair_hit(bundle, box):
    st = (bundle or {}).get("stair")
    return bool(st) and _hit(box, st["rect"])


def _furniture_hit(p, box):
    return next((f[0] for f in p.furniture if _hit(box, (f[1], f[2], f[3], f[4]))), None)


# ---- column ----------------------------------------------------------------------------------------------------------
def op_column(p, bundle, room, corner=None, side=None, offset=None, size=None, grid=None):
    E = _E()
    name = p.rooms[room][0]
    s, g = int(size or 300), int(grid or 50)
    if not 230 <= s <= 600:
        raise E.Refuse(f"a {s} mm column is outside 230 to 600 mm (never thinner than the wall it stands in)")
    if not 10 <= g <= 500:
        raise E.Refuse(f"a {g} mm grid is outside 10 to 500 mm")
    x0, y0, x1, y1 = p.rect(room)
    if corner:
        c = str(corner).upper()
        if c not in ("SW", "SE", "NW", "NE"):
            raise E.Refuse(f"corner {corner}: NE, NW, SE or SW")
        x, y, where = (x0 if c[1] == "W" else x1), (y0 if c[0] == "S" else y1), f"the {c} corner of {name}"
    elif side:
        if side not in ("S", "N", "W", "E"):
            raise E.Refuse(f"wall {side}: N, E, S or W")
        if offset is None:
            raise E.Ask(f"How far along the {side} wall of {name}? (a distance from its {'west' if side in ('S', 'N') else 'south'} end)")
        hz = side in ("S", "N")
        lo, hi = (x0, x1) if hz else (y0, y1)
        u = snap(offset, g)
        if not 0 <= u <= hi - lo:
            raise E.Refuse(f"{u} mm is beyond the {side} wall of {name} ({hi - lo:.0f} mm long)")
        x, y = (lo + u, y0 if side == "S" else y1) if hz else (x0 if side == "W" else x1, lo + u)
        where = f"the {side} wall of {name}, {u} mm along it"
    else:
        raise E.Ask(f"Where in {name}? Give a corner (ne, nw, se, sw) or a wall and a distance along it")
    # on an outer wall a column stands flush with the wall's outer face (it does not poke out of the building)
    bx0, by0 = x - s / 2, y - s / 2
    if x == 0:
        bx0 = -EXT / 2
    elif x == p.W:
        bx0 = p.W + EXT / 2 - s
    if y == 0:
        by0 = -EXT / 2
    elif y == p.D:
        by0 = p.D + EXT / 2 - s
    box = (round(bx0), round(by0), round(bx0 + s), round(by0 + s))
    for o in open_boxes(p):
        if _hit(box, o[:4], 60):
            raise E.Refuse(f"the column would stand in {o[4]}: choose a point at least 60 mm clear of it")
    for q in p.extras["posts"]:
        if _hit(box, q):
            raise E.Refuse(f"there is a column at {where} already")
    for cx, cy in p.columns:
        if _hit(box, (cx - 225, cy - 225, cx + 225, cy + 225)):
            raise E.Refuse(f"there is a column at {where} already")
    if _stair_hit(bundle, box):
        raise E.Refuse("the column would stand in the stair")
    if any(_hit(box, _ring(f)) for f in p.extras["flues"]) or any(_hit(box, tuple(v)) for v in p.extras["voids"]):
        raise E.Refuse("a shaft or a floor opening is there")
    hit = _furniture_hit(p, box)
    if hit:
        raise E.Refuse(f"the {hit} stands there: move it first")
    p.extras["posts"].append(list(box))
    return f"{s} mm column at {where} (RCC, visual: not a structural design)"


# ---- beam ------------------------------------------------------------------------------------------------------------
def _column_at(p, x, y):
    return any(b[0] - 60 <= x <= b[2] + 60 and b[1] - 60 <= y <= b[3] + 60 for b in p.extras["posts"]) or \
        any(abs(cx - x) <= 300 and abs(cy - y) <= 300 for cx, cy in p.columns)


def op_beam(p, bundle, room, side, offset=None, length=None, width=None, depth=None, between=False):
    E = _E()
    name = p.rooms[room][0]
    if side not in ("S", "N", "W", "E"):
        raise E.Ask(f"Which wall of {name} should the beam run along? (north, south, east or west)")
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    lo, hi = (x0, x1) if hz else (y0, y1)
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    outer = line in ((0, p.D) if hz else (0, p.W))
    w, d = int(width or (EXT if outer else INT)), int(depth or 300)
    if not 150 <= w <= 450:
        raise E.Refuse(f"a {w} mm wide beam is outside 150 to 450 mm")
    if not 200 <= d <= 600:
        raise E.Refuse(f"a {d} mm deep beam is outside 200 to 600 mm")
    if between:
        a, b = lo, hi
        for u, end in ((lo, "west" if hz else "south"), (hi, "east" if hz else "north")):
            pt = (u, line) if hz else (line, u)
            if not _column_at(p, *pt):
                raise E.Refuse(f"there is no column at the {end} end of the {side} wall of {name}: add one first")
    else:
        a = lo + snap(offset or 0)
        b = a + int(length) if length else hi
        if not lo <= a < b <= hi:
            raise E.Refuse(f"a beam from {a - lo:.0f} to {b - lo:.0f} mm is not inside the {side} wall of {name} ({hi - lo:.0f} mm long)")
    rect = (a, line - w / 2, b, line + w / 2) if hz else (line - w / 2, a, line + w / 2, b)
    H = p.ceiling
    for o in open_boxes(p):
        if _hit(rect, o[:4]) and H - d < o[5]:
            raise E.Refuse(f"{o[4]} is {o[5]} mm high: a {d} mm beam under the {H} mm slab would hang to {H - d} mm across it")
    mine = [a, line, b, line, w, d] if hz else [line, a, line, b, w, d]
    if any(_hit(rect, beam_rect(q)) for q in p.extras["beams"]):
        raise E.Refuse("there is a beam there already")
    if any(_hit(rect, _ring(f)) for f in p.extras["flues"]) or any(_hit(rect, tuple(v)) for v in p.extras["voids"]):
        raise E.Refuse("a shaft or a floor opening is there")
    p.extras["beams"].append(mine)
    return f"{w} x {d} mm beam along the {side} wall of {name}, {b - a:.0f} mm long" + (" between its columns" if between else "") + " (RCC, visual)"


# ---- doorways, openings and door / window styles ---------------------------------------------------------------------
def op_door_style(p, room, style, side=None, width=None, to=None, offset=None):
    """A sliding or an unequal double door: the door the Door tool adds, with its style. A sliding leaf parks on the
    wall face beside the opening, on the side with the room for it (a free run as long as the opening)."""
    E = _E()
    if style not in ("sliding", "unequal"):
        raise E.Refuse(f"door style {style!r}: sliding or unequal")
    lo, hi = {"sliding": (800, 1800), "unequal": (1300, 1800)}[style]
    w = int(width or {"sliding": 1200, "unequal": 1500}[style])
    if not lo <= w <= hi:
        raise E.Refuse(f"a {style.replace('unequal', 'unequal double')} door is {lo} to {hi} mm wide, not {w} mm")
    msg = E._door_add(p, room, side, w, to, offset)
    did, a, b, x, y, w = p.doors[-1]
    park = None
    if style == "sliding":
        park = _park(p, p.doors[-1])
        msg += f"; the leaf slides to the {park}"
    p.extras["dstyle"][did] = [style, park]
    msg += "" if style == "sliding" else "; two unequal leaves (about 2:1)"
    return msg


def _park(p, door):
    """The side (E, W, N or S) a sliding leaf parks on: the one with the longer free run of the room's wall; Refuse if
    neither has a run as long as the opening plus 50 mm."""
    E = _E()
    did, a, b, x, y, w = door
    hz = p.door_horiz(x, y)
    c = x if hz else y
    room = b if b != "OUT" else a
    bx0, by0, bx1, by1 = p.inner_box(room)
    lo, hi = (bx0, bx1) if hz else (by0, by1)
    runs = {"plus": hi - (c + w / 2), "minus": (c - w / 2) - lo}
    for o in open_boxes(p):
        if o[4] == did:
            continue
        cross = (o[1] <= y <= o[3]) if hz else (o[0] <= x <= o[2])
        if not cross:
            continue
        o0, o1 = (o[0], o[2]) if hz else (o[1], o[3])
        if o0 >= c + w / 2 - 1:
            runs["plus"] = min(runs["plus"], o0 - (c + w / 2))
        if o1 <= c - w / 2 + 1:
            runs["minus"] = min(runs["minus"], (c - w / 2) - o1)
    best = max(runs, key=runs.get)
    if runs[best] < w + 50:
        raise E.Refuse(f"a sliding leaf needs {w + 50} mm of clear wall beside the opening: the longest run is {max(runs.values()):.0f} mm")
    return {("plus", True): "E", ("minus", True): "W", ("plus", False): "N", ("minus", False): "S"}[(best, hz)]


def door_ok(p, d):
    """A styled door must still have what its style needs (a moved or widened one is checked again)."""
    st = p.extras["dstyle"].get(d[0])
    if st and st[0] == "unequal" and d[5] < 1300:
        raise _E().Refuse(f"{d[0]} is an unequal double door: it is at least 1300 mm wide")
    if st and st[0] == "sliding":
        if d[5] > 1800:
            raise _E().Refuse(f"{d[0]} is a sliding door: at most 1800 mm wide")
        st[1] = _park(p, d)


def resync(old, new):
    """After an operation: the styles of the doors, windows and doorways follow them. Doors are keyed by their id (a
    taken-out door loses its style; a moved or widened one is checked again); a window or doorway that moved with its
    wall (or was resized) is found again in its room (or between its two rooms)."""
    E = _E()
    new.extras["dstyle"] = {k: v for k, v in new.extras["dstyle"].items() if any(d[0] == k for d in new.doors)}
    olds = {d[0]: d for d in old.doors}
    for d in new.doors:
        if d[0] in new.extras["dstyle"]:
            door_ok(new, d)
    for n in new.extras["niches"]:  # a wall moved or an opening added: the niche must still fit
        niche_ok(new, n, new.extras["niches"])
    if old.windows != new.windows:
        left = [w for w in new.windows if w not in old.windows]
        out = []
        for x, y, st in new.extras["wstyle"]:
            if any((w[1], w[2]) == (x, y) for w in new.windows):  # still there (or just added, or resized about its centre)
                out.append([x, y, st])
                continue
            ow = next((w for w in old.windows if (w[1], w[2]) == (x, y)), None)
            near = [w for w in left if ow and w[0] == ow[0]]  # moved with its wall or along it: found again in its room
            if near:
                w = min(near, key=lambda w: abs(w[1] - x) + abs(w[2] - y))
                left.remove(w)
                out.append([w[1], w[2], st])
        new.extras["wstyle"] = out
    if old.passages != new.passages:
        left = [q for q in new.passages if q not in old.passages]
        out = []
        for fr in new.extras["pframes"]:
            if any(list(q[2:]) == fr for q in new.passages):
                out.append(fr)
                continue
            op_ = next((q for q in old.passages if list(q[2:]) == fr), None)
            near = [q for q in left if op_ and {q[0], q[1]} == {op_[0], op_[1]}]
            if near:
                left.remove(near[0])
                out.append([int(v) for v in near[0][2:]])
        new.extras["pframes"] = out


def op_doorway(p, room, frame, side=None, width=None, to=None, offset=None):
    """A doorway in a wall between two rooms (open, or with a timber frame and no leaf): the wall is cut through."""
    E = _E()
    w = int(width or 1000)
    msg = E._door_add(p, room, side, w, to, offset)  # finds the place, keeps the nibs and the clear distance to other doors
    did, a, b, x, y, w = p.doors.pop()
    if a == "OUT":
        raise E.Refuse("that is an outer wall: a way through it is a door to the outside (the Door tool)")
    if p.kind(a) == "bathroom" or p.kind(b) == "bathroom" or ("private" in {p.rooms[a][2], p.rooms[b][2]} and p.rooms[a][2] != p.rooms[b][2]):
        raise E.Refuse("a bath, or a private room with a public one, keeps its wall and door")
    seg = (x - w // 2, y, x + w // 2, y) if p.door_horiz(x, y) else (x, y - w // 2, x, y + w // 2)
    for o in p.passages:
        if _hit(seg, (o[2] - 1, o[3] - 1, o[4] + 1, o[5] + 1), 200):
            raise E.Refuse(f"it is less than 200 mm from the opening {o[0]}-{o[1]}")
    p.passages.append((a, b, *(int(v) for v in seg)))
    if frame:
        p.extras["pframes"].append([int(v) for v in seg])
    return (f"{w} mm doorway{' with a timber frame' if frame else ''} in the wall between {p.rooms[a][0]} and {p.rooms[b][0]}")


def op_window_style(p, room, style, side=None, width=None, offset=None, sill=None, height=None):
    """French window (a glazed pair, low sill), unglazed window opening or custom opening: a window the Window tool
    adds on an outer wall, with its own sill and head and its style."""
    E = _E()
    H = p.ceiling
    if style not in ("french", "open"):
        raise E.Refuse(f"window style {style!r}: french or open")
    if style == "french":
        w, s0 = int(width or 1500), int(sill if sill is not None else 300)
        head = s0 + int(height) if height else 2100
        if not 1200 <= w <= 2400:
            raise E.Refuse(f"a French window is 1200 to 2400 mm wide, not {w} mm")
        if not 100 <= s0 <= 450:
            raise E.Refuse(f"a French window's sill is 100 to 450 mm above the floor, not {s0} mm")
    else:
        w, s0 = int(width or 1200), int(sill if sill is not None else 900)
        head = s0 + int(height) if height else (2100 if style == "open" else s0 + 1200)
        if not 450 <= w <= 3000:
            raise E.Refuse(f"an opening is 450 to 3000 mm wide, not {w} mm")
        if s0 < 100:
            raise E.Refuse("an opening starts at least 100 mm above the floor (below that it is a door)")
    if head - s0 < 600:
        raise E.Refuse(f"an opening {head - s0} mm high is under 600 mm")
    if head > H - 250:
        raise E.Refuse(f"the head at {head} mm leaves under 250 mm of lintel below the {H} mm slab")
    msg = E.op_window(p, room, "add", side, w, offset)
    r, x, y, ww, _s, _h = p.windows[-1]
    p.windows[-1] = (r, x, y, ww, s0, head)
    p.extras["wstyle"].append([x, y, "french" if style == "french" else "open"])
    what = "French window" if style == "french" else "unglazed opening"
    return msg.replace("window ", f"{what} (sill {s0} mm, head {head} mm) ", 1)


def window_moved(p, old, new):
    """A window at `old` (x, y) now stands at `new` (None: it was taken out): its style goes with it."""
    p.extras["wstyle"] = [[*(new or old), s] for x, y, s in p.extras["wstyle"] if (x, y) == old and new] + \
                         [q for q in p.extras["wstyle"] if (q[0], q[1]) != old]


def style_of_window(p, x, y):
    return next((s for a, b, s in p.extras["wstyle"] if (a, b) == (x, y)), None)


# ---- niche: a furred-out box on the wall face with a recess in it ----------------------------------------------------
def niche_pieces(p, n):
    """The four solids of a furred niche as ((x0, y0, x1, y1), z0, z1) from the floor: sill block, head block and the two
    jambs. The niche is the opening between them; its back is the wall face, so nothing is cut out of the wall."""
    px, py, side, w, h, sill, depth, room = n
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    t = EXT if line in ((0, p.D) if hz else (0, p.W)) else INT
    sgn = 1 if side in ("S", "W") else -1
    face = line + sgn * t / 2
    c, b = (px if hz else py), NICHE_BORDER
    lo, hi = c - w / 2 - b, c + w / 2 + b
    n0, n1 = sorted((face, face + sgn * depth))

    def box(a, bb):
        return (a, n0, bb, n1) if hz else (n0, a, n1, bb)
    return [(box(lo, hi), sill - b, sill), (box(lo, hi), sill + h, sill + h + b),
            (box(lo, lo + b), sill, sill + h), (box(hi - b, hi), sill, sill + h)]


def niche_ok(p, n, others=()):
    """Refuse (with the reason) a niche that no longer fits where it stands."""
    E = _E()
    px, py, side, w, h, sill, depth, room = n
    if room not in p.rooms:
        raise E.Refuse("a niche stands in a room that is gone")
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    lo, hi = (x0, x1) if hz else (y0, y1)
    c, b = (px if hz else py), NICHE_BORDER
    if c - w / 2 - b < lo + 300 or c + w / 2 + b > hi - 300:
        raise E.Refuse(f"the niche is within 300 mm of a corner of {p.rooms[room][0]}")
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    if any(bb[0] == room and bb[1] == side for bb in p.bays) or (line in ((0, p.D) if hz else (0, p.W)) and any(bb[0] == room and bb[1] == side for bb in p.bays)):
        raise E.Refuse("a niche cannot stand on the wall of a bay")
    pieces = niche_pieces(p, n)
    outer = pieces[0][0]
    for o in open_boxes(p):
        if _hit(outer, o[:4], 100):
            raise E.Refuse(f"{o[4]} is less than 100 mm from the niche")
    for q in others:
        if q is not n and q[7] == room and _hit(outer, niche_pieces(p, q)[0][0], 100):
            raise E.Refuse("there is a niche there already")
    if any(_hit(outer, b_, 0) for b_ in p.extras["posts"]) or any(_hit(outer, _ring(f_)) for f_ in p.extras["flues"]):
        raise E.Refuse("a column or shaft is there")
    if sill < 1000:
        hit = _furniture_hit(p, outer)
        if hit:
            raise E.Refuse(f"the {hit} stands against that wall: move it first")
    return pieces


def op_niche(p, bundle, room, side, offset=None, width=None, height=None, depth=None, sill=None):
    E = _E()
    name = p.rooms[room][0]
    if side not in ("S", "N", "W", "E"):
        raise E.Ask(f"Which wall of {name} should the niche be on? (north, south, east or west)")
    w, h, d, sl = int(width or 600), int(height or 900), int(depth or 100), int(sill if sill is not None else 900)
    if not 200 <= w <= 1500:
        raise E.Refuse(f"a niche is 200 to 1500 mm wide, not {w} mm")
    if not 200 <= h <= 1500:
        raise E.Refuse(f"a niche is 200 to 1500 mm high, not {h} mm")
    if not 60 <= d <= 250:
        raise E.Refuse(f"a niche stands out 60 to 250 mm from the wall, not {d} mm")
    if sl < 300 or sl + h + NICHE_BORDER > p.ceiling - 200:
        raise E.Refuse(f"the niche runs from {sl - NICHE_BORDER} to {sl + h + NICHE_BORDER} mm: it needs 300 mm above the floor and 200 mm below the {p.ceiling} mm slab")
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    lo, hi = (x0, x1) if hz else (y0, y1)
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    if offset is None:  # the middle of the widest clear stretch of that wall
        spans = []
        for o in open_boxes(p):
            if (o[1] <= line <= o[3]) if hz else (o[0] <= line <= o[2]):
                spans.append((o[0], o[2]) if hz else (o[1], o[3]))
        for q in p.extras["niches"]:
            if q[7] == room and q[2] == side:
                pc = niche_pieces(p, q)[0][0]
                spans.append((pc[0], pc[2]) if hz else (pc[1], pc[3]))
        c = E._slot(lo + 300 + NICHE_BORDER, hi - 300 - NICHE_BORDER, w, [((a + b) / 2, b - a) for a, b in spans], None, 150)
        if c is None:
            raise E.Refuse(f"a {w} mm niche does not fit anywhere on the {side} wall of {name}")
    else:
        c = lo + snap(offset)
    n = [round(c) if hz else line, line if hz else round(c), side, w, h, sl, d, room]
    niche_ok(p, n, p.extras["niches"])
    p.extras["niches"].append(n)
    return (f"{w} x {h} mm niche, {d} mm deep, on the {side} wall of {name}, sill {sl} mm, centred {c - lo:.0f} mm along it "
            f"(furred out of plasterboard on the wall face: the wall is not cut)")


# ---- the plan drawing -------------------------------------------------------------------------------------------------
def svg_extras(p, sx, sy, s, ink):
    """SVG for the columns, beams, flues and niches of a plan (plan_edit.svg draws them over the walls)."""
    out = []
    for x0, y0, x1, y1 in p.extras["posts"]:
        out.append(f'<rect x="{sx(x0):.1f}" y="{sy(y1):.1f}" width="{(x1 - x0) * s:.1f}" height="{(y1 - y0) * s:.1f}" fill="{ink}" stroke="{ink}" stroke-width="0.5"/>')
    for q in p.extras["beams"]:
        r = beam_rect(q)
        out.append(f'<rect x="{sx(r[0]):.1f}" y="{sy(r[3]):.1f}" width="{(r[2] - r[0]) * s:.1f}" height="{(r[3] - r[1]) * s:.1f}" fill="none" '
                   f'stroke="{ink}" stroke-width="0.6" stroke-dasharray="3 2"/>')
    for v in p.extras["flues"]:
        rg = _ring(v)
        out.append(f'<rect x="{sx(rg[0]):.1f}" y="{sy(rg[3]):.1f}" width="{(rg[2] - rg[0]) * s:.1f}" height="{(rg[3] - rg[1]) * s:.1f}" fill="#d8d4cb" stroke="{ink}" stroke-width="0.8"/>'
                   f'<rect x="{sx(v[0]):.1f}" y="{sy(v[3]):.1f}" width="{(v[2] - v[0]) * s:.1f}" height="{(v[3] - v[1]) * s:.1f}" fill="#ffffff" stroke="{ink}" stroke-width="0.4"/>'
                   f'<line x1="{sx(v[0]):.1f}" y1="{sy(v[1]):.1f}" x2="{sx(v[2]):.1f}" y2="{sy(v[3]):.1f}" stroke="{ink}" stroke-width="0.4"/>'
                   f'<line x1="{sx(v[0]):.1f}" y1="{sy(v[3]):.1f}" x2="{sx(v[2]):.1f}" y2="{sy(v[1]):.1f}" stroke="{ink}" stroke-width="0.4"/>')
    for n in p.extras["niches"]:
        try:
            r = niche_pieces(p, n)[0][0]
        except KeyError:
            continue
        out.append(f'<rect x="{sx(r[0]):.1f}" y="{sy(r[3]):.1f}" width="{(r[2] - r[0]) * s:.1f}" height="{(r[3] - r[1]) * s:.1f}" fill="#ffffff" stroke="{ink}" stroke-width="0.6"/>')
    return "".join(out)


# ---- flue: an enclosed shaft through every storey --------------------------------------------------------------------
def _origin(bundle, k):
    return tuple(bundle["floors"][k].get("origin") or (0, 0))


def op_flue(p, bundle, floor, room, corner=None, size=None):
    E = _E()
    s = int(size or 300)
    if not 200 <= s <= 900:
        raise E.Refuse(f"a {s} mm flue is outside 200 to 900 mm")
    c = str(corner or "").upper()
    if c not in ("SW", "SE", "NW", "NE"):
        raise E.Ask(f"Which corner of {p.rooms[room][0]}? (ne, nw, se or sw)")
    bx0, by0, bx1, by1 = p.inner_box(room)
    vx0, vy0 = (bx0 if c[1] == "W" else bx1 - s), (by0 if c[0] == "S" else by1 - s)
    void = [round(vx0), round(vy0), round(vx0 + s), round(vy0 + s)]
    ring = (void[0] - FLUE_WALL, void[1] - FLUE_WALL, void[2] + FLUE_WALL, void[3] + FLUE_WALL)
    ox, oy = _origin(bundle, floor)
    o0 = _origin(bundle, 0)
    if _stair_hit(bundle, (ring[0] + ox - o0[0], ring[1] + oy - o0[1], ring[2] + ox - o0[0], ring[3] + oy - o0[1])):
        raise E.Refuse("the shaft would stand in the stair")
    names = []
    for k, fl in enumerate(bundle["floors"]):
        q = p if k == floor else Plan.from_dict(fl["plan"])
        kx, ky = _origin(bundle, k)
        mine = (ring[0] + ox - kx, ring[1] + oy - ky, ring[2] + ox - kx, ring[3] + oy - ky)
        v = [void[0] + ox - kx, void[1] + oy - ky, void[2] + ox - kx, void[3] + oy - ky]

        def holds(r):
            ib = q.inner_box(r)
            return (ib[0] - FLUE_WALL <= mine[0] and mine[2] <= ib[2] + FLUE_WALL and ib[1] - FLUE_WALL <= mine[1] and mine[3] <= ib[3] + FLUE_WALL
                    and ib[0] <= v[0] and v[2] <= ib[2] and ib[1] <= v[1] and v[3] <= ib[3])
        if not any(holds(r) for r in q.rooms):
            raise E.Refuse(f"on the {fl['name']} floor the shaft would not stand inside one room: a flue goes through every storey")
        for o in open_boxes(q):
            if _hit(mine, o[:4], 100):
                raise E.Refuse(f"on the {fl['name']} floor {o[4]} is less than 100 mm from the shaft")
        if any(_hit(mine, b) for b in q.extras["posts"]) or any(_hit(mine, beam_rect(a)) for a in q.extras["beams"]):
            raise E.Refuse(f"on the {fl['name']} floor a column or beam stands there")
        if any(_hit(mine, _ring(f)) for f in q.extras["flues"]) or any(_hit(v, tuple(f)) for f in q.extras["voids"]):
            raise E.Refuse(f"on the {fl['name']} floor there is a shaft or an opening there already")
        hit = _furniture_hit(q, mine)
        if hit:
            raise E.Refuse(f"on the {fl['name']} floor the {hit} stands there: move it first")
        q.extras["flues"].append(v)
        if k != floor:
            if set(E._failing(q, fl["entry"])) - set(E._failing(Plan.from_dict(fl["plan"]), fl["entry"])):
                raise E.Refuse(f"the shaft breaks a plan check on the {fl['name']} floor")
            fl["plan"] = q.to_dict()
        names.append(fl["name"])
    return f"{s} mm flue at the {c} corner of {p.rooms[room][0]}, {FLUE_WALL} mm walls, open through {', '.join(names)} (slabs cut)"


# ---- split: a new wall through a room --------------------------------------------------------------------------------
def op_split(p, bundle, floor, room, side, at=None, kind=None, name=None, width=None, door="hinged"):
    """A new wall parallel to the `side` wall of the room, `at` mm in from it (centreline to centreline): the strip
    beside that wall becomes a room of its own (`kind`: a use word such as store, study, bedroom, utility, pooja), the
    rest keeps the room. A door in the new wall joins them unless door is "none"."""
    E = _E()
    if side not in ("S", "N", "W", "E"):
        raise E.Ask(f"Which wall of {p.rooms[room][0]} should the new room be beside? (north, south, east or west)")
    if bundle["floors"][floor]["entry"] == room:
        raise E.Refuse(f"{p.rooms[room][0]} is the entrance: it keeps its shape")
    if any(room in (q[0], q[1]) for q in p.screens) or room in p.acoustic or room in {sh[0] for sh in p.shafts} \
            or any(q[7] == room for q in p.extras["niches"]):
        raise E.Refuse(f"{p.rooms[room][0]} has a partition, an acoustic wall, a shaft or a niche: it keeps its shape")
    nm, rk, zone, x0, y0, x1, y1 = p.rooms[room]
    hz = side in ("S", "N")
    lo, hi = (y0, y1) if hz else (x0, x1)
    if at is None:
        at = (hi - lo) // 2
    at = snap(at)
    if at < 1200 or (hi - lo) - at < 1200:
        raise E.Refuse(f"the new wall at {at} mm leaves {at:.0f} mm and {(hi - lo) - at:.0f} mm: each side is at least 1200 mm")
    L = lo + at if side in ("S", "W") else hi - at
    if kind:
        from .plan_edit import USES
        if kind not in USES:
            raise E.Refuse(f"no room use {kind!r}: {', '.join(sorted(USES))}")
        nk, nz, nn = USES[kind]
    else:
        nk, nz, nn = rk, zone, f"{nm} 2"
    nn = name or nn
    nid = next(i for i in (f"{room}-{k}" for k in range(2, 99)) if i not in p.rooms)
    strip = (x0, y0, x1, L) if side == "S" else (x0, L, x1, y1) if side == "N" else (x0, y0, L, y1) if side == "W" else (L, y0, x1, y1)
    rest = (x0, L, x1, y1) if side == "S" else (x0, y0, x1, L) if side == "N" else (L, y0, x1, y1) if side == "W" else (x0, y0, L, y1)
    ax = 1 if hz else 0  # the axis the new wall is measured on

    def straddles(a, b):
        return a - INT / 2 - 100 < L < b + INT / 2 + 100

    def part(px, py):
        v = py if hz else px
        return None if abs(v - L) < 1 else nid if (v < L) == (side in ("S", "W")) else room
    # the openings, furniture and fittings of the room go to the part they stand in; one across the new wall stops it
    doors = []
    for d in p.doors:
        did, a, b, x, y, w = d
        if room not in (a, b):
            doors.append(d)
            continue
        h = p.door_horiz(x, y)
        if h != hz and straddles((x, y)[ax] - w / 2, (x, y)[ax] + w / 2):  # a door in a wall running across the new one
            raise E.Refuse(f"{did} is in the way of the new wall (it is {abs((x, y)[ax] - L):.0f} mm from it)")
        to = part(x, y) or room
        doors.append((did, nid if a == room and to == nid else a, nid if b == room and to == nid else b, x, y, w))
    wins = []
    for r_, x, y, w, sl, hd in p.windows:
        if r_ != room:
            wins.append((r_, x, y, w, sl, hd))
            continue
        h = y in (0, p.D)
        if h != hz and straddles((x, y)[ax] - w / 2, (x, y)[ax] + w / 2):
            raise E.Refuse(f"the window at {x:.0f}, {y:.0f} is in the way of the new wall")
        wins.append((part(x, y) or room, x, y, w, sl, hd))
    pas = []
    for a, b, px0, py0, px1, py1 in p.passages:
        if room not in (a, b):
            pas.append((a, b, px0, py0, px1, py1))
            continue
        hq = py0 == py1
        if hq != hz and straddles(min((px0, py0)[ax], (px1, py1)[ax]), max((px0, py0)[ax], (px1, py1)[ax])):
            raise E.Refuse(f"the opening {a}-{b} is in the way of the new wall")
        to = part((px0 + px1) / 2, (py0 + py1) / 2) or room
        pas.append((nid if a == room and to == nid else a, nid if b == room and to == nid else b, px0, py0, px1, py1))
    for blk, fx0, fy0, fx1, fy1, rot in p.furniture:
        if _hit((fx0, fy0, fx1, fy1), (x0, y0, x1, y1)) and straddles((fx0, fy0)[ax], (fx1, fy1)[ax]):
            raise E.Refuse(f"the {blk} stands across the new wall: move it first")
    stair = bundle.get("stair")
    nl = (x0, L, x1, L) if hz else (L, y0, L, y1)
    if stair and _hit((nl[0] - 1, nl[1] - 1, nl[2] + 1, nl[3] + 1), stair["rect"]):
        raise E.Refuse("the new wall would cross the stair")
    line = (nl[0] - 1, nl[1] - 1, nl[2] + 1, nl[3] + 1)
    if any(_hit(line, _ring(f)) for f in p.extras["flues"]) or any(_hit(line, tuple(b)) for b in p.extras["voids"] + p.extras["posts"])             or any(_hit(line, (cx - 225, cy - 225, cx + 225, cy + 225)) for cx, cy in p.columns):
        raise E.Refuse("the new wall would cross a shaft, an opening or a column")
    bal, bays, chs = [], [], []
    for lst, out in ((p.balconies, bal), (p.bays, bays)):
        for t in lst:
            if t[0] != room:
                out.append(t)
                continue
            sd, a, b = t[1], t[2], t[3]
            if (sd in ("S", "N")) != hz and straddles(a, b):
                raise E.Refuse("a bay or balcony is across the new wall")
            pt = p._side_point(sd, (a + b) / 2)
            out.append((part(*pt) or room, *t[1:]))
    for t in p.chamfers:
        if t[0] != room:
            chs.append(t)
            continue
        (cx, cy), pa, pb = p.chamfer_points(t)
        if straddles(min(cy, pb[1]) if hz else min(cx, pa[0]), max(cy, pb[1]) if hz else max(cx, pa[0])):
            raise E.Refuse("a cut corner is across the new wall")
        chs.append((part(cx, cy) or room, *t[1:]))
    p.rooms[room] = (nm, rk, zone, *(round(v) for v in rest))
    p.rooms[nid] = (nn, nk, nz, *(round(v) for v in strip))
    p.doors, p.windows, p.passages, p.balconies, p.bays, p.chamfers = doors, wins, pas, bal, bays, chs
    msg = f"new wall {(L - lo) if side in ('S', 'W') else (hi - L):.0f} mm from the {side} wall of {nm}: {nn} ({(strip[2] - strip[0]) / 1000:.1f} x {(strip[3] - strip[1]) / 1000:.1f} m) beside it"
    if door != "none":
        w = int(width or 900)
        part_door = E._door_add(p, nid, None, w, room, None)
        msg += "; " + part_door
        if door == "sliding":
            _d = p.doors[-1]
            p.extras["dstyle"][_d[0]] = ["sliding", _park(p, _d)]
    return msg


# ---- dispatch ---------------------------------------------------------------------------------------------------------
def apply(p, op, bundle, floor):
    k = op["op"]
    g = op.get
    if k == "column":
        return p, op_column(p, bundle, op["room"], g("corner"), g("side"), g("offset"), g("size"), g("grid"))
    if k == "beam":
        return p, op_beam(p, bundle, op["room"], g("side"), g("offset"), g("length"), g("size") or g("width"), g("depth"), bool(g("between")))
    if k == "cut":
        kind = g("kind", "door")
        if kind in ("door", "frame"):
            return p, op_doorway(p, op["room"], kind == "frame", g("side"), g("width"), g("to"), g("offset"))
        if kind in ("window", "custom"):
            return p, op_window_style(p, op["room"], "open", g("side"), g("width"), g("offset"), g("sill"), g("height"))
        raise _E().Refuse(f"no opening kind {kind}")
    if k == "wstyle":
        return p, op_window_style(p, op["room"], g("style", "french"), g("side"), g("width"), g("offset"), g("sill"), g("height"))
    if k == "dstyle":
        return p, op_door_style(p, op["room"], g("style", "sliding"), g("side"), g("width"), g("to"), g("offset"))
    if k == "niche":
        return p, op_niche(p, bundle, op["room"], g("side"), g("offset"), g("width"), g("height"), g("depth"), g("sill"))
    if k == "flue":
        return p, op_flue(p, bundle, floor, op["room"], g("corner"), g("size"))
    if k == "split":
        return p, op_split(p, bundle, floor, op["room"], g("side"), g("at") or g("depth"), g("kind"), g("name"), g("width"), g("door") or "hinged")
    raise _E().Refuse(f"unknown operation {k}")


# ---- turning and mirroring the extras with the plan ------------------------------------------------------------------
def transform_extras(ex, f, rect, side_map):
    """Extras moved by `f` (a point map), `rect` (a rectangle map) and `side_map` (side letters), for Plan.transformed
    and Plan.mirrored."""
    e = blank(ex)
    out = {"posts": [list(rect(*b)) for b in e["posts"]],
           "flues": [list(rect(*b)) for b in e["flues"]], "voids": [list(rect(*b)) for b in e["voids"]],
           "pframes": [list(rect(*b)) for b in e["pframes"]],
           "wstyle": [[*f(x, y), s] for x, y, s in e["wstyle"]],
           "niches": [[*f(n[0], n[1]), side_map.get(n[2], n[2]), *n[3:]] for n in e["niches"]],
           "dstyle": {k: [v[0], side_map.get(v[1], v[1]) if v[1] else v[1]] for k, v in e["dstyle"].items()}, "beams": []}
    for x0, y0, x1, y1, w, d in e["beams"]:
        (a, b), (c, dd) = f(x0, y0), f(x1, y1)
        out["beams"].append([min(a, c), min(b, dd), max(a, c), max(b, dd), w, d])
    return out
