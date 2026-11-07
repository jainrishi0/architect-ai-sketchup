"""Synthetic two-storey plan in the exact format of the SketchUp intake dump (no private drawing involved).

Each storey: 10 x 8 m, 300 mm outer walls, 150 mm partitions, three rooms:
  west room 4.7 x 7.4 m (living / study), south-east 4.55 x 3.7 m (kitchen / bathroom), north-east (dining / bedroom).
Openings (gaps in the wall hatch): south window + entrance door, north two windows, west window, two interior doors.
The upper storey is drawn 20 m east of the ground floor (like a real sheet) and stacked by the profile's dx.
"""

DX = 20000.0
T, P = 300.0, 150.0
W, D = 10000.0, 8000.0


def _rects(ox):
    """Wall pieces as rectangles (x0, y0, x1, y1); gaps are the openings."""
    r = []

    def h_wall(y0, y1, x0, x1, gaps):  # horizontal wall split at gaps
        xs = [x0] + [v for g in gaps for v in g] + [x1]
        for a, b in zip(xs[0::2], xs[1::2]):
            r.append((ox + a, y0, ox + b, y1))

    def v_wall(x0, x1, y0, y1, gaps):
        ys = [y0] + [v for g in gaps for v in g] + [y1]
        for a, b in zip(ys[0::2], ys[1::2]):
            r.append((ox + x0, a, ox + x1, b))
    h_wall(0, T, 0, W, [(2000, 3500), (6000, 7000)])  # south: window, entrance door
    h_wall(D - T, D, 0, W, [(2000, 3500), (6500, 8000)])  # north: two windows
    v_wall(0, T, T, D - T, [(3000, 4500)])  # west: window
    v_wall(W - T, W, T, D - T, [])  # east: solid
    v_wall(5000, 5000 + P, T, D - T, [(2000, 2900)])  # partition with a door
    h_wall(4000, 4000 + P, 5000 + P, W - T, [(7500, 8300)])  # east partition with a door
    return r


DOORS = [((6500, 150), "S"), ((5075, 2450), "V"), ((7900, 4075), "H")]  # door centres (local, for handles / swings)

GROUND_ITEMS = [  # (block, x0, y0, x1, y1, rot)
    ("sofa 0 (pl)", 400, 1200, 1300, 3200, 90), ("table1.1", 1900, 1600, 3100, 2800, 0),
    ("F standard lamp plan", 600, 3400, 735, 3535, 0), ("plant 1", 4200, 500, 4830, 1160, 0),
    ("Component#235", 6500, 5300, 8981, 6300, 0),
    ("desk chair (pl)", 6800, 4800, 7310, 5300, 0), ("desk chair (pl)", 8200, 4800, 8710, 5300, 0),
    ("desk chair (pl)", 6800, 6300, 7310, 6800, 180), ("desk chair (pl)", 8200, 6300, 8710, 6800, 180),
]
FIRST_ITEMS = [
    ("bed1", 7200, 5600, 8852, 7690, 90), ("Component#230", 6650, 7220, 7120, 7620, 0), ("Component#231", 8930, 7220, 9400, 7620, 0),
    ("lamp (pl)", 6700, 7250, 7105, 7655, 0), ("t", 9100, 2000, 9550, 2680, 90), ("fh", 7200, 3400, 8100, 3937, 0),
    ("desk1400 (pl)", 4300, 500, 4900, 1900, 90), ("chair(top)", 3600, 900, 4245, 1454, 0),
]
STAIRS = {"rect": [600, 4100, 2620, 7400], "landing_y": 6800, "going": 300}


def dump():
    faces, edges, inserts = [], [], []
    for k, ox in enumerate((0.0, DX)):
        for x0, y0, x1, y1 in _rects(ox):
            for tri in (((x0, y0), (x1, y0), (x1, y1)), ((x0, y0), (x1, y1), (x0, y1))):
                faces.append({"tag": "HATCH", "path": f"house.dwg#0/Component#{k + 1}#{k + 1}", "loops": [[list(p) for p in tri]]})
        for (cx, cy), kind in DOORS:  # door handles on both faces, and a door-swing line through the gap
            inserts.append({"id": len(inserts), "block": "door-handle", "tag": "furniture", "path": "house.dwg#0",
                            "world_mm": [[ox + cx - 20, cy - 20, 0], [ox + cx + 20, cy + 20, 0]], "rot_deg": 0, "mirrored": False})
            a = (ox + cx - 300, cy + 300) if kind != "V" else (ox + cx + 300, cy - 300)
            edges.append(["doors", "house.dwg#0", [ox + cx, cy, 0], [a[0], a[1], 0]])
        for block, x0, y0, x1, y1, rot in (GROUND_ITEMS if k == 0 else FIRST_ITEMS):
            inserts.append({"id": len(inserts), "block": block, "tag": "furniture", "path": "house.dwg#0",
                            "world_mm": [[ox + x0, y0, 0], [ox + x1, y1, 0]], "rot_deg": rot, "mirrored": False})
    return {"wall_faces": faces, "edges": edges, "inserts": inserts, "texts": []}


def profile():
    return {"root_block": "house.dwg", "wall_height": 2800, "slab_mm": 200, "sill": 900, "head": 2100, "door_head": 2100,
            "passage_head": 2400,
            "storeys": [{"name": "Ground", "hatch": "Component#1", "x_range": [-1000, 15000], "dx": 0, "z": 0},
                        {"name": "First", "hatch": "Component#2", "x_range": [15000, 40000], "dx": -DX, "z": 3000}],
            "stairs": STAIRS,
            "room_types": {"kitchen": [["Ground", 7500, 2000]], "study": [["First", 2500, 2000]]},
            "blocks": {"bed1": "bed", "sofa 0 (pl)": "sofa", "table1.1": "coffee_table", "Component#235": "dining_table",
                       "desk chair (pl)": "dining_chair", "desk1400 (pl)": "desk", "chair(top)": "office_chair",
                       "Component#230": "bedside", "Component#231": "bedside", "t": "wc", "fh": "basin",
                       "lamp (pl)": "table_lamp", "F standard lamp plan": "floor_lamp", "plant 1": "plant"}}
