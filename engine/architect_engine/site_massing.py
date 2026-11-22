"""W5: site massing. A plot, its setbacks and the planning limits (FAR, ground coverage, height) -> the buildable envelope,
how many floors fit, and one massing block per floor. Units: millimetres.

massing(plot, setbacks=None, far=None, coverage_pct=None, height_limit_mm=None, floor_height_mm=3000, front_edge=0,
        max_floors=None, partial_top=True) -> dict

  plot        [[x, y], ...] the plot outline (any orientation; a simple polygon)
  setbacks    a number (uniform) or {"front": .., "side": .., "rear": ..} (mm). front_edge: index of the edge facing the road
              (edge i runs from point i to point i+1; default the first drawn, as site.plot_geometry does). The rear is the
              edge facing most nearly away from the front; every other edge is a side.
  far         floor area ratio: total floor area <= far x plot area.  coverage_pct: footprint <= that % of the plot.
  height_limit_mm / floor_height_mm / max_floors: the floors that fit under the height limit.

The envelope is each edge moved in by its setback. For a convex plot it is exact (the intersection of the shifted edge
half-planes). For a concave plot shapely (when installed) removes a strip along every edge instead; without shapely a concave
plot is cut by the same half-planes, which is conservative (it can take away more than the setbacks do), with a warning.

Floor blocks: the footprint is the envelope, shrunk toward its centroid to the coverage limit when coverage binds. FAR then
decides the floors: whole floors of that footprint, and (partial_top) a last smaller floor for the area that is left. The
height limit caps the count. Nothing is rounded up: achieved FAR and coverage are returned and `binding` names every limit
that stopped the design.
"""

import math


def _area(poly):
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))


def _centroid(poly):
    a = _area(poly)
    if abs(a) < 1e-9:
        return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    cx = cy = 0.0
    for p, q in zip(poly, poly[1:] + poly[:1]):
        k = p[0] * q[1] - q[0] * p[1]
        cx += (p[0] + q[0]) * k
        cy += (p[1] + q[1]) * k
    return (cx / (6 * a), cy / (6 * a))


def _convex(poly):
    n = len(poly)
    sgn = 0
    for i in range(n):
        a, b, c = poly[i], poly[(i + 1) % n], poly[(i + 2) % n]
        cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cr) < 1e-9:
            continue
        if sgn and (cr > 0) != (sgn > 0):
            return False
        sgn = 1 if cr > 0 else -1
    return True


def _clip_half(poly, a, b, d):
    """Keep the part of poly at least d to the left of the directed line a -> b (counter-clockwise polygon: the inside)."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(ex, ey)
    nx, ny = -ey / ln, ex / ln

    def f(p):
        return (p[0] - a[0]) * nx + (p[1] - a[1]) * ny - d

    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        fp, fq = f(p), f(q)
        if fp >= 0:
            out.append(p)
        if (fp >= 0) != (fq >= 0):
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _roles(poly, front_edge):
    n = len(poly)
    fe = int(front_edge) % n
    normals = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
        normals.append(((b[1] - a[1]) / ln, -(b[0] - a[0]) / ln))  # outward for a counter-clockwise polygon
    rear = min((i for i in range(n) if i != fe), key=lambda i: normals[i][0] * normals[fe][0] + normals[i][1] * normals[fe][1])
    return ["front" if i == fe else "rear" if i == rear else "side" for i in range(n)]


def envelope(plot, setbacks=None, front_edge=0, warnings=None):
    """(buildable polygon (counter-clockwise), roles, per-edge setbacks, the plot made counter-clockwise, front edge index)."""
    warnings = warnings if warnings is not None else []
    poly = [tuple(map(float, p)) for p in plot]
    if len(poly) < 3:
        raise ValueError("the plot needs at least 3 points")
    fe = int(front_edge or 0) % len(poly)
    if _area(poly) < 0:  # the edge numbers follow the points: reversing keeps edge fe (fe -> fe + 1) as the same side
        poly = poly[::-1]
        fe = (len(poly) - 2 - fe) % len(poly)
    if isinstance(setbacks, (int, float)):
        sb = {"front": float(setbacks), "side": float(setbacks), "rear": float(setbacks)}
    else:
        sb = {"front": 3000.0, "side": 1500.0, "rear": 1500.0}
        sb.update({k: float(v) for k, v in (setbacks or {}).items() if k in sb and v is not None})
    roles = _roles(poly, fe)
    per = [sb[r] for r in roles]
    n = len(poly)
    if _convex(poly):
        out = poly
        for i in range(n):
            out = _clip_half(out, poly[i], poly[(i + 1) % n], per[i]) if out else out
    else:
        try:
            from shapely.geometry import Polygon
            from shapely.ops import unary_union
            strips = []
            for i in range(n):
                a, b = poly[i], poly[(i + 1) % n]
                ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1e-9
                nx, ny = -(b[1] - a[1]) / ln, (b[0] - a[0]) / ln  # inward
                strips.append(Polygon([a, b, (b[0] + nx * per[i], b[1] + ny * per[i]), (a[0] + nx * per[i], a[1] + ny * per[i])]))
            g = Polygon(poly).difference(unary_union(strips))
            if g.is_empty:
                out = []
            else:
                g = max(g.geoms, key=lambda x: x.area) if hasattr(g, "geoms") else g
                out = [tuple(p) for p in list(g.exterior.coords)[:-1]]
                if _area(out) < 0:
                    out.reverse()
            warnings.append("concave plot: setbacks cut with shapely strips (corners squared); check the result against the bye-laws")
        except ImportError:
            out = poly
            for i in range(n):
                out = _clip_half(out, poly[i], poly[(i + 1) % n], per[i]) if out else out
            warnings.append("concave plot and shapely is not installed: the envelope is conservative (may be smaller than the setbacks need)")
    return out, roles, per, poly, fe


def _scaled(poly, area):
    """The polygon shrunk toward its centroid to `area` (similar shape)."""
    k = math.sqrt(max(area, 0.0) / abs(_area(poly)))
    cx, cy = _centroid(poly)
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in poly]


def _inside_all(poly, outer):
    from .site_terrain import _in_poly
    import numpy as np
    return bool(_in_poly(np.array(poly), outer).all())


def massing(plot, setbacks=None, far=None, coverage_pct=None, height_limit_mm=None, floor_height_mm=3000.0, front_edge=0,
            max_floors=None, partial_top=True):
    warnings, binding = [], []
    env, roles, per, poly, fe = envelope(plot, setbacks, front_edge, warnings)
    plot_area = abs(_area(poly))
    env_area = abs(_area(env)) if len(env) >= 3 else 0.0
    if env_area <= 0:
        raise ValueError("the setbacks leave no buildable area on this plot")
    fh = float(floor_height_mm)
    if fh <= 0:
        raise ValueError("floor_height_mm must be positive")
    foot_area = env_area
    foot = env
    if coverage_pct is not None:
        cap = plot_area * float(coverage_pct) / 100.0
        if cap < env_area - 1e-6:
            foot_area, foot = cap, _scaled(env, cap)
            binding.append("coverage")
            if not _inside_all(foot, env):
                warnings.append("coverage: the reduced footprint leaves the envelope (concave plot); place it by hand")
        else:
            binding.append("setbacks")
    else:
        binding.append("setbacks")
    by_height = None
    if height_limit_mm is not None:
        by_height = int(math.floor(float(height_limit_mm) / fh + 1e-9))
    floor_area_allowed = None if far is None else plot_area * float(far)
    full = partial = None
    if floor_area_allowed is not None:
        full = int(math.floor(floor_area_allowed / foot_area + 1e-9))
        left = floor_area_allowed - full * foot_area
        partial = left if (partial_top and left > 0.02 * foot_area) else 0.0
    caps = {}
    if full is not None:
        caps["far"] = full + (1 if partial else 0)
    if by_height is not None:
        caps["height"] = by_height
    if max_floors is not None:
        caps["max_floors"] = int(max_floors)
    if not caps:
        floors = 1
        warnings.append("no FAR, height limit or floor count given: one floor is shown")
    else:
        floors = max(min(caps.values()), 0)
        binding.extend(k for k, v in caps.items() if v == floors)  # every limit that stops the next floor
    if floors == 0:
        raise ValueError("the limits leave no floor (the height limit is below one floor height, or FAR is below the footprint)")
    blocks = []
    for i in range(floors):
        is_partial = bool(full is not None and partial and i == full and floors == full + 1)  # the last floor, smaller
        pg = _scaled(foot, partial) if is_partial else foot
        blocks.append({"floor": i, "z0_mm": i * fh, "z1_mm": (i + 1) * fh, "polygon": [[round(x, 1), round(y, 1)] for x, y in pg],
                       "area_mm2": abs(_area(pg)), "partial": is_partial})
    total = sum(b["area_mm2"] for b in blocks)
    achieved_far = total / plot_area
    if far is not None and achieved_far > float(far) + 1e-6:
        warnings.append("achieved FAR is above the limit")
    if far is not None and achieved_far < float(far) - 1e-6 and "far" not in binding:
        warnings.append(f"the {', '.join(binding)} limit stops the design: FAR {achieved_far:.2f} of {float(far):.2f} allowed is used")
    return {"plot_area_mm2": plot_area, "envelope": [[round(x, 1), round(y, 1)] for x, y in env], "envelope_area_mm2": env_area,
            "footprint": [[round(x, 1), round(y, 1)] for x, y in foot], "footprint_area_mm2": foot_area, "floors": floors,
            "blocks": blocks, "height_mm": floors * fh, "total_floor_area_mm2": total, "far_achieved": round(achieved_far, 4),
            "coverage_achieved_pct": round(100 * foot_area / plot_area, 3), "edge_roles": roles, "edge_setbacks_mm": per,
            "front_edge": fe, "binding": binding, "warnings": warnings,
            "limits": {"far": far, "coverage_pct": coverage_pct, "height_limit_mm": height_limit_mm, "floor_height_mm": fh}}
