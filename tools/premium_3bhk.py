"""Premium 3BHK apartment, v2 (design exercise, 2026-11-10): plan, verification, and the engine's build input.

    engine\\.venv\\Scripts\\python tools/premium_3bhk.py            # writes tmp/premium_3bhk/plan.* and prints the checks

v2 answers the independent review of v1 (docs/projects/premium_3bhk/DESIGN.md, "Review and revisions"): no suite
lobbies (a walk-through dressing room is each suite's threshold), a room-in-room theatre with a sound lock, a closed
kitchen with an island whose breakfast bar faces the family lounge, dining on the corner with windows on two sides,
a service band (utility, staff room and WC, service entrance), larger en-suites, a column grid, and bed heads only on
buffer or outer walls.

The plan is defined once, as rooms on wall centrelines (mm, x east, y north), doors, windows, open passages, columns
and furniture. From it this script derives the walls (230 outer, 150 partitions, 300 room-in-room theatre walls),
writes the engine's build input (dump + profile via coohom_plan.to_build) and verifies the plan (each check prints
PASS / FAIL with its numbers).
"""

import json
import math
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
OUT = ROOT / "tmp" / "premium_3bhk"
EXT, INT, ACOUSTIC = 230, 150, 300
W, D, CEIL = 24000, 16000, 3000

# ---- rooms: id -> (name, engine type, zone, x0, y0, x1, y1) on wall centrelines --------------------------------------
ROOMS = {
    # public: foyer -> gallery -> living / family lounge; dining on the south-east corner
    "FOY": ("Foyer", "hall", "public", 12000, 8500, 16000, 16000),
    "GAL": ("Gallery", "hall", "public", 10500, 7000, 16000, 8500),
    "LIV": ("Living room", "living", "public", 12000, 0, 20000, 7000),
    "BAR": ("Family lounge and bar", "living", "public", 16000, 7000, 20000, 12000),
    "DIN": ("Dining", "dining", "public", 20000, 0, 24000, 5500),
    "PWD": ("Powder room", "bathroom", "public", 16000, 12000, 18000, 14500),
    "CLK": ("Cloak and store", "pantry", "public", 16000, 14500, 18000, 16000),
    # service: kitchen, pantry, utility, staff room and WC, own entrance
    "KIT": ("Kitchen", "kitchen", "service", 20000, 5500, 24000, 12000),
    "PAN": ("Pantry", "pantry", "service", 18000, 12000, 20000, 16000),
    "UTL": ("Utility", "utility", "service", 20000, 12000, 21800, 16000),
    "STF": ("Staff room", "room", "service", 21800, 12000, 24000, 14300),
    "STT": ("Staff WC", "bathroom", "service", 21800, 14300, 24000, 16000),
    # semi-private: the theatre, reached from the gallery through a sound lock
    "THR": ("Home theatre", "theatre", "semi-private", 7500, 0, 12000, 7000),
    "SLK": ("Theatre sound lock", "hall", "semi-private", 10000, 5300, 12000, 7000),
    # private: corridor behind the privacy door; each suite = dressing (threshold) -> bedroom, dressing -> bath
    "COR": ("Bedroom corridor", "landing", "private", 3000, 7000, 10500, 8500),
    "MBR": ("Master bedroom", "bedroom", "private", 0, 0, 7500, 4600),
    "MDR": ("Master dressing", "wardrobe", "private", 3000, 4600, 7500, 7000),
    "MBA": ("Master bath", "bathroom", "private", 0, 4600, 3000, 8500),
    "B2R": ("Bedroom 2", "bedroom", "private", 0, 11500, 6000, 16000),
    "B2D": ("Bedroom 2 dressing", "wardrobe", "private", 2700, 8500, 6000, 11500),
    "B2B": ("Bedroom 2 bath", "bathroom", "private", 0, 8500, 2700, 11500),
    "B3R": ("Bedroom 3", "bedroom", "private", 6000, 11500, 12000, 16000),
    "B3D": ("Bedroom 3 dressing", "wardrobe", "private", 6000, 8500, 9300, 11500),
    "B3B": ("Bedroom 3 bath", "bathroom", "private", 9300, 8500, 12000, 11500),
}
ACOUSTIC_ROOMS = {"THR"}  # their partitions are built 300 mm (room in room: two leaves, insulated cavity)
# doors: (id, from room or "OUT", into room, x, y, width): on the wall the two rooms share; the leaf swings into room b
# (the staff room and WC doors swing out into the utility: the rooms are too small to keep a swing clear of the bed and WC)
DOORS = [
    ("D-ENT", "OUT", "FOY", 14000, 16000, 1500), ("D-PRV", "GAL", "COR", 10500, 7750, 1000),
    ("D-SLK", "GAL", "SLK", 11250, 7000, 900), ("D-THR", "SLK", "THR", 10000, 6100, 900),
    ("D-MDR", "COR", "MDR", 6750, 7000, 1000), ("D-MBR", "MDR", "MBR", 6750, 4600, 900), ("D-MBA", "MDR", "MBA", 3000, 5800, 800),
    ("D-B2D", "COR", "B2D", 4350, 8500, 1000), ("D-B2R", "B2D", "B2R", 4350, 11500, 900), ("D-B2B", "B2D", "B2B", 2700, 10900, 800),
    ("D-B3D", "COR", "B3D", 7650, 8500, 1000), ("D-B3R", "B3D", "B3R", 7650, 11500, 900), ("D-B3B", "B3D", "B3B", 9300, 10900, 800),
    ("D-PWD", "FOY", "PWD", 16000, 12700, 800), ("D-CLK", "FOY", "CLK", 16000, 15250, 800),
    ("D-PAN", "BAR", "PAN", 19000, 12000, 800), ("D-PNU", "UTL", "PAN", 20000, 13500, 800),
    ("D-KDN", "DIN", "KIT", 22000, 5500, 1800), ("D-UTL", "KIT", "UTL", 21000, 12000, 900), ("D-SRV", "OUT", "UTL", 21000, 16000, 900),
    ("D-STF", "STF", "UTL", 21800, 13300, 800), ("D-STT", "STT", "UTL", 21800, 15150, 800),
]
# open passages (no wall, no leaf): (room a, room b, x0, y0, x1, y1) along the shared wall
PASSAGES = [("GAL", "LIV", 12600, 7000, 15400, 7000), ("GAL", "FOY", 12600, 8500, 15400, 8500), ("GAL", "BAR", 16000, 7100, 16000, 8400),
            ("BAR", "LIV", 16400, 7000, 19600, 7000), ("LIV", "DIN", 20000, 1200, 20000, 4400), ("KIT", "BAR", 20000, 8000, 20000, 10500)]
# windows: (room, x, y, width, sill, head)
WINDOWS = [("LIV", 14000, 0, 2400, 300, 2700), ("LIV", 17800, 0, 2400, 300, 2700), ("DIN", 22000, 0, 2400, 300, 2700),
           ("DIN", 24000, 2750, 1800, 750, 2550), ("KIT", 24000, 9000, 1800, 1050, 2400), ("MBR", 3750, 0, 2400, 450, 2550),
           ("MBR", 0, 2300, 1500, 900, 2550), ("MBA", 0, 6500, 900, 1500, 2400), ("B2R", 3500, 16000, 1800, 900, 2550),
           ("B2B", 0, 10000, 900, 1500, 2400), ("B3R", 9000, 16000, 1800, 900, 2550), ("STF", 24000, 13200, 900, 900, 2400),
           ("STT", 24000, 15500, 600, 1500, 2400)]
# RCC columns, 450 x 450, at the frame's junctions (spans <= 8 m); they stand in the walls
COLUMNS = [(x, y) for y, xs in ((0, (0, 7500, 12000, 16000, 20000, 24000)), (7000, (0, 7500, 12000, 16000, 20000, 24000)),
                                (11500, (0, 6000, 12000)), (12000, (20000, 24000)), (16000, (0, 6000, 12000, 16000, 20000, 24000)))
           for x in xs]
# vertical service shafts for wet rooms that do not pair with another: (room, x0, y0, x1, y1)
SHAFTS = [("B3B", 11400, 8650, 11850, 9250), ("PWD", 17400, 12150, 17850, 12650)]
# furniture: (block, x0, y0, x1, y1, rot) in plan mm; block names map to engine kinds in BLOCKS
FURNITURE = [
    # living: TV on the theatre's acoustic wall, the sofa facing it, two armchairs facing each other across the
    # coffee table - nothing tall on the entrance axis (x = 14000), which runs foyer -> gallery -> living -> window
    ("tv unit", 12225, 2200, 12675, 4800, 90), ("sofa 3s", 16300, 1900, 17250, 4900, 90), ("coffee table", 14600, 2900, 15300, 4100, 90),
    ("armchair", 14550, 600, 15400, 1450, 0), ("armchair", 14550, 5350, 15400, 6200, 180),
    ("side table", 16450, 1300, 16950, 1800, 0), ("side table", 16450, 5000, 16950, 5500, 0), ("floor lamp", 12300, 6400, 12450, 6550, 0),
    ("armchair", 18200, 500, 19050, 1350, 0), ("side table", 19150, 650, 19650, 1150, 0), ("plant", 19300, 5900, 19800, 6400, 0),
    # family lounge and bar: loveseat and chairs, the bar unit on the north wall
    ("loveseat", 16300, 9200, 17200, 10900, 90), ("armchair", 18300, 8800, 19150, 9650, 180), ("coffee table", 17500, 9500, 18100, 10500, 90),
    ("tv unit", 16500, 11400, 18400, 11850, 180),
    # dining: an 8-seat table on the room's long axis
    ("dining table", 21450, 1550, 22450, 3950, 90),
    ("dining chair", 20950, 1750, 21400, 2250, 90), ("dining chair", 20950, 2550, 21400, 3050, 90), ("dining chair", 20950, 3350, 21400, 3850, 90),
    ("dining chair", 22500, 1750, 22950, 2250, 270), ("dining chair", 22500, 2550, 22950, 3050, 270), ("dining chair", 22500, 3350, 22950, 3850, 270),
    ("dining chair", 21725, 1000, 22175, 1500, 0), ("dining chair", 21725, 4000, 22175, 4500, 180),
    # kitchen: the run on the east wall (sink under the window), the island parallel to it, its breakfast bar facing
    # the family lounge through the 2.5 m opening (stools on the west side, rot 90)
    ("island", 20935, 7600, 22210, 10000, 90),
    # foyer: shoe and coat cabinet on the bedroom-side wall, a pooja console, a plant
    ("wardrobe", 12100, 11800, 12550, 14800, 90), ("console", 15400, 9300, 15850, 10700, 270), ("plant", 12200, 9200, 12700, 9700, 0),
    # theatre: a 2.7 m screen wall, two rows centred on it (the back row on a 300 mm riser, in the specification)
    ("tv unit", 7850, 150, 10550, 600, 0), ("sofa 3s", 8000, 3000, 10400, 3950, 180), ("sofa 3s", 8000, 4500, 9800, 5450, 180),
    # master suite: bed head on the dressing wall (buffer), a sitting pair at the south window, a full-height
    # wardrobe on the theatre wall as a further sound buffer
    ("bed king", 3500, 2300, 5500, 4500, 180), ("bedside", 2900, 3950, 3450, 4450, 0), ("bedside", 5550, 3950, 6050, 4450, 0),
    ("armchair", 600, 500, 1450, 1350, 0), ("armchair", 2200, 500, 3050, 1350, 0), ("side table", 1550, 650, 2050, 1150, 0),
    ("wardrobe", 6800, 600, 7400, 3100, 90),
    ("wardrobe", 3200, 6300, 6100, 6900, 180), ("wardrobe", 3200, 4700, 5200, 5300, 0),
    ("wc", 2150, 7700, 2800, 8350, 180), ("basin", 100, 5100, 650, 6300, 90),
    # bedroom 2: bed head on the outer (west) wall, desk under the north window
    ("bed queen", 75, 12900, 2175, 14600, 90), ("bedside", 100, 12350, 600, 12850, 0), ("bedside", 100, 14650, 600, 15150, 0),
    ("desk", 4500, 15200, 5900, 15900, 180), ("office chair", 4950, 14600, 5450, 15100, 0),
    ("wardrobe", 2800, 8600, 3400, 10400, 90), ("wardrobe", 5300, 8600, 5900, 11400, 270),
    ("wc", 900, 8600, 1550, 9250, 0), ("basin", 100, 9500, 650, 10700, 90),
    # bedroom 3: bed head on the foyer wall (a quiet wall, lined), desk under the north window
    ("bed queen", 9825, 13000, 11925, 14700, 270), ("bedside", 11400, 12450, 11900, 12950, 0), ("bedside", 11400, 14750, 11900, 15250, 0),
    ("desk", 7300, 15200, 8700, 15900, 180), ("office chair", 7750, 14600, 8250, 15100, 0),
    ("wardrobe", 8600, 8600, 9200, 10400, 270), ("wardrobe", 6100, 8600, 6700, 11400, 90),
    ("wc", 10200, 8600, 10850, 9250, 0), ("basin", 11350, 9600, 11900, 10800, 270),
    # powder room and staff WC
    ("wc", 17150, 13700, 17800, 14350, 180), ("basin", 16300, 13950, 16950, 14400, 180),
    ("wc", 23200, 14450, 23850, 15050, 270), ("basin", 22800, 15450, 23350, 15900, 180),
    # staff room
    ("bed single", 22850, 12100, 23880, 14200, 0),
]
BLOCKS = {"island": "kitchen_island", "sofa 3s": "sofa", "loveseat": "loveseat", "armchair": "armchair", "coffee table": "coffee_table",
          "tv unit": "tv_unit", "side table": "side_table", "floor lamp": "floor_lamp", "plant": "plant", "dining table": "dining_table",
          "dining chair": "dining_chair", "console": "side_table", "bed king": "bed", "bed queen": "bed", "bed single": "bed_single",
          "bedside": "bedside", "desk": "desk", "office chair": "office_chair", "wardrobe": "wardrobe", "wc": "wc", "basin": "basin"}
TALL = {"armchair", "sofa 3s", "loveseat", "plant", "wardrobe", "tv unit", "bed king", "bed queen", "floor lamp", "console", "island"}


def rect(r):
    return ROOMS[r][3:7]


def thick(r, edge_outer):
    return EXT if edge_outer else ACOUSTIC if r in ACOUSTIC_ROOMS else INT


def inner_box(r):
    """Clear interior of a room: the centreline rectangle less half of each bounding wall (the thicker leaf wins)."""
    x0, y0, x1, y1 = rect(r)

    def half(edge_outer, line, horiz):
        t = EXT if edge_outer else INT
        for o in ACOUSTIC_ROOMS:  # an acoustic room's wall is thick on both of its faces
            ox0, oy0, ox1, oy1 = rect(o)
            if (horiz and line in (oy0, oy1) and ox0 < x1 and x0 < ox1) or (not horiz and line in (ox0, ox1) and oy0 < y1 and y0 < oy1):
                t = max(t, ACOUSTIC)
        return t / 2
    return (x0 + half(x0 == 0, x0, False), y0 + half(y0 == 0, y0, True), x1 - half(x1 == W, x1, False), y1 - half(y1 == D, y1, True))


def interior(r):
    bx0, by0, bx1, by1 = inner_box(r)
    return bx1 - bx0, by1 - by0


# ---- walls ---------------------------------------------------------------------------------------------------------
def walls():
    """Every room edge as a wall on its centreline, merged per line, minus the open passages; the acoustic rooms' edges
    again at 300 mm (the build unions overlapping walls). Returns segments (x0, y0, x1, y1, thickness)."""
    lines = {}
    for r in ROOMS:
        x0, y0, x1, y1 = rect(r)
        for key, a, b in ((("h", y0), x0, x1), (("h", y1), x0, x1), (("v", x0), y0, y1), (("v", x1), y0, y1)):
            lines.setdefault(key, []).append((a, b))

    def cut(o, c, a, b):
        pieces = [(a, b)]
        for p in PASSAGES:
            if not ((o == "h" and p[3] == p[5] == c) or (o == "v" and p[2] == p[4] == c)):
                continue
            ca, cb = (p[2], p[4]) if o == "h" else (p[3], p[5])
            nxt = []
            for pa, pb in pieces:
                if cb <= pa or ca >= pb:
                    nxt.append((pa, pb))
                    continue
                if ca > pa:
                    nxt.append((pa, ca))
                if cb < pb:
                    nxt.append((cb, pb))
            pieces = nxt
        return [(pa, pb) for pa, pb in pieces if pb - pa >= 1]

    segs = []
    for (o, c), spans in lines.items():
        spans.sort()
        merged = [list(spans[0])]
        for a, b in spans[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        outer = (o == "h" and c in (0, D)) or (o == "v" and c in (0, W))
        for a, b in merged:
            for pa, pb in cut(o, c, a, b):
                t = EXT if outer else INT
                segs.append((pa, c, pb, c, t) if o == "h" else (c, pa, c, pb, t))
    for r in ACOUSTIC_ROOMS:
        x0, y0, x1, y1 = rect(r)
        for o, c, a, b in (("h", y0, x0, x1), ("h", y1, x0, x1), ("v", x0, y0, y1), ("v", x1, y0, y1)):
            if (o == "h" and c in (0, D)) or (o == "v" and c in (0, W)):
                continue
            for pa, pb in cut(o, c, a, b):
                segs.append((pa, c, pb, c, ACOUSTIC) if o == "h" else (c, pa, c, pb, ACOUSTIC))
    return segs


def door_horiz(x, y):
    return any(y in (rect(r)[1], rect(r)[3]) and rect(r)[0] < x < rect(r)[2] for r in ROOMS)


# ---- the Coohom-schema plan (metres) and the engine build input --------------------------------------------------------
def coohom_plan():
    m = lambda v: round(v / 1000, 4)  # noqa: E731
    pt = lambda x, y: {"x": m(x), "y": m(y)}  # noqa: E731
    plan = {"name": "Premium 3BHK", "height": CEIL / 1000, "walls": [], "holes": [], "rooms": [], "pillars": [], "flues": [], "beams": []}
    for x0, y0, x1, y1, t in walls():
        plan["walls"].append({"start": pt(x0, y0), "end": pt(x1, y1), "type": "LINE", "thickness": m(t)})
    for did, a, b, x, y, w in DOORS:
        s, e = ((x - w / 2, y), (x + w / 2, y)) if door_horiz(x, y) else ((x, y - w / 2), (x, y + w / 2))
        bx, by = (rect(b)[0] + rect(b)[2]) / 2, (rect(b)[1] + rect(b)[3]) / 2
        d = (e[0] - s[0], e[1] - s[1])
        left = (-d[1], d[0])
        side = "LEFT" if left[0] * (bx - x) + left[1] * (by - y) > 0 else "RIGHT"
        plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": side, "height": 2.1 if w < 1400 else 2.4,
                              "groundClearance": 0, "type": "DOUBLE_DOOR" if w >= 1200 else "DOOR"})
    for r, x, y, w, sill, head in WINDOWS:
        s, e = ((x - w / 2, y), (x + w / 2, y)) if y in (0, D) else ((x, y - w / 2), (x, y + w / 2))
        plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": "LEFT", "height": m(head - sill),
                              "groundClearance": m(sill), "type": "FRENCH_WINDOW" if sill <= 300 else "WINDOW"})
    for x, y in COLUMNS:
        plan["pillars"].append({"polygon": [pt(x - 225, y - 225), pt(x + 225, y - 225), pt(x + 225, y + 225), pt(x - 225, y + 225)]})
    from architect_engine.coohom_plan import ROOM_TYPE_IDS
    for rid, (name, kind, zone, x0, y0, x1, y1) in ROOMS.items():
        plan["rooms"].append({"name": f"{rid} {kind}", "roomTypeId": ROOM_TYPE_IDS.get(kind, 17), "position": pt((x0 + x1) / 2, (y0 + y1) / 2)})
    passages = [{"plan": 0, "start": pt(x0, y0), "end": pt(x1, y1), "thickness": m(INT)} for _, _, x0, y0, x1, y1 in PASSAGES]
    return plan, passages


def build_input():
    from architect_engine.coohom_plan import to_build
    plan, passages = coohom_plan()
    dump, profile = to_build([plan], storey_names=["Apartment"], passages=passages)
    for i, (blk, x0, y0, x1, y1, rot) in enumerate(FURNITURE):
        dump["inserts"].append({"id": 10_000 + i, "block": blk, "tag": "furniture", "path": "plan#0",
                                "world_mm": [[x0, y0, 0], [x1, y1, 0]], "rot_deg": rot, "mirrored": False})
    profile["blocks"] = BLOCKS
    profile["root_block"] = "plan"
    return plan, passages, dump, profile


# ---- verification --------------------------------------------------------------------------------------------------
def checks():
    res = []

    def check(name, ok, detail=""):
        res.append((name, bool(ok), detail))

    area = lambda r: interior(r)[0] * interior(r)[1] / 1e6  # noqa: E731
    # 1. sizes: NBC 2016 Part 3 minima (secondary sources, docs/mastery/KNOWLEDGE_BASE.md)
    mins = {"bedroom": (9.5, 2400), "living": (9.5, 2400), "kitchen": (5.0, 1800), "bathroom": (1.8, 1200), "dining": (9.5, 2400)}
    for r, (name, kind, *_rest) in ROOMS.items():
        w, d = interior(r)
        if kind in mins:
            amin, wmin = mins[kind]
            check(f"size {name}", w * d / 1e6 >= amin and min(w, d) >= wmin, f"{w:.0f} x {d:.0f} = {w * d / 1e6:.1f} m2")
    # 2. the brief and the room hierarchy (the owner: dining must not outsize the kitchen or a bedroom)
    check("brief: living + family lounge are expansive (>= 70 m2 together)", area("LIV") + area("BAR") >= 70, f"{area('LIV') + area('BAR'):.1f} m2")
    check("hierarchy: master bedroom is the largest bedroom", area("MBR") > max(area("B2R"), area("B3R")),
          f"master {area('MBR'):.1f}, others {area('B2R'):.1f} / {area('B3R'):.1f}")
    check("hierarchy: dining no larger than the kitchen or any bedroom", area("DIN") <= min(area("KIT"), area("B2R"), area("B3R")),
          f"dining {area('DIN'):.1f}, kitchen {area('KIT'):.1f}")
    check("brief: master bath fits a tub and a double vanity (>= 3.0 x 2.7 m clear)", min(interior("MBA")) >= 2700 and max(interior("MBA")) >= 3000,
          f"{interior('MBA')[0]:.0f} x {interior('MBA')[1]:.0f}")
    for b in ("B2B", "B3B"):
        check(f"brief: {ROOMS[b][0]} fits a 900 x 1200 shower beside WC and vanity (>= 2.4 x 2.7 m clear)",
              min(interior(b)) >= 2400 and max(interior(b)) >= 2700, f"{interior(b)[0]:.0f} x {interior(b)[1]:.0f}")
    for dr, need in (("MDR", 4500), ("B2D", 3000), ("B3D", 3000)):
        x0, y0, x1, y1 = rect(dr)
        run = sum(max(f[3] - f[1], f[4] - f[2]) for f in FURNITURE if f[0] == "wardrobe" and x0 <= (f[1] + f[3]) / 2 <= x1 and y0 <= (f[2] + f[4]) / 2 <= y1)
        check(f"brief: {ROOMS[dr][0]} is a real walk-in (hanging run >= {need} mm)", run >= need, f"{run:.0f} mm of wardrobe")
    check("planning: no suite lobbies (each suite's threshold is its dressing room)",
          not [r for r in ROOMS if ROOMS[r][2] == "private" and ROOMS[r][1] == "hall"], "")
    # 3. doors: widths, nibs (>= 100 mm to every corner, in both rooms), and 600 mm clear on both faces
    for did, a, b, x, y, w in DOORS:
        need = 1000 if did == "D-ENT" else 750 if ROOMS[b][1] == "bathroom" else 900 if ROOMS[b][1] in ("bedroom", "living") else 800
        check(f"door width {did}", w >= need, f"{w} mm (min {need})")
    tight, blocked = [], []
    for did, a, b, x, y, w in DOORS:
        hz = door_horiz(x, y)
        for r in (a, b):
            if r == "OUT":
                continue
            bx0, by0, bx1, by1 = inner_box(r)
            lo, hi = (bx0, bx1) if hz else (by0, by1)
            c = x if hz else y
            if c - w / 2 - 100 < lo or c + w / 2 + 100 > hi:
                tight.append(f"{did} in {r}")
        zone = (x - w / 2, y - 600, x + w / 2, y + 600) if hz else (x - 600, y - w / 2, x + 600, y + w / 2)
        blocked += [f"{did}: {f[0]}" for f in FURNITURE if f[1] < zone[2] and zone[0] < f[3] and f[2] < zone[3] and zone[1] < f[4]]
    check("doors: >= 100 mm nib to every corner", not tight, f"{tight}")
    check("doorways: 600 mm clear on both faces", not blocked, f"{blocked}")
    # 4. windows in the envelope, daylight >= 1/10 of the floor in habitable rooms (the theatre: none by design)
    inner_w = [f"{r} at ({x}, {y})" for r, x, y, w, sill, head in WINDOWS if not (x in (0, W) or y in (0, D))]
    check("windows: every window is in an exterior wall", not inner_w, f"{inner_w}")
    for r in ("LIV", "DIN", "KIT", "MBR", "B2R", "B3R", "STF"):
        wa = sum(w * (head - sill) for rr, x, y, w, sill, head in WINDOWS if rr == r) / 1e6
        check(f"daylight {ROOMS[r][0]}", wa >= area(r) / 10, f"glazing {wa:.1f} m2 for {area(r):.1f} m2")
    # 5. zoning graph from the entrance
    g = {r: set() for r in ROOMS}
    edges = [(a, b, did) for did, a, b, *_ in DOORS if a != "OUT"] + [(a, b, "open") for a, b, *_ in PASSAGES]
    for a, b, k in edges:
        g[a].add((b, k))
        g[b].add((a, k))
    depth, q = {"FOY": 1}, deque(["FOY"])
    while q:
        u = q.popleft()
        for v, _ in g[u]:
            if v not in depth:
                depth[v] = depth[u] + 1
                q.append(v)
    check("every room reachable from the entrance", len(depth) == len(ROOMS), f"unreached: {sorted(set(ROOMS) - set(depth))}")
    pub = max(depth[r] for r in ROOMS if ROOMS[r][2] == "public")
    check("zoning: bedrooms are deeper than every public room", min(depth[r] for r in ("MBR", "B2R", "B3R")) > pub, f"public max {pub}")

    def reach(start, goal, forbidden):
        seen, qq = {start}, deque([start])
        while qq:
            u = qq.popleft()
            if u == goal:
                return True
            for v, _ in g[u]:
                if v not in seen and v not in forbidden:
                    seen.add(v)
                    qq.append(v)
        return False
    check("zoning: bedrooms reached without crossing living, lounge, dining or kitchen",
          all(reach("FOY", r, {"LIV", "BAR", "DIN", "KIT"}) for r in ("MBR", "B2R", "B3R")))
    check("zoning: theatre reached without passing the privacy door", reach("FOY", "THR", {"COR", "MBR", "MDR", "B2R", "B2D", "B3R", "B3D"}))
    check("zoning: kitchen reached by staff without crossing living or dining (service door)",
          {v for v, _ in g["UTL"]} >= {"KIT"} and any(d[1] == "OUT" and d[2] == "UTL" for d in DOORS))
    check("zoning: guest toilet opens off the foyer", "FOY" in {v for v, _ in g["PWD"]})
    check("zoning: no bathroom opens to living, lounge, dining or kitchen",
          not any(ROOMS[v][1] == "bathroom" for r in ("LIV", "BAR", "DIN", "KIT") for v, _ in g[r]))
    check("zoning: the theatre has a sound lock (two doors in series)", g["THR"] == {("SLK", "D-THR")} and len(g["SLK"]) == 2)
    for b, dr, ba in (("MBR", "MDR", "MBA"), ("B2R", "B2D", "B2B"), ("B3R", "B3D", "B3B")):
        pairs = {(x, y) for x, y, _ in edges}
        check(f"suite {ROOMS[b][0]}: corridor -> dressing -> bedroom, dressing -> bath",
              ("COR", dr) in pairs and (dr, b) in pairs and (dr, ba) in pairs and len(g[ba]) == 1)
    adj = {frozenset((a, b)) for a, b, _ in edges}
    for a, b in (("DIN", "KIT"), ("DIN", "LIV"), ("KIT", "UTL"), ("FOY", "PWD"), ("KIT", "BAR"), ("UTL", "STF"), ("UTL", "STT")):
        check(f"adjacency {ROOMS[a][0]} - {ROOMS[b][0]}", frozenset((a, b)) in adj)
    # 6. services: wet rooms paired on a wall or with their own shaft
    wet = [r for r in ROOMS if ROOMS[r][1] == "bathroom" or r in ("KIT", "UTL")]

    def touch(a, b):
        ax0, ay0, ax1, ay1 = rect(a)
        bx0, by0, bx1, by1 = rect(b)
        return ax0 <= bx1 and bx0 <= ax1 and ay0 <= by1 and by0 <= ay1
    alone = [ROOMS[r][0] for r in wet if not any(touch(r, o) for o in wet if o != r) and r not in {s[0] for s in SHAFTS}]
    check("services: every wet room pairs with another or has its own shaft", not alone, f"{alone}")
    # 7. acoustics: bed heads only on outer walls or buffer walls (never a bedroom, never a wet wall)
    bad_beds = []
    for blk, x0, y0, x1, y1, rot in FURNITURE:
        if not blk.startswith("bed "):
            continue
        hx, hy, horiz = {0: ((x0 + x1) / 2, y0, True), 180: ((x0 + x1) / 2, y1, True), 90: (x0, (y0 + y1) / 2, False), 270: (x1, (y0 + y1) / 2, False)}[rot]
        own = next(r for r in ROOMS if rect(r)[0] <= (x0 + x1) / 2 <= rect(r)[2] and rect(r)[1] <= (y0 + y1) / 2 <= rect(r)[3])
        for o in ROOMS:
            if o == own:
                continue
            ox0, oy0, ox1, oy1 = rect(o)
            on = (horiz and min(abs(hy - oy0), abs(hy - oy1)) < 300 and ox0 < x1 and x0 < ox1) or \
                 (not horiz and min(abs(hx - ox0), abs(hx - ox1)) < 300 and oy0 < y1 and y0 < oy1)
            if on and (ROOMS[o][1] in ("bedroom", "bathroom") and o != own):
                bad_beds.append(f"{blk} in {own} against {o}")
    check("acoustics: bed heads never on a bedroom or wet wall", not bad_beds, f"{bad_beds}")
    # 8. beds: >= 600 mm access along both long sides (double beds; a staff single bed may stand against a wall)
    tight_beds = []
    for blk, x0, y0, x1, y1, rot in FURNITURE:
        if blk not in ("bed king", "bed queen"):
            continue
        own = next(r for r in ROOMS if rect(r)[0] <= (x0 + x1) / 2 <= rect(r)[2] and rect(r)[1] <= (y0 + y1) / 2 <= rect(r)[3])
        bx0, by0, bx1, by1 = inner_box(own)
        gap = (x0 - bx0, bx1 - x1) if rot in (0, 180) else (y0 - by0, by1 - y1)
        if min(gap) < 600:
            tight_beds.append(f"{blk} in {own}: {min(gap):.0f} mm")
    check("beds: >= 600 mm access on both long sides", not tight_beds, f"{tight_beds}")
    # 9. the entrance axis (x = 14000) ends on the living window, with nothing tall standing on it
    on_axis = [f[0] for f in FURNITURE if f[0] in TALL and f[1] < 14500 and 13500 < f[3] and f[4] > 0 and f[2] < 16000]
    check("view: the entrance axis is clear to the living window", not on_axis and any(w[0] == "LIV" and abs(w[1] - 14000) < 600 for w in WINDOWS), f"{on_axis}")
    # 10. theatre: room-in-room walls, a 2.7 m screen, rows centred on it
    scr = next(f for f in FURNITURE if f[0] == "tv unit" and rect("THR")[1] <= f[2] <= rect("THR")[3] and rect("THR")[0] <= f[1] <= rect("THR")[2])
    rows = [f for f in FURNITURE if f[0] == "sofa 3s" and rect("THR")[0] <= f[1] <= rect("THR")[2] and rect("THR")[1] <= f[2] <= rect("THR")[3]]
    sc = (scr[1] + scr[3]) / 2
    check("theatre: 300 mm room-in-room walls", "THR" in ACOUSTIC_ROOMS)
    check("theatre: screen >= 2.7 m and every row centred on it (+-400 mm)", scr[3] - scr[1] >= 2700 and all(abs((r[1] + r[3]) / 2 - sc) <= 400 for r in rows),
          f"screen {scr[3] - scr[1]} mm at x {sc:.0f}; rows at {[round((r[1] + r[3]) / 2) for r in rows]}")
    # 11. kitchen: island aisles (NKBA one cook 1070, two 1220) and a breakfast bar
    isl = next(f for f in FURNITURE if f[0] == "island")
    kx0, ky0, kx1, ky1 = inner_box("KIT")
    aisle = (kx1 - 600) - isl[3]
    check("kitchen: aisle between the run and the island >= 1070 mm (NKBA)", aisle >= 1070, f"{aisle:.0f} mm")
    # 12. structure: columns at <= 8 m along every grid line
    spans = []
    for y in sorted({c[1] for c in COLUMNS}):
        xs = sorted(c[0] for c in COLUMNS if c[1] == y)
        spans += [b - a for a, b in zip(xs, xs[1:])]
    check("structure: column spans <= 8 m along each line", max(spans) <= 8000, f"max {max(spans)} mm")
    # 13. circulation share of the carpet area
    carpet = sum(area(r) for r in ROOMS)
    circ = sum(area(r) for r in ROOMS if ROOMS[r][1] in ("hall", "landing"))
    check("circulation share <= 15 % of carpet (foyer, gallery, corridor, sound lock)", circ / carpet <= 0.15, f"{circ:.1f} of {carpet:.1f} m2 = {100 * circ / carpet:.1f} %")
    return res, depth, carpet


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plan, passages, dump, profile = build_input()
    (OUT / "plan.coohom.json").write_text(json.dumps({"plans": [plan], "passages": passages}, indent=1), encoding="utf-8")
    (OUT / "plan.sketchup_import.json").write_text(json.dumps(dump), encoding="utf-8")
    (OUT / "plan.profile.json").write_text(json.dumps(profile), encoding="utf-8")
    res, depth, carpet = checks()
    for name, ok, detail in res:
        print(("PASS " if ok else "FAIL ") + f"{name:70s} {detail}")
    fails = [r for r in res if not r[1]]
    print(f"\n{len(res) - len(fails)}/{len(res)} checks pass; carpet {carpet:.1f} m2 ({carpet * 10.764:.0f} sq ft)")
    (OUT / "checks.json").write_text(json.dumps([{"check": n, "pass": ok, "detail": d} for n, ok, d in res], indent=1), encoding="utf-8")
    (OUT / "rooms.json").write_text(json.dumps({r: {"name": v[0], "type": v[1], "zone": v[2], "rect": v[3:], "clear_mm": [round(c) for c in interior(r)],
                                                    "area_m2": round(interior(r)[0] * interior(r)[1] / 1e6, 1), "depth": depth.get(r)}
                                                for r, v in ROOMS.items()}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
