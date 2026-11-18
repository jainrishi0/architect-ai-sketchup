"""Organic lattice pendant: a porous, rounded clay body with bell outlets, built as a real 3D surface.

Recipe ("organic lattice" in docs/FURNIMAKER.md). Read the photo first (SAM mask of the fitting, rim ellipses of the
outlets, rod positions), then ONE command builds the mesh: the body is a signed-distance field whose silhouette at
the fitted pinhole camera is the mask (each branch is inflated round from the distance to the mask edge, so the holes
of the mask are through-holes), the outlets are flared bells with a flat rim and a hollow for the light, and
marching cubes turns it into a clean smooth mesh. The photo itself is only read and measured, never projected onto
the model. Needs numpy, scipy, scikit-image (lazy). Units: metres, world z up, y away from the camera.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Cam:
    """Pinhole camera that looks at the model origin from below (elevation = angle of the sight line above horizontal)."""
    w: int = 1536
    h: int = 1024
    f: float = 2133.0          # pixels (50 mm lens on a 36 mm wide sensor at 1536 px); MoGe-2 measured 1529 px for the chandelier photo
    pitch: float = 6.5         # degrees the optical axis is tilted up
    z0: float = 4.15           # depth of the model origin along the optical axis (m)
    origin_px: tuple = (762.0, 383.0)

    def basis(self):
        p = math.radians(self.pitch)
        right = np.array([1.0, 0, 0])
        fwd = np.array([0, math.cos(p), math.sin(p)])
        up = np.array([0, -math.sin(p), math.cos(p)])
        return right, up, fwd

    def eye(self):
        right, up, fwd = self.basis()
        u0, v0 = self.origin_px
        xc = (u0 - self.w / 2) / self.f * self.z0
        yc = (self.h / 2 - v0) / self.f * self.z0
        return -(xc * right + yc * up + self.z0 * fwd)

    def project(self, x, y, z):
        """world arrays -> (u, v, depth along the axis)."""
        right, up, fwd = self.basis()
        e = self.eye()
        dx, dy, dz = x - e[0], y - e[1], z - e[2]
        zc = dx * fwd[0] + dy * fwd[1] + dz * fwd[2]
        xc = dx * right[0] + dy * right[1] + dz * right[2]
        yc = dx * up[0] + dy * up[1] + dz * up[2]
        return self.w / 2 + self.f * xc / zc, self.h / 2 - self.f * yc / zc, zc

    def ray_point(self, u, v, zc):
        """pixel + depth along the axis -> world point."""
        right, up, fwd = self.basis()
        xc, yc = (u - self.w / 2) / self.f * zc, (self.h / 2 - v) / self.f * zc
        return self.eye() + xc * right + yc * up + zc * fwd


@dataclass
class Outlet:
    u: float      # rim ellipse centre, pixels
    v: float
    a: float      # horizontal semi-axis, pixels
    depth: float = 0.0   # offset of the rim centre from the centre surface, metres


@dataclass
class Params:
    rmax: float = 0.085          # half thickness of a branch (m)
    wave_amp: float = 0.30       # how far the centre surface bows in depth (m)
    bell_h: float = 0.19         # bell height above the rim (rounded cap)
    edge_pad: float = 0.014      # extra half thickness so the body reaches the mask edge (the hull trims it back)
    blur: float = 0.8            # voxels of Gaussian blur on the field: no slivers, softer rims
    depth_sigma: float = 7.0
    cap: float = 0.11            # largest branch radius (m)
    stride: int = 6              # pixel step of the medial balls
    slab: float = 0.04           # half thickness of the thin web that closes gaps between the balls
    lip: float = 0.012           # rounding radius of the rim lip
    hole_tol_px: float = 1000.0  # >= 100 switches the tunnel clip off (it cut beaks into the side views)
    recess: float = 0.05         # diffuser height above the rim
    flare: float = 0.30
    rim_wall: float = 0.30       # rim ring width as a fraction of the rim radius
    cavity_h: float = 0.21
    blend: float = 0.05          # smooth union radius
    voxel: float = 0.011
    hull_tol_px: float = 1.0
    ends_scale: float = 1.0
    seed: int = 7
    scale: float = 1.0           # uniform scale of the finished mesh about its centre (owner length 2.4 m: 1.44 on the MoGe scale)
    extra: dict = field(default_factory=dict)


def mask_sdf(mask: np.ndarray, sigma: float = 1.5) -> np.ndarray:
    """Signed distance in pixels, positive inside the mask."""
    import cv2
    from scipy.ndimage import gaussian_filter
    m = (mask > 0).astype(np.uint8)
    din = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    dout = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
    return gaussian_filter((din - dout).astype(np.float32), sigma)


def centre_depth(cam: Cam, p: Params, u, v):
    """Depth of the branch centre surface at a pixel: a smooth bowing of +-wave_amp around the model origin."""
    xn = (np.asarray(u) - cam.origin_px[0]) / 620.0
    yn = (np.asarray(v) - cam.origin_px[1]) / 240.0
    wave = p.wave_amp * (0.55 * np.cos(2.6 * xn + 0.4) + 0.45 * np.sin(1.7 * yn + 1.1 * xn) + 0.35 * xn - 0.25)
    return cam.z0 + wave


def _smin(a, b, k):
    hh = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - hh * hh * k * 0.25


def fill_depth(depth, mask, sigma=7.0):
    """Measured depth of the visible surface (m), smoothed inside the mask and extended outside it (normalised convolution)."""
    import cv2
    from scipy.ndimage import gaussian_filter
    m = (mask > 0).astype(np.float32)
    d = np.where(mask > 0, depth, 0).astype(np.float32)
    num, den = gaussian_filter(d * m, sigma), gaussian_filter(m, sigma)
    inner = num / np.maximum(den, 1e-4)
    far = gaussian_filter(d * m, 25) / np.maximum(gaussian_filter(m, 25), 1e-4)
    return np.where(den > 0.02, inner, far).astype(np.float32)


def build_field(mask, cam: Cam, outlets, p: Params, bounds=((-1.45, 1.45), (-0.75, 0.75), (-0.62, 0.62)), depth=None):
    """Return (grid axes, phi, cavity phi, info, (u, v)). phi < 0 is solid. depth: measured front-surface depth map
    (MoGe) - the front of every branch then sits on it; without it a smooth invented bowing is used."""
    sdf = mask_sdf(mask)
    xs = np.arange(bounds[0][0], bounds[0][1], p.voxel, dtype=np.float32)
    ys = np.arange(bounds[1][0], bounds[1][1], p.voxel, dtype=np.float32)
    zs = np.arange(bounds[2][0], bounds[2][1], p.voxel, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    u, v, zc = cam.project(X, Y, Z)
    from scipy.ndimage import map_coordinates
    sd_px = map_coordinates(sdf, [v, u], order=1, mode="nearest").astype(np.float32)
    inside_img = (u >= 0) & (u <= cam.w - 1) & (v >= 0) & (v <= cam.h - 1)
    sd_px = np.where(inside_img, sd_px, -50.0)
    sd_m = sd_px * zc / cam.f
    d = np.clip(sd_m, 0, None)
    R = p.rmax
    dd = np.minimum(d, R)
    hgt = np.sqrt(np.maximum(R * R - (R - dd) ** 2, 0)) + p.edge_pad
    if depth is not None:
        s = zc - (map_coordinates(depth, [v, u], order=1, mode="nearest") + hgt)  # centre = measured front + half thickness
    else:
        s = zc - centre_depth(cam, p, u, v)
    phi = np.maximum(np.abs(s) - hgt, -sd_m)
    bell = np.full_like(phi, 1e3)
    cav = np.full_like(phi, 1e3)
    cut = np.full_like(phi, 1e3)
    info = []
    for o in outlets:
        if depth is not None:  # the bell front wall just above the rim is what the photo measured; its axis lies one radius behind
            ry = 0.17 * o.a
            fw = float(depth[int(max(o.v - ry - 9, 0)), int(o.u)])
            zc_o = fw + o.a * fw / cam.f * p.ends_scale + o.depth
        else:
            zc_o = float(centre_depth(cam, p, o.u, o.v)) + o.depth
        P = cam.ray_point(o.u, o.v, zc_o)
        ro = o.a * zc_o / cam.f * p.ends_scale
        info.append({"centre": P.tolist(), "r_outer": ro, "z_rim": float(P[2])})
        dx, dy, zr = X - P[0], Y - P[1], Z - P[2]
        rho = np.hypot(dx, dy)
        t = np.clip(zr / p.bell_h, 0, 1)
        rad = ro * (1 + p.flare * t ** 1.5)
        rt = 0.6 * rad  # rounded cap, so the bell melts into the branch instead of ending in a flat drum
        cap = np.sqrt((rho / rad) ** 2 + (np.maximum(zr - (p.bell_h - rt), 0) / rt) ** 2) - 1
        b = np.maximum(cap * rad * 0.9, -zr)
        bell = np.minimum(bell, b)
        rin = ro * (1 - p.rim_wall)
        e = np.sqrt((rho / rin) ** 2 + (np.maximum(zr - 0.07, 0) / (p.cavity_h - 0.07)) ** 2) - 1
        c = np.maximum(e * rin * 0.9, -zr - 0.02)
        cav = np.minimum(cav, c)
        cutter = np.maximum(np.maximum(rho - 1.35 * ro, zr), -zr - 0.6)
        cut = np.minimum(cut, cutter)
    phi = np.maximum(phi, -cut)
    # bells join the body, trimmed so the silhouette stays inside the mask (visual hull)
    body = _smin(phi, bell, p.blend)
    hull = -(sd_px - p.hull_tol_px) * zc / cam.f
    body = np.maximum(body, hull)
    full = np.maximum(body, -cav)
    if p.blur:
        from scipy.ndimage import gaussian_filter
        full = gaussian_filter(full, p.blur)
    return (xs, ys, zs), full, cav, info, (u, v)


def decimate_mesh(verts, faces, n_faces, smooth=3):
    """Open3D quadric decimation to n_faces (+ a few Taubin passes, which round the marching-cubes stair-steps on rims), through
    tools/ai_models/mesh_tools.py. Returns the mesh unchanged when Open3D or the tool is not there (or it is already smaller)."""
    import importlib.util, os
    if not n_faces or len(faces) <= n_faces:
        return verts, faces
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "ai_models", "mesh_tools.py")
    try:
        spec = importlib.util.spec_from_file_location("mesh_tools", path)
        mt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mt)
        run = mt.process if mt.available() else mt.process_in_venv
        v, f = run(verts, faces, faces=int(n_faces), floaters=0, smooth=smooth)
        return v.astype(np.float32), f.astype(np.int32)
    except Exception as e:   # (never silent: the first OL_DECIMATE run did nothing and said nothing)
        import sys
        print(f"decimate_mesh: Open3D step skipped ({type(e).__name__}: {e}); mesh unchanged", file=sys.stderr)
        return verts, faces


def mesh_from_field(axes, phi, voxel, smooth_iters=6, decimate_faces=None):
    from skimage.measure import marching_cubes
    verts, faces, _, _ = marching_cubes(phi, 0.0, spacing=(voxel,) * 3)
    verts = verts + np.array([axes[0][0], axes[1][0], axes[2][0]])
    # keep the one big piece
    faces = _largest_component(faces)
    verts, faces = _compact(verts, faces)
    verts = taubin(verts, faces, smooth_iters)
    if decimate_faces:
        return decimate_mesh(verts.astype(np.float32), faces.astype(np.int32), decimate_faces)
    return verts.astype(np.float32), faces.astype(np.int32)


def _largest_component(faces):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = faces.max() + 1
    a = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    b = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n))
    _, lab = connected_components(g, directed=False)
    keep = np.bincount(lab[faces[:, 0]]).argmax()
    return faces[lab[faces[:, 0]] == keep]


def _compact(verts, faces):
    used = np.unique(faces)
    remap = -np.ones(len(verts), dtype=np.int64)
    remap[used] = np.arange(len(used))
    return verts[used], remap[faces]


def taubin(verts, faces, iters, lam=0.5, mu=-0.53):
    from scipy.sparse import coo_matrix
    n = len(verts)
    a = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2], faces[:, 1], faces[:, 2], faces[:, 0]])
    b = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0], faces[:, 0], faces[:, 1], faces[:, 2]])
    A = coo_matrix((np.ones(len(a)), (a, b)), shape=(n, n)).tocsr()
    A.data[:] = 1
    deg = np.asarray(A.sum(1)).ravel()[:, None]
    v = verts.astype(np.float64).copy()
    for _ in range(iters):
        for k in (lam, mu):
            v = v + k * ((A @ v) / np.maximum(deg, 1) - v)
    return v


def silhouette(verts, faces, cam: Cam):
    import cv2
    u, v, _ = cam.project(verts[:, 0], verts[:, 1], verts[:, 2])
    pts = np.stack([u, v], 1)
    img = np.zeros((cam.h, cam.w), np.uint8)
    tri = np.round(pts[faces]).astype(np.int32)
    for t in tri:  # one by one: a single fillPoly call would fill overlapping triangles even-odd
        cv2.fillConvexPoly(img, t, 255)
    return img


def iou(a, b):
    a, b = a > 0, b > 0
    return float((a & b).sum() / max((a | b).sum(), 1))


def holes(mask, min_area=250):
    """Through-holes of a silhouette: enclosed background components (label image, list of (area, centroid))."""
    import cv2
    inv = (mask == 0).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(inv, 4)
    out = []
    for i in range(1, n):
        x, y, w, h, area = st[i]
        if x > 0 and y > 0 and x + w < mask.shape[1] and y + h < mask.shape[0] and area >= min_area:
            out.append({"id": i, "area": int(area), "centroid": [float(cen[i][0]), float(cen[i][1])]})
    return lab, out


def hole_match(mask_ref, mask_model, min_area=250):
    """Each reference hole -> best model hole by overlap. Returns list of per-hole dicts and a summary."""
    lr, hr = holes(mask_ref, min_area)
    lm, hm = holes(mask_model, 60)
    res = []
    for h in hr:
        reg = lr == h["id"]
        best, bi = 0.0, None
        for g in hm:
            r2 = lm == g["id"]
            j = (reg & r2).sum() / max((reg | r2).sum(), 1)
            if j > best:
                best, bi = j, g
        res.append({"ref_centroid": h["centroid"], "ref_area": h["area"], "iou": round(float(best), 3),
                    "model_centroid": bi["centroid"] if bi else None,
                    "centroid_err_px": round(float(np.hypot(*(np.array(bi["centroid"]) - np.array(h["centroid"])))), 1) if bi else None})
    found = sum(1 for r in res if r["iou"] >= 0.5)
    return res, {"ref_holes": len(hr), "model_holes": len(hm), "matched_iou>=0.5": found}


def clay_texture(size=1024, seed=3):
    """Tileable rough sandy clay (RGB uint8): multi-octave periodic noise plus a pitted grain, no photo."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed)
    img = np.zeros((size, size), np.float32)
    for cells, amp in [(4, 0.05), (8, 0.06), (16, 0.08), (32, 0.12), (64, 0.18), (128, 0.22), (256, 0.2)]:
        small = rng.random((cells, cells)).astype(np.float32)
        up = np.kron(small, np.ones((size // cells, size // cells), np.float32))
        img += amp * gaussian_filter(up, size / cells * 0.4, mode="wrap")
    img = (img - img.min()) / (img.max() - img.min())
    pits = (rng.random((size, size)) > 0.975).astype(np.float32)
    pits = gaussian_filter(pits, 1.6, mode="wrap")
    img = np.clip(img - 2.2 * pits / max(pits.max(), 1e-6) * 0.35, 0, 1)
    img = (img - img.min()) / (img.max() - img.min())
    base = np.array([190, 108, 74], np.float32)
    rgb = np.clip(base * (0.62 + 0.62 * img[..., None]), 0, 255).astype(np.uint8)
    return rgb


def classify(verts, faces, axes, cav, mask, cam: Cam):
    """Per-face class from geometry only: 0 clay, 1 the hollow of an outlet (faces whose three corners lie inside the
    cavity solid, so the edge of the glow is the rim crease itself). Nothing on the outer surface glows."""
    from scipy.ndimage import map_coordinates
    gi = [(verts[:, k] - axes[k][0]) / (axes[k][1] - axes[k][0]) for k in range(3)]
    cv = map_coordinates(cav, gi, order=1, mode="nearest")
    return np.where((cv[faces] < 0.008).all(1), 1, 0).astype(np.uint8)


def triplanar_uv(verts, faces, tile=0.5):
    """UV per face corner (F,3,2) in texture fractions: each face is mapped along its dominant normal axis."""
    p = verts[faces]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    ax = np.abs(n).argmax(1)
    pairs = np.array([[1, 2], [0, 2], [0, 1]])
    idx = pairs[ax]
    uv = np.take_along_axis(p, idx[:, None, :].repeat(3, 1), 2) / tile
    return uv.astype(np.float32)


def rods(verts, anchors_px, cam: Cam, p: Params, rod_up=0.9):
    """Vertical rods, one fixing cap each on the surface, all ending at ONE ceiling height (top of the model + rod_up)."""
    u, v, zc = cam.project(verts[:, 0], verts[:, 1], verts[:, 2])
    ceiling = verts[:, 2].max() + rod_up
    out = []
    for au, av in anchors_px:
        d = np.hypot(u - au, v - av)
        near = d < 9
        for rad in (20, 40, 80):  # widen until a surface is found
            if near.any():
                break
            near = d < rad
        if not near.any():
            continue
        cand = verts[near]
        top = cand[cand[:, 2].argmax()]
        x, y = float(top[0]), float(top[1])
        col = verts[np.hypot(verts[:, 0] - x, verts[:, 1] - y) < 0.012]
        out.append({"x": x, "y": y, "z0": float(col[:, 2].max()), "z1": float(ceiling)})
    return out


def _smax(a, b, k):
    """Smooth max: a with b carved out of it, the edge rounded by k (the lip of a rim)."""
    hh = np.maximum(k - np.abs(a - b), 0) / k
    return np.maximum(a, b) + hh * hh * k * 0.25


def medial_balls(mask, cam: Cam, depth, p: Params):
    """A branch graph as balls: every interior pixel on a coarse grid becomes a ball of the radius the mask allows there
    (half the local width, capped), its centre one radius behind the MoGe front surface. Dense balls make tubes: each
    branch is round in section, the holes between them are tunnels, branches seen at another depth stay at that depth.
    A finer grid of small balls runs along the mask edge so the body reaches it without any thin web.
    Returns (centres (N,3) world, radii (N,))."""
    import cv2
    m = (mask > 0).astype(np.uint8)
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    out_p, out_r = [], []
    for stride, lo, hi in ((p.stride, 2.5, 1e9), (3, 2.0, 2.2 * p.stride + 6)):
        ys, xs = np.mgrid[0:cam.h:stride, 0:cam.w:stride]
        d = dt[ys, xs]
        sel = (d > lo) & (d < hi)
        u, v = xs[sel].astype(np.float64), ys[sel].astype(np.float64)
        z = depth[ys[sel], xs[sel]].astype(np.float64)
        r = np.minimum(d[sel] * z / cam.f, p.cap) * 0.94
        out_p.append(np.array([cam.ray_point(a, b, c + rr) for a, b, c, rr in zip(u, v, z, r)]))
        out_r.append(r)
    return np.concatenate(out_p), np.concatenate(out_r)


def build_lattice(mask, cam: Cam, outlets, p: Params, depth, bounds=((-1.05, 1.05), (-0.7, 0.7), (-0.5, 0.5))):
    """The 3D branch lattice: medial balls (tubes) + flared bells with thick rounded lips and deep hollows, one smooth
    field. Returns (axes, phi, cav, info)."""
    from scipy.ndimage import gaussian_filter, map_coordinates
    sdf = mask_sdf(mask)
    xs = np.arange(bounds[0][0], bounds[0][1], p.voxel, dtype=np.float32)
    ys = np.arange(bounds[1][0], bounds[1][1], p.voxel, dtype=np.float32)
    zs = np.arange(bounds[2][0], bounds[2][1], p.voxel, dtype=np.float32)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    u, v, zc = cam.project(X, Y, Z)
    sd_px = map_coordinates(sdf, [v, u], order=1, mode="nearest").astype(np.float32)
    sd_px = np.where((u >= 0) & (u <= cam.w - 1) & (v >= 0) & (v <= cam.h - 1), sd_px, -50.0)
    pts, rad = medial_balls(mask, cam, depth, p)
    balls = np.full(X.shape, 1e3, np.float32)
    h = p.voxel
    for c, r in zip(pts, rad):
        i0 = [max(int((c[k] - r - 2 * h - ax[0]) / h), 0) for k, ax in enumerate((xs, ys, zs))]
        i1 = [min(int((c[k] + r + 2 * h - ax[0]) / h) + 1, len(ax)) for k, ax in enumerate((xs, ys, zs))]
        if any(a >= b for a, b in zip(i0, i1)):
            continue
        sl = tuple(slice(a, b) for a, b in zip(i0, i1))
        d = np.sqrt((X[sl] - c[0]) ** 2 + (Y[sl] - c[1]) ** 2 + (Z[sl] - c[2]) ** 2) - r
        balls[sl] = np.minimum(balls[sl], d)
    # opening: no sliver or tendril thinner than ~4 voxels survives (a finished sculpture, no torn bits)
    from scipy.ndimage import binary_opening, generate_binary_structure, iterate_structure
    solid = balls < 0
    ball3 = iterate_structure(generate_binary_structure(3, 1), 1)
    kept = binary_opening(solid, structure=ball3)
    body = np.where(solid & ~kept, np.float32(0.02), balls)
    # the holes of the photo are tunnels: nothing may stand in the see-through pixels (every depth along those rays)
    import cv2
    lab, hl = holes(mask, 60)
    H = np.isin(lab, [q["id"] for q in hl]).astype(np.uint8)
    sdh = (cv2.distanceTransform(H, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - H, cv2.DIST_L2, 5)).astype(np.float32)
    sdh_s = map_coordinates(gaussian_filter(sdh, 1.0), [v, u], order=1, mode="nearest")
    if p.hole_tol_px < 100:
        body = np.maximum(body, (sdh_s - p.hole_tol_px) * zc / cam.f)
    bell = np.full_like(body, 1e3)
    cav = np.full_like(body, 1e3)
    cut = np.full_like(body, 1e3)
    info = []
    for o in outlets:
        ry = 0.17 * o.a
        fw = float(depth[int(max(o.v - ry - 9, 0)), int(o.u)])
        zc_o = fw + o.a * fw / cam.f * p.ends_scale + o.depth
        P = cam.ray_point(o.u, o.v, zc_o)
        ro = o.a * zc_o / cam.f * p.ends_scale
        info.append({"centre": P.tolist(), "r_outer": ro, "z_rim": float(P[2])})
        dx, dy, zr = X - P[0], Y - P[1], Z - P[2]
        rho = np.hypot(dx, dy)
        t = np.clip(zr / p.bell_h, 0, 1)
        rad_z = ro * (0.80 + 0.20 * (1 - t) ** 2.0)  # a bell: narrow neck, flaring out to the rim
        rt = 0.6 * rad_z
        cap = np.sqrt((rho / rad_z) ** 2 + (np.maximum(zr - (p.bell_h - rt), 0) / rt) ** 2) - 1
        shell = np.maximum(cap * rad_z * 0.9, -zr)
        lipr = 0.5 * p.rim_wall * ro + 0.004  # the thick rounded lip: a torus on the rim
        torus = np.sqrt((rho - (ro - lipr * 0.9)) ** 2 + (zr - lipr * 0.1) ** 2) - lipr
        bell = np.minimum(bell, _smin(shell, torus, 0.012))
        rin = ro * (1 - p.rim_wall)
        # the hollow never rises above the solid over the axis: find the top of the body above the rim (gaps up to 2 voxels)
        ix, iy = int(round((P[0] - xs[0]) / h)), int(round((P[1] - ys[0]) / h))
        k0 = int(round((P[2] - zs[0]) / h))
        colphi = np.minimum(body[ix, iy, :], shell[ix, iy, :])
        k, gap = k0, 0
        while k + 1 < len(zs) and gap <= 2:
            k += 1
            gap = gap + 1 if colphi[k] > 0.002 else 0
        ch = float(np.clip((k - gap - k0) * h - 0.02, 0.07, p.cavity_h))
        info[-1]["cav_h"] = ch
        base = 0.6 * ch
        e = np.sqrt((rho / rin) ** 2 + (np.maximum(zr - base, 0) / (ch - base)) ** 2) - 1
        cav = np.minimum(cav, np.maximum(e * rin * 0.9, -zr - 0.02))
        cut = np.minimum(cut, np.maximum(np.maximum(rho - 1.35 * ro, zr), -zr - 0.6))
    body = np.maximum(body, -cut)
    hull = -(sd_px - p.hull_tol_px) * zc / cam.f
    body = _smin(body, np.maximum(bell, hull), p.blend)  # only the bells are trimmed to the mask; the tubes already lie inside it
    full = _smax(body, -cav, p.lip)
    if p.blur:
        full = gaussian_filter(full, p.blur)
    return (xs, ys, zs), full, cav, info


def liners(info, p: Params, seg=72, steps=14):
    """One smooth revolved glow liner per outlet, lying 3 % inside the hollow: a separate surface with a clean circular
    top edge, so the glow follows geometry and never a per-triangle threshold. Returns a list of (verts, faces)."""
    out = []
    for o in info:
        P = np.array(o["centre"])
        rin = o["r_outer"] * (1 - p.rim_wall) * 0.97
        ch = o.get("cav_h", p.cavity_h)
        base = 0.6 * ch
        prof = [(rin, 0.016), (rin, base)]
        for k in range(1, steps + 1):
            t = k / steps * math.pi / 2
            prof.append((rin * math.cos(t), base + (ch - base) * 0.97 * math.sin(t)))
        verts = []
        for r, z in prof:
            for j in range(seg):
                a = 2 * math.pi * j / seg
                verts.append((P[0] + r * math.cos(a), P[1] + r * math.sin(a), P[2] + z))
        faces = []
        for i in range(len(prof) - 1):
            for j in range(seg):
                a, b = i * seg + j, i * seg + (j + 1) % seg
                c, d = (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg
                faces += [(a, b, d), (a, d, c)]
        out.append((np.array(verts), np.array(faces)))
    return out
