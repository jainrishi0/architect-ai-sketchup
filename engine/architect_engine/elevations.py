"""Roadmap: exterior elevations and a building section drawn from the planner's floor plans.

    building_sheet(floors, name="Residence") -> svg text
        floors: [Plan, ...] bottom up, stacked on the same footprint (a flat is one floor; a G+1 two).

The four facades (south = the prime facade the planner calls y = 0) with every window and outside door at its sill and
head, the rainwater down pipes (drainage.plan), balcony rails, columns where they meet the facade, floor levels and dimension chains; and a cross-section through
the middle of the plan: slabs, the walls it cuts, the rooms it passes through, the stair if it cuts one.

Heights are the engine's standards (450 plinth, 3000 floor to floor, 150 slab, 1000 parapet), not a structural design.
"""

import html

from .plan_edit import INK, LINE

PLINTH, STOREY, SLAB, PARAPET = 450, 3000, 150, 1000
SKY, WALL_F, GLASS = "#ffffff", "#efe8dc", "#cfdbe1"


def _side_of(p, x, y):
    return "S" if y == 0 else "N" if y == p.D else "W" if x == 0 else "E" if x == p.W else None


def _along(p, side, x, y):
    """Distance along the facade, left to right as you face it from outside."""
    return {"S": x, "N": p.W - x, "E": y, "W": p.D - y}[side]


def _facade(floors, side, ox, oy, s, title, roof=None):
    """One elevation: outline, plinth, floor bands, openings, rails; oy is the ground line."""
    p = floors[0]
    L = p.W if side in "SN" else p.D
    eave = PLINTH + STOREY * len(floors)
    top = eave + (0 if roof else PARAPET)
    X = lambda u: ox + u * s  # noqa: E731
    Y = lambda z: oy - z * s  # noqa: E731
    g = [f'<rect x="{X(0):.1f}" y="{Y(top):.1f}" width="{L * s:.1f}" height="{(top - PLINTH) * s:.1f}" fill="{WALL_F}" stroke="{INK}" stroke-width="1.1"/>',
         f'<rect x="{X(0):.1f}" y="{Y(PLINTH):.1f}" width="{L * s:.1f}" height="{PLINTH * s:.1f}" fill="#d9cfbf" stroke="{INK}" stroke-width="0.8"/>',
         f'<line x1="{X(-800):.1f}" y1="{Y(0):.1f}" x2="{X(L + 800):.1f}" y2="{Y(0):.1f}" stroke="{INK}" stroke-width="1.6"/>']
    for i, f in enumerate(floors):
        ffl = PLINTH + i * STOREY
        if i:  # the slab band between floors
            g.append(f'<rect x="{X(0):.1f}" y="{Y(ffl):.1f}" width="{L * s:.1f}" height="{SLAB * s:.1f}" fill="#e2d8c8" stroke="{LINE}" stroke-width="0.4"/>')
        for w in f.windows:
            r, x, y, wd, sill, head = w[:6]
            if _side_of(f, x, y) != side:
                continue
            u = _along(f, side, x, y)
            z0, z1 = ffl + sill, ffl + head
            g.append(f'<rect x="{X(u - wd / 2):.1f}" y="{Y(z1):.1f}" width="{wd * s:.1f}" height="{(z1 - z0) * s:.1f}" fill="{GLASS}" stroke="{INK}" stroke-width="0.7"/>'
                     f'<line x1="{X(u):.1f}" y1="{Y(z1):.1f}" x2="{X(u):.1f}" y2="{Y(z0):.1f}" stroke="{INK}" stroke-width="0.35"/>')
            if sill > 300:  # a sill projection
                g.append(f'<rect x="{X(u - wd / 2 - 75):.1f}" y="{Y(z0):.1f}" width="{(wd + 150) * s:.1f}" height="{60 * s:.1f}" fill="#d9cfbf" stroke="{INK}" stroke-width="0.4"/>')
        for d in f.doors:
            if "OUT" not in d[1:3]:
                continue
            x, y, wd = d[3], d[4], d[5]
            if _side_of(f, x, y) != side:
                continue
            u = _along(f, side, x, y)
            g.append(f'<rect x="{X(u - wd / 2):.1f}" y="{Y(ffl + 2100):.1f}" width="{wd * s:.1f}" height="{2100 * s:.1f}" fill="#b99a7b" stroke="{INK}" stroke-width="0.8"/>')
        for r, sd, a, b, depth in f.balconies:
            if sd != side:
                continue
            u0, u1 = sorted((_along(f, side, a, 0 if side == "S" else f.D), _along(f, side, b, 0 if side == "S" else f.D)))
            g.append(f'<rect x="{X(u0):.1f}" y="{Y(ffl + 1050):.1f}" width="{(u1 - u0) * s:.1f}" height="{1050 * s:.1f}" fill="none" stroke="{INK}" stroke-width="0.7"/>'
                     + "".join(f'<line x1="{X(v):.1f}" y1="{Y(ffl + 1050):.1f}" x2="{X(v):.1f}" y2="{Y(ffl):.1f}" stroke="{INK}" stroke-width="0.3"/>'
                               for v in range(int(u0) + 120, int(u1), 120)))
        if i == len(floors) - 1 and roof:  # the sloped roof's silhouette: tiles hatched along the slope
            from .roofs import outline
            pts = " ".join(f"{X(u):.1f},{Y(eave + h):.1f}" for u, h in outline(roof, side))
            g.append(f'<polygon points="{pts}" fill="{"#dcd8d0" if roof["kind"] == "barrel" else "#c98b6b"}" stroke="{INK}" stroke-width="1"/>')
            crown = eave + roof["rise"] + (100 if roof["kind"] == "barrel" else 0)
            g.append(f'<line x1="{X(L + 150):.1f}" y1="{Y(crown):.1f}" x2="{X(L + 900):.1f}" y2="{Y(crown):.1f}" stroke="{INK}" stroke-width="0.5"/>'
                     f'<text x="{X(L + 950):.1f}" y="{Y(crown) + 2:.1f}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">'
                     f'{"CROWN" if roof["kind"] == "barrel" else "RIDGE"} +{crown / 1000:.3f}</text>')
        elif i == len(floors) - 1:  # the parapet coping
            g.append(f'<rect x="{X(-50):.1f}" y="{Y(top):.1f}" width="{(L + 100) * s:.1f}" height="{80 * s:.1f}" fill="#d9cfbf" stroke="{INK}" stroke-width="0.6"/>')
    for x, y in p.columns:  # columns standing on the facade, as pilasters
        if _side_of(p, x, y) == side:
            u = _along(p, side, x, y)
            g.append(f'<line x1="{X(u):.1f}" y1="{Y(top - PARAPET):.1f}" x2="{X(u):.1f}" y2="{Y(PLINTH):.1f}" stroke="{LINE}" stroke-width="0.6" stroke-dasharray="4,2"/>')
    from .drainage import plan as drain, clear, PIPE  # the down pipes on this face: from the scupper or the gutter to the ground
    rect = [(0, 0), (p.W, 0), (p.W, p.D), (0, p.D)]
    avoid = []  # the chajjas as cad_house builds them (window width + 300, 600 out) and the balconies: pipes slide off them
    for f in floors:
        for w in f.windows:
            sd, hw = _side_of(f, w[1], w[2]), w[3] / 2 + 150
            if sd:
                dx, dy = {"S": (0, -1), "N": (0, 1), "W": (-1, 0), "E": (1, 0)}[sd]
                ax, ay = (1, 0) if sd in "SN" else (0, 1)
                avoid.append([(w[1] + ax * a + dx * b, w[2] + ay * a + dy * b) for a, b in ((-hw, 0), (hw, 0), (hw, 620), (-hw, 620))])
        for r, sd, a, b, depth in f.balconies:
            y = 0 if sd == "S" else f.D if sd == "N" else None
            x = 0 if sd == "W" else f.W if sd == "E" else None
            out = -1 if sd in "SW" else 1
            avoid.append([(a, y), (b, y), (b, y + out * depth), (a, y + out * depth)] if y is not None else
                         [(x, a), (x, b), (x + out * depth, b), (x + out * depth, a)])
    for x, y, sd in clear(drain(rect, roof), avoid, rect)["outlets"]:
        if sd != side:
            continue
        u = _along(p, side, x, y)
        g.append(f'<rect x="{X(u - PIPE / 2):.1f}" y="{Y(eave):.1f}" width="{PIPE * s:.1f}" height="{eave * s:.1f}" fill="#f4f4f2" stroke="{INK}" stroke-width="0.5"/>'
                 f'<rect x="{X(u - PIPE):.1f}" y="{Y(150):.1f}" width="{PIPE * 2 * s:.1f}" height="{150 * s:.1f}" fill="#f4f4f2" stroke="{INK}" stroke-width="0.5"/>')
    # levels and the overall dimension
    for i in range(len(floors) + 1):
        z = PLINTH + i * STOREY
        lab = "FFL" if i < len(floors) else "TOS"
        g.append(f'<line x1="{X(L + 150):.1f}" y1="{Y(z):.1f}" x2="{X(L + 900):.1f}" y2="{Y(z):.1f}" stroke="{INK}" stroke-width="0.5"/>'
                 f'<text x="{X(L + 950):.1f}" y="{Y(z) + 2:.1f}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">{lab} +{z / 1000:.3f}</text>')
    g.append(f'<line x1="{X(0):.1f}" y1="{Y(-700):.1f}" x2="{X(L):.1f}" y2="{Y(-700):.1f}" stroke="{INK}" stroke-width="0.5"/>'
             f'<text x="{X(L / 2):.1f}" y="{Y(-700) - 3:.1f}" font-size="6.5" fill="{INK}" text-anchor="middle" font-family="Arial, sans-serif">{L}</text>'
             f'<text x="{X(0):.1f}" y="{Y(-1700):.1f}" font-size="8" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">{html.escape(title)}</text>')
    return "".join(g), L


def _section(floors, ox, oy, s, title):
    """A cross-section along y = D / 2, looking north: slabs, the walls it cuts (poche), rooms named."""
    p = floors[0]
    cy = p.D / 2
    X = lambda u: ox + u * s  # noqa: E731
    Y = lambda z: oy - z * s  # noqa: E731
    top = PLINTH + STOREY * len(floors) + PARAPET
    g = [f'<line x1="{X(-800):.1f}" y1="{Y(0):.1f}" x2="{X(p.W + 800):.1f}" y2="{Y(0):.1f}" stroke="{INK}" stroke-width="1.6"/>',
         f'<rect x="{X(0):.1f}" y="{Y(PLINTH):.1f}" width="{p.W * s:.1f}" height="{PLINTH * s:.1f}" fill="#d9cfbf" stroke="{INK}" stroke-width="0.6"/>']
    for i, f in enumerate(floors):
        ffl = PLINTH + i * STOREY
        cut = sorted((f.rect(r)[0], f.rect(r)[2], r) for r in f.rooms if f.rect(r)[1] < cy < f.rect(r)[3])
        walls = sorted({x for a, b, _ in cut for x in (a, b)})
        for x in walls:  # the walls cut, full storey height under the slab
            t = 230 if x in (0, f.W) else 150
            g.append(f'<rect x="{X(x - t / 2):.1f}" y="{Y(ffl + STOREY - SLAB):.1f}" width="{t * s:.1f}" height="{(STOREY - SLAB) * s:.1f}" fill="{INK}"/>')
        g.append(f'<rect x="{X(0):.1f}" y="{Y(ffl + STOREY):.1f}" width="{f.W * s:.1f}" height="{SLAB * s:.1f}" fill="{INK}"/>')  # the slab over
        for a, b, r in cut:
            if f.kind(r) == "stair":  # the flight cut, as a rising line
                g.append(f'<line x1="{X(a + 150):.1f}" y1="{Y(ffl):.1f}" x2="{X(b - 150):.1f}" y2="{Y(ffl + STOREY / 2):.1f}" stroke="{INK}" stroke-width="1"/>')
            g.append(f'<text x="{X((a + b) / 2):.1f}" y="{Y(ffl + 1200):.1f}" font-size="5.5" fill="{INK}" text-anchor="middle" font-family="Arial, sans-serif">{html.escape(f.rooms[r][0].upper())}</text>')
        g.append(f'<text x="{X(f.W + 950):.1f}" y="{Y(ffl) + 2:.1f}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">FFL +{ffl / 1000:.3f}</text>'
                 f'<line x1="{X(f.W + 150):.1f}" y1="{Y(ffl):.1f}" x2="{X(f.W + 900):.1f}" y2="{Y(ffl):.1f}" stroke="{INK}" stroke-width="0.5"/>')
    g.append(f'<rect x="{X(-115):.1f}" y="{Y(top):.1f}" width="{230 * s:.1f}" height="{PARAPET * s:.1f}" fill="{INK}"/>'
             f'<rect x="{X(p.W - 115):.1f}" y="{Y(top):.1f}" width="{230 * s:.1f}" height="{PARAPET * s:.1f}" fill="{INK}"/>'
             f'<text x="{X(0):.1f}" y="{Y(-1700):.1f}" font-size="8" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">{html.escape(title)}</text>')
    return "".join(g)


def building_sheet(floors, name="Residence", scale=0.02, roof=None):
    """The four elevations and section A-A on one sheet with a title block; `roof` (roofs.plan) draws a sloped roof."""
    s = scale
    p = floors[0]
    top = PLINTH + STOREY * len(floors) + (roof["rise"] + 300 if roof else PARAPET)
    row_h = (top + 2600) * s + 40
    parts, y, w_max = [], 40 + top * s, 0
    for side, t in (("S", "SOUTH (FRONT) ELEVATION"), ("N", "NORTH (REAR) ELEVATION"), ("E", "EAST ELEVATION"), ("W", "WEST ELEVATION")):
        g, L = _facade(floors, side, 60, y, s, t, roof)
        parts.append(g)
        w_max = max(w_max, L * s + 140)
        y += row_h
    parts.append(_section(floors, 60, y, s, "SECTION A-A (THROUGH THE MIDDLE OF THE PLAN, LOOKING NORTH)"))
    w_max = max(w_max, p.W * s + 140)
    H = y + 2600 * s + 60
    tb = 60 + w_max
    rows = [("PROJECT", name.upper()), ("DRAWING", "ELEVATIONS AND SECTION"), ("SCALE", f"1:{round(1 / (s * 3.78))} AT A3 (APPROX.)"),
            ("LEVELS", f"PLINTH {PLINTH}, FLOOR TO FLOOR {STOREY}"), ("UNITS", "MILLIMETRES")]
    t = [f'<rect x="{tb}" y="20" width="200" height="{H - 40:.0f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>']
    yy = 44
    for k, v in rows:
        t.append(f'<text x="{tb + 10}" y="{yy}" font-size="6" fill="#8a857c" font-family="Arial, sans-serif" letter-spacing="1">{k}</text>'
                 f'<text x="{tb + 10}" y="{yy + 11}" font-size="7" fill="{INK}" font-family="Arial, sans-serif">{html.escape(v)}</text>'
                 f'<line x1="{tb}" y1="{yy + 18}" x2="{tb + 200}" y2="{yy + 18}" stroke="{INK}" stroke-width="0.4"/>')
        yy += 30
    for i, n in enumerate(["Heights are standards, not a structural design.", "Columns on a facade shown dashed (pilasters).",
                           "Verify all dimensions on site."]):
        t.append(f'<text x="{tb + 10}" y="{yy + 10 + i * 10}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">{i + 1}. {n}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tb + 220:.0f}" height="{H:.0f}" viewBox="0 0 {tb + 220:.0f} {H:.0f}">'
            f'<rect width="100%" height="100%" fill="{SKY}"/>{"".join(parts)}{"".join(t)}</svg>')
