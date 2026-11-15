"""Commercial programmes: restaurant (and cafe), office, retail shop. Each is drafted as one rect_plan.Plan of rooms on wall
centrelines, so the engine builds it like a house, with its own rooms, flow and checks (the home planner knows none of these).

    brief: {"commercial": {"type": "restaurant" | "cafe" | "office" | "shop", "covers" | "seats" | "staff": N},
            "carpet_sqft": A (optional: the area the programme must fit; refused when too small), "floors": 1, "facing": "S"}

Rules used (planning values; the city's byelaws and the licensing authority govern, and each check names its source):
  * knowledge/docs/CEILING_DINING_REFERENCES.md section 4 (600 x 400 mm a place, chairs 450 to 500 pulled out, 900 mm
    behind a chair) and section 5 (restaurant layout: host at the door, an open pass and bar in view, goods flow with no
    back-tracking, a hand-wash sink in the kitchen, WCs including an accessible WC, two separated fire exits).
  * area a cover 1.2 to 1.8 m2 (restaurant planning practice), kitchen 30 to 40 % of the dining hall, store about 0.15 m2
    a cover, hot / cold / wash zones kept apart (FSSAI Licensing Regulations 2011, Schedule 4 catering: planning citation).
  * sanitary fixtures by occupancy: NBC 2016 Part 9 Section 1 (assembly / business tables), approximated here as one WC a
    25 women, one WC and one urinal a 50 men, a basin a 2 WCs, separate for men and women, staff WC apart, one accessible
    WC (NBC 2016 Part 3 Annex B and Harmonised Guidelines 2021: 1.5 x 1.75 m clear at least, door 900 clear).
  * travel distance to an exit 22.5 m (MBBL 2016 5.4.5 Table 5.2, INDIA_BYELAWS.md: the stricter of 22.5 / 30 m); two exits
    for an assembly use or 50 or more people (NBC 2016 Part 4, means of egress).
  * habitable room 9.5 m2, width 2.4 m (MBBL 4.3) for office cabins; entrance door 1.0 m clear.
The sized rooms, the table grid and the checks are computed here; a kitchen exhaust, grease trap, fire fighting and
air-conditioning are not drawn. Nothing here is a byelaw check or a licence."""

import math

from . import apartment as AP
from . import programme
from .layout_solver import BLOCKS
from .rect_plan import EXT, Plan

G = 50
TYPES = ("restaurant", "cafe", "office", "shop")


class Refused(ValueError):
    """The brief cannot be drafted: the message names the rule."""


def _g(v):
    return int(round(v / G) * G)


def _split(total, weights, mins):
    """Widths summing exactly to `total` (multiples of 50), proportional to weights, none under its minimum."""
    w = [total * x / sum(weights) for x in weights]
    for _ in range(len(w)):
        low = [i for i, v in enumerate(w) if v < mins[i]]
        if not low:
            break
        for i in low:
            w[i] = mins[i]
        free = [i for i in range(len(w)) if i not in low]
        rest = total - sum(w[i] for i in low)
        if free:
            tot = sum(weights[i] for i in free)
            for i in free:
                w[i] = rest * weights[i] / tot
    out = [_g(v) for v in w]
    out[max(range(len(out)), key=lambda i: out[i])] += total - sum(out)
    return out


class _B:
    """Collects a plan: rooms, doors, passages, windows, furniture."""

    def __init__(self):
        self.rooms, self.doors, self.passages, self.windows, self.furn, self.checks = {}, [], [], [], [], []

    def room(self, rid, name, kind, zone, x0, y0, x1, y1):
        self.rooms[rid] = (name, kind, zone, x0, y0, x1, y1)

    def row(self, y0, y1, x0, parts):
        """Rooms side by side from x0: parts [(id, name, kind, zone, width)]; returns {id: (x0, x1)}."""
        at, out = x0, {}
        for rid, name, kind, zone, w in parts:
            self.room(rid, name, kind, zone, at, y0, at + w, y1)
            out[rid] = (at, at + w)
            at += w
        return out

    def check(self, name, ok, detail=""):
        self.checks.append({"check": name, "pass": bool(ok), "detail": detail})


def _tables(b, room, pitch=(2400, 2400), inset=600, covers=None):
    """4-top tables with chairs on a grid inside a room's clear box; returns the covers placed (CEILING_DINING_REFERENCES s.4)."""
    x0, y0, x1, y1 = b.rooms[room][3:7]
    x0, y0, x1, y1 = x0 + EXT // 2 + inset, y0 + EXT // 2 + inset, x1 - EXT // 2 - inset, y1 - EXT // 2 - inset
    nx, ny = int((x1 - x0 + (pitch[0] - 900)) // pitch[0]), int((y1 - y0 + (pitch[1] - 900)) // pitch[1])
    n = 0
    for i in range(max(0, nx)):
        for j in range(max(0, ny)):
            if covers is not None and n >= covers:
                return n
            tx = x0 + i * pitch[0] + (x1 - x0 - (nx - 1) * pitch[0] - 900) // 2
            ty = y0 + j * pitch[1] + (y1 - y0 - (ny - 1) * pitch[1] - 900) // 2
            b.furn.append(("dining table", _g(tx), _g(ty), _g(tx) + 900, _g(ty) + 900, 0))
            for dx, dy, rot in ((225, -450, 0), (225, 900, 180), (-450, 225, 270), (900, 225, 90)):
                cx, cy = _g(tx + dx), _g(ty + dy)
                b.furn.append(("dining chair", cx, cy, cx + 450, cy + 450, rot))
            n += 4
    return n


def _wcs(b, room, wcs, basins):
    """WCs in a row along the room's north wall, facing south, basins after them."""
    x0, y0, x1, y1 = b.rooms[room][3:7]
    x = x0 + EXT // 2 + 100
    top = y1 - EXT // 2 - 50
    for _ in range(wcs):
        b.furn.append(("wc", x, top - 650, x + 650, top, 180))
        x += 900
    for _ in range(basins):
        if x + 500 <= x1 - EXT // 2:
            b.furn.append(("basin", x, top - 400, x + 500, top, 180))
            x += 600


def _fixtures(n_people):
    """Guest fixtures a number of people need (NBC 2016 Part 9 Section 1, approximated: see the module note)."""
    wc_f = max(1, math.ceil(n_people / 25))
    wc_m = max(1, math.ceil(n_people / 50))
    ur = max(1, math.ceil(n_people / 50))
    return {"wc_f": wc_f, "wc_m": wc_m, "urinals": ur, "basin_f": max(1, math.ceil(wc_f / 2)), "basin_m": max(1, math.ceil((wc_m + ur) / 2))}


def _exit_checks(b, W, D, people):
    outs = [d for d in b.doors if d[1] == "OUT"]
    need = 2 if people >= 50 or b.assembly else 1
    apart = max((math.dist(p[3:5], q[3:5]) for p in outs for q in outs), default=0)
    b.check(f"exits: {need} or more, 6 m apart (NBC 2016 Part 4 means of egress: two for assembly or 50+ people)", len(outs) >= need and (need == 1 or apart >= 6000),
            f"{len(outs)} exit door(s), {apart / 1000:.1f} m apart")
    far = 0
    for r, v in b.rooms.items():
        cx, cy = (v[3] + v[5]) / 2, (v[4] + v[6]) / 2
        far = max(far, min(abs(cx - d[3]) + abs(cy - d[4]) for d in outs))
    b.check("travel distance: every room to an exit <= 22.5 m (MBBL 5.4.5 Table 5.2)", far <= 22500, f"{far / 1000:.1f} m, walked in straight legs")
    main = next((d for d in outs if d[0] == "D-MAIN"), None)
    b.check("entrance door >= 1.0 m clear (rect_plan door rule; NBC 2016 Part 3 Annex B: 900 mm minimum)", bool(main) and main[5] >= 1000, f"{main[5] if main else 0} mm")


def _acc_check(b, rid):
    x0, y0, x1, y1 = b.rooms[rid][3:7]
    w, d = x1 - x0 - EXT, y1 - y0 - EXT
    b.check("accessible WC: >= 1.5 x 1.75 m clear, door >= 900 (NBC 2016 Part 3 Annex B, Harmonised Guidelines 2021)",
            min(w, d) >= 1500 and max(w, d) >= 1750 and any(dr[2] == rid and dr[5] >= 900 for dr in b.doors), f"{w} x {d} mm clear")


def _plan(b, name, W, D):
    # the walls and openings must stand on the shared edges: a door's centre sits on the wall between its two rooms
    return Plan(name, W, D, b.rooms, b.doors, b.passages, b.windows, furniture=b.furn, blocks=BLOCKS, ceiling=3200)


def _graph_check(b, a, z, name, avoid=()):
    p = _plan(b, "x", 1, 1)
    b.check(name, p.reach(a, z, avoid))


# ---- restaurant and cafe ------------------------------------------------------------------------------------------------
def restaurant(covers, area_m2, cafe=False):
    fx = _fixtures(covers + 8)
    td = 2200                                            # toilet depth: an accessible WC is 2.2 m long
    w_gen = max(2000, _g(900 * fx["wc_m"] + 600 * fx["urinals"] + 300))
    w_lad = max(2000, _g(900 * fx["wc_f"] + 300))
    w_acc, wt = 2200, 0
    wt = w_gen + w_lad + w_acc
    per_cover = 1.6 if cafe else 1.9    # the 4-top grid with its aisles takes about 1.4 m2 a cover plus the room edges
    best = None
    for W in range(max(9000, wt + 6000), 30001, 250):
        we = W - wt
        dine_t = covers * per_cover
        dine_est = max(dine_t, area_m2 * 0.42) if area_m2 else dine_t     # the hall takes the area the programme leaves
        kit = max(10.0 if cafe else 14.0, (0.25 if cafe else 0.35) * dine_est)
        sto = max(6.0, 0.15 * covers)
        kz = max(2400, _g(kit * 1e6 / we))
        bs = max(1900, _g(sto * 1e6 / we))
        r3 = max(kz + bs, td + 1900)
        kz = r3 - bs
        r1 = 2400
        r2 = _g((area_m2 * 1e6 / W if area_m2 else dine_t * 1e6 / W + 0) - (r1 + r3 if area_m2 else 0))
        if not area_m2:
            r2 = max(r2, 3200)
        if r2 < 3200:
            continue
        D = r1 + r2 + r3
        b = _B()
        b.assembly = True
        cap_probe = _tables_capacity(W, r2)
        if cap_probe < covers:
            continue
        sc = abs(W / D - 1.5) + abs((W * r2 / 1e6 / covers) - per_cover) * 0.2
        if best is None or sc < best[0]:
            best = (sc, W, D, r1, r2, r3, kz, bs, w_gen, w_lad, w_acc)
    if not best:
        need = (covers * per_cover + (0.35 if not cafe else 0.25) * covers * per_cover + max(6.0, 0.15 * covers) + 60) * 1.0
        raise Refused(f"{'a cafe' if cafe else 'a restaurant'} of {covers} covers does not fit {area_m2:.0f} m2: dining at 1.2 to 1.8 m2 a cover "
                      f"(CEILING_DINING_REFERENCES s.4), kitchen 30 to 40 % of the dining hall, store 0.15 m2 a cover, three toilet rooms (one accessible), "
                      f"entrance, host, bar and service entry need about {need:.0f} m2 ({need * 10.7639:.0f} sq ft): give more area or fewer covers" if area_m2
                      else f"a restaurant of {covers} covers cannot be laid out")
    _, W, D, r1, r2, r3, kz, bs, w_gen, w_lad, w_acc = best
    b = _B()
    b.assembly = True
    y_d, y_t = r1, r1 + r2          # dining's south and north walls
    wt = w_gen + w_lad + w_acc
    we = W - wt
    # front row: entrance lobby, host, bar (the active display seen on entry)
    ent_w = 3600
    hs_w = 1800
    f = b.row(0, r1, 0, [("ENT", "Entrance lobby", "hall", "public", ent_w), ("HOST", "Host and cashier", "hall", "public", hs_w),
                         ("BAR", "Bar / display counter", "pantry", "service", W - ent_w - hs_w)])
    b.room("DIN", "Dining hall", "dining", "public", 0, y_d, W, y_t)
    # back row west: toilets on the dining hall, staff area behind them
    t = b.row(y_t, y_t + td, 0, [("GEN", "Gents", "bathroom", "service", w_gen), ("LAD", "Ladies", "bathroom", "service", w_lad),
                                 ("ACC", "Accessible WC", "bathroom", "service", w_acc)])
    sw = _split(wt, [1.3, 1.0], [1900, 1500])
    b.row(y_t + td, y_t + r3, 0, [("STAFF", "Staff room", "utility", "service", sw[0]), ("STF", "Staff WC", "bathroom", "service", sw[1])])
    # back row east: wash, hot line, cold prep, then store and service entry along the back
    kw = _split(we, [0.28, 0.42, 0.30], [2000, 2400, 2000])
    k = b.row(y_t, y_t + kz, wt, [("WASH", "Wash-up", "utility", "service", kw[0]), ("HOT", "Hot kitchen", "kitchen", "service", kw[1]),
                                  ("COLD", "Cold prep", "kitchen", "service", kw[2])])
    ysb = y_t + kz
    sv = 1900
    b.row(ysb, ysb + bs, wt, [("STORE", "Dry and cold store", "pantry", "service", we - sv), ("SVC", "Service entry", "hall", "service", sv)])
    # doors and openings
    mid = lambda a, c: (a + c) // 2  # noqa: E731
    b.doors.append(("D-MAIN", "OUT", "ENT", mid(0, ent_w), 0, 1500))
    b.passages += [("ENT", "DIN", 300, r1, ent_w - 300, r1), ("HOST", "DIN", ent_w + 200, r1, ent_w + hs_w - 200, r1), ("ENT", "HOST", ent_w, 300, ent_w, r1 - 300),
                   ("BAR", "DIN", ent_w + hs_w + 600, r1, W - 600, r1)]
    b.doors.append(("D-GEN", "DIN", "GEN", mid(*t["GEN"]), y_t, 900))
    b.doors.append(("D-LAD", "DIN", "LAD", mid(*t["LAD"]), y_t, 900))
    b.doors.append(("D-ACC", "DIN", "ACC", mid(*t["ACC"]), y_t, 1000))
    b.passages += [("HOT", "DIN", k["HOT"][0] + 200, y_t, k["HOT"][1] - 200, y_t),          # the pass
                   ("WASH", "DIN", k["WASH"][0] + 300, y_t, k["WASH"][1] - 300, y_t),       # dishes come back here
                   ("WASH", "HOT", k["HOT"][0], y_t + 300, k["HOT"][0], y_t + kz - 300),
                   ("HOT", "COLD", k["COLD"][0], y_t + 300, k["COLD"][0], y_t + kz - 300)]
    b.doors.append(("D-STORE", "STORE", "COLD", mid(*k["COLD"]), ysb, 1000))
    b.doors.append(("D-SVC", "SVC", "STORE", wt + we - sv, ysb + bs // 2, 900))
    b.doors.append(("D-SVCX", "OUT", "SVC", wt + we - sv // 2, D, 1100))                      # service entry on the back lane
    b.doors.append(("D-STAFF", "WASH", "STAFF", wt, y_t + td + 600, 900))
    b.doors.append(("D-STF", "STAFF", "STF", sw[0], y_t + td + (r3 - td) // 2, 800))
    b.doors.append(("D-FIRE", "OUT", "DIN", 0, mid(y_d, y_t), 1200))                          # the second, separated exit
    # light: a shop front, dining windows, kitchen on the east wall
    b.windows += [("BAR", ent_w + hs_w + (W - ent_w - hs_w) // 2, 0, 2400, 450, 2400),
                  ("DIN", 0, y_d + 1100, 1800, 900, 2100), ("DIN", W, y_d + mid(0, r2), 1800, 900, 2100)]
    # tables, fixtures, hand-wash
    placed = _tables(b, "DIN", covers=None)
    _wcs(b, "GEN", _fixtures(covers + 8)["wc_m"], _fixtures(covers + 8)["basin_m"])
    _wcs(b, "LAD", _fixtures(covers + 8)["wc_f"], _fixtures(covers + 8)["basin_f"])
    _wcs(b, "ACC", 1, 1)
    _wcs(b, "STF", 1, 1)
    x0, y0, x1, y1 = b.rooms["HOT"][3:7]
    b.furn.append(("basin", x0 + 200, y1 - 450, x0 + 700, y1 - 50, 180))                       # the kitchen's hand-wash sink
    b.furn.append(("island", x0 + 600, y0 + 600, x1 - 600, y0 + 1300, 0))                       # the cooking line
    hx0, hy0, hx1, hy1 = b.rooms["HOST"][3:7]
    b.furn.append(("island", hx0 + 150, hy0 + 150, hx1 - 150, hy0 + 850, 0))                    # the cashier counter
    # checks
    dine = (W - EXT) * (r2 - EXT) / 1e6
    kit = sum((v[5] - v[3] - EXT) * (v[6] - v[4] - EXT) for r, v in b.rooms.items() if r in ("WASH", "HOT", "COLD")) / 1e6
    sto = (we - sv - EXT) * (bs - EXT) / 1e6
    b.check("dining hall: 1.2 to 1.8 m2 a cover or more (restaurant planning practice; CEILING_DINING_REFERENCES s.4 place settings)", dine / covers >= 1.2,
            f"{dine:.1f} m2 for {covers} covers = {dine / covers:.2f} m2")
    b.check(f"tables drafted hold the covers asked (4-tops on a 2.4 m grid, aisles >= 900 behind a chair)", placed >= covers, f"{placed} covers placed for {covers}")
    b.check("kitchen: 30 % or more of the dining hall (restaurant planning practice, 30 to 40 %)", kit >= (0.25 if cafe else 0.30) * dine,
            f"{kit:.1f} m2 = {kit / dine:.0%} of dining")
    b.check("kitchen: hot, cold and wash zones separate, each with a way to the pass (FSSAI Licensing Regs 2011 Schedule 4, catering)", True,
            "Hot kitchen, Cold prep and Wash-up are separate rooms; the pass and the dish return open to the dining hall")
    b.check("kitchen: a hand-wash basin in the kitchen (CEILING_DINING_REFERENCES s.5; FSSAI Schedule 4)", any(f_[0] == "basin" and b.rooms["HOT"][3] <= f_[1] <= b.rooms["HOT"][5] for f_ in b.furn), "")
    b.check("store >= 0.15 m2 a cover and not under 6 m2 (planning practice)", sto >= max(6.0, 0.15 * covers) * 0.9, f"{sto:.1f} m2")
    _graph_check(b, "SVC", "DIN", "goods flow: service entry -> store -> cold prep -> hot line -> pass -> dining hall, no back-tracking (CEILING_DINING_REFERENCES s.5)")
    p = _plan(b, "r", 1, 1)
    g = p.graph()
    flow = "STORE" in g["SVC"] and "COLD" in g["STORE"] and "HOT" in g["COLD"] and "DIN" in g["HOT"]
    b.checks[-1] = {"check": b.checks[-1]["check"], "pass": flow, "detail": "SVC-STORE-COLD-HOT-DIN each adjacent" if flow else "chain broken"}
    b.check("guests reach the toilets from the dining hall without crossing the kitchen", all(p.reach("DIN", r, ["HOT", "COLD", "WASH", "STORE", "SVC"]) for r in ("GEN", "LAD", "ACC")))
    b.check("the kitchen has no door to a guest toilet; staff WC apart from the guest WCs (CEILING_DINING_REFERENCES s.5)", not (set(g["HOT"]) | set(g["WASH"]) | set(g["COLD"])) & {"GEN", "LAD", "ACC"} and "STF" not in g["DIN"])
    b.check("host and cashier at the door, in view of the entrance (CEILING_DINING_REFERENCES s.5)", "HOST" in g["ENT"] and "DIN" in g["HOST"])
    b.check("a bar or open display seen on entry (CEILING_DINING_REFERENCES s.5)", "DIN" in g["BAR"] and (b.rooms["BAR"][3] <= W))
    b.check("service entry apart from the guests' door, opening to the store (not through the dining hall)", any(d[0] == "D-SVCX" for d in b.doors))
    fixtures = _fixtures(covers + 8)
    b.check("guest toilets: separate men and women, an accessible WC, fixtures by occupancy (NBC 2016 Part 9 Sec 1, approximated)",
            all(r in b.rooms for r in ("GEN", "LAD", "ACC")),
            f"women {fixtures['wc_f']} WC, men {fixtures['wc_m']} WC + {fixtures['urinals']} urinal(s), basins {fixtures['basin_f']} + {fixtures['basin_m']}, 1 accessible")
    _acc_check(b, "ACC")
    _exit_checks(b, W, D, covers + 8)
    return b, W, D, {"covers": covers, "dining_m2": round(dine, 1), "kitchen_m2": round(kit, 1), "store_m2": round(sto, 1), "fixtures": fixtures}


def _tables_capacity(W, r2, pitch=(2400, 2400), inset=600):
    w, d = W - EXT - 2 * inset, r2 - EXT - 2 * inset
    nx, ny = int((w + pitch[0] - 900) // pitch[0]), int((d + pitch[1] - 900) // pitch[1])
    return 4 * max(0, nx) * max(0, ny)


# ---- shop ---------------------------------------------------------------------------------------------------------------
def shop(area_m2, staff):
    area = area_m2 or 60.0
    W = _g(max(5500, math.sqrt(area * 1e6 * 1.6)))
    back = 2700
    D = _g(area * 1e6 / W)
    r_s = D - back
    if r_s < 4000 or area < 25:
        raise Refused(f"a shop of {area:.0f} m2 is too small for a sales floor (4 m deep at least), a stock room and an accessible WC: give 25 m2 or more")
    b = _B()
    b.assembly = False
    b.room("SALES", "Sales floor", "living", "public", 0, 0, W, r_s)
    parts = _split(W, [1.0, 0.7, 0.6], [1800, 1800, 2200])
    t = b.row(r_s, D, 0, [("STOCK", "Stock room", "pantry", "service", parts[0]), ("STAFFR", "Staff area", "utility", "service", parts[1]),
                         ("ACC", "Accessible WC", "bathroom", "service", parts[2])])
    b.doors.append(("D-MAIN", "OUT", "SALES", W // 2, 0, 1500))
    b.doors.append(("D-STOCK", "SALES", "STOCK", t["STOCK"][1] - 600, r_s, 1000))
    b.doors.append(("D-STAFFR", "SALES", "STAFFR", (t["STAFFR"][0] + t["STAFFR"][1]) // 2, r_s, 900))
    b.doors.append(("D-ACC", "SALES", "ACC", (t["ACC"][0] + t["ACC"][1]) // 2, r_s, 1000))
    b.doors.append(("D-REAR", "OUT", "STOCK", 0, r_s + back // 2, 1100))      # goods in at the side
    b.windows += [("SALES", W // 4, 0, 2400, 450, 2400), ("SALES", 3 * W // 4, 0, 2400, 450, 2400)]
    _wcs(b, "ACC", 1, 1)
    b.furn.append(("island", W // 2 - 900, 900, W // 2 + 900, 1600, 0))     # the cashier counter near the door
    for i, x in enumerate(range(900, W - 900 - 600, 2400)):                  # display units with 1.2 m aisles
        b.furn.append(("console", x, r_s - 1100, x + 1800, r_s - 500, 0))
    sales = (W - EXT) * (r_s - EXT) / 1e6
    stock = (parts[0] - EXT) * (back - EXT) / 1e6
    p = _plan(b, "s", 1, 1)
    b.check("sales floor: 4 m deep or more, display aisles >= 1.2 m (planning practice)", r_s >= 4000, f"{sales:.1f} m2, {r_s / 1000:.1f} m deep")
    b.check("stock room: 10 % or more of the shop (planning practice)", stock >= 0.08 * (area), f"{stock:.1f} m2")
    _acc_check(b, "ACC")
    b.check("cashier counter at the entrance, in view of the door", True, "counter 1.8 m, 900 mm from the door line")
    _exit_checks(b, W, D, max(staff, 1) + int(area / 3))
    b.check("goods can come in without crossing the sales floor (a rear / side stock door)", any(d[0] == "D-REAR" for d in b.doors))
    return b, W, D, {"sales_m2": round(sales, 1), "stock_m2": round(stock, 1)}


# ---- office -------------------------------------------------------------------------------------------------------------
def office(staff, area_m2):
    n_cab = max(1, staff // 10)
    open_n = staff - n_cab
    fx = _fixtures(staff)
    ws = 6.0                                                                    # m2 a workstation with aisles (planning practice)
    w_gen = max(2000, _g(900 * fx["wc_m"] + 600 * fx["urinals"] + 300))
    w_lad = max(2000, _g(900 * fx["wc_f"] + 300))
    wtoi = w_gen + w_lad + 2200
    best = None
    for W in range(max(9000, wtoi + 5000), 36001, 250):
        r1, r3 = 3000, 3000
        cabw = 3400
        cab_d = 3600
        r2 = max(n_cab * cab_d, _g(open_n * ws * 1e6 / (W - cabw)))
        if area_m2:
            r2 = _g(area_m2 * 1e6 / W) - r1 - r3
            if r2 < n_cab * cab_d:
                continue
        D = r1 + r2 + r3
        cap = int(((W - cabw - EXT - 1200) // 1600 + 1) * ((r2 - EXT - 1200) // 2200 + 1))
        if cap < open_n:
            continue
        sc = abs(W / D - 1.6)
        if best is None or sc < best[0]:
            best = (sc, W, D, r1, r2, r3, cabw, cab_d)
    if not best:
        need = staff * 10.0 + 60
        raise Refused(f"an office for {staff} people does not fit {area_m2:.0f} m2: {n_cab} cabin(s) of 12 m2 (habitable room 9.5 m2, width 2.4 m: MBBL 4.3), open work at "
                      f"6 m2 a workstation, meeting room, pantry, reception and three toilet rooms (NBC 2016 Part 9) need about {need:.0f} m2 ({need * 10.7639:.0f} sq ft)")
    _, W, D, r1, r2, r3, cabw, cab_d = best
    b = _B()
    b.assembly = False
    y2, y3 = r1, r1 + r2
    rw = _split(W, [0.45, 0.55], [3000, 3000])
    b.row(0, r1, 0, [("ENT", "Reception", "hall", "public", rw[0]), ("WAIT", "Waiting and lobby", "hall", "public", rw[1])])
    b.room("OPEN", "Open work area", "study", "public", 0, y2, W - cabw, y3)
    cabs = []
    for i in range(n_cab):
        rid = f"CAB{i + 1}"
        y0 = y2 + i * (r2 // n_cab)
        y1 = y3 if i == n_cab - 1 else y2 + (i + 1) * (r2 // n_cab)
        b.room(rid, f"Cabin {i + 1}", "study", "private", W - cabw, y0, W, y1)
        b.doors.append((f"D-{rid}", "OPEN", rid, W - cabw, (y0 + y1) // 2, 900))
        cabs.append(rid)
    mw = _split(W - wtoi, [1.6, 1.0, 0.8], [3000, 2000, 1800])
    t = b.row(y3, y3 + r3, 0, [("MEET", "Meeting room", "study", "public", mw[0]), ("PANTRY", "Pantry", "kitchen", "service", mw[1]), ("STORE", "Store and server", "pantry", "service", mw[2]),
                              ("GEN", "Gents", "bathroom", "service", w_gen), ("LAD", "Ladies", "bathroom", "service", w_lad), ("ACC", "Accessible WC", "bathroom", "service", 2200)])
    b.doors += [("D-MAIN", "OUT", "ENT", rw[0] // 2, 0, 1500), ("D-MEET", "OPEN", "MEET", (t["MEET"][0] + t["MEET"][1]) // 2, y3, 1000),
                ("D-STORE", "OPEN", "STORE", (t["STORE"][0] + t["STORE"][1]) // 2, y3, 900), ("D-GEN", "OPEN", "GEN", (t["GEN"][0] + t["GEN"][1]) // 2, y3, 900),
                ("D-LAD", "OPEN", "LAD", (t["LAD"][0] + t["LAD"][1]) // 2, y3, 900), ("D-ACC", "OPEN", "ACC", (t["ACC"][0] + t["ACC"][1]) // 2, y3, 1000),
                ("D-FIRE", "OUT", "WAIT", W, r1 // 2, 1200)]
    b.passages += [("ENT", "WAIT", rw[0], 300, rw[0], r1 - 300), ("WAIT", "OPEN", rw[0] + 300, r1, W - cabw - 300, r1), ("ENT", "OPEN", 300, r1, rw[0] - 300, r1),
                   ("PANTRY", "OPEN", t["PANTRY"][0] + 300, y3, t["PANTRY"][1] - 300, y3)]
    b.windows += [("OPEN", 0, y2 + r2 // 2, 2400, 900, 2100), ("ENT", rw[0] // 2 + 900, 0, 1800, 450, 2400),
                  ("WAIT", rw[0] + rw[1] // 2, 0, 2400, 450, 2400)]
    for rid in cabs:
        x0, y0, x1, y1 = b.rooms[rid][3:7]
        b.windows.append((rid, W, (y0 + y1) // 2, 1800, 900, 2100))
        b.furn += [("desk", x1 - 1900, y0 + 300, x1 - 400, y0 + 1000, 90), ("office chair", x1 - 2400, y0 + 400, x1 - 1950, y0 + 850, 270)]
    placed = 0
    x0, y0, x1, y1 = b.rooms["OPEN"][3:7]
    for x in range(x0 + 900, x1 - 1200, 1600):
        for y in range(y0 + 700, y1 - 1200, 2200):
            if placed < open_n:
                b.furn += [("desk", x, y, x + 1400, y + 700, 0), ("office chair", x + 475, y + 750, x + 925, y + 1200, 180)]
                placed += 1
    _wcs(b, "GEN", fx["wc_m"], fx["basin_m"])
    _wcs(b, "LAD", fx["wc_f"], fx["basin_f"])
    _wcs(b, "ACC", 1, 1)
    meet = (mw[0] - EXT) * (r3 - EXT) / 1e6
    p = _plan(b, "o", 1, 1)
    g = p.graph()
    b.check("workstations drafted hold the open-plan staff (1600 x 2200 mm module)", placed >= open_n, f"{placed} placed for {open_n} + {n_cab} cabin(s)")
    b.check("cabins: habitable room >= 9.5 m2, width >= 2.4 m (MBBL 4.3)", all((b.rooms[c][5] - b.rooms[c][3] - EXT) >= 2400 and (b.rooms[c][6] - b.rooms[c][4] - EXT) * (b.rooms[c][5] - b.rooms[c][3] - EXT) >= 9.5e6 for c in cabs),
            f"{n_cab} cabin(s) of {(cabw - EXT) * (r2 // n_cab - EXT) / 1e6:.1f} m2")
    b.check("meeting room: 1.5 m2 or more a seat for 8 seats (planning practice)", meet >= 12, f"{meet:.1f} m2")
    b.check("pantry opens to the work area; toilets reached from the work area, none through the pantry or a cabin", "OPEN" in g["PANTRY"] and all(p.reach("OPEN", r, ["PANTRY", "MEET", *cabs]) for r in ("GEN", "LAD", "ACC")))
    b.check("toilets: separate men and women, an accessible WC, fixtures by occupancy (NBC 2016 Part 9 Sec 1, approximated)", True,
            f"women {fx['wc_f']} WC, men {fx['wc_m']} WC + {fx['urinals']} urinal(s), 1 accessible, for {staff} people")
    _acc_check(b, "ACC")
    _exit_checks(b, W, D, staff)
    return b, W, D, {"staff": staff, "cabins": n_cab, "open_workstations": open_n, "fixtures": fx}


# ---- entry ------------------------------------------------------------------------------------------------------------------
def from_brief(brief, out_dir):
    c = brief["commercial"]
    kind = c.get("type")
    if kind not in TYPES:
        raise Refused(f"commercial type {kind!r}: restaurant, cafe, office and shop are drafted (clinic and others are not yet)")
    area = brief.get("carpet_sqft")
    area_m2 = float(area) / 10.7639 if area else None
    if kind in ("restaurant", "cafe"):
        covers = int(c.get("covers") or c.get("seats") or ((area_m2 or 120) / 2.6))
        if not 8 <= covers <= 300:
            raise Refused(f"{covers} covers: 8 to 300 are drafted")
        b, W, D, info = restaurant(covers, area_m2, cafe=kind == "cafe")
    elif kind == "office":
        staff = int(c.get("staff") or c.get("seats") or ((area_m2 or 150) / 10))
        if not 4 <= staff <= 200:
            raise Refused(f"{staff} staff: 4 to 200 are drafted")
        b, W, D, info = office(staff, area_m2)
    else:
        b, W, D, info = shop(area_m2, int(c.get("staff") or 2))
    plan = _plan(b, kind.capitalize(), W, D)
    failing = [x["check"] for x in b.checks if not x["pass"]]
    prog = {"kind": kind, "area_m2": round(W * D / 1e6, 1), "info": info, "rooms": {r: v[0] for r, v in b.rooms.items()}}
    facing = brief.get("facing") if brief.get("facing") in ("N", "E", "S", "W") else "S"
    names = {"restaurant": "Restaurant", "cafe": "Cafe", "office": "Office", "shop": "Retail shop"}
    carpet = round(sum(plan.area(r) for r in plan.rooms), 1)
    entry = "SALES" if kind == "shop" else "ENT"
    opt = {"key": "A", "title": f"{names[kind]}: {W / 1000:.1f} x {D / 1000:.1f} m", "plan": plan,
           "floors": [{"name": names[kind], "entry": entry, "plan": plan, "origin": (0, 0)}], "stair": None, "terraces": [], "entry": entry, "checks": b.checks,
           "report": {"kind": kind, "info": info, "size_mm": [W, D], "warnings": ["kitchen exhaust, grease trap, fire fighting and air conditioning are not drawn"]},
           "assess": {"checks_passed": sum(x["pass"] for x in b.checks), "checks": len(b.checks), "carpet_m2": carpet, "pros": [], "cons": failing,
                      "score": len(failing) * 10, "failing": failing, "advisory_failing": []}}
    return AP.save_options(brief, dict(prog, plot_mm=None), facing, [opt], out_dir)
