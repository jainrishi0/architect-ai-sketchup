"""Closed mesh primitives in millimetres. Every mesh is watertight with outward-facing polygons
(right-hand winding seen from outside) — enforced by `check()` in the tests and in the generators."""

import math


class Mesh:
    def __init__(self):
        self.v, self.f, self._idx = [], [], {}

    def pt(self, p):
        key = tuple(round(c, 5) for c in p)
        i = self._idx.get(key)
        if i is None:
            i = self._idx[key] = len(self.v)
            self.v.append(list(key))
        return i

    def poly(self, pts):
        ids = []
        for p in pts:
            i = self.pt(p)
            if not ids or ids[-1] != i:
                ids.append(i)
        if len(ids) > 1 and ids[0] == ids[-1]:
            ids.pop()
        if len(set(ids)) < 3:
            return
        if len(ids) > 3 and not self._planar(ids):
            # SketchUp cannot make a face from a warped polygon (it leaves a hole): split into a triangle fan
            for a, b in zip(ids[1:], ids[2:]):
                self.f.append([ids[0], a, b])
            return
        self.f.append(ids)

    def _planar(self, ids, tol=0.01):
        pts = [self.v[i] for i in ids]
        n = [0.0, 0.0, 0.0]  # Newell normal
        for p, q in zip(pts, pts[1:] + pts[:1]):
            n[0] += (p[1] - q[1]) * (p[2] + q[2])
            n[1] += (p[2] - q[2]) * (p[0] + q[0])
            n[2] += (p[0] - q[0]) * (p[1] + q[1])
        L = math.sqrt(sum(c * c for c in n)) or 1.0
        n = [c / L for c in n]
        d0 = sum(n[i] * pts[0][i] for i in range(3))
        return all(abs(sum(n[i] * p[i] for i in range(3)) - d0) <= tol for p in pts)

    def transformed(self, fn):
        out = Mesh()
        for face in self.f:
            out.poly([fn(self.v[i]) for i in face])
        return out

    def data(self, smooth=False):
        return {"v": self.v, "f": self.f, "smooth": smooth}


def box(x0, y0, z0, x1, y1, z1):
    m = Mesh()
    a, b = (x0, y0, z0), (x1, y1, z1)
    P = lambda i, j, k: (b[0] if i else a[0], b[1] if j else a[1], b[2] if k else a[2])  # noqa: E731
    m.poly([P(0, 0, 0), P(0, 1, 0), P(1, 1, 0), P(1, 0, 0)])  # bottom (normal -z)
    m.poly([P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1)])  # top
    m.poly([P(0, 0, 0), P(1, 0, 0), P(1, 0, 1), P(0, 0, 1)])  # front (-y)
    m.poly([P(0, 1, 0), P(0, 1, 1), P(1, 1, 1), P(1, 1, 0)])  # back
    m.poly([P(0, 0, 0), P(0, 0, 1), P(0, 1, 1), P(0, 1, 0)])  # left (-x)
    m.poly([P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), P(1, 0, 1)])  # right
    return m


def wall(L, t, H, holes=()):
    """Closed wall slab 0..L (x) x 0..t (y) x 0..H (z) with rectangular through-holes (x0, x1, z0, z1).
    Built on the grid of all hole edges so every face edge is shared in full (watertight, no T-junctions);
    SketchUp merges the coplanar grid faces afterwards (mesh flag "merge"), leaving one face per wall side."""
    xs = sorted({0.0, float(L)} | {float(h[i]) for h in holes for i in (0, 1)})
    zs = sorted({0.0, float(H)} | {float(h[i]) for h in holes for i in (2, 3)})
    for x0, x1, z0, z1 in holes:
        if not (0 <= x0 < x1 <= L and 0 <= z0 < z1 <= H):
            raise ValueError(f"opening {x0:.0f}-{x1:.0f} x {z0:.0f}-{z1:.0f} mm is outside the wall")

    def solid(i, j):
        if not (0 <= i < len(xs) - 1 and 0 <= j < len(zs) - 1):
            return False
        cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
        return not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)

    m = Mesh()
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            if not solid(i, j):
                continue
            a, b, c, d = xs[i], xs[i + 1], zs[j], zs[j + 1]
            m.poly([(a, 0, c), (b, 0, c), (b, 0, d), (a, 0, d)])  # front, normal -y
            m.poly([(a, t, c), (a, t, d), (b, t, d), (b, t, c)])  # back, normal +y
            if not solid(i + 1, j):
                m.poly([(b, 0, c), (b, t, c), (b, t, d), (b, 0, d)])  # +x
            if not solid(i - 1, j):
                m.poly([(a, 0, c), (a, 0, d), (a, t, d), (a, t, c)])  # -x
            if not solid(i, j + 1):
                m.poly([(a, 0, d), (b, 0, d), (b, t, d), (a, t, d)])  # +z
            if not solid(i, j - 1):
                m.poly([(a, 0, c), (a, t, c), (b, t, c), (b, 0, c)])  # -z
    return m


def _axis_samples(length, r, n, mid=0):
    """Grid coordinates along one axis: arc-sampled rounding bands at both ends, flat middle (mid: extra evenly
    spaced lines across the flat middle, so the surface can be shaped, e.g. a crowned cushion)."""
    if r <= 0:
        return [0.0, length]
    arc = [r - r * math.cos(k * math.pi / 2 / n) for k in range(n + 1)]
    inner = [r + (length - 2 * r) * k / (mid + 1) for k in range(1, mid + 1)] if length > 2 * r + 1 else []
    return arc + inner + [length - a for a in reversed(arc)]


def rounded_box(w, d, h, r, n=3, rz=None, mid=0):
    """Box [0,w]x[0,d]x[0,h] with edges rounded by r (rz: separate radius for vertical extent, e.g. cushions).
    n = segments per rounded edge (LOD). Points on a cube grid are projected onto the rounded surface."""
    r = max(0.0, min(r, w / 2 - 0.01, d / 2 - 0.01))
    rz = r if rz is None else max(0.0, min(rz, h / 2 - 0.01))
    if r <= 0 and rz <= 0:
        return box(0, 0, 0, w, d, h)
    n = max(1, n)
    if rz <= 0:  # rounded in plan only (e.g. table top corners): a rounded-rectangle prism
        return extrude(rounded_rect(w, d, r, n + 1), h, "XY")
    if r <= 0:  # rounded only along the length (e.g. a bullnose edge)
        return translate(extrude(rounded_rect(d, h, rz, n + 1), w, "YZ"), 0, 0, 0)
    xs, ys, zs = _axis_samples(w, r, n, mid), _axis_samples(d, r, n, mid), _axis_samples(h, rz, n)

    def project(p):
        x, y, z = p
        qx, qy, qz = min(max(x, r), w - r), min(max(y, r), d - r), min(max(z, rz), h - rz)
        # ellipsoidal rounding when rz != r: normalise in scaled space
        dx, dy, dz = (x - qx) / (r or 1), (y - qy) / (r or 1), (z - qz) / (rz or 1)
        L = math.sqrt(dx * dx + dy * dy + dz * dz)
        if L < 1e-12:
            return (x, y, z)
        return (qx + dx / L * r, qy + dy / L * r, qz + dz / L * rz)

    m = Mesh()

    def grid(us, vs, P, flip):
        for i in range(len(us) - 1):
            for j in range(len(vs) - 1):
                q = [P(us[i], vs[j]), P(us[i + 1], vs[j]), P(us[i + 1], vs[j + 1]), P(us[i], vs[j + 1])]
                m.poly([project(c) for c in (q[::-1] if flip else q)])

    grid(xs, ys, lambda u, v: (u, v, h), False)  # top
    grid(xs, ys, lambda u, v: (u, v, 0), True)  # bottom
    # (x,z) grid winds to normal -y; (y,z) grid winds to +x — flip where that points inward
    grid(xs, zs, lambda u, v: (u, 0, v), False)  # front (y=0), normal -y
    grid(xs, zs, lambda u, v: (u, d, v), True)  # back, normal +y
    grid(ys, zs, lambda u, v: (0, u, v), True)  # left (x=0), normal -x
    grid(ys, zs, lambda u, v: (w, u, v), False)  # right, normal +x
    return m


def _ring(c, axis, radius, seg, square, phase=0.0):
    ax = _norm(axis)
    ref = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
    u = _norm(_cross(ax, ref))
    v = _cross(ax, u)
    if square:  # 4 corners of a square section, sides parallel to u/v
        k = radius
        corners = [(-k, -k), (k, -k), (k, k), (-k, k)]
        return [tuple(c[i] + a * u[i] + b * v[i] for i in range(3)) for a, b in corners]
    out = []
    for s in range(seg):
        t = phase + 2 * math.pi * s / seg
        out.append(tuple(c[i] + radius * (math.cos(t) * u[i] + math.sin(t) * v[i]) for i in range(3)))
    return out


def frustum(p0, p1, r0, r1, seg=12, square=False):
    """Leg / rod / tube between two points; r = radius (square: half-width). Tilted legs supported."""
    axis = tuple(p1[i] - p0[i] for i in range(3))
    a, b = _ring(p0, axis, r0, seg, square), _ring(p1, axis, r1, seg, square)
    m = Mesh()
    k = len(a)
    for i in range(k):
        j = (i + 1) % k
        m.poly([a[i], a[j], b[j], b[i]])
    m.poly(list(reversed(a)))
    m.poly(b)
    return m


def lathe(profile, seg=16, x=0.0, y=0.0):
    """Turned part: profile [(radius, z), ...] bottom to top, radius > 0 except optional end points on the axis."""
    m = Mesh()
    rings = [[(x + r * math.cos(2 * math.pi * s / seg), y + r * math.sin(2 * math.pi * s / seg), z) for s in range(seg)]
             for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            m.poly([a[i], a[j], b[j], b[i]])
    m.poly(list(reversed(rings[0])))
    m.poly(rings[-1])
    return m


def extrude(profile, depth, plane="XZ"):
    """Prism from a simple polygon. plane XZ: profile (x, z) extruded along +y from 0 to depth;
    plane YZ: profile (y, z) along +x; plane XY: profile (x, y) along +z."""
    pts = list(profile)
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if area < 0:
        pts.reverse()  # make counter-clockwise in its own (u, v) plane
    P = {"XZ": lambda u, v, t: (u, t, v), "YZ": lambda u, v, t: (t, u, v), "XY": lambda u, v, t: (u, v, t)}[plane]
    flip = plane == "XZ"  # (u, v, t) -> (x, z, y) is a left-handed mapping: windings swap
    m = Mesh()
    n = len(pts)
    near = [P(u, v, 0) for u, v in pts]
    far = [P(u, v, depth) for u, v in pts]
    m.poly(near if flip else list(reversed(near)))
    m.poly(list(reversed(far)) if flip else far)
    for i in range(n):
        j = (i + 1) % n
        q = [near[i], near[j], far[j], far[i]]
        m.poly(q[::-1] if flip else q)
    return m


def arc_points(cx, cy, r, a0, a1, seg):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / seg)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / seg)))
            for k in range(seg + 1)]


def rounded_rect(w, h, r, seg=4):
    """Profile of a w x h rectangle with corner radius r (counter-clockwise from bottom-left)."""
    r = max(0.0, min(r, w / 2, h / 2))
    if r == 0:
        return [(0, 0), (w, 0), (w, h), (0, h)]
    return (arc_points(w - r, r, r, -90, 0, seg) + arc_points(w - r, h - r, r, 0, 90, seg)
            + arc_points(r, h - r, r, 90, 180, seg) + arc_points(r, r, r, 180, 270, seg))


def welt(w, d, r, tube_r, seg=3, tube_seg=6, z=0.0):
    """Piping (welt cord) of an upholstered seam: a closed tube of radius tube_r following a w x d rounded rectangle
    (corner radius r) in the XY plane at height z. Watertight, no caps (a torus-like loop)."""
    path = rounded_rect(w, d, r, seg)
    n = len(path)
    rings = []
    for i, (x, y) in enumerate(path):
        px, py = path[i - 1]
        nx_, ny_ = path[(i + 1) % n]
        tx, ty = nx_ - px, ny_ - py
        L = math.hypot(tx, ty) or 1.0
        ox, oy = ty / L, -tx / L  # outward normal of a counter-clockwise path
        rings.append([(x + tube_r * math.cos(2 * math.pi * k / tube_seg) * ox, y + tube_r * math.cos(2 * math.pi * k / tube_seg) * oy,
                       z + tube_r * math.sin(2 * math.pi * k / tube_seg)) for k in range(tube_seg)])
    m = Mesh()
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(tube_seg):
            j = (k + 1) % tube_seg
            m.poly([a[k], b[k], b[j], a[j]])
    return m


def translate(m, dx, dy, dz):
    return m.transformed(lambda p: (p[0] + dx, p[1] + dy, p[2] + dz))


# --- checks used by tests and generators ---------------------------------------------------------

def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    L = math.sqrt(sum(c * c for c in a)) or 1.0
    return tuple(c / L for c in a)


def volume(m):
    """Signed volume (positive = outward-facing, closed)."""
    vol = 0.0
    for face in m.f:
        p0 = m.v[face[0]]
        for a, b in zip(face[1:], face[2:]):
            p1, p2 = m.v[a], m.v[b]
            vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                    + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])) / 6.0
    return vol


def check(m):
    """(closed, outward): every edge used exactly twice in opposite directions, and positive volume."""
    edges = {}
    for face in m.f:
        for a, b in zip(face, face[1:] + face[:1]):
            edges[(a, b)] = edges.get((a, b), 0) + 1
    closed = all(c == 1 and edges.get((b, a)) == 1 for (a, b), c in edges.items())
    return closed, volume(m) > 0


def bounds(m):
    xs, ys, zs = zip(*m.v)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def area(m):
    total = 0.0
    for face in m.f:
        p0 = m.v[face[0]]
        for a, b in zip(face[1:], face[2:]):
            p1, p2 = m.v[a], m.v[b]
            c = _cross([p1[i] - p0[i] for i in range(3)], [p2[i] - p0[i] for i in range(3)])
            total += math.sqrt(sum(x * x for x in c)) / 2
    return total
