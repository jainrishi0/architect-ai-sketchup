"""AI4c: a room programme (programme.from_brief) -> a single-floor apartment plan of rectangular rooms. Deterministic.

    solve(programme) -> {plan: rect_plan.Plan, entry, checks, report}

The parti is the one the premium 3BHK review converged on, generalised:

    north (y = D): entrance to the foyer, service door to the utility
    +------------------+-------------------------------+----------------------+
    | suite N  bed|dr+ba| C | theatre/study/pooja/powder/FOYER| utility/staff/WC   |
    | ...              | o |-------------------------------|  kitchen             |
    | suite 2  bed|dr+ba| r |  hall (privacy door west, kitchen door east)          |
    |                  | r |-------------------------------+----------------------+
    | master   bed|dr+ba| . |  living (open to the hall)   | dining               |
    +------------------+---+-------------------------------+----------------------+
    south (y = 0): the prime facade: living, dining, master bedroom

- The bedroom wing (west) is reached only through a door from the hall into its corridor: never through the living
  room, dining room or kitchen, and no room opens off the foyer.
- Each suite is corridor -> dressing -> bedroom, dressing -> bath (no lobbies); bedrooms sit on the outer west wall.
- Areas come from the programme; widths respect each room's minimum. Every plan is checked by Plan.checks: what
  fails is reported, never hidden. It drafts a plan to start from: the designer still reviews and edits it.
"""

import math

from .rect_plan import EXT, Plan

G = 50  # every coordinate on a 50 mm grid
CW = 1500  # bedroom corridor (centreline)
HH = 2100  # hall depth (centreline; 1.95 m clear)
BLOCKS = {"island": "kitchen_island", "sofa 3s": "sofa", "armchair": "armchair", "coffee table": "coffee_table",
          "tv unit": "tv_unit", "side table": "side_table", "dining table": "dining_table", "dining chair": "dining_chair",
          "console": "side_table", "bed king": "bed", "bed queen": "bed", "bed double": "bed", "bed single": "bed_single", "bedside": "bedside",
          "desk": "desk", "office chair": "office_chair", "wardrobe": "wardrobe", "wc": "wc", "basin": "basin", "shower": "shower"}


def g(v):
    return int(round(v / G) * G)


def _rooms_of(prog):
    """The programme sorted into the parti's slots."""
    by = {"suites": [], "north": [], "service": [], "skipped": []}
    rs = prog["rooms"]
    find = lambda n: next((r for r in rs if r["name"] == n), None)  # noqa: E731
    for r in rs:
        n, t = r["name"], r["type"]
        if t == "bedroom":
            dress, bath = find(f"{n} dressing"), find(f"{n} bath")
            if bath and not dress:  # the bath is reached through a wardrobe passage, never from the corridor
                dress = {"name": f"{n} wardrobe passage", "type": "wardrobe", "area_m2": 3.5, "min_width_mm": 1500}
            by["suites"].append({"bed": r, "dress": dress, "bath": bath})
        elif n == "Foyer":
            by["foyer"] = r
        elif t in ("living", "dining", "kitchen"):
            by[t] = r
        elif t in ("theatre", "study", "stair", "lift") or n in ("Pooja", "Powder room"):
            by["north"].append(r)
        elif n == "Family lounge":
            by["lounge"] = r  # AI4-3: upstairs, over the living room
        elif t in ("utility", "pantry") or n in ("Staff room", "Staff WC"):
            by["service"].append(r)
        elif t == "wardrobe" or (t == "bathroom" and n.endswith(" bath") and find(n[:-5])):
            continue  # placed with its suite
        else:
            by["skipped"].append(n)  # a common bath, a garage, a stair: not in this single-floor parti yet
    order = {"Study": 0, "Pooja": 1, "Powder room": 2, "Home theatre": 3, "Lift": 9.5, "Stair": 10}  # the stair by the foyer
    by["north"].sort(key=lambda r: order.get(r["name"].split(" ")[0] if r["type"] == "theatre" else r["name"], 9))
    sorder = {"utility": 0, "pantry": 1}
    by["service"].sort(key=lambda r: sorder.get(r["type"], 2 if r["name"] == "Staff room" else 3))
    for k in ("foyer", "living", "dining", "kitchen"):
        if k not in by:
            raise ValueError(f"the programme has no {k}")
    return by


def _layout(by, D_min=0):
    """Rectangles for every slot; D (footprint depth) grows until every column fits its minimums."""
    suites, extra = by["suites"][:WING_MAX], by["suites"][WING_MAX:WING_MAX + 1]  # a 4th suite: the north row, by the corridor
    # the bedroom wing: one strip per suite, the master to the south (prime facade)
    strips = []
    for i, s in enumerate(suites):
        a_bed = s["bed"]["area_m2"] * 1e6
        a_anc = sum(x["area_m2"] * 1e6 for x in (s["dress"], s["bath"]) if x)
        h = max(3600 if i == 0 else 3300, s["bed"]["min_width_mm"], math.sqrt(a_bed))  # near-square bedrooms
        h = max(h, (s["bath"] and 1800 or 0) + (s["dress"] and 1800 or 0))
        c = max(1800 if s["dress"] else 1600, a_anc / h) if a_anc else 0
        strips.append([h, c, a_bed / h])
    Lb = max(3600, max((st[2] for st in strips), default=0))
    cw = CW if len(suites) > 2 else 1200  # a two-suite corridor: 1.05 m clear (NBC 1.0 m)
    Ww = (g(Lb + max((st[1] for st in strips), default=0)) + cw) if suites else 0
    H_west = sum(st[0] for st in strips)
    # the public column: north row (rooms on the north facade) / hall / living, one width shared by living and north row
    north = [{"name": s["bed"]["name"], "type": "suite", "suite": s, "min_width_mm": 3600,
              "area_m2": sum(x["area_m2"] for x in (s["bed"], s["dress"], s["bath"]) if x)} for s in extra] + by["north"] + [by["foyer"]]
    hn_min = 5100 if extra else 3600 if any(r["type"] == "theatre" for r in north) else 3000
    if any(r["type"] == "stair" for r in north):
        hn_min = max(hn_min, STAIR_D)  # two flights of a U stair and its landings, along y
    A_liv, A_n = by["living"]["area_m2"] * 1e6, sum(r["area_m2"] for r in north) * 1e6
    A_din, A_kit = by["dining"]["area_m2"] * 1e6, by["kitchen"]["area_m2"] * 1e6
    svc = by["service"]
    A_svc = sum(r["area_m2"] for r in svc) * 1e6
    # D: the deepest of the bedroom wing, the public column at its minimums and the service column at its minimums
    kneed = 5400 if svc else 2700  # kitchen (+ service row) north of the dining room
    D = max(D_min, H_west, 4200 + HH + hn_min, 4200 + kneed)
    a = (A_liv + A_n) / (D - HH)  # living and north row share one width: split the depth by their areas
    hs = A_liv / a
    hs = max(4200, min(hs, D - HH - hn_min, D - kneed))
    hn = D - HH - hs
    small = [r["name"] in SMALL for r in north]
    host = _host(north)
    store = host is not None and hn - SMALL_D >= 1500  # small rooms on the hall, a store behind them
    widths = [max(r["min_width_mm"], r["area_m2"] * 1e6 / (SMALL_D if store and sm else hn)) for r, sm in zip(north, small)]
    a = max(A_liv / hs, sum(widths), 3600)
    if a - sum(widths) >= 1800:  # spare north-row width: not an oversized foyer
        # wide enough to live in (>= 3 m: 7.5 m2 clear and a window on the north facade): a flexible room the owner can
        # turn into a study, guest room or home office; narrower: a store off the hall (a 12 m2 store was a waste)
        spare = {"name": "Flexible room", "type": "study", "min_width_mm": 3000, "area_m2": 0} if a - sum(widths) >= 3000 else \
                {"name": "Store", "type": "pantry", "min_width_mm": 1500, "area_m2": 0}
        north.insert(0, spare)
        small.insert(0, False)
        widths.insert(0, a - sum(widths))
        host = _host(north)
        store = host is not None and hn - SMALL_D >= 1500
    # the service column: dining (as deep as the living room) / kitchen / service row
    b = max(by["kitchen"]["min_width_mm"] + 300, by["dining"]["min_width_mm"] + 300, A_din / hs, (A_kit + A_svc) / (D - hs))
    hk = A_kit / b if svc else D - hs
    if svc:
        hk = max(2700, min(hk, D - hs - 2700))
    svc_w = [max(r["min_width_mm"], r["area_m2"] * 1e6 / (D - hs - hk)) for r in svc] if svc else []
    b = max(b, sum(svc_w))
    D = g(D)
    hs = g(hs)
    hk = g(hk) if svc else D - hs
    return {"D": D, "Ww": Ww, "Lb": Lb, "strips": strips, "hn": D - hs - HH, "hs": hs, "a": g(a), "b": g(b), "hk": hk,
            "hsv": D - hs - hk, "cw": cw, "wing": suites, "extra": extra, "north": north, "widths": widths, "svc": svc, "svc_w": svc_w, "store": store, "host": host}


SMALL = ("Pooja", "Powder room")
STAIR_D = 4400  # the stair room's depth (centreline): 10 goings of ~280 per flight and a half landing: 20 risers of 160 mm (QA STR-001 caught 200 mm at 4000)
WING_MAX = 3  # suites stacked in the bedroom wing; more would make the footprint too deep
SMALL_D = 2400  # depth of the small rooms when a store takes the space behind them


def _host(north):
    """The room a store behind the small rooms opens off: the theatre (an AV and store room) or the study next to them."""
    idx = [i for i, r in enumerate(north) if r["name"] in SMALL]
    if not idx:
        return None
    for j in (idx[-1] + 1, idx[0] - 1):
        if 0 <= j < len(north) and north[j]["type"] in ("theatre", "study"):
            return j
    return None


def _fit(widths, total):
    """Integer grid widths summing to `total`, extra spread in proportion (the last absorbs rounding)."""
    s = sum(widths)
    out = [g(w * total / s) for w in widths]
    out[-1] = total - sum(out[:-1])
    return out


def solve(prog):
    by = _rooms_of(prog)
    floors = int(prog.get("floors") or 1)
    if floors > 1:  # AI4-3: half the suites (rounded up) on the ground floor, the rest stacked above them
        n_g = max(1, math.ceil(len(by["suites"]) / 2))
        by["upper_suites"], by["suites"] = by["suites"][n_g:], by["suites"][:n_g]
    L = _layout(by)
    D, Ww, a, b, hs, hn, hk = L["D"], L["Ww"], L["a"], L["b"], L["hs"], L["hn"], L["hk"]
    CW = L["cw"]  # noqa: N806  this plan's corridor width
    W = Ww + a + b
    rooms, doors, passages, windows, shafts, furn = {}, [], [], [], [], []
    x0p, x0s = Ww, Ww + a

    def room(rid, name, kind, zone, x0, y0, x1, y1):
        rooms[rid] = (name, kind, zone, int(x0), int(y0), int(x1), int(y1))

    # ---- the bedroom wing ------------------------------------------------------------------------------------------
    suites = L["wing"]
    if suites:
        hs_ = _fit([st[0] for st in L["strips"]], D)
        room("COR", "Bedroom corridor", "landing", "private", Ww - CW, 0, Ww, D)
        y = 0
        for i, (s, h) in enumerate(zip(suites, hs_)):
            c = g(L["strips"][i][1]) if L["strips"][i][1] else 0
            xb = Ww - CW - c  # bedroom east edge
            k = "M" if i == 0 else str(i + 1)
            bx0 = 0  # the bedroom's west edge (a suite with a bath or a dressing room only puts it on the outer wall)
            bath_low = i % 2 == 1  # baths of neighbouring suites share a wall: bath on top, then at the bottom, ...
            if s["dress"] and s["bath"]:
                room(f"BR{k}", s["bed"]["name"], "bedroom", "private", 0, y, xb, y + h)
                hb = g(max(1800, min(h - 1800, s["bath"]["area_m2"] * 1e6 / c)))
                (yb0, yb1), (yd0, yd1) = ((y, y + hb), (y + hb, y + h)) if bath_low else ((y + h - hb, y + h), (y, y + h - hb))
                room(f"BA{k}", s["bath"]["name"], "bathroom", "private", xb, yb0, Ww - CW, yb1)
                room(f"DR{k}", s["dress"]["name"], "wardrobe", "private", xb, yd0, Ww - CW, yd1)
                far = yd0 if not bath_low else yd1  # the dressing room's wall away from the bath
                near = yd1 if not bath_low else yd0
                # doors near the bath end: corridor -> dressing, dressing -> bedroom; dressing -> bath at the bedroom side
                dy = g(near - 650 if not bath_low else near + 650)
                doors.append((f"D-DR{k}", "COR", f"DR{k}", Ww - CW, dy, 900))
                doors.append((f"D-BR{k}", f"DR{k}", f"BR{k}", xb, dy, 900))
                doors.append((f"D-BA{k}", f"DR{k}", f"BA{k}", xb + 625, near, 800))
                if abs(yd1 - yd0) >= 2600:  # wardrobes on the far wall, clear of the side doors' 600 mm zones
                    wy = (far + 75, far + 675) if not bath_low else (far - 675, far - 75)
                    furn.append(("wardrobe", xb + 675, wy[0], Ww - CW - 675, wy[1], 0 if not bath_low else 180))
                _bath(furn, shafts, windows, f"BA{k}", (xb, yb0, Ww - CW, yb1), door_wall=near, D=D)
            else:
                x_ = s["bath"] or s["dress"]
                if x_:  # the one ancillary room on the outer wall, the bedroom on the corridor
                    rid = f"BA{k}" if s["bath"] else f"DR{k}"
                    bx0 = c
                    room(rid, x_["name"], "bathroom" if s["bath"] else "wardrobe", "private", 0, y, c, y + h)
                    doors.append((f"D-{rid}", f"BR{k}", rid, c, g(y + h - 650), 800))
                    if s["bath"]:
                        _bath(furn, shafts, windows, rid, (0, y, c, y + h), door_wall=None, D=D)
                        windows.append(_win(rid, 0, y + h / 2, 600, 1500, 2100, vertical=True))
                room(f"BR{k}", s["bed"]["name"], "bedroom", "private", bx0, y, Ww - CW, y + h)
                doors.append((f"D-BR{k}", "COR", f"BR{k}", Ww - CW, g(y + h / 2 + 600), 900))
            # the bed: head on the outer west wall, centred on the bedroom
            bw, bl = (2000, 2200) if i == 0 else (1800, 2150)
            cy = y + h / 2
            bx1 = rooms[f"BR{k}"][5]
            hx = bx0 + (120 if bx0 == 0 else 80)
            furn.append(("bed king" if i == 0 else "bed queen", hx, g(cy - bw / 2), hx + bl, g(cy - bw / 2) + bw, 90))
            furn.append(("bedside", hx, g(cy - bw / 2) - 550, hx + 500, g(cy - bw / 2) - 50, 0))
            furn.append(("bedside", hx, g(cy + bw / 2) + 50, hx + 500, g(cy + bw / 2) + 550, 0))
            if bx0 == 0:
                windows.append(_win(f"BR{k}", 0, cy, min(2400, h - 1600), 900, 2400, vertical=True))
            if i == 0:
                windows.append(_win(f"BR{k}", (bx0 + bx1) / 2, 0, min(2400, bx1 - bx0 - 1000), 450, 2550))
            if i == len(suites) - 1:
                windows.append(_win(f"BR{k}", (bx0 + bx1) / 2, D, min(1800, bx1 - bx0 - 1000), 900, 2400))
            y += h
    # ---- the public column -----------------------------------------------------------------------------------------
    room("LIV", "Living room", "living", "public", x0p, 0, x0s, hs)
    room("HAL", "Hall", "hall", "public", x0p, hs, x0s, hs + HH)
    nw = _fit(L["widths"], a)
    x = x0p
    sx = []  # the small rooms' x span, for the store behind them
    for r, w in zip(L["north"], nw):
        if r["type"] == "suite":  # dressing and bath on the hall side, the bedroom on the north facade
            _north_suite(r["suite"], len(suites) + 1, x, x + w, hs + HH, D, room, doors, windows, shafts, furn)
            x += w
            continue
        rid = {"Foyer": "FOY", "Pooja": "POO", "Powder room": "PWD", "Store": "SRE", "Stair": "STR", "Lift": "LFT", "Flexible room": "FLX"}.get(r["name"]) or ("THR" if r["type"] == "theatre" else "STU")
        kind = "hall" if rid == "FOY" else "room" if rid == "POO" else r["type"]
        top = hs + HH + SMALL_D if L["store"] and r["name"] in SMALL else D
        if top < D:
            sx += [x, x + w]
        room(rid, r["name"], kind, "public" if rid in ("FOY", "PWD", "POO") else "semi-private", x, hs + HH, x + w, top)
        if rid == "STR":  # an open stair hall on the hall: no door, the flights arrive at its south edge
            passages.append(("STR", "HAL", g(x + 150), hs + HH, g(x + w - 150), hs + HH))
        elif rid == "LFT":
            doors.append(("D-LFT", "HAL", "LFT", g(x + w / 2), hs + HH, 900))
        elif rid == "FOY":
            doors.append(("D-ENT", "OUT", "FOY", g(x + w / 2), D, 1000))
            passages.append(("FOY", "HAL", g(x + 300), hs + HH, g(x + w - 300), hs + HH))
            if D - 3100 >= hs + HH + 700:  # a console clear of the entrance leaf and the open way to the hall
                furn.append(("console", x + 100, g(D - 3100), x + 550, g(D - 1900), 90))
        elif rid == "PWD":
            doors.append(("D-PWD", "PWD", "HAL", g(x + w / 2), hs + HH, 800))  # opens out: a small room
            furn.append(("wc", g(x + w / 2) - 325, top - 815, g(x + w / 2) + 325, top - 165, 180))
            # the basin on the side wall between the door's 600 mm clear zone and the WC (never beside the WC)
            furn.append(("basin", x + 90, top - 815 - 50 - 600, x + 590, top - 815 - 50, 90)) if top - hs - HH >= 2400 else None
            windows.append(_win(rid, x + w / 2, D, 600, 1500, 2100)) if top == D else None
        else:
            doors.append((f"D-{rid}", "HAL", rid, g(x + min(w / 2, 700)), hs + HH, 900 if rid != "POO" else 800))
            if rid == "THR":
                furn.append(("tv unit", g(x + w / 2) - 1100, D - 565, g(x + w / 2) + 1100, D - 115, 180))
                furn.append(("sofa 3s", g(x + w / 2) - 1150, g(D - 115 - 2600 - 950), g(x + w / 2) + 1150, g(D - 115 - 2600), 0))
            elif rid in ("STU", "FLX"):
                windows.append(_win(rid, x + w / 2, D, min(1800, w - 800), 900, 2400))
                furn.append(("desk", g(x + w / 2) - 700, D - 795, g(x + w / 2) + 700, D - 115, 180))
                furn.append(("office chair", g(x + w / 2) - 250, D - 1395, g(x + w / 2) + 250, D - 895, 0))
            elif rid == "POO":
                furn.append(("console", g(x + w / 2) - 450, top - 565, g(x + w / 2) + 450, top - 115, 180))
        x += w
    if sx:
        hrid = "THR" if L["north"][L["host"]]["type"] == "theatre" else "STU"
        x0_, x1_ = min(sx), max(sx)
        big = (x1_ - x0_) * (D - hs - HH - SMALL_D) > 9e6  # a store over 9 m2 wastes floor: a daylit flexible room instead
        room("STO", "Flexible room" if big else "AV and store room" if hrid == "THR" else "Store", "study" if big else "pantry",
             "semi-private", x0_, hs + HH + SMALL_D, x1_, D)
        hx = x1_ if rooms[hrid][3] == x1_ else x0_
        doors.append(("D-STO", hrid, "STO", hx, g((hs + HH + SMALL_D + D) / 2), 800 if not big else 900))
        if big:  # on the north facade: a window, and a desk under it
            windows.append(_win("STO", (x0_ + x1_) / 2, D, min(1800, x1_ - x0_ - 800), 900, 2400))
            furn.append(("desk", g((x0_ + x1_) / 2) - 700, D - 795, g((x0_ + x1_) / 2) + 700, D - 115, 180))
    doors.append(("D-PRV", "HAL", "COR", Ww, g(hs + HH / 2), 1000)) if suites else None
    passages.append(("HAL", "LIV", g(x0p + a / 2 - 1000), hs, g(x0p + a / 2 + 1000), hs))
    windows.append(_win("LIV", x0p + a / 2, 0, min(4800, a - 1200), 300, 2700))
    # living: a 3-seat sofa on the west (corridor) wall facing east, a coffee table, two armchairs
    cy = g(hs / 2)
    furn += [("sofa 3s", x0p + 100, cy - 1150, x0p + 1050, cy + 1150, 90), ("coffee table", x0p + 1500, cy - 600, x0p + 2200, cy + 600, 90),
             ("armchair", x0p + 1450, cy - 1650, x0p + 2300, cy - 800, 0)]
    if cy + 1650 <= hs - 650:  # the second armchair only where it leaves the hall opening clear
        furn.append(("armchair", x0p + 1450, cy + 800, x0p + 2300, cy + 1650, 180))
    # ---- the service column ----------------------------------------------------------------------------------------
    room("DIN", "Dining", "dining", "public", x0s, 0, W, hs)
    ky1 = hs + hk if L["svc"] else D
    room("KIT", "Kitchen", "kitchen", "service", x0s, hs, W, ky1)
    doors.append(("D-DLV", "DIN", "LIV", x0s, g(hs / 2), 1500))
    island = b - 150 >= 600 + 1100 + 1000 + 1100 and (D - hs if not L["svc"] else hk) >= 3600
    # the service door between the kitchen's west wall and its island (the run is on the east wall)
    doors.append(("D-KDN", "DIN", "KIT", g(x0s + max(1300, (b - 2775) / 2)) if island else g(x0s + b / 2), hs, 900))
    doors.append(("D-KIT", "HAL", "KIT", x0s, hs + HH - 700, 900))  # high in the hall: clear of the dining door's leaf
    windows.append(_win("DIN", (x0s + W) / 2, 0, min(2400, b - 1000), 300, 2700))
    windows.append(_win("DIN", W, hs / 2, min(1800, hs - 1600), 750, 2550, vertical=True))
    windows.append(_win("KIT", W, (hs + ky1) / 2, min(1800, ky1 - hs - 1200), 1050, 2400, vertical=True))
    tl = min(b - 1400, 3000)  # a table with 450 mm chairs and 600 mm behind them
    tx0, ty0 = g((x0s + W) / 2 - tl / 2), g(hs / 2 - 500)
    furn.append(("dining table", tx0, ty0, tx0 + tl, ty0 + 1000, 0))
    n = max(2, int(tl // 700))
    for j in range(n):
        cx = g(tx0 + (j + 0.5) * tl / n)
        furn += [("dining chair", cx - 225, ty0 - 500, cx + 225, ty0 - 50, 0), ("dining chair", cx - 225, ty0 + 1050, cx + 225, ty0 + 1500, 180)]
    if island:  # an island: run, aisle, island, aisle (NKBA)
        ix0 = g(W - 75 - 600 - 1100 - 1000)
        furn.append(("island", ix0, g(hs + 900 + 75), ix0 + 1000, g(ky1 - 900 - 75), 90))
    if L["svc"]:
        sw = _fit(L["svc_w"], b)
        x = x0s
        prev = None
        for r, w in zip(L["svc"], sw):
            rid = {"utility": "UTL", "pantry": "PAN"}.get(r["type"]) or ("STF" if r["name"] == "Staff room" else "STT")
            kind = "room" if rid == "STF" else r["type"]
            room(rid, r["name"], kind, "service", x, ky1, x + w, D)
            if rid in ("UTL", "PAN"):
                doors.append((f"D-{rid}", "KIT", rid, g(x + min(w / 2, 650)), ky1, 800))
            if rid == "UTL":
                doors.append(("D-SRV", "OUT", "UTL", g(x + w / 2), D, 900))
            if rid == "STF":
                doors.append(("D-STF", prev or "KIT", "STF", x if prev else g(x + w / 2), g(ky1 + 600) if prev else ky1, 800))
                windows.append(_win(rid, x + w / 2, D, min(1200, w - 800), 900, 2400))
                furn.append(("bed single", x + 100 + (0 if w > 2400 else 0), D - 1115, x + 2150, D - 115, 90)) if w >= 2400 else None
            if rid == "STT":
                doors.append(("D-STT", prev or "KIT", "STT", x, g(ky1 + 700), 750))
                windows.append(_win(rid, W, (ky1 + D) / 2, 600, 1500, 2100, vertical=True))
                furn.append(("wc", W - 815, D - 765, W - 165, D - 115, 270))
                furn.append(("basin", x + 90, g(ky1 + 1500), x + 590, g(ky1 + 2100), 90)) if D - ky1 >= 3000 else None
            prev = rid
            x += w
    wet = [r for r in rooms if rooms[r][1] in ("bathroom", "kitchen", "utility")]

    def touch(r, o):
        a0, b0, a1, b1 = rooms[r][3:7]
        c0, d0, c1, d1 = rooms[o][3:7]
        return a0 <= c1 and c0 <= a1 and b0 <= d1 and d0 <= b1
    for r in wet:
        if not any(touch(r, o) for o in wet if o != r) and r not in {s_[0] for s_ in shafts}:
            x0, y0, x1, y1 = rooms[r][3:7]
            shafts.append((r, x1 - 475, y0 + 75, x1 - 75, y0 + 475))
    p = Plan(prog.get("name") or "Apartment (layout solver)", W, D, rooms, doors, passages, [w_ for w_ in windows if w_],
             columns=_columns(W, D, Ww, x0s, hs), shafts=shafts, furniture=furn, blocks=BLOCKS, acoustic=("THR",) if "THR" in rooms else ())
    _daylight(p)
    checks = p.checks("FOY")
    upper = _upper(p, by, floors) if floors > 1 else []
    for u in upper:
        checks += [(f"{u['name']}: {n}", ok, d) for n, ok, d in u["plan"].checks(u["entry"])]
    report = {"footprint_mm": [W, D], "carpet_m2": round(sum(p.area(r) for r in rooms), 1), "target_carpet_m2": prog.get("carpet_m2"),
              "rooms": {r: {"name": v[0], "area_m2": round(p.area(r), 1), "clear_mm": [round(c) for c in p.interior(r)]} for r, v in rooms.items()},
              "not_placed": by["skipped"], "checks_passed": sum(ok for _, ok, _ in checks), "checks": len(checks)}
    tgt, got = prog.get("carpet_m2"), report["carpet_m2"]
    report["fit"] = None if not tgt else ("within 10 % of the brief's carpet area" if got <= tgt * 1.1 else
                                          f"{got} m2 against the brief's {tgt} m2: this layout (bedroom corridor + hall + north row) "
                                          f"needs about {got} m2 for these rooms; drop rooms or plan a compact layout")
    if upper:
        report["floors"] = 1 + len(upper)
        report["upper_rooms"] = {u["name"]: {r: v[0] for r, v in u["plan"].rooms.items()} for u in upper}
        report["carpet_m2"] = round(report["carpet_m2"] + sum(sum(u["plan"].area(r) for r in u["plan"].rooms) for u in upper), 1)
    stair = list(p.inner_box("STR")) if "STR" in rooms and upper else None
    return {"plan": p, "entry": "FOY", "checks": checks, "report": report, "upper": upper, "stair": stair}


UPPER_KEEP = {"LIV": ("Family lounge", "living", "public"), "HAL": ("Upper hall", "hall", "public"),
              "FOY": ("Reading nook", "room", "public")}  # the space over the foyer: a nook, not more circulation


def _upper(p, by, floors):
    """The upper floor(s) of a stacked duplex, drawn on the ground floor's own walls (AI4-3): the bedroom wing and the
    public column carry up (walls, baths and the stair stack), the service column below becomes a roof terrace.
    Suites take the upper programme's names; a strip with no suite left becomes a study with a common bath."""
    from .plan_edit import op_furniture, window_side
    x0s = p.rect("DIN")[0] if "DIN" in p.rooms else p.W
    keep = {r for r in p.rooms if p.rect(r)[2] <= x0s}
    ups = list(by.get("upper_suites", []))
    lounge = by.get("lounge") or {"name": "Family lounge"}
    out = []
    for f in range(1, floors):
        rooms, furn, names, studies = {}, [], {}, set()
        suite_ids = sorted({r[2:] for r in keep if r.startswith("BR") and p.kind(r) == "bedroom"},
                           key=lambda k: (p.rect("BR" + k)[1], p.rect("BR" + k)[0]))
        for k in suite_ids:
            s = ups.pop(0) if ups else None
            if s:
                bed = s["bed"]["name"]
                names.update({"BR" + k: (bed, "bedroom", "private"),
                              "DR" + k: ((s["dress"] or {}).get("name") or bed + " dressing", "wardrobe", "private"),
                              "BA" + k: ((s["bath"] or {}).get("name") or bed + " bath", "bathroom", "private")})
            else:
                studies.add("BR" + k)
                names.update({"BR" + k: ("Study" if f == 1 else f"Study {f}", "study", "private"),
                              "DR" + k: ("Store", "pantry", "private"), "BA" + k: ("Common bath", "bathroom", "private")})
        for r in keep:
            name, kind, zone, *xy = p.rooms[r]
            if r in names:
                rooms[r] = names[r] + tuple(xy)
            elif r in UPPER_KEEP:
                nm = UPPER_KEEP[r]
                rooms[r] = ((lounge["name"] if r == "LIV" else nm[0]),) + nm[1:] + tuple(xy)
            elif r in ("STR", "LFT", "PWD", "COR"):
                rooms[r] = p.rooms[r]
            elif r == "STU":
                rooms[r] = ("Study", "study", "semi-private") + tuple(xy)
            else:  # pooja, theatre and stores of the ground floor's north row: upstairs stores
                rooms[r] = ("Store", "pantry", "semi-private") + tuple(xy)
        gone = {r for r in keep if rooms[r][1] == "pantry" or r == "FOY"} | studies
        for fb in p.furniture:
            own = next((r for r in keep if p.rect(r)[0] <= (fb[1] + fb[3]) / 2 <= p.rect(r)[2] and p.rect(r)[1] <= (fb[2] + fb[4]) / 2 <= p.rect(r)[3]), None)
            if own and own not in gone:
                furn.append(fb)
        doors = [d for d in p.doors if d[1] in keep and d[2] in keep]
        passages = [q for q in p.passages if q[0] in keep and q[1] in keep]
        windows = [w for w in p.windows if w[0] in keep]
        hs = p.rect("LIV")[3]
        if x0s < p.W:  # the lounge opens onto the terrace over the service column
            windows.append(("LIV", x0s, g(hs / 2), g(min(2400, hs - 1600)), 0, 2400))
        shafts = [s_ for s_ in p.shafts if s_[0] in keep]
        Ww = p.rect("COR")[2] if "COR" in p.rooms else 0
        up = Plan(f"{p.name} - floor {f}", x0s, p.D, rooms, doors, passages, windows, columns=_columns(x0s, p.D, Ww, x0s, hs),
                  shafts=shafts, furniture=furn, blocks=p.blocks)
        if "FOY" in rooms:
            try:
                op_furniture(up, "add", "armchair", "FOY")
            except Exception:  # noqa: BLE001
                pass
        for r in sorted(studies):  # a desk at the study's window
            try:
                op_furniture(up, "add", "desk", r, side=(window_side(up, r) or (None,))[0])
            except Exception:  # noqa: BLE001  a study too small for a desk keeps its floor clear
                pass
        _daylight(up)
        terrace = None
        if x0s < p.W:
            e = EXT / 2
            terrace = {"storey": f, "room": "Terrace", "slab": False, "poly": [(x0s, 0), (p.W, 0), (p.W, p.D), (x0s, p.D)],
                       "rail": [(x0s + e, e), (p.W - e, e), (p.W - e, p.D - e), (x0s + e, p.D - e)]}
        out.append({"name": "First" if f == 1 else f"Floor {f}", "entry": "STR", "plan": up, "terrace": terrace})
    return out


def _north_suite(s, n, x0, x1, y0, D, room, doors, windows, shafts, furn):
    k = str(n)
    w = x1 - x0
    anc = sum(r["area_m2"] for r in (s["dress"], s["bath"]) if r) * 1e6
    ha = g(min(max(1800, anc / w), D - y0 - 3300)) if anc else 0
    yb = y0 + ha
    room(f"BR{k}", s["bed"]["name"], "bedroom", "private", x0, yb, x1, D)
    windows.append(_win(f"BR{k}", (x0 + x1) / 2, D, min(2400, w - 1000), 900, 2400))
    if s["dress"] and s["bath"]:
        wd = g(max(1500, min(w - 1500, w * s["dress"]["area_m2"] / (s["dress"]["area_m2"] + s["bath"]["area_m2"]))))
        room(f"DR{k}", s["dress"]["name"], "wardrobe", "private", x0, y0, x0 + wd, yb)
        room(f"BA{k}", s["bath"]["name"], "bathroom", "private", x0 + wd, y0, x1, yb)
        doors.append((f"D-DR{k}", "COR", f"DR{k}", x0, g((y0 + yb) / 2), 900))
        doors.append((f"D-BR{k}", f"DR{k}", f"BR{k}", g(x0 + wd / 2 + 100), yb, 900))
        doors.append((f"D-BA{k}", f"DR{k}", f"BA{k}", x0 + wd, g((y0 + yb) / 2), 800))
        bx0 = x0 + wd
        furn.append(("shower", x1 - 975, y0 + 75, x1 - 75, y0 + 975, 0))
        furn.append(("wc", x1 - 1725, y0 + 75, x1 - 1075, y0 + 775, 0)) if x1 - 1725 - 900 >= bx0 + 75 else None
        shafts.append((f"BA{k}", x1 - 475, yb - 475, x1 - 75, yb - 75))
    else:
        doors.append((f"D-BR{k}", "COR", f"BR{k}", x0, g((yb + D) / 2), 900))
    bw, bl = 1800, 2150
    cy = g((yb + D) / 2)
    furn.append(("bed queen", x1 - 80 - bl, cy - bw // 2, x1 - 80, cy + bw // 2, 270))
    furn.append(("bedside", x1 - 580, cy - bw // 2 - 550, x1 - 80, cy - bw // 2 - 50, 0))
    furn.append(("bedside", x1 - 580, cy + bw // 2 + 50, x1 - 80, cy + bw // 2 + 550, 0))


def _daylight(p):
    from .rect_plan import HABITABLE
    for r in p.rooms:
        if p.kind(r) not in HABITABLE and not p.rooms[r][0].startswith("Staff room"):
            continue
        need = p.area(r) / 10 * 1.05
        mine = [i for i, w in enumerate(p.windows) if w[0] == r and not p.is_open(w)]  # an unglazed opening is not glazing
        have = sum(p.windows[i][3] * (p.windows[i][5] - p.windows[i][4]) for i in mine) / 1e6
        for i in sorted(mine, key=lambda i: -p.windows[i][3]):
            if have >= need:
                break
            rr, x, y, w, sill, head = p.windows[i]
            x0, y0, x1, y1 = p.rect(r)
            span = (x1 - x0) if y in (0, p.D) else (y1 - y0)
            nw = min(g(span - 800), g(w + (need - have) * 1e6 / (head - sill) + G))
            if nw > w:
                c = (x0 + x1) / 2 if y in (0, p.D) else (y0 + y1) / 2
                p.windows[i] = (rr, int(g(c)) if y in (0, p.D) else x, y if y in (0, p.D) else int(g(c)), nw, sill, head)
                have += (nw - w) * (head - sill) / 1e6


def _win(room, x, y, w, sill, head, vertical=False):
    if w < 500:
        return None
    return (room, int(x if vertical else g(x)), int(g(y) if vertical else y), int(g(w)), sill, head)


def _bath(furn, shafts, windows, rid, box, door_wall, D):
    """WC, basin and a corner shower on the bath's far side from its door; a shaft when it has no window."""
    x0, y0, x1, y1 = box
    top = door_wall is None or door_wall == y0  # the door on the bottom wall: fixtures along the top wall
    fy = (y1 - 75 - 700, y1 - 75) if top else (y0 + 75, y0 + 75 + 700)
    furn.append(("shower", x1 - 75 - 900, (y1 - 75 - 900) if top else y0 + 75, x1 - 75, (y1 - 75) if top else y0 + 975, 0))
    furn.append(("wc", x1 - 75 - 900 - 100 - 650, fy[0], x1 - 75 - 1000, fy[1], 180 if top else 0))
    if x1 - 75 - 1000 - 650 - 100 - (x0 + 75) >= 600:
        furn.append(("basin", x0 + 75 + 10, fy[0] + 150 if top else fy[0], x0 + 75 + 610, fy[1] if top else fy[1] - 150, 180 if top else 0))
    else:  # a narrow bath: the basin on the opposite wall, at the shower's end (clear of the shower and the door's leaf)
        furn.append(("basin", x1 - 75 - 600, y0 + 75 if top else y1 - 75 - 525, x1 - 75, y0 + 75 + 525 if top else y1 - 75, 0 if top else 180))
    if y0 == 0 or y1 == D:
        windows.append(_win(rid, (x0 + x1) / 2, 0 if y0 == 0 else D, 600, 1500, 2100))
    else:
        shafts.append((rid, x0 + 75, y0 + 75 if top else y1 - 475, x0 + 475, y0 + 475 if top else y1 - 75))


def _columns(W, D, Ww, x0s, hs):
    xs = sorted({0, Ww, x0s, W} | ({g(Ww / 2)} if Ww > 8000 else set()))
    ys = sorted({0, hs, D} | ({g(hs / 2)} if hs > 8000 else set()))
    return [(x, y) for x in xs for y in ys]


FACING_TURN = {"S": 0, "E": 90, "N": 180, "W": 270}
VARIANTS = (("A", "Bedroom wing on the left of the prime facade, closed kitchen", False, False),
            ("B", "Bedroom wing on the right (mirrored), closed kitchen", True, False),
            ("C", "Bedroom wing on the left, kitchen open to the dining room", False, True))


def _open_kitchen(p):
    """The kitchen opened to the dining room: its service door becomes an open way the width of the island aisle."""
    if "KIT" not in p.rooms or "DIN" not in p.rooms:
        return False
    d = next((d for d in p.doors if {d[1], d[2]} == {"DIN", "KIT"}), None)
    if not d:
        return False
    x0, x1 = p.rect("KIT")[0], p.rect("KIT")[2]
    y = d[4]
    p.doors.remove(d)
    p.passages.append(("DIN", "KIT", g(x0 + 600), y, g(min(x1 - 1800, x0 + 600 + 2400)), y))
    return True


def _facades(p):
    """{room: sides its glazing faces} for habitable rooms (bays and balconies count)."""
    out = {}
    for r, x, y, w, s, h in p.windows:
        side = "S" if y == 0 else "N" if y == p.D else "W" if x == 0 else "E" if x == p.W else None
        if side:
            out.setdefault(r, set()).add(side)
    for b in p.bays + p.balconies:
        out.setdefault(b[0], set()).add(b[1])
    return out


def assess(p, entry, facing, target=None):
    """Metrics, advantages and disadvantages of a plan option, from its geometry: checks, area, sun on each room
    (Indian sun: east = morning light, west = hot afternoon glare, north = even light, south = winter sun to shade)."""
    checks = p.checks(entry)
    fac = _facades(p)
    pros, cons = [], []
    beds = [r for r in p.rooms if p.kind(r) == "bedroom"]
    east_beds = [p.rooms[r][0] for r in beds if "E" in fac.get(r, ())]
    west_only = [p.rooms[r][0] for r in p.rooms if p.kind(r) in ("bedroom", "living", "study") and fac.get(r) == {"W"}]
    if east_beds:
        pros.append("morning sun in " + ", ".join(east_beds))
    if west_only:
        cons.append("only west glazing (hot afternoons, needs shading) in " + ", ".join(west_only))
    kit = fac.get("KIT", set())
    if kit & {"E", "S"}:
        pros.append("kitchen lit from the " + "/".join(sorted(kit & {"E", "S"})) + (" (south-east: the Vastu preference)" if kit >= {"E", "S"} or p.rect("KIT")[2] == p.W and p.rect("KIT")[1] == 0 else ""))
    if "W" in kit:
        cons.append("kitchen on the west: hot in the afternoon")
    liv = fac.get("LIV", set())
    pros.append(f"living room on the prime facade ({facing})" if facing in liv else "")
    if "N" in fac.get("STU", set()) or "N" in fac.get("THR", set()):
        pros.append("study / theatre with even north light")
    if any(q[0] == "DIN" and q[1] == "KIT" for q in p.passages):
        pros.append("open kitchen: one social space with the dining room")
        cons.append("open kitchen: cooking smells and noise reach the dining room (Indian cooking: a closed kitchen is often preferred)")
    carpet = round(sum(p.area(r) for r in p.rooms), 1)
    if target:
        (pros if carpet <= target * 1.1 else cons).append(f"carpet {carpet} m2 against the brief's {target} m2")
    passed = sum(ok for _, ok, _ in checks)
    score = len(Plan.failing(checks)) * 10 + len(west_only) * 2 + ("W" in kit) * 2 - len(east_beds) - (facing in liv)
    failing = Plan.failing(checks)  # an advisory miss (rect_plan.ADVISORY) is listed apart: reported, not a failed rule
    return {"checks_passed": passed, "checks": len(checks), "carpet_m2": carpet, "pros": [x for x in pros if x], "cons": cons,
            "score": score, "failing": failing, "advisory_failing": [n for n, ok, _ in checks if not ok and n not in failing]}


def options(prog, facing="S"):
    """AI4-2: the plan options for a programme: the parti with the bedroom wing on either side and with an open
    kitchen, each turned so its prime facade faces `facing` (the turn re-runs every check: daylight, access and
    privacy are measured on the turned plan, not assumed). Sorted best first: [{key, title, plan, entry, assess}]."""
    base = solve(prog)
    out = []
    W, D = base["plan"].W, base["plan"].D
    t = FACING_TURN[facing]
    turn_pt = {0: lambda x, y: (x, y), 90: lambda x, y: (D - y, x), 180: lambda x, y: (W - x, D - y), 270: lambda x, y: (y, W - x)}[t]
    for key, title, mirror, open_k in VARIANTS:
        p = base["plan"].mirrored() if mirror else base["plan"].copy()
        if open_k and not _open_kitchen(p):
            continue
        floors = [{"name": "Ground" if base["upper"] else "Apartment", "entry": base["entry"], "plan": p.transformed(t), "origin": (0, 0)}]
        terraces = []
        for u in base["upper"]:  # the upper floors in their own frame, placed over the ground floor (same walls)
            up = u["plan"].mirrored() if mirror else u["plan"].copy()
            ox = W - up.W if mirror else 0
            corners = [turn_pt(x, y) for x, y in ((ox, 0), (ox + up.W, up.D))]
            floors.append({"name": u["name"], "entry": u["entry"], "plan": up.transformed(t),
                           "origin": (min(c[0] for c in corners), min(c[1] for c in corners))})
            if u["terrace"]:
                mp = (lambda x, y: (W - x, y)) if mirror else (lambda x, y: (x, y))
                terraces.append(dict(u["terrace"], poly=[turn_pt(*mp(*q)) for q in u["terrace"]["poly"]],
                                     rail=[turn_pt(*mp(*q)) for q in u["terrace"]["rail"]]))
        stair = None
        if base["stair"]:
            x0, y0, x1, y1 = base["stair"]
            rect = [W - x1, y0, W - x0, y1] if mirror else list(base["stair"])
            stair = {"rect": rect, "turn": t, "W0": W, "D0": D}
        out.append({"key": key, "title": title, "plan": floors[0]["plan"], "floors": floors, "stair": stair, "terraces": terraces,
                    "entry": base["entry"], "report": base["report"], "assess": assess(floors[0]["plan"], base["entry"], facing, prog.get("carpet_m2"))})
        for fl in floors[1:]:
            a2 = fl["plan"].checks(fl["entry"])
            out[-1]["assess"]["checks"] += len(a2)
            out[-1]["assess"]["checks_passed"] += sum(ok for _, ok, _ in a2)
            out[-1]["assess"]["failing"] += [f"{fl['name']}: {n}" for n in Plan.failing(a2)]
            out[-1]["assess"]["advisory_failing"] += [f"{fl['name']}: {n}" for n, ok, _ in a2 if not ok and n not in Plan.failing(a2)]
    out.sort(key=lambda o: o["assess"]["score"])
    return out


def from_brief(brief, out_dir, options_fn=None):
    """A brief -> programme -> plan, written to `out_dir` as the engine's build input (plan.sketchup_import.json and
    plan.profile.json, furniture included) with checks.json and report.json. Returns what the caller needs to build
    it: {dump_path, profile_path, design, programme, report, checks}. The design is the brief's concept, if any."""
    import json
    import os

    from . import concepts, plan_edit, programme
    prog = programme.from_brief(brief)
    facing = brief.get("facing") if brief.get("facing") in FACING_TURN else "S"
    opts = (options_fn or options)(prog, facing)  # options_fn: planner.options (CI-001 rebuild)
    listing = []
    for o in opts:  # every option is saved as an editable plan; the best one is also the draft itself
        bundle = {"floors": [{"name": f["name"], "entry": f["entry"], "plan": f["plan"].to_dict(), "origin": list(f["origin"])} for f in o["floors"]],
                  "stair": o["stair"], "terraces": o["terraces"], "facing": facing, "version": 1, "log": [], "brief": brief, "option": o["key"]}
        if prog.get("plot_mm"):  # roadmap: a house on its plot gets its site (boundary, gates, drive, steps): site.py
            bundle["site"] = {"plot_mm": prog["plot_mm"]}
        folder = os.path.join(out_dir, "options", o["key"])
        paths = plan_edit.save(bundle, folder)
        with open(paths["svg"], encoding="utf-8") as f:
            svg_text = f.read()
        listing.append({"key": o["key"], "title": o["title"], "folder": folder, "svg": paths["svg"], "svg_text": svg_text,
                        "dump_path": paths["dump_path"], "profile_path": paths["profile_path"], "floors": len(o["floors"])} | o["assess"])
        if o is opts[0]:
            main = plan_edit.save(bundle, out_dir)  # plan.json: the plan stays editable (plan_edit.py)
    r = opts[0]
    with open(os.path.join(out_dir, "report.json"), "w", encoding="utf-8") as f:
        json.dump({"brief": brief, "programme": prog, "report": r["report"], "options": listing}, f, indent=1)
    design = concepts.apply(brief["concept"]) if brief.get("concept") in concepts.CONCEPTS else None
    checks = [{"check": (n if k == 0 else f"{f['name']}: {n}"), "pass": ok, "detail": d}
              for k, f in enumerate(r["floors"]) for n, ok, d in f["plan"].checks(f["entry"])]
    report = dict(r["report"], checks_passed=sum(c["pass"] for c in checks), checks=len(checks))
    return {"dump_path": main["dump_path"], "profile_path": main["profile_path"], "design": design, "programme": prog,
            "report": report, "checks": checks, "folder": out_dir, "svg": main["svg"], "options": listing,
            "recommended": r["key"], "facing": facing}
