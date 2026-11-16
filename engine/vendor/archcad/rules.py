"""The structured rule base (data/rules.json) and the clearance checks that read their limits from it.

Rules come from the knowledge files in docs/knowledge (Scribd study, plan-type study). Each has an id, a topic,
a value, the region it belongs to and its sources. `rule(id)` looks one up; `find(text)` searches them (used by
the design assistant); `check_rules(b)` runs the geometric checks on a building. Planning guidance, not code
compliance.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from archcad.building import Building, Rect, Room


@lru_cache(maxsize=1)
def rule_base() -> dict[str, dict[str, Any]]:
    data = json.loads((Path(__file__).with_name("data") / "rules.json").read_text(encoding="utf-8"))
    return {r["id"]: r for r in data["rules"]}


def rule(rule_id: str) -> dict[str, Any]:
    return rule_base()[rule_id]


def value(rule_id: str) -> Any:
    return rule_base()[rule_id]["value"]


def find(text: str, topic: str | None = None) -> list[dict[str, Any]]:
    """Rules whose id, topic or statement contains every word of `text` (case-insensitive)."""
    words = text.lower().split()
    return [r for r in rule_base().values()
            if (topic is None or r["topic"] == topic)
            and all(w in f"{r['id']} {r['topic']} {r['statement']}".lower() for w in words)]


def _finding(rule_id: str, subject: str, measured: Any, required: Any, ok: bool) -> dict[str, Any]:
    r = rule(rule_id)
    return {"rule": f"rule: {r['statement'].lower()}", "rule_id": rule_id, "subject": subject, "measured": measured,
            "required": required, "status": "pass" if ok else "fail" if r.get("enforce", True) else "advice",
            "severity": "informational" if ok else "moderate" if r.get("enforce", True) else "minor",
            "confidence": "medium" if r["region"].startswith("IN") else "low-medium",
            "note": f"{r['region']}; sources {', '.join(r['sources'][:3])}"}


def _back(f: Any, r: Rect) -> str:
    """The wall a fixture backs onto: as recorded, else its nearest wall."""
    if f.backs_onto:
        return f.backs_onto
    q = f.rect
    return min("NSEW", key=lambda k: {"N": r.y1 - q.y1, "S": q.y0 - r.y0, "E": r.x1 - q.x1, "W": q.x0 - r.x0}[k])


def clear_in_front(f: Any, r: Rect, others: list[Rect]) -> float:
    """Clear floor from the fixture's front face to the facing wall or the nearest other item in its way."""
    q, back = f.rect, _back(f, r)
    if back in "NS":
        lane = [o for o in others if min(o.x1, q.x1) - max(o.x0, q.x0) > 50]
        if back == "N":
            return min([q.y0 - r.y0] + [q.y0 - o.y1 for o in lane if o.y1 <= q.y0 + 1])
        return min([r.y1 - q.y1] + [o.y0 - q.y1 for o in lane if o.y0 >= q.y1 - 1])
    lane = [o for o in others if min(o.y1, q.y1) - max(o.y0, q.y0) > 50]
    if back == "E":
        return min([q.x0 - r.x0] + [q.x0 - o.x1 for o in lane if o.x1 <= q.x0 + 1])
    return min([r.x1 - q.x1] + [o.x0 - q.x1 for o in lane if o.x0 >= q.x1 - 1])


def side_clear(f: Any, r: Rect, others: list[Rect]) -> tuple[float, float]:
    """Clear floor on each side of the fixture (along its back wall), to the wall or the nearest item."""
    q, back = f.rect, _back(f, r)
    if back in "NS":
        lane = [o for o in others if min(o.y1, q.y1) - max(o.y0, q.y0) > 50]
        lo = min([q.x0 - r.x0] + [q.x0 - o.x1 for o in lane if o.x1 <= q.x0 + 1])
        hi = min([r.x1 - q.x1] + [o.x0 - q.x1 for o in lane if o.x0 >= q.x1 - 1])
    else:
        lane = [o for o in others if min(o.x1, q.x1) - max(o.x0, q.x0) > 50]
        lo = min([q.y0 - r.y0] + [q.y0 - o.y1 for o in lane if o.y1 <= q.y0 + 1])
        hi = min([r.y1 - q.y1] + [o.y0 - q.y1 for o in lane if o.y0 >= q.y1 - 1])
    return lo, hi


def _door_width(b: Building, room: Room) -> list[tuple[str, float]]:
    return [(o.name, o.width) for o in b.openings if o.kind == "door" and o.room == room.name]


def check_rules(b: Building) -> list[dict[str, Any]]:
    """Furniture and fixture clearances, door sizes, stair comfort and room minima from the rule base."""
    from archcad.interiors import fixtures

    out: list[dict[str, Any]] = []
    fs = fixtures(b)
    residential = b.building_type == "residential"
    for room in b.rooms:
        r = room.rect
        mine = [f for f in fs if f.room == room.name]
        floor = [f for f in mine if f.z0 == 0 and f.kind not in ("mirror", "wall-unit", "cistern")]

        def rest(f: Any, skip: tuple[str, ...] = ()) -> list[Rect]:
            return [o.rect for o in floor if o is not f and o.kind not in skip]

        if room.occupancy in ("sleeping", "servant") and residential:
            for f in mine:
                if f.kind == "bed":
                    need = value("bed.side_min")
                    best = max(side_clear(f, r, rest(f, ("side-table",))))
                    out.append(_finding("bed.side_min", room.name, round(best), need, best >= need - 1))
                    out.append(_finding("bed.side_rec", room.name, round(best), value("bed.side_rec"), best >= value("bed.side_rec") - 1))
                elif f.kind == "wardrobe":
                    need = value("wardrobe.front_min")
                    got = clear_in_front(f, r, rest(f, ("side-table",)))
                    out.append(_finding("wardrobe.front_min", room.name, round(got), need, got >= need - 1))
                    out.append(_finding("wardrobe.front_rec", room.name, round(got), value("wardrobe.front_rec"), got >= value("wardrobe.front_rec") - 1))
                    lo, hi = value("wardrobe.depth")
                    depth = min(f.rect.w, f.rect.h)
                    out.append(_finding("wardrobe.depth", room.name, round(depth), f"{lo}-{hi + 50}", lo - 1 <= depth <= hi + 51))
                elif f.kind == "desk":
                    need = value("furn.desk_behind")
                    got = clear_in_front(f, r, rest(f))
                    out.append(_finding("furn.desk_behind", room.name, round(got), need, got >= need - 1))
            beds = [f.rect for f in mine if f.kind == "bed"]
            if len(beds) == 2:
                need = value("bed.twin_gap")
                out.append(_finding("bed.twin_gap", room.name, round(_gap(*beds)), need, _gap(*beds) >= need - 1))
            if room.occupancy == "sleeping":
                # NBC Part 3 cl. 12.2.2: the largest habitable room 9.5 m2 (2.4 wide if it is the only one), the rest 7.5 m2
                sleeping = [x for x in b.rooms if x.occupancy == "sleeping"]
                largest = max(sleeping, key=lambda x: x.area_m2) is room
                need = value("room.habitable_min")[0 if largest else 1]
                out.append(_finding("room.habitable_min", room.name, round(room.area_m2, 2), need, room.area_m2 >= need - 1e-6))
                widths = value("room.width_min")
                need = widths["habitable_single" if len(sleeping) == 1 else "habitable"]
                out.append(_finding("room.width_min", room.name, round(min(r.w, r.h)), need, min(r.w, r.h) >= need - 1))
                need = value("bedroom.width_min")
                out.append(_finding("bedroom.width_min", room.name, round(min(r.w, r.h)), need, min(r.w, r.h) >= need - 1))
            for name, w in _door_width(b, room):
                need = value("bedroom.door_min")
                out.append(_finding("bedroom.door_min", f"{room.name} {name}", round(w), need, w >= need - 1))
        elif room.occupancy in ("bathroom", "toilet"):
            for f in mine:
                if f.kind == "wc":
                    need = value("bath.wc_side")
                    lo, hi = side_clear(f, r, rest(f))
                    half = min(f.rect.w, f.rect.h) / 2 if _back(f, r) in "NS" and f.rect.w <= f.rect.h or _back(f, r) in "EW" and f.rect.h <= f.rect.w else (f.rect.w if _back(f, r) in "NS" else f.rect.h) / 2
                    got = min(lo, hi) + half
                    out.append(_finding("bath.wc_side", room.name, round(got), need, got >= need - 1))
                    need = value("bath.wc_front")
                    got = clear_in_front(f, r, rest(f, ("shower",)))  # an open wet-room shower is floor to stand on
                    out.append(_finding("bath.wc_front", room.name, round(got), need, got >= need - 1))
                elif f.kind == "basin":
                    need = value("bath.basin_front")
                    got = clear_in_front(f, r, rest(f, ("shower",)))
                    out.append(_finding("bath.basin_front", room.name, round(got), need, got >= need - 1))
                elif f.kind == "shower":
                    need = value("bath.shower_min")
                    got = min(f.rect.w, f.rect.h)
                    out.append(_finding("bath.shower_min", room.name, round(got), need, got >= need - 1))
            shower = next((f for f in mine if f.kind == "shower"), None)
            if shower:
                need = value("bath.wc_shower_gap")
                for f in mine:
                    if f.kind in ("wc", "basin"):
                        gap = _gap(f.rect, shower.rect)
                        out.append(_finding("bath.wc_shower_gap", f"{room.name} {f.kind} to shower", round(gap), need, gap >= need - 1))
            if residential:
                for name, w in _door_width(b, room):
                    need = value("bath.door_min")
                    out.append(_finding("bath.door_min", f"{room.name} {name}", round(w), need, w >= need - 1))
                need = value("bath.area_min")[1 if room.occupancy == "toilet" else 0]
                out.append(_finding("bath.area_min", room.name, round(room.area_m2, 2), need, room.area_m2 >= need - 1e-6))
                need = value("room.width_min")["wc" if room.occupancy == "toilet" else "bath"]
                out.append(_finding("room.width_min", room.name, round(min(r.w, r.h)), need, min(r.w, r.h) >= need - 1))
        elif room.occupancy == "kitchen":
            if residential:
                need = value("room.kitchen_min")
                out.append(_finding("room.kitchen_min", room.name, round(room.area_m2, 2), need, room.area_m2 >= need - 1e-6))
                need = value("room.width_min")["kitchen"]
                out.append(_finding("room.width_min", room.name, round(min(r.w, r.h)), need, min(r.w, r.h) >= need - 1))
            sink = next((f for f in mine if f.kind == "sink"), None)
            hob = next((f for f in mine if f.kind == "hob"), None)
            fridge = next((f for f in mine if f.kind == "fridge"), None)
            if sink and hob:
                gap = _gap(sink.rect, hob.rect)
                need = value("kitchen.sink_hob_min")
                out.append(_finding("kitchen.sink_hob_min", room.name, round(gap), need, gap >= need - 1))
            runs = [_free_run(f.rect, [o.rect for o in mine if o.kind in ("sink", "hob")]) for f in mine if f.kind == "base-unit"]
            if runs:
                need = value("kitchen.prep_run")
                out.append(_finding("kitchen.prep_run", room.name, round(max(runs)), need, max(runs) >= need - 1))
            wall = [f for f in mine if f.kind == "wall-unit"]
            if hob and wall:
                lo, hi = value("kitchen.hood_clear")
                above = [w.z0 - hob.z1 for w in wall if _overlap1(w.rect, hob.rect)]
                if above:
                    out.append(_finding("kitchen.hood_clear", room.name, round(min(above)), f">= {lo}", min(above) >= lo - 1))
        elif room.occupancy == "living" and residential:
            need = value("living.area_min")
            out.append(_finding("living.area_min", room.name, round(room.area_m2, 1), need, room.area_m2 >= need - 1e-6))
            need = value("living.width_min")
            w = min(r.w, r.h)
            out.append(_finding("living.width_min", room.name, round(w), need, w >= need - 1))
    front = next((o for o in b.openings if o.kind == "door" and o.exterior), None)
    if front and residential:
        need = value("door.main_min")
        out.append(_finding("door.main_min", front.name, round(front.width), need, front.width >= need - 1))
    if any(room.occupancy == "stair" for room in b.rooms):
        from archcad.stairs import design
        st = design(b.storey_height)
        lo, hi = value("stair.comfort")
        c = 2 * st.riser + st.tread
        out.append(_finding("stair.comfort", "stair", round(c), f"{lo}-{hi}", lo <= c <= hi))
        out.append(_finding("stair.riser_max", "stair", round(st.riser, 1), value("stair.riser_max"), st.riser <= value("stair.riser_max") + 0.01))
        out.append(_finding("stair.tread_min", "stair", round(st.tread), value("stair.tread_min"), st.tread >= value("stair.tread_min")))
        head = b.storey_height - b.slab  # a straight flight under the slab above: clear height is storey less slab
        out.append(_finding("stair.headroom", "stair", round(head), value("stair.headroom"), head >= value("stair.headroom")))
    return out


def _gap(a: Rect, c: Rect) -> float:
    dx = max(a.x0 - c.x1, c.x0 - a.x1, 0)
    dy = max(a.y0 - c.y1, c.y0 - a.y1, 0)
    return (dx * dx + dy * dy) ** 0.5


def _free_run(counter: Rect, taken: list[Rect]) -> float:
    """Longest stretch of a counter, along its length, not occupied by the sink or the hob."""
    along_x = counter.w >= counter.h
    lo, hi = (counter.x0, counter.x1) if along_x else (counter.y0, counter.y1)
    cuts = sorted(((t.x0, t.x1) if along_x else (t.y0, t.y1)) for t in taken if _overlap1(t, counter))
    best, at = 0.0, lo
    for c0, c1 in cuts:
        best, at = max(best, c0 - at), max(at, c1)
    return max(best, hi - at)


def _centre_dist(a: Rect, c: Rect) -> float:
    return abs(a.cx - c.cx) + abs(a.cy - c.cy)


def _overlap1(a: Rect, c: Rect) -> bool:
    return min(a.x1, c.x1) > max(a.x0, c.x0) and min(a.y1, c.y1) > max(a.y0, c.y0)
