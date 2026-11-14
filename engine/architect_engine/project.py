"""AI6: the project record and its relationship engine: one structured view of the whole house.

    build(house, bundle=None)      -> the project record (project, architecture, interior, decisions, relations)
    relations(bundle)              -> rooms that share walls (with lengths), door and passage links, rooms over rooms
                                      (slabs, ceilings, wet stacks), balconies, furniture ownership
    impact(record, rooms)          -> everything a change to these plan rooms reaches: neighbours, rooms above and
                                      below, walls, finishes, ceilings, skirting, furniture, drawings, quantities

`house` is what SketchUp keeps on the house group (design, rooms inventory, storeys, schedule, validation summary,
ai_memory, history labels, conversation) plus each zone's centre in mm, so house rooms (G-R1) are matched to plan rooms
(BRM). `bundle` is the drafted plan (plan_edit.load); a house built from a drawing has none, and its record then holds
what the build report knows (no plan-level relations), and says so.
"""

from . import design_spec as DS
from .rect_plan import Plan

WET = ("bathroom", "kitchen", "utility")


def _plans(bundle):
    out = []
    for k, fl in enumerate((bundle or {}).get("floors") or []):
        out.append((k, fl, Plan.from_dict(fl["plan"]), tuple(fl.get("origin") or (0, 0))))
    return out


def _world(rect, origin):
    x0, y0, x1, y1 = rect
    return x0 + origin[0], y0 + origin[1], x1 + origin[0], y1 + origin[1]


def relations(bundle):
    """The relationship graph of a drafted plan. Room keys are "<floor>:<plan id>" (floor index from 0)."""
    plans = _plans(bundle)
    shared, links, stacked, balconies, furniture = [], [], [], [], {}
    for k, fl, p, o in plans:
        ids = list(p.rooms)
        for i, a in enumerate(ids):
            ax0, ay0, ax1, ay1 = p.rect(a)
            for b in ids[i + 1:]:
                bx0, by0, bx1, by1 = p.rect(b)
                length = 0
                if ax1 == bx0 or bx1 == ax0:
                    length = min(ay1, by1) - max(ay0, by0)
                elif ay1 == by0 or by1 == ay0:
                    length = min(ax1, bx1) - max(ax0, bx0)
                if length > 0:
                    open_ = any({q[0], q[1]} == {a, b} for q in p.passages)
                    shared.append({"floor": k, "a": f"{k}:{a}", "b": f"{k}:{b}", "length_mm": round(length),
                                   "open": open_, "service": p.kind(a) in WET and p.kind(b) in WET})
        for did, a, b, *_ in p.doors:
            links.append({"floor": k, "door": did, "a": f"{k}:{a}" if a != "OUT" else "outside", "b": f"{k}:{b}"})
        for a, b, *_ in p.passages:
            links.append({"floor": k, "passage": True, "a": f"{k}:{a}", "b": f"{k}:{b}"})
        for bal in p.balconies:
            balconies.append({"floor": k, "room": f"{k}:{bal[0]}", "side": bal[1], "size_mm": [bal[3] - bal[2], bal[4]]})
        for f in p.furniture:
            cx, cy = (f[1] + f[3]) / 2, (f[2] + f[4]) / 2
            r = next((r for r in p.rooms if p.rect(r)[0] <= cx <= p.rect(r)[2] and p.rect(r)[1] <= cy <= p.rect(r)[3]), None)
            if r:
                furniture.setdefault(f"{k}:{r}", []).append(f[0])
    for (k, _, p, o), (k2, _, q, o2) in zip(plans, plans[1:]):  # each floor over the one below
        for a in p.rooms:
            ax0, ay0, ax1, ay1 = _world(p.rect(a), o)
            for b in q.rooms:
                bx0, by0, bx1, by1 = _world(q.rect(b), o2)
                ov = max(0, min(ax1, bx1) - max(ax0, bx0)) * max(0, min(ay1, by1) - max(ay0, by0))
                if ov > 0.5e6:
                    stacked.append({"below": f"{k}:{a}", "above": f"{k2}:{b}", "overlap_m2": round(ov / 1e6, 1),
                                    "wet_over_dry": q.kind(b) in WET and p.kind(a) not in WET})
    return {"shared_walls": shared, "links": links, "stacked": stacked, "balconies": balconies, "furniture": furniture}


def _match(house, plans):
    """House room id -> plan room key, by the zone centre (mm) inside a plan room on the same floor."""
    out = {}
    storeys = [s.get("name") for s in house.get("storeys") or []]
    for z in house.get("zones") or []:
        try:
            k = storeys.index(z.get("storey")) if z.get("storey") in storeys else int(z.get("floor") or 0)
        except (TypeError, ValueError):
            k = 0
        for kk, fl, p, o in plans:
            if kk != k:
                continue
            x, y = z["point"][0] - o[0], z["point"][1] - o[1]
            hit = next((r for r in p.rooms if p.rect(r)[0] <= x <= p.rect(r)[2] and p.rect(r)[1] <= y <= p.rect(r)[3]), None)
            if hit:
                out[z["id"]] = f"{k}:{hit}"
    return out


def build(house, bundle=None):
    """The project record. Every section says where its facts came from (plan, build report, design, memory)."""
    house = house or {}
    plans = _plans(bundle)
    design = DS.complete(house.get("design"))
    rooms = [r for r in house.get("rooms") or [] if isinstance(r, dict) and r.get("id")]
    match = _match(house, plans) if plans else {}
    brief = (bundle or {}).get("brief") or {}
    carpet = round(sum(p.area(r) for _, _, p, _ in plans for r in p.rooms), 1) if plans else round(sum(r.get("area_m2") or 0 for r in rooms), 1)
    floors = len(plans) or len({r.get("storey") for r in rooms}) or 1
    record = {
        "project": {"name": house.get("name") or (bundle or {}).get("floors", [{}])[0].get("plan", {}).get("name") or "House",
                    "type": "duplex" if floors == 2 else "multi-floor house" if floors > 2 else "apartment",
                    "units": "mm", "floors": floors, "carpet_m2": carpet, "facing": (bundle or {}).get("facing"),
                    "brief": brief, "budget_tier": house.get("budget_tier"), "constraints": brief.get("avoid") or [],
                    "source": "drafted plan" if plans else "build report (drawing)"},
        "architecture": {"floors": [{"name": fl["name"], "origin": list(o), "footprint_mm": [p.W, p.D],
                                     "rooms": {r: {"name": v[0], "type": v[1], "zone": v[2], "rect_mm": list(v[3:7]),
                                                   "area_m2": round(p.area(r), 1)} for r, v in p.rooms.items()},
                                     "doors": len(p.doors), "windows": len(p.windows), "balconies": len(p.balconies),
                                     "bays": len(p.bays)} for k, fl, p, o in plans],
                         "stair": (bundle or {}).get("stair"), "house_rooms": rooms, "plan_room": match},
        "interior": {"style": design.get("style"), "concept": design.get("concept"),
                     "rooms": {r["id"]: {k: v for k, v in DS.room(design, r["id"], r.get("type") or "room").items()
                                         if k in ("type", "floor", "walls", "ceiling", "panels", "style", "lighting", "sources")}
                               for r in rooms}},
        "decisions": {"approved": (house.get("ai_memory") or {}).get("rooms") or {}, "rejected": (house.get("ai_memory") or {}).get("rejected") or [],
                      "history": [h.get("label") for h in house.get("history") or [] if isinstance(h, dict)],
                      "instructions": [t.get("text") for t in house.get("conversation") or [] if isinstance(t, dict)],
                      "plan_log": [e.get("text") for e in (bundle or {}).get("log") or []],
                      "open_questions": list(brief.get("unclear") or []),
                      "assumptions": ["sizes and areas are the plan's centreline geometry less wall halves",
                                      "structure is visual, not a structural design"]},
        "relations": relations(bundle) if plans else None,
        "validation": house.get("validation_summary"),
    }
    if not plans:
        record["decisions"]["assumptions"].append("built from a drawing: room relations come from the drawing, not a plan model")
    return record


def impact(record, rooms):
    """What a change to these plan rooms ("0:KIT") reaches. Returns rooms (changed, neighbours across a moved wall,
    above and below), elements to regenerate, and documents and quantities to refresh."""
    rel = record.get("relations") or {}
    changed = set(rooms)
    neighbours = {x for s in rel.get("shared_walls", []) for x in (s["a"], s["b"]) if (s["a"] in changed or s["b"] in changed)} - changed
    vertical = {x for s in rel.get("stacked", []) for x in (s["below"], s["above"]) if (s["below"] in changed or s["above"] in changed)} - changed
    walls = [s for s in rel.get("shared_walls", []) if s["a"] in changed or s["b"] in changed]
    to_house = {v: k for k, v in (record.get("architecture") or {}).get("plan_room", {}).items()}
    all_rooms = sorted(changed | neighbours)
    floors = sorted({int(r.split(":")[0]) for r in set(all_rooms) | vertical})
    return {
        "rooms": {"changed": sorted(changed), "neighbours": sorted(neighbours), "above_or_below": sorted(vertical)},
        "house_rooms": sorted(to_house[r] for r in all_rooms if r in to_house),
        "regenerate": {"walls": [f"{w['a']} | {w['b']} ({w['length_mm']} mm{', open' if w['open'] else ''})" for w in walls],
                       "floor_finishes": all_rooms, "wall_finishes": all_rooms, "skirting": all_rooms, "ceilings": all_rooms,
                       "slab_or_ceiling_of": sorted(vertical),
                       "furniture": {r: (rel.get("furniture") or {}).get(r, []) for r in all_rooms}},
        "documents": [f"floor plan, floor {k}" for k in floors] + [f"reflected ceiling plan, floor {k}" for k in floors] +
                     [f"elevations of {r}" for r in all_rooms] + ["room schedule", "finish schedule"],
        "quantities": ["floor finish (m2)", "wall paint and finishes (m2)", "skirting (m)", "ceiling (m2)", "masonry (m3)"] +
                      (["furniture schedule"] if any((rel.get("furniture") or {}).get(r) for r in all_rooms) else []),
    }


def summary(record):
    """A few lines for the panel."""
    a = record["architecture"]
    rel = record.get("relations") or {}
    lines = [f"{record['project']['type']}, {record['project']['floors']} floor(s), {record['project']['carpet_m2']} m2 carpet "
             f"({record['project']['source']})",
             f"{sum(len(f['rooms']) for f in a['floors']) or len(a['house_rooms'])} rooms"]
    if rel:
        lines.append(f"{len(rel['shared_walls'])} shared walls ({sum(s['service'] for s in rel['shared_walls'])} between wet rooms), "
                     f"{len(rel['links'])} doors and open ways, {len(rel['stacked'])} rooms over rooms "
                     f"({sum(s['wet_over_dry'] for s in rel['stacked'])} wet over dry), {len(rel['balconies'])} balconies")
    d = record["decisions"]
    lines.append(f"{len(d['approved'])} approved room designs, {len(d['history'])} versions, {len(d['plan_log'])} plan edits, "
                 f"{len(d['open_questions'])} open questions")
    return lines


# ---- AI6-M2: design-language coherence across the house -------------------------------------------------------------
def _lab_of(finish):
    from .furniture.finishes import FINISHES
    from .reference import lab
    key = finish if isinstance(finish, str) else (finish or {}).get("upper") if isinstance(finish, dict) else None
    f = FINISHES.get(key)
    return lab([f["color"]])[0] if f else None


def coherence(record):
    """Where the house's design languages disagree: open-plan rooms on different floors or with clashing walls,
    neighbouring ceilings of different kinds across an open way, more furniture styles than a house can carry."""
    out = []
    rooms = (record.get("interior") or {}).get("rooms") or {}
    plan_of = (record.get("architecture") or {}).get("plan_room") or {}
    house_of = {v: k for k, v in plan_of.items()}
    for s in (record.get("relations") or {}).get("shared_walls", []):
        if not s["open"]:
            continue
        a, b = house_of.get(s["a"]), house_of.get(s["b"])
        if not (a in rooms and b in rooms):
            continue
        ra, rb = rooms[a], rooms[b]
        if ra.get("floor") != rb.get("floor"):
            out.append({"finding": f"{a} and {b} are open to each other but have different floors ({ra.get('floor')} / {rb.get('floor')})",
                        "severity": "moderate", "fix": "one floor through the open way, or a threshold strip where they meet"})
        la, lb = _lab_of(ra.get("walls")), _lab_of(rb.get("walls"))
        if la is not None and lb is not None and float(((la - lb) ** 2).sum()) ** 0.5 > 40:
            out.append({"finding": f"{a} and {b} are open to each other with clashing wall colours", "severity": "minor",
                        "fix": "bring the walls into one palette (the same paint, or one tone apart)"})
        ca, cb = (ra.get("ceiling") or {}).get("type"), (rb.get("ceiling") or {}).get("type")
        if ca and cb and ca != cb:
            out.append({"finding": f"{a} ({ca} ceiling) and {b} ({cb} ceiling) meet at an open way", "severity": "informational",
                        "fix": "end the ceiling with a bulkhead over the opening, or carry one type through"})
    styles = {r.get("style") for r in rooms.values() if r.get("type") in ("living", "dining", "bedroom", "study") and r.get("style")}
    if len(styles) > 2:
        out.append({"finding": f"{len(styles)} furniture styles across the house ({', '.join(sorted(styles))})", "severity": "minor",
                    "fix": "keep to one main style and one accent style"})
    return out


# ---- AI6-M3: project-wide recommendations (from this project's facts, never generic) -------------------------------
MUST = {"pooja": ("Pooja",), "puja": ("Pooja",), "walk-in": ("dressing", "wardrobe passage", "Walk-in"), "walk in": ("dressing", "Walk-in"),
        "theatre": ("theatre",), "staff": ("Staff",), "maid": ("Staff",), "study": ("Study", "Flexible room"), "lift": ("Lift",),
        "balcony": ("@balcony",), "island": ("@island",), "utility": ("Utility",), "pantry": ("Pantry",), "powder": ("Powder",)}


def recommendations(record, bundle=None):
    """What this project still lacks or could do better: client must-haves the plan does not hold, space that is
    oversized or idle, bedrooms without storage, planning checks failing, language clashes."""
    out = []
    plans = _plans(bundle)
    names = " | ".join(v[0] for _, _, p, _ in plans for v in p.rooms.values()).lower()
    pieces = [f[0] for _, _, p, _ in plans for f in p.furniture]
    balconies = sum(len(p.balconies) for _, _, p, _ in plans)
    brief = record["project"].get("brief") or {}
    for want in brief.get("must_have") or []:
        w = want.lower()
        for key, needs in MUST.items():
            if key in w:
                ok = any((n == "@balcony" and balconies) or (n == "@island" and "island" in pieces) or (n[0] != "@" and n.lower() in names)
                         for n in needs)
                if not ok:
                    out.append({"recommendation": f"the brief asks for {want!r} and the plan has none", "severity": "major",
                                "action": "add it by an edit (add a balcony to the living room) or draft again"})
                break
    carpet = record["project"]["carpet_m2"] or 1
    for k, fl, p, _ in plans:
        total = max(sum(p.area(r) for r in p.rooms), 1)
        circ = sum(p.area(r) for r in p.rooms if p.kind(r) in ("hall", "landing"))
        if circ / total > 0.15:
            out.append({"recommendation": f"{fl['name']}: circulation is {100 * circ / total:.0f} % of the floor", "severity": "minor",
                        "action": "tighten the corridor or hall (make the corridor narrower)"})
        for r, v in p.rooms.items():
            a = p.area(r)
            if v[1] == "pantry" and a > 9:
                out.append({"recommendation": f"{fl['name']}: {v[0]} is {a:.1f} m2 of storage", "severity": "moderate",
                            "action": f"make it a usable room (make the {v[0].lower()} a study)"})
            if r == "FOY" and a > 0.05 * carpet and a > 8:
                out.append({"recommendation": f"{fl['name']}: the foyer is {a:.1f} m2", "severity": "minor",
                            "action": "a console and seating niche, or give the space to the living room"})
            if v[1] == "bedroom":
                x0, y0, x1, y1 = p.rect(r)
                own = [f for f in p.furniture if f[0] == "wardrobe" and x0 <= (f[1] + f[3]) / 2 <= x1 and y0 <= (f[2] + f[4]) / 2 <= y1]
                dressing = any(p.kind(x) == "wardrobe" and x[2:] == r[2:] for x in p.rooms)
                if not own and not dressing:
                    out.append({"recommendation": f"{fl['name']}: {v[0]} has no wardrobe or dressing room", "severity": "moderate",
                                "action": f"add a wardrobe in the {v[0].lower()}: about 1.8 m of hanging per person"})
        res = p.checks(fl["entry"])
        for n, ok, d in res:
            if not ok:  # a broken rule is major; an advisory miss (rect_plan.ADVISORY) is office practice: moderate
                out.append({"recommendation": f"{fl['name']}: {n}", "severity": "major" if n in Plan.failing(res) else "moderate", "action": d[:160]})
    for c in coherence(record):
        out.append({"recommendation": c["finding"], "severity": c["severity"], "action": c["fix"]})
    for rid, dec in ((record.get("interior") or {}).get("rooms") or {}).items():
        if (dec.get("lighting") or {}).get("downlights") == "none" and dec.get("type") in ("kitchen", "study"):
            out.append({"recommendation": f"{rid}: a {dec['type']} with no downlights", "severity": "moderate",
                        "action": "task lighting is needed: downlights grid or few"})
    order = {"critical": 0, "major": 1, "moderate": 2, "minor": 3, "informational": 4}
    return sorted(out, key=lambda x: order.get(x["severity"], 9))
