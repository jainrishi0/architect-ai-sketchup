"""Doors and windows as component trees in WALL-LOCAL coordinates: x along the wall, y = 0 outside face,
y = t inside face, z up from the floor. The opening is x0..x1 and z0..z1 (z0 = floor for doors, = sill top for
windows). Every part touches what carries it: frame on the sill or floor, sashes on the frame, shutter on hinges.
Hardware lines say whether they are modelled. Sizes come from the standards preset ("architecture") and are
typical values, not manufacturer data."""

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

TYPES = {"door": ("flush",), "window": ("sliding", "casement", "fixed")}
WOOD = "Solid wood (species to confirm)"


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


def _sash(name, x0, x1, z0, z1, y0, y1, face, mat, glass_mm):
    """Sash: 4 members plus a glass pane in the middle of the sash depth, touching the members."""
    yc = (y0 + y1) / 2
    glass = g.box(x0 + face, yc - glass_mm / 2, z0 + face, x1 - face, yc + glass_mm / 2, z1 - face)
    pane = P.node("Glass", [(glass, False)], role="glass", material=FINISHES["clear_glass"],
                  bom=[{"type": "item", "item": f"Clear float glass {round(x1 - x0 - 2 * face)} x {round(z1 - z0 - 2 * face)} x {glass_mm:g} mm",
                        "qty": 1, "basis": "fabrication"}])
    f = _frame(name, x0, x1, z0, z1, y0, y1, face, mat, "Sash section")
    f["bom"] = []  # sash sections are part of the window system's own fabrication (listed as the window unit)
    f["children"].append(pane)
    f["role"] = "sash"
    return f


def door(kind, x0, x1, h, t, a):
    """Flush door: hardwood frame flush with the inside face, 35 mm flush shutter on 3 butt hinges, lever handles."""
    d = a["door"]
    fw, fd, st, gap = d["frame_face_mm"], min(d["frame_depth_mm"], t), d["shutter_mm"], d["floor_gap_mm"]
    wood, shutter_f, metal = FINISHES["teak"], FINISHES["laminate_oak"], FINISHES["brass"]
    kids = []
    # frame: two jambs to the floor and a head (no bottom member: the floor is the threshold)
    yf0 = t - fd
    frame = [g.box(x0, yf0, 0, x0 + fw, t, h), g.box(x1 - fw, yf0, 0, x1, t, h), g.box(x0 + fw, yf0, h - fw, x1 - fw, t, h)]
    kids.append(_members("Door frame", frame, "frame", wood, labels=["Jamb left", "Jamb right", "Head"],
                       bom=[{"type": "board", "part": "Door frame - jamb", "material": WOOD, "thickness_mm": fw, "length_mm": h,
                             "width_mm": fd, "qty": 2, "basis": "fabrication", "edge_band_visible_m": 0, "edge_band_hidden_m": 0},
                            {"type": "board", "part": "Door frame - head", "material": WOOD, "thickness_mm": fw,
                             "length_mm": round(x1 - x0 - 2 * fw, 1), "width_mm": fd, "qty": 1, "basis": "fabrication",
                             "edge_band_visible_m": 0, "edge_band_hidden_m": 0}]))
    sx0, sx1, ys0, ys1 = x0 + fw + 3, x1 - fw - 3, t - st - 5, t - 5
    kids.append(P.board("Door shutter", (sx1 - sx0, st, h - fw - 3 - gap), (sx0, ys0, gap), shutter_f, 1, ("x", "x", "z", "z"),
                        bom_material="Flush door shutter, 35 mm (BWP plywood core, laminate both faces)"))
    zs = [200, (h - fw) / 2, h - fw - 300]
    kids.append(P.node("Door hinges", [(g.box(x0 + fw, ys0 + 5, z, sx0, ys1 - 5, z + 100), False) for z in zs], role="hardware",
                       material=metal, bom=[P.hardware("Butt hinge 100 mm, stainless steel", 3, modelled=True)]))
    hz = 1000
    lever = [g.box(sx1 - 120, ys1, hz - 10, sx1 - 40, ys1 + 55, hz + 10), g.box(sx1 - 120, ys0 - 55, hz - 10, sx1 - 40, ys0, hz + 10)]
    kids.append(P.node("Door handles", [(m, False) for m in lever], role="handle", material=metal,
                       bom=[P.hardware("Lever handle set (both faces)", 1, modelled=True),
                            P.hardware("Mortise lock body + cylinder", 1, note="not modelled"),
                            P.hardware("Door stopper", 1, note="not modelled")]))
    return P.node("Door - flush", children=kids, role="door")


def window(kind, x0, x1, s, h, t, a):
    """Window on a stone sill. sliding: 2-track aluminium; casement: 2 timber sashes on hinges; fixed: glazed frame."""
    w = a["window"]
    fa, depth, gm = w["frame_face_mm"], min(w["frame_depth_mm"], t - 20), w["glass_mm"]
    ss, sp = w["sill_stone_mm"], w["sill_projection_mm"]
    kids = [P.node("Window sill", [(g.box(x0, -sp, s - ss, x1, t + sp, s), False)], role="sill", material=FINISHES["granite_black"],
                   bom=[{"type": "item", "item": f"Granite sill {round(x1 - x0)} x {round(t + 2 * sp)} x {ss} mm", "qty": 1,
                         "basis": "fabrication"}])]
    yc = t / 2
    y0, y1 = yc - depth / 2, yc + depth / 2
    top = s + h
    if kind == "sliding":
        mat = FINISHES["aluminium"]
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, "Aluminium 2-track frame section"))
        cw = x1 - x0 - 2 * fa
        sw = cw / 2 + 25  # sashes overlap 50 mm at the meeting stiles
        for k, (sx0, sy0, sy1) in enumerate(((x0 + fa, y0 + 4, yc - 3), (x1 - fa - sw, yc + 3, y1 - 4))):
            kids.append(_sash(f"Sash {k + 1}", sx0, sx0 + sw, s + fa, top - fa, sy0, sy1, 35, mat, gm))
        mx = x1 - fa - sw  # meeting stile of the inner sash (sash 2): lock on its room-side face
        kids.append(P.node("Window lock", [(g.box(mx + 10, y1 - 4, s + h / 2 - 40, mx + 30, y1 + 11, s + h / 2 + 40), False)],
                           role="handle", material=FINISHES["black_metal"],
                           bom=[P.hardware("Sliding window crescent lock", 1, modelled=True),
                                P.hardware("Sash roller pair", 2, note="not modelled"),
                                P.hardware("Mosquito mesh sash", 1, note="not modelled (optional third track)")]))
        unit = "Aluminium 2-track sliding window"
    elif kind == "casement":
        mat = FINISHES["teak"]
        kids.append(_frame("Window frame", x0, x1, s, top, y0, y1, fa, mat, WOOD))
        gap = 2
        xm = (x0 + x1) / 2
        sz0, sz1 = s + fa + gap, top - fa - gap
        hinges, handles = [], []
        for k, (sx0, sx1) in enumerate(((x0 + fa + gap, xm - 1), (xm + 1, x1 - fa - gap))):
            kids.append(_sash(f"Sash {k + 1}", sx0, sx1, sz0, sz1, yc - 25, yc + 25, 45, mat, gm))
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
        mat = FINISHES["aluminium"]
        kids.append(_sash("Window frame", x0, x1, s, top, y0, y1, fa, mat, gm))
        unit = "Fixed glazed window"
    root = P.node(f"Window - {kind}", children=kids, role="window")
    root["bom"] = [{"type": "item", "item": f"{unit} {round(x1 - x0)} x {round(h)} mm", "qty": 1, "basis": "fabrication",
                    "note": "frame and sash sections per the system supplier (to confirm)"}]
    return root
