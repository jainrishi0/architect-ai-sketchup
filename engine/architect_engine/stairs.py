"""AI7-M6: stairs beyond the U dogleg. Straight and L-shaped (quarter-landing) stairs sized to the stair room, and one
set of checks for every stair type against the knowledge base's stair rules, each check carrying its rule id and source.

The stair frame is the U dogleg's (cad_house._stair): the stair room is x0..x1, y0..y1 and the flight arrives at the
upper floor on its y0 edge.

    plan(kind, rect, rise, width=None, prof=None) -> the layout (risers, riser, going, flights, landing, void) or ValueError
    build(layout, fin, rise) -> (tree, info)      info includes "checks"
    checks(riser, going, width, headroom, prof)   -> [{id, statement, value, limit, pass, source, note}]
    headroom(layout or U info, storey_h)          -> the least clear height over the flights and landings (mm)

Visual geometry; not a structural design. The limits are the knowledge base's values (`knowledge/rules.json`): the
riser and tread limits are NBC residential; the headroom figure there is an international (US) value, so it is marked
as an assumption for an Indian project until the NBC figure is confirmed.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("U", "straight", "L", "spiral")
SPIRAL_COLUMN = 110  # the centre column's radius (a 220 mm steel tube)
TREAD, NOSING, WAIST, STRING_T = 30, 25, 150, 30
COMFORT_AIM = 630  # assumption: the middle of the 600-640 band design guides prefer, inside the rule's 550-700


def profile(prof=None):
    """The stair standard in force: knowledge-base values, overridable per project (`prof`)."""
    from . import knowledge as K
    out = {"riser_max": K.value("stair.riser_max"), "tread_min": K.value("stair.tread_min"),
           "comfort": list(K.value("stair.comfort")), "width_min": K.value("stair.width_min"),
           "headroom_min": K.value("stair.headroom"), "handrail": list(K.value("stair.handrail"))}
    out.update(prof or {})
    return out


def checks(riser, going, width, head, prof=None):
    from . import knowledge as K
    p = profile(prof)
    lo, hi = p["comfort"]

    def row(rid, value, limit, ok, note=None):
        r = K.rule(rid) or {}
        return {"id": rid, "statement": r.get("statement", rid), "value": round(value), "limit": limit, "pass": bool(ok),
                "source": ", ".join(r.get("sources", [])), "region": r.get("region"), "note": note}
    out = [row("stair.riser_max", riser, f"<= {p['riser_max']}", riser <= p["riser_max"] + 0.5),
           row("stair.tread_min", going, f">= {p['tread_min']}", going >= p["tread_min"] - 0.5),
           row("stair.comfort", 2 * riser + going, f"{lo}..{hi}", lo - 0.5 <= 2 * riser + going <= hi + 0.5),
           row("stair.width_min", width, f">= {p['width_min']}", width >= p["width_min"] - 0.5)]
    out.append(row("stair.headroom", head if head != math.inf else 99999, f">= {p['headroom_min']}", head >= p["headroom_min"] - 0.5,
                   ("open to the floor above along the whole stair" if head == math.inf else None)))
    if (K.rule("stair.headroom") or {}).get("region", "").startswith("INTL"):
        out[-1]["note"] = ((out[-1]["note"] + "; ") if out[-1]["note"] else "") + \
            "assumption: an international (US) headroom value; confirm the NBC figure for an Indian project"
    return out


def _fit_going(n_goings, length, riser, p):
    """The going that fills `length` with n_goings treads, inside the tread and comfort limits; None if none fits."""
    lo = max(p["tread_min"], p["comfort"][0] - 2 * riser)
    hi = min(300.0, p["comfort"][1] - 2 * riser)
    if n_goings <= 0:
        return hi
    G = min(hi, length / n_goings)
    return G if G >= lo - 1e-6 else None


def plan(kind, rect, rise, width=None, prof=None):
    if kind not in ("straight", "L", "spiral"):
        raise ValueError(f"stair kind must be one of {', '.join(KINDS)} (the U dogleg is drawn by the builder)")
    x0, y0, x1, y1 = rect
    p = profile(prof)
    if kind == "spiral":
        return _spiral(rect, rise, p)
    w = width or max(p["width_min"], 1000)
    n0 = math.ceil(rise / p["riser_max"] - 1e-9)
    best = None
    for n in range(n0, n0 + 5):  # more, lower risers when the room has the length: 2R+G nearest the comfortable middle
        try:
            lay = _flights(kind, rect, rise, n, w, p)
        except ValueError as e:
            if n == n0:
                err = e
            continue
        if best is None or abs(2 * lay["riser"] + lay["going"] - COMFORT_AIM) < abs(2 * best["riser"] + best["going"] - COMFORT_AIM):
            best = lay
    if best is None:
        raise err
    return best


def _flights(kind, rect, rise, n, w, p):
    """The straight or L layout with n risers, or ValueError if it does not fit the stair room."""
    x0, y0, x1, y1 = rect
    r = rise / n
    if kind == "straight":  # one flight along x0 (against the west wall), rising towards y0; a landing of w at its foot
        if x1 - x0 < w:
            raise ValueError(f"the stair room is {round(x1 - x0)} mm wide: a {round(w)} mm flight does not fit")
        G = _fit_going(n - 1, y1 - y0 - w, r, p)
        if G is None:
            need = (n - 1) * max(p["tread_min"], p["comfort"][0] - 2 * r) + w
            raise ValueError(f"a straight flight of {n} risers needs {round(need)} mm; the stair room is {round(y1 - y0)} mm long")
        run = (n - 1) * G
        flights = [{"name": "Flight", "axis": "y", "dir": -1, "start": (x0, y0 + run), "w": w, "n": n, "z0": 0.0}]
        void = (x0, y0, x0 + w, y0 + run)
        return {"kind": kind, "risers": n, "riser": r, "going": G, "width": w, "flights": flights, "landings": [], "void": void,
                "rect": rect}
    # L: flight 1 along +x on the north side up to a quarter landing in the north-east corner, flight 2 along -y on the
    # east side down to the arrival at y0
    if x1 - x0 < 2 * w or y1 - y0 < 2 * w:
        raise ValueError(f"an L stair needs a room at least {round(2 * w)} x {round(2 * w)} mm")
    best = None
    for n1 in range(2, n - 1):
        n2 = n - n1
        G1 = _fit_going(n1 - 1, x1 - w - x0, r, p)
        G2 = _fit_going(n2 - 1, y1 - w - y0, r, p)
        if G1 is None or G2 is None:
            continue
        G = min(G1, G2)
        if best is None or G > best[0] or (G == best[0] and abs(n1 - n2) < abs(best[1] - (n - best[1]))):
            best = (G, n1)
    if best is None:
        raise ValueError(f"an L stair of {n} risers does not fit a {round(x1 - x0)} x {round(y1 - y0)} mm stair room")
    G, n1 = best
    n2 = n - n1
    yL = y0 + (n2 - 1) * G               # the landing's south edge = the top of flight 2's run
    xs = x1 - w - (n1 - 1) * G           # the foot of flight 1
    flights = [{"name": "Flight 1", "axis": "x", "dir": 1, "start": (xs, yL), "w": w, "n": n1, "z0": 0.0},
               {"name": "Flight 2", "axis": "y", "dir": -1, "start": (x1 - w, yL), "w": w, "n": n2, "z0": n1 * r}]
    landing = (x1 - w, yL, x1, yL + w, n1 * r)
    void = (xs, y0, x1, yL + w)
    return {"kind": kind, "risers": n, "riser": r, "going": G, "width": w, "flights": flights, "landings": [landing], "void": void,
            "rect": rect}


def _spiral(rect, rise, p):
    """A spiral stair: winder treads round a centre column, as large as the stair room's smaller side allows. The going
    is measured on the walk line, two thirds of the way out from the column (where a person treads), and must meet the
    tread and comfort limits there; the stair turns as far as its risers need, landing on the floor above at its start
    direction plus the sweep. The width (column face to outer edge) is checked against the stair width rule: a spiral
    narrower than the rule is reported as failing that check (allowed by some codes only as a secondary stair)."""
    x0, y0, x1, y1 = rect
    R = min(x1 - x0, y1 - y0) / 2 - 50
    if R < 700:
        raise ValueError(f"a spiral stair needs a room at least 1500 mm across; this one is {round(2 * R + 100)} mm")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    n = math.ceil(rise / p["riser_max"] - 1e-9)
    r = rise / n
    rw = SPIRAL_COLUMN + (R - SPIRAL_COLUMN) * 2 / 3
    G = min(300.0, max(p["tread_min"], p["comfort"][0] - 2 * r))
    if 2 * r + G > p["comfort"][1] + 0.5:
        raise ValueError(f"no going fits {round(r)} mm risers within the comfort rule")
    step = G / rw  # radians per tread on the walk line
    sweep = step * n
    return {"kind": "spiral", "risers": n, "riser": r, "going": G, "width": R - SPIRAL_COLUMN, "centre": (cx, cy),
            "radius": R, "column_r": SPIRAL_COLUMN, "walk_r": rw, "step_rad": step, "sweep_deg": round(math.degrees(sweep)),
            "flights": [], "landings": [], "void": (cx - R, cy - R, cx + R, cy + R), "rect": rect}


def build_spiral(lay, fin, rise):
    """The spiral as a component tree: the centre column, wedge treads of oak each one riser higher, a helical handrail
    on balusters at the outer edge (approximated by straight segments between treads), and the checks."""
    from .cad_house import _rail, HANDRAIL_H
    cx, cy = lay["centre"]
    R, rc, r, n, step = lay["radius"], lay["column_r"], lay["riser"], lay["risers"], lay["step_rad"]
    oak, metal = FINISHES["oak"], FINISHES["black_metal"]
    kids = [P.node("Centre column", [(g.frustum((cx, cy, fin), (cx, cy, fin + rise + 900), rc, rc, seg=16), False)], role="structure",
                   material=metal)]
    rail = []
    for k in range(n - 1):  # the last riser rises onto the floor above
        a0, a1 = k * step, (k + 1) * step + 0.06  # a small overlap under the next tread, as winders are made
        z = fin + (k + 1) * r
        arc = [(cx + R * math.cos(a0 + (a1 - a0) * i / 6), cy + R * math.sin(a0 + (a1 - a0) * i / 6)) for i in range(7)]
        pts = [(cx + rc * math.cos(a0), cy + rc * math.sin(a0))] + arc + [(cx + rc * math.cos(a1), cy + rc * math.sin(a1))]
        kids.append(P.node(f"Tread {k + 1}", [(g.translate(g.extrude(pts, TREAD, "XY"), 0, 0, z - TREAD), False)], role="tread", material=oak))
        bx, by = cx + (R - 40) * math.cos(a0 + step / 2), cy + (R - 40) * math.sin(a0 + step / 2)
        kids.append(P.node("Baluster", [(g.box(bx - 9, by - 9, z, bx + 9, by + 9, z + HANDRAIL_H - 50), False)], role="baluster", material=metal))
        rail.append((bx, by, z + HANDRAIL_H))
    rail_m = 0.0
    for a, b in zip(rail, rail[1:]):
        kids.append(P.node("Handrail", [(_rail(a, b), False)], role="handrail", material=oak))
        rail_m += math.dist(a, b)
    head = math.inf  # the whole stair sits in its own well
    info = {"kind": "spiral", "risers": n, "riser_mm": round(r), "going_mm": round(lay["going"]), "width_mm": round(lay["width"]),
            "diameter_mm": round(2 * R), "sweep_deg": lay["sweep_deg"], "headroom_mm": None, "handrail_mm": HANDRAIL_H,
            "rules": checks(r, lay["going"], lay["width"], head)}
    info["checks"] = {c["id"]: c["pass"] for c in info["rules"]}
    tree = P.node("Spiral staircase", children=kids, role="stair",
                  bom=[{"type": "item", "item": f"Oak winder tread {TREAD} mm", "qty": n - 1, "basis": "modelled"},
                       {"type": "item", "item": f"Steel centre column {2 * rc} mm", "qty": 1, "basis": "modelled"},
                       {"type": "item", "item": "Handrail 50 x 50 mm oak (helical)", "qty": round(rail_m / 1000, 2), "unit": "m", "basis": "modelled"}])
    return tree, info


def headroom(lay, storey_h, slab_t=150):
    """Least clear height from the nosing line or a landing to the upper slab's soffit, over every point of the stair
    not under the void. Returns math.inf when the void covers the whole stair."""
    vx0, vy0, vx1, vy1 = lay["void"]
    soffit = storey_h - 0  # finished-floor-to-soffit height of the lower storey (the rise includes the slab)
    worst = math.inf
    r, G = lay["riser"], lay["going"]
    for f in lay["flights"]:
        for k in range(f["n"] - 1):
            nose = f["z0"] + (k + 1) * r
            x, y = _tread_xy(f, k, G)
            cx, cy = x + (f["w"] / 2 if f["axis"] == "y" else G / 2), y + (G / 2 if f["axis"] == "y" else f["w"] / 2)
            if not (vx0 <= cx <= vx1 and vy0 <= cy <= vy1):
                worst = min(worst, soffit - nose)
    for (lx0, ly0, lx1, ly1, lz) in lay["landings"]:
        c = ((lx0 + lx1) / 2, (ly0 + ly1) / 2)
        if not (vx0 <= c[0] <= vx1 and vy0 <= c[1] <= vy1):
            worst = min(worst, soffit - lz)
    return worst


def _tread_xy(f, k, G):
    """The near corner (lower x, lower y) of tread k of a flight."""
    sx, sy = f["start"]
    if f["axis"] == "x":
        return (sx + k * G, sy) if f["dir"] > 0 else (sx - (k + 1) * G, sy)
    return (sx, sy + k * G) if f["dir"] > 0 else (sx, sy - (k + 1) * G)


def build(lay, fin, rise, storey_h=None, upper_tris=None):
    """The stair as a component tree in the stair frame: per flight an RCC waist under painted risers and oak treads
    with nosings, a closed string and a handrail on balusters on the open side, newel posts at the flight ends; the
    quarter landing (L); a guard on the open edges of the upper-floor void. A spiral goes to build_spiral."""
    if lay["kind"] == "spiral":
        return build_spiral(lay, fin, rise)
    from .cad_house import _balusters, _rail, in_wall, HANDRAIL_H, GUARD_H
    r, G = lay["riser"], lay["going"]
    white, oak, metal = FINISHES["paint_warm_white"], FINISHES["oak"], FINISHES["black_metal"]
    kids, rail_m, treads, newels, rail_pts = [], 0.0, 0, 0, []
    for f in lay["flights"]:
        n, w, z0 = f["n"], f["w"], f["z0"] + fin
        sx, sy = f["start"]
        goings = n - 1
        # waist structure: the stepped profile over a soffit parallel to the pitch, extruded across the flight
        slope = r / G
        cos_t = G / math.hypot(G, r)
        prof = [(0.0, 0.0)]
        for k in range(goings):
            prof += [(k * G, (k + 1) * r - TREAD), ((k + 1) * G, (k + 1) * r - TREAD)]
        top = n * r - TREAD  # the last riser rises onto the landing / upper floor, which carries it
        prof += [(goings * G, top), (goings * G, goings * G * slope - WAIST / cos_t), (min(goings * G, (WAIST / cos_t + TREAD) / slope), 0.0)]
        prof = [q for i, q in enumerate(prof) if i == 0 or q != prof[i - 1]]

        def place(s, t, z):  # flight-local (s along the run, t across, z) -> stair frame
            if f["axis"] == "x":
                return ((sx + s) if f["dir"] > 0 else (sx - s), sy + t, z)
            return (sx + t, (sy + s) if f["dir"] > 0 else (sy - s), z)
        if f["axis"] == "x":
            pts = [(place(s, 0, 0)[0], z) for s, z in prof]  # extrude() orders the winding itself
            struct = g.translate(g.extrude(pts, w, "XZ"), 0, sy, z0)
        else:
            pts = [(place(s, 0, 0)[1], z) for s, z in prof]
            struct = g.translate(g.extrude(pts, w, "YZ"), sx, 0, z0)
        kids.append(P.node(f"{f['name']} structure", [(struct, False)], role="structure", material=white))
        for k in range(goings):
            tx, ty = _tread_xy(f, k, G)
            if f["axis"] == "x":
                a = tx - (NOSING if f["dir"] > 0 else 0)
                b = tx + G + (0 if f["dir"] > 0 else NOSING)
                box = g.box(a, sy, z0 + (k + 1) * r - TREAD, b, sy + w, z0 + (k + 1) * r)
            else:
                a = ty - (NOSING if f["dir"] > 0 else 0)
                b = ty + G + (0 if f["dir"] > 0 else NOSING)
                box = g.box(sx, a, z0 + (k + 1) * r - TREAD, sx + w, b, z0 + (k + 1) * r)
            kids.append(P.node(f"Tread {treads + 1}", [(box, False)], role="tread", material=oak))
            treads += 1
        # handrail on the open side (the side away from the stair room's wall): t = w for a flight on the north / west wall
        t_open = 0.0 if f["axis"] == "x" else w  # flight 1 (L) has the wall on its north side; flights along y on x0 / x1-w
        if f["axis"] == "y" and abs(sx - lay["rect"][0]) > 1:  # flight 2 of an L runs on the east wall: open to the west
            t_open = 0.0
        inset = 40 if t_open == 0 else -40
        a = place(-NOSING, t_open + inset, z0 + r + 900)
        b = place(goings * G, t_open + inset, z0 + n * r + 900 - r)
        rail_m += math.dist(a[:2], b[:2])
        rail_pts += [[round(v, 1) for v in a], [round(v, 1) for v in b]]
        kids.append(P.node("Handrail", [(_rail(a, b), False)], role="handrail", material=oak))
        rail_z = lambda s_: a[2] + (b[2] - a[2]) * (s_ + NOSING) / (goings * G + NOSING)  # noqa: E731  rail top over run position s
        for k in range(goings):  # three balusters on every tread, clear of the next nosing: gaps under 100 mm
            for frac in (1 / 6, 1 / 2, 5 / 6):
                s_ = k * G + frac * (G - NOSING)
                q = place(s_, t_open + inset, 0)
                kids.append(P.node("Baluster", [(g.box(q[0] - 9, q[1] - 9, z0 + (k + 1) * r, q[0] + 9, q[1] + 9, rail_z(s_) - 50), False)],
                                   role="baluster", material=metal))
        idx = lay["flights"].index(f)
        ends = ([(-NOSING - 46, z0, a[2] + 100)] if idx == 0 else []) + \
               ([(goings * G + 46, z0 + n * r, b[2] + 100)] if idx == len(lay["flights"]) - 1 else [])
        for s_, zf, zt in ends:  # newels at the stair's foot and head, clear of the nosings
            q = place(s_, t_open + inset, 0)
            kids.append(P.node("Newel post", [(g.box(q[0] - 45, q[1] - 45, zf, q[0] + 45, q[1] + 45, zt), False)], role="newel",
                               material=oak))
            newels += 1
    for (lx0, ly0, lx1, ly1, lz) in lay["landings"]:
        kids.append(P.node("Landing", [(g.box(lx0, ly0, fin + lz - TREAD - 200, lx1, ly1, fin + lz - TREAD), False)], role="structure", material=white))
        kids.append(P.node("Landing finish", [(g.box(lx0, ly0, fin + lz - TREAD, lx1, ly1, fin + lz), False)], role="tread", material=oak))
        # one full-height newel at the landing's inner corner, standing on the floor below and carrying both rails
        kids.append(P.node("Newel post", [(g.box(lx0 - 91, ly0 - 91, fin, lx0 - 1, ly0 - 1, fin + lz + 1000), False)], role="newel", material=oak))
        newels += 1
    # guard round the open edges of the upper-floor well: not where the flight arrives (on y0), not against a wall
    vx0, vy0, vx1, vy1 = lay["void"]
    arrive = [(f["start"][0], f["start"][0] + f["w"]) for f in lay["flights"][-1:]]  # the last flight arrives on y0
    top, glen = fin + rise, 0.0
    edges = [((vx0, vy1 + 40), (vx1, vy1 + 40), (0, 1)), ((vx1 + 40, vy0), (vx1 + 40, vy1), (1, 0)),
             ((vx0 - 40, vy0), (vx0 - 40, vy1), (-1, 0))]
    xa = vx0
    for a0, a1 in sorted(arrive):  # the y0 edge, less the arrival
        if a0 - xa > 200:
            edges.append(((xa, vy0 - 40), (a0, vy0 - 40), (0, -1)))
        xa = max(xa, a1)
    if vx1 - xa > 200:
        edges.append(((xa, vy0 - 40), (vx1, vy0 - 40), (0, -1)))
    for ea, eb, o in edges:
        mid = ((ea[0] + eb[0]) / 2 + o[0] * 160, (ea[1] + eb[1]) / 2 + o[1] * 160)
        if upper_tris and in_wall(mid, upper_tris):
            continue
        ga, gb = (ea[0], ea[1], top + GUARD_H), (eb[0], eb[1], top + GUARD_H)
        kids.append(P.node("Guard rail", [(_rail(ga, gb), False)], role="handrail", material=oak))
        kids += [P.node("Guard baluster", [(m, False)], role="baluster", material=metal) for m in _balusters(ga, gb, lambda t: top)]
        glen += math.dist(ea, eb)
    head = headroom(lay, storey_h if storey_h is not None else rise - 150)
    w = lay["width"]
    info = {"kind": lay["kind"], "risers": lay["risers"], "riser_mm": round(lay["riser"]), "going_mm": round(G), "width_mm": round(w),
            "headroom_mm": None if head == math.inf else round(head), "handrail_mm": HANDRAIL_H, "guard_mm": GUARD_H,
            "guard_m": round(glen / 1000, 2), "rail_points": rail_pts,
            "rules": checks(lay["riser"], G, w, head)}
    info["checks"] = {c["id"]: c["pass"] for c in info["rules"]}
    tree = P.node("Staircase", children=kids, role="stair",
                  bom=[{"type": "item", "item": f"Oak tread {TREAD} mm with {NOSING} mm nosing", "qty": treads, "basis": "modelled"},
                       {"type": "item", "item": "Handrail 50 x 50 mm oak", "qty": round(rail_m / 1000, 2), "unit": "m", "basis": "modelled"},
                       {"type": "item", "item": "Newel post 90 x 90 mm oak", "qty": newels, "basis": "modelled"}])
    return tree, info
