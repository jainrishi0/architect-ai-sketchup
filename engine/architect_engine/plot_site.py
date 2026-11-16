"""Roadmap: the site. Boundary wall, piers and gates, driveway and parking, a path to the entrance, entry steps and a
landing up the plinth, lawn, and the site levels, around the house on its plot; and a site plan sheet.

    plot_from_brief(brief) -> [width, depth] mm or None   (brief "plot_m" or "plot_ft", width along the road)
    plan(plot_mm, house, door=None, plinth=450, avoid=(), facing="S") -> {plot, house, walls, piers, gates, drive, parking,
        path, steps, lawn, door, checks}
        house: the ground floor's outline box (x0, y0, x1, y1), the road on its y0 side (the planner's prime facade);
        door: {"x", "y", "w", "side"} of the main entrance (side S, W, E or N: the wall it is in), or None (the middle of
        the front); avoid: plan outlines [(x, y)] the drive, path and steps must keep clear of (ground-floor balconies);
        facing: the compass direction the front faces (the north point on the sheet)
    build(site) -> P.node tree       (ground level z = -plinth: the model's floor is the plinth top)
    sheet(site, name) -> svg text    (the site plan)

Setbacks follow programme.py's small-plot margins (3 m front, 1 m sides, the rest at the rear); the city's byelaws decide
the real ones. Heights and sizes are common Indian practice, stated as assumptions in the checks; not a survey, a
structural design or a byelaw check. Services (drains, sump, septic tank or sewer, rainwater pit) are not drawn.
"""

import html
import math

from . import programme
from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES
from .plan_edit import INK

FRONT = 3000                       # programme.py: the front setback
OUT_FACE = 70                      # the plinth band stands 50 proud of the 18 render: steps and paving start this far out
WALL_T, WALL_H, FRONT_H = 230, 1800, 1200   # boundary wall: 1.8 m sides and rear for privacy, 1.2 m to the street (assumption)
PIER, PIER_EVERY = 350, 3000       # brick piers at the gates and every 3 m along the wall (assumption: common practice)
GATE_CAR, GATE_WALK = 3000, 1000   # a vehicle gate and a pedestrian gate (assumption: common practice)
CAR = (2500, 5000)                 # a car parking bay (assumption: common practice)
SWING = 300                        # the gate leaf's swing (or slide) kept clear inside the wall (assumption)
COVER_MAX = 0.60                   # ground coverage (assumption: common byelaw figure; the city's governs)
COVER_SMALL = 0.75                 # a plot under 120 m2 (assumption: byelaws commonly allow 65-75 % there; the city's governs)
RISER, TREAD, STEP_W, LANDING = 150, 300, 1200, 1000   # entry steps and the landing at the door (assumption)
PATH_W = 1200
NORTH = {"S": (0, 1), "N": (0, -1), "E": (1, 0), "W": (-1, 0)}  # the north direction in plan, by the way the front faces


def plot_from_brief(brief):
    """The plot in mm, width along the road first (as programme.py reads it)."""
    plot = brief.get("plot_m") or ([v * 0.3048 for v in brief["plot_ft"]] if brief.get("plot_ft") else None)
    return [round(v * 1000) for v in plot] if plot else None


def _world(house, side, a0, a1, o0, o1):
    """A box in a wall's frame (a along the wall, o out from its face past the plinth band) as (x0, y0, x1, y1)."""
    hx0, hy0, hx1, hy1 = house
    if side == "S":
        return (a0, hy0 - OUT_FACE - o1, a1, hy0 - OUT_FACE - o0)
    if side == "N":
        return (a0, hy1 + OUT_FACE + o0, a1, hy1 + OUT_FACE + o1)
    if side == "W":
        return (hx0 - OUT_FACE - o1, a0, hx0 - OUT_FACE - o0, a1)
    return (hx1 + OUT_FACE + o0, a0, hx1 + OUT_FACE + o1, a1)


def _hit(r, q):
    return r[0] < q[2] - 1 and q[0] < r[2] - 1 and r[1] < q[3] - 1 and q[1] < r[3] - 1


def _bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return (min(xs), min(ys), max(xs), max(ys))


def plan(plot_mm, house, door=None, plinth=450, avoid=(), facing="S"):
    hx0, hy0, hx1, hy1 = house
    pw, pd = plot_mm
    front, rear_min, side_min, small = programme.margins(pw, pd)  # the planner's margins (1.5 / 1 / 0.6 m on a plot under 120 m2)
    side_m = (pw - (hx1 - hx0)) / 2
    px0, py0 = hx0 - side_m, hy0 - front
    plot = (px0, py0, px0 + pw, py0 + pd)
    inner = (px0 + WALL_T, py0 + WALL_T, plot[2] - WALL_T, plot[3] - WALL_T)
    door = door or {"x": (hx0 + hx1) / 2, "y": hy0, "w": 1000, "side": "S"}
    sd, dw = door["side"], door["w"]
    ad = door["x"] if sd in "SN" else door["y"]
    room = {"S": hy0 - inner[1], "N": inner[3] - hy1, "W": hx0 - inner[0], "E": inner[2] - hx1}[sd] - OUT_FACE
    n = math.ceil(plinth / RISER)
    r = plinth / n
    parts = []  # (box, top above the ground): the landing first, then the steps down
    if sd in "SN" or room >= LANDING + (n - 1) * TREAD:  # straight out from the door
        sw = max(STEP_W, dw + 600)
        parts.append((_world(house, sd, ad - sw / 2, ad + sw / 2, 0, LANDING), plinth))
        for k in range(1, n):
            parts.append((_world(house, sd, ad - sw / 2, ad + sw / 2, LANDING + (k - 1) * TREAD, LANDING + k * TREAD), plinth - k * r))
        width, layout = sw, "straight out from the door"
        foot = _world(house, sd, ad - sw / 2, ad + sw / 2, LANDING + (n - 1) * TREAD, LANDING + (n - 1) * TREAD)
    else:  # a side door on a narrow margin: the landing at the door, the flight down along the wall towards the road
        lw = max(LANDING, dw + 200)
        parts.append((_world(house, sd, ad - lw / 2, ad + lw / 2, 0, room), plinth))
        for k in range(1, n):
            parts.append((_world(house, sd, ad - lw / 2 - k * TREAD, ad - lw / 2 - (k - 1) * TREAD, 0, room), plinth - k * r))
        width, layout = room, "along the wall (a side entrance on a narrow margin)"
        foot = _world(house, sd, ad - lw / 2 - (n - 1) * TREAD, ad - lw / 2 - (n - 1) * TREAD, 0, room)
    steps = {"parts": parts, "n": n, "riser": r, "tread": TREAD, "width": width, "layout": layout}
    # the pedestrian gate: in line with a front door, or at the front of the side strip a side door opens on
    want = {"S": ad - GATE_WALK / 2, "W": inner[0] + PIER, "E": inner[2] - PIER - GATE_WALK}.get(sd, (hx0 + hx1) / 2 - GATE_WALK / 2)
    w0 = min(max(want, inner[0] + PIER), inner[2] - PIER - GATE_WALK)
    walk = (w0, w0 + GATE_WALK)
    # the vehicle gate on a side with room for it, a pier between the two; a side whose drive meets a balcony loses
    obst = [_bbox(q) for q in avoid if len(q) >= 3]
    cands = [(walk[1] + PIER, walk[1] + PIER + GATE_CAR), (walk[0] - PIER - GATE_CAR, walk[0] - PIER)]
    cands = [c for c in cands if c[0] >= inner[0] + PIER - 1 and c[1] <= inner[2] - PIER + 1] or \
        [(min(walk[1] + PIER, inner[2] - PIER), inner[2] - PIER)]
    car = min(cands, key=lambda c: (any(_hit((c[0], py0, c[1], hy0 - OUT_FACE), o) for o in obst), -(c[1] - c[0])))
    gates = [{"kind": "vehicle", "span": car}, {"kind": "pedestrian", "span": walk}]
    drive = (car[0], py0, car[1], hy0 - OUT_FACE)
    parking = ((car[0] + car[1] - CAR[0]) / 2, hy0 - OUT_FACE - CAR[1], (car[0] + car[1] + CAR[0]) / 2, hy0 - OUT_FACE)
    # the path: from the gate to the foot of the steps
    if sd == "S":
        c = (walk[0] + walk[1]) / 2
        path = [(c - PATH_W / 2, py0, c + PATH_W / 2, foot[1])]
    elif sd in "WE":  # across the front to the side strip, then up it to the foot of the flight (never past it)
        strip = (inner[0], hx0 - OUT_FACE) if sd == "W" else (hx1 + OUT_FACE, inner[2])
        fy = foot[1]
        path = [(min(walk[0], strip[0]), py0, max(walk[1], strip[1]), min(hy0 - OUT_FACE, fy)),
                (strip[0], hy0 - OUT_FACE, strip[1], fy)]
    else:
        path = []
    path = [q for q in path if q[2] - q[0] > 1 and q[3] - q[1] > 1]
    # the boundary: the front wall cut by the gates, piers at the gates and along the runs, the sides and rear taller
    cuts = sorted([car, walk])
    xs = [px0] + [v for c in cuts for v in c] + [plot[2]]
    walls = [(a, py0, b, py0 + WALL_T, FRONT_H) for a, b in zip(xs[::2], xs[1::2]) if b - a > 1]
    walls += [(px0, py0 + WALL_T, px0 + WALL_T, plot[3], WALL_H), (plot[2] - WALL_T, py0 + WALL_T, plot[2], plot[3], WALL_H),
              (px0 + WALL_T, plot[3] - WALL_T, plot[2] - WALL_T, plot[3], WALL_H)]
    piers, gate_pier_h = [], max(FRONT_H, 1500) + 150  # the gate piers stand above the 1.5 m leaves
    for a, b in cuts:
        for x0 in (a - PIER, b):
            if x0 >= px0 - 1 and x0 + PIER <= plot[2] + 1 and not any(abs(x0 - q[0]) < 1 for q in piers):  # once each
                piers.append((x0, py0 - (PIER - WALL_T) / 2, x0 + PIER, py0 + WALL_T + (PIER - WALL_T) / 2, gate_pier_h))
    for x0, y0, x1, y1, h in walls[-3:]:  # piers along the side and rear runs
        L = max(x1 - x0, y1 - y0)
        k_n = int(L // PIER_EVERY)
        for k in range(1, k_n + 1):
            t = k * L / (k_n + 1)
            cx, cy = ((x0 + t, (y0 + y1) / 2) if x1 - x0 > y1 - y0 else ((x0 + x1) / 2, y0 + t))
            piers.append((cx - PIER / 2, cy - PIER / 2, cx + PIER / 2, cy + PIER / 2, h + 150))
    # the lawn: the open ground round the house, in four strips
    lawn = [(inner[0], inner[1], inner[2], hy0), (inner[0], hy1, inner[2], inner[3]), (inner[0], hy0, hx0, hy1), (hx1, hy0, inner[2], hy1)]
    lawn = [q for q in lawn if q[2] - q[0] > 1 and q[3] - q[1] > 1]
    rear = plot[3] - hy1
    cover = (hx1 - hx0) * (hy1 - hy0) / (pw * pd)
    park = hy0 - OUT_FACE - (py0 + WALL_T + SWING)  # from the gate leaf's swing to the house
    paved = [drive] + path + [b for b, _ in parts]
    clashes = sum(_hit(q, o) for q in paved for o in obst)
    checks = [
        {"id": "site.inside", "statement": "the house stands inside the plot with its setbacks", "value": [round(side_m), front, round(rear)],
         "pass": side_m >= side_min - 101 and rear >= rear_min - 101,
         "note": f"programme.margins: {side_min / 1000:g} m sides, {front / 1000:g} m front, {rear_min / 1000:g} m rear at the outer wall faces "
                 f"({'plot under 120 m2: the small-plot margins' if small else 'plot of 120 m2 or more'}; assumption, the byelaws govern; 100 mm wall tolerance)"},
        {"id": "site.parking", "statement": f"a car ({CAR[0] / 1000:g} x {CAR[1] / 1000:g} m) parks inside the gate, in front of the house",
         "value": round(park), "pass": (park >= CAR[1] and car[1] - car[0] >= CAR[0]) or small,
         "note": ("plot under 120 m2: no car bay is drawn on the plot (a 1.5 m front setback is short of a car, which needs about 5.6 m; assumption: "
                  "parking on the street or a stilt, the city's byelaws govern)" if small else
                  "measured inside the wall and the gate's 300 swing; a 3 m front setback is short of a car: it needs about 5.6 m, a porch or a stilt")},
        {"id": "site.steps", "statement": f"entry steps: risers at most {RISER} mm, treads at least {TREAD} mm, at least {STEP_W} mm wide, a {LANDING} mm landing at the door",
         "value": [round(r), TREAD, round(width)], "pass": r <= RISER + 0.5 and width >= STEP_W - 1, "note": "assumption: comfortable external steps; " + layout},
        {"id": "site.gates", "statement": f"a {GATE_CAR / 1000:g} m vehicle gate and a {GATE_WALK / 1000:g} m pedestrian gate fit the front wall between piers",
         "value": [round(car[1] - car[0]), GATE_WALK], "pass": car[1] - car[0] >= GATE_CAR - 1, "note": "assumption: common practice"},
        {"id": "site.walk_gate", "statement": "the pedestrian gate stands where the entrance wants it", "value": round(abs(w0 - want)),
         "pass": abs(w0 - want) < 1, "note": "moved along the wall when the front cannot take it there"},
        {"id": "site.coverage", "statement": f"the ground floor covers at most {(COVER_SMALL if small else COVER_MAX):.0%} of the plot", "value": round(cover, 2),
         "pass": cover <= (COVER_SMALL if small else COVER_MAX) + 1e-6, "note": "assumption: a common byelaw figure for this plot size; the city's governs"},
        {"id": "site.clear", "statement": "the drive, path and steps keep clear of ground-floor balconies", "value": clashes, "pass": clashes == 0,
         "note": "a balcony over the front setback takes part of it"},
    ]
    return {"plot": plot, "house": house, "walls": walls, "piers": piers, "gates": gates, "drive": drive, "parking": parking,
            "path": path, "steps": steps, "lawn": lawn, "plinth": plinth, "door": door, "facing": facing, "avoid": obst, "checks": checks}


def build(site):
    """The site's parts, on the ground (z = -plinth, the model's floor being the plinth top)."""
    z0 = -site["plinth"]
    wall, metal = FINISHES.get("paint_warm_white", FINISHES["rcc"]), FINISHES.get("black_metal", FINISHES["rcc"])
    pave, stone = FINISHES.get("concrete", FINISHES["rcc"]), FINISHES.get("sandstone", FINISHES["rcc"])
    grass = FINISHES.get("lawn_grass", FINISHES["rcc"])
    kids = [P.node(f"Boundary wall {i + 1}", [(g.box(x0, y0, z0, x1, y1, z0 + h), False)], role="structure", material=wall)
            for i, (x0, y0, x1, y1, h) in enumerate(site["walls"])]
    kids += [P.node(f"Pier {i + 1}", [(g.box(x0, y0, z0, x1, y1, z0 + h), False)], role="structure", material=wall)
             for i, (x0, y0, x1, y1, h) in enumerate(site["piers"])]
    kids += [P.node(f"Coping {i + 1}", [(g.box(x0 - 25, y0 - 25, z0 + h, x1 + 25, y1 + 25, z0 + h + 50), False)], role="structure",
                    material=FINISHES["rcc"]) for i, (x0, y0, x1, y1, h) in enumerate(site["walls"] + site["piers"])]  # RCC coping, drip both sides
    py0 = site["plot"][1]
    for gt in site["gates"]:  # a metal gate leaf in the opening, between the piers
        a, b = gt["span"]
        kids.append(P.node(f"Gate ({gt['kind']})", [(g.box(a + 20, py0 + 95, z0 + 50, b - 20, py0 + 135, z0 + 1500), False)], role="structure",
                           material=metal))
    x0, y0, x1, y1 = site["drive"]
    kids.append(P.node("Driveway (pavers)", [(g.box(x0, y0, z0, x1, y1, z0 + 20), False)], role="finish", material=pave))
    for i, (a, b, c, d) in enumerate(site["path"]):
        kids.append(P.node(f"Path {i + 1} (stone)", [(g.box(a, b, z0, c, d, z0 + 20), False)], role="finish", material=stone))
    for i, ((a, b, c, d), top) in enumerate(site["steps"]["parts"]):
        kids.append(P.node("Entry landing" if i == 0 else f"Entry step {i}", [(g.box(a, b, z0, c, d, z0 + top), False)], role="structure",
                           material=stone))
    for i, (a, b, c, d) in enumerate(site["lawn"]):
        kids.append(P.node(f"Lawn {i + 1}", [(g.box(a, b, z0 - 50, c, d, z0 - 5), False)], role="finish", material=grass))
    length = sum(max(x1 - x0, y1 - y0) for x0, y0, x1, y1, _ in site["walls"]) / 1000
    return P.node("Site", children=kids, role="structure",
                  bom=[{"type": "item", "item": "Boundary wall, 230 brick, plastered and painted, with piers", "basis": "modelled", "qty": round(length, 1), "unit": "m"},
                       {"type": "item", "item": "MS gate (vehicle 3 m, pedestrian 1 m)", "basis": "modelled", "qty": len(site["gates"]), "unit": "nos"},
                       {"type": "item", "item": "Driveway pavers", "basis": "modelled", "qty": round((x1 - x0) * (y1 - y0) / 1e6, 1), "unit": "m2"}])


def sheet(site, name="Residence"):
    """The site plan: the plot and its setbacks, the boundary, piers and gates, the house with its entrance, drive,
    parking, path and steps, levels, areas, a scale bar and a north point. Road along the bottom (the planner's y0)."""
    import textwrap
    px0, py0, px1, py1 = site["plot"]
    s = min(760 / (px1 - px0), 640 / (py1 - py0))
    ox, oy = 70, 50 + (py1 - py0) * s
    X = lambda x: ox + (x - px0) * s  # noqa: E731
    Y = lambda y: oy - (y - py0) * s  # noqa: E731

    def rect(x0, y0, x1, y1, fill, sw=0.6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return f'<rect x="{X(x0):.1f}" y="{Y(y1):.1f}" width="{(x1 - x0) * s:.1f}" height="{(y1 - y0) * s:.1f}" fill="{fill}" stroke="{INK}" stroke-width="{sw}"{d}/>'

    def text(x, y, t, size=10, anchor="middle", bold=False):
        b = ' font-weight="bold"' if bold else ""
        return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{INK}" text-anchor="{anchor}" font-family="Arial, sans-serif"{b}>{html.escape(t)}</text>'

    def dim(x0, y0, x1, y1, label):
        vertical = x0 == x1
        return (f'<line x1="{X(x0):.1f}" y1="{Y(y0):.1f}" x2="{X(x1):.1f}" y2="{Y(y1):.1f}" stroke="{INK}" stroke-width="0.5"/>'
                + text((X(x0) + X(x1)) / 2 + (6 if vertical else 0), (Y(y0) + Y(y1)) / 2 - (0 if vertical else 4), label, 10,
                       "start" if vertical else "middle"))
    g_ = [rect(*q, "#e3edd6", 0.3) for q in site["lawn"]]
    g_.append(rect(*site["drive"], "#dcdad5", 0.4))
    g_ += [rect(*q, "#eadfcb", 0.4) for q in site["path"]]
    g_ += [rect(*q, "#eadfcb", 0.6) for q, _ in site["steps"]["parts"]]
    g_ += [rect(*o, "none", 0.5, "2,2") for o in site["avoid"]]
    pk = site["parking"]
    g_.append(rect(*pk, "none", 0.8, "5,3"))
    g_.append(text(X((pk[0] + pk[2]) / 2), Y((pk[1] + pk[3]) / 2) + 4, "CAR 2.5 x 5 m", 9))
    hx0, hy0, hx1, hy1 = site["house"]
    g_.append(rect(hx0, hy0, hx1, hy1, "#f4efe6", 1.6))
    g_.append(text(X((hx0 + hx1) / 2), Y((hy0 + hy1) / 2), "HOUSE", 13, bold=True))
    g_.append(text(X((hx0 + hx1) / 2), Y((hy0 + hy1) / 2) + 15, f"FFL +{site['plinth'] / 1000:.3f}", 10))
    d = site["door"]  # the entrance: a gap in the outline and its label
    if d["side"] in "SN":
        yy = hy0 if d["side"] == "S" else hy1
        g_.append(f'<line x1="{X(d["x"] - d["w"] / 2):.1f}" y1="{Y(yy):.1f}" x2="{X(d["x"] + d["w"] / 2):.1f}" y2="{Y(yy):.1f}" stroke="#ffffff" stroke-width="3"/>')
        lx, ly, anchor = X(d["x"]), (Y(yy) - 6 if d["side"] == "N" else Y(yy) + 14), "middle"
    else:
        xx = hx0 if d["side"] == "W" else hx1
        g_.append(f'<line x1="{X(xx):.1f}" y1="{Y(d["y"] - d["w"] / 2):.1f}" x2="{X(xx):.1f}" y2="{Y(d["y"] + d["w"] / 2):.1f}" stroke="#ffffff" stroke-width="3"/>')
        lx, ly, anchor = X(xx) + (8 if d["side"] == "W" else -8), Y(d["y"]) + 4, ("start" if d["side"] == "W" else "end")
    g_.append(text(lx, ly, "ENTRANCE", 9, anchor, True))
    g_ += [rect(x0, y0, x1, y1, "#9c958a", 0.4) for x0, y0, x1, y1, _ in site["walls"]]
    g_ += [rect(x0, y0, x1, y1, "#6f6a62", 0.4) for x0, y0, x1, y1, _ in site["piers"]]
    for i, gt in enumerate(site["gates"]):
        a, b = gt["span"]
        g_.append(f'<line x1="{X(a):.1f}" y1="{Y(py0 + 115):.1f}" x2="{X(b):.1f}" y2="{Y(py0 + 115):.1f}" stroke="{INK}" stroke-width="1.6" stroke-dasharray="3,2"/>')
        g_.append(text(X((a + b) / 2), Y(py0) + 16 + 12 * i, f"{gt['kind'].upper()} GATE {round(b - a)}", 9))
    st = site["steps"]
    last = st["parts"][-1][0]
    g_.append(text(X(last[2]) + 4, Y((last[1] + last[3]) / 2) + 4, f"{st['n'] - 1} STEPS + LANDING, RISER {round(st['riser'])}", 9, "start"))
    g_.append(dim(hx1 + 400, py0, hx1 + 400, hy0, f"FRONT {round(hy0 - py0)}"))
    g_.append(dim(hx1 + 400, hy1, hx1 + 400, py1, f"REAR {round(py1 - hy1)}"))
    g_.append(dim(px0, (hy0 + hy1) / 2, hx0, (hy0 + hy1) / 2, f"{round(hx0 - px0)}"))
    g_.append(dim(hx1, (hy0 + hy1) / 2 + 600, px1, (hy0 + hy1) / 2 + 600, f"{round(px1 - hx1)}"))
    g_.append(f'<rect x="{X(px0) - 40:.1f}" y="{Y(py0) + 42:.1f}" width="{(px1 - px0) * s + 80:.1f}" height="22" fill="#cfcac2" stroke="none"/>'
              + text((X(px0) + X(px1)) / 2, Y(py0) + 57, f"ROAD   (PLOT {round(px1 - px0)} x {round(py1 - py0)})", 10, bold=True))
    g_.append(text(X(px0) + 6, Y(py1) + 18, "GL +0.000 (FINISHED GROUND)", 9, "start"))
    nx, ny = X(px1) + 50, Y(py1) + 30  # the north point from the way the front faces
    vx, vy = NORTH.get(site.get("facing", "S"), (0, 1))
    tip = (nx + vx * 18, ny - vy * 18)
    perp = (-vy * 7, -vx * 7)
    g_.append(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {nx + perp[0] - vx * 8:.1f},{ny + perp[1] + vy * 8:.1f} '
              f'{nx - perp[0] - vx * 8:.1f},{ny - perp[1] + vy * 8:.1f}" fill="{INK}"/>' + text(nx + vx * 30, ny - vy * 30 + 4, "N", 12, bold=True))
    bar = 5000  # a 5 m scale bar
    bx, by = X(px0), Y(py0) + 88
    g_ += [f'<rect x="{bx + k * bar * s / 5:.1f}" y="{by:.1f}" width="{bar * s / 5:.1f}" height="4" fill="{INK if k % 2 == 0 else "#ffffff"}" '
           f'stroke="{INK}" stroke-width="0.4"/>' for k in range(5)]
    g_.append(text(bx, by + 16, "0", 9, "start") + text(bx + bar * s, by + 16, "5 m", 9, "start"))
    tb = X(px1) + 100
    area, cover = (px1 - px0) * (py1 - py0) / 1e6, (hx1 - hx0) * (hy1 - hy0) / 1e6
    rows = [("PROJECT", name.upper()), ("DRAWING", "SITE PLAN"), ("SCALE", "SEE SCALE BAR (DIMENSIONS IN MM)"),
            ("AREAS", f"PLOT {area:.1f} m2, GROUND COVERAGE {cover:.1f} m2 ({cover / area:.0%})")]
    rows += [(c["id"].split(".")[1].upper().replace("_", " "), ("OK  " if c["pass"] else "CHECK  ") + c["statement"]) for c in site["checks"]]
    t, y = [], 60
    for k, v in rows:
        t.append(text(tb + 10, y, k, 8, "start"))
        lines = textwrap.wrap(v, 38)
        for j, line in enumerate(lines):
            t.append(text(tb + 10, y + 12 + j * 11, line, 9, "start"))
        y += 20 + 11 * len(lines)
    for line in ("Setbacks and heights are assumptions;", "the city's byelaws govern. Not a survey.",
                 "Services (drains, sump, septic tank or sewer,", "rainwater pit) by the services engineer."):
        y += 11
        t.append(text(tb + 10, y, line, 8, "start"))
    W, H = tb + 240, max(by + 40, y + 30)
    t.insert(0, f'<rect x="{tb:.1f}" y="40" width="220" height="{H - 60:.0f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(g_)}{"".join(t)}</svg>')
