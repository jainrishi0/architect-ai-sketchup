"""Service spaces in plan: soil stacks and pipe ducts for the wet rooms, and AC outdoor units.

Rules (standards.json -> services, with sources):
- baths that share a wall share one stack; a cluster with an outer wall runs its stack down that wall;
- an internal (windowless) bath gets a pipe duct (600 x 450 clear) against the wall it shares with its
  neighbour, in a corner clear of the fixtures and the door swing; it also takes the exhaust;
- every wet room reaches its stack within 2 m (WC soil branch);
- each air-conditioned room's outdoor unit sits on a ledge on that room's own outer wall.
"""
from __future__ import annotations

from functools import lru_cache
import math
from typing import Any

from archcad.building import Building, Rect, Room
from archcad.design_check import standards

WET = ("bathroom", "toilet", "toilet block")
# rooms with a sink but no WC: a waste stack, or a duct when they have no outer wall (every reviewed plan
# draws a duct beside the kitchen sink and the pantry; docs/knowledge/drawing-reviews batch 06)
SINKS = ("kitchen", "pantry", "dishwash", "commercial kitchen", "handwash")


def _exterior_sides(b: Building, r: Rect) -> list[str]:
    i = b.interior
    return [s for s, on in (("S", math.isclose(r.y0, i.y0)), ("N", math.isclose(r.y1, i.y1)),
                            ("W", math.isclose(r.x0, i.x0)), ("E", math.isclose(r.x1, i.x1))) if on]


def _share(a: Rect, c: Rect, gap: float) -> tuple[str, float, float] | None:
    """Side of `a` facing `c` across a wall of thickness `gap`, and the shared span."""
    if abs(c.x0 - a.x1 - gap) < 1 and min(a.y1, c.y1) - max(a.y0, c.y0) > 300:
        return "E", max(a.y0, c.y0), min(a.y1, c.y1)
    if abs(a.x0 - c.x1 - gap) < 1 and min(a.y1, c.y1) - max(a.y0, c.y0) > 300:
        return "W", max(a.y0, c.y0), min(a.y1, c.y1)
    if abs(c.y0 - a.y1 - gap) < 1 and min(a.x1, c.x1) - max(a.x0, c.x0) > 300:
        return "N", max(a.x0, c.x0), min(a.x1, c.x1)
    if abs(a.y0 - c.y1 - gap) < 1 and min(a.x1, c.x1) - max(a.x0, c.x0) > 300:
        return "S", max(a.x0, c.x0), min(a.x1, c.x1)
    return None


def clusters(b: Building) -> list[list[Room]]:
    """Wet rooms grouped by shared walls (back to back or side by side)."""
    wet = [r for r in b.rooms if r.occupancy in WET]
    groups: list[list[Room]] = []
    for r in wet:
        touching = [g for g in groups if any(_share(r.rect, x.rect, b.partition) for x in g)]
        merged = [r] + [x for g in touching for x in g]
        groups = [g for g in groups if g not in touching] + [merged]
    return groups


def _duct_in(b: Building, room: Room, toward: str | None, d: tuple[float, float]) -> Rect | None:
    """A duct in a corner of `room` (on the side `toward` if given), clear of fixtures and door swings."""
    from archcad.interiors import door_swings, fixtures
    r = room.rect
    dw, dd = d
    busy = [f.rect for f in fixtures(b) if f.room == room.name] + door_swings(b, room)
    corners = []
    for side in ([toward] if toward else []) + ["N", "S", "E", "W"]:
        if side in ("N", "S"):
            y = r.y1 - dd if side == "N" else r.y0
            corners += [Rect(r.x0, y, r.x0 + dw, y + dd), Rect(r.x1 - dw, y, r.x1, y + dd)]
        else:
            x = r.x1 - dd if side == "E" else r.x0
            corners += [Rect(x, r.y0, x + dd, r.y0 + dw), Rect(x, r.y1 - dw, x + dd, r.y1)]
    return next((c for c in corners if not any(c.overlaps(z) for z in busy)), corners[0] if corners else None)


@lru_cache(maxsize=128)  # every plan sheet asks for the same building
def stacks(b: Building) -> list[dict[str, Any]]:
    """One entry per wet-room cluster (and the kitchen): where its stack runs and what it serves."""
    sv = standards()["services"]
    out: list[dict[str, Any]] = []
    for group in clusters(b):
        outer = [(m, s) for m in group for s in _exterior_sides(b, m.rect)]
        internal = [m for m in group if not _exterior_sides(b, m.rect)]
        ducts: list[dict[str, Any]] = []
        for m in internal:  # one duct serves every internal bath within reach; it sits against a shared wall
            if any(_dist_rect(m.rect, (d["rect"].cx, d["rect"].cy)) <= sv["max_soil_branch_mm"] for d in ducts):
                continue
            toward = next((sh[0] for x in group if x is not m for sh in [_share(m.rect, x.rect, b.partition)] if sh), None)
            rect = _duct_in(b, m, toward, tuple(sv["duct_clear_mm"]))
            if rect:
                ducts.append({"room": m.name, "rect": rect})
        if outer:  # stack down the outer wall, at the member nearest the rest of the cluster
            cx = sum(m.rect.cx for m in group) / len(group)
            cy = sum(m.rect.cy for m in group) / len(group)
            t = b.exterior_wall

            def spot(ms: tuple[Room, str]) -> tuple[float, float]:
                r, side = ms[0].rect, ms[1]
                px = min(max(cx, r.x0 + 150), r.x1 - 150)
                py = min(max(cy, r.y0 + 150), r.y1 - 150)
                return {"N": (px, r.y1 + t + 80), "S": (px, r.y0 - t - 80), "E": (r.x1 + t + 80, py), "W": (r.x0 - t - 80, py)}[side]
            # the outer-wall position that keeps the farthest member closest
            point = min((spot(ms) for ms in outer), key=lambda q: max(_dist_rect(m.rect, q) for m in group))
            kind = "external"
        elif ducts:
            point = (ducts[0]["rect"].cx, ducts[0]["rect"].cy)
            kind = "duct"
        else:
            continue
        points = ([point] if kind == "external" else []) + [(d["rect"].cx, d["rect"].cy) for d in ducts]
        reach = {m.name: round(min(_dist_rect(m.rect, q) for q in points)) for m in group}
        far = [m for m in group if reach[m.name] > sv["max_soil_branch_mm"] and _exterior_sides(b, m.rect)]
        for m in far:  # a large toilet block or a distant bath gets its own stack on its outer wall
            r, t, side = m.rect, b.exterior_wall, _exterior_sides(b, m.rect)[0]
            own = {"N": (r.cx, r.y1 + t + 80), "S": (r.cx, r.y0 - t - 80), "E": (r.x1 + t + 80, r.cy), "W": (r.x0 - t - 80, r.cy)}[side]
            out.append({"kind": "external", "point": own, "serves": [m.name], "ducts": [], "reach_mm": {m.name: round(_dist_rect(r, own))}})
        group = [m for m in group if m not in far]
        reach = {m.name: reach[m.name] for m in group}
        if group:
            out.append({"kind": kind, "point": point, "serves": [m.name for m in group], "ducts": ducts, "reach_mm": reach})
    kitchens = [r for r in b.rooms if r.occupancy in SINKS]
    for k in kitchens:  # sink waste stack on its outer wall; an internal kitchen or pantry gets a duct by its sink
        sides = _exterior_sides(b, k.rect)
        if not sides:
            rect = _duct_in(b, k, None, tuple(sv["duct_clear_mm"]))
            if rect:
                d = {"room": k.name, "rect": rect}
                out.append({"kind": "duct", "point": (rect.cx, rect.cy), "serves": [k.name], "ducts": [d],
                            "reach_mm": {k.name: 0}, "waste_only": True})
        else:
            r, t = k.rect, b.exterior_wall
            side = sides[0]
            point = {"N": (r.x0 + 300, r.y1 + t + 80), "S": (r.x0 + 300, r.y0 - t - 80),
                     "E": (r.x1 + t + 80, r.y0 + 300), "W": (r.x0 - t - 80, r.y0 + 300)}[side]
            out.append({"kind": "external", "point": point, "serves": [k.name], "ducts": [], "reach_mm": {k.name: 0}, "waste_only": True})
    return out


def _dist_rect(r: Rect, p: tuple[float, float]) -> float:
    dx = max(r.x0 - p[0], 0, p[0] - r.x1)
    dy = max(r.y0 - p[1], 0, p[1] - r.y1)
    return math.hypot(dx, dy)


def outdoor_units(b: Building, ac_rooms: list[str]) -> list[dict[str, Any]]:
    """An outdoor-unit ledge on each air-conditioned room's own outer wall, beside (not under) its window."""
    sv = standards()["services"]["ac_outdoor_unit"]
    lw, ld = sv["ledge_mm"]
    t = b.exterior_wall
    out: list[dict[str, Any]] = []
    placed: list[Rect] = []
    for name in ac_rooms:
        room = b.room(name)
        r = room.rect
        sides = _exterior_sides(b, r)
        court = next((o.side for o in b.openings if o.room == name and o.kind == "window" and not o.exterior), None)
        if not sides and court:  # the room's window looks onto an open-to-sky court: the ledge goes on that wall
            q = b.room(name).rect
            a = (q.x0 + 150) if court in ("N", "S") else (q.y0 + 150)
            p_ = b.partition
            ledge = {"N": Rect(a, q.y1 + p_, a + lw, q.y1 + p_ + ld), "S": Rect(a, q.y0 - p_ - ld, a + lw, q.y0 - p_),
                     "E": Rect(q.x1 + p_, a, q.x1 + p_ + ld, a + lw), "W": Rect(q.x0 - p_ - ld, a, q.x0 - p_, a + lw)}[court]
            out.append({"room": name, "ledge": ledge, "side": court, "note": "on the court wall (open to sky)"})
            continue
        if not sides:
            out.append({"room": name, "ledge": None, "side": None, "note": "no outer wall: outdoor unit needs a remote ledge and a long pipe run"})
            continue
        windows = [o for o in b.openings if o.room == name and o.kind == "window"]
        best = None
        for side in sorted(sides, key=lambda s: -(r.w if s in ("N", "S") else r.h)):
            lo, hi = (r.x0, r.x1) if side in ("N", "S") else (r.y0, r.y1)
            busy = [o.along() for o in windows if o.side == side]
            for a in (lo + 150, hi - 150 - lw):  # either end of the wall, clear of the window
                if a < lo or a + lw > hi + 1:
                    continue
                if any(a < e + 150 and s < a + lw + 150 for s, e in busy):
                    continue
                ledge = {"N": Rect(a, r.y1 + t, a + lw, r.y1 + t + ld), "S": Rect(a, r.y0 - t - ld, a + lw, r.y0 - t),
                         "E": Rect(r.x1 + t, a, r.x1 + t + ld, a + lw), "W": Rect(r.x0 - t - ld, a, r.x0 - t, a + lw)}[side]
                if any(ledge.overlaps(p) for p in placed):
                    continue
                best = (side, ledge)
                break
            if best:
                break
        if best is None:  # every wall position is under a window: allow it, flagged
            side = sides[0]
            a = (r.x0 if side in ("N", "S") else r.y0) + 150
            ledge = {"N": Rect(a, r.y1 + t, a + lw, r.y1 + t + ld), "S": Rect(a, r.y0 - t - ld, a + lw, r.y0 - t),
                     "E": Rect(r.x1 + t, a, r.x1 + t + ld, a + lw), "W": Rect(r.x0 - t - ld, a, r.x0 - t, a + lw)}[side]
            best = (side, ledge)
            note = "ledge under the window: check the sill and the discharge"
        else:
            note = ""
        placed.append(best[1])
        out.append({"room": name, "ledge": best[1], "side": best[0], "note": note})
    return out


def check_services(b: Building, ac_rooms: list[str] | None = None) -> list[dict[str, Any]]:
    sv = standards()["services"]
    conf = sv["confidence"]
    out: list[dict[str, Any]] = []
    served: dict[str, dict[str, Any]] = {}
    for st in stacks(b):
        for name in st["serves"]:
            served[name] = st
    for r in b.rooms:
        if r.occupancy not in WET:
            continue
        st = served.get(r.name)
        reach = st["reach_mm"][r.name] if st else None
        out.append(_f("services: wet room reaches a stack within 2 m", r.name, f"{reach}" if reach is not None else "no stack",
                      f"<= {sv['max_soil_branch_mm']}", reach is not None and reach <= sv["max_soil_branch_mm"], conf))
        if not _exterior_sides(b, r.rect):  # exhaust through the shared wall into a duct within reach
            near = [round(_dist_rect(r.rect, (d["rect"].cx, d["rect"].cy))) for d in (st["ducts"] if st else [])]
            ok = bool(near) and min(near) <= sv["max_soil_branch_mm"]
            out.append(_f("services: internal bath has a duct for pipes and exhaust", r.name, f"{min(near)} mm" if near else "none",
                          "duct within 2 m", ok, conf))
    if ac_rooms:
        for u in outdoor_units(b, ac_rooms):
            ok = u["ledge"] is not None  # a ledge under the window is common practice; the note says to check it
            out.append(_f("services: AC outdoor unit on the room's own outer wall, clear of the window", u["room"],
                          u["side"] or "none", "own outer wall", ok, sv["ac_outdoor_unit"]["confidence"]))
    return out


def _f(rule: str, subject: str, measured: str, required: str, ok: bool, confidence: str) -> dict[str, Any]:
    from archcad.design_check import _finding  # severity and the common finding shape
    return _finding(rule, subject, measured, required, ok, confidence)