"""Furniture library part A: bedroom, kids, living, dining. Real parts only (boards, solids, turned and upholstered
parts, casework carcasses); sizes in mm, India first."""

import copy
import math

from . import bed as BED
from . import geom as g
from . import parts as P
from . import table as TB
from .finishes import FINISHES
from .lib_core import (MIRROR, HANDLE_CH, LEG_NONE, LEG_OK, T, glass_door, framed_mirror, lib, outline, pedestal, register, stool)
from .spec import Spec
from .styles import style_values

C, L, I = "choice", "length", "int"
BED_FIELDS = [("headboard", "Headboard", C, ["panel", "upholstered", "curved", "none"]), ("headboard_height", "Headboard height", L, None)]
BED_ROLES = ["frame", "headboard", "mattress", "bedding", "legs"]


# ===================================================== BEDROOM ===========================================
@lib("dressing_table", "bedroom", "table", "Dressing table with mirror", "lib", "Bedroom",
     size={"width": (900, 1100, 1500), "depth": (400, 450, 550), "height": (1300, 1600, 1900)},
     fields=[("mirror", "Mirror shape", C, ["rect", "arch", "round"]), ("drawers", "Drawer unit", C, ["right", "left", "both", "none"]),
             ("leg_style", "Legs", C, LEG_OK), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["top", "legs", "carcass", "shutter", "hardware"])
def dressing_table(b, width, depth, height):
    W, D, H = width, depth, height
    top_m, leg_m, carc, front, metal = b.m("top", "walnut"), b.m("legs", "walnut"), b.m("carcass", "laminate_oak"), b.m("shutter", "laminate_oak"), b.m("hardware", "brass")
    ls, hs = b.choice("leg_style", LEG_OK, "tapered_round"), b.choice("handle_style", HANDLE_CH, "knob")
    where, shape = b.choice("drawers", ["right", "left", "both", "none"], "right"), b.choice("mirror", ["rect", "arch", "round"], "rect")
    th, tt, pw = 750, 30, min(380.0, W * 0.4)
    b.solid("Table top", (0, 0, th - tt), (W, D, tt), top_m, "table top")
    peds = [x for x, on in ((W - pw, where in ("right", "both")), (0.0, where in ("left", "both"))) if on]
    for i, x in enumerate(peds):
        pedestal(b, f"Drawer unit {i + 1}", x, 0, 0, pw, D, th - tt, 3, carc, front, metal, hs)
    for x in (35, W - 35):
        if not any(abs(x - (p + pw / 2)) < pw / 2 for p in peds):
            for y in (35, D - 35):
                b.leg(ls, th - tt, 45, (x, y), leg_m)
    b.solid("Back apron", (0, D - 22, th - tt - 80), (W, 22, 80), leg_m, "apron")
    mw, mh = (W * 0.8, H - th - 20) if shape != "round" else (W * 0.7, H - th - 20)
    framed_mirror(b, "Mirror", shape, (W - mw) / 2, D - 28, th + 20, mw, mh, 25, leg_m, FINISHES[MIRROR])


@lib("chest_tall", "bedroom", "storage", "Chest of drawers (tallboy)", "lib", "Bedroom",
     size={"width": (450, 600, 900), "depth": (380, 450, 550), "height": (1000, 1200, 1500), "drawers": (3, 5, 7)}, ints=("drawers",),
     fields=[("handle_style", "Handles", C, HANDLE_CH)], roles=["carcass", "shutter", "hardware"])
def chest_tall(b, width, depth, height, drawers):
    b.cab(width, height, depth, [{"type": "drawers", "drawers": drawers}], shutters=False, external_drawers=True, name="Chest of drawers",
          handle_style=b.choice("handle_style", HANDLE_CH, "knob"))


@lib("bed_bench", "bedroom", "chair", "Upholstered bed bench", "lib", "Bedroom",
     size={"width": (900, 1400, 1800), "depth": (350, 420, 500), "height": (400, 450, 520)},
     fields=[("base", "Base", C, ["legs", "plinth"]), ("leg_style", "Legs", C, LEG_OK)], roles=["fabric", "legs"])
def bed_bench(b, width, depth, height):
    W, D, H = width, depth, height
    fab, leg_m = b.m("fabric", "fabric_grey"), b.m("legs", "walnut")
    ls, base = b.choice("leg_style", LEG_OK, "tapered_round"), b.choice("base", ["legs", "plinth"], "legs")
    lh, ct = (130 if base == "legs" else 60), 70
    bh = H - lh - ct
    b.uph("Bench body", (W, D, bh), (0, 0, lh), fab, r=22)
    b.cushion("Seat cushion", (W - 24, D - 24, ct - 6), (12, 12, lh + bh), fab, r=18, welt=True)  # welt crown adds ~5 mm
    if base == "legs":
        for x in (50, W - 50):
            for y in (50, D - 50):
                b.leg(ls, lh, 45, (x, y), leg_m)
    else:
        b.solid("Plinth front", (30, 30, 0), (W - 60, 40, lh), leg_m, "plinth")
        b.solid("Plinth back", (30, D - 70, 0), (W - 60, 40, lh), leg_m, "plinth")
        b.solid("Plinth left", (30, 70, 0), (40, max(20.0, D - 140), lh), leg_m, "plinth")
        b.solid("Plinth right", (W - 70, 70, 0), (40, max(20.0, D - 140), lh), leg_m, "plinth")


@lib("wardrobe_sliding", "bedroom", "wardrobe", "Wardrobe (sliding doors)", "lib", "Bedroom",
     size={"width": (1200, 1800, 3000), "depth": (550, 600, 700), "height": (2100, 2400, 2700)},
     fields=[("doors", "Doors", I, None), ("door_style", "Doors", C, ["flat", "mirror", "framed_glass"])],
     roles=["carcass", "shutter", "hardware"])
def wardrobe_sliding(b, width, depth, height):
    W, D, H = width, depth, height
    n = int(b.num("doors", max(2, math.ceil(W / 1000)), 2, 6))
    front, metal, style = b.m("shutter", "laminate_grey"), b.m("hardware", "brushed_steel"), b.choice("door_style", ["flat", "mirror", "framed_glass"], "flat")
    pz = 100
    secs = [{"type": "hanging_drawers", "drawers": 2} if i % 2 == 0 else {"type": "shelves"} for i in range(n)]
    b.cab(W, H, D, secs, shutters=False, plinth=True, name="Wardrobe carcass", handle_style="none")
    b.solid("Top track", (0, -44, H - 30), (W, 44, 30), metal, "sliding track")
    b.solid("Bottom track", (0, -44, pz), (W, 44, 10), metal, "sliding track")
    ov = 50.0
    dw = (W + (n - 1) * ov) / n
    z0, hd = pz + 10, H - 30 - pz - 10 - 2
    for i in range(n):
        x, y = i * (dw - ov), -20.0 - 20.0 * (i % 2)
        if style == "framed_glass":
            glass_door(b, f"Sliding door {i + 1}", x, y, z0, dw, hd, metal, FINISHES["fluted_glass"])
        else:
            b.panel(f"Sliding door {i + 1}", (x, y, z0), (dw, 18, hd), FINISHES[MIRROR] if style == "mirror" else front, "shutter")
        pl = min(300.0, hd * 0.3)
        px = x + 20 if i == 0 else x + dw - 34
        b.solid(f"Door pull {i + 1}", (px, y - 10, z0 + hd / 2 - pl / 2), (14, 10, pl), metal, "handle")
    b.add(P.node("Sliding gear", role="hardware", bom=[P.hardware("Sliding door gear set (top track, bottom guide, rollers)", n, basis="estimate", note="rollers not modelled")]))


for _tid, _sz, _lbl in (("bed_single_storage", "single", "Single bed with storage"), ("bed_queen_storage", "queen", "Queen bed with storage"),
                        ("bed_king_storage", "king", "King bed with storage")):
    register(_tid, room="bedroom", cat="bed", label=_lbl, group="bed", room_label="Bedroom", gen=BED.bed,
             fixed={"size": _sz, "bed_type": "storage"}, fields=BED_FIELDS, roles=BED_ROLES,
             presets=[("Panel headboard", {"headboard": "panel"}), ("Upholstered headboard", {"headboard": "upholstered"}),
                      ("Curved headboard", {"headboard": "curved"})])


# ===================================================== KIDS ==============================================
@lib("bunk_bed", "bedroom", "bed", "Bunk bed with ladder", "lib", "Kids",
     size={"width": (950, 1050, 1150), "depth": (2000, 2100, 2200), "height": (1700, 1800, 1950)}, roles=["legs", "top", "mattress"])
def bunk_bed(b, width, depth, height):
    W, D, H = width, depth, height
    wood, deck, mat = b.m("legs", "oak"), b.m("top", "ply_raw"), b.m("mattress", "mattress")
    pt = 50
    for x in (0, W - pt):
        for y in (0, D - pt):
            b.solid("Post", (x, y, 0), (pt, pt, H), wood, "post")
    iw, idp = W - 2 * pt, D - 2 * pt
    for lvl, z in (("Lower", 300.0), ("Upper", H - 520.0)):
        for x in (pt, W - pt - 30):
            b.solid(f"{lvl} side rail", (x, pt, z), (30, idp, 140), wood, "rail")
        for y in (pt, D - pt - 30):
            b.solid(f"{lvl} end rail", (pt + 30, y, z), (iw - 60, 30, 140), wood, "rail")
        b.panel(f"{lvl} deck", (pt + 30, pt + 30, z + 90), (iw - 60, idp - 60, 18), deck)
        b.cushion(f"{lvl} mattress", (iw - 60, idp - 60, 150), (pt + 30, pt + 30, z + 108), mat, r=18, role="mattress")
    zt = H - 520.0
    for x in (pt, W - pt - 30):  # guard rails: top rail and a mid rail on both long sides of the upper bunk
        b.solid("Guard rail top", (x, pt, H - 70), (30, idp, 60), wood, "guard rail")
        b.solid("Guard rail mid", (x, pt, zt + 330), (30, idp, 50), wood, "guard rail")
    b.solid("Guard rail end", (pt + 30, D - pt - 30, H - 70), (iw - 60, 30, 60), wood, "guard rail")
    b.solid("Guard rail end mid", (pt + 30, D - pt - 30, zt + 330), (iw - 60, 30, 50), wood, "guard rail")
    cx = W / 2
    for x in (cx - 160, cx + 120):  # ladder against the foot end
        b.solid("Ladder stile", (x, -40, 0), (40, 40, H - 250), wood, "ladder")
    for k in range(5):
        z = 250 + k * (H - 600) / 4
        b.rod("Ladder rung", (cx - 140, -20, z), (cx + 140, -20, z), 16, wood, "ladder rung")


@lib("crib", "bedroom", "bed", "Baby crib", "lib", "Kids",
     size={"width": (650, 700, 760), "depth": (1250, 1320, 1450), "height": (900, 1000, 1100)},
     fields=[("end_style", "Ends", C, ["slats", "panel"])], roles=["legs", "top", "mattress"])
def crib(b, width, depth, height):
    W, D, H = width, depth, height
    wood, mat = b.m("legs", "oak"), b.m("mattress", "mattress")
    deck = b.m("top", "ply_raw")
    ends = b.choice("end_style", ["slats", "panel"], "slats")
    pt, sl = 40, 14
    for x in (0, W - pt):
        for y in (0, D - pt):
            b.solid("Post", (x, y, 0), (pt, pt, H), wood, "post")
    zb, zt, zs = 300.0, H - 60.0, 270.0
    hs = zt - zs
    for x in (5, W - 35):
        b.solid("Side top rail", (x, pt, zt), (30, D - 2 * pt, 30), wood, "rail")
        b.solid("Side bottom rail", (x, pt, zs - 30), (30, D - 2 * pt, 30), wood, "rail")
    for y in (5, D - 35):
        b.solid("End top rail", (pt, y, zt), (W - 2 * pt, 30, 30), wood, "rail")
        b.solid("End bottom rail", (pt, y, zs - 30), (W - 2 * pt, 30, 30), wood, "rail")
    n = int((D - 2 * pt) // 69)  # 55 mm clear between slats: under the 60 mm child-safety limit
    for x in (13, W - 27):
        for i in range(n):
            b.solid("Side slat", (x, pt + (D - 2 * pt) / n * (i + 0.5) - sl / 2, zs), (sl, sl, hs), wood, "slat")
    if ends == "panel":
        for y in (13, D - 31):
            b.panel("End panel", (pt, y, zs), (W - 2 * pt, 18, hs), wood)
    else:
        m = int((W - 2 * pt) // 69)
        for y in (13, D - 27):
            for i in range(m):
                b.solid("End slat", (pt + (W - 2 * pt) / m * (i + 0.5) - sl / 2, y, zs), (sl, sl, hs), wood, "slat")
    b.panel("Mattress base", (pt + 3, pt + 3, zb), (W - 2 * pt - 6, D - 2 * pt - 6, 18), deck)
    b.cushion("Cot mattress", (W - 2 * pt - 12, D - 2 * pt - 12, 100), (pt + 6, pt + 6, zb + 18), mat, r=12, role="mattress")


@lib("study_desk_kids", "study", "table", "Kids study desk with hutch", "lib", "Kids",
     size={"width": (900, 1100, 1400), "depth": (450, 550, 650), "height": (1100, 1300, 1500)},
     fields=[("handle_style", "Handles", C, HANDLE_CH)], roles=["top", "carcass", "shutter", "hardware"])
def study_desk_kids(b, width, depth, height):
    W, D, H = width, depth, height
    top_m, carc, front, metal = b.m("top", "oak"), b.m("carcass", "laminate_white"), b.m("shutter", "laminate_oak"), b.m("hardware", "chrome")
    hs = b.choice("handle_style", HANDLE_CH, "knob")
    th, tt, pw = 700.0, 28.0, 400.0
    b.solid("Desk top", (0, 0, th - tt), (W, D, tt), top_m, "table top")
    b.panel("Side panel", (0, 15, 0), (T, D - 30, th - tt), carc)
    pedestal(b, "Drawer unit", W - pw, 0, 0, pw, D, th - tt, 2, carc, front, metal, hs)
    b.panel("Modesty panel", (T, D - T - 10, 150), (W - pw - T, T, th - tt - 150), carc)
    hh, hd = H - th, min(D * 0.6, 300.0)
    b.panel("Hutch side L", (0, D - hd, th), (T, hd, hh), carc)
    b.panel("Hutch side R", (W - T, D - hd, th), (T, hd, hh), carc)
    b.panel("Hutch shelf", (T, D - hd, th + hh * 0.5), (W - 2 * T, hd, T), carc)
    b.panel("Hutch top", (T, D - hd, H - T), (W - 2 * T, hd, T), carc)
    b.panel("Hutch back", (T, D - 8, th), (W - 2 * T, 8, hh), carc)


@lib("toy_storage", "bedroom", "storage", "Toy storage unit with bins", "lib", "Kids",
     size={"width": (800, 1000, 1500), "depth": (300, 350, 450), "height": (500, 650, 900)}, roles=["carcass", "fabric"])
def toy_storage(b, width, depth, height):
    W, D, H = width, depth, height
    carc = b.m("carcass", "laminate_white")
    cols = max(2, round(W / 330))
    pz = 60.0
    b.panel("Plinth", (T, 30, 0), (W - 2 * T, T, pz), carc)
    b.panel("Side L", (0, 0, 0), (T, D, H), carc)
    b.panel("Side R", (W - T, 0, 0), (T, D, H), carc)
    b.panel("Bottom", (T, 0, pz), (W - 2 * T, D - 8, T), carc)
    b.panel("Top", (T, 0, H - T), (W - 2 * T, D - 8, T), carc)
    b.panel("Back", (T, D - 8, pz), (W - 2 * T, 8, H - pz), carc)
    rows = 2 if H >= 600 else 1
    cw = (W - 2 * T - (cols - 1) * T) / cols
    zr = (H - pz - T * (rows + 1)) / rows
    for r in range(1, rows):
        b.panel(f"Shelf {r}", (T, 0, pz + T + r * (zr + T) - T), (W - 2 * T, D - 8, T), carc)
    for c in range(1, cols):
        b.panel(f"Divider {c}", (T + c * cw + (c - 1) * T, 0, pz + T), (T, D - 8, H - pz - 2 * T), carc)
    tints = [b.m("fabric", "accent_terracotta"), FINISHES["accent_sage"], FINISHES["accent_ochre"]]
    for c in range(cols):
        x = T + c * (cw + T)
        for r in range(rows):
            if (c + r) % 2 == 0:
                b.solid(f"Toy bin {c + 1}-{r + 1}", (x + 6, 12, pz + T + r * (zr + T) + 4), (cw - 12, D - 40, zr - 8), tints[(c + r) % 3], "bin")


# ===================================================== LIVING ============================================
SOFA_LEG = LEG_NONE


def _sofa_common(b):
    lstyle = b.choice("leg_style", SOFA_LEG, "tapered_round")
    arm = b.choice("arm_style", ["track", "rounded", "none"], "track")
    cr = b.num("corner_radius", 40, 0, 120)
    lh = 0.0 if lstyle == "none" else b.num("leg_height", 130, 40, 300)
    return lstyle, arm, cr, lh


@lib("sofa_sectional", "living", "sofa", "Sectional sofa with chaise", "sofa", "Living",
     size={"width": (2400, 2900, 3800), "depth": (1500, 1700, 2100)},
     fields=[("side", "Chaise on", C, ["right", "left"]), ("seat_depth", "Seat depth", L, None), ("arm_style", "Arms", C, ["track", "rounded", "none"]),
             ("leg_style", "Legs", C, LEG_NONE)], roles=["fabric", "legs"])
def sofa_sectional(b, width, depth):
    W, D = width, depth
    fab, leg_m = b.m("fabric", "fabric_grey"), b.m("legs", "walnut")
    lstyle, arm, cr, lh = _sofa_common(b)
    sd = b.num("seat_depth", 950, 850, 1050)
    left = b.choice("side", ["right", "left"], "right") == "left"
    sd = min(sd, D - 400)

    def X(x, w):  # mirror for a left-hand chaise
        return W - x - w if left else x
    sh, ch, bt = 430.0, 900.0, 180.0
    bh = sh - 150 - lh  # base height under the cushions
    aw = 0.0 if arm == "none" else 150.0
    mainw = W - ch
    b.uph("Main base", (mainw, sd, bh), (X(0, mainw), D - sd, lh), fab, r=cr)
    b.uph("Chaise base", (ch, D, bh), (X(mainw, ch), 0, lh), fab, r=cr)
    b.uph("Back", (W, bt, sh + 130 - lh), (0, D - bt, lh), fab, r=cr, role="back")
    top = lh + bh
    if aw:
        b.uph("Arm - end", (aw, sd, sh + 190 - lh), (X(0, aw), D - sd, lh), fab, r=cr, role="arm")
        b.uph("Arm - chaise end", (aw, D - bt, sh + 190 - lh), (X(W - aw, aw), 0, lh), fab, r=cr, role="arm")
    n = max(2, round((mainw - aw) / 760))
    cw = (mainw - aw) / n
    for i in range(n):
        b.cushion(f"Seat cushion {i + 1}", (cw - 4, sd - bt, 150), (X(aw + i * cw + 2, cw - 4), D - sd, top), fab, r=cr * 0.5, role="seat cushion", welt=True)
    b.cushion("Chaise cushion", (ch - aw - 4, D - bt, 150), (X(mainw + 2, ch - aw - 4), 0, top), fab, r=cr * 0.5, role="seat cushion", welt=True)
    nb = n + 1
    bw = (W - 2 * aw) / nb
    for i in range(nb):
        b.cushion(f"Back cushion {i + 1}", (bw - 4, 170, 400), (X(aw + i * bw + 2, bw - 4), D - bt - 170, top + 150), fab, r=cr * 0.5, role="back cushion")
    if lstyle != "none":
        for px, py in ((60, D - sd + 60), (60, D - 60), (mainw - 60, D - 60), (mainw + 60, 60), (W - 60, 60), (W - 60, D - 60)):
            b.leg(lstyle, lh, 55, (X(px, 0), py), leg_m)


@lib("recliner", "living", "chair", "Recliner armchair", "sofa", "Living",
     size={"width": (750, 850, 950), "depth": (1000, 1100, 1250), "height": (950, 1050, 1150)},
     fields=[("position", "Position", C, ["reclined", "upright"]), ("leg_style", "Legs", C, LEG_NONE), ("arm_style", "Arms", C, ["track", "rounded", "none"])],
     roles=["fabric", "legs"])
def recliner(b, width, depth, height):
    W, D, H = width, depth, height
    fab, leg_m = b.m("fabric", "leather_tan"), b.m("legs", "walnut")
    lstyle, arm, cr, lh = _sofa_common(b)
    pos = b.choice("position", ["reclined", "upright"], "reclined")
    fr = 420.0  # room in front for the footrest
    aw = 0.0 if arm == "none" else 150.0
    sh = 450.0
    bd = D - fr
    bh = sh - 120 - lh
    b.uph("Base", (W - 2 * aw if aw else W, bd, bh), (aw, fr, lh), fab, r=cr)
    if aw:
        for x in (0, W - aw):
            b.uph("Arm", (aw, bd, 640 - lh), (x, fr, lh), fab, r=cr, role="arm")
    sw = W - 2 * aw
    ang = 25.0 if pos == "reclined" else 4.0
    back_t, back_h = 230.0, H - sh - 60
    drop = back_h * math.sin(math.radians(ang)) + back_t * (1 - math.cos(math.radians(ang)))
    yp = D - back_t * math.cos(math.radians(ang)) - back_h * math.sin(math.radians(ang)) - 4
    b.cushion("Seat cushion", (sw - 6, max(200.0, yp - fr + 80), 120), (aw + 3, fr, lh + bh), fab, r=cr * 0.5, role="seat cushion", welt=True)
    b.cushion("Back cushion", (sw - 6, back_t, back_h), (aw + 3, yp, sh), fab, r=cr * 0.5, tilt=-ang, role="back cushion")
    if pos == "reclined":
        b.cushion("Footrest", (sw - 40, fr + 40, 90), (aw + 20, 0, lh + bh - 20), fab, r=cr * 0.4, role="footrest")
    else:
        b.cushion("Footrest (folded)", (sw - 40, 90, 260), (aw + 20, fr - 90, lh + 20), fab, r=cr * 0.4, role="footrest")
    if lstyle != "none":
        for x in (60, W - 60):
            for y in (fr + 60, D - 60):
                b.leg(lstyle, lh, 50, (x, y), leg_m)


@lib("tv_wall_unit", "living", "storage", "TV wall unit with towers", "lib", "Living",
     size={"width": (2400, 3000, 4200), "depth": (300, 380, 450), "height": (1800, 2200, 2700)},
     fields=[("handle_style", "Handles", C, HANDLE_CH)], roles=["carcass", "shutter", "hardware", "top"])
def tv_wall_unit(b, width, depth, height):
    W, D, H = width, depth, height
    hs, top_m = b.choice("handle_style", HANDLE_CH, "profile"), b.m("top", "walnut_panel")
    tw = min(max(W * 0.17, 450.0), 700.0)
    cw, base_h, zf = W - 2 * tw, 420.0, 250.0
    for i, x in enumerate((0.0, W - tw)):
        b.cab(tw, 900, D, [{"type": "shelves", "shelves": 1}], at=(x, 0, 0), shutters=True, plinth=True, name=f"Tower {i + 1} base", handle_style=hs)
        b.cab(tw, H - 900, D, [{"type": "shelves", "shelves": 4}], at=(x, 0, 900), shutters=False, plinth=False, name=f"Tower {i + 1} shelves", handle_style=hs)
    b.cab(cw, base_h, D, [{"type": "drawers", "drawers": 1}, {"type": "open"}, {"type": "drawers", "drawers": 1}], at=(tw, 0, zf),
          shutters=False, external_drawers=True, plinth=False, name="TV base unit", handle_style=hs)
    zp = zf + base_h
    b.panel("TV wall panel", (tw, D - 18, zp), (cw, 18, H - zp - 18), top_m)
    b.panel("Pelmet", (tw, 0, H - 18), (cw, D, 18), top_m)
    b.solid("LED strip", (tw + 20, D - 18 - 12, H - 18 - 10), (cw - 40, 12, 8), FINISHES["led_emitter"], "light strip")


@lib("display_cabinet", "living", "storage", "Glass display cabinet", "lib", "Living",
     size={"width": (600, 900, 1500), "depth": (300, 380, 450), "height": (1500, 1900, 2200)},
     fields=[("glass", "Glass", C, ["clear", "fluted", "frosted"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware"])
def display_cabinet(b, width, depth, height):
    W, D, H = width, depth, height
    metal, hs = b.m("hardware", "brass"), b.choice("handle_style", HANDLE_CH, "bar")
    glass = FINISHES[{"clear": "clear_glass", "fluted": "fluted_glass", "frosted": "frosted_glass"}[b.choice("glass", ["clear", "fluted", "frosted"], "clear")]]
    h1 = 650.0
    b.cab(W, h1, D, [{"type": "shelves", "shelves": 1}], at=(0, 0, 0), shutters=True, plinth=True, name="Lower cupboard", handle_style=hs)
    ns = max(1, round(W / 600))
    b.cab(W, H - h1, D, [{"type": "shelves", "shelves": 3}] * ns, at=(0, 0, h1), shutters=False, plinth=False, name="Display carcass", handle_style="none")
    sw = W / ns
    hd = H - h1 - 4
    for i in range(ns):
        glass_door(b, f"Glass door {i + 1}", i * sw + 2, -18, h1 + 2, sw - 4, hd, metal, glass, hs, metal, left=(i % 2 == 0))


@lib("pouf", "living", "chair", "Pouf / ottoman", "sofa", "Living",
     size={"width": (350, 450, 650), "height": (330, 420, 500)},
     fields=[("shape", "Shape", C, ["round", "square"]), ("top", "Top", C, ["cushion", "tray"]), ("leg_style", "Legs", C, LEG_NONE)],
     roles=["fabric", "legs"])
def pouf(b, width, height):
    W, H = width, height
    fab, leg_m = b.m("fabric", "fabric_boucle"), b.m("legs", "walnut")
    lstyle = b.choice("leg_style", LEG_NONE, "none")
    shape, top = b.choice("shape", ["round", "square"], "round"), b.choice("top", ["cushion", "tray"], "cushion")
    cr = b.num("corner_radius", 40, 0, 120)
    lh = 0.0 if lstyle == "none" else 70.0
    tray = 22.0 if top == "tray" else 0.0
    bh = H - lh - tray
    r = W / 2
    if shape == "round":
        prof = [(0, lh), (r * .86, lh), (r * .97, lh + bh * .1), (r, lh + bh * .45), (r * .97, lh + bh * .85), (r * .78, lh + bh * .98), (r * .5, lh + bh), (0, lh + bh)]
        b.turn("Pouf body", prof, (r, r, 0), fab, "upholstered body", soft=4)
        zm = lh + bh * 0.45
        b.shell("Welt band", [(r - 8, zm - 7), (r, zm - 7), (r, zm + 7), (r - 8, zm + 7)], (r, r, 0), fab, "piping", seg=b.seg * 2)
        b.turn("Top button", [(0, 0), (22, 0), (22, 5), (0, 8)], (r, r, lh + bh - 8), fab, "button", seg=max(8, b.seg))
        if lstyle == "none":
            b.turn("Base ring", [(r * .7, 0), (r * .86, 0), (r * .86, 12), (r * .7, 12)], (r, r, 0), leg_m, "base ring", seg=b.seg * 2)
        if tray:
            b.turn("Tray top", [(0, 0), (r * .8, 0), (r * .8, tray), (0, tray)], (r, r, lh + bh), leg_m, "tray")
    else:
        b.uph("Pouf body", (W, W, bh - 30), (0, 0, lh), fab, r=max(10.0, cr * 0.6))
        b.cushion("Pouf seat pad", (W - 20, W - 20, 30), (10, 10, lh + bh - 30), fab, r=12, role="seat cushion")
        b.solid("Base trim", (W * .05, W * .05, lh), (W * .9, W * .9, 12), leg_m, "trim")
        b.turn("Top button", [(0, 0), (22, 0), (22, 5), (0, 8)], (W / 2, W / 2, lh + bh - 8 + 0), fab, "button", seg=max(8, b.seg))
        if tray:
            b.solid("Tray top", (W * .1, W * .1, lh + bh), (W * .8, W * .8, tray), leg_m, "tray")
    if lstyle != "none":
        for x in (W * .22, W * .78):
            for y in (W * .22, W * .78):
                b.leg(lstyle, lh, 40, (x, y), leg_m)


@lib("nesting_tables", "living", "table", "Nesting tables (set)", "lib", "Living",
     size={"width": (450, 550, 650), "depth": (650, 750, 900), "height": (450, 520, 600), "count": (2, 3, 4)}, ints=("count",),
     fields=[("shape", "Top shape", C, ["square", "round"]), ("leg_style", "Legs", C, LEG_OK)], roles=["top", "legs"])
def nesting_tables(b, width, depth, height, count):
    W, D, H = width, depth, height
    top_m, leg_m = b.m("top", "marble_white"), b.m("legs", "black_metal")
    ls, shape = b.choice("leg_style", LEG_OK, "metal_round"), b.choice("shape", ["square", "round"], "square")
    step = 130.0
    ld = D - (count - 1) * step
    tt = 25.0
    for i in range(count):
        s = 1 - 0.14 * i
        tw, td, th = W * s, ld * s, H * (1 - 0.09 * i)
        x, y = (W - tw) / 2, (count - 1 - i) * step + (ld - td) / 2 * 0.0
        if shape == "round":
            n = b.seg * 3
            pts = [(tw / 2 + tw / 2 * math.cos(2 * math.pi * k / n), td / 2 + td / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]
            b.mesh(f"Table {i + 1} top", g.extrude(pts, tt, "XY"), (x, y, th - tt), top_m, "table top", smooth=True)
        else:
            b.solid(f"Table {i + 1} top", (x, y, th - tt), (tw, td, tt), top_m, "table top")
        ins = 40.0 if shape == "square" else 0.17 * tw
        for lx in (x + ins, x + tw - ins):
            for ly in (y + ins, y + td - ins):
                b.leg(ls, th - tt, 26, (lx, ly), leg_m)


@lib("swing_jhula", "living", "chair", "Swing (jhula) with frame", "lib", "Living",
     size={"width": (1200, 1800, 2400), "depth": (900, 1200, 1600), "height": (2000, 2300, 2600)},
     roles=["legs", "top", "hardware", "fabric"])
def swing_jhula(b, width, depth, height):
    W, D, H = width, depth, height
    wood, seat_m, chain, fab = b.m("legs", "teak"), b.m("top", "teak"), b.m("hardware", "brass"), b.m("fabric", "fabric_beige")
    cy = D / 2
    for x in (0, W - 50):
        b.rod("Frame leg front", (x + 25, 32, 10), (x + 25, cy, H - 40), 25, wood, "frame leg", square=True)
        b.rod("Frame leg back", (x + 25, D - 32, 10), (x + 25, cy, H - 40), 25, wood, "frame leg", square=True)
        b.solid("Base rail", (x, 0, 0), (50, D, 40), wood, "base rail")
    b.solid("Top beam", (0, cy - 40, H - 80), (W, 80, 80), wood, "beam")
    sw, sdp = W - 500.0, 560.0
    sx, sy, sz = (W - sw) / 2, cy - sdp / 2, 450.0
    b.solid("Seat board", (sx, sy, sz), (sw, sdp, 40), seat_m, "seat")
    b.cushion("Seat cushion", (sw - 20, sdp - 120, 110), (sx + 10, sy + 10, sz + 40), fab, r=30, role="seat cushion", welt=True)
    for i in range(3):
        b.solid("Back slat", (sx, sy + sdp - 40, sz + 150 + i * 150), (sw, 30, 100), seat_m, "backrest")
    for x in (sx + 8, sx + sw - 38):
        b.solid("Back upright", (x, sy + sdp - 40, sz + 40), (30, 40, 480), seat_m, "backrest")
    for x in (sx + 20, sx + sw - 20):
        for y in (sy + 20, sy + sdp - 20):
            b.rod("Chain", (x, cy, H - 80), (x, y, sz + 40), 5, chain, "chain")


# ===================================================== DINING ============================================
def _dining_set(seats, heads, wr, dr, hr):
    @lib(f"dining_set_{seats}", "dining", "table", f"Dining set ({seats} seater)", "table", "Dining",
         size={"set_width": wr, "set_depth": dr},
         fields=[("leg_style", "Table legs", C, ["tapered_square", "tapered_round", "turned", "block", "pedestal"])],
         roles=["top", "legs", "frame", "fabric"])
    def gen(b, set_width, set_depth):
        spec = b.spec
        cspec = Spec("dining_chair", "Dining", {}, "india", None, spec.style, b.lod,
                     style_values=style_values("dining_chair", spec.style) if spec.style else {})
        chair, _ = TB.dining_chair(cspec, cspec.std, b.lod)
        from .catalog import tree_bounds
        clo, chi = tree_bounds(chair)
        sw, sd = chi[0] - clo[0], chi[1] - clo[1]
        for k, v in cspec.params.items():
            spec.params[f"chair_{k}"] = v
        tuck = 80.0
        pad = sd - tuck
        L = set_width - (2 * pad if heads else 0.0)
        Dt = set_depth - 2 * pad
        spec.user.update({"seats": seats, "shape": "rectangular", "length": L, "depth": Dt})
        tnode, _ = TB.dining_table(spec, spec.std, b.lod)
        px = pad if heads else 0.0
        tnode["at"] = [px, pad, 0]
        b.add(tnode)
        per = (seats - 2 * (1 if heads else 0)) // 2
        for i in range(per):
            xc = px + L * (i + 0.5) / per
            c = copy.deepcopy(chair)
            c["at"], c["rot"] = [xc + sw / 2, pad + tuck, 0], 180
            b.add(c)
            c = copy.deepcopy(chair)
            c["at"], c["rot"] = [xc - sw / 2, pad + Dt - tuck, 0], 0
            b.add(c)
        if heads:
            c = copy.deepcopy(chair)
            c["at"], c["rot"] = [px + tuck, pad + Dt / 2 - sw / 2, 0], 90
            b.add(c)
            c = copy.deepcopy(chair)
            c["at"], c["rot"] = [px + L - tuck, pad + Dt / 2 + sw / 2, 0], -90
            b.add(c)
    return gen


_dining_set(4, False, (1100, 1300, 1700), (1560, 1700, 1960), None)
_dining_set(6, True, (2200, 2450, 2900), (1560, 1700, 1960), None)
_dining_set(8, True, (2700, 3000, 3500), (1560, 1760, 1960), None)


@lib("crockery_unit", "dining", "storage", "Crockery unit with glass top", "lib", "Dining",
     size={"width": (900, 1200, 1800), "depth": (350, 420, 500), "height": (1800, 1950, 2200)},
     fields=[("handle_style", "Handles", C, HANDLE_CH)], roles=["carcass", "shutter", "hardware", "top"])
def crockery_unit(b, width, depth, height):
    W, D, H = width, depth, height
    hs, metal, top_m = b.choice("handle_style", HANDLE_CH, "bar"), b.m("hardware", "brass"), b.m("top", "quartz_white")
    h1, ct = 850.0, 30.0
    ns = max(1, round(W / 600))
    b.cab(W, h1, D, [{"type": "shelves", "shelves": 1}] * ns, at=(0, 0, 0), shutters=True, plinth=True, name="Lower cupboards", handle_style=hs)
    b.solid("Counter top", (0, -15, h1), (W, D + 15, ct), top_m, "countertop")
    du = D - 100.0
    zu = h1 + ct
    b.cab(W, H - zu, du, [{"type": "shelves", "shelves": 3}] * ns, at=(0, D - du, zu), shutters=False, plinth=False, name="Upper display", handle_style="none")
    sw = W / ns
    for i in range(ns):
        glass_door(b, f"Glass door {i + 1}", i * sw + 2, D - du - 18, zu + 2, sw - 4, H - zu - 4, metal, FINISHES["clear_glass"], hs, metal, left=(i % 2 == 0))


@lib("bar_counter", "dining", "table", "Bar counter with stools", "lib", "Dining",
     size={"width": (1200, 1800, 2600), "depth": (900, 950, 1100), "height": (1000, 1100, 1150), "stools": (0, 3, 4)}, ints=("stools",),
     fields=[("panel_style", "Front", C, ["flat", "fluted"]), ("leg_style", "Stool legs", C, LEG_OK)],
     roles=["carcass", "shutter", "top", "hardware", "legs", "fabric"])
def bar_counter(b, width, depth, height, stools):
    W, D, H = width, depth, height
    carc, front, top_m, metal, leg_m, fab = b.m("carcass", "laminate_white"), b.m("shutter", "walnut"), b.m("top", "marble_white"), b.m("hardware", "brass"), b.m("legs", "black_metal"), b.m("fabric", "leather_tan")
    ls, ps = b.choice("leg_style", LEG_OK, "metal_round"), b.choice("panel_style", ["flat", "fluted"], "fluted")
    bd, tt, pz = 500.0, 40.0, 80.0
    hb = H - tt
    b.panel("End panel L", (0, 0, 0), (T, bd, hb), carc)
    b.panel("End panel R", (W - T, 0, 0), (T, bd, hb), carc)
    b.panel("Back panel", (T, 0, pz), (W - 2 * T, 8, hb - pz), carc)
    b.panel("Base", (T, 0, pz), (W - 2 * T, bd, T), carc)
    for k, z in enumerate((pz + 380, pz + 700)):
        b.panel(f"Service shelf {k + 1}", (T, 8, z), (W - 2 * T, bd - 8 - 4, T), carc)
    b.panel("Plinth", (T, 40, 0), (W - 2 * T, T, pz), carc)
    if ps == "flat":
        b.panel("Guest side panel", (T, bd - T, pz), (W - 2 * T, T, hb - pz), front)
    else:
        n = int((W - 2 * T) // 60)
        sp = (W - 2 * T) / n
        b.panel("Guest side backing", (T, bd - 8, pz), (W - 2 * T, 8, hb - pz), carc)
        for i in range(n):
            b.solid("Flute", (T + sp * i + 5, bd - 8 - 22, pz), (sp - 10, 22, hb - pz), front, "fluting")
    b.solid("Counter top", (0, -10, hb), (W, 760.0 + 10, tt), top_m, "countertop")
    zf = 220.0
    yf = bd + 280
    b.rod("Foot rail", (T + 40, yf, zf), (W - T - 40, yf, zf), 22, metal, "foot rail")
    for x in (T + 40, W - T - 40):
        b.rod("Foot rail bracket", (x, bd, zf), (x, yf, zf), 12, metal, "foot rail bracket")
    sh = H - 400.0
    for i in range(stools):
        stool(b, f"Stool {i + 1}", W * (i + 0.5) / stools, D - 190, 380, sh, fab, leg_m, ls, "round")


@lib("bar_stool", "dining", "chair", "Bar stool", "lib", "Dining",
     size={"width": (330, 380, 450), "height": (600, 700, 800)},
     fields=[("seat", "Seat", C, ["round", "square"]), ("leg_style", "Legs", C, LEG_OK)], roles=["fabric", "legs"])
def bar_stool(b, width, height):
    fab, leg_m = b.m("fabric", "fabric_charcoal"), b.m("legs", "black_metal")
    stool(b, "Stool", width / 2, width / 2, width, height, fab, leg_m, b.choice("leg_style", LEG_OK, "metal_round"), b.choice("seat", ["round", "square"], "round"))
