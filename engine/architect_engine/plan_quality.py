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
