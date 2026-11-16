"""Fire and life-safety checks for one dwelling level (advisory).

Travel distance is measured along the escape route: from the farthest corner
of a room to its door, then door to door (straight lines between door centres
inside each room) to the entrance door. Values come from the "fire" section
of data/standards.json, which records that they are secondary summaries of
NBC 2016 Part 4, not the BIS text.
"""
from __future__ import annotations

import heapq
import math
from typing import Any

from archcad.building import Building, Opening
from archcad.design_check import _finding, door_links, standards


def _centre(o: Opening) -> tuple[float, float]:
    return o.rect.cx, o.rect.cy


def exit_door(b: Building) -> Opening | None:
    """The storey's way out: the entrance door, or on an upper floor the door into the stair."""
    out = next((o for o in b.openings if o.kind == "door" and o.exterior), None)
    if out is None:
        stairs = {r.name for r in b.rooms if r.occupancy == "stair"}
        out = next((o for a, far, o in door_links(b) if a in stairs or far in stairs), None)
    return out


def escape_routes(b: Building) -> dict[str, tuple[float, list[tuple[float, float]]]]:
    """For each room: (travel distance in mm, route points from its farthest corner to the entrance)."""
    links = door_links(b)
    entrance = exit_door(b)
    if entrance is None:
        return {}
    rooms_of: dict[int, set[str]] = {}
    for a, far, o in links:
        rooms_of[id(o)] = {a} | ({far} if far else set())
    doors = {id(o): o for _, _, o in links}
    # every way out counts: exterior doors and doors into a stair (a floor with two stairs has two exits)
    stairs = {r.name for r in b.rooms if r.occupancy == "stair"}
    exits = [o for a, far, o in links if (o.exterior and o.kind == "door") or a in stairs or far in stairs] or [entrance]
    # Dijkstra from the exits over doors; two doors connect when they open into a shared room
    dist = {id(o): 0.0 for o in exits}
    prev: dict[int, int] = {}
    heap = [(0.0, id(o)) for o in exits]
    while heap:
        d, k = heapq.heappop(heap)
        if d > dist.get(k, math.inf):
            continue
        for k2, o2 in doors.items():
            if k2 != k and rooms_of[k] & rooms_of[k2]:
                nd = d + math.dist(_centre(doors[k]), _centre(o2))
                if nd < dist.get(k2, math.inf):
                    dist[k2], prev[k2] = nd, k
                    heapq.heappush(heap, (nd, k2))
    out = {}
    for room in b.rooms:
        # the farthest point of the room from its nearest way out (corners, and the far ends of a long room)
        r = room.rect
        pts = [(r.x0, r.y0), (r.x1, r.y0), (r.x0, r.y1), (r.x1, r.y1)]
        if max(r.w, r.h) > 2 * min(r.w, r.h):
            n_ = math.ceil(max(r.w, r.h) / min(r.w, r.h))
            pts += [(r.x0 + r.w * i / n_, y) for i in range(1, n_) for y in (r.y0, r.y1)] if r.w > r.h else                    [(x, r.y0 + r.h * i / n_) for i in range(1, n_) for x in (r.x0, r.x1)]
        worst = None
        for p in pts:
            best = None
            for k, o in doors.items():
                if room.name not in rooms_of[k] or k not in dist:
                    continue
                c = _centre(o)
                total = dist[k] + math.dist(p, c)
                if best is None or total < best[0]:
                    path, n = [p, c], k
                    while n in prev:
                        n = prev[n]
                        path.append(_centre(doors[n]))
                    best = (total, path)
            if best and (worst is None or best[0] > worst[0]):
                worst = best
        if worst:
            out[room.name] = worst
    return out


def check_fire(b: Building, sprinklered: bool = False) -> list[dict[str, Any]]:
    f = standards()["fire"]
    out: list[dict[str, Any]] = []
    routes = escape_routes(b)
    # assumed, and stated in each programme: hotels above 15 m and malls (mercantile over 500 m2, NBC Part 4 Table 7) are sprinklered
    sprinklered = sprinklered or b.building_type in ("hotel", "mall")
    if routes:
        worst = max(routes, key=lambda n: routes[n][0])
        limit = f["travel_distance_max_m"]["sprinklered" if sprinklered else "unsprinklered"]
        by_type = f["travel_distance_max_m"].get("by_building_type", {}).get(b.building_type)
        if by_type:
            limit = by_type["sprinklered" if sprinklered else "unsprinklered"]
        out.append(_finding("fire: travel distance to the exit door", worst, round(routes[worst][0] / 1000, 1), limit,
                            routes[worst][0] / 1000 <= limit, f["travel_distance_max_m"]["confidence"],
                            "farthest point of the room to its nearest exit (entrance or stair), door to door"))
    entrance = exit_door(b)
    if entrance:
        need = f["exit_door_min_width_mm"]["value"]
        out.append(_finding("fire: exit door clear width", entrance.name, entrance.width, need, entrance.width >= need,
                            f["exit_door_min_width_mm"]["confidence"]))
    need = f["corridor_min_width_mm"]["value"]
    for r in b.rooms:
        if r.occupancy == "circulation":
            w = min(r.rect.w, r.rect.h)
            out.append(_finding("fire: corridor clear width", r.name, w, need, w >= need, f["corridor_min_width_mm"]["confidence"]))
    stair_need = f["stair_min_width_mm"]["dwelling"]
    for r in b.rooms:
        if r.occupancy in ("stair", "stairs", "staircase"):
            w = min(r.rect.w, r.rect.h)
            # a core 2 m or wider is a dog-leg: two flights side by side with a 100 mm well
            flight = (w - 100) / 2 if w >= 2 * stair_need else w
            out.append(_finding("fire: stair flight clear width", r.name, round(flight), stair_need, flight >= stair_need,
                                f["stair_min_width_mm"]["confidence"]))
    return out
