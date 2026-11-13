"""CI-001: drafted plans measured against real Indian flats, so "the plan is wrong" becomes numbers that can be fixed.

    measure(plan, brief) -> {carpet_m2, target_m2, carpet_ratio, rooms: [...], findings: [...], score}

Reference: the medians of 825 published builder unit plans (about 2,100 dimensioned rooms, 12 cities), collected
2026-11-09 from each project's schema.org FloorPlan data (`architectural-cad-bim-automation/docs/knowledge/
FLAT_ROOM_STATISTICS.md`). The tolerances below are this module's own assumption, stated so they can be tuned:
a room's area may sit 35 % either side of the market median for its type and size of flat, and its long side may be up
to 1.35 x the median proportion (a bedroom at 1.2 is fine up to about 1.6; a 3.4 x 9.1 m bedroom, 2.7, is not).
"""

MEDIANS = {  # room type -> {bhk: (short_m, long_m, area_m2)}
    "living": {1: (3.21, 4.87, 14.9), 2: (3.20, 5.22, 16.6), 3: (3.38, 5.90, 20.7), 4: (4.05, 6.00, 28.9)},
    "dining": {2: (2.46, 3.73, 9.2), 3: (3.12, 3.70, 11.4), 4: (3.46, 4.61, 15.0)},
    "kitchen": {1: (1.96, 2.75, 5.8), 2: (2.29, 3.01, 7.1), 3: (2.49, 3.33, 8.4), 4: (2.90, 4.02, 11.4)},
    "bedroom": {1: (3.05, 3.35, 10.5), 2: (3.05, 3.65, 11.1), 3: (3.29, 3.84, 12.5), 4: (3.35, 3.96, 13.5)},
    "bathroom": {1: (1.37, 2.12, 2.7), 2: (1.42, 2.29, 3.2), 3: (1.52, 2.44, 3.7), 4: (1.62, 2.60, 4.2)},
    "utility": {2: (1.08, 1.77, 2.3), 3: (1.37, 2.30, 3.5), 4: (1.51, 2.74, 4.5)},
    "hall": {2: (1.30, 1.85, 2.5), 3: (1.50, 2.38, 3.6), 4: (1.51, 2.31, 4.4)},
    "wardrobe": {2: (1.65, 2.75, 4.5), 3: (1.67, 2.50, 4.3), 4: (1.70, 2.15, 3.8)},
}
AREA_TOL = 0.35
RATIO_TOL = 1.35
CARPET_TOL = 0.10
SOURCE = "FLAT_ROOM_STATISTICS.md (825 builder unit plans, 2026-11-09); tolerances: this module's assumption"


def _median(kind, bhk):
    t = MEDIANS.get(kind)
    if not t:
        return None
    return t.get(bhk) or t[min(t, key=lambda k: abs(k - bhk))]


def _circulation(name, kind):
    return kind in ("hall", "landing") and any(w in name.lower() for w in ("lobby", "passage", "corridor", "hall"))


def measure(p, brief):
    """p: a rect_plan.Plan (one floor); brief: {bhk, carpet_sqft, ...}."""
    bhk = int(brief.get("bhk") or 2)
    rooms, findings = [], []
    carpet = 0.0
    for rid, (name, kind, zone, x0, y0, x1, y1) in p.rooms.items():
        w, d = p.interior(rid) if hasattr(p, "interior") else (x1 - x0, y1 - y0)
        short, long_ = sorted((w / 1000, d / 1000))
        area = short * long_
        carpet += area
        m = None if _circulation(name, kind) else _median(kind, bhk)
        row = {"room": rid, "name": name, "type": kind, "size_m": [round(short, 2), round(long_, 2)], "area_m2": round(area, 1),
               "ratio": round(long_ / short, 2) if short else None}
        if _circulation(name, kind):  # a lobby or passage is judged as circulation: clear width only, not foyer medians
            row["circulation"] = True
            if short < 0.995:
                findings.append({"room": rid, "issue": "width", "detail": f"{name}: {short:.2f} m clear, under 1.0 m (NBC)"})
        if m:
            ms, ml, ma = m
            row["median"] = {"size_m": [ms, ml], "area_m2": ma, "ratio": round(ml / ms, 2)}
            lo, hi = ma * (1 - AREA_TOL), ma * (1 + AREA_TOL) * (1.5 if name.lower().startswith("master") else 1.0)
            if not lo <= area <= hi:
                findings.append({"room": rid, "issue": "area", "detail": f"{name}: {area:.1f} m2, market median {ma} m2 (fine {lo:.1f}-{hi:.1f})"})
            if row["ratio"] and row["ratio"] > (ml / ms) * RATIO_TOL:
                findings.append({"room": rid, "issue": "proportion",
                                 "detail": f"{name}: {short:.2f} x {long_:.2f} m (1:{row['ratio']}), market median 1:{ml / ms:.2f}"})
        rooms.append(row)
    target = (brief.get("carpet_sqft") or 0) * 0.0929
    ratio = carpet / target if target else None
    if ratio and abs(ratio - 1) > CARPET_TOL:
        findings.append({"room": None, "issue": "carpet", "detail": f"carpet {carpet:.1f} m2 against the brief's {target:.1f} m2 ({(ratio - 1) * 100:+.0f} %)"})
    judged = [r for r in rooms if "median" in r]
    bad = {f["room"] for f in findings if f["room"]}
    return {"carpet_m2": round(carpet, 1), "target_m2": round(target, 1), "carpet_ratio": round(ratio, 3) if ratio else None,
            "rooms": rooms, "findings": findings, "rooms_in_range": f"{sum(1 for r in judged if r['room'] not in bad)}/{len(judged)}",
            "source": SOURCE}


# ---- CI-001 phase 3: four explained scores (each 0-10, every point traced to a measured fact) -----------------------

ADJ = [("FOY", "LIV", "the foyer opens into the living room"), ("LIV", "DIN", "living and dining are one space"),
       ("DIN", "KIT", "the kitchen is off the dining"), ("KIT", "UTL", "the utility is off the kitchen")]
HABITABLE = ("living", "dining", "kitchen", "bedroom", "study")
PRIVACY_CHECKS = ("no room opens off the foyer", "bedrooms reached without crossing", "bedrooms deeper than every public room",
                  "front door: no direct view", "no bathroom opens")


def scores(p, entry="FOY"):
    """{adjacency, privacy, daylight, structure: {score, facts}, overall}: what each number rests on is in its facts."""
    g = p.graph()
    out = {}
    # adjacency: the reference flats' required links, and every bedroom off a passage, every attached bath off its suite
    req = [(a, b, why) for a, b, why in ADJ if a in p.rooms and b in p.rooms]
    beds = [r for r in p.rooms if p.kind(r) == "bedroom"]
    lob = {r for r in p.rooms if p.kind(r) in ("hall", "landing") and r != "FOY"}  # any passage, lobby or corridor (not the foyer)
    facts, ok = [], 0
    for a, b, why in req:
        hit = b in g[a]
        ok += hit
        facts.append(("met: " if hit else "MISSED: ") + why)
    for b in beds:
        hit = bool(g[b] & lob)
        ok += hit
        facts.append(("met: " if hit else "MISSED: ") + f"{p.rooms[b][0]} opens off a passage")
    n = len(req) + len(beds)
    out["adjacency"] = {"score": round(10 * ok / n, 1) if n else None, "facts": facts}
    # privacy: Plan.checks' zoning rules
    chk = [(nm, good, d) for nm, good, d in p.checks(entry) if any(nm.startswith(k) for k in PRIVACY_CHECKS)]
    out["privacy"] = {"score": round(10 * sum(good for _, good, _ in chk) / len(chk), 1) if chk else None,
                      "facts": [("pass: " if good else "FAIL: ") + nm + (f" ({d})" if d and not good else "") for nm, good, d in chk]}
    # daylight: glazing against floor area, 1/8 earns full marks, NBC's 1/10 earns 8
    facts, vals = [], []
    for r in p.rooms:
        if p.kind(r) not in HABITABLE:
            continue
        glass = sum(w[3] * (w[5] - w[4]) for w in p.windows if w[0] == r) / 1e6
        ratio = glass / max(p.area(r), 0.1)
        vals.append(min(1.0, ratio / 0.125))
        facts.append(f"{p.rooms[r][0]}: glazing 1/{(1 / ratio) if ratio else 0:.1f} of the floor" if ratio else f"{p.rooms[r][0]}: NO window")
    out["daylight"] = {"score": round(10 * sum(vals) / len(vals), 1) if vals else None, "facts": facts}
    # structure: the longest beam along a wall line between columns; 6 m and under is full marks, minus 1.5 a metre over
    from .planner import _wall_lines
    worst, uncovered = 0, 0
    for ax, c, lo, hi in _wall_lines(p):
        on = sorted(q[ax] for q in p.columns if q[1 - ax] == c and lo <= q[ax] <= hi)
        gaps = [b - a for a, b in zip(on, on[1:])]
        worst = max([worst] + gaps)
        uncovered += bool(not on)
    s = max(0.0, 10 - 1.5 * max(0, worst / 1000 - 6))
    out["structure"] = {"score": round(s, 1), "facts": [f"longest beam between columns along a wall: {worst / 1000:.2f} m",
                                                         f"{len(p.columns)} columns; wall lines with no column on them: {uncovered}"]}
    vals = [v["score"] for v in out.values() if v["score"] is not None]
    out["overall"] = round(sum(vals) / len(vals), 1) if vals else None
    return out
