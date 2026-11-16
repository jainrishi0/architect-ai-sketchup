"""CI-001 Phase 2: the rebuilt planner. A room programme -> genuinely different single-floor plans, each sized from the
programme with no room stretched to fill a band (docs/CI001_ROOT_CAUSES.md, faults P1-P5 and G1-G5).

    options(prog, facing="S") -> [{key, title, plan, floors, entry, report, assess}]  (best first)
    solve(prog) -> {plan, entry, checks, report, upper, stair}  (the best alternative; layout_solver.solve's shape)

How a plan is made:

1. **Every room keeps its programme area.** A plan is a guillotine tree of rooms (H: side by side, V: front to rear);
   a rectangle is split between its children in proportion to their areas, so no room is ever stretched to the depth
   of a band (G1-G4). The footprint is the sum of the rooms, never a parti's need.
2. **Zoning comes first.** The tree is built from zones: the public block (living, dining, foyer, pooja and the
   service block: kitchen, utility, pantry, staff), and the private block, where every bedroom suite and every room
   off the bedroom lobby touches one short lobby (PLAN_TYPE_STUDY.md: "bedrooms off one short lobby"). The lobby is
   sized to 1.2 m (1.05 m clear) by its own length, so circulation is measured, not fixed (P4).
3. **A deterministic search** (a seeded random start and hill-climbing) explores the block trees, the footprint's
   proportion and three arrangements: public block beside the bedrooms, public front / bedrooms rear, and split
   bedrooms (the master apart). Hard rules reject a candidate: the foyer opens to the living room, the dining room and
   the lobby; every bedroom opens off the lobby; the kitchen off the dining room; the living room is on the prime
   facade; every habitable room has an outer wall. Soft costs rank the rest: proportion against the 825-flat medians
   (plan_quality), minimum widths, circulation share, wet-room grouping, the master on the prime facade.
4. **The best plan of each arrangement** is drawn in full (doors, open ways, windows sized by _daylight, sanitary
   fixtures, furniture, a structural grid), checked by Plan.checks and measured by plan_quality: the alternatives are
   different arrangements, not mirror images (P2).

Kept as it was: layout_solver.py (the baseline), the plan editor and the builders; this module outputs the same Plan.
Not covered yet (falls back to layout_solver): multi-storey programmes (stair, lift, family lounge).
"""

import math
import random

from . import layout_solver as S
from . import plan_quality as Q
from .plan_edit import SIZES, WALL_ROT, Refuse, _against, _clear_of_doors, furnish, op_furniture, window_side
from .rect_plan import NBC_MIN, Plan

OUTSIDE = 225  # a plan line (wall centre) to the house's outer face as cad_house builds it (measured: a 6900 plan, 7350 footprint)

G = 50
LOB_W = 1200  # the lobby's centreline width: 1.05 m clear (NBC 1.0 m)
WALL = 170  # centreline less clear, on average (150 inner / 230 outer walls, half each side)
g = S.g


class Unsupported(ValueError):
    """A programme this planner does not draw yet (the caller falls back to layout_solver)."""


# ---- the programme as leaves, blocks and rules ---------------------------------------------------------------------

KEYS = {"Foyer": "FOY", "Living room": "LIV", "Dining": "DIN", "Kitchen": "KIT", "Utility": "UTL", "Pantry": "PAN",
        "Staff room": "STF", "Staff WC": "SWC", "Powder room": "PWD", "Pooja": "POO", "Study": "STU", "Home theatre": "THR"}
OFF_LOBBY = ("PWD", "STU", "THR")  # rooms that open off the bedroom lobby (a powder room for guests, near the foyer)
SERVICE = ("UTL", "PAN", "STF", "SWC")


def _spec(prog):
    floors = int(prog.get("floors") or 1)
    if floors > 2:
        raise Unsupported("more than two storeys")
    leaves, suites, extras, lob_extras, svc = {}, [], [], [], []
    lounge = "Family lounge"
    names = {r["name"] for r in prog["rooms"]}

    def leaf(key, r, kind=None, zone=None):
        a = r["area_m2"] * 1e6
        leaves[key] = {"name": r["name"], "kind": kind or r["type"], "zone": zone or r["zone"], "net": a,
                       "area": (math.sqrt(a) + WALL) ** 2, "min": r.get("min_width_mm") or 1200,
                       "island": "island" in (r.get("note") or "")}
    n = 1
    for r in prog["rooms"]:
        nm, t = r["name"], r["type"]
        if t in ("stair", "lift"):  # G+1: the stair (and lift) by the foyer, stacked floor to floor
            leaf("STR" if t == "stair" else "LFT", r, zone="service")  # circulation: not a public room for the privacy depth
            if t == "lift":  # reviewers: a 1.6 x 1.6 m home-lift shaft, not a 6.5 m2 room
                leaves["LFT"].update(net=1.8e6 * 1.8, area=(1800 + WALL) ** 2, min=1500)
            extras.append("STR" if t == "stair" else "LFT")
            continue
        if nm == "Family lounge":  # upstairs, over the living room
            lounge = nm
            continue
        if t == "bedroom":
            k = "M" if nm.startswith("Master") else (nm.split()[-1] if nm.split()[-1].isdigit() else str(n := n + 1))
            leaf("BR" + k, r)
            s = {"bed": "BR" + k, "dress": None, "bath": None}
            for part, pre in (("dressing", "DR"), ("bath", "BA")):
                q = next((x for x in prog["rooms"] if x["name"] == f"{nm} {part}"), None)
                if q:
                    leaf(pre + k, q)
                    s["dress" if pre == "DR" else "bath"] = pre + k
            if not s["dress"] and not prog.get("compact"):
                wa = 4.0e6 if k == "M" else 3.6e6  # reviewers: a 2.4 m (1.8 m) wardrobe run with a 900 mm aisle in front
                leaves["WR" + k] = {"name": f"{nm} wardrobe", "kind": "wardrobe", "zone": "private", "net": wa,
                                    "area": (math.sqrt(wa) + WALL) ** 2, "min": 1450, "alcove": True}
                s["dress"] = "WR" + k
            suites.append(s)
        elif nm in KEYS:
            k = KEYS[nm]
            leaf(k, r, zone="semi-private" if k == "PWD" else None)  # the powder room is on the lobby, not the foyer
            (lob_extras if k in OFF_LOBBY else svc if k in SERVICE else extras if k == "POO" else []).append(k)
        elif t in ("wardrobe",) or (t == "bathroom" and nm.endswith((" bath", " dressing")) and nm.rsplit(" ", 1)[0] in names):
            continue  # placed with its suite
        elif t == "bathroom":
            k = f"CB{len([x for x in leaves if x.startswith('CB')]) + 1}"
            leaf(k, r, zone="semi-private")
            lob_extras.append(k)
        else:
            raise Unsupported(f"a room the planner does not place yet: {nm}")
    for k in ("FOY", "LIV", "DIN", "KIT"):
        if k not in leaves:
            raise Unsupported(f"no {k}")
    suites.sort(key=lambda s: s["bed"] != "BRM")
    upper = []
    if floors == 2:  # a stacked G+1: the master and half the suites upstairs on the ground floor's walls, the rest below
        upper, suites = suites[:len(suites) // 2], suites[len(suites) // 2:]
        upper = [{"bed": leaves.pop(u["bed"])["name"], "dress": leaves.pop(u["dress"])["name"] if u["dress"] else None,
                  "bath": leaves.pop(u["bath"])["name"] if u["bath"] else None} for u in upper]
        if "STR" not in leaves:
            raise Unsupported("two storeys with no stair")
        stair_a = 2700 * 3600  # a U dogleg: two 1.2 m flights, 280 mm goings, a landing (reviewers: no 15 m2 stair hall)
        leaves["STR"].update(net=stair_a, area=(math.sqrt(stair_a) + WALL) ** 2)
        # stacked floors have one footprint: each floor takes half the brief's carpet, the ground rooms scaled to fit
        if prog.get("carpet_m2"):
            half = prog["carpet_m2"] * 1e6 / 2
            fixed = sum(leaves[k]["net"] for k in ("STR", "LFT") if k in leaves)
            rest = sum(v["net"] for k, v in leaves.items() if k not in ("STR", "LFT"))
            f_ = max(0.6, min(1.0, (half * 0.92 - fixed) / rest))
            for k, v in leaves.items():
                if k not in ("STR", "LFT"):
                    v.update(net=v["net"] * f_, area=(math.sqrt(v["net"] * f_) + WALL) ** 2)
    fm = Q._median("hall", max(1, min(4, len(suites))))[2] * 1e6 * 1.4  # an entrance foyer: shoe cabinet, a turn, no more
    if leaves["FOY"]["net"] > fm:
        leaves["FOY"].update(net=fm, area=(math.sqrt(fm) + WALL) ** 2)
    leaves["LOB"] = {"name": "Bedroom lobby", "kind": "hall", "zone": "semi-private", "net": 0, "area": LOB_W * 3000, "min": 1050}
    # a house on its plot: the plan's lines are wall centres, the outer faces (half the external wall and its render)
    # stand OUTSIDE further out each side, so the plan fits the buildable box less that; rooms are scaled down (at
    # most to 80 %) when the plot cannot hold the programme (site.py found the faces over the setbacks)
    build = [v - 2 * OUTSIDE for v in prog["buildable_mm"]] if prog.get("buildable_mm") else None
    if build:
        # a drawn plan is ~12 % over its leaves (passages, snapped walls). Ground coverage is left to site.py's check:
        # squeezing rooms for it pushed circulation over its gate (tried at 60 % and 58 %)
        cap = build[0] * build[1] * 0.985 / (1.08 if LIM is LIM_COMPACT else 1.24)  # compact flats: three full-width bands waste less  # tried 1.12-1.24: 1.24 is the least squeeze that clears 1 m side margins
        fixed = sum(v["area"] for k, v in leaves.items() if k in ("STR", "LFT", "LOB"))
        rest = sum(v["area"] for k, v in leaves.items() if k not in ("STR", "LFT", "LOB"))
        if fixed + rest > cap:
            f_ = max(0.8, (cap - fixed) / rest)
            for k, v in leaves.items():
                if k not in ("STR", "LFT", "LOB"):
                    net = (math.sqrt(v["area"] * f_) - WALL) ** 2
                    if LIM is LIM_COMPACT and v["kind"] == "kitchen":  # compact flats: the squeeze stops at NBC's 5 m2 net kitchen (plus a margin)
                        net = max(net, 5.6e6)
                    v.update(net=net, area=max(v["area"] * f_, (math.sqrt(net) + WALL) ** 2 if net == 5.6e6 else 0))
    return {"leaves": leaves, "suites": suites, "extras": extras, "lob": lob_extras, "svc": svc,
            "carpet": prog.get("carpet_m2") and prog["carpet_m2"] / floors,  # G+1: each stacked floor half the carpet
            "bhk": len(suites), "floors": floors, "upper": upper, "lounge": lounge, "buildable": build}


def _rules(spec, split):
    """[alternatives] where each alternative is (a, b, min shared wall mm): one must hold. And outer-wall needs."""
    # owner, 2026-11-12: the front door opens into a small foyer in front of the living room; living and dining are one
    # space; the bedroom lobby opens off that space, out of the front door's view, never off the foyer
    req = [[("FOY", "LIV", 1100)], [("LIV", "DIN", 1800)], [("DIN", "KIT", 1300)],
           [("LIV", "LOB", 1150), ("DIN", "LOB", 1150)]]
    lobby = {s["bed"]: "LOB" for s in spec["suites"]}
    for s_ in spec["suites"][:int(split)]:  # split: the first `split` suites off a second lobby (a bedroom wing)
        lobby[s_["bed"]] = "LOB2"
    if split:
        req.append([("LIV", "LOB2", 1150), ("DIN", "LOB2", 1150)])
    for s in spec["suites"]:
        b, d, ba = s["bed"], s["dress"], s["bath"]
        req.append([(lobby[b], b, 1350)] + ([(lobby[b], d, 1250)] if d else []))  # through the walk-in: last resort (_cost)
        if d:
            req.append([(b, d, 1100)])
        if ba:
            req.append([(b, ba, 1150)] + ([(d, ba, 1150)] if d else []) + ([("LOB", ba, 1150)] if len(spec["suites"]) == 1 else []))
    for k in spec["lob"]:
        m = 1150 if k in ("PWD",) or k.startswith("CB") else 1300
        req.append([(lb, k, m) for lb in ("LOB", "LOB2")[:2 if split else 1]] +
                   ([("LIV", k, 1400), ("DIN", k, 1400)] if k in ("STU", "THR") else []))
    for k in spec["extras"]:  # the pooja: an open niche off the foyer or the living-dining space; the stair off the foyer
        req.append([("LIV", k, 1100)] if k == "LFT" else [("FOY", k, 1000), ("LIV", k, 1000)] + ([("DIN", k, 1000)] if k == "POO" else []))
    if "UTL" in spec["svc"]:
        req.append([("KIT", "UTL", 1200)])
    if "PAN" in spec["svc"]:
        req.append([("KIT", "PAN", 1050), ("DIN", "PAN", 1050)])
    if "STF" in spec["svc"]:
        req.append([("UTL", "STF", 1050), ("KIT", "STF", 1050), ("PAN", "STF", 1050)])
    if "SWC" in spec["svc"]:
        req.append([("STF", "SWC", 1000), ("UTL", "SWC", 1000)])
    outer = [("LIV", "SNWE" if spec.get("buildable") else "S", 2400), ("FOY", "S" if spec.get("buildable") else "SNWE", 1500),  # a house: the drawing room
             # may sit behind the foyer on a long side wall
             ("KIT", "SNWE", 1300), ("DIN", "SNWE", 1300)]
    outer += [(s["bed"], "SNWE", 1600) for s in spec["suites"]]
    outer += [(k, "SNWE", 1300) for k in ("STU", "STF") if k in spec["leaves"]]
    return req, outer


# ---- the reference typologies ---------------------------------------------------------------------------------------
#
# Learnt from the owner's reference plans (2026-11-12: Mumbai 1BHK and 2BHK builder flats, a 60 x 40 ft two-flat floor,
# a wing of 2BHK and 3BHK flats, a G+1 house) and PLAN_TYPE_STUDY.md:
# - the front door opens into a small entrance zone, part of or straight into ONE living-dining room on the facade;
# - the kitchen sits by the entrance and the dining end, its utility or dry area beside it;
# - a short passage (3 to 4 ft 6 in wide) leads off the living-dining room, out of the front door's line of sight, to
#   the bedrooms and the common toilet; nothing private opens off the entrance;
# - toilets sit between or beside the bedrooms, back to back on a duct; bedrooms take the corners with two outer walls;
# - every bedroom has its wardrobe wall; attached toilets are about 1.4-1.7 x 2.1-2.4 m.
# The zoning is fixed by these trees; only the sizes and a few mirror choices are solved.

ARRANGEMENTS = {"bands": "living-dining on the facade, the bedrooms behind round a short passage, toilets between them",
                "wings": "living-dining in the middle on the facade, a bedroom wing on either side off its own passage",
                "deep": "a narrow, deep plot: drawing room on the road, dining and kitchen behind, the bedrooms at the back, "
                        "a side passage the full depth",
                "wing": "living-dining beside a bedroom block, entered through a short lobby off the dining end",
                "narrow": "a narrow-front flat: living on the road, dining and kitchen behind, the suites round a lobby at the rear",
                "free": "a small-plot flat (the compact programme): rooms packed in the buildable box, the best of a seeded search of room trees"}


def _strip(s, along, flip):
    """A suite's bath and wardrobe alcove side by side along its outer wall."""
    parts = [k for k in (s["bath"], s["dress"]) if k]
    if not parts:
        return s["bed"]
    if flip:
        parts = parts[::-1]
    return parts[0] if len(parts) == 1 else (along, parts)


def _suite_tree(s, outer, flip, bed_out=False):
    """Bedroom with its bath + wardrobe strip. `outer` is the side the suite's outer wall faces (W/E: strip beside,
    S/N: strip in front). bed_out: the bedroom takes the outer wall and the strip sits between it and the passage (the
    reference flats: toilet and wardrobe between bedroom and passage, the bedroom entered past the wardrobe)."""
    if not s["bath"] and not s["dress"]:  # built-in wardrobe, common bath: the bedroom alone
        return s["bed"]
    first = (outer in "WS") != bed_out  # the strip comes first along the split
    if outer in "WE":
        st = _strip(s, "V", flip)
        return ("H", [st, s["bed"]] if first else [s["bed"], st])
    st = _strip(s, "H", flip)
    return ("V", [st, s["bed"]] if first else [s["bed"], st])


def _narrow_variants(spec):
    """A narrow-front flat (the owner's narrow-plot houses, 20 x 30 to 30 x 50 ft): three bands one behind another, from the road: the
    foyer beside the living room, the dining beside the kitchen (the utility at its back), the suites round a short lobby at the rear.
    Plot width fixes the band width, so every band is as wide as the house; light comes from the front, the back and the side margins."""
    import itertools
    suites, n = spec["suites"], len(spec["suites"])
    if n not in (1, 2):
        return
    lob_x = [k for k in spec["lob"] if k not in ("STU", "THR")]
    svc = ["KIT"] + [x for x in ("UTL", "PAN", "STF", "SWC") if x in spec["leaves"]]
    kit = svc[0] if len(svc) == 1 else ("V", svc)
    stair = "STR" in spec["extras"]
    for st, u, fo, mirror, flip, bo, k_first, kv, b_first, under in itertools.product((0, 1) if stair else (0,), (0,), (0, 1), (False, True), (False, True), (False, True), (False, True),
                                                                              (False, True), (False, True), (False, True)):
        if n == 1 and (kv or not under and b_first):
            continue
        if u and len(svc) == 1:
            continue
        k_ = "KIT" if u else kit  # u: the utility beside the kitchen in the band instead of stacked with it
        fx = [x for x in spec["extras"] if not (st and x == "STR")]
        fc = ("V", ["FOY"] + fx) if fx else "FOY"  # st: the stair at the back, by the bedrooms and the lobby, not stacked with the foyer
        row1 = ("H", [fc, "LIV"] if fo == 0 else ["LIV", fc])
        mid = [k_, "DIN"] if k_first else ["DIN", k_]
        if u:  # the kitchen keeps an outer wall (its window) at one end; the utility between it and the dining
            mid = ["KIT"] + svc[1:] + ["DIN"] if k_first else ["DIN"] + svc[1:] + ["KIT"]
        if lob_x:
            mid += lob_x
        row2 = ("H", mid)
        if n == 1:
            s0 = suites[0]
            if under and s0["bath"]:  # the bath beyond the passage, as in the owner's 1BHK references
                parts = [_suite_tree(dict(s0, bath=None), "W", flip, bo), "LOB", s0["bath"]]
            else:
                parts = [_suite_tree(s0, "W", flip, bo), "LOB"]
        else:
            a, b = suites[0], suites[1]
            parts = [_suite_tree(a, "W", flip, bo), "LOB", _suite_tree(b, "E", flip, bo)]
        if st:
            parts = parts + ["STR"]
        if b_first:
            parts = parts[::-1]
        row3 = ("H", parts)
        rows = [row1, row2, row3] if not kv else [row2, row1, row3]  # kv: the dining-kitchen band at the road (a shop-front kitchen is never drawn: rule-checked)
        tree = ("V", rows)
        yield {"tree": _list(_mirror(tree) if mirror else tree), "kind": "narrow", "plot": True, "foy": 1.0,
               "label": "foyer and living room on the road, dining and kitchen behind, the suites round a short lobby at the rear "
                f"[{st}{u}{fo}{int(mirror)}{int(flip)}{int(bo)}{int(k_first)}{int(kv)}{int(b_first)}{int(under)}]"}


def _narrow_column_variants(spec):
    """A narrow house with a side column (the owner's narrow-plot houses: a passage down one side wall): the foyer at the road, the stair
    (a duplex's straight flight along the wall) and the bedroom lobby one behind another in a full-depth column; beside it the living room,
    the dining with the kitchen, and the suite one behind another. Every main room has the road, the back or the far side wall for light."""
    import itertools
    suites = spec["suites"]
    if len(suites) != 1 or set(spec["extras"]) - {"STR"} or spec["lob"]:
        return
    s0 = suites[0]
    svc = ["KIT"] + [x for x in ("UTL", "PAN") if x in spec["leaves"]]
    kit = svc[0] if len(svc) == 1 else ("V", svc)
    stair = "STR" in spec["extras"]
    orders = [["FOY", "STR", "LOB"], ["FOY", "LOB", "STR"]] if stair else [["FOY", "LOB"]]
    for order, mirror, flip, bo, k_first, side_by_side, under in itertools.product(orders, (False, True), (False, True), (False, True), (False, True),
                                                                                  (False,), (False, True)):
        if under and not s0["bath"]:
            continue
        col = ("V", order)
        if side_by_side:
            krow = ("H", [kit, "DIN"] if k_first else ["DIN", kit])
        else:
            krow = ("V", [kit, "DIN"] if k_first else ["DIN", kit])
        suite = _suite_tree(dict(s0, bath=None) if under else s0, "W" if mirror == flip else "E", flip, bo)  # strip beside the bed: a bed 4 m wide, not a strip
        rows = ["LIV", krow, ("H", [suite, s0["bath"]]) if under else suite]
        tree = ("H", [col, ("V", rows)])
        yield {"tree": _list(_mirror(tree) if mirror else tree), "kind": "narrow", "plot": True, "foy": 1.0,
               "label": "a passage column down one side (foyer, stair, bedroom lobby), the living room, dining and kitchen and the suite beside it "
                f"[c{'|'.join(order)}{int(mirror)}{int(flip)}{int(bo)}{int(k_first)}{int(side_by_side)}{int(under)}]"}


def _free_variants(spec, tries=20000, keep=80):
    """The compact small-plot programme: the best `keep` of `tries` seeded random room trees (rows and columns of the rooms, a suite as a
    bedroom with its bath), judged on the plot's width and the planner's own hard rules, so the 7.9 x 9.7 m box of a 30 x 40 ft plot is
    packed the way a plan is: deterministic (fixed seed), and every kept tree is then sized, drawn and checked like any other variant."""
    import random
    rng = random.Random(7)
    suites, L = spec["suites"], spec["leaves"]
    rules = _rules(spec, 0)
    bw, bd = spec["buildable"]
    svc = ["KIT"] + [x for x in ("UTL", "PAN") if x in L]
    base = ["FOY", "LIV", "DIN", "LOB"] + list(spec["lob"])

    def units():
        u = list(base)
        if len(svc) > 1 and rng.random() < .7:
            u.append((rng.choice("VH"), svc))
        else:
            u += svc
        u += [_suite_tree(s, rng.choice("WESN"), rng.random() < .5, rng.random() < .5) for s in suites]
        rng.shuffle(u)
        return u

    def gen(us, d):
        if len(us) == 1:
            return us[0]
        k = rng.choice([2, 3]) if len(us) >= 3 else 2
        cuts = sorted(rng.sample(range(1, len(us)), min(k - 1, len(us) - 1)))
        return (d, [gen(us[a:b], "V" if d == "H" else "H") for a, b in zip([0] + cuts, cuts + [len(us)])])

    def geom(tree, w):
        A = {k: v["area"] for k, v in L.items()}
        A.setdefault("LOB2", A["LOB"])
        for _ in range(3):
            tot = sum(A[k] for k in A if k in _leaves(tree))
            W, D, out = g(w), g(tot / w), {}
            _lay(tree, (0, 0, W, D), A, {}, out)
            for lb in ("LOB", "LOB2"):
                if lb in out:
                    x0, y0, x1, y1 = out[lb]
                    A[lb] = LOB_W * max(x1 - x0, y1 - y0, 1200)
        return W, D, _snap(out, W, D)
    scored, seen = [], set()
    for _ in range(tries):
        tree = gen(units(), rng.choice("HV"))
        key = repr(tree)
        if key in seen:
            continue
        seen.add(key)
        for w in (bw - 100, bw - 400):
            W, D, rects = geom(tree, w)
            h, sc, _n = _cost(spec, rects, W, D, rules)
            scored.append((h + (1 + (D - bd) / 1000 if D > bd else 0), sc, key, tree))
    scored.sort(key=lambda t: t[:3])
    done = set()
    for h, sc, key, tree in scored:
        if key in done:
            continue
        done.add(key)
        yield {"tree": _list(tree), "kind": "free", "plot": True, "foy": 1.0, "label": f"packed in the plot's buildable box [{len(done)}]"}
        if len(done) >= keep:
            break


def _variants(spec, kind):
    """Every tree of one arrangement: the suites split between the two sides, mirror and stack choices."""
    import itertools
    if kind == "free":
        yield from _free_variants(spec)
        return
    if kind == "narrow":
        yield from _narrow_variants(spec)
        if NARROW_COLUMN:
            yield from _narrow_column_variants(spec)
        return
    suites, n = spec["suites"], len(spec["suites"])
    lob_x = [k for k in spec["lob"] if k not in ("STU", "THR")]
    liv_x = [k for k in spec["lob"] if k in ("STU", "THR")]
    # owner, 2026-11-12: the entrance opens into a foyer that leads FIRST into the living room, never into the dining
    # room or kitchen: the band runs foyer -> living -> dining -> kitchen (guest to service)
    svc = ["KIT"] + [x for x in ("UTL", "PAN", "STF", "SWC") if x in spec["leaves"]]
    orders = [(fo, so, st) for fo in (0, 1) for so in (range(8) if len(svc) > 2 else (0, 1)) for st in (False, True)]  # st: dining over kitchen (compact)
    splits = sorted({(n + 1) // 2, n // 2, n - 1, 1} - {0}) if n > 1 else [1]
    for order, k, flip, under, mirror, bo, endf, bflip in itertools.product(orders, splits, (False, True), (None, "bath", "extra"),
                                                                               (False, True), (False, True), (False, True), (False, True)):
        left, right = suites[:k], suites[k:]
        if bflip and (right or lob_x):
            continue  # bflip: a one-sided bedroom band with its passage at the other end
        fo, so, st = order
        fcol = ["FOY"] + list(spec["extras"]) + liv_x
        fcol = fcol if fo == 0 else fcol[::-1]
        foy = fcol[0] if len(fcol) == 1 else ("V", fcol)
        if so >= 2:  # a big service block: the kitchen over (or under) its service rooms side by side, either order
            rest = svc[1:] if so < 4 else sorted(svc[1:], key=lambda k: (k != "STF") == (so < 6))  # the staff room needs an outer wall: at either end of the row
            row = rest[0] if len(rest) == 1 else ("H", rest)
            kit = ("V", ["KIT", row] if so % 2 == 0 else [row, "KIT"])
        else:
            scol = svc if so == 0 else svc[::-1]
            kit = scol[0] if len(scol) == 1 else ("V", scol)
        extras, mid_under = list(lob_x), []
        if under == "extra":
            if not extras:
                continue
            mid_under, extras = [extras[0]], extras[1:]
        elif under == "bath" and (kind != "bands" or not (right and right[0]["bath"]) and not (n == 1 and suites[0]["bath"])):
            continue
        if kind == "bands":
            def col(ss, outer, more=()):
                if endf and len(ss) == 1 and not more:  # a lone suite: bath and wardrobe across the rear wall
                    outer = "N"
                # endf with two suites stacked: each strip across its bedroom's front or back, so both bedrooms reach
                # the passage with their own door AND keep an outer wall (reviewers); the top one's strip on the band edge
                ors = ["S"] * 2 if endf and len(ss) == 2 else [outer] * len(ss)  # strip on the front of each: the lower bed on the rear wall
                trees = [_suite_tree(dict(s_, bath=None) if under == "bath" and s_ is right[0] else s_, o_, flip, bo)
                         for s_, o_ in zip(ss, ors)]
                trees += list(more)
                return trees[0] if len(trees) == 1 else ("V", trees[::-1])
            if n == 1 and under == "bath":  # the 1BHK of the references: the bath beyond the passage, between living and bedroom
                s0 = suites[0]
                parts = [_suite_tree(dict(s0, bath=None), "N" if endf else "W", flip, bo), "LOB", s0["bath"]]  # endf: wardrobe across the back
                ld = [foy, "LIV", ("V", ["DIN", kit]) if st else "DIN"] + ([] if st else [kit])
                if fo == 1 and foy == "FOY":  # reviewers: a full-depth foyer is 10 % of a 1BHK; a short one in the
                    parts, ld = parts + ["FOY"], ld[1:]  # back band, entered from the rear, under the living room
                if bflip:
                    parts = parts[::-1]
                yield {"tree": _list(("V", [("H", ld[::-1] if mirror else ld), ("H", parts)])), "kind": kind,
                       "label": "bedroom, passage and a common bath off it"}
                continue
            mid = ["LOB"] + ([right[0]["bath"]] if under == "bath" else []) + mid_under
            parts = [col(left, "W"), mid[0] if len(mid) == 1 else ("V", mid)]
            if right or extras:
                parts.append(col(right, "E", extras))
            elif bflip:  # one side only: the passage may stand at either end of the bedroom band
                parts = [parts[1], col(left, "E")]
            ld = [foy, "LIV", ("V", ["DIN", kit]) if st else "DIN"] + ([] if st else [kit])
            yield {"tree": _list(("V", [("H", ld[::-1] if mirror else ld), ("H", parts)])), "kind": kind,
                   "label": f"{len(left)} bedroom(s) left of the passage, {len(right)} right" + (", a toilet under it" if under == "bath" else "")}
            if n >= 4 and k == splits[0] and not under:  # a 4BHK: a short passage cannot reach four suites, so it runs
                # the width of the flat behind the living-dining room, every suite on the rear facade off it
                row = [_suite_tree(s_, "N", flip, bo) for s_ in suites]
                if bo and lob_x:  # the powder room on the passage, back to back with the end suite's toilet
                    st_ = row[-1][1][0]
                    row[-1] = ("V", [("H", (list(st_[1]) if isinstance(st_, tuple) else [st_]) + lob_x), row[-1][1][1]])
                else:
                    row += lob_x
                yield {"tree": _list(("V", [("H", ld[::-1] if mirror else ld), "LOB", ("H", row[::-1] if bflip else row)])),
                       "kind": kind, "label": "every bedroom on the rear facade off a passage across the flat"}
            if n >= 3 and k == splits[0] and not under and not bo:  # reviewers: each bedroom its own passage door
                # and a window, its walk-in and bath beside it (bath on the rear wall), pairs of baths back to back
                row = [_suite_tree(s_, "W" if i % 2 == 0 else "E", flip, False) for i, s_ in enumerate(suites)]
                if lob_x:  # the powder room on the passage, at the head of the first suite's strip
                    t0 = row[0]
                    st_ = t0[1][0]
                    row[0] = ("H", [("V", lob_x + (list(st_[1]) if isinstance(st_, tuple) else [st_])), t0[1][1]])
                yield {"tree": _list(("V", [("H", ld[::-1] if mirror else ld), "LOB", ("H", row[::-1] if bflip else row)])),
                       "kind": kind, "label": "every bedroom beside its walk-in and bath off a passage across the flat"}
        elif kind == "deep":  # the owner's narrow-plot houses: a side passage from the drawing room to the bedrooms
            if not spec.get("buildable") or n < 1 or under or bflip or bo or k != splits[0] or so not in (0, 1):
                continue
            # rooms the full width of the house one behind another, from the road: foyer and drawing room, dining,
            # kitchen, the suites; a passage down one side reaches every room; the other long wall is the facade on
            # the side margin, so every room has its window (the owner's narrow-plot houses)
            fx = [x for x in fcol if x != "FOY"]
            fc = ("V", ["FOY"] + fx) if fx else "FOY"  # the pooja beside the foyer, the foyer opening into the drawing room
            front = ("H", [fc, "LIV"]) if fo == 0 else ("H", ["LIV", fc])
            # the kitchen on the facade, the dining beside it on the passage (lit through the living room); each bedroom
            # on the facade with its dressing and bath between it and the passage, as in the owner's house plans
            krow = ("V", ["DIN", ("H", [kit] + liv_x) if liv_x else kit]) if not st else ("H", [kit, "DIN"] + liv_x)
            if endf and len(suites) > 2:  # the dining on the road with the drawing room, the kitchen behind it
                front = ("H", [fc, "LIV", "DIN"]) if fo == 0 else ("H", ["DIN", "LIV", fc])
                kc = sorted(list(kit[1]) if isinstance(kit, tuple) and kit[0] == "V" else [kit], key=lambda x: x != "KIT")  # the
                # kitchen on the facade side, away from the passage
                krow = ("H", kc + liv_x)  # kitchen on the side facade, its utility / service rooms beside it
            st_rows = [_suite_tree(s_, "W", flip, True) if endf else _suite_tree(s_, "N", flip, False) for s_ in suites]
            # not endf: the bedroom on the passage (reviewers); endf: on the facade, its dressing and bath on the passage
            # with its own door, its bath and wardrobe behind it across the plot (the bath on the side facade)
            if lob_x:  # the powder room on the passage, beside the kitchen (guests stop short of the bedrooms)
                krow = ("H", [krow] + lob_x) if not (isinstance(krow, tuple) and krow[0] == "H") else ("H", list(krow[1]) + lob_x)
            # the passage starts behind the drawing room (it opens off it), so the front row spans the whole width
            tree = ("V", [front, ("H", [("V", [krow] + st_rows), "LOB"])])
            yield {"tree": _list(_mirror(tree) if mirror else tree), "kind": kind, "plot": True, "foy": 1.6,
                   "label": "drawing room, dining, kitchen and the suites one behind another along a side passage"}
        elif kind == "wings":  # a large flat: living-dining in the middle on the facade, a bedroom wing either side, each
            # off its own passage along the living-dining wall; the foyer and kitchen behind (the entrance from the core)
            if n < 4 or under or bflip or (bo and endf) or k != n // 2 or so != 0:
                continue  # bo: the bedroom on its passage with its own door (reviewers: never entered through the walk-in)
            def wing(ss, xs):  # suites at the wing's front and rear facades, the strips and other rooms between them
                ts = [_suite_tree(s_, o, flip, bo) for s_, o in zip(ss, side * 2 if endf else "SN")]
                xs = [] if not xs else [xs[0] if len(xs) == 1 else ("H", xs if side == "E" else xs[::-1])]
                return ("V", [ts[0]] + xs + ts[1:])  # endf: each suite's strip beside it, else in front of it
            side = "W"
            lw = ("H", [wing(left, ["THR"] if "THR" in liv_x else []), "LOB2"])
            side = "E"
            rw = ("H", ["LOB", wing(right, ["STU"] if "STU" in liv_x else [])])
            ex = [x for x in fcol if x not in liv_x and x != "FOY"]
            pooja = ex and "STF" in svc  # the pooja over the staff room: off the living room, clear of every toilet
            fx = ["FOY"] + ([("V", [ex[0], "STF"])] + ex[1:] if pooja else ex)
            # the service block at the passage end of the back band: the staff WC and the powder room (on the passage) over
            # the utility, which has the rear wall, its window and the service door; the pantry on the kitchen side
            # reviewers: the pantry and the powder room (on the passage) over the utility, which sits against the kitchen on
            # the rear wall (window, service door), and the staff WC beside it on the rear wall (its own window)
            up = [k_ for k_ in ("PAN",) if k_ in svc] + lob_x
            low = [k_ for k_ in ("UTL", "SWC") if k_ in svc] + (["STF"] if "STF" in svc and not pooja else [])
            parts = [x[0] if len(x) == 1 else ("H", x) for x in (up, low) if x]
            blk = [parts[0] if len(parts) == 1 else ("V", parts)] if parts else []
            row = fx + ["KIT"] + blk
            if fo:  # the foyer at the far end: the whole band reflected
                row = [_mirror(r) for r in row[::-1]]
            back = ("H", row)
            centre = ("V", [("H", ["LIV", "DIN"] if not st else ["DIN", "LIV"]), back])
            tree = ("H", [lw, centre, rw])
            yield {"tree": _list(_mirror(tree) if mirror else tree), "kind": kind, "split": len(left), "foy": 3.0, "lob_w": 1500,  # foyer: a gallery the back band deep; lobby: 13 m reads as a tunnel at 1.2 m (reviewers)
                   "label": f"{len(left)} bedrooms in a wing either side of the living-dining room"}
        else:  # wing: the living-dining column beside the bedroom block round a short lobby
            front = [_suite_tree(s_, "S", flip, bo) for s_ in left]
            rear = [_suite_tree(s_, "N", flip, bo) for s_ in right] + extras + mid_under
            rows = [("H", r) if len(r) > 1 else r[0] for r in (front, rear) if r]
            block = ("V", [rows[0], "LOB"] + rows[1:]) if rows else "LOB"
            ldcol = ("V", [("H", [foy, "LIV"]), "DIN", kit])
            yield {"tree": _list(("H", [block, ldcol] if mirror else [ldcol, block])), "kind": kind,
                   "label": f"{len(left)} bedroom(s) in front of the lobby, {len(right)} behind"}


def search(spec, kind, aspects=None):
    """Every variant of one arrangement over a range of footprint proportions; best first:
    [(score, hard, soft, variant, tree, geom, notes)]."""
    out, seen, rulesets = [], set(), {}
    for v in _variants(spec, kind):
        key = repr(v["tree"])
        if key in seen:
            continue
        seen.add(key)
        rules = rulesets.setdefault(v.get("split", 0), _rules(spec, v.get("split", 0)))
        if v.get("plot"):  # the plot fixes the width: aspect = width^2 / area
            tot = sum(spec["leaves"][k_]["area"] for k_ in _leaves(v["tree"]) if k_ in spec["leaves"]) + LOB_W * 8000
            aspects_v = [(spec["buildable"][0] - m) ** 2 / tot for m in (0, 200, 400)]  # the outer faces are already off it
        else:
            aspects_v = aspects or ASPECTS or [x / 40 for x in range(20, 81, 3)]
        for asp in aspects_v:  # 0.5-2.0; the refinement tunes it further
            W, D, rects = _geometry(spec, v["tree"], asp, foy=v.get("foy", 1.0), lob_w=v.get("lob_w", LOB_W))
            h, sc, notes = _cost(spec, rects, W, D, rules)
            out.append((h * 1000 + sc, h, sc, v, v["tree"], (W, D, rects), notes))
    out.sort(key=lambda t: t[0])
    # refinement: the best variants get their room areas tuned (each within a band; the living room absorbs slack as in
    # the reference flats) by coordinate descent, so band depths and room widths are set as an architect sets them
    done, refined, labels = set(), [], set()
    for sc0, h0, s0, v, tree, geom, notes in out:
        if repr(tree) in done or (len(done) >= 40 and v["label"] in labels):
            continue  # past the best 40, one more of each kind of variant not yet tried: a family that only works
        done.add(repr(tree))  # once its sizes are tuned (the 4BHK passage across the flat) still gets its chance
        labels.add(v["label"])
        for a0 in sorted({round(geom[0] / geom[1], 2)} | (set() if v.get("plot") else {1.0})):  # a plot keeps its width
            refined.append(_refine(spec, v, rulesets[v.get("split", 0)], a0))
    out = sorted(refined + out, key=lambda t: t[0])
    return out


FLEX = {"living": (0.85, 1.3), "dining": (0.85, 1.25), "bedroom": (0.9, 1.3), "kitchen": (0.9, 1.3), "bathroom": (0.85, 1.35),
        "wardrobe": (0.6, 1.6), "hall": (0.8, 1.7)}  # the foyer (the only refined hall) may grow to clear 1.2 m


def _refine(spec, v, rules, asp):
    tree = v["tree"]
    keys = sorted(k for k in _leaves(tree) if not k.startswith("LOB"))  # sorted: set order changes with the hash seed
    mult = {k: 1.0 for k in keys}

    def ev(m, a):
        W, D, rects = _geometry(spec, tree, a, foy=v.get("foy", 1.0), mult=m, lob_w=v.get("lob_w", LOB_W))
        h, sc, notes = _cost(spec, rects, W, D, rules)
        return h * 1000 + sc, h, sc, (W, D, rects), notes
    best = ev(mult, asp)
    for _ in range(10):
        improved = False
        for k in keys + ([] if v.get("plot") else ["aspect"]):  # a plot's width is fixed
            for f in (1.12, 1 / 1.12, 1.04, 1 / 1.04):
                if k == "aspect":
                    a2, m2 = min(2.2, max(0.45, asp * f)), mult
                else:
                    lo, hi = FLEX.get(spec["leaves"][k]["kind"], (0.85, 1.3))
                    if v.get("plot") and spec["leaves"][k]["kind"] == "bedroom":
                        hi = 1.5  # a narrow house: a bedroom the house's width needs the depth for a bed and its foot
                    m2 = dict(mult, **{k: min(hi, max(lo, mult[k] * f))})
                    a2 = asp
                e = ev(m2, a2)
                if e[0] < best[0] - 1e-6:
                    best, mult, asp, improved = e, m2, a2, True
        if not improved:
            break
    return (best[0], best[1], best[2], dict(v, label=v["label"] + " (sizes refined)"), tree, best[3], best[4])


def _mirror(t):
    """The same subtree reflected left-right (H lists reversed)."""
    return t if isinstance(t, str) else (t[0], [_mirror(c) for c in (t[1][::-1] if t[0] == "H" else t[1])])


def _list(t):
    return t if isinstance(t, str) else [t[0], [_list(c) for c in t[1]]]


def _tuple(t):
    return t if isinstance(t, str) else (t[0], [_tuple(c) for c in t[1]])


# ---- geometry --------------------------------------------------------------------------------------------------------

def _areas(node, A, memo):
    if isinstance(node, str):
        return A[node]
    v = memo.get(id(node))
    if v is None:
        v = memo[id(node)] = sum(_areas(c, A, memo) for c in node[1])
    return v


def _lay(node, box, A, memo, out):
    if isinstance(node, str):
        out[node] = box
        return
    d, kids = node
    x0, y0, x1, y1 = box
    lo, hi = (x0, x1) if d == "H" else (y0, y1)
    tot = _areas(node, A, memo)
    acc, a = 0.0, lo
    for i, c in enumerate(kids):
        acc += _areas(c, A, memo)
        b = hi if i == len(kids) - 1 else g(lo + (hi - lo) * acc / tot)
        _lay(c, (a, y0, b, y1) if d == "H" else (x0, a, x1, b), A, memo, out)
        a = b


def _geometry(spec, tree, aspect, foy=1.0, mult=None, lob_w=LOB_W):
    """Rects for every room: the lobbies sized to 1.2 m wide by their own length (three fixed-point passes); `foy`
    enlarges the foyer; `mult` lets a room's area flex (the refinement; the drift cost reports every change)."""
    A = {k: v["area"] * (mult or {}).get(k, 1.0) for k, v in spec["leaves"].items()}
    A["FOY"] *= foy
    A.setdefault("LOB2", A["LOB"])
    for _ in range(3):
        tot = sum(A[k] for k in A if k in _leaves(tree))
        W = g(math.sqrt(tot * aspect))
        D = g(tot / W)
        out = {}
        _lay(tree, (0, 0, W, D), A, {}, out)
        for lb in ("LOB", "LOB2"):
            if lb in out:
                x0, y0, x1, y1 = out[lb]
                A[lb] = lob_w * max(x1 - x0, y1 - y0, 1200)
    return W, D, _snap(out, W, D)


SNAP = 300  # reviewers: walls of different bands that nearly line up become one grid line (beams and columns align)


def _snap(rects, W, D):
    """Wall lines closer than SNAP merge onto the line most rooms already use, so the frame runs straight through the
    plan; a merge that would squeeze any room under 1 m (or a lobby under its width) is skipped."""
    out = dict(rects)
    for ax in (0, 2):
        lim = W if ax == 0 else D
        vals = sorted({v for r in out.values() for v in ((r[0], r[2]) if ax == 0 else (r[1], r[3])) if 0 < v < lim})
        clusters, cur = [], []
        for v in vals:
            if cur and v - cur[0] > SNAP:
                clusters.append(cur)
                cur = []
            cur.append(v)
        if cur:
            clusters.append(cur)
        for c in clusters:
            if len(c) < 2:
                continue
            use = lambda v: sum(1 for r in out.values() for e in ((r[0], r[2]) if ax == 0 else (r[1], r[3])) if e == v)  # noqa: E731
            rep = max(c, key=lambda v: (use(v), -abs(v - sum(c) / len(c))))
            moved = {k: tuple(rep if (i in ((0, 2) if ax == 0 else (1, 3)) and v in c) else v for i, v in enumerate(r))
                     for k, r in out.items()}
            if all(min(r[2] - r[0], r[3] - r[1]) >= (1050 if k.startswith("LOB") else 1000) for k, r in moved.items()):
                out = moved
    return out


def _bbox(node, out):
    rs = [out[k] for k in _leaves(node)]
    return min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)


def _leaves(node, acc=None):
    if isinstance(node, str):
        return {node}
    acc = set() if acc is None else acc
    for c in node[1]:
        acc |= _leaves(c)
    return acc


def _shared(r, s):
    ax0, ay0, ax1, ay1 = r
    bx0, by0, bx1, by1 = s
    if ax1 == bx0 or bx1 == ax0:
        return max(0, min(ay1, by1) - max(ay0, by0))
    if ay1 == by0 or by1 == ay0:
        return max(0, min(ax1, bx1) - max(ax0, bx0))
    return 0


def _outer(r, sides, W, D):
    x0, y0, x1, y1 = r
    return max([x1 - x0 for s, ok in (("S", y0 == 0), ("N", y1 == D)) if s in sides and ok] +
               [y1 - y0 for s, ok in (("W", x0 == 0), ("E", x1 == W)) if s in sides and ok] + [0])


# CAD port, measured 2026-11-14: soft costs here for rect_plan's advisory checks (room and bath proportion caps, master
# the largest bedroom, living >= master) were tried at several weightings on five briefs and taken out: none was found
# that kept every gate on all five (steep ones cost the 4 BHK its third option, a mild one cost the G+1 house an older
# rule on its first floor). The search is sensitive to such weights; those checks stay advisory until it can hold them.
# compact flats (plan_review.compact): the office-practice widths relaxed to NBC-based ones; the module's own dict, swapped under a lock
LIM_OFFICE = {'foy': 1200, 'living': 3600, 'bed': 2850, 'dining': 2700, 'carpet_tol': 0.10}
LIM_COMPACT = {'foy': 1000, 'living': 2400, 'bed': 2400, 'dining': 2300, 'carpet_tol': 0.25, 'kit': 2100}
LIM = LIM_OFFICE
PROP_LIMIT = {"bathroom": 2.1, "hall": 2.6, "utility": 2.4, "pantry": 2.4, "room": 2.0, "theatre": 1.6, "study": 1.7, "wardrobe": 2.4}


def _cost(spec, rects, W, D, rules):
    """(hard rule failures, soft cost, notes) of a laid-out tree."""
    req, outer = rules
    hard, notes = 0.0, []
    for alts in req:
        best = max((_shared(rects[a], rects[b]) - m) if a in rects and b in rects else -9e9 for a, b, m in alts)
        if best < 0:
            hard += 1 + min(-best, 3000) / 3000
            notes.append(f"{alts[0][0]}-{alts[0][1]}")
    for k, sides, m in outer:
        if k in rects and _outer(rects[k], sides, W, D) < m:
            hard += 1
            notes.append(f"{k} outer")
    soft, L = 0.0, spec["leaves"]
    for k, r in rects.items():
        nbc = NBC_MIN.get(L.get(k, {}).get("kind"))
        if nbc and min(r[2] - r[0], r[3] - r[1]) - WALL < max(nbc[1], LIM.get('kit', 0) if L.get(k, {}).get('kind') == 'kitchen' else 0):
            hard += 1
            notes.append(f"{k} NBC width")
    bhk = max(1, min(4, spec["bhk"]))
    for k, r in rects.items():
        if k.startswith("LOB"):
            continue
        w, d = r[2] - r[0], r[3] - r[1]
        short, long_ = sorted((w, d))
        kind = L[k]["kind"]
        med = Q._median(kind, bhk)
        lim = (med[1] / med[0]) * Q.RATIO_TOL if med else PROP_LIMIT.get(kind, 2.0)
        ratio = long_ / max(short, 1)
        if ratio > lim:
            wgt = 3 if kind in ("bedroom", "living", "dining", "kitchen") or k == "FOY" else 2 if kind == "bathroom" else 1
            soft += wgt * (100 * (ratio - lim) + 60 * (ratio - lim) ** 2) + 10
        if (kind == "bedroom" and ratio > 1.6) or (kind in ("dining", "living", "kitchen") and ratio > 2.0):
            soft += 600
        if kind in ("kitchen", "bedroom", "study") and _outer(r, "SNWE", W, D) < w * d / 10 / (1050 if kind == "kitchen" else 1500) + 900:
            hard += 1  # its one outer wall cannot carry glazing of 1/10 of the floor (NBC), whatever the window
            notes.append(f"{k} glazing")
        if (k == "FOY" and short - WALL < LIM['foy']) or (kind == "living" and short - WALL < LIM['living']) or                 (kind == "bedroom" and short - WALL < LIM['bed']):  # a 2050 double bed with 750 mm at its foot
            hard += 1  # a foyer a person and a shoe cabinet pass in; a living room with a sofa facing its TV
            notes.append(f"{k} too narrow")
        if kind == "dining" and short - WALL < LIM['dining']:
            hard += 1  # a table with chairs either side and the openings' clear zones needs 2.7 m
            notes.append(f"{k} too narrow for a table")
        if kind == "bedroom" and (long_ - WALL) / max(short - WALL, 1) > 1.7:  # measured inside the walls, as reported
            hard += 1  # a bedroom strip is never acceptable (owner review: 5.3 x 2.6 m)
            notes.append(f"{k} strip")  # a bedroom longer than 1:1.6 reads as a corridor (reference flats: 1:1.0-1.4)
        drift = (w * d) / L[k]["area"] - 1
        if k == "FOY":
            soft += 1500 * max(0, drift - 0.2)  # a foyer, not a hall: it may grow 20 % to reach its rooms, no more
        elif kind == "living" and -0.12 <= drift <= 0.3:
            pass
        elif abs(drift) > 0.12:
            soft += (900 if kind in ("bedroom", "living", "dining", "kitchen") else 400) * (abs(drift) - 0.12)
        if short - WALL < L[k]["min"]:
            soft += (300 if kind in ("bedroom", "living", "dining", "kitchen") else 60) + (L[k]["min"] - short + WALL) / 5
    if "PWD" not in rects and len(spec["suites"]) > 1:  # reviewers: a common toilet on the passage for guests
        ba_ = spec["suites"][-1]["bath"]
        if ba_ and not any(_shared(rects[lb], rects[ba_]) >= 1150 for lb in ("LOB", "LOB2") if lb in rects):
            hard += 1  # reviewers: guests never cross a bedroom to reach a toilet
            notes.append("no common toilet")
    for s_ in spec["suites"]:  # reviewers: an attached bath on the facade (window), a walk-in deep enough to pass
        ba_, dr_ = s_["bath"], s_["dress"]
        if ba_ and _outer(rects[ba_], "SNWE", W, D) < 900:
            soft += 1500
        if dr_ and L[dr_].get("alcove") and min(rects[dr_][2] - rects[dr_][0], rects[dr_][3] - rects[dr_][1]) - WALL < 1500:
            soft += 1200  # a 600 mm wardrobe and a 900 mm aisle in front of it
    if "PWD" in rects and min(rects["PWD"][2] - rects["PWD"][0], rects["PWD"][3] - rects["PWD"][1]) - WALL < 1200:
        hard += 1  # a WC with 600 mm clear in front of it
        notes.append("PWD tight")
    if "UTL" in rects and _outer(rects["UTL"], "SNWE", W, D) < 900:
        soft += 3000  # reviewers: a utility needs its window (washing, drying)
    for s_ in spec["suites"]:  # reviewers (2026-11-12): a bedroom entered through its walk-in is a defect; only when no
        b_ = s_["bed"]  # plan gives it its own passage door
        if max(_shared(rects[lb], rects[b_]) for lb in ("LOB", "LOB2") if lb in rects) < 1350:
            soft += 2500
    if spec.get("buildable") and (W > spec["buildable"][0] or D > spec["buildable"][1]):
        hard += 1 + max(0, W - spec["buildable"][0], D - spec["buildable"][1]) / 1000  # off the plot
        notes.append("off the plot")
    circ = sum((r[2] - r[0]) * (r[3] - r[1]) for k, r in rects.items() if k in ("FOY", "LOB", "LOB2"))
    share = circ / (W * D)
    soft += max(0, share - 0.12) * 5000  # the study: 10-15 % is good, over 20 % is waste
    if _shared(rects["LIV"], rects["DIN"]) < 1500:
        soft += 120  # living and dining as one continuous space, as Indian flats are lived in
    wet = [k for k in rects if L.get(k, {}).get("kind") in ("bathroom", "kitchen", "utility")]
    soft += 4 * sum(1 for k in wet if not any(_shared(rects[k], rects[o]) > 0 for o in wet if o != k))
    if _outer(rects["FOY"], "NWE", W, D) < 1500:
        soft += 300  # the entrance on the prime facade: fine for a house on its road, unusual for a flat
    for k, r in rects.items():
        if r[1] == 0 and L.get(k, {}).get("kind") in ("bathroom", "utility", "pantry", "wardrobe") and r[2] - r[0] > 0:
            soft += 60 + (r[2] - r[0]) / 50  # the prime facade is for living and sleeping
    if "BRM" in rects and rects["BRM"][1] != 0:
        soft += 15  # the master bedroom off the prime facade
    asp = W / D
    soft += 60 * max(0, 0.6 - asp, asp - 1.8)
    if spec.get("carpet"):  # the brief's carpet, measured as the gate measures it (inside the walls): a plan that shrinks
        inner = sum(max(0, r[2] - r[0] - WALL) * max(0, r[3] - r[1] - WALL) for r in rects.values()) / 1e6
        short, over = max(0, 0.92 - inner / spec["carpet"]), max(0, inner / spec["carpet"] - 1.08)
        soft += 4000 * short + 40000 * short ** 2 + 2000 * over  # under 92 % (the gate is 90 %): its runners-up were 82-89 %;
        # steeper the further under; over 108 % is the owner's cost overrun
    return hard, soft, notes


# ---- drawing the chosen tree -----------------------------------------------------------------------------------------

DOOR_W = {"bedroom": 900, "bathroom": 750, "kitchen": 900, "utility": 800, "study": 900, "theatre": 1000, "wardrobe": 800}


def _seg(p, a, b):
    """(horizontal, line, lo, hi) of the wall a and b share, with lo/hi inside both rooms' clear boxes."""
    ra, rb = p.rect(a), p.rect(b)
    ia, ib = p.inner_box(a), p.inner_box(b)
    if ra[2] == rb[0] or rb[2] == ra[0]:
        return False, (ra[2] if ra[2] == rb[0] else ra[0]), max(ia[1], ib[1]), min(ia[3], ib[3])
    return True, (ra[3] if ra[3] == rb[1] else ra[1]), max(ia[0], ib[0]), min(ia[2], ib[2])


def _leaf_box(p, d):
    did, a, b, x, y, w = d
    hz = p.door_horiz(x, y)
    bx, by = (p.rect(b)[0] + p.rect(b)[2]) / 2, (p.rect(b)[1] + p.rect(b)[3]) / 2
    if hz:
        return (x - w / 2, y, x + w / 2, y + w) if by > y else (x - w / 2, y - w, x + w / 2, y)
    return (x, y - w / 2, x + w, y + w / 2) if bx > x else (x - w, y - w / 2, x, y + w / 2)


def _hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _door(p, a, b, w=None):
    """A door from a into b on their shared wall, near a corner, its leaf clear of every other leaf."""
    w = w or DOOR_W.get(p.kind(b), 900)
    hz, c, lo, hi = _seg(p, a, b)
    off = 100 + w / 2 + 25
    cands = [g(lo + off + 24), g(hi - off - 24), g((lo + hi) / 2), int((lo + hi) / 2)]
    if a.startswith("LOB"):  # reviewers: passage doors never face each other (900 mm stagger), none within 1 m of a
        def ok(t, facing=True, clear_=1000):  # way in, so no bedroom or toilet door is seen from the living room
            for d in p.doors:
                if facing and a in d[1:3] and p.door_horiz(d[3], d[4]) == hz and abs((d[3] if hz else d[4]) - t) < 900 + w / 2:
                    return False
            px, py = (t, c) if hz else (c, t)
            for q in p.passages:
                if a in q[:2]:  # the door's near jamb at least 1 m from the opening, in plan
                    qx = min(max(px, min(q[2], q[4])), max(q[2], q[4]))
                    qy = min(max(py, min(q[3], q[5])), max(q[3], q[5]))
                    if math.dist((px, py), (qx, qy)) < clear_ + w / 2:
                        return False
                    q0, q1 = (q[2], q[4]) if hz else (q[3], q[5])
                    if (q[3] == q[5]) == hz and min(q0, q1) - clear_ - w / 2 < t < max(q0, q1) + clear_ + w / 2:
                        return False  # facing the opening across the passage
            return True
        sweep = [g(lo + off + 24 + i * 50) for i in range(int((hi - lo) / 50))]
        cands = [t for t in cands + sweep if ok(t)] + [t for t in cands + sweep if ok(t, True, 800)] +             [t for t in cands + sweep if ok(t, False)] + cands  # a small lobby: 0.8 m from the opening keeps the stagger
        # the opening's 1 m comes before the stagger: a door seen from the living room is the worse fault
    if p.kind(b) == "bathroom" and p.kind(a) != "bedroom":  # CAD port (design_check.py check_privacy): where the wall
        def hidden(t):  # allows it, a toilet door out of sight of the front door and the middle of the living and dining
            return not p.door_seen_from("FOY", (f"D-{b}", a, b, t, c, w) if hz else (f"D-{b}", a, b, c, t, w))
        cands = [t for t in cands if hidden(t)] + cands
    leaves = [_leaf_box(p, d) for d in p.doors if d[1] != "OUT" and d[5] < 1200]
    for t in cands:
        if t - w / 2 - 100 < lo or t + w / 2 + 100 > hi:
            continue
        d = (f"D-{b}", a, b, t, c, w) if hz else (f"D-{b}", a, b, c, t, w)
        if not any(_hit(_leaf_box(p, d), q) for q in leaves):
            p.doors.append(d)
            return d
    raise Refuse(f"no room for a door from {a} to {b}")


OPEN_W = {frozenset(("LIV", "DIN")): 1800, frozenset(("FOY", "LIV")): 1500, frozenset(("FOY", "DIN")): 1200}


def _open(p, a, b, w_max=None):
    """An open way (an arch, not a missing wall): at most OPEN_W wide, centred on the shared wall's clear part, so the
    walls either side stay usable for furniture."""
    hz, c, lo, hi = _seg(p, a, b)
    w = hi - lo if p.kind(b) == "wardrobe" else min(hi - lo, OPEN_W.get(frozenset((a, b)), 1200))  # an alcove: open full width
    if w_max:
        w = min(w, w_max)
    m = (lo + hi) / 2
    s0, s1 = g(m - w / 2), g(m - w / 2) + g(w)
    p.passages.append((a, b, s0, c, s1, c) if hz else (a, b, c, s0, c, s1))


def _lobby_way(p, lb, notes):
    """The bedroom lobby's way in from the living or dining room: an open way clipped clear of the strip the front door
    looks along; a door (outside that strip) when the open part would be under 1 m."""
    r_ = p.rect(lb)
    long_ = max(r_[2] - r_[0], r_[3] - r_[1]) > 9000  # reviewers: a passage over 9 m gets a way in from both rooms
    got = False
    for src in ("LIV", "DIN"):
        if got and not long_:
            return
        if src not in p.rooms or _shared(p.rect(src), p.rect(lb)) < 1150:
            continue
        hz, c, lo, hi = _seg(p, src, lb)
        if hi - lo > 1800:  # reviewers: a lobby open its whole length puts every bedroom door in the sofa's view; a
            f = p.rect("FOY")  # 1.5 m portal instead, at the end nearer the foyer (the shorter walk from the front door)
            fc = (f[1] + f[3]) / 2 if not hz else (f[0] + f[2]) / 2
            lo, hi = (g(hi - 1500), g(hi)) if abs(hi - fc) < abs(lo - fc) else (g(lo), g(lo + 1500))
        p.passages.append((src, lb, lo, c, hi, c) if hz else (src, lb, c, lo, c, hi))
        if not p.entry_view("FOY"):
            got = True
            continue
        p.passages.pop()
        # clip: the longest part of the shared wall outside the view
        ent = next(d for d in p.doors if d[1] == "OUT")
        cv = ent[3] if p.door_horiz(ent[3], ent[4]) == hz else None
        parts = [(lo, hi)] if cv is None else [(lo, min(hi, cv - ent[5] / 2 - 300)), (max(lo, cv + ent[5] / 2 + 300), hi)]
        a, b = max(parts, key=lambda t: t[1] - t[0])
        if b - a >= 1000:
            p.passages.append((src, lb, a, c, b, c) if hz else (src, lb, c, a, c, b))
            if not p.entry_view("FOY"):
                got = True
                continue
            p.passages.pop()
        try:
            _door(p, src, lb, 900)
            if not p.entry_view("FOY"):
                got = True
                continue
            p.doors.pop()
        except Refuse:
            pass
    if got:
        return
    notes.append(f"{lb}: no way in from the living-dining space out of the front door's view")


def _zones(p, room):
    """Door clear zones and leaves, and 600 mm in front of each open way, of `room` (Plan.checks' own rules)."""
    z = []
    for d in p.doors:
        if room in (d[1], d[2]):
            hz = p.door_horiz(d[3], d[4])
            x, y, w = d[3], d[4], d[5]
            z.append((x - w / 2, y - 600, x + w / 2, y + 600) if hz else (x - 600, y - w / 2, x + 600, y + w / 2))
            if d[1] != "OUT" and w < 1200:
                z.append(_leaf_box(p, d))
    for a, b, x0, y0, x1, y1 in p.passages:
        if room in (a, b):
            z.append((x0, y0 - 600, x1, y1 + 600) if y0 == y1 else (x0 - 600, y0, x1 + 600, y1))
    for r_, side, a, b, _ in getattr(p, "balconies", []):  # reviewers: 1 m clear inside a balcony door
        if r_ == room:  # the sliding leaf's opening: 1.8 m in the middle of the glazing, 900 mm deep
            m, h = (a + b) / 2, min(900, (b - a) / 2)
            z.append((m - h, 0, m + h, 900) if side == "S" else (m - h, p.D - 900, m + h, p.D))
    return z


def _clear(p, pieces, room):
    return not any(_hit(f[1:5], z) for f in pieces for z in _zones(p, room))


def _place(p, room, group, side, along=None):
    """Append `group` [(block, w, d, dx, dy)] (offsets from the main piece, which has its back to `side`); keep it only
    when inside the room and clear of every opening."""
    n = len(p.furniture)
    for blk, w, d, dx, dy in group:
        p.furniture.append((blk, dx, dy, dx + w, dy + d, 0))
    try:
        _against(p, list(range(n, len(p.furniture))), room, side, along=along)
    except Refuse:
        del p.furniture[n:]
        return False
    if _clear(p, p.furniture[n:], room) and _inside(p, room, p.furniture[n:]):
        return True
    del p.furniture[n:]
    return False


def _place_any(p, room, group):
    """_place on the best walls first, sliding along each wall in 150 mm steps from its middle outwards."""
    b = p.inner_box(room)
    for side in _walls_by_use(p, room):
        lo, hi = (b[0], b[2]) if side in "SN" else (b[1], b[3])
        mid = (lo + hi) / 2
        for k in range(0, int((hi - lo) / 300) + 1):
            for along in ((mid + k * 150, mid - k * 150) if k else (mid,)):
                if lo < along < hi and _place(p, room, group, side, along=along):
                    return True
    return False


def _inside(p, room, pieces):
    bx0, by0, bx1, by1 = p.inner_box(room)
    return all(bx0 - 1 <= f[1] and f[3] <= bx1 + 1 and by0 - 1 <= f[2] and f[4] <= by1 + 1 for f in pieces)


SIDE_LEN = {"S": lambda b: b[2] - b[0], "N": lambda b: b[2] - b[0], "W": lambda b: b[3] - b[1], "E": lambda b: b[3] - b[1]}


def _walls_by_use(p, room):
    """The room's walls, the best for a long piece first: no opening, not the window wall, longest."""
    b = p.inner_box(room)
    glazed = _glazed_sides(p, room)
    zs = _zones(p, room)
    out = []
    for s in "SNWE":
        line = {"S": (b[0], b[1], b[2], b[1] + 1), "N": (b[0], b[3] - 1, b[2], b[3]), "W": (b[0], b[1], b[0] + 1, b[3]), "E": (b[2] - 1, b[1], b[2], b[3])}[s]
        opened = any(_hit(line, z) for z in zs)
        out.append((opened, s in glazed, -SIDE_LEN[s](b), s))
    return [s for *_, s in sorted(out)]


def _glazed_sides(p, room):
    """Every wall of the room with a window in it (not only the largest)."""
    x0, y0, x1, y1 = p.rect(room)
    out = set()
    for w in p.windows:
        if w[0] == room:
            out.add("S" if w[2] == y0 == 0 else "N" if w[2] == y1 == p.D else "W" if w[1] == x0 == 0 else "E" if w[1] == x1 == p.W else "?")
    return out


OPP = {"S": "N", "N": "S", "W": "E", "E": "W"}


def _furnish_living(p, room):
    """The TV on a solid wall (no opening, no window); the sofa facing it across the room, with its coffee table
    between: the reference living rooms. A tight room takes a 1.8 m two-seater."""
    return any(_furnish_living_with(p, room, sw, view) for view in (2400, 0) for sw in (SIZES["sofa 3s"][0], 1800))
    # reviewers: 2.4 m from the TV to the sofa where the room allows it


def _furnish_living_with(p, room, sw, view=0):
    sd = SIZES["sofa 3s"][1]
    tw, td = SIZES["coffee table"]
    tvw, tvd = SIZES["tv unit"]
    b = p.inner_box(room)
    for tv in _walls_by_use(p, room):
        if SIDE_LEN[tv](b) < tvw + 300 or tv in _glazed_sides(p, room):
            continue
        across = (b[3] - b[1]) if tv in "SN" else (b[2] - b[0])
        if across < tvd + view + sd + 100:
            continue
        n = len(p.furniture)
        mid = ((b[0] + b[2]) / 2) if tv in "SN" else ((b[1] + b[3]) / 2)
        if not any(_place(p, room, [("tv unit", w_, tvd, 0, 0)], tv, along=mid + o) for w_ in (tvw, 1500) for o in (0, 300, -300, 600, -600)):
            continue
        t_ = p.furniture[-1]
        mid = ((t_[1] + t_[3]) / 2) if tv in "SN" else ((t_[2] + t_[4]) / 2)  # the sofa faces the TV's centre
        n2 = len(p.furniture)
        side = OPP[tv]
        for gap in (100, 400, 800):  # 800: a floating sofa with a walkway behind it, clear of an open way
            try:
                p.furniture.append(("sofa 3s", 0, 0, sw, sd, 0))
                _against(p, [n2], room, side, along=mid, gap=gap)
                _, x0, y0, x1, y1, rot = p.furniture[n2]
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                # the coffee table 400 mm in front of the sofa, toward the TV (placed directly: group rotation in
                # plan_edit turns front offsets the wrong way for an asymmetric group)
                if side in "SN":
                    ty = (y1 + 400) if side == "S" else (y0 - 400 - td)
                    p.furniture.append(("coffee table", cx - tw / 2, ty, cx + tw / 2, ty + td, rot))
                else:
                    tx = (x1 + 400) if side == "W" else (x0 - 400 - td)
                    p.furniture.append(("coffee table", tx, cy - tw / 2, tx + td, cy + tw / 2, rot))
                if _clear(p, p.furniture[n2:], room) and _inside(p, room, p.furniture[n2:]):
                    return True
            except Refuse:
                pass
            del p.furniture[n2:]
        del p.furniture[n:]
    return False


def _furnish_bed(p, room):
    """The bed's head on a solid wall (no door, no window if one can be avoided), bedside tables either side."""
    b = p.inner_box(room)
    short = min(b[2] - b[0], b[3] - b[1])
    big = "bed king" if p.rooms[room][0].lower().startswith("master") and short >= 3300 else "bed queen"
    # reviewers: a double bed wherever one fits head-on to the long wall with 700 mm at its foot; a single only if not
    sizes = (big, "bed double", "bed single") if short >= 2700 else ("bed single",)
    for strict in (True, False):  # reviewers: a smaller bed on a good wall before a bigger one under a window, on the
        for blk in sizes:  # TV wall or back to back with another bed
            if strict and blk == "bed single" and len(sizes) > 1:
                continue
            if _furnish_bed_with(p, room, b, blk, strict):
                return True
    return _place_any(p, room, [(blk, *SIZES[blk], 0, 0)])


def _furnish_bed_with(p, room, b, blk, strict=False):
    w, d = SIZES[blk]
    group = [(blk, w, d, 0, 0)] + ([("bedside", 500, 450, -550, 0), ("bedside", 500, 450, w + 50, 0)] if blk != "bed single" else [])
    # the head on a solid wall that leaves the most floor at the foot (>= 0.9 m) and 600 mm either side: a 4.5 x 3.3 m
    # room takes the bed head-on to its short wall, not across its long one
    ws = window_side(p, room)
    zs = _zones(p, room)
    cands = []
    for side in "SNWE":
        along = SIDE_LEN[side](b)
        across = (b[3] - b[1]) if side in "SN" else (b[2] - b[0])
        line = {"S": (b[0], b[1], b[2], b[1] + 1), "N": (b[0], b[3] - 1, b[2], b[3]), "W": (b[0], b[1], b[0] + 1, b[3]), "E": (b[2] - 1, b[1], b[2], b[3])}[side]
        opened = any(_hit(line, z) for z in zs)
        if along < w + 1200 and blk != "bed single":
            continue
        if across - d < 700 and blk != "bed single":
            continue  # no 700 mm walk at the foot
        pub = _backs_public(p, room, side)  # reviewers: a bed head never backs the living room's TV wall
        if strict and (pub or side in _glazed_sides(p, room)):
            continue
        cands.append((side in _glazed_sides(p, room), pub, opened, across - d < 900, -(across - d), side))  # never under a window
    for *_, side in sorted(cands):
        mid = ((b[0] + b[2]) / 2) if side in "SN" else ((b[1] + b[3]) / 2)
        half_ = int(SIDE_LEN[side](b) / 2)
        for o in sorted(range(-half_, half_ + 1, 150), key=abs):  # the whole wall, from its middle outwards
            if _place(p, room, group[:1], side, along=mid + o):
                _, fx0, fy0, fx1, fy1, _r = p.furniture[-1]
                gaps = (fx0 - b[0], b[2] - fx1) if side in "SN" else (fy0 - b[1], b[3] - fy1)
                if blk != "bed single" and min(gaps) < 600:  # 600 mm to get in on both sides (Plan.checks)
                    p.furniture.pop()
                    continue
                _bedsides(p, room, side, blk)
                return True
    return False


def _aisle(p, room):
    """The narrowest clear width between the room's furniture and the opposite walls or pieces (a coarse 50 mm grid
    test: the widest square that fits in the free floor, which is what a person needs to stand and turn)."""
    b = p.inner_box(room)
    pieces = [f[1:5] for f in p.furniture if b[0] <= (f[1] + f[3]) / 2 <= b[2] and b[1] <= (f[2] + f[4]) / 2 <= b[3]]
    best = 0
    for size in range(1500, 0, -50):
        for x in range(int(b[0]), int(b[2] - size) + 1, 50):
            for y in range(int(b[1]), int(b[3] - size) + 1, 50):
                if not any(_hit((x, y, x + size, y + size), q) for q in pieces):
                    return size
    return best


def _backs_public(p, room, side):
    """Does the room's `side` wall back onto the living, dining room or kitchen?"""
    x0, y0, x1, y1 = p.rect(room)
    beds = [f for f in p.furniture if f[0].startswith("bed ")]
    line = {"S": (x0, y0 - 300, x1, y0 + 300), "N": (x0, y1 - 300, x1, y1 + 300), "W": (x0 - 300, y0, x0 + 300, y1), "E": (x1 - 300, y0, x1 + 300, y1)}[side]
    if any(_hit(line, f[1:5]) for f in beds):
        return True  # reviewers: never two bed heads back to back on one party wall
    for o in p.rooms:  # reviewers: living, dining, kitchen, theatre (sound) and wet walls (plumbing noise)
        if o != room and p.kind(o) in ("living", "dining", "kitchen", "theatre", "bathroom", "utility", "lift", "stair"):
            a0, b0, a1, b1 = p.rect(o)
            if (side == "S" and b1 == y0 or side == "N" and b0 == y1) and min(x1, a1) - max(x0, a0) > 600:
                return True
            if (side == "W" and a1 == x0 or side == "E" and a0 == x1) and min(y1, b1) - max(y0, b0) > 600:
                return True
    return False


def _bedsides(p, room, side, blk):
    """Bedside tables either side of the bed head, against the same wall, where they fit clear of every opening
    (placed directly: plan_edit's group rotation turns offsets the wrong way for side walls)."""
    if blk == "bed single":
        return
    _, x0, y0, x1, y1, rot = p.furniture[-1]
    if side in "SN":
        yb = y0 if side == "S" else y1 - 450
        cands = [(x0 - 550, yb, x0 - 50, yb + 450), (x1 + 50, yb, x1 + 550, yb + 450)]
    else:
        xb = x0 if side == "W" else x1 - 450
        cands = [(xb, y0 - 550, xb + 450, y0 - 50), (xb, y1 + 50, xb + 450, y1 + 550)]
    for c in cands:
        piece = [("bedside", *c, rot)]
        if _clear(p, piece, room) and _inside(p, room, piece):
            p.furniture += piece


def _furnish_dining(p, room):
    b = p.inner_box(room)
    lx0 = b[2] - b[0] >= b[3] - b[1]
    span = range(-2400, 2401, 150)
    shifts = sorted(((dx, dy) for dx in span for dy in span), key=lambda t: abs(t[0]) + abs(t[1]))
    # reviewers: the biggest table that seats with 300 mm pull-out, either way round, before a smaller one
    for (tw, td, n), long_x, (sx, sy) in ((t, o_, s_) for t in ((1800, 1000, 3), (1500, 900, 2), (1200, 800, 2), (900, 750, 1))
                                         for o_ in (lx0, not lx0) for s_ in shifts):
        if ((b[3] - b[1]) if long_x else (b[2] - b[0])) < td + 2 * (100 + 450 + 300) and tw > 900:
            continue  # reviewers: 300 mm to pull each chair out behind it
        cx, cy = (b[0] + b[2]) / 2 + sx, (b[1] + b[3]) / 2 + sy
        L, Wd = (tw, td) if long_x else (td, tw)
        pieces = [("dining table", cx - L / 2, cy - Wd / 2, cx + L / 2, cy + Wd / 2, 0 if long_x else 90)]
        step = tw / n
        for i in range(n):
            u = -tw / 2 + step * (i + 0.5)
            for sgn in (-1, 1):
                if long_x:
                    y = cy + sgn * (td / 2 + 100) + (0 if sgn > 0 else -450)
                    pieces.append(("dining chair", cx + u - 225, y, cx + u + 225, y + 450, 180 if sgn < 0 else 0))
                else:
                    x = cx + sgn * (td / 2 + 100) + (0 if sgn > 0 else -450)
                    pieces.append(("dining chair", x, cy + u - 225, x + 450, cy + u + 225, 270 if sgn < 0 else 90))
        chairs = [c for c in pieces if c[0] == "dining chair"]
        pull = all((c[2] - b[1] >= 300 and b[3] - c[4] >= 300) if long_x else (c[1] - b[0] >= 300 and b[2] - c[3] >= 300) for c in chairs)
        if pull and _clear(p, pieces, room) and _inside(p, room, pieces):  # reviewers: 300 mm to pull each chair out
            p.furniture += pieces
            return True
    return False


FIXTURES = {"shower": (900, 900), "wc": (650, 700), "basin": (600, 500)}


def _fixtures(p, room, shower=True):
    """WC, basin (and shower) along one wall, or two facing walls, clear of the door: the first arrangement that fits."""
    names = (["shower"] if shower else []) + ["wc", "basin"]
    b = p.inner_box(room)
    opp = {"S": "N", "N": "S", "W": "E", "E": "W"}
    layouts = []
    for s in _walls_by_use(p, room):
        for order in (names, names[::-1]):
            layouts.append([(s, order)])
        if len(names) == 3:
            for one in names:
                rest = [n for n in names if n != one]
                layouts += [[(s, rest), (opp[s], [one])], [(s, rest[::-1]), (opp[s], [one])]]
    for lay in layouts:
        pieces = []
        for s, order in lay:
            L = SIDE_LEN[s](b)
            u = 0 if lay.index((s, order)) == 0 else L - sum(FIXTURES[n][0] for n in order) - 100 * (len(order) - 1)
            for n in order:
                w, d = FIXTURES[n]
                if u + w > L:
                    break
                x0, y0 = {"S": (b[0] + u, b[1]), "N": (b[2] - u - w, b[3] - d), "W": (b[0], b[3] - u - w), "E": (b[2] - d, b[1] + u)}[s]
                rect = (x0, y0, x0 + w, y0 + d) if s in "SN" else (x0, y0, x0 + d, y0 + w)
                pieces.append((n, *rect, WALL_ROT[s]))
                u += w + 100
        if len(pieces) != len(names) or any(_hit(a[1:5], c[1:5]) for i, a in enumerate(pieces) for c in pieces[i + 1:]):
            continue
        if _clear(p, pieces, room) and _inside(p, room, pieces):
            p.furniture += pieces
            return True
    return False


def _windows(p):
    pref = {"living": 3000, "bedroom": 1800, "dining": 1800, "kitchen": 1200, "study": 1500}
    for r in p.rooms:
        kind = p.kind(r)
        x0, y0, x1, y1 = p.rect(r)
        sides = [(s, L) for s, L, ok in (("S", x1 - x0, y0 == 0), ("N", x1 - x0, y1 == p.D), ("W", y1 - y0, x0 == 0), ("E", y1 - y0, x1 == p.W)) if ok]
        if not sides:
            continue
        if kind in pref or p.rooms[r][0].startswith("Staff room"):
            use = sorted(sides, key=lambda t: (t[0] != "S", -t[1]))[:1]  # reviewers: a corner living room keeps
            # its side wall solid for the TV, so the sofa faces it across the room instead of floating off the glazing
            sill, head = (1050, 2100) if kind == "kitchen" else (900, 2400)
        elif kind in ("bathroom", "utility", "pantry"):
            use, sill, head = sorted(sides, key=lambda t: -t[1])[:1], 1500, 2100
        elif kind == "stair":  # reviewers: a stair on a facade is lit
            use, sill, head = sorted(sides, key=lambda t: -t[1])[:1], 900, 2100
        elif r.startswith("LOB"):  # reviewers: every passage end on a facade gets a window; a long side on a facade
            use, sill, head = [t for t in sides if t[1] < 2000], 900, 2100  # a window every 3 m
            for s_, L_ in sides:
                if L_ >= 2000:
                    for i in range(int(L_ // 3000)):
                        c_ = (y0 if s_ in "WE" else x0) + 1500 + i * 3000
                        win = S._win(r, (0 if s_ == "W" else p.W) if s_ in "WE" else c_, c_ if s_ in "WE" else (0 if s_ == "S" else p.D),
                                     900, 900, 2100, vertical=s_ in "WE")
                        if win:
                            p.windows.append(win)
        else:
            continue
        for s, L in use:
            w = pref.get(kind, 600 if kind in ("bathroom", "utility", "pantry") else 900)
            if kind in pref:  # reviewers: glazing to 1/8 of the floor (NBC's 1/10 is a floor, not a target)
                w = max(w, (x1 - x0) * (y1 - y0) / 8 / (head - sill) / len(use))
            w = min(L - 400, 900) if r.startswith("LOB") else min(L - 900, g(w))
            cx = (x0 + x1) / 2
            outs = [d for d in p.doors if r in d[1:3] and "OUT" in d[1:3] and s in "SN" and d[4] == (0 if s == "S" else p.D)]
            if outs:  # reviewers: an outside door and a window never share the same span of wall; the window beside it
                d = outs[0]
                segs = [(x0 + WALL / 2, d[3] - d[5] / 2 - 100), (d[3] + d[5] / 2 + 100, x1 - WALL / 2)]
                lo_, hi_ = max(segs, key=lambda t: t[1] - t[0])
                if hi_ - lo_ < 500:
                    continue  # no room beside the door: a glazed door lights the room
                w, cx = min(w, hi_ - lo_ - 100), (lo_ + hi_) / 2
            win = S._win(r, cx if s in "SN" else (0 if s == "W" else p.W),
                         {"S": 0, "N": p.D}.get(s, (y0 + y1) / 2), w, sill, head, vertical=s in "WE")
            if win:
                p.windows.append(win)


def _balcony(p):
    """The reference flats' balcony off the living room on the prime facade: 1.5 m deep, up to 3 m long, entered through
    the living room's glazing, which becomes a French door (sill 0)."""
    x0, y0, x1, y1 = p.rect("LIV")
    if y0 != 0 or x1 - x0 < 2100:
        return
    L = g(min(3000, x1 - x0 - 600))
    a = g((x0 + x1) / 2 - L / 2)
    p.balconies.append(("LIV", "S", a, a + L, 1500))
    for i, w in enumerate(p.windows):
        if w[0] == "LIV" and w[2] == 0:
            p.windows[i] = (w[0], g((a + a + L) / 2), 0, min(w[3], L - 200), 0, 2400)
            return
    p.windows.append(("LIV", g(a + L / 2), 0, L - 200, 0, 2400))


def _shafts(p):
    """A 400 mm shaft in a free corner of each windowless bath and each wet room that pairs with no other."""
    wet = [r for r in p.rooms if p.kind(r) in ("bathroom", "kitchen", "utility")]
    lit = {w[0] for w in p.windows}
    for r in wet:
        alone = not any(_shared(p.rect(r), p.rect(o)) > 0 for o in wet if o != r)
        if r in lit and not alone:
            continue
        b = p.inner_box(r)
        for sx, sy in ((800, 600), (600, 800), (400, 400)):  # reviewers: a ventilation shaft, not a pipe duct, where it fits
            corners = [(b[0], b[1]), (b[2] - sx, b[1]), (b[0], b[3] - sy), (b[2] - sx, b[3] - sy)]
            free = [c for c in corners if not any(_hit((*c, c[0] + sx, c[1] + sy), f[1:5]) for f in p.furniture)
                    and (sx == 400 or not any(_hit((*c, c[0] + sx, c[1] + sy), z) for z in _zones(p, r)))]
            best = sorted(free, key=lambda c: any(_hit((*c, c[0] + sx, c[1] + sy), z) for z in _zones(p, r)))
            if best:
                cx, cy = best[0]
                p.shafts.append((r, int(cx), int(cy), int(cx + sx), int(cy + sy)))
                break


def _wall_lines(p):
    """Every straight wall line of the plan: collinear room edges merged where they touch or overlap.
    [(axis, c, lo, hi)]: axis 0 = a line along x at y = c, axis 1 = a line along y at x = c."""
    segs = {}
    for r in p.rooms:
        x0, y0, x1, y1 = p.rect(r)
        for ax, c, lo, hi in ((0, y0, x0, x1), (0, y1, x0, x1), (1, x0, y0, y1), (1, x1, y0, y1)):
            segs.setdefault((ax, c), []).append((lo, hi))
    out = []
    for (ax, c), spans in segs.items():
        spans.sort()
        a, b = spans[0]
        for lo, hi in spans[1:]:
            if lo <= b:
                b = max(b, hi)
            else:
                out.append((ax, c, a, b))
                a, b = lo, hi
        out.append((ax, c, a, b))
    return out


def _columns(p):
    """The frame on the walls (reviewers: every beam line carries its columns): a column at each end of every straight
    wall line and at every junction where three or more rooms meet, none within 1.2 m of another; then along every
    wall line no gap over 6 m, a column added at the wall junction nearest the middle of the gap, else at the middle."""
    pts = {}
    for r in p.rooms:
        x0, y0, x1, y1 = p.rect(r)
        for q in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            pts[q] = pts.get(q, 0) + 1
    lines = _wall_lines(p)
    ends = {q for ax, c, lo, hi in lines for q in (((lo, c), (hi, c)) if ax == 0 else ((c, lo), (c, hi)))}
    corner = lambda q: q[0] in (0, p.W) and q[1] in (0, p.D)  # noqa: E731
    order = sorted(set(pts) | ends, key=lambda q: (not corner(q), q not in ends, -pts.get(q, 0), q))
    keep = []
    for q in order:
        if not (corner(q) or q in ends or pts.get(q, 0) >= 3):
            continue
        if all(math.dist(q, k) >= 1200 for k in keep):
            keep.append(q)
    for ax, c, lo, hi in lines:  # no beam over 6 m along any wall line
        for _ in range(20):
            on = sorted(q[ax] for q in keep if q[1 - ax] == c and lo <= q[ax] <= hi)
            gaps = [(b - a, a, b) for a, b in zip(on, on[1:]) if b - a > 6000]
            if not gaps:
                break
            _, a, b = max(gaps)
            mid = (a + b) / 2
            cand = [q[ax] for q in pts if q[1 - ax] == c and a + 1200 <= q[ax] <= b - 1200]
            t = min(cand, key=lambda v: abs(v - mid)) if cand else g(mid)
            keep.append((t, c) if ax == 0 else (c, t))
    # reviewers: never a column in a window or a balcony door: move it to the opening's nearer jamb
    spans = [(w[1] - w[3] / 2, w[1] + w[3] / 2, w[2], True) for w in p.windows if w[2] in (0, p.D)] +             [(w[2] - w[3] / 2, w[2] + w[3] / 2, w[1], False) for w in p.windows if w[1] in (0, p.W)]
    fixed = []
    for q in keep:
        for a, b_, line, horiz in spans:
            v, c = (q[0], q[1]) if horiz else (q[1], q[0])
            if c == line and a - 150 < v < b_ + 150:
                v = a - 150 if v - a < b_ - v else b_ + 150
                q = (g(v), c) if horiz else (c, g(v))
        fixed.append(q)
    return sorted(set(fixed))


def _edges(r):
    x0, y0, x1, y1 = r
    return [(x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)]


def _on_edge(q, e):
    return (e[0] == e[2] == q[0] and e[1] <= q[1] <= e[3]) or (e[1] == e[3] == q[1] and e[0] <= q[0] <= e[2])


def _longest_gap(cols, skip=()):
    best = None
    for axis in (0, 1):
        lines = {}
        for c in cols:
            lines.setdefault(c[axis], []).append(c)
        for line in lines.values():
            line.sort()
            for a, b in zip(line, line[1:]):
                d = math.dist(a, b)
                if (a, b) not in skip and (not best or d > best[0]):
                    best = (d, a, b)
    return best


SPLIT = {"theatre": ("AV and equipment store", 1.5), "study": ("Store", 1.6)}
SPLIT_KEYS = ("THR", "STU")


def _split_long(rects, L):
    """Reviewers: a theatre or study longer than its proportion carries its far end as a separate room (a sound lock
    and AV store for the theatre, a store for the study), split across the room's length, so the room keeps 1:1.5-1.6.
    Returns (rects, {new key: (name, kind, zone)})."""
    out, extra = dict(rects), {}
    for k, r in rects.items():
        kind = L.get(k, {}).get("kind")
        if kind not in SPLIT:
            continue
        name, ratio = SPLIT[kind]
        x0, y0, x1, y1 = r
        w, d = x1 - x0, y1 - y0
        short, long_ = min(w, d), max(w, d)
        cut = long_ - g(short * ratio)
        if cut < 1500:
            continue
        lobs = [rects[q] for q in rects if q.startswith("LOB")]
        W_ = max(q[2] for q in rects.values())
        D_ = max(q[3] for q in rects.values())
        if kind == "study" and ((w >= d and (x0 == 0 or x1 == W_)) or (w < d and (y0 == 0 or y1 == D_))):
            continue  # a study lit from its far end: the store would take its window
        if w >= d:  # the room keeps the end on its passage, the store takes the far end
            lo_end = any(q[2] == x0 and q[1] < y1 and y0 < q[3] for q in lobs)
            out[k], out[k + "S"] = ((x0, y0, x1 - cut, y1), (x1 - cut, y0, x1, y1)) if lo_end else ((x0 + cut, y0, x1, y1), (x0, y0, x0 + cut, y1))
        else:
            lo_end = any(q[3] == y0 and q[0] < x1 and x0 < q[2] for q in lobs)
            out[k], out[k + "S"] = ((x0, y0, x1, y1 - cut), (x0, y1 - cut, x1, y1)) if lo_end else ((x0, y0 + cut, x1, y1), (x0, y0, x1, y0 + cut))
        extra[k + "S"] = (name, "pantry", "private")
    return out, extra


def draw(spec, tree, geom, name="Plan"):
    """The laid-out tree as a full Plan: rooms, doors, open ways, windows, shafts, fixtures, furniture, columns."""
    W, D, rects = geom
    L = spec["leaves"]
    rects, extra = _split_long(rects, L)
    rooms = {k: extra[k] if k in extra else (L[k]["name"] if k in L else "Bedroom lobby", L[k]["kind"] if k in L else "hall",
                                             L[k]["zone"] if k in L else "semi-private") for k in rects}
    rooms = {k: v + tuple(map(int, rects[k])) for k, v in rooms.items()}
    p = Plan(name, W, D, rooms, [], [], [], blocks=S.BLOCKS)
    notes = []
    ent = sorted([(s, L_) for s, L_ in ((s, _outer(rects["FOY"], s, W, D)) for s in "NWES") if L_ >= 1500],
                 key=lambda t: ((0 if t[0] == "S" else 2) if spec.get("buildable") else ("NWES".index(t[0]) if t[0] in "NS" else 1), -t[1]))
    # a house is entered from its road (the south facade here); a flat from its core
    x0, y0, x1, y1 = rects["FOY"]
    if ent:  # the front door at the end of its wall away from the living room, so the way in is round a corner
        s = ent[0][0]
        lv = rects["LIV"]
        if s in "NS":
            turn = x1 - x0 >= 2400
            far_lo = abs((lv[0] + lv[2]) / 2 - x0) > abs((lv[0] + lv[2]) / 2 - x1)
            dx = (g(x0 + WALL / 2 + 650) if far_lo else g(x1 - WALL / 2 - 650)) if turn else g((x0 + x1) / 2)
            p.doors.append(("D-ENT", "OUT", "FOY", dx, D if s == "N" else 0, 1000))
        else:
            turn = y1 - y0 >= 2400
            far_lo = abs((lv[1] + lv[3]) / 2 - y0) >= abs((lv[1] + lv[3]) / 2 - y1)  # level: the door at the front end
            dy = (g(y0 + WALL / 2 + 650) if far_lo else g(y1 - WALL / 2 - 650)) if turn else g((y0 + y1) / 2)
            p.doors.append(("D-ENT", "OUT", "FOY", 0 if s == "W" else W, dy, 1000))
    # open ways: the foyer to the living, dining, pooja and lobbies; living to dining
    for a, b in (("FOY", "LIV"), ("LIV", "DIN"), ("FOY", "POO"), ("LIV", "POO"), ("DIN", "POO"), ("FOY", "STR"), ("LIV", "STR")):
        if a in rects and b in rects and _shared(rects[a], rects[b]) >= 1000 and not (b in ("POO", "STR") and any(b in q[:2] for q in p.passages)):
            _open(p, a, b)
    ent_d = next((d for d in p.doors if d[0] == "D-ENT"), None)
    if ent_d and any(q[:2] == ("FOY", "LIV") for q in p.passages):  # owner/reviewers: no straight view from the front
        hz, c, lo, hi = _seg(p, "FOY", "LIV")  # door into the living room: the way in at the far end from the door
        dc = ent_d[3] if hz else ent_d[4]  # the door's centre along the shared wall's direction
        far = hi if abs(hi - dc) >= abs(lo - dc) else lo
        w = min(1500, abs(far - dc) - 500 - 250)  # 250 mm of solid wall past the door leaf
        if w >= 900:
            a_, b_ = (g(far - w), g(far)) if far == hi else (g(far), g(far + w))
            i = next(i for i, q in enumerate(p.passages) if q[:2] == ("FOY", "LIV"))
            p.passages[i] = ("FOY", "LIV", a_, c, b_, c) if hz else ("FOY", "LIV", c, a_, c, b_)
    for lb in ("LOB", "LOB2"):
        if lb in rects:
            _lobby_way(p, lb, notes)
    links = []
    for s in spec["suites"]:
        bd, dr, ba = s["bed"], s["dress"], s["bath"]
        lob = max((x for x in ("LOB", "LOB2") if x in rects),  # a wing's suites open off their own lobby
                  key=lambda x: max(_shared(rects[x], rects[bd]), _shared(rects[x], rects[dr]) if dr else 0))
        if _shared(rects[lob], rects[bd]) >= 1350 or not dr:
            links.append((lob, bd))
        else:  # entered past the wardrobe alcove
            links.append((lob, dr))
        if dr:
            if spec["leaves"][dr].get("alcove") or _shared(rects[bd], rects[dr]) >= 1100:
                # owner: bedroom -> open walk-in -> one door to the toilet; a walk-in that is also the way in keeps a wall
                # for its wardrobe (a 1.2 m arch, not open its whole width)
                _open(p, bd, dr, 1200 if (lob, dr) in links else None)
            else:
                links.append((bd, dr))
        if ba:
            common = "PWD" not in rects and s is spec["suites"][-1] and len(spec["suites"]) > 1 and                 any(_shared(rects[lb], rects[ba]) >= 1150 for lb in ("LOB", "LOB2") if lb in rects)
            if common:  # reviewers: with no powder room, the last suite's bath is the common toilet, on the passage
                links.append((max((lb for lb in ("LOB", "LOB2") if lb in rects), key=lambda lb: _shared(rects[lb], rects[ba])), ba))
            else:
                src = next((x for x in (dr, bd, "LOB") if x and _shared(rects[x], rects[ba]) >= 1150), bd)
                links.append((src, ba))
    for k in spec["lob"]:
        lb = max((x for x in ("LOB", "LOB2") if x in rects), key=lambda x: _shared(rects[x], rects[k]))
        links.append((lb if _shared(rects[lb], rects[k]) >= 1050 else "LIV", k))
    links.append(("DIN", "KIT"))
    links += [(k[:-1], k) for k in rects if k[:-1] in SPLIT_KEYS and k.endswith("S") and k[:-1] in rects]  # the split stores
    if "LFT" in rects:  # the lift opens on the stair hall or the foyer
        links.append((next((x for x in ("LIV", "STR") if x in rects and _shared(rects[x], rects["LFT"]) >= 1100), "LIV"), "LFT"))
        # on the living room / lounge, step-free on both floors (a dogleg's far wall is its half-landing); never off the foyer
    for k, srcs in (("UTL", ("KIT",)), ("PAN", ("KIT", "DIN")), ("STF", ("UTL", "KIT", "PAN")), ("SWC", ("STF", "UTL"))):
        if k in rects:
            links.append((next((x for x in srcs if x in rects and _shared(rects[x], rects[k]) >= 1000), srcs[0]), k))
    for a, b in links:
        try:
            _door(p, a, b)
        except Refuse as e:
            notes.append(str(e))
    if "UTL" in rects and _outer(rects["UTL"], "N", W, D) >= 1500:  # the service door: staff and deliveries in by the utility
        ux0, _, ux1, _ = rects["UTL"]
        p.doors.append(("D-SVC", "OUT", "UTL", g((ux0 + ux1) / 2), D, 900))
    _windows(p)
    if not spec.get("buildable"):  # a house on its plot: the living room opens on the front garden; a 1.5 m balcony slab
        _balcony(p)                # would take half the 3 m setback the drive and the steps need (site.py)
    # fixtures and furniture
    for r in p.rooms:
        kind = p.kind(r)
        ok = True
        if kind == "bathroom":
            ok = _fixtures(p, r, shower=r not in ("PWD", "SWC"))
        elif kind == "bedroom":
            ok = _furnish_bed(p, r)
        elif kind == "living":
            ok = _furnish_living(p, r)
        elif kind == "dining":
            ok = _furnish_dining(p, r)
        elif kind == "theatre":  # reviewers: seating facing the screen, not a TV unit alone
            ok = any(_furnish_living_with(p, r, sw, v) for v in (3000, 0) for sw in (SIZES["sofa 3s"][0], 1800)) or                 _place_any(p, r, [("tv unit", *SIZES["tv unit"], 0, 0)])
            fs = [i for i, f_ in enumerate(p.furniture) if f_[0] in ("sofa 3s", "coffee table", "tv unit")][-3:]
            if len(fs) == 3:  # reviewers: seats about 3.5 m from the screen, not against the back wall
                tv_, so_ = p.furniture[fs[0]], p.furniture[fs[1]]
                for ax in (0, 1):
                    gap_ = (so_[1 + ax] - tv_[3 + ax]) if so_[1 + ax] > tv_[1 + ax] else (tv_[1 + ax] - so_[3 + ax])
                    if gap_ > 4000 and (abs(so_[1] - tv_[1]) > abs(so_[2] - tv_[2])) == (ax == 0):
                        mv = (gap_ - 3500) * (-1 if so_[1 + ax] > tv_[1 + ax] else 1)
                        for i in fs[1:]:
                            f_ = list(p.furniture[i])
                            f_[1 + ax] += mv
                            f_[3 + ax] += mv
                            p.furniture[i] = tuple(f_)
        elif kind == "study":
            ok = _place_any(p, r, [("desk", *SIZES["desk"], 0, 0)])
        elif kind == "kitchen" and spec["leaves"]["KIT"].get("island"):  # the brief's island, 1.07 m aisles round it
            b_ = p.inner_box(r)
            lx = b_[2] - b_[0] >= b_[3] - b_[1]
            short_ = (b_[3] - b_[1]) if lx else (b_[2] - b_[0])
            if short_ >= 600 + 1070 + 900 + 1070:
                cx, cy = (b_[0] + b_[2]) / 2, (b_[1] + b_[3]) / 2
                L_, T_ = min(1800, ((b_[2] - b_[0]) if lx else (b_[3] - b_[1])) - 2 * 1070 - 1200), 900
                if L_ >= 1200:
                    p.furniture.append(("island", cx - (L_ if lx else T_) / 2, cy - (T_ if lx else L_) / 2,
                                        cx + (L_ if lx else T_) / 2, cy + (T_ if lx else L_) / 2, 0 if lx else 90))
                    if not (_clear(p, p.furniture[-1:], r) and _inside(p, r, p.furniture[-1:])):
                        p.furniture.pop()
        elif kind == "wardrobe":  # the wardrobe itself, along the alcove's longest closed wall
            b_ = p.inner_box(r)
            L_ = max(b_[2] - b_[0], b_[3] - b_[1]) - 100
            ok = any(_place_any(p, r, [("wardrobe", w_, d_, 0, 0)]) for d_ in (600, 550, 450) for w_ in (3000, 2700, 2400, 2100, 1800, 1500, 1200, 900) if w_ <= L_)
            if not ok and "BR" + r[2:] in p.rooms:  # a walk-in that is also the way in, too open for a wardrobe: the
                bed_r = "BR" + r[2:]  # wardrobe on a bedroom wall, clear of the bed and its bedsides
                bb = p.inner_box(bed_r)
                inside = lambda f_: bb[0] <= (f_[1] + f_[3]) / 2 <= bb[2] and bb[1] <= (f_[2] + f_[4]) / 2 <= bb[3]  # noqa: E731
                for w_ in (2400, 1800, 1500, 1200):
                    others = [f_[1:5] for f_ in p.furniture if inside(f_)]
                    if _place_any(p, bed_r, [("wardrobe", w_, 600, 0, 0)]):
                        if not any(_hit(p.furniture[-1][1:5], o) for o in others):
                            ok = True
                            break
                        p.furniture.pop()
            if ok and p.furniture[-1][3] - p.furniture[-1][1] < 2100 and p.furniture[-1][4] - p.furniture[-1][2] < 2100:
                # reviewers: a run under 2.1 m: a second run on another wall (an L), if a 900 mm aisle stays clear
                n0, first = len(p.furniture), p.furniture[-1][1:5]
                done = False
                for w_ in (1500, 1200, 900):
                    for side in _walls_by_use(p, r):
                        lo, hi = (b_[0], b_[2]) if side in "SN" else (b_[1], b_[3])
                        for along in sorted(range(int(lo) + 300, int(hi) - 299, 150), key=lambda t: abs(t - (lo + hi) / 2)):
                            if _place(p, r, [("wardrobe", w_, 600, 0, 0)], side, along=along):
                                f2 = p.furniture[-1][1:5]
                                perp = ((first[2] - first[0]) >= (first[3] - first[1])) != ((f2[2] - f2[0]) >= (f2[3] - f2[1]))
                                if perp and not _hit(f2, first) and _aisle(p, r) >= 850:  # an L, never two facing runs
                                    done = True
                                    break
                                del p.furniture[n0:]
                        if done:
                            break
                    if done:
                        break
        elif r == "FOY":
            ok = _place_any(p, r, [("console", 1200, 400, 0, 0)]) or _place_any(p, r, [("console", 800, 350, 0, 0)])
        elif r == "POO":
            ok = _place_any(p, r, [("console", 900, 400, 0, 0)]) or _place_any(p, r, [("console", 600, 350, 0, 0)])
        if not ok:
            notes.append(f"{p.rooms[r][0]}: no furniture layout clear of its openings")
    _shafts(p)
    S._daylight(p)
    p.columns = _columns(p)
    return p, notes


# ---- the alternatives -------------------------------------------------------------------------------------------------

def _measure(p, spec, tree, notes, arrangement):
    checks = p.checks("FOY")
    brief = {"bhk": spec["bhk"], "carpet_sqft": (spec["carpet"] or 0) / 0.0929}
    m = Q.measure(p, brief)
    circ = sum(p.area(r) for r in p.rooms if p.kind(r) == "hall")
    carpet = sum(p.area(r) for r in p.rooms)
    spans = _spans(p)
    failed = Plan.failing(checks)  # the hard rules; an advisory miss (rect_plan.ADVISORY) is reported and costs score only
    advisory = [n for n, ok, _ in checks if not ok and n not in failed]
    score = 1000 * len(failed) + 200 * len(advisory) + 25 * len(m["findings"]) + 250 * len(notes) + 300 * max(0, spans["max_mm"] / 1000 - 6.0) +         40 * max(0, 100 * circ / carpet - 13)
    lim = 18 if spec.get("buildable") else 15  # a narrow house's side passage: up to 18 % (Plan.checks' own limit)
    gates = {"all rule checks pass": not failed, f"circulation <= {lim} %": 100 * circ / carpet <= lim,
             "carpet within 10 % of the brief": m["carpet_ratio"] is None or abs(m["carpet_ratio"] - 1) <= LIM["carpet_tol"],
             "every room furnished clear of its openings": not notes, "no span over 6.5 m": spans["max_mm"] <= 6500}
    if spec.get("buildable"):  # a house on its plot: its outer faces inside the buildable box (the setbacks)
        faces = spec.get("faces") or spec["buildable"]
        gates["inside the plot's setbacks at its outer faces"] = p.W <= faces[0] + 1 and p.D <= faces[1] + 1
    return {"arrangement": arrangement, "title": ARRANGEMENTS[arrangement], "footprint_mm": [p.W, p.D],
            "carpet_m2": round(carpet, 1), "circulation_pct": round(100 * circ / carpet, 1), "checks_passed": len(checks) - len(failed) - len(advisory),
            "checks": len(checks), "failing": failed, "advisory_failing": advisory, "quality": m, "spans": spans, "notes": notes, "score": round(score, 1),
            "gates": gates, "gates_passed": all(gates.values()),
            "tree": tree}


def _spans(p):
    """The longest clear span between columns along each column line (structural evaluation, not a design)."""
    xs = sorted({x for x, _ in p.columns})
    ys = sorted({y for _, y in p.columns})
    edges = [e for r in p.rooms for e in _edges(p.rect(r))]
    on_wall = lambda q0, q1: any(_on_edge(((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2), e) for e in edges)  # noqa: E731
    worst = 0  # a span is a beam between two columns along a wall; columns that merely share a line are not one
    for x in xs:
        col = sorted(y for cx, y in p.columns if cx == x)
        worst = max([worst] + [b - a for a, b in zip(col, col[1:]) if on_wall((x, a), (x, b))])
    for y in ys:
        row = sorted(x for x, cy in p.columns if cy == y)
        worst = max([worst] + [b - a for a, b in zip(row, row[1:]) if on_wall((a, y), (b, y))])
    return {"columns": len(p.columns), "max_mm": worst}


UPPER = {"LIV": ("{lounge}", "living", "public"), "FOY": ("Reading nook", "room", "public"), "DIN": ("Library", "study", "semi-private"),
         "KIT": ("Home office", "study", "semi-private"), "UTL": ("Laundry", "utility", "service"),
         "POO": ("Store", "pantry", "semi-private"), "STF": ("Store", "pantry", "service")}
UPPER_COMPACT = dict(UPPER, KIT=("Store", "pantry", "semi-private"))  # compact flats: the small kitchen's floor above is a store, not a study that must reach 7.5 m2
KEEP_FURN = ("bedroom", "wardrobe", "bathroom", "living", "theatre")


def _area_of(p, s):
    return sum((p.rect(k)[2] - p.rect(k)[0]) * (p.rect(k)[3] - p.rect(k)[1]) for k in (s["bed"], s["dress"], s["bath"]) if k)


def _stack_upper(p, spec):
    """The first floor of a stacked G+1 on the ground floor's own walls: every suite position carries up (the master and
    the upper suites take them, a spare one becomes a study with a store and a common bath); the living room becomes the
    family lounge, the space over the foyer a reading nook, the dining a library, the kitchen a pantry; stair, lift,
    passages and wet rooms stack. Entered from the stair."""
    ups = list(spec["upper"])
    names = {}
    for s in sorted(spec["suites"], key=lambda s: -_area_of(p, s)):  # the master takes the biggest suite position
        u = ups.pop(0) if ups else None
        if u:
            names[s["bed"]] = (u["bed"], "bedroom", "private")
            if s["dress"]:
                names[s["dress"]] = (u["dress"] or u["bed"] + " wardrobe", "wardrobe", "private")
            if s["bath"]:
                names[s["bath"]] = (u["bath"] or u["bed"] + " bath", "bathroom", "private")
        else:
            names[s["bed"]] = ("Study", "study", "private")  # a study suite: its wardrobe and bath stay its own
            if s["dress"]:
                names[s["dress"]] = ("Study wardrobe", "wardrobe", "private")
            if s["bath"]:
                names[s["bath"]] = ("Study bath", "bathroom", "private")
    q = p.copy()
    q.name = p.name + " - first floor"
    for r, v in p.rooms.items():
        nk = names.get(r) or (UPPER_COMPACT if LIM is LIM_COMPACT else UPPER).get(r)
        if nk:
            q.rooms[r] = (nk[0].format(lounge=spec["lounge"]),) + tuple(nk[1:]) + tuple(v[3:])
    q.doors = [d for d in p.doors if "OUT" not in d[1:3]]
    q.furniture = [f_ for f_ in p.furniture if (own := next((r for r in q.rooms if q.rect(r)[0] <= (f_[1] + f_[3]) / 2 <= q.rect(r)[2]
                                                            and q.rect(r)[1] <= (f_[2] + f_[4]) / 2 <= q.rect(r)[3]), None))
                   and q.kind(own) in KEEP_FURN and q.kind(own) == p.kind(own)]  # the lounge keeps the living room's seating
    for r in q.rooms:
        if q.kind(r) == "study":
            _place_any(q, r, [("desk", *SIZES["desk"], 0, 0)])
    return q


PER = 6  # runners-up drawn per arrangement (plan_review.compact_options widens it to find a plan that fits a narrow plot)
NARROW_COLUMN = False  # the side-column typology (_narrow_column_variants): built, but no brief passes the checks with it yet (2026-11-15)
FREE = False  # plan_review.compact_options with a compact programme: the seeded packing search is offered
NARROW = False  # plan_review.compact_options: the narrow-front arrangement is offered (never in the standard planner)
ASPECTS = None  # plan_review.compact_options: narrower footprint proportions for a narrow plot
PICK_FILTER = None  # plan_review.compact_options: keeps the options that fit the plot box (the plan is drawn free, then chosen by fit)


def alternatives(prog, seed=1, per=None):
    per = per or PER
    """Each arrangement's best variants drawn in full and measured; the best of each, best first: [(report, plan)].
    A plan that fails a gate is still returned, last, with the gates it fails named (never shown as good). A house
    whose plot cannot take any plan at its outer faces is planned on the wall centres instead, its setback gate
    failing with the margins it leaves (named, never hidden; better than an unrelated fallback plan)."""
    spec = _spec(prog)
    out = _alternatives(spec, prog, per)
    if spec.get("buildable") and not any(r["gates_passed"] for r, _ in out):
        loose = dict(spec, buildable=[v + 2 * OUTSIDE for v in spec["buildable"]], faces=spec["buildable"])
        more = _alternatives(loose, prog, per)
        for r, p in more:
            r["setback_shortfall_mm"] = [round(max(0, p.W - spec["buildable"][0]) / 2), round(max(0, p.D - spec["buildable"][1]))]
        legal = "inside the plot's setbacks at its outer faces"  # a byelaw breach outranks an efficiency gate
        out = sorted(out + more, key=lambda t: (not t[0]["gates_passed"], not t[0]["gates"].get(legal, True),
                                                sum(not v for v in t[0]["gates"].values()), t[0]["score"]))
    return out


def _alternatives(spec, prog, per):
    out = []
    for top in ARRANGEMENTS:
        if top == "narrow" and not NARROW:
            continue
        if top == "free" and not (FREE and spec.get("buildable") and spec["floors"] == 1):  # a duplex needs its upper floor drawn too: not yet
            continue
        drawn, labels = [], set()
        for score, hard, soft, v, tree, geom, notes in search(spec, top):
            if (hard and not (top in ("narrow", "free") and hard <= (4.5 if top == "free" else 3.5))) or v["label"] + str(geom[:2]) in labels:  # narrow: drawn and judged by the real checks
                continue
            labels.add(v["label"] + str(geom[:2]))
            p, dn = draw(spec, tree, geom, name=prog.get("name") or "Plan")
            rep_ = _measure(p, spec, tree, dn, top)
            if spec["floors"] == 2:  # the first floor stacked on these walls, its checks in the gates
                up = _stack_upper(p, spec)
                bad = Plan.failing(up.checks("STR"))  # arrival: the stair head
                rep_["upper"], rep_["gates"]["first floor checks pass"] = up, not bad
                rep_["gates_passed"] = rep_["gates_passed"] and not bad
                rep_["upper_failing"] = bad
            rep_["variant"], rep_["soft_cost"] = v["label"], round(soft)
            rep_["score"] = round(rep_["score"] + soft, 1)
            drawn.append((rep_, p))
            if len(drawn) >= per if top != "free" else sum(bool(r_["gates_passed"]) for r_, _ in drawn) >= per:  # the packing search draws on until `per` pass
                break
        drawn.sort(key=lambda t: (not t[0]["gates_passed"], t[0]["score"]))
        if drawn:
            drawn[0][0]["_more"] = drawn[1:]  # the arrangement's runners-up: options() may offer one that differs enough
        else:
            spec.setdefault("_empty", []).append(top)
        out += drawn[:1]
    out.sort(key=lambda t: (not t[0]["gates_passed"], t[0]["score"]))
    return out


MAIN = ("living", "dining", "kitchen", "bedroom")  # the rooms an owner compares options by (and the foyer)


def _differs(p, q, share=0.3):
    """Genuinely another plan: another footprint, or at least `share` of the main rooms (living, dining, kitchen,
    bedrooms, foyer) placed elsewhere (a corner moved over 600 mm) - from p, from p mirrored left-right and from p
    mirrored front-back alike, so a flipped copy of the same design is not offered as another option."""
    if abs(p.W - q.W) > 600 or abs(p.D - q.D) > 600:
        return True
    both = [r for r in p.rooms if r in q.rooms and (p.kind(r) in MAIN or r == "FOY")]
    if not both:
        return True
    flips = (lambda r: r, lambda r: (p.W - r[2], r[1], p.W - r[0], r[3]), lambda r: (r[0], p.D - r[3], r[2], p.D - r[1]))
    for flip in flips:
        moved = sum(max(abs(a - b) for a, b in zip(flip(p.rect(r)), q.rect(r))) > 600 for r in both)
        if moved / len(both) < share:
            return False
    return True


def _pick(alts, n=3):
    """Up to n options for the owner: every arrangement's best that passes its gates, then runners-up that pass and
    differ from all chosen, then the best that fail (marked). Returns (chosen, why) - why names a short list."""
    if PICK_FILTER:
        alts = PICK_FILTER(alts)
    passing = [t for t in alts if t[0]["gates_passed"]]
    chosen = []
    for t in passing:
        if len(chosen) < n and all(_differs(t[1], c[1]) for c in chosen):
            chosen.append(t)
    more = sorted((m for t in alts for m in t[0].get("_more", []) if m[0]["gates_passed"]), key=lambda m: m[0]["score"])
    for m in more:
        if len(chosen) < n and all(_differs(m[1], c[1]) for c in chosen):
            chosen.append(m)
    good = len(chosen)
    for t in alts:
        if len(chosen) < n and t not in chosen and not t[0]["gates_passed"]:
            chosen.append(t)
    why = None
    if good < n:
        parts = [f"{good} plan{'s' if good != 1 else ''} passed every gate and differed enough from the others"]
        failing = sorted({t[0]["arrangement"] for t in alts if not t[0]["gates_passed"]})
        if failing:
            parts.append(f"the {', '.join(failing)} arrangement{'s' if len(failing) > 1 else ''} failed a gate")
        if len(alts) < len(ARRANGEMENTS):
            parts.append(f"{len(ARRANGEMENTS) - len(alts)} arrangement(s) found no plan meeting the hard planning rules")
        why = "; ".join(parts)
    kinds = {t[0]["arrangement"] for t in chosen[:good]}
    if good > 1 and len(kinds) == 1:  # all from one arrangement: say so, the owner is choosing proportions, not zoning
        why = ((why + "; ") if why else "") + (f"the options share one arrangement ({next(iter(kinds))}), varied in proportion; "
                                                f"{len(ARRANGEMENTS) - len(alts)} other arrangement(s) found no plan meeting the hard planning rules")
    return chosen, why


def solve(prog, seed=1):
    alts = alternatives(prog, seed)
    if not alts:
        raise Unsupported("no arrangement met the hard planning rules")
    rep, p = alts[0]
    return {"plan": p, "entry": "FOY", "checks": p.checks("FOY"), "report": rep, "upper": [], "stair": None}


def options(prog, facing="S", seed=1):
    """layout_solver.options' shape: up to three options (_pick), each turned to `facing`; a G+1 programme stacks its
    first floor on the ground floor's walls. Only a programme this planner cannot draw falls back to layout_solver."""
    try:
        alts, why = alternatives(prog, seed), "no arrangement met the hard planning rules"
    except Unsupported as e:
        alts, why = [], str(e)
    if not alts:  # said, never silent: the old solver's plan is marked as the fallback it is (CI-001 critic, finding 1)
        old = S.options(prog, facing)
        for o in old:
            o["assess"]["fallback"] = f"drafted by the old layout_solver: the new planner does not draw this programme yet ({why})"
            o["title"] = "Fallback (old solver): " + o["title"]
        return old
    t = S.FACING_TURN[facing]
    out = []
    alts, short = _pick(alts)
    for key, (rep, p) in zip("ABC", alts):
        q = p.transformed(t)
        rep = {k: v for k, v in rep.items() if k not in ("tree", "_more")}
        a = S.assess(q, "FOY", facing, prog.get("carpet_m2"))
        a["quality"] = {"carpet_ratio": rep["quality"]["carpet_ratio"], "rooms_in_range": rep["quality"]["rooms_in_range"],
                        "findings": [f["detail"] for f in rep["quality"]["findings"]]}
        up = rep.pop("upper", None)
        floors = [{"name": "Ground" if up else "Apartment", "entry": "FOY", "plan": q, "origin": (0, 0)}]
        stair = None
        if up:  # the stacked first floor, turned with the ground floor; the stair rect in the solver's frame
            floors.append({"name": "First", "entry": "STR", "plan": up.transformed(t), "origin": (0, 0)})
            stair = {"rect": list(p.inner_box("STR")), "turn": t, "W0": p.W, "D0": p.D}
            a2 = floors[1]["plan"].checks("STR")
            a["checks"] += len(a2)
            a["checks_passed"] += sum(ok for _, ok, _ in a2)
            a["failing"] += [f"First: {n}" for n in Plan.failing(a2)]
            a["advisory_failing"] += [f"First: {n}" for n, ok, _ in a2 if not ok and n not in Plan.failing(a2)]
        if short:
            a["options_note"] = short  # fewer than three options: why, never silent
        twin = next((o for o in out if o["report"]["title"] == rep["title"]), None)  # a runner-up of the same arrangement
        title = rep["title"].capitalize() + (f" (a variant of {twin['key']}: {rep.get('variant', '')})" if twin else "")
        if a["failing"] or not rep.get("gates_passed", True):
            title = "Does not meet every rule: " + title
        out.append({"key": key, "title": title,
                    "plan": q, "entry": "FOY", "report": rep, "floors": floors, "stair": stair, "terraces": [], "assess": a})
    return out


def from_brief(brief, out_dir):
    """layout_solver.from_brief with this planner's options (the same files, report and listing). A brief with an
    "apartment" block (flats a floor round a lobby and stair core) goes to apartment.py, one with a "commercial" block
    (restaurant, office, shop) to commercial.py: a refusal there is a ValueError naming the rule."""
    if isinstance(brief.get("apartment"), dict):
        from . import apartment
        return apartment.from_brief(brief, out_dir)
    if isinstance(brief.get("commercial"), dict):
        from . import commercial
        return commercial.from_brief(brief, out_dir)
    return S.from_brief(brief, out_dir, options_fn=options)
