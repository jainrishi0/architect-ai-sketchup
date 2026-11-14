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


def two_way(footprint):
    """True when a one-way 1:100 fall across the terrace would make the screed thicker than SCREED_MAX at its high end:
    the screed then falls both ways from a ridge at the middle (cad_house._screed)."""
    xs = [p[0] for p in footprint]
    return 40 + (max(xs) - min(xs)) / 100 > SCREED_MAX


def _edge(footprint, xe):
    """The y range of the footprint's edge(s) on the line x = xe (a lone corner when the plan is splayed there)."""
    on = [(a, b) for a, b in zip(footprint, footprint[1:] + footprint[:1]) if abs(a[0] - xe) < 1 and abs(b[0] - xe) < 1]
    on = on or [(p, p) for p in footprint if abs(p[0] - xe) < 1]
    return min(min(a[1], b[1]) for a, b in on), max(max(a[1], b[1]) for a, b in on)


def plan(footprint, roof=None):
    if roof is None:
        area = _area(footprint) / 1e6
        xs = [p[0] for p in footprint]
        two = two_way(footprint)
        edges = [(min(xs), "W")] + ([(max(xs), "E")] if two else [])
        outlets, run = [], 0
        for xe, side in edges:
            ya, yb = _edge(footprint, xe)
            n = max(math.ceil(area / len(edges) / AREA_PER_PIPE), math.ceil((yb - ya) / (2 * MAX_RUN)), 1)
            outlets += [(xe, y, side) for y in _spread(ya, yb, n)]
            run = max(run, (yb - ya) / (2 * n))
        gutters = []
        kind = "flat terrace: scuppers through the parapet at the low edge" + ("s, falls both ways" if two else "")
        high = 40 + (max(xs) - min(xs)) / (200 if two else 100)   # cad_house._screed: 40 at the low edge, 1:100 up
    else:
        ex0, ey0, ex1, ey1 = roof["eaves"]
        area = (ex1 - ex0) * (ey1 - ey0) / 1e6  # plan area: rain falls on the roof's plan, not its slope
        x0, y0, x1, y1 = roof["rect"]
        if roof["kind"] == "gable":  # gutters on the two eaves; down pipes at each gutter's ends and between
            edges = [((ex0, ey0, ex1, ey0), "S"), ((ex0, ey1, ex1, ey1), "N")] if roof["along_x"] else \
                    [((ex0, ey0, ex0, ey1), "W"), ((ex1, ey0, ex1, ey1), "E")]
        else:  # hip: gutters all round
            edges = [((ex0, ey0, ex1, ey0), "S"), ((ex0, ey1, ex1, ey1), "N"), ((ex0, ey0, ex0, ey1), "W"), ((ex1, ey0, ex1, ey1), "E")]
        gutters = [e for e, _ in edges]
        share = area / len(edges)
        outlets, run = [], 0
        for (a, b, c, d), side in edges:
            L = math.hypot(c - a, d - b)
            n = max(math.ceil(share / AREA_PER_PIPE), math.ceil(L / (2 * MAX_RUN)), 1)
            run = max(run, L / (2 * n))
            if side in "SN":
                y = y0 if side == "S" else y1
                outlets += [(min(max(x, x0 + 300), x1 - 300), y, side) for x in _spread(a, c, n)]
            else:
                x = x0 if side == "W" else x1
                outlets += [(x, min(max(y, y0 + 300), y1 - 300), side) for y in _spread(b, d, n)]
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
    return {"area_m2": round(area, 1), "kind": kind, "outlets": outlets, "gutters": gutters, "pipes": pipes, "checks": checks}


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
