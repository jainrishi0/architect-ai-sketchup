"""AI7: ramps. A straight or switchback (U) ramp sized to a rectangle, with landings, handrails on both sides and the
checks it is sized by.

    plan(rect, rise, width=None, prof=None) -> {kind, slope, width, runs, landings, checks} or ValueError naming the need
    build(lay, z0=0, fin="concrete")         -> (tree, info)

Runs go along the rectangle's long side, rising from its start edge (x0 or y0). The values are the accessible-ramp
figures of India's Harmonised Guidelines 2021 (slope 1:12, clear width 1200 mm, a level landing of 1500 mm at least
every 9 m of run and at both ends, handrails both sides at 900 mm). They are held here as assumptions to confirm
against the clauses: the knowledge base (a hash-checked copy from the CAD repository) has no ramp rule yet.
Visual geometry; not a structural design.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

RAMP = {"slope": 1 / 12, "width_min": 1200, "run_max": 9000, "landing": 1500, "handrail": 900, "slab": 150, "gap": 100,
        "source": "Harmonised Guidelines 2021 (MoHUA / DEPwD), accessible ramps: values to confirm against the clauses"}


def _checks(slope, width, longest, landing, p):
    def row(cid, value, limit, ok):
        return {"id": cid, "value": value, "limit": limit, "pass": bool(ok), "source": p["source"]}
    return [row("ramp.slope", f"1:{round(1 / slope, 1)}", f"<= 1:{round(1 / p['slope'])}", slope <= p["slope"] + 1e-9),
            row("ramp.width_min", round(width), f">= {p['width_min']}", width >= p["width_min"] - 0.5),
            row("ramp.run_max", round(longest), f"<= {p['run_max']}", longest <= p["run_max"] + 0.5),
            row("ramp.landing", round(landing), f">= {p['landing']}", landing >= p["landing"] - 0.5)]


def plan(rect, rise, width=None, prof=None):
    p = dict(RAMP, **(prof or {}))
    if rise <= 0:
        raise ValueError("a ramp needs a rise above 0 mm")
    x0, y0, x1, y1 = rect
    along_x = (x1 - x0) >= (y1 - y0)
    L, B = ((x1 - x0), (y1 - y0)) if along_x else ((y1 - y0), (x1 - x0))
    w = width or p["width_min"]
    run_total = rise / p["slope"]
    lw = p["landing"]
    n_runs = max(1, math.ceil(run_total / p["run_max"] - 1e-9))
    straight_len = lw + run_total + (n_runs - 1) * lw + lw  # landings at the foot, between runs and at the top
    runs, landings = [], []

    def pt(u, v):  # (along, across) in the rectangle -> plan (x, y)
        return (x0 + u, y0 + v) if along_x else (x0 + v, y0 + u)
    if straight_len <= L + 0.5 and w <= B + 0.5:
        kind, u, z = "straight", lw, 0.0
        landings.append((0, 0, lw, w, 0.0))
        for k in range(n_runs):
            seg = run_total / n_runs
            runs.append({"u0": u, "u1": u + seg, "v0": 0, "v1": w, "z0": z, "z1": z + seg * p["slope"]})
            u, z = u + seg, z + seg * p["slope"]
            landings.append((u, 0, u + lw, w, z))
            u += lw
        longest = run_total / n_runs
    else:  # switchback: up one side, a turning landing at the far end, back down the other side's direction rising
        half = run_total / 2
        n_half = max(1, math.ceil(half / p["run_max"] - 1e-9))
        need_l, need_b = lw + half + (n_half - 1) * lw + lw, 2 * w + p["gap"]
        if need_l > L + 0.5 or need_b > B + 0.5:
            raise ValueError(f"a {round(rise)} mm rise at 1:{round(1 / p['slope'])} needs {round(straight_len)} x {round(w)} mm straight "
                             f"or {round(need_l)} x {round(need_b)} mm as a switchback; the space is {round(L)} x {round(B)} mm")
        kind = "switchback"
        landings.append((0, 0, lw, w, 0.0))
        u, z, seg = lw, 0.0, half / n_half
        for k in range(n_half):
            runs.append({"u0": u, "u1": u + seg, "v0": 0, "v1": w, "z0": z, "z1": z + seg * p["slope"]})
            u, z = u + seg, z + seg * p["slope"]
            if k < n_half - 1:
                landings.append((u, 0, u + lw, w, z))
                u += lw
        landings.append((u, 0, u + lw, 2 * w + p["gap"], z))  # the turning landing across both runs
        for k in range(n_half):  # back towards the start, on the far side
            runs.append({"u0": u, "u1": u - seg, "v0": w + p["gap"], "v1": 2 * w + p["gap"], "z0": z, "z1": z + seg * p["slope"]})
            u, z = u - seg, z + seg * p["slope"]
            if k < n_half - 1:
                landings.append((u - lw, w + p["gap"], u, 2 * w + p["gap"], z))
                u -= lw
        landings.append((u - lw, w + p["gap"], u, 2 * w + p["gap"], z))
        longest = seg
    lay = {"kind": kind, "rise": rise, "slope": p["slope"], "width": w, "runs": runs, "landings": landings, "along_x": along_x,
           "origin": (x0, y0), "profile": p}
    lay["checks"] = _checks(p["slope"], w, longest, lw, p)
    lay["footprint"] = [pt(*q) for q in ((0, 0), (max(max(r["u0"], r["u1"]) for r in runs) + lw, 0),
                                          (max(max(r["u0"], r["u1"]) for r in runs) + lw, max(l[3] for l in landings)),
                                          (0, max(l[3] for l in landings)))]
    return lay


def build(lay, z0=0.0, fin="concrete"):
    """The ramp as a component tree: sloped RCC runs and level landings (closed solids) finished in `fin`, a handrail
    on each side of every run on posts, and the checks."""
    from .cad_house import _rail
    p, (x0, y0), ax = lay["profile"], lay["origin"], lay["along_x"]
    mat, metal = FINISHES.get(fin) or FINISHES["concrete"], FINISHES["black_metal"]
    t = p["slab"]

    def P3(u, v, z):
        return (x0 + u, y0 + v, z0 + z) if ax else (x0 + v, y0 + u, z0 + z)

    def solid(quad_top, thick):  # a closed solid under a planar top quad (u, v, z), `thick` deep
        m = g.Mesh()
        top = [P3(*q) for q in quad_top]
        bot = [P3(q[0], q[1], q[2] - thick) for q in quad_top]
        area = sum(top[i][0] * top[(i + 1) % 4][1] - top[(i + 1) % 4][0] * top[i][1] for i in range(4))
        if area < 0:
            top, bot = top[::-1], bot[::-1]
        m.poly(top)
        m.poly(bot[::-1])
        for i in range(4):
            j = (i + 1) % 4
            m.poly([bot[i], bot[j], top[j], top[i]])
        return m
    kids = []
    for k, r in enumerate(lay["runs"], 1):
        a, b = sorted((r["u0"], r["u1"]))
        za, zb = (r["z0"], r["z1"]) if r["u0"] < r["u1"] else (r["z1"], r["z0"])
        kids.append(P.node(f"Ramp run {k}", [(solid([(a, r["v0"], za), (b, r["v0"], zb), (b, r["v1"], zb), (a, r["v1"], za)], t), False)],
                           role="ramp", material=mat))
        for v in (r["v0"] + 40, r["v1"] - 40):  # a handrail each side on posts at most 1500 apart
            p0, p1 = P3(r["u0"], v, r["z0"] + p["handrail"]), P3(r["u1"], v, r["z1"] + p["handrail"])
            kids.append(P.node("Handrail", [(_rail(p0, p1), False)], role="handrail", material=metal))
            n = max(2, math.ceil(abs(r["u1"] - r["u0"]) / 1500) + 1)
            posts = []
            for i in range(n):
                f = i / (n - 1)
                u, z = r["u0"] + (r["u1"] - r["u0"]) * f, r["z0"] + (r["z1"] - r["z0"]) * f
                c = P3(u, v, z)
                posts.append(g.box(c[0] - 20, c[1] - 20, c[2], c[0] + 20, c[1] + 20, c[2] + p["handrail"] - 50))
            kids.append(P.node("Handrail posts", [(m, False) for m in posts], role="baluster", material=metal))
    for k, (a, v0, b, v1, z) in enumerate(lay["landings"], 1):
        kids.append(P.node(f"Ramp landing {k}", [(solid([(a, v0, z), (b, v0, z), (b, v1, z), (a, v1, z)], t), False)], role="ramp", material=mat))
    run_m = sum(abs(r["u1"] - r["u0"]) for r in lay["runs"]) / 1000
    info = {"kind": lay["kind"], "rise_mm": round(lay["rise"]), "slope": f"1:{round(1 / lay['slope'])}", "width_mm": round(lay["width"]),
            "runs": len(lay["runs"]), "landings": len(lay["landings"]), "checks": {c["id"]: c["pass"] for c in lay["checks"]}, "rules": lay["checks"]}
    tree = P.node("Ramp", children=kids, role="ramp",
                  bom=[{"type": "item", "item": f"RCC ramp {round(lay['width'])} mm wide at {info['slope']}, anti-skid finish", "qty": round(run_m, 2),
                        "unit": "m", "basis": "modelled"},
                       {"type": "item", "item": "Handrail 50 x 50 mm steel, both sides", "qty": round(2 * math.hypot(run_m, lay["rise"] / 1000), 2),
                        "unit": "m", "basis": "modelled"}])
    return tree, info
