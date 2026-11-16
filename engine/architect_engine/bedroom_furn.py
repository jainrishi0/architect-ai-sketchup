"""Free-standing pieces of the "Beige glass-wardrobe bedroom" recipe (owner reference 39), as real 3D.

Every generator returns a component tree (parts.node) with the furniture frame of the library: front faces -y, back +y,
x across, z up from the floor, sizes in mm. Soft goods (duvet, throw, pillows, rug) are closed height-field slabs, so the
folds, quilting and ribs are geometry, not a picture. Nothing here reads a photograph.
The wall side of the recipe lives in bedroom_suite.py; both share the finishes registered below.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES, PBR

SEG = {1: 4, 2: 8, 3: 12}  # round segments by LOD


LIKE = {"velvet_greige": "fabric_beige", "velvet_deep": "fabric_beige", "duvet_white": "bedding_white", "sheet_cream": "bedding_sand", "throw_charcoal": "fabric_charcoal",
        "boucle_oat": "fabric_boucle", "timber_dark": "walnut", "bust_plaster": "plaster",
        "cream_stone": "marble_white", "bronze_metal": "brushed_steel"}  # the scanned texture of a library finish carries over to the new finish


def _reg(fid, name, cat, rgb, rough=0.6, metal=0.0, alpha=None):
    m = {"id": fid, "name": f"AI {name}", "category": cat, "color": list(rgb), "roughness": rough, "metallic": metal}
    if alpha is not None:
        m["alpha"] = alpha
    base = FINISHES.get(LIKE.get(fid, ""))
    if base and base.get("texture"):
        m["texture"] = dict(base["texture"])
    FINISHES.setdefault(fid, m)
    PBR.setdefault(fid, (rough, metal, None, False))  # every finish has a PBR record (test_materials_pbr)
    return fid


for _a in (("velvet_deep", "Deep Greige Velvet", "Fabric", (176, 158, 134), 0.95), ("velvet_greige", "Greige Velvet", "Fabric", (196, 180, 158), 0.95), ("duvet_white", "Textured White Duvet", "Fabric", (236, 232, 224), 1.0),
           ("sheet_cream", "Cream Percale", "Fabric", (226, 218, 202), 0.9), ("throw_charcoal", "Charcoal Velvet Throw", "Fabric", (66, 62, 60), 0.85),
           ("pillow_greige", "Quilted Greige Linen", "Fabric", (176, 166, 150), 1.0), ("boucle_oat", "Oat Boucle", "Fabric", (200, 190, 172), 1.0),
           ("cream_stone", "Cream Stone", "Stone", (232, 224, 208), 0.7), ("cream_lacquer", "Cream Lacquer", "Paint", (226, 216, 198), 0.35),
           ("timber_dark", "Dark Smoked Oak", "Wood", (88, 66, 50), 0.55), ("black_gloss", "Black Gloss", "Paint", (26, 24, 24), 0.2),
           ("rug_ribbed", "Ribbed Oat Rug", "Fabric", (204, 192, 172), 1.0), ("bust_plaster", "Plaster Bust", "Stone", (234, 230, 222), 0.8)):
    _reg(*_a)
_reg("bronze_metal", "Smoked Bronze Metal", "Metal", (92, 70, 48), 0.3, 1.0)
_reg("bronze_sphere", "Polished Bronze", "Metal", (156, 112, 66), 0.12, 1.0)
_reg("opal_glass", "Opal Glass", "Glass", (246, 238, 220), 0.4, 0.0, 0.9)
_reg("smoked_glass", "Smoked Glass", "Glass", (34, 30, 28), 0.05, 0.0, 0.78)
_reg("bronze_mirror", "Smoked Bronze Mirror", "Glass", (74, 58, 48), 0.04, 1.0)
_reg("mirror_clear", "Mirror", "Glass", (190, 196, 200), 0.02, 1.0)


def _grp(name, meshes, mat, role="furniture", smooth=False):
    meshes = [m for m in meshes if m is not None]
    return P.node(name, [(m, smooth) for m in meshes], role=role, material=(FINISHES[mat] if isinstance(mat, str) else mat)) if meshes else None


def _wrap(name, kids, role="furniture", bom=None):
    return P.node(name, [], children=[k for k in kids if k], role=role,
                  bom=[{"type": "item", "item": bom or name, "qty": 1, "basis": "estimate"}])


def _fix(m):
    if g.check(m) == (True, False):
        m.f = [list(reversed(f)) for f in m.f]
    return m


def _rotz(m, deg, cx=0.0, cy=0.0):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return m.transformed(lambda p: (cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c, p[2]))


def sphere(r, seg=12, at=(0, 0, 0), sy=1.0, sz=1.0):
    prof = [(0.0, -r)] + [(r * math.sin(math.pi * k / seg), -r * math.cos(math.pi * k / seg)) for k in range(1, seg)] + [(0.0, r)]
    prof = [(a, b * sz) for a, b in prof]
    m = g.lathe(prof, max(8, seg * 2))
    if sy != 1.0:
        m = m.transformed(lambda p: (p[0], p[1] * sy, p[2]))
    return g.translate(m, *at)


def tube(path, r, seg=8):
    """Round rod along a polyline: one frustum per leg."""
    out = g.Mesh()
    for a, b in zip(path, path[1:]):
        if math.dist(a, b) < 0.5:
            continue
        f = g.frustum(a, b, r, r, seg)
        base = len(out.v)
        out.v += f.v
        out.f += [[i + base for i in fc] for fc in f.f]
    return out


def slab(xs, ys, top, bottom, mapping=None):
    """Closed, outward height-field slab. xs / ys: sample coordinates; top / bottom: f(x, y) -> z; mapping: optional
    (x, y) -> (X, Y) bending of the plan (a rotated or draped strip); the heights are taken at the unmapped (x, y)."""
    nx, ny = len(xs), len(ys)
    mp = mapping or (lambda x, y: (x, y))
    T = [[(*mp(x, y), top(x, y)) for y in ys] for x in xs]
    B = [[(*mp(x, y), min(bottom(x, y), top(x, y) - 1.0)) for y in ys] for x in xs]
    m = g.Mesh()
    for i in range(nx - 1):
        for j in range(ny - 1):
            m.poly([T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]])
            m.poly([B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]])
    for i in range(nx - 1):  # front (j = 0) and back (j = ny - 1)
        m.poly([B[i][0], B[i + 1][0], T[i + 1][0], T[i][0]])
        m.poly([B[i + 1][-1], B[i][-1], T[i][-1], T[i + 1][-1]])
    for j in range(ny - 1):  # left (i = 0) and right
        m.poly([B[0][j + 1], B[0][j], T[0][j], T[0][j + 1]])
        m.poly([B[-1][j], B[-1][j + 1], T[-1][j + 1], T[-1][j]])
    return _fix(m)


def _grid(a, b, n):
    return [a + (b - a) * k / n for k in range(n + 1)]


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ---- bed ----------------------------------------------------------------------------------------------------------
def _rr_prism(x0, y0, x1, y1, r_front, r_back, z0, z1, seg):
    pts = (g.arc_points(x1 - r_front, y0 + r_front, r_front, -90, 0, seg) + g.arc_points(x1 - r_back, y1 - r_back, r_back, 0, 90, seg)
           + g.arc_points(x0 + r_back, y1 - r_back, r_back, 90, 180, seg) + g.arc_points(x0 + r_front, y0 + r_front, r_front, 180, 270, seg))
    return _fix(g.translate(g.extrude(pts, z1 - z0, "XY"), 0, 0, z0))


def platform_bed(mw=1800, ml=2000, lod=2, **_):
    """Low platform bed (reference 39): velvet base with fully rounded corners on a recessed smoked-bronze plinth, a
    headboard of two stacked rounded pads wider than the mattress (about 1.05 m high), white duvet with real folds,
    a diagonal charcoal throw across the foot, two quilted pillows and a bolster. Origin at the foot-left corner of the
    base; the head is at +y. Top of the mattress is 660 mm."""
    s = SEG[lod]
    BW, BD = mw + 160, ml + 90
    ztop = 660.0
    kids = []
    base = [_rr_prism(0, 0, BW, BD, 330, 70, 70, 400, s)]
    plinth = [_rr_prism(46, 46, BW - 46, BD - 20, 290, 40, 0, 72, s)]
    kids.append(_grp("Bed base", base, "velvet_greige", role="bed", smooth=False))
    kids.append(_grp("Bed plinth", plinth, "bronze_metal", role="bed"))
    mat = g.translate(g.rounded_box(mw, ml - 40, 262, 60, 3), 80, 70, 398)
    kids.append(_grp("Mattress", [mat], "sheet_cream", role="bed", smooth=True))
    # headboard: lower big pad and an inner pad in front of it, both radiused on every edge
    hb0 = g.translate(g.rounded_box(BW + 380, 80, 1060, 38, 3), -190, BD + 80, 90)
    hb1 = g.translate(g.rounded_box(BW + 160, 130, 700, 50, 3), -80, BD - 50, 250)
    kids.append(_grp("Headboard pad lower", [hb0], "velvet_deep", role="bed", smooth=True))
    kids.append(_grp("Headboard pad upper", [hb1], "velvet_greige", role="bed", smooth=True))
    # duvet: fold-wave height field, edges rolled down over the mattress sides and foot
    xa, xb, ya, yb = 80 - 55, 80 + mw + 55, 30.0, 1460.0

    def duv(x, y):
        e = min(x - xa, xb - x, y - ya, (yb - y) * 1.6)
        roll = 150 * (1 - _smooth(e / 70)) ** 1.5
        fold = 22 * math.sin(x / 120 + y / 230) + 14 * math.sin(x / 68 - y / 95 + 1.3) + 8 * math.sin(y / 41 + x / 210)
        lap = 24 * math.exp(-((y - 760) / 140) ** 2)  # the turned-back edge across the bed
        return ztop + 54 + fold * min(1.0, e / 90) + lap - roll
    kids.append(_grp("Duvet", [slab(_grid(xa, xb, 20 + 2 * s), _grid(ya, yb, 22 + 2 * s), duv, lambda x, y: duv(x, y) - 52)],
                     "duvet_white", role="bed", smooth=True))
    sx0, sx1, sy0, sy1 = 80 - 20, 80 + mw + 20, 1380.0, 1960.0

    def sheet(x, y):
        e = min(x - sx0, sx1 - x, y - sy0, sy1 - y)
        return ztop + 40 + 22 * _smooth((y - 1380) / 160) + 7 * math.sin(x / 90 + y / 150) * min(1, e / 60) - 70 * (1 - _smooth(e / 40))
    kids.append(_grp("Top sheet", [slab(_grid(sx0, sx1, 14 + s), _grid(sy0, sy1, 6 + s // 2), sheet, lambda x, y: ztop - 4)],
                     "sheet_cream", role="bed", smooth=True))
    # pillows: two quilted, leaning on the headboard; bolster in front
    pw, pd = 760, 500
    for k, px in enumerate((80 + mw * 0.26 - pw / 2, 80 + mw * 0.74 - pw / 2)):
        def pil(x, y, k=k):
            ux, uy = (x - px) / pw, (y - 1500) / pd
            env = max(0.0, 1 - abs(2 * ux - 1) ** 3.2) * max(0.0, 1 - abs(2 * uy - 1) ** 3.2)
            quilt = -2.5 * abs(math.sin(math.pi * (x + y) / 62)) - 2.5 * abs(math.sin(math.pi * (x - y) / 62))
            return ztop + 12 + 240 * env * (0.55 + 0.7 * uy) + quilt * env + 4 * math.sin(x / 40 + k)
        kids.append(_grp(f"Pillow {k + 1}", [slab(_grid(px, px + pw, 12 + s), _grid(1500, 1500 + pd, 8 + s), pil, lambda x, y: ztop + 2)],
                         "pillow_greige", role="bed", smooth=True))
    bx = 80 + mw * 0.5
    bol = g.frustum((bx - 250, 1330, ztop + 108), (bx + 250, 1330, ztop + 108), 62, 62, 4 * s)
    bol_end = [g.frustum((bx + sg * 250, 1330, ztop + 108), (bx + sg * 275, 1330, ztop + 108), 62, 48, 4 * s) for sg in (-1, 1)]
    kids.append(_grp("Bolster", [bol] + bol_end, "pillow_greige", role="bed", smooth=True))
    # throw: a diagonal strip across the foot, wrapped over the front edge and hanging down the base
    th, tw, tl = 24.0, 820.0, 2100.0
    cx, cy = 80 + mw * 0.56, 560.0
    c, sn = math.cos(math.radians(32)), math.sin(math.radians(32))
    r0 = 24.0

    def tmap(u, v):
        return cx + (u - tl / 2) * c - (v - tw / 2) * sn, cy + (u - tl / 2) * sn + (v - tw / 2) * c

    def tsurf(u, v):
        x, y = tmap(u, v)
        return x, y

    def tpos(u, v):
        x, y = tmap(u, v)
        fold = 11 * math.sin(u / 95 + v / 160) + 7 * math.sin(u / 53 - v / 70 + .7) + 5 * math.sin(v / 37)
        z = max(ztop + 62, duv(*tmap(u, v)) + 24) + 0.5 * fold if (xa < x < xb and ya < y < yb) else ztop + 62 + fold
        if y >= 30:
            return x, y, z
        s_ = 30 - y
        if s_ <= r0 * math.pi / 2:
            ph = s_ / r0
            return x, 30 - r0 * math.sin(ph), z - r0 + r0 * math.cos(ph)
        return x, 30 - r0, z - r0 - (s_ - r0 * math.pi / 2) * 0.9

    us, vs = _grid(0, tl, 24 + 2 * s), _grid(0, tw, 6 + s // 2)
    T = [[tpos(u, v) for v in vs] for u in us]
    Tz = [[(p[0], p[1], max(p[2], 440.0)) for p in row] for row in T]  # never into the base
    tm = g.Mesh()
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            top_q = [Tz[i][j], Tz[i + 1][j], Tz[i + 1][j + 1], Tz[i][j + 1]]
            tm.poly(top_q)
            tm.poly([(p[0], p[1], p[2] - th) for p in reversed(top_q)])
    for i in range(len(us) - 1):
        for (j, sg) in ((0, 1), (len(vs) - 1, -1)):
            a, b = Tz[i][j], Tz[i + 1][j]
            q = [(a[0], a[1], a[2] - th), (b[0], b[1], b[2] - th), b, a]
            tm.poly(q if sg > 0 else list(reversed(q)))
    for j in range(len(vs) - 1):
        for (i, sg) in ((0, 1), (len(us) - 1, -1)):
            a, b = Tz[i][j], Tz[i][j + 1]
            q = [(a[0], a[1], a[2] - th), a, b, (b[0], b[1], b[2] - th)]
            tm.poly(q if sg > 0 else list(reversed(q)))
    kids.append(_grp("Throw", [_fix(tm)], "throw_charcoal", role="bed", smooth=True))
    return _wrap("Platform bed", kids, role="bed", bom=f"Platform bed {mw} x {ml} with stacked headboard pads, bedding and throw")


# ---- bedside, lamp, bust ----------------------------------------------------------------------------------------
def table_lamp_stone(lod=2, **_):
    """Cream stone block lamp with a U cut-out holding two black beads, black stem, cone linen shade (emits light)."""
    s = SEG[lod]
    prof = [(-110, 0), (110, 0), (110, 300), (50, 300), (50, 120), (-50, 120), (-50, 300), (-110, 300)]  # U slot open at the top
    blk = g.translate(g.extrude(prof, 130, "XZ"), 0, -65, 0)
    stem = g.frustum((0, 0, 300), (0, 0, 420), 7, 7, 8)
    shade = g.frustum((0, 0, 420), (0, 0, 640), 205, 115, 4 * s)
    beads = [sphere(26, 6, (0, 0, 190 + 70 * k)) for k in range(2)]
    kids = [_grp("Lamp block", [blk], "cream_stone"), _grp("Lamp beads", beads, "black_gloss", smooth=True),
            _grp("Lamp stem", [stem], "black_metal"), _grp("Lamp shade", [shade], "lampshade_linen", smooth=True)]
    n = _wrap("Stone table lamp", kids, role="light")
    n["light"] = {"lumens": 400, "kelvin": 2700, "watts": 6}
    return n


def bedside_drum(r=270, h=540, lod=2, **_):
    """Round cream drum bedside with two drawers (shadow grooves, brass knobs), a dark top and a lamp standing on it."""
    s = SEG[lod]
    body = g.translate(g.lathe([(0.01, 0), (r - 6, 0), (r, 6), (r, h - 40), (r - 4, h - 40), (0.01, h - 40)], 6 * s), 0, 0, 0)
    top = g.lathe([(0.01, h - 40), (r, h - 40), (r, h), (0.01, h)], 6 * s)
    grooves = [g.lathe([(r - 1, z), (r + 1.5, z), (r + 1.5, z + 5), (r - 1, z + 5)], 6 * s) for z in (h * 0.36, h * 0.64)]
    knobs = [sphere(15, 5, (0, -(r + 6), z)) for z in (h * 0.5 - h * 0.14, h * 0.5 + h * 0.14)]
    kids = [_grp("Drum body", [body], "cream_lacquer", role="bedside", smooth=True), _grp("Drum top", [top], "black_gloss", role="bedside"),
            _grp("Drawer joints", grooves, "timber_dark", role="bedside"), _grp("Knobs", knobs, "brass", role="bedside", smooth=True)]
    lamp = table_lamp_stone(lod)
    lamp["at"] = [0, 0, h]
    kids.append(lamp)
    return _wrap("Round drum bedside", kids, role="bedside")


def bust_block(lod=2, **_):
    """Upholstered block (520 x 520 x 540) with a classical bust on top: plaster head, neck and shoulders; one black cheek."""
    s = SEG[lod]
    blk = g.translate(g.rounded_box(520, 520, 540, 40, 3), -260, -260, 0)
    z0 = 540
    sh = g.translate(g.rounded_box(250, 130, 110, 40, 2), -125, -65, z0)
    neck = g.frustum((0, 0, z0 + 100), (0, 0, z0 + 190), 42, 36, 8)
    head = sphere(78, 8, (0, 0, z0 + 270), sy=1.12, sz=1.2)
    nose = g.box(-9, -86, z0 + 258, 9, -66, z0 + 300)
    hair = sphere(84, 6, (0, 14, z0 + 300), sy=1.0, sz=0.5)
    patch = g.box(18, -90, z0 + 250, 60, -70, z0 + 318)
    kids = [_grp("Bust block", [blk], "velvet_greige", role="bedside", smooth=True),
            _grp("Bust", [sh, neck, head, nose, hair], "bust_plaster", role="decor", smooth=True),
            _grp("Bust shadow patch", [patch], "black_gloss", role="decor")]
    return _wrap("Bust on upholstered block", kids, role="bedside")


# ---- bench ----------------------------------------------------------------------------------------------------------
def bench_oval(lod=2, length=1300, depth=560, **_):
    """Oval boucle bench: a pill-shaped seat, a round seat pad on one end and a bolster arm on the other, one polished
    bronze sphere foot and one dark timber block leg (reference 39)."""
    s = SEG[lod]
    zs = 250
    seat = g.translate(g.rounded_box(length, depth, 200, 98, 3), 0, 0, zs)
    pad = g.translate(g.rounded_box(300, 300, 90, 42, 3), 150, depth / 2 - 150, zs + 200)
    bolster = g.frustum((length - 170, 50, zs + 270), (length - 170, depth - 50, zs + 270), 78, 78, 4 * s)
    sphere_f = sphere(130, 10, (length - 200, depth / 2, 130))
    leg = g.box(110, depth / 2 - 90, 0, 230, depth / 2 + 90, zs + 6)
    kids = [_grp("Bench seat", [seat], "boucle_oat", role="bench", smooth=True), _grp("Seat pad", [pad], "boucle_oat", role="bench", smooth=True),
            _grp("Bolster arm", [bolster], "boucle_oat", role="bench", smooth=True),
            _grp("Sphere foot", [sphere_f], "bronze_sphere", role="bench", smooth=True), _grp("Timber leg", [leg], "timber_dark", role="bench")]
    return _wrap("Oval boucle bench", kids, role="bench")


# ---- rug --------------------------------------------------------------------------------------------------------------
def rug_ribbed(w=3200, d=2800, lod=2, **_):
    """Large oat rug with a wavy rib: 16 mm pile, ribs every 75 mm that drift sideways, soft rounded edge. Origin at its corner."""
    s = SEG[lod]

    def top(x, y):
        e = min(x, w - x, y, d - y)
        rib = 9.0 * math.sin(2 * math.pi * (y + 45 * math.sin(x / 520)) / 100)
        return 14 + rib * min(1.0, e / 30) - 8 * (1 - _smooth(e / 12))
    xs = [0, 8] + _grid(24, w - 24, int(w / 110)) + [w - 8, w]
    ys = [0, 8] + _grid(24, d - 24, int(d / 15)) + [d - 8, d]
    return _wrap("Ribbed rug", [_grp("Rug pile", [slab(xs, ys, top, lambda x, y: 0.0)], "rug_ribbed", role="rug", smooth=True)], role="rug")


# ---- split AC --------------------------------------------------------------------------------------------------------
def split_ac(w=900, h=290, d=215, lod=2, **_):
    """Wall split air-conditioner: soft cream case, dark louvre slot, a small display. Wall side at y = d (back), front -y."""
    case = g.translate(g.rounded_box(w, d, h, 40, 3), 0, 0, 0)
    slot = g.box(w * 0.08, -2, h * 0.1, w * 0.92, 6, h * 0.22)
    disp = g.box(w * 0.82, -2, h * 0.62, w * 0.9, 1, h * 0.7)
    kids = [_grp("AC case", [case], "cream_lacquer", role="ac", smooth=True), _grp("AC louvre", [slot], "black_gloss", role="ac"),
            _grp("AC display", [disp], "led_emitter", role="ac")]
    return _wrap("Split AC", kids, role="ac")


# ---- ceiling lights (top at z = 0, hanging down) ---------------------------------------------------------------------
def _light(name, kids, lm, kelvin, w):
    n = _wrap(name, kids, role="light", bom=f"{name} {w} W, {lm} lm, {kelvin} K")
    n["light"] = {"lumens": lm, "kelvin": kelvin, "watts": w}
    return n


def _bezier(p0, p1, p2, p3, n):
    out = []
    for k in range(n + 1):
        t = k / n
        w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        out.append(tuple(w[0] * p0[i] + w[1] * p1[i] + w[2] * p2[i] + w[3] * p3[i] for i in range(3)))
    return out


def loop_pendant(span=1600, drop=600, lod=2, **_):
    """Sculptural loop pendant (reference 39): four 13 mm black rods leave the ceiling at four spread points, run down and swing
    through smooth U curves (cubic Bezier, no kinks) up into the ends of two crossing straight, level linear LED bars (about
    1.6 m and 1.1 m, `span` = the long bar). Top of the fixture at z = 0 (ceiling), bars `drop` below it."""
    s = SEG[lod]
    L1, L2 = float(span), float(span) * 0.69
    ang = math.radians(24)
    c, sn = math.cos(ang), math.sin(ang)
    bars = [((-L1 / 2, 0.0), (L1 / 2, 0.0)), ((-L2 / 2 * c, -L2 / 2 * sn), (L2 / 2 * c, L2 / 2 * sn))]
    ends = [bars[0][0], bars[0][1], bars[1][0], bars[1][1]]
    reach = min(900.0, L1 * 0.56)
    dirs = [(-0.95, 0.5), (0.9, -0.55), (-0.45, -0.9), (0.85, 0.5)]
    anchors = [(e[0] + reach * d[0], e[1] + reach * d[1], 0.0) for e, d in zip(ends, dirs)]
    zb = [-drop, -drop - 35, -drop, -drop - 35]
    depth = (1.0, 0.8, 1.15, 0.9)  # how far each U swings below its bar
    rods = []
    for (ax, ay, _z), (ex, ey), bz, dd in zip(anchors, ends, zb, depth):
        low = bz - 520 * dd
        path = _bezier((ax, ay, 0.0), (ax, ay, low * 1.05), (ex, ey, low * 1.05), (ex, ey, bz), 14 * s)
        rods.append(tube(path, 6.5, 10))
    cases, leds = [], []
    for (a, b), z in zip(bars, (zb[0], zb[3])):
        ang_ = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        L = math.dist(a, b)
        cx_, cy_ = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        cases.append(g.translate(_rotz(g.box(-L / 2, -17, -17, L / 2, 17, 17), ang_), cx_, cy_, z))
        leds.append(g.translate(_rotz(g.box(-L / 2 + 14, -13, -20, L / 2 - 14, 13, -17), ang_), cx_, cy_, z))
    kids = [_grp("Loop rods", rods, "black_metal", role="pendant", smooth=True), _grp("Bar bodies", cases, "black_metal", role="pendant"),
            _grp("LED bars", leds, "led_emitter", role="emitter"),
            _grp("Ceiling roses", [g.frustum((ax, ay, 0), (ax, ay, -26), 22, 22, 10) for ax, ay, _z in anchors], "black_metal", role="pendant")]
    return _light("Loop pendant", kids, 3600, 3000, 36)


def globe_string(centres=(850, 1070, 1290, 1790, 2060), r=92, lod=2, **_):
    """Vertical string of five opal globes on one thin black cord (drops are to the globe centres, from the ceiling)."""
    s = SEG[lod]
    cord = g.frustum((0, 0, 0), (0, 0, -(centres[-1] + r)), 2.5, 2.5, 6)
    globes = [sphere(r, 6 + s, (0, 0, -c)) for c in centres]
    caps = [g.frustum((0, 0, -c + r - 4), (0, 0, -c + r + 18), 14, 14, 8) for c in centres]
    kids = [_grp("Globe cord", [cord], "black_metal", role="pendant"), _grp("Opal globes", globes, "opal_glass", role="emitter", smooth=True),
            _grp("Globe caps", caps, "black_metal", role="pendant")]
    return _light("Opal globe string", kids, 1500, 2700, 15)
