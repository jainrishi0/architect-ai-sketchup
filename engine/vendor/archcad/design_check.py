"""Design and drafting checks against the encoded standards (advisory).

Rules come from `data/standards.json`, where every value carries its source
and confidence. Results are advisory: they flag likely problems early, but do
not certify code compliance. Each finding names the rule, the measured value,
the required value and how confident the rule's source is.
"""
from __future__ import annotations

from functools import lru_cache
import json
import math
import re
from pathlib import Path
from typing import Any

from archcad.building import Building, Opening, Rect

HABITABLE = ("living", "dining", "sleeping", "servant")


@lru_cache(maxsize=1)
def standards() -> dict[str, Any]:
    return json.loads((Path(__file__).with_name("data") / "standards.json").read_text(encoding="utf-8"))


# Severity of a failed rule, by rule prefix (first match wins). Life safety is critical; code
# minimums, privacy at the entrance and the kitchen aisle are major; planning conventions are
# moderate; traditional guidance (Vastu) and drafting presentation are minor.
SEVERITY = (("fire:", "critical"), ("IN-NBC", "major"), ("zoning: entrance", "major"), ("zoning: private door", "major"),
            ("NKBA work aisle", "major"), ("drafting: duplicate", "moderate"), ("drafting: every layer", "moderate"), ("drafting: no text", "minor"), ("zoning:", "moderate"), ("NKBA", "moderate"),
            ("structure: column to column span", "major"), ("structure: every column", "major"), ("structure:", "moderate"),
    ("services: wet room", "major"), ("hotel: two or more escape", "critical"), ("restaurant: guest toilets", "major"),
    ("office:", "moderate"), ("restaurant:", "moderate"), ("hotel:", "moderate"), ("services:", "moderate"), ("bath: master", "major"), ("bath: a common", "major"), ("bath:", "moderate"), ("vastu:", "minor"), ("plotted text", "minor"), ("standard drawing scale", "minor"))
LEVELS = ("critical", "major", "moderate", "minor", "informational")


def severity(rule: str) -> str:
    return next((sev for prefix, sev in SEVERITY if rule.startswith(prefix)), "moderate")


def _finding(rule: str, subject: str, measured: Any, required: Any, ok: bool, confidence: str, note: str = "") -> dict[str, Any]:
    return {"rule": rule, "subject": subject, "measured": measured, "required": required,
            "status": "pass" if ok else "fail", "severity": "informational" if ok else severity(rule),
            "confidence": confidence, **({"note": note} if note else {})}


def check_building(b: Building, profile: str = "IN-NBC-2016") -> list[dict[str, Any]]:
    p = standards()["profiles"][profile]
    conf = p["confidence"]
    out: list[dict[str, Any]] = []

    habitable = sorted((r for r in b.rooms if r.occupancy in HABITABLE), key=lambda r: -r.area_m2)
    for i, room in enumerate(habitable):
        key = "habitable_first" if i == 0 else "habitable_other"
        req = p["rooms"][key]
        w = min(room.rect.w, room.rect.h)
        out.append(_finding(f"{profile} {key} area", room.name, round(room.area_m2, 2), req["min_area_m2"],
                            room.area_m2 >= req["min_area_m2"] - 1e-9, conf[f"rooms.{key}"]))
        out.append(_finding(f"{profile} {key} width", room.name, w, req["min_width_mm"], w >= req["min_width_mm"], conf[f"rooms.{key}"]))
    for room in b.rooms:
        key = {"kitchen": "kitchen", "bathroom": "bathroom", "toilet": "toilet"}.get(room.occupancy)
        if not key:
            continue
        req = p["rooms"][key]
        w = min(room.rect.w, room.rect.h)
        out.append(_finding(f"{profile} {key} area", room.name, round(room.area_m2, 2), req["min_area_m2"],
                            room.area_m2 >= req["min_area_m2"] - 1e-9, conf[f"rooms.{key}"]))
        out.append(_finding(f"{profile} {key} width", room.name, w, req["min_width_mm"], w >= req["min_width_mm"], conf[f"rooms.{key}"]))

    # floor-to-ceiling height: habitable rooms use the storey ceiling; wet rooms
    # are drawn with a 2400 false ceiling (see drawing._rcp)
    # (not on a floor nobody lives or works on, such as a stilt: its clear height is the city's stilt rule)
    if not all(r.occupancy in ("parking", "circulation", "court", "lift", "stair", "store", "duct") for r in b.rooms):
        out.append(_finding(f"{profile} habitable ceiling height", "all habitable rooms", b.ceiling,
                            p["heights"]["habitable_min_mm"], b.ceiling >= p["heights"]["habitable_min_mm"], conf["heights.habitable_min_mm"]))
    if any(r.occupancy in ("bathroom", "toilet") for r in b.rooms):
        out.append(_finding(f"{profile} wet-room ceiling height", "bath / WC false ceiling", 2400,
                            p["heights"]["wet_min_mm"], 2400 >= p["heights"]["wet_min_mm"], conf["heights.wet_min_mm"]))

    ratio_min = p["daylight"]["habitable_opening_to_floor_min"]
    for room in b.rooms:
        if room.occupancy not in HABITABLE + ("kitchen",):
            continue
        glazing = sum(o.width * o.height for o in b.openings if o.kind == "window" and o.room == room.name) / 1e6
        area = room.area_m2
        joined = ""
        if room.occupancy in ("living", "dining"):  # an open-plan living / dining (an opening of 1.5 m or more) is one space
            for o in b.openings:
                if o.kind != "opening" or o.width < 1500:
                    continue
                pair = [r for r in b.rooms if r.occupancy in ("living", "dining") and (r.name == o.room or touch_across(r.rect, o.rect))]
                if room in pair and len(pair) == 2:
                    other = pair[0] if pair[1] is room else pair[1]
                    glazing += sum(w.width * w.height for w in b.openings if w.kind == "window" and w.room == other.name) / 1e6
                    area += other.area_m2
                    joined = f" (open to {other.name})"
        ratio = glazing / area if area else 0
        out.append(_finding(f"{profile} daylight opening ratio", room.name, round(ratio, 3), ratio_min, ratio >= ratio_min,
                            conf["daylight.habitable_opening_to_floor_min"], f"{glazing:.2f} m2 glazing / {area:.2f} m2 floor{joined}"))
    from archcad.fire import check_fire  # fire imports this module
    from archcad.services import check_services  # these modules import this one
    from archcad.structure import frame
    ac = [r.name for r in b.rooms if r.occupancy in ("sleeping", "living")]
    from archcad.rules import check_rules  # furniture and fixture clearances from the rule base
    out = out + check_rules(b)
    if b.building_type != "residential":  # house zoning, kitchen and bath-count rules do not apply
        from archcad.commercial import check_commercial
        return out + check_fire(b) + frame(b).findings + check_services(b, ac) + check_commercial(b)
    return out + check_zoning(b) + check_privacy(b) + check_kitchens(b) + check_fire(b) + check_bathrooms(b) + frame(b).findings + check_services(b, ac)


def touch_across(room: Rect, wall: Rect) -> bool:
    """The room's face meets the far face of an opening's wall rectangle."""
    tol = 1e-6
    if wall.w <= wall.h:  # opening in a north-south wall
        return (abs(room.x0 - wall.x1) < tol or abs(room.x1 - wall.x0) < tol) and room.y0 <= wall.cy <= room.y1
    return (abs(room.y0 - wall.y1) < tol or abs(room.y1 - wall.y0) < tol) and room.x0 <= wall.cx <= room.x1


def door_links(b: Building) -> list[tuple[str, str | None, Opening]]:
    """(room, room on the far side or None for outside, opening) for every door and opening."""
    return [(o.room, next((r.name for r in b.rooms if r.name != o.room and touch_across(r.rect, o.rect)), None), o)
            for o in b.openings if o.kind != "window"]


def zone_of(occupancy: str) -> str:
    return next((z for z, occs in standards()["zoning"]["zones"].items() if occupancy in occs), "other")


def master_bedroom(b: Building) -> str | None:
    """The room named "master", else the largest bedroom."""
    beds = sorted((r for r in b.rooms if r.occupancy == "sleeping"), key=lambda r: ("master" not in r.name.lower(), -r.area_m2))
    return beds[0].name if beds else None


def sees(b: Building, p0: tuple[float, float], p1: tuple[float, float]) -> bool:
    """True when the straight line p0 to p1 stays inside rooms and door / opening gaps (no wall in the way)."""
    gaps = [o.rect for o in b.openings if o.kind != "window"]
    n = max(8, int(math.dist(p0, p1) // 20))  # finer than the thinnest wall (100 mm)
    for k in range(1, n):
        x, y = p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n
        if not any(r.rect.x0 <= x <= r.rect.x1 and r.rect.y0 <= y <= r.rect.y1 for r in b.rooms) and not any(
                g.x0 - 60 <= x <= g.x1 + 60 and g.y0 - 60 <= y <= g.y1 + 60 for g in gaps):
            return False
    return True


def check_privacy(b: Building) -> list[dict[str, Any]]:
    """Sightlines (homes): from the front door, and from the middle of the living and dining rooms, no line of sight
    to a toilet door; from the front door none to a bedroom door either. Design guides call a toilet door on view
    from the entry or the living room a common floor-plan fault (docs/knowledge/ZONING_AND_SPACE_PLANNING.md, 6)."""
    if b.building_type != "residential":
        return []
    conf = standards()["zoning"]["confidence"]
    occ = {r.name: r.occupancy for r in b.rooms}
    links = door_links(b)
    foyers = [r.name for r in b.rooms if r.occupancy == "foyer" and re.search(r" [A-Z]$", r.name)]
    if len(foyers) > 1:  # a floor of flats: each flat from its own door off the common lobby
        flats = []
        for f in foyers:
            tag = f[-2:]
            front = next((o for a, far, o in links if f in (a, far) and o.kind == "door"
                          and not ((far if a == f else a) or tag).endswith(tag)), None)  # the door to the lobby
            if front is not None:
                flats.append((front, tag))
    else:
        front = next((o for o in b.openings if o.kind == "door" and o.exterior and occ.get(o.room) not in ("utility", "kitchen", "servant")), None)
        flats = [(front, "")] if front is not None else []
    out: list[dict[str, Any]] = []
    for front, tag in flats:
        eyes = [("the front door", (front.rect.cx, front.rect.cy))]
        eyes += [(r.name, (r.rect.cx, r.rect.cy)) for r in b.rooms if r.occupancy in ("living", "dining") and r.name.endswith(tag)]
        out += _sightlines(b, occ, links, front, eyes, tag, conf)
    return out


def _sightlines(b: Building, occ: dict, links: list, front, eyes: list, tag: str, conf: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for a, far, o in links:
        if o is front or o.kind != "door" or not a.endswith(tag):
            continue
        kinds = {occ.get(a), occ.get(far)}
        wet, bed = bool(kinds & {"bathroom", "toilet"}), "sleeping" in kinds
        if not (wet or bed):
            continue
        name = a if occ.get(a) in ("bathroom", "toilet", "sleeping") else far
        if wet and bed:
            continue  # an attached bath's door is inside its bedroom
        seen = [who for who, eye in (eyes if wet else eyes[:1]) if sees(b, eye, (o.rect.cx, o.rect.cy))]
        what = "toilet door out of sight of the entry, living and dining" if wet else "bedroom door out of sight of the front door"
        out.append(_finding(f"zoning: {what}", str(name), ", ".join(seen) or "not seen", "not seen", not seen, conf))
    return out


def check_zoning(b: Building) -> list[dict[str, Any]]:
    """Intimacy gradient: entrance into the public zone, private doors away from it,
    master bedroom deepest, and the adjacency matrix (essential = shared wall,
    keep apart = no direct door)."""
    z = standards()["zoning"]
    conf = z["confidence"]
    occ = {r.name: r.occupancy for r in b.rooms}
    out: list[dict[str, Any]] = []
    entrances = [o for o in b.openings if o.kind == "door" and o.exterior]
    if not entrances:
        return out
    if sum(o_ == "foyer" for o_ in occ.values()) > 1 or "parking" in occ.values():
        return out  # the common entrance of a block of flats: the dwelling zoning applies inside each flat, not here
    e = entrances[0]
    ezone = zone_of(occ[e.room])
    out.append(_finding("zoning: entrance opens into the public zone", e.room, ezone, " or ".join(z["entrance_room_zones"]),
                        ezone in z["entrance_room_zones"], conf))
    links = door_links(b)
    private = [(a if zone_of(occ[a]) == "private" else far, o) for a, far, o in links
               if o is not e and (zone_of(occ[a]) == "private" or (far and zone_of(occ[far]) == "private"))]
    dist: dict[str, float] = {}
    for name, o in private:
        dist[name] = min(dist.get(name, math.inf), math.dist((e.rect.cx, e.rect.cy), (o.rect.cx, o.rect.cy)))
    if dist:
        nearest = min(dist, key=dist.get)
        need = z["private_door_min_distance_from_entrance_mm"]
        out.append(_finding("zoning: private door distance from entrance", nearest, round(dist[nearest]), need, dist[nearest] >= need, conf))
    master = master_bedroom(b)
    beds = {n: d for n, d in dist.items() if occ[n] == "sleeping"}
    if z["master_bedroom_deepest"] and master in beds and len(beds) > 1:
        # shortcut: straight-line door distance, not walking distance; fine for single-corridor plans
        deepest = max(beds, key=beds.get)
        # within 1.5 m of the deepest counts: two suites facing each other at the end of a passage are equally private
        ok = deepest == master or beds[master] >= beds[deepest] - 1500
        out.append(_finding("zoning: master bedroom is the deepest bedroom", master,
                            f"{beds[master]:.0f} mm (deepest: {deepest} {beds[deepest]:.0f} mm)",
                            "farthest bedroom door from the entrance (1.5 m tolerance)", ok, conf))
    rects = {r.name: r.rect for r in b.rooms}
    gap = b.partition + 1e-6
    def touching(a: Rect, c: Rect) -> bool:
        ox, oy = min(a.x1, c.x1) - max(a.x0, c.x0), min(a.y1, c.y1) - max(a.y0, c.y0)
        return (ox > 0 and -1e-6 <= max(c.y0 - a.y1, a.y0 - c.y1) <= gap) or (oy > 0 and -1e-6 <= max(c.x0 - a.x1, a.x0 - c.x1) <= gap)
    direct = {frozenset((a, far)) for a, far, _ in links if far}
    for p, q, code in z["adjacency"]["pairs"]:
        rooms_p = [n for n, o in occ.items() if o == p]
        rooms_q = [n for n, o in occ.items() if o == q]
        if not rooms_p or not rooms_q:
            continue
        if code == 2:
            ok = any(touching(rects[a], rects[c]) for a in rooms_p for c in rooms_q)
            out.append(_finding(f"zoning: {p} adjoins {q} (essential)", f"{p} / {q}", "adjoining" if ok else "apart", "adjoining", ok, conf))
        elif code == -1:
            bad = [f"{a}-{c}" for a in rooms_p for c in rooms_q if frozenset((a, c)) in direct]
            out.append(_finding(f"zoning: no direct door {p} to {q} (keep apart)", f"{p} / {q}", ", ".join(bad) or "none", "none", not bad, conf))
    # service rooms: reached from circulation, the kitchen or other service rooms, never through a private room
    for name, o in occ.items():
        if zone_of(o) != "service":
            continue
        via = {far if a == name else a for a, far, _ in links if name in (a, far) and far}
        private_only = bool(via) and all(zone_of(occ[v]) == "private" for v in via)
        out.append(_finding("zoning: service room not reached through a private room", name, ", ".join(sorted(via)) or "outside",
                            "circulation, kitchen or service", not private_only, conf))
    # wet rooms (kitchen and baths) cluster round one plumbing stack
    # measured as soil stacks against baths: baths should pair up back to back or side by side on shared stacks.
    # The kitchen's own waste stack on its outer wall is normal practice (reviewed plans, batch 06) and is not
    # counted; that every wet room reaches a stack within 2 m is checked in archcad.services.
    baths = [r for r in b.rooms if r.occupancy in ("bathroom", "toilet")]
    if baths:
        from archcad.services import stacks
        soil = [st for st in stacks(b) if not st.get("waste_only")]
        allowed = math.ceil(len(baths) / 2) + 1
        out.append(_finding("zoning: wet rooms cluster round one stack", "baths", f"{len(soil)} stacks for {len(baths)} baths",
                            f"<= {allowed}", len(soil) <= allowed, conf, "baths share soil stacks in pairs or clusters"))
    # the front door opens into the foyer when the plan has one (reviewed Indian plans: foyer, then living)
    foyers = [r for r in b.rooms if r.occupancy == "foyer"]
    front = next((o for o in b.openings if o.kind == "door" and o.exterior and b.room(o.room).occupancy not in ("utility", "kitchen", "servant")), None)
    if foyers and front is not None and b.building_type == "residential":
        out.append(_finding("zoning: the entrance opens into the foyer", front.room, b.room(front.room).occupancy, "foyer",
                            b.room(front.room).occupancy == "foyer", conf))
    # proportions: long strip rooms read as badly planned (reviewed Indian plans keep rooms near 1:1 to 1:1.5)
    if b.building_type == "residential":
        for r in b.rooms:
            limit = {"living": 1.75, "dining": 1.75, "sleeping": 1.75, "servant": 1.8, "study": 1.8, "kitchen": 2.0}.get(r.occupancy)
            if limit:
                a = max(r.rect.w, r.rect.h) / max(min(r.rect.w, r.rect.h), 1)
                out.append(_finding("zoning: room proportion", r.name, round(a, 2), f"<= {limit}", a <= limit, conf))
        # size order: the dining room is not larger than the kitchen (x 1.25) or any bedroom; the living room is the
        # largest family room (not smaller than the master bedroom)
        by = lambda o: [r for r in b.rooms if r.occupancy == o]  # noqa: E731
        din, kit, beds, liv = by("dining"), by("kitchen"), by("sleeping"), by("living")
        if din and kit and beds:
            d = max(r.area_m2 for r in din)
            cap = min(1.25 * max(r.area_m2 for r in kit), min(r.area_m2 for r in beds))
            out.append(_finding("zoning: dining no larger than the kitchen and the bedrooms", din[0].name, round(d, 1),
                                f"<= {cap:.1f}", d <= cap + 0.05, conf))
        if liv and beds:
            m = b.room(master_bedroom(b)).area_m2 if master_bedroom(b) else 0
            lv = max(r.area_m2 for r in liv)
            out.append(_finding("zoning: living room at least the master bedroom's size", liv[0].name, round(lv, 1),
                                f">= {m:.1f}", lv >= m - 0.05, conf))
    if len(beds) >= 2 and master_bedroom(b):  # the master is the largest bedroom
        m = b.room(master_bedroom(b)).area_m2
        big = max(beds, key=lambda r: r.area_m2)
        out.append(_finding("zoning: master bedroom is the largest bedroom", master_bedroom(b), round(m, 1),
                            f">= {big.area_m2:.1f} ({big.name})", m >= big.area_m2 - 0.05, conf))
    # a working kitchen is at least 2.1 m (7 ft) wide: a single-wall kitchen; NBC allows 1.8 m
    for r in b.rooms:
        if r.occupancy == "kitchen" and b.building_type == "residential":
            w = min(r.rect.w, r.rect.h)
            out.append(_finding("zoning: kitchen working width", r.name, round(w), ">= 2100", w >= 2100, conf))
    # every bedroom opens straight off the circulation, the dining room or the foyer: not through a dressing room,
    # another bedroom or a service room (the owner's rule: no separate lobby for each room)
    if b.building_type == "residential":
        occ_ = {r.name: r.occupancy for r in b.rooms}
        for r in b.rooms:
            if r.occupancy != "sleeping":
                continue
            hosts = {far if a == r.name else a for a, far, _ in door_links(b) if r.name in (a, far) and far}
            ok = any(occ_.get(h) in ("circulation", "dining", "foyer") for h in hosts)
            out.append(_finding("zoning: bedroom opens off the lobby / dining", r.name, ", ".join(sorted(hosts)) or "none",
                                "lobby, dining or foyer", ok, conf))
    # no leftover space: every part of the floor belongs to a room (a strip no room uses is wasted and unbuildable)
    fp, t, half = b.footprint, b.exterior_wall, b.partition / 2 + 5
    inner = (fp.x0 + t, fp.y0 + t, fp.x1 - t, fp.y1 - t)
    step, loose = 100.0, 0
    y = inner[1] + step / 2
    while y < inner[3]:
        x = inner[0] + step / 2
        while x < inner[2]:
            if not any(r.rect.x0 - half <= x <= r.rect.x1 + half and r.rect.y0 - half <= y <= r.rect.y1 + half for r in b.rooms):
                loose += 1
            x += step
        y += step
    left = loose * step * step / 1e6
    out.append(_finding("zoning: no leftover floor outside the rooms", "plan", f"{left:.2f} m2", "<= 1.0 m2", left <= 1.0, conf))
    # circulation share of the floor
    carpet = sum(r.area_m2 for r in b.rooms)
    circ = sum(r.area_m2 for r in b.rooms if r.occupancy == "circulation")
    if carpet:
        out.append(_finding("zoning: circulation share of the carpet area", "plan", round(circ / carpet, 3), z["circulation_max_ratio"],
                            circ / carpet <= z["circulation_max_ratio"], conf, f"{circ:.1f} m2 of {carpet:.1f} m2"))
    return out


def check_kitchens(b: Building) -> list[dict[str, Any]]:
    """NKBA work triangle (each leg, total) and work aisle for every kitchen."""
    from archcad.interiors import aisles, kitchen, work_triangle  # interiors imports this module
    e = standards()["ergonomics"]["kitchen"]
    conf = e["confidence"]
    lo, hi, tot = e["work_triangle_leg_min_mm"], e["work_triangle_leg_max_mm"], e["work_triangle_total_max_mm"]
    out: list[dict[str, Any]] = []
    for room in b.rooms:
        if room.occupancy != "kitchen":
            continue
        fs = kitchen(b, room)  # kitchen only: layout scoring calls this for every candidate
        legs = work_triangle(fs)
        for leg, length in zip(("sink-hob", "hob-fridge", "fridge-sink"), legs):
            out.append(_finding(f"NKBA work triangle leg {leg}", room.name, round(length), f"{lo}-{hi}", lo <= length <= hi, conf,
                                "measured centre to centre"))
        if legs:
            out.append(_finding("NKBA work triangle total", room.name, round(sum(legs)), tot, sum(legs) <= tot, conf))
        for label, clear in aisles(fs, room.rect):
            out.append(_finding("NKBA work aisle (one cook)", f"{room.name} {label}", round(clear), e["work_aisle_one_cook_min_mm"],
                                clear >= e["work_aisle_one_cook_min_mm"], conf))
    return out


def check_bathrooms(b: Building) -> list[dict[str, Any]]:
    """Baths: the master's is attached; a guest toilet opens from circulation (3+ bedrooms); every bedroom has an
    attached bath (4+ bedrooms); bath proportions within the standard modules."""
    bt = standards()["bathrooms"]
    conf = bt["confidence"]
    occ = {r.name: r.occupancy for r in b.rooms}
    out: list[dict[str, Any]] = []
    baths = [r for r in b.rooms if r.occupancy in ("bathroom", "toilet")]
    if not baths:
        return out
    via = {r.name: {far if a == r.name else a for a, far, _ in door_links(b) if r.name in (a, far) and far} for r in baths}
    # a bath entered through its bedroom's own dressing room (bedroom, dress, toilet) is attached to that bedroom
    links = door_links(b)
    def owner(h: str) -> str:
        if occ.get(h) != "dress":
            return h
        beyond = {far if a == h else a for a, far, _ in links if h in (a, far) and far} - {h}
        return next((x for x in beyond if occ.get(x) == "sleeping"), h)
    via = {n: {owner(h) for h in v} for n, v in via.items()}
    attached = {n: next(iter(v)) for n, v in via.items() if len(v) == 1 and occ[next(iter(v))] == "sleeping"}
    beds = [r.name for r in b.rooms if r.occupancy == "sleeping"]
    master = master_bedroom(b)
    tag_ = (lambda n: n.rsplit(" ", 1)[1] if re.search(r" [A-Z]$", n) else "")  # flats of an apartment floor
    tags_ = sorted({tag_(n) for n in beds})
    masters = [master] if len(tags_) < 2 else [  # a floor of flats: each flat's own master bedroom
        next((n for n in beds if tag_(n) == t_ and "master" in n.lower()),
             max((r for r in b.rooms if r.name in beds and tag_(r.name) == t_), key=lambda r: r.area_m2).name) for t_ in tags_]
    for m_ in [m_ for m_ in masters if m_ and sum(tag_(n) == tag_(m_) for n in beds) >= 2]:  # one bedroom: attached or common
        ok = m_ in attached.values()
        out.append(_finding("bath: master bedroom has an attached bath", m_, "attached" if ok else "none", "attached", ok, conf))
    # an apartment floor holds several flats (rooms tagged " A", " B", ...): the count rule applies per flat
    per_flat: dict[str, list[str]] = {}
    for n in beds:
        per_flat.setdefault(n.rsplit(" ", 1)[1] if re.search(r" [A-Z]$", n) else "", []).append(n)
    if max((len(v) for v in per_flat.values()), default=0) >= 4:
        missing = [n for v in per_flat.values() if len(v) >= 4 for n in v if n not in attached.values()]
        out.append(_finding("bath: every bedroom has an attached bath (4+ bedrooms)", "bedrooms", ", ".join(missing) or "all", "all", not missing, conf))
    if len(beds) >= 2:
        guest = [n for n, v in via.items() if v and all(zone_of(occ[x]) in ("circulation", "public", "semi_private") or occ[x] == "foyer" for x in v)]
        out.append(_finding("bath: a common or guest toilet opens from circulation", "plan", ", ".join(guest) or "none", "at least one", bool(guest), conf))
    for r in baths:
        w, h = sorted((r.rect.w, r.rect.h))
        short = 1200 if r.occupancy == "bathroom" else 1000  # clear width: NBC bath 1.2 m; a WC-and-basin powder room less
        lin = bt["linear"]  # a linear bath (fixtures in a row) may be longer if it is wide enough
        ok = w >= short and (h / w <= bt["max_aspect"] or (w >= lin["min_width_mm"] and h / w <= lin["max_aspect"]))
        out.append(_finding("bath: proportions within the standard modules", r.name, f"{w:.0f} x {h:.0f}",
                            f"short side >= {short}, ratio <= {bt['max_aspect']} (linear: >= {lin['min_width_mm']} wide, <= {lin['max_aspect']})", ok, conf))
    return out


def check_accessibility(b: Building) -> list[dict[str, Any]]:
    """HGSUA 2021 (advisory for homes): door widths, a turning circle in living, one bedroom and one bath."""
    a = standards()["accessibility_IN"]
    conf = a["confidence"]
    out: list[dict[str, Any]] = []
    for o in b.openings:
        if o.kind not in ("door", "opening"):
            continue
        need = a["entrance_door_min_mm"] if o.exterior else a["internal_door_min_mm"]
        out.append(_finding("accessibility: door clear width", f"{o.name} ({o.room})", o.width, need, o.width >= need, conf))
    for occ in ("living", "sleeping", "bathroom"):
        rooms = [r for r in b.rooms if r.occupancy == occ]
        if rooms:
            best = max(rooms, key=lambda r: min(r.rect.w, r.rect.h))
            w = min(best.rect.w, best.rect.h)
            out.append(_finding(f"accessibility: {a['turning_circle_mm']} turning circle fits ({occ})", best.name, w,
                                a["turning_circle_mm"], w >= a["turning_circle_mm"], conf, "smaller side of the room; furniture not deducted"))
    baths = [r for r in b.rooms if r.occupancy in ("bathroom", "toilet")]
    if baths:
        need = sorted(a["accessible_toilet_min_mm"])
        best = max(baths, key=lambda r: min(r.rect.w, r.rect.h))
        have = sorted((best.rect.w, best.rect.h))
        out.append(_finding("accessibility: one accessible toilet", best.name, f"{have[0]:.0f} x {have[1]:.0f}",
                            f"{need[0]} x {need[1]}", have[0] >= need[0] and have[1] >= need[1], conf))
    return out


def search_dimensions(term: str) -> list[dict[str, Any]]:
    """Items in the dimension database whose name contains every word of `term`."""
    words = term.lower().split()
    return [i for i in standards()["dimensions"]["items"] if all(w in i["item"] for w in words)]


def check_sheets(sheets: list[Any]) -> list[dict[str, Any]]:
    """Drafting checks on generated sheets: plotted text height and scale."""
    d = standards()["drafting"]
    min_text = d["lettering_heights_mm"]["min_plotted_mm"]
    allowed = set(d["scales"]["iso_5455_preferred"]) | set(d["scales"]["practice_additional"])
    out = []
    for sheet in sheets:
        lines = [(e.layer, *sorted([e.values[:2], e.values[2:4]])) for e in sheet.entities if e.kind == "LINE"]
        dups = len(lines) - len(set(lines))
        zero = sum(1 for _, a, c in lines if a == c)
        out.append(_finding("drafting: duplicate or zero-length lines", sheet.name, dups + zero, 0, dups + zero == 0, "high (geometry)"))
        layers = standards()["layers"]["items"]
        unknown = sorted({e.layer for e in sheet.entities} - set(layers))
        out.append(_finding("drafting: every layer is in the office layer standard", sheet.name, ", ".join(unknown) or "all known", "all known", not unknown, "high"))
        misplaced = sum(1 for e in sheet.entities if e.kind == "TEXT" and not layers.get(e.layer, {}).get("annotation", True))
        out.append(_finding("drafting: no text on geometry layers", sheet.name, misplaced, 0, misplaced == 0, "high"))
        heights = [e.values[2] / sheet.scale for e in sheet.entities if e.kind == "TEXT"]
        smallest = round(min(heights), 2) if heights else None
        out.append(_finding("plotted text height (ISO 3098 series)", sheet.name, smallest, min_text,
                            smallest is None or smallest >= min_text - 1e-6, d["lettering_heights_mm"]["confidence"]))
        out.append(_finding("standard drawing scale", sheet.name, f"1:{sheet.scale}", "ISO 5455 or common practice",
                            sheet.scale in allowed, d["scales"]["confidence"],
                            "" if sheet.scale in set(d["scales"]["iso_5455_preferred"]) else "practice scale, not ISO 5455 preferred"))
    return out


def summarise(findings: list[dict[str, Any]]) -> dict[str, Any]:
    fails = sorted((f for f in findings if f["status"] == "fail"), key=lambda f: LEVELS.index(f.get("severity", "moderate")))
    return {"checked": len(findings), "passed": len(findings) - len(fails), "failed": len(fails),
            "by_severity": {lv: sum(f.get("severity") == lv for f in fails) for lv in LEVELS[:-1]},
            "failures": [f"[{f.get('severity', 'moderate').upper()}] {f['subject']}: {f['rule']} {f['measured']} vs {f['required']} ({f['confidence']})" for f in fails]}
