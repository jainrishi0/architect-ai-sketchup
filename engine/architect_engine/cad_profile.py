"""One-click house: the drawing profile worked out from the imported DWG / DXF itself (no hand-written profile).

What it reads, in order:
- storeys: each block holding wall-hatch faces is one storey plan; plans side by side on the sheet are ordered left to
  right (Ground, First, Second ...). The upper plans are aligned onto the ground plan by the shift that makes the most
  wall-corner x positions coincide (plans drawn on the same grid).
- stairs: lines on a layer named like "stair" inside the ground plan: their box is the stair, the most common gap
  between parallel tread lines is the going (U / dog-leg stair assumed, flights along y).
- room types: room-name texts ("KITCHEN", "BED ROOM", "TOILET" ...) when the drawing has them.
- furniture blocks: by name first (bed, sofa, desk, lamp, plant, WC, basin ...), then by footprint and neighbours for
  anonymous or cryptic blocks (a 400 x 470 block beside a bed is a bedside table; 450 x 680 is a WC ...).
Every decision is reported with its basis; blocks it cannot classify are listed, never guessed.
"""

import collections
import math
import re

DEFAULTS = {"wall_height": 2800, "slab_mm": 200, "sill": 900, "head": 2100, "door_head": 2100, "passage_head": 2400}
STOREY_NAMES = ("Ground", "First", "Second", "Third", "Fourth")
ROOM_WORDS = (("kitchen", "kitchen"), ("dining", "dining"), ("living", "living"), ("drawing", "living"), ("lounge", "living"),
              ("bed", "bedroom"), ("toilet", "bathroom"), ("bath", "bathroom"), ("wash", "bathroom"), ("wc", "bathroom"),
              ("study", "study"), ("office", "study"), ("landing", "landing"), ("lobby", "hall"), ("foyer", "hall"),
              ("hall", "hall"), ("passage", "hall"), ("garage", "garage"), ("parking", "garage"))
SKIP_WORDS = ("door", "handle", "people", "piple", "person", "human", "tree", "north", "grid", "axis", "joint", "hatch", "rast")


def _bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _storeys(dump):
    """Wall-hatch blocks as storey plans: [(component name, face count, bbox, vertex xs)] sorted left to right."""
    groups = collections.defaultdict(list)
    for f in dump.get("wall_faces", []):
        segs = f["path"].split("/")
        name = segs[1].rsplit("#", 1)[0] if len(segs) > 1 else segs[0].rsplit("#", 1)[0]
        groups[name] += [p for loop in f["loops"] for p in loop]
    if not groups:
        return [], []
    biggest = max(len(v) for v in groups.values())
    plans, small = [], []
    for name, pts in groups.items():
        (plans if len(pts) >= 0.2 * biggest else small).append((name, len(pts), _bbox(pts), pts))
    return sorted(plans, key=lambda p: p[2][0]), small


def _align(base_pts, pts):
    """dx that makes the most wall-corner x positions of a plan coincide with the base plan (5 mm bins)."""
    bx = collections.Counter(round(p[0] / 5) for p in base_pts)
    votes = collections.Counter()
    for x in {round(p[0] / 5) for p in pts}:
        for b in bx:
            votes[b - x] += 1
    dx5, n = votes.most_common(1)[0]
    return dx5 * 5, n


def _stairs(dump, x_range):
    lines = [e for e in dump["edges"] if "stair" in e[0].lower() and x_range[0] <= min(e[2][0], e[3][0]) and max(e[2][0], e[3][0]) < x_range[1]]
    if len(lines) < 6:
        return None, "no stair lines in the ground plan"
    x0, y0, x1, y1 = _bbox([p[:2] for e in lines for p in (e[2], e[3])])
    treads = sorted({round(e[2][1]) for e in lines if abs(e[2][1] - e[3][1]) < 1 and abs(e[2][0] - e[3][0]) > (x1 - x0) * 0.3})
    gaps = collections.Counter(round(b - a) for a, b in zip(treads, treads[1:]) if 200 <= b - a <= 350)
    if not gaps:
        return None, "stair lines found but no parallel treads along x (only y-direction flights are supported)"
    going = gaps.most_common(1)[0][0]
    rect = [round(x0), round(y0), round(x1), round(y1)]
    return {"rect": rect, "landing_y": round(y1 - (x1 - x0) / 2), "going": going}, f"{len(treads)} tread lines, going {going} mm"


def _classify(inserts):
    """Furniture kind per block name: by name, then by footprint and neighbours. Returns (blocks map, report rows)."""
    items = []
    for i in inserts:
        lo, hi = i["world_mm"]
        w, d = hi[0] - lo[0], hi[1] - lo[1]
        items.append({"block": i["block"], "w": max(w, d), "d": min(w, d), "c": ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2),
                      "box": (lo[0], lo[1], hi[0], hi[1]), "kind": None, "basis": None})

    def named(n):
        n = n.lower()
        if any(w in n for w in SKIP_WORDS):
            return "skip"
        rules = ((("s-bed", "single bed", "s bed"), "bed_single"), (("bed",), "bed"), (("love",), "loveseat"), (("sofa", "couch"), "sofa"),
                 (("armch", "armchaer", "arm chair"), "armchair"), (("dining table", "dinning"), "dining_table"), (("coffee", "centre table", "center table"), "coffee_table"),
                 (("side table", "end table"), "side_table"), (("desk lamp", "table lamp", "lamp (pl)"), "table_lamp"), (("standard lamp", "floor lamp"), "floor_lamp"),
                 (("lamp",), "table_lamp"), (("plant", "pot"), "plant"), (("desk",), "desk"), (("wc", "toilet", "commode", "ewc"), "wc"),
                 (("basin", "sink", "lavatory"), "basin"), (("wardrobe", "almirah", "cupboard", "closet"), "wardrobe"), (("tv",), "tv_unit"), (("shelf", "book"), "shelves"),
                 (("car", "mers"), "car"))
        for words, kind in rules:
            if any(w in n for w in words):
                return kind
        return None
    for it in items:
        k = named(it["block"])
        if k == "desk" and "chair" in it["block"].lower():
            k = "chair"
        if k is None and "chair" in it["block"].lower():
            k = "chair"
        if k is None and "table" in it["block"].lower():
            k = "table"
        if k:
            it["kind"], it["basis"] = k, "name"

    def near(it, kinds, gap):
        x0, y0, x1, y1 = it["box"]
        for o in items:
            if o is it or o["kind"] not in kinds:
                continue
            a0, b0, a1, b1 = o["box"]
            if max(a0 - x1, x0 - a1, b0 - y1, y0 - b1) <= gap:
                return o
        return None
    for it in items:  # anonymous or cryptic blocks: footprint + neighbours
        if it["kind"]:
            continue
        w, d = it["w"], it["d"]
        if d < 150 or w < 250:
            it["kind"], it["basis"] = "skip", "too thin or too small for furniture"
        elif w * d >= 4e6 and not (3800 <= w <= 5600 and 1600 <= d <= 2300):
            it["kind"], it["basis"] = "skip", "room-sized: a rug or floor pattern drawn in the plan (styling adds rugs)"
        elif 3800 <= w <= 5600 and 1600 <= d <= 2300:
            it["kind"], it["basis"] = "car", "car-sized footprint (3.8-5.6 x 1.6-2.3 m)"
        elif 600 <= w <= 750 and 400 <= d <= 500:
            it["kind"], it["basis"] = "wc", "WC-sized footprint"
    for it in items:
        if it["kind"]:
            continue
        w, d = it["w"], it["d"]
        if 500 <= d <= 1000 and abs(w - d) < 60 and near(it, ("wc", "basin"), 800):
            it["kind"], it["basis"] = "skip", "square tray beside the WC / basin: a shower tray (not modelled yet)"
        elif 300 <= d <= 650 and w <= 700 and near(it, ("bed", "bed_single"), 250):
            it["kind"], it["basis"] = "bedside", "small block beside a bed"
        elif 350 <= d <= 600 and 450 <= w <= 1200 and w >= 1.25 * d and near(it, ("wc",), 1500):  # square = shower tray, not a basin
            it["kind"], it["basis"] = "basin", "basin-sized block near a WC"
        elif 250 <= d < 450 and w >= 1200:
            it["kind"], it["basis"] = "shelves", "long shallow block (shelving)"
        elif 350 <= d <= 600 and 1200 <= w <= 3000 and near(it, ("sofa", "loveseat", "armchair"), 1500):
            it["kind"], it["basis"] = "tv_unit", "long low unit beside the seating (TV unit)"
        elif 450 <= d <= 700 and 900 <= w <= 3600:
            it["kind"], it["basis"] = "wardrobe", "long block 450-700 mm deep (wardrobe)"
        elif w >= 1400 and d >= 750 and near(it, ("chair",), 800):
            it["kind"], it["basis"] = "dining_table", "large table with chairs round it"
        elif d <= 850 and w <= 850 and near(it, ("sofa", "loveseat", "armchair", "chair"), 400):
            it["kind"], it["basis"] = "side_table", "small table beside seating"
        elif 500 <= d <= 1000 and w <= 1300 and near(it, ("sofa", "loveseat", "armchair"), 1200):
            it["kind"], it["basis"] = "coffee_table", "table in front of seating"
    for it in items:  # generic names resolved by context
        if it["kind"] == "table":
            if it["w"] >= 1400 and near(it, ("chair",), 800):
                it["kind"], it["basis"] = "dining_table", "named table, chairs round it"
            elif near(it, ("sofa", "loveseat", "armchair"), 1200):
                it["kind"], it["basis"] = "coffee_table", "named table in front of seating"
            else:
                it["kind"] = None
        if it["kind"] == "chair":
            if near(it, ("dining_table",), 600):
                it["kind"], it["basis"] = "dining_chair", "chair at a dining table"
            elif near(it, ("desk",), 600):
                it["kind"], it["basis"] = "office_chair", "chair at a desk"
            elif it["d"] >= 700:
                it["kind"], it["basis"] = "armchair", "large single seat"
            else:
                it["kind"], it["basis"] = "dining_chair", "small chair"
    blocks, rows = {}, []
    by = collections.defaultdict(list)
    for it in items:
        by[it["block"]].append(it)
    for name, its in sorted(by.items()):
        kinds = collections.Counter(i["kind"] for i in its)
        kind, n = kinds.most_common(1)[0]
        if kind and kind != "skip":
            blocks[name] = kind
        rows.append({"block": name, "count": len(its), "kind": kind or "unknown", "basis": its[0]["basis"] if kind else "not recognised",
                     "size_mm": [round(its[0]["w"]), round(its[0]["d"])]})
    return blocks, rows


WALL_STANDARD = {"exterior_mm": 230, "interior_mm": 150, "keep_above_mm": 200}


def auto_profile(dump):
    """(profile, report) for cad_house.build from an intake dump alone."""
    report = {"storeys": [], "small_wall_hatches": [], "stairs": None, "room_types": [], "blocks": [], "warnings": []}
    plans, small = _storeys(dump)
    report["small_wall_hatches"] = [{"block": n, "faces_points": c} for n, c, _, _ in small]
    if not plans:
        raise ValueError("no wall hatch found: walls must be filled (HATCH) on a layer named HATCH or wall")
    paths = collections.Counter(i["path"].split("/")[0].rsplit("#", 1)[0] for i in dump["inserts"] if i["path"])
    root = paths.most_common(1)[0][0] if paths else ""
    H, SL = DEFAULTS["wall_height"], DEFAULTS["slab_mm"]
    storeys = []
    for k, (name, n, box, pts) in enumerate(plans[: len(STOREY_NAMES)]):
        lo = -1e9 if k == 0 else (plans[k - 1][2][2] + box[0]) / 2
        hi = 1e9 if k == len(plans) - 1 else (box[2] + plans[k + 1][2][0]) / 2
        dx, votes = (0, 0) if k == 0 else _align(plans[0][3], pts)
        storeys.append({"name": STOREY_NAMES[k], "hatch": name, "x_range": [round(lo), round(hi)], "dx": dx, "z": k * (H + SL)})
        report["storeys"].append({"name": STOREY_NAMES[k], "hatch": name, "dx": dx, "basis": "ground plan" if k == 0 else f"{votes} wall lines coincide"})
    stairs, note = _stairs(dump, storeys[0]["x_range"]) if len(storeys) > 1 else (None, "single storey")
    report["stairs"] = {"found": bool(stairs), "note": note, **(stairs or {})}
    room_types = collections.defaultdict(list)
    for t in dump.get("texts", []):
        txt = t["text"].lower()
        kind = next((v for w, v in ROOM_WORDS if re.search(rf"\b{w}", txt)), None)
        st = next((s for s in storeys if s["x_range"][0] <= t["at"][0] < s["x_range"][1]), None)
        if kind and st:
            room_types[kind].append([st["name"], round(t["at"][0] + st["dx"]), round(t["at"][1])])
            report["room_types"].append({"text": t["text"], "type": kind, "storey": st["name"]})
    if not dump.get("texts"):
        report["warnings"].append("the drawing has no room-name texts: rooms are typed from their furniture; set the others in AI Design")
    top = [i for i in dump["inserts"] if i["path"].count("/") == 0 and i["path"].rsplit("#", 1)[0] == root
           and i["tag"] not in ("wall", "HATCH") and i["block"] != root]
    blocks, rows = _classify(top)
    report["blocks"] = rows
    prof = {"root_block": root, **DEFAULTS, "storeys": storeys, "room_types": dict(room_types), "blocks": blocks,
            "note": "worked out from the drawing by cad_profile.auto_profile"}
    if stairs:
        prof["stairs"] = stairs
    # the owner's wall standard (2026-11-09): exterior 9" (230 mm), interior 6" (150 mm) cores; plaster is built on top
    prof["wall_standard"] = WALL_STANDARD
    report["wall_standard"] = WALL_STANDARD
    return prof, report
