"""AI4b: a structured brief (llm.extract_brief) -> a room programme the designer plans from. Deterministic, no model.

    from_brief(brief) -> {rooms: [{name, type, zone, area_m2, min_width_mm, size_mm, opens_off, note}],
                          carpet_m2, rooms_m2, circulation_m2, scale, fits, warnings, rules}

Every room the brief implies gets a target area, scaled so rooms plus circulation fill the stated carpet area, and
never below the NBC 2016 Part 3 minimum (secondary sources, docs/mastery/KNOWLEDGE_BASE.md). It does not draw a
plan: walls, doors and windows stay the designer's (tools/premium_3bhk.py shows a plan built from such a programme).
"""

import math

SQFT_PER_M2 = 10.764
CIRCULATION = 0.12  # foyer excluded: corridors and halls as a share of carpet (premium single-floor apartments)
# type: (zone, base m2 for a premium home, NBC minimum m2, minimum width mm, opens off)
BASE = {
    "hall": ("public", 6.0, 0.0, 1500, "the entrance door only (no room opens off the foyer)"),
    "living": ("public", 25.0, 9.5, 3600, "the foyer"),
    "dining": ("public", 14.0, 9.5, 3000, "the living room or the kitchen"),
    "study": ("semi-private", 11.0, 7.5, 2700, "the public hall, away from the living room"),
    "theatre": ("semi-private", 22.0, 9.5, 3500, "a sound lock off the public hall"),
    "kitchen": ("service", 11.0, 5.0, 2400, "the hall or the dining room"),
    "utility": ("service", 4.5, 2.0, 1500, "the kitchen, with a service door"),
    "pantry": ("service", 4.0, 2.0, 1500, "the kitchen"),
    "room": ("service", 8.0, 7.5, 2100, "the utility (staff room, with its own WC)"),
    "garage": ("service", 15.0, 0.0, 3000, "outside"),
    "landing": ("public", 8.0, 0.0, 1000, "the hall (stair)"),
    "bedroom": ("private", 13.5, 7.5, 3000, "the bedroom corridor (no separate lobby)"),
    "wardrobe": ("private", 4.0, 0.0, 1500, "its bedroom"),
    "bathroom": ("private", 4.5, 1.8, 1500, "its bedroom or dressing room"),
}
MASTER = {"bedroom": (18.0, 9.5), "wardrobe": (5.5, 0.0), "bathroom": (6.0, 1.8)}  # the master suite's base and minimum
RULES = ["single floor unless the brief asks for more", "no room opens off the foyer",
         "bedrooms reached without crossing the living room, dining room or kitchen",
         "no bathroom opens to the living room, dining room or kitchen",
         "a closed door between the kitchen or living room and the bedroom wing",
         "wet rooms stacked on shared walls or their own shafts"]


SMALL_PLOT_M2 = 120  # plots under this area take the small-plot margins (about 30 x 40 ft and smaller)


def margins(w_mm, d_mm):
    """(front, rear, side, small) setbacks in mm for a plot w x d mm (width along the road). A plot under 120 m2 takes the small-plot
    margins most Indian byelaws allow: 1.5 m front, 1.0 m rear, 0.6 m each side; a larger plot 3, 1.5 and 1 m. Assumed: the city's byelaws
    and the road side decide. plot_site, plan_edit and plan_review read this one function so the house, its site and the review agree."""
    small = w_mm * d_mm < SMALL_PLOT_M2 * 1e6
    return (1500, 1000, 600, True) if small else (3000, 1500, 1000, False)


def _count(brief, t):
    return sum(r["count"] for r in brief.get("rooms") or [] if r.get("type") == t)


def _wants(brief, *words):
    text = " ".join(brief.get("must_have") or []).lower()
    return any(w in text for w in words)


def from_brief(brief):
    if not isinstance(brief, dict) or not isinstance(brief.get("bhk"), int) or not 0 <= brief["bhk"] <= 10:
        raise ValueError("brief: a dict with an integer bhk (0 to 10), as llm.extract_brief returns")
    bhk = brief["bhk"]
    beds = max(bhk, _count(brief, "bedroom"))
    floors = brief.get("floors") or 1
    rooms, notes = [], []

    def add(t, name, master=False, note=""):
        zone, base, nbc, width, off = BASE[t]
        if master and t in MASTER:
            base, nbc = MASTER[t]
        rooms.append({"name": name, "type": t, "zone": zone, "base": base, "nbc": nbc, "min_width_mm": width,
                      "opens_off": off, "note": note})

    add("hall", "Foyer")
    add("living", "Living room")
    add("dining", "Dining")  # every Indian home plans a dining space, even a 1 BHK
    add("kitchen", "Kitchen", note="island: aisles >= 1070 mm all round" if _wants(brief, "island") else "")
    if _wants(brief, "island"):
        rooms[-1]["base"], rooms[-1]["min_width_mm"] = 16.0, 3600
    compact = bool(brief.get("compact"))  # the Indian small-plot 2BHK: one attached bath + one common bath, built-in wardrobes, no utility room
    walk_in = (_wants(brief, "walk-in", "walk in", "dressing") or _count(brief, "wardrobe") >= beds > 0) and not compact
    attached = 1 if compact and beds > 1 else max(_count(brief, "bathroom"), beds)
    for i in range(beds):
        name = "Master bedroom" if i == 0 else f"Bedroom {i + 1}"
        add("bedroom", name, master=i == 0)
        if walk_in:
            add("wardrobe", f"{name} dressing", master=i == 0)
        if i < attached:
            add("bathroom", f"{name} bath", master=i == 0)
    for _ in range(max(0, _count(brief, "bathroom") - beds) if not compact else (1 if beds > 1 else 0)):
        add("bathroom", "Common bath")
    if bhk >= 3 or _wants(brief, "powder", "guest toilet"):
        rooms.append({"name": "Powder room", "type": "bathroom", "zone": "public", "base": 2.5, "nbc": 1.1,
                      "min_width_mm": 1500, "opens_off": "the public hall, out of sight of the front door", "note": ""})
    for t, name in (("study", "Study"), ("theatre", "Home theatre"), ("utility", "Utility"), ("pantry", "Pantry"), ("garage", "Garage")):
        for i in range(_count(brief, t) or (1 if _wants(brief, name.split()[-1].lower()) else 0)):
            add(t, name if i == 0 else f"{name} {i + 1}")
    if not compact and not any(r["type"] == "utility" for r in rooms) and bhk >= 1:  # reviewers: even a 1BHK needs a washing area by the kitchen
        add("utility", "Utility")
    if _wants(brief, "staff", "maid", "servant", "help"):
        add("room", "Staff room")
        rooms.append({"name": "Staff WC", "type": "bathroom", "zone": "service", "base": 2.5, "nbc": 1.1,
                      "min_width_mm": 1200, "opens_off": "the staff room", "note": ""})
    if _wants(brief, "pooja", "puja", "prayer", "mandir"):
        rooms.append({"name": "Pooja", "type": "room", "zone": "public", "base": 2.0, "nbc": 0.0, "min_width_mm": 1200,
                      "opens_off": "the living room or the hall, facing east where possible", "note": ""})
    if floors > 1:  # AI4-3: a stacked duplex: the stair (and a lift if asked) on every floor, a family lounge upstairs
        rooms.append({"name": "Stair", "type": "stair", "zone": "public", "base": 11.0, "nbc": 9.0, "min_width_mm": 2400,
                      "opens_off": "the hall, on every floor (stacked)", "note": "U dogleg, 175 mm risers, 280 mm goings"})
        if _wants(brief, "lift", "elevator"):
            rooms.append({"name": "Lift", "type": "lift", "zone": "public", "base": 3.6, "nbc": 2.6, "min_width_mm": 1800,
                          "opens_off": "the hall, on every floor (stacked)", "note": "shaft only: the lift itself is the supplier's"})
        rooms.append({"name": "Family lounge", "type": "living", "zone": "public", "base": 14.0, "nbc": 9.5, "min_width_mm": 2400,
                      "opens_off": "the upper hall", "note": "upper floor"})
    if _wants(brief, "balcony", "deck", "sit out", "sit-out"):
        notes.append("balcony asked for: drafted on the living room's prime facade (edit it by instruction)")

    base_sum = sum(r["base"] for r in rooms)
    carpet = round(brief["carpet_sqft"] / SQFT_PER_M2, 1) if isinstance(brief.get("carpet_sqft"), int) and brief["carpet_sqft"] > 0 else None
    budget = carpet * (1 - CIRCULATION) if carpet else base_sum
    scale = budget / base_sum
    fits = sum(r["nbc"] for r in rooms) <= budget
    for r in rooms:
        a = max(r["base"] * scale, r["nbc"])
        if compact:  # drawn clear sizes lose the wall thickness: keep the second bedroom and kitchen over their NBC minimum once drawn
            a = max(a, {"Bedroom 2": 8.6, "Kitchen": 5.8}.get(r["name"], 0))
        r["area_m2"] = round(a * 2) / 2
        w = max(r["min_width_mm"], math.sqrt(a * 1e6 / 1.3))  # a 1 : 1.3 room unless the minimum width is wider
        r["size_mm"] = [int(round(w, -2)), int(round(a * 1e6 / w, -2))]
        del r["base"], r["nbc"]
    used = round(sum(r["area_m2"] for r in rooms), 1)
    warnings = list(notes)
    if carpet is None:
        warnings.append("no carpet area in the brief: areas are the premium baseline; ask the client")
    elif not fits:
        warnings.append(f"{carpet} m2 cannot hold these rooms at NBC minimums plus circulation: drop rooms or enlarge")
    elif scale < 0.8:
        warnings.append(f"tight: rooms at {scale:.0%} of the premium baseline")
    elif scale > 1.6:
        warnings.append(f"generous: rooms at {scale:.0%} of the baseline; consider more rooms (study, theatre) instead of bigger ones")
    if floors > 1:
        warnings.append(f"{floors} floors: drafted as a stacked plan (walls, stair and wet rooms aligned floor to floor)"
                        + ("; more than two floors: the stair is drawn between the ground and first floors only" if floors > 2 else ""))
    plot = brief.get("plot_m") or ([v * 0.3048 for v in brief["plot_ft"]] if brief.get("plot_ft") else None)
    # a plot (width along the road, depth): the buildable box after the usual small-plot margins (3 m front setback for
    # parking or a lawn, 1.5 m rear, 1 m side margins both sides, for windows); the city's own byelaws decide the real numbers
    # small plots (under 120 m2, about 30 x 40 ft and below) take the small-plot margins most Indian byelaws allow: 1.5 m front,
    # 1.0 m rear, 0.6 m each side (assumed: the city's byelaws and the plot's road side decide)
    front, rear, side, small = margins(plot[0] * 1000, plot[1] * 1000) if plot else (3000, 1500, 1000, False)
    buildable = [round(plot[0] * 1000 - 2 * side), round(plot[1] * 1000 - front - rear)] if plot else None
    if buildable:
        warnings.append(f"plot {plot[0]:.1f} x {plot[1]:.1f} m: buildable {buildable[0] / 1000:.1f} x {buildable[1] / 1000:.1f} m "
                        f"after {front / 1000:g} m front, {rear / 1000:g} m rear and {side / 1000:g} m side margins each side "
                        f"({'the small-plot margins most byelaws allow under 120 m2; ' if small else ''}assumed: check the local byelaws)")
    return {"rooms": rooms, "floors": floors, "carpet_m2": carpet, "plot_mm": [round(v * 1000) for v in plot] if plot else None,
            "buildable_mm": buildable, "rooms_m2": used, "circulation_m2": round((carpet or used / (1 - CIRCULATION)) - used, 1),
            "scale": round(scale, 2), "fits": fits, "warnings": warnings, "compact": compact,
            "rules": RULES + [f"client: avoid {a}" for a in brief.get("avoid") or []], "unclear": list(brief.get("unclear") or [])}
