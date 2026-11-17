"""CI-002: every drafted plan option is cross-checked, scored against named rules, and ranked; a brief that cannot fit gets the
largest plan that does.

    draft(brief, out_dir, ai=True, report=None, asker=None) -> planner.from_brief's result plus
        {"review": {"ranking": [...], "ai": {...}, "fallback": {...} | None}} and on each option listing entry "review".

Per option (`review_option`):
  code      the plan's own non-advisory checks (rect_plan.Plan.checks, every floor) plus "the footprint fits the plot's buildable
            box"; each carries the rule it rests on (knowledge/rules.json id and value, or a plan check id, "plan:...").
  advisory  good practice, not code: rect_plan.ADVISORY misses plus kitchen-dining adjacency, bedroom privacy from the entrance,
            toilet not opening into or in sight of kitchen / dining, a free wardrobe wall, a bed wall without a window,
            furniture fit per room, circulation <= 15 % (circulation.share). Each miss carries its measured numbers and a fix.
  vastu     optional advice, never scored.
  score     10 - 2 per failed code check - 0.5 per advisory miss left without an explanation (never below 0). 10.0 means every code
            check passes and every advisory miss is explained; `advisory_missed` still says how many there are, and ranking breaks
            ties on it. Nothing here is a code-compliance certificate: the rules are NBC / MBBL restated in knowledge/ plus office practice.
  ai        the local reviewers (Ollama) and any cloud AI the owner already connected (review_ai.review), sent only this
            plan's rooms, sizes and checks, plus the rules above. A finding must cite a rule id from that list; one that does not is
            kept but marked advisory. The AI can only lower the combined score (25 % weight), never raise it above the rules' score.
"""

import math
import os
import re
import sys
import threading

from . import knowledge as K
from .rect_plan import ADVISORY, Plan

AI_BUDGET_S = 120.0  # total wait for the AI part of a draft; options still unanswered keep the rule score
CIRC_GOOD = 15.0  # circulation.share: good to 15 % of carpet, wasteful above 20 %
CODE_COST, UNEXPLAINED_COST, AI_WEIGHT = 2.0, 0.5, 0.25
FIT_TOL = 100  # mm: the footprint may overshoot the buildable box by this much (a wall face)

# plan check name (prefix) -> (plan check id, knowledge rule ids it rests on). Checks with no entry are the plan's own zoning
# rules (owner's brief 2026-11-12): id "plan:zoning".
CHECK_RULES = [
    ("size ", "plan:room-size", ("room.habitable_min", "room.kitchen_min", "room.width_min", "bath.area_min")),
    ("corridors and halls", "plan:corridor-width", ("corridor.doors_open_into",)),
    ("doors: widths", "plan:door-width", ("door.main_min", "bedroom.door_min", "bath.door_min")),
    ("doorways and passages", "plan:door-clearance", ("corridor.doors_open_into",)),
    ("daylight", "plan:daylight", ("kitchen.window",)),  # the 1/10 floor-area ratio is carried by this IN rule
    ("ventilation", "plan:bath-ventilation", ("bath.ventilation",)),
    ("beds: >= 600", "plan:bed-clearance", ("bed.side_min",)),
    ("circulation <= 18", "plan:circulation", ("circulation.share",)),
    ("services:", "plan:wet-stack", ("plumb.wet_cluster",)),
    ("windows: every window", "plan:windows", ("str.window_sill",)),
    ("first floor", "plan:stair", ("stair.riser_max", "stair.tread_min", "stair.width_min")),
]
RELEVANT = ("room.habitable_min", "room.kitchen_min", "room.width_min", "room.height_min", "bedroom.width_min", "bedroom.sizes_in",
            "bedroom.door_min", "bath.area_min", "bath.ventilation", "bath.door_min", "door.main_min", "kitchen.window",
            "stair.riser_max", "stair.tread_min", "stair.width_min", "str.walls", "str.column_grid", "str.window_sill",
            "circulation.share", "corridor.doors_open_into", "bed.side_min", "wardrobe.depth", "dining.chair_wall_min",
            "plumb.wet_cluster")
PLAN_RULES = {"plan:zoning": "no room opens off the foyer; bedrooms deeper than every public room; closed door between kitchen / living and the bedroom wing",
              "plan:room-size": "NBC minimum area and clear width per room type", "plan:corridor-width": "halls and corridors >= 1000 mm clear",
              "plan:door-width": "front door >= 1000, bath >= 750, others >= 800 mm, 100 mm nibs", "plan:door-clearance": "600 mm clear both faces of a door",
              "plan:daylight": "glazing >= 1/10 of the floor in every habitable room", "plan:bath-ventilation": "a bath without a window has its own shaft",
              "plan:bed-clearance": ">= 600 mm both long sides of a double bed", "plan:circulation": "circulation <= 18 % of carpet (code-side limit of this planner)",
              "plan:wet-stack": "every wet room pairs with another or has its own shaft", "plan:windows": "windows only in outer walls",
              "plan:stair": "first-floor stair head and arrival", "plan:plot-fit": "the footprint fits the buildable box the programme assumes (3 m front, 1.5 m rear, 1 m sides; 1.5 m, 1 m and 0.6 m on a plot under 120 m2: assumed, check the local byelaws)",
              "plan:overlap": "rooms do not overlap and tile the footprint", "plan:sanitary": "sanitary fixtures do not overlap"}


def rule_text(rid):
    r = K.rules().get(rid)
    return f"{rid}: {r['statement']} = {r['value']} {r['unit']} ({r['region']})" if r else f"{rid}: {PLAN_RULES.get(rid, '')}"


def known_ids():
    return set(K.rules()) | set(PLAN_RULES)


def _cite(name):
    for pre, cid, kids in CHECK_RULES:
        if name.startswith(pre) or ("First: " + pre) == name[:len(pre) + 7]:
            return {"id": cid, "rules": [rule_text(k) for k in kids if k in K.rules()], "rule_ids": [k for k in kids if k in K.rules()]}
    if name.startswith(("rooms do not overlap", "rooms tile")):
        return {"id": "plan:overlap", "rules": [], "rule_ids": []}
    if name.startswith("sanitary"):
        return {"id": "plan:sanitary", "rules": [], "rule_ids": []}
    return {"id": "plan:zoning", "rules": [], "rule_ids": []}


ADV_NOTES = {  # rect_plan advisory check (name prefix) -> (id, why it happens, the fix)
    "toilet doors": ("adv:toilet-door-sight", "a toilet door lies on a sight line from the front door or the middle of the living / dining room", "turn the door onto a lobby or add a screen"),
    "master bedroom is the largest": ("adv:master-largest", "another bedroom was drawn larger than the master", "swap the two rooms or trim the larger one"),
    "living room no smaller": ("adv:living-vs-master", "the master bedroom is larger than the living room", "enlarge the living room or trim the master"),
    "room proportions": ("adv:room-proportions", "the room is a strip (long side over 1.75 x the short)", "split the long room or re-proportion the grid"),
    "bath proportions": ("adv:bath-proportions", "the bath is long and narrow", "widen it or turn its fixtures into a row of 1500+ mm width"),
    "wet rooms cluster": ("adv:wet-cluster", "baths are spread over more stacks than ceil(baths / 2) + 1", "move baths back to back on shared walls"),
    "a common toilet": ("adv:common-toilet", "the only toilets are reached through bedrooms", "open one toilet onto the passage"),
}


# ---- geometry helpers ------------------------------------------------------------------------------------------------

def _wall_openings(p, r, side, tol=260):
    """[(lo, hi)] along the room's inner wall `side` taken by doors and windows: the free runs are what is left."""
    bx0, by0, bx1, by1 = p.inner_box(r)
    line = {"S": by0, "N": by1, "W": bx0, "E": bx1}[side]
    horiz = side in "SN"
    out = []
    for did, a, b, x, y, w in p.doors:
        if r in (a, b) and abs((y if horiz else x) - line) <= tol:
            c = x if horiz else y
            out.append((c - w / 2, c + w / 2))
    for q, x, y, w, *_ in p.windows:
        if q == r and abs((y if horiz else x) - (0 if side in "SW" else (p.D if side == "N" else p.W))) <= tol:
            c = x if horiz else y
            out.append((c - w / 2, c + w / 2))
    for a, b, x0, y0, x1, y1 in p.passages:
        if r in (a, b) and (y0 == y1 if horiz else x0 == x1) and abs((y0 if horiz else x0) - line) <= tol:
            out.append((min(x0, x1), max(x0, x1)) if horiz else (min(y0, y1), max(y0, y1)))
    return out


def _free_run(p, r, side):
    bx0, by0, bx1, by1 = p.inner_box(r)
    lo, hi = (bx0, bx1) if side in "SN" else (by0, by1)
    cur, best = lo, 0
    for a, b in sorted(_wall_openings(p, r, side)):
        best = max(best, a - cur)
        cur = max(cur, b)
    return max(best, hi - cur)


def _room_of(p, x, y):
    return next((r for r in p.rooms if p.rect(r)[0] <= x <= p.rect(r)[2] and p.rect(r)[1] <= y <= p.rect(r)[3]), None)


def _furn(p, r):
    return [f for f in p.furniture if _room_of(p, (f[1] + f[3]) / 2, (f[2] + f[4]) / 2) == r]


def _head_wall(p, bed, mates):
    """The wall a bed's head is on: the side nearest the bedside tables (else the nearest wall the bed's short side lies along)."""
    r = _room_of(p, (bed[1] + bed[3]) / 2, (bed[2] + bed[4]) / 2)
    if not r:
        return None, None
    bx0, by0, bx1, by1 = p.inner_box(r)
    pts = [((f[1] + f[3]) / 2, (f[2] + f[4]) / 2) for f in mates if f[0] == "bedside"] or [((bed[1] + bed[3]) / 2, (bed[2] + bed[4]) / 2)]
    dist = lambda s: sum({"S": y - by0, "N": by1 - y, "W": x - bx0, "E": bx1 - x}[s] for x, y in pts)  # noqa: E731
    return r, min("SNWE", key=dist)


# ---- advisory checks (good practice, not code) ---------------------------------------------------------------------------

def _adv(aid, name, ok, detail, why, fix, rule=None):
    return {"id": aid, "name": name, "ok": bool(ok), "detail": detail, "why": why, "fix": fix, "rule": rule or "plan:zoning",
            "explained": bool(ok or (detail and why and fix))}


def advisory_checks(p, entry, area_check=True):
    """[advisory dict] on one floor. Pure geometry; every miss carries its numbers (detail), a cause (why) and a fix."""
    R, g = p.rooms, p.graph()
    kind = p.kind
    out = []
    kit = [r for r in R if kind(r) == "kitchen"]
    din = [r for r in R if kind(r) == "dining"]
    liv = [r for r in R if kind(r) == "living"]
    beds = [r for r in R if kind(r) == "bedroom"]
    baths = [r for r in R if kind(r) == "bathroom"]
    # 1 kitchen-dining adjacency
    if kit and (din or liv):
        near = [R[k][0] for k in kit if any(kind(v) in ("dining", "living") for v in g[k])]
        out.append(_adv("adv:kitchen-dining", "kitchen next to the dining (or living) space", near,
                        f"kitchen opens to {sorted({R[v][0] for k in kit for v in g[k]})}", "food travels through another room to the table",
                        "open the kitchen to the dining room directly or via a serving counter", "plan:zoning"))
    # 2 bedroom privacy from the entrance
    if beds:
        seen = []
        for d in p.doors:
            if d[1] != "OUT" and "bedroom" in (kind(d[1]), kind(d[2])) and "bathroom" not in (kind(d[1]), kind(d[2])):
                who = p.door_seen_from(entry, d)
                if who:
                    seen.append(f"{d[0]} in sight of {', '.join(who)}")
        out.append(_adv("adv:bedroom-privacy", "no bedroom door in sight of the front door or the middle of the living or dining room", not seen,
                        "; ".join(seen), "a bedroom door facing the front door or the living room's middle exposes the sleeping zone",
                        "turn the bedroom door onto a lobby or passage out of the sight line, or add a screen", "plan:zoning"))
    # 3 toilet not opening into / in sight of kitchen or dining
    bad = []
    for d in p.doors:
        if d[1] == "OUT" or "bathroom" not in (kind(d[1]), kind(d[2])):
            continue
        other = d[2] if kind(d[1]) == "bathroom" else d[1]
        if kind(other) in ("kitchen", "dining"):
            bad.append(f"{d[0]} opens into {R[other][0]}")
        for q in kit + din:
            c = ((p.rect(q)[0] + p.rect(q)[2]) / 2, (p.rect(q)[1] + p.rect(q)[3]) / 2)
            if q != other and p.sees(c, d[3:5], [d]):
                bad.append(f"{d[0]} in sight of {R[q][0]}")
    out.append(_adv("adv:toilet-kitchen", "no toilet door into, or in sight of, the kitchen or dining", not bad, "; ".join(sorted(set(bad))),
                    "smell and hygiene: food areas should not look at a toilet door", "move the toilet door onto the passage or a lobby", "plan:zoning"))
    # 4 wardrobe wall free (a dressing alcove off the bedroom counts)
    lacking = []
    for b in beds:
        if any(kind(v) == "wardrobe" for v in g[b]):
            continue
        runs = {s: _free_run(p, b, s) for s in "SNWE"}
        bi = p.inner_box(b)
        bed_sides = {s for f in _furn(p, b) if f[0].startswith("bed ") for s in [_head_wall(p, f, _furn(p, b))[1]] if s}
        ok = any(v >= 1800 + 100 and s not in bed_sides for s, v in runs.items())
        if not ok:
            lacking.append(f"{R[b][0]}: longest free wall {max(v for s, v in runs.items() if s not in bed_sides) / 1000 if len(bed_sides) < 4 else 0:.1f} m (needs 1.8 m + 0.1)")
    if beds:
        out.append(_adv("adv:wardrobe-wall", "every bedroom has a wall free of doors and windows for a wardrobe (or a dressing alcove)", not lacking, "; ".join(lacking),
                        "doors, windows and the bed head take every long wall", "shift a door or window by the shortfall, or add a wardrobe alcove", "wardrobe.depth"))
    # 5 bed wall without window
    under = []
    for b in beds:
        mates = _furn(p, b)
        for f in mates:
            if f[0] not in ("bed king", "bed queen", "bed double"):
                continue
            r, side = _head_wall(p, f, mates)
            if not r:
                continue
            span = (f[1], f[3]) if side in "SN" else (f[2], f[4])
            for q, x, y, w, *_ in p.windows:
                if q == r and p._on_side((q, x, y), side) and ((y if side in "WE" else x) + w / 2 > span[0] - 300 and (y if side in "WE" else x) - w / 2 < span[1] + 300) \
                        and p.rect(r)[{"S": 1, "N": 3, "W": 0, "E": 2}[side]] == {"S": 0, "N": p.D, "W": 0, "E": p.W}[side]:
                    under.append(f"{R[r][0]}: bed head on the {side} wall under a window")
    if beds:
        out.append(_adv("adv:bed-window", "the bed head is on a wall without a window", not under, "; ".join(sorted(set(under))),
                        "glare and draught at the head; no other solid wall of the right length", "move the bed to a solid wall or shorten the window to start 600 mm past the bed", "bed.side_min"))
    # 6 furniture fit per room
    need = {"bedroom": ("bed ",), "living": ("sofa",), "dining": ("dining table",)}
    miss = []
    for r in R:
        box = p.inner_box(r)
        pcs = _furn(p, r)
        for pre in need.get(kind(r), ()):
            if not any(f[0].startswith(pre) for f in pcs):
                miss.append(f"{R[r][0]}: no {pre.strip()} fits")
        for f in pcs:
            if f[1] < box[0] - 75 or f[3] > box[2] + 75 or f[2] < box[1] - 75 or f[4] > box[3] + 75:  # 75: furniture is placed to the wall's centre line
                miss.append(f"{R[r][0]}: {f[0]} outside the room")
        for i, a in enumerate(pcs):
            for c in pcs[i + 1:]:
                if a[1] < c[3] - 1 and c[1] < a[3] - 1 and a[2] < c[4] - 1 and c[2] < a[4] - 1 and "rug" not in (a[0], c[0]):
                    miss.append(f"{R[r][0]}: {a[0]} overlaps {c[0]}")
    out.append(_adv("adv:furniture-fit", "the main furniture of every room fits without overlap", not miss, "; ".join(sorted(set(miss))[:6]),
                    "the room is too small or too narrow for its usual pieces", "enlarge the room by the shortfall or drop the piece", "furn.beds"))
    # 7 circulation <= 15 %
    circ = sum(p.area(r) for r in R if kind(r) in ("hall", "landing"))
    tot = sum(p.area(r) for r in R) or 1
    pct = 100 * circ / tot
    out.append(_adv("adv:circulation", f"circulation <= {CIRC_GOOD:.0f} % of carpet", pct <= CIRC_GOOD + 0.05, f"{pct:.1f} %",
                    "halls, lobbies and landings are above the good-practice share (code-side limit 18 %, wasteful above 20 %)",
                    "merge the lobby into the living space or shorten the passage", "circulation.share"))
    out += circulation_routes(p, entry) + [wet_room_extract(p)]
    return out


# ---- archtmpl circulation-study / design-kitchen / design-bathroom (MIT): routes and extract, graph only, no dimensions ------

def _reach(p, entry, block):
    """Rooms reachable from the entry room without entering a room whose kind is in `block` (the room itself is the last step)."""
    g, kind, seen, stack = p.graph(), p.kind, {entry}, [entry]
    while stack:
        for v in g[stack.pop()]:
            if v not in seen:
                seen.add(v)
                if kind(v) not in block:
                    stack.append(v)
    return seen


def circulation_routes(p, entry):
    """archtmpl:circulation-study + adjacency-matrix. Two journeys that should stay apart: the guest / food route (entry to living, dining,
    kitchen) must not cross a bedroom, and no bedroom may be reachable only through another bedroom."""
    R, kind = p.rooms, p.kind
    if entry not in R:
        return []
    private = ("bedroom", "bathroom", "wardrobe")
    reach = _reach(p, entry, private)
    cut = [R[r][0] for r in R if kind(r) in ("living", "dining", "kitchen") and r not in reach]
    through = [R[r][0] for r in R if kind(r) == "bedroom" and r not in _reach(p, entry, ("bedroom", "bathroom", "wardrobe")) and r != entry]
    return [_adv("adv:public-route", "living, dining and kitchen are reached from the entrance without crossing a bedroom", not cut, "; ".join(cut) + (" only through a bedroom or bath" if cut else ""),
                 "the guest and food route and the sleeping zone share a room, so the two journeys cross", "open the room to the entrance lobby or passage, or swap the rooms", "plan:zoning"),
            _adv("adv:bedroom-through-bedroom", "no bedroom is reached only through another bedroom", not through, "; ".join(through) + (" reached only through another bedroom" if through else ""),
                 "one bedroom's door opens onto another's floor, so neither is private", "give the inner bedroom a door onto the passage or lobby", "plan:zoning")]


def wet_room_extract(p):
    """archtmpl:design-kitchen + design-bathroom. Every kitchen and bathroom has a way out for steam, smell and extract: a window on an outer wall or a shaft."""
    R, kind = p.rooms, p.kind
    wet = [r for r in R if kind(r) in ("kitchen", "bathroom")]
    has = {w[0] for w in p.windows} | {s[0] for s in p.shafts}
    bad = [R[r][0] for r in wet if r not in has]
    return _adv("adv:wet-room-extract", "every kitchen and bathroom has a window or a shaft for extract", not bad, "; ".join(bad),
                "an extract fan with no route out of the building only moves steam into the roof or the passage", "put the room on an outer wall with a window, or add a ventilation shaft", "kitchen.window")


def vastu_advice(p, facing="S"):
    """Optional advice, never scored. The plan is in compass frame (y = 0 is the south wall, x = W the east wall)."""
    def zone(r):
        x0, y0, x1, y1 = p.rect(r)
        cx, cy = (x0 + x1) / 2 / p.W, (y0 + y1) / 2 / p.D
        return ("N" if cy > 2 / 3 else "S" if cy < 1 / 3 else "") + ("E" if cx > 2 / 3 else "W" if cx < 1 / 3 else "") or "C"
    out = []
    for r, (name, kd, *_x) in p.rooms.items():
        z = zone(r)
        if kd == "kitchen":
            out.append((f"kitchen in the {z}", z in ("SE", "NW", "S", "E"), "Vastu prefers the south-east (fire), else the north-west"))
        if "master" in name.lower() and kd == "bedroom":
            out.append((f"master bedroom in the {z}", z in ("SW", "S", "W"), "Vastu prefers the south-west"))
        if kd == "bathroom" and z == "NE":
            out.append((f"{name} in the north-east", False, "Vastu keeps toilets out of the north-east"))
        if kd == "living":
            out.append((f"living room in the {z}", z in ("N", "E", "NE", "NW", "SE", "C"), "Vastu prefers the north or east"))
        if name.lower().startswith("pooja"):
            out.append((f"pooja in the {z}", z in ("NE", "N", "E"), "Vastu prefers the north-east"))
    out.append((f"main entrance faces {facing}", facing in ("N", "E"), "Vastu prefers a north or east entrance"))
    return [{"advice": a, "aligned": ok, "note": n} for a, ok, n in out]


# ---- per-option review -----------------------------------------------------------------------------------------------

def plot_fit(option, prog, facing="S"):
    """The footprint against the programme's buildable box (the plot after assumed setbacks); None when no plot was given."""
    bu = prog.get("buildable_mm")
    if not bu:
        return None
    p = option["plan"]
    b0, b1 = bu if facing in ("S", "N") else bu[::-1]  # an E / W facing plan is turned a quarter: its W runs along the plot's depth
    from .planner import OUTSIDE
    house = bool(prog.get("plot_mm"))  # a plot: the plan lines are wall centres, the outer faces stand OUTSIDE beyond them
    ok = p.W + 2 * OUTSIDE * house <= b0 + FIT_TOL and p.D + 2 * OUTSIDE * house <= b1 + FIT_TOL
    return {"ok": ok, "footprint_mm": [round(p.W), round(p.D)], "buildable_mm": [round(b0), round(b1)],
            "detail": f"footprint {(p.W + 2 * OUTSIDE * house) / 1000:.1f} x {(p.D + 2 * OUTSIDE * house) / 1000:.1f} m (outer faces) in a buildable box of {b0 / 1000:.1f} x {b1 / 1000:.1f} m"}


def review_option(option, prog, facing="S"):
    """The rule-based review of one option from planner.options / layout_solver.options (dict with plan, floors, assess)."""
    floors = option.get("floors") or [{"name": "Apartment", "entry": option.get("entry", "FOY"), "plan": option["plan"]}]
    code, adv = [], []
    for k, f in enumerate(floors):
        tag = "" if len(floors) == 1 else f["name"] + ": "
        checks = f["plan"].checks(f["entry"])
        failing = set(Plan.failing(checks))
        for n, ok, d in checks:
            if any(n.endswith(a) for a in ADVISORY):  # rect_plan's own advisory checks
                aid, why, fix = next((v for k_, v in ADV_NOTES.items() if n.startswith(k_)), ("adv:plan", "office practice the planner steers towards but does not guarantee",
                                                                                         "edit the plan or accept the stated trade-off"))
                adv.append({"id": aid, "name": tag + n, "ok": ok, "detail": d or "", "rule": _cite(n)["id"], "why": why, "fix": fix, "explained": bool(ok or d)})
            else:
                code.append({"name": tag + n, "ok": ok, "detail": d or "", **_cite(n)})
        for a in advisory_checks(f["plan"], f["entry"]):
            a["name"] = tag + a["name"]
            adv.append(a)
    pf = plot_fit(option, prog, facing)
    if pf:
        code.append({"name": "the footprint fits the plot's buildable box", "ok": pf["ok"], "detail": pf["detail"], "id": "plan:plot-fit", "rules": []})
    cf = [c for c in code if not c["ok"]]
    am = [a for a in adv if not a["ok"]]
    unexpl = [a for a in am if not a["explained"]]
    score = max(0.0, round(10 - CODE_COST * len(cf) - UNEXPLAINED_COST * len(unexpl), 1))
    return {"score": score, "code_passed": len(code) - len(cf), "code_total": len(code), "code_failed": cf,
            "code": code, "advisory": adv, "advisory_missed": len(am), "advisory_unexplained": len(unexpl),
            "vastu": vastu_advice(floors[0]["plan"], facing),
            "headline": f"{score}/10: {len(code) - len(cf)}/{len(code)} code checks pass; {len(am)} advisory miss(es), {len(am) - len(unexpl)} explained"}


# ---- AI cross-check --------------------------------------------------------------------------------------------------------

def _review_module():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get("ARCHITECT_AI_REVIEW_DIR"), os.path.join(here, "..", "..", "extension", "architect_ai", "ai"), os.path.join(here, "..", "..", "ai")):
        if d and os.path.isfile(os.path.join(d, "review_ai.py")):
            d = os.path.abspath(d)
            if d not in sys.path:
                sys.path.insert(0, d)
            import review_ai
            return review_ai
    return None


def facts_for(option, prog, rv, brief):
    """The text a reviewer is given: rooms, sizes, openings, the plan's own check results and the rules (no names, no paths)."""
    p = option["plan"]
    L = [f"Drafted floor plan for a {brief.get('bhk')} BHK, carpet target {prog.get('carpet_m2')} m2, {prog.get('floors', 1)} floor(s), prime facade facing {brief.get('facing', 'S')}.",
         f"Footprint {p.W / 1000:.1f} x {p.D / 1000:.1f} m (compass frame: y=0 is the south wall).", "ROOMS (id name type clear size m, area m2, doors to, windows on):"]
    g = p.graph()
    for r, (name, kd, zone, *_x) in p.rooms.items():
        w, d = p.interior(r)
        sides = sorted({s for q, x, y, *_w in p.windows if q == r for s in "SNWE" if p._on_side((q, x, y), s)})
        L.append(f"- {r} {name} {kd}/{zone} {w / 1000:.2f}x{d / 1000:.2f} {p.area(r):.1f} m2; opens to {sorted(g[r])}; windows {sides or 'none'}; "
                 f"furniture {sorted({f[0] for f in _furn(p, r)})}")
    L.append("THE PLAN'S OWN CHECKS (computed; do not contradict them):")
    for c in rv["code"]:
        L.append(f"- [{c['id']}] {'PASS' if c['ok'] else 'FAIL'}: {c['name']}" + (f" ({c['detail'][:100]})" if not c["ok"] else ""))
    for a in rv["advisory"]:
        L.append(f"- [{a['id']}] {'ok' if a['ok'] else 'ADVISORY MISS'}: {a['name']}" + (f" ({a['detail'][:100]})" if not a["ok"] else ""))
    L.append(rules_block([r for c in rv["code_failed"] for r in c["rules"]]))
    return "\n".join(L)


def rules_block(extra=()):
    """The rules a reviewer must cite from (plan-independent): knowledge ids with values, then the plan's own check ids."""
    ids = list(RELEVANT) + [e.split(":")[0] for e in extra]
    L = ["RULES (cite one id in each finding's \"rule\" field; a finding with no rule is advisory only):"]
    L += ["- " + rule_text(i) for i in dict.fromkeys(ids) if i in K.rules()]
    L += ["- " + rule_text(i) for i in PLAN_RULES]
    return "\n".join(L)


def _digest(res, rv, ids):
    passing = {k for c in rv["code"] if c["ok"] for k in c.get("rule_ids", ())}
    failing = {k for c in rv["code"] if not c["ok"] for k in c.get("rule_ids", ())}
    rows = res.get("reviews") or []
    ok = [r for r in rows if r.get("score") is not None]
    finds = []
    for r in rows:
        for f in r.get("findings") or []:
            cited = str(f.get("rule") or "").strip()
            has = cited in ids
            held = has and cited in passing and cited not in failing  # the plan's own check on this rule passes: the finding is not counted
            finds.append(dict(f, reviewer=r.get("reviewer"), rule=cited if has else "", advisory=not has or held, contradicted=held,
                              basis=(("the plan's own check on this rule passes, so not counted: " if held else "") + rule_text(cited)) if has
                              else "no rule cited: advisory only"))
    seen_f = {(f["where"], f["rule"]) for f in finds if not f["advisory"]}  # the same finding from two reviewers counts once
    pen = sum({"high": 2.0, "medium": 1.0, "low": 0.5}.get(next(f["severity"] for f in finds if (f["where"], f["rule"]) == k and not f["advisory"]), 1.0) for k in seen_f)
    return ({"score": round(sum(r["score"] for r in ok) / len(ok), 1) if ok else None, "approved": bool(res.get("approved")),
                "effective": round(max(0.0, 10 - pen), 1) if ok else None,  # what counts: 10 less the findings that cite a rule; advisory ones do not
                "rule_findings": len(seen_f),
                "reviewers": [{k: r.get(k) for k in ("reviewer", "model", "score", "approve", "error")} for r in rows], "findings": finds,
                "asked": res.get("asked", len(rows)), "answered": len(ok)})


def ai_cross_check(options, reviews, prog, brief, asker=None, report=None):
    """Ask the reviewers about every option; returns {answered, notes, per_option: [ {score, findings, reviewers} | None ]}.
    Local reviewers only unless the owner already connected a cloud AI (review_ai skips any kind without a key)."""
    ra = _review_module()
    note = None
    if asker is None:
        if ra is None:
            return {"answered": 0, "note": "the reviewer module (extension/architect_ai/ai/review_ai.py) was not found", "per_option": [None] * len(options)}
        asker = ra.review
    import threading
    import time
    ids = known_ids()
    per = [None] * len(options)

    def one(i):
        o, rv = options[i], reviews[i]
        try:
            res = asker({"subject": "plan", "facts": facts_for(o, prog, rv, brief), "one_local": True})
        except Exception as e:  # noqa: BLE001 - a failed cross-check is reported, never read as approval
            per[i] = {"error": f"{type(e).__name__}: {str(e)[:200]}", "reviewers": [], "score": None, "findings": []}
            return
        per[i] = _digest(res, rv, ids)

    if report:
        report(0.5, f"AI cross-check of {len(options)} option(s), at most {AI_BUDGET_S:.0f} s")
    threads = [threading.Thread(target=one, args=(i,), daemon=True) for i in range(len(options))]
    for t in threads:
        t.start()  # concurrent: Ollama runs them in parallel when OLLAMA_NUM_PARALLEL allows, else one after another
    end = time.time() + AI_BUDGET_S
    for t in threads:
        t.join(max(0.0, end - time.time()))
    for i, t in enumerate(threads):
        if t.is_alive() and per[i] is None:
            per[i] = {"skipped": "AI check skipped (time)", "reviewers": [], "score": None, "findings": []}
    answered = sum(1 for x in per if x and x.get("score") is not None)
    return {"answered": answered, "per_option": per, "note": note}


def rank(options, reviews, ai):
    """Combine rule score and AI score (the AI only lowers), order best first, and say why."""
    rows = []
    for i, (o, rv) in enumerate(zip(options, reviews)):
        a = (ai.get("per_option") or [None] * len(options))[i] if ai else None
        ascore = a.get("score") if a else None
        eff = a.get("effective") if a else None
        comb = rv["score"] if eff is None else round((1 - AI_WEIGHT) * rv["score"] + AI_WEIGHT * min(rv["score"], eff), 1)
        rows.append({"key": o["key"], "rule_score": rv["score"], "ai_score": ascore, "ai_effective": eff, "combined": comb, "advisory_missed": rv["advisory_missed"], "i": i})
    order = sorted(rows, key=lambda r: (-r["combined"], r["advisory_missed"], r["i"]))
    for n, r in enumerate(order):
        rv = reviews[r["i"]]
        why = [rv["headline"]]
        if r["ai_score"] is not None:
            why.append(f"AI reviewers average {r['ai_score']}/10; counted {r['ai_effective']}/10 (10 less their findings that cite a rule; uncited ones are advisory); "
                       f"combined {r['combined']}: the AI can only lower the rules' score, weight {AI_WEIGHT:.0%}")
        else:
            sk = ((ai.get("per_option") or [None] * len(options))[r["i"]] or {}).get("skipped")
            why.append((sk or "not cross-checked by an AI (none answered)") + ": combined = the rules' score")
        if n:
            top = order[0]
            gap = [f"{top['key']} has {top['combined'] - r['combined']:+.1f} on the combined score" if top["combined"] != r["combined"] else
                   f"ties {top['key']} on the combined score and has {r['advisory_missed'] - top['advisory_missed']} more advisory miss(es)"]
            why.append("behind " + gap[0])
        r["rank"], r["why"] = n + 1, why
    return order


# ---- compact flats ------------------------------------------------------------------------------------------------------------

_LOCK = threading.Lock()
# clear widths (mm) a compact flat's rooms are drawn to: NBC 2.4 m for a habitable room plus the wall, the kitchen 2.1 m working width
COMPACT_W = {"hall": 1200, "living": 3000, "dining": 2400, "kitchen": 2100, "bedroom": 2700, "bathroom": 1200, "utility": 1200}


def compact_options(prog, facing="S"):
    """planner.options with the planner's office-practice widths relaxed to NBC-based ones (planner.LIM_COMPACT: foyer 1.0 m, living 2.7,
    bedroom 2.4, dining 2.3 clear; carpet may run 25 % over the brief since NBC minimum rooms are not scalable). Proportions, daylight,
    clearances and every other check stay as they are. Options are marked, and the old solver's fallback is never used here."""
    from . import planner
    bu = prog.get("buildable_mm")
    def compact_room(r):
        r = dict(r, min_width_mm=min(r["min_width_mm"], COMPACT_W.get(r["type"], r["min_width_mm"])))
        if r["type"] == "kitchen":  # NBC 5 m2 net and a 2.1 m working width, drawn with the walls
            r.update(area_m2=max(r["area_m2"], 7.0), min_width_mm=2300)
        if r["type"] == "bedroom":  # NBC 7.5 m2 clear, with the walls and a wardrobe wall
            r["area_m2"] = max(r["area_m2"], 11.0)
        if r["type"] == "dining":  # the band the kitchen and its utility stack in: deep enough for a 2.1 m working kitchen
            r["area_m2"] = max(r["area_m2"], 9.0 if prog.get("floors", 1) > 1 else 11.5)
        if r["type"] == "utility":  # a washing niche beside the kitchen: a deep kitchen matters more than a roomy utility
            r.update(area_m2=min(r["area_m2"], 1.8), min_width_mm=1000)
        if r["type"] == "living" and r["name"] == "Living room":  # a narrow flat's living room is the deepest band: 13.5 m2 clears the NBC width
            r["area_m2"] = max(r["area_m2"], 11.5 if prog.get("floors", 1) > 1 else 13.5)  # a duplex also carries the stair on this floor
        return r
    cprog = dict(prog, rooms=[compact_room(r) for r in prog["rooms"] if not (prog.get("floors", 1) > 1 and r["type"] == "utility")])
    # a duplex's ground floor has no separate utility: the wash area is part of the kitchen (deep enough for a 2.1 m working kitchen)
    # a plot, first the planner's plot mode with the narrow-front arrangement on (it draws inside the buildable box); failing that the flat
    # is drawn free and chosen by its fit in the box, the outer wall faces (OUTSIDE beyond the wall centres) included
    free = dict(cprog, buildable_mm=None, plot_mm=None)

    def keep(alts):
        out = []
        for t in alts:
            for u in [t] + list(t[0].get("_more", [])):
                if u[1].W + 2 * planner.OUTSIDE <= bu[0] + FIT_TOL and u[1].D + 2 * planner.OUTSIDE <= bu[1] + FIT_TOL and u not in out:
                    out.append(u)
        for u in out:
            u[0]["_more"] = []  # the fitting runners-up are in `out` already
        return sorted(out, key=lambda t: (not t[0]["gates_passed"], t[0]["score"]))
    opts = []
    with _LOCK:
        old = (planner.LIM, planner.PER, planner.PICK_FILTER, planner.ASPECTS, planner.NARROW)
        planner.LIM = planner.LIM_COMPACT
        planner.FREE = bool(prog.get("compact"))
        try:
            if bu:
                planner.NARROW, planner.PER = True, 16
                opts = [o for o in planner.options(cprog, facing) if not o["assess"].get("fallback") and plot_fit(o, prog, facing)["ok"]]
                planner.NARROW = False
                if not opts:
                    planner.PER, planner.PICK_FILTER, planner.ASPECTS = 12, keep, [x / 40 for x in range(10, 61, 2)]
                    opts = planner.options(free, facing)
            else:
                opts = planner.options(cprog, facing)
        finally:
            planner.LIM, planner.PER, planner.PICK_FILTER, planner.ASPECTS, planner.NARROW = old
            planner.FREE = False
    opts = [o for o in opts if not o["assess"].get("fallback")]
    for o in opts:
        o["assess"]["compact"] = True
        o["title"] = "Compact: " + o["title"]
    return opts


def _score_key(opts, revs):
    """Lower is better: the best option's failed code checks, then its advisory misses; no option at all is worst."""
    if not opts:
        return (99, 99)
    return min((len(r["code_failed"]), r["advisory_missed"]) for r in revs)


def _worse(opts, revs):
    return any(o["assess"].get("fallback") for o in opts) or _score_key(opts, revs)[0] > 0


# ---- the 1BHK fallback --------------------------------------------------------------------------------------------------------

def min_footprint_m2(brief):
    """The least floor area (per floor) the brief's rooms need: NBC minima plus the planner's circulation share."""
    from . import programme as P
    pr = P.from_brief(dict(brief, carpet_sqft=1))  # a tiny carpet target: every room at its NBC minimum
    return pr["rooms_m2"] / (1 - P.CIRCULATION) / max(1, pr["floors"])


def _smaller(brief, k, lean):
    """The brief as a k BHK; `lean` also drops the extras (theatre, island, staff room, walk-in, pantry, study, garage)."""
    rooms = [dict(r, count=min(r["count"], k)) if r.get("type") == "bedroom" else r for r in brief.get("rooms") or []]
    must = list(brief.get("must_have") or [])
    if lean:
        rooms = [r for r in rooms if r.get("type") in ("bedroom", "bathroom")]
        must = [m for m in must if not any(w in m.lower() for w in ("theatre", "island", "staff", "maid", "walk", "dressing", "pantry", "study", "garage"))]
    return dict(brief, bhk=k, rooms=rooms, must_have=must)


# The least carpet (sq ft) the compact planner (compact_options) was measured to draw free of a plot, per BHK (2026-11-15: 1 BHK from 350,
# 2 BHK from 600; the plans come out larger than the brief since NBC-minimum rooms do not shrink: 350 sq ft gives about 500).
PLANNER_MIN_CARPET_SQFT = {1: 350, 2: 600, 3: 900, 4: 1300, 5: 1700, 6: 2100, 7: 2500, 8: 2900, 9: 3300, 10: 3700}  # 3+: a practical floor (not measured)
MAX_RUNS = 4  # planning runs a fallback may spend (each is 10-80 s): the request, the request on two floors, then one BHK fewer
OVERSHOOT_REFUSED = 1.15  # a plan this much wider or deeper than the buildable box is refused, not offered flagged (it cannot be built on the plot)


def programme_box(b):
    from . import programme as P
    return P.from_brief(b).get("buildable_mm") or (0, 0)


def fit_candidates(brief):
    """[(brief, bhk)] from the request itself down to a 1 BHK, largest first, keeping only those the plot and carpet target can
    hold on paper (rooms at NBC minimums plus circulation, and the planner's measured least carpet). A carpet target above what
    the plot can take is lowered to what it takes (85 % of the buildable area per floor); a one-floor request that does not
    fit may be offered on two floors. Pure arithmetic, no planning."""
    import json

    from . import programme as P
    out, seen = [], set()
    plotted = bool(brief.get("plot_ft") or brief.get("plot_m"))
    own = int(brief.get("floors") or 1)
    for k in range(int(brief["bhk"]), 0, -1):
        for lean in (False, True):
            for fl in (sorted({own, 1, 2}, key=lambda f_: (f_ != own, f_)) if plotted else [own]):  # a plot: the request's floors, then one floor, then two
                b = _smaller(brief, k, lean) if (k != brief["bhk"] or lean) else dict(brief)
                b["floors"] = fl
                pp = P.from_brief(b)
                bu = pp.get("buildable_mm")
                room = max(0, bu[0]) * max(0, bu[1]) / 1e6 if bu else None
                need = min_footprint_m2(b)
                least = PLANNER_MIN_CARPET_SQFT.get(k, 0)
                if room is not None and (need > room or least * 0.0929 / fl > room * 0.93):
                    continue
                if room is not None and b.get("carpet_sqft") and b["carpet_sqft"] > int(room * fl * 0.85 * 10.764):
                    b["carpet_sqft"] = max(int(room * fl * 0.85 * 10.764), least, int(need * fl * 10.764 * 1.05))
                elif b.get("carpet_sqft") and b["carpet_sqft"] < least:
                    b["carpet_sqft"] = least
                elif room is None and not pp["fits"] and k == brief["bhk"] and not lean:
                    b["carpet_sqft"] = int(need * fl * 10.764 * 1.1)  # the stated carpet cannot hold the rooms: the least that can
                if plotted and fl > 1 and b.get("carpet_sqft") and b["carpet_sqft"] < 550 * fl <= int(room * fl * 0.85 * 10.764 or 0):
                    b["carpet_sqft"] = 550 * fl  # measured 2026-11-16: a duplex drawn on a small plot passes from about 550 sq ft a floor (800 in all failed circulation)
                key = (k, fl, b.get("carpet_sqft"), json.dumps(b.get("must_have")), json.dumps(b.get("rooms")))
                if key not in seen:
                    seen.add(key)
                    out.append((b, k))
    if plotted:  # the standard small-plot programme beside each full one with two or more bedrooms: tried only after the full programme did not draw
        for b, k in list(out):
            if k >= 2 and not b.get("compact") and b.get("floors", 1) == 1:  # the packing search draws one floor only
                for ref in (640, 600):  # two carpet targets: the packing is sensitive to it (measured on the 77 m2 box of a 30 x 40 ft plot: 600 and 640 sq ft draw, 560, 596 and 663 do not; scaled by box area)
                    bb = dict(b, compact=True)
                    room = max(0, programme_box(bb)[0]) * max(0, programme_box(bb)[1]) / 1e6
                    cap = int(round(ref * room / 77.0)) * b.get("floors", 1)
                    bb["carpet_sqft"] = min(b["carpet_sqft"], cap) if b.get("carpet_sqft") else cap
                    if (bb, k) not in out:
                        out.append((bb, k))
    return sorted(out, key=lambda c: (-c[1], c[0].get("floors") != own, bool(c[0].get("compact")), -(c[0].get("carpet_sqft") or 0)))  # a BHK: the request's own floors, the full programme first, then the most carpet


# ---- the entry point ------------------------------------------------------------------------------------------------------------

def draft(brief, out_dir, ai=True, report=None, asker=None):
    """report: Job.report, called as report(progress 0-1, message). planner.from_brief with every option reviewed, cross-checked and ranked, and a smaller plan offered when the brief cannot fit.
    A brief with an apartment / commercial block goes straight to the planner (they have their own checks)."""
    import json

    from . import layout_solver as S
    from . import planner, programme
    if isinstance(brief.get("apartment"), dict) or isinstance(brief.get("commercial"), dict):
        return planner.from_brief(brief, out_dir)
    holder = {}

    def run(b):
        def options_fn(prog, facing):
            if report:
                report(0.05, "drafting the options")
            opts = planner.options(prog, facing)
            revs = [review_option(o, prog, facing) for o in opts]
            if _worse(opts, revs):  # the old solver's oversized fallback, or code failures: try the compact flat (NBC-based widths)
                if report:
                    report(0.3, "trying a compact plan")
                c_opts = compact_options(prog, facing)
                c_revs = [review_option(o, prog, facing) for o in c_opts]
                if c_opts and _score_key(c_opts, c_revs) < _score_key(opts, revs):
                    opts, revs = c_opts, c_revs
            if report:
                report(0.45, "rule review done")
            cc = ai_cross_check(opts, revs, prog, b, asker, report) if ai else {"answered": 0, "per_option": [None] * len(opts), "note": "AI cross-check switched off"}
            order = rank(opts, revs, cc)
            for r in order:
                o = opts[r["i"]]
                o["assess"]["review"] = dict(revs[r["i"]], rank=r["rank"], rule_score=r["rule_score"], ai_score=r["ai_score"], ai_effective=r["ai_effective"], combined=r["combined"],
                                            why=r["why"], ai=(cc["per_option"][r["i"]] if cc.get("per_option") else None))
                o["assess"]["score"] = r["rank"]  # layout_solver's listing sorts best first by this
            holder.update(order=[{k: v for k, v in r.items() if k != "i"} for r in order], ai={"answered": cc["answered"], "note": cc.get("note")})
            return [opts[r["i"]] for r in order]
        return S.from_brief(b, out_dir, options_fn=options_fn)

    cands = fit_candidates(brief)
    res, used, tried, drawn, over = None, None, [], [], []
    for b, k in cands[:MAX_RUNS]:
        label = f"{k} BHK" + (f" on {b['floors']} floors" if b.get("floors", 1) > 1 else "")
        try:
            r = run(b)
        except ValueError as e:  # a programme the planner cannot draw
            tried.append(f"{label}: {str(e)[:120]}")
            continue
        r["_h"] = dict(holder)
        bad = r["options"][0]["review"]["code_failed"]
        drawn.append((b, k))
        if not bad:
            res, used = r, (b, k)
            break
        tried.append(f"{label}: " + "; ".join(c["name"] + " (" + c["detail"][:80] + ")" for c in bad[:2]))
        if not any(c["id"] == "plan:plot-fit" for c in bad) and res is None:  # fits the plot, misses another code check: offered, flagged
            res, used = r, (b, k)
        else:
            m = re.search(r"footprint ([\d.]+) x ([\d.]+) m .* buildable box of ([\d.]+) x ([\d.]+) m", " ".join(c["detail"] for c in bad))
            if m:
                over.append(max(float(m.group(1)) / float(m.group(3)), float(m.group(2)) / float(m.group(4))))
    if res is None and drawn and over and min(over) > OVERSHOOT_REFUSED:  # nothing drawn is near the plot: refused with the numbers, not built
        bu = programme.from_brief(brief).get("buildable_mm")
        raise ValueError(f"no plan that fits this plot could be drawn: the planner's best plans are {min(over) - 1:.0%} or more over the plot's buildable box"
                         + (f" ({max(0, bu[0]) / 1000:.1f} x {max(0, bu[1]) / 1000:.1f} m = {max(0, bu[0]) * max(0, bu[1]) / 1e6:.0f} m2 after the assumed setbacks)" if bu else "")
                         + f". Tried: {'; '.join(tried)}. Use a larger plot, fewer rooms, or more floors than the planner can draw here (a 1 BHK from about 30 x 40 ft).")
    if res is None and drawn:  # every drafted candidate misfits the plot: the largest tried is offered, flagged (never presented as a fit)
        used = drawn[0]
        res = r if used == drawn[-1] else run(used[0])
        res["_h"] = dict(holder)
    if res is None:
        need = min_footprint_m2(_smaller(brief, 1, True))
        bu = programme.from_brief(brief).get("buildable_mm")
        box = f"; this plot's buildable box is {max(0, bu[0]) / 1000:.1f} x {max(0, bu[1]) / 1000:.1f} m after the assumed setbacks" if bu else ""
        raise ValueError(f"no plan that passes every check fits this brief. Tried: {'; '.join(tried) or 'no candidate fits on paper'}. On paper a 1 BHK needs "
                         f"about {need:.0f} m2 of footprint at NBC minimums and this planner draws one from about {PLANNER_MIN_CARPET_SQFT[1]} sq ft of carpet{box}.")
    b, k = used
    clean = not res["options"][0]["review"]["code_failed"]
    changed = (b.get("compact") or k != brief["bhk"] or b.get("carpet_sqft") != brief.get("carpet_sqft") or b.get("must_have") != brief.get("must_have")
               or b.get("floors") != brief.get("floors"))
    fallback = {"requested_bhk": brief["bhk"], "offered_bhk": k, "floors": b.get("floors"), "carpet_sqft": b.get("carpet_sqft"),
                "extras_dropped": b.get("must_have") != brief.get("must_have"), "reason": _reason(brief, b, k), "tried": tried,
                "passes_every_code_check": clean} if changed or not clean else None
    if fallback and not clean:
        fallback["reason"] = ("no plan this engine can draw passes every code check on this brief; the largest tried is offered, marked as failing: "
                              + "; ".join(tried))
    res["review"] = dict(res.pop("_h"), fallback=fallback)
    for folder in [out_dir] + [o["folder"] for o in res["options"] if o.get("folder")]:  # the panel's AI review reads this (commander.rb plan_facts)
        with open(os.path.join(folder, "review_rules.txt"), "w", encoding="utf-8") as f:
            f.write(rules_block())
    res["brief_planned"] = b
    with open(os.path.join(out_dir, "review.json"), "w", encoding="utf-8") as f:
        json.dump(res["review"], f, indent=1, default=str)
    return res


def _reason(brief, b, k):
    from . import programme as P
    bu = P.from_brief(brief).get("buildable_mm")
    need = min_footprint_m2(brief)
    box = f"the plot's buildable box ({max(0, bu[0]) / 1000:.1f} x {max(0, bu[1]) / 1000:.1f} m = {max(0, bu[0]) * max(0, bu[1]) / 1e6:.0f} m2 after the assumed setbacks)" if bu else None
    carpet = (f"; carpet target lowered from {brief.get('carpet_sqft')} to {b.get('carpet_sqft')} sq ft, the most this plot holds"
              if brief.get("carpet_sqft") and b.get("carpet_sqft") != brief.get("carpet_sqft") else "")
    extras = "" if b.get("must_have") == brief.get("must_have") else "; extras (theatre, island, staff room, walk-in, pantry, study) dropped"
    if b.get("compact") and k == brief["bhk"]:
        return (f"the full {k} BHK programme (every bedroom with its own bath and wardrobe alcove, a utility room) does not fit {box or 'the plot'}; the standard Indian "
                "small-plot programme was used: one attached bath and one common bath, built-in wardrobes, the wash area in the kitchen, a compact foyer" + carpet + extras)
    if k != brief["bhk"]:
        room = bu and max(0, bu[0]) * max(0, bu[1]) / 1e6
        if box and room and need <= room:  # it fits on paper: the planner, not the arithmetic, could not draw it
            return (f"a {brief['bhk']} BHK needs about {need:.0f} m2 per floor at NBC minimums and {box} has {room:.0f} m2, but the planner could not draw one "
                    f"inside it that passes every check (its narrow-plot plans leave the kitchen or a bedroom under the NBC size); the largest it drew that fits is {k} BHK" + carpet + extras)
        return (f"a {brief['bhk']} BHK needs about {need:.0f} m2 per floor at NBC minimums, " +
                (f"{box} holds less" if box else f"{brief.get('carpet_sqft')} sq ft cannot hold it with circulation") + f"; the largest that fits is {k} BHK" + carpet + extras)
    if b.get("floors") != brief.get("floors"):
        return f"a {k} BHK on {brief.get('floors') or 1} floor does not fit {box or 'the plot'}; drafted on {b.get('floors')} floors" + carpet + extras
    return f"the {brief.get('carpet_sqft')} sq ft carpet target does not fit the plot / the NBC minimums or is below what this planner can draw" + carpet + extras
