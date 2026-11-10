"""AI6-M4: budget-aware design. Tiers choose the material grade; quantities come from the plan; money comes only
from the owner's rates.

    TIERS                                   economy / standard / premium / luxury: finish choices per room type
    apply_tier(design, tier)                -> design: the tier's finishes on every room type (validated)
    quantities(bundle, design, ceiling_mm)  -> per room: floor, wall, ceiling (m2), skirting (m), wardrobe (m),
                                               furniture and fitting counts, each with its basis
    estimate(quantities, design, rates)     -> cost lines where the owner has set a rate; "rate not set" otherwise
    compare(bundle, design, tiers, rates)   -> what changes between tiers, room by room

Rates are never invented: rates.json (template written empty) carries a region, currency, source and date, and a rate
per finish or trade; a line without a rate has no cost, and the totals say how many lines are unpriced.
"""

import copy
import json
import os

from . import design_spec as DS
from .furniture.finishes import FINISHES
from .rect_plan import Plan

MAIN = ("living", "dining", "hall", "landing", "study")
TIERS = {
    "economy": {"main": ("porcelain_white", "white_paint"), "bedroom": ("laminate_oak", "white_paint"),
                "kitchen": ("ceramic_tile", "white_paint"), "bathroom": ("ceramic_tile", {"lower": "ceramic_tile", "upper": "white_paint", "split_mm": 1200}),
                "ceiling_main": {"type": "flat"}, "note": "vitrified and ceramic tile, laminate, emulsion paint, flat ceilings"},
    "standard": {"main": ("porcelain_beige", "warm_grey_paint"), "bedroom": ("laminate_oak", "warm_grey_paint"),
                 "kitchen": ("porcelain_white", "white_paint"), "bathroom": ("porcelain_beige", {"lower": "porcelain_beige", "upper": "white_paint", "split_mm": 1200}),
                 "ceiling_main": {"type": "false", "drop_mm": 120}, "note": "large-format porcelain, laminate, false ceilings in the living spaces"},
    "premium": {"main": ("marble_beige", "microcement"), "bedroom": ("parquet_oak", "wallpaper_linen"),
                "kitchen": ("terrazzo", "white_paint"), "bathroom": ("marble_tile", {"lower": "marble_tile", "upper": "white_paint", "split_mm": 1200}),
                "ceiling_main": {"type": "cove", "width_mm": 420, "drop_mm": 220}, "note": "marble and engineered oak, microcement, coves"},
    "luxury": {"main": ("marble_statuario", "walnut_panel"), "bedroom": ("parquet_dark", "wallpaper_linen"),
               "kitchen": ("marble_statuario", "white_paint"), "bathroom": ("marble_statuario", {"lower": "marble_statuario", "upper": "warm_grey_paint", "split_mm": 1200}),
               "ceiling_main": {"type": "cove", "width_mm": 500, "drop_mm": 260}, "note": "Italian marble, walnut panelling, dark parquet, deep coves"},
}
RATE_ITEMS = ["floor:" + f for f in sorted(FINISHES)] + ["walls:" + f for f in sorted(FINISHES)] + \
             ["ceiling:flat", "ceiling:false", "ceiling:cove", "skirting", "wardrobe", "furniture:each", "fitting:each"]


def apply_tier(design, tier):
    if tier not in TIERS:
        raise ValueError(f"tier: one of {', '.join(TIERS)}")
    t = TIERS[tier]
    d = DS.complete(design)
    for rt in MAIN:
        d["room_types"][rt].update({"floor": t["main"][0], "walls": t["main"][1]})
        if rt in ("living", "dining"):
            d["room_types"][rt]["ceiling"] = copy.deepcopy(t["ceiling_main"])
    d["room_types"]["bedroom"].update({"floor": t["bedroom"][0], "walls": t["bedroom"][1]})
    d["room_types"]["kitchen"].update({"floor": t["kitchen"][0], "walls": t["kitchen"][1]})
    d["room_types"]["bathroom"].update({"floor": t["bathroom"][0], "walls": copy.deepcopy(t["bathroom"][1])})
    DS.validate({k: v for k, v in d.items() if k != "concept"})
    return d


def quantities(bundle, design=None, ceiling_mm=3000):
    """Per plan room, from the plan's geometry: floor and ceiling area, wall area (clear perimeter x height less the
    openings in it), skirting (perimeter less door widths), wardrobe run, furniture and fitting counts."""
    d = DS.complete(design)
    out = []
    for k, fl in enumerate((bundle or {}).get("floors") or []):
        p = Plan.from_dict(fl["plan"])
        for r, (name, kind, *_rest) in p.rooms.items():
            bx0, by0, bx1, by1 = p.inner_box(r)
            per = 2 * ((bx1 - bx0) + (by1 - by0)) / 1000
            area = p.area(r)
            doors = [dd for dd in p.doors if r in (dd[1], dd[2])]
            wins = [w for w in p.windows if w[0] == r]
            opening_m2 = sum(dd[5] * (2100 if dd[5] < 1400 else 2400) for dd in doors) / 1e6 + sum(w[3] * (w[5] - w[4]) for w in wins) / 1e6
            x0, y0, x1, y1 = p.rect(r)
            inside = [f for f in p.furniture if x0 <= (f[1] + f[3]) / 2 <= x1 and y0 <= (f[2] + f[4]) / 2 <= y1]
            dec = DS.room(d, r, kind) if kind in DS.ROOM_TYPES else DS.room(d, r, "room")
            out.append({"floor": k, "room": r, "name": name, "type": kind,
                        "floor_m2": round(area, 2), "ceiling_m2": round(area, 2),
                        "walls_m2": round(max(0.0, per * ceiling_mm / 1000 - opening_m2), 2),
                        "skirting_m": round(max(0.0, per - sum(dd[5] for dd in doors) / 1000), 2) if dec.get("skirting") else 0.0,
                        "wardrobe_m": round(sum(max(f[3] - f[1], f[4] - f[2]) for f in inside if f[0] == "wardrobe") / 1000, 2),
                        "furniture": len([f for f in inside if f[0] not in ("wc", "basin", "shower")]),
                        "fittings": len([f for f in inside if f[0] in ("wc", "basin", "shower")]),
                        "finish": {"floor": dec.get("floor"), "walls": dec.get("walls"), "ceiling": (dec.get("ceiling") or {}).get("type")},
                        "basis": "calculated from the plan (centreline rooms less half walls; openings deducted)"})
    return out


def rates_template(path):
    """Write an empty rates file (if none exists) for the owner to fill: nothing is priced until they do."""
    if os.path.isfile(path):
        return path
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"region": "", "currency": "INR", "source": "", "date": "", "note": "rate per unit: m2 for floor / walls / ceiling, "
                   "m for skirting and wardrobe, each for furniture and fittings; leave null where unknown",
                   "rates": {k: None for k in RATE_ITEMS}}, f, indent=1)
    return path


def load_rates(path):
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("rates"), dict):
        raise ValueError("rates file: {region, currency, source, date, rates: {item: rate}}")
    return data


def _wall_key(w):
    return w if isinstance(w, str) else (w or {}).get("upper") if isinstance(w, dict) else None


def estimate(qty, rates=None):
    """Cost lines per room where a rate is set; every unpriced line is listed, never filled in."""
    rr = (rates or {}).get("rates") or {}
    lines, unpriced, total = [], [], 0.0
    for q in qty:
        items = [(f"floor:{q['finish']['floor']}", q["floor_m2"], "m2"), (f"walls:{_wall_key(q['finish']['walls'])}", q["walls_m2"], "m2"),
                 (f"ceiling:{q['finish']['ceiling']}", q["ceiling_m2"], "m2"), ("skirting", q["skirting_m"], "m"),
                 ("wardrobe", q["wardrobe_m"], "m"), ("furniture:each", q["furniture"], "no."), ("fitting:each", q["fittings"], "no.")]
        for key, n, unit in items:
            if not n:
                continue
            rate = rr.get(key)
            if isinstance(rate, (int, float)) and not isinstance(rate, bool) and rate >= 0:
                cost = round(n * rate, 2)
                total += cost
                lines.append({"room": q["room"], "floor": q["floor"], "item": key, "qty": n, "unit": unit, "rate": rate, "cost": cost, "basis": "owner's rate"})
            else:
                unpriced.append({"room": q["room"], "floor": q["floor"], "item": key, "qty": n, "unit": unit})
    meta = {k: (rates or {}).get(k) for k in ("region", "currency", "source", "date")}
    return {"lines": lines, "unpriced": unpriced, "total": round(total, 2), "rates": meta,
            "note": "no rates set: quantities only" if not lines else f"{len(unpriced)} line(s) unpriced: set their rates to complete the estimate"}


def compare(bundle, design, tiers, rates=None, ceiling_mm=3000):
    """The tiers side by side: each room's finishes and, where rates exist, the cost of each tier."""
    out = {}
    for t in tiers:
        d = apply_tier(design, t)
        q = quantities(bundle, d, ceiling_mm)
        e = estimate(q, rates)
        out[t] = {"note": TIERS[t]["note"], "total": e["total"], "unpriced": len(e["unpriced"]),
                  "rooms": {f"{x['floor']}:{x['room']}": x["finish"] for x in q}}
    changes = []
    if len(tiers) == 2:
        a, b = (out[t]["rooms"] for t in tiers)
        changes = [{"room": r, tiers[0]: a[r], tiers[1]: b[r]} for r in a if a[r] != b.get(r)]
    return {"tiers": out, "changes": changes}
