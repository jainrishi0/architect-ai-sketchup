"""Office, restaurant and hotel-floor plans from a programme, through the same spec and drawing pipeline.

Sizing and planning rules come from standards.json -> programmes (office, restaurant, hotel), with sources
listed there and in docs/knowledge/PLAN_REFERENCE_DATA.md. Plans are laid out in bands across a rectangular
floor (front band at the entrance, the main space in the middle, the core or back of house at the back);
each band's rooms widen to fill the floor. Doors and windows are placed by archcad.layout's opening rules.

Every figure is a planning figure, not a code requirement, except where a source says otherwise.
Toilet counts follow NBC 2016 Part 9 Sec 2 Table 1 (rule toilet.office_counts) and are listed in the assumptions.
"""
from __future__ import annotations

import math
from typing import Any

from archcad.building import Building, Rect, Room
from archcad.design_check import _finding, standards
from archcad.rules import value

EXT, PART = 200.0, 100.0
COMMERCIAL = ("open office", "meeting", "cabin", "reception", "pantry", "server", "toilet block",
              "dining hall", "commercial kitchen", "dishwash", "cold room", "staff room", "lift", "linen",
              "plant", "handwash", "sales floor")
TOILET_ASSUMPTION = ("toilet counts: WC 1 per 25 men and 1 per 15 women, basin 1 per 25, urinals by the NBC scale, half the staff taken as men (NBC 2016 Part 9 Sec 2 Table 1; rule toilet.office_counts)")


def _scale(n: int, bands: list[list[int]]) -> int:
    """Count from an NBC band table [[up to, count], ...]; beyond it add 3 percent to 200 and 2.5 percent above."""
    for upto, count in bands:
        if n <= upto:
            return count
    return bands[-1][1] + math.ceil(0.03 * (min(n, 200) - bands[-1][0])) + math.ceil(0.025 * max(0, n - 200))


def office_fixtures(people: int) -> dict[str, dict[str, int]]:
    """WCs, basins and urinals for the men's and women's toilets (NBC 2016 Part 9 Sec 2 Table 1)."""
    r = value("toilet.office_counts")
    men, women = math.ceil(people / 2), people // 2
    return {"Toilets Men": {"wc": max(1, math.ceil(men / r["wc_men"])), "basin": max(1, math.ceil(men / r["basin"])),
                            "urinal": _scale(men, r["urinal"])},
            "Toilets Women": {"wc": max(1, math.ceil(women / r["wc_women"])), "basin": max(1, math.ceil(women / r["basin"]))}}


def restaurant_fixtures(seats: int) -> dict[str, dict[str, int]]:
    """Guest toilets by seats (NBC 2016 Part 9 Sec 2 Table 10): a basin for every WC."""
    r = value("toilet.restaurant_counts")
    base = math.ceil(min(seats, 200) / r["wc_men_per"])
    extra = math.ceil(max(0, seats - 200) / r["over_200_per"])
    men, women = base + extra, r["wc_women_per_50"] * base + extra
    urinals = math.ceil(math.ceil(seats * r["male_share"]) / r["urinal_per"])
    return {"Toilets Men": {"wc": men, "basin": men, "urinal": urinals}, "Toilets Women": {"wc": women, "basin": women}}


def _toilet_width(c: dict[str, int]) -> float:
    """Band width for a toilet room: 1000 cubicles on the back wall; door, then basins and urinals at 700 on the front."""
    return math.ceil(max(2400, 1000 * c["wc"] + 400, 1600 + 700 * (c["basin"] + c.get("urinal", 0))) / 100) * 100


# ---------------------------------------------------------------- shared band layout

def _bands(bands: list[tuple[float, list[tuple[str, str, float]]]], W: float) -> dict[str, tuple[Rect, str]]:
    """Stack bands from the entrance (y = 0) back; each band's rooms (name, occupancy, nominal width)
    share the floor width in proportion to their nominal widths."""
    out: dict[str, tuple[Rect, str]] = {}
    y = 0.0
    for depth, rooms in bands:
        total = sum(w for _, _, w in rooms) or 1
        x = 0.0
        for k, (name, occ, w) in enumerate(rooms):
            ww = W - x if k == len(rooms) - 1 else round(W * w / total / 50) * 50
            out[name] = (Rect(x, y, x + ww, y + depth), occ)
            x += ww
        y += depth
    return out


def _spec(name: str, kind: str, tiles: dict[str, tuple[Rect, str]], passage: str, programme: dict[str, Any],
          storey_height: float = 3300, ceiling: float = 2700, entrance: bool = True,
          attached: dict[str, str] | None = None, extra_doors: list[dict[str, Any]] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    from archcad.layout import _finish
    W = max(t.x1 for t, _ in tiles.values())
    D = max(t.y1 for t, _ in tiles.values())
    interior = Rect(EXT, EXT, EXT + W, EXT + D)
    rects = {n: Rect(t.x0 + EXT, t.y0 + EXT, t.x1 + EXT, t.y1 + EXT) for n, (t, _) in tiles.items()}
    occupancy = {n: occ for n, (_, occ) in tiles.items()}
    rooms = [{"name": n, "occupancy": occ, "area": rects[n].w * rects[n].h / 1e6, "target": None,
              "attached_to": (attached or {}).get(n)} for n, occ in occupancy.items()]
    brief = {"name": name, "storey_height_mm": storey_height, "ceiling_mm": ceiling, "entrance": "S",
             "_no_entrance": not entrance}
    spec, report = _finish(brief, rooms, rects, occupancy, interior, EXT, PART, W + 2 * EXT, D + 2 * EXT, passage)
    spec["site"]["building_type"] = kind
    # an assumed plot for the site plan: a deep front setback for the drive and parking, a rear yard for services
    # (a block of flats: a 7 m rear drive, so the stilt bays facing it have their 6 m aisle)
    front, rear, side = 12000.0, (7000.0 if kind in ("office", "hotel") or programme.get("type") == "apartment" else 4500.0), 3000.0
    spec["site"]["plot"] = {"width_mm": W + 2 * EXT + 2 * side, "depth_mm": D + 2 * EXT + front + rear, "road": "S",
                            "setbacks_mm": {"front": front, "rear": rear, "side": side}, "assumed": True}
    spec["programme"] = programme
    lifts = {r["name"] for r in spec["rooms"] if r["occupancy"] == "lift"}
    for o in spec["openings"]:  # a lift has sliding landing doors: drawn as a 1000 opening, no swing
        if o["room"] in lifts and o["kind"] == "door":
            o.update(kind="opening", width_mm=1000)
            o.pop("hinge", None)
    for d in extra_doors or []:  # e.g. the service entrance at the back of a restaurant
        room = next(r for r in spec["rooms"] if r["name"] == d["room"])
        taken = {o["name"] for o in spec["openings"]}
        n = 90 + len(spec["openings"])
        while f"D{n}" in taken:  # large floors already number their doors past D90
            n += 1
        spec["openings"].append({"name": f"D{n}", "room": d["room"], "side": d["side"],
                                 "offset_mm": (max(300.0, (room["depth_mm"] if d["side"] in ("E", "W") else room["width_mm"]) - 1300)
                                               if d.get("at") == "end" else min(300.0, room["width_mm"] - 1300)),
                                 "width_mm": d.get("width", 1000), "kind": "door",
                                 "height_mm": 2100, "hinge": "start"})
        new = spec["openings"][-1]
        lo, hi = new["offset_mm"] - 200, new["offset_mm"] + 1200
        # a window in the way moves along the wall, or goes if the wall has no room for both
        for o in [o for o in spec["openings"][:-1] if o["room"] == d["room"] and o["side"] == d["side"]]:
            if o["offset_mm"] < hi and lo < o["offset_mm"] + o["width_mm"]:
                length = room["depth_mm"] if d["side"] in ("E", "W") else room["width_mm"]
                after = hi + 200
                if after + o["width_mm"] <= length - 200:
                    o["offset_mm"] = after
                elif lo - 200 - o["width_mm"] >= 200:
                    o["offset_mm"] = lo - 200 - o["width_mm"]
                else:
                    spec["openings"].remove(o)
    # exits open outward (in the direction of escape); an accessible WC door opens out so its leaf never takes the
    # turning circle inside
    size = {r["name"]: r for r in spec["rooms"]}
    fp = spec["footprint"]
    t, W_, D_ = fp["exterior_wall_mm"], fp["width_mm"], fp["depth_mm"]
    for o in spec["openings"]:
        r = size[o["room"]]
        skin = {"S": abs(r["y_mm"] - t) < 1, "N": abs(r["y_mm"] + r["depth_mm"] - (D_ - t)) < 1,
                "W": abs(r["x_mm"] - t) < 1, "E": abs(r["x_mm"] + r["width_mm"] - (W_ - t)) < 1}[o["side"]]
        if o["kind"] == "door" and (skin or r["name"] == "Accessible WC"):
            o["swing"] = "out"
    return spec, report


# ---------------------------------------------------------------- office

CLUSTER = (4200.0, 4700.0)  # 4 desks 2x2 (1500 x 750 each) with chairs and 1200 aisles, centre to centre


def office(people: int = 30, cabins: int | None = None, meetings: int | None = None, name: str = "Office") -> tuple[dict[str, Any], dict[str, Any]]:
    """Open-plan office: reception, meeting rooms and the director's cabin across the front; open workstations in
    the daylight middle (the open office is the circulation: a 1500 main aisle along its front edge); cabins
    and the service core (toilets, pantry, server, store) across the back."""
    if people < 4:
        raise ValueError("an office plan needs at least 4 people")
    director = 1 if people >= 15 else 0
    cabins = max(0, round(people / 15)) if cabins is None else cabins
    meetings = max(1, math.ceil(people / 20)) if meetings is None else meetings
    open_seats = max(4, people - cabins - director)
    clusters = math.ceil(open_seats / 4)
    cols = max(2, round(math.sqrt(clusters * 1.6 * CLUSTER[1] / CLUSTER[0])))
    rows = math.ceil(clusters / cols)
    men, women = math.ceil(people / 2), people // 2
    counts = office_fixtures(people)
    wc_m, wc_f = counts["Toilets Men"]["wc"], counts["Toilets Women"]["wc"]
    front = [("Reception", "reception", 4200)] + [(f"Meeting {i + 1}", "meeting", 4000) for i in range(meetings)]
    if director:
        front.append(("Director", "cabin", 4400))
    back = [(f"Cabin {i + 1}", "cabin", 3000) for i in range(cabins)]
    # the washrooms: a suite entered from the open office through one toilet lobby (men's, women's, accessible)
    zone = max(4200.0 if people < 20 else 5000.0, 1000.0 * max(c["wc"] for c in counts.values()) + 200)
    suite = ("Toilet Zone", "store", _suite_width(counts, zone))
    if people < 20:  # a small office: the washroom suite, a compact pantry, server and store together
        back += [suite, ("Pantry", "pantry", 2400)]
        front.append(("Server / Store", "server", 2000))  # (the front band has the room in a small office)
    else:
        # reviewed office floors (docs/knowledge/drawing-reviews batches 06-08): an executive toilet by the cabins,
        # an electrical / UPS room and an AHU room with its shaft beside the toilets and pantry
        back += ([("Exec WC", "toilet block", 1800)] if people >= 40 else []) + [
                 suite, ("Pantry", "pantry", 3000), ("Server", "server", 2000),
                 ("Electrical / UPS", "server", 1800), ("AHU", "plant", 2400), ("Store", "store", 2000)]
    W = max(cols * CLUSTER[0] + 1200, sum(w for *_, w in front), sum(w for *_, w in back))
    cols = max(cols, int((W - 1200) // CLUSTER[0]))  # a wider floor takes more clusters per row, fewer rows
    rows = math.ceil(clusters / cols)
    open_depth = rows * CLUSTER[1] + 1500
    # (the back band takes the suite's length; widths there are kept as given, so the suite keeps its own)
    tiles = _bands([(5000, front), (open_depth, [("Open Office", "open office", W)]), (zone, back)], W)
    z = tiles.pop("Toilet Zone")[0]
    _toilet_suite(tiles, z.x0, z.x1, z.y0, z.y1, counts)
    programme = {"type": "office", "people": people, "open_seats": open_seats, "cabins": cabins + director,
                 "meetings": meetings, "wc_men": wc_m, "wc_women": wc_f, "assumptions": [TOILET_ASSUMPTION]}
    programme["fixtures"] = counts
    # a second way out, remote from the reception: a fire exit in the side wall at the back of the open office
    spec, report = _spec(name, "office", tiles, "Open Office", programme, ceiling=2750,
                         extra_doors=([{"room": "Open Office", "side": "E", "at": "start"}] if people >= 20 else [])
                         + ([{"room": "Open Office", "side": "W", "at": "end"}] if people >= 60 else []))
    _open_up(spec, {"Toilet Lobby"}, 1500.0)
    _suite_doors(spec, "S")
    # visitors enter through the reception from the street, not through the open office's side wall
    entry = next((o for o in spec["openings"] if o["room"] == "Open Office" and o["name"] == "D01" and o["kind"] == "door"), None)
    if entry is not None:
        entry.update(room="Reception", side="S", offset_mm=300.0)
        _main_entrance(spec, "Reception", 1500.0)
    return spec, report


# ---------------------------------------------------------------- restaurant

def restaurant(seats: int = 60, service: str = "full_service", name: str = "Restaurant") -> tuple[dict[str, Any], dict[str, Any]]:
    """Restaurant planned front of house to back of house, the guest, food, dirty-plate and goods streams apart.
    The dining hall along the street, entered directly (host stand, cash counter and a clear entry at the door). Beside
    it a guest column opening off the hall: the waiting lounge at the street, a baby change for larger venues, the
    hand-wash alcove in view, and at the back the washroom suite (a toilet lobby to men's, women's and accessible).
    Behind the hall: the kitchen with its pass and service door to the hall, and the dishwash on the hall side for the
    dirty-plate return; dry store and cold room off the kitchen. Back row: goods in (service door) into the kitchen,
    office, and the staff room with its WC off goods in, never off the kitchen (food hygiene)."""
    rs = standards()["programmes"]["restaurant"]
    per_seat = sum(rs["area_per_seat_sqft"].get(service, rs["area_per_seat_sqft"]["full_service"])) / 2 / 10.7639
    dining = seats * per_seat
    boh = dining * rs["kitchen_and_storage_share"] / rs["dining_share"]
    small = seats < 50
    counts = restaurant_fixtures(seats)  # NBC Part 9 Table 10 holds for cafes too
    Wc = min(6000.0, max(4200.0 if small else 5000.0, 1000.0 * max(c["wc"] for c in counts.values()) + 200))  # guest column
    Hs = _suite_width(counts, Wc)  # the suite's depth across the column
    wb = 2000.0 if seats >= 100 else 0.0  # baby change
    kitchen_m2 = boh * 0.5
    # the kitchen band's depth: about 1.6 times as wide as deep, 5400 to 12000 (4200 in a cafe)
    K = 4200.0 if small else min(12000.0, max(5400.0, round(math.sqrt(kitchen_m2 * 1e6 / 1.6) / 300) * 300))
    tiny = seats <= 24
    wd = 0.0 if small else 2400.0  # dishwash (a cafe washes up at a pot-wash sink in its kitchen)
    Wk = max(4200.0 if tiny else 4800.0, math.ceil(kitchen_m2 * 1e6 / K / 100) * 100)  # kitchen: a line, a bench and a pass
    wh = 0.0 if small else 2400.0  # a cafe's hand-wash basins stand in its toilet lobby
    # the hall: whole columns of tables across it (2100 each), at least the kitchen and dishwash behind it, at least
    # as deep as the guest column beside it and the table rows behind a 2400 entry zone; the smallest such hall
    tables = math.ceil(seats / 4)

    def hall(n: int) -> tuple[float, float]:
        w_ = max(2100.0 * n + 400, Wk + wd)
        return w_, max(Hs + wh + wb, math.ceil(tables / n) * 2100 + 300 + 2400)
    from archcad.building import load_building
    from archcad.interiors import fixtures

    def fitted(Wh_: float, D1_: float) -> tuple[float, tuple[dict[str, Any], dict[str, Any]]]:
        """Deepen the hall in 350 steps until every seat has its place clear of doors, the entry and the counters."""
        for _ in range(48):
            plan = _restaurant_plan(name, seats, service, per_seat, dining, boh, small, counts, tables,
                                    Wc, Hs, wb, wh, K, wd, Wh_, D1_, Wk)
            if sum(1 for f in fixtures(load_building(plan[0])) if f.kind == "table" and f.room == "Dining Hall") >= tables:
                break
            D1_ += 350
        return Wh_ * D1_, plan
    first = min((hall(n) for n in range(2, 13)), key=lambda wd_: wd_[0] * wd_[1])
    # a cafe tries a few hall widths and keeps the smallest hall that seats everyone (the counter queue and the door
    # take whole table places in a narrow hall); a restaurant takes the first estimate
    options = [first] + ([hall(n) for n in range(2, 6) if hall(n) != first] if small else [])
    if len(options) == 1:
        spec, report = fitted(*options[0])[1]
    else:  # a cafe: the width whose plan meets the most checks, then the smallest
        from archcad.design_check import check_building

        def score(o: tuple[float, float]) -> tuple[int, float, Any]:
            area, plan = fitted(*o)
            fails = sum(1 for f in check_building(load_building(plan[0])) if f["status"] == "fail" and "preferred" not in f["rule"])
            return fails, area, plan
        spec, report = min((score(o) for o in options), key=lambda t: (t[0], t[1]))[2]
    return spec, report


def _restaurant_plan(name: str, seats: int, service: str, per_seat: float, dining: float, boh: float, small: bool,
                     counts: dict[str, dict[str, int]], tables: int, Wc: float, Hs: float, wb: float, wh: float,
                     K: float, wd: float, Wh: float, D1: float, Wk: float) -> tuple[dict[str, Any], dict[str, Any]]:
    W = Wc + Wh
    D3 = 2700.0 if small else 3000.0
    tiles: dict[str, tuple[Rect, str]] = {"Dining Hall": (Rect(Wc, 0, W, D1), "dining hall")}
    y = D1 - Hs - wh - wb
    if y >= 2400:  # a waiting lounge at the street where the column has the length
        tiles["Waiting Lounge"] = (Rect(0, 0, Wc, y), "reception")
    else:  # else the baby change, hand-wash or suite take it
        y = 0.0
    if wb:
        tiles["Baby Change"] = (Rect(0, y, Wc, D1 - Hs - wh), "toilet block")
        y = D1 - Hs - wh
    if wh:
        tiles["Handwash"] = (Rect(0, y, Wc, D1 - Hs), "handwash")
    _toilet_suite_h(tiles, 0.0, Wc, D1 - Hs if (wh or wb or "Waiting Lounge" in tiles) else 0.0, D1, counts)
    yk = D1
    if small:  # a cafe: one store (its refrigeration stands in the kitchen), one door into the kitchen
        tiles["Store"] = (Rect(0, yk, Wc, yk + K), "store")
    else:
        tiles["Dry Store"] = (Rect(0, yk, Wc, yk + K / 2), "store")
        tiles["Cold Room"] = (Rect(0, yk + K / 2, Wc, yk + K), "cold room")
    # a wide hall: the kitchen keeps its size and a private dining room takes the rest of the band behind the hall
    xe = Wc + Wk + wd if W - (Wc + Wk + wd) >= 3600 and not small else W  # (a cafe has no private dining room)
    xk1 = xe - wd
    if small and xk1 - (Wc + Wk) >= 2400:  # a cafe's kitchen keeps its size; the manager's office takes the rest of the band
        tiles["Office"] = (Rect(Wc + Wk, yk, xk1, yk + K), "cabin")
        xk1 = Wc + Wk
    tiles["Kitchen"] = (Rect(Wc, yk, xk1, yk + K), "commercial kitchen")
    if wd:
        tiles["Dishwash"] = (Rect(xe - wd, yk, xe, yk + K), "dishwash")
    y0, y1 = yk + K, yk + K + D3
    if xe < W:
        tiles["Private Dining"] = (Rect(xe, yk, W, y1), "meeting")
    gi0 = Wc + 600  # goods in behind the kitchen
    tiles["Staff WC"] = (Rect(0, y0, 2400, y1), "toilet block")
    tiles["Staff Room"] = (Rect(2400, y0, gi0, y1), "staff room")
    tiles["Goods In"] = (Rect(gi0, y0, gi0 + 3000, y1), "store")
    x = gi0 + 3000
    if not small and xe - x >= 3000:
        office_x1 = xe if xe - x < 5000 else x + 3000
        tiles["Office"] = (Rect(x, y0, office_x1, y1), "cabin")
        x = office_x1
    if xe - x >= 1800:
        tiles["Linen Store"] = (Rect(x, y0, xe, y1), "store")
    elif xe - x > 0:  # a sliver: goods in takes it
        t_, o_ = tiles["Goods In"]
        tiles["Goods In"] = (Rect(t_.x0, t_.y0, xe, t_.y1), o_)
    programme = {"type": "restaurant", "seats": seats, "service": service, "area_per_seat_m2": round(per_seat, 2),
                 "dining_m2": round(dining, 1), "boh_m2": round(boh, 1), "fixtures": counts | {"Dining Hall": {"table": tables}},
                 "assumptions": ["guest toilets by seats per NBC 2016 Part 9 Sec 2 Table 10 (rule toilet.restaurant_counts), "
                                 "men taken as two-thirds of guests; plus one accessible WC",
                                 "staff toilets never open into food areas (FSSAI Schedule 4 general hygiene practice)"]}
    spec, report = _spec(name, "restaurant", tiles, "Dining Hall", programme, storey_height=3600, ceiling=3000,
                         extra_doors=[{"room": "Goods In", "side": "N"}]
                         # a second way out for more than about 50 occupants (guests and staff), at the far end
                         + ([{"room": "Dining Hall", "side": "E", "at": "end"}] if seats >= 40 else [])
                         + ([{"room": "Handwash", "side": "W"}] if seats >= 250 else []))  # a fire exit by the washrooms
    _open_up(spec, {"Toilet Lobby"}, 1500.0)
    _open_up(spec, {"Handwash", "Waiting Lounge"}, 2400.0)
    _suite_doors(spec, "E", horizontal=True)
    rooms_ = {r["name"]: r for r in spec["rooms"]}
    fixed = set()
    for o in spec["openings"]:  # each back-of-house door where the streams want it
        if o["kind"] != "door" or o.get("name") in fixed:
            continue
        n = o["room"]
        if n == "Goods In" and o["side"] != "N":
            o.update(side="S", offset_mm=300.0)  # into the kitchen
        elif n in ("Staff Room", "Staff WC"):
            o.update(side="E", offset_mm=300.0)  # the staff room off goods in, its WC through the staff room
        elif n == "Office" and rooms_[n]["y_mm"] < rooms_["Kitchen"]["y_mm"] + rooms_["Kitchen"]["depth_mm"] - 1:
            o.update(side="S", offset_mm=rooms_[n]["width_mm"] - 1300)  # a cafe's office: off the hall, past the counter
        elif n == "Office":
            o.update(side="W", offset_mm=300.0)  # off goods in
        elif n == "Linen Store" and abs(rooms_[n]["x_mm"] - (rooms_["Goods In"]["x_mm"] + rooms_["Goods In"]["width_mm"])) < 200:
            o.update(side="W", offset_mm=300.0)  # beside goods in: off it
        elif n == "Linen Store":  # off the kitchen or dishwash below it: on the longer of the walls it shares with them
            ln = rooms_[n]
            spans = [(min(ln["x_mm"] + ln["width_mm"], r_["x_mm"] + r_["width_mm"]) - max(ln["x_mm"], r_["x_mm"]), r_)
                     for r_ in rooms_.values() if r_["name"] in ("Kitchen", "Dishwash", "Private Dining")
                     and r_["y_mm"] < ln["y_mm"]]
            ov, below = max(spans, key=lambda t: t[0])
            mid = (max(ln["x_mm"], below["x_mm"]) + min(ln["x_mm"] + ln["width_mm"], below["x_mm"] + below["width_mm"])) / 2
            o.update(side="S", offset_mm=max(100.0, mid - 450 - ln["x_mm"]))
        elif n in ("Dry Store", "Store"):  # off the kitchen, at the far end of the wall (clear of the pass)
            o.update(side="E", offset_mm=rooms_[n]["depth_mm"] - 1300)
        elif n == "Cold Room":
            o.update(side="E", offset_mm=300.0)
        elif n == "Kitchen" and o["side"] == "S":
            o.update(offset_mm=rooms_["Kitchen"]["width_mm"] - 1300)  # the service door to the hall, by the dishwash
        elif n == "Dishwash":
            o.update(side="S", offset_mm=300.0)  # the dirty-plate return from the hall
    # the dishwash opens into the kitchen too; the pass is a serving hatch in the kitchen's hall wall
    taken = {o["name"] for o in spec["openings"]}
    if "Dishwash" in rooms_:
        dk = rooms_["Dishwash"]
        nd = 90 + len(spec["openings"])
        while f"D{nd}" in taken:
            nd += 1
        spec["openings"].append({"name": f"D{nd}", "room": "Dishwash", "side": "W", "offset_mm": dk["depth_mm"] - 1300,
                                 "width_mm": 900, "kind": "door", "height_mm": 2100, "hinge": "start"})
    num = 1
    while f"O{num:02d}" in taken:
        num += 1
    kw = rooms_["Kitchen"]["width_mm"]
    pw = min(2400.0, kw - 2400)  # the pass, clear of the service door at the kitchen's east end
    spec["openings"].append({"name": f"O{num:02d}", "room": "Kitchen", "side": "S",
                             "offset_mm": max(200.0, min(kw / 2 - pw / 2, kw - 1300 - 300 - pw)),
                             "width_mm": pw, "kind": "opening",
                             "height_mm": 2100})
    if small:  # counter service: the kitchen opens on the hall only through its hatch and counter
        spec["openings"][:] = [o for o in spec["openings"] if not (o["room"] == "Kitchen" and o["kind"] == "door" and o["side"] == "S")]
    _main_entrance(spec, "Dining Hall")
    return spec, report


# ---------------------------------------------------------------- shop

def shop(area: float = 100.0, staff: int | None = None, name: str = "Shop") -> tuple[dict[str, Any], dict[str, Any]]:
    """Single retail shop: the sales floor across the whole street front (glazed, the entrance in the middle, the cash
    and wrap counter beside it; gondolas on a 2100 grid behind a 3000 entry zone, shelving on the side walls);
    store, staff room and the washroom suite across the back. Toilets follow the office scale (NBC 2016 Part 9 Table 15, Note 1)."""
    staff = max(2, math.ceil(area / 30)) if staff is None else staff
    counts = office_fixtures(staff)
    W = max(7200.0, round(math.sqrt(area / 1.3) * 1000 / 300) * 300)
    # the washrooms: a suite entered through its toilet lobby (men's, women's, accessible), never straight off the floor
    small = staff <= 6  # a few staff: one staff WC and the accessible WC (unisex) serve them, no suite
    zone = 4500.0 if small else max(5000.0, 1000.0 * max(c["wc"] for c in counts.values()) + 200)
    if small:
        counts = {"Staff WC": {"wc": 1, "basin": 1}}
    back = ([("Store", "store", 3000), ("Staff Room", "staff room", 2400)]
            + ([("Staff WC", "toilet block", 1500), ("Accessible WC", "toilet block", 2400)] if small
               else [("Toilet Zone", "store", _suite_width(counts, zone))]))
    W = max(W, sum(w for *_, w in back))
    sales = max(6000.0, round((area * 1e6 / W - zone) / 100) * 100)
    tiles = _bands([(sales, [("Sales Floor", "sales floor", W)]), (zone, back)], W)
    if not small:
        z = tiles.pop("Toilet Zone")[0]
        _toilet_suite(tiles, z.x0, z.x1, z.y0, z.y1, counts)
    programme = {"type": "shop", "area_m2": area, "staff": staff, "sales_m2": round(W * sales / 1e6, 1), "fixtures": counts,
                 "assumptions": ["staff toilets by the office scale, half the staff taken as men (NBC 2016 Part 9 Table 15 "
                                 "Note 1; rule toilet.shop_counts); staff assumed one per 30 m2 unless given"]}
    spec, report = _spec(name, "shop", tiles, "Sales Floor", programme, storey_height=3600, ceiling=3000,
                         extra_doors=[{"room": "Store", "side": "N"}])
    if not small:
        _open_up(spec, {"Toilet Lobby"}, 1500.0)
        _suite_doors(spec, "S")
    _main_entrance(spec, "Sales Floor")
    # the shopfront: glazing from 600 above the floor over the street wall either side of the entrance
    r = next(x for x in spec["rooms"] if x["name"] == "Sales Floor")
    door = next(o for o in spec["openings"] if o["room"] == "Sales Floor" and o["side"] == "S" and o["kind"] == "door")
    for k, (a0, a1) in enumerate(((300.0, door["offset_mm"] - 300), (door["offset_mm"] + door["width_mm"] + 300, r["width_mm"] - 300))):
        if a1 - a0 >= 1200:
            spec["openings"].append({"name": f"SF{k + 1}", "room": "Sales Floor", "side": "S", "offset_mm": a0, "width_mm": a1 - a0,
                                     "kind": "window", "height_mm": 2100, "sill_mm": 600})
    return spec, report


# ---------------------------------------------------------------- shopping mall floor and hotel lobby floor

def _open_up(spec: dict[str, Any], rooms: set[str], width: float = 2400.0) -> None:
    """Doors of these rooms become wide openings (an open lobby, a shopfront): centred, no swing."""
    size = {r["name"]: r for r in spec["rooms"]}
    fp = spec["footprint"]
    t, W, D = fp["exterior_wall_mm"], fp["width_mm"], fp["depth_mm"]

    def outside(r: dict[str, Any], side: str) -> bool:  # the wall is the building's skin: its door stays a door
        return {"S": abs(r["y_mm"] - t) < 1, "N": abs(r["y_mm"] + r["depth_mm"] - (D - t)) < 1,
                "W": abs(r["x_mm"] - t) < 1, "E": abs(r["x_mm"] + r["width_mm"] - (W - t)) < 1}[side]
    for o in spec["openings"]:
        if o["room"] in rooms and o["kind"] in ("door", "opening") and not outside(size[o["room"]], o["side"]):
            r = size[o["room"]]
            along = o["side"] in ("N", "S")
            a0 = r["x_mm"] if along else r["y_mm"]
            a1 = a0 + (r["width_mm"] if along else r["depth_mm"])
            mid = a0 + o["offset_mm"] + o["width_mm"] / 2
            # the room across this wall that the opening already leads into: the opening stays on the wall they share
            face = {"N": r["y_mm"] + r["depth_mm"], "S": r["y_mm"], "E": r["x_mm"] + r["width_mm"], "W": r["x_mm"]}[o["side"]]
            for n in size.values():
                if n is r:
                    continue
                n_face = {"N": n["y_mm"], "S": n["y_mm"] + n["depth_mm"], "E": n["x_mm"], "W": n["x_mm"] + n["width_mm"]}[o["side"]]
                n0 = n["x_mm"] if along else n["y_mm"]
                n1 = n0 + (n["width_mm"] if along else n["depth_mm"])
                if abs(n_face - face) < 400 and n0 <= mid <= n1:
                    a0, a1 = max(a0, n0), min(a1, n1)
                    break
            if a1 - a0 < 1800:
                continue
            w = min(width, a1 - a0 - 600)
            start = (r["x_mm"] if along else r["y_mm"])
            o.update(kind="opening", width_mm=w, offset_mm=(a0 + a1 - w) / 2 - start)
            o.pop("hinge", None)


def _move_door(spec: dict[str, Any], room: str, from_side: str, to_side: str) -> None:
    """A room's door moves to another wall (a kitchen opening to its hall, not to the guest corridor)."""
    r = next(x for x in spec["rooms"] if x["name"] == room)
    for o in spec["openings"]:
        if o["room"] == room and o["kind"] == "door" and o["side"] == from_side:
            length = r["depth_mm"] if to_side in ("E", "W") else r["width_mm"]
            o.update(side=to_side, offset_mm=max(200.0, length - 1300.0))


def _toilet_fittings(b: Building, room: Room) -> list[Any]:
    """WCs in 1000 x 1500 cubicles on the wall opposite the door, then urinals on what is left of it; basins (then any
    further urinals) along the door wall, clear of the door. Laid out in the door's own frame (u along the door wall,
    v into the room) and turned to whichever wall the door is on. An accessible WC: WC in the far corner, basin beside."""
    from archcad.interiors import Fixture
    r = room.rect
    side, L, D, du, to_plan = _door_frame(b, room)
    back = {"S": "N", "N": "S", "W": "E", "E": "W"}[side]
    out: list[Any] = []

    def add(kind: str, u0: float, v0: float, u1: float, v1: float, z1: float, wall: str) -> None:
        if 0 <= u0 and u1 <= L and 0 <= v0 and v1 <= D:
            out.append(Fixture(room.name, kind, "WC" if kind == "wc" else "", to_plan(u0, v0, u1, v1), 0.0, z1, backs_onto=wall))
    return _toilet_layout(b, room, side, L, D, du, back, add, out)


def _door_frame(b: Building, room: Room) -> tuple[str, float, float, tuple[float, float], Any]:
    """The room seen from its door: which wall the door is on, the wall's length L, the room's depth D away from it,
    the door's span along the wall, and a map from that frame (u along the door wall, v into the room) to the plan."""
    r = room.rect
    tol = 400

    def side_of(d: Rect) -> str | None:
        if r.x0 - 1 <= d.cx <= r.x1 + 1 and abs(d.cy - r.y0) < tol:
            return "S"
        if r.x0 - 1 <= d.cx <= r.x1 + 1 and abs(d.cy - r.y1) < tol:
            return "N"
        if r.y0 - 1 <= d.cy <= r.y1 + 1 and abs(d.cx - r.x0) < tol:
            return "W"
        if r.y0 - 1 <= d.cy <= r.y1 + 1 and abs(d.cx - r.x1) < tol:
            return "E"
        return None
    door = next(((o.rect, sd) for o in b.openings if o.kind == "door" for sd in [side_of(o.rect)] if sd), None)
    d, side = door if door else (Rect(r.x0 + 200, r.y0 - 50, r.x0 + 1100, r.y0 + 50), "S")
    L, D = (r.w, r.h) if side in ("N", "S") else (r.h, r.w)
    du = {"S": (d.x0 - r.x0, d.x1 - r.x0), "N": (r.x1 - d.x1, r.x1 - d.x0),
          "W": (r.y1 - d.y1, r.y1 - d.y0), "E": (d.y0 - r.y0, d.y1 - r.y0)}[side]

    def to_plan(u0: float, v0: float, u1: float, v1: float) -> Rect:
        return {"S": Rect(r.x0 + u0, r.y0 + v0, r.x0 + u1, r.y0 + v1), "N": Rect(r.x1 - u1, r.y1 - v1, r.x1 - u0, r.y1 - v0),
                "W": Rect(r.x0 + v0, r.y1 - u1, r.x0 + v1, r.y1 - u0), "E": Rect(r.x1 - v1, r.y0 + u0, r.x1 - v0, r.y0 + u1)}[side]
    return side, L, D, du, to_plan


def _toilet_layout(b: Building, room: Room, side: str, L: float, D: float, du: tuple[float, float], back: str,
                   add: Any, out: list[Any]) -> list[Any]:
    if room.name == "Baby Change":  # a changing counter on the far wall, a basin and a WC for the parent
        add("counter", (L - 1000) / 2, D - 650, (L + 1000) / 2, D - 50, 900, back)
        add("basin", 100 if du[0] > 800 else L - 650, 100, (650 if du[0] > 800 else L - 100), 550, 850, side)
        add("wc", L - 500, D - 1450 if D > 2200 else 600, L - 100, D - 750 if D > 2200 else 1300, 400, back)
        return out
    if room.name.startswith("Accessible"):  # WC 500 off the side wall (grab rail there), 900+ transfer space beside it;
        add("wc", 300, D - 750, 700, D - 50, 400, back)  # the basin on the side wall by the door, out of the 1500 circle
        add("rail", 0, D - 1100, 50, D - 300, 800, back)
        add("basin", L - 550, max(150.0, D - 2250), L - 50, max(600.0, D - 1800), 850, back)
        if L >= 1600 and D >= 1600:
            add("turn", (L - 1500) / 2 + 150, max(0.0, D - 1700), (L + 1500) / 2 + 150, D - 200, 0, back)
        return out
    counts = dict(dict(b.fixture_counts).get(room.name, ()))
    if not counts and room.name in ("Staff WC", "Exec WC", "Toilet"):  # a single WC room: one WC and its basin
        counts = {"wc": 1, "basin": 1}
    wc = counts.get("wc", max(1, int((L - 200) // 1000)))
    basins = counts.get("basin", max(1, wc // 2))
    urinals = counts.get("urinal", 0)
    u = 100.0
    row = min(wc, int((L - 200) // 1000))
    for _ in range(row):  # the cubicle row on the far wall
        add("cubicle", u, D - 1500, u + 950, D, 2100, back)
        add("wc", u + 275, D - 750, u + 675, D - 50, 400, back)
        u += 1000
    ends_ = {"S": ("E", "W"), "N": ("W", "E"), "W": ("S", "N"), "E": ("N", "S")}[side]
    extra, v_ = wc - row, D - 1600 - 950  # more WCs than the far wall holds: cubicles turn along the end walls
    floor_ = {ends_[0]: D - 1600, ends_[1]: D - 1600}  # how far down each end wall the cubicles reach
    while extra > 0 and v_ >= 700:
        for far_end, wall in ((True, ends_[0]), (False, ends_[1])):
            if extra <= 0:
                break
            u0, u1 = (L - 1500, L - 50) if far_end else (50, 1500)
            w0, w1 = (L - 750, L - 50) if far_end else (50, 750)
            add("cubicle", u0, v_, u1, v_ + 950, 2100, wall)
            add("wc", w0, v_ + 275, w1, v_ + 675, 400, wall)
            floor_[wall] = v_
            extra -= 1
        v_ -= 1000
    left = []
    for _ in range(urinals):  # urinals carry on along the far wall, then go to the door wall
        if u + 400 <= L - 100:
            add("urinal", u + 150, D - 400, u + 550, D - 50, 600, back)
            u += 700
        else:
            left.append("urinal")
    u = 100.0
    more = []
    for kind in ["basin"] * basins + left:  # the door wall, clear of the door and its swing
        if u < du[1] + 150 and u + 550 > du[0] - 150:
            u = du[1] + 150
        if u + 550 > L - 100:
            more.append(kind)
            continue
        if kind == "basin":
            add("basin", u, 100, u + 550, 550, 850, side)
        else:
            add("urinal", u + 75, 50, u + 475, 400, 600, side)
        u += 700
    # what the long walls cannot take goes on the end walls, between the basin line and the cubicle row
    ends = {"S": ("E", "W"), "N": ("W", "E"), "W": ("S", "N"), "E": ("N", "S")}[side]
    for far_end, wall in ((True, ends[0]), (False, ends[1])):
        v = 700.0
        while more and v + 550 <= floor_.get(wall, D - 1600) - 100:
            kind = more.pop(0)
            d_ = {"basin": 550, "urinal": 400}[kind]
            u0, u1 = (L - d_, L - (100 if kind == "basin" else 50)) if far_end else ((100 if kind == "basin" else 50), d_)
            add(kind, u0, v + (0 if kind == "basin" else 150), u1, v + (550 if kind == "basin" else 550), 850 if kind == "basin" else 600, wall)
            v += 700
    return out


def _toilet_suite(tiles: dict[str, tuple[Rect, str]], x0: float, x1: float, pub_y: float, far_y: float,
                  counts: dict[str, dict[str, int]]) -> None:
    """Public washrooms as one suite: from the corridor or concourse (at pub_y) a 2200 toilet lobby runs deep into the
    suite and splits into the men's washroom on one side, the women's on the other (the same size), and the accessible
    WC (2200 x 2400) at its far end. None opens straight onto the public route."""
    w = (x1 - x0 - 2200) / 2
    far_low = far_y < pub_y
    acc = (far_y, far_y + 2400) if far_low else (far_y - 2400, far_y)
    lob = (acc[1], pub_y) if far_low else (pub_y, acc[0])
    lo, hi = min(pub_y, far_y), max(pub_y, far_y)
    tiles["Toilet Lobby"] = (Rect(x0 + w, min(lob), x0 + w + 2200, max(lob)), "circulation")  # first: it hosts the doors
    tiles["Toilets Men"] = (Rect(x0, lo, x0 + w, hi), "toilet block")
    tiles["Accessible WC"] = (Rect(x0 + w, min(acc), x0 + w + 2200, max(acc)), "toilet block")
    tiles["Toilets Women"] = (Rect(x0 + w + 2200, lo, x1, hi), "toilet block")


def _main_entrance(spec: dict[str, Any], room: str, width: float = 1800.0) -> None:
    """The entrance door of a public building: centred on the lobby's street wall and 1800 wide; windows clear it."""
    r = next(x for x in spec["rooms"] if x["name"] == room)
    door = next((o for o in spec["openings"] if o["room"] == room and o["kind"] == "door" and o["side"] == "S"), None)
    if door is None or r["width_mm"] < width + 1000:
        return
    door.update(width_mm=width, offset_mm=(r["width_mm"] - width) / 2)
    lo, hi = door["offset_mm"] - 300, door["offset_mm"] + width + 300
    spec["openings"][:] = [o for o in spec["openings"] if not (o["room"] == room and o["side"] == "S" and o["kind"] == "window"
                                                              and o["offset_mm"] < hi and lo < o["offset_mm"] + o["width_mm"])]

def _toilet_suite_h(tiles: dict[str, tuple[Rect, str]], x0: float, x1: float, y0: float, y1: float,
                    counts: dict[str, dict[str, int]]) -> None:
    """The washroom suite turned on its side, entered from the east edge (x1): the men's washroom along the south of
    the suite, the toilet lobby along its middle, the women's along the north, the accessible WC at the lobby's far
    (west) end."""
    w = (y1 - y0 - 2200) / 2
    tiles["Toilet Lobby"] = (Rect(x0 + 2400, y0 + w, x1, y0 + w + 2200), "circulation")
    tiles["Toilets Men"] = (Rect(x0, y0, x1, y0 + w), "toilet block")
    tiles["Accessible WC"] = (Rect(x0, y0 + w, x0 + 2400, y0 + w + 2200), "toilet block")
    tiles["Toilets Women"] = (Rect(x0, y0 + w + 2200, x1, y1), "toilet block")


def _suite_width(counts: dict[str, dict[str, int]], length: float = 6000.0) -> float:
    """Two washrooms of one size and the 2200 toilet lobby. A washroom is 3300 wide (cubicle, aisle, basin line);
    wider where its fittings overflow the long walls (`length` long) onto the end walls."""
    # 3000 (cubicle 1500, aisle 950, basin line 550) for one or two WCs; 3300 for more
    need = 3300.0 if any(c.get("wc", 0) > 2 for c in counts.values()) else 3000.0
    for c in counts.values():
        if "wc" not in c:
            continue
        back = int((length - 200) // 1000)
        over_wc = max(0, c["wc"] - back)
        back_u = int(max(0.0, length - 200 - min(c["wc"], back) * 1000) // 700)
        front = int(max(0.0, length - 1500 - 100) // 700)
        rest = max(0, c["basin"] + max(0, c.get("urinal", 0) - back_u) - front) + over_wc * 2
        need = max(need, 2300 + 700 * math.ceil(rest / 2) + 100 + (700 if over_wc else 0))  # (slack where WCs turn the corner)
    return 2 * need + 2200


def _suite_doors(spec: dict[str, Any], pub_side: str, horizontal: bool = False) -> None:
    """The washroom doors open off the toilet lobby, deep in it (by the accessible WC); the accessible door faces
    down the lobby. `pub_side` is the side the public route lies on."""
    rooms = {r["name"]: r for r in spec["rooms"]}
    for o in spec["openings"]:
        n = o["room"]
        if o["kind"] != "door" or n not in ("Toilets Men", "Toilets Women", "Accessible WC"):
            continue
        r = rooms[n]
        if horizontal:  # (the suite on its side, entered from the east: see _toilet_suite_h)
            if n == "Accessible WC":
                o.update(side="E", offset_mm=(r["depth_mm"] - 1000) / 2, width_mm=1000.0)  # 900 clear
            else:
                # deep in the lobby, but no further than the middle of a long washroom (its far corner stays near a way out)
                o.update(side="N" if n == "Toilets Men" else "S", offset_mm=max(2700.0, r["width_mm"] / 2 - 450))
            continue
        if n == "Accessible WC":
            o.update(side=pub_side, offset_mm=(r["width_mm"] - 1000) / 2, width_mm=1000.0)  # 900 clear
        else:
            length = r["depth_mm"]
            o.update(side="E" if n == "Toilets Men" else "W",
                     offset_mm=2700.0 if pub_side == "N" else length - 2400 - 1200)


def _staff_counts(staff: int) -> dict[str, dict[str, int]]:
    """Staff toilets by the factory-staff scale of NBC Part 9 Tables 9, 10 and 15 (rule toilet.staff_scale)."""
    r = value("toilet.staff_scale")
    men, women = math.ceil(staff / 2), staff // 2
    m, w = _scale(men, r["men"]), _scale(women, r["women"])
    return {"Staff Toilets Men": {"wc": max(1, m), "basin": max(1, m)}, "Staff Toilets Women": {"wc": max(1, w), "basin": max(1, w)}}


def _mall_counts(shop_m2: float, load: float) -> tuple[dict[str, dict[str, int]], int, int]:
    """Public toilets for shoppers at `load` m2 per person (NBC Part 4 Table 3) by NBC Part 9 Table 15, plus staff toilets."""
    people = math.ceil(shop_m2 / load)
    men, women = math.ceil(people / 2), people // 2
    r = value("toilet.shop_counts")
    pub = {"Toilets Men": {"wc": max(r["public_min"], math.ceil(men / r["public_wc_per"])),
                           "basin": max(r["public_min"], math.ceil(men / r["public_wc_per"])),
                           "urinal": math.ceil(men / r["urinal_per"])},
           "Toilets Women": {"wc": max(r["public_min"], math.ceil(women / r["public_wc_per"])),
                             "basin": max(r["public_min"], math.ceil(women / r["public_wc_per"]))}}
    staff = math.ceil(shop_m2 / 30)
    st = _staff_counts(staff)  # staff share the public washrooms: their fittings are counted in
    for k_, s_ in (("Toilets Men", "Staff Toilets Men"), ("Toilets Women", "Staff Toilets Women")):
        pub[k_]["wc"] += st[s_]["wc"]
        pub[k_]["basin"] += st[s_]["basin"]
    return pub, people, staff


def mall(shops: int = 12, unit: float = 5700.0, name: str = "Shopping Mall", floors: int = 1) -> tuple[dict[str, Any], dict[str, Any]]:
    """Shopping floor(s): a 4500 concourse (the circulation) from the entrance lobby; shop units of one bay either
    side; public toilets, staff toilets, a store and two end stairs on the far side. Shoppers by the NBC Part 4
    occupant load (3 m2 per person on the street floor, 6 above); public toilets 1 WC and 1 basin per 50 of each sex,
    at least 2, urinals 1 per 50 men (NBC Part 9 Table 15). `shops` is per floor. A single floor has exit passages
    between runs of three shops; with upper floors those become stairs, stacked, discharging outside at ground."""
    depth = 11400.0 if floors > 1 else 9000.0  # (with upper floors the lobby holds an escalator run and its landings)
    shop_m2 = shops * unit * depth / 1e6
    loads = value("fire.occupant_load")
    sizes, people, staff = _mall_counts(shop_m2, loads["mercantile_street"])  # the ground floor sizes every floor's toilets
    half = unit / 2  # every wall on a half-bay grid, so the walls of the two sides line up on one column grid
    snap = lambda w: math.ceil(w / half - 1e-6) * half  # noqa: E731
    lift_w = 4800.0 if floors > 1 else 0.0  # a passenger lift and a service lift serve the upper floors
    tz = snap(_suite_width(sizes, depth))  # the washroom suite
    lb = snap(max(lift_w, 2400.0))  # the lifts with the electrical room behind them
    service = tz + lb + 3 * half  # the suite, the lift block, the store and two stairs
    n_front = max(1, min(shops, round((shops * unit + service - unit) / (2 * unit))))  # balance the two sides
    n_back = shops - n_front

    def level(i: int) -> tuple[dict[str, Any], dict[str, Any]]:
        counts, persons, _ = (sizes, people, staff) if i == 0 else _mall_counts(shop_m2, loads["mercantile_upper"])
        tag = "G" if i == 0 else str(i)
        # the front: shops in runs of at most three (about 17 m) with an exit between runs and the entrance lobby
        # (an atrium above) mid-way, so no shop is far from a way out
        names = [f"Shop {tag}{k + 1:02d}" for k in range(n_front)]
        runs = [names[k:k + 3] for k in range(0, len(names), 3)]
        front: list[tuple[str, str, float]] = []
        exits: list[str] = []
        for k, run in enumerate(runs):
            if k == len(runs) // 2:
                front.append(("Entrance Lobby" if i == 0 else "Upper Lobby", "foyer", unit))
            elif k:
                exits.append(f"Exit {len(exits) + 1}" if floors == 1 else f"Stair {len(exits) + 3}")
                front.append((exits[-1], "circulation" if floors == 1 else "stair", half))
            front += [(n, "sales floor", unit) for n in run]
        back = ([("Stair 1", "stair", half)] + [(f"Shop {tag}{n_front + k + 1:02d}", "sales floor", unit) for k in range(n_back)]
                + [("Toilet Zone", "store", tz), ("Stair 2", "stair", half), ("Lift Block", "plant", lb),
                   ("Service / Store", "store", half)])
        lobby = front[[n for n, *_ in front].index("Entrance Lobby" if i == 0 else "Upper Lobby")][0]
        gap = sum(w for *_, w in back) - sum(w for *_, w in front)  # the shorter side takes the difference: no shop stretches
        widen = lambda rows, nm, d: [(n, o, w + d if n == nm else w) for n, o, w in rows]  # noqa: E731
        front, back = (widen(front, lobby, gap), back) if gap > 0 else (front, widen(back, "Service / Store", -gap))
        W = max(sum(w for *_, w in front), sum(w for *_, w in back))
        tiles = _bands([(depth, front), (4500, [("Concourse", "circulation", W)]), (depth, back)], W)
        # the service core: lifts and public toilets on the concourse, a service corridor behind them, staff toilets,
        # electrical and plant rooms off the corridor, which reaches the store and its service door
        z = tiles.pop("Toilet Zone")[0]
        _toilet_suite(tiles, z.x0, z.x1, z.y0, z.y1, sizes)  # entered from the concourse
        k = tiles.pop("Lift Block")[0]
        if lift_w:  # a passenger lift and a service lift on the concourse, the electrical room behind them
            tiles["Lift 1"] = (Rect(k.x0, k.y0, k.x0 + 2400, k.y0 + 2600), "lift")
            tiles["Service Lift"] = (Rect(k.x0 + 2400, k.y0, k.x1, k.y0 + 2600), "lift")
            tiles["Electrical"] = (Rect(k.x0, k.y0 + 2600, k.x1, k.y1), "plant")
        else:
            tiles["Electrical"] = (k, "plant")
        lobby_n = "Entrance Lobby" if i == 0 else "Upper Lobby"
        programme = {"type": "mall", "shops": shops, "shop_m2": round(shop_m2), "shoppers": persons, "staff": staff,
                     "fixtures": counts | ({lobby_n: {"escalator": 2}} if floors > 1 else {}),
                     "assumptions": [f"shoppers at {loads['mercantile_street'] if i == 0 else loads['mercantile_upper']} m2 "
                                     "gross per person on this floor (NBC 2016 Part 4 Table 3), half men",
                                     "public toilets 1 WC and 1 basin per 50 of each sex, at least 2, urinals 1 per 50 men; staff "
                                     "(one per 30 m2 of shops) share them, their staff-scale fittings added (NBC 2016 Part 9 Table 15)",
                                     "shop units are shells: tenants fit them out",
                                     "the mall is sprinklered (NBC 2016 Part 4 Table 7 for mercantile floors over 500 m2): 45 m travel"]}
        # ground: exits at both ends of the concourse, the service door and each exit or stair to the street
        # ground floor: the entrance, the concourse ends, the store's service door and (single floor) the exit passages;
        # stairs need no street door of their own: they open on the concourse, which has the exits
        doors = ([{"room": "Service / Store", "side": "N"}, {"room": "Concourse", "side": "W", "width": 1800},
                  {"room": "Concourse", "side": "E", "width": 1800}]
                 + ([{"room": e, "side": "S"} for e in exits] if floors == 1 else []) if i == 0 else [])
        spec, report = _spec(name, "mall", tiles, "Concourse", programme, entrance=i == 0, storey_height=4500, ceiling=3600,
                             extra_doors=doors)
        _open_up(spec, {n for n, (_, o) in tiles.items() if o == "sales floor"}, unit)  # shopfronts: the bay less 300 nibs
        _open_up(spec, {"Toilet Lobby"}, 1500.0)
        _suite_doors(spec, "S")
        for o in spec["openings"]:  # the electrical room opens from the store (back of house), not the concourse
            if o["room"] == "Electrical" and o["kind"] == "door":
                o.update(side="E", offset_mm=300.0)
        if i == 0:
            _main_entrance(spec, "Entrance Lobby")
            if floors > 1:  # the door in the clear strip east of the escalators, so the walk in meets no escalator foot
                r_ = next(x for x in spec["rooms"] if x["name"] == "Entrance Lobby")
                for o in spec["openings"]:
                    if o["room"] == "Entrance Lobby" and o["side"] == "S" and o["kind"] == "door":
                        o["offset_mm"] = max(o["offset_mm"], 2400 + (r_["width_mm"] - 2400 - o["width_mm"]) / 2)
        _open_up(spec, {"Entrance Lobby", "Upper Lobby"}, 3600.0)
        return spec, report

    if floors <= 1:
        return level(0)
    return _stack(name, [level(i) for i in range(floors)], 4500.0,
                  {"type": "mall", "floors": floors, "shops_per_floor": shops, "shops": shops * floors})


def _stack(name: str, levels: list[tuple[dict[str, Any], dict[str, Any]]], height: float,
           programme: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """A multi-storey project from per-floor specs on one footprint: floor names and levels set, ground first."""
    specs = []
    level_mm = 0.0
    for i, (sp, _) in enumerate(levels):
        st = sp["storeys"][0]
        st["name"], st["elevation_mm"] = ("Ground Floor" if i == 0 else f"Floor {i:02d}"), level_mm
        level_mm += float(st.get("height_mm") or height)  # a 3600 hotel ground floor under 3300 guest floors
        specs.append(sp)
    programme = programme | {"levels": [sp["programme"] for sp in specs]}
    project = {"schema_version": 2, "project": {**specs[0]["project"], "name": name}, "levels": specs,
               "site": specs[0]["site"], "programme": programme}
    report = {"footprint_mm": levels[0][1]["footprint_mm"],
              "rooms": [r for i, (_, rp) in enumerate(levels) for r in rp["rooms"]]}
    return project, report


def hotel_lobby(seats: int = 150, name: str = "Hotel Lobby Floor") -> tuple[dict[str, Any], dict[str, Any]]:
    """Hotel ground floor: one lobby from the entrance (reception desk and lounge seating in it) with the back office
    behind the desk; a pre-function space (the circulation) between the lobby and the banquet hall, with the public
    toilet suite off the lobby (a toilet lobby splitting into men's, women's and accessible); the banquet hall, its
    kitchen and store behind. Public toilets by NBC Part 9 Table 9 for the banquet guests (men two-thirds)."""
    counts = _hotel_public_counts(seats)
    rs = standards()["programmes"]["restaurant"]
    per_seat = sum(rs["area_per_seat_sqft"].get("banquet", rs["area_per_seat_sqft"]["full_service"])) / 2 / 10.7639
    hall = seats * per_seat
    hall_w = round(math.sqrt(hall * 1.3) * 1000 / 300) * 300  # a hall about 1.3 times as wide as deep
    zone = max(6000.0, 1000.0 * max(c["wc"] for c in counts.values()) + 200)  # the suite's length: every cubicle in a row
    tz = _suite_width(counts, zone)
    W = max(18000.0, hall_w / 0.7, tz + 6000)
    hall_d = max(9000.0, math.ceil(math.ceil(seats / 4) / max(1, int((W * 0.7 - 400) // 2100))) * 2100 + 600)
    back = [("Banquet Hall", "dining hall", 0.72), ("Banquet Kitchen", "commercial kitchen", 0.28)]  # the kitchen keeps its stores
    tiles = _bands([(6500, [("Lobby", "foyer", W - 3000), ("Back Office", "cabin", 3000)]),
                    (zone, [("Toilet Zone", "store", tz), ("Pre-function", "circulation", W - tz)]),
                    (hall_d, back)], W)
    z = tiles.pop("Toilet Zone")[0]
    _toilet_suite(tiles, z.x0, z.x1, z.y0, z.y1, counts)  # entered from the hotel lobby
    programme = {"type": "hotel_lobby", "seats": seats, "banquet_m2": round(hall, 1), "fixtures": counts,
                 "assumptions": ["public toilets for the banquet seats by NBC 2016 Part 9 Table 9, men two-thirds",
                                 "guest floors are separate briefs ('hotel floor with N rooms')"]}
    # the banquet hall has its own exits; the kitchen and store a service door; the pre-function space an exit
    spec, report = _spec(name, "hotel", tiles, "Pre-function", programme, storey_height=4500, ceiling=3600,
                         extra_doors=[{"room": "Banquet Kitchen", "side": "N", "at": "end"}, {"room": "Banquet Hall", "side": "S", "at": "end"},
                                      {"room": "Pre-function", "side": "E"}]
                         # a hall for more than 150 needs a fire exit of its own at the far end (30 m travel)
                         + ([{"room": "Banquet Hall", "side": "W", "at": "end"}] if seats > 150 else []))
    _open_up(spec, {"Lobby"}, 3000.0)
    _open_up(spec, {"Toilet Lobby"}, 1500.0)
    _suite_doors(spec, "S")
    for o in spec["openings"]:  # the back office opens from behind the reception desk
        if o["room"] == "Back Office" and o["kind"] == "door":
            o.update(side="W", offset_mm=6500 / 2 - 450)
    _kitchen_door(spec, "Banquet Kitchen")
    _hall_doors(spec, ["Banquet Hall"])
    _main_entrance(spec, "Lobby")
    return spec, report


# ---------------------------------------------------------------- hotel guestroom floor

def _hotel_plan(rooms: int, room_class: str) -> tuple[dict[str, tuple[Rect, str]], dict[str, str], float, float, int]:
    """Tiles of a typical guestroom floor: double-loaded corridor; each room one bay, with the bath and the entry vestibule
    (wardrobe) at the corridor side and the bed zone at the window; the core (guest lifts, service lift, linen)
    in the middle of one side; a stair at each end for two escape routes."""
    ht = standards()["programmes"]["hotel"]
    lo, hi = ht["room_m2"][room_class]
    bay = 3900.0
    depth = max(6000.0, round((lo + hi) / 2 * 1e6 / bay / 100) * 100)
    bath_d = 2400.0
    corridor = max(ht["corridor_clear_mm"][0] + 100, 1900.0)  # 1.8 m clear: two trolleys pass, a door leaf open
    n_south = math.ceil(rooms / 2)
    n_north = rooms - n_south
    tiles: dict[str, tuple[Rect, str]] = {}
    attached: dict[str, str] = {}

    accessible: list[int] = []

    def guestroom(no: int, x: float, y0: float, toward_corridor_low: bool, w: float = bay) -> None:
        """One bay of width w at x; the corridor side is y0 (low) for north rooms, y0 + depth for south rooms.
        Neighbouring rooms are mirrored in pairs so their baths meet back to back on one wet wall and share a
        stack (every reviewed hotel floor does this: docs/knowledge/drawing-reviews batches 09-14)."""
        r, b, e = f"Room {no}", f"Bath {no}", f"Entry {no}"
        bw = 2300.0 if no in accessible else 2000.0  # (its entry stays 1.5 m clear for a wheelchair turn)  # the accessible bath: a 1500 turning circle beside the WC
        flip = no % 2 == 0
        bx, ex0, ex1 = (x + w - bw, x, x + w - bw) if flip else (x, x + bw, x + w)
        ya, yb = (y0, y0 + bath_d) if toward_corridor_low else (y0 + depth - bath_d, y0 + depth)
        tiles[b] = (Rect(bx, ya, bx + bw, yb), "bathroom")
        tiles[e] = (Rect(ex0, ya, ex1, yb), "dress")
        tiles[r] = (Rect(x, y0 + bath_d, x + w, y0 + depth) if toward_corridor_low else Rect(x, y0, x + w, y0 + depth - bath_d), "sleeping")
        attached[b] = e

    core_w = 2400 + 2600 + 2400  # staff lift with housekeeping, the lift lobby, two guest lifts
    stair_w = 3000.0
    stair_gap = 44000.0  # stairs no more than about 44 m apart: every corridor point within about 22 m of one
    L = n_south * bay + core_w
    n_stairs = max(2, math.ceil(L / stair_gap) + 1)
    while True:  # north side: rooms between the stairs
        per = math.ceil(n_north / (n_stairs - 1))
        L = max(L, (n_stairs - 1) * per * bay + n_stairs * stair_w)
        if L / (n_stairs - 1) <= stair_gap:
            break
        n_stairs += 1
    # south side (corridor above): rooms either side of the core; a spare length under a store's width widens the lift
    # lobby rather than stretching a guestroom past its class
    lob_w = 2600.0
    extra = L - n_south * bay - core_w
    if 0 < extra < 2400:
        lob_w += extra
        core_w += extra
    half = n_south // 2
    x = 0.0
    no = 101
    shaft_d = 2600.0
    for i in range(n_south):
        if i == half:
            # three lifts. West: the staff (service) lift at the corridor end, opening into housekeeping behind it (on
            # the ground floor the back office). Middle: the lift lobby, from the corridor to the facade. East: the two
            # guest lifts one behind the other, both opening into the lift lobby; a linen cupboard beyond them.
            tiles["Staff Lift"] = (Rect(x, depth - shaft_d, x + 2400, depth), "lift")
            tiles["Housekeeping"] = (Rect(x, 0, x + 2400, depth - shaft_d), "linen")
            xl = x + 2400 + lob_w
            tiles["Lift Lobby"] = (Rect(x + 2400, 0, xl, depth), "foyer")
            if depth - 2 * shaft_d >= 1500:
                tiles["Lift 1"] = (Rect(xl, depth - shaft_d, x + core_w, depth), "lift")
                tiles["Lift 2"] = (Rect(xl, depth - 2 * shaft_d, x + core_w, depth - shaft_d), "lift")
                tiles["Linen"] = (Rect(xl, 0, x + core_w, depth - 2 * shaft_d), "linen")
            else:  # too shallow for a linen cupboard as well: the two guest shafts share the depth equally
                tiles["Lift 1"] = (Rect(xl, depth / 2, x + core_w, depth), "lift")
                tiles["Lift 2"] = (Rect(xl, 0, x + core_w, depth / 2), "lift")
            x += core_w
            accessible.append(no)  # the room nearest the lifts
        guestroom(no, x, 0, False)
        no += 1
        x += bay
    if L - x >= 2400:
        tiles["Store"] = (Rect(x, 0, L, depth), "store")
    elif L - x > 0:  # a sliver: the last room takes it
        guestroom(no - 1, x - bay, 0, False, L - x + bay)
    yc = depth
    tiles["Corridor"] = (Rect(0, yc, L, yc + corridor), "circulation")
    y0 = yc + corridor
    x = 0.0
    left = n_north
    for k in range(n_stairs):
        w = stair_w if k < n_stairs - 1 else L - x
        tiles[f"Stair {k + 1}"] = (Rect(x, y0, x + w, y0 + depth), "stair")
        x += w
        if k == n_stairs - 1:
            break
        take = math.ceil(left / (n_stairs - 1 - k))
        room_w = (L - x - (n_stairs - 1 - k) * stair_w) / max(1, sum(math.ceil(left / (n_stairs - 1 - k)) for _ in [0])) if take else 0
        room_w = (L - x - (n_stairs - 1 - k) * stair_w - (left - take) * bay) / take if take else 0
        spare = (room_w - bay) * take
        if take and room_w * depth / 1e6 > hi * 1.05 and spare >= 1500:  # rooms keep their class size: the spare is a store
            tiles[f"Store {k + 1}"] = (Rect(x, y0, x + spare, y0 + depth), "store")
            x += spare
            room_w = bay
        for _ in range(take):
            guestroom(no, x, y0, True, room_w)  # rooms widen a little to fill the run between stairs
            no += 1
            x += room_w
        left -= take
    return tiles, attached, depth, corridor, n_stairs, accessible


def _fire_stairs(spec: dict[str, Any], ground: bool) -> None:
    """Hotel stairs are enclosed: a 1000 fire door (self-closing) from the corridor in place of the open archway,
    opening into the stair, the way of escape; on the ground floor each stair also has its own door to the outside
    (where its window was), opening out, so the stairs discharge straight to open air."""
    stairs = {r["name"]: r for r in spec["rooms"] if r["occupancy"] == "stair"}
    for o in list(spec["openings"]):
        if o["room"] not in stairs:
            continue
        if o["kind"] == "opening":  # self-closing fire door, opening into the stair (the way of escape)
            o.update(kind="door", width_mm=1000.0, hinge="start", offset_mm=o["offset_mm"] + 100, swing="in")
        elif o["kind"] == "window" and ground:
            o.update(kind="door", width_mm=1000.0, hinge="start", height_mm=2100, swing="out",
                     offset_mm=o["offset_mm"] + (o["width_mm"] - 1000.0) / 2)
            o.pop("sill_mm", None)


def _accessible_rooms(spec: dict[str, Any], rooms: list[int]) -> None:
    """The accessible guestrooms: 1000 room and bath doors (900 clear for a wheelchair)."""
    for o in spec["openings"]:
        if o["kind"] != "door":
            continue
        for no in rooms:
            if o["room"] in (f"Entry {no}", f"Room {no}", f"Bath {no}"):
                o["width_mm"] = max(o["width_mm"], 1000.0)  # 900 clear past the leaf and stops


def _hall_doors(spec: dict[str, Any], halls: list[str]) -> None:
    """Banquet halls and restaurants: their doors double-leaf, 1800, opening out, for the crowd leaving together."""
    size = {r["name"]: r for r in spec["rooms"]}
    for o in spec["openings"]:
        if o["room"] in halls and o["kind"] == "door":
            length = size[o["room"]]["depth_mm"] if o["side"] in "EW" else size[o["room"]]["width_mm"]
            o["width_mm"] = 1800.0
            o["swing"] = "out"  # the way of escape
            o["offset_mm"] = max(300.0, min(o["offset_mm"], length - 2100.0))


def _hall_exits(spec: dict[str, Any], halls: list[str]) -> None:
    """Each hall also exits straight to the open air through its outer wall (a double door in place of the window
    nearest the hall's far end), so the crowd is not all sent into the guest corridor."""
    fp = spec["footprint"]
    t, D_ = fp["exterior_wall_mm"], fp["depth_mm"]
    size = {r["name"]: r for r in spec["rooms"]}
    for h in halls:
        r = size[h]
        if abs(r["y_mm"] + r["depth_mm"] - (D_ - t)) > 1:
            continue  # not on the outer wall
        off = max(300.0, r["width_mm"] - 2100.0)
        spec["openings"] = [o for o in spec["openings"] if not (o["room"] == h and o["side"] == "N" and o["kind"] == "window"
                                                                 and o["offset_mm"] < off + 2000 and off - 200 < o["offset_mm"] + o["width_mm"])]
        spec["openings"].append({"name": f"DX{len(spec['openings'])}", "room": h, "side": "N", "offset_mm": off, "width_mm": 1800.0,
                                 "kind": "door", "height_mm": 2100, "hinge": "start", "swing": "out"})


def hotel_floor(rooms: int = 20, room_class: str = "midscale", name: str = "Hotel Typical Floor") -> tuple[dict[str, Any], dict[str, Any]]:
    """Typical guestroom floor (see _hotel_plan)."""
    tiles, attached, depth, corridor, n_stairs, accessible = _hotel_plan(rooms, room_class)
    programme = {"type": "hotel", "rooms": rooms, "class": room_class, "room_m2": round(3900.0 * depth / 1e6, 1),
                 "corridor_mm": corridor, "stairs": n_stairs, "accessible_rooms": accessible,
                 "assumptions": ["lift count and sizes are planning allowances; a lift consultant sizes them",
                                 "one accessible guestroom per floor, next to the lifts (confirm the share with the local rule)",
                                 "stairs enclosed with self-closing fire doors; fire lift, lift lobby protection and stair "
                                 "pressurisation or venting by the fire consultant",
                                 "the building is sprinklered (NBC requires it for hotels above 15 m): 30 m travel distance"]}
    spec, report = _spec(name, "hotel", tiles, "Corridor", programme, entrance=False, attached=attached, storey_height=3300,
                         ceiling=2750)
    _lift_doors(spec)
    for o in spec["openings"]:  # the lift lobby behind a pair of smoke-stop fire doors off the corridor
        if o["room"] == "Lift Lobby" and o["kind"] == "opening":
            o.update(kind="door", width_mm=1500.0, hinge="start")
    rm = {r["name"]: r for r in spec["rooms"]}
    for o in spec["openings"]:  # the entry's two doors beside its bath wall: the far wall takes the wardrobe
        n = o["room"]
        if o["kind"] != "door" or not (n.startswith("Entry ") or n.startswith("Room ")):
            continue
        no = n.split(" ")[1]
        e, bth = rm.get(f"Entry {no}"), rm.get(f"Bath {no}")
        if not e or not bth:
            continue
        x_abs = e["x_mm"] + 100 if bth["x_mm"] < e["x_mm"] else e["x_mm"] + e["width_mm"] - 100 - o["width_mm"]
        o["offset_mm"] = x_abs - rm[n]["x_mm"]
    for o in spec["openings"]:  # a guest bath's door opens out into the entry, clear of the WC and shower
        if o["kind"] == "door" and o["room"].startswith("Bath "):
            o["swing"] = "out"
    _fire_stairs(spec, ground=False)
    _accessible_rooms(spec, accessible)
    return spec, report


def _kitchen_door(spec: dict[str, Any], kitchen: str) -> None:
    """The kitchen's service door to its hall: a 1500 pair of double-acting leaves (one way in, one way out)."""
    for o in spec["openings"]:
        if o["room"] == kitchen and o["kind"] == "door" and o["side"] == "S":
            o.update(side="W", offset_mm=300.0, width_mm=1500.0)


def _lift_doors(spec: dict[str, Any]) -> None:
    """Hotel lifts: the two guest lifts open west into the lift lobby; the staff lift opens south into housekeeping
    (the back office on the ground floor), so luggage and linen go up without crossing the guest lobby. Housekeeping
    and the linen cupboard open off the lift lobby."""
    depth_of = {r["name"]: r["depth_mm"] for r in spec["rooms"]}
    for o in spec["openings"]:
        side = {"Lift 1": "W", "Lift 2": "W", "Staff Lift": "S"}.get(o["room"])
        if side and o["kind"] == "opening":  # Lift 2's landing door at its top, beside Lift 1's
            o.update(side=side, width_mm=1000, offset_mm=700.0 if side == "S" else
                     depth_of[o["room"]] - 1800.0 if o["room"] == "Lift 2" else 800.0)
        elif o["room"] == "Housekeeping" and o["kind"] == "door":  # beside the corridor, where the trolleys go
            o.update(side="E", offset_mm=max(300.0, depth_of["Housekeeping"] - 1100.0))
        elif o["room"] == "Linen" and o["kind"] == "door":
            o.update(side="W", offset_mm=100.0)


def _hotel_public_counts(seats: int) -> dict[str, dict[str, int]]:
    """Public toilets for the seats of a hotel's public rooms (NBC 2016 Part 9 Sec 2 Table 9, men two-thirds)."""
    r = value("toilet.hotel_public_counts")
    men = math.ceil(seats * r["male_share"])
    women = seats - men
    wc_m = math.ceil(min(men, r["men_upto"]) / r["men_per"]) + math.ceil(max(0, men - r["men_upto"]) / r["men_over_per"])
    wc_f = (r["women_per_100"] * math.ceil(min(women, r["women_upto"]) / 100)
            + math.ceil(max(0, women - r["women_upto"]) / r["women_over_per"]))
    return {"Toilets Men": {"wc": max(1, wc_m), "basin": max(1, wc_m), "urinal": math.ceil(men / r["urinal_per"])},
            "Toilets Women": {"wc": max(1, wc_f), "basin": max(1, wc_f)}}


def hotel_building(rooms: int = 20, floors: int = 4, room_class: str = "midscale",
                   name: str = "Hotel") -> tuple[dict[str, Any], dict[str, Any]]:
    """A hotel of `floors` storeys: guest floors of `rooms` rooms over a ground floor built on the same grid, so the
    lifts, stairs and corridor stack. Ground: entrance lobby, reception and lounge on one side of the lift core,
    the public toilets and a business centre on the other; across the corridor the banquet hall with its kitchen
    and, between further stairs, a restaurant with its kitchen. Public toilets by NBC Part 9 Table 9."""
    rooms = max(8, rooms)  # below eight rooms a floor cannot carry the lift core, two stairs and a ground floor
    tiles, attached, depth, corridor, n_stairs, _ = _hotel_plan(rooms, room_class)
    rs = standards()["programmes"]["restaurant"]["area_per_seat_sqft"]
    per = {k: sum(rs.get(k, rs["full_service"])) / 2 / 10.7639 for k in ("banquet", "full_service")}
    per["banquet"] = max(per["banquet"], 1.55)  # rounds of eight with service aisles (as the hall is furnished)
    core0, core1 = tiles["Staff Lift"][0].x0, tiles["Lift 1"][0].x1
    L = tiles["Corridor"][0].x1
    yn = depth + corridor
    stairs = sorted((t for t, o in tiles.values() if o == "stair"), key=lambda t: t.x0)
    spans = [(a.x1, c.x0) for a, c in zip(stairs, stairs[1:])]
    halls = [("Banquet Hall" if k == 0 else f"Restaurant {k}" if len(spans) > 2 else "Restaurant",
              "banquet" if k == 0 else "full_service", x0, x1) for k, (x0, x1) in enumerate(spans)]
    seats = sum(int((x1 - x0) * 0.75 * depth / 1e6 / per[kind]) for _, kind, x0, x1 in halls)
    counts = _hotel_public_counts(seats)
    g: dict[str, tuple[Rect, str]] = {}

    def strip(x0: float, x1: float, y0: float, y1: float, rows: list[tuple[str, str, float]]) -> None:
        total = sum(w for *_, w in rows)
        x = x0
        for k, (n, o, w) in enumerate(rows):
            ww = x1 - x if k == len(rows) - 1 else round((x1 - x0) * w / total / 50) * 50
            g[n] = (Rect(x, y0, x + ww, y1), o)
            x += ww

    # one lobby from the entrance: the reception desk and the lounge seating stand in it (no walls between them).
    # The public washrooms are a suite off the corridor (a toilet lobby splitting into men's, women's, accessible),
    # beside the lift core where the floor has room, else beside the lobby, else ahead of the banquet hall.
    tz = _suite_width(counts, depth)
    left, right = core0, L - core1
    side = "right" if right >= tz else "left" if left - tz >= 6000 else "north"
    north = side == "north"
    lobby_x1 = core0 - tz if side == "left" else core0
    g["Lobby"] = (Rect(0.0, 0.0, lobby_x1, depth), "foyer")
    rest0 = core1 + tz if side == "right" else core1
    if side == "right" and L - rest0 < 3000:  # a sliver: the suite takes it, both washrooms widening alike
        tz, rest0 = L - core1, L
    if not north:
        zx = core1 if side == "right" else lobby_x1
        _toilet_suite(g, zx, zx + tz, depth, 0.0, counts)
    if L - rest0 >= 3000:
        k = math.ceil((L - rest0) / 6000)
        strip(rest0, L, 0.0, depth, [("Business Centre" if j_ == 0 else f"Meeting {j_}", "meeting", 1) for j_ in range(k)])
    for n, (t, o) in tiles.items():  # the lifts, the corridor and the stairs stay where the guest floors have them
        if o in ("lift", "stair", "circulation"):
            g[n] = (t, o)
    # behind the reception desk (the lobby's east wall), under the staff lift: one back area halved into the luggage
    # room and the back office, both entered from the lobby beside and behind the desk; the staff lift opens into the
    # back office, so luggage goes up from there. The vertical lift lobby; a store beyond the guest lifts.
    h = tiles["Housekeeping"][0]
    g["Luggage Room"] = (Rect(h.x0, h.y0, h.x1, h.y0 + h.h / 2), "store")
    g["Back Office"] = (Rect(h.x0, h.y0 + h.h / 2, h.x1, h.y1), "cabin")
    g["Lift Lobby"] = (tiles["Lift Lobby"][0], "circulation")
    if "Linen" in tiles:  # behind the guest lifts: the staff WC, off the lift lobby's service end
        g["Staff WC"] = (tiles["Linen"][0], "toilet block")
    for hall, kind, x0, x1 in halls:
        kitchen = "Banquet Kitchen" if hall == "Banquet Hall" else f"{hall} Kitchen"
        if north and hall == "Banquet Hall":  # the toilet suite ahead of the hall, entered from the corridor
            _toilet_suite(g, x0, x0 + tz, yn, yn + depth, counts)
            x0 += tz
        if hall == "Banquet Hall" and "Linen" not in tiles and x1 - x0 >= 9000:  # no room behind the lifts: the staff
            g["Staff WC"] = (Rect(x1 - 1800, yn, x1, yn + 2400), "toilet block")  # WC off the corridor
            g["Dry Store"] = (Rect(x1 - 1800, yn + 2400, x1, yn + depth), "store")  # the kitchen's dry store behind it
            x1 -= 1800
        strip(x0, x1, yn, yn + depth, [(hall, "dining hall", 3), (kitchen, "commercial kitchen", 1)])
    if L - stairs[-1].x1 >= 2400:  # a sliver past the last stair
        g["Store"] = (Rect(stairs[-1].x1, yn, L, yn + depth), "store")
    # each hall: two doors on the corridor; each kitchen: its door to the hall and one service door at the far end
    doors = ([{"room": h, "side": "S", "at": "end"} for h, *_ in halls]
             + [{"room": "Banquet Kitchen" if h == "Banquet Hall" else f"{h} Kitchen", "side": "N", "at": "end"} for h, *_ in halls])
    ground_prog = {"type": "hotel_ground", "seats": seats, "fixtures": counts,
                   "assumptions": ["public toilets for the banquet and restaurant seats by NBC 2016 Part 9 Table 9, men two-thirds",
                                   "the building is sprinklered (NBC requires it for hotels above 15 m): 30 m travel"]}
    ground = _spec(name, "hotel", g, "Corridor", ground_prog, storey_height=3600, ceiling=3000, extra_doors=doors)
    # the lobby opens wide to the corridor, the toilet lobby through one opening; kitchens serve their halls
    _open_up(ground[0], {"Lobby", "Lift Lobby"}, 3000.0)
    _open_up(ground[0], {"Toilet Lobby"}, 1500.0)
    _suite_doors(ground[0], "S" if north else "N")
    for o in ground[0]["openings"]:
        if o["kind"] != "door":
            continue
        hh = tiles["Housekeeping"][0].h / 2
        if o["room"] == "Back Office":  # from the staff space behind the reception desk
            o.update(side="W", offset_mm=max(100.0, min(depth / 2 - hh - 450, hh - 1000)))
        elif o["room"] == "Luggage Room":  # beside the desk, for the bell desk
            o.update(side="W", offset_mm=200.0)
        elif o["room"] == "Staff WC" and "Linen" in tiles:
            o.update(side="W", offset_mm=100.0)
        elif o["room"] == "Staff WC":
            o.update(side="S", offset_mm=450.0)  # off the corridor, never into the kitchen beside it
        elif o["room"] == "Dry Store":
            o.update(side="W", offset_mm=300.0)  # from the kitchen
    _lift_doors(ground[0])
    _main_entrance(ground[0], "Lobby")
    for hall, *_ in halls:  # the kitchen's door to its hall: beside the pass, at the corridor end of the shared wall
        _kitchen_door(ground[0], "Banquet Kitchen" if hall == "Banquet Hall" else f"{hall} Kitchen")
    _hall_doors(ground[0], [h for h, *_ in halls])
    _hall_exits(ground[0], [h for h, *_ in halls])
    _fire_stairs(ground[0], ground=True)
    guest = [hotel_floor(rooms, room_class, name=name) for _ in range(floors - 1)]
    # the ground floor carries the guest floors' frame: their columns and beams come straight down (no transfer)
    from archcad.building import load_building
    from archcad.structure import frame
    from archcad.structure import _in_wall
    fr = frame(load_building(guest[0][0]), floors)
    # only the columns that land on a ground-floor wall come down; the ones over the halls are picked up by deep
    # beams on the party-wall lines spanning facade to corridor, so the halls and the lobby stay clear
    gb = load_building(ground[0])
    kept = [p for p in fr.points if _in_wall(gb, *p)]
    for k_ in (0, 1):  # a deep beam no longer than 7.5 m: where kept columns are further apart, one comes down between
        lines_: dict[int, list] = {}
        for p in fr.points:
            lines_.setdefault(round(p[k_]), []).append(p)
        for pts in lines_.values():
            pts.sort(key=lambda q: q[1 - k_])
            on = [p for p in pts if p in kept]
            for a_, c_ in zip(on, on[1:]):
                mid_pt = ((a_[0] + c_[0]) / 2, (a_[1] + c_[1]) / 2)
                # only along a ground wall: inside a hall the columns on that line ride on the cross beams instead
                if c_[1 - k_] - a_[1 - k_] > 7500 and _in_wall(gb, *mid_pt):
                    mid_ = (a_[1 - k_] + c_[1 - k_]) / 2
                    kept.append(min((p for p in pts if a_[1 - k_] < p[1 - k_] < c_[1 - k_]), key=lambda q: abs(q[1 - k_] - mid_), default=a_))
    kept = list(dict.fromkeys(kept))
    # every guest-floor column lands on a ground column or on a transfer beam between two that do (along its own
    # column line, at most 9 m); one that can do neither comes down as a column where it stands
    carried = []
    for _ in range(3):  # (a column brought down can carry the next one)
        for p in fr.points:
            if p in kept or any(math.dist(p, q) < 150 for q in kept):
                continue
            hold = None
            for k_ in (0, 1):
                same = [q for q in kept if abs(q[k_] - p[k_]) < 1]
                lo = max((q for q in same if q[1 - k_] < p[1 - k_]), key=lambda q: q[1 - k_], default=None)
                hi = min((q for q in same if q[1 - k_] > p[1 - k_]), key=lambda q: q[1 - k_], default=None)
                if lo and hi and hi[1 - k_] - lo[1 - k_] <= 9000 and (hold is None or math.dist(lo, hi) < math.dist(*hold)):
                    hold = (lo, hi)
            if not hold:  # its grid line meets a ground wall either side within 9 m: columns there, a beam between
                for k_ in (0, 1):
                    ends = []
                    for sgn in (-1, 1):
                        d_ = 50
                        while d_ <= 9000:
                            q = (p[0], p[1] + sgn * d_) if k_ == 0 else (p[0] + sgn * d_, p[1])
                            if _in_wall(gb, *q):
                                ends.append(q)
                                break
                            d_ += 50
                    if len(ends) == 2 and math.dist(*ends) <= 7400 and (hold is None or math.dist(*ends) < math.dist(*hold)):
                        hold = tuple(ends)
                if hold:
                    kept += [q for q in hold if not any(math.dist(q, c) < 300 for c in kept)]
            if hold:
                carried.append([list(hold[0]), list(hold[1])])
            elif _ == 2:
                kept.append(p)
    beams = list({(tuple(a_), tuple(c_)): [a_, c_] for a_, c_ in carried}.values())
    for k_ in (0, 1):  # beams between neighbouring kept columns along each column line
        lines: dict[int, list] = {}
        for p in kept:
            lines.setdefault(round(p[k_]), []).append(p)
        for pts in lines.values():
            pts.sort(key=lambda q: q[1 - k_])
            beams += [[list(a_), list(c_)] for a_, c_ in zip(pts, pts[1:]) if math.dist(a_, c_) <= 7500
                      and [list(a_), list(c_)] not in beams]
    ground[0]["structure_above"] = {"columns": [list(p) for p in kept], "beams": beams, "loads": [list(p) for p in fr.points]}
    lob = next(r_ for r_ in ground[0]["rooms"] if r_["name"] == "Lobby")
    for o in ground[0]["openings"]:  # the main door not on the axis of a lobby column
        if o["room"] == "Lobby" and o["kind"] == "door" and o["side"] == "S":
            for _ in range(4):
                cx = lob["x_mm"] + o["offset_mm"] + o["width_mm"] / 2
                if not any(abs(p[0] - cx) < 1200 and lob["y_mm"] + 300 < p[1] < lob["y_mm"] + lob["depth_mm"] for p in kept):
                    break
                o["offset_mm"] = max(300.0, min(lob["width_mm"] - o["width_mm"] - 300, o["offset_mm"] + 1500))
    for _ in range(6):  # the main door clear of every column the ground frame puts in the lobby's street wall
        d_ = next((o for o in ground[0]["openings"] if o["room"] == "Lobby" and o["kind"] == "door" and o["side"] == "S"), None)
        if d_ is None:
            break
        fr0 = frame(load_building(ground[0]), floors)
        x0_ = lob["x_mm"] + d_["offset_mm"]
        if not any(x0_ - 400 < (q.x0 + q.x1) / 2 < x0_ + d_["width_mm"] + 400 and q.y0 < lob["y_mm"] + 100 for _, q in fr0.columns):
            break
        d_["offset_mm"] = d_["offset_mm"] - 700 if d_["offset_mm"] > 1000 else d_["offset_mm"] + 700
    import json
    import re as _re
    guest = [(json.loads(_re.sub(r'"(Room|Bath|Entry) 1(\d\d)"', lambda m, f=k + 1: f'"{m.group(1)} {f}{m.group(2)}"',
                                json.dumps(sp))), rp) for k, (sp, rp) in enumerate(guest)]  # rooms 101.., 201.., by floor
    return _stack(name, [ground] + guest, 3600.0,
                  {"type": "hotel_building", "floors": floors, "rooms_per_floor": rooms, "rooms": rooms * (floors - 1),
                   "class": room_class, "public_seats": seats})


# ---------------------------------------------------------------- furniture

def fixtures_for(b: Building, room: Room) -> list[Any]:
    from archcad.interiors import Fixture
    r, occ = room.rect, room.occupancy
    out: list[Any] = []

    def add(kind: str, label: str, x0: float, y0: float, x1: float, y1: float, z1: float = 750) -> bool:
        q = Rect(x0, y0, x1, y1)
        if r.contains(q):
            out.append(Fixture(room.name, kind, label, q, 0.0, z1))
            return True
        return False

    if room.name.startswith("Wash Area"):  # the shared basin of the baths off it, on a side wall with no door
        from archcad.design_check import touch_across
        busy = {min("NSEW", key=lambda k_, q=o.rect: {"N": abs(q.cy - r.y1), "S": abs(q.cy - r.y0), "E": abs(q.cx - r.x1),
                                                     "W": abs(q.cx - r.x0)}[k_])
                for o in b.openings if o.room == room.name or touch_across(r, o.rect)}
        for sd in ("E", "W", "N", "S"):
            if sd not in busy:
                L = min(1000.0, (r.h if sd in "EW" else r.w) - 300)
                c = r.cy if sd in "EW" else r.cx
                q = {"E": (r.x1 - 550, c - L / 2, r.x1, c + L / 2), "W": (r.x0, c - L / 2, r.x0 + 550, c + L / 2),
                     "N": (c - L / 2, r.y1 - 550, c + L / 2, r.y1), "S": (c - L / 2, r.y0, c + L / 2, r.y0 + 550)}[sd]
                add("basin", "BASIN", *q, 850)
                break
        return out
    if occ == "court" and any(x_.occupancy == "parking" for x_ in b.rooms):
        # at the stilt: a tandem pair of bays down the court (one flat's two cars), driven in from its open outer end
        outer_w = r.x0 - b.footprint.x0 < 400
        bw, bl = b.bay_mm
        if r.h >= bw + 200 and r.w >= 2 * bl + 400:
            y0 = r.y1 - bw - 100  # a 1.0 m strip kept along the other wall: the ducts on the court stay reachable
            for k in range(2):
                x0 = r.x0 + 100 + k * bl if outer_w else r.x1 - 100 - (k + 1) * bl
                add("car", "TANDEM", x0, y0, x0 + bl, y0 + bw, 0)  # (one flat's pair: the inner car behind the outer)
        return out
    if occ == "parking":  # car bays (b.bay_mm, 2500 x 5000 or the city's) against the open street front, off the drive
        front = next((o.side for o in b.openings if o.room == room.name and o.kind == "opening" and o.side in "NS"), None)
        if not front:  # mid-block, no street front: two-wheeler stands (900 x 2000) along both long walls
            n = int((r.w - 1200) // 900)
            for y0, y1 in ((r.y0 + 100, r.y0 + 2100), (r.y1 - 2100, r.y1 - 100)):
                for k in range(n):
                    add("bike", "2W", r.x0 + 600 + k * 900, y0, r.x0 + 600 + (k + 1) * 900 - 50, y1, 0)
        if front:
            bw, bl = b.bay_mm
            y0, y1 = (r.y0, r.y0 + bl) if front == "S" else (r.y1 - bl, r.y1)
            if b.columns_above:  # the bays fit between the columns coming down from the floor above
                spans = _bays(r.x0, r.x1, _stilt_cols(b, r, front, bl), bw)
            else:
                n = int((r.w - 200) // bw)
                x0 = r.x0 + (r.w - n * bw) / 2
                spans = [(x0 + k * bw, x0 + (k + 1) * bw) for k in range(n)]
            for a_, c_ in spans:
                add("car", "CAR", a_, y0, c_, y1, 0)
            # behind the car bays: two-wheeler stands (900 x 2000) against the back wall, clear of the columns
            z0, z1 = (y1 + 600, r.y1 - 100) if front == "S" else (r.y0 + 100, y0 - 600)
            if z1 - z0 >= 2000:
                zc = [x_ for x_, y_ in b.columns_above if z0 - 900 <= y_ <= z1 + 900] if b.columns_above else []
                x_ = r.x0 + 300
                ys = (z1 - 2000, z1) if front == "S" else (z0, z0 + 2000)
                keep_clear = [Rect(z.x0 - 300, z.y0 - 300, z.x1 + 300, z.y1 + 300) for z in _door_zones(b, room)]
                n2w = 0
                while x_ + 900 <= r.x1 - 300 and n2w < 3:  # three stands to a flat block
                    if all(abs(c - (x_ + 450)) > 700 for c in zc) and \
                            not any(_overlap(Rect(x_, ys[0], x_ + 850, ys[1]), z) for z in keep_clear):
                        add("bike", "2W", x_, ys[0], x_ + 850, ys[1], 0)
                        n2w += 1
                        x_ += 900
                    else:  # look a little further along
                        x_ += 150
        return out
    if occ == "open office":
        cw, ch = CLUSTER
        ncol = int((r.w - 1000) // cw)  # the room is the band less half a partition each side
        nrow = int((r.h - 1300) // ch)
        x0 = r.x0 + (r.w - ncol * cw) / 2
        y0 = r.y0 + 1500  # main aisle along the front band
        for i in range(ncol):
            for j in range(nrow):
                cx, cy = x0 + i * cw + cw / 2, y0 + j * ch + ch / 2
                for dx in (-1500, 0):
                    for dy in (-750, 0):
                        if add("workstation", "", cx + dx, cy + dy, cx + dx + 1500, cy + dy + 750):  # its chair only with it
                            chair_y = cy - 750 - 550 if dy < 0 else cy + 750 + 50
                            add("chair", "", cx + dx + 500, chair_y, cx + dx + 1000, chair_y + 500, 900)
    elif occ == "meeting":
        long_x = r.w >= r.h
        L = (r.w if long_x else r.h) - 2000
        if L >= 1200:
            if long_x:
                add("table", "DINING" if room.name == "Private Dining" else "MEETING", r.cx - L / 2, r.cy - 600, r.cx + L / 2, r.cy + 600)
                n = int(L // 700)
                for k in range(n):
                    x = r.cx - L / 2 + 100 + k * 700
                    add("chair", "", x, r.cy - 600 - 550, x + 500, r.cy - 650, 900)
                    add("chair", "", x, r.cy + 650, x + 500, r.cy + 1150, 900)
            else:
                add("table", "DINING" if room.name == "Private Dining" else "MEETING", r.cx - 600, r.cy - L / 2, r.cx + 600, r.cy + L / 2)
                n = int(L // 700)
                for k in range(n):
                    y = r.cy - L / 2 + 100 + k * 700
                    add("chair", "", r.cx - 1150, y, r.cx - 650, y + 500, 900)
                    add("chair", "", r.cx + 650, y, r.cx + 1150, y + 500, 900)
    elif occ == "cabin":  # the desk on the far wall facing the door; visitors' chairs where the room is deep enough
        side, L, D, du, to_plan = _door_frame(b, room)
        cu = L / 2 if du[1] < L / 2 - 750 or du[0] > L / 2 + 750 else (du[1] + L) / 2 if L - du[1] > du[0] else du[0] / 2
        cu = min(max(cu, 800.0), L - 800.0)  # beyond the door's swing in depth even where it shares the door's span
        put = lambda k, lab, u0, v0, u1, v1, z: add(k, lab, *(lambda q: (q.x0, q.y0, q.x1, q.y1))(to_plan(u0, v0, u1, v1)), z)  # noqa: E731
        deep = D >= 2600
        put("desk", "DESK", cu - 750, D - (1500 if deep else 1350), cu + 750, D - (750 if deep else 650), 750)
        put("chair", "", cu - 300, D - 600, cu + 300, D - 100, 900)
        if deep:
            for du_ in (-650, 150):
                put("chair", "", cu + du_, D - 2100, cu + du_ + 500, D - 1600, 900)
    elif occ == "reception" and b.building_type == "restaurant":  # the waiting lounge: seating only (the host is at the door)
        for k in range(max(1, int((r.h - 1200) // 2600))):
            y = r.y0 + 600 + k * 2600
            add("sofa", "SOFA", r.x0 + 300, y, r.x0 + 1100, y + 1800, 750)
            add("table", "", r.x0 + 1500, y + 500, r.x0 + 2100, y + 1300)
    elif occ == "reception":
        add("counter", "RECEPTION DESK", r.cx - 1200, r.y1 - 1300, r.cx + 1200, r.y1 - 600, 1050)
        add("chair", "", r.cx - 250, r.y1 - 550, r.cx + 250, r.y1 - 50, 900)  # the receptionist's chair behind it
        add("sofa", "WAITING", r.x0 + 300, r.y0 + 400, r.x0 + 300 + min(2000, r.w - 600), r.y0 + 1200, 800)
    elif occ == "pantry":
        add("counter", "PANTRY COUNTER", r.x0, r.y1 - 600, r.x1, r.y1, 900)
        add("sink", "SINK", r.cx - 400, r.y1 - 550, r.cx + 400, r.y1 - 50, 900)
        add("table", "TABLE", r.cx - 450, r.cy - 600, r.cx + 450, r.cy + 300)
        for x_, y_ in ((r.cx - 230, r.cy - 1150), (r.cx - 230, r.cy + 350), (r.cx - 1000, r.cy - 380), (r.cx + 500, r.cy - 380)):
            add("chair", "", x_, y_, x_ + 460, y_ + 460, 900)  # four seats round the pantry table
        add("fridge", "FRIDGE", r.x1 - 750, r.y1 - 1400, r.x1 - 50, r.y1 - 700, 1800)
    elif occ == "toilet block":
        out += _toilet_fittings(b, room)
    elif occ == "dining hall":
        pitch = 2100.0  # 4-top 750 x 750, chairs 450 each side, about 18 in between chairs of neighbouring tables
        ncol, nrow = int((r.w - 300) // pitch), int((r.h - 300) // pitch)
        x0, y0 = r.x0 + (r.w - ncol * pitch) / 2, r.y0 + (r.h - nrow * pitch) / 2
        zones = _door_zones(b, room)
        b_used = 0  # booth tables (restaurants)
        if b.building_type == "restaurant":  # at the street door: host stand, cash counter, waiting bench; a clear entry
            door = next((o.rect for o in b.openings if o.kind == "door" and o.exterior and o.room == room.name
                         and abs(o.rect.cy - r.y0) < 400), None)
            cafe = sum(1 for x_ in b.rooms if x_.occupancy == "handwash") == 0  # a cafe: counter service, no host
            hatch = next((o.rect for o in b.openings if o.room == "Kitchen" and o.kind == "opening"), None)
            if door:
                ex = door.cx
                if not cafe:  # a restaurant greets at the door: host stand and cash counter either side of it
                    add("counter", "HOST", ex + 1100, r.y0 + 900, ex + 2300, r.y0 + 1500, 1100)
                    add("counter", "CASH", ex - 3000, r.y0 + 300, ex - 1200, r.y0 + 900, 1050)
                zones = zones + [Rect(ex - (3200 if not cafe else 1500), r.y0, ex + (2500 if not cafe else 1500), r.y0 + 2400)]
                if not cafe and not any(x_.occupancy == "reception" for x_ in b.rooms):  # no waiting lounge: a bench
                    add("sofa", "WAITING", ex + 2700, r.y0 + 150, ex + 4500, r.y0 + 850, 750)
                    zones = zones + [Rect(ex + 2500, r.y0, ex + 4700, r.y0 + 1500)]
            if hatch and cafe:  # counter service: order and pick-up at the kitchen hatch, the cash and a display beside it
                # the order counter at the hatch, the cash and the display beside it, short of the dishwash door
                stop = min([o.rect.x0 - 300 for o in b.openings if o.room in ("Dishwash", "Office") and o.kind == "door"
                            and abs(o.rect.cy - r.y1) < 400 and o.rect.cx > hatch.x1] + [r.x1])
                add("counter", "ORDER / PICK-UP", max(r.x0, hatch.x0 - 300), r.y1 - 700, hatch.x1 + 300, r.y1, 1050)
                x_ = hatch.x1 + 300
                for lab, w_ in (("CASH", 1200), ("DISPLAY", 1500)):
                    if x_ + w_ <= stop:
                        add("counter", lab, x_, r.y1 - 700, x_ + w_, r.y1, 1050 if lab == "CASH" else 1200)
                        x_ += w_
                zones = zones + [Rect(hatch.x0 - 1500, r.y1 - 2100, x_ + 300, r.y1)]  # the queue
            elif hatch:  # a waiter station beside the pass
                add("counter", "SERVICE STATION", max(r.x0, hatch.x0 - 2100), r.y1 - 600, max(r.x0, hatch.x0 - 300), r.y1, 1000)
                zones = zones + [Rect(hatch.x0 - 2300, r.y1 - 1800, hatch.x1 + 300, r.y1)]
            # booths along the window wall opposite the guest column: banquettes either side of a table at the wall
            limit_ = dict(dict(b.fixture_counts).get(room.name, ())).get("table", 0)
            y = r.y0 + 2700
            booths = 0
            while r.w >= 8800 and y + 2050 <= r.y1 - 2400 and booths < limit_ // 3:  # (a narrow hall keeps its table grid)
                box = Rect(r.x1 - 1100, y, r.x1, y + 2050)
                if not any(_overlap(box, q) for q in zones):
                    cy = y + 1025
                    add("table", "", r.x1 - 900, cy - 375, r.x1 - 150, cy + 375)
                    for y_ in (cy + 425, cy - 1025):  # the two banquettes, two places each
                        add("chair", "", r.x1 - 1050, y_, r.x1 - 550, y_ + 600, 900)
                        add("chair", "", r.x1 - 550, y_, r.x1 - 50, y_ + 600, 900)
                    booths += 1
                y += 2100
            if booths:
                zones = zones + [Rect(r.x1 - 1700, r.y0 + 2700, r.x1, y)]
                b_used = booths
        # as many tables as the programme seats (all the grid when it does not say), the window rows first
        limit = dict(dict(b.fixture_counts).get(room.name, ())).get("table", ncol * nrow)
        limit -= b_used
        if room.name.startswith("Banquet"):  # banquet rounds: 1500 tables of eight on a 3 m grid
            from archcad.structure import _hall_lines
            gx, gy = _hall_lines(room, standards()["structure"]["span_preferred_mm"][1])
            posts = [p_ for p_ in b.columns_above if r.contains(Rect(p_[0] - 1, p_[1] - 1, p_[0] + 1, p_[1] + 1))]                 if b.columns_above else [(x_, y_) for x_ in gx for y_ in gy]  # the hall's free columns: no table on one
            # rows in the bands between the column lines, tables in the bays between the columns
            def bands(lo, hi, cuts, need):
                edges = [lo] + sorted(c for c in set(round(c_) for c_ in cuts) if lo + 600 < c < hi - 600) + [hi]
                out_ = []
                for a_, c_ in zip(edges, edges[1:]):
                    n_ = int((c_ - a_ - 300) // need)
                    m_ = a_ + (c_ - a_ - n_ * need) / 2
                    out_ += [m_ + (k_ + 0.5) * need for k_ in range(n_)]
                return out_
            # a full grid of rows (a lone column only takes out the table it would stand in); bays between lines of
            # three or more columns
            lines_x = [x_ for x_ in {round(p_[0]) for p_ in posts} if sum(abs(p_[0] - x_) < 1 for p_ in posts) >= 3]
            lines_y = [y_ for y_ in {round(p_[1]) for p_ in posts} if sum(abs(p_[1] - y_) < 1 for p_ in posts) >= 3]
            xs_ = bands(r.x0, r.x1, lines_x, 2700.0)
            ys_ = bands(r.y0, r.y1, lines_y, 3000.0)
            if len(ys_) == 2 and not lines_y:  # two rows: each against its wall (300 clear), the service aisle between
                ys_ = [r.y0 + 1550.0, r.y1 - 1550.0]
            for cx in xs_:
                for cy in ys_:
                    if any(_overlap(Rect(cx - 1200, cy - 1200, cx + 1200, cy + 1200), q) for q in zones) or                             any(abs(px - cx) < 1300 and abs(py - cy) < 1300 for px, py in posts):
                        continue
                    add("table", "", cx - 750, cy - 750, cx + 750, cy + 750)
                    for k in range(8):
                        a = math.pi * k / 4
                        qx, qy = cx + 1000 * math.cos(a), cy + 1000 * math.sin(a)
                        add("chair", "", qx - 225, qy - 225, qx + 225, qy + 225, 900)
            return out
        spots = sorted(((x0 + i * pitch + pitch / 2, y0 + j * pitch + pitch / 2) for i in range(ncol) for j in range(nrow)),
                       key=lambda c: (c[1], abs(c[0] - r.cx)))
        for cx, cy in spots:
            if limit <= 0:
                break
            if any(_overlap(Rect(cx - 875, cy - 875, cx + 875, cy + 875), q) for q in zones):
                continue  # a table whose chairs would stand in a doorway is left out
            limit -= 1
            add("table", "", cx - 375, cy - 375, cx + 375, cy + 375)
            for qx, qy in ((cx - 225, cy - 875), (cx - 225, cy + 425), (cx - 875, cy - 225), (cx + 425, cy - 225)):
                add("chair", "", qx, qy, qx + 450, qy + 450, 900)
    elif occ == "commercial kitchen":  # cooking line on the longest wall clear of doors; prep benches; the pass
        runs = _wall_runs(b, room, 300)
        wall = max(("N", "W", "E"), key=lambda k: runs[k][1] - runs[k][0])
        a_, z_ = runs[wall]
        if z_ - a_ >= max(3000.0, 0.4 * max(r.w, r.h)):
            add("range", "COOKING LINE (HOOD OVER)", *_on_wall(r, wall, a_, z_, 900), 900)
        elif r.h >= 3300 and r.w >= 4500:  # the walls are taken by doors: an island cooking line, 1200 aisles round it
            half_l = min(r.w - 3000, 6000) / 2
            if half_l >= 600:
                add("range", "COOKING ISLAND (HOOD OVER)", r.cx - half_l, r.cy - 300, r.cx + half_l, r.cy + 600, 900)
            wall = "S"  # (no wall line: every wall keeps its prep bench)
        elif z_ - a_ >= 1200:  # too shallow for an island: the line takes the best wall run there is
            add("range", "COOKING LINE (HOOD OVER)", *_on_wall(r, wall, a_, z_, 900), 900)
        for k in ("N", "W", "E"):
            if k == wall:
                continue
            lo, hi = (r.x0 + 1000, r.x1 - 1000) if k == "N" else (r.y0 + 1500, r.y1 - 1000)
            a_, z_ = _wall_runs(b, room, 0, {k: (lo, hi)})[k]
            if z_ - a_ >= 1200:
                add("prep", "PREP", *_on_wall(r, k, a_, z_, 700), 900)
        if not any(x.occupancy == "dishwash" for x in b.rooms):  # a cafe washes up in its kitchen
            runs2 = _wall_runs(b, room, 100)
            for k in sorted(runs2, key=lambda k: runs2[k][1] - runs2[k][0], reverse=True):
                a_, z_ = runs2[k]
                c = Rect(*_on_wall(r, k, a_, min(z_, a_ + 1500), 700))
                if z_ - a_ >= 1200 and not any(_overlap(c, f.rect) for f in out):
                    add("sink", "POT WASH", c.x0, c.y0, c.x1, c.y1, 900)
                    if z_ - a_ >= 3000:  # the dishwash beside it, on the same wall
                        d_ = Rect(*_on_wall(r, k, a_ + 1600, min(z_, a_ + 2900), 700))
                        if not any(_overlap(d_, f.rect) for f in out):
                            add("sink", "DISHWASH", d_.x0, d_.y0, d_.x1, d_.y1, 900)
                    break
        hatch = next((o.rect for o in b.openings if o.room == room.name and o.kind == "opening" and abs(o.rect.cy - r.y0) < 400), None)
        if hatch:  # the pass counter stands at the serving hatch
            add("counter", "PASS", max(r.x0, hatch.x0 - 300), r.y0, min(r.x1, hatch.x1 + 300), r.y0 + 600, 900)
        else:
            a_, z_ = _wall_runs(b, room, 0, {"S": (r.x0 + 1200, r.x1 - 1200)})["S"]
            for f_ in [f_ for f_ in out if f_.rect.y0 < r.y0 + 800]:  # keep off what already stands on that wall
                if f_.rect.x0 - 100 - a_ >= z_ - f_.rect.x1 - 100:
                    z_ = min(z_, f_.rect.x0 - 100)
                else:
                    a_ = max(a_, f_.rect.x1 + 100)
            if z_ - a_ >= 1200:
                add("counter", "PASS", *_on_wall(r, "S", a_, z_, 600), 900)
    elif occ == "circulation" and room.name == "Toilet Lobby" and b.building_type == "restaurant" and not any(
            x.occupancy == "handwash" for x in b.rooms):  # a cafe: two hand-wash basins in the toilet lobby
        runs = _wall_runs(b, room, 150)
        wall = max(runs, key=lambda k: runs[k][1] - runs[k][0])
        a_, z_ = runs[wall]
        for k in range(min(2, int((z_ - a_ + 150) // 700))):
            add("basin", "", *_on_wall(r, wall, a_ + k * 700, a_ + k * 700 + 550, 550), 850)
    elif occ == "handwash":  # a basin counter on the longest wall clear of the door
        runs = _wall_runs(b, room, 150)
        wall = max(runs, key=lambda k: runs[k][1] - runs[k][0])
        a_, z_ = runs[wall]
        hall_tables = next((dict(c).get("table", 0) for n_, c in b.fixture_counts if n_ == "Dining Hall"), 0)
        want = max(2, math.ceil(hall_tables * 4 / 50))
        for k in range(min(want, max(1, int((z_ - a_ + 150) // 700)))):
            u = a_ + k * 700
            add("basin", "", *_on_wall(r, wall, u, u + 550, 550), 850)
    elif occ == "sales floor" and b.building_type == "mall":  # mall units are shells: the tenant fits them out
        pass
    elif occ == "sales floor":  # gondolas 600 deep on a 2100 grid (1500 aisles), cross aisles front and back
        street = any(o.room == room.name and o.exterior and o.kind == "door" and o.side == "S" for o in b.openings)
        front = 3000.0 if street else 1500.0  # a shop on the street: the entry zone and the cash counter
        if street:  # the cash and wrap counter beside the entrance, facing the floor
            ex = next(o.rect for o in b.openings if o.room == room.name and o.exterior and o.side == "S")
            x_ = ex.x1 + 600 if r.x1 - ex.x1 >= 3000 else ex.x0 - 2400
            add("counter", "CASH / WRAP", x_, r.y0 + 900, x_ + 1800, r.y0 + 1600, 1050)
            for x_ in (r.x0, r.x1 - 450):  # wall shelving down the side walls, behind the entry zone
                add("shelf", "SHELVES", x_, r.y0 + front, x_ + 450, r.y1 - 1500, 2100)
        pitch = 2100.0
        span = r.w - (2 * 450 + 1500 if street else 300)
        ncol = int(span // pitch)
        x0 = r.x0 + (r.w - ncol * pitch) / 2
        if r.h >= front + 2700:
            for i in range(ncol):
                cx = x0 + i * pitch + pitch / 2
                add("rack", "RACK", cx - 300, r.y0 + front, cx + 300, r.y1 - 1500, 1800)
    elif occ == "foyer" and b.building_type == "mall" and dict(dict(b.fixture_counts).get(room.name, ())).get("escalator"):
        # an up and a down escalator along the lobby's side wall (30 degrees: a 4.5 m storey runs about 7.8 m plus
        # landings), the middle of the lobby left clear from the street door to the concourse
        y0_, y1_ = r.y0 + 2200, r.y1 - 900  # (clear of the street door's swing)
        add("escalator", "UP", r.x0 + 300, y0_, r.x0 + 1300, y1_, 1100)  # (short labels: the treads are 1000 wide)
        add("escalator", "DN", r.x0 + 1400, y0_, r.x0 + 2400, y1_, 1100)
    elif occ == "foyer" and b.building_type == "hotel" and room.name == "Lobby":
        # the reception desk faces the entrance from the east end, 1200 of staff space behind it (back office door there)
        add("counter", "RECEPTION", r.x1 - 1800, r.cy - 1800, r.x1 - 1200, r.cy + 1200, 1050)
        entry = [o.rect.cx for o in b.openings if o.room == room.name and o.kind == "door" and o.exterior] or [r.cx]
        zones = [(r.x0 + 600, min(entry) - 1500), (max(entry) + 1200, r.x1 - 2800)]  # lounge either side of the entrance
        from archcad.structure import frame
        posts = [c for _, c in frame(b).columns if r.contains(c)]
        clash = lambda x_, cy: any(c.x1 > x_ - 200 and c.x0 < x_ + 2300 and c.y1 > cy - 1500 and c.y0 < cy + 1600  # noqa: E731
                                   for c in posts) or cy - 1500 < r.y0 + 300 or cy + 1600 > r.y1 - 300
        for a_, z_ in zones:
            x = a_
            while x + 2100 <= z_:  # a sofa, a coffee table and two armchairs facing it, clear of the columns
                cy = next((r.cy + d for d in (0, 1200, -1200, 2000, -2000) if not clash(x, r.cy + d)), None)
                if cy is None:
                    x += 300
                    continue
                add("sofa", "SOFA", x, cy + 500, x + 2100, cy + 1400, 750)
                add("table", "", x + 450, cy - 300, x + 1650, cy + 300)
                add("chair", "", x + 150, cy - 1300, x + 850, cy - 600, 750)
                add("chair", "", x + 1250, cy - 1300, x + 1950, cy - 600, 750)
                x += 3200
    elif occ == "foyer" and b.building_type in ("restaurant", "shop"):
        add("counter", "CASH", r.x1 - 1600, r.y1 - 1300, r.x1 - 200, r.y1 - 700, 1050)
    elif occ == "plant":
        add("ahu", "AHU", r.x0 + 300, r.cy - 600, r.x1 - 300, r.cy + 600, 1800)
    elif occ == "dishwash":  # the pot-wash sink and the dishwasher on the two longest runs clear of doors
        runs = _wall_runs(b, room, 100)
        order = sorted(runs, key=lambda k: runs[k][1] - runs[k][0], reverse=True)
        a_, z_ = runs[order[0]]
        if z_ - a_ >= 1200:
            add("sink", "POT WASH", *_on_wall(r, order[0], a_, min(z_, a_ + 3000), 700), 900)
        a_, z_ = runs[order[1]]
        if z_ - a_ >= 1200:
            add("counter", "DISHWASHER", *_on_wall(r, order[1], a_, a_ + 1200, 700), 900)
    elif occ == "dress" and min(r.w, r.h) >= 1500:  # dressing lobby or hotel entry: a wardrobe along its long wall
        # a tall wardrobe never stands in front of a window: the long wall without one, else the other long wall
        def glazed(side: str) -> bool:
            return any(o.kind == "window" and o.room == room.name and o.side == side for o in b.openings)
        sides = ("N", "S") if r.w >= r.h else ("E", "W")
        side = next((sd for sd in sides if not glazed(sd)), sides[0])
        box = {"N": (r.x0 + 150, r.y1 - 600, r.x1 - 150, r.y1), "S": (r.x0 + 150, r.y0, r.x1 - 150, r.y0 + 600),
               "E": (r.x1 - 600, r.y0 + 150, r.x1, r.y1 - 150), "W": (r.x0, r.y0 + 150, r.x0 + 600, r.y1 - 150)}[side]
        if not glazed(side):
            add("wardrobe", "WARDROBE", *box, 2100)
    if occ != "dining hall":  # (the hall leaves out whole tables instead)
        keep = [f for f in out if f.kind == "cubicle"]  # cubicle partitions stand around their WCs, not in the way
        out = keep + _clear_of_doors(room, [f for f in out if f.kind != "cubicle"], _door_zones(b, room))
    return out


def _wall_runs(b: Building, room: Room, margin: float, spans: dict[str, tuple[float, float]] | None = None) -> dict[str, tuple[float, float]]:
    """For each wall (N, S, E, W) the longest stretch clear of the room's doors and their swings (1000 each side of a
    leaf), within `spans` or the wall less `margin` at each corner. N/S runs are x ranges, E/W runs y ranges."""
    r = room.rect
    spans = spans or {"N": (r.x0 + margin, r.x1 - margin), "S": (r.x0 + margin, r.x1 - margin),
                      "W": (r.y0 + margin, r.y1 - margin), "E": (r.y0 + margin, r.y1 - margin)}
    out: dict[str, tuple[float, float]] = {}
    for side, (lo, hi) in spans.items():
        cuts = []
        for o in b.openings:
            q = o.rect
            if o.kind not in ("door", "opening"):
                continue
            if side in "NS" and r.x0 - 1 <= q.cx <= r.x1 + 1 and abs(q.cy - (r.y1 if side == "N" else r.y0)) < 400:
                cuts.append((q.x0 - 1000, q.x1 + 1000))
            if side in "EW" and r.y0 - 1 <= q.cy <= r.y1 + 1 and abs(q.cx - (r.x1 if side == "E" else r.x0)) < 400:
                cuts.append((q.y0 - 1000, q.y1 + 1000))
            # a door in a neighbouring wall swings across this wall's end
            if side in "NS" and r.y0 - 1 <= q.cy <= r.y1 + 1 and min(abs(q.cx - r.x0), abs(q.cx - r.x1)) < 400:
                if abs(q.cy - (r.y1 if side == "N" else r.y0)) < 1200 + q.h:
                    cuts.append((r.x0 - 1, r.x0 + 1100) if abs(q.cx - r.x0) < 400 else (r.x1 - 1100, r.x1 + 1))
            if side in "EW" and r.x0 - 1 <= q.cx <= r.x1 + 1 and min(abs(q.cy - r.y0), abs(q.cy - r.y1)) < 400:
                if abs(q.cx - (r.x1 if side == "E" else r.x0)) < 1200 + q.w:
                    cuts.append((r.y0 - 1, r.y0 + 1100) if abs(q.cy - r.y0) < 400 else (r.y1 - 1100, r.y1 + 1))
        best, a_ = (lo, lo), lo
        for c0, c1 in sorted(cuts) + [(hi, hi)]:
            if min(c0, hi) - a_ > best[1] - best[0]:
                best = (a_, min(c0, hi))
            a_ = max(a_, c1)
        out[side] = best
    return out


def _on_wall(r: Rect, side: str, a: float, z: float, depth: float) -> tuple[float, float, float, float]:
    """A counter `depth` deep against wall `side`, spanning a..z along it (x for N/S, y for E/W)."""
    return {"N": (a, r.y1 - depth, z, r.y1), "S": (a, r.y0, z, r.y0 + depth),
            "W": (r.x0, a, r.x0 + depth, z), "E": (r.x1 - depth, a, r.x1, z)}[side]


def _overlap(a: Rect, c: Rect, tol: float = 20.0) -> bool:
    return a.x1 > c.x0 + tol and a.x0 < c.x1 - tol and a.y1 > c.y0 + tol and a.y0 < c.y1 - tol


def _door_zones(b: Building, room: Room) -> list[Rect]:
    """The clear floor inside each door and opening of the room: the leaf's swing (its width) plus 100, or 700 in front
    of a frameless opening; nothing stands there."""
    r = room.rect
    zones = []
    for o in b.openings:
        if o.kind not in ("door", "opening"):
            continue
        q = o.rect
        if r.x0 - 1 <= q.cx <= r.x1 + 1 and min(abs(q.cy - r.y0), abs(q.cy - r.y1)) < 400:
            reach = (min(q.w, 1900) if o.kind == "door" else 600) + 100
            zones.append(Rect(q.x0 - 100, r.y0, q.x1 + 100, r.y0 + reach) if abs(q.cy - r.y0) < 400
                         else Rect(q.x0 - 100, r.y1 - reach, q.x1 + 100, r.y1))
        elif r.y0 - 1 <= q.cy <= r.y1 + 1 and min(abs(q.cx - r.x0), abs(q.cx - r.x1)) < 400:
            reach = (min(q.h, 1900) if o.kind == "door" else 600) + 100
            zones.append(Rect(r.x0, q.y0 - 100, r.x0 + reach, q.y1 + 100) if abs(q.cx - r.x0) < 400
                         else Rect(r.x1 - reach, q.y0 - 100, r.x1, q.y1 + 100))
    return zones


def _clear_of_doors(room: Room, items: list[Any], zones: list[Rect]) -> list[Any]:
    """Furniture in a door's swing slides along its wall (up to 3 m either way) to the nearest clear place, else is left out."""
    from dataclasses import replace
    r = room.rect
    kept: list[Any] = []
    for f in items:
        q = f.rect
        if f.label == "PASS" or not any(_overlap(q, z) for z in zones):  # (the pass stands at its hatch on purpose)
            kept.append(f)
            continue
        along_x = q.w >= q.h
        for step in (s_ * k for k in range(1, 11) for s_ in (300, -300)):
            dx, dy = (step, 0.0) if along_x else (0.0, step)
            c = Rect(q.x0 + dx, q.y0 + dy, q.x1 + dx, q.y1 + dy)
            if r.contains(c) and not any(_overlap(c, z) for z in zones) and not any(_overlap(c, k.rect) for k in kept):
                kept.append(replace(f, rect=c))
                break
    return kept


# ---------------------------------------------------------------- checks

def check_commercial(b: Building, programme: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Planning checks against programmes.* in standards.json, by building type."""
    pr = standards()["programmes"]
    kind = b.building_type
    out: list[dict[str, Any]] = []
    rooms = {r.name: r for r in b.rooms}
    if kind == "office":
        o = pr["office"]
        from archcad.interiors import fixtures
        seats = sum(1 for f in fixtures(b) if f.kind == "workstation") + sum(1 for r in b.rooms if r.occupancy == "cabin")
        area = sum(r.area_m2 for r in b.rooms)
        per = area / seats if seats else 0
        lo, hi = o["overall_m2_per_person"]
        out.append(_finding("office: overall area per person", "floor", round(per, 1), f"{lo}-{hi} m2", lo * 0.8 <= per <= hi * 1.5, "low-medium"))
        for r in b.rooms:
            if r.occupancy == "meeting":
                chairs = sum(1 for f in fixtures(b) if f.room == r.name and f.kind == "chair")
                m = r.area_m2 / chairs if chairs else 0
                a, z = o["meeting_m2_per_seat"]
                out.append(_finding("office: meeting room area per seat", r.name, round(m, 1), f"{a}-{z} m2", a * 0.8 <= m <= z * 1.6, "low-medium"))
        if (programme or {}).get("people"):
            p = programme["people"]
            ratio = value("toilet.office_counts")
            need = math.ceil(math.ceil(p / 2) / ratio["wc_men"]) + math.ceil((p // 2) / ratio["wc_women"])
            have = sum(1 for f in fixtures(b) if f.kind == "wc")
            out.append(_finding("office: WCs for the occupancy (NBC Part 9 Table 1)", "toilets", have, need, have >= need, "low"))
        # loud to quiet from the entrance (docs/knowledge/PLAN_TYPE_STUDY.md, offices): visitors' rooms at the door,
        # cabins deepest, and the pantry never against a cabin wall
        front = [r for r in b.rooms if r.occupancy in ("reception", "meeting")]
        cabins = [r for r in b.rooms if r.occupancy == "cabin" and r.name.startswith("Cabin")]
        if front and cabins:
            ok = max(r.rect.y0 for r in front) < min(r.rect.y0 for r in cabins)
            out.append(_finding("office: visitors' rooms at the entrance, cabins deepest (loud to quiet)", "floor", "yes" if ok else "no", "yes", ok, "medium"))
        loud = [r.name for r in b.rooms if r.occupancy == "pantry" and any(_touch(r.rect, c.rect, b.partition) for c in cabins)]
        out.append(_finding("office: pantry not against a cabin wall (noise)", "Pantry", ", ".join(loud) or "apart", "apart", not loud, "medium"))
    elif kind == "restaurant":
        r_ = pr["restaurant"]
        from archcad.interiors import fixtures
        seats = sum(1 for f in fixtures(b) if f.kind == "chair" and rooms[f.room].occupancy == "dining hall")
        # the counter-service zone of a cafe (its counters and the 2100 queue before them) is not dining area
        service = sum(f.rect.w * 2100 / 1e6 for f in fixtures(b) if f.label in ("ORDER / PICK-UP", "CASH", "DISPLAY")
                      and rooms[f.room].occupancy == "dining hall")
        dining = sum(r.area_m2 for r in b.rooms if r.occupancy == "dining hall") - service
        boh = sum(r.area_m2 for r in b.rooms if r.occupancy in ("commercial kitchen", "dishwash", "store", "cold room", "staff room"))
        per_sqft = dining * 10.7639 / seats if seats else 0
        lo, hi = r_["area_per_seat_sqft"]["banquet"][0], r_["area_per_seat_sqft"]["fine_dining"][1]
        out.append(_finding("restaurant: dining area per seat", "Dining Hall", round(per_sqft, 1), f"{lo}-{hi} sq ft", lo <= per_sqft <= hi * 1.2, "low-medium"))
        share = boh / (dining + boh) if dining + boh else 0
        out.append(_finding("restaurant: kitchen and storage share of the floor", "back of house", round(share, 2), "0.30-0.50", 0.3 <= share <= 0.5, "low-medium"))
        kitchen = [r for r in b.rooms if r.occupancy == "commercial kitchen"]
        ok = all(any(_touch(k.rect, d.rect, b.partition) for d in b.rooms if d.occupancy == "dining hall") for k in kitchen)
        out.append(_finding("restaurant: kitchen backs onto the dining hall (service pass)", "Kitchen", "yes" if ok else "no", "yes", ok, "medium"))
        guests = [r for r in b.rooms if r.occupancy == "toilet block" and not r.name.startswith("Staff")]
        ok = all(not any(_touch(t.rect, k.rect, b.partition) for k in kitchen) for t in guests)
        out.append(_finding("restaurant: guest toilets apart from the kitchen", "toilets", "apart" if ok else "adjoining", "apart", ok, "medium"))
        # the four streams never cross (PLAN_TYPE_STUDY.md, hospitality): dirty plates return to a dishwash on the
        # dining side, clear of the cooking line; goods and staff have their own door; stores are not off the hall
        halls = [r for r in b.rooms if r.occupancy == "dining hall"]
        ok = all(any(_touch(w.rect, d.rect, b.partition) for d in halls) for w in b.rooms if w.occupancy == "dishwash")
        out.append(_finding("restaurant: dishwash on the dining side (dirty return clear of the cooking line)", "Dishwash", "yes" if ok else "no", "yes", ok, "medium"))
        back = {r.name for r in b.rooms if r.occupancy in ("commercial kitchen", "dishwash", "store", "cold room", "staff room")}
        ok = any(o.kind == "door" and o.exterior and o.room in back for o in b.openings)
        out.append(_finding("restaurant: service entrance separate from the guest entrance", "back of house", "yes" if ok else "no", "yes", ok, "medium"))
        off = [s.name for s in b.rooms if s.occupancy in ("store", "cold room") and any(_touch(s.rect, d.rect, b.partition) for d in halls)]
        out.append(_finding("restaurant: stores not off the dining hall", "stores", ", ".join(off) or "apart", "apart", not off, "medium"))
    elif kind == "hotel" and any(r.occupancy == "sleeping" for r in b.rooms):  # guestroom floors
        h = pr["hotel"]
        corridor = next((r for r in b.rooms if r.occupancy == "circulation"), None)
        if corridor:
            w = min(corridor.rect.w, corridor.rect.h)
            out.append(_finding("hotel: guest corridor clear width", corridor.name, w, h["corridor_clear_mm"][0], w >= h["corridor_clear_mm"][0], "medium"))
        guest = [r for r in b.rooms if r.occupancy == "sleeping"]
        def size(r: Room) -> float:
            no = r.name.split()[-1]
            return r.area_m2 + sum(x.area_m2 for x in b.rooms if x.name in (f"Bath {no}", f"Entry {no}"))
        # the class from the programme, else the class whose range holds the floor's typical room
        typical = sorted(size(r) for r in guest)[len(guest) // 2] if guest else 0
        cls = (programme or {}).get("class") or min((c for c, v in h["room_m2"].items() if isinstance(v, list)), key=lambda c: max(h["room_m2"][c][0] - typical, typical - h["room_m2"][c][1], 0))
        lo, hi = h["room_m2"][cls]
        for r in guest:
            total = size(r)
            out.append(_finding("hotel: guestroom size for its class", r.name, round(total, 1), f"{lo}-{hi} m2", lo * 0.95 <= total <= hi * 1.1, "low-medium"))
        net = sum(r.area_m2 for r in b.rooms if r.occupancy in ("sleeping", "bathroom", "dress"))
        gross = b.footprint.w * b.footprint.h / 1e6
        a, z = h["net_to_gross"]
        # a floor of under ten rooms still carries the lift core and two stairs: the benchmark is relaxed there
        ok = net / gross >= a * (0.9 if len(guest) >= 10 else 0.8)
        out.append(_finding("hotel: net-to-gross of the floor", "floor", round(net / gross, 2), f"{a}-{z}", ok, "low-medium"))
        stairs = [r for r in b.rooms if r.occupancy == "stair"]
        out.append(_finding("hotel: two or more escape stairs on the floor", "floor", len(stairs), 2, len(stairs) >= 2, "medium"))
        # service never crosses guest (PLAN_TYPE_STUDY.md, hospitality): the floor's linen station sits at the
        # service lift, so housekeeping works the corridor without using the guest lifts
        service = [r for r in b.rooms if r.name.startswith(("Service Lift", "Staff Lift"))]
        ok = bool(service) and any(_touch(l.rect, s.rect, b.partition) for s in service for l in b.rooms if l.occupancy == "linen")
        out.append(_finding("hotel: linen station at the service lift", "core", "yes" if ok else "no", "yes", ok, "medium"))
    from archcad.interiors import fixtures
    for name, need in b.fixture_counts:  # every WC, basin and urinal the programme counted is drawn (NBC Part 9)
        if not any(r.name == name and r.occupancy == "toilet block" for r in b.rooms):
            continue
        need = dict(need)
        have = sum(1 for f in fixtures(b) if f.room == name and f.kind in need)
        out.append(_finding(f"{b.building_type}: fixtures in {name} (NBC Part 9)", name, have, sum(need.values()),
                            have >= sum(need.values()), "low"))
    return out


def _touch(a: Rect, c: Rect, gap: float) -> bool:
    return ((abs(c.x0 - a.x1 - gap) < 1 or abs(a.x0 - c.x1 - gap) < 1) and min(a.y1, c.y1) - max(a.y0, c.y0) > 300) or \
           ((abs(c.y0 - a.y1 - gap) < 1 or abs(a.y0 - c.y1 - gap) < 1) and min(a.x1, c.x1) - max(a.x0, c.x0) > 300)


# ---------------------------------------------------------------- plain-English entry

def parse(text: str) -> dict[str, Any] | None:
    """A commercial brief (see _parse) with the metro it names, if any, for its bye-laws (city_rules)."""
    from archcad.city_rules import detect
    brief = _parse(text)
    if brief is not None:
        brief["city"] = detect(text)
    return brief


def _parse(text: str) -> dict[str, Any] | None:
    """'office for 40 people with 3 cabins', '80 seat restaurant', 'hotel floor with 24 rooms' -> a commercial brief;
    None when the text is not about one of these building types."""
    import re
    t = text.lower()

    def num(pattern: str, default: int | None) -> int | None:
        m = re.search(pattern, t)
        return int(m.group(1)) if m else default
    name = text.strip()[:60]
    if re.search(r"\boffice\b|\bworkspace\b|\bcoworking\b", t) and "home office" not in t:
        return {"type": "office", "name": name, "people": num(r"(\d+)\s*(?:people|persons|staff|employees|seats|workstations)", 30),
                "cabins": num(r"(\d+)\s*cabins?", None), "meetings": num(r"(\d+)\s*meeting", None)}
    if any(k in t for k in ("restaurant", "cafe", "café", "dining outlet", "bistro")):
        service = next((s_ for k, s_ in (("fine", "fine_dining"), ("fast", "fast_food"), ("qsr", "fast_food"), ("banquet", "banquet"))
                        if k in t), "full_service")
        return {"type": "restaurant", "name": name, "seats": num(r"(\d+)\s*(?:seats?|covers|seater|people)", 60), "service": service}
    if re.search(r"\b(shop|showroom|boutique|supermarket|retail (?:shop|store|outlet))\b", t) and not re.search(r"\bbhk\b|\bhouse\b|\bflat\b|\bvilla\b", t):
        area = num(r"(\d+)\s*(?:sq\.?\s*m\b|sqm|m2|square met)", None)
        if area is None and num(r"(\d+)\s*(?:sq\.?\s*ft|sqft|square f)", None):
            area = round(num(r"(\d+)\s*(?:sq\.?\s*ft|sqft|square f)", None) / 10.7639)
        return {"type": "shop", "name": name, "area": area or 100, "staff": num(r"(\d+)\s*(?:staff|employees|people)", None)}
    m = re.search(r"\bg\s*\+\s*(\d+)", t)
    floors = int(m.group(1)) + 1 if m else num(r"(\d+)\s*(?:-\s*)?(?:floors?|storeys?|stories|storey)\b", 1)
    if re.search(r"\bflats? (?:per|on each|on a|a) floor\b|\bapartment (?:floor|block|building|tower)\b|\b2 flats\b", t):
        n_ = num(r"(\d+)\s*flats?", 2) or 2
        bhk_ = num(r"(\d)\s*-?\s*bhk", 2) or 2
        stilt = bool(re.search(r"\bstilts?\b", t))
        m_ = re.search(r"\bstilts?\s*(?:\+|plus)\s*(\d+)", t)
        if m_:  # "stilt + 4": the stilt and four floors of flats
            floors = int(m_.group(1)) + 1
        elif stilt and floors < 2:
            floors = 2
        flats_ = 6 if n_ >= 6 else 4 if n_ >= 4 else 2
        notes = ([f"{bhk_} BHK asked: the plans hold 1 to 3 BHK, so {min(3, max(1, bhk_))} BHK is drawn"] if not 1 <= bhk_ <= 3 else []) + \
                ([f"{n_} flats a floor asked: floors carry 2, 4 or 6 flats, so {flats_} are drawn"] if n_ != flats_ else [])
        return {"type": "apartment", "name": name, "flats": flats_, "floors": floors, "bhk": min(3, max(1, bhk_)),
                "stilt": stilt, "notes": notes}
    if re.search(r"\b(mall|shopping (?:centre|center|complex|arcade))\b", t):
        shops = num(r"(\d+)\s*(?:shops|units|stores)", 12)
        if floors > 1 and "per floor" not in t:
            shops = max(2, math.ceil(shops / floors))
        return {"type": "mall", "name": name, "shops": shops, "floors": floors}
    if "hotel" in t and re.search(r"\b(lobby|banquet|ground floor)\b", t):
        return {"type": "hotel_lobby", "name": name, "seats": num(r"(\d+)\s*(?:seats?|guests|covers|pax|people)", 150)}
    if "hotel" in t and floors > 1:
        rooms = num(r"(\d+)\s*(?:rooms|keys)", 20)
        asked = rooms
        if "per floor" not in t:
            rooms = max(8, math.ceil(rooms / (floors - 1)))
        notes = ([f"{asked} rooms asked: {rooms} a floor on {floors - 1} guest floors gives {rooms * (floors - 1)}"]
                 if "per floor" not in t and rooms * (floors - 1) != asked else [])
        return {"type": "hotel_building", "name": name, "rooms": rooms, "floors": floors, "notes": notes,
                "class": next((c for c in ("economy", "midscale", "upscale") if c in t), "midscale")}
    if "hotel" in t:
        return {"type": "hotel", "name": name, "rooms": num(r"(\d+)\s*(?:rooms|keys)", 20),
                "class": next((c for c in ("economy", "midscale", "upscale") if c in t), "midscale")}
    return None


# ---------------------------------------------------------------- apartment floor: two flats round a stair and lift

# one 2BHK flat, the core on its west side (x = 0), the street front at y = 0 (owner's reference plans, batch 17:
# the flat door opens off the lift lobby into a foyer; living and dining across the front; the toilets beside the
# core on one short passage; kitchen and utility on the outer wall; the bedrooms at the back)
FLAT_2BHK = [("Living", "living", 0, 0, 4500, 4200), ("Dining", "dining", 4500, 0, 8400, 4200),
             ("Foyer", "foyer", 0, 4200, 1800, 6000), ("Common Bath", "bathroom", 0, 6000, 1800, 8400),
             ("Passage", "circulation", 1800, 4200, 4000, 8400), ("Store", "store", 4000, 4200, 5700, 5700),
             ("Master Bath", "bathroom", 4000, 5700, 5700, 8400), ("Kitchen", "kitchen", 5700, 4200, 8400, 7200),
             ("Utility", "utility", 5700, 7200, 8400, 8400), ("Bedroom 2", "sleeping", 0, 8400, 2900, 12000),
             ("Master Bedroom", "sleeping", 2900, 8400, 8400, 12000)]
# (room, side, offset from the wall's start, width, kind): every door and archway of the flat
FLAT_2BHK_DOORS = [("Foyer", "W", 400, 1000, "door"), ("Foyer", "S", 150, 1500, "opening"),
                   ("Passage", "S", 300, 1500, "opening"), ("Living", "E", 600, 3000, "opening"),
                   ("Kitchen", "S", 300, 1200, "opening"), ("Utility", "S", 300, 750, "door"),
                   ("Common Bath", "E", 300, 750, "door"), ("Store", "W", 200, 750, "door"),
                   ("Master Bath", "N", 300, 750, "door"), ("Bedroom 2", "S", 1900, 900, "door"),
                   ("Master Bedroom", "S", 200, 800, "door")]
# the 2BHK of a tower floor (core at x = 0, street at y = 0, court at the back): living, dining and kitchen across the
# front; one passage from the foyer; behind it, along the court (the duct for every wet room), bedroom 2, the common
# bath beside it, then the master suite deepest in the flat at the outer corner (its dress and bath beside it)
FLAT_TOWER = [("Living", "living", 0, 0, 4200, 4200), ("Dining", "dining", 4200, 0, 7800, 4200),
              ("Kitchen", "kitchen", 7800, 0, 11400, 4200), ("Foyer", "foyer", 0, 4200, 1800, 6000),
              ("Passage", "circulation", 1800, 4200, 9300, 5500), ("Utility", "utility", 9300, 4200, 11400, 5500),
              ("Store", "store", 0, 6000, 1800, 9600), ("Bedroom 2", "sleeping", 1800, 5500, 4800, 9600),
              ("Wash Area", "circulation", 4800, 5500, 6300, 7200), ("Common Bath", "bathroom", 4800, 7200, 6300, 9600),
              ("Dress", "dress", 6300, 5500, 7800, 7200), ("Master Bath", "bathroom", 6300, 7200, 7800, 9600),
              ("Master Bedroom", "sleeping", 7800, 5500, 11400, 9600)]
# the flat door enters facing the foyer's solid wall and the archway to the passage stays out of its line of sight,
# so no bedroom door is seen from the entrance; the kitchen is closed off (a door to the dining) for Indian cooking;
# the utility is an open alcove off the kitchen; a bath door opens out, clear of the WC in a 1.5 m wide bath
FLAT_TOWER_DOORS = [("Foyer", "W", 650, 1000, "door"), ("Foyer", "S", 150, 1500, "opening"), ("Foyer", "E", 50, 850, "opening"),
                    ("Passage", "S", 300, 1500, "opening"),  # none from the dining: the common bath stays out of its view
                    ("Living", "E", 600, 3000, "opening"), ("Dining", "E", 3000, 900, "door"), ("Utility", "S", 300, 1200, "opening"),
                    ("Bedroom 2", "S", 1900, 900, "door"), ("Wash Area", "S", 150, 1100, "opening"), ("Common Bath", "S", 300, 750, "door"),
                    ("Master Bedroom", "S", 100, 900, "door"), ("Dress", "E", 750, 800, "door"),
                    ("Master Bath", "S", 600, 750, "door"),  # off the far end of the walk-in, not the bedroom
                    ("Store", "S", 900, 750, "door")]
TOWER_FLAT_W, TOWER_FLAT_D = 11400.0, 9600.0
# the 1BHK on the same frame: living with a dining corner and the kitchen across the front; the bath on the court
# behind a wash area; the bedroom at the outer corner
FLAT_TOWER_1 = [("Living", "living", 0, 0, 3600, 4200), ("Kitchen", "kitchen", 3600, 0, 6600, 4200),
                ("Foyer", "foyer", 0, 4200, 1800, 6000), ("Passage", "circulation", 1800, 4200, 5100, 5500),
                ("Utility", "utility", 5100, 4200, 6600, 5500), ("Store", "store", 0, 6000, 1800, 9600),
                ("Wash Area", "circulation", 1800, 5500, 3300, 7200), ("Bath", "bathroom", 1800, 7200, 3300, 9600),
                ("Bedroom", "sleeping", 3300, 5500, 6600, 9600)]
# the bath serves the bedroom (a door from it into the wash area) and guests (the wash area opens off the passage)
FLAT_TOWER_1_DOORS = [("Foyer", "W", 650, 1000, "door"), ("Foyer", "S", 150, 1500, "opening"), ("Foyer", "E", 50, 850, "opening"),
                      ("Passage", "S", 2000, 1000, "opening"),
                      ("Utility", "S", 200, 1100, "opening"), ("Wash Area", "S", 150, 1100, "opening"),
                      ("Bath", "S", 300, 750, "door"), ("Bedroom", "S", 600, 900, "door"), ("Bedroom", "W", 400, 800, "door"),
                      ("Store", "S", 900, 750, "door")]
# the 3BHK: bedroom 3 on the street at the outer corner; bedroom 2, a wash area shared by the common bath and bath 3,
# the walk-in and the master suite along the court; the utility at the passage's end on the outer wall
FLAT_TOWER_3 = [("Living", "living", 0, 0, 3700, 4200), ("Dining", "dining", 3700, 0, 7000, 4200),
                ("Kitchen", "kitchen", 7000, 0, 10200, 4200), ("Bedroom 3", "sleeping", 10200, 0, 13800, 4200),
                ("Foyer", "foyer", 0, 4200, 1800, 6000), ("Passage", "circulation", 1800, 4200, 12300, 5500),
                ("Utility", "utility", 12300, 4200, 13800, 5500), ("Store", "store", 0, 6000, 1800, 9600),
                ("Bedroom 2", "sleeping", 1800, 5500, 5100, 9600), ("Wash Area", "circulation", 5100, 5500, 8100, 7200),
                ("Bath 2", "bathroom", 5100, 7200, 6600, 9600), ("Common Bath", "bathroom", 6600, 7200, 8100, 9600),
                ("Dress", "dress", 8100, 5500, 9600, 7200), ("Master Bath", "bathroom", 8100, 7200, 9600, 9600),
                ("Master Bedroom", "sleeping", 9600, 5500, 13800, 9600)]
# bedroom 2's own bath opens from it; the common bath (bedroom 3 and guests) off the wash area
FLAT_TOWER_3_DOORS = [("Foyer", "W", 650, 1000, "door"), ("Foyer", "S", 150, 1500, "opening"), ("Foyer", "E", 50, 850, "opening"),
                      ("Passage", "S", 300, 1500, "opening"), ("Passage", "S", 2700, 1500, "opening"),
                      ("Living", "E", 600, 3000, "opening"), ("Dining", "E", 3000, 900, "door"), ("Utility", "W", 100, 1100, "opening"),
                      ("Bedroom 2", "S", 1900, 900, "door"), ("Bath 2", "W", 300, 750, "door"), ("Wash Area", "S", 1600, 1100, "opening"),
                      ("Common Bath", "S", 300, 750, "door"),
                      ("Master Bedroom", "S", 100, 900, "door"), ("Dress", "E", 750, 800, "door"),
                      ("Master Bath", "S", 600, 750, "door"), ("Bedroom 3", "N", 700, 900, "door"), ("Store", "S", 900, 750, "door")]
TOWER_LAYOUTS = {1: (FLAT_TOWER_1, FLAT_TOWER_1_DOORS, 6600.0), 2: (FLAT_TOWER, FLAT_TOWER_DOORS, TOWER_FLAT_W),
                 3: (FLAT_TOWER_3, FLAT_TOWER_3_DOORS, 13800.0)}
FLAT_W, FLAT_D, CORE_W = 8400.0, 12000.0, 3600.0


def _bays(x0: float, x1: float, cols: list[float], bw: float = 2500.0) -> list[tuple[float, float]]:
    """Car bays `bw` wide across [x0, x1], fitted between the columns (300 wide) standing in the bay row."""
    edges = [x0] + sorted(c for c in cols if x0 + 300 < c < x1 - 300) + [x1]
    out = []
    for k, (a, c) in enumerate(zip(edges, edges[1:])):
        a_, c_ = a + (150 if k else 0), c - (150 if k < len(edges) - 2 else 0)
        n = int((c_ - a_) // bw)
        m = a_ + (c_ - a_ - n * bw) / 2
        out += [(m + i * bw, m + (i + 1) * bw) for i in range(n)]
    return out


def _stilt_cols(b: Any, r: Rect, front: str, bl: float = 5000.0) -> list[float]:
    """x of the columns (of the floor above) standing in a parking room's front bay row (bays `bl` long)."""
    y0, y1 = (r.y0 - 400, r.y0 + bl + 200) if front == "S" else (r.y1 - bl - 200, r.y1 + 400)
    return [x for x, y in b.columns_above if r.x0 - 400 <= x <= r.x1 + 400 and y0 <= y <= y1]


def _tower_floor(rows: int, name: str, bhk: int = 2, ground: str | None = None,
                 floors: int = 1, flight: float = 0.0) -> tuple[dict[str, Any], dict[str, Any]]:
    """Four or six flats on one shared lift lobby. The flats stand in pairs either side of a central core, the pairs
    back to back across open-to-sky courts. The core: the two fire-escape stairs side by side on the street side
    (they reach the outer wall and discharge to the outside at ground level), then one lift lobby running the core's
    length that every flat door opens off, a bank of four lifts standing as an island in the middle of it (two
    facing each side aisle), and the electrical room and services duct at the far end. One pair (two flats of one or
    three bedrooms): one stair and two lifts behind the lobby. `ground`: "entrance" adds the main entrance to the
    lobby; "stilt" turns every flat into open stilt parking around the core. `flight`: the least stair flight
    width the city asks of a high-rise (city_rules.stair_flight_mm); the stairs and the core widen to it."""
    plan_, plan_doors, FW = TOWER_LAYOUTS[bhk]
    sw = max(2400.0, math.ceil((2 * flight + 150 + 200) / 50) * 50)  # a dog-leg: two flights, a 150 gap, its walls
    st = max(4400.0, 1750 + (sw - 150))  # 7 goings of 250, and a landing as deep as the flight at each end
    # courts about H / 5 wide for light and air up the block (3.6 m at the least)
    court, cw = max(3600.0, math.ceil(floors * 3000.0 / 5 / 300) * 300), 8000.0 + 2 * (sw - 2400)
    tall = floors * 3000.0 > 15000  # above 15 m a single pair needs a second stair (and keeps two lifts)
    sw1 = 2800.0  # shortcut: the single pair's stairs keep 2.8 m (their 3.6 m depth takes no wider flight); re-plan for high-rise cities
    if rows == 1 and tall:
        cw = 9600.0 + 2 * (sw1 - 2800)
    elif rows == 1:  # one stair between two 2.2 m lifts. Its depth is fixed by the flats (the foyer line to the back),
        # so its two flights share that depth; along the core the stair takes the run and a landing as deep as a flight
        # at each end (a landing never narrower than the flight), and at least the flights the city asks for
        from archcad.stairs import design as _stair_design
        st_d = TOWER_FLAT_D - 6000.0
        fw_draw = (st_d - 150) / 2
        d_ = _stair_design(3000.0)
        run_ = (max(d_.flights) - 1) * d_.tread
        cw = 4400.0 + max(3600.0, 2 * flight + 150 + 200, math.ceil((run_ + 2 * fw_draw + 100) / 100) * 100)  # (+ partition)
    total_d = rows * TOWER_FLAT_D + (rows - 1) * court
    tiles: dict[str, tuple[Rect, str]] = {}
    names = {}
    tags = [("A", "B"), ("C", "D"), ("E", "F")][:rows]
    foyers = []
    y_foyer = {}
    for row, (left, right) in enumerate(tags):
        base = row * (TOWER_FLAT_D + court)
        y_of = ((lambda a, b, base=base: (base + TOWER_FLAT_D - b, base + TOWER_FLAT_D - a)) if row == 1
                else (lambda a, b, base=base: (base + a, base + b)))
        for tag, x0, mirror in ((left, 0.0, True), (right, FW + cw, False)):
            for n, occ, a, b, c, d in plan_:
                y0, y1 = y_of(b, d)
                tiles[f"{n} {tag}"] = (Rect(x0 + FW - c, y0, x0 + FW - a, y1) if mirror else Rect(x0 + a, y0, x0 + c, y1), occ)
                names[(n, tag)] = f"{n} {tag}"
        foyers.append(y_of(4200, 6000))
        for tag in (left, right):
            y_foyer[(row, tag)] = y_of(4200, 6000)[0]
        if row:  # the court between this pair and the one before it
            y0 = base - court
            for k, x0 in enumerate((0.0, FW + cw)):
                tiles[f"Court {'West' if k == 0 else 'East'}{'' if row == 1 else ' 2'}"] = (Rect(x0, y0, x0 + FW, y0 + court), "court")
    cx = FW
    # the lift lobby: an arm across the core at each pair's flat doors, a 3 m spine joining the arms; the lifts and
    # the service rooms fill the core either side of the spine, so no part of the core is left as idle floor
    arms = []
    for k, (fy0, _) in enumerate(sorted(foyers)):  # each arm runs along the foyer walls that carry the flat doors;
        arms.append((0.0 if k == 0 else fy0, fy0 + 1800))  # the first reaches the street wall: the entrance lobby
    if rows == 1 and ground == "typical" and arms[0][1] - 1800 >= 3000:
        # an upper floor needs no entrance hall: the lobby is the 1.8 m strip at the flat doors, and the street side
        # of the core becomes a common balcony off it (light and air for the lobby, open to the sky)
        fy0 = arms[0][1] - 1800
        arms[0] = (fy0, arms[0][1])
        tiles["Common Balcony"] = (Rect(cx, 0.0, cx + cw, fy0), "terrace")
    s0, s1 = cx + sw, cx + sw + 3200  # a 3.2 m spine: lift cars either side and a stretcher can turn
    ducts = iter(range(1, 20))
    side_rooms = []  # (name, side its access door is on)

    def fill(x0, x1, y0, y1, door_side):  # only service ducts beside the lifts and stairs (meters stay downstairs)
        if y1 - y0 >= 1200 or (door_side == "S" and y1 - y0 >= 1000):
            n = f"Duct {next(ducts)}"
            tiles[n] = (Rect(x0, y0, x1, y1), "store")
            side_rooms.append((n, door_side))
        elif y1 - y0 >= 1000:  # a narrow closed shaft (access panels from the lobby), not a room
            tiles[f"Duct {next(ducts)}"] = (Rect(x0, y0, x1, y1), "store")
    for k, (a, b) in enumerate(arms):
        tiles[f"Lift Lobby {k + 1}"] = (Rect(cx, a, cx + cw, b), "circulation")
        if k + 1 < len(arms):
            g0, g1 = b, arms[k + 1][0]
            tiles["Lift Lobby" if k == 0 else f"Lift Lobby Spine {k + 1}"] = (Rect(s0, g0, s1, g1), "circulation")
            if k == 0:  # one fire stair each side of the spine, each beside the pair of flats it serves; the lifts between
                tiles["Fire Stair 1"] = (Rect(cx, g0, s0, g0 + st), "stair")
                tiles["Fire Stair 2"] = (Rect(s1, g1 - st, cx + cw, g1), "stair")
                for n, x0, x1, y0, y1 in (("Lift 1", cx, s0, g0 + st, g0 + st + 2250), ("Lift 3", cx, s0, g0 + st + 2250, g0 + st + 4500),
                                          ("Lift 2", s1, cx + cw, g1 - st - 4500, g1 - st - 2250), ("Lift 4", s1, cx + cw, g1 - st - 2250, g1 - st)):
                    tiles[n] = (Rect(x0, y0, x1, y1), "lift")
                fill(cx, s0, g0 + st + 4500, g1, "E")
                fill(s1, cx + cw, g0, g1 - st - 4500, "W")
            else:  # a third pair: its own fire stair beside its flat doors
                tiles[f"Fire Stair {k + 2}"] = (Rect(cx, g1 - st, s0, g1), "stair")
                fill(cx, s0, g0, g1 - st, "E")
                fill(s1, cx + cw, g0, g1, "W")
    if rows == 1:  # one pair: the stair and two lifts behind the lobby, opening off it
        a_end = arms[0][1]
        if tall:  # above 15 m: a stair each side of the two lifts
            tiles["Fire Stair 1"] = (Rect(cx, a_end, cx + sw1, total_d), "stair")
            tiles["Lift 1"] = (Rect(cx + sw1, a_end, cx + sw1 + 2000, total_d), "lift")
            tiles["Lift 2"] = (Rect(cx + sw1 + 2000, a_end, cx + sw1 + 4000, total_d), "lift")
            tiles["Fire Stair 2"] = (Rect(cx + sw1 + 4000, a_end, cx + cw, total_d), "stair")
        else:
            tiles["Lift 1"] = (Rect(cx, a_end, cx + 2200, total_d), "lift")  # the stair in the middle, nearest both flat doors
            tiles["Fire Stair 1"] = (Rect(cx + 2200, a_end, cx + cw - 2200, total_d), "stair")
            tiles["Lift 2"] = (Rect(cx + cw - 2200, a_end, cx + cw, total_d), "lift")
    end = arms[-1][1]
    if rows == 1:
        pass
    elif total_d - end >= 1500 + 1800:  # the last arm takes the depth; two service ducts of 1.5 m at the far wall
        n_ = f"Lift Lobby {len(arms)}"
        t_, o_ = tiles[n_]
        tiles[n_] = (Rect(t_.x0, t_.y0, t_.x1, total_d - 1500), o_)
        fill(cx, cx + cw / 2, total_d - 1500, total_d, "S")
        fill(cx + cw / 2, cx + cw, total_d - 1500, total_d, "S")
    else:
        n_ = f"Lift Lobby {len(arms)}"
        t_, o_ = tiles[n_]
        tiles[n_] = (Rect(t_.x0, t_.y0, t_.x1, total_d), o_)
    carpet = round(sum((c - a - PART) * (d - b - PART) for *_, a, b, c, d in plan_) / 1e6, 1)  # inside the walls
    if ground == "stilt":  # each flat's footprint becomes open parking under the floors above (two-wheelers mid-block)
        for row, pair in enumerate(tags):
            for tag in pair:
                own = [k_ for k_ in tiles if k_.endswith(f" {tag}") and not k_.startswith("Court")]
                xs = [tiles[k_][0] for k_ in own]
                for k_ in own:
                    del tiles[k_]
                tiles[f"Parking {tag}"] = (Rect(min(q.x0 for q in xs), min(q.y0 for q in xs), max(q.x1 for q in xs), max(q.y1 for q in xs)), "parking")
    programme = {"type": "apartment", "flats": 2 * rows, "bhk": bhk, "flat_carpet_m2": carpet,
                 "lifts": sum(o_ == "lift" for _, o_ in tiles.values()), "stairs": len([k_ for k_ in tiles if k_.startswith("Fire Stair")]),
                 "assumptions": ["one lift lobby shared by every flat, four lifts; two fire-escape stairs, one each side of the lobby; ducts beside them; "
                                 "street side, discharging outside at ground level (confirm the travel distance with the "
                                 "fire officer); pairs of flats back to back across open-to-sky courts"]}
    if ground == "stilt":
        programme["flats"] = 0
        programme["assumptions"] = programme["assumptions"] + [
            "stilt floor: open parking under the flats, the core and lobby enclosed; the parking's free-standing "
            "columns are on their own grid here and must be brought in line with the floors above (or carried on "
            "transfer beams) by the structural engineer"]
    spec, report = _spec(name, "residential", tiles, "Lift Lobby 1" if rows == 1 else "Lift Lobby", programme, storey_height=3000, ceiling=2750, entrance=False,
                         attached={} if ground == "stilt" else {f"Bath {t}": f"Bedroom {t}" for pair in tags for t in pair} if bhk == 1 else
                         {**{f"Master Bath {t}": f"Master Bedroom {t}" for pair in tags for t in pair},
                          **{f"Dress {t}": f"Master Bedroom {t}" for pair in tags for t in pair},
                          **({f"Bath 2 {t}": f"Bedroom 2 {t}" for pair in tags for t in pair} if bhk == 3 else {})})
    size = {r["name"]: r for r in spec["rooms"]}
    spec["openings"] = [o for o in spec["openings"] if o["kind"] == "window" and size[o["room"]]["occupancy"] not in ("court", "parking")]
    above = None
    if ground == "stilt":  # the stilt carries the typical floor's frame: its columns and beams come straight down
        from archcad.building import load_building
        from archcad.structure import frame
        fr = frame(load_building(_tower_floor(rows, name, bhk, "typical", floors, flight)[0]), max(2, floors))
        spec["structure_above"] = above = {"columns": [list(p) for p in fr.points], "beams": [[list(m["a"]), list(m["b"])] for m in fr.beams]}
    flip_x = {"E": "W", "W": "E", "N": "N", "S": "S"}
    flip_y = {"N": "S", "S": "N", "E": "E", "W": "W"}
    doors = []
    for row, (left, right) in enumerate(tags):
        for tag, mirror in ((left, True), (right, False)):
            if ground == "stilt":  # the parking opens to the lobby where the flat door was, and to the outside
                pk = size[f"Parking {tag}"]
                f0 = y_foyer[(row, tag)] + 550 - pk["y_mm"]  # within the lobby arm, clear of its corners
                doors.append((f"Parking {tag}", "W" if not mirror else "E", f0, 1200, "opening"))
                doors.append((f"Parking {tag}", "E" if not mirror else "W", pk["depth_mm"] / 2 - 2500, 5000, "opening"))
                street = "S" if row == 0 else "N" if row == rows - 1 else None  # the open front, straight off the drive
                if street:  # the open front between the columns of the frame above (piers at the columns)
                    r_ = Rect(pk["x_mm"], pk["y_mm"], pk["x_mm"] + pk["width_mm"], pk["y_mm"] + pk["depth_mm"])
                    cxs = sorted(x for x, y in above["columns"] if r_.x0 - 400 <= x <= r_.x1 + 400
                                 and abs(y - (r_.y0 if street == "S" else r_.y1)) < 400)
                    edges = [r_.x0] + [x for x in cxs if r_.x0 + 300 < x < r_.x1 - 300] + [r_.x1]
                    for k_, (a_, c_) in enumerate(zip(edges, edges[1:])):
                        a_, c_ = a_ + (200 if k_ else 100), c_ - (200 if k_ < len(edges) - 2 else 100)
                        if c_ - a_ >= 1500:
                            doors.append((f"Parking {tag}", street, a_ - r_.x0, c_ - a_, "opening"))
                continue
            for n, side, off, w, kind in plan_doors:
                room = names[(n, tag)]
                sd = flip_x[side] if mirror else side
                if row == 1:
                    sd = flip_y[sd]
                length = size[room]["width_mm"] if sd in "NS" else size[room]["depth_mm"]
                flipped = (mirror and sd in "NS") or (row == 1 and sd in "EW")
                doors.append((room, sd, length - off - w if flipped else off, w, kind))
    if rows == 1:
        doors += ([("Fire Stair 1", "S", 1400, 1000, "door"), ("Lift 1", "S", 400, 1000, "opening"),
                   ("Lift 2", "S", 400, 1000, "opening"), ("Fire Stair 2", "S", 100, 1000, "door")]
                  if "Fire Stair 2" in tiles else
                  [("Fire Stair 1", "S", 1300, 1000, "door"), ("Lift 1", "S", 600, 1000, "opening"), ("Lift 2", "S", 600, 1000, "opening")])
    else:
        doors += [("Fire Stair 1", "E", 100, 1100, "door"), ("Fire Stair 2", "W", 3100, 1100, "door")] +              ([("Fire Stair 3", "E", 3100, 1100, "door")] if "Fire Stair 3" in tiles else []) + [
              ("Lift 1", "E", 600, 1000, "opening"), ("Lift 3", "E", 600, 1000, "opening"),
              ("Lift 2", "W", 600, 1000, "opening"), ("Lift 4", "W", 600, 1000, "opening")]
    if ground == "stilt":  # the courts are open at their outer ends at the stilt: the drive into their tandem bays
        for c_ in [k_ for k_ in tiles if k_.startswith("Court")]:
            doors.append((c_, "W" if "West" in c_ else "E", 200, court - 500, "opening"))
    if ground == "stilt":  # each fire stair also opens straight onto the open stilt beside it (discharge to open air)
        for st_ in [k_ for k_ in tiles if k_.startswith("Fire Stair")]:
            q = tiles[st_][0]
            for pk_ in [k_ for k_ in tiles if k_.startswith("Parking")]:
                p_ = tiles[pk_][0]
                side = "W" if abs(p_.x1 - q.x0) < 1 else "E" if abs(p_.x0 - q.x1) < 1 else None
                lo, hi = max(q.y0, p_.y0), min(q.y1, p_.y1)
                if side and hi - lo >= 1600:
                    doors.append((st_, side, (lo + hi) / 2 - 500 - q.y0, 1000, "door"))
                    break
    if ground in ("entrance", "stilt"):  # the block's main entrance: the first lobby arm reaches the street wall
        doors.append(("Lift Lobby 1", "S", cw / 2 - 2300, 1800, "door"))  # opens out (on the skin), off the middle column
    if "Common Balcony" in tiles:  # an upper floor's balcony on the street side, off the lobby
        doors.append(("Lift Lobby 1", "S", cw / 2 - 750, 1500, "door"))
    for n in [x for x in tiles if x == "Lift Lobby" or x.startswith("Lift Lobby Spine")]:  # the spine opens into both arms
        doors += [(n, "S", 300, 2400, "opening"), (n, "N", 300, 2400, "opening")]
    for n, sd in side_rooms:
        doors.append((n, sd, 400, 900, "door"))
    for i, (room, sd, o, w, kind) in enumerate(doors):
        d = {"name": f"D{i + 1:02d}", "room": room, "side": sd, "offset_mm": float(o), "width_mm": float(w), "kind": kind,
             "height_mm": 2100}
        if kind == "door":
            ln_ = size[room]["width_mm"] if sd in "NS" else size[room]["depth_mm"]
            d["hinge"] = "end" if o + w / 2 > ln_ / 2 else "start"  # hung at the nearer corner: the leaf folds to the wall
            if size[room]["occupancy"] == "bathroom":
                d["swing"] = "out"  # out of a 1.5 m bath, clear of the WC
            if room.startswith("Fire Stair"):  # a fire door opens the way people escape: into the stair on the
                d["swing"] = "in" if ground not in ("entrance", "stilt") else "out"  # floors, out of it at ground
            if room == "Lift Lobby 1" and sd == "S" and "Common Balcony" in tiles:
                d["swing"] = "out"  # onto the balcony: the 1.8 m lobby stays clear
        spec["openings"].append(d)
    _court_windows(spec)
    spec["storeys"][0]["name"] = "Typical Floor" if ground in (None, "typical") else "Ground Floor (Stilt)" if ground == "stilt" else "Ground Floor"
    return spec, report


def _court_windows(spec: dict[str, Any]) -> None:
    """Windows onto the courts for the rooms that face them; windows clear of the doors on the same wall. A bedroom
    already lit from the outer wall gets only a high frosted vent on the court (no view into the flat opposite)."""
    part = spec["footprint"]["partition_mm"]
    lit = {o["room"] for o in spec["openings"] if o["kind"] == "window"}
    k = 0
    for r in spec["rooms"]:
        if r["occupancy"] not in ("sleeping", "bathroom", "kitchen", "utility", "living", "dining"):
            continue
        y0, y1 = r["y_mm"], r["y_mm"] + r["depth_mm"]
        for c in (x for x in spec["rooms"] if x["occupancy"] == "court"):
            cy0, cy1 = c["y_mm"], c["y_mm"] + c["depth_mm"]
            side = "N" if abs(cy0 - y1 - part) < 1 else "S" if abs(y0 - cy1 - part) < 1 else None
            if side and min(r["x_mm"] + r["width_mm"], c["x_mm"] + c["width_mm"]) > max(r["x_mm"], c["x_mm"]):
                wet = r["occupancy"] == "bathroom"
                # at least the daylight share of the floor (about a tenth), 1200 high
                need = math.ceil(r["width_mm"] * r["depth_mm"] * 0.11 / 1200 / 100) * 100
                w = 600.0 if wet else min(max(1500.0, need), r["width_mm"] - 600)
                k += 1
                # staggered across the court: the north-facing window at one end of its wall, the south-facing one at
                # the other, so facing flats never look straight into each other
                off = min(200.0, (r["width_mm"] - w) / 2)
                vent = wet or (r["occupancy"] == "sleeping" and r["name"] in lit)
                spec["openings"].append({"name": f"WC{k:02d}", "room": r["name"], "side": side,
                                         "offset_mm": off if side == "N" else r["width_mm"] - w - off, "width_mm": w, "kind": "window",
                                         "sill_mm": 1500.0 if vent else 900.0, "height_mm": 600.0 if vent else 1200.0})
    for o in spec["openings"]:
        if o["kind"] != "window":
            continue
        for d in spec["openings"]:
            if d["kind"] != "window" and d["room"] == o["room"] and d["side"] == o["side"] and \
                    o["offset_mm"] < d["offset_mm"] + d["width_mm"] + 200 and d["offset_mm"] - 200 < o["offset_mm"] + o["width_mm"]:
                o["_drop"] = True
    spec["openings"] = [o for o in spec["openings"] if not o.pop("_drop", False)]


def apartment_floor(flats: int = 2, name: str = "Apartment Typical Floor", bhk: int = 2,
                    ground: str | None = None, floors: int = 1, flight: float = 0.0) -> tuple[dict[str, Any], dict[str, Any]]:
    """Typical floor of an apartment block. Two 2BHK flats are mirrored about a core (lift, electrical room, lift
    lobby, stair) so their toilets sit beside the core and their doors face each other across the lobby. Four flats:
    a second pair behind the first, turned to face the rear, each pair with its own lift and stair (two ways down),
    the stairs joined by a link; an open-to-sky court between the pairs lights and ventilates the bedrooms that face
    it (owner's reference plans: light wells and open-to-sky strips in deep plans)."""
    rows = 3 if flats >= 6 else 2 if flats >= 4 else 1
    if rows > 1 or bhk != 2 or ground:
        return _tower_floor(rows, name, bhk, ground, floors, flight)
    court = 3000.0
    tiles: dict[str, tuple[Rect, str]] = {}
    names = {}
    tags = [("A", "B"), ("C", "D"), ("E", "F")][:rows]
    for row, (left, right) in enumerate(tags):
        base = row * (FLAT_D + court)
        # the second row faces the rear (mirrored) so the first two rows share their stairs across the court;
        # a third row faces the front again, across a second court, with its own core
        y_of = ((lambda a, b, base=base: (base + FLAT_D - b, base + FLAT_D - a)) if row == 1
                else (lambda a, b, base=base: (base + a, base + b)))
        for tag, x0, mirror in ((left, 0.0, True), (right, FLAT_W + CORE_W, False)):
            for n, occ, a, b, c, d in FLAT_2BHK:
                y0, y1 = y_of(b, d)
                r = Rect(x0 + FLAT_W - c, y0, x0 + FLAT_W - a, y1) if mirror else Rect(x0 + a, y0, x0 + c, y1)
                tiles[f"{n} {tag}"] = (r, occ)
                names[(n, tag)] = f"{n} {tag}"
        sfx = "" if row == 0 else f" {row + 1}"
        cx = FLAT_W
        for n_, occ, a, b, c, d in (("Lift", "lift", 0, 0, 1800, 2000), ("Electrical", "plant", 1800, 0, CORE_W, 2000),
                                    ("Lift Lobby", "circulation", 0, 2000, CORE_W, 6000), ("Stair", "stair", 0, 6000, CORE_W, FLAT_D)):
            y0, y1 = y_of(b, d)
            tiles[n_ + sfx] = (Rect(cx + a, y0, cx + c, y1), occ)
    if rows >= 2:  # the court between the first two pairs, the stair link through the core
        tiles["Court West"] = (Rect(0, FLAT_D, FLAT_W, FLAT_D + court), "court")
        tiles["Stair Link"] = (Rect(FLAT_W, FLAT_D, FLAT_W + CORE_W, FLAT_D + court), "circulation")
        tiles["Court East"] = (Rect(FLAT_W + CORE_W, FLAT_D, 2 * FLAT_W + CORE_W, FLAT_D + court), "court")
    if rows == 3:  # a second court, the whole width, between the second and third pairs
        y0 = 2 * FLAT_D + court
        tiles["Court 2"] = (Rect(0, y0, 2 * FLAT_W + CORE_W, y0 + court), "court")
    carpet = round(sum((c - a) * (d - b) for *_, a, b, c, d in FLAT_2BHK) / 1e6, 1)
    programme = {"type": "apartment", "flats": 2 * rows, "bhk": 2, "flat_carpet_m2": carpet,
                 "assumptions": ["typical floor of an apartment block; flats mirrored about the core (owner's reference plans, "
                                 "docs/knowledge/drawing-reviews/batch_17_owner_reference_plans.md)"]
                 + (["four or six flats: pairs back to back across open-to-sky courts; a lift and a stair for each pair"]
                    if rows >= 2 else [])}
    spec, report = _spec(name, "residential", tiles, "Lift Lobby", programme, storey_height=3000, ceiling=2750, entrance=False,
                         attached={f"Master Bath {t}": f"Master Bedroom {t}" for pair in tags for t in pair})
    size = {r["name"]: r for r in spec["rooms"]}
    spec["openings"] = [o for o in spec["openings"] if o["kind"] == "window" and size[o["room"]]["occupancy"] != "court"]
    flip_x = {"E": "W", "W": "E", "N": "N", "S": "S"}
    flip_y = {"N": "S", "S": "N", "E": "E", "W": "W"}
    doors = []
    for row, (left, right) in enumerate(tags):
        for tag, mirror in ((left, True), (right, False)):
            for n, side, off, w, kind in FLAT_2BHK_DOORS:
                room = names[(n, tag)]
                sd = flip_x[side] if mirror else side
                if row == 1:
                    sd = flip_y[sd]
                length = size[room]["width_mm"] if sd in "NS" else size[room]["depth_mm"]
                flipped = (mirror and sd in "NS") or (row == 1 and sd in "EW")
                doors.append((room, sd, length - off - w if flipped else off, w, kind))
        sfx = "" if row == 0 else f" {row + 1}"
        toward = "S" if row == 1 else "N"  # the lift and electrical room open toward the lobby
        doors += [("Lift" + sfx, toward, 400, 1000, "opening"), ("Electrical" + sfx, toward, 300, 900, "door"),
                  ("Stair" + sfx, "N" if row == 1 else "S", 300, 3000, "opening")]
    if rows >= 2:
        doors += [("Stair Link", "S", 300, 3000, "opening"), ("Stair Link", "N", 300, 3000, "opening")]
    for i, (room, sd, o, w, kind) in enumerate(doors):
        d = {"name": f"D{i + 1:02d}", "room": room, "side": sd, "offset_mm": float(o), "width_mm": float(w), "kind": kind,
             "height_mm": 2100}
        if kind == "door":
            d["hinge"] = "start"
        spec["openings"].append(d)
    if rows >= 2:  # windows onto the courts for the rooms that face them
        k = 0
        for r in spec["rooms"]:
            if r["occupancy"] not in ("sleeping", "bathroom", "kitchen", "utility", "living", "dining"):
                continue
            y0, y1 = r["y_mm"], r["y_mm"] + r["depth_mm"]
            for c in (x for x in spec["rooms"] if x["occupancy"] == "court"):
                cy0, cy1 = c["y_mm"], c["y_mm"] + c["depth_mm"]
                side = "N" if abs(cy0 - y1 - spec["footprint"]["partition_mm"]) < 1 else "S" if abs(y0 - cy1 - spec["footprint"]["partition_mm"]) < 1 else None
                if side and min(r["x_mm"] + r["width_mm"], c["x_mm"] + c["width_mm"]) > max(r["x_mm"], c["x_mm"]):
                    wet = r["occupancy"] == "bathroom"
                    # at least the daylight share of the floor (about a tenth), 1200 high
                    need = math.ceil(r["width_mm"] * r["depth_mm"] * 0.11 / 1200 / 100) * 100
                    w = 600.0 if wet else min(max(1500.0, need), r["width_mm"] - 600)
                    k += 1
                    spec["openings"].append({"name": f"WC{k:02d}", "room": r["name"], "side": side,
                                             "offset_mm": (r["width_mm"] - w) / 2, "width_mm": w, "kind": "window",
                                             "sill_mm": 1500.0 if wet else 900.0, "height_mm": 600.0 if wet else 1200.0})
    for o in spec["openings"]:  # windows clear of the doors on the same wall
        if o["kind"] != "window":
            continue
        for d in spec["openings"]:
            if d["kind"] != "window" and d["room"] == o["room"] and d["side"] == o["side"] and \
                    o["offset_mm"] < d["offset_mm"] + d["width_mm"] + 200 and d["offset_mm"] - 200 < o["offset_mm"] + o["width_mm"]:
                o["_drop"] = True
    spec["openings"] = [o for o in spec["openings"] if not o.pop("_drop", False)]
    return spec, report


def generate(brief: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Spec and report from a commercial brief (see parse)."""
    kind = brief["type"]
    if kind == "office":
        spec, report = office(brief.get("people") or 30, brief.get("cabins"), brief.get("meetings"), name=brief.get("name", "Office"))
    elif kind == "restaurant":
        spec, report = restaurant(brief.get("seats") or 60, brief.get("service", "full_service"), name=brief.get("name", "Restaurant"))
    elif kind == "shop":
        spec, report = shop(brief.get("area") or 100, brief.get("staff"), name=brief.get("name", "Shop"))
    elif kind == "mall":
        spec, report = mall(brief.get("shops") or 12, name=brief.get("name", "Shopping Mall"), floors=brief.get("floors") or 1)
    elif kind == "hotel_building":
        spec, report = hotel_building(brief.get("rooms") or 20, brief.get("floors") or 4, brief.get("class", "midscale"),
                                      name=brief.get("name", "Hotel"))
    elif kind == "hotel_lobby":
        spec, report = hotel_lobby(brief.get("seats") or 150, name=brief.get("name", "Hotel Lobby Floor"))
    elif kind == "apartment":
        nm = brief.get("name", "Apartment Typical Floor")
        fl, bhk = brief.get("flats") or 2, brief.get("bhk") or 2
        if (brief.get("floors") or 1) > 1:  # the ground floor (entrance, or stilt parking), the typical floor above it
            from archcad.city_rules import stair_flight_mm
            fw = stair_flight_mm(brief.get("city"), brief["floors"], bool(brief.get("stilt")))  # a high-rise's stairs
            g = "stilt" if brief.get("stilt") else "entrance"
            levels = [apartment_floor(fl, name=nm, bhk=bhk, ground=g, floors=brief["floors"], flight=fw)]
            levels += [apartment_floor(fl, name=nm, bhk=bhk, ground="typical", floors=brief["floors"], flight=fw)
                       for _ in range(brief["floors"] - 1)]
            spec, report = _stack(nm, levels, 3000.0, levels[1][0]["programme"] | {"floors": brief["floors"]})
            if brief.get("stilt"):
                spec["levels"][0]["storeys"][0]["name"] = "Ground Floor (Stilt)"
                from archcad.city_rules import car_bay_mm
                spec["levels"][0]["parking_bay_mm"] = list(car_bay_mm(brief.get("city")))  # the city's bay size
                from archcad.building import load_building
                from archcad.interiors import fixtures
                cars = sum(f.kind == "car" for f in fixtures(load_building(spec["levels"][0])))
                spec["programme"]["car_bays"] = cars
                flats_ = fl * (brief["floors"] - 1)
                if cars < flats_:  # the stilt between the columns of the flats above holds fewer cars than flats
                    brief = brief | {"notes": brief.get("notes", []) + [
                        f"stilt parking: {cars} car bays for {flats_} flats; the rest go in the setbacks or a basement"]}
        else:
            spec, report = apartment_floor(fl, name=nm, bhk=bhk)
    elif kind == "hotel":
        spec, report = hotel_floor(brief.get("rooms") or 20, brief.get("class", "midscale"), name=brief.get("name", "Hotel Typical Floor"))
    else:
        raise ValueError(f"unknown commercial type {kind!r}")
    from archcad.building import load_building
    from archcad.city_rules import apply as city_apply
    from archcad.design_check import check_building
    brief = brief | {"notes": brief.get("notes", []) + [f"city rules: {n}" for n in city_apply(spec, brief.get("city"))]}
    fails = [f for lv in (spec.get("levels") or [spec]) for f in check_building(load_building(lv)) if f["status"] == "fail"]
    report = {"typology": kind, "ordering": f"{kind} bands", "footprint_mm": report["footprint_mm"],
              "programme": spec["programme"], "rooms": report["rooms"],
              "warnings": [f"brief: {n}" for n in brief.get("notes", [])]
              + [f"{f['severity']}: {f['subject']}: {f['rule']} ({f['measured']})" for f in fails]}
    return spec, report


def from_text(text: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    brief = parse(text)
    return generate(brief) if brief else None
