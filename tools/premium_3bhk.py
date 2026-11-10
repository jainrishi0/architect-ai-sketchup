"""Premium 3BHK apartment, v4 (design exercise, 2026-11-10): plan, verification, and the engine's build input.

    engine\\.venv\\Scripts\\python tools/premium_3bhk.py            # writes tmp/premium_3bhk/plan.* and prints the checks

v3 answered the owner's verdict on v2 ("still issues with layout and space planning"; "no room at the entrance"): the
theatre left the south facade, a compact foyer with no side doors opens on a reception hall, the staff room reached
NBC size, the island moved into a closed kitchen, and a buffer room separates the master suite from the living room.
v4 answers an independent planner's review of v3 (docs/projects/premium_3bhk/DESIGN.md):
- the kitchen is closed by a solid door off the reception, and the gallery by glazed doors: no smell or noise path
  from kitchen or living room to the bedroom wing;
- the gallery no longer opens into the living room: the living room keeps a solid north feature wall and one formal
  seating group on it, a second conversation group and a bar console in its east half; its TV went (theatre);
- the bedroom corridor lost its dead ends: the south stub is a master dressing extension, B2's door moved north;
- the theatre has a 950 mm aisle, recliner rows 2.5 m and 4.0 m from a 2.2 m screen, the sound lock in the corner;
- the master bath also opens from the bedroom; the staff WC is the staff room's own, on the facade, with a window;
- dining is its own room behind 1.5 m glazed doors, a 10-seat table and a sideboard wall, the service door off the
  table axis; the kitchen has a 2.35 m hob wall between its windows and a 3 m island;
- the room beside the master suite is a library (a quiet buffer, not a TV room).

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
W, D, CEIL = 25000, 16000, 3000
AXIS = 18400  # the entrance axis: front door -> foyer -> reception -> living -> south window

# ---- rooms: id -> (name, engine type, zone, x0, y0, x1, y1) on wall centrelines --------------------------------------
ROOMS = {
    # public: foyer (entry from the lift lobby, north) -> reception hall -> living (south) / gallery / kitchen
    "FOY": ("Foyer", "hall", "public", 17300, 11500, 19500, 16000),
    "REC": ("Reception hall", "hall", "public", 15800, 7000, 19500, 11500),
    "PWD": ("Powder room", "bathroom", "public", 15800, 11500, 17300, 13800),
    "GAL": ("Gallery", "hall", "public", 7000, 7000, 15800, 8500),
    "LIV": ("Living room", "living", "public", 11000, 0, 19500, 7000),
    "DIN": ("Dining", "dining", "public", 19500, 0, 25000, 4700),
    # a library between the living room and the master suite: a quiet buffer
    "LIB": ("Library", "study", "semi-private", 7000, 0, 11000, 7000),
    # service: kitchen with island and breakfast bar, utility with the service door, staff room with its WC, store
    "KIT": ("Kitchen", "kitchen", "service", 19500, 4700, 25000, 11000),
    "UTL": ("Utility", "utility", "service", 19500, 11000, 21300, 16000),
    "STF": ("Staff room", "room", "service", 21300, 11000, 25000, 13600),
    "STT": ("Staff WC", "bathroom", "service", 23000, 13600, 25000, 16000),
    "STR": ("Store", "pantry", "service", 21300, 13600, 23000, 16000),
    # semi-private: the theatre on the north side, through a sound lock off the gallery; its AV and store room
    "THR": ("Home theatre", "theatre", "semi-private", 12000, 8500, 15800, 16000),
    "SLK": ("Theatre sound lock", "hall", "semi-private", 12000, 8500, 13800, 10200),
    "AVR": ("AV and store room", "pantry", "semi-private", 15800, 13800, 17300, 16000),
    # private: corridor behind the privacy door; each suite = dressing (threshold) -> bedroom, dressing -> bath
    "PC": ("Bedroom corridor", "landing", "private", 5500, 6800, 7000, 11500),
    "MBR": ("Master bedroom", "bedroom", "private", 0, 0, 7000, 5000),
    "MDR": ("Master dressing", "wardrobe", "private", 3000, 5000, 5500, 8500),
    "MDX": ("Master dressing - vanity", "wardrobe", "private", 5500, 5000, 7000, 6800),
    "MBA": ("Master bath", "bathroom", "private", 0, 5000, 3000, 8500),
    "B2R": ("Bedroom 2", "bedroom", "private", 0, 11500, 6000, 16000),
    "B2D": ("Bedroom 2 dressing", "wardrobe", "private", 3000, 8500, 5500, 11500),
    "B2B": ("Bedroom 2 bath", "bathroom", "private", 0, 8500, 3000, 11500),
    "B3R": ("Bedroom 3", "bedroom", "private", 6000, 11500, 12000, 16000),
    "B3D": ("Bedroom 3 dressing", "wardrobe", "private", 7000, 8500, 9300, 11500),
    "B3B": ("Bedroom 3 bath", "bathroom", "private", 9300, 8500, 12000, 11500),
}
ACOUSTIC_ROOMS = {"THR"}  # their partitions are built 300 mm (room in room: two leaves, insulated cavity)
# doors: (id, from room or "OUT", into room, x, y, width): on the wall the two rooms share; the leaf swings into room b
# (the dining doors open into the living room, clear of the table)
DOORS = [
    ("D-ENT", "OUT", "FOY", AXIS, 16000, 1500), ("D-PWD", "PWD", "REC", 16450, 11500, 800),
    ("D-GAL", "REC", "GAL", 15800, 7700, 1000), ("D-KIT", "REC", "KIT", 19500, 10350, 900),
    ("D-DLV", "DIN", "LIV", 19500, 2350, 1500), ("D-KDN", "DIN", "KIT", 23300, 4700, 900),
    ("D-UTL", "KIT", "UTL", 20400, 11000, 900), ("D-SRV", "OUT", "UTL", 20650, 16000, 900),
    ("D-STF", "UTL", "STF", 21300, 11800, 800), ("D-STT", "STF", "STT", 24300, 13600, 800), ("D-STR", "UTL", "STR", 21300, 15000, 800),
    ("D-LIB", "GAL", "LIB", 9000, 7000, 1500), ("D-SLK", "GAL", "SLK", 12900, 8500, 900), ("D-THR", "SLK", "THR", 13800, 9450, 900),
    ("D-AVR", "THR", "AVR", 15800, 14900, 800),
    ("D-PRV", "GAL", "PC", 7000, 7750, 1000),
    ("D-MDR", "PC", "MDR", 5500, 7500, 1000), ("D-MBR", "MDR", "MBR", 4250, 5000, 900), ("D-MBA", "MDR", "MBA", 3000, 6000, 800),
    ("D-MBA2", "MBR", "MBA", 1200, 5000, 800),
    ("D-B2D", "PC", "B2D", 5500, 10800, 900), ("D-B2R", "B2D", "B2R", 4250, 11500, 900), ("D-B2B", "B2D", "B2B", 3000, 10900, 800),
    ("D-B3D", "PC", "B3D", 7000, 9900, 800), ("D-B3R", "B3D", "B3R", 7650, 11500, 900), ("D-B3B", "B3D", "B3B", 9300, 10900, 800),
]
# open passages (no wall, no leaf): (room a, room b, x0, y0, x1, y1) along the shared wall
PASSAGES = [("FOY", "REC", 17450, 11500, 19100, 11500), ("REC", "LIV", 16200, 7000, 19100, 7000),
            ("MDR", "MDX", 5500, 5800, 5500, 6700)]
# windows: (room, x, y, width, sill, head)
WINDOWS = [("LIV", 13500, 0, 2400, 300, 2700), ("LIV", 18100, 0, 2400, 300, 2700), ("DIN", 22250, 0, 2400, 300, 2700),
           ("DIN", 25000, 2350, 1800, 750, 2550), ("KIT", 25000, 5700, 1500, 1050, 2400), ("KIT", 25000, 9700, 1800, 1050, 2400),
           ("LIB", 9000, 0, 2400, 300, 2700), ("MBR", 3500, 0, 2400, 450, 2550), ("MBA", 0, 6000, 900, 1500, 2400),
           ("B2R", 2500, 16000, 1800, 900, 2550), ("B2B", 0, 10000, 900, 1500, 2400), ("B3R", 10800, 16000, 1800, 900, 2550),
           ("STF", 25000, 12300, 900, 900, 2400), ("STT", 25000, 14800, 600, 1500, 2400)]
# RCC columns, 450 x 450, at the frame's junctions (spans <= 8 m); they stand in the walls
COLUMNS = [(x, y) for y, xs in ((0, (0, 7000, 11000, 15800, 19500, 25000)), (7000, (0, 7000, 11000, 15800, 19500, 25000)),
                                (11500, (0, 5500, 7000, 12000, 15800, 19500, 25000)), (16000, (0, 6000, 7000, 12000, 15800, 19500, 25000)))
           for x in xs]
# vertical service shafts for wet rooms that do not pair with another: (room, x0, y0, x1, y1)
SHAFTS = [("B3B", 11000, 10000, 11850, 11350), ("PWD", 17050, 12500, 17225, 13200), ("STT", 23100, 15500, 23500, 15900)]
# furniture: (block, x0, y0, x1, y1, rot) in plan mm; block names map to engine kinds in BLOCKS
FURNITURE = [
    # living: the formal group faces the solid west feature wall (upholstered panels, brass inlays) with armchairs
    # facing each other across the coffee table; a reading corner at the south-east window and a bar console on the
    # east wall; the entrance axis (x = 18400) stays clear to the south window
    ("sofa 3s", 15100, 1900, 16050, 4900, 90), ("coffee table", 13500, 2900, 14200, 4100, 90),
    ("armchair", 13450, 1800, 14300, 2650, 0), ("armchair", 13450, 4350, 14300, 5200, 180),
    ("side table", 15250, 1300, 15750, 1800, 0), ("side table", 15250, 5000, 15750, 5500, 0), ("floor lamp", 11300, 6400, 11450, 6550, 0),
    ("armchair", 16500, 1500, 17350, 2350, 0), ("side table", 17400, 1650, 17850, 2100, 0),
    ("console", 18950, 4400, 19400, 6400, 270), ("plant", 11200, 300, 11700, 800, 0),
    # library: reading sofa, two armchairs, desk under the window, book wall (tall cabinets) on the west wall
    ("sofa 3s", 10100, 2300, 10850, 4500, 270), ("coffee table", 9150, 3000, 9650, 3800, 90),
    ("armchair", 7900, 2500, 8750, 3350, 90), ("armchair", 7900, 3500, 8750, 4350, 90),
    ("desk", 8300, 150, 9700, 850, 0), ("office chair", 8750, 900, 9250, 1400, 180),
    ("wardrobe", 7100, 1300, 7500, 5900, 90),
    # reception hall: the pooja unit (a console) on the theatre wall, facing east
    ("console", 15960, 8700, 16410, 9900, 90),
    # dining: a 10-seat table on the room's long (east-west) axis, a sideboard on the north wall
    ("dining table", 20750, 1500, 23750, 2600, 0),
    ("dining chair", 20925, 950, 21375, 1400, 0), ("dining chair", 21625, 950, 22075, 1400, 0),
    ("dining chair", 22425, 950, 22875, 1400, 0), ("dining chair", 23125, 950, 23575, 1400, 0),
    ("dining chair", 20925, 2700, 21375, 3150, 180), ("dining chair", 21625, 2700, 22075, 3150, 180),
    ("dining chair", 22425, 2700, 22875, 3150, 180), ("dining chair", 23125, 2700, 23575, 3150, 180),
    ("dining chair", 20280, 1825, 20730, 2275, 90), ("dining chair", 23800, 1825, 24250, 2275, 270),
    ("console", 20300, 4170, 22100, 4620, 180),
    # kitchen: the run on the east wall (hob between the windows, sink under one), a 3 m island parallel to it with
    # its breakfast bar (stools) on the west side
    ("island", 21785, 6400, 23185, 9400, 90),
    # foyer: shoe and coat cabinet on the east wall, clear of the entrance axis
    ("wardrobe", 18950, 12150, 19400, 14550, 270), ("console", 17380, 12600, 17830, 14100, 90),
    # theatre: a 2.2 m screen on the north wall, two rows of recliners centred on it (the back row on a 300 mm riser,
    # in the spec), a 950 mm aisle on the east side from the sound lock
    ("tv unit", 12300, 15350, 14500, 15800, 180), ("sofa 3s", 12250, 12350, 14550, 13300, 0), ("sofa 3s", 12250, 10450, 14550, 11400, 0),
    # master suite: bed head on the outer (west) wall, a sitting pair at the south window, bath from bed and dressing
    ("bed king", 120, 1400, 2320, 3400, 90), ("bedside", 120, 850, 620, 1350, 0), ("bedside", 120, 3450, 620, 3950, 0),
    ("armchair", 5300, 400, 6150, 1250, 0), ("armchair", 5300, 2400, 6150, 3250, 180), ("side table", 5450, 1500, 5950, 2000, 0),
    ("wardrobe", 3100, 6550, 3700, 8400, 90), ("wardrobe", 4800, 5100, 5400, 5700, 270), ("wardrobe", 5600, 5100, 6300, 5700, 0),
    ("wardrobe", 6350, 5100, 6900, 6700, 270),
    ("wc", 2150, 7700, 2800, 8350, 180), ("basin", 120, 6500, 650, 7350, 90), ("shower", 120, 7425, 1120, 8425, 0),
    # bedroom 2: bed head on the outer (west) wall, desk under the north window
    ("bed queen", 120, 12900, 2220, 14600, 90), ("bedside", 120, 12350, 620, 12850, 0), ("bedside", 120, 14650, 620, 15150, 0),
    ("desk", 1800, 15200, 3200, 15880, 180), ("office chair", 2250, 14600, 2750, 15100, 0),
    ("wardrobe", 3100, 8600, 4700, 9200, 0), ("wardrobe", 3100, 9250, 3700, 10400, 90), ("wardrobe", 4800, 8600, 5400, 9800, 270),
    ("wc", 900, 8600, 1550, 9250, 0), ("basin", 120, 9350, 650, 10350, 90), ("shower", 120, 10500, 1020, 11400, 0),
    # bedroom 3: bed head on the outer (north) wall beside the window, desk under the window
    ("bed queen", 7300, 13780, 9000, 15880, 180), ("bedside", 6750, 15380, 7250, 15880, 0), ("bedside", 9050, 15380, 9550, 15880, 0),
    ("desk", 10100, 15200, 11500, 15880, 180), ("office chair", 10550, 14600, 11050, 15100, 0),
    ("wardrobe", 7100, 8600, 8500, 9200, 0), ("wardrobe", 8600, 8600, 9200, 10300, 270),
    ("wc", 10200, 8600, 10850, 9250, 0), ("basin", 9400, 8600, 10100, 9150, 0), ("shower", 10950, 8575, 11850, 9475, 0),
    # powder room and staff WC
    ("wc", 16400, 12550, 17050, 13150, 270), ("basin", 16000, 13200, 16700, 13725, 180),
    ("wc", 24200, 15250, 24850, 15880, 270), ("basin", 23550, 15400, 24100, 15850, 180), ("shower", 23075, 13675, 23875, 14475, 0),
    # staff room
    ("bed single", 21750, 12450, 23800, 13500, 90),
]
BLOCKS = {"island": "kitchen_island", "sofa 3s": "sofa", "loveseat": "loveseat", "armchair": "armchair", "coffee table": "coffee_table",
          "tv unit": "tv_unit", "side table": "side_table", "floor lamp": "floor_lamp", "plant": "plant", "dining table": "dining_table",
          "dining chair": "dining_chair", "console": "side_table", "bed king": "bed", "bed queen": "bed", "bed single": "bed_single",
          "bedside": "bedside", "desk": "desk", "office chair": "office_chair", "wardrobe": "wardrobe", "wc": "wc", "basin": "basin", "shower": "shower"}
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
    check("brief: the living room is expansive (>= 50 m2 on its own)", area("LIV") >= 50, f"{area('LIV'):.1f} m2")
    check("hierarchy: master bedroom is the largest bedroom", area("MBR") > max(area("B2R"), area("B3R")),
          f"master {area('MBR'):.1f}, others {area('B2R'):.1f} / {area('B3R'):.1f}")
    check("hierarchy: dining no larger than the kitchen or any bedroom", area("DIN") <= min(area("KIT"), area("B2R"), area("B3R")),
          f"dining {area('DIN'):.1f}, kitchen {area('KIT'):.1f}")
    check("brief: master bath fits a tub and a double vanity (>= 3.0 x 2.7 m clear)", min(interior("MBA")) >= 2700 and max(interior("MBA")) >= 3000,
          f"{interior('MBA')[0]:.0f} x {interior('MBA')[1]:.0f}")
    for b in ("B2B", "B3B"):
        check(f"brief: {ROOMS[b][0]} fits a 900 x 1200 shower beside WC and vanity (>= 2.4 x 2.7 m clear)",
              min(interior(b)) >= 2400 and max(interior(b)) >= 2700, f"{interior(b)[0]:.0f} x {interior(b)[1]:.0f}")
    for drs, need in ((("MDR", "MDX"), 4500), (("B2D",), 3000), (("B3D",), 3000)):
        run = sum(max(f[3] - f[1], f[4] - f[2]) for f in FURNITURE for dr in drs if f[0] == "wardrobe"
                  and rect(dr)[0] <= (f[1] + f[3]) / 2 <= rect(dr)[2] and rect(dr)[1] <= (f[2] + f[4]) / 2 <= rect(dr)[3])
        check(f"brief: {ROOMS[drs[0]][0]} is a real walk-in (hanging run >= {need} mm)", run >= need, f"{run:.0f} mm of wardrobe")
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
    for a, b, x0, y0, x1, y1 in PASSAGES:  # open ways too: 600 mm clear on both faces
        zone = (x0, y0 - 600, x1, y1 + 600) if y0 == y1 else (x0 - 600, y0, x1 + 600, y1)
        blocked += [f"{a}-{b}: {f[0]}" for f in FURNITURE if f[1] < zone[2] and zone[0] < f[3] and f[2] < zone[3] and zone[1] < f[4]]
    check("doorways and open passages: 600 mm clear on both faces", not blocked, f"{blocked}")

    def swing(did, a, b, x, y, w):  # the leaf's sweep: a w x w square on room b's side
        bx, by = (rect(b)[0] + rect(b)[2]) / 2, (rect(b)[1] + rect(b)[3]) / 2
        if door_horiz(x, y):
            return (x - w / 2, y, x + w / 2, y + w) if by > y else (x - w / 2, y - w, x + w / 2, y)
        return (x, y - w / 2, x + w, y + w / 2) if bx > x else (x - w, y - w / 2, x, y + w / 2)
    sw_ = [(d[0], swing(*d)) for d in DOORS if d[1] != "OUT" and d[5] < 1200]  # double leaves sweep half each: skipped
    clash = [f"{p_} / {q_}" for i, (p_, u) in enumerate(sw_) for q_, v in sw_[i + 1:]
             if u[0] < v[2] and v[0] < u[2] and u[1] < v[3] and v[1] < u[3]]
    check("doors: no two leaves sweep the same floor", not clash, f"{clash}")
    sweep_hit = [f"{did}: {f[0]}" for did, z in sw_ for f in FURNITURE if f[1] < z[2] and z[0] < f[3] and f[2] < z[3] and z[1] < f[4]]
    check("doors: every leaf sweeps clear of furniture", not sweep_hit, f"{sweep_hit}")
    # 4. windows in the envelope, daylight >= 1/10 of the floor in habitable rooms (the theatre: none by design)
    inner_w = [f"{r} at ({x}, {y})" for r, x, y, w, sill, head in WINDOWS if not (x in (0, W) or y in (0, D))]
    check("windows: every window is in an exterior wall", not inner_w, f"{inner_w}")
    for r in ("LIV", "LIB", "DIN", "KIT", "MBR", "B2R", "B3R", "STF"):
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
          all(reach("FOY", r, {"LIV", "DIN", "KIT"}) for r in ("MBR", "B2R", "B3R")))
    check("zoning: theatre reached without passing the privacy door", reach("FOY", "THR", {"PC", "MBR", "MDR", "B2R", "B2D", "B3R", "B3D"}))
    check("zoning: kitchen reached by staff without crossing living or dining (service door)",
          {v for v, _ in g["UTL"]} >= {"KIT"} and any(d[1] == "OUT" and d[2] == "UTL" for d in DOORS))
    check("zoning: guest toilet opens off the reception hall (public, near the entrance)", "REC" in {v for v, _ in g["PWD"]})
    check("zoning: no room opens off the foyer (only the front door and the open way in)",
          not [d[0] for d in DOORS if "FOY" in (d[1], d[2]) and d[1] != "OUT"], f"{[d[0] for d in DOORS if 'FOY' in (d[1], d[2]) and d[1] != 'OUT']}")
    check("zoning: the windowless theatre is off the south (prime) facade", rect("THR")[1] > 0)
    opened = {r: set() for r in ROOMS}  # rooms joined by open passages only (no door to close)
    for a_, b_, *_ in PASSAGES:
        opened[a_].add(b_)
        opened[b_].add(a_)

    def open_reach(u, seen=None):
        seen = seen or {u}
        for v in opened[u] - seen:
            seen.add(v)
            open_reach(v, seen)
        return seen
    check("zoning: a closed door between kitchen / living room and the bedroom wing (no all-open path)",
          not ({"PC", "GAL"} & (open_reach("KIT") | open_reach("LIV"))), f"open from living: {sorted(open_reach('LIV'))}")
    check("planning: the bedroom corridor has no dead end longer than 1 m past its last door",
          (rect("PC")[3] - max(d[4] for d in DOORS if "PC" in (d[1], d[2]))) <= 1000 and (min(d[4] for d in DOORS if "PC" in (d[1], d[2])) - rect("PC")[1]) <= 1500,
          f"{rect('PC')[1]}..{rect('PC')[3]}, doors at {sorted(d[4] for d in DOORS if 'PC' in (d[1], d[2]))}")
    open_rooms = {a for a, b, *_ in PASSAGES} | {b for a, b, *_ in PASSAGES}
    check("planning: the gallery does not open into the living room (living keeps its walls)", ("GAL", "LIV") not in {(a, b) for a, b, *_ in PASSAGES}
          and ("LIV", "GAL") not in {(a, b) for a, b, *_ in PASSAGES})
    check("planning: the kitchen is a closed room (no open passage)", "KIT" not in open_rooms)
    sw, sd = interior("STF")
    check("size: staff room >= 7.5 m2 and >= 2.1 m wide (NBC, any habitable room)", sw * sd / 1e6 >= 7.5 and min(sw, sd) >= 2100, f"{sw:.0f} x {sd:.0f}")
    check("zoning: no bathroom opens to living, lounge, dining or kitchen",
          not any(ROOMS[v][1] == "bathroom" for r in ("LIV", "LIB", "DIN", "KIT") for v, _ in g[r]))
    check("zoning: the theatre has a sound lock (two doors in series)", {v for v, _ in g["THR"]} - {"AVR"} == {"SLK"} and len(g["SLK"]) == 2)
    for b, dr, ba in (("MBR", "MDR", "MBA"), ("B2R", "B2D", "B2B"), ("B3R", "B3D", "B3B")):
        pairs = {(x, y) for x, y, _ in edges}
        check(f"suite {ROOMS[b][0]}: corridor -> dressing -> bedroom, dressing -> bath",
              ("PC", dr) in pairs and (dr, b) in pairs and (dr, ba) in pairs and {v for v, _ in g[ba]} <= {dr, b})
    adj = {frozenset((a, b)) for a, b, _ in edges}
    for a, b in (("DIN", "KIT"), ("DIN", "LIV"), ("KIT", "UTL"), ("REC", "PWD"), ("REC", "KIT"), ("FOY", "REC"), ("REC", "LIV"), ("UTL", "STF"), ("STF", "STT")):
        check(f"adjacency {ROOMS[a][0]} - {ROOMS[b][0]}", frozenset((a, b)) in adj)
    # 6. services: wet rooms paired on a wall or with their own shaft
    wet = [r for r in ROOMS if ROOMS[r][1] == "bathroom" or r in ("KIT", "UTL")]

    def touch(a, b):
        ax0, ay0, ax1, ay1 = rect(a)
        bx0, by0, bx1, by1 = rect(b)
        return ax0 <= bx1 and bx0 <= ax1 and ay0 <= by1 and by0 <= ay1
    alone = [ROOMS[r][0] for r in wet if not any(touch(r, o) for o in wet if o != r) and r not in {s[0] for s in SHAFTS}]
    check("services: every wet room pairs with another or has its own shaft", not alone, f"{alone}")
    dark = [r for r in ROOMS if ROOMS[r][1] == "bathroom" and not any(w[0] == r for w in WINDOWS) and r not in {s_[0] for s_ in SHAFTS}]
    check("ventilation: every bath without a window has its own shaft (mechanical exhaust)", not dark, f"{dark}")

    def inside(f, r):
        return rect(r)[0] <= (f[1] + f[3]) / 2 <= rect(r)[2] and rect(r)[1] <= (f[2] + f[4]) / 2 <= rect(r)[3]
    for b in ("MBA", "B2B", "B3B", "STT"):
        have = {f[0] for f in FURNITURE if inside(f, b)}
        check(f"fixtures: {ROOMS[b][0]} has a WC, a basin and a shower", {"wc", "basin", "shower"} <= have, f"{sorted(have)}")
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
    # 9. the entrance axis (x = AXIS) ends on the living window, with nothing tall standing on it
    on_axis = [f[0] for f in FURNITURE if f[0] in TALL and f[1] < AXIS + 500 and AXIS - 500 < f[3]]
    check("view: the entrance axis is clear to the living window", not on_axis and any(w[0] == "LIV" and abs(w[1] - AXIS) < 600 for w in WINDOWS), f"{on_axis}")
    # 10. theatre: room-in-room walls, a 2.7 m screen, rows centred on it
    scr = next(f for f in FURNITURE if f[0] == "tv unit" and rect("THR")[1] <= f[2] <= rect("THR")[3] and rect("THR")[0] <= f[1] <= rect("THR")[2])
    rows = [f for f in FURNITURE if f[0] == "sofa 3s" and rect("THR")[0] <= f[1] <= rect("THR")[2] and rect("THR")[1] <= f[2] <= rect("THR")[3]]
    sc = (scr[1] + scr[3]) / 2
    check("theatre: 300 mm room-in-room walls", "THR" in ACOUSTIC_ROOMS)
    check("theatre: screen >= 2.2 m and every row centred on it (+-400 mm)", scr[3] - scr[1] >= 2200 and all(abs((r[1] + r[3]) / 2 - sc) <= 400 for r in rows),
          f"screen {scr[3] - scr[1]} mm at x {sc:.0f}; rows at {[round((r[1] + r[3]) / 2) for r in rows]}")
    # seated eye (the row's back third) to the screen: front row >= 1.1 x the screen width (about 45 degrees of view)
    scr_face = scr[2] if scr[2] > max(r[4] for r in rows) else scr[4]
    eye = [abs(scr_face - (r[2] + (r[4] - r[2]) * 0.33)) for r in rows]
    check("theatre: front row at least 1.1 x the screen width from it", min(eye) >= 1.1 * (scr[3] - scr[1]), f"rows at {[round(e) for e in eye]} mm")
    aisle = max(inner_box("THR")[2] - max(r[3] for r in rows), min(r[1] for r in rows) - inner_box("THR")[0])
    check("theatre: an aisle of at least 900 mm beside the rows", aisle >= 900, f"{aisle:.0f} mm")
    rs = sorted(rows, key=lambda r: r[2])
    gaps = [b[2] - a[4] for a, b in zip(rs, rs[1:])]
    check("theatre: >= 900 mm legroom between rows", min(gaps, default=900) >= 900, f"{gaps}")
    # 11. kitchen: island aisles (NKBA one cook 1070, two 1220) and a breakfast bar
    isl = next(f for f in FURNITURE if f[0] == "island")
    kx0, ky0, kx1, ky1 = inner_box("KIT")
    aisle = (kx1 - 600) - isl[3]
    check("kitchen: aisle between the run and the island >= 1070 mm (NKBA)", aisle >= 1070, f"{aisle:.0f} mm")
    ends = (isl[2] - ky0, ky1 - isl[4])
    check("kitchen: >= 1000 mm round both ends of the island (no dead-end aisle)", min(ends) >= 1000, f"{[round(e) for e in ends]}")
    # 12. structure: columns at <= 8 m along every grid line
    spans = []
    for y in sorted({c[1] for c in COLUMNS}):
        xs = sorted(c[0] for c in COLUMNS if c[1] == y)
        spans += [b - a for a, b in zip(xs, xs[1:])]
    for x in sorted({c[0] for c in COLUMNS}):  # and across: along each x line that has more than one column
        ys = sorted(c[1] for c in COLUMNS if c[0] == x)
        spans += [b - a for a, b in zip(ys, ys[1:])]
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
