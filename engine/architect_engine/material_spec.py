"""Material specification for a plan: each room's floor (and wet-wall and counter finishes), taken from the one finishes
library, then checked against the owner's own rules. Used by the design competition so the materials critic scores a
real specification instead of being left out.

    propose(plan, palette) -> {room_id: {"floor": id, "wall"?: id, "counter"?: id}}
    check(spec, plan)      -> [(rule, ok, detail)]
    score(spec, plan)      -> (0-10 or None, reason)

Rules and their sources (owner's knowledge base, engine/architect_engine/knowledge/docs):
  wet rooms get tile floors        CONSTRUCTION_BRIEF.md 232 ("anti-skid tile")
  wet floors matte (roughness)     MASTER_BIBLE_2026.md 665 ("always specify matte anti-skid")
  kitchen platform granite/quartz  reference specification list ("granite or quartz kitchen platform")
The library holds no slip rating, so roughness >= WET_ROUGH_MIN is a matte proxy only: the tile's anti-skid (R) rating
still has to be confirmed with the supplier, and every result says so.
"""

from .furniture.finishes import FINISHES

WET = {"bathroom", "utility"}
KITCHEN = {"kitchen"}
WET_ROUGH_MIN = 0.6  # matte proxy: the library's glossy porcelains sit at 0.35-0.4
COUNTER_OK = {"granite_black", "quartz_white"}
VERIFY = "confirm the tile's anti-skid (R) rating with the supplier: the library holds no slip data"

# one palette per studio, so the proposals differ in material as well as in plan
PALETTES = {
    "warm timber": {"dry": "oak_floor", "wet": "ceramic_tile", "wet_wall": "ceramic_tile", "kitchen": "tile_grey", "counter": "granite_black"},
    "stone": {"dry": "marble_beige", "wet": "tile_grey", "wet_wall": "ceramic_tile", "kitchen": "terrazzo", "counter": "granite_black"},
    "light porcelain": {"dry": "porcelain_beige", "wet": "ceramic_tile", "wet_wall": "porcelain_white", "kitchen": "tile_grey", "counter": "granite_black"},
}


def _kind(plan, rid):
    return plan.rooms[rid][1]


def propose(plan, palette):
    p = PALETTES[palette]
    out = {}
    for rid in plan.rooms:
        k = _kind(plan, rid)
        if k in WET:
            out[rid] = {"floor": p["wet"], "wall": p["wet_wall"]}
        elif k in KITCHEN:
            out[rid] = {"floor": p["kitchen"], "counter": p["counter"]}
        else:
            out[rid] = {"floor": p["dry"]}
    return out


def check(spec, plan):
    rows = []
    for rid, f in sorted(spec.items()):
        k = _kind(plan, rid)
        for part, fid in f.items():
            m = FINISHES.get(fid)
            if m is None:
                rows.append((f"{rid} {part}: finish in the library", False, f"unknown finish '{fid}'"))
                continue
            tex = m.get("texture") or {}
            rows.append((f"{rid} {part}: renderable texture", bool(tex.get("available")), f"{fid}: " + ("textured" if tex.get("available") else "colour only, no texture maps")))
        floor = FINISHES.get(f.get("floor"))
        if k in WET and floor:
            rows.append((f"{rid} floor: tile in a wet room", floor["category"] == "Tile", f"{f['floor']} is {floor['category']}"))
            rows.append((f"{rid} floor: matte (roughness >= {WET_ROUGH_MIN})", floor["roughness"] >= WET_ROUGH_MIN,
                         f"{f['floor']} roughness {floor['roughness']}; {VERIFY}"))
        if k in KITCHEN:
            c = f.get("counter")
            rows.append((f"{rid} counter: granite or quartz", c in COUNTER_OK, f"counter {c}"))
            if floor:
                rows.append((f"{rid} floor: tile or stone in the kitchen", floor["category"] in ("Tile", "Stone"), f"{f['floor']} is {floor['category']}"))
    return rows


def score(spec, plan):
    if not spec:
        return None, "the proposal carries no material specification"
    rows = check(spec, plan)
    bad = [n for n, ok, _ in rows if not ok]
    s = round(10 * (len(rows) - len(bad)) / len(rows), 1)
    return s, (f"all {len(rows)} material checks pass" if not bad else f"fails {len(bad)}/{len(rows)}: {'; '.join(bad)}") + f" ({VERIFY})"


# ---- lighting schedule (lumen method, the same constants the CAD house uses) -----------------------------------------------

def lighting(plan, level=None):
    """Downlights per room for its target lux: N = E x A / (lumens x UF x MF), with the CAD house's fitting and factors.
    level "dim" / "bright" scales the target as the CAD house does. Returns {room_id: {lux, area_m2, downlights, achieved_lux}}."""
    import math
    from .cad_house import DL_LUMENS, LUX, MF, UF
    f = {"dim": 0.6, "bright": 1.4}.get(level, 1.0)
    out = {}
    for rid, r in plan.rooms.items():
        a = plan.area(rid)  # net interior m2 (rooms hold corner coordinates, not sizes)
        lux = LUX.get(r[1], LUX["room"]) * f
        n = max(1, math.ceil(lux * a / (DL_LUMENS * UF * MF)))
        out[rid] = {"lux": round(lux), "area_m2": round(a, 2), "downlights": n, "achieved_lux": round(n * DL_LUMENS * UF * MF / a) if a else None}
    return out


# ---- one instruction: "warmer, stone look, brighter" -> palette and light level -------------------------------------------

WORDS = {"warm timber": ("warm", "wood", "timber", "oak", "cosy", "cozy"), "stone": ("stone", "marble", "luxur", "classic"),
         "light porcelain": ("light", "white", "airy", "minimal", "porcelain", "clean")}
LEVEL_WORDS = {"bright": ("bright", "brighter", "more light"), "dim": ("dim", "darker", "moody", "softer light")}


def from_words(text, default="warm timber"):
    """The palette and light level a plain sentence asks for; (palette, level, matched words). Light-level words are
    read first so "brighter" never picks the light porcelain palette."""
    t = (text or "").lower()
    level = next((k for k, ws in LEVEL_WORDS.items() if any(w in t for w in ws)), None)
    for k, ws in LEVEL_WORDS.items():
        for w in ws:
            t = t.replace(w, " ")
    hits = {k: [w for w in ws if w in t] for k, ws in WORDS.items()}
    best = max(hits, key=lambda k: len(hits[k]))
    return (best if hits[best] else default), level, hits[best]


def quantities(spec, plan):
    """Floor area per finish in m2 (net room areas; no wastage, skirting or wall tile added: a take-off starting point)."""
    out = {}
    for rid, f in spec.items():
        out[f["floor"]] = round(out.get(f["floor"], 0) + plan.area(rid), 2)
    return dict(sorted(out.items()))
