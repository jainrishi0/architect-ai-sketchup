"""Beds: size from the standards preset (single/double/queen/king) or custom; frame rails, base board and
cleats, legs or storage box, headboard (panel / upholstered / curved), mattress, pillows and bedding."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES, resolve

TYPES = ("platform", "upholstered", "storage")
HEADBOARDS = ("panel", "upholstered", "curved", "none")


def bed(spec, std, lod):
    b = std["beds"]
    size = spec.choice("size", list(b["sizes_mm"]) + ["custom"], design="queen")
    std_w = None if size == "custom" else f"beds.sizes_mm.{size}.0"
    std_l = None if size == "custom" else f"beds.sizes_mm.{size}.1"
    mw = spec.number("mattress_width", std_w, lo=600, hi=2500)  # custom: must come from the user
    ml = spec.number("mattress_length", std_l, lo=1500, hi=2500)
    kind = spec.choice("bed_type", TYPES, design="platform")
    head = spec.choice("headboard", HEADBOARDS, design="upholstered")
    mt = spec.number("mattress_thickness", "beds.mattress_mm", lo=50, hi=400)
    top = spec.number("mattress_top_height", "beds.mattress_top_height_mm", lo=200, hi=900)
    hb_h = spec.number("headboard_height", "beds.headboard_height_mm", lo=0, hi=2000)
    gap = spec.number("frame_clearance", "beds.frame_clearance_mm", lo=0, hi=60)
    rail_t = spec.number("rail_thickness", design=25 if kind != "upholstered" else 60, lo=12, hi=120)
    hb_t = spec.number("headboard_thickness", design=60 if head in ("upholstered", "curved") else 25, lo=12, hi=200)
    leg_style = spec.choice("leg_style", P.LEG_STYLES, design="block" if kind == "platform" else "none")
    t = std["boards"]["carcass_mm"]
    mats = {"frame": resolve(spec, "frame", "walnut" if kind != "upholstered" else "fabric_grey"),
            "head": resolve(spec, "headboard", "fabric_grey" if head in ("upholstered", "curved") else "walnut"),
            "mattress": resolve(spec, "mattress", "mattress"), "bedding": resolve(spec, "bedding", "bedding_white"),
            "legs": resolve(spec, "legs", "walnut")}

    ply = {**FINISHES["ply_raw"], "bom": std["boards"]["carcass_material"]}
    W = mw + 2 * gap + 2 * rail_t
    L = ml + 2 * gap + 2 * rail_t + (hb_t if head != "none" else 0)
    hy = L - (hb_t if head != "none" else 0)  # headboard starts here (back of the bed is +y)
    deck = top - mt  # top of the base board the mattress sits on
    lip = 60  # rails stand above the deck so the mattress sits inside (typical)
    rail_top = deck + lip
    leg_h = 0 if leg_style == "none" else spec.number("leg_height", design=min(150, deck - 120), lo=40, hi=deck)
    rail_bot = leg_h if kind != "storage" else 0
    kids = []

    rail = (lambda name, size, at, e: P.board(name, size, at, mats["frame"], 0 if size[0] < size[1] else 1, e)) \
        if kind != "upholstered" else None
    rh = rail_top - rail_bot
    for part, dims, at in (("Side rail - left", (rail_t, hy, rh), (0, 0, rail_bot)),
                           ("Side rail - right", (rail_t, hy, rh), (W - rail_t, 0, rail_bot)),
                           ("Foot rail", (W - 2 * rail_t, rail_t, rh), (rail_t, 0, rail_bot)),
                           ("Head rail", (W - 2 * rail_t, rail_t, rh), (rail_t, hy - rail_t, rail_bot))):
        if kind == "upholstered":
            kids.append(P.upholstered(part, *dims, 12, lod, mats["frame"], at, role="rail"))
        else:
            kids.append(rail(part, dims, at, ("y",) if dims[0] < dims[1] else ("x",)))
    # base board on cleats (shared definition for both cleats)
    inner_w, inner_l = W - 2 * rail_t, hy - 2 * rail_t
    kids.append(P.board("Base board", (inner_w, inner_l, t), (rail_t, rail_t, deck - t), ply, 2,
                        note="may be split in two for sheet size"))
    for x in (rail_t, W - rail_t - 40):
        kids.append(P.board("Cleat", (40, inner_l, 40), (x, rail_t, deck - t - 40), {**FINISHES["ply_raw"], "bom": "Solid wood batten"}, 2))
    if kind == "storage":
        kids.append(P.board("Storage base", (inner_w, inner_l, t), (rail_t, rail_t, 0), ply, 2))
        kids[-1]["bom"].append(P.hardware("Gas lift pair (bed storage)", 1))
        kids[-1]["bom"].append(P.hardware("Bed storage hinge pair", 1))
        spec.assume("Storage lid: base board on gas lifts; lift capacity to match mattress weight (confirm)")
    elif leg_style != "none":
        for x in (rail_t / 2 + 30, W - rail_t / 2 - 30):
            for y in (rail_t / 2 + 30, hy - rail_t / 2 - 30):
                kids.append(P.leg(leg_style, leg_h, 70, (x, y, 0), lod, mats["legs"]))
        if W > 1400:
            kids.append(P.leg(leg_style, leg_h, 70, (W / 2, hy / 2, 0), lod, mats["legs"]))
            kids[-1]["name"] = "Centre support leg"
    if head != "none":
        hb_w = W
        if head == "curved":
            # arc through both shoulders (80 % of the height) peaking at the full headboard height
            seg = {1: 4, 2: 12, 3: 24}[lod]
            hs = hb_h * 0.8
            sag, half = hb_h - hs, hb_w / 2
            R = (half ** 2 + sag ** 2) / (2 * sag)
            a = math.degrees(math.atan2(hs - (hb_h - R), half))
            arc = g.arc_points(half, hb_h - R, R, a, 180 - a, seg)
            m = g.extrude([(0, 0), (hb_w, 0)] + arc, hb_t, "XZ")
            kids.append(P.node("Headboard - curved", [(m, False)], at=(0, hy, 0), role="headboard", material=mats["head"],
                               bom=[{"type": "fabric", "part": "Headboard", "area_m2": round(g.area(m) / 1e6 * 1.2, 2), "basis": "estimate"}]))
        elif head == "upholstered":
            kids.append(P.upholstered("Headboard - upholstered", hb_w, hb_t, hb_h, 30, lod, mats["head"], (0, hy, 0), role="headboard"))
        else:
            kids.append(P.board("Headboard - panel", (hb_w, hb_t, hb_h), (0, hy, 0), mats["head"], 1, ("x", "z", "z")))
        spec.assume("Headboard fixed to the head rail with bed fittings or bolts (typical; confirm)")
    kids.append(P.node("Bed fittings", bom=[P.hardware("Bed fitting / bolt set", 4, basis="estimate")], role="hardware"))

    # mattress, pillows, bedding sit on the deck inside the rails
    kids.append(P.cushion("Mattress", mw, ml, mt, 40, lod, mats["mattress"], (rail_t + gap, rail_t + gap, deck), rz=30,
                          role="mattress"))
    kids[-1]["bom"] = [{"type": "item", "item": f"Mattress {round(mw)} x {round(ml)} x {round(mt)} mm", "qty": 1, "basis": "fabrication"}]
    n_p = 1 if mw < 1100 else 2
    pw = min(650, (mw - 60) / n_p - 20)
    for i in range(n_p):
        x = rail_t + gap + 30 + i * (mw - 60) / n_p + 10
        kids.append(P.cushion(f"Pillow {i + 1}", pw, 400, 140, 70, lod, mats["bedding"], (x, hy - rail_t - gap - 430, top - 5),
                              rz=60, tilt=-12, role="pillow"))
        kids[-1]["bom"] = [{"type": "item", "item": "Pillow", "qty": 1, "basis": "fabrication"}]
    duvet_l = ml * 0.72
    kids.append(P.cushion("Duvet", mw + 60, duvet_l, 45, 22, lod, mats["bedding"], (rail_t + gap - 30, rail_t + gap - 20, top - 5),
                          rz=20, role="bedding"))
    kids[-1]["bom"] = [{"type": "item", "item": "Duvet / bedspread", "qty": 1, "basis": "fabrication"}]
    for side, x in (("left", rail_t + gap - 30), ("right", rail_t + gap + mw + 30 - 25)):
        kids.append(P.cushion(f"Duvet drape - {side}", 25, duvet_l, 230, 10, lod, mats["bedding"], (x, rail_t + gap - 20, top - 230),
                              role="bedding"))
        kids[-1]["bom"] = []
    name = f"{size.capitalize()} bed - {kind}"
    return P.node(name, children=kids, role="bed"), (W, L)
