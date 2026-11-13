"""CI-001 checklist 2e: a typical floor of two flats mirrored about a stair and lift core.

The flat is drawn once by the planner (every gate passed on its own), then placed twice, the second mirrored, either
side of a core: a lift lobby across the front of the core that both front doors open onto, the lift and a U-dogleg stair
behind it. Behind the core, between the two flats' inner walls, an open court lights the rooms on those walls.
The combined plate is a drawing and a model input; each flat keeps its own checks, the core has its own.
"""

from . import planner as N
from .rect_plan import Plan

CORE_STAIR = (2700, 3600)  # a U dogleg: two 1.2 m flights, 280 mm goings, a 1.2 m landing (clear)
CORE_LIFT = (1800, 2100)   # a 6-8 person lift car in its shaft
WALL = 150
COURT_MIN = 3000           # an inner court lighting habitable rooms: at least 3 m clear (NBC inner courtyard)


class Unsupported(Exception):
    pass


def _shift(p, dx, pre):
    """Every element of `p` moved east by dx, its room ids prefixed (A_, B_)."""
    q = lambda r: r if r == "OUT" else pre + r  # noqa: E731
    rooms = {pre + r: v[:3] + (v[3] + dx, v[4], v[5] + dx, v[6]) for r, v in p.rooms.items()}
    doors = [(pre + i, q(a), q(b), x + dx, y, w) for i, a, b, x, y, w in p.doors]
    passages = [(q(a), q(b), x0 + dx, y0, x1 + dx, y1) for a, b, x0, y0, x1, y1 in p.passages]
    windows = [(q(r), x + dx, y, w, s, h) for r, x, y, w, s, h in p.windows]
    furniture = [(b, x0 + dx, y0, x1 + dx, y1, rot) for b, x0, y0, x1, y1, rot in p.furniture]
    shafts = [(q(r), x0 + dx, y0, x1 + dx, y1) for r, x0, y0, x1, y1 in p.shafts]
    balconies = [(q(r), s, a + dx, b + dx, d) for r, s, a, b, d in p.balconies]
    columns = [(x + dx, y) for x, y in p.columns]
    return rooms, doors, passages, windows, furniture, shafts, balconies, columns


def plate(prog, name="Typical floor"):
    """{"plan": the combined floor, "flats": [flat A, flat B], "core": {...}, "report": {...}}: the stair along the core
    or across it, whichever keeps every room lit (a shallower core leaves a deeper court)."""
    alts = N.alternatives(prog)
    if not alts or not alts[0][0]["gates_passed"]:
        raise Unsupported("the flat itself does not pass its gates")
    rep, p = alts[0]
    ent = next(d for d in p.doors if d[0] == "D-ENT")
    if ent[3] == p.W:
        p = p.mirrored()
        ent = next(d for d in p.doors if d[0] == "D-ENT")
    if ent[3] != 0:
        raise Unsupported("the flat's front door is not on a side wall: no side core to open onto")
    best = None
    for across in (False, True):
        r = _plate(p, ent, rep, name, across)
        if r["report"]["core_passed"]:
            return r
        best = best or r
    return best


def _plate(p, ent, rep, name, across):
    b, a = p, p.mirrored()  # B: front door on its west wall; A: mirrored, front door on its east wall
    fy0, fy1 = b.rect("FOY")[1], b.rect("FOY")[3]
    sx, sd = (CORE_STAIR[1], CORE_STAIR[0]) if across else CORE_STAIR  # the stair's width across the core, its depth
    lw, sw = CORE_LIFT[0] + WALL, sx + WALL
    Wc = max(lw + sw, COURT_MIN + WALL)
    yl = max(fy1, ent[4] + ent[5] / 2 + 600, 2400)  # the lobby across the front of the core, past both front doors
    ys = yl + max(sd, CORE_LIFT[1]) + WALL
    xA, xC, xB = 0, a.W, a.W + Wc
    rooms, doors, passages, windows, furniture, shafts, balconies, columns = {}, [], [], [], [], [], [], []
    for flat, dx, pre in ((a, xA, "A_"), (b, xB, "B_")):
        for acc, part in zip((rooms, doors, passages, windows, furniture, shafts, balconies, columns), _shift(flat, dx, pre)):
            acc.update(part) if isinstance(acc, dict) else acc.extend(part)
    rooms["CLB"] = ("Lift lobby", "hall", "public", xC, 0, xC + Wc, yl)
    rooms["LFT"] = ("Lift", "lift", "service", xC, yl, xC + lw, ys)
    rooms["STR"] = ("Stair", "stair", "service", xC + lw, yl, xC + Wc, ys)
    # both front doors onto the lobby; the lift door and the open stair off it
    doors = [(i, "CLB" if a_ == "OUT" and i.endswith("D-ENT") else a_, b_, x, y, w) for i, a_, b_, x, y, w in doors]
    doors.append(("D-LFT", "CLB", "LFT", xC + lw / 2, yl, 900))
    passages.append(("CLB", "STR", xC + lw + 150, yl, xC + Wc - 150, yl))
    windows.append(("STR", xC + lw + sw / 2, ys, 900, 900, 2100))  # the stair lit and vented from the court
    windows.append(("CLB", xC + Wc / 2, 0, min(1800, Wc - 900), 900, 2400))  # the lobby on the front facade
    W, D = xB + b.W, max(a.D, b.D)
    if D - ys < COURT_MIN:  # too shallow for a court: the core runs the full depth, the rest a services store
        rooms["CST"] = ("Core store and ducts", "pantry", "service", xC, ys, xC + Wc, D)
        windows = [w for w in windows if w[0] != "STR"]
        ys = D
    # windows on the flats' inner walls survive only where they face the open court behind the core
    inner = {xC, xB}
    windows = [w for w in windows if not (w[1] in inner and w[2] - w[3] / 2 < ys)]
    combined = Plan(name, W, D, rooms, doors, passages, windows, columns=columns, shafts=shafts, furniture=furniture,
                    blocks=p.blocks, balconies=balconies)
    court = (xC, ys, xC + Wc, D) if D - ys >= COURT_MIN else None
    lit = {w[0] for w in windows}
    dark = [r for r, v in rooms.items() if v[1] in ("bedroom", "living", "dining", "kitchen", "study") and r not in lit]
    core = {"lobby": rooms["CLB"][3:], "stair": rooms["STR"][3:], "lift": rooms["LFT"][3:], "court": court}
    checks = [
        ("both front doors open onto the lift lobby", sum(1 for d in doors if d[1] == "CLB" and d[0].endswith("D-ENT")) == 2, ""),
        ("lift lobby >= 2.0 m clear in front of the lift", yl - WALL >= 2000, f"{yl - WALL} mm"),
        ("stair flights >= 1.2 m clear (U dogleg 2.7 x 3.6 m)", Wc - lw - WALL >= sx and ys - yl - WALL >= sd, f"{Wc - lw - WALL} x {ys - yl - WALL} mm"),
        ("every habitable room keeps a window (the core covers none it needs)", not dark, f"{dark}"),
        ("no window on a wall the core covers", not [w for w in windows if w[1] in inner and w[2] - w[3] / 2 < ys], ""),
    ]
    report = {"stair": "across the core" if across else "along the core", "flat": rep["title"], "flat_gates_passed": rep["gates_passed"], "flats": 2, "footprint_mm": [W, D],
              "core_checks": checks, "core_passed": all(ok for _, ok, _ in checks),
              "flat_checks_failing": [n for n, ok, _ in p.checks("FOY") if not ok]}
    return {"plan": combined, "flats": [a, b], "core": core, "report": report}
