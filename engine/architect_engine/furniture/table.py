"""Dining tables (rectangular / round / oval, sized by seating) and dining chairs (raked back posts, seat rails,
stretchers, upholstered or wooden seat, upholstered / slatted back). Solid-wood members are scheduled with
cut sizes; species and joinery are assumptions until you confirm them."""

import math

from . import geom as g
from . import parts as P
from .finishes import resolve

SHAPES = ("rectangular", "round", "oval")
WOOD = "Solid wood (species to confirm)"


def _member(name, size, at, mat, axis):
    """Solid-wood member: scheduled like a board (cut size, qty) with thickness = smallest dimension."""
    return P.board(name, size, at, {**mat, "bom": WOOD}, axis, role="frame member")


def dining_table(spec, std, lod):
    d = std["dining"]
    seats = int(spec.number("seats", design=6, lo=2, hi=16))
    shape = spec.choice("shape", SHAPES, design="rectangular")
    per = d["width_per_person_mm"]
    if shape == "round":
        dia = spec.number("diameter", design=max(900, round(seats * per / math.pi / 50) * 50), lo=600, hi=2400,
                          note="design rule: seats x width per person / pi")
        L = D = dia
    else:
        L = spec.number("length", design=max(1000, math.ceil(seats / 2) * per), lo=800, hi=4000,
                        note="design rule: seats per side x width per person")
        D = spec.number("depth", "dining.table_depth_mm", lo=600, hi=1400)
    H = spec.number("height", "dining.table_height_mm", lo=600, hi=1100)
    tt = spec.number("top_thickness", "dining.top_mm", lo=12, hi=80)
    leg_style = spec.choice("leg_style", ("tapered_square", "tapered_round", "turned", "block", "pedestal"),
                            design="pedestal" if shape == "round" else "tapered_square")
    top_m, leg_m = resolve(spec, "top", "walnut"), resolve(spec, "legs", "walnut")
    seg = {1: 16, 2: 48, 3: 96}[lod]
    kids = []
    if shape == "rectangular":
        top = g.rounded_box(L, D, tt, 8, P.SEGMENTS[lod], rz=4)
    else:
        prof = [((L / 2) + (L / 2) * math.cos(2 * math.pi * k / seg), (D / 2) + (D / 2) * math.sin(2 * math.pi * k / seg))
                for k in range(seg)]
        top = g.extrude(prof, tt, "XY")
    kids.append(P.node("Table top", [(top, shape != "rectangular")], at=(0, 0, H - tt), role="table top", material=top_m,
                       bom=[{"type": "board", "part": "Table top", "material": top_m["name"], "thickness_mm": tt,
                             "length_mm": L, "width_mm": D, "qty": 1, "basis": "fabrication",
                             "edge_band_visible_m": 0, "edge_band_hidden_m": 0,
                             "note": "solid wood or veneered board with solid edge (to confirm); round/oval cut from this blank"}]))
    spec.assume("Top: solid wood or veneered plywood with solid-wood edge (to confirm)")
    leg_h = H - tt
    if leg_style == "pedestal":
        col = g.lathe([(L * 0.2, 0), (L * 0.2, 30), (60, 70), (55, leg_h - 120), (90, leg_h - 40), (L * 0.14, leg_h)], P.ROUND_SEG[lod] * 2)
        kids.append(P.node("Pedestal base", [(col, True)], at=(L / 2, D / 2, 0), role="leg", material=leg_m,
                           bom=[{"type": "item", "item": "Turned pedestal base", "qty": 1, "basis": "fabrication"}]))
        spec.assume("Pedestal fixed to the top with a steel spider plate (typical; confirm)")
    else:
        inset, ls = 60, 70
        ax = 0.5 * math.sqrt(2) if shape != "rectangular" else 0  # legs inside an ellipse/circle
        pts = [(inset, inset), (L - inset, inset), (inset, D - inset), (L - inset, D - inset)] if shape == "rectangular" else \
              [(L / 2 + s * (L / 2 - 2 * inset) * ax, D / 2 + t * (D / 2 - 2 * inset) * ax) for s in (-1, 1) for t in (-1, 1)]
        for x, y in pts:
            kids.append(P.leg(leg_style, leg_h, ls, (x, y, 0), lod, leg_m))
        if shape == "rectangular" and lod >= 2:
            ah = std["dining"]["apron_mm"]
            e = inset + ls / 2  # aprons run between the leg faces (shoulders); tenons, if used, are cut into the legs
            for name, size, at in (("Apron - front", (L - 2 * e, 22, ah), (e, inset - 11, leg_h - ah)),
                                   ("Apron - back", (L - 2 * e, 22, ah), (e, D - inset - 11, leg_h - ah)),
                                   ("Apron - left", (22, D - 2 * e, ah), (inset - 11, e, leg_h - ah)),
                                   ("Apron - right", (22, D - 2 * e, ah), (L - inset - 11, e, leg_h - ah))):
                kids.append(_member(name, size, at, leg_m, 1 if size[1] == 22 else 0))
                kids[-1]["bom"][0]["note"] = "shoulder-to-shoulder length; add 2 x tenon length if mortise-and-tenon"
            kids.append(P.node("Corner brackets", role="hardware", bom=[P.hardware("Leg corner bracket with hanger bolt", 4, basis="estimate", note="not modelled")]))
        spec.assume("Joinery: mortise-and-tenon legs to aprons, or corner brackets (to confirm)")
    return P.node(f"Dining table ({seats} seats, {shape})", children=kids, role="dining table"), (L, D)


def dining_chair(spec, std, lod):
    d = std["dining"]
    sh = spec.number("seat_height", "dining.chair_seat_height_mm", lo=300, hi=700)
    sw = spec.number("seat_width", "dining.chair_seat_width_mm", lo=350, hi=700)
    sd = spec.number("seat_depth", "dining.chair_seat_depth_mm", lo=350, hi=650)
    H = spec.number("height", "dining.chair_height_mm", lo=650, hi=1300)
    rake = spec.number("back_rake", design=8, lo=0, hi=20, note="degrees")
    seat_type = spec.choice("seat", ("upholstered", "wood"), design="upholstered")
    back_type = spec.choice("back", ("upholstered", "slats"), design="upholstered")
    leg_style = spec.choice("leg_style", ("tapered_square", "tapered_round", "turned", "block"), design="tapered_square")
    wood, fabric = resolve(spec, "frame", "walnut"), resolve(spec, "fabric", "fabric_beige")
    # leg section, seat thickness; legs and rails stop at the underside of the seat (22 mm solid or 45 mm upholstered)
    ls, st = 38, (45 if seat_type == "upholstered" else 22)
    lean = (H - sh) * math.tan(math.radians(rake))
    kids = []
    for x in (ls / 2, sw - ls / 2):  # front legs
        kids.append(P.leg(leg_style, sh - st, ls, (x, ls / 2, 0), lod, wood))
    for x in (ls / 2, sw - ls / 2):  # back legs run up to the top of the back, raked backwards above the seat
        post = g.frustum((0, 0, 0), (0, lean, H - sh + st), ls / 2, ls / 2 * 0.8, square=True)
        low = g.frustum((0, 0, 0), (0, 0, sh - st), ls / 2 * 0.85, ls / 2, square=True)
        kids.append(P.node("Back leg", [(low, False), (g.translate(post, 0, 0, sh - st), False)], at=(x, sd - ls / 2, 0),
                           role="leg", material=wood, k=P.key("chairbackleg", sh, H, rake, ls),
                           bom=[{"type": "board", "part": "Back leg", "material": WOOD, "thickness_mm": ls, "length_mm": round(H + 20),
                                 "width_mm": ls + 30, "qty": 1, "basis": "fabrication", "edge_band_visible_m": 0,
                                 "edge_band_hidden_m": 0, "note": "blank sized for the rake"}]))
    rz = sh - st - 70
    for name, size, at, ax in (("Seat rail - front", (sw - 2 * ls, 20, 70), (ls, ls / 2 - 10, rz), 1),
                               ("Seat rail - back", (sw - 2 * ls, 20, 70), (ls, sd - ls / 2 - 10, rz), 1),
                               ("Seat rail - left", (20, sd - 2 * ls, 70), (ls / 2 - 10, ls, rz), 0),
                               ("Seat rail - right", (20, sd - 2 * ls, 70), (sw - ls / 2 - 10, ls, rz), 0)):
        kids.append(_member(name, size, at, wood, ax))
    if lod >= 2:
        for name, x in (("Stretcher - left", ls / 2 - 10), ("Stretcher - right", sw - ls / 2 - 10)):
            kids.append(_member(name, (20, sd - 2 * ls, 30), (x, ls, 150), wood, 0))
    if seat_type == "upholstered":
        kids.append(P.cushion("Seat", sw - 6, sd - 10, st, 18, lod, fabric, (3, 0, sh - st), rz=14, role="seat"))
        spec.assume("Upholstered seat: 12 mm ply pad with 40 mm foam (typical; confirm)")
    else:  # solid seat notched around the back legs (40 mm deep, leg-width notches at the back corners)
        nd = 40
        seat = g.extrude([(0, 0), (sw, 0), (sw, sd - nd), (sw - ls, sd - nd), (sw - ls, sd), (ls, sd), (ls, sd - nd), (0, sd - nd)], 22, "XY")
        kids.append(P.node("Seat", [(seat, False)], at=(0, 0, sh - 22), role="seat", material=wood, k=P.key("chairseat", sw, sd, ls),
                           bom=[{"type": "board", "part": "Seat", "material": WOOD, "thickness_mm": 22, "length_mm": sw, "width_mm": sd,
                                 "qty": 1, "basis": "fabrication", "edge_band_visible_m": 0, "edge_band_hidden_m": 0,
                                 "note": f"blank; notched {round(ls)} x {nd} mm around each back leg"}]))

    def post_y(z):  # centre line of the raked back legs at height z
        return sd - ls / 2 + lean * max(0.0, z - (sh - st)) / (H - sh + st)

    back_h = (H - sh) * 0.55
    bz = sh + (H - sh) * 0.4
    if back_type == "upholstered":
        # the pad is screwed through a back rail joined to both back legs
        kids.append(_member("Back rail", (sw - 2 * ls, 20, 40), (ls, post_y(bz - 20) - 10, bz - 40), wood, 1))
        kids.append(P.cushion("Back pad", sw - 2 * ls - 4, 40, back_h, 14, lod, fabric,
                              (ls + 2, sd - ls / 2 - 20 + lean * 0.4 / 1.0 * ((bz - sh) / (H - sh)), bz), rz=14, tilt=-rake, role="back"))
    else:
        top_y = sd - ls / 2 - 10 + lean * (H - sh - 60) / (H - sh)
        kids.append(_member("Back top rail", (sw - 2 * ls, 20, 60), (ls, top_y, H - 60), wood, 1))
        zb, zt = sh + 60, H - 60  # slats run from the lower back rail (top face) to the top rail (bottom face)
        kids.append(_member("Back lower rail", (sw - 2 * ls, 20, 50), (ls, post_y(zb - 25) - 10, zb - 50), wood, 1))
        yb, yt = post_y(zb - 25) - 6, top_y + 4  # slat 12 mm thick, centred on each rail
        prof = [(yb, zb), (yb + 12, zb), (yt + 12, zt), (yt, zt)]  # raked parallelogram: flat ends seat on the rails
        n = 3
        for k in range(n):
            x = ls + (sw - 2 * ls) * (k + 1) / (n + 1) - 15
            m = g.extrude(prof, 30, "YZ")
            kids.append(P.node(f"Back slat {k + 1}", [(m, False)], at=(x, 0, 0), role="frame member", material=wood,
                               k=P.key("chairslat", prof),
                               bom=[{"type": "board", "part": "Back slat", "material": WOOD, "thickness_mm": 12,
                                     "length_mm": round(math.hypot(zt - zb, yt - yb) + 20), "width_mm": 30, "qty": 1,
                                     "basis": "fabrication", "edge_band_visible_m": 0, "edge_band_hidden_m": 0,
                                     "note": "cut length incl. 2 x 10 mm tenons into the rails"}]))
    spec.assume("Joinery: mortise-and-tenon or dowelled rails, glued (typical for solid-wood chairs; confirm)")
    return P.node("Dining chair", children=kids, role="dining chair"), (sw, sd)
