"""Curved and organic forms as closed meshes in millimetres: the tools for everything that is not a box.

A piece read from a photo is rarely square. Each part is asked three questions - is it curved in plan, in elevation,
in section? - and built with the tool that answers them:

    spline(points, seg)                 a smooth line through points (Catmull-Rom): legs, arms, rims, plan outlines
    superellipse(a, b, n, seg)          a ring from ellipse (n = 2) to soft square (n = 4+): sections and plans
    loft(rings)                         a skin over any stack of rings: the general curved solid
    sweep(path, section, scale)         a section carried along a line, growing or thinning: legs, arms, frames, rails
    pebble(w, d, h, n_plan, n_side)     a cushion, pouf or stone: soft in plan and in section
    band(path, height, thick)           an upright curved wall of changing height: a tub chair's back and arms
    slab(outline, t, edge)              a flat top of any outline with a rounded or chamfered edge: desk and table tops
    rounded_outline(w, d, r)            a rectangle with round corners (r = d / 2: a stadium), as an outline or a path

Every mesh is watertight with outward faces (geom.check), like the rest of the furniture kernel, so it carries a
volume, a cut list and a clean SketchUp solid. Segment counts are arguments: 16-24 round a ring reads as a curve.
"""

import math

from . import geom as g


def spline(points, seg=8, closed=False):
    """A smooth line through `points` (2D or 3D), `seg` pieces between each pair; a closed loop when `closed`."""
    pts = [tuple(p) for p in points]
    n = len(pts)
    if n < 3:
        return pts
    at = (lambda i: pts[i % n]) if closed else (lambda i: pts[min(max(i, 0), n - 1)])
    out = []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
        for s in range(seg):
            t = s / seg
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return out if closed else out + [pts[-1]]


def superellipse(a, b, n=2.5, seg=24):
    """A ring [(u, v)], anticlockwise, half-widths a and b: n = 2 an ellipse, 2.5-4 a soft rectangle, 1 a diamond."""
    out = []
    for s in range(seg):
        t = 2 * math.pi * s / seg
        c, k = math.cos(t), math.sin(t)
        out.append((a * math.copysign(abs(c) ** (2 / n), c), b * math.copysign(abs(k) ** (2 / n), k)))
    return out


def loft(rings):
    """A closed solid skinned over `rings`: each a list of 3D points, all the same count, anticlockwise seen from the
    side the stack runs toward. A ring shrunk to one point closes the form in a tip (a dome, a pebble's pole)."""
    m = g.Mesh()
    k = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(k):
            j = (i + 1) % k
            m.poly([a[i], a[j], b[j], b[i]])
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        c = tuple(sum(p[i] for p in ring) / k for i in range(3))  # a fan from the middle: the cap may be warped or hollowed
        for i in range(k):
            j = (i + 1) % k
            m.poly([c, ring[j], ring[i]] if flip else [c, ring[i], ring[j]])
    return m


def _frame(t, up, last):
    """Section axes (U, V) across a path direction t, with U x V = t: V leans toward `up`."""
    u = g._cross(up, t)
    if math.sqrt(sum(c * c for c in u)) < 1e-6:  # the path runs along `up`: keep the last frame, or start on x
        ref = last or (1.0, 0.0, 0.0)
        d = sum(ref[i] * t[i] for i in range(3))
        u = tuple(ref[i] - d * t[i] for i in range(3))
    u = g._norm(u)
    return u, g._cross(t, u)


def sweep(path, section, scale=None, up=(0, 0, 1)):
    """`section` (a ring [(u, v)], or a function of 0..1 along the path giving one) carried along `path` (3D points).
    `scale`: a number or a function of 0..1 giving a number or (su, sv): a leg that thins, an arm that swells. On a
    level path u is sideways and v is up; on an upright one u is x and v is y."""
    pts = [tuple(float(c) for c in p) for p in path]
    n = len(pts)
    rings, last = [], None
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        t = g._norm(tuple(b[k] - a[k] for k in range(3)))
        u, v = _frame(t, up, last)
        last = u
        f = i / (n - 1)
        ring = section(f) if callable(section) else section
        s = scale(f) if callable(scale) else (1.0 if scale is None else scale)
        su, sv = s if isinstance(s, (tuple, list)) else (s, s)
        rings.append([tuple(p[k] + q[0] * su * u[k] + q[1] * sv * v[k] for k in range(3)) for q in ring])
    return loft(rings)


def pebble(w, d, h, n_plan=2.6, n_side=2.4, rings=10, seg=28, z=0.0):
    """A cushion, pouf or stone, w x d x h, standing on z: soft in plan (n_plan) and in section (n_side). Higher n is
    squarer: 2 is an ellipsoid, 4 a pillow-edged block."""
    plan = superellipse(w / 2, d / 2, n_plan, seg)
    out = []
    for r in range(rings + 1):
        phi = -math.pi / 2 + math.pi * r / rings
        k = abs(math.cos(phi)) ** (2 / n_side) if 0 < r < rings else 0.0
        zz = z + h / 2 + h / 2 * math.copysign(abs(math.sin(phi)) ** (2 / n_side), math.sin(phi))
        out.append([(x * k, y * k, zz) for x, y in plan])
    return loft(out)


def band(path, height, thick, z=0.0, round_top=0.45, seg=6):
    """An upright wall following `path` on plan ([(x, y)], inside face to the left of travel), its height changing
    along the way (`height`: a number or a function of 0..1) and its top rolled over: a tub chair's back running down
    into its arms, a curved screen, a banquette back. `thick` likewise a number or a function."""
    def section(f):
        h = height(f) if callable(height) else height
        t = thick(f) if callable(thick) else thick
        r = min(t / 2, h * 0.5) * round_top / 0.5 if round_top else 0.0
        r = min(r, t / 2)
        ring = [(-t / 2, 0.0), (t / 2, 0.0)]
        if r > 0:
            ring += [(t / 2 - r + r * math.cos(a), h - r + r * math.sin(a)) for a in (math.pi / 2 * s / seg for s in range(seg + 1))]
            ring += [(-t / 2 + r + r * math.cos(a), h - r + r * math.sin(a)) for a in (math.pi / 2 + math.pi / 2 * s / seg for s in range(seg + 1))]
        else:
            ring += [(t / 2, h), (-t / 2, h)]
        return ring
    return sweep([(x, y, z) for x, y in path], section)


def slab(outline, t, z=0.0, edge=0.0, seg=4):
    """A flat top of any outline ([(x, y)] anticlockwise: a spline, a superellipse, a kidney), `t` thick from z up,
    its top and bottom edges eased by `edge` mm (a rolled edge; 0 = square)."""
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)
    e = min(edge, t / 2)

    def ring(inset, zz):  # the outline drawn in toward its middle by `inset` (good for convex and gently waisted tops)
        out = []
        for x, y in outline:
            L = math.hypot(x - cx, y - cy) or 1.0
            out.append((x - (x - cx) / L * inset, y - (y - cy) / L * inset, zz))
        return out
    if e <= 0:
        return loft([ring(0, z), ring(0, z + t)])
    lower = [ring(e * (1 - math.sin(a)), z + e * (1 - math.cos(a))) for a in (math.pi / 2 * s / seg for s in range(seg + 1))]
    upper = [ring(e * (1 - math.cos(a)), z + t - e * (1 - math.sin(a))) for a in (math.pi / 2 * s / seg for s in range(seg + 1))]
    return loft(lower + upper)


def rounded_outline(w, d, r, seg=8):
    """A rectangle w x d about the origin with corners of radius r, anticlockwise: straight sides, round ends. With
    r = d / 2 it is a stadium (a desk top with straight long edges and fully rounded ends)."""
    r = max(min(r, w / 2, d / 2), 0.0)
    out = []
    for cx, cy, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 90 * k / seg)), cy + r * math.sin(math.radians(a0 + 90 * k / seg))) for k in range(seg + 1)]
    return out


def arc_path(cx, cy, r, a0, a1, seg=16, ry=None):
    """Points on an arc (or an ellipse arc with ry) from angle a0 to a1 in degrees, anticlockwise when a1 > a0."""
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * s / seg)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * s / seg)))
            for s in range(seg + 1)]
