"""Free-standing pieces of the "Beige glass-wardrobe bedroom" recipe (owner reference 39), as real 3D.

Every generator returns a component tree (parts.node) with the furniture frame of the library: front faces -y, back +y,
x across, z up from the floor, sizes in mm. Soft goods (duvet, throw, pillows, rug) are closed height-field slabs, so the
folds, quilting and ribs are geometry, not a picture. Nothing here reads a photograph.
The wall side of the recipe lives in bedroom_suite.py; both share the finishes registered below.
"""

import copy
import json
import math
import os

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES, PBR

SEG = {1: 4, 2: 8, 3: 12}  # round segments by LOD

# Real bedding (duvet, sheet, two pillows) made from a library bed model by the owner's kit script; it lives on A: beside the model
# library (never in git). When the file is missing the generated bedding below is used.
KIT_DIR = os.path.join(os.environ.get("ARCHITECT_AI_MODELS") or r"A:\SKETCHUP\ArchitectAI Models", "_kits")
KIT = os.path.join(KIT_DIR, "bedding_kit.skp")
KIT_MATTRESS = (1600.0, 1950.0)  # the mattress the kit was cut from (x, y)
_KIT_H = []


def _kit_height():
    """f(kx, ky) -> top of the real bedding (mm above the mattress top, kit frame) or None; None itself when there is no kit."""
    if not _KIT_H:
        fn = None
        try:
            if os.path.isfile(KIT):
                with open(os.path.join(KIT_DIR, "bedding_kit_heights.json"), encoding="utf-8") as fh:
                    d = json.load(fh)
                x0, y0, st, nx, ny, zz = d["x0"], d["y0"], d["step"], d["nx"], d["ny"], d["z"]

                def fn(kx, ky):
                    i, j = (kx - x0) / st, (ky - y0) / st
                    if not (0 <= i < nx - 1 and 0 <= j < ny - 1):
                        return None
                    i0, j0 = int(i), int(j)
                    vals = [zz[i0][j0], zz[i0 + 1][j0], zz[i0][j0 + 1], zz[i0 + 1][j0 + 1]]
                    if any(v is None for v in vals):
                        return None
                    u, v = i - i0, j - j0
                    return (vals[0] * (1 - u) + vals[1] * u) * (1 - v) + (vals[2] * (1 - u) + vals[3] * u) * v
        except (OSError, ValueError, KeyError, IndexError):
            fn = None
        _KIT_H.append(fn)
    return _KIT_H[0]


LIKE = {"timber_dark": "walnut", "bust_plaster": "plaster", "cream_stone": "marble_white"}  # baked library picture carried over
# Fabric finishes take the library's scanned weave, recoloured (tint) to the finish colour at its real tile size.
TINT = {"velvet_greige": "bedding_sand", "velvet_deep": "bedding_sand", "velvet_cream": "bedding_sand", "throw_charcoal": "bedding_sand",
        "bolster_greige": "bedding_sand", "duvet_white": "fabric_beige", "sheet_cream": "bedding_sand", "pillow_greige": "fabric_weave",
        "boucle_oat": "fabric_boucle", "bench_pad": "fabric_boucle", "rug_ribbed": "rug_wool"}


def _reg(fid, name, cat, rgb, rough=0.6, metal=0.0, alpha=None):
    m = {"id": fid, "name": f"AI {name}", "category": cat, "color": list(rgb), "roughness": rough, "metallic": metal}
    if alpha is not None:
        m["alpha"] = alpha
    base = FINISHES.get(LIKE.get(fid, "") or TINT.get(fid, ""))
    if base and base.get("texture"):
        m["texture"] = copy.deepcopy(base["texture"])
        if fid in TINT and m["texture"].get("maps", {}).get("diff_src"):
            m["texture"]["maps"]["diff"] = m["texture"]["maps"].pop("diff_src")  # the raw scan, recoloured by the tint (not a baked picture)
            m["texture"]["tint"], m["texture"]["baked"] = True, False
            if fid == "rug_ribbed":  # own manifest set (textures.json "poly_wool_fine"): the same scan at half scale, a fine loop pile
                m["texture"]["set"], m["texture"]["tile_mm"] = "poly_wool_fine", [135.1, 137.8]
    FINISHES.setdefault(fid, m)
    PBR.setdefault(fid, (rough, metal, None, False))  # every finish has a PBR record (test_materials_pbr)
    return fid


for _a in (("velvet_deep", "Deep Greige Velvet", "Fabric", (190, 178, 160), 0.9), ("velvet_greige", "Light Greige Velvet", "Fabric", (212, 202, 186), 0.9), ("duvet_white", "Crinkled Grey-Beige Duvet", "Fabric", (164, 158, 150), 1.0),
           ("sheet_cream", "Cream Percale", "Fabric", (236, 226, 208), 0.9), ("throw_charcoal", "Charcoal Velvet Throw", "Fabric", (56, 50, 46), 0.95),
           ("pillow_greige", "Grey-Beige Jacquard", "Fabric", (216, 208, 196), 1.0), ("velvet_cream", "Greige Velvet Tray", "Fabric", (200, 188, 174), 0.9), ("bolster_greige", "Greige Bolster", "Fabric", (168, 154, 136), 0.95),
           ("bench_pad", "Stone Bench Pad", "Fabric", (222, 214, 200), 1.0), ("boucle_oat", "Oat Boucle", "Fabric", (226, 216, 198), 1.0),
           ("cream_stone", "Cream Stone", "Stone", (232, 224, 208), 0.7), ("cream_lacquer", "Cream Lacquer", "Paint", (226, 216, 198), 0.35),
           ("timber_dark", "Dark Smoked Oak", "Wood", (88, 66, 50), 0.55), ("black_gloss", "Black Gloss", "Paint", (26, 24, 24), 0.2),
           ("rug_ribbed", "Loop-Pile Tweed Rug", "Fabric", (196, 190, 180), 1.0), ("rug_base", "Rug Wave Lines", "Fabric", (178, 172, 162), 1.0), ("bust_plaster", "Plaster Bust", "Stone", (234, 230, 222), 0.8)):
    _reg(*_a)
_reg("bronze_metal", "Smoked Bronze Metal", "Metal", (92, 70, 48), 0.3, 1.0)
_reg("bronze_gold", "Brushed Bronze Gold", "Metal", (128, 110, 74), 0.4, 1.0)
_reg("bronze_sphere", "Polished Bronze", "Metal", (156, 112, 66), 0.12, 1.0)
_reg("led_white", "LED White Emitter", "Lighting", (255, 255, 255), 0.5)
_reg("opal_glass", "Opal Glass", "Glass", (246, 238, 220), 0.4, 0.0, 0.9)
_reg("champagne_glass", "Champagne Glass", "Glass", (232, 208, 168), 0.35, 0.0, 0.92)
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
def _rr_pts(x0, y0, x1, y1, rf, rb, seg):
    rf, rb = max(rf, 2.0), max(rb, 2.0)
    return (g.arc_points(x1 - rf, y0 + rf, rf, -90, 0, seg) + g.arc_points(x1 - rb, y1 - rb, rb, 0, 90, seg)
            + g.arc_points(x0 + rb, y1 - rb, rb, 90, 180, seg) + g.arc_points(x0 + rf, y0 + rf, rf, 180, 270, seg))


def _pad(x0, y0, x1, y1, rf, rb, z0, z1, er, seg, esteps=4):
    """Upholstered pad: rounded-rectangle plan (radius rf at the front corners, rb at the back) with every top and bottom edge
    radiused by er (a quarter circle in `esteps` steps). Shade it smooth."""
    er = min(er, (z1 - z0) / 2 - 0.1, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1)
    rf, rb = min(rf, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1), min(rb, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1)
    prof = [(er * (1 - math.sin(math.pi / 2 * k / esteps)), z0 + er * (1 - math.cos(math.pi / 2 * k / esteps))) for k in range(esteps + 1)]
    prof += [(er * (1 - math.cos(math.pi / 2 * k / esteps)), z1 - er + er * math.sin(math.pi / 2 * k / esteps)) for k in range(esteps + 1)]
    rings = [[(*p, z) for p in _rr_pts(x0 + i, y0 + i, x1 - i, y1 - i, rf - i, rb - i, seg)] for i, z in prof]
    m = g.Mesh()
    m.poly(list(reversed(rings[0])))
    for a, b in zip(rings, rings[1:]):
        n = len(a)
        for k in range(n):
            m.poly([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
    m.poly(rings[-1])
    return _fix(m)


def _vpad(x0, x1, zb, zt, y0, y1, r_top, r_bot, er, seg):
    """Upright pad (headboard panel): outline in x-z with rounded top corners, thickness y0..y1, radiused edges."""
    m = _pad(x0, zb, x1, zt, r_bot, r_top, y0, y1, er, seg)
    return _fix(m.transformed(lambda p: (p[0], p[2], p[1])))


_WR = [(1.0, 0.35, 0.2), (1.35, 1.25, 1.7), (0.85, 2.3, 3.1), (1.7, 2.9, 4.4), (1.15, 0.8, 5.3), (0.72, 1.9, 0.9)]


def _wrinkle(x, y, amp, wl=120.0):
    """Deterministic small-wrinkle noise (sum of six crossed waves), about +-amp."""
    s = 0.0
    for k, (f, a, p) in enumerate(_WR):
        s += math.sin((x * math.cos(a) + y * math.sin(a)) * 2 * math.pi / (wl * f) + p) / (1 + 0.25 * k)
    return amp * s / 2.4


def _axis(a, b, n_in, d_lo, n_out, d_hi=None):
    """Samples a-d_lo .. b+d_hi: even inside, quarter-circle spacing (dense near the tip) in the outer drape zones."""
    d_hi = d_lo if d_hi is None else d_hi
    ang = [math.pi / 2 * k / n_out for k in range(n_out + 1)]
    lo = [a - d_lo * math.sin(t) for t in ang][::-1] if d_lo > 0 else [a]
    hi = [b + d_hi * math.sin(t) for t in ang] if d_hi > 0 else [b]
    return lo[:-1] + _grid(a, b, n_in) + hi[1:]


def _capsule(length, r, seg, at, axis="x"):
    """Cylinder with domed ends, centred on `at`, along x or y."""
    k = max(3, seg // 2)
    prof = [(0.0, -length / 2 - r)] + [(r * math.sin(math.pi / 2 * j / k), -length / 2 - r * math.cos(math.pi / 2 * j / k)) for j in range(1, k + 1)]
    prof += [(r * math.sin(math.pi / 2 * j / k), length / 2 + r * math.cos(math.pi / 2 * j / k)) for j in range(k - 1, -1, -1)]
    m = g.lathe(prof, max(10, seg * 2))
    m = m.transformed((lambda p: (p[2], p[1], p[0])) if axis == "x" else (lambda p: (p[0], p[2], p[1])))
    return _fix(g.translate(m, *at))


def _ruched(length, r, seg, at):
    """Bolster along x: gathered cross-seams every ~55 mm and pinched, ruched ends."""
    n = 26
    half = length / 2
    prof = [(0.0, -half - 34)]
    for j in range(n + 1):
        z = -half + length * j / n
        t = abs(z) / half
        pinch = 1.0 if t < 0.8 else max(0.34, 1 - ((t - 0.8) / 0.2) ** 1.6 * 0.66)
        prof.append((r * pinch * (1 + 0.012 * math.cos(z / 27.5 * math.pi)), z))
    prof += [(r * 0.26, half + 18), (0.0, half + 30)]
    m = g.lathe(prof, max(12, seg * 3))
    m = m.transformed(lambda p: (p[2], p[1], p[0]))
    return _fix(g.translate(m, *at))


def platform_bed(mw=1800, ml=2000, lod=2, **_):
    """Bed of reference 39: a deep upholstered tray (flat 150 mm rim all round, foot radius 400, piped seam) on a recessed
    bronze-gold plinth band, a separate radiused mattress block, a wide back pad with rounded top corners and an inner pad with
    a raised frame, rumpled grey-beige duvet, a long charcoal-taupe velvet throw with parallel folds spilling over the foot and
    the left side, two leaning jacquard pillows and a ruched bolster. Origin at the foot-left corner of the tray; the head is at +y."""
    s = SEG[lod]
    mw, ml = min(float(mw), 1600.0), min(float(ml), 1950.0)  # photo: mattress about 1.6 x 1.95 on a tray with a 120 rim
    X0, Y0 = 120.0, 120.0
    BW, BD = mw + 240.0, ml + 210.0
    ztop = 660.0
    kids = []
    kids.append(_grp("Bed tray", [_pad(0, 0, BW, BD, 560, 60, 36, 350, 58, 4 * s, 5)], "velvet_cream", role="bed", smooth=True))
    kids.append(_grp("Bed plinth", [_pad(36, 36, BW - 36, BD - 24, 524, 40, 0, 38, 4, 3 * s, 1)], "bronze_gold", role="bed"))
    pip = [(*p, 351.0) for p in _rr_pts(36, 36, BW - 36, BD - 36, 524, 40, 4 * s)]
    kids.append(_grp("Bronze band", [_pad(-3, -3, BW + 3, BD + 3, 563, 63, 98, 136, 2, 3 * s, 1)], "bronze_gold", role="bed"))  # flat 38 mm band on the tray wall
    kids.append(_grp("Shadow line", [_pad(-2, -2, BW + 2, BD + 2, 562, 62, 138, 146, 2, 3 * s, 1)], "black_gloss", role="bed"))
    kids.append(_grp("Rim piping", [tube(pip + pip[:1], 8.0, 6)], "velvet_deep", role="bed", smooth=True))
    kids.append(_grp("Mattress", [_pad(X0, Y0, X0 + mw, Y0 + ml, 330, 40, 342, ztop, 50, 3 * s)], "sheet_cream", role="bed", smooth=True))
    # headboard: wide back pad, then an inner pad with a raised frame
    bx0, bx1 = 60.0, 2460.0  # photo: the tray is left-aligned in the 2.4 m back pad (tray starts 60 mm left of it); the right wing holds the bedside
    kids.append(_grp("Headboard back pad", [_vpad(bx0, bx1, 36, 1150, BD + 10, BD + 150, 120, 30, 50, 3 * s)], "velvet_greige", role="bed", smooth=True))
    ix0, ix1 = BW / 2 - (mw + 120) / 2, BW / 2 + (mw + 120) / 2
    kids.append(_grp("Headboard inner pad", [_vpad(ix0, ix1, 190, 1010, BD - 45, BD + 40, 100, 40, 30, 3 * s)], "velvet_greige", role="bed", smooth=True))
    kids.append(_grp("Headboard frame", [_vpad(ix0 + 62, ix1 - 62, 250, 950, BD - 70, BD - 40, 60, 30, 12, 2 * s)], "velvet_greige", role="bed", smooth=True))
    kids.append(_grp("Reading light fitting", [g.frustum((bx1 - 210, BD + 12, 1075), (bx1 - 210, BD - 10, 1075), 26, 26, 12)], "black_gloss", role="bed"))
    # duvet: crinkled, a few big folds, rumpled side drop, corners folding onto the rim
    xa, xb, ya, yb = X0 - 6.0, X0 + mw + 6.0, Y0 - 6.0, Y0 + 1180.0
    DD, HH = 130.0, 290.0

    def duv(x, y):
        ox = max(xa - x, x - xb, 0.0)
        oy = max(ya - y, 0.0)
        ot = max(y - yb, 0.0)
        o = math.hypot(ox, oy)
        pl = 1 + 0.22 * (1 + math.sin((x if oy >= ox else y) / 41.0 + 1.1 * math.sin(y / 90.0 + x / 120.0))) * min(1.0, o / 30.0)
        corner = 1 + 0.5 * min(1.0, ox * oy / 2600.0)  # the corner hangs deeper and folds onto the rim
        drop = pl * corner * max(HH * (1 - math.sqrt(max(0.0, 1 - min(1.0, o / DD) ** 2))),
                                 46 * (1 - math.sqrt(max(0.0, 1 - min(1.0, ot / 40) ** 2))))
        e = min(x - xa, xb - x, y - ya)
        calm = 1 - 0.7 * _smooth((y - 900) / 320)
        edge_gain = 1 + 1.0 * (1 - _smooth(e / 320))
        big = (28 * math.sin(x / 95 + y / 170) + 20 * math.sin(x / 60 - y / 85 + 1.3) + 11 * math.sin(y / 35 + x / 110)
               + 22 * math.sin(y / 220 - 0.6) * math.cos(x / 200))
        crease = 12 * (1 - abs(math.sin((x * 0.55 + y) / 150.0))) ** 3 + 9 * (1 - abs(math.sin((x - y * 0.4) / 210.0 + 1))) ** 3
        wrinkle = 20 * math.sin(x / 41 + y / 63 + 0.4) * math.exp(-((y - Y0 - 250) / 240) ** 2) * math.exp(-((x - (X0 + mw * 0.62)) / 520) ** 2)
        small = _wrinkle(x, y, 22.0, 130.0) * (0.7 + 0.3 * edge_gain / 2)
        slump = -26 * math.exp(-((y - Y0 - 300) / 330) ** 2) * math.cos((x - (X0 + mw / 2)) / (mw / 2))
        z = ztop + 56 + (big * calm * edge_gain + crease + wrinkle + small + slump) * _smooth(e / 50 + 0.65) - drop
        return max(z, ztop + 24) if drop < 2 else max(z, 354.0)

    bedding = []
    bedding.append(_grp("Duvet", [slab(_axis(xa, xb, int(mw / 30), DD, 8), _axis(ya, yb, 40, DD, 8, 40.0), duv, lambda x, y: duv(x, y) - 36)],
                     "duvet_white", role="bed", smooth=True))
    # turned-back top sheet band across the bed under the pillows
    sx0, sx1, sy0, sy1 = X0 - 4.0, X0 + mw + 4.0, Y0 + 1120.0, Y0 + 1990.0

    def sheet(x, y):
        e = min(x - sx0, sx1 - x, y - sy0)
        lip = 26 * math.exp(-((y - (Y0 + 1180)) / 55) ** 2)
        lean = 26 * _smooth((y - Y0 - 1450) / 400)
        return (ztop + 66 + lip + lean + 9 * math.sin(x / 90 + y / 150) + _wrinkle(x, y, 7.0, 130.0) - 60 * (1 - _smooth(e / 40)))

    bedding.append(_grp("Top sheet", [slab(_grid(sx0, sx1, int(mw / 30)), _grid(sy0, sy1, 28), sheet, lambda x, y: ztop + 8)],
                     "sheet_cream", role="bed", smooth=True))
    # pillows: two big grey-beige jacquard pillows leaning on the inner pad, rumpled corners, diamond relief
    pw, pd, py0 = 760.0, 340.0, Y0 + 1600.0
    for k, px in enumerate((X0 + mw * 0.27 - pw / 2, X0 + mw * 0.73 - pw / 2)):
        def pil(x, y, k=k, px=px):
            ux, t = (x - px) / pw, (y - py0) / pd
            sx = max(0.0, 1 - abs(2 * ux - 1) ** 6) ** (1 / 6)
            body = 0.82 * t + 0.18 * math.sqrt(max(0.0, 1 - (1 - t) ** 2))
            ears = 85 * (math.exp(-(ux / 0.05) ** 2) + math.exp(-((1 - ux) / 0.05) ** 2)) * t ** 1.5 - 38 * (math.exp(-(ux / 0.13) ** 2) + math.exp(-((1 - ux) / 0.13) ** 2)) * math.exp(-((t - 0.45) / 0.18) ** 2)
            diamond = -1.6 * abs(math.sin(math.pi * (x + y * 1.6) / 90)) - 1.6 * abs(math.sin(math.pi * (x - y * 1.6) / 90))  # subtle weave relief, no stripes
            return ztop + 48 + (540 * body + ears) * (0.25 + 0.75 * sx) + diamond + _wrinkle(x, y, 6.0, 140.0 + 20 * k)
        kids.append(_grp(f"Pillow {k + 1}", [slab(_grid(px, px + pw, 38 + 2 * s), _grid(py0, py0 + pd, 24), pil, lambda x, y: ztop + 30)],
                         "pillow_greige", role="bed", smooth=True))
    wrap = _wrap("Bedding", bedding, role="bed")
    hk_f = _kit_height()
    if hk_f:  # real modelled bedding replaces the generated duvet / sheet / pillows (the generated ones stay as the fallback)
        wrap["model"] = {"path": KIT, "at": [X0, Y0, ztop], "scale": [mw / KIT_MATTRESS[0], ml / KIT_MATTRESS[1], 1.0],
                         "parts": {"duvet": FINISHES["duvet_white"]}}

    def hk(x, y):
        """Top of the real bedding at (x, y) in the bed frame, or None."""
        if not hk_f:
            return None
        h = hk_f((x - X0) * KIT_MATTRESS[0] / mw, (y - Y0) * KIT_MATTRESS[1] / ml)
        return None if h is None else ztop + h
    kids.append(wrap)
    bxm = X0 + mw * 0.62
    kids.append(_grp("Bolster", [_ruched(500, 75, 4 * s, (bxm, Y0 + 1470, (hk(bxm, Y0 + 1470) or ztop + 66 + 26) + 66))], "bolster_greige", role="bed", smooth=True))
    # throw: charcoal-taupe velvet runner from the left side across the foot, long parallel folds, spilling over the foot and the left side
    th, tw, tl = 8.0, 800.0, 2200.0
    cx, cy = X0 + mw * 0.50, Y0 + 520.0
    ang = math.radians(215)  # u runs from the right side near the pillows to the foot-left corner
    c, sn = math.cos(ang), math.sin(ang)

    def tmap(u, v):
        return cx + (u - tl / 2) * c - (v - tw / 2) * sn, cy + (u - tl / 2) * sn + (v - tw / 2) * c

    DT, HT = 160.0, 380.0

    def tpos(u, v):
        x, y = tmap(u, tw / 2 + (v - tw / 2) * (0.62 + 0.38 * _smooth(min(u, tl - u) / 450.0)))  # the ends taper
        e = min(u, tl - u, v, tw - v)
        ph = v / 130.0 + 0.18 * math.sin(u / 420.0)  # folds run along the runner (constant along u, slowly wandering)
        fr = ph - math.floor(ph)
        fl_ = 1 - abs(2 * fr - 1)
        cr = 0.25 * fl_ ** 2 + 0.75 * _smooth(fl_)  # rounded crests (radius about 20 mm) and troughs
        lines = (0.8 + 0.4 * math.sin(u / 500.0 + 1)) * 34 * (cr - 0.4)
        bunch = 1 + 0.5 * math.exp(-((u - tl * 0.5) / 450) ** 2)
        cxm = min(max(x, xa), xb)
        ox, oy = x - cxm, min(0.0, y - ya)
        o = math.hypot(ox, oy)
        d0 = min(o, DT)
        fold = lines * bunch * (1 + 0.9 * d0 / DT) + _wrinkle(x, y, 3.0, 110.0)
        if o > DT:  # beyond the drape the cloth hangs straight down
            k = DT / o
            x, y = cxm + ox * k, ya + oy * k
        pl = 28 * (cr - 0.4) * _smooth(d0 / 50)  # the same folds carry on over the edge
        if abs(oy) >= abs(ox):
            y -= pl
        else:
            x += pl * (1 if ox > 0 else -1)
        drop = HT * (1 - math.sqrt(max(0.0, 1 - (d0 / DT) ** 2))) + max(0.0, o - DT)
        xc, yc = min(max(x, xa), xb), max(y, ya + 1)
        real = hk(xc, yc)
        zb = (real if real is not None else duv(xc, yc)) + 32
        gain, lift = (1.0, 16.0) if real is not None else (0.9, 60.0)  # on real bedding the folds ride its own relief
        z = zb + (gain * fold + lift) * _smooth(e / 40 + 0.2) - drop - 7 * (1 - _smooth(e / 22))
        z = max(z, zb + 4.0) if o < 1.0 else z
        zmin = 360.0 if (0 <= x <= BW and 0 <= y <= BD) else 300.0
        d_ = (z - zmin) / 14.0  # soft floor: the hem settles on the rim instead of ending in a flat slab
        return x, y, zmin + 14.0 * ((d_ + math.log1p(math.exp(-d_))) if d_ > 0 else math.log1p(math.exp(d_)))

    us, vs = _grid(0, tl, 110 + 4 * s), _grid(0, tw, 56 + 2 * s)
    T = [[tpos(u, v) for v in vs] for u in us]
    tm = g.Mesh()
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            top_q = [T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]]
            tm.poly(top_q)
            tm.poly([(p[0], p[1], p[2] - th) for p in reversed(top_q)])
    for i in range(len(us) - 1):
        for (j, sg) in ((0, 1), (len(vs) - 1, -1)):
            a, b = T[i][j], T[i + 1][j]
            q = [(a[0], a[1], a[2] - th), (b[0], b[1], b[2] - th), b, a]
            tm.poly(q if sg > 0 else list(reversed(q)))
    for j in range(len(vs) - 1):
        for (i, sg) in ((0, 1), (len(us) - 1, -1)):
            a, b = T[i][j], T[i][j + 1]
            q = [(a[0], a[1], a[2] - th), a, b, (b[0], b[1], b[2] - th)]
            tm.poly(q if sg > 0 else list(reversed(q)))
    kids.append(_grp("Throw", [_fix(tm)], "throw_charcoal", role="bed", smooth=True))  # authored folds, draped over the real duvet surface
    return _wrap("Platform bed", kids, role="bed", bom=f"Platform bed {mw} x {ml}: tray, mattress, headboard pads, bedding and throw")


# ---- bedside, lamp, bust ----------------------------------------------------------------------------------------
def table_lamp_stone(lod=2, **_):
    """Cream travertine block with an arched U cut-out, black rod with two black balls, tall linen cone shade with a black finial."""
    s = SEG[lod]
    bw, bh, ar, az = 190.0, 330.0, 80.0, 170.0  # half width, height, arch radius, arch centre height
    arc = [(ar * math.cos(math.radians(a)), az - ar * math.sin(math.radians(a))) for a in range(0, 181, 15)]
    prof = [(-bw, 0), (bw, 0), (bw, bh), (ar, bh)] + arc + [(-ar, bh), (-bw, bh)]
    blk = g.translate(g.extrude(prof, 140, "XZ"), 0, -70, 0)
    rod = g.frustum((0, 0, az - ar + 10), (0, 0, 690), 7, 7, 8)
    beads = [sphere(23, 6, (-20, 0, 300)), sphere(23, 6, (26, 0, 358))]
    shade = g.frustum((0, 0, 440), (0, 0, 700), 255, 95, 4 * s)
    fin = [g.frustum((0, 0, 700), (0, 0, 728), 9, 9, 6), sphere(16, 5, (0, 0, 740))]
    kids = [_grp("Lamp block", [blk], "cream_stone"), _grp("Lamp beads", beads, "black_gloss", smooth=True),
            _grp("Lamp rod", [rod] + fin, "black_metal"), _grp("Lamp shade", [shade], "lampshade_linen", smooth=True)]
    n = _wrap("Stone table lamp", kids, role="light")
    n["light"] = {"lumens": 400, "kelvin": 2700, "watts": 6}
    return n


def _shell(r0, r1, z0, z1, a0, a1, seg):
    """Closed part of a cylinder wall between radii r0..r1 and angles a0..a1 (degrees), z0..z1, rounded at the free edges."""
    n = max(4, seg * 2)
    ang = [math.radians(a0 + (a1 - a0) * k / n) for k in range(n + 1)]
    inn = [(r0 * math.cos(a), r0 * math.sin(a)) for a in ang]
    out = [(r1 * math.cos(a), r1 * math.sin(a)) for a in ang]
    m = g.Mesh()
    for k in range(n):
        m.poly([(*out[k], z0), (*out[k + 1], z0), (*out[k + 1], z1), (*out[k], z1)])  # outer wall
        m.poly([(*inn[k + 1], z0), (*inn[k], z0), (*inn[k], z1), (*inn[k + 1], z1)])  # inner wall
        m.poly([(*out[k], z1), (*out[k + 1], z1), (*inn[k + 1], z1), (*inn[k], z1)])  # top
        m.poly([(*inn[k], z0), (*inn[k + 1], z0), (*out[k + 1], z0), (*out[k], z0)])  # bottom
    m.poly([(*out[0], z0), (*out[0], z1), (*inn[0], z1), (*inn[0], z0)])
    m.poly([(*inn[-1], z0), (*inn[-1], z1), (*out[-1], z1), (*out[-1], z0)])
    return _fix(m)


def bedside_drum(r=270, h=540, lod=2, **_):
    """Round cream drum bedside with two drawers (recessed groove between them, brass knobs), a dark glossy top and the lamp."""
    s = SEG[lod]
    r, h = min(r, 250.0), 550.0  # SPEC_v2: 500 dia x 550 high
    zt = h - 40
    gz = zt * 0.5  # the gap between the two drawer fronts: a real recessed groove, plus one under the top
    prof = [(0.01, 0), (r - 30, 0), (r - 30, 22), (r - 4, 22), (r, 30), (r, gz - 5), (r - 7, gz - 5), (r - 7, gz + 4), (r, gz + 4),
            (r, zt - 10), (r - 7, zt - 10), (r - 7, zt - 2), (r, zt - 2), (r, zt), (0.01, zt)]
    body = g.lathe(prof, 8 * s)
    top = g.lathe([(0.01, zt - 6), (r + 6, zt - 6), (r + 6, h - 4), (r + 2, h), (0.01, h)], 8 * s)  # overlaps the body: no coplanar faces
    zk = (22 + gz) / 2, (gz + zt) / 2
    knobs = [sphere(16, 6, (0, -(r + 8), z)) for z in zk]
    wall = _shell(r + 4, r + 20, 0, h + 12, 120, 240, 4 * s)  # the C-shaped wrap wall of the reference, on one side
    kids = [_grp("Drum body", [body], "cream_lacquer", role="bedside", smooth=True), _grp("Drum top", [top], "black_gloss", role="bedside", smooth=True),
            _grp("Drum wrap wall", [wall], "cream_lacquer", role="bedside", smooth=True), _grp("Knobs", knobs, "brass", role="bedside", smooth=True)]
    lamp = table_lamp_stone(lod)
    lamp["at"] = [0, 0, h]
    kids.append(lamp)
    return _wrap("Round drum bedside", kids, role="bedside")


def bust_block(lod=2, **_):
    """Upholstered block (550 x 550 x 560, same velvet as the back pad) with a classical plaster bust on top; one cheek black."""
    s = SEG[lod]
    blk = _pad(-275, -275, 275, 275, 70, 70, 0, 620, 42, 3 * s)
    z0 = 620
    sh = g.translate(g.rounded_box(290, 150, 120, 44, 3), -145, -75, z0)  # shoulders / chest plate
    neck = g.frustum((0, 0, z0 + 110), (0, 0, z0 + 200), 46, 38, 10)
    head = sphere(76, 10, (0, 0, z0 + 275), sy=1.1, sz=1.22)
    nose = g.box(-9, -90, z0 + 255, 9, -68, z0 + 303)
    brow = g.translate(g.rounded_box(110, 26, 16, 7, 2), -55, -78, z0 + 308)
    curls = [sphere(25, 5, (math.cos(a_) * 66, math.sin(a_) * 62 + 8, z0 + 330 + 8 * math.cos(3 * a_))) for a_ in [math.radians(t) for t in range(0, 360, 36)]]
    curls += [sphere(26, 5, (0, 6, z0 + 356)), sphere(24, 5, (-30, -22, z0 + 350)), sphere(24, 5, (30, -22, z0 + 350))]
    patch = g.translate(sphere(30, 6).transformed(lambda p_: (p_[0] * 1.5, p_[1] * 0.5, p_[2] * 2.7)), 38, -78, z0 + 275)  # the black half of the face
    kids = [_grp("Bust block", [blk], "velvet_greige", role="bedside", smooth=True),
            _grp("Bust", [m_.transformed(lambda p_: (p_[0] * 1.25, p_[1] * 1.25, z0 + (p_[2] - z0) * 1.25)) for m_ in [sh, neck, head, nose, brow] + curls], "bust_plaster", role="decor", smooth=True),
            _grp("Bust shadow patch", [_fix(patch.transformed(lambda p_: (p_[0] * 1.25, p_[1] * 1.25, z0 + (p_[2] - z0) * 1.25)))], "black_gloss", role="decor", smooth=True)]
    return _wrap("Bust on upholstered block", kids, role="bedside")


# ---- bench ----------------------------------------------------------------------------------------------------------
def bench_oval(lod=2, length=1300, depth=560, **_):
    """Oatmeal boucle bench: a pill-shaped seat (430 high), a separate round cushion (380 dia, 80 thick) on the left end, a big
    bolster across the right end, a dark timber slab leg (left) and one polished bronze sphere foot (right)."""
    s = SEG[lod]
    length, depth = min(length, 1100.0), min(depth, 470.0)  # photo: bench width = 0.81 of the back-pad width at the reference camera
    zs = 250
    seat = _pad(0, 0, length, depth, depth / 2, depth / 2, zs, zs + 180, 66, 3 * s)
    cush = _pad(90, depth / 2 - 170, 430, depth / 2 + 170, 170, 170, zs + 182, zs + 262, 30, 3 * s)
    bolster = _capsule(depth - 2 * 66 - 30, 66, 4 * s, (length - 160, depth / 2, zs + 180 + 60), "y")
    sphere_f = sphere(125, 12, (length - 190, depth / 2, 125))
    leg = g.box(130, 90, 0, 195, depth - 90, zs + 8)
    kids = [_grp("Bench seat", [seat], "boucle_oat", role="bench", smooth=True), _grp("Seat cushion", [cush], "bench_pad", role="bench", smooth=True),
            _grp("Bolster arm", [bolster], "boucle_oat", role="bench", smooth=True),
            _grp("Sphere foot", [sphere_f], "bronze_sphere", role="bench", smooth=True), _grp("Timber leg", [leg], "timber_dark", role="bench")]
    return _wrap("Oval boucle bench", kids, role="bench")


# ---- rug --------------------------------------------------------------------------------------------------------------
def rug_ribbed(w=3200, d=2800, lod=2, **_):
    """Large grey-beige loop-pile rug with rounded corners and subtle low-relief wavy lines that follow its outline (no stripes).
    Origin at its corner."""
    s = SEG[lod]
    R = min(420.0, w / 4, d / 4)
    base = _pad(0, 0, w, d, R, R, 0, 14, 4, 3 * s)
    bands = []
    n = 3
    for i in range(n):
        o0 = 180 + i * 260
        pts0 = _rr_pts(o0, o0, w - o0, d - o0, max(R - o0, 30), max(R - o0, 30), 3 * s)
        k = len(pts0)
        o1 = o0 + 60
        pts1 = _rr_pts(o1, o1, w - o1, d - o1, max(R - o1, 30), max(R - o1, 30), 3 * s)
        m = g.Mesh()
        zt, zl = 17.0, 12.0
        for j in range(k):
            j2 = (j + 1) % k
            wv = [110 * math.sin(q[0] / 420 + q[1] / 520 + i * 1.7) for q in (pts0[j], pts0[j2])]
            P0 = [(pts0[jj][0] + w_ * 0.4, pts0[jj][1] + w_, 0) for jj, w_ in ((j, wv[0]), (j2, wv[1]))]
            P1 = [(pts1[jj][0] + w_ * 0.4, pts1[jj][1] + w_, 0) for jj, w_ in ((j, wv[0]), (j2, wv[1]))]
            a0, a1 = [(q[0], q[1], zt) for q in P0]
            b0, b1 = [(q[0], q[1], zt) for q in P1]
            al0, al1 = [(q[0], q[1], zl) for q in P0]
            bl0, bl1 = [(q[0], q[1], zl) for q in P1]
            m.poly([a0, a1, b1, b0])
            m.poly([bl0, bl1, al1, al0])
            m.poly([al0, al1, a1, a0])
            m.poly([b0, b1, bl1, bl0])
        m = _fix(m)
        bands.append(m)
    kids = [_grp("Rug pile", [base], "rug_ribbed", role="rug", smooth=True), _grp("Rug wave lines", bands, "rug_base", role="rug")]
    return _wrap("Loop-pile rug", kids, role="rug")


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


def _bar(p0, p1, w=14.0):
    """Square bar between two points (any direction), half-width w."""
    d = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    u = (d[0] / L, d[1] / L, d[2] / L)
    sx, sy = -u[1], u[0]
    n = math.hypot(sx, sy) or 1.0
    s = (sx / n, sy / n, 0.0)
    v = (u[1] * s[2] - u[2] * s[1], u[2] * s[0] - u[0] * s[2], u[0] * s[1] - u[1] * s[0])
    m = g.box(0, -w, -w, L, w, w)
    return _fix(m.transformed(lambda q: (p0[0] + u[0] * q[0] + s[0] * q[1] + v[0] * q[2], p0[1] + u[1] * q[0] + s[1] * q[1] + v[1] * q[2],
                                          p0[2] + u[2] * q[0] + s[2] * q[1] + v[2] * q[2])))


def loop_pendant(span=1000, drop=0, lod=2, **_):
    """Loop pendant of reference 39 (fitted to the photo at the proof camera, within about 30 px): two deep narrow U loops of 13 mm black
    rod, four ceiling points, each loop ONE smooth curve (ceiling -> long descent -> rounded bottom -> back up; two cubic Beziers with a
    vertical start, never straight-then-flat). Two pure-white LED bars hang low in the loops and run between the arms of different
    loops: the short one nearly level, the long one diagonal, crossing near their left ends. Local frame: centre of the fixture at the
    origin, top at z = 0. `span` scales the plan (1000 = the fitted size); `drop` is not used."""
    s = SEG[lod]
    k = float(span) / 1000.0
    P = lambda x, y, z: (x * k, y * k, z)
    loops = [(P(-339, -142, 0), P(293, -213, -1130), P(590, -246, 0)), (P(-498, 333, 0), P(-122, 330, -890), P(467, 326, 0))]
    n = 24 * s
    curves, rods, roses = [], [], []
    for CL, B, CR in loops:
        depth = -B[2]
        dx, dy = CR[0] - CL[0], CR[1] - CL[1]
        dl = math.hypot(dx, dy)
        dx, dy = dx / dl, dy / dl
        hl, hr = math.hypot(B[0] - CL[0], B[1] - CL[1]), math.hypot(CR[0] - B[0], CR[1] - B[1])
        c1, c2 = (CL[0], CL[1], -0.55 * depth), (B[0] - dx * 0.5 * hl, B[1] - dy * 0.5 * hl, B[2])
        c3, c4 = (B[0] + dx * 0.5 * hr, B[1] + dy * 0.5 * hr, B[2]), (CR[0], CR[1], -0.55 * depth)
        left, right = _bezier(CL, c1, c2, B, n), _bezier(B, c3, c4, CR, n)
        path = left + right[1:]
        curves.append(path)
        rods += [tube(left, 6.5, 10), tube(right, 6.5, 10)]
        roses += [g.frustum((CL[0], CL[1], 0), (CL[0], CL[1], -22), 24, 24, 10), g.frustum((CR[0], CR[1], 0), (CR[0], CR[1], -22), 24, 24, 10)]

    def snap(curve, t):
        t = P(*t)
        return min(curve, key=lambda q: (q[0] - t[0]) ** 2 + (q[1] - t[1]) ** 2 + (q[2] - t[2]) ** 2)
    outer, inner = curves
    bars = [_bar(snap(outer, (-280, -85, -780)), snap(inner, (406, 307, -780))),  # short, nearly level
            _bar(snap(inner, (-406, 285, -700)), snap(outer, (522, -231, -700)))]  # long, diagonal
    kids = [_grp("Loop rods", rods, "black_metal", role="pendant", smooth=True), _grp("LED bars", bars, "led_white", role="emitter"),
            _grp("Ceiling roses", roses, "black_metal", role="pendant")]
    return _light("Loop pendant", kids, 3600, 3000, 36)


def globe_string(centres=(850, 1070, 1290, 1790, 2060), r=66, lod=2, **_):
    """Vertical string of five opal globes on one thin black cord (drops are to the globe centres, from the ceiling)."""
    s = SEG[lod]
    cord = g.frustum((0, 0, 0), (0, 0, -(centres[-1] + r)), 2.5, 2.5, 6)
    globes = [sphere(r, 6 + s, (0, 0, -c)) for c in centres]
    caps = [g.frustum((0, 0, -c + r - 4), (0, 0, -c + r + 18), 14, 14, 8) for c in centres]
    kids = [_grp("Globe cord", [cord], "black_metal", role="pendant"), _grp("Opal globes", globes, "champagne_glass", role="emitter", smooth=True),
            _grp("Globe caps", caps, "black_metal", role="pendant")]
    return _light("Opal globe string", kids, 1500, 2700, 15)
