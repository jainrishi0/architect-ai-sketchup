"""Roadmap: sloped and curved roofs over the top storey: gable, hip, shed (one slope) and barrel, in place of the flat terrace's parapet.

    plan(kind, rect, pitch=25, overhang=600) -> {kind, pitch, overhang, rise, ridge, rect, eaves, checks}
    build(roof, z) -> P.node tree   (z: the top of the roof slab)
    outline(roof, side) -> [(u, h)] the roof's silhouette on an elevation (u along the facade, h above the eaves)

The ridge runs along the longer side. A gable roof is two sloped RCC slabs (150 mm) under clay tiles, with masonry
gable ends; a hip roof is one tiled mass with four slopes (visual: the attic and the rafters are not drawn). The pitch is
checked against clay tile practice (22-45 deg: under 22 the laps leak in driving rain, over 45 the tiles need fixing),
an assumption for the region, not a code. A barrel roof is a curved RCC shell (100 mm) springing from the two long
wall lines (on the top slab's edge, where an edge beam would take its thrust), with a flat 100 mm lip out to the eaves;
its rise is a share of its chord (`pitch` is then the rise as a percentage of the span, 1/8-1/5 checked as shell practice,
an assumption), with masonry ends under the curve; finished with a waterproof coating. The top storey's slab stays below it
as the ceiling, so the barrel is a roof over a ventilated void. An upstand edge beam (230 x 150) on the slab edge carries each springing; the
ties that take the shell's thrust are for the structural engineer. Not a structural design.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("gable", "hip", "shed", "barrel")
SHELL, SEG = 100, 24      # barrel: shell thickness (mm), segments along the curve
RISE_RANGE = (12.5, 20)   # barrel: rise as a % of the span, 1/8 to 1/5 (assumption: shallow RCC shell practice)
SLAB, WALL = 150, 230
PITCH_RANGE = (22, 45)


def plan(kind, rect, pitch=25, overhang=600):
    if kind not in KINDS:
        raise ValueError(f"roof kind must be one of {', '.join(KINDS)}")
    x0, y0, x1, y1 = rect
    along_x = x1 - x0 >= y1 - y0
    span = (y1 - y0) if along_x else (x1 - x0)
    if kind == "barrel":  # pitch: the rise as a % of the span (wall line to wall line)
        if not 5 <= pitch <= 50:
            raise ValueError(f"a barrel rising {pitch}% of its span is not a curved roof this engine draws (5-50%)")
        rise = round(span * pitch / 100)
        lo, hi = RISE_RANGE
        checks = [{"id": "roof.barrel_rise", "statement": f"a barrel shell rises {lo:g}-{hi:g}% of its span (1/8 to 1/5)", "value": pitch,
                   "pass": lo <= pitch <= hi, "note": "assumption: shallow RCC shell practice, not a code"},
                  {"id": "roof.overhang", "statement": "eaves overhang 450-900 mm to shed rain clear of the walls", "value": overhang,
                   "pass": 450 <= overhang <= 900, "note": "assumption: regional practice"}]
        return {"kind": kind, "pitch": pitch, "overhang": overhang, "rise": rise, "along_x": along_x, "rect": rect,
                "eaves": (x0 - overhang, y0 - overhang, x1 + overhang, y1 + overhang), "checks": checks}
    if not 5 <= pitch <= 60:
        raise ValueError(f"a {pitch} deg pitch is not a sloped roof this engine draws (5-60 deg)")
    run = span + 2 * overhang if kind == "shed" else span / 2 + overhang  # a shed is one slope, low eave to high eave
    rise = round(run * math.tan(math.radians(pitch)))
    lo, hi = PITCH_RANGE
    checks = [{"id": "roof.pitch", "statement": f"clay tiles want a {lo}-{hi} deg pitch", "value": pitch,
               "pass": lo <= pitch <= hi, "note": "assumption: tile practice, not a code"},
              {"id": "roof.overhang", "statement": "eaves overhang 450-900 mm to shed rain clear of the walls", "value": overhang,
               "pass": 450 <= overhang <= 900, "note": "assumption: regional practice"}]
    return {"kind": kind, "pitch": pitch, "overhang": overhang, "rise": rise, "along_x": along_x, "rect": rect,
            "eaves": (x0 - overhang, y0 - overhang, x1 + overhang, y1 + overhang), "checks": checks}


def _gable(roof, z):
    x0, y0, x1, y1 = roof["rect"]
    o, h = roof["overhang"], roof["rise"]
    t = SLAB / math.cos(math.radians(roof["pitch"]))
    tile, rcc, wall = FINISHES.get("tile_terracotta", FINISHES["rcc"]), FINISHES["rcc"], FINISHES["paint_warm_white"]
    kids = []
    if roof["along_x"]:
        ym = (y0 + y1) / 2
        L = x1 - x0 + 2 * o
        for a, b in (((y0 - o), ym), ((y1 + o), ym)):  # each slope: eave edge a up to the ridge line b
            prof = [(a, z), (b, z + h), (b, z + h + t), (a, z + t)]
            kids.append(P.node("Roof slope", [(g.translate(g.extrude(prof, L, "YZ"), x0 - o, 0, 0), False)], role="structure", material=tile))
        for xe in (x0, x1 - WALL):  # the gable end walls, up to the underside of the slopes
            hw = (ym - y0) * math.tan(math.radians(roof["pitch"]))
            prof = [(y0, z), (y1, z), (ym, z + hw)]
            kids.append(P.node("Gable wall", [(g.translate(g.extrude(prof, WALL, "YZ"), xe, 0, 0), False)], role="structure", material=wall))
    else:
        xm = (x0 + x1) / 2
        L = y1 - y0 + 2 * o
        for a, b in (((x0 - o), xm), ((x1 + o), xm)):
            prof = [(a, z), (b, z + h), (b, z + h + t), (a, z + t)]
            kids.append(P.node("Roof slope", [(g.translate(g.extrude(prof, L, "XZ"), 0, y0 - o, 0), False)], role="structure", material=tile))
        for ye in (y0, y1 - WALL):
            hw = (xm - x0) * math.tan(math.radians(roof["pitch"]))
            prof = [(x0, z), (x1, z), (xm, z + hw)]
            kids.append(P.node("Gable wall", [(g.translate(g.extrude(prof, WALL, "XZ"), 0, ye, 0), False)], role="structure", material=wall))
    kids.append(P.node("Ridge", [(_ridge(roof, z), False)], role="structure", material=rcc))
    return kids


def _shed(roof, z):
    """One slope across the short span, low on the south (or west) eave: the slab, two end walls and the wall under the
    high edge, all up to the slope's underside."""
    x0, y0, x1, y1 = roof["rect"]
    o, h, tan = roof["overhang"], roof["rise"], math.tan(math.radians(roof["pitch"]))
    t = SLAB / math.cos(math.radians(roof["pitch"]))
    tile, wall = FINISHES.get("tile_terracotta", FINISHES["rcc"]), FINISHES["paint_warm_white"]
    lo, hi = (y0, y1) if roof["along_x"] else (x0, x1)       # across the slope: wall lines
    a, b = lo - o, hi + o                                    # eaves
    plane, (l0, l1) = ("YZ", (x0, x1)) if roof["along_x"] else ("XZ", (y0, y1))  # along the slope's length
    under = lambda u: z + (u - a) * tan                      # the slope's underside over u
    move = (lambda m, d: g.translate(m, d, 0, 0)) if roof["along_x"] else (lambda m, d: g.translate(m, 0, d, 0))
    kids = [P.node("Roof slope", [(move(g.extrude([(a, z), (b, z + h), (b, z + h + t), (a, z + t)], l1 - l0 + 2 * o, plane), l0 - o), False)],
                   role="structure", material=tile)]
    end = [(lo, z), (hi, z), (hi, under(hi)), (lo, under(lo))]
    for le in (l0, l1 - WALL):
        kids.append(P.node("End wall", [(move(g.extrude(end, WALL, plane), le), False)], role="structure", material=wall))
    high = [(hi - WALL, z), (hi, z), (hi, under(hi)), (hi - WALL, under(hi - WALL))]
    kids.append(P.node("High wall", [(move(g.extrude(high, l1 - l0 - 2 * WALL, plane), l0 + WALL), False)], role="structure", material=wall))
    return kids


def _arc(roof, z, off=0.0):
    """The barrel's curve across the span: [(across, z)] from one wall line to the other, `off` mm out from the soffit."""
    x0, y0, x1, y1 = roof["rect"]
    a, b = (y0, y1) if roof["along_x"] else (x0, x1)
    c, h = b - a, roof["rise"]
    R = (c * c / 4 + h * h) / (2 * h)
    m, zc = (a + b) / 2, z + h - R
    half = math.asin(c / 2 / R)
    return [(m + (R + off) * math.sin(-half + 2 * half * k / SEG), zc + (R + off) * math.cos(-half + 2 * half * k / SEG)) for k in range(SEG + 1)]


def _barrel(roof, z):
    """A curved shell from wall line to wall line, extruded along the ridge (out to the eaves at the ends), a flat lip
    from each wall line out to the eaves, and masonry ends filling up to the shell's soffit (the same stations)."""
    x0, y0, x1, y1 = roof["rect"]
    o = roof["overhang"]
    shell = FINISHES.get("paint_warm_white", FINISHES["rcc"])
    soffit = _arc(roof, z)
    prof = soffit + _arc(roof, z, SHELL)[::-1]
    end = soffit[:]  # the end wall's top is the soffit itself, from wall line to wall line; its base is the chord
    kids = []
    if roof["along_x"]:
        L = x1 - x0 + 2 * o
        kids.append(P.node("Barrel shell", [(g.translate(g.extrude(prof, L, "YZ"), x0 - o, 0, 0), False)], role="structure", material=shell))
        for wl, out in ((y0, -1), (y1, 1)):  # the lip falls 1:10 outward so the shell's run-off leaves it
            lip = [(wl, z), (wl + out * o, z - o / 10), (wl + out * o, z - o / 10 + SHELL), (wl, z + SHELL)]
            kids.append(P.node("Eave lip", [(g.translate(g.extrude(lip, L, "YZ"), x0 - o, 0, 0), False)], role="structure", material=shell))
            kids.append(P.node("Edge beam", [(g.box(x0 - o, wl - WALL / 2, z, x1 + o, wl + WALL / 2, z + 150), False)], role="structure",
                               material=FINISHES["rcc"]))
        for xe in (x0, x1 - WALL):
            kids.append(P.node("End wall", [(g.translate(g.extrude(end, WALL, "YZ"), xe, 0, 0), False)], role="structure", material=shell))
    else:
        L = y1 - y0 + 2 * o
        kids.append(P.node("Barrel shell", [(g.translate(g.extrude(prof, L, "XZ"), 0, y0 - o, 0), False)], role="structure", material=shell))
        for wl, out in ((x0, -1), (x1, 1)):
            lip = [(wl, z), (wl + out * o, z - o / 10), (wl + out * o, z - o / 10 + SHELL), (wl, z + SHELL)]
            kids.append(P.node("Eave lip", [(g.translate(g.extrude(lip, L, "XZ"), 0, y0 - o, 0), False)], role="structure", material=shell))
            kids.append(P.node("Edge beam", [(g.box(wl - WALL / 2, y0 - o, z, wl + WALL / 2, y1 + o, z + 150), False)], role="structure",
                               material=FINISHES["rcc"]))
        for ye in (y0, y1 - WALL):
            kids.append(P.node("End wall", [(g.translate(g.extrude(end, WALL, "XZ"), 0, ye, 0), False)], role="structure", material=shell))
    return kids


def _ridge(roof, z):
    ex0, ey0, ex1, ey1 = roof["eaves"]
    h = roof["rise"] + SLAB / math.cos(math.radians(roof["pitch"]))
    if roof["along_x"]:
        ym = (ey0 + ey1) / 2
        return g.box(ex0, ym - 100, z + h - 20, ex1, ym + 100, z + h + 80)
    xm = (ex0 + ex1) / 2
    return g.box(xm - 100, ey0, z + h - 20, xm + 100, ey1, z + h + 80)


def _hip(roof, z):
    """One closed mass: the eaves rectangle below, a ridge inset by half the short span at each end above."""
    ex0, ey0, ex1, ey1 = roof["eaves"]
    h = roof["rise"]
    m = g.Mesh()
    if roof["along_x"]:
        half = (ey1 - ey0) / 2
        ym = (ey0 + ey1) / 2
        r0, r1 = (ex0 + half, ym, z + h), (ex1 - half, ym, z + h)
        if r1[0] <= r0[0]:  # a square plan: a pyramid
            r0 = r1 = ((ex0 + ex1) / 2, ym, z + h)
        a, b, c, d = (ex0, ey0, z), (ex1, ey0, z), (ex1, ey1, z), (ex0, ey1, z)
        m.poly([a, d, c, b])            # soffit (down)
        m.poly([a, b, r1, r0])          # south slope
        m.poly([c, d, r0, r1])          # north slope
        m.poly([b, c, r1])              # east hip end
        m.poly([d, a, r0])              # west hip end
    else:
        half = (ex1 - ex0) / 2
        xm = (ex0 + ex1) / 2
        r0, r1 = (xm, ey0 + half, z + h), (xm, ey1 - half, z + h)
        if r1[1] <= r0[1]:
            r0 = r1 = (xm, (ey0 + ey1) / 2, z + h)
        a, b, c, d = (ex0, ey0, z), (ex1, ey0, z), (ex1, ey1, z), (ex0, ey1, z)
        m.poly([a, d, c, b])
        m.poly([b, c, r1, r0])          # east slope
        m.poly([d, a, r0, r1])          # west slope
        m.poly([a, b, r0])              # south hip end
        m.poly([c, d, r1])              # north hip end
    tile = FINISHES.get("tile_terracotta", FINISHES["rcc"])
    return [P.node("Hip roof (tiled, visual)", [(m, False)], role="structure", material=tile), P.node("Ridge", [(_ridge(roof, z), False)],
                                                                                                    role="structure", material=FINISHES["rcc"])]


def build(roof, z):
    if roof["kind"] == "barrel":
        return P.node("Barrel roof", children=_barrel(roof, z), role="structure",
                      bom=[{"type": "item", "item": "RCC barrel shell with a waterproof coating", "basis": "modelled",
                            "qty": round(_curve_area(roof) / 1e6, 1), "unit": "m2"}])
    kids = {"gable": _gable, "shed": _shed}.get(roof["kind"], _hip)(roof, z)
    return P.node(f"{roof['kind'].capitalize()} roof", children=kids, role="structure",
                  bom=[{"type": "item", "item": "Clay roof tiles on a sloped RCC slab", "basis": "modelled",
                        "qty": round(_slope_area(roof) / 1e6, 1), "unit": "m2"}])


def _curve_area(roof):
    pts = _arc(roof, 0)
    ex0, ey0, ex1, ey1 = roof["eaves"]
    L = (ex1 - ex0) if roof["along_x"] else (ey1 - ey0)
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])) * L


def _slope_area(roof):
    ex0, ey0, ex1, ey1 = roof["eaves"]
    return (ex1 - ex0) * (ey1 - ey0) / math.cos(math.radians(roof["pitch"]))


def outline(roof, side):
    """The roof seen on an elevation: [(u, h)] from the left eave, h above the eaves line; u is measured from the wall's
    left corner (the overhang gives negative u)."""
    x0, y0, x1, y1 = roof["rect"]
    o, h = roof["overhang"], roof["rise"]
    L = (x1 - x0) if side in "SN" else (y1 - y0)
    long_face = roof["along_x"] == (side in "SN")
    if roof["kind"] == "barrel":
        if long_face:  # the curve's crown seen side-on: a band up to the rise
            return [(-o, 0), (L + o, 0), (L + o, h), (-o, h)]
        lo = (roof["rect"][1] if roof["along_x"] else roof["rect"][0])
        across = [(-o + lo, 0)] + _arc(roof, 0) + [(L + o + lo, 0)]  # the lips out to the eaves, the curve between
        return [(t - lo, zz) for t, zz in across] if side in "SE" else [(L - (t - lo), zz) for t, zz in across]
    if roof["kind"] == "shed" and not long_face:  # the end: one slope, high on the north (or east)
        return [(-o, 0), (L + o, 0), (L + o, h)] if side in "SE" else [(-o, 0), (L + o, 0), (-o, h)]
    if long_face:  # the slope faces you: gable, shed or hip
        if roof["kind"] in ("gable", "shed"):
            return [(-o, 0), (L + o, 0), (L + o, h), (-o, h)]
        half = ((y1 - y0) if roof["along_x"] else (x1 - x0)) / 2 + o
        return [(-o, 0), (L + o, 0), (L + o - half, h), (-o + half, h)]
    return [(-o, 0), (L + o, 0), (L / 2, h)]  # the end: a gable triangle or a hip end, the same silhouette
