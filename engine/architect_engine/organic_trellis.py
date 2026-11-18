"""TRELLIS.2 geometry as the body of the organic lattice pendant (geometry only: its mesh is never pasted as the result).
Pipeline: read the GLB, align it to the fitted camera by optimising rotation, scale and translation on silhouette IoU against
the SAM mask, voxelise it to a signed distance field (floaters removed, interior filled, tunnels kept), carve and add the 7
revolved bells, liners and the crown flat-rim from the measured rim ellipses, marching cubes + Taubin smoothing (<= 120k faces).
Needs numpy, scipy, scikit-image, opencv. Units metres, world z up, y away from the camera (organic_lattice.Cam)."""
from __future__ import annotations

import json
import os
import math
import struct

import numpy as np

from . import organic_lattice as OL

_CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load_glb(path):
    """Vertices (N,3) float64 and triangles (M,3) of every primitive of a binary glTF (no texture needed)."""
    raw = open(path, "rb").read()
    jl, _ = struct.unpack_from("<II", raw, 12)
    js = json.loads(raw[20:20 + jl])
    off = 20 + jl
    bl, _ = struct.unpack_from("<II", raw, off)
    blob = raw[off + 8:off + 8 + bl]

    def acc(i):
        a = js["accessors"][i]
        bv = js["bufferViews"][a["bufferView"]]
        dt = np.dtype(_CT[a["componentType"]])
        n = _NC[a["type"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = bv.get("byteStride", 0)
        if stride and stride != dt.itemsize * n:
            arr = np.frombuffer(blob, np.uint8, count=a["count"] * stride, offset=start).reshape(a["count"], stride)[:, :dt.itemsize * n]
            return np.ascontiguousarray(arr).view(dt).reshape(a["count"], n)
        return np.frombuffer(blob, dt, count=a["count"] * n, offset=start).reshape(a["count"], n)

    V, F, base = [], [], 0
    for m in js["meshes"]:
        for pr in m["primitives"]:
            v = acc(pr["attributes"]["POSITION"]).astype(np.float64)
            f = acc(pr["indices"]).reshape(-1, 3).astype(np.int64) if "indices" in pr else np.arange(len(v)).reshape(-1, 3)
            V.append(v)
            F.append(f + base)
            base += len(v)
    return np.vstack(V), np.vstack(F)


def rot(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Ry = np.array([[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]])
    return Rz @ Rx @ Ry


UP_FIXES = {"zup": np.eye(3), "yup": np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float),
            "yup_flip": np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)}


def place(P, par, fix):
    """par = (yaw, pitch, roll, sx, sy, sz, tx, ty, tz): the mesh points P (centred) into the world, scaled per axis of the
    generated mesh (TRELLIS proportions are its own; the photo decides them), then rotated and moved."""
    R = rot(*par[:3])
    return ((P @ fix.T) * np.array(par[3:6])) @ R.T + np.array(par[6:9])


def mask_small(mask, s=4):
    import cv2
    return (cv2.resize((mask > 0).astype(np.uint8), (mask.shape[1] // s, mask.shape[0] // s), interpolation=cv2.INTER_AREA) > 0)


def splat_sil(pts, cam, shape, s=4, dil=2):
    """Fast silhouette of a dense point cloud at 1/s resolution (points splatted, then closed)."""
    import cv2
    u, v, zc = cam.project(pts[:, 0], pts[:, 1], pts[:, 2])
    ok = (zc > 0.3)
    ui, vi = (u[ok] / s).astype(int), (v[ok] / s).astype(int)
    keep = (ui >= 0) & (ui < shape[1]) & (vi >= 0) & (vi < shape[0])
    img = np.zeros(shape, np.uint8)
    img[vi[keep], ui[keep]] = 255
    k = np.ones((2 * dil + 1,) * 2, np.uint8)
    return cv2.morphologyEx(img, cv2.MORPH_CLOSE, k) > 0


def align(P, cam, mask, size_m=1.72, log=print):
    """Search rotation / scale / translation of the (centred) mesh points that maximise silhouette IoU with the mask.
    Returns (params, fix_name, iou)."""
    ms = mask_small(mask)
    rng = np.random.default_rng(0)
    pts = P[rng.choice(len(P), min(len(P), 120000), replace=False)]
    ext = np.ptp(pts, axis=0)
    best = (-1, None, None)
    for fname, fix in UP_FIXES.items():
        for yaw0 in (0, 90, 180, 270):
            fp = pts @ fix.T
            width = np.ptp(fp @ rot(math.radians(yaw0), 0, 0).T, axis=0)[0]
            sc = size_m / max(width, 1e-6)
            par = [math.radians(yaw0), 0.0, 0.0, sc, sc, sc, 0.0, 0.0, 0.0]

            def J(p_):
                s = splat_sil(place(pts, p_, fix), cam, ms.shape)
                return (s & ms).sum() / max((s | ms).sum(), 1)

            cur = J(par)
            if cur > best[0]:
                best = (cur, list(par), fname)
    log("align start: %s IoU %.3f" % (best[2], best[0]))
    cur, par, fname = best
    fix = UP_FIXES[fname]

    def J(p_):
        s = splat_sil(place(pts, p_, fix), cam, ms.shape)
        return (s & ms).sum() / max((s | ms).sum(), 1)

    steps = [math.radians(10), math.radians(6), math.radians(6), 0.12, 0.12, 0.12, 0.1, 0.1, 0.1]
    for rnd in range(8):
        for i in range(9):
            for sgn in (1, -1):
                for _ in range(6):
                    t = list(par)
                    if 3 <= i <= 5:
                        t[i] = par[i] * (1 + sgn * steps[i])
                    else:
                        t[i] = par[i] + sgn * steps[i]
                    j = J(t)
                    if j > cur + 1e-5:
                        cur, par = j, t
                    else:
                        break
        steps = [x * 0.65 for x in steps]
        log("align round %d IoU %.3f" % (rnd, cur))
    return par, fname, float(cur)


def surface_points(V, F, n_per_m2=2.2e6, rng=None):
    rng = rng or np.random.default_rng(1)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    n = np.maximum((area * n_per_m2).astype(int), 1)
    idx = np.repeat(np.arange(len(F)), n)
    r1, r2 = rng.random(len(idx)), rng.random(len(idx))
    f = r1 + r2 > 1
    r1[f], r2[f] = 1 - r1[f], 1 - r2[f]
    return a[idx] + (b[idx] - a[idx]) * r1[:, None] + (c[idx] - a[idx]) * r2[:, None]


def voxel_sdf(V, F, bounds, voxel, close=1):
    """Signed distance field (m, negative inside) of a closed-ish mesh on the grid: surface voxels, interior fill, the
    largest piece only (floaters dropped). Tunnels stay open; enclosed pockets are filled."""
    from scipy import ndimage as ndi
    xs = np.arange(bounds[0][0], bounds[0][1], voxel, dtype=np.float32)
    ys = np.arange(bounds[1][0], bounds[1][1], voxel, dtype=np.float32)
    zs = np.arange(bounds[2][0], bounds[2][1], voxel, dtype=np.float32)
    shell = np.zeros((len(xs), len(ys), len(zs)), bool)
    pts = surface_points(V, F, n_per_m2=16.0 / (voxel * voxel))  # dense enough that the shell leaves no leak for the fill
    ix = ((pts[:, 0] - xs[0]) / voxel).astype(int)
    iy = ((pts[:, 1] - ys[0]) / voxel).astype(int)
    iz = ((pts[:, 2] - zs[0]) / voxel).astype(int)
    ok = (ix >= 0) & (ix < len(xs)) & (iy >= 0) & (iy < len(ys)) & (iz >= 0) & (iz < len(zs))
    shell[ix[ok], iy[ok], iz[ok]] = True
    if close:
        shell = ndi.binary_closing(shell, iterations=close)
    solid = ndi.binary_fill_holes(shell)
    lab, n = ndi.label(solid)
    if n > 1:
        solid = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    d_out = ndi.distance_transform_edt(~solid) * voxel
    d_in = ndi.distance_transform_edt(solid) * voxel
    sdf = (d_out - d_in).astype(np.float32)
    return (xs, ys, zs), ndi.gaussian_filter(sdf, 0.7)


def carve_outlets(axes, sdf, cam, outlets, p, depth):
    """Union the 7 revolved bells (narrow neck, torus lip) into the body SDF, carve their hollows, remove what hangs below the
    rim, flat rim on the crown. Same revolved parts as the other lattice builders."""
    xs, ys, zs = axes
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    h = p.voxel
    bell = np.full_like(sdf, 1e3)
    cav = np.full_like(sdf, 1e3)
    cut = np.full_like(sdf, 1e3)
    info = []
    for o in outlets:
        ry = 0.17 * o.a
        fwd = float(depth[int(max(o.v - ry - 9, 0)), int(o.u)])
        zc_o = fwd + o.a * fwd / cam.f * p.ends_scale + o.depth
        P = cam.ray_point(o.u, o.v, zc_o)
        ro = o.a * zc_o / cam.f * p.ends_scale
        info.append({"centre": P.tolist(), "r_outer": ro, "z_rim": float(P[2])})
        dx, dy, zr = X - P[0], Y - P[1], Z - P[2]
        rho = np.hypot(dx, dy)
        bh = p.bell_h
        t = np.clip(zr / bh, 0, 1)
        rad_z = ro * (0.80 + 0.20 * (1 - t) ** 2.0)
        rt = 0.6 * rad_z
        cap = np.sqrt((rho / rad_z) ** 2 + (np.maximum(zr - (bh - rt), 0) / rt) ** 2) - 1
        shell = np.maximum(cap * rad_z * 0.9, -zr)
        lipr = 0.5 * p.rim_wall * ro + 0.004
        torus = np.sqrt((rho - (ro - lipr * 0.9)) ** 2 + (zr - lipr * 0.1) ** 2) - lipr
        bell = np.minimum(bell, OL._smin(shell, torus, 0.012))
        rin = ro * (1 - p.rim_wall)
        ix, iy = int(round((P[0] - xs[0]) / h)), int(round((P[1] - ys[0]) / h))
        k0 = int(round((P[2] - zs[0]) / h))
        colphi = np.minimum(sdf[ix, iy, :], shell[ix, iy, :])
        kk, gap = k0, 0
        while kk + 1 < len(zs) and gap <= 2:
            kk += 1
            gap = gap + 1 if colphi[kk] > 0.002 else 0
        ch = float(np.clip((kk - gap - k0) * h - 0.02, 0.07, p.cavity_h))
        info[-1]["cav_h"] = ch
        base = 0.6 * ch
        e = np.sqrt((rho / rin) ** 2 + (np.maximum(zr - base, 0) / (ch - base)) ** 2) - 1
        cav = np.minimum(cav, np.maximum(e * rin * 0.9, -zr - 0.02))
        cut = np.minimum(cut, np.maximum(np.maximum(rho - 1.35 * ro, zr), -zr - 0.6))
    body = np.maximum(sdf, -cut)
    body = OL._smin(body, bell, p.blend)
    full = OL._smax(body, -cav, p.lip)
    from scipy.ndimage import gaussian_filter
    if p.blur:
        full = gaussian_filter(full, p.blur)
    return full, cav, info


def render_depth(V, F, cam):
    """Painter's z-buffer: depth along the optical axis per pixel (0 = background)."""
    import cv2
    u, v, zc = cam.project(V[:, 0], V[:, 1], V[:, 2])
    tri = np.round(np.stack([u, v], 1)[F]).astype(np.int32)
    zf = zc[F].mean(1)
    img = np.zeros((cam.h, cam.w), np.float32)
    for i in np.argsort(-zf):
        cv2.fillConvexPoly(img, tri[i], float(zf[i]))
    return img


def _sdf_f(sil, clip=60.0):
    import cv2
    m = (sil > 0).astype(np.uint8)
    d = cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
    return np.clip(d, -clip, clip).astype(np.float32)


def demons(A, B, iters=300, sigma=4.0):
    """Thirion demons registration of two signed-distance images: u with A(x + u(x)) ~ B(x) (smooth, so no folding)."""
    import cv2
    h, w = A.shape
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    ux, uy = np.zeros_like(A), np.zeros_like(A)
    for _ in range(iters):
        Aw = cv2.remap(A, gx + ux, gy + uy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        gxa, gya = cv2.Sobel(Aw, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(Aw, cv2.CV_32F, 0, 1, ksize=3) / 8
        diff = B - Aw
        den = gxa ** 2 + gya ** 2 + diff ** 2 + 1e-3
        ux = cv2.GaussianBlur(ux + diff * gxa / den, (0, 0), sigma)
        uy = cv2.GaussianBlur(uy + diff * gya / den, (0, 0), sigma)
    return ux, uy


def flow_deform(V, F, cam, mask, moge, iters=4, depth_pull=0.6, log=print):
    """Small per-vertex deformation toward the photo: the model's silhouette distance image is registered to the mask's
    (Farneback flow), vertices move in the image plane by that flow at constant depth (holes and outline snap to the mask);
    then the front surface is pulled toward the MoGe depth along the viewing rays (smoothed, factor depth_pull)."""
    import cv2
    from scipy.ndimage import gaussian_filter, map_coordinates
    V = V.copy()
    import cv2
    half = lambda im: cv2.resize(im, (im.shape[1] // 2, im.shape[0] // 2), interpolation=cv2.INTER_AREA)
    B = half(_sdf_f(mask, 120.0))
    for it in range(iters):
        depth = render_depth(V, F, cam)
        sil = depth > 0
        i0 = OL.iou(sil, mask)
        A = half(_sdf_f(sil, 120.0))
        ux, uy = demons(A, B, 250, float(os.environ.get("OL_FLOW_SIGMA", "3.0")))
        ux = cv2.resize(ux, (cam.w, cam.h)) * 2
        uy = cv2.resize(uy, (cam.w, cam.h)) * 2
        u, v, zc = cam.project(V[:, 0], V[:, 1], V[:, 2])
        ci, cj = np.clip(v, 0, cam.h - 1), np.clip(u, 0, cam.w - 1)
        fu = -map_coordinates(ux, [ci, cj], order=1)
        fv = -map_coordinates(uy, [ci, cj], order=1)
        V = np.array([cam.ray_point(a, b, c) for a, b, c in zip(u + fu, v + fv, zc)])
        log("demons %d: silhouette IoU before %.3f" % (it, i0))
    depth = render_depth(V, F, cam)
    both = (depth > 0) & (mask > 0)
    dz = np.where(both, moge - depth, 0).astype(np.float32)
    w = gaussian_filter(both.astype(np.float32), 12)
    dzs = gaussian_filter(dz, 12) / np.maximum(w, 1e-3)
    u, v, zc = cam.project(V[:, 0], V[:, 1], V[:, 2])
    ok = (u >= 0) & (u < cam.w - 1) & (v >= 0) & (v < cam.h - 1)
    add = np.zeros(len(V))
    add[ok] = map_coordinates(dzs, [v[ok], u[ok]], order=1) * depth_pull
    V = np.array([cam.ray_point(a, b, c + d) for a, b, c, d in zip(u, v, zc, add)])
    return V
