"""City building bye-laws (data/city_rules.json, own-words summary of the metros' rules, see
docs/knowledge/INDIA_BYELAWS.md) applied to a generated project: storey and stilt heights set to the city's limits,
the high-rise threshold, stairs and stilt parking checked. Planning aid only: never a compliance claim."""
from __future__ import annotations

import json
import math
import re
from functools import cache
from pathlib import Path
from typing import Any

ALIASES = {"mumbai": ("mumbai", "bombay"), "delhi": ("delhi", "ncr"), "bengaluru": ("bengaluru", "bangalore"),
           "chennai": ("chennai", "madras"), "hyderabad": ("hyderabad", "secunderabad"), "kolkata": ("kolkata", "calcutta"),
           "pune": ("pune", "poona", "pimpri"), "ahmedabad": ("ahmedabad",)}


@cache
def _data() -> dict[str, Any]:
    return json.loads((Path(__file__).parent / "data" / "city_rules.json").read_text(encoding="utf-8"))["cities"]


def detect(text: str) -> str | None:
    """The metro a brief names ('3 bhk tower in Bangalore' -> 'bengaluru'), or None."""
    t = text.lower()
    return next((k for k, names in ALIASES.items() if any(re.search(rf"\b{n}\b", t) for n in names)), None)


def rules(city: str | None) -> dict[str, dict[str, Any]]:
    """Every value for the city, the national baseline filling the fields the city's text did not give
    (each value keeps its clause, confidence and where it came from)."""
    d = _data()
    out = {k: v | {"from": "national"} for k, v in d["national"]["values"].items()}
    if city and city in d:
        out |= {k: v | {"from": city} for k, v in d[city]["values"].items()}
    return out


def _cars_needed(city: str, flats: int, carpet: float) -> float | None:
    """Cars a city asks for `flats` flats of `carpet` m2 each (per-flat rules only), None where the rule is by area."""
    if city == "pune":
        per = 2 if carpet >= 150 else 1 if carpet >= 80 else 0.5 if carpet >= 30 else 0
        return per * flats
    if city == "bengaluru":  # RMP 2015 Table 23: 1 per 2 flats under 50 m2, 1 per 150 m2 (a part above half adds one)
        per = 0.5 if carpet < 50 else max(1, carpet // 150 + (carpet % 150 > 75))
        return per * flats
    if city == "mumbai":  # DCPR Table 21: 1 per 4 flats to 45 m2, per 2 to 60 m2, 1 to 90 m2, 2 above
        per = 0.25 if carpet <= 45 else 0.5 if carpet <= 60 else 1 if carpet <= 90 else 2
        return per * flats
    if city == "chennai":  # by floor area (carpet taken here: a lower bound)
        return 0 if carpet <= 50 else 0.5 * flats if carpet <= 75 else flats * carpet / 75
    if city == "kolkata":
        if carpet < 50:
            return max(0, flats - 5) / 6
        if carpet < 75:
            return max(0, flats - 3) / 4
        return flats / 2 if carpet < 100 else flats * carpet / 100
    return None


def _high_rise_line(r: dict[str, dict[str, Any]], city: str | None, stilt: bool) -> tuple[float | None, bool]:
    """The high-rise line (mm) and whether the city's rule says "above" it (rather than "and above")."""
    hr = r["high_rise_mm"]["value"] if "high_rise_mm" in r else None
    if hr and r["high_rise_mm"]["from"] == "national" and stilt:
        hr = 17500  # MBBL: 17.5 m where the ground is stilt parking (cl. 4.28)
    return hr, city in ("chennai", "pune", "mumbai")


def _stair_width(r: dict[str, dict[str, Any]], city: str | None, top: float, stairs: int) -> tuple[float, str]:
    """The high-rise stair width a city asks at `top` (mm, the top floor's level), and the rule it comes from."""
    w, key = float(r["stair_width_highrise_mm"]["value"]) if "stair_width_highrise_mm" in r else 0.0, "stair_width_highrise_mm"
    t = r.get("stair_width_tall_mm")
    if t and top > t["above_mm"]:  # Mumbai: 2.0 m above 70 m
        w, key = float(t["value"]), "stair_width_tall_mm"
    if city == "ahmedabad" and stairs >= 2 and w:  # two 1.5 m stairs may stand for one 2.0 m stair
        w = min(w, 1500.0)
    return w, key


def stair_flight_mm(city: str | None, floors: int, stilt: bool) -> float:
    """The fire-stair flight width the city asks of a block of `floors` storeys when it is a high-rise there (0 when
    not, unless the city asks a width of every common stair): the generator draws its stairs to it. In Ahmedabad two
    1.5 m stairs may stand for one 2.0 m stair (the towers have two)."""
    r = rules(city)
    hr, above = _high_rise_line(r, city, stilt)
    def height(lo_k: str, hi_k: str | None) -> float:  # a 3000 storey (2750 clear) re-levelled as apply() does it
        lo = r[lo_k]["value"] - (250 if r[lo_k].get("measured") == "floor_to_floor" else 0) if lo_k in r else 0
        hi = r[hi_k]["value"] - (250 if r[hi_k].get("measured") == "floor_to_floor" else 0) if hi_k and hi_k in r else 1e9
        return 250 + min(max(2750.0, lo), hi)
    typical = height("ceiling_min_mm", None)
    top = (height("stilt_min_clear_mm", "stilt_max_mm") if stilt else typical) + (floors - 2) * typical  # the top floor's level
    base = float(r["stair_width_mm"]["value"]) if "stair_width_mm" in r else 0.0  # every common stair (Mumbai)
    if not hr or not (top > hr if above else top >= hr):
        return base
    return max(base, _stair_width(r, city, top, 2)[0])


def car_bay_mm(city: str | None) -> tuple[float, float]:
    """The car bay the generator draws: 2.5 x 5.0 m, or the city's bigger bay."""
    r = rules(city)
    return (max(2500.0, float(r["car_bay_w_mm"]["value"])) if "car_bay_w_mm" in r else 2500.0,
            max(5000.0, float(r["car_bay_l_mm"]["value"])) if "car_bay_l_mm" in r else 5000.0)


def apply(spec: dict[str, Any], city: str | None) -> list[str]:
    """Set every storey's ceiling and the stilt's clear height to the city's limits (re-levelling the floors), and
    return the notes for the report: what was changed, and what the drawing falls short of."""
    r = rules(city)
    val = lambda k: r[k]["value"] if k in r else None  # noqa: E731
    cite = lambda k: f"{r[k]['clause']}, {r[k]['from']}, {r[k]['confidence']} confidence"  # noqa: E731
    name = _data()[city]["name"] if city in _data() else "national baseline"
    notes: list[str] = [f"{name}: its own rules are not read yet, the national baseline is used"] \
        if city in _data() and not _data()[city]["values"] else []
    levels = spec.get("levels") or [spec]
    changed: dict[tuple[float, float, str], list[str]] = {}
    elev = 0.0
    for lv in levels:
        st = lv["storeys"][0]
        slab = float(st.get("slab_mm", 150))
        stilt = "stilt" in st.get("name", "").lower()
        # a limit given floor to floor (Ahmedabad) is turned into a clear height under the slab
        ceil = float(st.get("ceiling_mm") or st["height_mm"] - slab)
        gap = float(st["height_mm"]) - ceil  # slab and ceiling zone
        clear = lambda k: val(k) - gap * (r[k].get("measured") == "floor_to_floor") if val(k) else None  # noqa: E731
        lo, hi = (clear("stilt_min_clear_mm"), clear("stilt_max_mm")) if stilt else (clear("ceiling_min_mm"), None)
        new = min(max(ceil, lo or 0), hi or math.inf)
        if new != ceil:
            st["ceiling_mm"], st["height_mm"] = new, max(float(st["height_mm"]) - ceil + new, new + slab)
            key = "stilt_max_mm" if stilt and new < ceil else "stilt_min_clear_mm" if stilt else "ceiling_min_mm"
            changed.setdefault((ceil, new, key), []).append(st["name"])
        if len(levels) > 1:
            st["elevation_mm"] = elev
        elev += float(st["height_mm"])
    for (ceil, new, key), names in changed.items():  # one note for every floor changed alike
        notes.append(f"{names[0] if len(names) == 1 else f'{names[0]} to {names[-1]}'}: clear height {ceil:.0f} -> {new:.0f} mm "
                     f"({name}: {cite(key)})")
    prog = spec["programme"]
    has_stilt = any("stilt" in lv["storeys"][0].get("name", "").lower() for lv in levels)
    hr, above = _high_rise_line(r, city, has_stilt)
    line = name if hr and r["high_rise_mm"]["from"] == city else "national baseline"
    height = elev - float(levels[-1]["storeys"][0]["height_mm"])  # to the top floor's level (most rules measure there)
    stairs = [x for x in levels[-1]["rooms"] if x["name"].startswith(("Fire Stair", "Stair"))] if len(levels) > 1 else []
    flight = min((min(x["width_mm"], x["depth_mm"]) - 150) / 2 for x in stairs) if stairs else 0
    flats = sum(p.get("flats", 0) for p in prog.get("levels", [])) or prog.get("flats", 0)
    w, wkey = (val("stair_width_mm") or 0) if flats else 0, "stair_width_mm"  # every common stair of flats (hotels differ)
    if hr and (height > hr if above else height >= hr):
        need = val("stairs_above_highrise") or 2
        hw, hkey = _stair_width(r, city, height, len(stairs))
        if hw > w or not w:
            w, wkey = hw, hkey
        notes.append(f"high-rise: top floor at {height / 1000:.1f} m, the {line} line is {hr / 1000:.1f} m ({cite('high_rise_mm')}): "
                     "fire NOC, refuge and fire lift rules may apply; verify with the fire authority")
        if len(stairs) < need:
            src = f" ({cite('stairs_above_highrise')})" if "stairs_above_highrise" in r else ""
            notes.append(f"high-rise: {len(stairs)} stair(s) drawn, {need} asked{src}")
        if w and stairs and flight < w:
            notes.append(f"high-rise: stair flights estimated at {flight:.0f} mm wide, {w:.0f} mm asked ({cite(wkey)})")
    elif w and stairs and flight < w:
        notes.append(f"stairs: flights estimated at {flight:.0f} mm wide, {w:.0f} mm asked ({cite(wkey)})")
    bw, bl = val("car_bay_w_mm"), val("car_bay_l_mm")
    if prog.get("car_bays") is not None:
        drawn = tuple(levels[0].get("parking_bay_mm") or (2500, 5000))
        if (bw and bw > drawn[0]) or (bl and bl > drawn[1]):
            notes.append(f"parking: bays drawn {drawn[0]:.0f} x {drawn[1]:.0f}, {name} asks {bw or 2500} x {bl or 5000} "
                         f"({cite('car_bay_w_mm' if bw else 'car_bay_l_mm')}): fewer bays fit")
        elif drawn != (2500, 5000):
            notes.append(f"parking: bays drawn {drawn[0]:.0f} x {drawn[1]:.0f}, the {name} size "
                         f"({cite('car_bay_w_mm' if bw and bw > 2500 else 'car_bay_l_mm')})")
        carpet = prog.get("flat_carpet_m2")
        need = _cars_needed(city or "", flats, carpet) if carpet else None
        if need is not None:
            pct = 0 if city == "chennai" and flats <= 6 else val("visitor_parking_pct") or 0  # Chennai: visitors over 6 flats
            if city == "mumbai":  # visitors at least one; only a fraction above a half is rounded up
                need = math.ceil(round(need + max(1.0, need * pct / 100), 6) - 0.5) if need else 0
            else:
                need = math.ceil(round(need * (100 + pct) / 100, 6))
            prog["car_bays_needed"] = need
            lower = "; tiers taken on carpet area, so a lower bound" if city not in ("pune", "mumbai") else ""
            if prog["car_bays"] < need or lower:  # a pass on carpet tiers may still fall short on floor area
                notes.append(f"parking: {prog['car_bays']} car bays drawn, about {need} needed with visitors{lower} ({cite('parking_rule')})")
        elif city in ("delhi", "hyderabad", "ahmedabad"):  # rules by built-up area (the floors of flats, gross)
            upper = [lv for lv in levels if "stilt" not in lv["storeys"][0].get("name", "").lower()]
            built = sum(x["width_mm"] * x["depth_mm"] for lv in upper for x in lv["rooms"]) / 1e6
            park = sum(x["width_mm"] * x["depth_mm"] for lv in levels for x in lv["rooms"] if x["occupancy"] == "parking") / 1e6
            if city == "delhi":
                need = math.ceil(2 * built / 100)
                prog["car_bays_needed"] = need
                msg = (f"{prog['car_bays']} car bays drawn ({park:.0f} m2, about {park / 28:.0f} ECS at 28 m2 a stilt ECS), "
                       f"{need} ECS needed (2 per 100 m2 of {built:.0f} m2 built-up)")
            else:
                pct = 30 if city == "hyderabad" else 20
                msg = f"{park:.0f} m2 of parking drawn, {pct}% of {built:.0f} m2 built-up asks {pct * built / 100:.0f} m2"
            notes.append(f"parking: {msg} ({cite('parking_rule')})")
        elif "parking_rule" in r:
            notes.append(f"parking rule ({name}): {val('parking_rule')} ({cite('parking_rule')})")
    prog["city_rules"] = {"city": city or "national", "name": name, "basis": _data()[city or "national"]["rule"]
                          if city in _data() or city is None else "", "changes_and_checks": notes}
    return notes
