"""Roadmap: sloped roofs over the top storey: gable and hip, in place of the flat terrace's parapet.

    plan(kind, rect, pitch=25, overhang=600) -> {kind, pitch, overhang, rise, ridge, rect, eaves, checks}
    build(roof, z) -> P.node tree   (z: the top of the roof slab)
    outline(roof, side) -> [(u, h)] the roof's silhouette on an elevation (u along the facade, h above the eaves)

The ridge runs along the longer side. A gable roof is two sloped RCC slabs (150 mm) under clay tiles, with masonry
gable ends; a hip roof is one tiled mass with four slopes (visual: the attic and the rafters are not drawn). The pitch is
checked against clay tile practice (22-45 deg: under 22 the laps leak in driving rain, over 45 the tiles need fixing),
an assumption for the region, not a code. Not a structural design.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("gable", "hip")
SLAB, WALL = 150, 230
PITCH_RANGE = (22, 45)


def plan(kind, rect, pitch=25, overhang=600):
    if kind not in KINDS:
        raise ValueError(f"roof kind must be one of {', '.join(KINDS)}")
    if not 5 <= pitch <= 60:
        raise ValueError(f"a {pitch} deg pitch is not a sloped roof this engine draws (5-60 deg)")
    x0, y0, x1, y1 = rect
    along_x = x1 - x0 >= y1 - y0
    span = (y1 - y0) if along_x else (x1 - x0)
    run = span / 2 + overhang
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
    kids = _gable(roof, z) if roof["kind"] == "gable" else _hip(roof, z)
    return P.node(f"{roof['kind'].capitalize()} roof", children=kids, role="structure",
                  bom=[{"type": "item", "item": "Clay roof tiles on a sloped RCC slab", "basis": "modelled",
                        "qty": round(_slope_area(roof) / 1e6, 1), "unit": "m2"}])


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
    if long_face:  # the slope faces you: gable or hip
        if roof["kind"] == "gable":
            return [(-o, 0), (L + o, 0), (L + o, h), (-o, h)]
        half = ((y1 - y0) if roof["along_x"] else (x1 - x0)) / 2 + o
        return [(-o, 0), (L + o, 0), (L + o - half, h), (-o + half, h)]
    return [(-o, 0), (L + o, 0), (L / 2, h)]  # the end: a gable triangle or a hip end, the same silhouette
