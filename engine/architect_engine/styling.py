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
