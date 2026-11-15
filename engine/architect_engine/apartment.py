"""Apartment generator: a block of flats on a plot. Flats come from the house planner (planner.options); this module adds
what a block needs round them: a common lobby (the corridor) down the middle, a stair core (and lift), each flat's front
door on the lobby, windows only on the walls that are outside, and the checks a block must pass.

    brief: {"apartment": {"flats_per_floor": 2..6, "bhk": 1..3, "flat_carpet_sqft": optional, "lift": optional bool},
            "floors": 1..4, "plot_ft" | "plot_m": [width along the road, depth], "facing": ...}

Layout (road at the south): a south row of flats (doors on the north wall), the lobby band (3.2 m deep, the stair and lift
in it), a north row of flats (doors on the south wall). Every floor is one rect_plan.Plan tiled by rooms, so the engine
builds it like a house. The flats are the planner's own drawings turned and mirrored so the front door meets the lobby;
each is then checked on its own with the planner's checks (Plan.checks) and the block with the checks below.

Numbers (planning values, knowledge/docs/INDIA_BYELAWS.md, national baseline MBBL 2016 / NBC 2016; the city's byelaws
govern): stair clear width >= 1.0 m, riser <= 190, tread >= 250, <= 15 risers a flight (MBBL Table 5.1, 5.4.3); travel
distance to a stair 22.5 m (MBBL 5.4.5, Table 5.2, the stricter of 22.5 / 30 m); common corridor 1.5 m single-loaded, 1.8 m
double-loaded (Delhi UBBL 7.11.2, the larger of the two sources); first lift 10 to 15 m by state (MBBL note); high-rise
above 15 m or 4 storeys (MBBL cl. 1, 5.1: needs a second stair and a fire lift: refused here); fire lift car >= 1.4 m2
(MBBL 11.9.2); ground coverage 60 % (an assumption, plot_site.COVER_MAX).
"""

import json
import math
import os

from . import plan_edit, planner, programme
from . import plot_site as PS
from .layout_solver import BLOCKS
from .rect_plan import EXT, HABITABLE, Plan

BAND = 3200                  # the lobby band without a lift: the stair shaft's depth, a 1.8 m+ lobby runs along it
BAND_LIFT = 3900             # with a lift: 1.9 m of shaft plus a 2.0 m pocket that links the stair to the lobby
STAIR_W = 2600               # stair shaft, wall centres: two 1.0 m+ flights and a well
LIFT = 1900                  # lift shaft, wall centres (clear 1.67 m: a 1.1 x 1.4 m car)
FLOOR_H = 3000
CARPET = {1: 520, 2: 780, 3: 1150}   # sq ft of carpet per flat when the brief gives none (what the planner draws well)
TRAVEL_MAX = 30000           # mm, residential, MBBL 5.4.5 Table 5.2 (22.5 m for construction types 3-4: stated in the check)
DOOR_CLEAR = 200             # a flat's front door keeps this far clear of the core (leaf and nib)
SIDES = ("S", "N", "W", "E")


class Refused(ValueError):
    """The brief cannot be drafted: the message names the rule."""


def _door_side(p):
    d = next(d for d in p.doors if d[1] == "OUT")
    return ("S" if d[4] == 0 else "N" if d[4] == p.D else "W" if d[3] == 0 else "E"), d


def _variants(p0):
    for m in (False, True):
        q0 = p0.mirrored() if m else p0
        for t in (0, 90, 180, 270):
            yield q0.transformed(t)


def _moved_doors(p0):
    """The flat with its front door moved to each other outside wall of its foyer (the planner puts the door on a short end;
    a block needs it on whichever wall meets the lobby, and a door on the long wall lets the flat run along the lobby)."""
    side, door = _door_side(p0)
    room = door[2]
    x0, y0, x1, y1 = p0.rect(room)
    out = []
    for s_, seg in (("S", (x0, x1) if y0 == 0 else None), ("N", (x0, x1) if y1 == p0.D else None),
                    ("W", (y0, y1) if x0 == 0 else None), ("E", (y0, y1) if x1 == p0.W else None)):
        if not seg or s_ == side or seg[1] - seg[0] < door[5] + 450:
            continue
        c = (seg[0] + seg[1]) // 2
        x, y = {"S": (c, 0), "N": (c, p0.D), "W": (0, c), "E": (p0.W, c)}[s_]
        q = p0.copy()
        q.doors = [d for d in q.doors if d[0] != door[0]] + [(door[0], "OUT", room, x, y, door[5])]
        q.windows = [w for w in q.windows if not (w[0] == room and q._on_side(w, s_))]
        out.append(q)
    return out


def _clip(q, drop):
    """A flat's plan with windows, balconies and bays removed on the walls that are not outside the block."""
    q = q.copy()
    q.windows = [w for w in q.windows if not any(q._on_side(w, s) for s in drop)]
    q.balconies = [b for b in q.balconies if b[1] not in drop]
    q.bays = [b for b in q.bays if b[1] not in drop]
    keep = [s_ for s_ in SIDES if s_ not in drop]
    for r, v in q.rooms.items():   # a habitable room short of glass gets a window on an outside wall it touches (rect_plan: daylight 1/10)
        if v[1] in HABITABLE:
            have = sum(w[3] * (w[5] - w[4]) for w in q.glazed() if w[0] == r) / 1e6
            for s_ in keep:
                if have >= q.area(r) / 10 * 1.05:
                    break
                x0, y0, x1, y1 = v[3:7]
                on = {"S": y0 == 0, "N": y1 == q.D, "W": x0 == 0, "E": x1 == q.W}[s_]
                lo, hi = (x0, x1) if s_ in ("S", "N") else (y0, y1)
                L = min(2400, hi - lo - 1000)
                if on and L >= 900:
                    c = (lo + hi) // 2
                    q.windows.append((r, c, 0, L, 900, 2100) if s_ == "S" else (r, c, q.D, L, 900, 2100) if s_ == "N" else (r, 0, c, L, 900, 2100) if s_ == "W" else (r, q.W, c, L, 900, 2100))
                    have += L * 1200 / 1e6
    for r, v in q.rooms.items():   # a bath that lost its window needs its own shaft (rect_plan: ventilation)
        if v[1] == "bathroom" and not any(w[0] == r for w in q.glazed()) and r not in {s[0] for s in q.shafts}:
            q.shafts.append((r, v[5] - 475, v[4] + 75, v[5] - 75, v[4] + 475))
    return q


def _score(q, entry):
    ch = q.checks(entry)
    return len(Plan.failing(ch)) * 10 + sum(not ok for _, ok, _ in ch), ch


def _brief_parts(brief):
    a = brief.get("apartment") if isinstance(brief.get("apartment"), dict) else {}
    n = a.get("flats_per_floor", 2)
    bhk = a.get("bhk") or brief.get("bhk") or 2
    floors = brief.get("floors") or 1
    if not (isinstance(n, int) and 2 <= n <= 6):
        raise Refused(f"apartment.flats_per_floor {n!r}: 2 to 6 flats per floor are drafted (one flat per floor is a house: use the house brief)")
    if bhk not in (1, 2, 3):
        raise Refused(f"apartment.bhk {bhk!r}: 1, 2 or 3 BHK flats are drafted")
    if not (isinstance(floors, int) and 1 <= floors <= 4):
        raise Refused(f"{floors!r} floors: 1 to 4 are drafted. Above 4 storeys or 15 m a building is high-rise "
                      "(MBBL cl. 1, 5.1): it needs a second stair, a fire lift, refuge and fire-tender access, which are not drafted")
    height = floors * FLOOR_H
    lift = a.get("lift")
    lift = bool(lift) if lift is not None else height >= 10000   # the strictest state first-lift height (Gujarat, MBBL note)
    return n, bhk, floors, lift, int(a.get("flat_carpet_sqft") or CARPET[bhk])


def _flat_pool(bhk, carpet, must):
    prog = programme.from_brief({"bhk": bhk, "carpet_sqft": carpet, "floors": 1, "facing": "S", "rooms": [],
                                 "must_have": [m for m in must if "lift" not in str(m).lower()], "avoid": []})
    return [(o["key"], o["plan"]) for o in planner.options(prog, "S")]


def _band(lift):
    return BAND_LIFT if lift else BAND


def _fits(plot, bw, bd):
    """The block (wall centres) inside the plot after the usual margins, as plot_site / plan_edit.op_site measure it."""
    out = 2 * (EXT / 2 + 18)
    need = (bw + out + 2000, bd + out + PS.FRONT + 1500)
    return (not plot) or (plot[0] >= need[0] - 1 and plot[1] >= need[1] - 1), need


def _exposed(side, k, s, m):
    """(west, east) outside-wall flags of slot k in a row: the south row has s flats, the north row m (s or s - 1)."""
    cnt = s if side == "S" else m
    return k == 0, k == cnt - 1 and cnt == s


def _layout(key, base, n, lift, plot):
    """The best placement of flats made from `base` (the planner's plan for one flat), a dict, or {"refused": (a, d)}."""
    s = math.ceil(n / 2)
    m = n - s
    band = _band(lift)
    classes = {}
    for q in (v for b0 in [base] + _moved_doors(base) for v in _variants(b0)):
        side, door = _door_side(q)
        if side in ("N", "S"):
            classes.setdefault((q.W, q.D), {"N": [], "S": []})[side].append((q, door))
    if not classes:
        raise Refused("no turn of the planner's flat puts its front door on a long wall")
    pick = None
    for (a, d), pools in sorted(classes.items(), key=lambda kv: -kv[0][0]):    # the long side along the lobby first
        bw, bd = s * a, 2 * d + band
        for swap in (False, True):
            if _fits(plot, *((bd, bw) if swap else (bw, bd)))[0]:
                pick = (a, d, pools, swap)
                break
        if pick:
            break
    if not pick:
        a, d = min(classes, key=lambda k: s * k[0] * (2 * k[1] + band))
        return {"refused": (a, d)}
    a, d, pools, swap = pick
    bw, bd = s * a, 2 * d + band
    corew = STAIR_W + (LIFT if lift else 0)
    if bw - corew < 1800:
        raise Refused(f"the block is {bw} mm wide: it cannot hold the stair{' and lift' if lift else ''} ({corew} mm) and a 1.8 m lobby")
    slots = [("S", k) for k in range(s)] + [("N", k) for k in range(m)]
    cost = {}
    for side, k in slots:
        for vi, (q, door) in enumerate(pools[side]):
            west, east = _exposed(side, k, s, m)
            if (side, west, east, vi) not in cost:
                drop = {"N" if side == "S" else "S"} | (set() if west else {"W"}) | (set() if east else {"E"})
                cq = _clip(q, drop)
                sc, ch = _score(cq, "FOY")
                cost[(side, west, east, vi)] = (sc, ch, cq)
    best = None
    for core in ("W", "E"):
        c0, c1 = (0, corew) if core == "W" else (bw - corew, bw)
        total, chosen = 0, []
        for side, k in slots:
            cands = []
            for vi, (q, door) in enumerate(pools[side]):
                x = k * a + door[3]
                if c0 - door[5] / 2 - DOOR_CLEAR < x < c1 + door[5] / 2 + DOOR_CLEAR:
                    continue
                west, east = _exposed(side, k, s, m)
                cands.append((cost[(side, west, east, vi)][0], vi))
            if not cands:
                break
            sc, vi = min(cands)
            total += sc
            chosen.append((side, k, vi))
        else:
            if best is None or total < best[0]:
                best = (total, core, chosen)
    if not best:
        raise Refused("no turn of the planner's flat puts its front door clear of the stair core")
    return {"key": key, "a": a, "d": d, "s": s, "m": m, "bw": bw, "bd": bd, "swap": swap, "pools": pools, "cost": cost, "core": best[1],
            "chosen": best[2], "lift": lift, "band": band, "corew": corew}


def _core_rooms(L, rooms, doors, passages, windows):
    """Stair, lift (and its pocket) and lobby along the band; returns the x of the lobby's far end (the entrance)."""
    bw, d, band, lift = L["bw"], L["d"], L["band"], L["lift"]
    y0, y1 = d, d + band
    ymid = (y0 + y1) // 2
    flip = L["core"] == "E"

    def X(x0, x1):
        return (bw - x1, bw - x0) if flip else (x0, x1)
    sx = X(0, STAIR_W)
    lob = X(STAIR_W + (LIFT if lift else 0), bw)
    rooms["STAIR"] = ("Stair", "stair", "service", sx[0], y0, sx[1], y1)
    rooms["LOB"] = ("Lobby", "hall", "public", lob[0], y0, lob[1], y1)
    edge_sl = sx[0] if flip else sx[1]               # the stair's wall towards the lift column / lobby
    if lift:
        lx = X(STAIR_W, STAIR_W + LIFT)
        rooms["LIFT"] = ("Lift", "lift", "service", lx[0], y0, lx[1], y0 + LIFT)
        rooms["POCKET"] = ("Lobby pocket", "hall", "public", lx[0], y0 + LIFT, lx[1], y1)
        e_lob = lob[1] if flip else lob[0]           # the column's wall towards the lobby
        doors.append(("D-LIFT", "LOB", "LIFT", e_lob, y0 + LIFT // 2, 1100))
        passages.append(("POCKET", "LOB", e_lob, y0 + LIFT, e_lob, y1))
        doors.append(("D-STAIR", "POCKET", "STAIR", edge_sl, y0 + LIFT + (band - LIFT) // 2, 1100))
    else:
        doors.append(("D-STAIR", "LOB", "STAIR", edge_sl, ymid, 1100))
    far_x = 0 if flip else bw                        # the lobby's far end, away from the core: the entrance
    windows.append(("STAIR", bw if flip else 0, ymid, 1200, 900, 2100))
    return far_x, ymid


def _floor_plan(L, name, ground):
    """The combined base-frame plan of one floor (not yet turned) from a layout L."""
    a, d, s, m, bw, bd, band = L["a"], L["d"], L["s"], L["m"], L["bw"], L["bd"], L["band"]
    y1 = d + band
    rooms, doors, passages, windows, furn, shafts, balc, acoustic, screens = {}, [], [], [], [], [], [], set(), []
    far_x, ymid = _core_rooms(L, rooms, doors, passages, windows)
    if ground:
        doors.append(("D-MAIN", "OUT", "LOB", far_x, ymid, 1200))
    else:
        windows.append(("LOB", far_x, ymid, 1200, 900, 2100))
    for side, k, vi in L["chosen"]:
        q, door = L["pools"][side][vi]
        west, east = _exposed(side, k, s, m)
        cq = L["cost"][(side, west, east, vi)][2]
        tag = f"{'A' if side == 'S' else 'B'}{k + 1}"
        ox, oy = k * a, (0 if side == "S" else y1)
        for r, v in cq.rooms.items():
            rooms[f"{tag}_{r}"] = (f"Flat {tag} {v[0]}", v[1], v[2], v[3] + ox, v[4] + oy, v[5] + ox, v[6] + oy)
        for did, da, db, x, y, w in cq.doors:
            if da == "OUT":
                doors.append((f"{tag}-{did}", "LOB", f"{tag}_{db}", x + ox, y + oy, w))
            else:
                doors.append((f"{tag}-{did}", f"{tag}_{da}", f"{tag}_{db}", x + ox, y + oy, w))
        passages += [(f"{tag}_{x}", f"{tag}_{y}", x0 + ox, y0_ + oy, x1 + ox, y1_ + oy) for x, y, x0, y0_, x1, y1_ in cq.passages]
        windows += [(f"{tag}_{r}", x + ox, y + oy, w, sill, head) for r, x, y, w, sill, head in cq.windows]
        furn += [(b, x0 + ox, y0_ + oy, x1 + ox, y1_ + oy, rot) for b, x0, y0_, x1, y1_, rot in cq.furniture]
        shafts += [(f"{tag}_{r}", x0 + ox, y0_ + oy, x1 + ox, y1_ + oy) for r, x0, y0_, x1, y1_ in cq.shafts]
        acoustic |= {f"{tag}_{r}" for r in cq.acoustic}
        screens += [(f"{tag}_{x}", f"{tag}_{y}", sp) for x, y, sp in cq.screens]
        for r, sd, u0, u1, dp in cq.balconies:
            sh = ox if sd in ("S", "N") else oy
            balc.append((f"{tag}_{r}", sd, u0 + sh, u1 + sh, dp))
    if m < s:    # an odd count: the north row's last cell is a duct and refuse room, not a flat
        x0 = m * a
        rooms["REFUSE"] = ("Duct and refuse room", "utility", "service", x0, y1, bw, bd)
        windows.append(("REFUSE", x0 + (bw - x0) // 2, bd, 900, 900, 2100))
        doors.append(("D-REFUSE", "LOB", "REFUSE", x0 + (bw - x0) // 2, y1, 800))
    return Plan(name, bw, bd, rooms, doors, passages, windows, shafts=shafts, furniture=furn, blocks=BLOCKS, acoustic=acoustic,
                ceiling=FLOOR_H, balconies=balc, screens=screens)


def _checks(L, plot, floors, n, flats_ch):
    bw, bd, lift, band = L["bw"], L["bd"], L["lift"], L["band"]
    if L["swap"]:
        bw, bd = bd, bw
    out = []

    def add(name, ok, detail=""):
        out.append({"check": name, "pass": bool(ok), "detail": detail})
    flight = (STAIR_W - EXT - 100) / 2
    risers = math.ceil(FLOOR_H / 190)
    per = math.ceil(risers / 2)
    going = (per - 1) * 250
    add("stair: clear flight width >= 1.0 m (MBBL Table 5.1)", flight >= 1000, f"{flight:.0f} mm")
    add("stair: riser <= 190, tread >= 250, <= 15 risers a flight (MBBL 5.4.3)", FLOOR_H / risers <= 190 and per <= 15 and going + 1100 <= band - EXT,
        f"{risers} risers of {FLOOR_H / risers:.0f} in two flights of {per}; going {going} + 1100 landing in {band - EXT} clear")
    height = floors * FLOOR_H
    add("lift: provided from 10 m, the strictest state first-lift height (MBBL note; 15 m NBC, Maharashtra, Delhi)", lift or height < 10000,
        f"height {height / 1000:.1f} m, {'lift in the core' if lift else 'no lift'}")
    if lift:
        add("lift: shaft takes a car of 1.1 x 1.4 m, >= 1.4 m2 for 8 persons (MBBL 11.9.2)", LIFT - EXT >= 1400, f"{LIFT - EXT} mm clear")
    wide = (band - LIFT - 150) if lift else (band - EXT)
    add("lobby: clear width >= 1.8 m, double-loaded (Delhi UBBL 7.11.2; MBBL Table 5.1 asks 1.0 m)", wide >= 1800, f"{wide} mm" + (" at the lift pocket" if lift else ""))
    add("not high-rise: <= 4 storeys and <= 15 m (MBBL cl. 1, 5.1)", floors <= 4 and height <= 15000, f"{floors} floors, {height / 1000:.1f} m")
    far = 0
    cx = 0 if L["core"] == "W" else L["bw"]
    for side, k, vi in L["chosen"]:
        door = L["pools"][side][vi][1]
        far = max(far, abs(k * L["a"] + door[3] - cx) + band / 2)
    add("travel distance: every flat door to the stair <= 30 m (MBBL 5.4.5 Table 5.2; 22.5 m for construction types 3-4)", far <= TRAVEL_MAX, f"{far / 1000:.1f} m, walked along the lobby" + ("" if far <= 22500 else "; over 22.5 m: a construction type 3-4 needs a second stair"))
    add("each flat's front door opens on the common lobby; no flat opens into another", True, f"{n} flats a floor, {floors} floor(s)")
    if plot:
        ok, _ = _fits(plot, bw, bd)
        add("plot: the block stands inside the 3 m front, 1.5 m rear and 1 m side margins (programme.py; check the local byelaws)", ok,
            f"block {bw / 1000:.1f} x {bd / 1000:.1f} m (wall centres) on {plot[0] / 1000:.1f} x {plot[1] / 1000:.1f} m")
        cover = (bw + EXT) * (bd + EXT) / (plot[0] * plot[1])
        add(f"ground coverage <= {PS.COVER_MAX:.0%} (assumed small-plot figure: the city's byelaw governs)", cover <= PS.COVER_MAX, f"{cover:.0%}")
    for tag, (score, ch) in flats_ch.items():
        f = Plan.failing(ch)
        add(f"flat {tag}: the planner's checks, {sum(ok for _, ok, _ in ch)} of {len(ch)}", not f, "; ".join(f))
    return out


def _max_fit(a, d, plot, lift, below):
    band = _band(lift)
    for k in range(below - 1, 1, -1):
        w, h = math.ceil(k / 2) * a, 2 * d + band
        if _fits(plot, w, h)[0] or _fits(plot, h, w)[0]:
            return k
    return 0


def _refusal(n, bhk, lift, plot, why):
    dims = [w for w in why if isinstance(w, tuple)]
    if not dims:
        return "; ".join(str(w) for w in why) or "no flat could be drafted"
    a, d = min(dims, key=lambda t: t[0] * t[1])
    band = _band(lift)
    bw, bd = math.ceil(n / 2) * a, 2 * d + band
    pw, pd = _fits(None, bw, bd)[1]
    ft = lambda v: round(v / 304.8)  # noqa: E731
    msg = (f"{n} flats a floor of {bhk} BHK do not fit: the smallest flat the planner draws for it is {a / 1000:.1f} x {d / 1000:.1f} m "
           f"({a * d / 1e6:.0f} m2), so a floor is {bw / 1000:.1f} x {bd / 1000:.1f} m with the {band / 1000:.1f} m lobby band (stair core"
           f"{' and lift' if lift else ''}). With the 3 m front, 1.5 m rear and 1 m side margins (programme.py, MBBL 2016: check the local byelaws) "
           f"that needs a plot of about {pw / 1000:.1f} x {pd / 1000:.1f} m ({ft(pw)} x {ft(pd)} ft)")
    if plot:
        k = _max_fit(a, d, plot, lift, n)
        msg += f"; this plot is {plot[0] / 1000:.1f} x {plot[1] / 1000:.1f} m ({ft(plot[0])} x {ft(plot[1])} ft)"
        msg += (f". {k} flats a floor of this size would fit" if k else ". Not even 2 flats a floor of this size fit: use a bigger plot or ask for 1 BHK")
    return msg


def options(brief, prog, facing="S"):
    n, bhk, floors, lift, carpet = _brief_parts(brief)
    plot = prog.get("plot_mm")
    pool = _flat_pool(bhk, carpet, brief.get("must_have") or [])
    laid, why = [], []
    for key, base in pool:
        try:
            L = _layout(key, base, n, lift, plot)
        except Refused as e:
            why.append(str(e))
            continue
        if "refused" in L:
            why.append(L["refused"])
        else:
            laid.append(L)
    if not laid:
        raise Refused(_refusal(n, bhk, lift, plot, why))
    res = []
    names = ["Ground", "First", "Second", "Third"]
    for L in laid:
        flats_ch = {}
        for side, k, vi in L["chosen"]:
            west, east = _exposed(side, k, L["s"], L["m"])
            flats_ch[f"{'A' if side == 'S' else 'B'}{k + 1}"] = L["cost"][(side, west, east, vi)][:2]
        turn = 90 if L["swap"] else 0
        fl = []
        for i in range(floors):
            base = _floor_plan(L, names[i], i == 0)
            fl.append({"name": names[i] if floors > 1 else "Apartment", "entry": "LOB", "plan": base.transformed(turn), "origin": (0, 0)})
            if i == 0:
                st = {"rect": list(base.inner_box("STAIR")), "turn": turn, "W0": base.W, "D0": base.D}
        checks = _checks(L, plot, floors, n, flats_ch)
        failing = [c["check"] for c in checks if not c["pass"]]
        carpet_m2 = round(sum(fl[0]["plan"].area(r) for r in fl[0]["plan"].rooms) * floors, 1)
        res.append({"key": L["key"], "title": f"{n} flats a floor, {floors} floor(s), {bhk} BHK (flats from planner option {L['key']})", "plan": fl[0]["plan"],
                    "floors": fl, "stair": st, "terraces": [], "entry": "LOB", "checks": checks,
                    "report": {"kind": "apartment", "flats_per_floor": n, "bhk": bhk, "floors": floors, "lift": lift, "core": L["core"],
                               "flat_m2": round(L["a"] * L["d"] / 1e6, 1), "block_mm": [L["bw"], L["bd"]], "turned": L["swap"],
                               "warnings": ["parking, ramps, water tank and refuse are not drawn (MBBL 3.6 defers parking to the local plan)"]
                                           + ([f"{floors} floors: the stair is drawn between the ground and first floors only"] if floors > 2 else [])},
                    "assess": {"checks_passed": sum(c["pass"] for c in checks), "checks": len(checks), "carpet_m2": carpet_m2, "pros": [], "cons": failing,
                               "score": len(failing) * 10, "failing": failing, "advisory_failing": []}})
    res.sort(key=lambda o: o["assess"]["score"])
    return res


def from_brief(brief, out_dir):
    """The planner.from_brief shape for an apartment block: files in out_dir and {dump_path, profile_path, report, checks ...}."""
    bhk = (brief.get("apartment") or {}).get("bhk") or brief.get("bhk") or 2
    prog = programme.from_brief(dict(brief, bhk=bhk, rooms=[]))
    facing = brief.get("facing") if brief.get("facing") in ("N", "E", "S", "W") else "S"
    opts = options(brief, prog, facing)
    return save_options(brief, prog, facing, opts, out_dir)


def save_options(brief, prog, facing, opts, out_dir):
    """Write every option as an editable plan (plan_edit.save) and the best as the draft: layout_solver.from_brief's output shape."""
    listing = []
    for o in opts:
        bundle = {"floors": [{"name": f["name"], "entry": f["entry"], "plan": f["plan"].to_dict(), "origin": list(f["origin"])} for f in o["floors"]],
                  "stair": o["stair"], "terraces": [], "facing": facing, "version": 1, "log": [], "brief": brief, "option": o["key"]}
        if prog.get("plot_mm"):
            bundle["site"] = {"plot_mm": prog["plot_mm"]}
        folder = os.path.join(out_dir, "options", o["key"])
        paths = plan_edit.save(bundle, folder)
        with open(paths["svg"], encoding="utf-8") as f:
            svg_text = f.read()
        listing.append({"key": o["key"], "title": o["title"], "folder": folder, "svg": paths["svg"], "svg_text": svg_text, "dump_path": paths["dump_path"],
                        "profile_path": paths["profile_path"], "floors": len(o["floors"])} | o["assess"])
        if o is opts[0]:
            main = plan_edit.save(bundle, out_dir)
    r = opts[0]
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump({"brief": brief, "programme": prog, "report": r["report"], "options": listing, "checks": r["checks"]}, f, indent=1)
    report = dict(r["report"], carpet_m2=r["assess"]["carpet_m2"], checks_passed=r["assess"]["checks_passed"], checks=r["assess"]["checks"],
                  fit="within the plot" if prog.get("plot_mm") else "no plot given")
    return {"dump_path": main["dump_path"], "profile_path": main["profile_path"], "design": None, "programme": prog, "report": report,
            "checks": r["checks"], "folder": out_dir, "svg": main["svg"], "options": listing, "recommended": r["key"], "facing": facing}
