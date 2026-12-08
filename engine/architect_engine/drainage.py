"""Roadmap: roof drainage. Rainwater outlets, down pipes and eaves gutters for the top roof, sized by roof area.

    plan(footprint, roof=None) -> {area_m2, kind, outlets: [(x, y, side)], gutters: [(x0, y0, x1, y1)], pipes, checks}
        footprint: the top storey's outer wall polygon [(x, y)] in mm; roof: a roofs.plan() dict, or None for the flat
        terrace (whose screed falls 1:100 to the lowest-x edge, or both ways when one way is too deep: two_way())
    build(dr, z_top, z_ground) -> P.node tree: 100 mm down pipes from the outlets to the ground, and the gutters

Sizing is an assumption, not a code check: one 100 mm down pipe drains up to AREA_PER_PIPE m2 of roof, a figure common in
Indian practice for monsoon rainfall of about 100 mm an hour; the site's rainfall intensity and NBC Part 9 govern the
real design. Down pipes stand 100 mm off the wall face, clear of the plinth band. Visual geometry; the plumbing engineer sizes the system.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

AREA_PER_PIPE = 40.0      # m2 of roof a 100 mm down pipe drains (assumption, see above)
PIPE, OFF = 110, 100      # the pipe's outside size and its gap off the wall face: clear of the render (18) and the plinth band (50 proud)
SCREED_MAX = 150          # assumption: a terrace screed thicker than this at its high end wants falls split two ways
MAX_RUN = 9000            # assumption: water runs at most ~9 m along a gutter or a terrace edge to an outlet


def _area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def _spread(a, b, n):
    """n points spread evenly along a..b, each in the middle of its share."""
    return [a + (b - a) * (k + 0.5) / n for k in range(n)]


def axis(footprint):
    """The terrace falls across its shorter side: "x" (to the west edge) or "y" (to the south edge)."""
    xs, ys = [p[0] for p in footprint], [p[1] for p in footprint]
    return "x" if max(xs) - min(xs) <= max(ys) - min(ys) else "y"


def _work(footprint, ax):
    """The footprint in fall coordinates (u, v): water runs to low u. Along x it falls to the west; along y it falls to
    the rear (north), never to the prime facade: (u, v) = (-y, x), a rotation, so windings are kept."""
    return [tuple(p) for p in footprint] if ax == "x" else [(-p[1], p[0]) for p in footprint]


def two_way(footprint, ax=None):
    """True when a one-way 1:100 fall across the terrace would make the screed thicker than SCREED_MAX at its high end:
    the screed then falls both ways from a ridge at the middle (cad_house._screed)."""
    us = [p[0] for p in _work(footprint, ax or axis(footprint))]
    return 40 + (max(us) - min(us)) / 100 > SCREED_MAX


def _low_edges(fp, two):
    """The edges water runs to: [(u, v0, v1, faces_low)] in fall coordinates. One way, every edge facing the low (-u)
    side (an L or U plan has more than one); two ways, those west of the ridge and the high-facing ones east of it."""
    ccw = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(fp, fp[1:] + fp[:1])) > 0
    um = (min(p[0] for p in fp) + max(p[0] for p in fp)) / 2
    out = []
    for a, b in zip(fp, fp[1:] + fp[:1]):
        if abs(a[0] - b[0]) > 1 or abs(a[1] - b[1]) < 1:
            continue
        low = (b[1] < a[1]) == ccw  # inside on the +u side: the edge faces -u
        if (low and (not two or a[0] < um)) or (two and not low and a[0] > um):
            out.append((a[0], min(a[1], b[1]), max(a[1], b[1]), low))
    return out


def plan(footprint, roof=None):
    if roof is None:
        area = _area(footprint) / 1e6
        ax = axis(footprint)
        fp = _work(footprint, ax)
        two = two_way(footprint, ax)
        edges = _low_edges(fp, two)
        total = sum(v1 - v0 for _, v0, v1, _ in edges)
        need = max(2, math.ceil(area / AREA_PER_PIPE))  # at least two: one blocked outlet must not pond the terrace
        counts = [max(1, round(need * (v1 - v0) / total), math.ceil((v1 - v0) / (2 * MAX_RUN))) for _, v0, v1, _ in edges]
        while sum(counts) < need:  # top up the longest edge per outlet
            k = max(range(len(edges)), key=lambda i: (edges[i][2] - edges[i][1]) / counts[i])
            counts[k] += 1
        sides = {("x", True): "W", ("x", False): "E", ("y", True): "N", ("y", False): "S"}
        outlets, spans, run = [], [], 0
        for (u, v0, v1, low), n in zip(edges, counts):
            pts = [(u, v) for v in _spread(v0, v1, n)]
            outlets += [(p[0], p[1], sides[(ax, low)]) if ax == "x" else (p[1], -p[0], sides[(ax, low)]) for p in pts]
            spans += [(v0, v1)] * n  # the wall each pipe belongs to, along it
            run = max(run, (v1 - v0) / (2 * n))
        gutters = []
        kind = ("flat terrace: scuppers through the parapet at the low edge" + ("s, falls both ways" if two else "") +
                f", falling to the {'west' if ax == 'x' else 'rear'} across the shorter side; the screed is laid to the scuppers "
                "along the parapet on site")
        us = [p[0] for p in fp]
        high = 40 + (max(us) - min(us)) / (200 if two else 100)   # cad_house._screed: 40 at the low edge, 1:100 up
    else:
        ex0, ey0, ex1, ey1 = roof["eaves"]
        area = (ex1 - ex0) * (ey1 - ey0) / 1e6  # plan area: rain falls on the roof's plan, not its slope
        x0, y0, x1, y1 = roof["rect"]
        if roof["kind"] == "shed":  # one gutter, on the low eave
            edges = [((ex0, ey0, ex1, ey0), "S")] if roof["along_x"] else [((ex0, ey0, ex0, ey1), "W")]
        elif roof["kind"] in ("gable", "barrel"):  # gutters on the two eaves; down pipes along each gutter
            edges = [((ex0, ey0, ex1, ey0), "S"), ((ex0, ey1, ex1, ey1), "N")] if roof["along_x"] else \
                    [((ex0, ey0, ex0, ey1), "W"), ((ex1, ey0, ex1, ey1), "E")]
        else:  # hip: gutters all round
            edges = [((ex0, ey0, ex1, ey0), "S"), ((ex0, ey1, ex1, ey1), "N"), ((ex0, ey0, ex0, ey1), "W"), ((ex1, ey0, ex1, ey1), "E")]
        gutters = [e for e, _ in edges]
        share = area / len(edges)
        outlets, spans, run = [], [], 0
        for (a, b, c, d), side in edges:
            L = math.hypot(c - a, d - b)
            n = max(math.ceil(share / AREA_PER_PIPE), math.ceil(L / (2 * MAX_RUN)), 1)
            run = max(run, L / (2 * n))
            if side in "SN":
                y = y0 if side == "S" else y1
                outlets += [(min(max(x, x0 + 300), x1 - 300), y, side) for x in _spread(a, c, n)]
                spans += [(x0, x1)] * n
            else:
                x = x0 if side == "W" else x1
                outlets += [(x, min(max(y, y0 + 300), y1 - 300), side) for y in _spread(b, d, n)]
                spans += [(y0, y1)] * n
        kind = f"{roof['kind']} roof: eaves gutters to down pipes"
        high = None
    pipes = len(outlets)
    checks = [{"id": "drainage.pipes", "statement": f"one 100 mm down pipe for every {AREA_PER_PIPE:.0f} m2 of roof",
               "value": round(area / pipes, 1), "limit": f"<= {AREA_PER_PIPE:.0f}", "pass": area / pipes <= AREA_PER_PIPE + 1e-6,
               "note": "assumption: regional practice for ~100 mm/h rainfall; NBC Part 9 and the site's rainfall govern"},
              {"id": "drainage.run", "statement": f"water runs at most {MAX_RUN / 1000:.0f} m to an outlet", "value": round(run),
               "limit": f"<= {MAX_RUN}", "pass": run <= MAX_RUN + 1e-6, "note": "assumption: regional practice"}]
    if high is not None:
        checks.append({"id": "drainage.screed", "statement": f"the terrace screed is at most {SCREED_MAX} mm at its high end",
                       "value": round(high), "limit": f"<= {SCREED_MAX}", "pass": high <= SCREED_MAX + 1e-6,
                       "note": "assumption: a deeper screed overloads the slab; split the falls (to two edges or a valley)"})
    return {"area_m2": round(area, 1), "kind": kind, "outlets": outlets, "spans": spans, "gutters": gutters, "pipes": pipes,
            "checks": checks}


def clear(dr, avoid, footprint):
    """Slide each down pipe along its own wall, off anything it would pass through (chajjas, balconies: plan outlines
    [(x, y)]), 300 mm inside the wall's ends and 600 mm from the pipes already placed on that face; a pipe with no free
    place is left where it was and counted in dr["blocked"]."""
    from shapely.geometry import Polygon, box
    obst = [Polygon(q).buffer(50) for q in avoid if len(q) >= 3]
    xs, ys = [p[0] for p in footprint], [p[1] for p in footprint]
    out, stuck = [], 0
    spans = dr.get("spans") or [None] * len(dr["outlets"])
    for (x, y, side), span in zip(dr["outlets"], spans):
        def free(px, py):
            b = _pipe_box(px, py, side, 0, 1)
            vx = [v[0] for v in b.v]
            vy = [v[1] for v in b.v]
            return not any(o.intersects(box(min(vx), min(vy), max(vx), max(vy))) for o in obst)
        along_x = side in "SN"
        lo, hi = span or ((min(xs), max(xs)) if along_x else (min(ys), max(ys)))
        lo, hi = (lo + 300, hi - 300) if hi - lo > 600 else ((lo + hi) / 2, (lo + hi) / 2)
        placed = [(q[0] if along_x else q[1]) for q in out if q[2] == side and (q[1] if along_x else q[0]) == (y if along_x else x)]
        best = None
        for k in range(0, 61):  # 0, +100, -100, +200, ... up to 3 m either way
            d = (k + 1) // 2 * 100 * (1 if k % 2 else -1)
            px, py = (x + d, y) if along_x else (x, y + d)
            t = px if along_x else py
            if lo - 1e-6 <= t <= hi + 1e-6 and all(abs(t - q) >= 600 for q in placed) and free(px, py):
                best = (px, py)
                break
        if best is None:
            stuck += 1
            best = (x, y)
        out.append((best[0], best[1], side))
    dr["outlets"] = out
    dr["blocked"] = stuck
    return dr


def _pipe_box(x, y, side, z0, z1):
    """A down pipe outside the wall face on `side`, from z0 up to z1."""
    if side == "W":
        return g.box(x - OFF - PIPE, y - PIPE / 2, z0, x - OFF, y + PIPE / 2, z1)
    if side == "E":
        return g.box(x + OFF, y - PIPE / 2, z0, x + OFF + PIPE, y + PIPE / 2, z1)
    if side == "S":
        return g.box(x - PIPE / 2, y - OFF - PIPE, z0, x + PIPE / 2, y - OFF, z1)
    return g.box(x - PIPE / 2, y + OFF, z0, x + PIPE / 2, y + OFF + PIPE, z1)


def build(dr, z_top, z_ground):
    """The down pipes (z_ground to z_top, the outlet or eaves level) and a 120 x 100 gutter under each eaves edge."""
    mat = FINISHES.get("upvc_white", FINISHES["rcc"])
    kids = [P.node(f"Down pipe {i + 1}", [(_pipe_box(x, y, side, z_ground, z_top), False)], role="structure", material=mat)
            for i, (x, y, side) in enumerate(dr["outlets"])]
    for i, (a, b, c, d) in enumerate(dr["gutters"]):
        if b == d:  # along x, under the eaves line
            m = g.box(a, b - 60, z_top - 100, c, b + 60, z_top)
        else:
            m = g.box(a - 60, b, z_top - 100, a + 60, d, z_top)
        kids.append(P.node(f"Eaves gutter {i + 1}", [(m, False)], role="structure", material=mat))
    return P.node("Roof drainage", children=kids, role="structure",
                  bom=[{"type": "item", "item": "100 mm uPVC down pipe", "basis": "modelled", "qty": dr["pipes"], "unit": "nos"}] +
                      ([{"type": "item", "item": "uPVC eaves gutter", "basis": "modelled",
                         "qty": round(sum(math.hypot(c - a, d - b) for a, b, c, d in dr["gutters"]) / 1000, 1), "unit": "m"}]
                       if dr["gutters"] else []))
