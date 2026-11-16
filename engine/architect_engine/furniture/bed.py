"""Beds: size from the standards preset (single/double/queen/king) or custom; frame rails, base board and
cleats, legs or storage box, headboard (panel / upholstered / curved), mattress, pillows and bedding."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES, resolve

TYPES = ("platform", "upholstered", "storage", "shelf_platform")
HEADBOARDS = ("panel", "upholstered", "curved", "wing", "shell", "cloud", "panelled", "none")
SEG_ARC = {1: 3, 2: 6, 3: 10}  # duvet edge-roll segments per LOD


def duvet(mw, length, drop, dt, th, seg):
    """Duvet cross-section (x across the bed, z from the mattress top) extruded along the bed (y): a th-thick layer on
    the mattress (resting 5 mm into its soft top, as before), rolling over both edges with radius 40 and hanging
    `drop` below the top as a dt-thick skirt just outside the mattress (x -dt-1 .. -1 and mw+1 .. mw+dt+1)."""
    r = 40.0
    x0, x1, zt, zi = -dt - 1, mw + dt + 1, th - 5, -5.0
    left = g.arc_points(x0 + r, zt - r, r, 180, 90, seg)  # outer roll, left: from the side up to the top
    right = g.arc_points(x1 - r, zt - r, r, 90, 0, seg)
    prof = ([(x0, -drop)] + left + right + [(x1, -drop), (mw + 1, -drop), (mw + 1, zi), (-1, zi), (-1, -drop)])
    return g.extrude(prof, length, "XZ")


def bed(spec, std, lod):
    b = std["beds"]
    size = spec.choice("size", list(b["sizes_mm"]) + ["custom"], design="queen")
    std_w = None if size == "custom" else f"beds.sizes_mm.{size}.0"
    std_l = None if size == "custom" else f"beds.sizes_mm.{size}.1"
    mw = spec.number("mattress_width", std_w, lo=600, hi=2500)  # custom: must come from the user
    ml = spec.number("mattress_length", std_l, lo=1500, hi=2500)
    kind = spec.choice("bed_type", TYPES, design="platform")
    shelves = kind == "shelf_platform"  # a platform bed with a shelf each side of the head (built round the platform)
    kind = "platform" if shelves else kind
    head = spec.choice("headboard", HEADBOARDS, design="upholstered")
    mt = spec.number("mattress_thickness", "beds.mattress_mm", lo=50, hi=400)
    top = spec.number("mattress_top_height", "beds.mattress_top_height_mm", lo=200, hi=900)
    hb_h = spec.number("headboard_height", "beds.headboard_height_mm", lo=0, hi=2000)
    gap = spec.number("frame_clearance", "beds.frame_clearance_mm", lo=0, hi=60)
    soft_head = head in ("upholstered", "curved", "wing", "shell", "cloud")
    # board rails / panel headboard: the preset heavy board (25 mm); upholstered parts: frame envelope (design rule)
    rail_t = spec.number("rail_thickness", None if kind == "upholstered" else "boards.heavy_mm", design=60, lo=12, hi=120)
    hb_t = spec.number("headboard_thickness", None if soft_head else "boards.heavy_mm", design=130 if head in ("wing", "shell", "cloud") else 60, lo=12, hi=200)
    heavy = std["boards"]["heavy_material"]
    leg_style = spec.choice("leg_style", P.LEG_STYLES, design="block" if kind == "platform" else "none")
    t = std["boards"]["carcass_mm"]
    mats = {"frame": resolve(spec, "frame", "walnut" if kind != "upholstered" else "fabric_grey"),
            "head": resolve(spec, "headboard", "fabric_grey" if head in ("upholstered", "curved") else "walnut"),
            "mattress": resolve(spec, "mattress", "mattress"), "bedding": resolve(spec, "bedding", "bedding_white"),
            "legs": resolve(spec, "legs", "walnut"), "throw": resolve(spec, "throw", "fabric_grey")}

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

    rail = (lambda name, size, at, e: P.board(name, size, at, mats["frame"], 0 if size[0] < size[1] else 1, e, bom_material=heavy)) \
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
    batten = {**FINISHES["ply_raw"], "bom": "Solid wood batten"}
    sheet = std["boards"]["sheet_mm"]
    if inner_w > max(sheet):
        raise ValueError(f"bed base {inner_w:.0f} mm wide is wider than one {max(sheet)} mm sheet; use a narrower size")
    # a base larger than one sheet is cut in equal pieces along the length; each joint lands on a cross batten
    n_pc = max(1, math.ceil(inner_l / (min(sheet) if inner_w > min(sheet) else max(sheet))))
    pl = inner_l / n_pc
    for k in range(n_pc):
        kids.append(P.board("Base board" if n_pc == 1 else f"Base board {k + 1} of {n_pc}", (inner_w, pl, t),
                            (rail_t, rail_t + k * pl, deck - t), ply, 2,
                            note=None if n_pc == 1 else "butt joint over a cross batten; screwed to cleats and batten"))
    for x in (rail_t, W - rail_t - 40):
        kids.append(P.board("Cleat", (40, inner_l, 40), (x, rail_t, deck - t - 40), batten, 2))
    for k in range(1, n_pc):  # 80 mm wide batten centred under each joint, spanning cleat to cleat
        kids.append(P.board(f"Cross batten {k}", (inner_w - 80, 80, 40), (rail_t + 40, rail_t + k * pl - 40, deck - t - 40), batten, 2,
                            note="carries the base board joint; screwed into the cleats"))
    if kind == "storage":
        for k in range(n_pc):
            kids.append(P.board("Storage base" if n_pc == 1 else f"Storage base {k + 1} of {n_pc}", (inner_w, pl, t),
                                (rail_t, rail_t + k * pl, 0), ply, 2,
                                note=None if n_pc == 1 else "butt joint on the floor; screwed to the rails"))
        # gas-lift struts (modelled): lower bracket on the storage base near the head, upper bracket under the lid,
        # running beside the cleats and stopping short of the cross battens
        seg = P.ROUND_SEG[lod]
        y_lo = hy - rail_t - 140
        y_hi = (rail_t + (n_pc - 1) * pl + 100) if n_pc > 1 else hy / 2
        z_lo, z_hi = t + 30, deck - t - 30
        for side, x in (("left", rail_t + 40 + 25), ("right", W - rail_t - 40 - 25)):
            strut = g.frustum((x, y_lo, z_lo), (x, y_hi, z_hi), 11, 11, seg)
            lo_b = g.box(x - 20, y_lo - 25, t, x + 20, y_lo + 25, z_lo - 11)
            hi_b = g.box(x - 20, y_hi - 25, z_hi + 11, x + 20, y_hi + 25, deck - t)
            kids.append(P.node(f"Gas lift - {side}", [(lo_b, False), (strut, True), (hi_b, False)], role="hardware",
                               material=FINISHES["black_metal"]))
        kids[-1]["bom"].append(P.hardware("Gas lift pair (bed storage)", 1, modelled=True))
        kids[-1]["bom"].append(P.hardware("Bed storage hinge pair", 1, note="not modelled; at the head end of the lid"))
        spec.assume("Storage lid: base board on gas lifts; lift capacity to match mattress weight (confirm)")
    elif leg_style != "none":
        for x in (rail_t / 2 + 30, W - rail_t / 2 - 30):
            for y in (rail_t / 2 + 30, hy - rail_t / 2 - 30):
                kids.append(P.leg(leg_style, leg_h, 70, (x, y, 0), lod, mats["legs"]))
        if W > 1400:  # the centre leg reaches the underside of the base: the cross batten, or the base board
            under = deck - t - (40 if n_pc > 1 else 0)
            kids.append(P.leg(leg_style, under, 70, (W / 2, rail_t + pl if n_pc > 1 else hy / 2, 0), lod, mats["legs"]))
            kids[-1]["name"] = "Centre support leg"
    if head != "none":
        hb_w = W
        if head == "curved":
            # arc through both shoulders (80 % of the height) peaking at the full headboard height
            seg = {1: 6, 2: 32, 3: 64}[lod]
            hs = hb_h * 0.8
            sag, half = hb_h - hs, hb_w / 2
            R = (half ** 2 + sag ** 2) / (2 * sag)
            a = math.degrees(math.atan2(hs - (hb_h - R), half))
            arc = g.arc_points(half, hb_h - R, R, a, 180 - a, seg)
            m = g.extrude([(0, 0), (hb_w, 0)] + arc, hb_t, "XZ")
            # smooth: the arc segments render as one curved face
            kids.append(P.node("Headboard - curved", [(m, True)], at=(0, hy, 0), role="headboard", material=mats["head"],
                               bom=[{"type": "fabric", "part": "Headboard", "area_m2": round(g.area(m) / 1e6 * 1.2, 2), "basis": "estimate"}]))
        elif head == "upholstered":
            # channel tufting (L3, REVIEWS F): vertical padded flutes about 200 mm wide on a backing board, the
            # professional headboard detail; LOD 1 keeps the single padded block
            if lod >= 2:
                n_ch = max(3, round(hb_w / 200))
                cw = hb_w / n_ch
                chans = [P.cushion(f"Channel {k + 1}", cw - 4, hb_t - 18, hb_h - 4, min(cw / 2 - 2, 70), lod, mats["head"],
                                   (k * cw + 2, 0, 2), rz=45, role="headboard channel") for k in range(n_ch)]
                back = P.board("Headboard backing", (hb_w, 18, hb_h), (0, hb_t - 18, 0), mats["head"], 1, (), bom_material=heavy)
                kids.append(P.node("Headboard - channel tufted", children=[back] + chans, at=(0, hy, 0), role="headboard"))
            else:
                kids.append(P.upholstered("Headboard - upholstered", hb_w, hb_t, hb_h, 30, lod, mats["head"], (0, hy, 0), role="headboard"))
        elif head in ("wing", "shell"):  # padded back with returns that wrap forward round the pillows
            ret = min(700.0 if head == "shell" else 420.0, hy - 200)
            kids.append(P.upholstered("Headboard - back", hb_w, hb_t, hb_h, 60, lod, mats["head"], (0, hy, 0), role="headboard"))
            rh = hb_h * (0.8 if head == "shell" else 1.0)
            for side, x in (("left", 0.0), ("right", hb_w - hb_t)):
                kids.append(P.upholstered(f"Headboard return - {side}", hb_t, ret + hb_t, rh, 60, lod, mats["head"], (x, hy - ret, 0), role="headboard"))
        elif head == "cloud":  # one soft pillowed slab, the rounded top of a cloud bed
            kids.append(P.cushion("Headboard - cloud", hb_w, hb_t, hb_h, min(hb_t / 2 - 1, 65), lod, mats["head"], (0, hy, 0), rz=min(hb_h / 2 - 1, 220), role="headboard"))
        elif head == "panelled":  # a board with three raised, moulded panels
            kids.append(P.board("Headboard - panel", (hb_w, hb_t, hb_h), (0, hy, 0), mats["head"], 1, ("x", "z", "z"), bom_material=heavy))
            pw = (hb_w - 4 * 70) / 3
            for k in range(3):
                kids.append(P.board(f"Raised panel {k + 1}", (pw, 14, hb_h * 0.7), (70 + k * (pw + 70), hy - 14, hb_h * 0.15), mats["frame"], 1))
        else:
            kids.append(P.board("Headboard - panel", (hb_w, hb_t, hb_h), (0, hy, 0), mats["head"], 1, ("x", "z", "z"), bom_material=heavy))
        spec.assume("Headboard fixed to the head rail with bed fittings or bolts (typical; confirm)")
    kids.append(P.node("Bed fittings", bom=[P.hardware("Bed fitting / bolt set", 4, basis="estimate", note="not modelled")], role="hardware"))

    # mattress, pillows, bedding sit on the deck inside the rails
    kids.append(P.cushion("Mattress", mw, ml, mt, 40, lod, mats["mattress"], (rail_t + gap, rail_t + gap, deck), rz=30,
                          role="mattress", welt=True))
    kids[-1]["bom"] = [{"type": "item", "item": f"Mattress {round(mw)} x {round(ml)} x {round(mt)} mm", "qty": 1, "basis": "fabrication"}]
    n_p = 1 if mw < 1100 else 2
    pw = min(650, (mw - 60) / n_p - 20)
    y_head = hy - rail_t - gap  # the pillows lean on the headboard
    for i in range(n_p):  # back row: two tall standard pillows leaning back
        x = rail_t + gap + 30 + i * (mw - 60) / n_p + 10
        kids.append(P.cushion(f"Pillow {i + 1}", pw, 400, 140, 70, lod, mats["bedding"], (x, y_head - 430, top - 5),
                              rz=60, tilt=-12, role="pillow"))
        kids[-1]["bom"] = [{"type": "item", "item": "Pillow", "qty": 1, "basis": "fabrication"}]
    if lod >= 2 and mw >= 1100:  # layered: a smaller sleeping-pillow row in front and a lumbar cushion
        fw = pw * 0.78
        for i in range(n_p):
            x = rail_t + gap + 30 + i * (mw - 60) / n_p + 10 + (pw - fw) / 2
            kids.append(P.cushion(f"Front pillow {i + 1}", fw, 330, 100, 55, lod, mats["bedding"], (x, y_head - 640, top + 30),
                                  rz=45, tilt=-6, role="pillow"))
            kids[-1]["bom"] = [{"type": "item", "item": "Front pillow", "qty": 1, "basis": "fabrication"}]
        lw = min(560.0, mw * 0.4)
        kids.append(P.cushion("Lumbar cushion", lw, 200, 110, 50, lod, mats["bedding"],
                              (rail_t + gap + (mw - lw) / 2, y_head - 820, top + 38), rz=48, tilt=-4, role="pillow"))
        kids[-1]["bom"] = [{"type": "item", "item": "Lumbar cushion", "qty": 1, "basis": "fabrication"}]
    # Duvet (milestone A, closes D11): ONE soft piece that lies on the mattress, rolls over both long edges and hangs in
    # the mattress-to-rail gap (never through the rails); same envelope as the earlier slab + side drapes.
    duvet_l = ml * 0.72
    drop = min(230, top - deck - 10)
    dt = max(4.0, min(12.0, gap - 2))
    kids.append(P.node("Duvet", [(duvet(mw, duvet_l, drop, dt, 45, SEG_ARC[lod]), True)], at=(rail_t + gap, rail_t + gap - 20, top),
                       role="bedding", material=mats["bedding"], k=P.key("duvet", mw, duvet_l, drop, dt, lod),
                       bom=[{"type": "item", "item": "Duvet / bedspread", "qty": 1, "basis": "fabrication"}]))
    if lod >= 2:  # turned-down duvet roll at the pillow end, and a throw folded across the foot (soft shapes, not a slab)
        zt = top + 45 - 5
        yf = rail_t + gap - 20 + duvet_l
        roll = g.frustum((rail_t + gap - dt, yf, zt - 12), (rail_t + gap + mw + dt, yf, zt - 12), 52, 52, P.ROUND_SEG[lod] * 2)
        kids.append(P.node("Duvet fold", [(roll, True)], role="bedding", material=mats["bedding"],
                           bom=[{"type": "item", "item": "Duvet turn-down", "qty": 1, "basis": "fabrication"}]))
        tw = mw + 2 * dt
        kids.append(P.cushion("Throw", tw, 480, 18, 7, lod, mats["throw"], (rail_t + gap - dt, rail_t + gap + 180, zt + 2),
                              rz=8, role="throw"))
        kids[-1]["bom"] = [{"type": "item", "item": "Throw (folded)", "qty": 1, "basis": "fabrication"}]
    name = f"{size.capitalize()} bed - {kind}"
    if shelves:  # shelf at each side of the head: an extra sd on both sides, below the mattress top
        sd, sl = 380.0, 650.0
        inner = P.node("Bed", children=kids, at=(sd, 0, 0), role="bed")
        side = []
        for x in (0.0, sd + W):
            side.append(P.board("Side shelf", (sd, sl, 30), (x, hy - sl, top - 150), mats["frame"], 2, ("x",)))
            side.append(P.board("Shelf apron", (sd, 24, 90), (x, hy - sl, top - 240), mats["frame"], 1))
        return P.node(name, children=[inner] + side, role="bed"), (W + 2 * sd, L)
    return P.node(name, children=kids, role="bed"), (W, L)
