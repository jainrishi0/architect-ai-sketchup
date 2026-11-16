"""Uneven (irregular) plots.

A plot is a convex polygon in its own frame: the road edge on v = 0 running in +u, the plot behind it (v > 0).
The house stays a rectangle square to the road: the largest one that fits inside the setback lines, which follow each
boundary. Everything here is plan geometry in millimetres; it claims nothing about bye-laws.
"""
from __future__ import annotations

import math
from typing import Any

Point = tuple[float, float]


def from_sides(front: float, rear: float, left: float, right: float) -> list[Point]:
    """Four-sided plot from its side lengths, taking the front-left corner as a right angle (four sides alone do not
    fix a quadrilateral; a survey gives the true corners). Corners run front-left, front-right, rear-right, rear-left."""
    a, b, d = (0.0, 0.0), (front, 0.0), (0.0, left)
    # rear-right corner: `rear` from the rear-left corner and `right` from the front-right corner
    dist = math.dist(b, d)
    if dist > rear + right or dist < abs(rear - right):
        raise ValueError("these four side lengths do not close into a plot")
    x = (rear ** 2 - right ** 2 + dist ** 2) / (2 * dist)
    h = math.sqrt(max(rear ** 2 - x ** 2, 0.0))
    ux, uy = (b[0] - d[0]) / dist, (b[1] - d[1]) / dist
    px, py = d[0] + ux * x, d[1] + uy * x
    c = max(((px - uy * h, py + ux * h), (px + uy * h, py - ux * h)), key=lambda p: p[0] + p[1])  # the outer solution
    return normalise([a, b, c, d])


def normalise(points: list[Point]) -> list[Point]:
    """Counter-clockwise, the first edge (the road edge) on v = 0 running in +u, the lowest u at 0."""
    pts = [(float(x), float(y)) for x, y in points]
    if area(pts) < 0:
        pts = [pts[0]] + pts[:0:-1]  # keep the first corner, reverse the direction
        pts = pts[-1:] + pts[:-1]    # the road edge stays the first edge
    (x0, y0), (x1, y1) = pts[0], pts[1]
    ang = math.atan2(y1 - y0, x1 - x0)
    c, s = math.cos(-ang), math.sin(-ang)
    pts = [((x - x0) * c - (y - y0) * s, (x - x0) * s + (y - y0) * c) for x, y in pts]
    lo = min(p[0] for p in pts)
    return [(round(x - lo, 1), round(y, 1)) for x, y in pts]


def area(pts: list[Point]) -> float:
    """Signed area (positive counter-clockwise), mm2."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


def is_convex(pts: list[Point]) -> bool:
    n = len(pts)
    turns = [(pts[(i + 1) % n][0] - pts[i][0]) * (pts[(i + 2) % n][1] - pts[(i + 1) % n][1])
             - (pts[(i + 1) % n][1] - pts[i][1]) * (pts[(i + 2) % n][0] - pts[(i + 1) % n][0]) for i in range(n)]
    return all(t >= -1e-6 for t in turns)


def edge_roles(pts: list[Point]) -> list[str]:
    """front (the first edge), rear (edges running more along the road than away from it), left / right (the rest)."""
    out = ["front"]
    cx = sum(p[0] for p in pts) / len(pts)
    for (x0, y0), (x1, y1) in list(zip(pts, pts[1:] + pts[:1]))[1:]:
        if abs(x1 - x0) >= abs(y1 - y0):
            out.append("rear")
        else:
            out.append("left" if (x0 + x1) / 2 < cx else "right")
    return out


def buildable(pts: list[Point], sb: dict[str, Any]) -> list[Point]:
    """The plot inside its setback lines: each boundary moved in by its own setback (front, rear, side). With one
    side setback only (small plots) the left boundary keeps none, as on a rectangular plot."""
    poly = list(pts)
    for ((x0, y0), (x1, y1)), role in zip(zip(pts, pts[1:] + pts[:1]), edge_roles(pts)):
        d = {"front": sb["front"], "rear": sb["rear"], "right": sb["side"],
             "left": 0 if sb.get("sides", 2) == 1 else sb["side"]}[role]
        length = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / length, (x1 - x0) / length  # inward normal of a counter-clockwise polygon
        ax, ay = x0 + nx * d, y0 + ny * d
        poly = _clip(poly, (ax, ay), (nx, ny))
        if len(poly) < 3:
            raise ValueError("the setbacks leave no buildable area on this plot")
    return [(round(x, 1), round(y, 1)) for x, y in poly]


def _clip(poly: list[Point], a: Point, n: Point) -> list[Point]:
    """Keep the part of a convex polygon on the inner side of the line through `a` with inward normal `n`."""
    def side(p: Point) -> float:
        return (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]
    out: list[Point] = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        sp, sq = side(p), side(q)
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _span(poly: list[Point], u: float) -> tuple[float, float] | None:
    """Lowest and highest v of a convex polygon on the line u = const."""
    vs = []
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if min(x0, x1) - 1e-6 <= u <= max(x0, x1) + 1e-6:
            vs.append((y0 + y1) / 2 if math.isclose(x0, x1) else y0 + (y1 - y0) * (u - x0) / (x1 - x0))
            if math.isclose(x0, x1):
                vs += [y0, y1]
    return (min(vs), max(vs)) if vs else None


def largest_rect(poly: list[Point], step: float = 100.0) -> tuple[float, float, float, float]:
    """(u0, v0, u1, v1) of the largest rectangle square to the road inside a convex polygon. A convex polygon is
    widest between its two ends, so only the rectangle's two side lines need checking."""
    lo, hi = min(p[0] for p in poly), max(p[0] for p in poly)
    us = [lo + k * step for k in range(int((hi - lo) // step) + 1)]
    spans = {u: _span(poly, u) for u in us}
    best = (0.0, (0.0, 0.0, 0.0, 0.0))
    for i, u0 in enumerate(us):
        s0 = spans[u0]
        if not s0:
            continue
        for u1 in us[i + 1:]:
            s1 = spans[u1]
            if not s1:
                continue
            v0, v1 = max(s0[0], s1[0]), min(s0[1], s1[1])
            a = (u1 - u0) * (v1 - v0)
            if v1 > v0 and a > best[0]:
                best = (a, (u0, v0, u1, v1))
    if best[0] <= 0:
        raise ValueError("no rectangle fits inside the setbacks of this plot")
    return best[1]


def to_world(road: str, pw: float, pd: float, origin: Point = (0.0, 0.0)):
    """Mapper from the plot frame (u along the road, v into the plot) to drawing coordinates: the road edge on the
    side named `road` of the plot's bounding box (pw x pd, lower-left corner at `origin`)."""
    x0, y0 = origin

    def f(u: float, v: float) -> Point:
        return {"S": (x0 + u, y0 + v), "N": (x0 + pw - u, y0 + pd - v),
                "W": (x0 + v, y0 + pd - u), "E": (x0 + pw - v, y0 + u)}[road]
    return f


def plan(points: list[Point], sb: dict[str, Any]) -> dict[str, Any]:
    """Everything the brief and the site plan need for an uneven plot (plot frame, mm)."""
    pts = normalise(points)
    if len(pts) < 3 or not is_convex(pts):
        raise ValueError("an uneven plot must be a convex polygon (no notches); split an L-shaped plot into two")
    inner = buildable(pts, sb)
    rect = largest_rect(inner)
    return {"polygon_mm": [list(p) for p in pts], "buildable_polygon_mm": [list(p) for p in inner],
            "buildable_rect_mm": [round(v, 1) for v in rect], "area_m2": round(area(pts) / 1e6, 2),
            "bounds_mm": [max(p[0] for p in pts), max(p[1] for p in pts)],
            "front_span_mm": [pts[0][0], pts[1][0]], "sides_mm": [round(math.dist(a, b)) for a, b in zip(pts, pts[1:] + pts[:1])]}
