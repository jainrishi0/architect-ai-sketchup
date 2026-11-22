"""W5: terrain from contours. A triangulated surface (TIN) with slopes, areas and cut / fill against a flat pad.

terrain(contours, boundary=None, max_spacing_mm=2000, pad=None, level=None) -> dict
    contours  [{"z": 1200, "points": [[x, y], ...]} | {"points": [[x, y, z], ...]}]  millimetres; a contour of one point is a spot
              height. A polyline with per-point z (a 3D curve) is followed in 3D.
    boundary  [[x, y], ...] the site outline: triangles outside it are dropped and its edge becomes a mesh edge.
    pad       [[x, y], ...] a flat building pad / platform; level: its finished level (mm). level None = the balanced level
              (the mean surface height under the pad, where cut equals fill).

Returns vertices [[x, y, z]] and triangles [[i, j, k]] (0-based, counter-clockwise from above so faces point up; Ruby adds 1
for Geom::PolygonMesh), per triangle slope_deg / slope_pct / plan and surface area, z range, totals, the count of triangles
that stayed flat, warnings, and cut_fill {cut_mm3, fill_mm3, net_mm3, level_mm, pad_area_mm2, uncovered_mm2}.

Method: every contour is densified to at most max_spacing_mm (z interpolated along it) and triangulated with a Delaunay
triangulation (scipy). A triangle whose three corners share one z lies between contours that are the same height; when the
surface rises on one side of it and falls on the other, a point at the triangle centre with the inverse-distance z of the
neighbouring contours is added and the mesh is rebuilt (two passes). Flat triangles at a hilltop or pit stay flat (nothing
says which way the ground goes) and are counted in flat_triangles.
"""

import math

import numpy as np
from scipy.spatial import Delaunay, cKDTree

MAX_POINTS = 60000


def _clean_contours(contours, warnings):
    lines = []
    for i, c in enumerate(contours or []):
        pts = c.get("points") or []
        z = c.get("z")
        rows = []
        for p in pts:
            if len(p) >= 3 and p[2] is not None:
                rows.append((float(p[0]), float(p[1]), float(p[2])))
            elif z is not None:
                rows.append((float(p[0]), float(p[1]), float(z)))
            else:
                raise ValueError(f"contour {i}: a point has no height (give the contour a z, or [x, y, z] points)")
        if rows:
            lines.append((rows, bool(c.get("closed"))))
    if sum(len(r) for r, _ in lines) < 3:
        raise ValueError("terrain needs at least 3 contour points")
    return lines


def _densify(rows, closed, step):
    out = [rows[0]]
    seq = rows[1:] + ([rows[0]] if closed and len(rows) > 2 else [])
    for p in seq:
        q = out[-1]
        d = math.hypot(p[0] - q[0], p[1] - q[1])
        n = int(math.ceil(d / step))
        for k in range(1, n):
            t = k / n
            out.append((q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t, q[2] + (p[2] - q[2]) * t))
        if p is not rows[0] or not closed:
            out.append(p)
    return out


def _in_poly(pts, poly):
    """Even-odd point-in-polygon for an (n, 2) array."""
    x, y = pts[:, 0], pts[:, 1]
    ins = np.zeros(len(pts), dtype=bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if y1 == y2:
            continue
        cond = (y1 > y) != (y2 > y)
        xin = (x2 - x1) * (y - y1) / (y2 - y1) + x1
        ins ^= cond & (x < xin)
    return ins


def _dedupe(xyz, warnings):
    key = np.round(xyz[:, :2], 0)
    _, idx = np.unique(key, axis=0, return_index=True)
    if len(idx) < len(xyz):
        warnings.append(f"{len(xyz) - len(idx)} contour points at the same place with other heights were merged (contours that cross?)")
    return xyz[np.sort(idx)]


def _flat_fix(xyz, spacing, passes=2):
    for _ in range(passes):
        if len(xyz) < 4:
            break
        tri = Delaunay(xyz[:, :2]).simplices
        z = xyz[:, 2][tri]
        flat = (z.max(1) - z.min(1)) < 1e-6
        if not flat.any():
            break
        a, b, c = (xyz[tri[flat], :2][:, k] for k in range(3))
        area = 0.5 * np.abs((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1]))
        keep = area > 0.05 * spacing * spacing
        if not keep.any():
            break
        cen = ((a + b + c) / 3.0)[keep]
        z0 = z[flat][keep][:, 0]
        k = min(16, len(xyz))
        d, idx = cKDTree(xyz[:, :2]).query(cen, k=k)
        add = []
        for row in range(len(cen)):
            zz = xyz[idx[row], 2]
            diff = np.abs(zz - z0[row]) > 1e-6
            if not diff.any():
                continue
            zn = zz[diff]
            if zn.min() > z0[row] or zn.max() < z0[row]:  # peak, pit or ridge: the ground goes one way only; leave it flat
                continue
            w = 1.0 / np.maximum(d[row][diff], 1e-6) ** 2
            add.append((cen[row][0], cen[row][1], float((w * zn).sum() / w.sum())))
        if not add:
            break
        xyz = np.vstack([xyz, np.array(add)])
    return xyz


def _tin(xyz, boundary=None):
    d = Delaunay(xyz[:, :2])
    tri = d.simplices.copy()
    p = xyz[tri][:, :, :2]
    cross = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 2, 0] - p[:, 0, 0]) * (p[:, 1, 1] - p[:, 0, 1])
    neg = cross < 0
    tri[neg] = tri[neg][:, [0, 2, 1]]  # counter-clockwise: normals point up
    keep = np.abs(cross) > 1e-6
    if boundary is not None:
        keep &= _in_poly(xyz[tri][:, :, :2].mean(axis=1), boundary)
    return tri[keep]


def _metrics(xyz, tri):
    a, b, c = xyz[tri[:, 0]], xyz[tri[:, 1]], xyz[tri[:, 2]]
    n = np.cross(b - a, c - a)
    nz = np.maximum(n[:, 2], 1e-12)
    grad = np.hypot(n[:, 0], n[:, 1]) / nz  # rise over run
    plan = 0.5 * n[:, 2]
    surf = 0.5 * np.linalg.norm(n, axis=1)
    return np.degrees(np.arctan(grad)), grad * 100.0, plan, surf


def _clip_half(poly, f):
    """Sutherland-Hodgman: keep the part of convex polygon `poly` where the linear function f(x, y) >= 0. f: (a, b, c) = a x + b y + c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = f[0] * p[0] + f[1] * p[1] + f[2], f[0] * q[0] + f[1] * q[1] + f[2]
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _clip_convex(subject, clip):
    """Convex `subject` clipped by convex counter-clockwise `clip`."""
    out = list(subject)
    n = len(clip)
    for i in range(n):
        if not out:
            break
        a, b = clip[i], clip[(i + 1) % n]
        out = _clip_half(out, (-(b[1] - a[1]), (b[0] - a[0]), -(-(b[1] - a[1]) * a[0] + (b[0] - a[0]) * a[1])))
    return out


def _area(poly):
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))


def _ear_clip(poly):
    """Triangles of a simple polygon (counter-clockwise), so a concave pad is handled as convex pieces."""
    pts = [tuple(p) for p in poly]
    if _area(pts) < 0:
        pts.reverse()
    idx = list(range(len(pts)))
    tris = []

    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cr(a, b, c) <= 1e-9:
                continue
            if any(cr(a, b, pts[j]) >= 0 and cr(b, c, pts[j]) >= 0 and cr(c, a, pts[j]) >= 0 for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append([a, b, c])
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append([pts[i] for i in idx])
    return tris


def cut_fill(xyz, tri, pad, level=None):
    """Volumes between the TIN and the flat plane z = level inside the pad. Exact for the triangulated surface."""
    pieces = _ear_clip(pad)
    pad_area = sum(abs(_area(t)) for t in pieces)
    bb = np.array([[min(p[0] for p in t), min(p[1] for p in t), max(p[0] for p in t), max(p[1] for p in t)] for t in pieces])
    covered = 0.0
    zint = 0.0  # integral of z over the covered pad
    parts = []  # (polygon, plane) with z = A x + B y + C
    for t in tri:
        a, b, c = xyz[t[0]], xyz[t[1]], xyz[t[2]]
        den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        A = ((b[2] - a[2]) * (c[1] - a[1]) - (c[2] - a[2]) * (b[1] - a[1])) / den
        B = ((c[2] - a[2]) * (b[0] - a[0]) - (b[2] - a[2]) * (c[0] - a[0])) / den
        C = a[2] - A * a[0] - B * a[1]
        tp = [(a[0], a[1]), (b[0], b[1]), (c[0], c[1])]
        lo_x, hi_x = min(a[0], b[0], c[0]), max(a[0], b[0], c[0])
        lo_y, hi_y = min(a[1], b[1], c[1]), max(a[1], b[1], c[1])
        near = np.nonzero((bb[:, 0] <= hi_x) & (bb[:, 2] >= lo_x) & (bb[:, 1] <= hi_y) & (bb[:, 3] >= lo_y))[0]  # bounding boxes first
        for pc in (pieces[i] for i in near):
            poly = _clip_convex(tp, pc)
            if len(poly) >= 3:
                # the integral of a linear function over the polygon: a triangle fan, each at its centroid
                zi = 0.0
                tot = 0.0
                for k in range(1, len(poly) - 1):
                    tri3 = (poly[0], poly[k], poly[k + 1])
                    ta = abs(_area(list(tri3)))
                    zc = A * sum(p[0] for p in tri3) / 3 + B * sum(p[1] for p in tri3) / 3 + C
                    zi += ta * zc
                    tot += ta
                covered += tot
                zint += zi
                parts.append((poly, A, B, C))
    balanced = zint / covered if covered else None
    lv = balanced if level is None else float(level)
    cut = fill = 0.0
    if lv is not None:
        for poly, A, B, C in parts:
            f = (A, B, C - lv)  # surface above the level: cut
            for sign, bucket in ((1.0, "cut"), (-1.0, "fill")):
                sub = _clip_half(poly, (sign * f[0], sign * f[1], sign * f[2]))
                if len(sub) < 3:
                    continue
                for k in range(1, len(sub) - 1):
                    tri3 = (sub[0], sub[k], sub[k + 1])
                    ta = abs(_area(list(tri3)))
                    zc = A * sum(p[0] for p in tri3) / 3 + B * sum(p[1] for p in tri3) / 3 + C
                    v = ta * abs(zc - lv)
                    if bucket == "cut":
                        cut += v
                    else:
                        fill += v
    return {"level_mm": None if lv is None else round(lv, 2), "balanced_level_mm": None if balanced is None else round(balanced, 2),
            "cut_mm3": cut, "fill_mm3": fill, "net_mm3": cut - fill, "cut_m3": round(cut / 1e9, 3), "fill_m3": round(fill / 1e9, 3),
            "pad_area_mm2": pad_area, "uncovered_mm2": max(pad_area - covered, 0.0)}


def terrain(contours, boundary=None, max_spacing_mm=2000.0, pad=None, level=None):
    warnings = []
    step = float(max_spacing_mm)
    if step < 50:
        raise ValueError("max_spacing_mm must be at least 50")
    lines = _clean_contours(contours, warnings)
    pts = [p for rows, closed in lines for p in _densify(rows, closed, step)]
    if len(pts) > MAX_POINTS:
        raise ValueError(f"{len(pts)} points after densifying: raise max_spacing_mm (limit {MAX_POINTS})")
    xyz = _dedupe(np.array(pts, dtype=float), warnings)
    if len(xyz) < 3:
        raise ValueError("terrain needs at least 3 distinct points")
    origin = xyz[:, :2].mean(axis=0)  # work near zero: Delaunay is better conditioned
    xyz[:, :2] -= origin
    bnd = None
    if boundary:
        bnd = np.array(boundary, dtype=float) - origin
    if np.ptp(xyz[:, 0]) < 1e-6 or np.ptp(xyz[:, 1]) < 1e-6:
        raise ValueError("the contour points are on one line: there is no surface")
    xyz = _flat_fix(xyz, step)
    if bnd is not None:  # boundary vertices with heights from the first surface, so the edge of the mesh is the boundary
        from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
        edge = np.array([p for p in _densify([(q[0], q[1], 0.0) for q in bnd], True, step)])[:, :2]
        lin = LinearNDInterpolator(xyz[:, :2], xyz[:, 2])(edge)
        near = NearestNDInterpolator(xyz[:, :2], xyz[:, 2])(edge)
        zb = np.where(np.isnan(lin), near, lin)
        if np.isnan(lin).any():
            warnings.append("part of the boundary lies outside the contours: its heights are the nearest contour height")
        xyz = xyz[_in_poly(xyz[:, :2], bnd)]  # contour points beyond the boundary are replaced by the boundary's own vertices
        xyz = np.vstack([xyz, np.column_stack([edge, zb])])
        xyz = _dedupe(xyz, [])
    tri = _tin(xyz, bnd)
    if len(tri) == 0:
        raise ValueError("no triangles inside the boundary")
    used = np.unique(tri)
    remap = -np.ones(len(xyz), dtype=int)
    remap[used] = np.arange(len(used))
    xyz, tri = xyz[used], remap[tri]
    slope_deg, slope_pct, plan, surf = _metrics(xyz, tri)
    zt = xyz[:, 2][tri]
    flat = int(((zt.max(1) - zt.min(1)) < 1e-6).sum())
    out_xyz = xyz.copy()
    out_xyz[:, :2] += origin
    res = {"vertices": [[round(float(v), 2) for v in p] for p in out_xyz], "triangles": tri.tolist(),
           "slope_deg": [round(float(s), 2) for s in slope_deg], "slope_pct": [round(float(s), 2) for s in slope_pct],
           "plan_area_mm2": float(plan.sum()), "surface_area_mm2": float(surf.sum()),
           "triangle_plan_areas_mm2": [round(float(a), 1) for a in plan],
           "z_min": float(xyz[:, 2].min()), "z_max": float(xyz[:, 2].max()),
           "slope_deg_mean": round(float((slope_deg * plan).sum() / plan.sum()), 2), "slope_deg_max": round(float(slope_deg.max()), 2),
           "flat_triangles": flat, "vertex_count": len(xyz), "triangle_count": len(tri), "warnings": warnings}
    if pad:
        res["cut_fill"] = cut_fill(xyz, tri, (np.array(pad, dtype=float) - origin).tolist(), level)
    return res
