"""Dining tables (rectangular / round / oval, sized by seating) and dining chairs (raked back posts, seat rails,
stretchers, upholstered or wooden seat, upholstered / slatted back). Solid-wood members are scheduled with
cut sizes; species and joinery are assumptions until you confirm them."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES, resolve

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
    leg_style = spec.choice("leg_style", ("tapered_square", "tapered_round", "turned", "block", "pedestal", "drum"),
                            design="pedestal" if shape == "round" else "tapered_square")
    top_m, leg_m = resolve(spec, "top", "walnut"), resolve(spec, "legs", "walnut")
    seg = {1: 16, 2: 48, 3: 96}[lod]
    kids = []
    if shape == "rectangular":
        top = g.rounded_box(L, D, tt, 8, P.SEGMENTS[lod], rz=4)
    elif shape == "oval":  # soft capsule top with an eased (rounded) edge, as on designer dining tables
        top = g.rounded_box(L, D, tt, D * 0.48, 10 if lod >= 2 else 4, rz=tt * 0.42)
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
    if leg_style == "drum":  # fluted drum base on a brass plinth ring (reference: oval table on a carved drum)
        dw, dd = max(300.0, L * 0.4), max(260.0, D * 0.52)
        r_ = dd / 2 * 0.98
        hh = leg_h - 24
        body = g.rounded_box(dw, dd, hh, r_, 8, rz=0)
        ox, oy = (L - dw) / 2, (D - dd) / 2
        kids.append(P.node("Drum base", [(body, True)], at=(ox, oy, 24), role="leg", material=leg_m,
                           bom=[{"type": "item", "item": "Drum pedestal base", "qty": 1, "basis": "fabrication"}]))
        kids.append(P.node("Brass plinth", [(g.rounded_box(dw + 30, dd + 30, 24, (dd + 30) / 2 * 0.98, 8, rz=0), True)],
                           at=(ox - 15, oy - 15, 0), role="plinth", material=FINISHES["brass"]))
        if lod >= 2:  # flutes: a row of half-round ribs around the drum
            pts = g.rounded_rect(dw, dd, r_, 6)
            fl = g.frustum((0, 0, 0), (0, 0, hh - 50), 11, 11, 6)
            for i, (px, py) in enumerate(pts):
                kids.append(P.node("Flute", [(fl, True)], at=(ox + px, oy + py, 40), role="flute", material=leg_m,
                                   k=P.key("flute", hh)))
        spec.assume("Drum base: veneered MDF ribs on a steel frame, brass plinth (typical; confirm)")
    elif leg_style == "pedestal":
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


TABLE_LEGS = ("tapered_square", "tapered_round", "turned", "block", "metal_round")


def _legs(spec):
    leg = spec.get("leg_style", design="tapered_square")
    return "tapered_round" if leg == "pedestal" else spec.choice("leg_style", TABLE_LEGS) if leg not in TABLE_LEGS else leg


def _framed_table(spec, lod, kids, L, D, H, tt, top_m, leg_m, ls, inset, apron_h, front_apron=True):
    """Top + four legs + aprons between the leg faces (the shared frame of desks and coffee tables)."""
    kids.append(P.node("Top", [(g.rounded_box(L, D, tt, 6, P.SEGMENTS[lod], rz=3), False)], at=(0, 0, H - tt), role="table top",
                       material=top_m, k=P.key("ttop", L, D, tt),
                       bom=[{"type": "board", "part": "Top", "material": top_m["name"], "thickness_mm": tt, "length_mm": L, "width_mm": D,
                             "qty": 1, "basis": "fabrication", "edge_band_visible_m": round(2 * (L + D) / 1000, 3), "edge_band_hidden_m": 0,
                             "note": "veneered board with solid / banded edge (to confirm)"}]))
    leg_h = H - tt
    style = _legs(spec)
    for x, y in ((inset, inset), (L - inset, inset), (inset, D - inset), (L - inset, D - inset)):
        kids.append(P.leg(style, leg_h, ls, (x, y, 0), lod, leg_m))
    e = inset + ls / 2
    rails = [("Apron - back", (L - 2 * e, 20, apron_h), (e, D - inset - 10, leg_h - apron_h)),
             ("Apron - left", (20, D - 2 * e, apron_h), (inset - 10, e, leg_h - apron_h)),
             ("Apron - right", (20, D - 2 * e, apron_h), (L - inset - 10, e, leg_h - apron_h))]
    if front_apron:
        rails.insert(0, ("Apron - front", (L - 2 * e, 20, apron_h), (e, inset - 10, leg_h - apron_h)))
    for name, size, at in rails:
        kids.append(_member(name, size, at, leg_m, 1 if size[1] == 20 else 0))
    kids.append(P.node("Corner brackets", role="hardware", bom=[P.hardware("Leg corner bracket with hanger bolt", 4, basis="estimate", note="not modelled")]))
    spec.assume("Joinery: legs to aprons with corner brackets or mortise-and-tenon (to confirm)")
    return leg_h, e


def desk(spec, std, lod):
    """Writing / study desk: veneered top, four legs, back and side aprons (open knee space at the front) and a
    shallow pencil drawer hung under the top on wooden runners."""
    L = spec.number("width", design=1200, lo=700, hi=2400)
    D = spec.number("depth", design=600, lo=400, hi=900)
    H = spec.number("height", design=750, lo=650, hi=900, note="EN 527 seated work height range")
    tt = 25.0
    top_m, leg_m = resolve(spec, "top", "walnut"), resolve(spec, "legs", "walnut")
    kids = []
    leg_h, e = _framed_table(spec, lod, kids, L, D, H, tt, top_m, leg_m, 45, 40, 80, front_apron=False)
    if lod >= 2 and L >= 900:  # pencil drawer: front, box sides / back / bottom, two runners screwed under the top
        dw, dd, dh = min(500, L * 0.45), D - 2 * e - 60, 60
        x0, z0 = (L - dw) / 2, leg_h - dh - 8
        kids += [P.board("Drawer front", (dw, 18, dh), (x0, e - 30, z0), top_m, 1, ("x", "x", "z", "z")),
                 P.board("Drawer side L", (12, dd, dh - 10), (x0 + 15, e - 12, z0 + 5), leg_m, 0),
                 P.board("Drawer side R", (12, dd, dh - 10), (x0 + dw - 27, e - 12, z0 + 5), leg_m, 0),
                 P.board("Drawer back", (dw - 54, 12, dh - 16), (x0 + 27, e - 12 + dd - 12, z0 + 11), leg_m, 1),
                 P.board("Drawer bottom", (dw - 54, dd - 12, 6), (x0 + 27, e - 12, z0 + 5), leg_m, 2)]
        for side, x in (("L", x0 + 3), ("R", x0 + dw - 15)):
            kids.append(_member(f"Drawer runner {side}", (12, dd, 20), (x, e - 12, leg_h - 20), leg_m, 0))
        kids.append(P.handle("knob", 30, lod, resolve(spec, "hardware", "brass"), (L / 2, e - 30, z0 + dh / 2)))
    return P.node(f"Desk {round(L)} mm", children=kids, role="desk"), (L, D)


def coffee_table(spec, std, lod):
    """Coffee table: top, four legs, aprons and a lower shelf resting on two side rails."""
    L = spec.number("length", design=1100, lo=500, hi=2000)
    D = spec.number("depth", design=600, lo=400, hi=1200)
    H = spec.number("height", design=420, lo=300, hi=550)
    tt = 30.0
    top_m, leg_m = resolve(spec, "top", "walnut"), resolve(spec, "legs", "walnut")
    kids = []
    _, e = _framed_table(spec, lod, kids, L, D, H, tt, top_m, leg_m, 45, 40, 60)
    if lod >= 2:
        zs = 110
        for name, x in (("Shelf rail - left", 30), ("Shelf rail - right", L - 50)):
            kids.append(_member(name, (20, D - 2 * e, 30), (x, e, zs - 30), leg_m, 0))
        kids.append(P.board("Lower shelf", (L - 60, D - 2 * e, 18), (30, e, zs), top_m, 2, ("x", "x")))  # rests on both rails
    return P.node(f"Coffee table {round(L)} mm", children=kids, role="coffee table"), (L, D)


def office_chair(spec, std, lod):
    """Task chair: five-star base with twin-wheel casters, gas lift, padded seat and back on a back support, armrests.
    Front faces -y. Mechanism and gas-lift class are bought-in parts (scheduled, not designed)."""
    sh = spec.number("seat_height", design=470, lo=380, hi=560, note="mid-range of a gas lift")
    sw, sd = spec.number("seat_width", design=480, lo=400, hi=560), spec.number("seat_depth", design=460, lo=380, hi=520)
    H = spec.number("height", design=980, lo=800, hi=1250)
    frame, fabric = resolve(spec, "frame", "black_metal"), resolve(spec, "fabric", "fabric_charcoal")
    # the style's leg language sets the star base: slim metal legs -> polished, block -> black, wood legs -> aluminium
    base_style = spec.get("leg_style", design="metal_round")
    base = FINISHES[{"metal_round": "chrome", "block": "black_metal"}.get(base_style, "aluminium")]
    seg = P.ROUND_SEG[lod]
    R, cr = 320.0, 25.0  # star radius to the caster axle, caster radius
    cx, cy = sw / 2, sd / 2  # chair centre in plan
    kids = []
    # arms run from the hub (z 90) down to the caster sockets (z 75); everything meets face to face, nothing overlaps
    tip = 75.0
    arms = [g.frustum((0, 0, 90), (R * math.sin(math.radians(a)), -R * math.cos(math.radians(a)), tip), 22, 14, seg) for a in range(0, 360, 72)]
    hub = g.frustum((0, 0, 55), (0, 0, 120), 45, 40, seg)
    kids.append(P.node("Star base", [(hub, True)] + [(m, True) for m in arms], at=(cx, cy, 0), role="base", material=base,
                       k=P.key("star", R, lod), bom=[P.hardware("Five-star base 640 mm (nylon / aluminium)", 1, modelled=True)]))
    for k, a in enumerate(range(0, 360, 72)):
        x, y = R * math.sin(math.radians(a)), -R * math.cos(math.radians(a))
        wheel = g.frustum((-14, 0, cr), (14, 0, cr), cr, cr, seg)
        stem = g.frustum((0, 0, cr), (0, 0, tip - 14), 6, 6, seg)  # up to the underside of the arm tip
        kids.append(P.node(f"Caster {k + 1}", [(wheel, True), (stem, True)], at=(cx + x, cy + y, 0), rot=a, role="caster", material=frame,
                           k=P.key("caster", cr, lod)))
    kids[-1]["bom"] = [P.hardware("Twin-wheel caster 50 mm", 5, modelled=True)]
    kids.append(P.node("Gas lift", [(g.frustum((0, 0, 120), (0, 0, sh - 90), 25, 25, seg), True)], at=(cx, cy, 0), role="gas lift",
                       material=FINISHES["chrome"], k=P.key("gas", sh), bom=[P.hardware("Gas lift class 4", 1, modelled=True)]))
    kids.append(P.node("Seat mechanism", [(g.box(-110, -110, 0, 110, 110, 30), False)], at=(cx, cy, sh - 90), role="mechanism", material=frame,
                       k=P.key("mech"), bom=[P.hardware("Synchro tilt mechanism", 1, modelled=True)]))
    kids.append(P.cushion("Seat", sw, sd, 70, 30, lod, fabric, (0, 0, sh - 60), rz=24, role="seat"))
    bt, bh = 60.0, H - sh - 120
    by = sd + 12  # back pad front face, just behind the seat
    # back support: a flat steel spine from the mechanism, under the seat, then up behind the (6 degree raked) back pad
    sy = by + bt + 18
    spine = g.extrude([(cy + 110, sh - 90), (sy + 12, sh - 90), (sy + 12, sh + 200), (sy, sh + 200), (sy, sh - 75), (cy + 110, sh - 75)],
                      60, "YZ")
    kids.append(P.node("Back support", [(spine, False)], at=(cx - 30, 0, 0), role="back support", material=frame, k=P.key("spine", sd, sh)))
    kids.append(P.cushion("Back", sw - 20, bt, bh, 28, lod, fabric, (10, by, sh + 90), rz=24, tilt=-6, role="back"))
    kids[-1]["bom"] = [{"type": "item", "item": "Back pad (foam on moulded shell)", "qty": 1, "basis": "estimate"}]
    for side, x in (("left", -45), ("right", sw + 5)):  # posts stand clear of the seat sides
        post = g.extrude([(0, 0), (24, 0), (24, 250), (0, 250)], 40, "YZ")
        pad = g.rounded_box(60, 240, 28, 10, P.SEGMENTS[lod], rz=8)
        kids.append(P.node(f"Armrest - {side}", [(g.translate(post, 0, sd / 2 - 20, sh - 40), False),
                                                  (g.translate(pad, -10, sd / 2 - 120, sh + 210), True)],
                           at=(x, 0, 0), role="armrest", material=frame, k=P.key("arm", sd, sh)))
    spec.assume("Mechanism, gas lift, base and casters are bought-in parts to a recognised office-chair standard (confirm supplier)")
    from .catalog import tree_bounds  # imported here: catalog imports this module

    root = P.node("Office chair", children=kids, role="office chair")
    lo, hi = tree_bounds(root)
    return root, (hi[0] - lo[0], hi[1] - lo[1])


def dining_chair(spec, std, lod):
    d = std["dining"]
    sh = spec.number("seat_height", "dining.chair_seat_height_mm", lo=300, hi=700)
    sw = spec.number("seat_width", "dining.chair_seat_width_mm", lo=350, hi=700)
    sd = spec.number("seat_depth", "dining.chair_seat_depth_mm", lo=350, hi=650)
    H = spec.number("height", "dining.chair_height_mm", lo=650, hi=1300)
    rake = spec.number("back_rake", design=8, lo=0, hi=20, note="degrees")
    seat_type = spec.choice("seat", ("upholstered", "wood"), design="upholstered")
    back_type = spec.choice("back", ("upholstered", "slats", "bolster", "tub"), design="upholstered")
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
        kids.append(P.cushion("Seat", sw - 6, sd - 10, st, 30, lod, fabric, (3, 0, sh - st), rz=18, role="seat", welt=True))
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
        kids.append(P.cushion("Back pad", sw - 2 * ls - 4, 40, back_h, 19, lod, fabric,
                              (ls + 2, sd - ls / 2 - 20 + lean * 0.4 / 1.0 * ((bz - sh) / (H - sh)), bz), rz=14, tilt=-rake, role="back"))
    elif back_type == "bolster":  # a padded roll across the posts (the reference bolster-back dining chair)
        zb = H - 95
        roll = g.frustum((ls, post_y(zb) - 48, zb), (sw - ls, post_y(zb) - 48, zb), 60, 60, P.ROUND_SEG[lod] * 2)
        kids.append(P.node("Bolster back", [(roll, True)], role="back", material=fabric, k=P.key("bolster", sw, ls, H),
                           bom=[{"type": "fabric", "part": "Bolster back", "area_m2": round(g.area(roll) / 1e6 * 1.25, 3), "basis": "estimate"}]))
        kids.append(_member("Back rail", (sw - 2 * ls, 20, 40), (ls, post_y(zb - 60) - 10, zb - 90), wood, 1))
    elif back_type == "tub":  # a wrap-around padded back, curved in plan (tub / barrel chair)
        ro = sw * 0.5
        cx, cy = sw / 2, sd - ls / 2 - ro
        poly = g.arc_points(cx, cy, ro, 18, 162, 14 if lod >= 2 else 6) + g.arc_points(cx, cy, ro - 55, 162, 18, 14 if lod >= 2 else 6)
        hz = (H - sh) * 0.68
        band = g.translate(g.extrude(poly, hz, "XY"), 0, 0, sh + 70)
        kids.append(P.node("Tub back", [(band, True)], role="back", material=fabric, k=P.key("tub", sw, sd, H),
                           bom=[{"type": "fabric", "part": "Tub back", "area_m2": round(g.area(band) / 1e6 * 1.25, 3), "basis": "estimate"}]))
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
