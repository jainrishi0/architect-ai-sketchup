"""Milestone A5: soft furnishings added by Furnish - a rug under the main group and curtains at every window.

Room-interior coordinates (x, y from the inside wall corner, skirting inset removed), as in interior.layout.
Rugs are soft goods: furniture legs stand on them. Curtains are checked against the furniture, door swings and wall
points; a curtain that cannot hang is skipped with a warning, never forced through anything.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

RUG_EDGE_MM = 300  # clear floor between a rug and the walls
RUG_MM = 12
CURTAIN_OFF_MM = 70  # curtain line in front of the wall face (clear of the 30 mm sill projection)
CURTAIN_DEPTH_MM = 110  # pleat depth
CURTAIN_STACK_MM = 250  # stack beyond each side of the window
ROD_ABOVE_MM = 150
FULLNESS = 2.2


def _overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 0.5 and min(a[3], b[3]) - max(a[1], b[1]) > 0.5


def rug_rect(kind, placed, W, D):
    """Plan rectangle of the room's rug from the placed furniture {key: rect}, or None (no rug for this room)."""
    if kind == "bedroom" and "bed" in placed:  # lower two thirds of the bed, 600 mm beyond its sides and foot
        x0, y0, x1, y1 = placed["bed"]
        out = (x0 - 600, y0 - 600, x1 + 600, y0 + (y1 - y0) * 0.66)
    elif kind == "living" and "coffee_table" in placed:  # from under the sofa front to short of the TV unit
        x0, y0, x1, y1 = placed["coffee_table"]
        sofa, tv = placed.get("sofa"), placed.get("tv_unit")
        out = (x0 - 500, sofa[3] - 200 if sofa else y0 - 500, x1 + 500, tv[1] - 300 if tv else y1 + 500)
    elif kind == "dining" and "dining_table" in placed:  # chairs stay on the rug when pulled out
        x0, y0, x1, y1 = placed["dining_table"]
        out = (x0 - 700, y0 - 700, x1 + 700, y1 + 700)
    else:
        return None
    e = RUG_EDGE_MM
    out = (max(out[0], e), max(out[1], e), min(out[2], W - e), min(out[3], D - e))
    return out if out[2] - out[0] >= 1200 and out[3] - out[1] >= 900 else None


def rug(rect, offset, material):
    w, d = rect[2] - rect[0], rect[3] - rect[1]
    m = g.rounded_box(w, d, RUG_MM, 40, 3, rz=RUG_MM / 2 - 0.5)
    return {"op": "furniture", "tree": P.node("Rug", [(m, True)], role="rug", material=material, k=P.key("rug", w, d)),
            "name": f"Rug {round(w)} x {round(d)} mm", "at": [rect[0] + offset[0], rect[1] + offset[1], 0], "rot": 0,
            "tag": "AI Styling",
            "item": {"type": "part", "category": "Styling - Rug", "kind": "styling", "face_finish": material["name"],
                     "quantity": {"value": round(w * d / 1e6, 2), "unit": "m2", "basis": "modelled", "note": "flat-woven rug, 12 mm"}}}


def pleats(width, height, depth=CURTAIN_DEPTH_MM, fold_mm=75.0):
    """Gathered curtain panel: a 6 mm sheet following a cosine wave (one fold every fold_mm), x 0..width,
    y 0..depth, z 0..height. Closed and watertight."""
    n = max(4, int(round(width / fold_mm)))
    t, a = 6.0, (depth - 6.0) / 2
    front = [(width * s / (4 * n), a - a * math.cos(math.pi * s / 4)) for s in range(4 * n + 1)]
    back = [(x, y + t) for x, y in reversed(front)]
    return g.extrude(front + back, height, "XY")


def curtains(openings, W, D, offset, hard, zones, ceiling, material, rod_mat):
    """Curtain pairs for every window. hard: [(name, rect, (z0, z1))] furniture placed; zones: [(label, rect)] door
    swings and wall points to keep clear. Returns (ops, warnings)."""
    ops, warnings = [], []
    for o in openings or []:
        if o["kind"] != "window":
            continue
        c0, c1 = CURTAIN_OFF_MM, CURTAIN_OFF_MM + CURTAIN_DEPTH_MM

        def fit(stack):
            """(band, at, rot, lo, hi, bottom) for this stack width beside the window, or the reason it cannot hang."""
            lo, hi = o["offset"] - o["width"] / 2 - stack, o["offset"] + o["width"] / 2 + stack
            # plan band of the curtains, and where their local frame sits (x along the wall, y into the room)
            band, at, rot = {"S": ((lo, c0, hi, c1), (lo, c0), 0), "N": ((W - hi, D - c1, W - lo, D - c0), (W - lo, D - c0), 180),
                             "E": ((W - c1, lo, W - c0, hi), (W - c0, lo), 90), "W": ((c0, D - hi, c1, D - lo), (c0, D - lo), 270)}[o["wall"]]
            if band[0] < 0 or band[1] < 0 or band[2] > W or band[3] > D:
                return "the window is too close to a corner for the curtain stack"
            hit = next((lbl for lbl, r in zones if _overlap(r, band)), None)
            if hit:
                return f"they would cover {hit}"
            under = [(n, z) for n, r, z in hard if _overlap(r, band)]
            bottom = 15.0 if not under else max(z[1] for _, z in under) + 40  # floor length, or clear above what stands there
            if bottom > o["sill"] + 20:  # sill-length (ending at the sill line) is the shortest curtain hung
                return f"{under[0][0]} stands in front of the window"
            return band, at, rot, lo, hi, bottom

        # a narrower stack beside the window before giving up (e.g. a bookcase in the corner)
        tries = [fit(s) for s in (CURTAIN_STACK_MM, 150, 60)]
        got = next((t for t in tries if not isinstance(t, str)), None)
        if not got:
            warnings.append(f"Curtains for {o['id']} skipped: {tries[-1]}")
            continue
        band, at, rot, lo, hi, bottom = got
        span = hi - lo
        rod_z = min(o["sill"] + o["height"] + ROD_ABOVE_MM, ceiling - 60)
        h, half = rod_z - 40 - bottom, span / 2
        panel = pleats(half, h)
        kids = [P.node(f"Curtain - {side}", [(panel, True)], at=(x, 0, bottom), role="curtain", material=material,
                       k=P.key("curtain", half, h)) for side, x in (("left", 0), ("right", half))]
        rod = g.frustum((0, CURTAIN_DEPTH_MM / 2, rod_z), (span, CURTAIN_DEPTH_MM / 2, rod_z), 12, 12, 16)
        kids.append(P.node("Curtain rod", [(rod, True)], role="curtain rod", material=rod_mat, k=P.key("rod", span, rod_z)))
        ops.append({"op": "furniture", "tree": P.node("Curtains", children=kids, role="curtains"), "name": f"Curtains - {o['id']}",
                    "at": [at[0] + offset[0], at[1] + offset[1], 0], "rot": rot, "tag": "AI Styling",
                    "item": {"type": "part", "category": "Styling - Curtains", "kind": "styling", "face_finish": material["name"],
                             "quantity": {"value": round(span * FULLNESS * h / 1e6, 2), "unit": "m2", "basis": "estimate",
                                          "note": f"fabric at {FULLNESS} x fullness for a {round(span)} mm track; confirm with the maker"}}})
    return ops, warnings


def materials():
    return FINISHES["rug_wool"], FINISHES["curtain_linen"], FINISHES["black_metal"]


# --- table-top styling (vases with branches, book stacks, bowls): placed by room type, never on top of each other ---

def _vase_node(h, r, ceramic, branch):
    """A bottle vase (turned, closed solid) with five bare branches, 1.6-2.2 x its height."""
    prof = [(0, 0), (r * .55, 0), (r, h * .35), (r * .9, h * .7), (r * .4, h * .93), (r * .36, h), (r * .27, h), (r * .27, h * .9), (0, h * .9)]
    kids = [P.node("Branch", [(g.frustum((0, 0, 0), (dx, dy, bl), 3.2, 1.2, 6), True)], at=(0, 0, h * .85), role="branch", material=branch,
                   k=P.key("branch", dx, dy, bl)) for dx, dy, bl in ((70, 20, 380), (-90, 40, 460), (30, -80, 330), (-40, -60, 420), (110, -30, 300))]
    from .furniture.lib_core import soft_profile
    return P.node("Vase with branches", [(g.lathe(soft_profile(prof, 4), 24), True)], children=kids, role="vase", material=ceramic, k=P.key("vase", h, r))


def _books_node(mats, rot_each=(0, 7, -5)):
    """A stack of three hardback books, each a little turned."""
    kids, z = [], 0.0
    for (w, d, t), m, rt in zip(((250, 190, 28), (230, 170, 24), (200, 150, 20)), mats, rot_each):
        kids.append(P.node("Book", [(g.rounded_box(w, d, t, 2, 1), False)], at=(-w / 2, -d / 2, z), rot=rt, role="book", material=m,
                           k=P.key("book", w, d, t)))
        z += t
    return P.node("Books", children=kids, role="books")


def _bowl_node(r, h, mat):
    prof = [(0, 0), (r * .42, 0), (r, h), (r - 7, h), (r * .42 - 5, 8), (0, 8)]
    return P.node("Bowl", [(g.lathe(prof, 28), True)], role="bowl", material=mat, k=P.key("bowl", r, h))


def decor(kind, rects, tops, offset):
    """Styling objects for the room: rects {key: (x0, y0, x1, y1)} and tops {key: top height mm} of the placed furniture.
    Living: bowl + books on the coffee table, a vase with branches on the TV unit. Dining: a vase and bowl mid-table.
    Bedroom: books and a bowl on each bedside. Office: a vase on the bookcase top. Returns furniture ops."""
    cer, brn, bras = FINISHES["fabric_boucle"], FINISHES["walnut"], FINISHES["brass"]
    mats = [FINISHES["fabric_grey"], FINISHES["oak"], FINISHES["fabric_beige"]]
    out = []

    def put(node, name, key, fx=0.5, fy=0.5, dx=0.0, dy=0.0, rot=0):
        r = rects.get(key)
        if not r or key not in tops:
            return
        x = r[0] + (r[2] - r[0]) * fx + dx + offset[0]
        y = r[1] + (r[3] - r[1]) * fy + dy + offset[1]
        out.append({"op": "furniture", "tree": node, "name": name, "at": [round(x, 1), round(y, 1), round(tops[key], 1)], "rot": rot,
                    "tag": "AI Styling", "item": {"type": "part", "category": "Styling - Decor", "kind": "styling"}})
    if kind == "living":
        put(_bowl_node(130, 70, bras), "Bowl", "coffee_table", 0.3, 0.5)
        put(_books_node(mats), "Books", "coffee_table", 0.68, 0.5, rot=12)
        put(_vase_node(280, 70, cer, brn), "Vase with branches", "tv_unit", 0.12, 0.5)
        put(_books_node(mats[::-1]), "Books", "tv_unit", 0.85, 0.5)
    elif kind == "dining":
        put(_vase_node(240, 62, cer, brn), "Vase with branches", "dining_table", 0.5, 0.5)
        put(_bowl_node(120, 65, bras), "Bowl", "dining_table", 0.3, 0.5)
    elif kind == "bedroom":
        for i, key in enumerate(k for k in rects if k == "bedside"):
            pass
        put(_books_node(mats), "Books", "bedside", 0.5, 0.5, rot=-10)
    elif kind == "office":
        put(_vase_node(260, 64, cer, brn), "Vase with branches", "bookcase", 0.5, 0.5)
    return out


def wardrobe_contents(width, height, depth, hang_h=1250.0):
    """What a glass-fronted wardrobe shows inside (references 46, 53-56): a rail of hung garments, folded stacks on a
    shelf above and a pair of shoes at the floor. Local frame: x across, y front-to-back (front at 0), z up; sizes in mm."""
    tones = [FINISHES[k] for k in ("fabric_beige", "fabric_grey", "fabric_boucle", "walnut", "fabric_beige", "fabric_grey")]
    kids = []
    n = max(3, int((width - 100) // 70))
    for i in range(n):  # hung garments: thin soft boxes, a little different in length and tone
        L = hang_h - 220 - (i * 37 % 140)
        kids.append(P.node("Hung garment", [(g.rounded_box(48, 400, L, 8, 1, rz=0), True)], at=(50 + i * (width - 150) / max(1, n - 1), depth * 0.25, 1700 - 80 - L if height > 1800 else height * .7 - L),
                           role="clothes", material=tones[i % len(tones)], k=P.key("garment", L, i % len(tones))))
    top = height * 0.86
    for j in range(3):  # folded stacks on the upper shelf
        for s in range(4):
            kids.append(P.node("Folded", [(g.rounded_box(300, 330, 55, 6, 1), False)], at=(60 + j * 330, depth * 0.2, top + s * 58),
                               role="clothes", material=tones[(j + s) % len(tones)], k=P.key("folded", (j + s) % len(tones))))
    kids.append(P.node("Shoes", [(g.rounded_box(110, 300, 90, 25, 2), True)], at=(width * 0.3, depth * 0.3, 20), role="clothes",
                       material=FINISHES["black_metal"], k=P.key("shoe")))
    return P.node("Wardrobe contents", children=kids, role="clothes")
