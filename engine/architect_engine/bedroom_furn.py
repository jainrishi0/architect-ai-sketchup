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
KIT_MATTRESS = (1500.0, 1850.0)  # the mattress the kit was cut from (x, y)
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


LIKE = {"timber_dark": "walnut", "bust_plaster": "plaster", "cream_stone": "travertine"}  # baked library picture carried over
# Fabric finishes take the library's scanned weave, recoloured (tint) to the finish colour at its real tile size.
TINT = {"velvet_greige": "fabric_green", "velvet_deep": "fabric_green", "velvet_cream": "fabric_green", "throw_charcoal": "fabric_green",
        "bolster_greige": "bedding_sand", "duvet_white": "fabric_grey", "duvet_skirt": "fabric_grey", "mattress_cover": "bedding_sand", "sheet_cream": "bedding_sand", "pillow_greige": "fabric_weave", "pillow_greige_r": "fabric_weave", "velvet_back": "fabric_green",
        "boucle_oat": "fabric_boucle", "bench_pad": "fabric_boucle", "rug_ribbed": "rug_wool"}


RAW_DIFF = {}
BED_RUG_TILE = 480.0  # round 7: the scan's grain at 480 mm per tile is ~6 mm, the photo rug's visible salt-and-pepper tweed (135 mm tiles were sub-pixel at render size: felt)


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
            m["fixed_colour"] = True  # the builder tells Style.grade to leave this colour alone (it was fitted to the photo)
            if fid == "rug_ribbed":  # own manifest set (textures.json "poly_wool_fine"): the same scan at half scale, a fine loop pile
                m["texture"]["set"], m["texture"]["tile_mm"] = "poly_wool_fine", [BED_RUG_TILE, BED_RUG_TILE * 1.02]
            RAW_DIFF[fid] = m["texture"]["maps"]["diff"]
            lift = os.path.join(os.path.dirname(__file__), "assets", "bed_cloth", f"lift_{fid}.jpg")  # tools/photo_match/lift_maps.py: the scan made neutral and as light as the finish colour, so the tint is the albedo in V-Ray and Cycles alike
            if os.path.exists(lift):
                m["texture"]["maps"]["diff"] = lift
            bump = os.path.join(os.path.dirname(__file__), "assets", "bed_cloth", f"bump_{fid}.jpg")  # round 9: height integrated from the scan's own CC0 normal map (lift_maps.py)
            if os.path.exists(bump):
                m["texture"]["maps"]["bump"] = bump
    FINISHES.setdefault(fid, m)
    PBR.setdefault(fid, (rough, metal, None, False))  # every finish has a PBR record (test_materials_pbr)
    return fid


for _a in (("velvet_deep", "Deep Greige Velvet", "Fabric", (190, 178, 160), 0.9), ("velvet_greige", "Light Greige Velvet", "Fabric", (150, 142, 130), 0.9), ("velvet_back", "Back Pad Greige Velvet", "Fabric", (150, 142, 130), 0.9), ("duvet_white", "Quilted Light Grey Coverlet", "Fabric", (214, 210, 204), 1.0), ("mattress_cover", "Grey Knit Mattress Cover", "Fabric", (150, 146, 138), 1.0), ("duvet_skirt", "Grey Weave Duvet Skirt", "Fabric", (193, 177, 160), 1.0),
           ("sheet_cream", "Cream Percale", "Fabric", (206, 198, 186), 0.9), ("throw_charcoal", "Charcoal Velvet Throw", "Fabric", (56, 50, 46), 0.95),
           ("pillow_greige", "Grey-Beige Jacquard", "Fabric", (160, 155, 146), 1.0), ("pillow_greige_r", "Pillow Right Jacquard", "Fabric", (160, 155, 146), 1.0), ("velvet_cream", "Greige Velvet Tray", "Fabric", (246, 236, 218), 0.9), ("bolster_greige", "Greige Bolster", "Fabric", (168, 154, 136), 0.95),
           ("bench_pad", "Stone Bench Pad", "Fabric", (222, 214, 200), 1.0), ("boucle_oat", "Oat Boucle", "Fabric", (200, 190, 172), 1.0),
           ("cream_stone", "Cream Stone", "Stone", (232, 224, 208), 0.7), ("cream_lacquer", "Cream Lacquer", "Paint", (226, 216, 198), 0.35),
           ("timber_dark", "Dark Smoked Oak", "Wood", (88, 66, 50), 0.55), ("black_gloss", "Black Gloss", "Paint", (26, 24, 24), 0.2),
           ("rug_ribbed", "Loop-Pile Tweed Rug", "Fabric", (246, 240, 229), 1.0), ("rug_base", "Rug Wave Lines", "Fabric", (224, 217, 205), 1.0), ("bust_plaster", "Plaster Bust", "Stone", (234, 230, 222), 0.8)):
    _reg(*_a)
def _colour_fit():
    """Finish colours fitted to the photo (tools/photo_match/colour.py, mean CIELAB inside each part's mask). The texture keeps its weave; the colour is the tint."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "assets", "bed_cloth", "colour_fit.json"), encoding="utf-8") as fh:
            for fid, rgb in json.load(fh).items():
                if fid in FINISHES:
                    FINISHES[fid]["color"] = [int(v) for v in rgb]
    except (OSError, ValueError):
        pass


_reg("bronze_metal", "Smoked Bronze Metal", "Metal", (92, 70, 48), 0.3, 1.0)
_reg("bronze_gold", "Brushed Bronze Gold", "Metal", (128, 110, 74), 0.4, 1.0)
_reg("bronze_sphere", "Polished Bronze", "Metal", (96, 80, 66), 0.1, 1.0)  # the photo's foot is a dark smoked chrome ball, not gold
_reg("led_white", "LED White Emitter", "Lighting", (255, 255, 255), 0.5)
_reg("opal_glass", "Opal Glass", "Glass", (246, 238, 220), 0.4, 0.0, 0.9)
_reg("champagne_glass", "Champagne Glass", "Glass", (232, 208, 168), 0.35, 0.0, 0.92)
_reg("smoked_glass", "Smoked Glass", "Glass", (34, 30, 28), 0.05, 0.0, 0.78)
_reg("bronze_mirror", "Smoked Bronze Mirror", "Glass", (74, 58, 48), 0.04, 1.0)
_reg("mirror_clear", "Mirror", "Glass", (190, 196, 200), 0.02, 1.0)
_colour_fit()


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


CLOTH_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "bed_cloth")


def _load_cloth_fit():
    fp = os.path.join(CLOTH_DIR, "fit.json")
    try:
        with open(fp, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001  no fit file: cloth stays as simulated
        return {}


def cloth_warp(v, p):
    """Shape-fit of a simulated sheet to the photo's silhouette (tools/photo_match cloth fit, bedroom 39). `p` = {"a": [tx,ty,tz,sx,sy,sz,rz_deg,kx,ky], "g": [[dx,dy,dz] x n*n], "g2": same, finer, "smooth": boundary smoothing passes}:
    affine about the sheet centre (scale, rotate about z, shear, shift) plus a free-form n x n grid of displacements over the sheet's plan box (bilinear). None/{} = unchanged."""
    if not p:
        return v
    import numpy as np
    v = np.array(v, float)
    c = (v.min(0) + v.max(0)) / 2
    lo, hi = v[:, :2].min(0), v[:, :2].max(0)
    uw = (v[:, :2] - lo) / np.maximum(hi - lo, 1e-9)
    a = p.get("a")
    if a:
        tx, ty, tz, sx, sy, sz, rz, kx, ky = a
        r = math.radians(rz)
        d = v - c
        x, y = d[:, 0] * sx + kx * d[:, 1], d[:, 1] * sy + ky * d[:, 0]
        v = np.stack([c[0] + x * math.cos(r) - y * math.sin(r) + tx, c[1] + x * math.sin(r) + y * math.cos(r) + ty, c[2] + d[:, 2] * sz + tz], 1)
    for key in ("g", "g2"):  # g: the coarse free-form fit; g2: a finer one found by tools snapping the outline to the photo's mask (any n x n)
        gg = p.get(key)
        if gg:
            n = int(round(len(gg) ** 0.5))
            G = np.array(gg, float).reshape(n, n, 3)  # [row = y][col = x]
            fx, fy = uw[:, 0] * (n - 1), uw[:, 1] * (n - 1)
            i0, j0 = np.minimum(fx.astype(int), n - 2), np.minimum(fy.astype(int), n - 2)
            tx_, ty_ = (fx - i0)[:, None], (fy - j0)[:, None]
            v = v + (G[j0, i0] * (1 - tx_) * (1 - ty_) + G[j0, i0 + 1] * tx_ * (1 - ty_) + G[j0 + 1, i0] * (1 - tx_) * ty_ + G[j0 + 1, i0 + 1] * tx_ * ty_)
    return v


def cloth_post(v, p):
    """Final smooth shape correction of a detailed sheet: key "p" of its fit = n x n grid of [dx,dy,dz] mm over the sheet's plan box (bilinear), found by tools searching the photo-camera silhouette IoU
    (round 10). Applied after the folds are added, so the outline moves without touching the fold relief. None/{} = unchanged."""
    gg = (p or {}).get("p")
    if not gg:
        return v
    import numpy as np
    v = np.array(v, float)
    lo, hi = v[:, :2].min(0), v[:, :2].max(0)
    uw = (v[:, :2] - lo) / np.maximum(hi - lo, 1e-9)
    n = int(round(len(gg) ** 0.5))
    G = np.array(gg, float).reshape(n, n, 3)
    fx, fy = uw[:, 0] * (n - 1), uw[:, 1] * (n - 1)
    i0, j0 = np.minimum(fx.astype(int), n - 2), np.minimum(fy.astype(int), n - 2)
    tx_, ty_ = (fx - i0)[:, None], (fy - j0)[:, None]
    return v + (G[j0, i0] * (1 - tx_) * (1 - ty_) + G[j0, i0 + 1] * tx_ * (1 - ty_) + G[j0 + 1, i0] * (1 - tx_) * ty_ + G[j0 + 1, i0 + 1] * tx_ * ty_)


CLOTH_FIT = _load_cloth_fit()


def cloth_smooth_boundary(v, f, iters=30, lam=0.5, mu=-0.53, rings=3):
    """Trim a simulated sheet's ragged outline to a smooth curve: Taubin (lam | mu) smoothing of each boundary loop in all three axes (no shrink),
    and the `rings` rows of vertices inside it follow with a falling share of the boundary move, so no sliver triangles are left at the edge."""
    import numpy as np
    f = np.asarray(f)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    key = np.sort(e, 1)
    u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    bnd = u[cnt == 1]
    if len(bnd) < 3 or iters <= 0:
        return v
    bv = np.unique(bnd)
    pos = {int(x): k for k, x in enumerate(bv)}
    ia = np.array([pos[int(x)] for x in bnd[:, 0]])
    ib = np.array([pos[int(x)] for x in bnd[:, 1]])
    deg = np.bincount(np.concatenate([ia, ib]), minlength=len(bv)).astype(float)
    p0 = v[bv].copy()
    p = p0.copy()
    for _ in range(iters):
        for step in (lam, mu):
            acc = np.zeros_like(p)
            np.add.at(acc, ia, p[ib])
            np.add.at(acc, ib, p[ia])
            p = p + step * (acc / np.maximum(deg, 1)[:, None] - p)
    out = v.copy()
    d = p - p0
    out[bv] = p
    nb = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    layer = np.full(len(v), -1)
    layer[bv] = 0
    disp = np.zeros_like(v)
    disp[bv] = d
    for r in range(1, rings + 1):
        acc = np.zeros_like(v)
        n = np.zeros(len(v))
        for a_, b_ in ((nb[:, 0], nb[:, 1]), (nb[:, 1], nb[:, 0])):
            m = (layer[a_] == r - 1) & (layer[b_] < 0)
            np.add.at(acc, b_[m], disp[a_[m]])
            np.add.at(n, b_[m], 1.0)
        new = (n > 0) & (layer < 0)
        layer[new] = r
        disp[new] = acc[new] / n[new][:, None] * (1 - r / (rings + 1.0))
        out[new] = v[new] + disp[new]
    return out


def cloth_smooth_all(v, f, iters=20, lam=0.5, mu=-0.53):
    """Taubin (lam | mu) smoothing of every vertex of a simulated sheet (no shrink): takes the sim's triangle-level lumps out (round 11), so the cloth reads as soft cloth, not crumpled foil; creases are added back by _cloth_detail."""
    import numpy as np
    if iters <= 0:
        return v
    f = np.asarray(f)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    deg = np.bincount(np.concatenate([e[:, 0], e[:, 1]]), minlength=len(v)).astype(float)
    p = np.array(v, float)
    for _ in range(iters):
        for step in (lam, mu):
            acc = np.zeros_like(p)
            np.add.at(acc, e[:, 0], p[e[:, 1]])
            np.add.at(acc, e[:, 1], p[e[:, 0]])
            p = p + step * (acc / np.maximum(deg, 1)[:, None] - p)
    return p


def cloth_subdivide(v, f):
    """One midpoint split of every triangle (4 per triangle, shared edge midpoints): halves the sim's edge length so creases of 40-100 mm can be shown."""
    import numpy as np
    v = np.asarray(v, float)
    f = np.asarray(f)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
    u, inv = np.unique(e, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    n = len(f)
    mid = len(v) + inv
    m01, m12, m20 = mid[:n], mid[n:2 * n], mid[2 * n:]
    nv = np.concatenate([v, (v[u[:, 0]] + v[u[:, 1]]) / 2])
    nf = np.concatenate([np.stack([f[:, 0], m01, m20], 1), np.stack([m01, f[:, 1], m12], 1), np.stack([m20, m12, f[:, 2]], 1), np.stack([m01, m12, m20], 1)])
    return nv, nf


def cloth_trim_front(v, f, x0, x1, margin=30.0, sigma=140.0, bin_=40.0, pct=3.0, zmin=300.0):
    """Cut the sheet's ragged front hem along a smooth curve: the curve is the sheet's own front-edge profile (lowest y per x bin, gaussian-smoothed over `sigma` mm) pushed back by `margin` mm; triangles whose
    centroid lies in front of it (inside x0..x1 only) are dropped, which takes the scallops off and leaves a gently waving hem (round 11)."""
    import numpy as np
    xs = v[:, 0]
    nb = int((xs.max() - xs.min()) / bin_) + 1
    b = ((xs - xs.min()) / bin_).astype(int)
    prof = np.full(nb, np.nan)
    for k in range(nb):
        sel = (b == k) & (v[:, 2] > zmin)
        if sel.any():
            prof[k] = np.percentile(v[sel, 1], pct)
    ok = ~np.isnan(prof)
    prof = np.interp(np.arange(nb), np.flatnonzero(ok), prof[ok])
    kx = np.arange(-int(3 * sigma / bin_), int(3 * sigma / bin_) + 1) * bin_
    w = np.exp(-0.5 * (kx / sigma) ** 2)
    w /= w.sum()
    pad = np.pad(prof, len(kx) // 2, mode="edge")
    curve = np.convolve(pad, w, mode="valid") + margin
    c = v[f].mean(1)
    cb = np.clip(((c[:, 0] - xs.min()) / bin_).astype(int), 0, nb - 1)
    drop = (c[:, 1] < curve[cb]) & (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 2] > zmin)
    f = f[~drop]
    for _ in range(10):  # the cut can leave pinched vertices (two fans meeting at a point): drop those triangles so the outline is a clean loop
        e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
        u, cnt = np.unique(e, axis=0, return_counts=True)
        bv = np.bincount(u[cnt == 1].ravel(), minlength=len(v))
        bad = np.flatnonzero(bv > 2)
        if not len(bad):
            break
        f = f[~np.isin(f, bad).any(1)]
    return f


def _cloth_detail(v, name):
    """Soft-goods detail on top of the baked sim (the fitted drape stays; owner: many small crinkles on the duvet, soft long folds with a
    velvet sheen on the throw). Heights only, so the fitted silhouette and the IoU hold. BED crinkle / tfold are the amplitudes in mm."""
    import numpy as np
    x, y = v[:, 0], v[:, 1]
    if name == "duvet":
        # round 7: cotton crinkle, not fur. Creases (ridged waves, 34-120 mm) over soft billows (160-260 mm); heights only, the fitted silhouette holds.
        a = BED.get("crinkle", 3.2)
        wv = ((0.3, 34.0, 0.2, 0.9), (1.4, 47.0, 1.1, 0.9), (2.3, 38.0, 2.0, 0.7), (0.9, 63.0, 0.5, 1.0), (2.8, 88.0, 1.7, 1.1), (1.9, 120.0, 0.9, 1.0))
        d = 0.273 * sum(w for *_, w in wv) + sum((1.0 - 2.0 * np.abs(np.sin((x * math.cos(an) + y * math.sin(an)) * math.pi / wl + ph))) * w for an, wl, ph, w in wv)
        bil = sum(np.sin((x * math.cos(an) + y * math.sin(an)) * 2 * math.pi / wl + ph) * w for an, wl, ph, w in ((0.6, 170.0, 0.4, 1.0), (2.0, 240.0, 1.3, 1.2), (1.2, 210.0, 2.2, 0.8)))
        v = v.copy(); v[:, 2] += a * d / 2.4 + BED.get("billow", 0.0) * bil / 3.0
    elif name == "throw":
        a = BED.get("tfold", 7.0)
        an = math.radians(BED.get("rang", -11.3))
        fw = BED.get("tfold_wl", 95.0)  # fold pitch across the runner (mm)
        ph = (-x * math.sin(an) + y * math.cos(an)) / fw + 0.35 * np.sin((x * math.cos(an) + y * math.sin(an)) / 260.0)
        fr = ph - np.floor(ph)
        fold = 1 - np.abs(2 * fr - 1)
        v = v.copy(); v[:, 2] += a * (fold ** 1.6 - 0.4) + 0.4 * a * np.sin(ph * 2 * math.pi * 2.3 + 1.0) + 0.25 * a * np.sin(ph * 2 * math.pi * 0.37 + x / 300.0)
        v[:, 2] += BED.get('tfine', 0.0) * (np.sin(2 * math.pi * (x * math.cos(an + 0.55) + y * math.sin(an + 0.55)) / 38.0 + 1.7 * np.sin(x / 90.0)) * (0.6 + 0.4 * np.sin(y / 130.0 + 0.9)) + 0.5 * np.sin(2 * math.pi * (x * math.cos(an - 0.45) + y * math.sin(an - 0.45)) / 52.0 + 0.8))  # round 11: fine diagonal creases (mm)
    return v


def _top_up(v, f):
    """Triangles ordered so the sheet's top surface faces up (judged on the whole sheet: a vertical skirt alone has no up side to judge by)."""
    import numpy as np
    a_, b_, c_ = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    return f[:, ::-1] if float(np.cross(b_ - a_, c_ - a_)[:, 2].sum()) < 0 else f


def _smooth_z(v, f, iters=10):
    """Vertex heights smoothed over the mesh (uniform Laplacian), for cutting the duvet along a clean line instead of a triangle sawtooth."""
    import numpy as np
    n = len(v)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    z = v[:, 2].copy()
    deg = np.bincount(np.concatenate([e[:, 0], e[:, 1]]), minlength=n).astype(float)
    for _ in range(iters):
        acc = np.zeros(n)
        np.add.at(acc, e[:, 0], z[e[:, 1]])
        np.add.at(acc, e[:, 1], z[e[:, 0]])
        z = 0.5 * z + 0.5 * acc / np.maximum(deg, 1)
    return z


def _thick_cloth(v, f, th):
    """A simulated open sheet (verts v, triangles f) as a thin closed slab: top surface, bottom `th` lower, rim quads on every boundary edge."""
    import numpy as np
    m = g.Mesh()
    cnt = {}
    for t in f:
        a, b, c = (tuple(v[i]) for i in t)
        m.poly([a, b, c])
        m.poly([(p[0], p[1], p[2] - th) for p in (c, b, a)])
        for i, j in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            cnt[(i, j)] = 1
    for (i, j) in cnt:
        if (j, i) not in cnt:  # boundary edge: close the rim
            a, b = tuple(v[i]), tuple(v[j])
            m.poly([b, a, (a[0], a[1], a[2] - th), (b[0], b[1], b[2] - th)])
    return _fix(m)


_DUVET_TOP = {}


def _height_cells(v, cell=20.0):
    """{(i, j): highest z} of a sheet's vertices on a plan grid (cell mm): the surface a second sheet has to stay above."""
    d = {}
    for x, y, z in v:
        k = (int(x // cell), int(y // cell))
        if z > d.get(k, -1e9):
            d[k] = z
    return d


def _rest_on(v, top, clear, cell=20.0, zmin=300.0):
    """Throw vertices that lie over the duvet (z above zmin: on the bed, not hanging down its side) are kept `clear` mm above its top surface (cells within one step, so a fold edge is covered)."""
    import numpy as np
    out = np.array(v, float)
    for n, (x, y, z) in enumerate(out):
        if z < zmin:
            continue
        i, j = int(x // cell), int(y // cell)
        h = max((top.get((i + a, j + b), -1e9) for a in (-1, 0, 1) for b in (-1, 0, 1)), default=-1e9)
        if h > -1e8 and z < h + clear:
            out[n, 2] = h + clear
    return out


def _manifold_split(f, low, rounds=12):
    """Boolean per-triangle `low` made manifold on both sides of the cut: a vertex where a half's boundary edges meet more than twice (a bow-tie) hands its triangles to the other half."""
    import numpy as np
    low = low.copy()
    for _ in range(rounds):
        moved = False
        for side in (True, False):
            sel = f[low == side]
            e = np.concatenate([sel[:, [0, 1]], sel[:, [1, 2]], sel[:, [2, 0]]])
            u, cnt = np.unique(np.sort(e, 1), axis=0, return_counts=True)
            bv = np.bincount(u[cnt == 1].ravel(), minlength=int(f.max()) + 1)
            bad = np.flatnonzero(bv > 2)
            if len(bad):
                low[(low == side) & np.isin(f, bad).any(1)] = not side
                moved = True
        if not moved:
            break
    return low


def _cloth_asset(name, th, split_z=None, split_rect=None):
    """Baked Blender cloth (tools/bed_cloth_sim.py + bed_cloth_bake.py) as a thin slab Mesh, or None when the asset is absent (callers keep the parametric cloth).
    split_z: the cloth is cut into (top, skirt) slabs at that height (centroid of each triangle): the skirt is the part hanging over the mattress edge, which reads as the photo's
    "mattress" region (the same grey weave hangs there), each half closed with its own rim. OFF with env ARCHITECT_AI_NO_CLOTH=1 (tests of the parametric path)."""
    fp = os.path.join(CLOTH_DIR, name + ".npz")
    if os.environ.get("ARCHITECT_AI_NO_CLOTH") or not os.path.isfile(fp):
        return None
    if CLOTH_CACHE is not None:  # search tools only (tools/photo_match): the same cloth is not rebuilt while only other parts' parameters move
        key = repr((name, th, split_z, split_rect, json.dumps(CLOTH_FIT.get(name), sort_keys=True), sorted((k, v) for k, v in BED.items() if k[:2] in ("d_", "t_") or k in ("crinkle", "billow", "tfold", "tfold_wl", "tfine", "rang", "mt", "mw", "ml", "fm_x", "fm_y", "duvet_th"))))
        if key not in CLOTH_CACHE:
            CLOTH_CACHE.clear() if len(CLOTH_CACHE) > 6 else None
            CLOTH_CACHE[key] = _cloth_asset_build(name, th, split_z, split_rect)
        return CLOTH_CACHE[key]
    return _cloth_asset_build(name, th, split_z, split_rect)


CLOTH_CACHE = None


def _cloth_asset_build(name, th, split_z=None, split_rect=None):
    fp = os.path.join(CLOTH_DIR, name + ".npz")
    try:
        import numpy as np
        z = np.load(fp)
        v, f = z["verts"].astype(float), z["faces"]
        v = cloth_warp(v, CLOTH_FIT.get(name))
        v = cloth_smooth_all(v, f, int(BED.get(name[0] + "_sm_all", 0)))
        for _ in range(int(BED.get(name[0] + "_subdiv", 0))):
            v, f = cloth_subdivide(v, f)
            v = cloth_smooth_all(v, f, int(BED.get(name[0] + "_sm_sub", 2)))
        if name == "duvet" and BED.get("d_trim", 0):
            f = cloth_trim_front(v, f, BED.get("d_trim_x0", 200.0), BED.get("d_trim_x1", 2100.0), BED.get("d_trim", 30.0), BED.get("d_trim_s", 140.0), pct=BED.get("d_trim_pct", 3.0), zmin=BED.get("d_trim_z", 300.0))
        sm = (CLOTH_FIT.get(name) or {}).get("smooth")
        sm = BED.get(name[0] + "_sm_bnd", sm)
        if sm:
            v = cloth_smooth_boundary(v, f, iters=int(sm))
        v = _cloth_detail(v, name)
        v = cloth_post(v, CLOTH_FIT.get(name))
        if name == "duvet":
            _DUVET_TOP.clear()
            _DUVET_TOP.update(_height_cells(v))
        elif name == "throw" and _DUVET_TOP:  # the throw rests ON the duvet: the two sheets were warped and detailed separately, so lift the throw where it dipped through
            v = _rest_on(v, _DUVET_TOP, th + 4.0)
        if name == "throw" and BED.get("t_clamp", 1):  # round 11: where the throw lies over the bare taupe fold, keep it above the mattress top (no taupe slivers showing through the folds)
            mw_, ml_, ins = min(BED["mw"], 1850.0), min(BED["ml"], 1900.0), BED.get("t_clamp_in", 90.0)
            inm = (v[:, 0] > BED["fm_x"] + ins) & (v[:, 0] < BED["fm_x"] + mw_ - ins) & (v[:, 1] > BED["fm_y"] + ins) & (v[:, 1] < BED["fm_y"] + ml_ - ins)
            v = v.copy()
            v[inm, 2] = np.maximum(v[inm, 2], BED["mt"] + th + 3.0)
        f = _top_up(v, f)
        if split_z is not None:
            if split_rect is not None:  # the skirt = what lies outside the mattress top in plan: a straight cut along its edge, not a contour wandering through the folds
                cxy = v[f][:, :, :2].mean(1)
                lo = (cxy[:, 0] < split_rect[0]) | (cxy[:, 0] > split_rect[2]) | (cxy[:, 1] < split_rect[1]) | (cxy[:, 1] > split_rect[3])
            else:
                lo = _smooth_z(v, f)[f].mean(1) < split_z
            low = _manifold_split(f, lo)
            if low.any() and (~low).any():
                halves = (_thick_cloth(v, f[~low], th), _thick_cloth(v, f[low], th))
                if all(g.check(h) == (True, True) for h in halves):
                    return halves
        return _thick_cloth(v, f, th)
    except Exception:  # noqa: BLE001  numpy missing or unreadable file: fall back
        return None


def _rotz(m, deg, cx=0.0, cy=0.0):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return m.transformed(lambda p: (cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c, p[2]))


def _spin(node, deg):
    """Turn a component tree about its own vertical axis by baking the rotation into its vertices."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for m in node["meshes"]:
        m["v"] = [[round(v[0] * c - v[1] * s, 5), round(v[0] * s + v[1] * c, 5), v[2]] for v in m["v"]]
    for k in node["children"]:
        _spin(k, deg)
    return node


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
def _rr_pts(x0, y0, x1, y1, rf, rb, seg, rfl=None, rbl=None):
    """Rounded rectangle; rf / rb the corner radii at the y0 / y1 side (the x1 side, or both sides), rfl / rbl the x0 side's when it differs."""
    rf, rb = max(rf, 2.0), max(rb, 2.0)
    rfl, rbl = max(rf if rfl is None else rfl, 2.0), max(rb if rbl is None else rbl, 2.0)
    return (g.arc_points(x1 - rf, y0 + rf, rf, -90, 0, seg) + g.arc_points(x1 - rb, y1 - rb, rb, 0, 90, seg)
            + g.arc_points(x0 + rbl, y1 - rbl, rbl, 90, 180, seg) + g.arc_points(x0 + rfl, y0 + rfl, rfl, 180, 270, seg))


def _two_circle_plan(c0, r0, c1, r1, n, i=0.0):
    """Outline (n points, counter-clockwise from the +x side) of the hull of two circles, both shrunk by i: a pill whose ends differ in size."""
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        u = (math.cos(a), math.sin(a))
        best = max(((c[0] + (r - i) * u[0]) * u[0] + (c[1] + (r - i) * u[1]) * u[1], c, r) for c, r in ((c0, r0), (c1, r1)))
        out.append((best[1][0] + (best[2] - i) * u[0], best[1][1] + (best[2] - i) * u[1]))
    return out


def _pad(x0, y0, x1, y1, rf, rb, z0, z1, er, seg, esteps=4, plan=None, lean=0.0, rl=None, wall=0, sub=None, soft=None):
    """Upholstered pad: rounded-rectangle plan (radius rf at the front corners, rb at the back) with every top and bottom edge
    radiused by er (a quarter circle in `esteps` steps). `lean` insets the plan by lean mm per mm of height (walls leaning in). Shade it smooth.
    wall: extra rings up the straight wall, sub: plan edges split to at most that many mm, soft(x, y, z, nx, ny) -> outward offset mm (soft cloth folds; round 10 taupe duvet fold)."""
    er = min(er, (z1 - z0) / 2 - 0.1, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1) if not plan else min(er, (z1 - z0) / 2 - 0.1)
    rf, rb = min(rf, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1), min(rb, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1)
    prof = [(er * (1 - math.sin(math.pi / 2 * k / esteps)), z0 + er * (1 - math.cos(math.pi / 2 * k / esteps))) for k in range(esteps + 1)]
    prof += [(er * (1 - math.cos(math.pi / 2 * k / esteps)), z1 - er + er * math.sin(math.pi / 2 * k / esteps)) for k in range(esteps + 1)]
    rings = [[(*p, z) for p in (plan(i + lean * (z - z0)) if plan else _rr_pts(x0 + i + lean * (z - z0), y0 + i + lean * (z - z0), x1 - i - lean * (z - z0), y1 - i - lean * (z - z0),
                                                                                  rf - i - lean * (z - z0), rb - i - lean * (z - z0), seg,
                                                                                  None if rl is None else rl[0] - i - lean * (z - z0), None if rl is None else rl[1] - i - lean * (z - z0)))] for i, z in prof]
    if wall:
        k0 = esteps  # last bottom-edge ring / first top-edge ring: the wall runs between them
        z_a, z_b = rings[k0][0][2], rings[k0 + 1][0][2]
        extra = []
        for j in range(1, wall + 1):
            t = j / (wall + 1)
            extra.append([(pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t, z_a + (z_b - z_a) * t) for pa, pb in zip(rings[k0], rings[k0 + 1])])
        rings = rings[:k0 + 1] + extra + rings[k0 + 1:]
    if sub:
        cnt = []
        r0 = rings[0]
        for k in range(len(r0)):
            cnt.append(max(1, int(math.ceil(math.hypot(r0[(k + 1) % len(r0)][0] - r0[k][0], r0[(k + 1) % len(r0)][1] - r0[k][1]) / sub))))
        rings = [[(pa[0] + (r[(k + 1) % len(r)][0] - pa[0]) * u / cnt[k], pa[1] + (r[(k + 1) % len(r)][1] - pa[1]) * u / cnt[k], pa[2] + (r[(k + 1) % len(r)][2] - pa[2]) * u / cnt[k])
                  for k, pa in enumerate(r) for u in range(cnt[k])] for r in rings]
    if soft:
        out = []
        for r in rings:
            n = len(r)
            cx, cy = sum(p[0] for p in r) / n, sum(p[1] for p in r) / n
            o = []
            for k, p in enumerate(r):
                a_, b_ = r[(k - 1) % n], r[(k + 1) % n]
                tx, ty = b_[0] - a_[0], b_[1] - a_[1]
                ln = math.hypot(tx, ty) or 1.0
                nx, ny = ty / ln, -tx / ln
                if nx * (p[0] - cx) + ny * (p[1] - cy) < 0:
                    nx, ny = -nx, -ny
                d = soft(p[0], p[1], p[2], nx, ny)
                o.append((p[0] + nx * d, p[1] + ny * d, p[2]))
            out.append(o)
        rings = out
    m = g.Mesh()
    m.poly(list(reversed(rings[0])))
    for a, b in zip(rings, rings[1:]):
        n = len(a)
        for k in range(n):
            m.poly([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
    m.poly(rings[-1])
    return _fix(m)


def _soft_fold(zb, zt, bulge, amp):
    """Outward offset (mm) that makes a pad wall read as thick soft cloth: a pillowy bulge at mid height plus long, slightly slanted pleats (photo 39: the taupe duvet fold at the foot). Zero at the bottom and top
    edges, so the outline of the pad barely moves."""
    def f(x, y, z, nx, ny):
        t = min(1.0, max(0.0, (z - zb) / (zt - zb)))
        w = math.sin(math.pi * t)
        pl = (math.sin((x * 0.83 + y * 0.56) / 230.0 + z / 150.0 + 0.4) + 0.7 * math.sin((x * 0.31 - y * 0.95) / 170.0 + z / 110.0 + 2.1) + 0.45 * math.sin((x * 0.6 + y * 0.8) / 95.0 - z / 90.0 + 4.0)) / 2.15
        return bulge * w + amp * w * pl
    return f


def _mfold(Bd, zb, zt):
    """_pad keywords for the mattress' soft fold relief (BED mfold_b bulge, mfold_a pleat amplitude in mm; 0 = the crisp block of rounds 1-9)."""
    if not (Bd.get("mfold_b", 0.0) or Bd.get("mfold_a", 0.0)):
        return {}
    return dict(wall=int(Bd.get("mwall", 10)), sub=Bd.get("msub", 45.0), soft=_soft_fold(zb, zt, Bd.get("mfold_b", 0.0), Bd.get("mfold_a", 0.0)))


def _vpad(x0, x1, zb, zt, y0, y1, r_top, r_bot, er, seg, r_top_r=None):
    """Upright pad (headboard panel): outline in x-z with rounded top corners, thickness y0..y1, radiused edges. r_top_r: the right top corner's radius when it differs."""
    m = _pad(x0, zb, x1, zt, r_bot, r_top if r_top_r is None else r_top_r, y0, y1, er, seg, rl=None if r_top_r is None else (r_bot, r_top))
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


def _slab_cells(xs, ys, top, bottom, include):
    """Closed height-field solid over the grid cells where include(i, j) is true (walls where a neighbouring cell is left out)."""
    nx, ny = len(xs), len(ys)
    T = [[(xs[i], ys[j], top(xs[i], ys[j])) for j in range(ny)] for i in range(nx)]
    B = [[(xs[i], ys[j], min(bottom(xs[i], ys[j]), T[i][j][2] - 1.0)) for j in range(ny)] for i in range(nx)]
    inc = [[include(i, j) for j in range(ny - 1)] for i in range(nx - 1)]
    ok = lambda i, j: 0 <= i < nx - 1 and 0 <= j < ny - 1 and inc[i][j]  # noqa: E731
    m = g.Mesh()
    for i in range(nx - 1):
        for j in range(ny - 1):
            if not inc[i][j]:
                continue
            m.poly([T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]])
            m.poly([B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]])
            if not ok(i, j - 1):
                m.poly([B[i][j], B[i + 1][j], T[i + 1][j], T[i][j]])
            if not ok(i, j + 1):
                m.poly([B[i + 1][j + 1], B[i][j + 1], T[i][j + 1], T[i + 1][j + 1]])
            if not ok(i - 1, j):
                m.poly([B[i][j + 1], B[i][j], T[i][j], T[i][j + 1]])
            if not ok(i + 1, j):
                m.poly([B[i + 1][j], B[i + 1][j + 1], T[i + 1][j + 1], T[i + 1][j]])
    return _fix(m)


def _plump_pillow(cx, pw, y0, pd, ph, z0, k, q, Bd):
    """An overstuffed pillow leaning on the pad (owner order: plump, thick rounded edges, sagging corners, quilted diamonds, rumples). A closed
    slab in the pillow's own tilted frame (u across, w up the slant, n out of the face): thickness H*sqrt(1-a^4)*sqrt(1-b^4) is a flat plump
    face with an elliptic rim; the upper corners droop; matelasse diamonds on the front face; crossed-wave rumples. Bd p_th (half thickness),
    p_sag (corner droop), p_rum (rumple mm)."""
    th = math.atan2(ph, pd) + math.radians(Bd.get('p_lean', 0.0))
    ls = math.hypot(pd, ph) * Bd.get('p_ls', 1.04)
    H = Bd.get('p_th', 92.0)
    sag, rum = Bd.get('p_sag', 38.0), Bd.get('p_rum', 5.0)
    st, ct = math.sin(th), math.cos(th)

    def prof(u, w):
        a, b, pe = abs(2 * u / pw), abs(2 * w / ls - 1), Bd.get('p_e', 4.0)
        return math.sqrt(max(0.0, 1 - a ** pe)) * math.sqrt(max(0.0, 1 - b ** pe)), a, w / ls

    def top(u, w):
        e, a, t = prof(u, w)
        dia = 2.6 * (abs(math.sin(math.pi * (u + w * 1.4) / 40.0)) + abs(math.sin(math.pi * (u - w * 1.4) / 40.0))) - 2.6
        return H * e * (1 + 0.12 * math.sin(u / 90 + k)) + (dia + _wrinkle(u + 900 * k, w, rum, 120.0)) * min(1.0, e * 4) - sag * a ** 3 * t ** 3

    def bot(u, w):
        e, a, t = prof(u, w)
        return -0.9 * H * e - sag * a ** 3 * t ** 3

    m = slab(_grid(-pw / 2, pw / 2, max(10, int(pw / (7 * q)))), _grid(0.0, ls, max(10, int(ls / (7 * q)))), top, bot)
    m = m.transformed(lambda p: (cx + p[0], y0 + p[1] * ct - (p[2] + H) * st, p[1] * st + (p[2] + H) * ct))
    dz = z0 - min(v[2] for v in m.v)  # the lowest rim rests on the coverlet
    return m.transformed(lambda p: (p[0], p[1], p[2] + dz))


def _ruched_radial(length, r, at, nz=48, nth=72):
    """Bolster along x with radial gathers (ruching) that grow toward both ends, pinched ends, smooth middle."""
    rings = []
    for k in range(nz + 1):
        t = -1 + 2 * k / nz
        a = abs(t)
        pinch = 1.0 if a < 0.78 else max(0.2, 1 - ((a - 0.78) / 0.22) ** 1.5 * 0.8)
        ga = 0.13 * r * _smooth((a - 0.25) / 0.7)  # radial pleats gather from the ends well into the body (owner: gathered, pleated ends)
        z = t * length / 2
        ring = []
        for q in range(nth):
            th = 2 * math.pi * q / nth
            rr = r * pinch * (1 + 0.035 * math.sin(2 * th + 3.1 * t) * math.sin(5 * t + 1.0)) + ga * math.cos(16 * th + 0.5 * t) + BED.get('bol_cr', 0.0) * r * (math.sin(11 * th + 2.0 * t) + 0.6 * math.sin(7 * th - 1.5 * t + 1.0)) * (0.55 + 0.45 * math.sin(3 * t + 0.7))  # soft body creases + pleats; bol_cr: lengthwise crinkle along the whole body (round 11)
            ring.append((z, rr * math.cos(th), rr * math.sin(th)))
        rings.append(ring)
    m = g.Mesh()
    for a_, b_ in zip(rings, rings[1:]):
        for q in range(nth):
            q2 = (q + 1) % nth
            m.poly([a_[q], a_[q2], b_[q2], b_[q]])
    m.poly(list(reversed(rings[0])))
    m.poly(rings[-1])
    return _fix(g.translate(m, *at))


BED = dict(mw=1850.0, ml=1900.0, fm_x=180.0, fm_y=220.0, fm_yb=53.9, mt=410.775, ft=211.6875, rf=253.4305, rb=118.4855, er=59.577, mrf=241.9526, mer=74.6015, hb_x0=-262.4, hb_x1=2653.4, hb_top=1203.4388, hb_y0=127.4, hb_y1=283.1, hb_rt=189.4611, ip_in=182.6648, ip_zb=240.317, ip_top=1040.1238, ip_y0=-126.5388, ip_y1=188.4232, ip_rt=202.7357, pd=368.7924, p1x=0.2683, p1w=708.9878, p2x=0.7535, p2w=1027.39, py=360.0835, ph=433.0328, bx=0.5147, by=410.5648, bl=666.3101, br=71.6459, tw=691.0, tl=2121.4, rx=0.623, ry=420.6, rang=-11.3, ce0=0.622, ce1=0.311, fold_amp=60.0, fine=14.0, cfold=1.0, cvalley=0.0, cx1=1.0, dt=190.0, ht=330.0, hh=320.0, dd=90.0, ip_er=45.9783, pl_in=4.4916, pl_ib=66.7329, pl_rfd=68.4533, tz0=50.6694, tr_lean=-0.0127, pl_h=83.7506, mxl=80.0, mxr=-4.5157, myf=28.604, myb=8.0816, mrb=13.0487, mzb=68.584, mt_lean=0.0242, p_se=6.4117, p_ear=139.84, p_ew=0.0604, p2rot=0.71, p1rot=5.4008, ip_rtr=126.5968, ip_in_r=351.7442, hb_er=50.2863, hb_rb=42.4387, ip_rb=40.1617, hb_z0=650.0, p_th=80.0, p_sag=38.0, p_rum=5.0, crinkle=3.2, tfold=16.0)
BED.update(p_th=70.0, p_sag=30.0, pl_h=46.0, bz0=28.0, bz1=52.0, crinkle=6.5, billow=8.0, duvet_th=30.0, tfold=19.0, tfold_wl=84.0, skirt=0)  # round 7: lower thin bronze plinth, lofted crinkled cotton duvet, deep soft velvet runner folds
BED.update(p1x=0.287, p2x=0.7865, py=310.0835, pd=268.7924, p1rot=14.4008, p2rot=9.71, p1w=700.0, p2w=880.0, by=435.5648, ip_in=170.1648, ip_zb=227.817, ip_y1=168.4232, ip_rt=162.7357)  # round 8: pillow POSE fit (tools: v8/psearch8.py) with the sizes p1w 700 / p2w 880 held at the MoGe metric read (point cloud of the SAM mask, 908 mm per MoGe m from the bed-wall plane); head pad ip_* / hb_* re-fitted with the pillows fixed
BED.update(p1x=0.287, p2x=0.7965, py=298.0835, pd=232.7924, ph=433.0328, p1rot=17.4008, p2rot=14.21, p_th=46.0, p_sag=12.0, p_ls=1.04, p_lean=0.0, p_z0=22.0, ip_in=170.1648, ip_zb=227.817, ip_y1=176.4232, ip_rt=162.7357)  # round 10: pillow pose + head-pad fit through the engine (v10/pil10.py), sizes p1w 700 / p2w 880 held
BED.update(mxl=83.2, mxr=-28.5157, myf=28.604, myb=-7.9184, mrb=18.0487, mzb=60.584, mt_lean=0.0442, mrf=231.0726, mer=74.6015, mt=410.775, rf=261.4305, rb=126.4855, er=59.577, tz0=50.6694, tr_lean=-0.0127, fm_x=180.0, fm_y=220.0, fm_yb=53.9, ft=211.6875)  # round 10: mattress / tray fit through the engine (v10/mat10.py)
BED.update(p1w=700.0, p2w=904.0, ph=428.2328, p1x=0.293, p2x=0.7905, py=302.8835, pd=227.9924, p1rot=16.8008, p2rot=16.81, p_th=43.6, p_sag=-16.8, p_z0=34.0)  # round 10: pillow pose + sizes re-fit with head_inner weighted (v10/pw10.py)

BED.update(d_sm_all=10, t_sm_all=10, d_sm_bnd=60, t_sm_bnd=60, d_subdiv=1, t_subdiv=1, d_trim=10.0, d_trim_pct=3.0, crinkle=2.2, billow=5.0, tfold=14.0)  # round 11: clean soft cloth (smoothed sim, one subdivision, hem trimmed to a gentle wave, gentler creases)
BED.update(p1w=706.48, p1x=0.2917, py=300.0, p2rot=17.026, p_th=37.6, p_z0=30.4, p_sag=8.0, p_rum=7.0, bol_cr=0.06)  # round 11: natural pillow sag (+8, was the overfit -16.8) and rumple, refit pose (v11/pw11.py); lengthwise bolster crinkle
BED.update(mxl=75.2, mxr=-36.5157, myf=28.604, myb=-36.7184, mrb=23.0487, mzb=60.584, mt_lean=0.0442, mrf=218.2726, mer=74.6015, mt=410.775, rf=261.4305, rb=134.4855, er=65.577, tz0=50.6694, tr_lean=-0.0027, fm_x=180.0, fm_y=220.0, fm_yb=53.9, ft=211.6875)  # round 11: mattress / tray refit through the engine with the smooth cloth (v11/mat11.py)
BED.update(crinkle=1.8, billow=3.0, tfine=1.5, mfold_b=6.0, mfold_a=3.0)  # round 11: calmer sheet, fine diagonal throw creases, soft thick duvet fold (mfold route)
BED.update(p1w=721.48, p2w=919.0, ph=428.2328, p1x=0.2977, p2x=0.7905, py=316.0, pd=227.9924, p1rot=15.8008, p2rot=18.026, p_th=32.0, p_z0=30.4)  # round 11 final: pillow pose (SC 1.0 search v11/pw11.py); p_th held at 32 (the search wanted 25.6, flat)

BED.update(p_th=46.0, p_rum=12.0, p_e=3.2)  # round 11: plumper pillows with softer crumpled edges (the search's thin 32 mm read as flat boards in the render)
BED.update(p_th=40.0, p_rum=8.0, p_e=4.0, crinkle=2.4, tfine=2.5)  # round 11 r65 (crinkle 4.2 in r64 read as regular bubbles, 2.4 kept): pillow compromise (the plump r63 pillows cost pillow texture), the sheet's crease amplitude back up (smoothing alone cost coverlet texture), stronger fine throw creases

def platform_bed(mw=1800, ml=2000, lod=2, **_):
    """Bed of reference 39, built from the zoomed photo: a thick rounded upholstered bumper frame (250 high, top edge radius 90, stadium foot)
    on a recessed plinth with a bronze-gold band; a crisp mattress block in a darker grey knit cover standing 150 above the frame; a thin
    quilted coverlet folded back diagonally over the head and right half; a dark velvet runner with long parallel folds laid diagonally to
    the foot-right and falling over the foot edge; two large quilted (matelasse) pillows with pointed ears and a ruched bolster; a wide back
    pad with large rounded top corners and a proud inner pad. Origin at the foot-left corner of the frame; the head is at +y."""
    s = SEG[lod]
    Bd = BED
    mw, ml = min(float(mw), Bd['mw']), min(float(ml), Bd['ml'])
    X0, Y0 = Bd['fm_x'], Bd['fm_y']
    BW, BD = mw + 2 * Bd['fm_x'], ml + Bd['fm_y'] + Bd['fm_yb']
    mt = Bd['mt']  # mattress top above the frame top (the fat bumper is the dominant shape at the foot and side)
    ft = Bd['ft']
    kids = []
    kids.append(_grp("Bed tray", [_pad(0, 0, BW, BD, Bd['rf'], Bd['rb'], Bd.get('tz0', 36.0), ft, Bd['er'], 4 * s, 8, lean=Bd.get('tr_lean', 0.0))], "velvet_cream", role="bed", smooth=True))
    kids.append(_grp("Bed plinth", [_pad(Bd.get('pl_in', 36.0), Bd.get('pl_in', 36.0), BW - Bd.get('pl_in', 36.0), BD - Bd.get('pl_ib', 24.0), Bd['rf'] - Bd.get('pl_in', 36.0) + Bd.get('pl_rfd', 0.0), 40, 0, Bd.get('pl_h', 38.0), 4, 3 * s, 1)], "bronze_gold", role="bed"))
    kids.append(_grp("Bronze band", [_pad(-3, -3, BW + 3, BD + 3, Bd['rf'] + 3, Bd['rb'] + 3, Bd.get('bz0', 76.0), Bd.get('bz1', 112.0), 2, 3 * s, 1)], "bronze_gold", role="bed"))
    kids.append(_grp("Shadow line", [_pad(-2, -2, BW + 2, BD + 2, Bd['rf'] + 2, Bd['rb'] + 2, 114, 122, 2, 3 * s, 1)], "black_gloss", role="bed"))
    kids.append(_grp("Mattress", [_pad(X0 - Bd.get('mxl', 0.0), Y0 - Bd.get('myf', 0.0), X0 + mw + Bd.get('mxr', 0.0), Y0 + ml + Bd.get('myb', 0.0), Bd['mrf'], Bd.get('mrb', 40.0), ft - Bd.get('mzb', 60.0), mt, Bd['mer'], 3 * s, 3, lean=Bd.get('mt_lean', 0.0), **_mfold(Bd, ft - Bd.get('mzb', 60.0), mt))], "mattress_cover", role="bed", smooth=True))
    mp_ = [(*p_, mt - 9.0) for p_ in _rr_pts(X0 + 7, Y0 + 7, X0 + mw - 7, Y0 + ml - 7, 113, 33, 3 * s)]
    kids.append(_grp("Mattress piping", [tube(mp_ + mp_[:1], 6.0, 6)], "mattress_cover", role="bed", smooth=True))
    # headboard: wide back pad (large rounded top corners) and a proud inner pad inset 60 from its top and sides
    bx0, bx1 = Bd['hb_x0'], Bd['hb_x1']  # the frame is left-aligned in the 2.4 m pad; the right wing holds the bedside
    kids.append(_grp("Headboard back pad", [_vpad(bx0, bx1, Bd.get('hb_z0', 36.0), Bd['hb_top'], BD + Bd['hb_y0'], BD + Bd['hb_y1'], Bd['hb_rt'], Bd.get('hb_rb', 30.0), Bd.get('hb_er', 50.0), 3 * s)], "velvet_back", role="bed", smooth=True))
    # the inner pad stands behind the pillows: its front face is never in front of their backs (a pad fitted to a photo's outline would otherwise poke through them)
    pil_back = max(Y0 + ml - Bd['py'] + Bd['pd'] + abs(math.sin(math.radians(Bd.get(f'p{k + 1}rot', 0.0)))) * Bd[f'p{k + 1}w'] / 2 for k in (0, 1)) + 1.0
    kids.append(_grp("Headboard inner pad", [_vpad(bx0 + Bd['ip_in'], bx1 - Bd.get('ip_in_r', Bd['ip_in']), Bd['ip_zb'], Bd['ip_top'], max(BD + Bd['ip_y0'], pil_back), BD + Bd['ip_y1'], Bd['ip_rt'], Bd.get('ip_rb', 30.0), Bd.get('ip_er', 34.0), 3 * s, r_top_r=Bd.get('ip_rtr'))], "velvet_greige", role="bed", smooth=True))
    kids.append(_grp("Reading light fitting", [g.frustum((bx1 - 210, BD + 12, 1120), (bx1 - 210, BD - 10, 1120), 22, 22, 12)], "black_gloss", role="bed"))
    # coverlet: thin light quilted cover folded back diagonally; it covers the head and right half and drops over the right side
    xa, xb, ya, yb = X0 - 6.0, X0 + mw * Bd.get('cx1', 1.0) + 6.0, Y0 - 6.0, Y0 + ml - 20.0  # cx1: how far across the mattress the coverlet reaches (photo: the sheet shows beyond it)
    DD, HH = Bd.get('dd', 120.0), Bd.get('hh', 200.0)  # the coverlet's reach past the mattress edge and how far it hangs down the frame

    def y_edge(x):
        return Y0 + ml * (Bd['ce0'] - Bd['ce1'] * (x - X0) / mw) + 55 * math.sin(x / 75 + 0.4) + 28 * math.sin(x / 33 + 1.7)

    def cov(x, y):
        return _smooth((y - y_edge(x)) / 70.0 + 0.5)

    def cover_top(x, y):
        ox, oy = max(xa - x, x - xb, 0.0), max(ya - y, 0.0)
        o = math.hypot(ox, oy)
        drop = HH * (1 - math.sqrt(max(0.0, 1 - min(1.0, o / DD) ** 2))) * (1 + 0.05 * math.sin((x if oy >= ox else y) / 90.0))
        fold = (12 * math.sin(x / 160 + y / 260) + 8 * math.sin(x / 70 - y / 110 + 1.3) + 10 * math.sin(y / 380 - 0.6) * math.cos(x / 230) + _wrinkle(x, y, 3.0, 150.0)
                + 2.6 * (abs(math.sin(math.pi * (x + y) / 40.0)) + abs(math.sin(math.pi * (x - y) / 40.0))) - 2.6)  # matelasse: stitch grooves on a 28 mm diamond grid
        c = cov(x, y)
        # soft goods drape: the broad folds deeper (cfold), a pooled valley line running down the bed, and the side drop hanging onto the rim
        fold *= Bd.get('cfold', 1.0)
        fold += Bd.get('cvalley', 0.0) * math.exp(-(((x - X0) / mw - 0.55 + 0.12 * (y - Y0) / ml) / 0.07) ** 2)
        return mt + 2 + c * (16 + fold) - drop * _smooth(c * 3)

    def surf(x, y):  # what a thing laid on the bed rests on
        return cover_top(x, y) if cov(x, y) > 0.03 else mt + 2.0

    q = Bd.get('q', 2.0)  # mesh coarsening divisor: 2 keeps the folds (~85k faces per bed); 1 (~290k) hung SketchUp builds
    xs = _axis(xa, xb, max(6, int(mw / (7 * q))), DD, 10)
    ys = _axis(ya, yb, max(6, int((yb - ya) / (7 * q))), DD, 10, 0.0)
    inc = lambda i, j: cov((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2) > 0.03  # noqa: E731
    cover = _cloth_asset("duvet", Bd.get("duvet_th", 14.0), split_z=(mt - Bd.get('skirt_dz', 30.0)) if Bd.get('skirt', 1) else None,
                         split_rect=(X0 + Bd.get('skirt_in', 4.0), Y0 + Bd.get('skirt_in', 4.0), X0 + mw - Bd.get('skirt_in', 4.0), 1e9)) if Bd.get('cloth', 1) else None
    if cover is None:
        cover = _slab_cells(xs, ys, cover_top, lambda x, y: cover_top(x, y) - 14.0, inc)
    skirt = None
    if isinstance(cover, tuple):
        cover, skirt = cover
    wrap = _wrap("Bedding", [_grp("Duvet", [cover], "duvet_white", role="bed", smooth=True), _grp("Duvet skirt", [skirt], "duvet_skirt", role="bed", smooth=True) if skirt and skirt.f else None], role="bed")
    kids.append(wrap)
    # pillows: two large quilted (matelasse) pillows leaning on the inner pad, the right one larger, pointed ears, small diamond relief
    pd = Bd['pd']
    for k, (pcx, pw) in enumerate(((X0 + mw * Bd['p1x'], Bd['p1w']), (X0 + mw * Bd['p2x'], Bd['p2w']))):
        px, py0 = pcx - pw / 2, Y0 + ml - Bd['py']

        def pil(x, y, k=k, px=px, pw=pw, py0=py0):
            ux, t = (x - px) / pw, (y - py0) / pd
            sx = max(0.0, 1 - abs(2 * ux - 1) ** Bd.get('p_se', 6.0)) ** (1 / Bd.get('p_se', 6.0))
            body = 0.82 * t + 0.18 * math.sqrt(max(0.0, 1 - (1 - t) ** 2))
            ears = Bd.get('p_ear', 100.0) * (math.exp(-(ux / Bd.get('p_ew', 0.04))) + math.exp(-((1 - ux) / Bd.get('p_ew', 0.04)))) * t ** 1.6
            diamond = 2.8 * (abs(math.sin(math.pi * (x + y * 1.6) / 40.0)) + abs(math.sin(math.pi * (x - y * 1.6) / 40.0))) - 2.8  # matelasse: grooves on a 28 mm diamond grid
            crease = 5 * math.sin(x / 55 + k) * t + _wrinkle(x, y, 3.0, 130.0 + 20 * k)
            return mt + 36 + (Bd['ph'] * body + ears) * (0.25 + 0.75 * sx) + diamond + crease
        if Bd.get('pil_old'):
            pm = slab(_grid(px, px + pw, max(8, int(pw / (4 * q)))), _grid(py0, py0 + pd, max(8, int(pd / (4 * q)))), pil, lambda x, y: mt + 20)
        else:
            pm = _plump_pillow(px + pw / 2, pw, py0, pd, Bd['ph'], mt + Bd.get('p_z0', 22.0), k, q, Bd)
        if Bd.get(f'p{k + 1}rot', 0.0):  # a pillow turned a little in plan (the photo's left pillow slants)
            pm = _rotz(pm, Bd[f'p{k + 1}rot'], px + pw / 2, py0 + pd / 2)
        kids.append(_grp(f"Pillow {k + 1}", [pm], "pillow_greige" if k == 0 else "pillow_greige_r", role="bed", smooth=True))
    bxm, bym = X0 + mw * Bd['bx'], Y0 + ml - Bd['by']
    kids.append(_grp("Bolster", [_ruched_radial(Bd['bl'], Bd['br'], (bxm, bym, surf(bxm, bym) + Bd['br']))], "bolster_greige", role="bed", smooth=True))
    # runner: dark velvet, from the top-left across the bed to the foot-right, mostly flat with long parallel folds, falling over the foot edge
    th, tw, tl = 9.0, Bd['tw'], Bd['tl']  # a wide heavy runner (0.9 m)
    cx, cy = X0 + mw * Bd['rx'], Y0 + Bd['ry']
    ang = math.radians(Bd['rang'])
    c, sn = math.cos(ang), math.sin(ang)

    def tmap(u, v):
        return cx + (u - tl / 2) * c - (v - tw / 2) * sn, cy + (u - tl / 2) * sn + (v - tw / 2) * c

    DT, HT = Bd.get('dt', 190.0), Bd.get('ht', 190.0)  # how far the runner shelf reaches past the frame edge and how deep it falls

    def tpos(u, v):
        x, y = tmap(u, tw / 2 + (v - tw / 2) * (0.7 + 0.3 * _smooth(min(u, tl - u) / 450.0)))  # the ends taper a little
        e = min(u, tl - u, v, tw - v)
        ph = v / 130.0 + 0.18 * math.sin(u / 420.0)  # long parallel folds
        fr = ph - math.floor(ph)
        fl_ = 1 - abs(2 * fr - 1)
        cr = 0.25 * fl_ ** 2 + 0.75 * _smooth(fl_)  # rounded crests
        lines = (0.8 + 0.4 * math.sin(u / 500.0 + 1)) * Bd.get('fold_amp', 30.0) * (cr - 0.4)
        cxm = min(max(x, xa), xb)
        ox, oy = x - cxm, min(0.0, y - ya)
        o = math.hypot(ox, oy)
        d0 = min(o, DT)
        fold = lines * (1 + 2.2 * d0 / DT)  # deeper folds where it falls
        if o > DT:  # beyond the shelf the cloth hangs straight down
            k_ = DT / o
            x, y = cxm + ox * k_, ya + oy * k_
        pl = 34 * (cr - 0.4) * _smooth(d0 / 50)  # the same folds carry on down the frame
        if abs(oy) >= abs(ox):
            y -= pl
        else:
            x += pl * (1 if ox > 0 else -1)
        drop = HT * (1 - math.sqrt(max(0.0, 1 - (d0 / DT) ** 2))) + max(0.0, o - DT)
        zb = surf(min(max(x, xa), xb), max(y, ya + 1)) + 12.0
        z = zb + fold * _smooth(e / 40 + 0.2) + Bd.get('fine', 0.0) * math.sin(v * 2 * math.pi / 46.0 + u / 260.0) * _smooth(e / 60) - drop - 6 * (1 - _smooth(e / 22))
        zmin = ft + 12.0 if (0 <= x <= BW and 0 <= y <= BD) else 110.0
        d_ = (z - zmin) / 14.0
        return x, y, zmin + 14.0 * ((d_ + math.log1p(math.exp(-d_))) if d_ > 0 else math.log1p(math.exp(d_)))

    us, vs = _grid(0, tl, max(30, int((110 + 4 * s) / q))), _grid(0, tw, max(16, int((56 + 2 * s) / q)))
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
    tm = (_cloth_asset("throw", th) if Bd.get('cloth', 1) else None) or tm
    kids.append(_grp("Throw", [_fix(tm)], "throw_charcoal", role="bed", smooth=True))
    return _wrap("Platform bed", kids, role="bed", bom=f"Platform bed {mw:.0f} x {ml:.0f}: bumper frame, mattress, headboard pads, coverlet, runner and pillows")


# ---- bedside, lamp, bust ----------------------------------------------------------------------------------------
LAMP = dict(bw=132.0, bh=228.6, ar=67.5, az=135.75, bz=190.0, bsp=50.0, depth=324.4, sz0=324.5, sz1=646.55, sr0=257.75, sr1=116.0)


def table_lamp_stone(lod=2, **_):
    """Cream travertine block with an arched U cut-out (about 40 % of its width, 60 % of its height deep), black rod with a row of three black balls, tall linen cone shade with a black finial."""
    s = SEG[lod]
    L = LAMP
    bw, bh, ar, az = L['bw'], L['bh'], L['ar'], L['az']  # half width, height, arch radius, arch centre height
    arc = [(ar * math.cos(math.radians(a)), az - ar * math.sin(math.radians(a))) for a in range(0, 181, 15)]
    prof = [(-bw, 0), (bw, 0), (bw, bh), (ar, bh)] + arc + [(-ar, bh), (-bw, bh)]
    from shapely.geometry import Polygon
    from .bedroom_suite import region_mesh  # triangulated prism: the U notch is a concave outline, a fan-triangulating consumer would fill it
    blk = region_mesh(Polygon(prof).buffer(0), -L['depth'] / 2, L['depth'] / 2)
    rod = g.frustum((0, 0, L['bz']), (0, 0, L['sz1'] - 10), 7, 7, 8)
    beads = [sphere(22, 6, (k * L['bsp'], 0, L['bz'])) for k in (-1, 0, 1)]  # photo: a row of three black balls across the U, on the rod
    shade = g.frustum((0, 0, L['sz0']), (0, 0, L['sz1']), L['sr0'], L['sr1'], 4 * s)
    fin = [g.frustum((0, 0, L['sz1']), (0, 0, L['sz1'] + 28), 9, 9, 6), sphere(16, 5, (0, 0, L['sz1'] + 40))]
    kids = [_grp("Lamp block", blk, "cream_stone"), _grp("Lamp beads", beads, "black_gloss", smooth=True),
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


DRUM = dict(r=250.0, h=429.2, lamp_dx=-6.0, lamp_dy=-179.7, lamp_rot=10.0)  # lamp_rot: the lamp's turn (the photo shows its block face-on)


def bedside_drum(r=270, h=540, lod=2, **_):
    """Round cream drum bedside with two drawers (recessed groove between them, brass knobs), a dark glossy top and the lamp."""
    s = SEG[lod]
    r, h = min(r, DRUM['r']), DRUM['h']  # SPEC_v2: 500 dia x 550 high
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
    lamp["at"] = [DRUM['lamp_dx'], DRUM['lamp_dy'], h]
    if DRUM['lamp_rot']:
        _spin(lamp, DRUM['lamp_rot'])  # baked into the vertices (the node frame carries no rotation for the proof raster)
    kids.append(lamp)
    return _wrap("Round drum bedside", kids, role="bedside")


BUST = dict(hx=358.5, hy=90.0, h=1030.0, rc=47.5, pdx=22.5, pdy=0.0, bz=385.0, bdx=526.0, bdy=-346.0, bs=1.125, ph=360.0, phx=152.9, phy=225.0, shw=215.0, shx=-57.5, nr=81.0, nx=20.5, hr=104.5, hx0=-16.0, hz=1.3)


def bust_block(lod=2, **_):
    """Upholstered wing/pad (same velvet as the back pad) with a classical plaster bust standing at bz (on the bedside behind the bed's side
    pad); one cheek black. BUST holds the dimensions, fitted to the reference photo."""
    s = SEG[lod]
    BU = BUST
    blk = [_pad(BU['pdx'] - BU['hx'], BU['pdy'] - BU['hy'], BU['pdx'] + BU['hx'], BU['pdy'] + BU['hy'], BU['rc'], BU['rc'], 0, BU['h'], 30, 3 * s)]
    if BU['ph'] > 0:  # low plinth the bust stands on, in front of the pad
        blk.append(_pad(BU['bdx'] - BU['phx'], BU['bdy'] - BU['phy'], BU['bdx'] + BU['phx'], BU['bdy'] + BU['phy'], 30, 30, 0, BU['ph'], 20, 3 * s))
    z0 = BU['bz']
    sh = g.translate(g.rounded_box(BU.get('shw', 290.0), 150, 120, 44, 3), BU.get('shx', -145.0), -75, z0)  # shoulders / chest plate (the photo's bust turns: the right shoulder is the longer)
    neck = g.frustum((BU.get('nx', 0.0), 0, z0 + 110), (BU.get('nx', 0.0), 0, z0 + 200), BU.get('nr', 46.0), BU.get('nr', 46.0) * 0.83, 10)
    head = sphere(BU.get('hr', 76.0), 10, (BU.get('hx0', 0.0), 0, z0 + 275), sy=1.1, sz=BU.get('hz', 1.22))
    nose = g.box(-9, -90, z0 + 255, 9, -68, z0 + 303)
    brow = g.translate(g.rounded_box(110, 26, 16, 7, 2), -55, -78, z0 + 308)
    curls = [sphere(25, 5, (math.cos(a_) * 66, math.sin(a_) * 62 + 8, z0 + 330 + 8 * math.cos(3 * a_))) for a_ in [math.radians(t) for t in range(0, 360, 36)]]
    curls += [sphere(26, 5, (0, 6, z0 + 356)), sphere(24, 5, (-30, -22, z0 + 350)), sphere(24, 5, (30, -22, z0 + 350))]
    patch = g.translate(sphere(30, 6).transformed(lambda p_: (p_[0] * 1.5, p_[1] * 0.5, p_[2] * 2.7)), 38, -78, z0 + 275)  # the black half of the face
    T = lambda p_: (BU['bdx'] + p_[0] * BU['bs'], BU['bdy'] + p_[1] * BU['bs'], z0 + (p_[2] - z0) * BU['bs'])  # noqa: E731
    kids = [_grp("Bust block", blk, "velvet_greige", role="bedside", smooth=True),
            _grp("Bust", [m_.transformed(T) for m_ in [sh, neck, head, nose, brow] + curls], "bust_plaster", role="decor", smooth=True),
            _grp("Bust shadow patch", [_fix(patch.transformed(T))], "black_gloss", role="decor", smooth=True)]
    return _wrap("Bust on upholstered block", kids, role="bedside")


# ---- bench ----------------------------------------------------------------------------------------------------------
BENCH = dict(rl=220.95, rr=205.75, cyl=301.55, cyr=268.1, length=1170.0, depth=575.3, zs=253.2, seat_h=100.8, er=133.7, cush_x=63.4, cush_w=286.0, cush_d=315.0, cush_t=75.8, bol_r=61.75, bol_dx=196.6, bol_z=56.0, bol_len_trim=30.0, sph_r=118.9, sph_dx=269.7, leg_x0=77.0, leg_x1=180.0, leg_y=215.0, leg_yb=88.6, lx=30.0)


def bench_oval(lod=2, length=1300, depth=560, **kw):
    """Oatmeal boucle bench: a pill-shaped seat, a separate round cushion on the left end, a big bolster across the right end, a dark
    timber slab leg (left) and one polished bronze sphere foot (right). Dimensions come from BENCH (fitted to the reference photo)."""
    s = SEG[lod]
    B = {**BENCH, **kw}
    length, depth = min(length, B["length"]), min(depth, B["depth"])
    zs, sh, er = B["zs"], B["seat_h"], B["er"]
    lx = B.get('lx', 0.0)  # the left lobe reaches lx further left than the cushion's end (photo)
    seat = _pad(-lx, 0, length, depth, depth / 2, depth / 2, zs, zs + sh, er, 3 * s,
                plan=lambda i: _two_circle_plan((B['rl'] - lx, B['cyl']), B['rl'], (length - B['rr'], B['cyr']), B['rr'], 24 * s, i))
    cx = B["cush_x"] + B["cush_w"] / 2
    cush = _pad(cx - B["cush_w"] / 2, depth / 2 - B["cush_d"] / 2, cx + B["cush_w"] / 2, depth / 2 + B["cush_d"] / 2, B["cush_d"] / 2, B["cush_d"] / 2,
                zs + sh + 2, zs + sh + 2 + B["cush_t"], 30, 3 * s)
    bolster = _capsule(depth - 2 * er - B["bol_len_trim"], B["bol_r"], 4 * s, (length - B["bol_dx"], depth / 2, zs + sh + B["bol_z"]), "y")
    sphere_f = sphere(B["sph_r"], 12, (length - B["sph_dx"], depth / 2, B["sph_r"]))
    leg = g.box(B["leg_x0"], B["leg_y"], 0, B["leg_x1"], depth - B.get("leg_yb", B["leg_y"]), zs + 8)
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
    # owner: subtle wavy parallel embossed lines in the pile's own colour (never contrasting outline stripes): 44 fine low ridges across the rug
    n, x0, x1 = 104, 260.0, w - 260.0  # round 7: 104 rows at ~26 mm pitch (photo: fine parallel ribs of a loop pile)
    nx = max(20, int((x1 - x0) / 120.0))
    for i in range(n):
        yc = 300.0 + (d - 600.0) * i / (n - 1)
        m = g.Mesh()
        zt, zl, hw = 18.0, 13.0, 6.5
        xs_ = [x0 + (x1 - x0) * j / nx for j in range(nx + 1)]
        ys_ = [yc + 9 * math.sin(x / 520 + i * 0.5) + 3 * math.sin(x / 190 + i * 1.3) for x in xs_]
        for j in range(nx):
            a0, a1, b0, b1 = (xs_[j], ys_[j] - hw), (xs_[j + 1], ys_[j + 1] - hw), (xs_[j], ys_[j] + hw), (xs_[j + 1], ys_[j + 1] + hw)
            m.poly([(a0[0], a0[1], zt), (a1[0], a1[1], zt), (b1[0], b1[1], zt), (b0[0], b0[1], zt)])
            m.poly([(a0[0], a0[1], zl), (b0[0], b0[1], zl), (b1[0], b1[1], zl), (a1[0], a1[1], zl)])
            m.poly([(a0[0], a0[1], zl), (a1[0], a1[1], zl), (a1[0], a1[1], zt), (a0[0], a0[1], zt)])
            m.poly([(b0[0], b0[1], zt), (b1[0], b1[1], zt), (b1[0], b1[1], zl), (b0[0], b0[1], zl)])
        for j, sg in ((0, -1), (nx, 1)):  # end caps: every rib is a closed solid
            a_, b_ = (xs_[j], ys_[j] - hw), (xs_[j], ys_[j] + hw)
            q_ = [(a_[0], a_[1], zl), (b_[0], b_[1], zl), (b_[0], b_[1], zt), (a_[0], a_[1], zt)]
            m.poly(q_ if sg > 0 else q_[::-1])
        bands.append(_fix(m))
    kids = [_grp("Rug pile", [base], "rug_ribbed", role="rug", smooth=True), _grp("Rug wave lines", bands, "rug_ribbed", role="rug", smooth=True)]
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
    """Loop pendant of reference 39 (measured on the photo at its own level, shifted-lens camera): two deep narrow U loops of 13 mm black
    rod, four ceiling points, each loop ONE smooth curve (ceiling -> long descent -> rounded bottom -> back up; two cubic Beziers with a
    vertical start, never straight-then-flat). Two pure-white LED bars hang low in the loops and run between the arms of different
    loops: the short one nearly level, the long one diagonal, crossing near their left ends. Local frame: centre of the fixture at the
    origin, top at z = 0. `span` scales the plan (1000 = the fitted size); `drop` is not used."""
    s = SEG[lod]
    k = float(span) / 1000.0
    P = lambda x, y, z: (x * k, y * k, z)
    loops = [(P(-382, -358, 0), P(84, -194, -1175), P(560, -26, 0)), (P(-567, -16, 0), P(-14, 225, -1119), P(389, 400, 0))]  # ray-cast at the measured camera: ceiling points on the ceiling plane, the rest on each loop's own vertical plane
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
    bars = [_bar(snap(outer, (-279, -322, -922)), snap(inner, (317, 369, -891))),  # outer loop's left arm to the inner loop's right arm, nearly level
            _bar(snap(inner, (-465, 28, -785)), snap(outer, (482, -53, -822)))]  # inner loop's left arm to the outer loop's right arm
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
