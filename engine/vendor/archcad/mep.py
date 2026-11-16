"""MEP design calculations from the building model (advisory, rule-based).

Point counts here are the single source used by both the MEP plan sheets and
the schedules, so a plan can never show a different number of lights or
sockets from its circuit schedule. Rules and their sources live in
`data/standards.json` ("mep" section); values marked there as assumptions
(design point loads, demand factor, occupancy per bedroom) are reported as
such on every schedule. This is a design aid, not a licensed engineer's design.
"""
from __future__ import annotations

import math
from typing import Any

from archcad.building import Building, Room
from archcad.design_check import standards

# 6 A socket outlets per room use (layout practice; drawn on the power plan)
SOCKETS = {"living": 6, "sleeping": 4, "kitchen": 5, "dining": 2, "circulation": 1, "bathroom": 1, "toilet": 0}
AC_ROOMS = ("sleeping", "living")
FAN_ROOMS = ("sleeping", "living", "dining")


def fan_points(room: Room) -> list[tuple[float, float]]:
    """Ceiling fans: one on the room centre; a room longer than the rule's limit gets one on the centre of each half."""
    from archcad.rules import value
    if room.occupancy not in FAN_ROOMS:
        return []
    r = room.rect
    if max(r.w, r.h) <= value("light.two_fans"):
        return [(r.cx, r.cy)]
    if r.w >= r.h:
        return [(r.x0 + r.w / 4, r.cy), (r.x1 - r.w / 4, r.cy)]
    return [(r.cx, r.y0 + r.h / 4), (r.cx, r.y1 - r.h / 4)]
WET = ("bathroom", "toilet")
MCB_SIZES = (32, 40, 63, 80, 100)


def fittings_needed(room: Room) -> int:
    """Lumen method: lux x area / (lumens x UF x MF), at least one fitting."""
    L = standards()["lighting"]
    lux = L["target_lux"].get(room.occupancy, L["target_lux"]["other"])
    return max(1, math.ceil(lux * room.area_m2 / (L["fitting_lumens"] * L["utilisation_factor"] * L["maintenance_factor"])))


def light_points(room: Room) -> list[tuple[float, float]]:
    """Ceiling light points: the lumen-method count on an even grid that follows the room's proportions (none in a
    lift shaft: the car carries its own light)."""
    if room.occupancy == "lift":
        return []
    r = room.rect
    n = fittings_needed(room)
    # a grid whose x and y pitch are within 2:1 of each other, then the fewest fittings >= n
    def dev(k: int) -> float:
        return abs(math.log((r.w / k) / (r.h / math.ceil(n / k))))
    even = [k for k in range(1, n + 1) if dev(k) <= math.log(2)]
    nx = min(even, key=lambda k: (k * math.ceil(n / k), dev(k))) if even else min(range(1, n + 1), key=dev)
    ny = math.ceil(n / nx)
    return [(r.x0 + r.w * (i + 0.5) / nx, r.y0 + r.h * (j + 0.5) / ny) for i in range(nx) for j in range(ny)]


def ac_tonnage(area_m2: float) -> float:
    """Split-AC capacity from floor area by the manufacturer rule-of-thumb chart."""
    sqft = round(area_m2 * 10.7639, 1)  # avoid 180.00000000000003 tipping into the next band
    chart = standards()["mep"]["hvac_IN"]["tonnage_by_area_sqft"]
    for limit, tr in chart:
        if sqft <= limit:
            return tr
    # beyond the chart: scale on the last band and round up to 0.5 TR
    limit, tr = chart[-1]
    return math.ceil(sqft / limit * tr * 2) / 2


def hvac(b: Building, top_floor: bool = True) -> dict[str, Any]:
    rule = standards()["mep"]["hvac_IN"]
    units = []
    for room in b.rooms:
        if room.occupancy not in AC_ROOMS:
            continue
        base = ac_tonnage(room.area_m2)
        adjusted = base + (rule["top_floor_add_tr"] if top_floor else 0.0)
        load = heat_load(b, room, top_floor)
        units.append({"tag": f"AC-{len(units) + 1:02d}", "room": room.name, "area_m2": round(room.area_m2, 2),
                      "area_sqft": round(room.area_m2 * 10.7639), "base_tr": base, "selected_tr": adjusted,
                      "calc_w": round(load), "calc_tr": round(load / 3517, 2),
                      "type": "wall split, inverter", "drain": "condensate to nearest floor trap or outside"})
    exhaust = [{"room": r.name, "fan": "wall/ceiling exhaust fan"} for r in b.rooms if r.occupancy in WET + ("kitchen",)]
    return {"units": units, "exhaust": exhaust, "total_tr": sum(u["selected_tr"] for u in units),
            "top_floor_adjustment": top_floor, "confidence": rule["confidence"]}


def heat_load(b: Building, room: Room, top_floor: bool = True) -> float:
    """Simplified peak cooling load of one room, W (see mep.hvac_IN.heat_load for every coefficient)."""
    h = standards()["mep"]["hvac_IN"]["heat_load"]
    r, fp, t = room.rect, b.footprint, b.exterior_wall
    U, cltd = h["u_w_m2k"], h["cltd_k"]
    height = b.ceiling / 1000
    q = 0.0
    for side, length, exterior in (("N", r.w, abs(r.y1 - (fp.y1 - t)) < 1), ("S", r.w, abs(r.y0 - (fp.y0 + t)) < 1),
                                    ("E", r.h, abs(r.x1 - (fp.x1 - t)) < 1), ("W", r.h, abs(r.x0 - (fp.x0 + t)) < 1)):
        if not exterior:
            continue
        glass = sum(o.width * o.height for o in b.openings if o.kind == "window" and o.room == room.name and o.side == side) / 1e6
        wall = max(0.0, length / 1000 * height - glass)
        q += wall * U["wall"] * cltd["wall"] + glass * (U["glass"] * cltd["glass"] + h["solar_w_m2_by_facade"][side] * h["shading_coefficient"])
    if top_floor:
        q += room.area_m2 * U["roof"] * cltd["roof"]
    people = h["occupants"].get(room.occupancy, 2)
    q += people * (h["people_w"]["sensible"] + h["people_w"]["latent"])
    q += len(light_points(room)) * standards()["lighting"]["fitting_watts"] + h["equipment_w"].get(room.occupancy, 100)
    air = people * h["fresh_air_l_s_per_person"] / 1000 * 1.2  # kg/s
    q += air * 1005 * (h["outdoor_db_c"] - h["indoor_db_c"]) + air * h["latent_g_per_kg"] / 1000 * 2.45e6
    return q * h["safety_factor"]


def electrical(b: Building, top_floor: bool = True) -> dict[str, Any]:
    e = standards()["mep"]["electrical_IN"]
    load = e["assumed_point_loads_w"]
    circuits: list[dict[str, Any]] = []

    def add(kind: str, description: str, points: int, watts: float, mcb: int, cable: float, rccb: bool, rooms: list[str]) -> None:
        circuits.append({"id": f"C{len(circuits) + 1:02d}", "kind": kind, "description": description, "points": points,
                         "load_w": round(watts), "mcb_a": mcb, "cable_mm2": cable, "rccb_30ma": rccb, "rooms": rooms})

    # lighting + fans, packed into circuits of <= 10 points and <= 800 W
    current: list[tuple[str, float]] = []
    rooms_on: list[str] = []

    def flush() -> None:
        if current:
            add("lighting", "Lights & fans: " + ", ".join(dict.fromkeys(rooms_on)), len(current), sum(w for _, w in current),
                e["mcb_a"]["lighting"], e["lighting_cable_mm2"], False, list(dict.fromkeys(rooms_on)))
            current.clear(); rooms_on.clear()

    for room in b.rooms:
        points = [("light", load["light"])] * len(light_points(room)) + [("fan", load["fan"])] * len(fan_points(room))
        for p in points:
            if len(current) + 1 > e["lighting_circuit_max_points"] or sum(w for _, w in current) + p[1] > e["lighting_circuit_max_w"]:
                flush()
            current.append(p); rooms_on.append(room.name)
    flush()

    for room in b.rooms:
        n = SOCKETS.get(room.occupancy, 1)
        if n and room.occupancy not in WET:
            add("socket-6a", f"6A sockets: {room.name}", n, n * load["socket_6a"], e["mcb_a"]["socket_6a"], e["socket_6a_circuit_cable_mm2"], True, [room.name])
    for room in b.rooms:
        if room.occupancy == "kitchen":
            for appliance in ("microwave / oven", "fridge / water purifier"):
                add("socket-16a", f"16A socket: {room.name} {appliance}", 1, load["socket_16a"], e["mcb_a"]["socket_16a"], e["power_cable_min_mm2"], True, [room.name])
        if room.occupancy in WET:
            add("geyser", f"Geyser: {room.name}", 1, load["geyser"], e["mcb_a"]["geyser"], e["power_cable_min_mm2"], True, [room.name])
    for unit in hvac(b, top_floor)["units"]:
        add("ac", f"{unit['tag']} {unit['selected_tr']} TR: {unit['room']}", 1, unit["selected_tr"] * load["ac_per_tr"],
            e["mcb_a"]["ac"], e["power_cable_min_mm2"], False, [unit["room"]])

    _voltage_drop(b, circuits, e["voltage_drop"])
    connected = sum(c["load_w"] for c in circuits)
    demand = connected * e["demand_factor"]
    current_a = demand / 230
    main = next((m for m in MCB_SIZES if m >= current_a * 1.25), MCB_SIZES[-1])
    notes = []
    if main > 63:
        notes.append("Demand exceeds a 63 A single-phase supply: consider a three-phase supply and phase balancing.")
    return {"circuits": circuits, "connected_w": connected, "demand_factor": e["demand_factor"], "demand_w": round(demand),
            "demand_current_a": round(current_a, 1), "main_mcb_a": main, "supply": "230 V single phase" if main <= 63 else "415 V three phase (recommended)",
            "rccb": f"{e['rccb_ma']} mA RCCB on socket, geyser and kitchen circuits", "notes": notes, "confidence": e["confidence"]}


def _voltage_drop(b: Building, circuits: list[dict[str, Any]], vd: dict[str, Any]) -> None:
    """Estimated run length and voltage drop per circuit; a failing circuit gets the next cable size."""
    db = next((o.rect for o in b.openings if o.kind == "door" and o.exterior), b.rooms[0].rect)  # DB beside the entrance
    sizes = sorted(float(k) for k in vd["mv_per_a_per_m"])
    for c in circuits:
        far = max(abs(x - db.cx) + abs(y - db.cy) for n in c["rooms"] for r in [b.room(n).rect]
                  for x, y in ((r.x0, r.y0), (r.x1, r.y0), (r.x0, r.y1), (r.x1, r.y1)))
        length = far / 1000 * vd["routing_factor"] + vd["drops_m"]
        amps = c["load_w"] / 230
        limit = vd["limit_pct"]["lighting" if c["kind"] == "lighting" else "other"]
        def pct(size: float) -> float:
            return vd["mv_per_a_per_m"][f"{size:g}"] * amps * length / 1000 / 230 * 100
        size = c["cable_mm2"]
        while pct(size) > limit and size < sizes[-1]:
            size = next(x for x in sizes if x > size)
        c.update(length_m=round(length, 1), vd_pct=round(pct(size), 2), vd_limit_pct=limit, cable_mm2=size)


def plumbing(b: Building) -> dict[str, Any]:
    p = standards()["mep"]["plumbing"]
    fixtures = []
    for room in b.rooms:
        if room.occupancy in WET:
            for fixture, dfu, trap, branch in (("WC", p["dfu"]["wc_private"], p["trap_mm"]["wc"], p["branch_mm"]["soil"]),
                                               ("Basin", p["dfu"]["lavatory"], p["trap_mm"]["lavatory"], p["branch_mm"]["waste"]),
                                               ("Shower", p["dfu"]["shower"], p["trap_mm"]["shower"], p["branch_mm"]["waste"])):
                fixtures.append({"room": room.name, "fixture": fixture, "dfu": dfu, "trap_mm": trap, "branch_mm": branch})
        elif room.occupancy == "kitchen":
            fixtures.append({"room": room.name, "fixture": "Kitchen sink", "dfu": p["dfu"]["kitchen_sink"],
                             "trap_mm": p["trap_mm"]["kitchen_sink"], "branch_mm": p["branch_mm"]["waste"]})
    bedrooms = sum(r.occupancy == "sleeping" for r in b.rooms)
    occupants = max(1, bedrooms * p["occupants_per_bedroom"])
    lpcd = p["water_lpcd"]["mig_lig_ews"]
    daily = occupants * lpcd
    return {"fixtures": fixtures, "total_dfu": sum(f["dfu"] for f in fixtures), "stack_mm": p["stack_mm"],
            "slope": {f"{p['branch_mm']['waste']} mm waste": f"{p['slope_percent']['up_to_65mm']}% (1:50)",
                      f"{p['branch_mm']['soil']} mm soil": f"{p['slope_percent']['75mm_and_over']}% (1:100)"},
            "occupants": occupants, "lpcd": lpcd, "daily_demand_l": daily,
            "flushing_l": occupants * p["water_lpcd"]["flushing_share"],
            "overhead_tank_l": int(math.ceil(daily * p["storage_days"] / 500) * 500),
            "confidence": p["confidence"]}
