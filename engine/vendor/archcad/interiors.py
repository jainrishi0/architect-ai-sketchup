"""Fixtures and joinery as model objects, shared by plans, elevations and schedules.

Each fixture has a plan footprint and a height band (z0..z1), so the same
object is drawn as a rectangle on plan and as a rectangle on the interior
elevation of the wall it stands against. Dimensions come from the
"interiors" section of data/standards.json.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import math

from archcad.building import Building, Rect, Room
from archcad.design_check import standards

WET = ("bathroom", "toilet")


@dataclass(frozen=True)
class Fixture:
    room: str
    kind: str          # base-unit, wall-unit, sink, hob, fridge, wc, cistern, basin, mirror, shower, wardrobe
    label: str
    rect: Rect         # plan footprint
    z0: float
    z1: float
    joinery: bool = False
    backs_onto: str = ""  # wall (N/S/E/W) the item stands against, for orientation
    note: str = ""        # why a rule was relaxed (the bed head on a window wall only when no other wall fits)


def _windows_on(b: Building, room: Room, side: str) -> list[tuple[float, float]]:
    return [o.along() for o in b.openings if o.kind == "window" and o.room == room.name and o.side == side]


def _spans_without(lo: float, hi: float, gaps: list[tuple[float, float]], margin: float = 100) -> list[tuple[float, float]]:
    spans = [(lo, hi)]
    for a, c in gaps:
        a, c = a - margin, c + margin
        nxt = []
        for s, e in spans:
            if c <= s or a >= e:
                nxt.append((s, e)); continue
            if a > s: nxt.append((s, a))
            if c < e: nxt.append((c, e))
        spans = nxt
    return [(s, e) for s, e in spans if e - s >= 300]


def work_triangle(fs: list[Fixture]) -> list[float]:
    """Sink-hob, hob-fridge and fridge-sink legs (mm) of one kitchen's fixtures.
    shortcut: measured centre to centre; NKBA measures centre-front, which
    differs by up to half a unit depth (~300 mm)."""
    c = {f.kind: (f.rect.cx, f.rect.cy) for f in fs if f.kind in ("sink", "hob", "fridge")}
    if len(c) < 3:
        return []
    return [math.dist(c["sink"], c["hob"]), math.dist(c["hob"], c["fridge"]), math.dist(c["fridge"], c["sink"])]


def triangle_shortfall(legs: list[float]) -> float:
    """How far (mm) the legs miss the NKBA leg and total limits; 0 means compliant."""
    e = standards()["ergonomics"]["kitchen"]
    lo, hi = e["work_triangle_leg_min_mm"], e["work_triangle_leg_max_mm"]
    return sum(max(0, lo - x) + max(0, x - hi) for x in legs) + max(0, sum(legs) - e["work_triangle_total_max_mm"])


def kitchen(b: Building, room: Room) -> list[Fixture]:
    return list(_kitchen(b, room))


STEP = 200  # kitchen slot pitch, mm (100 mm made layout scoring several times slower with no visible gain)


FACE = {"N": "NORTH", "S": "SOUTH", "E": "EAST", "W": "WEST"}
ADJACENT = {"N": "EW", "S": "EW", "E": "NS", "W": "NS"}


@lru_cache(maxsize=1024)  # layout scoring checks the same candidate's kitchen several times
def _kitchen(b: Building, room: Room) -> tuple[Fixture, ...]:
    """L-shaped (or, in a narrow room, single-wall) kitchen fitted to the room's own walls:

    - the counter runs on walls free of doors; the main run takes the window wall when there is one, so the sink
      sits under the window;
    - the hob goes on the counter away from the window and at least 300 mm from the sink, the fridge and any door;
    - the fridge is a tall unit at the open end of a run, the end nearest the kitchen door (first stop coming in);
    - sink, hob and fridge are searched so the work triangle meets NKBA.
    Every L (8 wall pairs) and single run (4 walls) is tried; the best-scoring one is kept."""
    from archcad.design_check import touch_across
    k = standards()["interiors"]["kitchen"]
    r, n = room.rect, room.name
    h, d = k["counter_height_mm"], k["counter_depth_mm"]
    opens = [o for o in b.openings if o.room == n or touch_across(r, o.rect)]

    def wall_of(o) -> str:  # noqa: ANN001
        q = o.rect
        return min("NSEW", key=lambda sd: {"N": abs(q.cy - r.y1), "S": abs(q.cy - r.y0), "E": abs(q.cx - r.x1), "W": abs(q.cx - r.x0)}[sd])

    doors = {sd: [o.along() for o in opens if o.kind != "window" and wall_of(o) == sd] for sd in "NSEW"}
    wins = {sd: [o.along() for o in opens if o.kind == "window" and wall_of(o) == sd] for sd in "NSEW"}
    door_pts = [(o.rect.cx, o.rect.cy) for o in opens if o.kind != "window"]

    def free_span(sd: str) -> tuple[float, float]:
        """The longest stretch of wall `sd` with no door in it."""
        lo, hi = _wall_span(r, sd)
        cuts = sorted((a_ - 150, c_ + 150) for a_, c_ in doors[sd])
        best, x = (lo, lo), lo
        for a_, c_ in cuts + [(hi, hi)]:
            if a_ - x > best[1] - best[0]:
                best = (x, min(a_, hi))
            x = max(x, c_)
        # a door close to the corner on the next wall: the run stops 1000 short, clear of the doorway
        lo_b, hi_b = best
        for end, adj in (("lo", "W" if sd in "NS" else "S"), ("hi", "E" if sd in "NS" else "N")):
            a_lo, a_hi = _wall_span(r, adj)
            near = a_lo if sd in "SW" else a_hi  # the end of the adjacent wall that meets this wall
            if any(min(abs(a_ - near), abs(c_ - near)) < d + 150 or a_ <= near <= c_ for a_, c_ in doors[adj]):
                if end == "lo" and lo_b < lo + 1000:
                    lo_b = lo + 1000
                if end == "hi" and hi_b > hi - 1000:
                    hi_b = hi - 1000
        best = (lo_b, max(lo_b, hi_b))
        return best

    def slot(sd: str, start: float, length: float, inner: float = 60, outer: float = 540) -> Rect:
        q = _against(r, sd, start, length, outer)
        return {"N": Rect(q.x0, q.y0, q.x1, q.y1 - inner), "S": Rect(q.x0, q.y0 + inner, q.x1, q.y1),
                "E": Rect(q.x0, q.y0, q.x1 - inner, q.y1), "W": Rect(q.x0 + inner, q.y0, q.x1, q.y1)}[sd]

    def over(span: tuple[float, float], items: list[tuple[float, float]], pad: float = 0) -> bool:
        return any(a_ - pad < span[1] and span[0] < c_ + pad for a_, c_ in items)

    def corner_end(sd: str, other: str) -> str:
        """Which end ('lo' / 'hi') of wall `sd` meets wall `other`."""
        return "hi" if other in "NE" else "lo"

    aisle = standards()["ergonomics"]["kitchen"]["work_aisle_one_cook_min_mm"]
    best = None
    layouts = [(w1, w2) for w1 in "NSEW" for w2 in ADJACENT[w1]] + [(w1, None) for w1 in "NSEW"]
    for w1, w2 in layouts:
        runs: dict[str, tuple[float, float]] = {w1: free_span(w1)}
        if runs[w1][1] - runs[w1][0] < 1800:
            continue
        if w2:
            lo2, hi2 = free_span(w2)
            w_lo, w_hi = _wall_span(r, w2)
            # the main run owns the corner: the second run starts a counter depth away from it
            end1 = corner_end(w1, w2)
            reaches = (runs[w1][1] >= _wall_span(r, w1)[1] - 1) if end1 == "hi" else (runs[w1][0] <= _wall_span(r, w1)[0] + 1)
            if reaches:
                if corner_end(w2, w1) == "lo":
                    lo2 = max(lo2, w_lo + d)
                else:
                    hi2 = min(hi2, w_hi - d)
            if hi2 - lo2 < 900:
                continue
            runs[w2] = (lo2, hi2)
            # the floor left between the second run and the facing wall
            clear = (r.w if w2 in "EW" else r.h) - d
            if clear < aisle:
                continue
        elif (r.h if w1 in "NS" else r.w) - d < aisle:
            continue
        # the fridge: a 700 slot at an open end of a run (not the corner where two runs meet)
        ends = []
        for sd, (lo, hi) in runs.items():
            other = next((x for x in runs if x != sd), None)
            for which, at in (("lo", lo), ("hi", hi - 700)):
                if other and which == corner_end(sd, other):
                    continue  # the corner of the L
                if hi - lo >= 700 + 900:
                    ends.append((sd, which, at))
        run_rects = [_against(r, sd, lo, hi - lo, d) for sd, (lo, hi) in runs.items()]
        for sd in "NSEW":  # fallback: a free-standing fridge at the end of a wall without a counter
            if sd not in runs:
                lo, hi = free_span(sd)
                if hi - lo >= 700:
                    ends += [(sd, "free", lo), (sd, "free", hi - 700)]
        for fsd, fwhich, fat in ends:
            fridge = slot(fsd, fat, 700, 50, 750)
            if fwhich == "free" and any(_overlap(Rect(fridge.x0 - aisle, fridge.y0 - aisle, fridge.x1 + aisle, fridge.y1 + aisle), q) > 0
                                         and not (_overlap(Rect(fridge.x0 - 60, fridge.y0 - 60, fridge.x1 + 60, fridge.y1 + 60), q) > 0)
                                         for q in run_rects):
                continue  # it would narrow the work aisle in front of a counter
            if fwhich == "free" and any(_overlap(fridge, q) > 0 for q in run_rects):
                continue
            if over((fat, fat + 700), wins[fsd]):
                continue  # a tall unit never stands in front of a window
            counter = {sd: ((lo + 700, hi) if (sd == fsd and fwhich == "lo") else (lo, hi - 700) if sd == fsd else (lo, hi))
                       for sd, (lo, hi) in runs.items()}
            sinks = [(sd, x) for sd, (lo, hi) in counter.items() for x in range(int(lo) + 100, int(hi) - 999, 100)]
            hobs = [(sd, x) for sd, (lo, hi) in counter.items() for x in range(int(lo) + 200, int(hi) - 799, 100)]
            for ssd, sx in sinks:
                sk = slot(ssd, sx, 900)
                at_window = over((sx, sx + 900), wins[ssd])
                for hsd, hx in hobs:
                    if hsd == ssd and not (hx + 600 + 300 <= sx or sx + 900 + 300 <= hx):
                        continue  # 300 landing between sink and hob
                    if over((hx, hx + 600), wins[hsd]):
                        continue  # no hob under a window (draughts, curtains)
                    hb = slot(hsd, hx, 600)
                    if hsd != ssd and _overlap(Rect(hb.x0 - 300, hb.y0 - 300, hb.x1 + 300, hb.y1 + 300), sk) > 0:
                        continue
                    if _overlap(Rect(hb.x0 - 300, hb.y0 - 300, hb.x1 + 300, hb.y1 + 300), fridge) > 0:
                        continue
                    near_door = min((math.dist((hb.cx, hb.cy), p_) for p_ in door_pts), default=9e9) < 900
                    legs = [math.dist((sk.cx, sk.cy), (hb.cx, hb.cy)), math.dist((hb.cx, hb.cy), (fridge.cx, fridge.cy)),
                            math.dist((fridge.cx, fridge.cy), (sk.cx, sk.cy))]
                    fr_door = min((math.dist((fridge.cx, fridge.cy), p_) for p_ in door_pts), default=0.0)
                    length = sum(hi - lo for lo, hi in runs.values())
                    # at least 600 of worktop between sink and hob where the room allows it (rules: kitchen.sink_hob_min)
                    tight = max(sk.x0 - hb.x1, hb.x0 - sk.x1, sk.y0 - hb.y1, hb.y0 - sk.y1) < 600
                    key = (int(near_door), math.ceil(triangle_shortfall(legs) / 25), tight, fwhich == "free", not at_window, not bool(wins[w1]), w2 is None,
                           round(fr_door / 500), -round(length / 300), round(sum(legs) / 100), w1, w2 or "", fsd, fwhich, sx, hx)
                    if best is None or key < best[0]:
                        best = (key, runs, counter, (fsd, fat, fridge), sk, hb)
    if best is None:
        # too small for a fitted kitchen with a fridge: a kitchenette, one straight run with a sink and (if it fits) a hob
        run = Rect(r.x0, r.y0, r.x1, r.y0 + d)
        out = [Fixture(n, "base-unit", "BASE UNITS (KITCHENETTE)", run, 0, h, True),
               Fixture(n, "sink", "SINK", Rect(r.x0 + 100, r.y0 + 60, r.x0 + 100 + min(900, r.w - 200), r.y0 + 540), h - 200, h)]
        if r.w >= 1800:
            out.append(Fixture(n, "hob", "HOB", Rect(r.x1 - 700, r.y0 + 60, r.x1 - 100, r.y0 + 540), h, h + 50))
        return tuple(out)
    _, runs, counter, (fsd, fat, fridge), sk, hb = best
    out = [Fixture(n, "base-unit", f"BASE UNITS ({FACE[sd]} RUN)", _against(r, sd, lo, hi - lo, d), 0, h, True, sd)
           for sd, (lo, hi) in counter.items() if hi - lo >= 300]
    out += [Fixture(n, "sink", "SINK", sk, h - 200, h), Fixture(n, "hob", "HOB", hb, h, h + 50),
            Fixture(n, "fridge", "FRIDGE", fridge, 0, k["fridge_height_mm"])]
    # wall units over each counter, interrupted by windows; the hob keeps a chimney hood instead of a wall unit
    z0 = h + k["wall_unit_gap_mm"]
    i = 0
    for sd, (lo, hi) in counter.items():
        gaps = list(wins[sd])
        if {"N": r.y1 - hb.y1 < d, "S": hb.y0 - r.y0 < d, "E": r.x1 - hb.x1 < d, "W": hb.x0 - r.x0 < d}[sd]:
            gaps.append((hb.x0, hb.x1) if sd in "NS" else (hb.y0, hb.y1))
        for a_, c_ in _spans_without(lo, hi, gaps):
            i += 1
            out.append(Fixture(n, "wall-unit", f"WALL UNITS {i}", _against(r, sd, a_, c_ - a_, k["wall_unit_depth_mm"]),
                               z0, z0 + k["wall_unit_height_mm"], True, sd))
    return tuple(out)


def bathroom(b: Building, room: Room) -> list[Fixture]:
    """A bath planned the way Indian practice plans one: every fitting on one plumbing wall, in a line from the door -
    the basin (on a vanity counter where the wall allows) nearest the door in the dry zone, the WC next, the shower at
    the far end as a wet zone across the room's width behind a glass partition. The plumbing wall is one shared with
    another wet room or the kitchen, or an outside wall where a shaft can run; never a basin and its mirror under a
    window; no fitting or its 600 clear zone under the door's swing. Where no single wall takes the line, the fittings
    go on two walls as before (`_bathroom_two_walls`)."""
    # the owner's rule: the door never opens straight into the shower - 1.2 m inside the doorway stays dry floor;
    # the first planner whose wet zone keeps clear of it wins (else the first that plans at all)
    band = _door_openings(b, room, 1200)
    out: list[Fixture] = []
    for plan in (_bathroom_suite, _bathroom_line, _bathroom_search, _bathroom_narrow, _bathroom_two_walls):
        got = plan(b, room)
        if not got:
            continue
        if not out:
            out = got
        if not any(f.kind in ("shower", "bathtub") and _overlap(f.rect, q) > 0 for f in got for q in band):
            out = got
            break
    glass = [f.rect for f in out if f.kind == "screen"]
    for k, f in enumerate(out):  # a mirror stops 50 short of a glass partition that meets its wall
        if f.kind != "mirror":
            continue
        q = f.rect
        for g in glass:
            if _overlap(Rect(q.x0 - 1, q.y0 - 1, q.x1 + 1, q.y1 + 1), g) > 0:
                if q.w > q.h:
                    q = Rect(q.x0, q.y0, g.x0 - 50, q.y1) if g.cx > q.cx else Rect(g.x1 + 50, q.y0, q.x1, q.y1)
                else:
                    q = Rect(q.x0, q.y0, q.x1, g.y0 - 50) if g.cy > q.cy else Rect(q.x0, g.y1 + 50, q.x1, q.y1)
        if q.w > 0 and q.h > 0:
            out[k] = replace(f, rect=q)
    return out


def _door_openings(b: Building, room: Room, depth: float = 600) -> list[Rect]:
    """The approach to each of the room's doors: the opening's width, 600 into the room (whichever way the door opens)."""
    from archcad.design_check import touch_across
    r = room.rect
    out = []
    for o in b.openings:
        if o.kind != "door" or not (o.room == room.name or touch_across(r, o.rect)):
            continue
        q = o.rect
        out.append(Rect(max(r.x0, q.x0), max(r.y0, q.y0), min(r.x1, q.x1), min(r.y1, q.y1)))
    # an opening in a wall touches the room's edge: let it reach 600 in, the depth of a fitting
    grown = []
    for g in out:
        if abs(g.y1 - r.y1) < 1 or abs(g.y0 - r.y0) < 1:
            grown.append(Rect(g.x0, max(r.y0, g.y0 - depth) if abs(g.y1 - r.y1) < 1 else g.y0, g.x1, g.y1 if abs(g.y1 - r.y1) < 1 else min(r.y1, g.y1 + depth)))
        else:
            grown.append(Rect(max(r.x0, g.x0 - depth) if abs(g.x1 - r.x1) < 1 else g.x0, g.y0, g.x1 if abs(g.x1 - r.x1) < 1 else min(r.x1, g.x1 + depth), g.y1))
    return grown


def _door_point(b: Building, room: Room, swings: list[Rect]) -> tuple[float, float]:
    """Where the room is entered: its door's swing, else (a door opening outwards or sliding) the door opening itself."""
    if swings:
        return swings[0].cx, swings[0].cy
    from archcad.design_check import touch_across
    r = room.rect
    o = next((o for o in b.openings if o.kind == "door" and (o.room == room.name or touch_across(r, o.rect))), None)
    return (o.rect.cx, o.rect.cy) if o else (r.cx, r.cy)


def _bathroom_search(b: Building, room: Room) -> list[Fixture]:
    """Every sensible arrangement tried and scored as a designer would score it.

    The shower is a wet strip across one end of the bath (800-1100 deep, behind glass), or none in a powder room.
    The WC (an 800 slot, its pan centred) and the basin (on a vanity 750-900 where it fits) stand on any walls of the
    dry part. Hard rules: every fitting inside the room and clear of the others, of the door's swing and of the
    doorway. Scored: 600 clear in front of the WC and the basin; the WC not facing the door or in its axis; the
    basin near the door and the shower far from it; WC and basin on one plumbing wall (else two adjacent walls), that
    wall shared with another wet room or outside; no basin under a window; the larger vanity and shower."""
    t = standards()["interiors"]["bathroom"]
    r, n = room.rect, room.name
    toilet = room.occupancy == "toilet"
    swings = door_swings(b, room)
    openings = _door_openings(b, room)
    door = _door_point(b, room, swings)
    dx, dy = door
    door_wall = min("NSEW", key=lambda k: {"N": abs(dy - r.y1), "S": abs(dy - r.y0), "E": abs(dx - r.x1), "W": abs(dx - r.x0)}[k])
    facing = {"N": "S", "S": "N", "E": "W", "W": "E"}[door_wall]
    # the door's axis: the band the door opens on, straight across the room
    dop = next((o.rect for o in b.openings if o.kind == "door" and _overlap(Rect(o.rect.x0 - 1, o.rect.y0 - 1, o.rect.x1 + 1, o.rect.y1 + 1), Rect(r.x0 - 300, r.y0 - 300, r.x1 + 300, r.y1 + 300)) > 0
                and (o.room == n or abs(o.rect.cx - r.cx) < r.w / 2 + 300 and abs(o.rect.cy - r.cy) < r.h / 2 + 300)), None)
    axis = None
    if dop is not None:
        axis = Rect(dop.x0, r.y0, dop.x1, r.y1) if door_wall in ("N", "S") else Rect(r.x0, dop.y0, r.x1, dop.y1)
    wet_next = lambda x: x.occupancy in WET + ("kitchen", "utility")  # noqa: E731
    f = b.footprint
    shared = {sd: backs_onto(b, r, sd, wet_next) or
              {"N": abs(r.y1 - f.y1), "S": abs(r.y0 - f.y0), "E": abs(r.x1 - f.x1), "W": abs(r.x0 - f.x0)}[sd] < 400 for sd in "NSEW"}
    windows = {sd: _windows_on(b, room, sd) for sd in "NSEW"}
    inside = lambda q, box: box.x0 - 1 <= q.x0 and q.x1 <= box.x1 + 1 and box.y0 - 1 <= q.y0 and q.y1 <= box.y1 + 1  # noqa: E731
    clear = swings + openings
    band_ = _door_openings(b, room, 1200)  # no shower straight through the door
    # 150 kept between a fitting and the door's swing: one tight against the swing's edge is struck by the door
    margin = [Rect(q.x0 - 150, q.y0 - 150, q.x1 + 150, q.y1 + 150) for q in swings]
    near = lambda z: sum(_overlap(z, m) for m in margin)  # noqa: E731
    # 150 kept between the WC and the shower's glass: a pan hard against the screen is splashed and cramped
    wet_gap = lambda z, sh: _overlap(Rect(z.x0 - 150, z.y0 - 150, z.x1 + 150, z.y1 + 150), sh) if sh is not None else 0  # noqa: E731
    showers: list[tuple[str | None, int]] = [(None, 0)] if toilet else (
        [(e, d) for e in "NSEW" for d in (1100, 1000, 900, 800)] + [(c, d) for c in ("NE", "NW", "SE", "SW") for d in (1100, 1000, 900, 800)])
    best = None
    for end, d in showers:
        if end is None:
            dry, shower = r, None
        elif len(end) == 2:  # a corner shower (a compact bath): the dry part is the rest of the room
            x0 = r.x1 - d if "E" in end else r.x0
            y0 = r.y1 - d if "N" in end else r.y0
            shower = Rect(x0, y0, x0 + d, y0 + d)
            if any(_overlap(shower, c) > 0 for c in clear + band_):
                continue
            dry = r
        else:
            length = r.h if end in ("N", "S") else r.w
            if length - d < 1300:
                continue
            shower = {"N": Rect(r.x0, r.y1 - d, r.x1, r.y1), "S": Rect(r.x0, r.y0, r.x1, r.y0 + d),
                      "E": Rect(r.x1 - d, r.y0, r.x1, r.y1), "W": Rect(r.x0, r.y0, r.x0 + d, r.y1)}[end]
            if any(_overlap(shower, c) > 0 for c in clear + band_):
                continue
            dry = {"N": Rect(r.x0, r.y0, r.x1, r.y1 - d), "S": Rect(r.x0, r.y0 + d, r.x1, r.y1),
                   "E": Rect(r.x0, r.y0, r.x1 - d, r.y1), "W": Rect(r.x0 + d, r.y0, r.x1, r.y1)}[end]
        walls = [sd for sd in "NSEW" if sd != end]  # the dry part's edge at the wet strip is glass, not a wall
        hard = lambda z: _overlap(z, shower) > 0 if shower is not None else False  # noqa: E731
        wc_opts = []
        for ws in walls:
            lo, hi = _wall_span(dry, ws)
            depth_avail = dry.h if ws in ("N", "S") else dry.w
            for concealed in (False, True):
                wd = 700 if concealed else 870
                if depth_avail < wd:
                    continue
                pos = lo
                while pos + 800 <= hi + 1:
                    zone = _against(dry, ws, pos + 150, 500, wd)
                    need = _front(zone, ws, 530)  # the rule base's clear depth in front of a WC: inside, never wet
                    slot = _against(dry, ws, pos, 800, wd)  # 400 each side of the pan's centre, clear of the shower too
                    if all(_overlap(zone, c) == 0 for c in clear) and not hard(zone) and not hard(slot) and inside(need, r) and not hard(need):
                        fr = _front(zone, ws, 600)
                        alone = (40 * (ws == facing) + 25 * (axis is not None and ws == facing and _overlap(zone, axis) > 0)
                                 - 4 * shared[ws] + 2 * concealed + 2e-3 * near(zone) + 1e-3 * wet_gap(zone, shower)
                                 + 1e-3 * near(_front(zone, ws, 600))  # its knee space clear of the door's swing
                                 - math.dist((zone.cx, zone.cy), door) / 100 * 0.5
                                 + 3e-4 * ((fr.w * fr.h - _overlap(fr, r)) + (_overlap(fr, shower) if shower else 0)))
                        wc_opts.append((alone, ws, pos + 150, wd, concealed, zone))
                    pos += 100
        basin_opts = []
        for bs in walls:
            lo, hi = _wall_span(dry, bs)
            for bw in ((450,) if toilet else (900, 750, 600, 500)):
                bd = 400 if toilet else 520
                pos = lo
                while pos + bw <= hi + 1:
                    zone = _against(dry, bs, pos, bw, bd)
                    need = _front(zone, bs, 450)
                    if all(_overlap(zone, c) == 0 for c in clear) and not hard(zone) and inside(need, r) and not hard(need):
                        fr = _front(zone, bs, 600)
                        alone = (math.dist((zone.cx, zone.cy), door) / 100 * 2 - (bw - 500) / 100 * 3 + 2e-3 * near(zone)
                                 + 15 * sum(1 for a_, c_ in windows[bs] if a_ < pos + bw and pos < c_)
                                 + 3e-4 * ((fr.w * fr.h - _overlap(fr, r)) + (_overlap(fr, shower) if shower else 0)))
                        basin_opts.append((alone, bs, pos, bw, bd, zone))
                    pos += 100
        wc_opts.sort(key=lambda o: o[0])
        basin_opts.sort(key=lambda o: o[0])
        # the best few of each on their own, then every pair of those (the pair terms: clearances, one wall)
        keep_b = basin_opts[:12] + [o for o in basin_opts[12:] if any(o[1] == w[1] for w in wc_opts[:8])][:12]
        for _, ws, wc_at, wd, concealed, wz in wc_opts[:8]:
            wfront = _front(wz, ws, 600)
            wc_c = (wz.cx, wz.cy)
            faces = ws == facing
            in_axis = axis is not None and _overlap(Rect(wz.x0 - 1, wz.y0 - 1, wz.x1 + 1, wz.y1 + 1), axis) > 0 and ws == facing
            for _, bs, b_at, bw, bd, bz in keep_b:
                if _overlap(bz, wz) > 0 or (shower is not None and _overlap(bz, shower) > 0)                         or _overlap(_front(wz, ws, 530), bz) > 0 or _overlap(_front(bz, bs, 450), wz) > 0:
                    continue
                bfront = _front(bz, bs, 600)
                # the WC's sides: 400 from its centre to the basin (or wall) along its wall
                side_gap = min((abs(wc_c[0] - (bz.x1 if bz.cx < wc_c[0] else bz.x0)) if ws in ("N", "S") and bs == ws else 1e9),
                               (abs(wc_c[1] - (bz.y1 if bz.cy < wc_c[1] else bz.y0)) if ws in ("E", "W") and bs == ws else 1e9))
                if side_gap < 400:
                    continue
                front_clash = (_overlap(wfront, bz) + _overlap(bfront, wz) + (sum(_overlap(z, shower) for z in (wfront, bfront)) if shower else 0)
                               + sum(z.w * z.h - _overlap(z, r) for z in (wfront, bfront)))
                reach = sum(_overlap(z, c) for z in (wfront, bfront) for c in swings)
                same = ws == bs
                adjacent = bs in ADJACENT[ws]
                win = sum(1 for a_, c_ in windows[bs] if a_ < b_at + bw and b_at < c_)
                score = (front_clash / 1e4 * 3 + 40 * faces + 25 * in_axis + reach / 1e5
                         + math.dist((bz.cx, bz.cy), door) / 100 * 2 + 2e-3 * (near(wz) + near(bz)) + 1e-3 * wet_gap(wz, shower)
                         + 1e-3 * near(wfront)
                         - math.dist(wc_c, door) / 100 * 0.5
                         - (math.dist((shower.cx, shower.cy), door) / 100 * 1.0 if shower else 0)
                         - (8 if same else 5 if adjacent else 0) - 4 * shared[ws] + 15 * win
                         - (bw - 500) / 100 * 3 - (d - 800) / 100 * 4 + 2 * concealed)
                if best is None or score < best[0]:
                    best = (score, end, d, shower, ws, wc_at, wd, concealed, bs, b_at, bw, bd)
    if best is None:
        return []
    _, end, d, shower, ws, wc_at, wd, concealed, bs, b_at, bw, bd = best
    cist = 150 if concealed else 200
    out = [
        Fixture(n, "cistern", "CONCEALED CISTERN" if concealed else "CISTERN", _against(_dry_of(r, end, d), ws, wc_at, 500, cist), 0,
                1000 if concealed else 800, False, ws),
        Fixture(n, "wc", "WC", _front(_against(_dry_of(r, end, d), ws, wc_at + 30, 440, cist), ws, wd - cist), 0, t["wc_seat_mm"], False, ws),
    ]
    dry = _dry_of(r, end, d)
    vanity = _against(dry, bs, b_at, bw, bd)
    bowl = _against(dry, bs, b_at + (bw - min(bw, 560)) / 2, min(bw, 560), min(bd, 450))
    if bw >= 750:
        out.append(Fixture(n, "vanity", "VANITY", vanity, 0, t["basin_rim_mm"] - 20, True, bs))
    out += [Fixture(n, "basin", "BASIN", bowl if not toilet else vanity, t["basin_rim_mm"] - 200, t["basin_rim_mm"], False, bs),
            Fixture(n, "mirror", "MIRROR", _against(dry, bs, b_at, bw, 20), t["mirror_bottom_mm"], t["mirror_top_mm"], False, bs)]
    if shower is not None:
        out.append(Fixture(n, "shower", "SHOWER", shower, 0, t["shower_head_mm"], False, end[0]))
        if len(end) == 2:  # a corner shower: one glass panel along its room-side edge, the other side open
            ey = shower.y0 if "N" in end else shower.y1
            g = Rect(shower.x0, ey - 10, shower.x1, ey) if "N" in end else Rect(shower.x0, ey, shower.x1, ey + 10)
            out.append(Fixture(n, "screen", "GLASS PARTITION", g, 0, 2000, False, end[0]))
            return out
        span = r.w if end in ("N", "S") else r.h
        glass = span if span <= 1300 else span - 600
        # the glass on the wet strip's dry edge, from the wall farther from the WC (the 600 walk-in at the WC's side)
        if end in ("N", "S"):
            ey = shower.y0 if end == "N" else shower.y1
            y0_, y1_ = (ey - 10, ey) if end == "N" else (ey, ey + 10)
            wc_x = out[1].rect.cx
            g = Rect(r.x1 - glass, y0_, r.x1, y1_) if wc_x < r.cx else Rect(r.x0, y0_, r.x0 + glass, y1_)
        else:
            ex = shower.x0 if end == "E" else shower.x1
            x0_, x1_ = (ex - 10, ex) if end == "E" else (ex, ex + 10)
            wc_y = out[1].rect.cy
            g = Rect(x0_, r.y1 - glass, x1_, r.y1) if wc_y < r.cy else Rect(x0_, r.y0, x1_, r.y0 + glass)
        out.append(Fixture(n, "screen", "GLASS PARTITION", g, 0, 2000, False, end))
    return out


def _dry_of(r: Rect, end: str | None, d: float) -> Rect:
    """The bath less its wet strip at `end` (`d` deep); with no strip (none, or a corner shower) the whole bath."""
    if end is None or len(end) == 2:
        return r
    return {"N": Rect(r.x0, r.y0, r.x1, r.y1 - d), "S": Rect(r.x0, r.y0 + d, r.x1, r.y1),
            "E": Rect(r.x0, r.y0, r.x1 - d, r.y1), "W": Rect(r.x0 + d, r.y0, r.x1, r.y1)}[end]


def wants_tub(b: Building, room: Room) -> bool:
    """A bathtub only where the brief asks for one (programme.fixtures {"Master Bath": {"bathtub": 1}})."""
    return bool(dict(dict(b.fixture_counts).get(room.name, ())).get("bathtub"))


def _bathroom_suite(b: Building, room: Room) -> list[Fixture]:
    """A large bath (2.1 x 2.7 m and up: the master module) planned as the owner's reference master baths are (docs/knowledge/
    BATH_REFERENCES.md): the wet zone across the far end from the door - the WC in its own 1 m alcove behind a stub
    wall in the corner on the door's side, the shower (or, asked for, the tub) beside it behind glass; a vanity (two
    basins on a 1.2 m+ counter) along the side wall away from the door; a linen cupboard on the door wall where it fits."""
    t = standards()["interiors"]["bathroom"]
    r, n = room.rect, room.name
    if room.occupancy != "bathroom":
        return []
    swings = door_swings(b, room)
    dx, dy = _door_point(b, room, swings)
    dw = min("NSEW", key=lambda k: {"N": abs(dy - r.y1), "S": abs(dy - r.y0), "E": abs(dx - r.x1), "W": abs(dx - r.x0)}[k])
    W, D = (r.w, r.h) if dw in ("N", "S") else (r.h, r.w)
    if W < 2100 or D < 2700:
        return []

    def G(u0: float, v0: float, u1: float, v1: float) -> Rect:  # the door wall's frame (u along it, v into the room)
        if dw == "S":
            return Rect(r.x0 + u0, r.y0 + v0, r.x0 + u1, r.y0 + v1)
        if dw == "N":
            return Rect(r.x0 + u0, r.y1 - v1, r.x0 + u1, r.y1 - v0)
        if dw == "W":
            return Rect(r.x0 + v0, r.y0 + u0, r.x0 + v1, r.y0 + u1)
        return Rect(r.x1 - v1, r.y0 + u0, r.x1 - v0, r.y0 + u1)

    far = {"N": "S", "S": "N", "E": "W", "W": "E"}[dw]
    du = (dx - r.x0) if dw in ("N", "S") else (dy - r.y0)
    door_lo = du <= W / 2
    ops = _door_openings(b, room)
    d_end = max(((q.x1 - r.x0) if dw in ("N", "S") else (q.y1 - r.y0)) for q in ops) if ops and door_lo else \
        (W - min(((q.x0 - r.x0) if dw in ("N", "S") else (q.y0 - r.y0)) for q in ops) if ops else 1100)
    side_door = ("W" if door_lo else "E") if dw in ("N", "S") else ("S" if door_lo else "N")  # the side wall by the door
    side_far = {"N": "S", "S": "N", "E": "W", "W": "E"}[side_door]
    U = (lambda u0, u1: (u0, u1)) if door_lo else (lambda u0, u1: (W - u1, W - u0))  # u measured from the door's side
    out: list[Fixture] = []
    tub = wants_tub(b, room)
    wet = 1000  # the wet zone's depth across the far end
    # the WC alcove: 1000 wide in the far corner on the door's side, 1500 deep, a 100 stub wall on its open side
    a0, a1 = U(0, 1000)
    alcove = G(a0, D - 1500, a1, D)
    wc_back = _against(alcove, far, alcove.x0 + 250 if far in ("N", "S") else alcove.y0 + 250, 500, 150)
    out.append(Fixture(n, "cistern", "CONCEALED CISTERN", wc_back, 0, 1000, False, far))
    out.append(Fixture(n, "wc", "WC (WALL-HUNG)", _front(_against(alcove, far, (alcove.x0 if far in ("N", "S") else alcove.y0) + 280, 440, 150), far, 550),
                       0, t["wc_seat_mm"], False, far))
    s0, s1 = U(1000, 1100)
    out.append(Fixture(n, "stub-wall", "STUB WALL", G(s0, D - 1500, s1, D), 0, 2100, False, far))
    # the wet zone beside it: a shower, or the tub with a shower beside it where both fit
    w0 = 1100
    if tub and W - w0 >= 1800:
        t0, t1 = U(W - 1800, W)
        out.append(Fixture(n, "bathtub", "BATHTUB (FREESTANDING)", G(t0, D - 900, t1, D), 0, 550, False, far))
        if W - w0 - 1800 >= 900:
            c0, c1 = U(w0, W - 1800)
            out.append(Fixture(n, "shower", "SHOWER", G(c0, D - wet, c1, D), 0, t["shower_head_mm"], False, far))
    else:
        c0, c1 = U(w0, W)
        sh = G(c0, D - wet, c1, D)
        out.append(Fixture(n, "shower", "WALK-IN SHOWER, NICHE IN BACK WALL", sh, 0, t["shower_head_mm"], False, far))
        g0, g1 = U(w0 + 600, W)  # the glass across its front, a 600 walk-in gap at the stub wall
        out.append(Fixture(n, "screen", "GLASS PARTITION", G(g0, D - wet - 10, g1, D - wet), 0, 2000, False, far))
    # the vanity along the far side wall, from 150 off the door wall to 100 short of the wet zone
    vlen = min(1800.0, D - wet - 250)
    v0 = 150
    vside = side_far
    vu0, vu1 = U(W - 550, W)
    van = G(vu0, v0, vu1, v0 + vlen)
    if any(_overlap(van, sw) > 0 for sw in swings):
        return []
    bowls = 2 if vlen >= 1200 and r.w * r.h >= 6e6 else 1
    out.append(Fixture(n, "vanity", "DOUBLE VANITY" if bowls == 2 else "VANITY", van, 0, t["basin_rim_mm"] - 20, True, vside))
    for k in range(bowls):
        cell = vlen / bowls
        vb = G(vu0, v0 + k * cell + (cell - 500) / 2, vu1, v0 + k * cell + (cell + 500) / 2)
        out.append(Fixture(n, "basin", "BASIN", _against(vb, vside, vb.x0 if vside in ("N", "S") else vb.y0, 500, 450), t["basin_rim_mm"] - 200,
                           t["basin_rim_mm"], False, vside))
    out.append(Fixture(n, "mirror", "MIRROR", _against(van, vside, van.x0 if vside in ("N", "S") else van.y0, vlen, 20), t["mirror_bottom_mm"],
                       t["mirror_top_mm"], False, vside))
    # a linen cupboard on the door wall between the door and the vanity, where 600 or more is left
    l0, l1 = d_end + 100, W - 550 - 650  # clear of the vanity and the 600 in front of it
    if l1 - l0 >= 600 and not door_lo or (l1 - l0 >= 600 and door_lo):
        lu0, lu1 = U(l0, min(l1, l0 + 900))
        lin = G(lu0, 0, lu1, 600)
        if not any(_overlap(lin, sw) > 0 for sw in swings):
            out.append(Fixture(n, "linen", "LINEN", lin, 0, 2100, True, dw))
    return out


def _bathroom_line(b: Building, room: Room) -> list[Fixture]:
    """Indian practice: every fitting on one plumbing wall (a side wall, so the WC faces across the room, not the
    door), in a line from the door - the basin, or a vanity (two basins on a 1200+ counter), nearest the door; the WC
    next, 400 clear each side of its centre; the wet zone across the far end behind glass. A bathtub, where the brief
    asks for one, lies along the far end wall with the shower beside it at the plumbing wall (or over the tub where
    the room is too shallow for both)."""
    t = standards()["interiors"]["bathroom"]
    r, n = room.rect, room.name
    toilet = room.occupancy == "toilet"
    tub = wants_tub(b, room) and not toilet
    swings = door_swings(b, room)
    door = _door_point(b, room, swings)
    inside = lambda q: r.x0 - 1 <= q.x0 and q.x1 <= r.x1 + 1 and r.y0 - 1 <= q.y0 and q.y1 <= r.y1 + 1  # noqa: E731
    wet_next = lambda x: x.occupancy in WET + ("kitchen", "utility")  # noqa: E731
    openings = _door_openings(b, room)
    # 150 kept between a fitting and the door's swing: one tight against the swing's edge is struck by the door
    margin = [Rect(q.x0 - 150, q.y0 - 150, q.x1 + 150, q.y1 + 150) for q in swings]
    band_ = _door_openings(b, room, 1200)
    dx, dy = door
    door_wall = min("NSEW", key=lambda k: {"N": abs(dy - r.y1), "S": abs(dy - r.y0), "E": abs(dx - r.x1), "W": abs(dx - r.x0)}[k])
    facing = {"N": "S", "S": "N", "E": "W", "W": "E"}[door_wall]
    # the door's axis, 300 wider each side: a WC on the wall facing the door is allowed only out of it
    dq = next(iter(openings), None)
    axis = None
    if dq is not None:
        axis = Rect(dq.x0 - 300, r.y0, dq.x1 + 300, r.y1) if door_wall in ("N", "S") else Rect(r.x0, dq.y0 - 300, r.x1, dq.y1 + 300)
    f = b.footprint
    best = None
    for side in "NSEW":
        lo, hi = _wall_span(r, side)
        L = hi - lo
        depth = r.h if side in ("N", "S") else r.w
        if depth < 1300:
            continue
        concealed = depth < 870 + 600  # a shallow bath: the cistern in a 150 wall ledge, the pan 550 out from it
        outer = {"N": abs(r.y1 - f.y1), "S": abs(r.y0 - f.y0), "E": abs(r.x1 - f.x1), "W": abs(r.x0 - f.x0)}[side] < 400
        plumbing = 2 if backs_onto(b, r, side, wet_next) else 1 if outer else 0
        windows = _windows_on(b, room, side)
        dpos = door[0] if side in ("N", "S") else door[1]
        from_lo = abs(dpos - lo) <= abs(dpos - hi)  # the line runs from the door's end of the wall to the far end
        if toilet:
            wets = [0]
        elif tub:  # the tub (1700 x 750) across the far end; a 900 strip where a shower fits beside it
            wets = [900, 750] if depth >= 1700 else []
        else:
            wets = [1200, 1100, 1000, 900]  # a 900 shower at least: the WC and shower share a wall only where it is long
        for shw in wets:
            big = r.w * r.h >= 6e6  # a double vanity (two basins on a 1200-1500 counter) only in a large bath
            for bw in ((450,) if toilet else ((1500, 1200) if big else ()) + (900, 750, 600)):
                need = bw + 100 + 800 + shw + (0 if toilet else 150)  # and 150 more between the WC and the glass  # basin, gap, WC slot (pan centred, 400 each side), wet zone
                if need > L:
                    continue
                end = min(50.0, L - need)  # a 50 end gap where the wall allows; tight walls take the dry pair to the corner
                slack = L - need - end
                gap = 100 + min(slack, 300) / 2  # the basin and WC a little apart; the rest of the slack before the wet zone
                bd = 400 if toilet else 520
                # the wet zone at one end of the wall, the basin and WC from the other end in either order (on the wall
                # facing the door the basin may take the door's axis, the WC beyond it)
                # the wet zone across the room's full depth, or a cubicle 900-1200 deep where a door's approach is in the way
                sds = ([depth if depth <= 2400 or tub else 1100] + [v for v in (1200, 1000, 900) if v < depth - 400 and not tub]) if shw else [0]
                for wet_hi, basin_first, sd in ((a_, b_, c_) for a_ in (True, False) for b_ in (True, False) for c_ in sds):
                    if True:
                        first, second = (bw, 800) if basin_first else (800, bw)
                        p1 = lo + end if wet_hi else hi - end - first
                        p2 = p1 + first + gap if wet_hi else p1 - gap - second
                        basin_at, slot = (p1, p2) if basin_first else (p2, p1)
                        wc_at = slot + 150  # the pan (500) centred in its 800 slot
                        basin = _against(r, side, basin_at, bw, bd)
                        wc_zone = _against(r, side, wc_at, 500, 700 if concealed else 870)
                        parts = [basin, wc_zone]
                        strip = _against(r, side, hi - shw if wet_hi else lo, shw, sd) if shw else None
                        if strip is not None:
                            if any(_overlap(strip, q) > 0 for q in band_):
                                continue  # never the shower straight through the door
                            parts.append(strip)
                        if not all(inside(q) for q in parts):
                            continue
                        fronts = [_front(basin, side, 600), _front(wc_zone, side, 600)]
                        if any(not inside(z) for z in fronts):
                            continue
                        hits = sum(_overlap(q, sw) for q in parts for sw in swings)  # a fitting under the door's swing
                        block = sum(_overlap(q, op) for q in parts for op in openings)  # a fitting in the doorway's approach
                        hits += block if block > 60000 else 0  # more than a corner of one is as bad as a swing over it
                        tight = sum(_overlap(q, m) for q in (basin, wc_zone) for m in margin)
                        knee = sum(_overlap(fronts[1], m) for m in margin)  # the swing over the WC's knee space
                        reach = sum(_overlap(q, sw) for q in fronts for sw in swings)  # the swing over a standing space
                        under_window = sum(1 for a_, c_ in windows if a_ < basin_at + bw and basin_at < c_)
                        in_axis = side == facing and (axis is None or _overlap(wc_zone, axis) > 0)
                        basin_far = round(math.dist((basin.cx, basin.cy), door) / 400)  # the basin nearest the door
                        wet_near = -round(math.dist((strip.cx, strip.cy), door) / 400) if strip else 0  # the wet zone far
                        key = (round(hits / 1e4), under_window, round(block / 2e4), in_axis, round(tight / 3e4),
                               round(knee / 6e4), -plumbing, wet_near, basin_far, side == facing, round(reach / 2e5),
                               -bw, -shw, -sd, side)
                        if best is None or key < best[0]:
                            best = (key, side, basin_at, bw, bd, wc_at, strip, wet_hi, concealed)
    if best is None:
        return []
    key, side, basin_at, bw, bd, wc_at, strip, from_lo, concealed = best
    if key[0] > 0 or key[3]:  # a fitting under the door, or the WC facing it: the search does better there
        return []
    cist = 150 if concealed else 200
    out = [
        Fixture(n, "cistern", "CONCEALED CISTERN" if concealed else "CISTERN", _against(r, side, wc_at, 500, cist), 0,
                1000 if concealed else 800, False, side),
        Fixture(n, "wc", "WC", _front(_against(r, side, wc_at + 30, 440, cist), side, 550 if concealed else 670), 0,
                t["wc_seat_mm"], False, side),
    ]
    if bw >= 750:  # a vanity counter under the basin, its cabinet below (ply and laminate, a stone top)
        out.append(Fixture(n, "vanity", "DOUBLE VANITY" if bw >= 1200 else "VANITY", _against(r, side, basin_at, bw, bd), 0,
                           t["basin_rim_mm"] - 20, True, side))
    bowls = 2 if bw >= 1200 else 1
    for k in range(bowls):
        cell = bw / bowls
        bowl = _against(r, side, basin_at + k * cell + (cell - min(cell, 560)) / 2, min(cell, 560), min(bd, 450))
        out.append(Fixture(n, "basin", "BASIN", bowl, t["basin_rim_mm"] - 200, t["basin_rim_mm"], False, side))
    out.append(Fixture(n, "mirror", "MIRROR", _against(r, side, basin_at, bw, 20), t["mirror_bottom_mm"], t["mirror_top_mm"], False, side))
    if strip is None:
        return out
    q = strip
    along = side in ("N", "S")
    shower = q
    if tub:  # the tub at the far side from the plumbing wall, along the end wall; the shower beside it at the wall
        if along:
            tb = Rect(q.x0, r.y0, q.x1, r.y0 + 1700) if side == "N" else Rect(q.x0, r.y1 - 1700, q.x1, r.y1)
            rest = Rect(q.x0, tb.y1, q.x1, r.y1) if side == "N" else Rect(q.x0, r.y0, q.x1, tb.y0)
        else:
            tb = Rect(r.x0, q.y0, r.x0 + 1700, q.y1) if side == "E" else Rect(r.x1 - 1700, q.y0, r.x1, q.y1)
            rest = Rect(tb.x1, q.y0, r.x1, q.y1) if side == "E" else Rect(r.x0, q.y0, tb.x0, q.y1)
        sep = min(rest.w, rest.h) >= 800 and max(rest.w, rest.h) >= 800
        out.append(Fixture(n, "bathtub", "BATHTUB" if sep else "BATHTUB WITH SHOWER OVER", tb, 0, 550, False, side))
        if not sep:
            return out
        shower = rest
    out.append(Fixture(n, "shower", "SHOWER", shower, 0, t["shower_head_mm"], False, side))
    # the glass partition along the wet zone's dry-side edge, from the plumbing wall; a 600 walk-in gap where deep
    edge = (q.x0 if from_lo else q.x1) if along else (q.y0 if from_lo else q.y1)
    sd = shower.h if along else shower.w
    glass = sd if sd <= 1300 else sd - 600
    e0, e1 = (edge - 10, edge) if from_lo else (edge, edge + 10)  # 10 glass on the dry side of the wet zone's edge
    if along:
        g = Rect(e0, shower.y1 - glass, e1, shower.y1) if side == "N" else Rect(e0, shower.y0, e1, shower.y0 + glass)
    else:
        g = Rect(shower.x1 - glass, e0, shower.x1, e1) if side == "E" else Rect(shower.x0, e0, shower.x0 + glass, e1)
    out.append(Fixture(n, "screen", "GLASS PARTITION", g, 0, 2000, False, side))
    return out


def _bathroom_narrow(b: Building, room: Room) -> list[Fixture]:
    """A bath too narrow for a WC facing across it (under 1300): the WC on the far end wall facing the door, a hand basin
    on a side wall by the door, and between them the shower across the bath's width - behind a glass partition where
    the length allows, else over the WC's standing space as a wet room (a floor trap there, no step)."""
    t = standards()["interiors"]["bathroom"]
    r, n = room.rect, room.name
    along_x = r.w >= r.h
    width, length = (r.h, r.w) if along_x else (r.w, r.h)
    if width >= 1300 or width < 900 or length < 1700:
        return []
    swings = door_swings(b, room)
    door = _door_point(b, room, swings)
    lo, hi = (r.x0, r.x1) if along_x else (r.y0, r.y1)
    dpos = door[0] if along_x else door[1]
    near_lo = abs(dpos - lo) <= abs(dpos - hi)
    far_side = ("E" if near_lo else "W") if along_x else ("N" if near_lo else "S")
    toilet = room.occupancy == "toilet"
    concealed = length < 2600
    wc_d = 700 if concealed else 870
    cist = 150 if concealed else 200
    centre = (r.cy if along_x else r.cx) - 250  # the WC centred across the bath
    cistern = _against(r, far_side, centre, 500, cist)
    wc = _front(_against(r, far_side, centre + 30, 440, cist), far_side, wc_d - cist)
    # the door's zone along the bath: its swing and the approach to its opening, kept clear of every fitting
    keep = swings + _door_openings(b, room)
    u = (lambda q: (q.x0, q.x1)) if along_x else (lambda q: (q.y0, q.y1))  # noqa: E731
    dry_ = keep + _door_openings(b, room, 1200)  # the shower starts beyond 1.2 m of dry floor inside the door
    zone_end = (max([u(q)[1] for q in dry_], default=lo) if near_lo else min([u(q)[0] for q in dry_], default=hi))
    bw = 450
    best = None
    # the basin on a side wall, as near the door as it stays clear; a 300-350 deep hand-rinse basin beside a door's swing
    for side in (("N", "S") if along_x else ("E", "W")):
        for bd in (400, 350, 300):
            step = 0
            while step <= length:
                b_at = (lo + 100 + step) if near_lo else (hi - 100 - bw - step)
                basin = _against(r, side, b_at, bw, bd)
                if (b_at < lo or b_at + bw > hi or _overlap(basin, wc) > 0
                        or _overlap(_front(basin, side, 450), Rect(wc.x0 - 1, wc.y0 - 1, wc.x1 + 1, wc.y1 + 1)) > 0):
                    break
                if all(_overlap(basin, q) == 0 for q in keep):
                    cost = step + 4 * (400 - bd) + 2000 * any(a_ < b_at + bw and b_at < c_ for a_, c_ in _windows_on(b, room, side))
                    if best is None or cost < best[0]:
                        best = (cost, side, basin, b_at)
                    break
                step += 50
    if best is None:
        return []
    _, bside, basin, b_at = best
    out = [Fixture(n, "cistern", "CONCEALED CISTERN" if concealed else "CISTERN", cistern, 0, 1000 if concealed else 800, False, far_side),
           Fixture(n, "wc", "WC", wc, 0, t["wc_seat_mm"], False, far_side),
           Fixture(n, "basin", "BASIN", basin, t["basin_rim_mm"] - 200, t["basin_rim_mm"], False, bside),
           Fixture(n, "mirror", "MIRROR", _against(r, bside, b_at, bw, 20), t["mirror_bottom_mm"], t["mirror_top_mm"], False, bside)]
    if toilet:
        return out
    # the dry end: the door's zone and the basin; the WC keeps the rule base's 530 in front of it
    b_end = (b_at + bw) if near_lo else b_at
    start = max(zone_end, b_end) if near_lo else min(zone_end, b_end)
    wc_face = (hi - wc_d) if near_lo else (lo + wc_d)
    free = (wc_face - 530 - start) if near_lo else (start - (wc_face + 530))
    if free >= 800:  # a shower of its own between the dry end and the WC, behind glass on the door's side
        sd = min(900, free)
        s0 = start if near_lo else start - sd
        shower = Rect(s0, r.y0, s0 + sd, r.y1) if along_x else Rect(r.x0, s0, r.x1, s0 + sd)
        out.append(Fixture(n, "shower", "SHOWER", shower, 0, t["shower_head_mm"], False, bside))
        gx = s0 if near_lo else s0 + sd
        glass = width - 600 if width > 1300 else width
        g = (Rect(gx - 10, r.y0, gx, r.y0 + glass) if along_x else Rect(r.x0, gx - 10, r.x0 + glass, gx)) if near_lo else             (Rect(gx, r.y0, gx + 10, r.y0 + glass) if along_x else Rect(r.x0, gx, r.x0 + glass, gx + 10))
        out.append(Fixture(n, "screen", "GLASS PARTITION", g, 0, 2000, False, bside))
    else:  # a wet room: the floor from the WC to the door's zone falls to one trap, the shower over it
        s0, s1 = (wc_face - max(600, wc_face - zone_end), wc_face) if near_lo else (wc_face, wc_face + max(600, zone_end - wc_face))
        shower = Rect(s0, r.y0, s1, r.y1) if along_x else Rect(r.x0, s0, r.x1, s1)
        out.append(Fixture(n, "shower", "SHOWER (WET ROOM)", shower, 0, t["shower_head_mm"], False, bside))
    return out


def _bathroom_two_walls(b: Building, room: Room) -> list[Fixture]:
    """WC and basin against one wall, the shower in a corner: every wall is tried and the arrangement that keeps the
    fixtures (and 600 in front of the WC and basin) clear of the door swing wins; the wet end (shower) goes farthest
    from the door, the basin nearest it."""
    t = standards()["interiors"]["bathroom"]
    r, n = room.rect, room.name
    swings = door_swings(b, room)
    door = _door_point(b, room, swings)
    best = None
    inside = lambda q: r.x0 - 1 <= q.x0 and q.x1 <= r.x1 + 1 and r.y0 - 1 <= q.y0 and q.y1 <= r.y1 + 1  # noqa: E731
    # WC and basin on one wall; or, in a narrow room, the WC on a short wall and the basin on a wall beside it
    # a powder room takes a hand basin 450 x 400 (rule base: hand basin 400 wide); a bath the 600 x 500 basin
    bw, bd = (450, 400) if room.occupancy == "toilet" else (600, 500)
    cands = []
    for side in "NSEW":
        lo, hi = _wall_span(r, side)
        if hi - lo >= 1300:
            cands += [(side, lo + 200, side, hi - 50 - bw), (side, hi - 700, side, lo + 50)]
        if hi - lo >= 800:
            for bside in ADJACENT[side]:
                blo, bhi = _wall_span(r, bside)
                far = (blo + 50) if side in ("N", "E") else (bhi - 50 - bw)  # the end of that wall away from the WC wall
                for wc_at in (lo + 150, hi - 650, (lo + hi) / 2 - 250):
                    cands += [(side, wc_at, bside, far), (side, wc_at, bside, (blo + bhi - bw) / 2)]
    for side, wc_at, bside, basin_at in cands:
            wc_zone = _against(r, side, wc_at, 500, 870)
            basin = _against(r, bside, basin_at, bw, bd)
            if _overlap(wc_zone, basin) > 0 or not inside(wc_zone) or not inside(basin):
                continue
            taken = [wc_zone, _front(wc_zone, side, 600), basin, _front(basin, bside, 600)]
            # rule base: 530 clear in front of the WC and of the basin (bath.wc_front, bath.basin_front)
            fronts = [(_front(wc_zone, side, 530), basin), (_front(basin, bside, 530), wc_zone)]
            blocked = sum((not inside(z)) or _overlap(z, other) > 0 for z, other in fronts)
            corners = [Rect(x0, y0, x0 + sz, y0 + sz) for sz in (900, 800, 750)
                       for x0 in (r.x0, r.x1 - sz) for y0 in (r.y0, r.y1 - sz)]
            for shower in corners:
                if shower.x0 < r.x0 - 1 or shower.y0 < r.y0 - 1:
                    continue
                # a compact bath is a wet room: the shower may lap the WC or basin zone, counted against the layout
                clash = _overlap(shower, wc_zone) + _overlap(shower, basin)  # fixtures never overlap if any layout avoids it
                if room.occupancy == "toilet":
                    clash = 0.0  # a powder room has no shower
                hits = sum(_overlap(q_, sw) for q_ in (wc_zone, basin, shower) for sw in swings)
                soft = sum(_overlap(shower, z) for z in taken[1::2]) + sum(_overlap(z, sw) for z in taken[1::2] for sw in swings)
                key = (round(clash / 1e3), blocked, side != bside, round(hits / 1e4), 900 - shower.w, round(soft / 1e5),
                       -round(math.dist((shower.cx, shower.cy), door) / 300),
                       round(math.dist((basin.cx, basin.cy), door) / 300), side, bside, wc_at)
                if best is None or key < best[0]:
                    best = (key, side, wc_at, basin_at, shower, bside)
    if best is None:
        return []
    _, side, wc_at, basin_at, shower, bside = best
    return [
        Fixture(n, "cistern", "CISTERN", _against(r, side, wc_at, 500, 200), 0, 800, False, side),
        Fixture(n, "wc", "WC", _front(_against(r, side, wc_at + 30, 440, 200), side, 670), 0, t["wc_seat_mm"], False, side),
        Fixture(n, "basin", "BASIN", _against(r, bside, basin_at, bw, bd), t["basin_rim_mm"] - 200, t["basin_rim_mm"], False, bside),
        Fixture(n, "mirror", "MIRROR", _against(r, bside, basin_at, bw, 20), t["mirror_bottom_mm"], t["mirror_top_mm"], False, bside),
        # a powder room (toilet) is a WC and a basin only
        *([] if room.occupancy == "toilet" else [Fixture(n, "shower", "SHOWER", shower, 0, t["shower_head_mm"])]),
    ]


def dressing(b: Building, room: Room) -> list[Fixture]:
    """Walk-in dressing area: 600 deep wardrobes on the walls with no opening in them, leaving at least 750 to walk;
    on both long walls when the room is 2100 wide or more, else on the longer free wall."""
    from archcad.design_check import touch_across
    r, n = room.rect, room.name
    h = standards()["interiors"]["wardrobe"]["height_mm"]
    busy = {sd: [] for sd in "NSEW"}
    ways = {sd: False for sd in "NSEW"}  # walls with a door or archway (not just a window)
    doorways = {sd: [] for sd in "NSEW"}  # their spans along the wall
    for o in b.openings:
        q = o.rect
        # a window in this room's outer wall counts whatever room the spec files it under (no wardrobe in front of glass)
        on_edge = o.kind == "window" and r.x0 - 400 <= q.cx <= r.x1 + 400 and r.y0 - 400 <= q.cy <= r.y1 + 400 and (
            q.x0 < r.x1 and r.x0 < q.x1 or q.y0 < r.y1 and r.y0 < q.y1) and min(abs(q.cy - r.y1), abs(q.cy - r.y0), abs(q.cx - r.x1), abs(q.cx - r.x0)) < 400
        if o.room == n or touch_across(r, o.rect) or on_edge:
            sd = min("NSEW", key=lambda k_: {"N": abs(q.cy - r.y1), "S": abs(q.cy - r.y0), "E": abs(q.cx - r.x1), "W": abs(q.cx - r.x0)}[k_])
            busy[sd].append(o.along())
            ways[sd] = ways[sd] or o.kind != "window"
            if o.kind != "window":
                doorways[sd].append(o.along())
    runs = []
    for sd in "NSEW":
        lo, hi = _wall_span(r, sd)
        across = r.h if sd in "NS" else r.w
        if across < 600 + 600:
            continue
        # a door or archway in the end wall: the run stops 900 short of that end, clear of the way through
        lo_adj, hi_adj = ("W", "E") if sd in "NS" else ("S", "N")
        # only a doorway in that end wall within reach of this run (its depth and 150) holds it back
        near = (r.y0, r.y0 + 750) if sd == "S" else (r.y1 - 750, r.y1) if sd == "N" else (r.x0, r.x0 + 750) if sd == "W" else (r.x1 - 750, r.x1)
        blocks = lambda end: any(a_ < near[1] and near[0] < c_ for a_, c_ in doorways[end])  # noqa: E731
        lo, hi = lo + (900 if blocks(lo_adj) else 50), hi - (900 if blocks(hi_adj) else 50)
        for a_, c_ in _spans_without(lo, hi, busy[sd], margin=150):
            if c_ - a_ >= 750:  # at least a 2'6" wardrobe
                runs.append((c_ - a_, sd, a_, c_))
    runs.sort(reverse=True)
    out: list[Fixture] = []
    taken: list[Rect] = []
    for length, sd, a_, c_ in runs:
        q = _against(r, sd, a_, c_ - a_, 600)
        zone = _front(q, sd, 750)
        if any(_overlap(q, t_) > 0 or _overlap(zone, t_) > 0 for t_ in taken):
            continue
        out.append(Fixture(n, "wardrobe", "WARDROBE", q, 0, h, True, sd))
        taken.append(q)
        if len(out) == 2:
            break
    return out


def door_swings(b: Building, room: Room) -> list[Rect]:
    """Square swing zone, inside this room, of every door or opening in its walls (a door hung to open away from
    the room sweeps the room across the wall instead)."""
    from archcad.design_check import touch_across  # design_check is imported by this module's callers
    r, out = room.rect, []
    for o in b.openings:
        if o.kind == "window" or not (o.room == room.name or touch_across(r, o.rect)):
            continue
        if o.kind == "door" and (o.swing == "out") == (o.room == room.name):
            continue  # its leaf opens into the other room
        a, c = o.along()
        depth = min(c - a, 1000.0)  # a door leaf sweeps its own width; a wide archway needs about a metre of clear floor
        if math.isclose(o.rect.y1, r.y0) or math.isclose(o.rect.y0, r.y0):
            out.append(Rect(a, r.y0, c, r.y0 + depth))
        elif math.isclose(o.rect.y0, r.y1) or math.isclose(o.rect.y1, r.y1):
            out.append(Rect(a, r.y1 - depth, c, r.y1))
        elif math.isclose(o.rect.x1, r.x0) or math.isclose(o.rect.x0, r.x0):
            out.append(Rect(r.x0, a, r.x0 + depth, c))
        else:
            out.append(Rect(r.x1 - depth, a, r.x1, c))
    return out


def _overlap(a: Rect, c: Rect) -> float:
    return max(0.0, min(a.x1, c.x1) - max(a.x0, c.x0)) * max(0.0, min(a.y1, c.y1) - max(a.y0, c.y0))


def _against(r: Rect, side: str, start: float, length: float, depth: float) -> Rect:
    """A rectangle of `length` along wall `side` from `start` (along-wall coordinate), `depth` into the room."""
    if side == "N":
        return Rect(start, r.y1 - depth, start + length, r.y1)
    if side == "S":
        return Rect(start, r.y0, start + length, r.y0 + depth)
    if side == "E":
        return Rect(r.x1 - depth, start, r.x1, start + length)
    return Rect(r.x0, start, r.x0 + depth, start + length)


def _front(q: Rect, side: str, depth: float) -> Rect:
    """The clear zone of `depth` in front of an item backing onto wall `side`."""
    return {"N": Rect(q.x0, q.y0 - depth, q.x1, q.y0), "S": Rect(q.x0, q.y1, q.x1, q.y1 + depth),
            "E": Rect(q.x0 - depth, q.y0, q.x0, q.y1), "W": Rect(q.x1, q.y0, q.x1 + depth, q.y1)}[side]


def backs_onto(b: Building, r: Rect, side: str, pred) -> bool:
    """Whether wall `side` of `r` is shared (across a partition) with a room for which `pred(room)` holds."""
    for x in b.rooms:
        q = x.rect
        if q == r or not pred(x):
            continue
        if side in "NS":
            gap, span = (q.y0 - r.y1 if side == "N" else r.y0 - q.y1), min(q.x1, r.x1) - max(q.x0, r.x0)
        else:
            gap, span = (q.x0 - r.x1 if side == "E" else r.x0 - q.x1), min(q.y1, r.y1) - max(q.y0, r.y0)
        if -1 <= gap <= 400 and span > 300:
            return True
    return False


def _wall_span(r: Rect, side: str) -> tuple[float, float]:
    return (r.x0, r.x1) if side in ("N", "S") else (r.y0, r.y1)


def bedroom(b: Building, room: Room) -> list[Fixture]:
    """Bed with side tables, wardrobe and study desk, searched over walls and positions:
    everything inside the room, clear of door swings and of each other's 600 mm use
    zones, and no full-height wardrobe in front of a window."""
    w = standards()["interiors"]["wardrobe"]
    r, n = room.rect, room.name
    clear = 600
    swings = door_swings(b, room)
    swings_w = [Rect(q.x0 - 300, q.y0 - 300, q.x1 + 300, q.y1 + 300) for q in swings]  # a wardrobe stands clear of a leaf
    windows = {s: [o.along() for o in b.openings if o.kind == "window" and o.room == n and o.side == s] for s in "NSEW"}
    # the owner's rule: whoever opens the door does not see straight onto the bed - the bed stays out of the door's
    # line of sight (the opening, 150 wider each side, straight across the room)
    sight = [Rect(q.x0 - 150, q.y0 - 150, q.x1 + 150, q.y1 + 150) for q in _door_openings(b, room, max(r.w, r.h))]

    def inside(q: Rect) -> bool:
        return r.x0 - 1e-6 <= q.x0 and q.x1 <= r.x1 + 1e-6 and r.y0 - 1e-6 <= q.y0 and q.y1 <= r.y1 + 1e-6

    def positions(side: str, length: float, more: bool = False) -> list[float]:
        lo, hi = _wall_span(r, side)
        if hi - lo < length:
            return []
        xs = [lo + 100, (lo + hi - length) / 2, hi - 100 - length] + ([lo + (hi - lo - length) * 0.25, lo + (hi - lo - length) * 0.75] if more else [])
        return sorted({round(x) for x in xs if lo <= x <= hi - length})

    beds = []
    sleeping = [x for x in b.rooms if x.occupancy == "sleeping"]
    master = next((x.name for x in sleeping if "master" in x.name.lower()), max(sleeping, key=lambda x: x.area_m2).name if sleeping else n)
    # one bed size per role, the same in every plan: king 1800 in the master, queen 1500 in the others; a smaller
    # bed only when the standard one cannot stand in the room at all
    # king 6'0" x 6'6" in the master, queen 5'0" x 6'6" in the others; a 4'0" or 3'0" bed only where those cannot stand
    sizes = (1830, 1525, 1220) if n == master or room.occupancy != "sleeping" else (1525, 1220, 915)
    std = sizes[0]
    from archcad.design_check import touch_across
    # the wardrobes are in the dressing area, not the bedroom: a walk-in named for it or opening into it
    has_dress = any(x.name == f"Dress {n}" or (x.occupancy == "dress" and (b.building_type != "hotel" or dressing(b, x)) and any(
        o.kind != "window" and ((o.room == x.name and touch_across(r, o.rect)) or (o.room == n and touch_across(x.rect, o.rect)))
        for o in b.openings)) for x in b.rooms)
    for side, bw in ((sd, w_) for w_ in sizes for sd in "NSEW"):
        for x in positions(side, bw + 2 * 450, True):  # beds also off-centre, to keep out of the door's sight
            bed = _against(r, side, x + 450, bw, 2060)  # 6'6" mattress and the headboard
            tables = [_against(r, side, x, 450, 450), _against(r, side, x + 450 + bw, 450, 450)]
            # access: 600 along both long sides and at the foot
            # 750 clear at the foot (owner's master dimensions: 750 min, 900 comfortable), 600 along each side
            zones = [_front(bed, side, 750)] + [_against(r, side, x + 450 - clear, clear, 2060), _against(r, side, x + 450 + bw, clear, 2060)]
            lo_, hi_ = _wall_span(r, side)
            off_centre = abs(x + 450 + bw / 2 - (lo_ + hi_) / 2) > 150  # the bed sits on the centre of its wall
            beds.append((side, bed, tables, zones, (std - bw) / 300 + 0.25 * off_centre))
        if bw <= 1220:  # a small bed may stand with one side table, against the end of its wall (narrow rooms)
            for x in positions(side, bw + 450):
                for left in (True, False):
                    b0 = x + 450 if left else x
                    bed = _against(r, side, b0, bw, 2060)
                    tables = [_against(r, side, x if left else x + bw, 450, 450)]
                    zones = [_front(bed, side, clear), _against(r, side, b0 - clear, clear, 2060), _against(r, side, b0 + bw, clear, 2060)]
                    beds.append((side, bed, tables, zones, (std - bw) / 300 + 0.6))
    # wardrobe 2'0" deep: 7'0" long in the master, 6'0" in the other bedrooms (shorter only in a small room)
    wl = min(w.get("length_mm", 2135 if n == master else 1830), max(max(r.w, r.h) - 200, 900))
    # the standard length first; one or two shutters (2'0") shorter where the wall between doors is short
    wards = [(side, _against(r, side, x, ln, w["depth_mm"])) for ln in (wl, wl - 610, wl - 1220) if ln >= 900
             for side in "NSEW" for x in positions(side, ln)]
    desks = [(side, _against(r, side, x, 1220, 610)) for side in "NSEW" for x in positions(side, 1220)] + [(None, None)]  # 4' x 2'
    best = None
    for bside, bed, tables, bzones, smaller in beds:
        solids_b = [bed] + tables
        for wside, ward in wards:
            if not inside(ward) or any(_overlap(ward, q) for q in solids_b):
                continue
            wzone = _front(ward, wside, clear)
            hard = sum(_overlap(ward, z) for z in bzones) + sum(_overlap(wzone, q) for q in solids_b)
            in_swing = sum(_overlap(q, sw) for q in solids_b for sw in swings) + sum(_overlap(ward, sw) for sw in swings_w)  # nothing in a swing
            hard += in_swing
            lo, hi = (ward.x0, ward.x1) if wside in ("N", "S") else (ward.y0, ward.y1)
            on_glass = any(a < hi and lo < c for a, c in windows[wside])  # a tall wardrobe never covers a window
            hard += 1e7 * on_glass
            first = 1000 * on_glass + round(in_swing / 2e4)
            if best is not None and first > best[0][0]:
                continue  # already worse on windows and door swings than the best so far
            for dside, desk in desks:
                if desk is None:
                    extra, soft = 0.0, 1.0  # a room too small for a desk loses the study
                else:
                    if not inside(desk) or any(_overlap(desk, q) for q in solids_b + [ward]):
                        continue
                    dzone = _front(desk, dside, clear)
                    extra = (sum(_overlap(desk, z) + _overlap(dzone, z) for z in bzones + [wzone])
                             + sum(_overlap(dzone, q) for q in solids_b + [ward]) + sum(_overlap(desk, sw) + _overlap(dzone, sw) for sw in swings))
                    soft = 0.0
                # the standard bed first (clearance pinches under 0.2 m2 are tolerated), then a desk, then a headboard
                # wall without a window
                door_wall = any(o.kind != "window" and o.side == bside and o.room == n for o in b.openings)
                # rule base: 750 clear in front of the wardrobe and 600 beside the bed on at least one side come
                # before wardrobe length and bed size (rules: wardrobe.front_min, bed.side_min)
                solid = [bed, ward] + ([desk] if desk is not None else [])
                wfront = _front(ward, wside, 750)
                blocked = (not inside(wfront)) or any(_overlap(wfront, q) > 0 for q in solid if q is not ward)
                sides_ = [z for z in bzones[1:] if inside(z) and not any(_overlap(z, q) > 0 for q in solid if q is not bed)]
                blocked = blocked or not sides_
                # the bed head off a wall shared with a bath (plumbing noise and damp)
                wet_wall = backs_onto(b, r, bside, lambda x: x.occupancy in WET + ("lift",))  # (and lifts)
                if b.building_type == "hotel" and bside == "W":  # every guest bed's head on the same (east) side of
                    wet_wall = True  # its room, so no two beds meet head to head across a party wall
                seen = round(sum(_overlap(bed, q) for q in sight) / 1e5)  # the bed in the door's line of sight
                short_ward = 0 if has_dress else round((wl - max(ward.w, ward.h)) / 600)  # a walk-in holds the clothes: no wardrobe here
                # the standard bed (king in the master, queen elsewhere) before a longer wardrobe, then out of the door's sight
                key = (first, int(blocked), bool(windows[bside]), int(smaller), short_ward, round((hard + extra) / 2e5), seen, wet_wall, door_wall, smaller, soft, hard + extra)
                if best is None or key < best[0]:
                    best = (key, (bside, bed, tables), (wside, ward), (dside, desk))
    if best is None:
        return []
    _, (bside, bed, tables), (wside, ward), (dside, desk) = best
    note = ("bed head on a window wall: no other wall fits the bed with its clearances" if windows[bside] else "") + (
        "; bed in the door's line of sight: no other position clears it" if round(sum(_overlap(bed, q) for q in sight) / 1e5) else "")
    out = [Fixture(n, "bed", "BED", bed, 0, 450, False, bside, note.lstrip("; "))]
    out += [Fixture(n, "side-table", "", q, 0, 450, False, bside) for q in tables]
    if not has_dress:
        out.append(Fixture(n, "wardrobe", "WARDROBE", ward, 0, w["height_mm"], True, wside))
    if desk is not None:
        out.append(Fixture(n, "desk", "DESK", desk, 0, 750, True, dside))
    return out


def fixtures(b: Building) -> list[Fixture]:
    return list(_fixtures(b))


@lru_cache(maxsize=256)  # every sheet and check asks; the kitchen search is the slow part
def _fixtures(b: Building) -> tuple[Fixture, ...]:
    out: list[Fixture] = []
    for room in b.rooms:
        if room.occupancy == "kitchen":
            out += kitchen(b, room)
        elif room.occupancy in WET:
            out += bathroom(b, room)
        elif room.occupancy == "dress" and b.building_type in ("residential", "hotel"):  # (a guestroom's entry wardrobe)
            out += dressing(b, room)
        elif room.occupancy in ("sleeping", "servant"):
            items = bedroom(b, room)
            if b.building_type == "hotel":  # the guestroom's wardrobe stands in its entry vestibule (if it can)
                no = room.name.split(" ")[-1]
                ent = next((x for x in b.rooms if x.name == f"Entry {no}"), None)
                if ent is None or dressing(b, ent):
                    items = [f for f in items if f.kind != "wardrobe"]
                bed = next((f for f in items if f.kind == "bed"), None)
                if bed and not any(f.kind == "desk" for f in items):  # every room: a desk / TV unit facing the bed
                    r_ = room.rect
                    L = 1500.0
                    opp = {"N": "S", "S": "N", "E": "W", "W": "E"}[bed.backs_onto]
                    swings = door_swings(b, room)
                    for sd in [opp] + [x for x in "NSEW" if x not in (opp, bed.backs_onto)]:  # facing the bed first
                        lo, hi = _wall_span(r_, sd)
                        for a_ in ((lo + hi - L) / 2, lo + 100, hi - 100 - L):
                            q = _against(r_, sd, a_, L, 500)
                            if lo <= a_ and a_ + L <= hi and not any(_overlap(q, f.rect) or _overlap(_front(q, sd, 600), f.rect) for f in items)                                     and not any(_overlap(q, sw) or _overlap(_front(q, sd, 600), sw) for sw in swings):
                                items.append(Fixture(room.name, "desk", "DESK / TV", q, 0, 750, True, sd))
                                break
                        if any(f.kind == "desk" for f in items):
                            break
            out += items
        else:  # offices, restaurants, hotels, and dressing lobbies
            from archcad.commercial import fixtures_for
            out += fixtures_for(b, room)
    return tuple(out)


def aisles(fs: list[Fixture], r: Rect) -> list[tuple[str, float]]:
    """Clear floor in front of each base-unit run, up to the facing wall or the
    nearest free-standing fixture (fridge, wardrobe) across from it."""
    out = []
    standing = [f.rect for f in fs if f.z0 == 0 and f.kind not in ("base-unit", "wall-unit")]
    for f in fs:
        if f.kind != "base-unit":
            continue
        q = f.rect
        if q.w >= q.h:  # runs east-west; faces north or south
            faces_north = q.y0 - r.y0 < r.y1 - q.y1
            ahead = [o.y0 - q.y1 if faces_north else q.y0 - o.y1 for o in standing
                     if min(o.x1, q.x1) > max(o.x0, q.x0) and (o.y0 >= q.y1 if faces_north else o.y1 <= q.y0)]
            ahead.append(r.y1 - q.y1 if faces_north else q.y0 - r.y0)
        else:
            faces_west = r.x1 - q.x1 < q.x0 - r.x0
            ahead = [q.x0 - o.x1 if faces_west else o.x0 - q.x1 for o in standing
                     if min(o.y1, q.y1) > max(o.y0, q.y0) and (o.x1 <= q.x0 if faces_west else o.x0 >= q.x1)]
            ahead.append(q.x0 - r.x0 if faces_west else r.x1 - q.x1)
        out.append((f.label, min(ahead)))
    return out


def on_wall(f: Fixture, r: Rect, side: str, reach: float = 900) -> bool:
    """The fixture stands against (or close in front of) this wall of room r."""
    q = f.rect
    return {"N": r.y1 - q.y1 < reach, "S": q.y0 - r.y0 < reach,
            "E": r.x1 - q.x1 < reach, "W": q.x0 - r.x0 < reach}[side]
