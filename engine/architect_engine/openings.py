"""Doors and windows as component trees in WALL-LOCAL coordinates: x along the wall, y = 0 outside face,
y = t inside face, z up from the floor. The opening is x0..x1 and z0..z1 (z0 = floor for doors, = sill top for
windows). Every part touches what carries it: frame on the sill or floor, sashes on the frame, shutter on hinges.
Hardware lines say whether they are modelled. Sizes come from the standards preset ("architecture") and are
typical values, not manufacturer data.

Materials are configurable per call (`mats`: door_frame, door_shutter, door_hardware, threshold, window_frame,
glass, sill, mesh); anything not given keeps the A1 default. Door swings are drawn as plan symbols (edges on the
floor, tag "AI Plan Symbols"), not as solids."""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

TYPES = {"door": ("flush", "panelled", "glazed", "double", "sliding", "pivot", "bifold"),
         "window": ("sliding", "casement", "fixed", "awning", "hopper", "tilt_turn", "double_hung", "french", "louvred")}
WOOD = "Solid wood (species to confirm)"
DEFAULT_MATS = {"door_frame": "teak", "door_shutter": "laminate_oak", "door_hardware": "brass", "threshold": "granite_black",
                "glass": "clear_glass", "sill": "granite_black", "mesh": "mesh_grey"}
WINDOW_FRAME = {"sliding": "aluminium", "casement": "teak", "fixed": "aluminium", "awning": "aluminium", "hopper": "aluminium",
                "tilt_turn": "aluminium", "double_hung": "teak", "french": "teak", "louvred": "aluminium"}
LOUVRE = {"blade": 100, "t": 6, "pitch": 90, "closed_deg": 75, "open_deg": 15}  # glass blades, closed near upright


def _mat(mats, key, default=None):
    return FINISHES[(mats or {}).get(key) or default or DEFAULT_MATS[key]]


def _members(name, meshes, role, material, bom=(), labels=None):
    """Members that touch face-to-face must be separate components: in one SketchUp definition their touching faces
    would merge and the part would no longer be a closed solid."""
    kids = [P.node(labels[k] if labels else f"{name} {k + 1}", [(m, False)], role=role, material=material)
            for k, m in enumerate(meshes)]
    return P.node(name, children=kids, role=role, bom=bom)


def _frame(name, x0, x1, z0, z1, y0, y1, face, mat, bom_mat):
    """Rectangular frame: head and sill/bottom run full width, jambs between them (butt joints, no overlap)."""
    meshes = [g.box(x0, y0, z0, x1, y1, z0 + face), g.box(x0, y0, z1 - face, x1, y1, z1),
              g.box(x0, y0, z0 + face, x0 + face, y1, z1 - face), g.box(x1 - face, y0, z0 + face, x1, y1, z1 - face)]
    w, h, d = x1 - x0, z1 - z0, y1 - y0
    bom = [{"type": "board", "part": f"{name} - head / bottom", "material": bom_mat, "thickness_mm": round(min(face, d), 1),
            "length_mm": round(w, 1), "width_mm": round(max(face, d), 1), "qty": 2, "basis": "fabrication",
            "edge_band_visible_m": 0, "edge_band_hidden_m": 0, "note": "section face x depth"},
           {"type": "board", "part": f"{name} - jamb", "material": bom_mat, "thickness_mm": round(min(face, d), 1),
            "length_mm": round(h - 2 * face, 1), "width_mm": round(max(face, d), 1), "qty": 2, "basis": "fabrication",
            "edge_band_visible_m": 0, "edge_band_hidden_m": 0}]
    return _members(name, meshes, "frame", mat, bom, ["Bottom", "Head", "Jamb left", "Jamb right"])


def _sash(name, x0, x1, z0, z1, y0, y1, face, mat, glass_mm, glass_mat, infill="glass"):
    """Sash: 4 members plus a pane (glass or insect mesh) in the middle of the sash depth, touching the members."""
    yc = (y0 + y1) / 2
    pw, ph = x1 - x0 - 2 * face, z1 - z0 - 2 * face
    pane = g.box(x0 + face, yc - glass_mm / 2, z0 + face, x1 - face, yc + glass_mm / 2, z1 - face)
    what = f"Clear float glass {round(pw)} x {round(ph)} x {glass_mm:g} mm" if infill == "glass" else \
        f"Insect mesh (SS / fibreglass) {round(pw)} x {round(ph)} mm"
    pane = P.node("Glass" if infill == "glass" else "Mesh", [(pane, False)], role=infill, material=glass_mat,
                  bom=[{"type": "item", "item": what, "qty": 1, "basis": "fabrication"}])
    if infill == "glass":  # glazing gasket: calculated from the pane perimeter, not modelled
        pane["bom"].append({"type": "item", "item": "EPDM glazing gasket (m)", "qty": round(2 * (pw + ph) / 1000 * 2, 2),
                            "basis": "calculated", "note": "pane perimeter x 2 faces; not modelled"})
    f = _frame(name, x0, x1, z0, z1, y0, y1, face, mat, "Sash section")
    f["bom"] = []  # sash sections are part of the window system's own fabrication (listed as the window unit)
    f["children"].append(pane)
    if infill == "glass" and min(pw, ph) > 4 * BEAD:  # Q5: glazing beads on the room face hold the pane
        b0, b1 = yc + glass_mm / 2, min(yc + glass_mm / 2 + BEAD, y1)
        ax0, ax1, az0, az1 = x0 + face, x1 - face, z0 + face, z1 - face
        beads = [g.box(ax0, b0, az0, ax1, b1, az0 + BEAD), g.box(ax0, b0, az1 - BEAD, ax1, b1, az1),
                 g.box(ax0, b0, az0 + BEAD, ax0 + BEAD, b1, az1 - BEAD), g.box(ax1 - BEAD, b0, az0 + BEAD, ax1, b1, az1 - BEAD)]
        f["children"].append(_members("Glazing bead", beads, "bead", mat))
    f["role"] = "sash"
    return f


def _swing(px, py, r, a0, a1, z=2.0, seg=24):
    """Plan symbol: quarter arc of radius r about (px, py) from angle a0 to a1 (degrees) plus the open-leaf line."""
    arc = [[px + r * math.cos(math.radians(a0 + (a1 - a0) * k / seg)), py + r * math.sin(math.radians(a0 + (a1 - a0) * k / seg)), z]
           for k in range(seg + 1)]
    return [arc, [[px, py, z], arc[-1]]]


ARCH_W, ARCH_T = 70, 15  # Q4 architrave: 70 mm wide, 10 mm back band + 5 mm inner bead 35 mm wide


def architrave(x0, x1, h, fw, y_face, out_sign, z0, material):
    """Q4: casing over the frame-to-wall joint on one face of an opening: two stepped bands (70 x 10, then a 35 x 5
    bead on the inner half), jambs mitred into the head at 45 degrees. y_face: the finished wall face; out_sign: +1
    when the face looks towards +y."""
    xi_l, xi_r, zi = x0 + fw - 10, x1 - fw + 10, h - fw + 10  # inner edges lap the frame by 10 mm, leaving a reveal
    meshes = []
    for w, d0, d1 in ((ARCH_W, 0, 10), (ARCH_W / 2, 10, ARCH_T)):
        xo_l, xo_r, zo = xi_l - w, xi_r + w, zi + w
        for poly in ([(xo_l, z0), (xi_l, z0), (xi_l, zi), (xo_l, zo)], [(xi_r, z0), (xo_r, z0), (xo_r, zo), (xi_r, zi)],
                     [(xo_l, zo), (xi_l, zi), (xi_r, zi), (xo_r, zo)]):
            m = g.extrude(poly, d1 - d0, "XZ")
            meshes.append(g.translate(m, 0, y_face + d0 if out_sign > 0 else y_face - d1, 0))
    # one group per piece: touching pieces in one group would merge into a single non-solid in SketchUp
    return P.node("Architraves", children=[P.node("Architrave", [(m, False)], role="trim", material=material) for m in meshes],
                  role="trim", bom=[{"type": "item", "item": f"Architrave {ARCH_W} x {ARCH_T} mm hardwood, stepped, mitred head",
                        "qty": round((2 * (h - z0) + (x1 - x0)) / 1000, 2), "unit": "m", "basis": "modelled"}])


DOOR_KINDS = ("flush", "panelled", "glazed", "double", "sliding", "pivot", "bifold", "unequal", "frame")  # unequal, frame: the floor-plan tools
STILE, TOP_RAIL, LOCK_RAIL, BOTTOM_RAIL, PANEL_T, BEAD = 110, 110, 180, 220, 18, 12  # Q5: framed-leaf sections (mm)


def _leaf(kind, lx0, lx1, z0, z1, y0, y1, mats):
    """One door leaf. flush: one board. panelled / glazed: stiles and rails (butt-jointed here) with two 18 mm panels;
    glazed: the upper panel is 6 mm glass held by 12 mm beads on both faces."""
    shutter_f, wood = _mat(mats, "door_shutter"), _mat(mats, "door_frame")
    if kind not in ("panelled", "glazed"):
        return P.board("Door shutter", (lx1 - lx0, y1 - y0, z1 - z0), (lx0, y0, z0), shutter_f, 1, ("x", "x", "z", "z"),
                       bom_material=f"Flush door shutter, {round(y1 - y0)} mm (BWP plywood core, laminate both faces)")
    lr = 1000 - LOCK_RAIL / 2  # lock rail centred 1000 mm above the floor
    members = [g.box(lx0, y0, z0, lx0 + STILE, y1, z1), g.box(lx1 - STILE, y0, z0, lx1, y1, z1),
               g.box(lx0 + STILE, y0, z1 - TOP_RAIL, lx1 - STILE, y1, z1), g.box(lx0 + STILE, y0, lr, lx1 - STILE, y1, lr + LOCK_RAIL),
               g.box(lx0 + STILE, y0, z0, lx1 - STILE, y1, z0 + BOTTOM_RAIL)]
    kids = [_members("Leaf frame", members, "frame", wood, labels=["Stile left", "Stile right", "Top rail", "Lock rail", "Bottom rail"])]
    yc = (y0 + y1) / 2
    px0, px1 = lx0 + STILE, lx1 - STILE
    kids.append(P.node("Panel", [(g.box(px0, yc - PANEL_T / 2, z0 + BOTTOM_RAIL, px1, yc + PANEL_T / 2, lr), False)], role="panel", material=wood))
    za, zb = lr + LOCK_RAIL, z1 - TOP_RAIL
    if kind == "glazed":
        kids.append(P.node("Glass", [(g.box(px0, yc - 3, za, px1, yc + 3, zb), False)], role="glass", material=_mat(mats, "glass"),
                           bom=[{"type": "item", "item": f"Toughened glass {round(px1 - px0)} x {round(zb - za)} x 6 mm", "qty": 1,
                                 "basis": "fabrication"}]))
        for f0, f1 in ((yc + 3, yc + 3 + BEAD), (yc - 3 - BEAD, yc - 3)):  # glazing beads, both faces, one group each
            beads = [g.box(px0, f0, za, px1, f1, za + BEAD), g.box(px0, f0, zb - BEAD, px1, f1, zb),
                     g.box(px0, f0, za + BEAD, px0 + BEAD, f1, zb - BEAD), g.box(px1 - BEAD, f0, za + BEAD, px1, f1, zb - BEAD)]
            kids.append(_members("Glazing bead", beads, "bead", wood))
    else:
        kids.append(P.node("Panel", [(g.box(px0, yc - PANEL_T / 2, za, px1, yc + PANEL_T / 2, zb), False)], role="panel", material=wood))
    return P.node("Door shutter", children=kids, role="shutter",
                  bom=[{"type": "item", "item": f"{kind.capitalize()} door leaf {round(lx1 - lx0)} x {round(z1 - z0)} x {round(y1 - y0)} mm, "
                                                "hardwood stiles and rails", "qty": 1, "basis": "fabrication"}])


def door(kind, x0, x1, h, t, a, mats=None, swing="in", architraves=(), base=0.0):
    """Door families (Q5), each in a hardwood frame flush with the swing-side face, on a stone threshold:
    flush / panelled / glazed: one leaf on 3 butt hinges, lever handles, tower bolt, floor stopper;
    double: two leaves meeting at the centre; pivot: one leaf on top and bottom pivots 120 mm in from the jamb;
    bifold: two leaves folding together on the hinge jamb; sliding: a leaf hung from a top track on the swing-side
    face, sliding past the opening. swing: "in" = the y = t face, "out" = the y = 0 face.
    architraves: (side, finish offset) per cased face; base: floor finish level. A pocket door needs a cavity wall."""
    if kind == "pocket":
        raise ValueError("pocket door: needs a stud cavity wall to slide into; not generated in masonry walls")
    if kind not in DOOR_KINDS:
        raise ValueError(f"door kind must be one of {', '.join(DOOR_KINDS)}")
    d = a["door"]
    fw, fd, st, gap = d["frame_face_mm"], min(d["frame_depth_mm"], t), d["shutter_mm"], d["floor_gap_mm"]
    if kind in ("panelled", "glazed"):
        st = 40  # framed leaves are thicker than a flush shutter
    wood, metal = _mat(mats, "door_frame"), _mat(mats, "door_hardware")
    inward = swing != "out"
    face = t if inward else 0.0  # the face the frame is flush with and the leaf opens past
    sgn = 1 if inward else -1
    yf0, yf1 = (0.0, t) if kind == "sliding" else ((t - fd, t) if inward else (0.0, fd))  # sliding: a full-depth lining
    kids = []
    frame = [g.box(x0, yf0, 0, x0 + fw, yf1, h), g.box(x1 - fw, yf0, 0, x1, yf1, h), g.box(x0 + fw, yf0, h - fw, x1 - fw, yf1, h)]
    kids.append(_members("Door frame", frame, "frame", wood, labels=["Jamb left", "Jamb right", "Head"],
                         bom=[{"type": "board", "part": "Door frame - jamb", "material": WOOD, "thickness_mm": fw, "length_mm": h,
                               "width_mm": round(yf1 - yf0, 1), "qty": 2, "basis": "fabrication", "edge_band_visible_m": 0,
                               "edge_band_hidden_m": 0},
                              {"type": "board", "part": "Door frame - head", "material": WOOD, "thickness_mm": fw,
                               "length_mm": round(x1 - x0 - 2 * fw, 1), "width_mm": round(yf1 - yf0, 1), "qty": 1, "basis": "fabrication",
                               "edge_band_visible_m": 0, "edge_band_hidden_m": 0}]))
    th = 8  # threshold between the jambs, full wall depth; the leaf clears it by gap - th
    kids.append(P.node("Threshold", [(g.box(x0 + fw, 0, 0, x1 - fw, t, th), False)], role="threshold", material=_mat(mats, "threshold"),
                       bom=[{"type": "item", "item": f"Stone threshold {round(x1 - x0 - 2 * fw)} x {round(t)} x {th} mm", "qty": 1,
                             "basis": "fabrication"}]))
    if kind == "frame":  # a doorway with a timber frame and a threshold: no leaf, no hardware
        for side, off in architraves:
            kids.append(architrave(x0, x1, h, fw, t + off if side == "t" else -off, 1 if side == "t" else -1, base, wood))
        return P.node("Door - frame", children=kids, role="door")
    zt = h - fw - 3
    if kind == "sliding":
        ly0, ly1 = (face + 15, face + 15 + st) if inward else (face - 15 - st, face - 15)  # 15 mm off the face: clears a lining
        lx0, lx1 = x0 + fw - 50, x1 - fw + 50  # closed: laps the opening by 50 mm each side
        slide_leaf = _leaf("flush", lx0, lx1, gap, h + 40, ly0, ly1, mats)
        ty0, ty1 = (face + 6, face + 15 + st + 20) if inward else (face - 15 - st - 20, face - 6)
        track = g.box(lx0, ty0, h + 40, lx1 + (lx1 - lx0), ty1, h + 100)  # parks to the right
        kids.append(P.node("Sliding track", [(track, False)], role="hardware", material=FINISHES["aluminium"],
                           bom=[P.hardware(f"Top-hung sliding gear, track {round(2 * (lx1 - lx0))} mm", 1, modelled=True),
                                P.hardware("Floor guide", 1, note="not modelled")]))
        pull = g.box(lx0 + 60, ly1, 950, lx0 + 90, ly1 + 25, 1250) if inward else g.box(lx0 + 60, ly0 - 25, 950, lx0 + 90, ly0, 1250)
        mover = P.node("Door leaf", children=[slide_leaf, P.node("Door handles", [(pull, False)], role="handle", material=metal,
                                                                  bom=[P.hardware("Bar pull 300 mm", 1, modelled=True)])], role="leaf")
        mover["motion"] = {"type": "slide", "dir": [1, 0, 0], "min": 0, "max": round(lx1 - lx0 - 100, 1), "unit": "mm"}  # Q6: parks beside the opening
        kids.append(mover)
        sym = P.node("Door slide", role="plan symbol")
        yy = (ly0 + ly1) / 2
        sym["curves"] = [[[lx0, yy, 2.0], [lx1 + (lx1 - lx0) * 0.6, yy, 2.0]]]
    else:
        sx0, sx1 = x0 + fw + 3, x1 - fw - 3
        ys0, ys1 = (t - st - 5, t - 5) if inward else (5.0, 5 + st)
        xm = sx0 + (sx1 - sx0) * (0.65 if kind == "unequal" else 0.5)  # unequal: a wide active leaf and a narrow fixed-looking one
        leaves = [(sx0, xm - 1.5, "L"), (xm + 1.5, sx1, "R")] if kind in ("double", "bifold", "unequal") else [(sx0, sx1, "L")]
        hinges, stops, curves = [], [], []
        own = [[_leaf(kind, lx0, lx1, gap, zt, ys0, ys1, mats)] for lx0, lx1, side in leaves]  # what moves with each leaf
        for lx0, lx1, side in leaves:
            if kind == "pivot":
                continue
            if kind == "bifold" and side == "R":  # the second fold hangs on the first leaf: hinges in the 3 mm joint
                hinges += [g.box(xm - 1.5, ys0 + 5, z, xm + 1.5, ys1 - 5, z + 100) for z in (200, (zt + gap) / 2, zt - 300)]
                continue
            hx0, hx1 = (x0 + fw, lx0) if side == "L" else (lx1, x1 - fw)
            hinges += [g.box(hx0, ys0 + 5, z, hx1, ys1 - 5, z + 100) for z in (200, (h - fw) / 2, h - fw - 300)]
        single = kind in ("flush", "panelled", "glazed", "pivot")
        lock_x = [(0, sx1 - 120, sx1 - 40)] if single or kind == "bifold" else             [(0, xm - 1.5 - 120, xm - 1.5 - 40), (1, xm + 1.5 + 40, xm + 1.5 + 120)]
        if kind == "bifold":
            lock_x = [(1, sx1 - 120, sx1 - 40)]
        for i, a0, a1 in lock_x:
            levers = [g.box(a0, ys1, 990, a1, ys1 + 55, 1010), g.box(a0, ys0 - 55, 990, a1, ys0, 1010)]
            own[i].append(P.node("Door handles", [(m, False) for m in levers], role="handle", material=metal,
                                 bom=[P.hardware("Lever handle set (both faces)", 1, modelled=True),
                                      P.hardware("Mortise lock body + cylinder", 1, note="not modelled (concealed in the leaf)")]))
        if hinges:
            kids.append(P.node("Door hinges", [(m, False) for m in hinges], role="hardware", material=metal,
                               bom=[P.hardware("Butt hinge 100 mm, stainless steel", len(hinges), modelled=True)]))
        if kind == "pivot":  # top and bottom pivots 120 mm in from the hinge jamb
            px = sx0 + 120
            piv = [g.box(px - 20, ys0, zt, px + 20, ys1, h - fw), g.box(px - 20, ys0, th, px + 20, ys1, gap)]
            kids.append(P.node("Pivot hinges", [(m, False) for m in piv], role="hardware", material=metal,
                               bom=[P.hardware("Floor spring / top pivot set", 1, modelled=True)]))
        bolt_x = sx1 - 200 if single or kind == "bifold" else xm - 1.5 - 40
        if kind in ("panelled", "glazed"):
            bolt_x = sx1 - STILE / 2 - 10  # on the lock stile, never over a panel or the glass
        bolt = g.box(bolt_x, ys1, zt - 260, bolt_x + 20, ys1 + 15, zt - 120) if inward else             g.box(bolt_x, ys0 - 15, zt - 260, bolt_x + 20, ys0, zt - 120)
        own[1 if kind == "bifold" else 0].append(P.node("Tower bolt", [(bolt, False)], role="hardware", material=metal,
                                                        bom=[P.hardware("Tower bolt 150 mm", 1, modelled=True)]))
        # Q6: each leaf with its handle and bolt is one moving part; its hinge axis on the swing face at the hinge jamb
        # (the leaf swings clear of the frame); limits stop short of the floor stopper at about 100 degrees
        movers = []
        for i, (lx0, lx1, side) in enumerate(leaves):
            ax = sx0 + 120 if kind == "pivot" else (x0 + fw if side == "L" else x1 - fw)
            ay = (ys0 + ys1) / 2 if kind == "pivot" else face
            if kind == "bifold" and side == "R":
                ax, ay, lim = xm, face, -170 * sgn  # folds back against the first leaf
            else:  # a bi-fold's guided end runs along the opening line: stopped at 75 degrees, clear of the casing
                lim = (75 if kind == "bifold" else 90 if side == "L" else -90) * sgn
            node = P.node(f"Door leaf {side}" if len(leaves) > 1 else "Door leaf", children=own[i], role="leaf")
            node["motion"] = {"type": "hinge", "axis": [[ax, ay, 0], [ax, ay, 1000]], "min": 0, "max": lim, "unit": "deg"}
            if kind == "bifold" and side == "R":
                node["motion"]["coupled"] = -2  # folds by twice the first leaf's angle, the other way
            movers.append(node)
        if kind == "bifold":
            movers[0]["children"].append(movers[1])
            movers = movers[:1]
        kids += movers
        for lx0, lx1, side in leaves:
            if kind == "bifold":
                continue
            w_leaf = lx1 - lx0
            px = sx0 + 120 if kind == "pivot" else (x0 + fw if side == "L" else x1 - fw)
            r = w_leaf - 120 if kind == "pivot" else w_leaf
            a0 = 0 if side == "L" else 180
            a1 = a0 + (90 if side == "L" else -90) * sgn
            # stopper (on the floor finish) where the open leaf meets it at about 100 degrees, before it reaches the wall
            ang = math.radians(a0 + (100 if side == "L" else -100) * sgn)
            sx, sy = px + (r - 80) * math.cos(ang), face + (r - 80) * math.sin(ang)
            stops.append(g.frustum((sx, sy, base), (sx, sy, base + 40), 18, 18, 16))
            curves += _swing(px, face, r, a0, a1)
        if kind == "bifold":  # the folded pair on the plan
            half = (sx1 - sx0) / 2
            curves += _swing(x0 + fw, face, half, 0, 75 * sgn) + _swing(x0 + fw + 2 * half * math.cos(math.radians(75)), face, half, 180, 180 - 75 * sgn)
        if stops:
            kids.append(P.node("Door stopper", [(m, True) for m in stops], role="hardware", material=metal,
                               bom=[P.hardware("Floor door stopper", len(stops), modelled=True)]))
        sym = P.node("Door swing", role="plan symbol")
        sym["curves"] = curves
    sym["tag"] = "AI Plan Symbols"
    kids.append(sym)
    for side, off in architraves:
        if kind == "sliding" and (side == "t") == inward:
            continue  # the track side carries the leaf and its track instead of a casing
        kids.append(architrave(x0, x1, h, fw, t + off if side == "t" else -off, 1 if side == "t" else -1, base, wood))
    return P.node(f"Door - {kind}", children=kids, role="door")


def window(kind, x0, x1, s, h, t, a, mats=None, mesh=False, transom=0, mullions=0):
    """Window on a stone sill. sliding: aluminium, 2 tracks (3 with mesh=True: insect-mesh sash on the inner track);
    casement: 2 timber sashes on hinges (transom > 0: a fixed top light that high over a transom bar);
    fixed: glazed frame (mullions: that many vertical bars dividing it); awning: one sash hung at the top;
    hopper: one sash hung at the bottom; tilt_turn: one sash on side hinges with a tilt stay; double_hung: two
    vertical sliding sashes in two tracks; french (AI7-M8): a timber pair of true divided lights, three panes a leaf, on
    side hinges, low on its sill; louvred (AI7-M8): glass blades in an aluminium frame, each turning about its own
    horizontal axis from nearly upright (closed) to nearly flat (open). Glazed sashes have beads on the room face.
    Sizes are never changed."""
    if kind not in TYPES["window"]:
        raise ValueError(f"window kind must be one of {', '.join(TYPES['window'])}")
    w = a["window"]
    fa, gm = w["frame_face_mm"], w["glass_mm"]
    depth = min(w["frame_depth_mm"] + (30 if mesh and kind == "sliding" else 0), t - 20)
    ss, sp = w["sill_stone_mm"], w["sill_projection_mm"]
    glass = _mat(mats, "glass")
    kids = [P.node("Window sill", [(g.box(x0, -sp, s - ss, x1, t + sp, s), False)], role="sill", material=_mat(mats, "sill"),
                   bom=[{"type": "item", "item": f"Stone sill {round(x1 - x0)} x {round(t + 2 * sp)} x {ss} mm", "qty": 1,
                         "basis": "fabrication"}])]
    yc = t / 2
    y0, y1 = yc - depth / 2, yc + depth / 2
    top = s + h
    mat = _mat(mats, "window_frame", WINDOW_FRAME[kind])
    if kind == "sliding":
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat,
                           f"Aluminium {'3' if mesh else '2'}-track frame section"))
        cw = x1 - x0 - 2 * fa
        sw = cw / 2 + 25  # sashes overlap 50 mm at the meeting stiles
        n = 3 if mesh else 2
        pitch = (depth - 8) / n
        tracks = [(y0 + 4 + k * pitch + 1.5, y0 + 4 + (k + 1) * pitch - 1.5) for k in range(n)]
        s1 = _sash("Sash 1", x0 + fa, x0 + fa + sw, s + fa, top - fa, *tracks[0], 35, mat, gm, glass)
        s2 = _sash("Sash 2", x1 - fa - sw, x1 - fa, s + fa, top - fa, *tracks[1], 35, mat, gm, glass)
        s1["motion"] = {"type": "slide", "dir": [1, 0, 0], "min": 0, "max": round(sw - 100, 1), "unit": "mm"}  # Q6
        s2["motion"] = {"type": "slide", "dir": [-1, 0, 0], "min": 0, "max": round(sw - 100, 1), "unit": "mm"}
        kids += [s1, s2]
        if mesh:  # mesh sash parked behind sash 1 on the inner (room-side) track
            kids.append(_sash("Mesh sash", x0 + fa, x0 + fa + sw, s + fa, top - fa, *tracks[2], 30, mat, 2, _mat(mats, "mesh"), "mesh"))
            lx = x1 - fa - 30  # lock on the jamb-side stile of sash 2, clear of the mesh sash
            lock_y = tracks[1][1]
            lock = g.box(lx - 20, lock_y, s + h / 2 - 40, lx, lock_y + min(12, pitch - 4), s + h / 2 + 40)
        else:
            mx = x1 - fa - sw  # meeting stile of the inner sash (sash 2): lock on its room-side face
            lock = g.box(mx + 10, tracks[1][1], s + h / 2 - 40, mx + 30, tracks[1][1] + 15, s + h / 2 + 40)
        s2["children"].append(P.node("Window lock", [(lock, False)], role="handle", material=FINISHES["black_metal"],
                           bom=[P.hardware("Sliding window lock", 1, modelled=True),
                                P.hardware("Sash roller pair", 3 if mesh else 2, note="not modelled (in the sash bottom rail)"),
                                P.hardware("Interlock / wool-pile weather seal (m)", round(2 * (h - 2 * fa) / 1000 * (n - 1), 2),
                                           basis="calculated", note="meeting stiles; not modelled")]))
        unit = f"Aluminium {'3' if mesh else '2'}-track sliding window{' with insect mesh' if mesh else ''}"
    elif kind == "louvred":
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, "Aluminium louvre frame section"))
        L = LOUVRE
        lo_z, hi_z = s + fa + L["blade"] / 2 + 5, top - fa - L["blade"] / 2 - 5  # a blade turns inside this band
        n = max(1, int((hi_z - lo_z) // L["pitch"]) + 1)
        pitch = (hi_z - lo_z) / (n - 1) if n > 1 else 0
        bx0, bx1 = x0 + fa + 2, x1 - fa - 2
        import math as _m
        th = _m.radians(L["closed_deg"])
        c, sn = _m.cos(th), _m.sin(th)
        for k in range(n):
            zk = lo_z + k * pitch
            prof = [(yc + u * c - v * sn, zk + u * sn + v * c) for u, v in
                    ((-L["blade"] / 2, -L["t"] / 2), (L["blade"] / 2, -L["t"] / 2), (L["blade"] / 2, L["t"] / 2), (-L["blade"] / 2, L["t"] / 2))]
            blade = P.node(f"Louvre blade {k + 1}", [(g.translate(g.extrude(prof, bx1 - bx0, "YZ"), bx0, 0, 0), False)], role="sash", material=glass)
            blade["motion"] = {"type": "hinge", "axis": [[bx0, yc, zk], [bx1, yc, zk]], "min": 0,
                               "max": -(L["closed_deg"] - L["open_deg"]), "unit": "deg"}
            if k == 0:  # the operating lever on the bottom blade's room face, by the right jamb: it turns with the blade
                lev = [(yc + u * c - v * sn, zk + u * sn + v * c) for u, v in ((-20, L["t"] / 2), (20, L["t"] / 2), (20, L["t"] / 2 + 15), (-20, L["t"] / 2 + 15))]
                blade["children"].append(P.node("Window handles", [(g.translate(g.extrude(lev, 40, "YZ"), bx1 - 60, 0, 0), False)], role="handle",
                                                material=FINISHES["black_metal"], bom=[P.hardware("Louvre lever handle", 1, modelled=True)]))
            kids.append(blade)
        kids.append(P.node("Louvre operator", role="hardware",
                           bom=[P.hardware("Louvre blade clip pair", n, note="not modelled (in the jambs)"),
                                P.hardware("Louvre operating handle and linkage", 1, note="not modelled")]))
        unit = f"Aluminium louvred window, {n} glass blades"
    elif kind in ("casement", "french"):
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, WOOD))
        gap = 2
        xm = (x0 + x1) / 2
        sz0, sz1 = s + fa + gap, top - fa - gap
        if transom:  # Q5: transom bar and a fixed top light above the sashes
            tz = top - fa - transom
            kids.append(P.node("Transom", [(g.box(x0 + fa, y0, tz - fa, x1 - fa, y1, tz), False)], role="frame", material=mat))
            kids.append(_sash("Top light", x0 + fa, x1 - fa, tz, top - fa, yc - 15, yc + 15, 20, mat, gm, glass))
            sz1 = tz - fa - gap
        hinges, handles = [], []
        sashes = []
        for k, (sx0, sx1) in enumerate(((x0 + fa + gap, xm - 1), (xm + 1, x1 - fa - gap))):
            if kind == "french":  # true divided lights: three framed panes stacked in the leaf, moving as one
                hz = (sz1 - sz0) / 3
                sh = P.node(f"Sash {k + 1}", children=[_sash(f"Pane {k + 1}.{j + 1}", sx0, sx1, sz0 + j * hz, sz0 + (j + 1) * hz,
                                                             yc - 25, yc + 25, 45, mat, gm, glass) for j in range(3)], role="sash")
            else:
                sh = _sash(f"Sash {k + 1}", sx0, sx1, sz0, sz1, yc - 25, yc + 25, 45, mat, gm, glass)
            ax = x0 + fa if k == 0 else x1 - fa
            sh["motion"] = {"type": "hinge", "axis": [[ax, yc - 25, sz0], [ax, yc - 25, sz1]], "min": 0, "max": -90 if k == 0 else 90, "unit": "deg"}
            sashes.append(sh)
            kids.append(sh)
            hx0, hx1 = (x0 + fa, sx0) if k == 0 else (sx1, x1 - fa)  # hinges fill the gap at the outer jamb
            hinges += [g.box(hx0, yc - 20, z, hx1, yc + 20, z + 80) for z in (sz0 + 100, sz1 - 180)]
            hx = sx1 - 70 if k == 0 else sx0 + 30
            handles.append(g.box(hx, yc + 25, s + h / 2 - 50, hx + 40, yc + 55, s + h / 2 + 50))
        kids.append(P.node("Window hinges", [(m, False) for m in hinges], role="hardware", material=FINISHES["brass"],
                           bom=[P.hardware("Casement hinge 75 mm", len(hinges), modelled=True)]))
        for sh, hm in zip(sashes, handles):
            sh["children"].append(P.node("Window handles", [(hm, False)], role="handle", material=FINISHES["brass"],
                                         bom=[P.hardware("Casement handle (espagnolette)", 1, modelled=True),
                                              P.hardware("Casement stay", 1, note="not modelled")]))
        unit = "Timber French window (glazed pair, divided lights)" if kind == "french" else "Timber double casement window"
    elif kind in ("awning", "hopper", "tilt_turn"):
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, "Aluminium casement frame section"))
        gap = 2
        sx0, sx1, sz0, sz1 = x0 + fa + gap, x1 - fa - gap, s + fa + gap, top - fa - gap
        sash = _sash("Sash", sx0, sx1, sz0, sz1, yc - 25, yc + 25, 45, mat, gm, glass)
        kids.append(sash)
        if kind == "tilt_turn":  # Q6: turn inwards on the left jamb (the tilt mode is not modelled)
            sash["motion"] = {"type": "hinge", "axis": [[x0 + fa, yc + 25, sz0], [x0 + fa, yc + 25, sz1]], "min": 0, "max": 90, "unit": "deg"}
        elif kind == "awning":  # top-hung, the bottom swings out
            sash["motion"] = {"type": "hinge", "axis": [[sx0, yc - 25, sz1], [sx1, yc - 25, sz1]], "min": 0, "max": -45, "unit": "deg"}
        else:  # hopper: bottom-hung, the top tilts in
            sash["motion"] = {"type": "hinge", "axis": [[sx0, yc + 25, sz0], [sx1, yc + 25, sz0]], "min": 0, "max": -30, "unit": "deg"}
        if kind == "tilt_turn":  # side hinges (turn) in the jamb gap; the tilt stay is in the head (not modelled)
            hinges = [g.box(x0 + fa, yc - 20, z, sx0, yc + 20, z + 80) for z in (sz0 + 100, sz1 - 180)]
            hx, hz = sx1 - 70, (sz0 + sz1) / 2
            stay = "Tilt-turn gear (corner drives, tilt stay)"
        else:  # top-hung awning or bottom-hung hopper: hinges in the head / bottom gap
            zg0, zg1 = (sz1, top - fa) if kind == "awning" else (s + fa, sz0)
            hinges = [g.box(x, yc - 20, zg0, x + 80, yc + 20, zg1) for x in (sx0 + 100, sx1 - 180)]
            hx, hz = (sx0 + sx1) / 2 - 20, (sz0 + 120) if kind == "awning" else (sz1 - 120)
            stay = "Friction stay pair"
        kids.append(P.node("Window hinges", [(m, False) for m in hinges], role="hardware", material=FINISHES["black_metal"],
                           bom=[P.hardware("Window hinge", len(hinges), modelled=True), P.hardware(stay, 1, note="not modelled")]))
        sash["children"].append(P.node("Window handles", [(g.box(hx, yc + 25, hz - 50, hx + 40, yc + 55, hz + 50), False)], role="handle",
                                       material=FINISHES["black_metal"], bom=[P.hardware("Window handle", 1, modelled=True)]))
        unit = {"awning": "Aluminium awning (top-hung) window", "hopper": "Aluminium hopper (bottom-hung) window",
                "tilt_turn": "Aluminium tilt-turn window"}[kind]
    elif kind == "double_hung":
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, WOOD))
        zm = (s + fa + top - fa) / 2  # meeting rails overlap 50 mm about the middle
        outer, inner = (y0 + 4, yc - 1.5), (yc + 1.5, y1 - 4)
        up = _sash("Upper sash", x0 + fa, x1 - fa, zm - 25, top - fa, *outer, 45, mat, gm, glass)
        lo = _sash("Lower sash", x0 + fa, x1 - fa, s + fa, zm + 25, *inner, 45, mat, gm, glass)
        travel = round(zm - 25 - (s + fa) - 50, 1)
        up["motion"] = {"type": "slide", "dir": [0, 0, -1], "min": 0, "max": travel, "unit": "mm"}  # Q6
        lo["motion"] = {"type": "slide", "dir": [0, 0, 1], "min": 0, "max": travel, "unit": "mm"}
        kids += [up, lo]
        lock = g.box((x0 + x1) / 2 - 40, inner[1], zm - 20, (x0 + x1) / 2 + 40, inner[1] + 15, zm + 20)
        lo["children"].append(P.node("Window lock", [(lock, False)], role="handle", material=FINISHES["brass"],
                           bom=[P.hardware("Sash lock", 1, modelled=True), P.hardware("Sash balance pair", 2, note="not modelled (in the jambs)")]))
        unit = "Timber double-hung window"
    else:  # fixed, optionally divided by mullions
        if mullions:
            kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, "Aluminium fixed frame section"))
            cw = (x1 - x0 - 2 * fa - mullions * fa) / (mullions + 1)
            bars, xs = [], x0 + fa
            for k in range(mullions + 1):
                kids.append(_sash(f"Light {k + 1}", xs, xs + cw, s + fa, top - fa, yc - 15, yc + 15, 20, mat, gm, glass))
                xs += cw
                if k < mullions:
                    bars.append(g.box(xs, y0, s + fa, xs + fa, y1, top - fa))
                    xs += fa
            kids.append(_members("Mullion", bars, "frame", mat))
        else:
            kids.append(_sash("Window frame", x0, x1, s, top, y0, y1, fa, mat, gm, glass))
        unit = f"Fixed glazed window{f', {mullions} mullion(s)' if mullions else ''}"
    root = P.node(f"Window - {kind}", children=kids, role="window")
    root["bom"] = [{"type": "item", "item": f"{unit} {round(x1 - x0)} x {round(h)} mm", "qty": 1, "basis": "fabrication",
                    "note": "frame and sash sections per the system supplier (to confirm)"}]
    return root


def gallery(a, t=230, H=2700):
    """Q5 review: every door and window family set in its own wall stub (piers, lintel, sill wall), in a row along x.
    Returns builder operations; each unit is a component tree named after its family."""
    from .furniture.finishes import FINISHES as F

    def solid(name, m):
        return {"op": "solid", "name": name, "category": "Wall stub", "mesh": m.data(), "merge": True, "at": [0, 0, 0], "rot": 0,
                "material": F["paint_warm_white"]}
    units = [("door", k, 1600 if k in ("double", "bifold") else 900, {}) for k in TYPES["door"]] + \
            [("window", k, 1800 if k in ("sliding", "fixed") else 1200, {}) for k in TYPES["window"]] + \
            [("window", "casement", 1200, {"transom": 400}), ("window", "fixed", 1800, {"mullions": 2})]
    ops, x = [], 0.0
    for kind, fam, w, opt in units:
        label = fam + "".join(f" {k} {v}" for k, v in opt.items())
        sill, head = (0, a["door"]["height_mm"]) if kind == "door" else (900, 2100)
        lo = sill - a["window"]["sill_stone_mm"] if kind == "window" else 0
        pier = 400 + (w if fam == "sliding" and kind == "door" else 0)  # a sliding leaf parks beside the opening
        ops.append(solid(f"Pier left - {label}", g.box(x, 0, 0, x + 300, t, H)))
        ops.append(solid(f"Pier right - {label}", g.box(x + 300 + w, 0, 0, x + 300 + w + pier, t, H)))
        ops.append(solid(f"Lintel - {label}", g.box(x + 300, 0, head, x + 300 + w, t, H)))
        if lo > 0:
            ops.append(solid(f"Sill wall - {label}", g.box(x + 300, 0, 0, x + 300 + w, t, lo)))
        tree = door(fam, 0, w, head, t, a) if kind == "door" else window(fam, 0, w, sill, head - sill, t, a, **opt)
        ops.append({"op": "furniture", "name": f"{kind.capitalize()} - {label}", "tree": tree, "at": [x + 300, 0, 0], "rot": 0,
                    "item": {"type": "opening", "kind": kind, "template": fam}})
        x += 300 + w + pier + 600
    return ops
