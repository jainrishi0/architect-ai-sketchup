"""Presentation sheets beyond the plan: interior elevations of a room in the owner's reference board style (coloured
elevation, callout leaders, FFL / AFFL levels, dimension chains, a material legend and a title block).

    elevation_sheet(plan, room, name="Residence") -> svg text  (the bed-head wall and the opposite wall of a bedroom,
                                                               or the TV wall and the sofa wall of a living room)

Heights are the engine's standards (ceiling 2750 with a 2600 cove band, door 2100, bed 450 with an 1100 headboard,
bedside 500, wardrobe to 2400), not measurements of a built room.
"""

import html

from .plan_edit import INK, LINE, window_side  # noqa: F401  (window_side kept for callers composing sheets)

CEIL, COVE, DOOR_H = 2750, 2600, 2100
MAT = {  # legend name, fill, swatch note
    "veneer": ("Wood veneer, matt", "#b99a7b"), "fabric": ("Upholstered fabric", "#e6ddd1"),
    "paint": ("Paint, warm white, matt", "#f3efe8"), "lacquer": ("Wardrobe shutter, matt lacquer", "#ece6dc"),
    "metal": ("Metal trim, brushed bronze", "#9a7b55"), "glass": ("Glazing", "#cfdbe1")}
SIDES = {"S": ("x", 0), "N": ("x", 1), "W": ("y", 0), "E": ("y", 1)}


def _wall_items(p, room, side):
    """(kind, a, b, z0, z1) along the wall seen in elevation: doors, windows, open ways, furniture against it."""
    x0, y0, x1, y1 = p.rect(room)
    bx0, by0, bx1, by1 = p.inner_box(room)
    horiz = side in "SN"
    line = {"S": y0, "N": y1, "W": x0, "E": x1}[side]
    lo = bx0 if horiz else by0
    out = []
    for did, a, b, x, y, w in p.doors:
        if room in (a, b) and p.door_horiz(x, y) == horiz and (y if horiz else x) == line:
            c = (x if horiz else y) - lo
            out.append(("door", c - w / 2, c + w / 2, 0, DOOR_H))
    for r, x, y, w, sill, head in p.windows:
        if r == room and ((y in (0, p.D)) == horiz) and (y if horiz else x) == line:
            c = (x if horiz else y) - lo
            out.append(("window", c - w / 2, c + w / 2, sill, head))
    for a, b, px0, py0, px1, py1 in p.passages:
        if room in (a, b) and (py0 == py1) == horiz and (py0 if horiz else px0) == line:
            s0, s1 = (px0, px1) if horiz else (py0, py1)
            out.append(("open", s0 - lo, s1 - lo, 0, DOOR_H))
    near = {"S": lambda f: f[2] - by0 < 700, "N": lambda f: by1 - f[4] < 700, "W": lambda f: f[1] - bx0 < 700, "E": lambda f: bx1 - f[3] < 700}[side]
    for f in p.furniture:
        cxf, cyf = (f[1] + f[3]) / 2, (f[2] + f[4]) / 2
        if not (bx0 <= cxf <= bx1 and by0 <= cyf <= by1) or not near(f):
            continue
        a, b = ((f[1], f[3]) if horiz else (f[2], f[4]))
        z = {"bed king": 450, "bed queen": 450, "bed double": 450, "bed single": 450, "bedside": 500, "wardrobe": 2400, "tv unit": 450,
             "sofa 3s": 800, "console": 850, "desk": 750, "dining table": 750}.get(f[0], 600)
        out.append((f[0], a - lo, b - lo, 0, z))
    return out, (bx1 - bx0) if horiz else (by1 - by0)


def _elev(p, room, side, ox, oy, s, title, mark):
    """One elevation at (ox, oy) = its floor-left corner on the sheet; returns (svg, callouts used)."""
    items, L = _wall_items(p, room, side)
    g, used = [], set()
    X = lambda u: ox + u * s  # noqa: E731
    Z = lambda z: oy - z * s  # noqa: E731
    kind = p.kind(room)
    g.append(f'<rect x="{X(0):.1f}" y="{Z(CEIL):.1f}" width="{L * s:.1f}" height="{CEIL * s:.1f}" fill="{MAT["paint"][1]}" stroke="none"/>')
    used.add("paint")
    beds = [it for it in items if it[0].startswith("bed ")]
    tvs = [it for it in items if it[0] == "tv unit"]
    feature = beds[0] if beds else tvs[0] if tvs else None
    if feature:  # a fluted veneer panel the width of the bed group (or TV unit) plus 600 either side, floor to cove
        a, b = max(0, feature[1] - 900), min(L, feature[2] + 900)
        g.append(f'<rect x="{X(a):.1f}" y="{Z(COVE):.1f}" width="{(b - a) * s:.1f}" height="{COVE * s:.1f}" fill="{MAT["veneer"][1]}"/>')
        u = a + 60
        while u < b:
            g.append(f'<line x1="{X(u):.1f}" y1="{Z(COVE):.1f}" x2="{X(u):.1f}" y2="{Z(0):.1f}" stroke="#a5866a" stroke-width="0.35"/>')
            u += 60
        used.add("veneer")
        if beds:  # upholstered headboard band
            g.append(f'<rect x="{X(feature[1] - 200):.1f}" y="{Z(1200):.1f}" width="{(feature[2] - feature[1] + 400) * s:.1f}" height="{(1200 - 300) * s:.1f}" '
                     f'rx="3" fill="{MAT["fabric"][1]}" stroke="{LINE}" stroke-width="0.6"/>')
            for k in range(1, 8):
                u = feature[1] - 200 + k * (feature[2] - feature[1] + 400) / 8
                g.append(f'<line x1="{X(u):.1f}" y1="{Z(1200):.1f}" x2="{X(u):.1f}" y2="{Z(300):.1f}" stroke="#cfc4b5" stroke-width="0.5"/>')
            used.add("fabric")
    for kind_, a, b, z0, z1 in items:
        if kind_ == "door":
            g.append(f'<rect x="{X(a):.1f}" y="{Z(z1):.1f}" width="{(b - a) * s:.1f}" height="{(z1 - z0) * s:.1f}" fill="{MAT["veneer"][1]}" stroke="{INK}" stroke-width="0.8"/>'
                     f'<line x1="{X(b - 120):.1f}" y1="{Z(1000):.1f}" x2="{X(b - 120):.1f}" y2="{Z(1250):.1f}" stroke="{MAT["metal"][1]}" stroke-width="1.6"/>')
            used.update(("veneer", "metal"))
        elif kind_ == "window":
            g.append(f'<rect x="{X(a):.1f}" y="{Z(z1):.1f}" width="{(b - a) * s:.1f}" height="{(z1 - z0) * s:.1f}" fill="{MAT["glass"][1]}" stroke="{INK}" stroke-width="0.8"/>'
                     f'<line x1="{X((a + b) / 2):.1f}" y1="{Z(z1):.1f}" x2="{X((a + b) / 2):.1f}" y2="{Z(z0):.1f}" stroke="{INK}" stroke-width="0.6"/>')
            used.add("glass")
        elif kind_ == "open":
            g.append(f'<rect x="{X(a):.1f}" y="{Z(z1):.1f}" width="{(b - a) * s:.1f}" height="{(z1 - z0) * s:.1f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8" stroke-dasharray="3 2"/>')
        elif kind_ == "wardrobe":
            n = max(2, round((b - a) / 600))
            for k in range(n):
                u0 = a + k * (b - a) / n
                g.append(f'<rect x="{X(u0):.1f}" y="{Z(z1):.1f}" width="{(b - a) / n * s:.1f}" height="{z1 * s:.1f}" fill="{MAT["lacquer"][1]}" stroke="{LINE}" stroke-width="0.6"/>'
                         f'<line x1="{X(u0 + ((b - a) / n - 80 if k % 2 == 0 else 80)):.1f}" y1="{Z(900):.1f}" x2="{X(u0 + ((b - a) / n - 80 if k % 2 == 0 else 80)):.1f}" '
                         f'y2="{Z(1600):.1f}" stroke="{MAT["metal"][1]}" stroke-width="1.4"/>')
            used.update(("lacquer", "metal"))
        elif kind_.startswith("bed "):
            g.append(f'<rect x="{X(a):.1f}" y="{Z(450):.1f}" width="{(b - a) * s:.1f}" height="{450 * s:.1f}" rx="2" fill="#ffffff" stroke="{LINE}" stroke-width="0.7"/>'
                     f'<rect x="{X(a + 80):.1f}" y="{Z(650):.1f}" width="{((b - a - 160) / 2 - 20) * s:.1f}" height="{200 * s:.1f}" rx="3" fill="#f7f4ef" stroke="{LINE}" stroke-width="0.5"/>'
                     f'<rect x="{X((a + b) / 2 + 20):.1f}" y="{Z(650):.1f}" width="{((b - a - 160) / 2 - 20) * s:.1f}" height="{200 * s:.1f}" rx="3" fill="#f7f4ef" stroke="{LINE}" stroke-width="0.5"/>')
        elif kind_ == "bedside":
            g.append(f'<rect x="{X(a):.1f}" y="{Z(500):.1f}" width="{(b - a) * s:.1f}" height="{500 * s:.1f}" fill="{MAT["veneer"][1]}" stroke="{LINE}" stroke-width="0.6"/>'
                     f'<line x1="{X(a):.1f}" y1="{Z(250):.1f}" x2="{X(b):.1f}" y2="{Z(250):.1f}" stroke="{LINE}" stroke-width="0.4"/>'
                     f'<line x1="{X((a + b) / 2):.1f}" y1="{Z(500):.1f}" x2="{X((a + b) / 2):.1f}" y2="{Z(800):.1f}" stroke="{MAT["metal"][1]}" stroke-width="0.8"/>'
                     f'<path d="M{X((a + b) / 2 - 140):.1f},{Z(800):.1f} L{X((a + b) / 2 + 140):.1f},{Z(800):.1f} L{X((a + b) / 2 + 100):.1f},{Z(1000):.1f} '
                     f'L{X((a + b) / 2 - 100):.1f},{Z(1000):.1f} Z" fill="#f6efe0" stroke="{LINE}" stroke-width="0.5"/>')
        else:
            g.append(f'<rect x="{X(a):.1f}" y="{Z(z1):.1f}" width="{(b - a) * s:.1f}" height="{z1 * s:.1f}" fill="{MAT["veneer"][1] if kind_ == "tv unit" else "#ffffff"}" stroke="{LINE}" stroke-width="0.6"/>')
            if kind_ == "tv unit":
                g.append(f'<rect x="{X((a + b) / 2 - 700):.1f}" y="{Z(1550):.1f}" width="{1400 * s:.1f}" height="{800 * s:.1f}" fill="#2b2926"/>')
    # ceiling band with the LED cove
    g.append(f'<rect x="{X(0):.1f}" y="{Z(CEIL):.1f}" width="{L * s:.1f}" height="{(CEIL - COVE) * s:.1f}" fill="#e9e4dc" stroke="{INK}" stroke-width="0.6"/>'
             f'<line x1="{X(0):.1f}" y1="{Z(COVE) - 1:.1f}" x2="{X(L):.1f}" y2="{Z(COVE) - 1:.1f}" stroke="#e8c27a" stroke-width="2"/>')
    # the section box: floor slab and side walls cut
    g.append(f'<rect x="{X(-230):.1f}" y="{Z(CEIL + 150):.1f}" width="{230 * s:.1f}" height="{(CEIL + 300) * s:.1f}" fill="{INK}"/>'
             f'<rect x="{X(L):.1f}" y="{Z(CEIL + 150):.1f}" width="{230 * s:.1f}" height="{(CEIL + 300) * s:.1f}" fill="{INK}"/>'
             f'<rect x="{X(-230):.1f}" y="{Z(0):.1f}" width="{(L + 460) * s:.1f}" height="{150 * s:.1f}" fill="{INK}"/>'
             f'<rect x="{X(-230):.1f}" y="{Z(CEIL + 150):.1f}" width="{(L + 460) * s:.1f}" height="{150 * s:.1f}" fill="{INK}"/>')
    # levels
    for z, lab, dy in ((0, "FFL +0.000", -6), (COVE, f"AFFL +{COVE / 1000:.3f}", 10), (CEIL, f"AFFL +{CEIL / 1000:.3f}", -6)):
        g.append(f'<path d="M{X(-560):.1f},{Z(z) - 4:.1f} l4,4 l4,-4 Z" fill="{INK}"/>'
                 f'<text x="{X(-900):.1f}" y="{Z(z) + dy:.1f}" font-size="6.5" font-family="Arial, sans-serif" fill="{INK}">{lab}</text>')
    # dimension chain along the floor
    stops = sorted({0, L} | {round(v) for it in items for v in (it[1], it[2]) if 0 < v < L})
    yd = Z(0) + 22
    for a, b in zip(stops, stops[1:]):
        g.append(f'<line x1="{X(a):.1f}" y1="{yd:.1f}" x2="{X(b):.1f}" y2="{yd:.1f}" stroke="{INK}" stroke-width="0.5"/>'
                 f'<text x="{(X(a) + X(b)) / 2:.1f}" y="{yd - 3:.1f}" font-size="6" text-anchor="middle" font-family="Arial, sans-serif" fill="{INK}">{b - a:.0f}</text>')
    for v in stops:
        g.append(f'<line x1="{X(v) - 2:.1f}" y1="{yd + 2:.1f}" x2="{X(v) + 2:.1f}" y2="{yd - 2:.1f}" stroke="{INK}" stroke-width="0.8"/>')
    g.append(f'<line x1="{X(0):.1f}" y1="{yd + 14:.1f}" x2="{X(L):.1f}" y2="{yd + 14:.1f}" stroke="{INK}" stroke-width="0.5"/>'
             f'<text x="{(X(0) + X(L)) / 2:.1f}" y="{yd + 11:.1f}" font-size="6.5" text-anchor="middle" font-family="Arial, sans-serif" fill="{INK}">{L:.0f}</text>')
    g.append(f'<line x1="{X(L) + 22:.1f}" y1="{Z(0):.1f}" x2="{X(L) + 22:.1f}" y2="{Z(CEIL):.1f}" stroke="{INK}" stroke-width="0.5"/>'
             f'<text x="{X(L) + 30:.1f}" y="{(Z(0) + Z(CEIL)) / 2:.1f}" font-size="6.5" font-family="Arial, sans-serif" fill="{INK}" '
             f'transform="rotate(-90 {X(L) + 30:.1f} {(Z(0) + Z(CEIL)) / 2:.1f})">{CEIL}</text>')
    # callouts with leaders above the elevation
    calls = [(L * 0.08, COVE + 80, "LED COVE, 3000 K"), (L * 0.95, 1800, "PAINT FINISH")]
    if feature:
        calls.insert(0, ((feature[1] + feature[2]) / 2 - 500, 2000, "FLUTED WOOD VENEER PANEL"))
        if beds:
            calls.insert(1, ((feature[1] + feature[2]) / 2 + 400, 1000, "UPHOLSTERED HEADBOARD"))
    if any(it[0] == "wardrobe" for it in items):
        w_ = next(it for it in items if it[0] == "wardrobe")
        calls.append(((w_[1] + w_[2]) / 2, 1900, "WARDROBE, MATT LACQUER"))
    for i, (u, z, lab) in enumerate(calls):
        tx = X(L * (i + 0.5) / len(calls))
        ty = Z(CEIL) - 30 - (i % 2) * 12  # alternate heights so neighbouring callouts never collide
        g.append(f'<polyline points="{X(u):.1f},{Z(z):.1f} {X(u):.1f},{ty + 6:.1f} {tx:.1f},{ty + 6:.1f}" fill="none" stroke="{INK}" stroke-width="0.4"/>'
                 f'<circle cx="{X(u):.1f}" cy="{Z(z):.1f}" r="1.2" fill="{INK}"/>'
                 f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="5.8" text-anchor="middle" font-family="Arial, sans-serif" fill="{INK}" letter-spacing="0.4">{lab}</text>')
    g.append(f'<circle cx="{X(0) + 8:.1f}" cy="{Z(0) + 58:.1f}" r="7" fill="none" stroke="{INK}" stroke-width="0.7"/>'
             f'<text x="{X(0) + 8:.1f}" y="{Z(0) + 61:.1f}" font-size="8" text-anchor="middle" font-family="Arial, sans-serif" fill="{INK}">{mark}</text>'
             f'<text x="{X(0) + 22:.1f}" y="{Z(0) + 61:.1f}" font-size="8.5" font-family="Arial, sans-serif" font-weight="bold" fill="{INK}" letter-spacing="0.8">{html.escape(title.upper())}</text>')
    return "".join(g), used, L


def elevation_sheet(p, room, name="Residence", scale=0.06):
    """Two elevations of `room` (the feature wall and the wall opposite) on one board with legend and title block."""
    feats = [f for f in p.furniture if f[0].startswith("bed ") or f[0] == "tv unit"]
    bx0, by0, bx1, by1 = p.inner_box(room)
    own = [f for f in feats if bx0 <= (f[1] + f[3]) / 2 <= bx1 and by0 <= (f[2] + f[4]) / 2 <= by1]
    side = "S"
    if own:
        f = own[0]
        side = min("SNWE", key=lambda sd: {"S": f[2] - by0, "N": by1 - f[4], "W": f[1] - bx0, "E": bx1 - f[3]}[sd])
    opp = {"S": "N", "N": "S", "W": "E", "E": "W"}[side]
    s = scale
    rname = p.rooms[room][0]
    e1, u1, L1 = _elev(p, room, side, 90, 60 + (CEIL + 150) * s + 50, s, f"{rname} elevation ({'bed head' if p.kind(room) == 'bedroom' else 'feature'} wall)", "A")
    top2 = 60 + (CEIL + 150) * s + 50 + 120
    e2, u2, L2 = _elev(p, room, opp, 90, top2 + (CEIL + 150) * s + 50, s, f"{rname} elevation (opposite wall)", "B")
    W = 90 + max(L1, L2) * s + 120
    H = top2 + (CEIL + 150) * s + 140
    tb = W
    rows = [("PROJECT", name.upper()), ("DRAWING", f"{rname.upper()} ELEVATIONS"), ("SCALE", "AS SHOWN"), ("UNITS", "MILLIMETRES")]
    t = [f'<rect x="{tb}" y="20" width="200" height="{H - 40:.0f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>']
    y = 44
    for k, v in rows:
        t.append(f'<text x="{tb + 10}" y="{y}" font-size="6" fill="#8a857c" font-family="Arial, sans-serif" letter-spacing="1">{k}</text>'
                 f'<text x="{tb + 10}" y="{y + 11}" font-size="7" fill="{INK}" font-family="Arial, sans-serif">{html.escape(v)}</text>'
                 f'<line x1="{tb}" y1="{y + 18}" x2="{tb + 200}" y2="{y + 18}" stroke="{INK}" stroke-width="0.4"/>')
        y += 30
    t.append(f'<text x="{tb + 10}" y="{y + 6}" font-size="7" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">FINISH MATERIAL LEGEND</text>')
    y += 16
    for key in ("veneer", "fabric", "paint", "lacquer", "metal", "glass"):
        if key in u1 | u2:
            t.append(f'<rect x="{tb + 10}" y="{y}" width="22" height="14" fill="{MAT[key][1]}" stroke="{LINE}" stroke-width="0.5"/>'
                     f'<text x="{tb + 38}" y="{y + 10}" font-size="6.5" fill="{INK}" font-family="Arial, sans-serif">{MAT[key][0]}</text>')
            y += 20
    notes = ["All dimensions in millimetres.", "Do not scale the drawing.", "Verify all dimensions on site.",
             "Heights are standards, not site measurements."]
    t.append(f'<text x="{tb + 10}" y="{y + 12}" font-size="7" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">NOTES</text>')
    for i, n in enumerate(notes):
        t.append(f'<text x="{tb + 10}" y="{y + 26 + i * 10}" font-size="6" fill="{INK}" font-family="Arial, sans-serif">{i + 1}. {n}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 220:.0f}" height="{H:.0f}" viewBox="0 0 {W + 220:.0f} {H:.0f}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{e1}{e2}{"".join(t)}</svg>')
