"""Plain-English project description -> layout brief.

The local LLM (Ollama) only extracts intent into a small JSON record (BHK
count, plot size, facing, floors, Vastu, extra rooms). Room lists, areas and
the buildable footprint are then produced by deterministic rules here, so the
model never invents geometry. Without Ollama, a regular-expression parser
reads the same fields.
"""
from __future__ import annotations

import json
import math
import re
import urllib.request
from typing import Any

FT = 304.8
FIELDS = ("bhk", "plot_width", "plot_depth", "unit", "facing", "floors", "vastu", "extras")
# office defaults, stated in the brief's notes; local bye-laws govern real setbacks
SETBACKS_MM = {"front": 3000, "rear": 1500, "side": 1000}  # fallback when no plot size is given


def setbacks(frontage_mm: float, depth_mm: float) -> dict[str, Any]:
    """Setbacks that scale with the plot, after the Bengaluru RMP 2015 zoning regulations (as amended 2025) for
    buildings up to 12 m, as summarised by secondary sources (not verified against the notified text):
    plots up to 150 m2: front 0.9 m, rear 0.7 m, one side 0.7 m; larger plots: front 12 % and rear 8 % of the
    depth, 8 % of the width each side. Rounded to 50 mm. Local bye-laws govern; the brief's notes say so."""
    if frontage_mm * depth_mm / 1e6 <= 150:
        return {"front": 900, "rear": 700, "side": 700, "sides": 1}
    r = lambda v: round(v / 50) * 50  # noqa: E731
    return {"front": r(0.12 * depth_mm), "rear": r(0.08 * depth_mm), "side": r(0.08 * frontage_mm), "sides": 2}
EXTRAS = {"pooja": ("Pooja", "pooja", 3.5), "study": ("Study", "study", 9.0), "utility": ("Utility", "utility", 4.0),
          "store": ("Store", "store", 3.5), "guest": ("Guest Bedroom", "sleeping", 11.0),
          # sizes from the reviewed Indian house plans (docs/knowledge/drawing-reviews batches 05-08):
          # powder toilet about 2.5 x 1.45; servant's room about 3 x 3 with a compact toilet about 1.45 x 1.55
          "powder": ("Powder Room", "toilet", 3.6), "servant": ("Servant Room", "servant", 9.0)}
# a servant's room always comes with its own toilet
EXTRA_ATTACHED = {"servant": {"name": "Servant Toilet", "occupancy": "toilet", "area_m2": 2.3, "attached_to": "Servant Room"}}
LUXURY_CORRIDOR_MM = 1800  # luxury houses reviewed run passages of 1.8-2.45 m (batches 06, 08)
PROMPT = """Extract the house brief from the text as JSON with exactly these keys:
bhk (integer bedrooms), plot_width (number or null), plot_depth (number or null), unit ("ft" or "m" or null),
facing ("N","E","S","W" or null: the side the road/entrance faces), floors (integer, 1 if not said),
vastu (true/false), accessible (true/false: wheelchair or elderly use), luxury (true/false: luxury house, villa or bungalow),
bathtub (true/false: only if a bathtub or jacuzzi is asked for),
extras (list chosen from: pooja, study, utility, store, guest, powder, servant).
Use bhk 0 for a studio.
Text: """


def parse_rules(text: str) -> dict[str, Any]:
    t = text.lower()
    bhk = re.search(r"(\d+)\s*-?\s*(?:bhk|bed\s*rooms?|bedrooms?)", t)
    plot = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|by|\*)\s*(\d+(?:\.\d+)?)\s*(feet|foot|ft|'|m|meter|metre|meters|metres)?", t)
    facing = re.search(r"\b(north|east|south|west)[-\s]?facing", t)
    studio = re.search(r"\bstudio\b|\b1\s*rk\b", t)
    floors = 2 if re.search(r"\bduplex\b|\bg\s*\+\s*1\b|two[-\s]storey|2[-\s]storey|double[-\s]storey", t) else 1
    # an uneven plot: "front 40 rear 46 left 58 right 62 ft", or its corners "(0,0) (40,0) (46,62) (0,58)" road edge first
    num = r"(\d+(?:\.\d+)?)"
    sides = {k: re.search(rf"\b(?:{names})\s*(?:side|width|depth|boundary)?\s*(?:is|of|=|:)?\s*{num}", t)
             for k, names in (("front", "front|frontage|road side"), ("rear", "rear|back"), ("left", "left"), ("right", "right"))}
    corners = [(float(x), float(y)) for x, y in re.findall(rf"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", t)]
    uneven: dict[str, Any] = {}
    if len(corners) >= 3:
        uneven = {"plot_corners": corners}
    elif all(sides.values()):
        uneven = {"plot_sides": {k: float(m.group(1)) for k, m in sides.items()}}
    if uneven:
        plot = None  # the plain "W x D" reading does not apply
        uneven["unit"] = "m" if re.search(r"\d\s*(?:m|meter|metre|meters|metres)\b", t) and not re.search(r"\b(?:ft|feet|foot)\b|'", t) else "ft"
    return uneven | {
        "bhk": 0 if studio and not bhk else int(bhk.group(1)) if bhk else 2,
        "accessible": bool(re.search(r"wheelchair|accessib|universal design|elderly", t)),
        "luxury": bool(re.search(r"luxur|\bvilla\b|bungalow", t)),
        "plot_width": float(plot.group(1)) if plot else None,
        "plot_depth": float(plot.group(2)) if plot else None,
        "unit": ("m" if plot.group(3) and plot.group(3).startswith("m") else "ft") if plot else uneven.get("unit"),
        "facing": facing.group(1)[0].upper() if facing else None,
        "floors": floors,
        "vastu": "vastu" in t or "vaastu" in t,
        "bathtub": bool(re.search(r"bath\s?tub|jacuzzi|soaking tub|\btub\b", t)),  # a tub only when asked for
        "extras": [k for k in EXTRAS if k in t] + (["servant"] if re.search(r"\bmaid|\bstaff room|\bdriver", t) and "servant" not in t else []),
    }


def parse_llm(text: str, model: str = "qwen3:8b", url: str = "http://localhost:11434/api/generate", timeout: float = 120) -> dict[str, Any]:
    body = json.dumps({"model": model, "prompt": PROMPT + text, "format": "json", "stream": False, "think": False,
                       "options": {"temperature": 0}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(json.loads(resp.read())["response"])
    return _clean(raw)


def _clean(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate the model's record field by field; anything malformed falls back to a default."""
    def num(v: Any) -> float | None:
        try:
            v = float(v)
            return v if math.isfinite(v) and v > 0 else None
        except (TypeError, ValueError):
            return None
    bhk = num(raw.get("bhk"))
    floors = num(raw.get("floors"))
    facing = str(raw.get("facing") or "").strip().upper()[:1]
    return {
        "bhk": int(min(max(bhk if bhk is not None else 2, 0), 6)),
        "accessible": bool(raw.get("accessible")),
        "luxury": bool(raw.get("luxury")),
        "plot_width": num(raw.get("plot_width")), "plot_depth": num(raw.get("plot_depth")),
        "unit": "m" if str(raw.get("unit") or "").lower().startswith("m") else "ft",
        "facing": facing if facing in ("N", "E", "S", "W") else None,
        "floors": int(min(max(floors or 1, 1), 2)),
        "vastu": bool(raw.get("vastu")),
        "bathtub": bool(raw.get("bathtub")),
        "extras": [e for e in (raw.get("extras") or []) if e in EXTRAS],
    }


def bath_programme(bhk: int) -> list[dict[str, Any]]:
    """Baths by the count rule in standards.json (bathrooms.count_rule), sized to the standard modules."""
    m = __import__("archcad.design_check", fromlist=["standards"]).standards()["bathrooms"]["modules_mm"]
    area = {k: v[0] * v[1] / 1e6 for k, v in m.items()}
    if bhk <= 1:
        return [{"name": "Bath", "occupancy": "bathroom", "area_m2": round(area["attached"], 2)}]
    out = [{"name": "Master Bath", "occupancy": "bathroom", "area_m2": round(area["master" if bhk >= 3 else "attached"], 2), "attached_to": "Master Bedroom"}]
    if bhk == 2:
        return out + [{"name": "Common Bath", "occupancy": "bathroom", "area_m2": round(area["common"], 2)}]
    attached = range(2, bhk + 1) if bhk >= 4 else range(2, 3)
    out += [{"name": f"Bath {i}", "occupancy": "bathroom", "area_m2": round(area["attached"], 2), "attached_to": f"Bedroom {i}"} for i in attached]
    if bhk == 3:  # the common bath serves Bedroom 3 and guests
        return out + [{"name": "Common Bath", "occupancy": "bathroom", "area_m2": round(area["common"], 2)}]
    return out + [{"name": "Powder Room", "occupancy": "toilet", "area_m2": round(area["powder"], 2)}]


def rooms_for(bhk: int, extras: list[str]) -> list[dict[str, Any]]:
    if bhk == 0:  # studio: living-sleeping room, kitchenette, bath
        rooms = [{"name": "Studio", "occupancy": "living", "area_m2": 24}, {"name": "Kitchen", "occupancy": "kitchen", "area_m2": 7},
                 {"name": "Bath", "occupancy": "bathroom", "area_m2": 4.0}]
        return rooms + [{"name": EXTRAS[e][0], "occupancy": EXTRAS[e][1], "area_m2": EXTRAS[e][2]} for e in extras]
    rooms = [{"name": "Living", "occupancy": "living", "area_m2": 18 + 2 * bhk},
             # an entry foyer between the front door and the living room (nearly every reviewed Indian house has one)
             *([{"name": "Foyer", "occupancy": "foyer", "area_m2": 4.0 + bhk}] if bhk >= 2 else []),
             # dining no larger than the kitchen (Indian norms: 2BHK kitchen 8x11 ft, dining 8x10; 3BHK 10 / 9.5 m2)
             {"name": "Dining", "occupancy": "dining", "area_m2": {1: 7.5, 2: 8.0, 3: 9.5}.get(bhk, 11.0)},
             {"name": "Kitchen", "occupancy": "kitchen", "area_m2": {1: 7.5, 2: 8.5, 3: 10.0}.get(bhk, 11.0)},
             {"name": "Master Bedroom", "occupancy": "sleeping", "area_m2": 15}]
    rooms += [{"name": f"Bedroom {i}", "occupancy": "sleeping", "area_m2": 11.5} for i in range(2, bhk + 1)]
    rooms += bath_programme(bhk)
    for e in extras:
        name, occ, area = EXTRAS[e]
        if any(r["name"] == name for r in rooms):  # e.g. a 4BHK already has a powder room
            continue
        rooms.append({"name": name, "occupancy": occ, "area_m2": area})
        if e in EXTRA_ATTACHED:
            rooms.append(dict(EXTRA_ATTACHED[e]))
    return rooms


def to_brief(intent: dict[str, Any], name: str = "Described Project") -> dict[str, Any]:
    rooms = rooms_for(intent["bhk"], intent["extras"])
    brief: dict[str, Any] = {"name": name, "notes": []}
    uneven_pts = None
    if intent.get("plot_corners") or intent.get("plot_sides"):
        from archcad import plot as plot_geom
        k_ = FT if intent.get("unit") != "m" else 1000.0
        if intent.get("plot_corners"):
            uneven_pts = plot_geom.normalise([(x * k_, y * k_) for x, y in intent["plot_corners"]])
        else:
            sd_ = intent["plot_sides"]
            uneven_pts = plot_geom.from_sides(sd_["front"] * k_, sd_["rear"] * k_, sd_["left"] * k_, sd_["right"] * k_)
        # the rest of the brief reads the plot through its frontage and mean depth
        front_ = uneven_pts[1][0] - uneven_pts[0][0]
        intent = intent | {"plot_width": front_ / k_, "plot_depth": abs(plot_geom.area(uneven_pts)) / front_ / k_}
    if intent.get("unit") == "ft" and intent.get("plot_width"):
        brief["display_units"] = "ft-in"  # a plot given in feet is drawn in feet and inches
    if intent.get("accessible"):
        brief["accessible"] = True
    if intent.get("luxury"):
        brief["corridor_mm"] = LUXURY_CORRIDOR_MM
        brief["notes"].append(f"Luxury house: passages {LUXURY_CORRIDOR_MM} mm wide, as in the reviewed luxury plans.")
    if intent.get("vastu"):
        brief |= {"vastu": True, "north_deg": 0}
    if intent.get("bathtub"):  # the master's bath (the only bath of a 1BHK or studio) gets the tub
        tub_bath = next((r["name"] for r in rooms if r["name"] == "Master Bath"), next((r["name"] for r in rooms if r["occupancy"] == "bathroom"), None))
        if tub_bath:
            brief["fittings"] = {tub_bath: {"bathtub": 1}}
    if intent.get("facing"):
        brief["entrance"] = intent["facing"]
    if intent.get("plot_width") and intent.get("plot_depth"):
        k = FT if intent["unit"] == "ft" else 1000.0
        # frontage is the first number; the road side gets the front setback
        fw, fd = intent["plot_width"] * k, intent["plot_depth"] * k
        sb = setbacks(fw, fd)
        w = fw - sb["sides"] * sb["side"]
        d = fd - sb["front"] - sb["rear"]
        shape: dict[str, Any] = {}
        if uneven_pts:  # the house is the largest rectangle, square to the road, inside the setback lines
            shape = plot_geom.plan(uneven_pts, sb)
            u0_, v0_, u1_, v1_ = shape["buildable_rect_mm"]
            w, d = u1_ - u0_, v1_ - v0_
            fw, fd = shape["bounds_mm"]
        if intent.get("facing") in ("E", "W"):
            w, d = d, w
        w, d = math.floor(w / 300) * 300, math.floor(d / 300) * 300
        brief["footprint"] = {"width_mm": w, "depth_mm": d}
        pw, pd = fw, fd
        if intent.get("facing") in ("E", "W"):
            pw, pd = pd, pw
        brief["plot"] = {"width_mm": round(pw), "depth_mm": round(pd), "road": intent.get("facing") or "S", "setbacks_mm": sb} | shape
        if uneven_pts:
            brief["notes"].append(
                f"Uneven plot of {len(uneven_pts)} sides, {shape['area_m2']:.1f} m2: the setbacks follow each boundary and the house "
                "is the largest rectangle square to the road that fits inside them."
                + ("" if intent.get("plot_corners") else " The plot shape is taken from its four side lengths with a square "
                   "front-left corner: confirm the corners against the survey."))
        if intent.get("luxury"):
            brief["plot"]["security_cabin"] = True
        brief["notes"].append(f"Buildable footprint {w:.0f} x {d:.0f} mm after setbacks front {sb['front']}, rear {sb['rear']}, "
                              f"{'one side' if sb['sides'] == 1 else 'sides'} {sb['side']} mm (Bengaluru-style table scaled to the plot; "
                              "check the local bye-laws).")
        # rooms grow (never shrink below the programme) to fill about 82% of the buildable area per floor
        per_floor = (w - 400) * (d - 400) / 1e6 * 0.82
        target = sum(r["area_m2"] for r in rooms) / intent["floors"]
        if target < per_floor:
            # rooms grow at most 25 %; a bigger plot keeps proper room sizes and builds less: the footprint gets
            # shallower and the rest of the plot is garden and sit-out (oversized rooms read as badly planned)
            f = min(per_floor / target, 1.25)
            for r in rooms:
                r["area_m2"] = round(r["area_m2"] * f, 1)
            if per_floor > target * f * 1.08:
                need = target * f / 0.82 * 1e6  # gross per floor, mm2
                d_new = math.ceil((need / (w - 400) + 400) / 300) * 300
                d_new = max(d_new, math.floor(min(d, 0.75 * w) / 300) * 300)  # not narrower than about 3:4
                if d_new < d:
                    brief["notes"].append(f"Programme {target * f:.0f} m2 per floor: footprint depth {d_new:.0f} mm instead of the full "
                                          f"buildable {d:.0f} mm; the rest of the plot is open space.")
                    d = d_new
                    brief["footprint"]["depth_mm"] = d
        elif target > per_floor * 1.05:
            brief["notes"].append(f"The programme ({target:.0f} m2 per floor) is larger than the buildable area ({per_floor:.0f} m2): "
                                  "expect undersized rooms, or add a floor.")
    if intent["floors"] >= 2:
        ground = [r for r in rooms if r["occupancy"] in ("living", "dining", "kitchen", "pooja", "utility", "foyer", "store")
                  or r["name"] in ("Servant Room", "Servant Toilet", "Powder Room")]  # the entry and service rooms
        upper = [r for r in rooms if r not in ground]
        # a ground-floor bedroom with its own bath is usual for elders and guests (never the master: it stays upstairs
        # with its bath); the bath is the bedroom's attached one, else a common bath
        bed = next((r for r in upper if r["occupancy"] == "sleeping" and r["name"] != "Master Bedroom"), None)
        bath = bed and (next((r for r in upper if r.get("attached_to") == bed["name"]), None)
                        or next((r for r in upper if r["occupancy"] in ("bathroom", "toilet") and not r.get("attached_to")), None))
        if bed and len([x for x in upper if x["occupancy"] == "sleeping"]) > 1:
            for r in (bed, bath):
                if r:
                    upper.remove(r)
                    ground.append(r)
        brief["levels"] = [{"name": "Ground Floor", "rooms": ground}, {"name": "First Floor", "rooms": upper}]
        brief.pop("vastu", None)  # vastu scoring is single-storey for now
    else:
        brief["rooms"] = rooms
    return brief


def describe(text: str, use_llm: bool = True, **kw: Any) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Returns (brief, intent, source) where source is "llm" or "rules"."""
    from archcad.commercial import parse as parse_commercial
    commercial = parse_commercial(text)
    if commercial:  # offices, restaurants, hotel floors: their own programme generator
        return {"name": commercial["name"], "commercial": commercial}, commercial, "rules"
    intent, source = None, "rules"
    if use_llm:
        try:
            intent, source = parse_llm(text, **kw), "llm"
            # The rules parser is exact for what it can see (numbers, keywords): it wins there;
            # the model fills what the rules missed (phrasing such as "facing the road on the east").
            rules = parse_rules(text)
            if rules["plot_width"] is not None:
                intent |= {k: rules[k] for k in ("plot_width", "plot_depth", "unit")}
            intent |= {k: rules[k] for k in ("plot_corners", "plot_sides", "unit") if k in rules and (k != "unit" or "plot_corners" in rules or "plot_sides" in rules)}
            if re.search(r"\d+\s*-?\s*(?:bhk|bed)", text.lower()):
                intent["bhk"] = rules["bhk"]
            intent["floors"] = max(intent["floors"], rules["floors"])
            intent["vastu"] = intent["vastu"] or rules["vastu"]
            intent["accessible"] = intent.get("accessible", False) or rules["accessible"]
            intent["luxury"] = intent.get("luxury", False) or rules["luxury"]
            if rules["bhk"] == 0:
                intent["bhk"] = 0
            intent["facing"] = rules["facing"] or intent["facing"]
            intent["extras"] = sorted(set(intent["extras"]) | set(rules["extras"]))
        except Exception:  # noqa: BLE001 - Ollama missing or bad output: fall back to rules
            intent = None
    if intent is None:
        intent, source = parse_rules(text), "rules"
    return to_brief(intent, name=text.strip()[:60] or "Described Project"), intent, source
