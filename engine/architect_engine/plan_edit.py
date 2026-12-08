"""AI4-1 / AI4-6: a drafted plan edited by instruction, version by version.

    edit(bundle, text, ai=False, selected=None, history=())  -> {bundle, applied, refused, questions, compare, changed}
    load(folder) / save(bundle, folder)                       -> the plan bundle on disk (plan.json + build input)
    run(folder, text, ...)                                    -> edit + save as the next version folder (nothing written
                                                                 when nothing was applied)

A bundle is what the layout solver drafted, kept with the house so it can be edited later:
    {"floors": [{"name", "entry", "plan": Plan.to_dict()}], "stair": rect | None, "facing": "S", "version": 1,
     "log": [{"text", "ops", "applied"}], "brief": {...}}

Operations, the only things an instruction can do (the rule parser below, or the local model choosing from them):
    wall       grow or shrink a room by moving one of its inner walls ("make the kitchen bigger", "move the wall
               between the kitchen and the dining room 300 mm south"); outer walls are the plot's edge: refused
    furniture  move / rotate / remove / add a piece ("sofa beside the window", "bed to the opposite wall",
               "rotate the dining table 90", "TV unit opposite the sofa", "wardrobe away from the door")
    door       shift or widen a door ("shift the bathroom entrance 300 mm north", "widen the study door to 1000")
    use        change a room's use ("make the study a guest bedroom"): its furniture is replaced by the new use's
    open       open two rooms into one (an L- or T-shaped room: the wall between them comes out)
    balcony    a balcony on a room's outer wall, with a glazed door onto it
    bay        an angled or curved bay window pushing a room's outer wall out
    face       the plan turned so its prime facade faces another direction (the whole plan, re-checked)

Every operation runs on a copy and is then checked by Plan.checks: an edit that makes a passing check fail is refused
with the reason, and the plan stays as it was. Nothing is guessed: a piece or room that matches more than one thing
comes back as a question.
"""

import html
import json
import math
import os
import re

from . import plan_features as PF
from .rect_plan import EXT, INT, Plan, build_floors

SIDE_WORDS = {"north": "N", "south": "S", "east": "E", "west": "W", "top": "N", "bottom": "S", "right": "E", "left": "W",
              "up": "N", "down": "S"}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
SIDES_OUT = ("S", "N", "W", "E")
WALL_ROT = {"S": 0, "N": 180, "W": 90, "E": 270}  # a piece with its back to that wall (the solver's convention)
BACK = {v: k for k, v in WALL_ROT.items()}
PIECE_WORDS = [("dining table", "dining table"), ("dining chair", "dining chair"), ("coffee table", "coffee table"),
               ("side table", "side table"), ("tv unit", "tv unit"), ("tv", "tv unit"), ("television", "tv unit"),
               ("office chair", "office chair"), ("bedside", "bedside"), ("nightstand", "bedside"), ("wardrobe", "wardrobe"),
               ("closet", "wardrobe"), ("armchair", "armchair"), ("lounge chair", "armchair"), ("sofa", "sofa 3s"),
               ("couch", "sofa 3s"), ("bed", "bed"), ("desk", "desk"), ("study table", "desk"), ("island", "island"),
               ("console", "console"), ("wc", "wc"), ("toilet", "wc"), ("basin", "basin"), ("shower", "shower")]
SIZES = {"sofa 3s": (2300, 950), "armchair": (850, 850), "coffee table": (1200, 700), "side table": (500, 500),
         "tv unit": (2200, 450), "console": (1200, 450), "desk": (1400, 700), "office chair": (600, 600),
         "wardrobe": (2400, 600), "bedside": (500, 500), "bed queen": (1800, 2150), "bed king": (2000, 2200),
         "dining table": (1800, 1000), "dining chair": (450, 450), "bed single": (1000, 2050),
         "bed double": (1500, 2050)}  # an Indian queen (60 x 78 in) with its headboard: a tight master bedroom
SATELLITES = {"bed king": ("bedside",), "bed queen": ("bedside",), "bed double": ("bedside",), "bed single": ("bedside",), "dining table": ("dining chair",),
              "desk": ("office chair",)}
USES = {"guest bedroom": ("bedroom", "semi-private", "Guest bedroom"), "bedroom": ("bedroom", "private", "Bedroom"),
        "kids room": ("bedroom", "private", "Kids' bedroom"), "study": ("study", "semi-private", "Study"),
        "office": ("study", "semi-private", "Home office"), "library": ("study", "semi-private", "Library"),
        "store": ("pantry", "semi-private", "Store"), "pooja": ("room", "public", "Pooja"),
        "home theatre": ("theatre", "semi-private", "Home theatre"), "theatre": ("theatre", "semi-private", "Home theatre"),
        "gym": ("room", "semi-private", "Gym"), "walk-in wardrobe": ("wardrobe", "private", "Walk-in wardrobe"),
        "dressing": ("wardrobe", "private", "Dressing room"), "utility": ("utility", "service", "Utility")}
WET = ("bathroom", "kitchen", "utility")
GAP = 100  # a piece's back off its wall's finished face


class Ask(Exception):
    """The instruction matches more than one thing, or needs a detail: a question for the user."""


class Refuse(Exception):
    """The instruction cannot be done as asked: the reason."""


# ---- reading the instruction ----------------------------------------------------------------------------------------
def mm(text, default=None):
    """The first length in the text, in mm ("300 mm", "30 cm", "1.2 m", "2 ft", "6 inches"); a bare number is mm
    (a bare number under 15 is metres)."""
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(mm|millimet\w*|cm|centimet\w*|m\b|met\w*|ft|feet|foot|'|in\b|inch\w*|\")?", text)
    if not m:
        return default
    v, u = float(m.group(1)), (m.group(2) or "").lower()
    if u.startswith(("mm", "millim")):
        return v
    if u.startswith(("cm", "centi")):
        return v * 10
    if u in ("m",) or u.startswith("met"):
        return v * 1000
    if u in ("ft", "feet", "foot", "'"):
        return v * 304.8
    if u.startswith("in") or u == '"':
        return v * 25.4
    return v * 1000 if v < 15 else v


def _norm(s):
    return " " + re.sub(r"[^a-z0-9]+", " ", s.lower()).strip() + " "


def aliases(p):
    """{phrase: room id}: room names, their kind words, ids, and the usual short forms ("master bath")."""
    out = {}
    for r, (name, kind, *_rest) in p.rooms.items():
        n = _norm(name).strip()
        out.setdefault(n, set()).add(r)
        out.setdefault(r.lower(), set()).add(r)
        if n.endswith(" bath"):
            out.setdefault(n + "room", set()).add(r)
            base = n[:-5].replace(" bedroom", "")
            out.setdefault(base + " bath", set()).add(r)
            out.setdefault(base + " bathroom", set()).add(r)
        if n.endswith(" dressing"):
            out.setdefault(n[:-9].replace(" bedroom", "") + " dressing", set()).add(r)
        if n.endswith(" room"):
            out.setdefault(n[:-5], set()).add(r)
        if n == "bedroom corridor":
            out.setdefault("corridor", set()).add(r)
        if n.startswith("master bedroom") and n == "master bedroom":
            out.setdefault("master", set()).add(r)
        kw = {"bathroom": ("bathroom", "bath", "toilet"), "bedroom": ("bedroom",), "kitchen": ("kitchen",), "living": ("living", "lounge"),
              "dining": ("dining",), "study": ("study",), "hall": ("hall",), "theatre": ("theatre",), "wardrobe": ("dressing",)}.get(kind, ())
        for w in kw:
            out.setdefault(w, set()).add(r)
    return out


def rooms_named(p, clause):
    """[(phrase, {room ids})] named in the clause, longest phrases first, a phrase inside a longer named one dropped."""
    low, al = _norm(clause), aliases(p)
    hits = []
    for phrase in sorted(al, key=len, reverse=True):
        for m in re.finditer(" " + re.escape(phrase) + " ", low):
            span = (m.start(), m.end())
            if not any(a <= span[0] and span[1] <= b for a, b, _ in hits):
                hits.append((span[0], span[1], phrase))
    hits.sort()
    return [(ph, al[ph]) for _, _, ph in hits]


def one_room(p, phrase, ids, why="room"):
    if len(ids) == 1:
        return next(iter(ids))
    names = ", ".join(f"{r} ({p.rooms[r][0]})" for r in sorted(ids))
    raise Ask(f"Which {phrase}? {names}")


def two_rooms(p, named):
    """The two rooms of "between X and Y": a room the first phrase names is not a candidate for the second, so
    "the foyer and the hall" is FOY and HAL even though the foyer is a hall too."""
    ids = [set(named[0][1]), set(named[1][1])]
    for i, j in ((0, 1), (1, 0)):
        if len(ids[i]) == 1 and len(ids[j] - ids[i]) >= 1:
            ids[j] -= ids[i]
    return one_room(p, named[0][0], ids[0]), one_room(p, named[1][0], ids[1])


def _piece_word(clause):
    low = _norm(clause)
    hits = []
    for w, blk in PIECE_WORDS:
        for m in re.finditer(" " + re.escape(w) + "s? ", low):
            if not any(a <= m.start() < b for a, b, _ in hits):
                hits.append((m.start(), m.end(), blk))
    hits.sort()
    return [b for _, _, b in hits]


def _matches(blk, word):
    return blk == word or (word == "bed" and blk.startswith("bed ") and blk != "bedside") or (word == "sofa 3s" and blk.startswith("sofa"))


# ---- geometry helpers -----------------------------------------------------------------------------------------------
def room_of(p, x, y):
    return next((r for r in p.rooms if p.rect(r)[0] <= x <= p.rect(r)[2] and p.rect(r)[1] <= y <= p.rect(r)[3]), None)


def centre(f):
    return (f[1] + f[3]) / 2, (f[2] + f[4]) / 2


def size(f):
    """(width along its back wall, depth) of a piece."""
    w, d = f[3] - f[1], f[4] - f[2]
    return (w, d) if f[5] % 180 == 0 else (d, w)


def pieces(p, word, room=None):
    return [i for i, f in enumerate(p.furniture) if _matches(f[0], word) and (room is None or room_of(p, *centre(f)) == room)]


NICE = {"sofa 3s": "sofa", "bed king": "king bed", "bed queen": "queen bed", "bed single": "single bed", "bed double": "double bed", "tv unit": "TV unit", "wc": "WC"}


def nice(b):
    return NICE.get(b, b)


def find_piece(p, word, room=None):
    hits = pieces(p, word, room)
    if not hits:
        where = f" in {p.rooms[room][0]}" if room else ""
        raise Refuse(f"no {nice(word)}{where} in the plan")
    if len(hits) > 1:
        rooms = sorted({room_of(p, *centre(p.furniture[i])) for i in hits})
        if len(rooms) > 1:
            raise Ask(f"Which {nice(word)}? There is one in: " + ", ".join(f"{r} ({p.rooms[r][0]})" for r in rooms))
        if word not in ("dining chair", "bedside", "armchair"):
            raise Ask(f"Which {nice(word)}? {len(hits)} in {p.rooms[rooms[0]][0]}")
    return hits[0]


def group(p, i):
    """The piece and its satellites (a bed's bedsides, a table's chairs, a desk's chair) within 800 mm."""
    f = p.furniture[i]
    sats = SATELLITES.get(f[0], ())
    out = [i]
    for j, g in enumerate(p.furniture):
        if j != i and g[0] in sats and g[1] < f[3] + 800 and f[1] < g[3] + 800 and g[2] < f[4] + 800 and f[2] < g[4] + 800:
            out.append(j)
    return out


def _rotate_rect(f, cx, cy, turn):
    """A furniture tuple turned anticlockwise by `turn` (90 multiples) about (cx, cy)."""
    turn %= 360
    pts = [(f[1], f[2]), (f[3], f[4])]
    rot = {0: lambda x, y: (x, y), 90: lambda x, y: (cx - (y - cy), cy + (x - cx)), 180: lambda x, y: (2 * cx - x, 2 * cy - y),
           270: lambda x, y: (cx + (y - cy), cy - (x - cx))}[turn]
    (a, b), (c, d) = rot(*pts[0]), rot(*pts[1])
    return (f[0], min(a, c), min(b, d), max(a, c), max(b, d), (f[5] + turn) % 360)


def _move(p, idx, dx, dy):
    for j in idx:
        b, x0, y0, x1, y1, r = p.furniture[j]
        p.furniture[j] = (b, x0 + dx, y0 + dy, x1 + dx, y1 + dy, r)


def _bbox(p, idx):
    fs = [p.furniture[j] for j in idx]
    return min(f[1] for f in fs), min(f[2] for f in fs), max(f[3] for f in fs), max(f[4] for f in fs)


def _clamp(p, idx, room, margin=50):
    """Shift the group inside the room's clear box; refuse when it does not fit."""
    bx0, by0, bx1, by1 = p.inner_box(room)
    x0, y0, x1, y1 = _bbox(p, idx)
    if x1 - x0 > bx1 - bx0 - 2 * margin or y1 - y0 > by1 - by0 - 2 * margin:
        raise Refuse(f"{nice(p.furniture[idx[0]][0])} ({x1 - x0:.0f} x {y1 - y0:.0f}) does not fit in {p.rooms[room][0]}")
    dx = max(0, bx0 + margin - x0) - max(0, x1 - (bx1 - margin))
    dy = max(0, by0 + margin - y0) - max(0, y1 - (by1 - margin))
    _move(p, idx, dx, dy)


def _against(p, idx, room, side, along=None, gap=GAP):
    """The group turned to put the main piece's back to `side` of the room, `along` its centre on that wall."""
    f = p.furniture[idx[0]]
    turn = (WALL_ROT[side] - f[5]) % 360
    cx, cy = centre(f)
    for j in idx:
        p.furniture[j] = _rotate_rect(p.furniture[j], cx, cy, turn)
    f = p.furniture[idx[0]]
    bx0, by0, bx1, by1 = p.inner_box(room)
    cx, cy = centre(f)
    if side in ("S", "N"):
        dy = (by0 + gap - f[2]) if side == "S" else (by1 - gap - f[4])
        dx = (along - cx) if along is not None else 0
    else:
        dx = (bx0 + gap - f[1]) if side == "W" else (bx1 - gap - f[3])
        dy = (along - cy) if along is not None else 0
    _move(p, idx, dx, dy)
    _clamp(p, idx, room, margin=min(gap, 50))


def outer_sides(p, room):
    x0, y0, x1, y1 = p.rect(room)
    return [s for s, ok in (("S", y0 == 0), ("N", y1 == p.D), ("W", x0 == 0), ("E", x1 == p.W)) if ok]


def window_side(p, room):
    """(side, window) of the room's largest window, None if it has none."""
    best = None
    for w in p.windows:
        if w[0] != room:
            continue
        s = next((s for s in ("S", "N", "W", "E") if p._on_side(w, s)), None)
        if s and (best is None or w[3] * (w[5] - w[4]) > best[1][3] * (best[1][5] - best[1][4])):
            best = (s, w)
    return best


def door_sides(p, room):
    """{side: [door centre along it]} of the doors on the room's walls."""
    x0, y0, x1, y1 = p.rect(room)
    out = {}
    for d in p.doors:
        if room not in (d[1], d[2]):
            continue
        x, y = d[3], d[4]
        s = "S" if y == y0 else "N" if y == y1 else "W" if x == x0 else "E" if x == x1 else None
        if s:
            out.setdefault(s, []).append(x if s in ("S", "N") else y)
    return out


def best_wall(p, room, width):
    """The wall a piece of `width` goes against: no door on it, long enough, not the main window wall if avoidable."""
    x0, y0, x1, y1 = p.inner_box(room)
    ws = window_side(p, room)
    doors = door_sides(p, room)
    cands = []
    for s in ("W", "E", "S", "N"):
        length = (x1 - x0) if s in ("S", "N") else (y1 - y0)
        if length < width + 200:
            continue
        cands.append(((s in doors) * 2 + (ws is not None and ws[0] == s), -length, s))
    if not cands:
        raise Refuse(f"no wall in {p.rooms[room][0]} is long enough for a {width:.0f} mm piece")
    return min(cands)[2]


# ---- operations -----------------------------------------------------------------------------------------------------
def op_wall(p, room, side, by):
    """Grow (by > 0) or shrink the room by moving its `side` wall; the rooms across the wall give or take the space.
    The wall's whole run moves: every room along it on either side keeps its other walls."""
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    c = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    if c in ((0, p.D) if hz else (0, p.W)):
        raise Refuse(f"the {side} wall of {p.rooms[room][0]} is an outer wall (the footprint's edge): add a bay or a balcony instead")
    new = c + (by if side in ("N", "E") else -by)
    lo, hi = (x0, x1) if hz else (y0, y1)
    owner = {j: room_of(p, *centre(f)) for j, f in enumerate(p.furniture)}  # before the rooms change
    while True:  # the closure: every room on the line overlapping the span, on either side
        near, far = [], []
        for r in p.rooms:
            a0, b0, a1, b1 = p.rect(r)
            r_lo, r_hi = (a0, a1) if hz else (b0, b1)
            if r_hi <= lo or r_lo >= hi:
                continue
            if (b1 if hz else a1) == c:
                near.append(r)
            elif (b0 if hz else a0) == c:
                far.append(r)
        spans = [((p.rect(r)[0], p.rect(r)[2]) if hz else (p.rect(r)[1], p.rect(r)[3])) for r in near + far]
        nlo, nhi = min(s[0] for s in spans), max(s[1] for s in spans)
        if (nlo, nhi) == (lo, hi):
            break
        lo, hi = nlo, nhi
    old = {r: p.rect(r) for r in near + far}
    for r in near + far:
        a0, b0, a1, b1 = p.rect(r)
        if hz:
            b1, b0 = (new, b0) if r in near else (b1, new)
        else:
            a1, a0 = (new, a0) if r in near else (a1, new)
        if a1 - a0 < 900 or b1 - b0 < 900:
            raise Refuse(f"{p.rooms[r][0]} would be {a1 - a0:.0f} x {b1 - b0:.0f} mm")
        p.rooms[r] = p.rooms[r][:3] + (int(a0), int(b0), int(a1), int(b1))
    moved = set(near + far)
    # doors and passages on the moved line follow it; those across it stay inside their rooms (clamped)
    for k, d in enumerate(p.doors):
        did, a, b, x, y, w = d
        if (hz and y == c and lo < x < hi) or (not hz and x == c and lo < y < hi):
            p.doors[k] = (did, a, b, x, new, w) if hz else (did, a, b, new, y, w)
    for k, ps in enumerate(p.passages):
        a, b, px0, py0, px1, py1 = ps
        if hz and py0 == py1 == c:
            p.passages[k] = (a, b, px0, new, px1, new)
        elif not hz and px0 == px1 == c:
            p.passages[k] = (a, b, new, py0, new, py1)
    _fit_openings(p, moved)
    p.columns = [((x, new) if hz and y == c and lo <= x <= hi else (new, y) if not hz and x == c and lo <= y <= hi else (x, y))
                 for x, y in p.columns]
    # furniture: pieces backed onto the moved wall go with it; any piece now crossing a wall is pushed back inside
    delta = new - c
    done = set()
    for j, r in owner.items():  # a centred piece (a bed, a table) stays centred, its satellites with it
        if r not in moved or j in done or p.furniture[j][0] not in SATELLITES:
            continue
        f = p.furniture[j]
        k = 1 if hz else 0
        was = (old[r][k] + old[r][k + 2]) / 2
        if abs(centre(f)[k] - was) <= 150:
            now = (p.rect(r)[k] + p.rect(r)[k + 2]) / 2
            idx = group(p, j)
            _move(p, idx, 0 if hz else now - was, now - was if hz else 0)
            done |= set(idx)
    for j, r in owner.items():
        if r not in moved:
            continue
        f = p.furniture[j]
        edge = (f[4] if r in near else f[2]) if hz else (f[3] if r in near else f[1])
        face = c - INT / 2 if r in near else c + INT / 2
        if j not in done and abs(edge - face) <= 250:  # backed onto the moved wall: it goes with the wall
            _move(p, [j], 0 if hz else delta, delta if hz else 0)
        _clamp(p, [j], r, margin=40)
    from .layout_solver import _daylight
    _daylight(p)  # a bigger room may need a bigger window (only rooms short of 1/10 glazing change)
    p.shafts = [(r, *_inside(p, r, (x0_, y0_, x1_, y1_))) for r, x0_, y0_, x1_, y1_ in p.shafts]
    others = sorted(moved - {room})
    return f"{p.rooms[room][0]}: {side} wall moved {by:+.0f} mm" + (f" (with {', '.join(p.rooms[r][0] for r in others)})" if others else "")


def _inside(p, r, box):
    bx0, by0, bx1, by1 = p.inner_box(r)
    x0, y0, x1, y1 = box
    dx = max(0, bx0 - x0) - max(0, x1 - bx1)
    dy = max(0, by0 - y0) - max(0, y1 - by1)
    return x0 + dx, y0 + dy, x1 + dx, y1 + dy


def _fit_openings(p, rooms):
    """Doors on walls of the given rooms kept within the wall they share (100 mm nibs); windows within their room."""
    for k, d in enumerate(p.doors):
        did, a, b, x, y, w = d
        if a not in rooms and b not in rooms:
            continue
        spans = []
        hz = p.door_horiz(x, y) or any(y in (p.rect(r)[1], p.rect(r)[3]) for r in (a, b) if r != "OUT")
        for r in (a, b):
            if r == "OUT":
                continue
            bx0, by0, bx1, by1 = p.inner_box(r)
            spans.append((bx0, bx1) if hz else (by0, by1))
        lo, hi = max(s[0] for s in spans) + w / 2 + 100, min(s[1] for s in spans) - w / 2 - 100
        if lo > hi:
            continue  # reported by the nib check
        if hz:
            p.doors[k] = (did, a, b, min(max(x, lo), hi), y, w)
        else:
            p.doors[k] = (did, a, b, x, min(max(y, lo), hi), w)
    for k, wn in enumerate(p.windows):
        r, x, y, w, s, h = wn
        if r not in rooms:
            continue
        x0, y0, x1, y1 = p.rect(r)
        hz = y in (0, p.D)
        a, b = (x0, x1) if hz else (y0, y1)
        w = min(w, b - a - 800)
        cpos = min(max(x if hz else y, a + 400 + w / 2), b - 400 - w / 2)
        p.windows[k] = (r, cpos if hz else x, y if hz else cpos, w, s, h)


def op_furniture(p, action, word, room=None, side=None, by=None, turn=None, target=None, other=None):
    if action == "add":
        if not room:
            raise Ask(f"Which room should the {nice(word)} go in?")
        blk = {"bed": "bed queen"}.get(word, word)
        w, d = SIZES.get(blk, (900, 600))
        p.furniture.append((blk, 0, 0, w, d, 0))
        i = len(p.furniture) - 1
        cx, cy = [(a + b) / 2 for a, b in zip(p.inner_box(room)[:2], p.inner_box(room)[2:])]
        _move(p, [i], cx - w / 2, cy - d / 2)
        _against(p, [i], room, side or best_wall(p, room, w))
        return f"{nice(blk)} added in {p.rooms[room][0]}"
    i = find_piece(p, word, room)
    f = p.furniture[i]
    room = room_of(p, *centre(f))
    idx = group(p, i)
    name = f"{nice(f[0])} in {p.rooms[room][0]}"
    if action == "remove":
        sats = [p.furniture[j][0] for j in idx[1:]]
        p.furniture = [g for j, g in enumerate(p.furniture) if j not in idx]
        return f"{name} removed" + (f" with its {len(sats)} {sats[0]}(s)" if sats else "")
    if action == "rotate":
        t = int(round((turn or 90) / 90)) * 90 % 360
        cx, cy = centre(f)
        for j in idx:
            p.furniture[j] = _rotate_rect(p.furniture[j], cx, cy, t)
        _clamp(p, idx, room)
        return f"{name} turned {t} degrees"
    if action == "away":  # away from the room's nearest door
        doors = [(d[3], d[4]) for d in p.doors if room in (d[1], d[2])]
        if not doors:
            raise Refuse(f"{p.rooms[room][0]} has no door to move away from")
        cx, cy = centre(f)
        dx_, dy_ = min(((cx - x, cy - y) for x, y in doors), key=lambda v: math.hypot(*v))
        step = by or 300
        mv = (math.copysign(step, dx_), 0) if abs(dx_) >= abs(dy_) else (0, math.copysign(step, dy_))
        _move(p, idx, *mv)
        _clamp(p, idx, room)
        return f"{name} moved {step:.0f} mm away from the door"
    if action == "apart":  # increase the distance between this piece and `other`
        j = find_piece(p, other, room)
        ox, oy = centre(p.furniture[j])
        cx, cy = centre(f)
        step = by or 300
        mv = (math.copysign(step, cx - ox), 0) if abs(cx - ox) >= abs(cy - oy) else (0, math.copysign(step, cy - oy))
        _move(p, idx, *mv)
        _clamp(p, idx, room)
        return f"{name} moved {step:.0f} mm further from the {nice(p.furniture[j][0])}"
    if action == "opposite_of":  # e.g. the TV unit facing the sofa: on the wall the sofa looks at, centred on it
        j = find_piece(p, other, room)
        g = p.furniture[j]
        wall = OPPOSITE[BACK[g[5]]]
        gx, gy = centre(g)
        _against(p, idx, room, wall, along=gx if wall in ("S", "N") else gy)
        return f"{name} on the {wall} wall, opposite the {nice(g[0])}"
    if action == "move":
        if target == "window":
            ws = window_side(p, room)
            if not ws:
                raise Refuse(f"{p.rooms[room][0]} has no window")
            s, w = ws
            fw, fd = size(f)
            wpos = w[1] if s in ("S", "N") else w[2]
            bx0, by0, bx1, by1 = p.inner_box(room)
            lo, hi = (bx0, bx1) if s in ("S", "N") else (by0, by1)
            if w[4] >= 900 or fw <= w[3]:  # a high sill: the piece may sit under the window
                along = wpos
            else:  # a low sill (a door or full-height glass): beside it, on the longer side
                left, right = wpos - w[3] / 2 - lo, hi - (wpos + w[3] / 2)
                along = (lo + left / 2) if left >= right else (hi - right / 2)
                if max(left, right) < fw + 100:
                    raise Refuse(f"no space beside the window in {p.rooms[room][0]} for the {fw:.0f} mm {nice(f[0])}")
            _against(p, idx, room, s, along=along)
            return f"{name} to the window wall ({s})"
        if target == "opposite":
            s = OPPOSITE[BACK[f[5]]]
            cx, cy = centre(f)
            _against(p, idx, room, s, along=cx if s in ("S", "N") else cy)
            return f"{name} to the opposite ({s}) wall"
        if target in ("N", "S", "E", "W") and not by:
            cx, cy = centre(f)
            _against(p, idx, room, target, along=cx if target in ("S", "N") else cy)
            return f"{name} to the {target} wall"
        if target in ("N", "S", "E", "W") and by:
            dx, dy = {"N": (0, by), "S": (0, -by), "E": (by, 0), "W": (-by, 0)}[target]
            before = _bbox(p, idx)
            _move(p, idx, dx, dy)
            _clamp(p, idx, room)
            after = _bbox(p, idx)
            moved = math.hypot(after[0] - before[0], after[1] - before[1])
            if moved + 1 < by:
                raise Refuse(f"{name} can move only {moved:.0f} mm {target} before it meets the wall")
            return f"{name} moved {by:.0f} mm {target}"
        if target == "centre":
            bx0, by0, bx1, by1 = p.inner_box(room)
            x0, y0, x1, y1 = _bbox(p, idx)
            _move(p, idx, (bx0 + bx1) / 2 - (x0 + x1) / 2, (by0 + by1) / 2 - (y0 + y1) / 2)
            return f"{name} centred in the room"
    raise Ask(f"Where should the {nice(f[0])} go? (a wall: north / south / east / west, the window wall, the opposite wall, or a distance)")


def _neighbour(p, room, side, at=None):
    """The room across the `side` wall of `room`: the one `at` mm along that wall from the room's low corner, else the
    one sharing the longest stretch of it."""
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    best = None
    for r in p.rooms:
        if r == room or _shared_side(p, room, r) != side:
            continue
        rx0, ry0, rx1, ry1 = p.rect(r)
        lo, hi = (max(x0, rx0), min(x1, rx1)) if hz else (max(y0, ry0), min(y1, ry1))
        if at is not None and lo <= (x0 if hz else y0) + at <= hi:
            return r
        if best is None or hi - lo > best[0]:
            best = (hi - lo, r)
    if best is None or at is not None:
        raise Refuse(f"no room across the {side} wall of {p.rooms[room][0]}" + (" at that point" if best else ""))
    return best[1]


def _slot(lo, hi, w, taken, at=None, gap=300):
    """Centre of a `w` wide opening between lo and hi, `gap` clear of the `taken` (centre, width) openings: at `at`
    when given, else the middle of the widest free stretch. None when it does not fit."""
    if at is not None:
        at = min(max(at, lo + w / 2), hi - w / 2)
        return at if all(abs(at - c) >= (w + ow) / 2 + gap for c, ow in taken) else None
    best, edge = None, lo
    for c, ow in sorted(taken) + [(hi + gap, 0)]:
        if c - ow / 2 - gap - edge >= w and (best is None or c - ow / 2 - gap - edge > best[1] - best[0]):
            best = (edge, c - ow / 2 - gap)
        edge = max(edge, c + ow / 2 + gap)
    return (best[0] + best[1]) / 2 if best else None


def _wall_span(p, room, side):
    """(lo, hi) along the room's outer `side` wall where an opening can go: 400 mm in from the room's corners and
    300 mm short of a chamfered corner."""
    x0, y0, x1, y1 = p.rect(room)
    a, b = (x0, x1) if side in ("S", "N") else (y0, y1)
    lo, hi = a + 400, b - 400
    for r, c, n in p.chamfers:
        if r == room and side in c:
            if c.replace(side, "") in ("W", "S"):
                lo = max(lo, a + n + 300)
            else:
                hi = min(hi, b - n - 300)
    return lo, hi


def _outer_taken(p, room, side, skip=None):
    """(centre, width) of the room's windows and outside doors on its outer `side` wall (window `skip` left out)."""
    u = 1 if side in ("S", "N") else 2
    out = [(w[u], w[3]) for k, w in enumerate(p.windows) if w[0] == room and k != skip and p._on_side(w, side)]
    return out + [(d[2 + u], d[5]) for d in p.doors if room in (d[1], d[2]) and "OUT" in (d[1], d[2]) and p._on_side((0, d[3], d[4]), side)]


def _door_add(p, room, side=None, width=None, to=None, offset=None):
    """A door in the `side` wall of the room (or in the wall it shares with `to`), opening into the room: to the room
    across that wall, or an outside door when the wall is an outer one. `offset`: its centre along the wall from the
    room's low corner (west or south end); without one it takes the middle of the widest clear stretch."""
    name = p.rooms[room][0]
    w = int(width or 900)
    if w < 700 or w > 1800:
        raise Refuse(f"a {w} mm door is outside 700 to 1800 mm")
    if side is None:
        if to is None:
            raise Ask(f"Which wall of {name} should the door go in? (north, south, east or west)")
        side = _shared_side(p, room, to)
        if side is None:
            raise Refuse(f"{name} and {p.rooms[to][0]} do not share a wall")
    elif to is not None and _shared_side(p, room, to) != side:
        raise Refuse(f"{name} and {p.rooms[to][0]} do not share the {side} wall of {name}")
    x0, y0, x1, y1 = p.rect(room)
    hz = side in ("S", "N")
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    at = None if offset is None else (x0 if hz else y0) + offset
    if side in outer_sides(p, room):
        if to is not None:
            raise Refuse(f"the {side} wall of {name} is an outer wall: the door there goes outside")
        if any(b[0] == room and b[1] == side for b in p.bays):
            raise Refuse(f"{name} has a bay on its {side} wall")
        other, gap = "OUT", 300
        lo, hi = _wall_span(p, room, side)
        taken = _outer_taken(p, room, side)
    else:
        other, gap = to or _neighbour(p, room, side, offset), 200
        if any({d[1], d[2]} == {room, other} for d in p.doors):
            raise Refuse(f"{name} and {p.rooms[other][0]} already have a door between them")
        if any({q[0], q[1]} == {room, other} for q in p.passages):
            raise Refuse(f"{name} and {p.rooms[other][0]} are already open to each other")
        (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = p.inner_box(room), p.inner_box(other)
        lo, hi = (max(ax0, bx0) + 100, min(ax1, bx1) - 100) if hz else (max(ay0, by0) + 100, min(ay1, by1) - 100)  # 100 mm nibs
        taken = [(d[3] if hz else d[4], d[5]) for d in p.doors if (d[4] if hz else d[3]) == line and room in (d[1], d[2])]
    c = _slot(lo, hi, w, taken, at, gap) if hi - lo >= w else None
    if c is None:
        raise Refuse(f"a {w} mm door does not fit {'there' if offset is not None else 'anywhere'} in the {side} wall of {name} "
                     f"({max(hi - lo, 0):.0f} mm of wall, {gap} mm clear of other openings)")
    did = next(i for i in (f"D-{room}-{k}" for k in range(2, 99)) if all(d[0] != i for d in p.doors))
    p.doors.append((did, other, room, int(c) if hz else line, line if hz else int(c), w))
    return (f"{did}: a {w} mm {'double ' if w > 1250 else ''}door in the {side} wall of {name}, "
            + ("to the outside" if other == "OUT" else f"from {p.rooms[other][0]}"))


def op_door(p, room, action, by=None, side=None, width=None, to=None, offset=None):
    if action == "add":
        return _door_add(p, room, side, width, to, offset)
    ds = [k for k, d in enumerate(p.doors) if room in (d[1], d[2]) and (to is None or to in (d[1], d[2]))]
    if not ds:
        raise Refuse(f"{p.rooms[room][0]} has no door")
    if len(ds) > 1:
        own = [k for k in ds if p.doors[k][2] == room and p.doors[k][1] != "OUT"]
        if len(own) == 1:
            ds = own
        else:
            raise Ask(f"Which door of {p.rooms[room][0]}? " + ", ".join(f"{p.doors[k][0]} (to {p.doors[k][1] if p.doors[k][2] == room else p.doors[k][2]})" for k in ds))
    k = ds[0]
    did, a, b, x, y, w = p.doors[k]
    if action == "remove":
        rest = p.doors[:k] + p.doors[k + 1:]
        for r in (a, b):  # an open way does not stand in for a bedroom's or a bath's door
            if r != "OUT" and p.kind(r) in ("bedroom", "bathroom") and not any(r in (d[1], d[2]) for d in rest):
                raise Refuse(f"{did} is the only door of {p.rooms[r][0]}: a bedroom or a bath keeps its door even when it is open to another room")
        if a == "OUT" and not any(d[1] == "OUT" for d in rest):
            raise Refuse(f"{did} is the only entrance door: the house keeps one")
        for r in (a, b):  # a room open to another by a passage is still reached without its door
            if r != "OUT" and not any(r in (d[1], d[2]) for d in rest) and not any(r in (q[0], q[1]) for q in p.passages):
                raise Refuse(f"{did} is the only door of {p.rooms[r][0]}: the room keeps one")
        del p.doors[k]
        return f"{did} ({p.rooms[room][0]}) taken out"
    if action == "widen":
        nw = width if width else w + (by or 100)
        if nw > 1800 or nw < 700:
            raise Refuse(f"a {nw:.0f} mm door is outside 700 to 1800 mm")
        p.doors[k] = (did, a, b, x, y, int(nw))
        return f"{did} ({p.rooms[room][0]}) {w:.0f} -> {nw:.0f} mm"
    step = by or 300
    hz = p.door_horiz(x, y)
    if side is None:
        raise Ask(f"Which way should the {p.rooms[room][0]} door move? (" + ("east or west" if hz else "north or south") + ")")
    if hz and side in ("N", "S") or not hz and side in ("E", "W"):
        raise Refuse(f"{did} is in a {'horizontal' if hz else 'vertical'} wall: it moves " + ("east or west" if hz else "north or south"))
    sgn = 1 if side in ("N", "E") else -1
    p.doors[k] = (did, a, b, x + sgn * step, y, w) if hz else (did, a, b, x, y + sgn * step, w)
    return f"{did} ({p.rooms[room][0]}) moved {step:.0f} mm {side}"


def op_window(p, room, action, side=None, width=None, offset=None):
    """Floor-plan tools: a window added to an outer wall of the room, or the room's window resized, moved along its
    wall or taken out. `offset`: the window's centre along the wall from the room's low corner (west or south end).
    A new window takes the plan's usual sill and head: the build draws every window at the house's sill and head."""
    import statistics
    name = p.rooms[room][0]
    if action == "add":
        sides = outer_sides(p, room)
        if not sides:
            raise Refuse(f"{name} has no outer wall: a window needs one")
        if side is None:  # the outer wall with the fewest windows
            side = min(sides, key=lambda s: sum(1 for w in p.windows if w[0] == room and p._on_side(w, s)))
        if side not in sides:
            raise Refuse(f"the {side} wall of {name} is not an outer wall")
        if any(b[0] == room and b[1] == side for b in p.bays):
            raise Refuse(f"{name} has a bay on its {side} wall")
        k, w = None, int(width or 1200)
        sill = statistics.median_low([v[4] for v in p.windows] or [900])
        head = statistics.median_low([v[5] for v in p.windows] or [2100])
    else:
        ks = [k for k, v in enumerate(p.windows) if v[0] == room and (side is None or p._on_side(v, side))]
        if not ks:
            raise Refuse(f"{name} has no window" + (f" on its {side} wall" if side else ""))
        on = {s for k in ks for s in SIDES_OUT if p._on_side(p.windows[k], s)}
        if len(on) > 1:
            raise Ask(f"Which window of {name}? Name its wall: {', '.join(sorted(on))}")
        k = max(ks, key=lambda i: p.windows[i][3])  # several on one wall: the widest
        side = on.pop()
        w, sill, head = p.windows[k][3:6]
        if action == "remove":
            # said here too: the daylight check refuses only a failure that is new, not one the plan already has
            if (p.kind(room) in ("bedroom", "living", "kitchen") and not p.is_open(p.windows[k])
                    and sum(1 for v in p.glazed() if v[0] == room) == 1):  # a bay does not stand in for it
                raise Refuse(f"that is the only window of {name}: a {p.kind(room)} keeps one")
            del p.windows[k]
            return f"window ({w:.0f} mm) taken out of the {side} wall of {name}"
        if action == "resize":
            if not width:
                raise Ask(f"How wide should the window of {name} be?")
            w = int(width)
        elif offset is None:
            raise Ask(f"Where along the {side} wall should the window of {name} go? (a distance from its {'west' if side in ('S', 'N') else 'south'} end)")
    lo, hi = _wall_span(p, room, side)
    if w < 450 or w > hi - lo:
        raise Refuse(f"a {w} mm window does not fit the {side} wall of {name} (450 to {max(hi - lo, 0):.0f} mm)")
    base = p.rect(room)[0 if side in ("S", "N") else 1]
    at = base + offset if offset is not None else None
    if at is None and k is not None:
        at = p.windows[k][1 if side in ("S", "N") else 2]  # resized about its own centre
    c = _slot(lo, hi, w, _outer_taken(p, room, side, skip=k), at)
    if c is None:
        raise Refuse(f"a {w} mm window does not fit {'there' if at is not None else 'anywhere'} on the {side} wall of {name} (300 mm clear of other openings)")
    x, y = p._side_point(side, int(c))
    if k is None:
        p.windows.append((room, x, y, w, sill, head))
        return f"window {w} mm wide on the {side} wall of {name}, centred {c - base:.0f} mm along it"
    p.windows[k] = (room, x, y, w, sill, head)
    return f"window on the {side} wall of {name} now {w} mm wide, centred {c - base:.0f} mm along it"


ROOM_HEIGHT, SLAB = (2400, 4500), (100, 300)  # mm: clear room height (floor to slab soffit), slab thickness


def op_heights(bundle, p, room_height=None, slab=None):
    """Floor-plan screen: the clear room height and the slab thickness. They hold for every storey: the build has one
    wall height and one slab for the house (coohom_plan.to_build). Refused when the openings would no longer fit under
    the slab or the stair would get steeper than 190 mm risers."""
    import statistics
    from .coohom_plan import SLAB_MM
    H0, S0 = int(p.ceiling), int(bundle.get("slab_mm") or SLAB_MM)
    H, S = int(room_height or H0), int(slab or S0)
    if (H, S) == (H0, S0):
        raise Refuse(f"the room height is already {H0} mm and the slab {S0} mm")
    if not ROOM_HEIGHT[0] <= H <= ROOM_HEIGHT[1]:
        raise Refuse(f"a {H} mm room height is outside {ROOM_HEIGHT[0]} to {ROOM_HEIGHT[1]} mm")
    if not SLAB[0] <= S <= SLAB[1]:
        raise Refuse(f"a {S} mm slab is outside {SLAB[0]} to {SLAB[1]} mm")
    plans = [fl["plan"] for fl in bundle["floors"]]
    heads = [w[5] for q in plans for w in q["windows"]]
    need = (statistics.median(heads) if heads else 2100) + 150  # the build's window head, and a lintel over it
    if any(q.get("passages") or q.get("bays") for q in plans) or any(d[5] >= 1400 for q in plans for d in q["doors"]):
        need = max(need, 2400 + 150)  # open passages, bay glazing and wide doors stand 2400 high
    if H < need and H < H0:
        raise Refuse(f"a {H} mm room height leaves no lintel over this plan's openings: {need:.0f} mm or more")
    st = bundle.get("stair")
    if st and len(plans) > 1 and H + S > H0 + S0:
        rect = st["rect"] if isinstance(st, dict) else st
        kind = (st.get("type") if isinstance(st, dict) else None) or "U"
        if kind == "U":  # cad_house._stair: the flights are fixed by the stair room, the risers take up the height
            x0, y0, x1, y1 = rect
            n = max(1, int(round((y1 - (x1 - x0) / 2 - y0) / 280)))
            riser = (H + S) / (2 * (n + 1))
        else:
            from . import stairs as ST
            try:
                riser = ST.plan(kind, rect, H + S)["riser"]
            except ValueError as e:
                raise Refuse(f"the {kind} stair does not reach {H + S} mm floor to floor: {e}")
        if riser > 190:
            raise Refuse(f"the stair would have {riser:.0f} mm risers at {H + S} mm floor to floor (190 mm at most): its stair room is too short")
    p.ceiling = H
    for q in plans:
        q["ceiling"] = H
    bundle["slab_mm"] = S
    what = [f"{n} {a} -> {b} mm" for n, a, b in (("room height", H0, H), ("slab", S0, S)) if a != b]
    return f"{', '.join(what)} on every storey ({H + S} mm floor to floor)"


def op_use(p, room, use):
    kind, zone, name = USES[use]
    old = p.rooms[room][0]
    if kind in WET and p.kind(room) not in WET:
        raise Refuse(f"{old} has no drainage: a wet use needs a room on a shaft (a designer decision, not an edit)")
    p.rooms[room] = (name,) + (kind, zone) + p.rooms[room][3:]
    p.furniture = [f for f in p.furniture if room_of(p, *centre(f)) != room]
    furnish(p, room)
    return f"{old} is now {name}"


def furnish(p, room):
    """Default pieces for a room's use, against the best walls."""
    kind = p.kind(room)
    bx0, by0, bx1, by1 = p.inner_box(room)
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    if kind == "bedroom":
        blk = "bed queen" if min(bx1 - bx0, by1 - by0) >= 3000 else "bed single"
        w, d = SIZES[blk]
        first = best_wall(p, room, w + (1100 if blk != "bed single" else 0))
        for side in [first] + [s for s in ("W", "E", "S", "N") if s != first]:  # the first wall that keeps every door clear
            q = p.copy()
            q.furniture.append((blk, cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2, 0))
            i = len(q.furniture) - 1
            q.furniture += [("bedside", cx - w / 2 - 550, cy - d / 2, cx - w / 2 - 50, cy - d / 2 + 500, 0),
                            ("bedside", cx + w / 2 + 50, cy - d / 2, cx + w / 2 + 550, cy - d / 2 + 500, 0)] if blk != "bed single" else []
            try:
                _against(q, list(range(i, len(q.furniture))), room, side)
            except Refuse:
                continue
            if _clear_of_doors(q, q.furniture[i:], room):
                p.furniture = q.furniture
                return
        raise Refuse(f"no wall of {p.rooms[room][0]} takes a {nice(blk)} clear of its doors")
    elif kind == "study":
        op_furniture(p, "add", "desk", room, side=(window_side(p, room) or (None,))[0])
    elif kind == "theatre":
        op_furniture(p, "add", "tv unit", room)


def _clear_of_doors(p, pieces_, room):
    """True when no piece is in a door's 600 mm clear zone or under its leaf (the checks' own rules)."""
    zones = []
    for did, a, b, x, y, w in p.doors:
        if room not in (a, b):
            continue
        hz = p.door_horiz(x, y)
        zones.append((x - w / 2, y - 600, x + w / 2, y + 600) if hz else (x - 600, y - w / 2, x + 600, y + w / 2))
        if b != "OUT" and w < 1200:
            bx, by = (p.rect(b)[0] + p.rect(b)[2]) / 2, (p.rect(b)[1] + p.rect(b)[3]) / 2
            zones.append(((x - w / 2, y, x + w / 2, y + w) if by > y else (x - w / 2, y - w, x + w / 2, y)) if hz else
                         ((x, y - w / 2, x + w, y + w / 2) if bx > x else (x - w, y - w / 2, x, y + w / 2)))
    return not any(f[1] < z[2] and z[0] < f[3] and f[2] < z[3] and z[1] < f[4] for f in pieces_ for z in zones)


def _shared_seg(p, a, b):
    """The wall two neighbouring rooms share, as (x0, y0, x1, y1), and its length; Refuse when they share none or too little."""
    ax0, ay0, ax1, ay1 = p.rect(a)
    bx0, by0, bx1, by1 = p.rect(b)
    if ax1 == bx0 or bx1 == ax0:
        c = ax1 if ax1 == bx0 else ax0
        lo, hi = max(ay0, by0), min(ay1, by1)
        seg = (c, lo, c, hi)
    elif ay1 == by0 or by1 == ay0:
        c = ay1 if ay1 == by0 else ay0
        lo, hi = max(ax0, bx0), min(ax1, bx1)
        seg = (lo, c, hi, c)
    else:
        raise Refuse(f"{p.rooms[a][0]} and {p.rooms[b][0]} do not share a wall")
    if hi - lo < 900:
        raise Refuse(f"{p.rooms[a][0]} and {p.rooms[b][0]} share only {hi - lo:.0f} mm of wall")
    return seg, hi - lo


def op_open(p, a, b):
    """Two neighbouring rooms opened into one L-, T- or plain-shaped space: the wall between them comes out."""
    ax0, ay0, ax1, ay1 = p.rect(a)
    bx0, by0, bx1, by1 = p.rect(b)
    seg, L = _shared_seg(p, a, b)
    lo, hi = 0, L
    if {p.kind(a), p.kind(b)} & {"bathroom"} or "private" in {p.rooms[a][2], p.rooms[b][2]} and p.rooms[a][2] != p.rooms[b][2]:
        raise Refuse("a bath, or a private room with a public one, keeps its wall and door")
    p.doors = [d for d in p.doors if {d[1], d[2]} != {a, b}]
    p.passages = [q for q in p.passages if {q[0], q[1]} != {a, b}] + [(a, b, *seg)]
    p.screens = [q for q in p.screens if {q[0], q[1]} != {a, b}]  # opened: no partition
    shape = "L-shaped" if (ax0, ax1) != (bx0, bx1) and (ay0, ay1) != (by0, by1) else "one"
    return f"{p.rooms[a][0]} and {p.rooms[b][0]} opened into {'an L-shaped' if shape == 'L-shaped' else 'one'} space ({hi - lo:.0f} mm opening)"


def op_partition(p, a, b, spec):
    """AI7-M3: the wall between two rooms replaced by a glass, glazed-timber or slatted partition (partitions.py), or
    (spec None) the partition taken out of their passage. Privacy is left to the plan checks: a closed glazed
    partition keeps the bedroom wing private, a slatted screen or an open walkway does not."""
    from . import partitions as PT
    names = f"{p.rooms[a][0]} and {p.rooms[b][0]}"
    if spec is None:
        if not p.screen(a, b):
            raise Refuse(f"no partition between {names}")
        p.screens = [q for q in p.screens if {q[0], q[1]} != {a, b}]
        return f"partition between {names} taken out (the opening stays open)"
    try:
        spec = PT.validate(spec)
    except ValueError as e:
        raise Refuse(str(e))
    if "bathroom" in {p.kind(a), p.kind(b)}:
        raise Refuse("a bath keeps its wall and door")
    have = next((q for q in p.passages if {q[0], q[1]} == {a, b}), None)
    if have:
        L = abs(have[4] - have[2]) + abs(have[5] - have[3])
    else:
        seg, L = _shared_seg(p, a, b)
        p.doors = [d for d in p.doors if {d[1], d[2]} != {a, b}]
        p.passages.append((a, b, *seg))
    try:
        PT.screen(spec, L - INT, INT, 2385)  # sizes the bays and the door (refuses a door that will not fit)
    except ValueError as e:
        raise Refuse(str(e))
    p.screens = [q for q in p.screens if {q[0], q[1]} != {a, b}] + [(a, b, spec)]
    from .furniture.finishes import FINISHES
    what = {"glass": "framed glass", "timber": "glazed timber", "slats": "slatted timber"}[spec["type"]]
    what += f" ({FINISHES[spec['frame']]['name'][3:].lower()}" + (f", {FINISHES[spec['glass']]['name'][3:].lower()}" if spec["type"] != "slats" else "") + ")"
    door = {"hinged": " with a hinged door", "sliding": " with a sliding door", "open": " with an open walkway"}.get(spec["door"], "")
    return f"{what} partition{door} between {names} ({L:.0f} mm{', in the existing opening' if have else ''})"


def op_roof(bundle, kind, pitch=None, p=None):
    """Roadmap: a sloped roof (gable or hip, clay tiles) over the top storey instead of the flat terrace, or back to flat.
    The pitch is checked against tile practice; one outside 22-45 deg is refused with the reason."""
    from . import roofs as RF
    if kind == "flat":
        bundle.pop("roof", None)
        return "the roof is a flat terrace with a parapet again"
    pitch = pitch or (18 if kind == "barrel" else 25)  # barrel: the rise as a % of the span
    unit = "%" if kind == "barrel" else " deg"
    rect = (0, 0, p.W, p.D) if p else (0, 0, 10000, 10000)
    rf = RF.plan(kind, rect, pitch)
    bad = [c["statement"] for c in rf["checks"] if not c["pass"]]
    if bad:
        raise Refuse(f"a {pitch}{unit} {kind} roof fails: {'; '.join(bad)}")
    bundle["roof"] = {"type": kind, "pitch": pitch, "overhang": rf["overhang"]}
    what = "crown" if kind == "barrel" else "ridge"
    return f"the roof is now a {kind} roof at {pitch}{unit} ({what} {rf['rise']} mm above the eaves, {rf['overhang']} mm eaves)"


def op_site(bundle, plot_mm, p=None):
    """Roadmap: the plot round the house: boundary wall and gates, drive, path and entry steps (site.py). A plot that
    does not hold the house with its setbacks is refused with the size it needs."""
    from . import programme as PG
    from . import site as SI
    if not plot_mm:
        bundle.pop("site", None)
        return "the site is no longer drawn"
    if p:
        out = 2 * (230 / 2 + 18)  # the plan's lines are wall centres: the outer faces and render stand out of them
        fr, rr, sd, _ = PG.margins(plot_mm[0], plot_mm[1])
        need = (p.W + out + 2 * sd, p.D + out + fr + rr)
        if plot_mm[0] < need[0] - 1 or plot_mm[1] < need[1] - 1:
            raise Refuse(f"a {plot_mm[0] / 1000:.1f} x {plot_mm[1] / 1000:.1f} m plot cannot hold this {p.W / 1000:.1f} x {p.D / 1000:.1f} m "
                         f"house with its setbacks: it needs at least {need[0] / 1000:.1f} x {need[1] / 1000:.1f} m")
    bundle["site"] = {"plot_mm": [round(v) for v in plot_mm]}
    return f"the site is a {plot_mm[0] / 1000:.1f} x {plot_mm[1] / 1000:.1f} m plot with a boundary wall, gates, drive, path and entry steps"


def op_stair(bundle, kind, p=None):
    """AI7-M6: the stair's type (U dogleg, straight, L with a quarter landing) in its stair room. A straight or L stair
    is sized to the room first (stairs.plan); one that does not fit is refused with the room it would need."""
    from . import stairs as ST
    st = bundle.get("stair")
    if not st:
        raise Refuse("this plan has no stair (draft a plan with more than one floor)")
    if (st.get("type") or "U") == kind:
        raise Refuse(f"the stair is already {'a U dogleg' if kind == 'U' else 'straight' if kind == 'straight' else 'spiral' if kind == 'spiral' else 'L-shaped'}")
    if kind != "U":
        rise = ((p.ceiling if p else 3000) or 3000) + 150
        try:
            lay = ST.plan(kind, st["rect"], rise)
        except ValueError as e:
            raise Refuse(str(e))
        bad = [c["id"] for c in ST.checks(lay["riser"], lay["going"], lay["width"], ST.headroom(lay, rise - 150)) if not c["pass"]]
        if bad:
            raise Refuse(f"a {kind} stair here fails {', '.join(bad)}")
    bundle["stair"] = dict(st, type=kind)
    what = {"U": "a U dogleg", "straight": "a straight flight", "L": "an L stair with a quarter landing",
            "spiral": "a spiral stair round a centre column"}[kind]
    return f"the stair is now {what}" + (f" ({lay['risers']} risers of {lay['riser']:.0f} mm, goings {lay['going']:.0f} mm)" if kind != "U" else "")


def _outer_span(p, room, side, want):
    x0, y0, x1, y1 = p.rect(room)
    lo, hi = (x0, x1) if side in ("S", "N") else (y0, y1)
    L = min(want, hi - lo - 600)
    m = (lo + hi) / 2
    return int(m - L / 2), int(m + L / 2)


def op_balcony(p, room, side=None, depth=None, length=None):
    sides = outer_sides(p, room)
    if not sides:
        raise Refuse(f"{p.rooms[room][0]} has no outer wall: a balcony needs one")
    side = side or (window_side(p, room) or (sides[0],))[0]
    if side not in sides:
        raise Refuse(f"the {side} wall of {p.rooms[room][0]} is not an outer wall")
    if any(b[0] == room and b[1] == side for b in p.bays + p.balconies):
        raise Refuse(f"{p.rooms[room][0]} already has a bay or balcony on its {side} wall")
    a, b = _outer_span(p, room, side, length or 3600)
    depth = depth or 1500
    p.balconies.append((room, side, a, b, int(depth)))
    # a glazed door onto it: the window on that wall becomes a French door, or one is added
    dw = int(min(2400, b - a - 600))
    x, y = p._side_point(side, (a + b) / 2)
    keep = [w for w in p.windows if not (w[0] == room and p._on_side(w, side))]
    old = [w for w in p.windows if w[0] == room and p._on_side(w, side)]
    p.windows = keep + [(room, int(x), int(y), max([dw] + [min(w[3], b - a - 600) for w in old]), 0, 2400)]
    _fit_openings(p, {room})
    return f"balcony {b - a:.0f} x {depth:.0f} mm on the {side} wall of {p.rooms[room][0]}, with a glazed door"


def op_bay(p, room, side=None, depth=None, shape="angled", length=None):
    sides = outer_sides(p, room)
    if not sides:
        raise Refuse(f"{p.rooms[room][0]} has no outer wall: a bay needs one")
    side = side or (window_side(p, room) or (sides[0],))[0]
    if side not in sides:
        raise Refuse(f"the {side} wall of {p.rooms[room][0]} is not an outer wall")
    if any(b[0] == room and b[1] == side for b in p.bays + p.balconies):
        raise Refuse(f"{p.rooms[room][0]} already has a bay or balcony on its {side} wall")
    a, b = _outer_span(p, room, side, length or 2700)
    depth = int(depth or (900 if shape == "curved" else 750))
    p.bays.append((room, side, a, b, depth, shape))
    p.windows = [w for w in p.windows if not (w[0] == room and p._on_side(w, side) and a - 200 <= (w[1] if side in ("S", "N") else w[2]) <= b + 200)]
    return f"{shape} bay {b - a:.0f} mm wide, {depth} mm out, on the {side} wall of {p.rooms[room][0]}"


def op_chamfer(p, room, corner=None, size=None):
    """An outer corner of the room cut at 45 degrees (a chamfered corner: an angled wall across it)."""
    x0, y0, x1, y1 = p.rect(room)
    own = [c for c, (cx, cy) in (("SW", (0, 0)), ("SE", (p.W, 0)), ("NW", (0, p.D)), ("NE", (p.W, p.D))) if (cx, cy) in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
    if not own:
        raise Refuse(f"{p.rooms[room][0]} has no outer corner of the building")
    if corner is None:
        if len(own) > 1:
            raise Ask(f"Which corner of {p.rooms[room][0]}? " + ", ".join(own))
        corner = own[0]
    if corner not in own:
        raise Refuse(f"the {corner} corner is not an outer corner of {p.rooms[room][0]} (it has: {', '.join(own)})")
    n = int(size or 900)
    if n < 450 or n > min(x1 - x0, y1 - y0) / 2:
        raise Refuse(f"a {n} mm cut does not suit a {x1 - x0:.0f} x {y1 - y0:.0f} room (450 mm to half its width)")
    (cx, cy), a, b = Plan.chamfer_points(p, (room, corner, n))
    zone = (min(cx, a[0]) - 300, min(cy, b[1]) - 300, max(cx, a[0]) + 300, max(cy, b[1]) + 300)
    if [d for d in p.doors if room in (d[1], d[2]) and zone[0] < d[3] < zone[2] and zone[1] < d[4] < zone[3]]:
        raise Refuse(f"a door is in the {corner} corner of {p.rooms[room][0]}: move it first")
    # windows on the two cut walls stop 300 mm short of the cut (a window narrower than 600 mm then is refused)
    for k, (r, x, y, w, sl, hd) in enumerate(list(p.windows)):
        if r != room:
            continue
        hz = y == cy and y in (0, p.D)
        vt = x == cx and x in (0, p.W)
        if not (hz or vt):
            continue
        lo, hi = ((x if hz else y) - w / 2, (x if hz else y) + w / 2)
        cut = (a[0] if hz else b[1])
        start = cut + 300 if (cut > (cx if hz else cy)) else cut - 300
        if cut > (cx if hz else cy):
            lo = max(lo, start)
        else:
            hi = min(hi, start)
        if hi - lo < 600:
            raise Refuse(f"a window fills the {corner} corner of {p.rooms[room][0]}: move it first")
        mid = (lo + hi) / 2
        p.windows[k] = (r, mid if hz else x, y if hz else mid, int(hi - lo), sl, hd)
    hit = [f[0] for f in p.furniture if f[1] < zone[2] - 300 and zone[0] + 300 < f[3] and f[2] < zone[3] - 300 and zone[1] + 300 < f[4]
           and abs((f[1] + f[3]) / 2 - cx) + abs((f[2] + f[4]) / 2 - cy) < n + 300]
    if hit:
        raise Refuse(f"{', '.join(nice(h) for h in hit)} stands in that corner: move it first")
    p.chamfers.append((room, corner, n))
    p.columns = [c for c in p.columns if c != (cx, cy)]
    return f"{corner} corner of {p.rooms[room][0]} chamfered {n} mm (an angled wall across it)"


FACING = {"S": 0, "E": 90, "N": 180, "W": 270}


def op_face(bundle, to):
    turn = (FACING[to] - FACING[bundle.get("facing", "S")]) % 360
    if turn == 0:
        raise Refuse(f"the prime facade already faces {to}")
    for fl in bundle["floors"]:
        fl["plan"] = Plan.from_dict(fl["plan"]).transformed(turn).to_dict()
    if bundle.get("stair"):
        raise Refuse("a plan with a stair is turned when it is drafted (choose its facing option), not afterwards")
    bundle["facing"] = to
    return f"plan turned {turn} degrees: the prime facade (living, dining, master bedroom) now faces {to}"


# ---- the rule parser ------------------------------------------------------------------------------------------------
def _side_in(text):
    low = _norm(text)
    for w, s in SIDE_WORDS.items():
        if f" {w} " in low or f" {w}wards " in low:
            return s
    return None


def _shared_side(p, a, b):
    ax0, ay0, ax1, ay1 = p.rect(a)
    bx0, by0, bx1, by1 = p.rect(b)
    if ax1 == bx0 and ay0 < by1 and by0 < ay1:
        return "E"
    if bx1 == ax0 and ay0 < by1 and by0 < ay1:
        return "W"
    if ay1 == by0 and ax0 < bx1 and bx0 < ax1:
        return "N"
    if by1 == ay0 and ax0 < bx1 and bx0 < ax1:
        return "S"
    return None


def parse(p, clause, selected=None):
    """One clause -> (op dict) or raises Ask / Refuse; None when the rules do not read it (the local model may)."""
    low = _norm(clause)
    named = rooms_named(p, clause)
    pw = _piece_word(clause)
    rest = low
    for ph, _ in named:  # a number in a room's name ("bedroom 2") is not a length
        rest = rest.replace(" " + ph + " ", " ")
    n = mm(rest)
    side = _side_in(clause)

    def room_from(i=0, required=True):
        if len(named) > i:
            return one_room(p, *named[i])
        if selected and selected in p.rooms:
            return selected
        if required:
            raise Ask("Which room?")
        return None

    # facing / entrance direction
    m = re.search(r"\b(face|facing|faces|turn the plan|entrance)\b.*\b(north|south|east|west)\b", low)
    if m and not pw and not named and re.search(r"\b(plan|facade|house|flat|apartment|main entrance|entrance direction)\b", low):
        to = SIDE_WORDS[m.group(2)]
        if "entrance" in low:  # the entrance is on the side opposite the prime facade in this layout
            to = OPPOSITE[to]
        return {"op": "face", "to": to}
    if re.search(r"\b(balcony|balconies|sit out|sit-out|deck)\b", low):
        d = mm(re.search(r"(\d+(?:\.\d+)?\s*(?:mm|cm|m|ft|feet)?)\s*(deep|depth)", low).group(1)) if re.search(r"\d+(?:\.\d+)?\s*(?:mm|cm|m|ft|feet)?\s*(deep|depth)", low) else None
        return {"op": "balcony", "room": room_from(), "side": side, "depth": d}
    if re.search(r"\bbay\b|\bcurved (wall|facade|window)\b|\bbow window\b", low):
        return {"op": "bay", "room": room_from(), "side": side, "depth": n, "shape": "curved" if re.search(r"curv|bow|round", low) else "angled"}
    if re.search(r"\b(chamfer|chamfered|cut the corner|angled corner|corner cut)\b", low):
        m2 = re.search(r"\b(north|south)[ -]?(east|west)\b|\b(ne|nw|se|sw)\b", low)
        corner = None
        if m2:
            corner = (SIDE_WORDS[m2.group(1)] + SIDE_WORDS[m2.group(2)]) if m2.group(1) else m2.group(3).upper()
        return {"op": "chamfer", "room": room_from(), "corner": corner, "size": n}
    m_rf = re.search(r"\b(gable|hip|hipped|shed|lean to|mono pitch|mono pitched|single slope|sloped|sloping|pitched|flat|curved|barrel|vaulted|arched)\s+(?:vault\s+)?roof\b", low) or \
        re.search(r"\b(barrel)\s+vault\b", low)
    if m_rf:  # roadmap: sloped and curved roofs
        w_ = m_rf.group(1)
        kind = "gable" if w_ in ("gable", "sloped", "sloping", "pitched") else "hip" if w_ in ("hip", "hipped") else \
            "shed" if w_ in ("shed", "lean to", "mono pitch", "mono pitched", "single slope") else \
            "barrel" if w_ in ("curved", "barrel", "vaulted", "arched") else "flat"
        if kind == "barrel" and re.search(r"\d+\s*(?:deg|degree|degrees)\b", low):
            raise Refuse("a barrel roof is set by its rise as a % of the span (12.5-20%), not by degrees")
        m_p = re.search(r"(\d+)\s*(?:deg|degree|degrees|°)", low) if kind != "barrel" else re.search(r"(\d+)\s*(?:%|percent|per cent)", clause.lower())  # "%" is gone from low
        return {"op": "roof", "type": kind, "pitch": int(m_p.group(1)) if m_p else None}
    m_pl = re.search(r"\b(?:plot|site)\b(?: is| of| size)? (\d+(?: \d+)?) (?:x|by) (\d+(?: \d+)?) (ft|feet|foot|m|metre|metres|meter|meters)\b", low)
    if m_pl:  # roadmap: the site round a house ("the plot is 30 x 60 ft")
        a, b = (float(v.replace(" ", ".")) for v in m_pl.groups()[:2])
        k = 304.8 if m_pl.group(3).startswith(("ft", "fe", "fo")) else 1000
        return {"op": "site", "plot_mm": [round(a * k), round(b * k)]}
    m_st = re.search(r"\b(stair|stairs|staircase)\b", low)
    if m_st and re.search(r"\b(straight|l shaped|l shape|l type|quarter landing|u shaped|u shape|dogleg|dog leg|dog legged|spiral|helical)\b", low):  # AI7-M6
        kind = "spiral" if re.search(r"\b(spiral|helical)\b", low) else "straight" if "straight" in low else \
            "L" if re.search(r"\b(l shaped|l shape|l type|quarter landing)\b", low) else "U"
        return {"op": "stair", "type": kind}
    if re.search(r"\b(partition|partitions|glass wall|glazed wall|screen|glazing|slats|slatted)\b", low):  # AI7-M3
        if len(named) < 2:
            raise Ask("Between which two rooms should the partition go?")
        a, b = two_rooms(p, named)
        if re.search(r"\b(remove|delete|take out|take away|no)\b", low):
            return {"op": "partition", "a": a, "b": b, "spec": None}
        kind = ("slats" if re.search(r"\b(slat|slats|slatted|batten|battens|louvre|louver|fins)\b", low) else
                "timber" if re.search(r"\b(timber|wooden|wood|oak|teak|walnut)\b", low)
                and not re.search(r"\b(black|metal|steel|aluminium|aluminum)\b", low) else "glass")
        door = ("sliding" if re.search(r"\b(sliding|slide|slider)\b", low) else
                "open" if re.search(r"\b(walkway|way through|gap|open bay|opening)\b", low) else
                "hinged" if re.search(r"\b(door|hinged|swing)\b", low) else None)
        spec = {"type": kind, "door": door}
        if re.search(r"\b(fluted|reeded|ribbed)\b", low):
            spec["glass"] = "fluted_glass"
        elif re.search(r"\b(frosted|obscure|privacy|sandblasted|etched)\b", low):
            spec["glass"] = "frosted_glass"
        frame = next((f for w, f in (("walnut", "walnut"), ("teak", "teak"), ("oak", "oak"), ("brass", "brass"), ("bronze", "brass"),
                                     ("aluminium", "aluminium"), ("aluminum", "aluminium"), ("black", "black_metal"))
                      if re.search(r"\b" + w + r"\b", low)), None)
        if frame:
            spec["frame"] = frame
        return {"op": "partition", "a": a, "b": b, "spec": spec}
    if re.search(r"\b(open|merge|combine|join)\b", low) and len(named) >= 2 and not pw:
        a, b = two_rooms(p, named)
        return {"op": "open", "a": a, "b": b}
    if re.search(r"\b(l shaped|t shaped|l shape|t shape)\b", low) and len(named) >= 2:
        return {"op": "open", "a": one_room(p, *named[0]), "b": one_room(p, *named[1])}
    m = re.search(r"\b(make|turn|convert|change|use)\b.*\b(into|to|as|a|an)\s+(?:a |an )?(guest bedroom|kids room|bedroom|study|office|library|store|pooja|home theatre|theatre|gym|walk in wardrobe|walk-in wardrobe|dressing|utility)\s*$", low.strip() + " ")
    if m and not pw:
        use = m.group(3).replace("walk in", "walk-in")
        subj = low[:m.start(2)]  # the room being changed is named before "into / to / as"
        sn = rooms_named(p, subj)
        if not sn:
            word = re.sub(r"^.*\b(make|turn|convert|change|use)\b\s+(the\s+)?", "", subj).strip()
            if selected in p.rooms and not word:
                return {"op": "use", "room": selected, "use": use}
            raise Refuse(f"no {word or 'such room'} in this plan")
        return {"op": "use", "room": one_room(p, *sn[0]), "use": use}
    # doors
    if re.search(r"\b(door|entrance|entry|doorway)\b", low) and not pw:
        room = room_from()
        if re.search(r"\b(widen|wider|width)\b", low):
            m2 = re.search(r"\bto\s+(\d+(?:\.\d+)?\s*(?:mm|cm|m)?)", low)
            return {"op": "door", "room": room, "action": "widen", "width": mm(m2.group(1)) if m2 else None, "by": None if m2 else n}
        if re.search(r"\b(move|shift|relocate|slide)\b", low):
            return {"op": "door", "room": room, "action": "move", "by": n, "side": side}
    # walls: "wall between X and Y", "make X bigger / smaller / wider", "increase the bedroom width"
    m = re.search(r"\bwall between\b", low)
    if m and len(named) >= 2:
        a, b = one_room(p, *named[0]), one_room(p, *named[1])
        s = _shared_side(p, a, b)
        if not s:
            raise Refuse(f"{p.rooms[a][0]} and {p.rooms[b][0]} do not share a wall")
        if side is None:
            if re.search(r"\b(into|towards|toward)\b", low):
                side = s  # into b: a grows
            else:
                raise Ask(f"Which way should the wall between {p.rooms[a][0]} and {p.rooms[b][0]} move?")
        by = n or 300
        if side == s:
            return {"op": "wall", "room": a, "side": s, "by": by}
        if side == OPPOSITE[s]:
            return {"op": "wall", "room": a, "side": s, "by": -by}
        raise Refuse(f"that wall runs {'east-west' if s in ('N', 'S') else 'north-south'}: it moves " + ("north or south" if s in ("N", "S") else "east or west"))
    grow = re.search(r"\b(bigger|larger|wider|deeper|longer|enlarge|extend|expand|increase|grow|more space|more room)\b", low)
    shrink = re.search(r"\b(smaller|narrower|shallower|shorter|reduce|shrink|decrease|less space|tighter)\b", low)
    if (grow or shrink) and not pw:
        room = room_from()
        x0, y0, x1, y1 = p.rect(room)
        axis = "x" if re.search(r"\bwid", low) and (x1 - x0) <= (y1 - y0) else "y" if re.search(r"\bwid", low) else None
        if re.search(r"\b(deep|depth|long|length)\b", low):
            axis = "y" if (x1 - x0) <= (y1 - y0) else "x"
        m2 = re.search(r"\bto\s+(\d+(?:\.\d+)?\s*(?:mm|cm|m|ft|feet)?)", low)
        by = n or (600 if grow else 300)
        if m2 and axis:
            cur = (x1 - x0) if axis == "x" else (y1 - y0)
            by = abs(mm(m2.group(1)) - cur)
        sides = [s for s in ((("E", "W") if axis == "x" else ("N", "S")) if axis else ("N", "S", "E", "W"))
                 if s not in outer_sides(p, room)]
        if side and side in sides:
            sides = [side]
        return {"op": "wall", "room": room, "side": sides, "by": by if grow else -by}
    if pw:
        word = pw[0]
        room = one_room(p, *named[0]) if named else (selected if selected in p.rooms else None)
        if re.search(r"\b(remove|delete|take out|get rid)\b", low):
            return {"op": "furniture", "action": "remove", "word": word, "room": room}
        if re.search(r"\b(add|put|place a|place an|new)\b", low) and not pieces(p, word, room):
            return {"op": "furniture", "action": "add", "word": word, "room": room, "side": side}
        if re.search(r"\b(rotate|turn|spin)\b", low):
            m2 = re.search(r"(\d+)\s*(?:deg|degrees|°)?", low)
            return {"op": "furniture", "action": "rotate", "word": word, "room": room, "turn": int(m2.group(1)) if m2 else 90}
        if re.search(r"\baway from\b.*\b(door|entrance|entry)\b", low):
            return {"op": "furniture", "action": "away", "word": word, "room": room, "by": n}
        if re.search(r"\b(distance|space|gap)\b.*\bbetween\b", low) and len(pw) >= 2:
            return {"op": "furniture", "action": "apart", "word": pw[1], "other": pw[0], "room": room, "by": n}
        if re.search(r"\b(opposite|facing|across from)\b", low) and len(pw) >= 2:
            return {"op": "furniture", "action": "opposite_of", "word": word, "other": pw[1], "room": room}
        if re.search(r"\bwindow\b", low):
            return {"op": "furniture", "action": "move", "word": word, "room": room, "target": "window"}
        if re.search(r"\bopposite\b", low):
            return {"op": "furniture", "action": "move", "word": word, "room": room, "target": "opposite"}
        if re.search(r"\b(centre|center|middle)\b", low):
            return {"op": "furniture", "action": "move", "word": word, "room": room, "target": "centre"}
        if side:
            return {"op": "furniture", "action": "move", "word": word, "room": room, "target": side, "by": n}
        if re.search(r"\b(move|shift|put|place|reposition)\b", low):
            raise Ask(f"Where should the {word} go? (a wall: north / south / east / west, the window wall, the opposite wall, or a distance)")
    return None


UNSUPPORTED = [(r"\bkitchen\b.*\b(l shaped|l shape|u shaped|parallel|galley|island)\b",
                "kitchen counters are drawn by the engine from the kitchen's walls: change the kitchen's size, or its design (counter layout) in Design"),
               (r"^(?!.*\b(straight|l shaped|l shape|l type|quarter landing|u shaped|u shape|dogleg|dog leg|dog legged)\b).*\b(stair|staircase|lift|elevator)\b", "the stair and lift are placed when a multi-floor plan is drafted (the stair's type can change: straight, L-shaped or U dogleg); choose another option to move them"),
               (r"\bmove the (kitchen|living|dining|bedroom|study|bathroom)\b.*\b(beside|next to|near)\b",
                "moving a whole room is a new arrangement: compare the drafted options, or swap uses with 'make the X a Y'"),
               (r"\bmore private\b", "privacy is already a check (bedrooms off a private corridor behind a door); say which change you want")]


def split(text):
    return [c.strip() for c in re.split(r"[;\n]|\.\s|\bthen\b|,\s*and\s+|\band then\b|\balso\b", text or "") if c and c.strip(" .")]


# ---- running an operation and checking it ---------------------------------------------------------------------------
def _apply(p, op, bundle, floor=0):
    k = op["op"]
    if k == "wall":
        sides = op["side"] if isinstance(op["side"], list) else [op["side"]]
        if not sides:
            raise Refuse(f"{p.rooms[op['room']][0]} has no inner wall in that direction (outer walls are the footprint's edge)")
        if len(sides) == 1:
            return p, op_wall(p, op["room"], sides[0], op["by"])
        best, why = None, []
        base = set(Plan.failing(p.checks(bundle["floors"][0]["entry"])))
        for s in sides:  # the wall whose move keeps every check passing and takes space from the roomiest neighbour
            q = p.copy()
            try:
                msg = op_wall(q, op["room"], s, op["by"])
            except Refuse as e:
                why.append(str(e))
                continue
            clash = _stacking_clash(bundle, floor, p, q)
            if clash:  # this side carries (or stands on) another floor: try the next side
                why.append(f"{s} wall: {clash}")
                continue
            bad = set(Plan.failing(q.checks(bundle["floors"][0]["entry"]))) - base
            slack = -sum(q.area(r) for r in q.rooms if r != op["room"] and _shared_side(q, op["room"], r) == s)
            score = (len(bad), slack)
            if best is None or score < best[0]:
                best = (score, q, msg, bad)
        if best is None:
            raise Refuse("; ".join(why))
        if best[3]:
            raise Refuse(f"every wall of {p.rooms[op['room']][0]} breaks a check when moved: " + "; ".join(sorted(best[3])))
        return best[1], best[2]
    if k == "furniture":
        return p, op_furniture(p, op["action"], op["word"], op.get("room"), op.get("side"), op.get("by"), op.get("turn"),
                               op.get("target"), op.get("other"))
    if k == "door":
        return p, op_door(p, op["room"], op["action"], op.get("by"), op.get("side"), op.get("width"), op.get("to"), op.get("offset"))
    if k == "window":
        return p, op_window(p, op["room"], op["action"], op.get("side"), op.get("width"), op.get("offset"))
    if k == "heights":
        return p, op_heights(bundle, p, op.get("room_height"), op.get("slab"))
    if k == "use":
        return p, op_use(p, op["room"], op["use"])
    if k == "open":
        return p, op_open(p, op["a"], op["b"])
    if k == "partition":
        return p, op_partition(p, op["a"], op["b"], op.get("spec"))
    if k == "stair":
        return p, op_stair(bundle, op["type"], p)
    if k == "roof":
        return p, op_roof(bundle, op["type"], op.get("pitch"), p)
    if k == "site":
        return p, op_site(bundle, op.get("plot_mm"), p)
    if k == "balcony":
        return p, op_balcony(p, op["room"], op.get("side"), op.get("depth"), op.get("length"))
    if k == "bay":
        return p, op_bay(p, op["room"], op.get("side"), op.get("depth"), op.get("shape", "angled"), op.get("length"))
    if k == "chamfer":
        return p, op_chamfer(p, op["room"], op.get("corner"), op.get("size"))
    if k in PF.OPS:
        return PF.apply(p, op, bundle, floor)
    raise Refuse(f"unknown operation {k}")


# the operations the floor-plan screen sends (extension/architect_ai/floorplan.rb): the engine takes no other as data
SCREEN_OPS = frozenset({"heights", "door", "window", "bay", "open", "balcony", "wall", "chamfer", "stair", "partition"}) | PF.OPS


def _given(p, op):
    """A structured operation (the floor-plan screen's tools, or a repeated one) checked before it runs: its rooms are
    on this floor; two rooms may be given as a room and the wall between them (`room` + `side`, or `room` + `to`)."""
    op = dict(op)
    for key in ("room", "a", "b", "to"):
        if op.get(key) is not None and not isinstance(op[key], str):
            raise Refuse(f"{key}: a room's id, not {op[key]!r}")
    for key in ("width", "offset", "by", "depth", "length", "size", "room_height", "slab", "sill", "height", "at", "grid"):
        v = op.get(key)
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)):
            raise Refuse(f"{key}: a number of millimetres, not {v!r}")
    for key in ("room", "a", "b", "to"):
        if op.get(key) is not None and op[key] not in p.rooms:
            raise Refuse(f"no room {op[key]} on this floor")
    if op.get("op") in ("open", "partition") and "a" not in op:
        if op.get("room") is None:
            raise Ask("Which room?")
        if op.get("to") is None and op.get("side") is None:
            raise Ask(f"Which wall of {p.rooms[op['room']][0]}? (north, south, east or west)")
        op["a"], op["b"] = op["room"], op.get("to") or _neighbour(p, op["room"], op["side"], op.get("offset"))
    return op


def _failing(p, entry):
    res = p.checks(entry)  # an edit is refused for a rule it breaks, not for an advisory miss (rect_plan.ADVISORY)
    hard = set(Plan.failing(res))
    return {n: d for n, ok, d in res if n in hard}


def edit(bundle, text, ai=False, selected=None, history=(), model=None, floor=0, ops_in=None):
    """Apply the instruction to a copy of the bundle. Each clause is one operation, checked on its own: it is kept
    only if no check that passed before now fails. Returns {bundle, applied, refused, questions, changed, ops}.
    `ops_in`: operations given as data (the floor-plan screen's tools) instead of words: the same checks apply."""
    b = json.loads(json.dumps(bundle))
    fl = b["floors"][floor]
    p = Plan.from_dict(fl["plan"])
    entry = fl["entry"]
    applied, refused, questions, ops, changed = [], [], [], [], set()
    clauses = [dict(o) for o in ops_in] if ops_in else split(text)
    text = text or ("; ".join(json.dumps(o) for o in ops_in) if ops_in else text)
    same = re.match(r"^\s*(the )?same (in|for|to) (the )?(.+)$", (text or "").strip(), re.I)
    if same and history:  # "the same in the other bedroom": the last turn's operations, on the room named now
        last = next((h for h in reversed(history) if h.get("ops")), None)
        named = rooms_named(p, same.group(4))
        if last and named:
            try:
                tgt = one_room(p, *named[0])
                clauses = []
                for o in last["ops"]:
                    o = dict(o)
                    for key in ("room", "a"):
                        if key in o:
                            o[key] = tgt
                    clauses.append(o)
            except Ask as e:
                return {"bundle": bundle, "applied": [], "refused": [], "questions": [str(e)], "changed": [], "ops": []}
    for c in clauses:
        label = c if isinstance(c, str) else json.dumps(c)
        try:
            if isinstance(c, dict):
                op = _given(p, c)
            else:
                hint = next((why for pat, why in UNSUPPORTED if re.search(pat, _norm(c))), None)
                if hint:
                    raise Refuse(hint)
                op = parse(p, c, selected)
                if op is None and ai:
                    op = ai_op(p, c, selected, model)
                if op is None:
                    raise Refuse("not understood: name a room or a piece and what should change (or let the local AI read it)")
            if op["op"] == "face":
                before = _failing(p, entry)
                fl["plan"] = p.to_dict()
                msg = op_face(b, op["to"])
                p = Plan.from_dict(b["floors"][floor]["plan"])
                new = set(_failing(p, entry)) - set(before)
                if new:
                    raise Refuse(f"turned, {'; '.join(sorted(new))} would fail")
                applied.append({"text": label, "done": msg})
                ops.append(op)
                changed |= set(p.rooms)
                continue
            before = _failing(p, entry)
            q = p.copy()
            nb = json.loads(json.dumps(b))  # heights, stair, roof and site write to the bundle: a refused one leaves no trace
            q, msg = _apply(q, op, nb, floor)
            PF.resync(p, q)  # door, window and doorway styles follow what the operation moved
            stack = _stacking_clash(nb, floor, p, q)  # AI6: walls carry the floors above them
            if stack:
                raise Refuse(f"{msg}, but {stack}")
            after = _failing(q, entry)
            new = {n: d for n, d in after.items() if n not in before}
            if new:
                raise Refuse(f"{msg}, but then: " + "; ".join(f"{n} ({d})" for n, d in new.items()))
            changed |= {r for r in q.rooms if q.rooms[r] != p.rooms.get(r)} | _moved_rooms(p, q)
            p, b = q, nb
            fl = b["floors"][floor]
            applied.append({"text": label, "done": msg})
            ops.append(op)
        except Ask as e:
            questions.append(f"{label}: {e}")
        except Refuse as e:
            refused.append({"text": label, "why": str(e)})
        except KeyError as e:  # a structured operation without a field it needs
            refused.append({"text": label, "why": f"missing {e}"})
        except (TypeError, ValueError) as e:  # a field of the wrong kind: this operation only, the rest of the batch runs
            refused.append({"text": label, "why": f"not a valid operation: {e}"})
    fl["plan"] = p.to_dict()
    if applied:
        b["version"] = bundle.get("version", 1) + 1
        b.setdefault("log", []).append({"text": text, "ops": ops, "applied": [a["done"] for a in applied]})
    return {"bundle": b, "applied": applied, "refused": refused, "questions": questions, "changed": sorted(changed), "ops": ops}


def _segments(p, origin):
    """A plan's straight walls in world coordinates, as (orientation, line, a, b)."""
    ox, oy = origin
    out = []
    for x0, y0, x1, y1, _t in p.walls():
        if y0 == y1:
            out.append(("h", y0 + oy, min(x0, x1) + ox, max(x0, x1) + ox))
        elif x0 == x1:
            out.append(("v", x0 + ox, min(y0, y1) + oy, max(y0, y1) + oy))
    return out


def _stacking_clash(bundle, floor, before, after):
    """Why the edit breaks the structure of a multi-floor plan (None when it does not): a wall that moves or goes
    away on this floor while a wall of another floor stands on it, or stands under it, over more than 300 mm."""
    if len(bundle["floors"]) < 2:
        return None
    o = tuple(bundle["floors"][floor].get("origin") or (0, 0))
    now = {}
    for ori, line, a, b in _segments(after, o):
        now.setdefault((ori, round(line)), []).append((a, b))
    gone = []  # the stretches of wall that were there before and are not now
    for ori, line, a, b in _segments(before, o):
        pieces = [(a, b)]
        for c, d in now.get((ori, round(line)), []):
            pieces = [q for pa, pb in pieces for q in ((pa, min(pb, c)), (max(pa, d), pb)) if q[1] - q[0] > 1]
        gone += [(ori, line, pa, pb) for pa, pb in pieces]
    for k, fl in enumerate(bundle["floors"]):
        if k == floor:
            continue
        other = _segments(Plan.from_dict(fl["plan"]), tuple(fl.get("origin") or (0, 0)))
        for ori, line, a, b in gone:
            for ori2, line2, a2, b2 in other:
                if ori == ori2 and abs(line - line2) < 1 and min(b, b2) - max(a, a2) > 300:
                    rel = "above" if k > floor else "below"
                    return (f"that wall lines up with a wall of the {fl['name']} floor {rel} it: moving it breaks the structure "
                            f"(change both floors together, or move another wall)")
    return None


def _moved_rooms(p, q):
    out = set()
    for a, b_ in zip(p.furniture, q.furniture):
        if a != b_:
            out.add(room_of(q, *centre(b_)))
    if len(p.furniture) != len(q.furniture):
        out |= {room_of(q, *centre(f)) for f in q.furniture if f not in p.furniture} | {room_of(p, *centre(f)) for f in p.furniture if f not in q.furniture}
    for k in ("doors", "windows", "passages", "balconies", "bays"):
        for x in set(map(tuple, getattr(q, k))) ^ set(map(tuple, getattr(p, k))):
            out |= {v for v in x if isinstance(v, str) and v in q.rooms}
    return out - {None}


# ---- the local model, for wording the rules do not read -------------------------------------------------------------
def ai_op(p, clause, selected=None, model=None):
    """One operation chosen by the local model from the fixed set; every value is an enum of this plan (rooms,
    pieces, sides), then run and checked exactly as a rule-parsed one."""
    from . import llm
    rooms = sorted(p.rooms)
    blocks = sorted({w for _, w in PIECE_WORDS})
    schema = {"type": "object", "required": ["op"], "properties": {
        "op": {"enum": ["wall", "furniture", "door", "use", "open", "balcony", "bay", "none"]},
        "room": {"enum": rooms + [""]}, "other_room": {"enum": rooms + [""]},
        "action": {"enum": ["move", "rotate", "remove", "add", "away", "apart", "opposite_of", "widen", ""]},
        "piece": {"enum": blocks + [""]}, "other_piece": {"enum": blocks + [""]},
        "side": {"enum": ["N", "S", "E", "W", ""]}, "target": {"enum": ["N", "S", "E", "W", "window", "opposite", "centre", ""]},
        "mm": {"type": "number"}, "use": {"enum": sorted(USES) + [""]}, "shape": {"enum": ["angled", "curved", ""]}}}
    listing = "\n".join(f"{r}: {v[0]} ({v[1]}), {v[5] - v[3]:.0f} x {v[6] - v[4]:.0f} mm, pieces: "
                        + ", ".join(f[0] for f in p.furniture if room_of(p, *centre(f)) == r) for r, v in p.rooms.items())
    system = ("You map one instruction about a floor plan to ONE operation. x is east, y is north. wall: grow (mm > 0) or "
              "shrink the room by moving its side wall. furniture: act on a piece. door: move (side) or widen (mm). use: change "
              "the room's use. open: open room and other_room into one. balcony / bay: on the room's outer wall. If the "
              "instruction is not one of these, answer op none. Never invent rooms or pieces.")
    user = f"Rooms:\n{listing}\nSelected room: {selected or 'none'}\nInstruction: {clause}"
    out, _ = llm._chat(system, user, schema, model)
    k = out.get("op")
    if k in (None, "none"):
        return None
    room = out.get("room") or selected or None
    if room and room not in p.rooms:
        return None
    n = out.get("mm") or None
    if k == "wall":
        return {"op": "wall", "room": room, "side": [out["side"]] if out.get("side") else [s for s in "NSEW" if s not in outer_sides(p, room)], "by": n or 600}
    if k == "furniture":
        return {"op": "furniture", "action": out.get("action") or "move", "word": out.get("piece"), "room": room,
                "target": out.get("target") or None, "by": n, "other": out.get("other_piece") or None, "turn": n if out.get("action") == "rotate" else None}
    if k == "door":
        return {"op": "door", "room": room, "action": "widen" if out.get("action") == "widen" else "move", "by": n, "side": out.get("side") or None}
    if k == "use" and out.get("use") in USES:
        return {"op": "use", "room": room, "use": out["use"]}
    if k == "open" and out.get("other_room") in p.rooms:
        return {"op": "open", "a": room, "b": out["other_room"]}
    if k in ("balcony", "bay"):
        return {"op": k, "room": room, "side": out.get("side") or None, "depth": n, "shape": out.get("shape") or "angled"}
    return None


# ---- files: the bundle, its build input, the before / after comparison ----------------------------------------------
def load(folder):
    with open(os.path.join(folder, "plan.json"), encoding="utf-8") as f:
        return json.load(f)


def save(bundle, folder):
    """plan.json, the build input, checks.json, report.json and plan.svg in `folder`. Returns the paths."""
    os.makedirs(folder, exist_ok=True)
    plans = [Plan.from_dict(fl["plan"]) for fl in bundle["floors"]]
    bodies, passages, dump, profile = build_floors(plans, [fl["name"] for fl in bundle["floors"]], bundle.get("stair"),
                                                   [tuple(fl.get("origin") or (0, 0)) for fl in bundle["floors"]], bundle.get("terraces"))
    if bundle.get("slab_mm"):  # op_heights: the slab's thickness, and each storey's level with it
        profile["slab_mm"] = bundle["slab_mm"]
        for k, st in enumerate(profile["storeys"]):
            st["z"] = k * (profile["wall_height"] + bundle["slab_mm"])
    if bundle.get("roof"):
        profile["roof"] = bundle["roof"]  # a sloped roof over the top storey (op_roof)
    if bundle.get("site"):
        profile["site"] = dict(bundle["site"], facing=bundle.get("facing", "S"))  # the plot round a house (op_site; site.py)
    checks = [{"floor": fl["name"], "check": n, "pass": ok, "detail": d}
              for fl, p in zip(bundle["floors"], plans) for n, ok, d in p.checks(fl["entry"])]
    rooms = {f"{r}" if len(plans) == 1 else f"{fl['name']}:{r}": {"name": v[0], "area_m2": round(p.area(r), 1), "clear_mm": [round(c) for c in p.interior(r)]}
             for fl, p in zip(bundle["floors"], plans) for r, v in p.rooms.items()}
    paths = {k: os.path.join(folder, f) for k, f in (("bundle", "plan.json"), ("coohom", "plan.coohom.json"), ("dump_path", "plan.sketchup_import.json"),
                                                      ("profile_path", "plan.profile.json"), ("checks", "checks.json"), ("svg", "plan.svg"))}
    for key, data in (("bundle", bundle), ("coohom", {"plans": bodies, "passages": passages}), ("dump_path", dump),
                      ("profile_path", profile), ("checks", checks)):
        with open(paths[key], "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1 if key in ("bundle", "checks") else None)
    with open(paths["svg"], "w", encoding="utf-8") as f:
        f.write(svg(plans, [fl["name"] for fl in bundle["floors"]], stair=bundle.get("stair")))
    paths["rcp_svg"] = os.path.join(folder, "plan.rcp.svg")  # the reflected ceiling and lighting plan beside it
    with open(paths["rcp_svg"], "w", encoding="utf-8") as f:
        f.write(svg(plans, [fl["name"] for fl in bundle["floors"]], mode="rcp"))
    return paths | {"rooms": rooms, "checks_list": checks}


def compare(before, after):
    """Room by room: area before and after (m2), for the rooms that changed or appeared or went."""
    out = []
    for fb, fa in zip(before["floors"], after["floors"]):
        pb, pa = Plan.from_dict(fb["plan"]), Plan.from_dict(fa["plan"])
        for r in sorted(set(pb.rooms) | set(pa.rooms)):
            ab = round(pb.area(r), 2) if r in pb.rooms else None
            aa = round(pa.area(r), 2) if r in pa.rooms else None
            nb = pb.rooms[r][0] if r in pb.rooms else None
            na = pa.rooms[r][0] if r in pa.rooms else None
            same = r in pb.rooms and r in pa.rooms and pb.rect(r) == pa.rect(r) and ab == aa and nb == na
            if not same:
                out.append({"floor": fa["name"], "room": r, "name": na or nb, "was": nb if nb != na else None, "area_before": ab, "area_after": aa})
    return out


INK = "#2b2926"  # drawing ink: walls, text (warm charcoal, as presentation sheets use)
LINE = "#4a4a46"  # fixtures and furniture
FAINT = "#b9b6ae"  # tile grids, dimension extension lines
WET = ("bathroom", "utility", "kitchen")
# floor finishes: (legend name, fill, joint spacing mm, grid?, joint colour)
FINISH = {"bedroom": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "living": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "dining": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "study": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "wardrobe": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "theatre": ("Engineered oak flooring", "#efe6d9", 180, False, "#ddcfbd"),
          "hall": ("Italian marble 800 x 800", "#f4f1ec", 800, True, "#e2ddd4"),
          "landing": ("Italian marble 800 x 800", "#f4f1ec", 800, True, "#e2ddd4"),
          "room": ("Italian marble 800 x 800", "#f4f1ec", 800, True, "#e2ddd4"),
          "kitchen": ("Matt porcelain tile 600 x 600", "#eceae6", 600, True, "#d6d2cb"),
          "bathroom": ("Anti-skid porcelain 300 x 300", "#e9ebea", 300, True, "#d3d6d4"),
          "utility": ("Anti-skid porcelain 300 x 300", "#e9ebea", 300, True, "#d3d6d4"),
          "pantry": ("Matt porcelain tile 600 x 600", "#eceae6", 600, True, "#d6d2cb")}
BACK = {0: "S", 180: "N", 90: "W", 270: "E"}


def _furn_svg(blk, x0, y0, x1, y1, rot, sx, sy, s):
    """A furniture or fixture symbol in plan, as an architect draws it: thin lines, the piece's real parts."""
    X0, X1, Y0, Y1 = sx(x0), sx(x1), sy(y1), sy(y0)  # svg box (y down)
    w, h = X1 - X0, Y1 - Y0
    back = BACK.get(int(rot) % 360, "S")
    out = [f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#ffffff" stroke="{LINE}" stroke-width="0.7"/>']

    def band(depth, inset=0.0, rx=0):  # a strip along the back (headboard, sofa back, cistern)
        d = depth * s
        if back == "S":
            r = (X0 + inset, Y1 - d, w - 2 * inset, d)
        elif back == "N":
            r = (X0 + inset, Y0, w - 2 * inset, d)
        elif back == "W":
            r = (X0, Y0 + inset, d, h - 2 * inset)
        else:
            r = (X1 - d, Y0 + inset, d, h - 2 * inset)
        return f'<rect x="{r[0]:.1f}" y="{r[1]:.1f}" width="{r[2]:.1f}" height="{r[3]:.1f}" rx="{rx}" fill="none" stroke="{LINE}" stroke-width="0.6"/>'
    if blk.startswith("bed"):
        out.append(band(80))  # headboard
        n = 1 if blk == "bed single" else 2
        for i in range(n):  # pillows
            if back in "SN":
                pw, ph = (w - 6) / n - 4, 450 * s * 0.55
                px = X0 + 3 + i * (w - 6) / n + 2
                py = (Y1 - 80 * s - ph - 3) if back == "S" else (Y0 + 80 * s + 3)
            else:
                pw, ph = 450 * s * 0.55, (h - 6) / n - 4
                py = Y0 + 3 + i * (h - 6) / n + 2
                px = (X0 + 80 * s + 3) if back == "W" else (X1 - 80 * s - pw - 3)
            out.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" rx="2" fill="none" stroke="{LINE}" stroke-width="0.5"/>')
        # the folded duvet line, two thirds down the bed
        if back in "SN":
            yy = Y1 - 0.62 * h if back == "S" else Y0 + 0.62 * h
            out.append(f'<line x1="{X0:.1f}" y1="{yy:.1f}" x2="{X1:.1f}" y2="{yy:.1f}" stroke="{LINE}" stroke-width="0.5"/>')
        else:
            xx = X0 + 0.62 * w if back == "W" else X1 - 0.62 * w
            out.append(f'<line x1="{xx:.1f}" y1="{Y0:.1f}" x2="{xx:.1f}" y2="{Y1:.1f}" stroke="{LINE}" stroke-width="0.5"/>')
    elif blk in ("sofa 3s", "armchair"):
        out.append(band(200))  # back
        arm = 180 * s
        if back in "SN":
            out += [f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{arm:.1f}" height="{h:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>',
                    f'<rect x="{X1 - arm:.1f}" y="{Y0:.1f}" width="{arm:.1f}" height="{h:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>']
            for i in (1, 2) if blk == "sofa 3s" else ():
                xx = X0 + arm + i * (w - 2 * arm) / 3
                out.append(f'<line x1="{xx:.1f}" y1="{Y0:.1f}" x2="{xx:.1f}" y2="{Y1:.1f}" stroke="{LINE}" stroke-width="0.4"/>')
        else:
            out += [f'<rect x="{X0:.1f}" y="{Y0:.1f}" width="{w:.1f}" height="{arm:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>',
                    f'<rect x="{X0:.1f}" y="{Y1 - arm:.1f}" width="{w:.1f}" height="{arm:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>']
            for i in (1, 2) if blk == "sofa 3s" else ():
                yy = Y0 + arm + i * (h - 2 * arm) / 3
                out.append(f'<line x1="{X0:.1f}" y1="{yy:.1f}" x2="{X1:.1f}" y2="{yy:.1f}" stroke="{LINE}" stroke-width="0.4"/>')
    elif blk == "wc":
        out.append(band(180, 0, 1))  # cistern
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        ox, oy = {"S": (0, -0.12 * h), "N": (0, 0.12 * h), "W": (0.12 * w, 0), "E": (-0.12 * w, 0)}[back]
        rx, ry = (w * 0.36, h * 0.3) if back in "SN" else (w * 0.3, h * 0.36)
        out.append(f'<ellipse cx="{cx + ox:.1f}" cy="{cy + oy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>')
    elif blk == "basin":
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        out.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{w * 0.34:.1f}" ry="{h * 0.3:.1f}" fill="none" stroke="{LINE}" stroke-width="0.6"/>')
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="0.8" fill="{LINE}"/>')
    elif blk in ("shower", "bathtub"):
        out.append(f'<line x1="{X0:.1f}" y1="{Y0:.1f}" x2="{X1:.1f}" y2="{Y1:.1f}" stroke="{LINE}" stroke-width="0.4"/>'
                   f'<line x1="{X1:.1f}" y1="{Y0:.1f}" x2="{X0:.1f}" y2="{Y1:.1f}" stroke="{LINE}" stroke-width="0.4"/>'
                   f'<circle cx="{(X0 + X1) / 2:.1f}" cy="{(Y0 + Y1) / 2:.1f}" r="1.6" fill="none" stroke="{LINE}" stroke-width="0.5"/>')
    elif blk in ("tv unit", "console", "wardrobe", "desk"):
        out.append(band(60 if blk != "wardrobe" else 300))
    elif blk == "dining table" or blk == "coffee table":
        out[0] = out[0].replace('fill="#ffffff"', 'fill="#ffffff" rx="2"')
    return "".join(out)


def _kitchen_svg(p, r, sx, sy, s):
    """The kitchen platform (600 mm deep) along its walls without a door, an L where two walls are free: a sink at the
    window (or the middle of the run) and a four-burner hob along the other run."""
    b = p.inner_box(r)
    doors = door_sides(p, r)
    opens = {("S" if y0 == y1 and y0 == p.rect(r)[1] else "N" if y0 == y1 else "W" if x0 == p.rect(r)[0] else "E")
             for a, b_, x0, y0, x1, y1 in p.passages if r in (a, b_)}
    free = sorted((sd for sd in "SNWE" if sd not in doors and sd not in opens),
                  key=lambda sd: -((b[2] - b[0]) if sd in "SN" else (b[3] - b[1])))[:2]
    ws = window_side(p, r)
    out = []
    for i, sd in enumerate(free):
        x0, y0, x1, y1 = {"S": (b[0], b[1], b[2], b[1] + 600), "N": (b[0], b[3] - 600, b[2], b[3]),
                          "W": (b[0], b[1], b[0] + 600, b[3]), "E": (b[2] - 600, b[1], b[2], b[3])}[sd]
        out.append(f'<rect x="{sx(x0):.1f}" y="{sy(y1):.1f}" width="{(x1 - x0) * s:.1f}" height="{(y1 - y0) * s:.1f}" fill="#f7f4ef" stroke="{LINE}" stroke-width="0.7"/>')
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if i == 0 or (ws and ws[0] == sd):  # the sink
            w_, h_ = (800, 420) if sd in "SN" else (420, 800)
            out.append(f'<rect x="{sx(cx - w_ / 2):.1f}" y="{sy(cy + h_ / 2):.1f}" width="{w_ * s:.1f}" height="{h_ * s:.1f}" rx="1.5" fill="none" stroke="{LINE}" stroke-width="0.6"/>')
        if i == len(free) - 1:  # the hob, along the run away from the sink
            ox, oy = ((900, 0) if sd in "SN" else (0, 900)) if i == 0 else (0, 0)
            for dx, dy in ((-160, -130), (160, -130), (-160, 130), (160, 130)):
                out.append(f'<circle cx="{sx(cx + ox + dx):.1f}" cy="{sy(cy + oy + dy):.1f}" r="{90 * s:.1f}" fill="none" stroke="{LINE}" stroke-width="0.5"/>')
    return "".join(out)


def _opening_cut(p, x, y, w, sx, sy, s):
    """The opening in its wall: the wall's poche removed over the opening's width."""
    hz = p.door_horiz(x, y) if hasattr(p, "door_horiz") else y in (0, p.D)
    t = (EXT if (y in (0, p.D) if hz else x in (0, p.W)) else INT) * s + 1.2
    a, b = ((sx(x - w / 2), sy(y)), (sx(x + w / 2), sy(y))) if hz else ((sx(x), sy(y - w / 2)), (sx(x), sy(y + w / 2)))
    return hz, t, a, b, f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#ffffff" stroke-width="{t:.1f}"/>'


def _dims(p, sx, sy, s):
    """Dimension chains outside the south and west walls (room by room, then overall), in metres."""
    out = []

    def chain(points, fixed, horiz, off):
        pts = sorted(set(points))
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            if horiz:
                ya = sy(fixed) + off
                out.append(f'<line x1="{sx(a):.1f}" y1="{ya:.1f}" x2="{sx(b):.1f}" y2="{ya:.1f}" stroke="{INK}" stroke-width="0.5"/>')
                out.append(f'<text x="{(sx(a) + sx(b)) / 2:.1f}" y="{ya - 2.5:.1f}" font-size="7" text-anchor="middle" fill="{INK}" font-family="Arial, sans-serif">{(b - a) / 1000:.2f}</text>')
            else:
                xa = sx(fixed) - off
                out.append(f'<line x1="{xa:.1f}" y1="{sy(a):.1f}" x2="{xa:.1f}" y2="{sy(b):.1f}" stroke="{INK}" stroke-width="0.5"/>')
                cy = (sy(a) + sy(b)) / 2
                out.append(f'<text x="{xa - 2.5:.1f}" y="{cy:.1f}" font-size="7" text-anchor="middle" fill="{INK}" font-family="Arial, sans-serif" transform="rotate(-90 {xa - 2.5:.1f} {cy:.1f})">{(b - a) / 1000:.2f}</text>')
        for v in pts:  # 45-degree ticks
            if horiz:
                X, Y = sx(v), sy(fixed) + off
            else:
                X, Y = sx(fixed) - off, sy(v)
            out.append(f'<line x1="{X - 2:.1f}" y1="{Y + 2:.1f}" x2="{X + 2:.1f}" y2="{Y - 2:.1f}" stroke="{INK}" stroke-width="0.8"/>')
    xs = [0, p.W] + [r[3] for r in p.rooms.values() if r[4] == 0] + [r[5] for r in p.rooms.values() if r[4] == 0]
    ys = [0, p.D] + [r[4] for r in p.rooms.values() if r[3] == 0] + [r[6] for r in p.rooms.values() if r[3] == 0]
    off = 18 + max([b[4] for b in p.balconies if b[1] == "S"] + [0]) * s
    chain(xs, 0, True, off)
    chain([0, p.W], 0, True, off + 14)
    chain(ys, 0, False, 18)
    chain([0, p.D], 0, False, 32)
    return "".join(out)


CEIL = {  # room kind -> (ceiling legend name, design)
    "living": ("Gypsum raft with LED cove, 2750 / 2600", "raft"), "dining": ("Gypsum raft with LED cove, 2750 / 2600", "raft"),
    "bedroom": ("Gypsum perimeter cove, 2750 / 2600", "perimeter"), "study": ("Gypsum perimeter cove, 2750 / 2600", "perimeter"),
    "theatre": ("Acoustic gypsum with cove, 2600", "perimeter"), "bathroom": ("Moisture-resistant board, 2400", "flat"),
    "kitchen": ("Moisture-resistant board, 2600", "flat"), "utility": ("Moisture-resistant board, 2400", "flat")}
CEIL_DEFAULT = ("Painted gypsum, 2600", "flat")


def _ceiling_svg(p, r, sx, sy, s):
    """A room's reflected ceiling: the dropped band (hatched) and the cove line (dashed), downlights on a grid about
    1.2-1.5 m apart and 600 mm off the walls, a fan point in bedrooms and living rooms, a pendant over the dining table."""
    kind = p.kind(r)
    bx0, by0, bx1, by1 = p.inner_box(r)
    design = CEIL.get(kind, CEIL_DEFAULT)[1]
    out = []
    band = 600 if design in ("raft", "perimeter") and min(bx1 - bx0, by1 - by0) >= 2600 else 0
    if band:
        ix0, iy0, ix1, iy1 = bx0 + band, by0 + band, bx1 - band, by1 - band
        out.append(f'<path d="M{sx(bx0):.1f},{sy(by0):.1f} H{sx(bx1):.1f} V{sy(by1):.1f} H{sx(bx0):.1f} Z M{sx(ix0):.1f},{sy(iy0):.1f} V{sy(iy1):.1f} '
                   f'H{sx(ix1):.1f} V{sy(iy0):.1f} Z" fill="#eeeae3" fill-rule="evenodd"/>')
        out.append(f'<rect x="{sx(ix0):.1f}" y="{sy(iy1):.1f}" width="{(ix1 - ix0) * s:.1f}" height="{(iy1 - iy0) * s:.1f}" fill="none" stroke="{INK}" stroke-width="0.6"/>')
        out.append(f'<rect x="{sx(ix0 - 120):.1f}" y="{sy(iy1 + 120):.1f}" width="{(ix1 - ix0 + 240) * s:.1f}" height="{(iy1 - iy0 + 240) * s:.1f}" '
                   f'fill="none" stroke="#c9a15b" stroke-width="0.8" stroke-dasharray="3 1.5"/>')  # LED cove
    # downlights: in the band of a cove ceiling, or a grid over a flat one
    pts = []
    if band:
        for x in _spread(bx0 + 300, bx1 - 300, 1400):
            pts += [(x, by0 + 300), (x, by1 - 300)]
        for y in _spread(by0 + 300, by1 - 300, 1400)[1:-1]:
            pts += [(bx0 + 300, y), (bx1 - 300, y)]
    else:
        for x in _spread(bx0 + 600, bx1 - 600, 1500):
            for y in _spread(by0 + 600, by1 - 600, 1500):
                pts.append((x, y))
    for x, y in pts:
        out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="2.2" fill="#ffffff" stroke="{INK}" stroke-width="0.6"/>'
                   f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="0.8" fill="{INK}"/>')
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    if kind in ("bedroom", "living"):  # ceiling fan point
        out.append(f'<circle cx="{sx(cx):.1f}" cy="{sy(cy):.1f}" r="4.5" fill="none" stroke="{INK}" stroke-width="0.6"/>'
                   + "".join(f'<line x1="{sx(cx):.1f}" y1="{sy(cy):.1f}" x2="{sx(cx) + 9 * dx:.1f}" y2="{sy(cy) + 9 * dy:.1f}" stroke="{INK}" stroke-width="0.6"/>'
                             for dx, dy in ((1, 0), (-0.5, 0.87), (-0.5, -0.87))))
    if kind == "dining":  # pendant over the table
        out.append(f'<circle cx="{sx(cx):.1f}" cy="{sy(cy):.1f}" r="5" fill="none" stroke="#c9a15b" stroke-width="1"/>'
                   f'<circle cx="{sx(cx):.1f}" cy="{sy(cy):.1f}" r="1.5" fill="#c9a15b"/>')
    return "".join(out)


def _spread(a, b, step):
    if b <= a:
        return [(a + b) / 2]
    n = max(1, round((b - a) / step))
    return [a + i * (b - a) / n for i in range(n + 1)]


def _stair_svg(p, r, sx, sy, s, kind="U"):
    """A U dogleg drawn as architects draw it: two flights side by side along the room's long side, 280 mm goings, a
    landing at the far end, the cut line and an UP arrow on the first flight. A straight, L or spiral stair (the
    bundle's stair type) is drawn from its own layout (stairs.plan), so the sheet shows the stair that is built."""
    if kind in ("straight", "L", "spiral"):
        try:
            return _stair_kind_svg(p, r, sx, sy, kind)
        except ValueError:
            pass  # a stair room the kind does not fit: op_stair refuses those; draw the dogleg the builder falls back to
    x0, y0, x1, y1 = p.inner_box(r)
    long_x = x1 - x0 >= y1 - y0
    L, Wd = (x1 - x0, y1 - y0) if long_x else (y1 - y0, x1 - x0)
    land = min(Wd / 2, 1200)
    n = max(3, int((L - land) / 280))
    out = []

    def seg(u0, v0, u1, v1, w=0.5, dash=""):
        a, b, c, d = (x0 + u0, y0 + v0, x0 + u1, y0 + v1) if long_x else (x0 + v0, y0 + u0, x0 + v1, y0 + u1)
        out.append(f'<line x1="{sx(a):.1f}" y1="{sy(b):.1f}" x2="{sx(c):.1f}" y2="{sy(d):.1f}" stroke="{INK}" stroke-width="{w}"{dash}/>')
    seg(0, Wd / 2, L - land, Wd / 2, 0.8)  # the spine wall between the flights
    for i in range(n + 1):
        u = i * 280
        seg(u, 0, u, Wd / 2 - 50)
        seg(u, Wd / 2 + 50, u, Wd)
    seg(L - land, 0, L - land, Wd, 0.6)  # the landing edge
    seg(n * 140, 0, n * 140 + 300, Wd / 2, 0.5, ' stroke-dasharray="3,2"')  # the cut line
    seg(140, Wd / 4, L - land - 200, Wd / 4, 0.6)  # the UP arrow along the first flight
    a, b = (x0 + L - land - 200, y0 + Wd / 4) if long_x else (x0 + Wd / 4, y0 + L - land - 200)
    out.append(f'<text x="{sx(x0 + (300 if long_x else Wd / 4)):.1f}" y="{sy(y0 + (Wd / 4 if long_x else 300)) - 2:.1f}" '
               f'font-size="5" fill="{INK}" font-family="Helvetica">UP</text>')
    out.append(f'<circle cx="{sx(a):.1f}" cy="{sy(b):.1f}" r="1.2" fill="{INK}"/>')
    return "".join(out)


def _stair_kind_svg(p, r, sx, sy, kind):
    """Treads, landings and the UP walk line of a straight, L or spiral stair, from the same layout the builder uses."""
    from . import stairs as ST
    lay = ST.plan(kind, p.inner_box(r), (getattr(p, "ceiling", None) or 3000) + 150)
    out = []

    def line(a, b, c, d, w=0.5):
        out.append(f'<line x1="{sx(a):.1f}" y1="{sy(b):.1f}" x2="{sx(c):.1f}" y2="{sy(d):.1f}" stroke="{INK}" stroke-width="{w}"/>')
    walk = []
    if kind == "spiral":
        cx, cy = lay["centre"]
        R, rc, step, n = lay["radius"], lay["column_r"], lay["step_rad"], lay["risers"]
        out.append(f'<circle cx="{sx(cx):.1f}" cy="{sy(cy):.1f}" r="{abs(sx(cx + R) - sx(cx)):.1f}" fill="none" stroke="{INK}" stroke-width="0.6"/>'
                   f'<circle cx="{sx(cx):.1f}" cy="{sy(cy):.1f}" r="{abs(sx(cx + rc) - sx(cx)):.1f}" fill="{INK}"/>')
        for k in range(n):  # n - 1 winder treads: n radial edges
            a = k * step
            line(cx + rc * math.cos(a), cy + rc * math.sin(a), cx + R * math.cos(a), cy + R * math.sin(a))
        rw = lay["walk_r"]
        walk = [(cx + rw * math.cos(step * (k + 0.5)), cy + rw * math.sin(step * (k + 0.5))) for k in range(n - 1)]
    else:
        G = lay["going"]
        for f in lay["flights"]:
            (fx, fy), w, n = f["start"], f["w"], f["n"]
            for i in range(n):  # n risers: the tread edges of n - 1 goings
                if f["axis"] == "y":
                    line(fx, fy + f["dir"] * i * G, fx + w, fy + f["dir"] * i * G)
                else:
                    line(fx + f["dir"] * i * G, fy, fx + f["dir"] * i * G, fy + w)
            run = (n - 1) * G
            if f["axis"] == "y":
                line(fx, fy, fx, fy - run if f["dir"] < 0 else fy + run, 0.6)
                line(fx + w, fy, fx + w, fy - run if f["dir"] < 0 else fy + run, 0.6)
                walk += [(fx + w / 2, fy + f["dir"] * (i + 0.5) * G) for i in range(n - 1)]
            else:
                line(fx, fy, fx + f["dir"] * run, fy, 0.6)
                line(fx, fy + w, fx + f["dir"] * run, fy + w, 0.6)
                walk += [(fx + f["dir"] * (i + 0.5) * G, fy + w / 2) for i in range(n - 1)]
        for a, b, c, d, _z in lay["landings"]:
            out.append(f'<rect x="{sx(a):.1f}" y="{sy(d):.1f}" width="{sx(c) - sx(a):.1f}" height="{sy(b) - sy(d):.1f}" fill="none" stroke="{INK}" stroke-width="0.6"/>')
    if len(walk) >= 2:  # the walk line from the foot, a dot at the start, the arrow head at the top, UP at the foot
        out.append('<polyline points="' + " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in walk) + f'" fill="none" stroke="{INK}" stroke-width="0.6"/>')
        out.append(f'<circle cx="{sx(walk[0][0]):.1f}" cy="{sy(walk[0][1]):.1f}" r="1.2" fill="{INK}"/>')
        (ax, ay), (bx, by) = (sx(walk[-2][0]), sy(walk[-2][1])), (sx(walk[-1][0]), sy(walk[-1][1]))
        d = math.hypot(bx - ax, by - ay) or 1
        ux, uy = (bx - ax) / d, (by - ay) / d
        out.append(f'<polygon points="{bx:.1f},{by:.1f} {bx - 4 * ux + 2 * uy:.1f},{by - 4 * uy - 2 * ux:.1f} '
                   f'{bx - 4 * ux - 2 * uy:.1f},{by - 4 * uy + 2 * ux:.1f}" fill="{INK}"/>')
        out.append(f'<text x="{sx(walk[0][0]) + 2:.1f}" y="{sy(walk[0][1]) - 2:.1f}" font-size="5" fill="{INK}" font-family="Helvetica">UP</text>')
    return f'<g class="stair-{kind}">' + "".join(out) + "</g>"


def svg(plans, names=None, highlight=(), scale=0.05, mode="plan", stair=None):
    """A plan drawing as an architect's drawing: solid wall poche, door leaves with their swings, glazing in the window
    openings, furniture and sanitary symbols, tile grids in wet rooms, room names with clear sizes, dimension chains,
    scale bar and north point. One floor beside the next. `highlight`: room ids outlined (what an edit changed).
    mode="rcp": the reflected ceiling and lighting plan instead (ceiling designs, coves, downlights, fans, pendants).
    `stair`: the bundle's stair ({"type": "U" | "straight" | "L" | "spiral", ...}); the stair room is drawn as that type."""
    rcp = mode == "rcp"
    parts, x_off = [], 70
    H = max(p.D + max([b[4] for b in p.balconies] + [0]) for p in plans) * scale + 150
    s = scale
    for k, p in enumerate(plans):
        g = []
        sx = lambda x, o=x_off: o + x * s  # noqa: E731
        sy = lambda y: H - 70 - y * s  # noqa: E731
        g.append(f'<rect x="{sx(0):.1f}" y="{sy(p.D):.1f}" width="{p.W * s:.1f}" height="{p.D * s:.1f}" fill="#ffffff"/>')
        for bal in p.balconies:
            poly, rail = p.balcony_outline(bal)
            g.append('<polygon points="' + " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in poly) + f'" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>')
            g.append('<polyline points="' + " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in rail) + f'" fill="none" stroke="{LINE}" stroke-width="0.5"/>')
        for r, (name, kind, zone, x0, y0, x1, y1) in p.rooms.items():  # floor finishes (plan) or ceilings (rcp)
            if rcp:
                g.append(_ceiling_svg(p, r, sx, sy, s))
                continue
            bx0, by0, bx1, by1 = p.inner_box(r)
            fin = FINISH.get(kind, FINISH["hall"])
            g.append(f'<rect x="{sx(bx0):.1f}" y="{sy(by1):.1f}" width="{(bx1 - bx0) * s:.1f}" height="{(by1 - by0) * s:.1f}" fill="{fin[1]}"/>')
            step, grid = fin[2], fin[3]
            along_x = (bx1 - bx0) >= (by1 - by0)  # planks run along the room
            for horiz in ((True, False) if grid else ((not along_x),)):
                lo, hi = (bx0, bx1) if horiz else (by0, by1)
                v = lo + step
                while v < hi - 20:
                    if horiz:
                        g.append(f'<line x1="{sx(v):.1f}" y1="{sy(by0):.1f}" x2="{sx(v):.1f}" y2="{sy(by1):.1f}" stroke="{fin[4]}" stroke-width="0.3"/>')
                    else:
                        g.append(f'<line x1="{sx(bx0):.1f}" y1="{sy(v):.1f}" x2="{sx(bx1):.1f}" y2="{sy(v):.1f}" stroke="{fin[4]}" stroke-width="0.3"/>')
                    v += step
        for r in p.rooms if not rcp else ():
            if p.kind(r) == "kitchen":
                g.append(_kitchen_svg(p, r, sx, sy, s))
            elif p.kind(r) == "stair":
                g.append(_stair_svg(p, r, sx, sy, s, (stair or {}).get("type") or "U"))
        for blk, x0, y0, x1, y1, rot in p.furniture if not rcp else ():
            g.append(_furn_svg(blk, x0, y0, x1, y1, rot, sx, sy, s))
        for x0, y0, x1, y1, t in p.walls():  # solid poche
            g.append(f'<line x1="{sx(x0):.1f}" y1="{sy(y0):.1f}" x2="{sx(x1):.1f}" y2="{sy(y1):.1f}" stroke="{INK}" '
                     f'stroke-width="{max(2.0, t * s):.1f}" stroke-linecap="square"/>')
        for c in getattr(p, "shafts", ()):
            r_, a0, b0, a1, b1 = c
            g.append(f'<rect x="{sx(a0):.1f}" y="{sy(b1):.1f}" width="{(a1 - a0) * s:.1f}" height="{(b1 - b0) * s:.1f}" fill="none" stroke="{INK}" stroke-width="0.6"/>'
                     f'<line x1="{sx(a0):.1f}" y1="{sy(b0):.1f}" x2="{sx(a1):.1f}" y2="{sy(b1):.1f}" stroke="{INK}" stroke-width="0.4"/>')
        if not rcp:
            g.append(PF.svg_extras(p, sx, sy, s, INK))  # columns, beams, flues, niches
        for r, x, y, w, sill, head in p.windows:
            hz, t, a, b, cut = _opening_cut(p, x, y, w, sx, sy, s)
            g.append(cut)
            for f_ in (-0.3, 0, 0.3):  # three glazing lines in the opening (plan convention)
                if hz:
                    g.append(f'<line x1="{a[0]:.1f}" y1="{a[1] + f_ * t:.1f}" x2="{b[0]:.1f}" y2="{b[1] + f_ * t:.1f}" stroke="{INK}" stroke-width="0.5"/>')
                else:
                    g.append(f'<line x1="{a[0] + f_ * t:.1f}" y1="{a[1]:.1f}" x2="{b[0] + f_ * t:.1f}" y2="{b[1]:.1f}" stroke="{INK}" stroke-width="0.5"/>')
            for e in (a, b):  # jambs
                g.append(f'<line x1="{e[0] - (0 if hz else t / 2):.1f}" y1="{e[1] - (t / 2 if hz else 0):.1f}" x2="{e[0] + (0 if hz else t / 2):.1f}" '
                         f'y2="{e[1] + (t / 2 if hz else 0):.1f}" stroke="{INK}" stroke-width="0.8"/>')
        for bay in p.bays:
            for s_, e_ in p.bay_glass(bay):
                g.append(f'<line x1="{sx(s_[0]):.1f}" y1="{sy(s_[1]):.1f}" x2="{sx(e_[0]):.1f}" y2="{sy(e_[1]):.1f}" stroke="{INK}" stroke-width="1.2"/>')
        for did, a, b, x, y, w in p.doors:
            hz, t, pa, pb, cut = _opening_cut(p, x, y, w, sx, sy, s)
            g.append(cut)
            into = b if a != "OUT" or b in p.rooms else a
            cxr, cyr = (p.rect(into)[0] + p.rect(into)[2]) / 2, (p.rect(into)[1] + p.rect(into)[3]) / 2
            ws = w * s
            if hz:  # hinge at the left jamb, leaf swinging into the room the door serves
                dirn = -1 if cyr > y else 1  # svg y is flipped
                hx, hy = pa[0], pa[1]
                lx, ly = hx, hy + dirn * ws
                ex, ey = pb[0], pb[1]
                sweep = 1 if dirn < 0 else 0
            else:
                dirn = 1 if cxr > x else -1
                hx, hy = pb[0], pb[1]
                lx, ly = hx + dirn * ws, hy
                ex, ey = pa[0], pa[1]
                sweep = 1 if dirn > 0 else 0
            if rcp:
                continue  # a ceiling plan shows the opening, not the leaf
            g.append(f'<line x1="{hx:.1f}" y1="{hy:.1f}" x2="{lx:.1f}" y2="{ly:.1f}" stroke="{INK}" stroke-width="0.9"/>')
            g.append(f'<path d="M{lx:.1f},{ly:.1f} A{ws:.1f},{ws:.1f} 0 0 {sweep} {ex:.1f},{ey:.1f}" fill="none" stroke="{LINE}" stroke-width="0.45" stroke-dasharray="2 1.5"/>')
        for a, b, x0, y0, x1, y1 in p.passages:
            sc = p.screen(a, b)
            if sc:  # AI7-M3: a partition: glass blue, timber brown, slats dashed brown
                col = "#5b8fb0" if sc.get("type") == "glass" else "#8a5a32"
                g.append(f'<line x1="{sx(x0):.1f}" y1="{sy(y0):.1f}" x2="{sx(x1):.1f}" y2="{sy(y1):.1f}" stroke="{col}" stroke-width="1.6"'
                         + (' stroke-dasharray="2 2"' if sc.get("type") == "slats" else "") + "/>")
            else:  # an open way: the lintel over it, dashed
                g.append(f'<line x1="{sx(x0):.1f}" y1="{sy(y0):.1f}" x2="{sx(x1):.1f}" y2="{sy(y1):.1f}" stroke="{LINE}" stroke-width="0.5" stroke-dasharray="3 2"/>')
        for r, (name, kind, zone, x0, y0, x1, y1) in p.rooms.items():
            cx, cy = sx((x0 + x1) / 2), sy((y0 + y1) / 2)
            if rcp and y1 - y0 > 2200:  # ceiling plan: the label near the top, clear of the fan and pendant at the centre
                cy = sy(y1 - 700)
            iw, idp = p.interior(r)
            small = min(x1 - x0, y1 - y0) < 1700
            fs = 6.0 if small else 7.5
            label = html.escape(name.upper()[:24])
            g.append(f'<text x="{cx:.1f}" y="{cy - 1:.1f}" font-size="{fs}" text-anchor="middle" fill="{INK}" font-family="Arial, sans-serif" '
                     f'font-weight="bold" letter-spacing="0.3" paint-order="stroke" stroke="#ffffff" stroke-width="2.2">{label}</text>')
            g.append(f'<text x="{cx:.1f}" y="{cy + fs + 0.5:.1f}" font-size="{fs - 1}" text-anchor="middle" fill="{INK}" font-family="Arial, sans-serif" '
                     f'paint-order="stroke" stroke="#ffffff" stroke-width="2">'
                     f'{html.escape(CEIL.get(kind, CEIL_DEFAULT)[0].split(", ")[-1]) + " FCL" if rcp else f"{iw / 1000:.2f} x {idp / 1000:.2f}"}</text>')
            if r in highlight:
                g.append(f'<rect x="{sx(x0):.1f}" y="{sy(y1):.1f}" width="{(x1 - x0) * s:.1f}" height="{(y1 - y0) * s:.1f}" fill="none" stroke="#c0562d" stroke-width="2"/>')
        g.append(_dims(p, sx, sy, s))
        title = names[k] if names else ""
        base = sy(0) + 52
        g.append(f'<text x="{sx(0):.1f}" y="{base:.1f}" font-size="11" font-family="Arial, sans-serif" font-weight="bold" fill="{INK}" letter-spacing="1">'
                 f'{html.escape(title.upper())} {"REFLECTED CEILING PLAN" if rcp else "PLAN"}</text>')
        g.append(f'<line x1="{sx(0):.1f}" y1="{base + 3:.1f}" x2="{sx(0) + 150:.1f}" y2="{base + 3:.1f}" stroke="{INK}" stroke-width="0.8"/>')
        bx = sx(p.W) - 5 * 1000 * s  # scale bar 0-5 m
        for i in range(5):
            g.append(f'<rect x="{bx + i * 1000 * s:.1f}" y="{base - 6:.1f}" width="{1000 * s:.1f}" height="3" fill="{INK if i % 2 == 0 else "#ffffff"}" stroke="{INK}" stroke-width="0.5"/>')
        g.append(f'<text x="{bx:.1f}" y="{base + 5:.1f}" font-size="6" font-family="Arial, sans-serif" fill="{INK}">0</text>'
                 f'<text x="{bx + 5000 * s:.1f}" y="{base + 5:.1f}" font-size="6" text-anchor="end" font-family="Arial, sans-serif" fill="{INK}">5 m</text>')
        parts.append("".join(g))
        x_off += p.W * s + 110
    used = []
    for p in plans:
        for r in p.rooms:
            nm = ((CEIL.get(p.kind(r), CEIL_DEFAULT)[0], "#eeeae3" if CEIL.get(p.kind(r), CEIL_DEFAULT)[1] != "flat" else "#ffffff", 0, False, "#b9b6ae")
                  if rcp else FINISH.get(p.kind(r), FINISH["hall"]))
            if nm[0] not in [u[0] for u in used]:
                used.append(nm)
    tb = x_off - 20  # title block
    rows = [("PROJECT", (names[0] if names else "Residence").upper()), ("DRAWING", "REFLECTED CEILING & LIGHTING PLAN" if rcp else "FURNITURE & FINISH PLAN"),
            ("SCALE", "AS SHOWN - SEE SCALE BAR"), ("UNITS", "METRES, CLEAR INTERNAL")]
    tbg = [f'<rect x="{tb}" y="20" width="200" height="{H - 40:.0f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>']
    y = 44
    for k_, v_ in rows:
        tbg.append(f'<text x="{tb + 10}" y="{y}" font-size="6" fill="#8a857c" font-family="Arial, sans-serif" letter-spacing="1">{k_}</text>'
                   f'<text x="{tb + 10}" y="{y + 11}" font-size="7" fill="{INK}" font-family="Arial, sans-serif">{html.escape(v_)}</text>'
                   f'<line x1="{tb}" y1="{y + 18}" x2="{tb + 200}" y2="{y + 18}" stroke="{INK}" stroke-width="0.4"/>')
        y += 30
    tbg.append(f'<text x="{tb + 10}" y="{y + 6}" font-size="7" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">{"CEILING LEGEND" if rcp else "FINISH LEGEND"}</text>')
    y += 16
    for nm, fill, step, grid, jc in used:
        tbg.append(f'<rect x="{tb + 10}" y="{y}" width="22" height="14" fill="{fill}" stroke="{jc}" stroke-width="0.6"/>'
                   f'<text x="{tb + 38}" y="{y + 10}" font-size="6.5" fill="{INK}" font-family="Arial, sans-serif">{html.escape(nm)}</text>')
        y += 20
    if rcp:  # lighting symbols, one row each
        syms = (('<circle cx="{x}" cy="{y}" r="2.2" fill="#ffffff" stroke="' + INK + '" stroke-width="0.6"/>', "Recessed downlight, 3000 K"),
                ('<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="#c9a15b" stroke-width="1.6" stroke-dasharray="3 1.5"/>', "LED cove strip, 3000 K"),
                ('<circle cx="{x}" cy="{y}" r="4.5" fill="none" stroke="' + INK + '" stroke-width="0.6"/>', "Ceiling fan point"),
                ('<circle cx="{x}" cy="{y}" r="5" fill="none" stroke="#c9a15b" stroke-width="1"/>', "Pendant over dining table"))
        for sym, label in syms:
            tbg.append(sym.format(x=tb + 21, y=y + 7, x0=tb + 10, x1=tb + 32) +
                       f'<text x="{tb + 38}" y="{y + 10}" font-size="6.5" fill="{INK}" font-family="Arial, sans-serif">{label}</text>')
            y += 18
    # key plan and revision table (every sheet of a set carries them)
    y += 8
    kp = [pl for pl in plans]
    kw = 150 / max(pl.W for pl in kp)
    tbg.append(f'<text x="{tb + 10}" y="{y + 6}" font-size="7" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">KEY PLAN</text>')
    y += 12
    for pl in kp[:1]:
        for r in pl.rooms:
            x0, y0, x1, y1 = pl.rect(r)
            tbg.append(f'<rect x="{tb + 10 + x0 * kw:.1f}" y="{y + (pl.D - y1) * kw:.1f}" width="{(x1 - x0) * kw:.1f}" height="{(y1 - y0) * kw:.1f}" '
                       f'fill="#f4f1ec" stroke="{INK}" stroke-width="0.4"/>')
        y += pl.D * kw + 10
    tbg.append(f'<text x="{tb + 10}" y="{y + 6}" font-size="7" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">REVISIONS</text>')
    for i, (rv, note) in enumerate((("NO.", "NOTE"), ("01", "Issued for client review"))):
        tbg.append(f'<text x="{tb + 10}" y="{y + 18 + i * 11}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">{rv}</text>'
                   f'<text x="{tb + 34}" y="{y + 18 + i * 11}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">{note}</text>')
    tbg.append(f'<text x="{tb + 10}" y="{H - 34:.0f}" font-size="5.5" fill="#8a857c" font-family="Arial, sans-serif">Drafted by ARCHITECT AI. Verify all dimensions on site.</text>')
    parts.append("".join(tbg))
    x_off += 200
    W = x_off
    nx, ny = W - 30, H - 60  # north point (plan north is up), inside the title block
    north = (f'<circle cx="{nx}" cy="{ny}" r="11" fill="none" stroke="{INK}" stroke-width="0.8"/>'
             f'<path d="M{nx},{ny - 11} L{nx + 4},{ny + 6} L{nx},{ny + 2} L{nx - 4},{ny + 6} Z" fill="{INK}"/>'
             f'<text x="{nx}" y="{ny - 14}" font-size="8" text-anchor="middle" font-family="Arial, sans-serif" font-weight="bold" fill="{INK}">N</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(parts)}{north}</svg>')


def run(folder, text, ai=False, selected=None, out_dir=None, model=None, floor=0, ops=None):
    """Edit the bundle in `folder`; when anything was applied, the next version is saved to `out_dir` (default: a
    v<n> folder beside it) with before / after previews. Returns what the panel shows."""
    bundle = load(folder)
    floor = max(0, min(int(floor or 0), len(bundle["floors"]) - 1))
    r = edit(bundle, text, ai=ai, selected=selected, history=bundle.get("log", []), model=model, floor=floor, ops_in=ops)
    res = {k: r[k] for k in ("applied", "refused", "questions", "changed", "ops")} | {"version": bundle.get("version", 1)}
    if not r["applied"]:
        return res
    nb = r["bundle"]
    out_dir = out_dir or os.path.join(os.path.dirname(folder.rstrip("/\\")) if os.path.basename(folder.rstrip("/\\")).startswith("v") else folder,
                                      f"v{nb['version']}")
    nb["parent"] = os.path.abspath(folder)
    paths = save(nb, out_dir)
    before_svg = os.path.join(out_dir, "before.svg")
    with open(before_svg, "w", encoding="utf-8") as f:
        f.write(svg([Plan.from_dict(fl["plan"]) for fl in bundle["floors"]], [fl["name"] for fl in bundle["floors"]], highlight=r["changed"], stair=bundle.get("stair")))
    with open(paths["svg"], "w", encoding="utf-8") as f:
        f.write(svg([Plan.from_dict(fl["plan"]) for fl in nb["floors"]], [fl["name"] for fl in nb["floors"]], highlight=r["changed"], stair=nb.get("stair")))
    with open(before_svg, encoding="utf-8") as f:
        b_txt = f.read()
    with open(paths["svg"], encoding="utf-8") as f:
        a_txt = f.read()
    fl_ = nb["floors"][floor]
    q_ = Plan.from_dict(fl_["plan"])
    ox_, oy_ = fl_.get("origin") or (0, 0)
    res["furniture_only"] = all(o.get("op") == "furniture" for o in r["ops"])  # AI6-M6: only these rooms need rebuilding
    res["changed_rects"] = [{"floor": floor, "room": c, "rect": [q_.rect(c)[0] + ox_, q_.rect(c)[1] + oy_, q_.rect(c)[2] + ox_, q_.rect(c)[3] + oy_]}
                            for c in r["changed"] if c in q_.rooms]
    from . import project as PR  # AI6: what the change reaches across the house
    res["impact"] = PR.impact(PR.build({}, nb), [f"{floor}:{r}" for r in r["changed"]])
    return res | {"version": nb["version"], "folder": out_dir, "dump_path": paths["dump_path"], "profile_path": paths["profile_path"],
                  "before_svg": before_svg, "after_svg": paths["svg"], "before_svg_text": b_txt, "after_svg_text": a_txt, "compare": compare(bundle, nb),
                  "checks": paths["checks_list"], "rooms": paths["rooms"]}
