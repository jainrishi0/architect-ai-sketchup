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

TYPES = {"door": ("flush",), "window": ("sliding", "casement", "fixed")}
WOOD = "Solid wood (species to confirm)"
DEFAULT_MATS = {"door_frame": "teak", "door_shutter": "laminate_oak", "door_hardware": "brass", "threshold": "granite_black",
                "glass": "clear_glass", "sill": "granite_black", "mesh": "mesh_grey"}
WINDOW_FRAME = {"sliding": "aluminium", "casement": "teak", "fixed": "aluminium"}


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


def door(kind, x0, x1, h, t, a, mats=None, swing="in", architraves=(), base=0.0):
    """Flush door: hardwood frame flush with the swing-side face, 35 mm flush shutter on 3 butt hinges, lever handles,
    stone threshold, floor door stopper, tower bolt; swing arc as a plan symbol. swing: "in" opens towards y > t
    (the inside of the wall), "out" towards y < 0. architraves: faces to case, as (side, finish offset): side "t"
    is the y = t face, "0" the y = 0 face; offset = the wall finish thickness on that face; base = floor finish level."""
    d = a["door"]
    fw, fd, st, gap = d["frame_face_mm"], min(d["frame_depth_mm"], t), d["shutter_mm"], d["floor_gap_mm"]
    wood, shutter_f, metal = _mat(mats, "door_frame"), _mat(mats, "door_shutter"), _mat(mats, "door_hardware")
    inward = swing != "out"
    face = t if inward else 0.0  # the face the frame is flush with and the shutter opens past
    yf0, yf1 = (t - fd, t) if inward else (0.0, fd)
    kids = []
    frame = [g.box(x0, yf0, 0, x0 + fw, yf1, h), g.box(x1 - fw, yf0, 0, x1, yf1, h), g.box(x0 + fw, yf0, h - fw, x1 - fw, yf1, h)]
    kids.append(_members("Door frame", frame, "frame", wood, labels=["Jamb left", "Jamb right", "Head"],
                         bom=[{"type": "board", "part": "Door frame - jamb", "material": WOOD, "thickness_mm": fw, "length_mm": h,
                               "width_mm": fd, "qty": 2, "basis": "fabrication", "edge_band_visible_m": 0, "edge_band_hidden_m": 0},
                              {"type": "board", "part": "Door frame - head", "material": WOOD, "thickness_mm": fw,
                               "length_mm": round(x1 - x0 - 2 * fw, 1), "width_mm": fd, "qty": 1, "basis": "fabrication",
                               "edge_band_visible_m": 0, "edge_band_hidden_m": 0}]))
    th = 8  # threshold between the jambs, full wall depth; the shutter clears it by gap - th
    kids.append(P.node("Threshold", [(g.box(x0 + fw, 0, 0, x1 - fw, t, th), False)], role="threshold", material=_mat(mats, "threshold"),
                       bom=[{"type": "item", "item": f"Stone threshold {round(x1 - x0 - 2 * fw)} x {round(t)} x {th} mm", "qty": 1,
                             "basis": "fabrication"}]))
    sx0, sx1 = x0 + fw + 3, x1 - fw - 3
    ys0, ys1 = (t - st - 5, t - 5) if inward else (5.0, 5 + st)
    kids.append(P.board("Door shutter", (sx1 - sx0, st, h - fw - 3 - gap), (sx0, ys0, gap), shutter_f, 1, ("x", "x", "z", "z"),
                        bom_material="Flush door shutter, 35 mm (BWP plywood core, laminate both faces)"))
    zs = [200, (h - fw) / 2, h - fw - 300]
    kids.append(P.node("Door hinges", [(g.box(x0 + fw, ys0 + 5, z, sx0, ys1 - 5, z + 100), False) for z in zs], role="hardware",
                       material=metal, bom=[P.hardware("Butt hinge 100 mm, stainless steel", 3, modelled=True)]))
    hz = 1000
    lever = [g.box(sx1 - 120, ys1, hz - 10, sx1 - 40, ys1 + 55, hz + 10), g.box(sx1 - 120, ys0 - 55, hz - 10, sx1 - 40, ys0, hz + 10)]
    kids.append(P.node("Door handles", [(m, False) for m in lever], role="handle", material=metal,
                       bom=[P.hardware("Lever handle set (both faces)", 1, modelled=True),
                            P.hardware("Mortise lock body + cylinder", 1, note="not modelled (concealed in the shutter)")]))
    bolt = g.box(sx1 - 200, ys1, h - fw - 3 - 260, sx1 - 180, ys1 + 15, h - fw - 3 - 120) if inward else \
        g.box(sx1 - 200, ys0 - 15, h - fw - 3 - 260, sx1 - 180, ys0, h - fw - 3 - 120)
    kids.append(P.node("Tower bolt", [(bolt, False)], role="hardware", material=metal,
                       bom=[P.hardware("Tower bolt 150 mm", 1, modelled=True)]))
    leaf = sx1 - (x0 + fw)
    sgn = 1 if inward else -1
    # stopper where the open leaf meets it at about 100 degrees, before the leaf can reach the wall
    sx, sy = x0 + fw + (leaf - 80) * math.cos(math.radians(100)), face + sgn * (leaf - 80) * math.sin(math.radians(100))
    stop = g.frustum((sx, sy, 0), (sx, sy, 40), 18, 18, 16)
    kids.append(P.node("Door stopper", [(stop, True)], role="hardware", material=metal,
                       bom=[P.hardware("Floor door stopper", 1, modelled=True)]))
    sym = P.node("Door swing", role="plan symbol")
    sym["curves"] = _swing(x0 + fw, face, leaf, 0, 90 * sgn)
    sym["tag"] = "AI Plan Symbols"
    kids.append(sym)
    for side, off in architraves:
        kids.append(architrave(x0, x1, h, fw, t + off if side == "t" else -off, 1 if side == "t" else -1, base, wood))
    return P.node("Door - flush", children=kids, role="door")


def window(kind, x0, x1, s, h, t, a, mats=None, mesh=False):
    """Window on a stone sill. sliding: aluminium, 2 tracks (3 with mesh=True: insect-mesh sash on the inner track);
    casement: 2 timber sashes on hinges; fixed: glazed frame. Sizes (x0..x1, s, h) are never changed by options."""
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
        kids.append(_sash("Sash 1", x0 + fa, x0 + fa + sw, s + fa, top - fa, *tracks[0], 35, mat, gm, glass))
        kids.append(_sash("Sash 2", x1 - fa - sw, x1 - fa, s + fa, top - fa, *tracks[1], 35, mat, gm, glass))
        if mesh:  # mesh sash parked behind sash 1 on the inner (room-side) track
            kids.append(_sash("Mesh sash", x0 + fa, x0 + fa + sw, s + fa, top - fa, *tracks[2], 30, mat, 2, _mat(mats, "mesh"), "mesh"))
            lx = x1 - fa - 30  # lock on the jamb-side stile of sash 2, clear of the mesh sash
            lock_y = tracks[1][1]
            lock = g.box(lx - 20, lock_y, s + h / 2 - 40, lx, lock_y + min(12, pitch - 4), s + h / 2 + 40)
        else:
            mx = x1 - fa - sw  # meeting stile of the inner sash (sash 2): lock on its room-side face
            lock = g.box(mx + 10, tracks[1][1], s + h / 2 - 40, mx + 30, tracks[1][1] + 15, s + h / 2 + 40)
        kids.append(P.node("Window lock", [(lock, False)], role="handle", material=FINISHES["black_metal"],
                           bom=[P.hardware("Sliding window lock", 1, modelled=True),
                                P.hardware("Sash roller pair", 3 if mesh else 2, note="not modelled (in the sash bottom rail)"),
                                P.hardware("Interlock / wool-pile weather seal (m)", round(2 * (h - 2 * fa) / 1000 * (n - 1), 2),
                                           basis="calculated", note="meeting stiles; not modelled")]))
        unit = f"Aluminium {'3' if mesh else '2'}-track sliding window{' with insect mesh' if mesh else ''}"
    elif kind == "casement":
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, WOOD))
        gap = 2
        xm = (x0 + x1) / 2
        sz0, sz1 = s + fa + gap, top - fa - gap
        hinges, handles = [], []
        for k, (sx0, sx1) in enumerate(((x0 + fa + gap, xm - 1), (xm + 1, x1 - fa - gap))):
            kids.append(_sash(f"Sash {k + 1}", sx0, sx1, sz0, sz1, yc - 25, yc + 25, 45, mat, gm, glass))
            hx0, hx1 = (x0 + fa, sx0) if k == 0 else (sx1, x1 - fa)  # hinges fill the gap at the outer jamb
            hinges += [g.box(hx0, yc - 20, z, hx1, yc + 20, z + 80) for z in (sz0 + 100, sz1 - 180)]
            hx = sx1 - 70 if k == 0 else sx0 + 30
            handles.append(g.box(hx, yc + 25, s + h / 2 - 50, hx + 40, yc + 55, s + h / 2 + 50))
        kids.append(P.node("Window hinges", [(m, False) for m in hinges], role="hardware", material=FINISHES["brass"],
                           bom=[P.hardware("Casement hinge 75 mm", len(hinges), modelled=True)]))
        kids.append(P.node("Window handles", [(m, False) for m in handles], role="handle", material=FINISHES["brass"],
                           bom=[P.hardware("Casement handle (espagnolette)", 2, modelled=True),
                                P.hardware("Casement stay", 2, note="not modelled")]))
        unit = "Timber double casement window"
    else:  # fixed
        kids.append(_sash("Window frame", x0, x1, s, top, y0, y1, fa, mat, gm, glass))
        unit = "Fixed glazed window"
    root = P.node(f"Window - {kind}", children=kids, role="window")
    root["bom"] = [{"type": "item", "item": f"{unit} {round(x1 - x0)} x {round(h)} mm", "qty": 1, "basis": "fabrication",
                    "note": "frame and sash sections per the system supplier (to confirm)"}]
    return root
