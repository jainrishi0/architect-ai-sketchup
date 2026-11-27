"""HALO TIERS: a complete, original false-ceiling working-drawing set for ONE bedroom of 16'-0" x 15'-0" clear
(4877 x 4572 mm). Four sheets (reflected ceiling plan, sections A-A / B-B, details D1-D4, wall elevations A-D), each as a
line version and a superhatch version: 8 sheets.

The design (dimensions in mm), from the owner's brief:
  perimeter band at FC +2550 (the beam soffit): 600 on S and E, 750 on W (bed head), N = 200 curtain pocket + 400 band;
  its inner edge turns up through a concave R250 quarter curve (soft cornice) to a cove roof at +2800 (recess 150),
  the lip steps down 100 to tier 2, a tray at +2700 (LED strip 40 high behind a 60 lip);
  a floating panel 2400 x 2000 R600 at +2620 (80 below tier 2) with a 75 x 40 shadow groove all round and an uplight;
  one 50 linear slot in the W band 300 off the wall, 8 COB downlights 450 off the walls, two bedside pendants,
  an AC linear slot in the E band and a 450 x 450 access panel in the S band.

Beams: 230 x 450 RCC beams run over the four walls, soffit +2550 (the band's level), concealed by the band; the
floating panel is one full rounded rectangle centred in the tray. The R250 quarter curve rises 250 (to +2800), so
tier 2 at +2700 sits 100 below the cove roof. Everything is drawn from dimensions here."""
from __future__ import annotations

import math
from types import SimpleNamespace
from typing import Callable

from archcad import drawing as D
from archcad import feature_walls as F
from archcad.building import Rect

BT, MG = 12.5, 12.0  # gypsum face board, MgO backing
PROJECT = "HALO TIERS - BEDROOM 16'-0\" x 15'-0\" FALSE CEILING"


def geo(W: float = 4877, H: float = 4572) -> SimpleNamespace:
    g = SimpleNamespace(W=W, H=H, wt={"W": 230, "N": 230, "E": 150, "S": 150}, soffit=3000.0, slab=150.0)
    g.band = {"W": 750.0, "E": 600.0, "S": 600.0, "N": 600.0}
    g.pocket, g.curve, g.setback = 200.0, 250.0, 150.0
    g.edge = {k: v + g.curve + g.setback for k, v in g.band.items()}  # band + curve + setback: where tier 2 starts
    g.lv = SimpleNamespace(band=2550.0, panel=2620.0, tray=2700.0, roof=2800.0)
    g.tray = Rect(g.edge["W"], g.edge["S"], W - g.edge["E"], H - g.edge["N"])
    g.beams = {"W": Rect(-230, 0, 0, H), "E": Rect(W - 80, 0, W + 150, H), "S": Rect(0, -150, W, 80), "N": Rect(0, H, W, H + 230)}
    px0 = math.floor(g.tray.x0 + (g.tray.w - 2400) / 2)
    py0 = g.tray.y0 + (g.tray.h - 2000) / 2
    g.panel = Rect(px0, py0, px0 + 2400, py0 + 2000)
    g.leaves = [g.panel]
    g.win = (math.floor((W - 1800) / 2), math.floor((W - 1800) / 2) + 1800)
    g.door = (W - 300 - 900, W - 300)
    g.cy = g.H / 2
    ths = lambda n, a, b: [a + round((b - a) * k / 3) for k in (1, 2)]  # noqa: E731  two lights at thirds
    g.lx = ths(0, 450, W - 450)
    g.ly = ths(0, 450, H - 450)
    g.bed = (g.cy - 900, g.cy + 900)
    g.pend = [(375.0, g.bed[0] - 600), (375.0, g.bed[1] + 600)]
    return g


def chains(g: SimpleNamespace) -> dict:
    """The setting-out chains, as point lists (each runs wall face to wall face, so each sums to the room size)."""
    W, H = g.W, g.H
    return {"x_levels": [0, g.band["W"], g.band["W"] + 250, g.edge["W"], W - g.edge["E"], W - g.band["E"] - 250, W - g.band["E"], W],
            "y_levels": [0, g.band["S"], g.band["S"] + 250, g.edge["S"], H - g.edge["N"], H - g.band["N"] - 250, H - g.band["N"], H - 200, H],
            "x_panel": [0, g.panel.x0, g.panel.x1, W], "y_panel": [0, g.panel.y0, g.panel.y1, H],
            "x_lights": [0, 450] + g.lx + [W - 450, W], "y_lights": [0, 450] + g.ly + [H - 450, H]}


# -- small drawing helpers ------------------------------------------------------------------------------------------

def rr_pts(x0, y0, x1, y1, rs, n=6):
    """Outline of a rectangle with its own radius at each corner (sw, se, ne, nw), as points (convex)."""
    pts = []
    for (cx, cy, a0, r) in ((x0, y0, 180, rs[0]), (x1, y0, 270, rs[1]), (x1, y1, 0, rs[2]), (x0, y1, 90, rs[3])):
        sx = 1 if cx == x0 else -1
        sy = 1 if cy == y0 else -1
        r = max(0.0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        if r < 1:
            pts.append((cx, cy))
            continue
        ccx, ccy = cx + sx * r, cy + sy * r
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def outline(sh, pts, layer, dash=False, cut=None):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if cut and cut[0] < (a[0] + b[0]) / 2 < cut[1] and abs(a[1] - b[1]) < 1e-6:
            continue
        if dash:
            sh.dashed(a[0], a[1], b[0], b[1], layer, 2.0, 1.0)
        else:
            sh.line(a[0], a[1], b[0], b[1], layer)


def tag(sh, x, y, text, size=1.8, align="left"):
    sh.text(x, y, text, size, "A-ANNO", align)


def bubble(sh, x, y, label, tx, ty):
    s = sh.scale
    sh.circle(tx, ty, 2.4 * s, "A-ANNO")
    sh.text(tx, ty - 0.8 * s, label, 1.8, "A-ANNO", "center")
    sh.line(x, y, tx, ty - 2.4 * s if ty < y else ty + 2.4 * s, "A-ANNO")
    sh.circle(x, y, 0.5 * s, "A-ANNO")


def _cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def callouts_nc(sh, x_text, items, center=False):
    """Material callouts down one column: a dot on the element, a leader to its label. Labels are spaced by their own
    height and the order is untangled (pairs of crossing leaders are swapped) so no two leaders cross."""
    s = sh.scale
    xe = x_text - 4 * s
    order = sorted(range(len(items)), key=lambda i: (-items[i][1], -items[i][0]))

    def slots(od):
        hs = [(len(items[k][2]) * 3.2 + 3.0) * s for k in od]
        y = max(i[1] for i in items)
        if center:
            y = sum(i[1] for i in items) / len(items) + sum(hs) / 2
        ys = []
        for k in od:
            ys.append(y)
            y -= (len(items[k][2]) * 3.2 + 3.0) * s
        return ys
    for _ in range(300):
        ys = slots(order)
        seg = [((items[k][0], items[k][1]), (xe, ys[i])) for i, k in enumerate(order)]
        swap = next(((i, j) for i in range(len(order)) for j in range(i + 1, len(order)) if _cross(*seg[i], *seg[j])), None)
        if not swap:
            break
        order[swap[0]], order[swap[1]] = order[swap[1]], order[swap[0]]
    for ty, k in zip(slots(order), order):
        x, y, lines = items[k]
        sh.circle(x, y, 0.5 * s, "A-ANNO")
        sh.line(x, y, xe, ty, "A-ANNO")
        sh.line(xe, ty, x_text - 1 * s, ty, "A-ANNO")
        for n, ln in enumerate(lines):
            sh.text(x_text, ty - 0.8 * s - n * 3.2 * s, ln, 2.0 if n == 0 else 1.8, "A-ANNO")


def fit(build: Callable[[int], D.Sheet], scales) -> D.Sheet:
    last = None
    for sc in scales:
        try:
            return build(sc)
        except D.SheetFitError as e:  # a coarser scale until A3 holds it
            last = e
    raise last  # type: ignore[misc]


def legend_mats(sh, x, y, rows):
    """Ceiling-level legend: a swatch (line hatch on the line version, material fill on the superhatch one) and a name."""
    s = sh.scale
    sh.text(x, y, "CEILING LEVEL LEGEND:", 2.5, "A-LEGEND")
    sh.line(x, y - 0.8 * s, x + 50 * s, y - 0.8 * s, "A-LEGEND")
    for k, row in enumerate(rows):
        mat, name, dense = row[:3]
        yy = y - (7 + 6 * k) * s
        sh.rect(x, yy, 10 * s, 4 * s, "A-LEGEND")
        sh.fill_rect(x, yy, 10 * s, 4 * s, mat)
        kind = row[3] if len(row) > 3 else ""
        # the line version had empty swatches (review 2026-11-21): show the edge each level has on the plan
        if kind == "arc":                                    # soft cornice: two concentric quarter curves
            for r in (2.2, 3.2):
                pts = [(x + 2 * s + r * s * math.cos(t / 8 * math.pi / 2), yy + 0.4 * s + r * s * math.sin(t / 8 * math.pi / 2)) for t in range(9)]
                sh.polyline(pts, "A-LEGEND", closed=False)
        elif kind == "dash":                                 # cove LED line
            sh.dashed(x + 1 * s, yy + 2 * s, x + 9 * s, yy + 2 * s, "A-LEGEND", 1.5, 0.8)
        elif kind == "double":                               # tray edge: drop line + cove return
            sh.line(x + 1 * s, yy + 1.4 * s, x + 9 * s, yy + 1.4 * s, "A-LEGEND"); sh.line(x + 1 * s, yy + 2.6 * s, x + 9 * s, yy + 2.6 * s, "A-LEGEND")
        elif kind == "round":                                # floating panel: rounded rectangle
            sh.polyline(rr_pts(x + 1.5 * s, yy + 0.8 * s, x + 8.5 * s, yy + 3.2 * s, (0.8 * s,) * 4, n=4), "A-LEGEND")
        elif kind == "groove":                               # shadow groove: two close lines, the gap dark
            sh.line(x + 1 * s, yy + 1.7 * s, x + 9 * s, yy + 1.7 * s, "A-LEGEND"); sh.line(x + 1 * s, yy + 2.3 * s, x + 9 * s, yy + 2.3 * s, "A-LEGEND")
        for i in range(dense):
            xx = x + 10 * s * (i + 1) / (dense + 1)
            sh.line(xx, yy, xx - 1.5 * s if i % 2 else xx + 1.5 * s, yy + 4 * s, "A-LEGEND")
        sh.text(x + 13 * s, yy + 1.2 * s, name, 1.8, "A-LEGEND")


# -- A. reflected ceiling plan --------------------------------------------------------------------------------------

def _plan(scale: int) -> D.Sheet:
    g = geo()
    W, H, s = g.W, g.H, scale
    sh = D.Sheet("halo-rcp", "HALO TIERS - A. REFLECTED CEILING PLAN", scale)
    ro = Rect(-230, -150, W + 150, H + 230)
    win = Rect(g.win[0], H, g.win[1], ro.y1)
    door = Rect(g.door[0], ro.y0, g.door[1], 0)
    room = Rect(0, 0, W, H)
    D._hatch_region(sh, ro, [room, win, door], 1.2 * s, "A-WALL-PATT")
    D._gapped(sh, "y", H, 0, W, [g.win], "A-WALL"); D._gapped(sh, "y", ro.y1, ro.x0, ro.x1, [g.win], "A-WALL")
    D._gapped(sh, "y", 0, 0, W, [g.door], "A-WALL"); D._gapped(sh, "y", ro.y0, ro.x0, ro.x1, [g.door], "A-WALL")
    for x in (0, W, ro.x0, ro.x1):
        sh.line(x, ro.y0 if x in (ro.x0, ro.x1) else 0, x, ro.y1 if x in (ro.x0, ro.x1) else H, "A-WALL")
    for p in g.win:
        sh.line(p, H, p, ro.y1, "A-WALL")
    for p in g.door:
        sh.line(p, ro.y0, p, 0, "A-WALL")
    for fr in (0.35, 0.65):
        sh.line(g.win[0], H + 230 * fr, g.win[1], H + 230 * fr, "A-GLAZ")
    sh.dashed(g.door[0], 0, g.door[0] + 300, 450, "A-DOOR", 2, 1)  # door leaf swing hint (opens into the room)
    # zones, lowest tone first
    bi = (g.band["W"], g.band["S"], W - g.band["E"], H - g.band["N"])  # band inner edge
    cf = (bi[0] + 250, bi[1] + 250, bi[2] - 250, bi[3] - 250)  # curve foot = cove roof start
    lp = (g.tray.x0, g.tray.y0, g.tray.x1, g.tray.y1)  # lip = tray edge
    cut = None
    sh.fill_rect(0, 0, W, H, "tile")
    sh.fill(rr_pts(*bi, (650,) * 4), "laminate")
    sh.fill(rr_pts(*cf, (400,) * 4), "texture")
    sh.fill(rr_pts(*lp, (250,) * 4), "gypsum")
    pn = g.panel
    ring = (pn.x0 - 75, pn.y0 - 75, pn.x1 + 75, pn.y1 + 75)
    sh.fill(rr_pts(*ring, (675,) * 4, n=10), "black")
    sh.fill_rect(pn.x0 + 600, pn.y0, pn.w - 1200, pn.h, "linen"); sh.fill_rect(pn.x0, pn.y0 + 600, pn.w, pn.h - 1200, "linen")  # under the fan seams
    sh.fill(rr_pts(pn.x0, pn.y0, pn.x1, pn.y1, (600,) * 4, n=10), "linen")
    if not D._SUPERHATCH["on"]:  # line version: the band tone is a sparse hatch
        for r in (Rect(0, 0, W, 600), Rect(0, H - 600, W, H), Rect(0, 600, 750, H - 600), Rect(W - 600, 600, W, H - 600)):
            D._hatch_region(sh, r, [], 3.0 * s, "A-DETL-PATT")
    for pts, rs in ((bi, 650), (cf, 400), (lp, 250)):
        outline(sh, rr_pts(*pts, (rs,) * 4), "A-CEIL")
    outline(sh, rr_pts(*ring, (675,) * 4, n=10), "A-CEIL")
    outline(sh, rr_pts(pn.x0, pn.y0, pn.x1, pn.y1, (600,) * 4, n=10), "A-CEIL")
    outline(sh, rr_pts(pn.x0 + 40, pn.y0 + 40, pn.x1 - 40, pn.y1 - 40, (560,) * 4, n=10), "E-LITE", dash=True)  # L5 uplight
    outline(sh, rr_pts(bi[0] + 370, bi[1] + 370, bi[2] - 370, bi[3] - 370, (280,) * 4), "E-LITE", dash=True)  # L3 cove
    for k, b_ in g.beams.items():  # beams over the walls, dashed, concealed by the band
        sh.dashed(b_.x0, b_.y0, b_.x1, b_.y0, "S-BEAM", 3.0, 1.5); sh.dashed(b_.x0, b_.y1, b_.x1, b_.y1, "S-BEAM", 3.0, 1.5)
        sh.dashed(b_.x0, b_.y0, b_.x0, b_.y1, "S-BEAM", 3.0, 1.5); sh.dashed(b_.x1, b_.y0, b_.x1, b_.y1, "S-BEAM", 3.0, 1.5)
    sh.text(150, 2650, "BEAMS 230x450 OVER WALLS, SOFFIT +2550", 1.8, "A-ANNO", "left", 90)
    # curtain pocket N
    sh.rect(g.win[0] - 150, H - 200, 1800 + 300, 200, "A-CEIL")
    sh.text(W / 2, H - 140, "CP 200", 1.8, "A-CEIL", "center")
    # lights
    lights = [(x, y) for x in g.lx for y in (450, H - 450)] + [(x, y) for y in g.ly for x in (450, W - 450)]
    for x, y in lights:
        F._ceil_symbols(sh, x, y, "light")
        tag(sh, x + 100, y + 70, "L1")
    for px, py in g.pend:
        F._ceil_symbols(sh, px, py, "pendant")
        tag(sh, px + 150, py + 100, "L2")
    sh.rect(275, g.bed[0], 50, 1800, "E-LITE"); tag(sh, 350, g.bed[0] + 40, "L4")
    cx, cy = g.panel.cx, g.panel.cy
    sh.circle(cx, cy, 610, "E-LITE"); sh.circle(cx, cy, 70, "E-LITE")
    for k in range(3):
        th = math.radians(90 + 120 * k)
        d, n_ = (math.cos(th), math.sin(th)), (-math.sin(th), math.cos(th))
        sh.polyline([(cx + d[0] * 80 + n_[0] * 35, cy + d[1] * 80 + n_[1] * 35), (cx + d[0] * 550 + n_[0] * 55, cy + d[1] * 550 + n_[1] * 55),
                     (cx + d[0] * 550 - n_[0] * 55, cy + d[1] * 550 - n_[1] * 55), (cx + d[0] * 80 - n_[0] * 35, cy + d[1] * 80 - n_[1] * 35)], "E-LITE")
    tag(sh, cx + 640, cy + 40, "FAN")
    sh.rect(4550, 1686, 100, 1200, "M-HVAC-EQPM"); sh.line(4600, 1686, 4600, 2886, "M-HVAC-EQPM"); tag(sh, 4670, 2886 - 60, "AC")
    sh.rect(2213, 75, 450, 450, "A-CEIL"); sh.line(2213, 75, 2663, 525, "A-CEIL"); sh.line(2213, 525, 2663, 75, "A-CEIL"); tag(sh, 2713, 250, "AP 450x450")
    tag(sh, 2000, 3600, "L3"); tag(sh, 1500, 3150, "L5")
    # level tags placed ON the zones they name (no leaders)
    tag(sh, 700, 240, "FC +2550 BAND")
    tag(sh, 4300, 3500, "FC +2550 BAND")
    tag(sh, 200, 4180, "FC +2550 BAND")
    sh.text(980, 1500, "R250 CORNICE FC +2550 TO +2800", 1.8, "A-ANNO", "left", 90)
    sh.text(4010, 2250, "COVE FC +2800", 1.8, "A-ANNO", "left", 90)
    tag(sh, 1300, 3430, "TIER 2 FC +2700")
    tag(sh, g.panel.x1 - 800, 3420, "R600")
    tag(sh, cx + 90, 1440, "PANEL FC +2620")
    # chains
    c = chains(g)
    D._dim_chain(sh, "x", c["x_levels"], ro.y0 - 8 * s, ro.y0)
    D._dim_chain(sh, "x", c["x_panel"], ro.y0 - 14 * s, ro.y0)
    D._dim_chain(sh, "x", [0, W], ro.y1 + 14 * s, ro.y1)
    D._dim_chain(sh, "x", c["x_lights"], ro.y1 + 8 * s, ro.y1)
    D._dim_chain(sh, "y", c["y_levels"], ro.x0 - 8 * s, ro.x0)
    D._dim_chain(sh, "y", c["y_panel"], ro.x0 - 14 * s, ro.x0)
    D._dim_chain(sh, "y", c["y_lights"], ro.x0 - 20 * s, ro.x0)
    # detail bubbles, each sitting in the zone it refers to
    for bx_, by_, lab in ((875, 3000, "D1"), (3500, 1750, "D2"), (3750, H - 300, "D3"), (560, 1950, "D4")):
        sh.circle(bx_, by_, 2.6 * s, "A-ANNO"); sh.text(bx_, by_ - 0.8 * s, lab, 1.8, "A-ANNO", "center")
    for gx, gy, gl in ((-115, ro.y1 + 20 * s, "1"), (W + 75, ro.y1 + 20 * s, "2"), (ro.x1 + 6 * s, -75, "A"), (ro.x1 + 6 * s, H + 115, "B")):  # grid bubbles
        sh.circle(gx, gy, 2.4 * s, "A-ANNO"); sh.text(gx, gy - 0.8 * s, gl, 2.0, "A-ANNO", "center")
    # section marks
    ma, mb_ = ro.x0 - 27 * s, ro.x1 + 6 * s
    # cut lines run inside the room only, with short stubs at the marks: never across the dimension chains
    # (cadkit review 2026-11-21: 'centre-lines across dimensions')
    sh.dashed(ro.x0, cy, ro.x1, cy, "A-ANNO", 4.0, 1.5)
    sh.line(ma, cy, ma + 5 * s, cy, "A-ANNO"); sh.line(mb_ - 3 * s, cy, mb_, cy, "A-ANNO")
    F._cut_mark(sh, ma, cy, (0, 1), "A"); F._cut_mark(sh, mb_, cy, (0, 1), "A")
    mc, md = ro.y0 - 22 * s, ro.y1 + 20 * s
    sh.dashed(cx, ro.y0, cx, ro.y1, "A-ANNO", 4.0, 1.5)
    sh.line(cx, mc, cx, mc + 4 * s, "A-ANNO"); sh.line(cx, md - 4 * s, cx, md, "A-ANNO")
    F._cut_mark(sh, cx, mc, (-1, 0), "B"); F._cut_mark(sh, cx, md, (-1, 0), "B")
    F._title(sh, W / 2 - 1100, ro.y1 + 28 * s, "REFLECTED CEILING PLAN - HALO TIERS", f"SCALE 1:{s}")
    # below the plan: symbol legend, level legend + room info, notes
    top = ro.y0 - 38 * s
    x1c, x2c, x3c = -230.0, 1500.0, 3050.0
    sh.text(x1c, top, "SYMBOL LEGEND:", 2.5, "A-LEGEND")
    sh.line(x1c, top - 0.8 * s, x1c + 50 * s, top - 0.8 * s, "A-LEGEND")
    rows = [("light", "L1 COB DOWNLIGHT, ADJUSTABLE"), ("pendant", "L2 BEDSIDE PENDANT"), ("cove", "L3 COVE LED 3000 K"),
            ("pocket", "L4 LINEAR SLOT 50 (READING)"), ("cove", "L5 PANEL UPLIGHT (DASHED)"), ("fan", "FAN, PANEL CENTRE"),
            ("diffuser", "AC LINEAR SLOT DIFFUSER"), ("access", "AP ACCESS PANEL 450 x 450"), ("pocket", "CP CURTAIN POCKET 200")]
    for k, (kind, text) in enumerate(rows):
        yy = top - (7 + 6 * k) * s
        F._ceil_symbols(sh, x1c + 5 * s, yy, kind)
        sh.text(x1c + 11.5 * s, yy - 0.7 * s, text, 1.8, "A-LEGEND")
    legend_mats(sh, x2c, top, [("tile", "BAND FC +2550 (BEAMS OVER)", 2), ("laminate", "R250 SOFT CORNICE +2550/+2800", 0, "arc"),
                               ("texture", "COVE ROOF +2800 (LED)", 0, "dash"), ("gypsum", "TIER 2 TRAY +2700", 0, "double"),
                               ("linen", "FLOATING PANEL +2620", 0, "round"), ("black", "SHADOW GROOVE 75 x 40", 0, "groove")])
    iy = top - 52 * s
    sh.rect(x2c - 2 * s, iy - 20 * s, 60 * s, 26 * s, "A-ANNO")
    for k, t in enumerate(["ROOM 16'-0\" x 15'-0\" (4877 x 4572)", "FFL +/-0 TO B.O.S +3000, SLAB 150", "DROPS: BAND 450, TRAY 300, PANEL 380",
                           "COVE ROOF 200 (+2800), SOFFIT +3000"]):
        sh.text(x2c, iy - k * 5 * s, t, 1.8, "A-ANNO")
    D._notes(sh, x3c, top, ["NOTES:", "1. DIMENSIONS IN MM; LEVELS FROM FFL.", "2. BEAMS 230x450 OVER ALL 4 WALLS,", "    SOFFIT +2550, CONCEALED BY BAND.",
                            "3. HANGERS 8 DIA GI @1200, 1ST 450.", "4. KEEP 300 VOID FOR AC DUCT.", "5. FRAME PLAN: SHEET 2; SECTIONS: 3, 4.", "6. DETAILS D1-D4: SHEETS 5-8; D5: 9.",
                            "7. NOT FOR CONSTRUCTION."])
    _key(sh)
    _frame_n(sh, "A", "A. REFLECTED CEILING PLAN")
    return sh


# -- A2. frame plan (the owner's style: colour-coded members, members isometric column, components list) ----------------

LAYER_FRAME = {"red": "A-CEIL-FRM-PERI", "green": "A-CEIL-FRM-INTR", "blue": "A-CEIL-FRM-CSEC"}
D.LAYER_COLORS.update({LAYER_FRAME["red"]: 1, LAYER_FRAME["green"]: 3, LAYER_FRAME["blue"]: 5})  # red, green, blue in DXF and SVG
# the survey's gypsum frame (docs/knowledge/CEILING_DINING_REFERENCES.md section 10.2)
FRAME_SPEC = {"perimeter": (26, 20), "intermediate": (45, 15, 0.9, 1200), "csection": (80, 26, 0.5, 450), "rod": (6, 1200), "board": 12.5, "screws": 150}
# member profiles (mm, section drawn as sheet metal: a single polyline), for the isometric sketches
_PROFILES = {"L": [(0, 20), (0, 0), (26, 0)],
             "U": [(0, 20), (0, 0), (26, 0), (26, 20)],
             "C45": [(5, 15), (0, 15), (0, 0), (45, 0), (45, 15), (40, 15)],
             "C80": [(8, 26), (0, 26), (0, 0), (80, 0), (80, 26), (72, 26)]}


def _iso_member(sh, x, y, prof, layer, length_u=30.0, k=0.3):
    """Oblique sketch of one member (not to scale): its profile at the front, copied back along the run, corners joined."""
    s = sh.scale
    f = k * s
    ex, ey = length_u * s * 0.8, length_u * s * 0.35
    front = [(x + u * f, y + v * f) for u, v in prof]
    back = [(a + ex, b + ey) for a, b in front]
    sh.polyline(front, layer, closed=False)
    sh.polyline(back, layer, closed=False)
    for p, q in zip(front, back):
        sh.line(*p, *q, layer)


def _iso_hanger(sh, x, y):
    s = sh.scale
    sh.line(x - 0.4 * s, y, x - 0.4 * s, y + 11 * s, "A-ANNO"); sh.line(x + 0.4 * s, y, x + 0.4 * s, y + 11 * s, "A-ANNO")  # 6 mm rod
    sh.polyline([(x - 6 * s, y + 11 * s), (x + 6 * s, y + 11 * s), (x + 9 * s, y + 14 * s), (x - 3 * s, y + 14 * s)], "A-ANNO")  # soffit cleat
    sh.line(x + 6 * s, y + 11 * s, x + 9 * s, y + 14 * s, "A-ANNO")
    sh.rect(x - 3 * s, y - 2.5 * s, 6 * s, 2.5 * s, "A-ANNO")  # adjuster clip


def _frame_plan(scale: int) -> D.Sheet:
    g = geo()
    W, H, s = g.W, g.H, scale
    red, green, blue = LAYER_FRAME["red"], LAYER_FRAME["green"], LAYER_FRAME["blue"]
    sh = D.Sheet("halo-frame", "HALO TIERS - A2. CEILING FRAME PLAN", scale)
    ro = Rect(-230, -150, W + 150, H + 230)
    room = Rect(0, 0, W, H)
    D._hatch_region(sh, ro, [room], 1.2 * s, "A-WALL-PATT")
    sh.rect(0, 0, W, H, "A-WALL"); sh.rect(ro.x0, ro.y0, ro.w, ro.h, "A-WALL")
    # the tier edges the frame follows, light
    bi = (g.band["W"], g.band["S"], W - g.band["E"], H - g.band["N"])
    lp = (g.tray.x0, g.tray.y0, g.tray.x1, g.tray.y1)
    pn = g.panel
    outline(sh, rr_pts(*lp, (250,) * 4), "A-CEIL", dash=True)
    outline(sh, rr_pts(*bi, (650,) * 4), "A-CEIL", dash=True)
    outline(sh, rr_pts(pn.x0, pn.y0, pn.x1, pn.y1, (600,) * 4, n=10), "A-CEIL", dash=True)
    # ceiling sections (blue) 80 x 26 @450 across the room, then the intermediate channels (green) 45 x 15 @1200 above them
    xs_ = [450 * k for k in range(1, 11)]
    ys_ = [600 + 1200 * k for k in range(4)]
    for x in xs_:
        sh.rect(x - 40, 26, 80, H - 52, blue)
    for y in ys_:
        sh.rect(26, y - 22.5, W - 52, 45, green)
    # perimeter L / U-patti (red): along the four walls, and round the tray lip and the panel ring
    sh.rect(0, 0, W, H, red); sh.rect(26, 26, W - 52, H - 52, red)
    outline(sh, rr_pts(*lp, (250,) * 4), red)
    outline(sh, rr_pts(lp[0] + 26, lp[1] + 26, lp[2] - 26, lp[3] - 26, (224,) * 4), red)
    # hangers 6 mm rod @1200 along each intermediate channel, first 450 from the wall
    hx = [450 + 1200 * k for k in range(4)]
    for x in hx:
        for y in ys_:
            sh.rect(x - 0.7 * s, y - 0.7 * s, 1.4 * s, 1.4 * s, "A-ANNO")
            sh.line(x - 0.7 * s, y - 0.7 * s, x + 0.7 * s, y + 0.7 * s, "A-ANNO"); sh.line(x - 0.7 * s, y + 0.7 * s, x + 0.7 * s, y - 0.7 * s, "A-ANNO")
    D._dim_chain(sh, "x", [0] + xs_ + [W], ro.y0 - 8 * s, ro.y0)
    D._dim_chain(sh, "y", [0] + ys_ + [H], ro.x0 - 8 * s, ro.x0)
    F._title(sh, W / 2, ro.y0 - 14 * s, "CEILING FRAME PLAN - HALO TIERS", f"SCALE 1:{s}")
    # right column: legend, members isometric, components list
    X0, top = ro.x1 + 12 * s, ro.y1
    sh.text(X0, top - 2 * s, "FRAME LEGEND:", 2.5, "A-LEGEND")
    sh.line(X0, top - 3 * s, X0 + 40 * s, top - 3 * s, "A-LEGEND")
    leg = [(red, "PERIMETER L / U-PATTI 26 x 20 (0.5 GI)"), (green, "INTERMEDIATE CHANNEL 45 x 15 x 0.9 @1200"),
           (blue, "CEILING SECTION (C) 80 x 26 x 0.5 @450"), ("A-ANNO", "6 MM GI ROD HANGER @1200, 1ST 450")]
    for k, (ly, txt) in enumerate(leg):
        yy = top - (9 + 5.5 * k) * s
        sh.line(X0, yy, X0 + 12 * s, yy, ly); sh.line(X0, yy - 0.8 * s, X0 + 12 * s, yy - 0.8 * s, ly)
        sh.text(X0 + 15 * s, yy - 0.7 * s, txt, 1.8, "A-LEGEND")
    iy = top - 36 * s
    sh.text(X0, iy, "MEMBERS (ISOMETRIC, NOT TO SCALE):", 2.5, "A-LEGEND")
    cells = [("L-PATTI (PERIMETER)", "26 x 20 x 0.5 GI", "L", red), ("U-PATTI (PERIMETER)", "26 x 20 x 0.5 GI", "U", red),
             ("INTERMEDIATE CHANNEL", "45 x 15 x 0.9 @1200", "C45", green), ("CEILING SECTION (C)", "80 x 26 x 0.5 @450", "C80", blue),
             ("HANGER ROD + CLEAT", "6 MM GI @1200", None, "A-ANNO")]
    for n, (name, size, prof, ly) in enumerate(cells):
        cx, cy = X0 + (n % 2) * 66 * s, iy - (6 + 31 * (n // 2)) * s
        if prof:
            _iso_member(sh, cx + 4 * s, cy - 16 * s, _PROFILES[prof], ly)
        else:
            _iso_hanger(sh, cx + 20 * s, cy - 15 * s)
        sh.rect(cx, cy - 29 * s, 62 * s, 9 * s, "A-ANNO")
        sh.text(cx + 2 * s, cy - 23.5 * s, name, 1.8, "A-ANNO"); sh.text(cx + 2 * s, cy - 27.2 * s, size, 1.8, "A-ANNO")
    _ruled(sh, X0, ro.y0 + 2 * s, [7 * s, 41 * s, 26 * s], [
        ("NO", "COMPONENT", "SPACING"), ("1", "PERIMETER L / U-PATTI 26x20", "ALONG WALLS"), ("2", "INTERM. CHANNEL 45x15x0.9", "@1200 C/C"),  # fits the 41 mm column
        ("3", "CEILING SECTION 80x26x0.5", "@450 C/C"), ("4", "6 MM GI ROD HANGER + CLEAT", "@1200, 1ST 450"), ("5", "12.5 GYPSUM BOARD", "SCREWS 25 @150"),
        ("6", "12 MM MgO (CURVES, COVE)", "WHERE CURVED")], "COMPONENTS LIST", 6 * s)
    sh.text(X0, 1280, "LEVELS: FC +2550 BAND, +2620 PANEL, +2700 TIER 2,", 1.8, "A-ANNO")
    sh.text(X0, 1215, "+2800 COVE; B.O.S +3000. DIMENSIONS IN MM.", 1.8, "A-ANNO")
    _key(sh)
    _frame_n(sh, "A2", "A2. CEILING FRAME PLAN")
    return sh


# -- B. sections ----------------------------------------------------------------------------------------------------

def _side(sh, X, Z, bw, pocket, gaps=(), cdrop=100.0, ufrom=0.0):
    """One side of a ceiling section, from the wall (u = 0) inward: band, R250 soft cornice, cove roof, LED, lip."""
    s = sh.scale

    def R(u0, u1, z0, z1, layer="A-CEIL", mat=None):
        a, c = sorted((X(u0), X(u1)))
        sh.rect(a, Z(z0), c - a, z1 - z0, layer)
        if mat:
            sh.fill_rect(a, Z(z0), c - a, z1 - z0, mat)
    p = pocket
    u0 = max(5.0 + (207.5 if p else 0), ufrom)
    pieces, cur = [], u0
    for a, c in sorted(gaps):
        pieces.append((cur, a)); cur = c
    pieces.append((cur, bw))
    for a, c in pieces:
        R(a, c, 2550, 2550 + BT, mat="gypsum")
    for a, c in gaps:  # a slot in the band: board returns up 12, the LED or diffuser in it
        R(a - MG, a, 2550, 2600, mat="pcc"); R(c, c + MG, 2550, 2600, mat="pcc")
    if p:
        R(200, 212.5, 2550, 2712.5, mat="gypsum"); R(5, 212.5, 2700, 2712.5, mat="gypsum")
        R(40, 160, 2650, 2678, "A-FURN", "metal")
        xc = X(100)
        sh.dashed(xc, Z(2650), xc, Z(cdrop), "A-ANNO", 2.0, 1.2)
    if ufrom == 0:
      sh.polyline([(X(5), Z(2587.5 + (150 if p else 0))), (X(5), Z(2562.5 + (150 if p else 0))), (X(30), Z(2562.5 + (150 if p else 0)))], "A-CEIL", closed=False)  # 25x25 wall angle
      R(30, 60, 2562.5, 2590, "A-CEIL")  # perimeter UD channel
    cxu, czz = bw + 250, 2550.0  # the R250 soft cornice: centre in the void, tangent vertical at the nose, horizontal at +2800
    a0, a1 = (90, 180) if X(1) > X(0) else (0, 90)
    for r in (250.0, 250 + BT, 250 + BT + MG):
        sh.arc(X(cxu), Z(czz), r, a0, a1, "A-CEIL")
    n = 10
    for k in range(n):
        t0, t1 = math.radians(90 * k / n), math.radians(90 * (k + 1) / n)
        for ra, rb, mat in ((250, 250 + BT, "gypsum"), (250 + BT, 250 + BT + MG, "pcc")):
            q = [(X(cxu - ra * math.cos(t0)), Z(czz + ra * math.sin(t0))), (X(cxu - rb * math.cos(t0)), Z(czz + rb * math.sin(t0))),
                 (X(cxu - rb * math.cos(t1)), Z(czz + rb * math.sin(t1))), (X(cxu - ra * math.cos(t1)), Z(czz + ra * math.sin(t1)))]
            sh.fill(q, mat)
    R(bw + 250, bw + 400, 2800, 2800 + BT, mat="gypsum")  # cove roof
    R(bw + 250, bw + 400, 2800 + BT, 2800 + BT + MG, mat="pcc")  # MgO behind it
    R(bw + 387.5, bw + 400, 2700, 2800 + BT, mat="gypsum")  # the lip riser: 100 step
    R(bw + 330, bw + 380, 2760, 2800, "E-LITE", "metal")  # LED strip in its aluminium profile: 40 high, 60 of lip below it
    sh.dashed(X(bw + 335), Z(2780), X(bw + 375), Z(2780), "E-LITE", 1, 0.6)
    for r_ in (60.0, 110.0):  # its glow washing the soft cornice
        sh.arc(X(bw + 330), Z(2780), r_, 150 if X(1) > X(0) else 0, 210 if X(1) > X(0) else 30, "E-LITE")


def _section(sh, ox, fy, L, wl, wr, bwL, bwR, pkL, pkR, notches, leaves, box, extra=None, wall_beams=None, zlo=None):
    """A ceiling section: cut walls, slab (and the beam), floor, both sides of the profile, tier 2 board with the
    shadow grooves, the floating panel leaves, fan, channels and hangers. Returns the anchors the callouts need."""
    s = sh.scale
    Z = lambda z: fy + z  # noqa: E731
    for x0, w in ((ox - wl, wl), (ox + L, wr)):
        q = Rect(x0, Z(-150 if zlo is None else zlo), x0 + w, Z(3150))
        sh.rect(q.x0, q.y0, q.w, q.h, "A-WALL"); D._hatch_region(sh, q, [], 1.2 * s, "A-WALL-PATT")
        if zlo is not None:  # cropped: the walls are broken off 600 under the lowest ceiling level
            _brk(sh, Z(zlo), x0, x0 + w, True)
    slab = Rect(ox - wl, Z(3000), ox + L + wr, Z(3150))
    sh.rect(slab.x0, slab.y0, slab.w, slab.h, "A-WALL"); D._rcc_hatch(sh, slab)
    if zlo is None:
        sh.rect(ox - wl, Z(-150), L + wl + wr, 150, "A-FLOR"); D._hatch_region(sh, Rect(ox - wl, Z(-150), ox + L + wr, Z(0)), [], 1.0 * s, "A-FLOR-PATT")
        sh.line(ox, Z(0), ox + L, Z(0), "A-FLOR")
    for a_, c_ in (wall_beams or ()):  # the 230 x 450 RCC beams over the walls, soffit +2550
        bq = Rect(ox + a_, Z(2550), ox + c_, Z(3000))
        sh.rect(bq.x0, bq.y0, bq.w, bq.h, "S-BEAM"); D._rcc_hatch(sh, bq)
    gl, gr = (extra or {}).get("gapsL", ()), (extra or {}).get("gapsR", ())
    cd = 100.0 if zlo is None else zlo  # the curtain line runs to the floor, or to the break line when cropped
    _side(sh, lambda u: ox + u, Z, bwL, pkL, gl, cdrop=cd)
    _side(sh, lambda u: ox + L - u, Z, bwR, pkR, gr, cdrop=cd)
    xa, xb = ox + bwL + 400, ox + L - bwR - 400
    cuts = sorted([(ox + a, ox + c, "g") for a, c in notches] + ([(ox + box[0], ox + box[1], "b")] if box else []))
    pieces, cur = [], xa
    for a, c, _k in cuts:
        pieces.append((cur, a)); cur = c
    pieces.append((cur, xb))
    for a, c in pieces:
        if c - a > 1:
            sh.rect(a, Z(2700), c - a, BT, "A-CEIL"); sh.fill_rect(a, Z(2700), c - a, BT, "gypsum")
    for a, c, k in cuts:
        if k == "g":  # shadow groove 75 x 40 in tier 2: returns 12, a cap board, black inside
            sh.rect(a, Z(2700), MG, 52, "A-CEIL"); sh.rect(c - MG, Z(2700), MG, 52, "A-CEIL"); sh.rect(a, Z(2740), c - a, 12, "A-CEIL")
            sh.fill_rect(a, Z(2700), MG, 52, "pcc"); sh.fill_rect(c - MG, Z(2700), MG, 52, "pcc"); sh.fill_rect(a + MG, Z(2700), c - a - 2 * MG, 40, "black")
    zones = [(a, c, 2700 + BT) for a, c in pieces if c - a > 60]
    if box:
        bm = Rect(ox + box[0] + 25, Z(2550), ox + box[1] - 25, Z(3000))
        sh.rect(bm.x0, bm.y0, bm.w, bm.h, "S-BEAM"); D._rcc_hatch(sh, bm)
        for xx in (ox + box[0], ox + box[1] - 25):
            sh.rect(xx, Z(2550), 25, 162.5, "A-CEIL"); sh.fill_rect(xx, Z(2550), 25, 162.5, "gypsum")
    leaf_x = []
    for a, c in leaves:
        a, c = ox + a, ox + c
        sh.rect(a, Z(2620), c - a, BT, "A-CEIL"); sh.fill_rect(a, Z(2620), c - a, BT, "linen")
        sh.rect(a, Z(2632.5), c - a, MG, "A-CEIL"); sh.fill_rect(a, Z(2632.5), c - a, MG, "pcc")
        zones.append((a, c, 2644.5))
        for xe in (a + 30, c - 30):  # LED uplight on the panel's top edge, washing tier 2
            if c - a > 150 or xe == a + 30:
                sh.rect(xe - 8, Z(2644.5), 17, 15, "E-LITE")
                for r_ in (45.0, 80.0):
                    sh.arc(xe, Z(2662), r_, 55, 125, "E-LITE")
        leaf_x.append((a, c))
    # channels: C50x20 secondaries at most 400, main carrier above them; skip the arcs
    flats = [(ox + u0_, ox + u1_, z_) for (u0_, u1_, z_) in ((5 + (207.5 if pkL else 0), bwL, 2562.5), (bwL + 250, bwL + 400, 2824.5))]
    flats += [(ox + L - u1_, ox + L - u0_, z_) for (u0_, u1_, z_) in ((5 + (207.5 if pkR else 0), bwR, 2562.5), (bwR + 250, bwR + 400, 2824.5))]
    for xa_, xb_, zt in flats + zones:
        xa_, xb_ = xa_ + 25, xb_ - 25
        if xb_ - xa_ < 20:
            continue
        n = max(1, math.ceil((xb_ - xa_) / 400))
        for k in range(n + 1):
            xc = xa_ + (xb_ - xa_) * k / n
            sh.rect(xc - 25, Z(zt), 50, 20, "A-CEIL")
        sh.rect(xa_ - 25, Z(zt + 20), xb_ - xa_ + 50, 15, "A-CEIL")
    # hangers: 8 dia, first at most 450 from the wall, at most 1200 apart; the panel hangs on its own rods
    inner = L - 900
    n = max(1, math.ceil(inner / 1200))
    hang = []
    for k in range(n + 1):
        u = 450 + inner * k / n
        if box and box[0] - 20 < u < box[1] + 20:
            u = box[0] - 40
        if u < bwL or u > L - bwR:
            zt = 2562.5
        elif u < bwL + 250 or u > L - bwR - 250:
            continue
        elif u < bwL + 400 or u > L - bwR - 400:
            zt = 2824.5
        else:
            zt = 2712.5
        hang.append((ox + u, zt + 35))
        sh.line(ox + u, Z(zt + 35), ox + u, Z(3000), "A-CEIL"); sh.rect(ox + u - 20, Z(2990), 40, 10, "A-CEIL")
    for a, c in leaf_x:
        for xx in ([(a + c) / 2] if c - a < 400 else [a + 300, c - 300]):
            sh.line(xx, Z(2664.5), xx, Z(3000), "A-CEIL")
    fx = (extra or {}).get("fan")
    if fx is not None:
        x = ox + fx
        sh.line(x, Z(2540), x, Z(3000), "A-FURN"); sh.rect(x - 110, Z(2470), 220, 70, "A-FURN"); sh.rect(x - 610, Z(2450), 1220, 20, "A-FURN")
        sh.fill_rect(x - 610, Z(2450), 1220, 20, "wood")
    if extra and extra.get("ac"):
        a, c = ox + extra["ac"][0], ox + extra["ac"][1]
        sh.rect(a - 100, Z(2615), (c - a) + 200, 250, "M-HVAC-EQPM")
        for xx in (a, c):
            sh.line(xx, Z(2550), xx, Z(2615), "M-HVAC-EQPM")
        F._dim1(sh, "y", Z(2562.5), Z(2862.5), a - 100 - 4 * s, a - 100, "VOID 300", flip=False)
    R_ = lambda u: ox + L - u  # noqa: E731
    return {"slab": (ox + L / 2 + 300, Z(3075)), "rod": hang[-1] if hang else (ox, Z(2800)), "right": R_, "Z": Z, "ox": ox, "L": L, "bwR": bwR, "bwL": bwL,
            "leaf": leaf_x[-1] if leaf_x else None, "hang": hang}


def callouts_dogleg(sh, xs, items, yc):
    """Section callouts with horizontal-dogleg leaders: dot on the element, a horizontal run to the common column xs, a
    diagonal to the label's own slot, a short horizontal to the text. Labels stack top to bottom in the order of their
    targets' heights and are numbered in that order, so no two leaders can cross. Returns the leader polylines."""
    import textwrap
    s = sh.scale
    its = sorted(items, key=lambda i: (-i[1], i[0]))
    ys = []
    for _x, y, _t in its:  # two targets never share a height (their horizontal runs would overlap)
        ys.append(min(y, ys[-1] - 8.0) if ys else y)
    lines = [textwrap.wrap(f"{n + 1} {t}", 30, break_long_words=False) for n, (_x, _y, t) in enumerate(its)]
    pitch = [(len(ln) * 3.2 + 2.0) * s for ln in lines]
    ty = yc + sum(pitch) / 2
    xe = xs + 9 * s
    segs = []
    for (x, _y, _t), y, ln, ph in zip(its, ys, lines, pitch):
        sh.circle(x, y, 0.5 * s, "A-ANNO")
        pts = [(x, y), (xs, y), (xe, ty), (xe + 2 * s, ty)]
        for a, b in zip(pts, pts[1:]):
            sh.line(*a, *b, "A-ANNO")
        segs.append(pts)
        for n, l_ in enumerate(ln):
            sh.text(xe + 3 * s, ty - 0.8 * s - n * 3.2 * s, l_, 2.0 if n == 0 else 1.8, "A-ANNO")
        ty -= ph
    sh.native.setdefault("leaders", []).extend(segs)
    return segs


def _sec(which: str, scale: int) -> D.Sheet:
    """One section on its own A3: A (E-W, looking north) or B (N-S, looking west). Cropped with break lines to the ceiling
    zone (the slab down to 600 below the lowest false-ceiling level) so it plots large; the level chain keeps the FFL."""
    g = geo()
    W, H, s = g.W, g.H, scale
    aa = which == "A"
    zlo = 0.0   # full room height: the sheet has the room for it (review 2026-11-21: 'section small, sheet half empty')
    sh = D.Sheet("halo-section-" + ("aa" if aa else "bb"), f"HALO TIERS - {'B1. SECTION A-A' if aa else 'B2. SECTION B-B'}", scale)
    if aa:
        L, wl, wr, bwL, bwR = W, 230, 150, 750.0, 600.0
        notch = [(g.panel.x0 - 75, g.panel.x0), (g.panel.x1, g.panel.x1 + 75)]
        sec = _section(sh, 0, 0, W, wl, wr, bwL, bwR, False, False, notch, [(g.panel.x0, g.panel.x1)], None,
                       {"fan": g.panel.cx, "gapsL": [(275, 325)], "gapsR": [(W - 4650, W - 4550)], "ac": (4550, 4650)}, [(-230, 0), (W - 80, W + 150)], zlo)
        sh.rect(278, 2562.5, 44, 14, "E-LITE"); sh.fill_rect(278, 2562.5, 44, 14, "metal")  # L4 LED in the slot of the W band
        sh.dashed(285, 2552, 315, 2552, "E-LITE", 1, 0.6)
        pts = [0, 750, 1000, g.edge["W"], W - g.edge["E"], W - 850, W - 600, W]
        ttl = "SECTION A-A - E-W, LOOKING NORTH"
        marks = (("D4", 300, 2560, 120), ("D1", 1075, 2700, 230), ("D2", g.panel.x1 + 30, 2700, 200))
    else:
        L, wl, wr, bwL, bwR = H, 150, 230, 600.0, 600.0
        sec = _section(sh, 0, 0, H, wl, wr, bwL, bwR, False, True, [(g.panel.y0 - 75, g.panel.y0), (g.panel.y1, g.panel.y1 + 75)],
                       [(g.panel.y0, g.panel.y1)], None, {"fan": g.cy}, [(-150, 80), (H, H + 230)], zlo)
        pts = [0, 600, 850, 1000, H - 1000, H - 850, H - 600, H]
        ttl = "SECTION B-B - N-S, LOOKING WEST"
        marks = (("D3", H - 300, 2650, 230),)
    by = 1950.0  # detail bubbles in the clear air under the ceiling, a short leader down from each ring
    cx_b = (g.panel.cx if aa else g.cy)                    # the bed beyond the cut (context, thin): base, mattress, headboard

    def _bed():
        """Bed seen beyond: legs, base, mattress with rounded edges, duvet drape, pillows, upholstered headboard."""
        bw_ = 1950.0 if aa else 2100.0
        x0, x1 = cx_b - bw_ / 2, cx_b + bw_ / 2
        for lx in (x0 + 60, x1 - 100):
            sh.rect(lx, 0, 40, 120, "A-FURN")
        sh.rect(x0, 120, bw_, 230, "A-FURN")                                   # base
        sh.polyline([(x0 + 10, 350), (x0 + 10, 560), (x0 + 60, 600), (x1 - 60, 600), (x1 - 10, 560), (x1 - 10, 350)], "A-FURN", closed=False)
        sh.polyline([(x0 - 15, 300), (x0 - 15, 610), (x1 + 15, 610), (x1 + 15, 300)], "A-FURN", closed=False)   # duvet drape
        if aa:
            for px in (cx_b - 450, cx_b + 450):                                 # pillows
                sh.polyline([(px - 330, 610), (px - 300, 760), (px + 300, 760), (px + 330, 610)], "A-FURN", closed=False)
            sh.rect(x0 - 100, 0, bw_ + 200, 1250, "A-FURN")                    # headboard
            for k in range(1, 6):
                sh.line(x0 - 100 + (bw_ + 200) * k / 6, 760, x0 - 100 + (bw_ + 200) * k / 6, 1250, "A-FURN")   # upholstery channels
        else:
            sh.rect(x0 - 90, 0, 90, 1250, "A-FURN")
    D._as_block(sh, "BED-ELEV-BEYOND", cx_b, 0.0, _bed)
    last = None
    for lab, mx, mz, r_ in marks:
        if last is not None and mx - last < 7 * s:
            mx = last + 7 * s  # never closer than a bubble and a half to its neighbour
        last = mx
        sh.circle(mx, mz, r_, "A-ANNO")
        sh.circle(mx, by, 2.4 * s, "A-ANNO"); sh.line(mx, mz - r_ if mz - r_ > by else mz + r_, mx, by + 2.4 * s, "A-ANNO")
        sh.text(mx, by - 0.8 * s, lab, 1.8, "A-ANNO", "center")
    D._dim_chain(sh, "x", pts, zlo - 8 * s, zlo)
    D._dim_chain(sh, "x", [0, L], zlo - 15 * s, zlo)
    F._title(sh, L / 2, zlo - 25 * s, ttl, f"SCALE 1:{s}")
    F._lvl_tags(sh, -wl - 6 * s, [(2550.0, "FC +2550 BAND"), (2620.0, "FC +2620 PANEL"), (2700.0, "FC +2700 TIER 2"),
                                  (2800.0, "FC +2800 COVE"), (3000.0, "B.O.S +3000"), (zlo, "FFL +/-0.00")])
    D._dim_chain(sh, "y", [0.0, 2550.0, 2620.0, 2700.0, 2800.0, 3000.0], L + wr + 4 * s, L + wr)   # the drops, FFL to soffit
    R_ = sec["right"]
    bw = bwR
    ang = math.radians(40)
    items = [(R_(bw / 2), 3075.0, "RCC SLAB 150, WALL BEAM 230x450"),
             (sec["rod"][0], 2950.0, "8 DIA GI ROD @1200, 1ST 450"),
             (L - 1250, 2745.0, "V-TYPE MAIN @1200 + C50x20 @400"),
             (R_(40), 2580.0, "UD CHANNEL + 25x25 ANGLE, 5 MM SHADOW REVEAL"),
             (R_(bw + 250 - 250 * math.cos(ang)), 2550 + 250 * math.sin(ang) + 22, "12 MM MgO BACKING (CURVE, COVE)"),
             (R_(bw / 2 + 80), 2556.0, "12.5 GYPSUM, PUTTY + EMULSION"),
             (R_(bw + 355), 2790.0, "LED STRIP, AL. PROFILE (STEP 100, LIP 60, RECESS 150)")]
    if aa:
        items += [(4600.0, 2740.0, "300 SERVICES VOID, AC DUCT"), (g.panel.x1 - 300, 2640.0, "FLOATING PANEL ON OWN RODS, 75 x 40 GROOVE")]
    else:
        items += [(H - 400.0, 2640.0, "CURTAIN POCKET 200, DOUBLE TRACK"), (g.cy, 2520.0, "FAN ON 8 DIA ROD FROM SLAB")]
    callouts_dogleg(sh, L + wr + 14 * s, items, 2800.0)
    _key(sh)
    _frame_n(sh, "B1" if aa else "B2", "B1. SECTION A-A" if aa else "B2. SECTION B-B")
    return sh


# -- C. details ------------------------------------------------------------------------------------------------------

def _ttl(sh, x, y, text, sc):
    F._title(sh, x, y, text, sc)


def _brk(sh, x, z0, z1, horizontal=False):
    """A break line (a zigzag) where a profile is cropped."""
    s = sh.scale
    pts = []
    n = 6
    for k in range(n + 1):
        a = z0 + (z1 - z0) * k / n
        off = 1.2 * s if k % 2 else -1.2 * s
        pts.append((a, x + off) if horizontal else (x + off, a))
    sh.polyline(pts, "A-ANNO", closed=False)


def _wall_slab(sh, X, Z, u0, u1, wall=True, wall_w=230.0):
    s = sh.scale
    if wall:
        sh.rect(X(-wall_w), Z(2450), wall_w, 700, "A-WALL"); D._hatch_region(sh, Rect(X(-wall_w), Z(2450), X(0), Z(3150)), [], 1.2 * s, "A-WALL-PATT")
        _brk(sh, Z(2450), X(-wall_w), X(0), True)
    sl = Rect(X(-wall_w if wall else u0), Z(3000), X(u1), Z(3150))
    sh.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL"); D._rcc_hatch(sh, sl)
    if not wall:
        _brk(sh, X(u0), Z(3000), Z(3150))
    _brk(sh, X(u1), Z(3000), Z(3150))


def _dm(sh):
    return lambda ax, a, c, at, ref, tx, fl=False: F._dim1(sh, ax, a, c, at, ref, tx, fl)


def _d1(sh, ox, oy):
    s = sh.scale
    Z = lambda z: oy + z - 2450  # noqa: E731
    X = lambda u: ox + u - 500  # noqa: E731  cropped: only about 1 m of profile
    _wall_slab(sh, X, Z, 500, 1450, wall=False)
    _side(sh, X, Z, 750, False, ufrom=500)
    sh.rect(X(1150), Z(2700), 300, BT, "A-CEIL"); sh.fill_rect(X(1150), Z(2700), 300, BT, "gypsum")
    _brk(sh, X(500), Z(2550), Z(2562.5))
    _brk(sh, X(1450), Z(2700), Z(2712.5))
    for xx, z0 in ((620, 2562.5), (1290, 2712.5)):
        sh.rect(X(xx) - 25, Z(z0), 50, 20, "A-CEIL"); sh.rect(X(xx) - 40, Z(z0 + 20), 80, 15, "A-CEIL")
        sh.line(X(xx), Z(z0 + 35), X(xx), Z(3000), "A-CEIL"); sh.rect(X(xx) - 20, Z(2990), 40, 10, "A-CEIL")
    d = _dm(sh)
    d("y", Z(2550), Z(2800), X(500) - 3 * s, X(500), "RISE 250")
    d("y", Z(2550), Z(3000), X(500) - 9 * s, X(500), "FC +2550 TO B.O.S 450")
    d("y", Z(2700), Z(2800), X(1450) + 4 * s, X(1450), "STEP 100", True)
    d("y", Z(2700), Z(2760), X(1450) + 16 * s, X(1450), "LIP 60", True)
    d("x", X(1000), X(1150), Z(2400), Z(2550), "RECESS 150")
    d("x", X(750), X(1000), Z(2400) - 6 * s, Z(2550), "R250 CURVE")
    callouts_nc(sh, X(1450) + 27 * s, [(X(620), Z(2900), ["Ø8 GI ROD @1200", "FIRST 450 FROM WALL"]), (X(1290), Z(2745), ["V-TYPE MAIN @1200 / C50x20 @400"]),
                                        (X(840), Z(2640), ["12 MM MgO ON R250 CURVE", "12.5 GYPSUM FACE BOARD"]),
                                        (X(1055), Z(2780), ["LED 3000 K IN AL. PROFILE", "HIDDEN BEHIND 60 LIP"]), (X(1350), Z(2706), ["TIER 2 BOARD +2700, PUTTY + PAINT"]),
                                        (X(600), Z(2556), ["BAND +2550, 12.5 GYPSUM"])])
    _ttl(sh, X(1000), Z(3150) + 6 * s, "D1 - BAND SOFT CORNICE + COVE (W BAND)", f"SCALE 1:{s}")
    sh.text(X(500), Z(3150) + 13 * s, "LEVELS: FC +2550 BAND, +2800 COVE ROOF, +2700 TIER 2, B.O.S +3000", 1.8, "A-ANNO-LEVL")


def _d2(sh, ox, oy):
    s = sh.scale
    Z = lambda z: oy + z - 2450  # noqa: E731
    X = lambda u: ox + u  # noqa: E731  u from the panel edge (panel to the left, negative)
    sl = Rect(X(-450), Z(3000), X(450), Z(3150)); sh.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL"); D._rcc_hatch(sh, sl)
    _brk(sh, X(-450), Z(3000), Z(3150)); _brk(sh, X(450), Z(3000), Z(3150))
    sh.rect(X(-450), Z(2700), 450, BT, "A-CEIL"); sh.fill_rect(X(-450), Z(2700), 450, BT, "gypsum")
    sh.rect(X(75), Z(2700), 375, BT, "A-CEIL"); sh.fill_rect(X(75), Z(2700), 375, BT, "gypsum")
    sh.rect(X(0), Z(2700), MG, 52, "A-CEIL"); sh.rect(X(75 - MG), Z(2700), MG, 52, "A-CEIL"); sh.rect(X(0), Z(2740), 75, 12, "A-CEIL")
    sh.fill_rect(X(0), Z(2700), MG, 52, "pcc"); sh.fill_rect(X(75 - MG), Z(2700), MG, 52, "pcc"); sh.fill_rect(X(MG), Z(2700), 75 - 2 * MG, 40, "black")
    sh.rect(X(-450), Z(2620), 450, BT, "A-CEIL"); sh.fill_rect(X(-450), Z(2620), 450, BT, "linen")
    sh.rect(X(-450), Z(2632.5), 450, MG, "A-CEIL"); sh.fill_rect(X(-450), Z(2632.5), 450, MG, "pcc")
    sh.rect(X(-450), Z(2644.5), 450, 20, "A-CEIL"); sh.rect(X(-450), Z(2664.5), 450, 15, "A-CEIL")
    sh.rect(X(-40), Z(2644.5), 17, 15, "E-LITE"); sh.fill_rect(X(-40), Z(2644.5), 17, 15, "metal")
    for r_ in (45.0, 80.0, 120.0):
        sh.arc(X(-31), Z(2662), r_, 55, 125, "E-LITE")
    sh.line(X(-300), Z(2679), X(-300), Z(3000), "A-CEIL"); sh.rect(X(-320), Z(2990), 40, 10, "A-CEIL")
    sh.rect(X(300) - 25, Z(2712.5), 50, 20, "A-CEIL"); sh.rect(X(250), Z(2732.5), 100, 15, "A-CEIL"); sh.line(X(300), Z(2747.5), X(300), Z(3000), "A-CEIL")
    d = _dm(sh)
    d("y", Z(2620), Z(2700), X(-470) - 2 * s, X(-450), "80 DROP")
    d("x", X(0), X(75), Z(2800), Z(2752), "75")
    d("y", Z(2700), Z(2740), X(75) + 6 * s, X(75), "40", True)
    callouts_nc(sh, X(450) + 16 * s, [(X(-300), Z(2850), ["Ø8 GI ROD, OWN HANGER", "(PANEL INDEPENDENT)"]), (X(-400), Z(2655), ["C50x20 RING FRAME + MAIN"]),
                                       (X(-31), Z(2652), ["L5 LED UPLIGHT ON PANEL EDGE", "WASHES UP ONTO TIER 2"]), (X(-250), Z(2638), ["12 MM MgO BACKING"]),
                                       (X(-250), Z(2626), ["12.5 GYPSUM, PUTTY + PAINT"]), (X(38), Z(2720), ["SHADOW GROOVE 75 x 40, BLACK"]),
                                       (X(300), Z(2706), ["TIER 2 BOARD +2700"])])
    _ttl(sh, X(0), Z(3150) + 6 * s, "D2 - FLOATING PANEL EDGE + UPLIGHT", f"SCALE 1:{s}")
    sh.text(X(-450), Z(3150) + 13 * s, "LEVELS: FC +2620 PANEL, +2700 TIER 2, B.O.S +3000", 1.8, "A-ANNO-LEVL")


def _d3(sh, ox, oy):
    s = sh.scale
    Z = lambda z: oy + z - 2450  # noqa: E731
    X = lambda u: ox + u  # noqa: E731
    _wall_slab(sh, X, Z, 0, 1020)
    _side(sh, X, Z, 600, True, cdrop=2300)
    sh.rect(X(1000), Z(2700), 20, BT, "A-CEIL")
    sh.line(X(100), Z(2678), X(100), Z(3000), "A-CEIL")
    sh.rect(X(400) - 25, Z(2562.5), 50, 20, "A-CEIL"); sh.rect(X(400) - 40, Z(2582.5), 80, 15, "A-CEIL"); sh.line(X(400), Z(2597.5), X(400), Z(3000), "A-CEIL")
    sh.rect(X(40), Z(2700 - 28 - 25), 120, 28, "A-FURN")
    _brk(sh, X(1020), Z(2700), Z(2712.5))
    d = _dm(sh)
    d("x", X(0), X(200), Z(2400), Z(2550), "POCKET 200")
    d("x", X(200), X(600), Z(2400) - 6 * s, Z(2550), "BAND 400")
    d("y", Z(2550), Z(2700), X(-250) - 3 * s, X(-250), "DEPTH 150")
    callouts_nc(sh, X(1020) + 14 * s, [(X(100), Z(2900), ["Ø8 GI ROD, CAP BOARD HUNG"]), (X(100), Z(2664), ["DOUBLE CURTAIN TRACK ON BRACKET"]),
                                        (X(206), Z(2640), ["12.5 GYPSUM + 12 MgO RETURN"]), (X(300), Z(2556), ["12.5 GYPSUM, 5 MM REVEAL"]),
                                        (X(100), Z(2420), ["CURTAIN, FLOOR LENGTH"]), (X(850), Z(2700), ["R250 SOFT CORNICE, AS D1"])])
    _ttl(sh, X(500), Z(3150) + 6 * s, "D3 - CURTAIN POCKET (N WALL)", f"SCALE 1:{s}")


def _d4(sh, ox, oy):
    s = sh.scale
    Z = lambda z: oy + z - 2450  # noqa: E731
    X = lambda u: ox + u  # noqa: E731
    _wall_slab(sh, X, Z, 0, 700)
    for a, c in ((5, 275 - MG), (325 + MG, 650)):
        sh.rect(X(a), Z(2550), c - a, BT, "A-CEIL"); sh.fill_rect(X(a), Z(2550), c - a, BT, "gypsum")
    for a in (275 - MG, 325):
        sh.rect(X(a), Z(2550), MG, 70, "A-CEIL"); sh.fill_rect(X(a), Z(2550), MG, 70, "pcc")
    sh.rect(X(278), Z(2562.5), 44, 14, "E-LITE"); sh.fill_rect(X(278), Z(2562.5), 44, 14, "metal")
    sh.dashed(X(285), Z(2552), X(315), Z(2552), "E-LITE", 1, 0.6)
    sh.rect(X(5), Z(2562.5), 25, 25, "A-CEIL"); sh.rect(X(30), Z(2562.5), 30, 27.5, "A-CEIL")
    for xx in (150, 450):
        sh.rect(X(xx) - 25, Z(2562.5), 50, 20, "A-CEIL"); sh.rect(X(xx) - 40, Z(2582.5), 80, 15, "A-CEIL")
    sh.line(X(450), Z(2597.5), X(450), Z(3000), "A-CEIL"); sh.rect(X(430), Z(2990), 40, 10, "A-CEIL")
    _brk(sh, X(700), Z(2550), Z(2562.5))
    d = _dm(sh)
    d("x", X(0), X(300), Z(2480), Z(2550), "300 TO SLOT CL")
    d("x", X(275), X(325), Z(2480) - 7 * s, Z(2550), "50")
    d("y", Z(2550), Z(3000), X(-250) - 3 * s, X(-250), "FC +2550 TO B.O.S")
    callouts_nc(sh, X(700) + 16 * s, [(X(300), Z(2570), ["L4 LED LINEAR 50, 3000 K", "OPAL DIFFUSER IN AL. PROFILE"]), (X(286), Z(2580), ["12 MM MgO RETURNS AT SLOT"]),
                                       (X(450), Z(2850), ["Ø8 GI ROD @1200"]), (X(150), Z(2572), ["C50x20 @400, MAIN @1200"]),
                                       (X(500), Z(2556), ["12.5 GYPSUM, PUTTY + PAINT"]), (X(40), Z(2575), ["25x25 ANGLE + UD CHANNEL"])])
    _ttl(sh, X(300), Z(3150) + 6 * s, "D4 - LINEAR SLOT, W BAND (READING)", f"SCALE 1:{s}")
    sh.text(X(-230), Z(3150) + 13 * s, "LEVELS: FC +2550 BAND, B.O.S +3000", 1.8, "A-ANNO-LEVL")


def _key(sh):
    g = geo()
    room = SimpleNamespace(rect=Rect(0, 0, g.W, g.H), name="BEDROOM 16'x15'")
    sh.key = (SimpleNamespace(footprint=Rect(-230, -150, g.W + 150, g.H + 230), rooms=[room]), room)


def _d5(sh, ox, oy):
    """Typical hanger fixing: anchor, soffit cleat, 8 dia rod, adjustable spring clip, V-carrier, C50x20, 12.5 board."""
    s = sh.scale
    X = lambda u: ox + u  # noqa: E731
    Z = lambda z: oy + z  # noqa: E731
    sl = Rect(X(-300), Z(1000), X(300), Z(1150)); sh.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL"); D._rcc_hatch(sh, sl)
    _brk(sh, X(-300), Z(1000), Z(1150)); _brk(sh, X(300), Z(1000), Z(1150))
    sh.rect(X(-7), Z(930), 14, 160, "A-CEIL"); sh.fill_rect(X(-7), Z(930), 14, 160, "metal")  # expansion anchor, 70 into the slab
    sh.rect(X(-45), Z(955), 90, 45, "A-CEIL"); sh.fill_rect(X(-45), Z(955), 90, 45, "metal")  # soffit cleat
    sh.line(X(-4), Z(955), X(-4), Z(760), "A-CEIL"); sh.line(X(4), Z(955), X(4), Z(760), "A-CEIL")  # the 8 dia rod, broken
    sh.line(X(-4), Z(700), X(-4), Z(600), "A-CEIL"); sh.line(X(4), Z(700), X(4), Z(600), "A-CEIL")
    sh.polyline([(X(-10), Z(760)), (X(10), Z(745)), (X(-10), Z(715)), (X(10), Z(700))], "A-ANNO", closed=False)
    sh.rect(X(-43), Z(575), 86, 25, "A-CEIL"); sh.fill_rect(X(-43), Z(575), 86, 25, "metal")  # adjustable spring clip (level adjuster)
    for k in range(4):
        yy = Z(578 + k * 6)
        sh.line(X(-30), yy, X(30), yy + 3, "A-CEIL")
    sh.rect(X(-19), Z(535), 38, 40, "A-CEIL"); sh.fill_rect(X(-19), Z(535), 38, 40, "metal")  # V-type main carrier, seen end-on
    sh.rect(X(-250), Z(515), 500, 20, "A-CEIL"); sh.fill_rect(X(-250), Z(515), 500, 20, "metal")  # C50x20 secondary, seen along
    sh.rect(X(-300), Z(502.5), 600, 12.5, "A-CEIL"); sh.fill_rect(X(-300), Z(502.5), 600, 12.5, "gypsum")
    for xx in (-230, 0, 230):
        sh.line(X(xx), Z(515), X(xx), Z(498), "A-CEIL")  # drywall screws 25 x 3.5
    d = _dm(sh)
    d("y", Z(502.5), Z(1000), X(-340), X(-300), "HANGER DROP, ADJUSTABLE")
    d("x", X(-250), X(250), Z(470), Z(502.5), "C50 CHANNEL @400 C/C")
    callouts_nc(sh, X(300) + 22 * s, [(X(-7), Z(1040), ["1 EXPANSION ANCHOR + SOFFIT CLEAT"]), (X(4), Z(850), ["2 8 DIA GI THREADED ROD", "@1200 C/C, FIRST 450 FROM WALL"]),
                                       (X(30), Z(587), ["3 ADJUSTABLE SPRING CLIP"]), (X(19), Z(555), ["4 V-TYPE MAIN CARRIER @1200"]),
                                       (X(250), Z(525), ["5 C50x20 SECONDARY @400"]), (X(250), Z(508), ["6 12.5 GYPSUM, SCREWS @230"])])
    _ttl(sh, X(0), Z(1150) + 10 * s, "D5 - TYPICAL HANGER FIXING", f"SCALE 1:{s}")


def _ruled(sh, ox, oy, cols, rows, title, rh):
    """A ruled table in real mm at the sheet's scale: column widths and row height in model units; rows[0] is the header."""
    s = sh.scale
    sh.text(ox, oy + rh * len(rows) + 3 * s, title, 3.2 if rh >= 8 * s else 2.5, "A-ANNO")
    tw = sum(cols)
    for r_i, row in enumerate(rows):
        y0 = oy + rh * (len(rows) - 1 - r_i)
        sh.line(ox, y0 + rh, ox + tw, y0 + rh, "A-LEGEND")
        x = ox
        for w_, tx in zip(cols, row):
            sh.line(x, y0, x, y0 + rh, "A-LEGEND")
            sh.text(x + 1.5 * s, y0 + rh / 2 - 0.9 * s, tx, 1.8, "A-LEGEND")
            x += w_
        sh.line(x, y0, x, y0 + rh, "A-LEGEND")
    sh.line(ox, oy, ox + tw, oy, "A-LEGEND")


def _schedule(sh, ox, oy):
    """Components schedule, ruled in real mm at the sheet's scale."""
    s = sh.scale
    _ruled(sh, ox, oy, [8 * s, 38 * s, 48 * s, 50 * s], [
        ("MARK", "COMPONENT", "SIZE / SPEC", "SPACING / USE"),
        ("1", "8 DIA THREADED ROD", "GI, HOT-DIP GALVANISED", "<=1200, 1ST <=450 FROM WALL"),
        ("2", "V-TYPE MAIN CARRIER", "GI DIRECT-CLIP CARRIER", "<=1200 C/C"),
        ("3", "C50x20 SECONDARY", "LIGHT-STEEL JOIST", "<=400 C/C"),
        ("4", "UD CHANNEL", "PERIMETER, 0.55 GI", "ALONG ALL WALLS"),
        ("5", "25x25 WALL ANGLE", "25x25x0.55 GI", "WITH 5 MM SHADOW REVEAL"),
        ("6", "12 MM MgO BOARD", "MAGNESIUM OXIDE BACKING", "CURVES, COVE, LIP, PANEL"),
        ("7", "12.5 GYPSUM BOARD", "FACE BOARD, PUTTY + EMULSION", "ALL VISIBLE FACES"),
        ("8", "LED PROFILE", "ALUMINIUM, 3000 K STRIP", "COVE, SLOT 50, PANEL EDGE")], "COMPONENTS SCHEDULE", 8 * s)


def _details_sheet(scale: int, key: str, name: str, title: str, sub: str, parts) -> D.Sheet:
    sh = D.Sheet(name, title, scale)
    for fn, ox, oy in parts(scale):
        fn(sh, ox, oy)
    _key(sh)
    _frame_n(sh, key, sub)
    return sh


def _detail_one(scale: int, n: int) -> D.Sheet:
    s = scale
    fn, ox, name, sub = {1: (_d1, 14 * s, "D1 - BAND SOFT CORNICE + COVE", "C1. DETAIL D1"), 2: (_d2, 500 + 14 * s, "D2 - FLOATING PANEL EDGE", "C2. DETAIL D2"),
                         3: (_d3, 300 + 14 * s, "D3 - CURTAIN POCKET", "C3. DETAIL D3"), 4: (_d4, 300 + 14 * s, "D4 - LINEAR SLOT", "C4. DETAIL D4")}[n]
    sh = D.Sheet(f"halo-detail-{n}", f"HALO TIERS - C{n}. {name}", scale)
    fn(sh, ox, 0)
    _key(sh)
    _frame_n(sh, f"C{n}", sub)
    return sh


def _detail5(scale: int) -> D.Sheet:
    s = scale
    sh = D.Sheet("halo-detail-5", "HALO TIERS - C5. HANGER FIXING + COMPONENTS", scale)
    _d5(sh, 400 + 0 * s, 0)
    _schedule(sh, 1150, 150)
    _key(sh)
    _frame_n(sh, "C5", "C5. D5 HANGER FIXING, SCHEDULE")
    return sh


# -- D. wall elevations ---------------------------------------------------------------------------------------------

def _emit(dst, src, dx, dy):
    for e in src.entities:
        v = e.values
        if e.kind == "LINE":
            nv = (v[0] + dx, v[1] + dy, v[2] + dx, v[3] + dy)
        elif e.kind == "SOLID":
            nv = tuple((x + dx, y + dy) for x, y in v)
        else:
            nv = (v[0] + dx, v[1] + dy) + tuple(v[2:])
        dst.entities.append(D.Entity(e.kind, nv, e.layer))


def _lvl_right(sh, x, levels):
    s = sh.scale
    order = sorted(range(len(levels)), key=lambda i: levels[i][0])
    ys = D._spread([levels[i][0] for i in order], 3.4 * s)
    for k, i in enumerate(order):
        z, label = levels[i]
        sh.polyline([(x, z), (x + 1.2 * s, z + 2.0 * s), (x - 1.2 * s, z + 2.0 * s)], "A-ANNO-LEVL")
        sh.line(x, z, x + 4 * s, ys[k], "A-ANNO-LEVL")
        sh.text(x + 4.5 * s, ys[k] - 0.7 * s, label, 1.8, "A-ANNO-LEVL")


def _elev(sh, ox, oy, name, title, L, wl, wr, mapu, extras):
    g = geo()
    s = sh.scale
    t = D.Sheet("t", "t", s)
    Z = 2550.0
    t.fill_rect(0, 0, L, Z, "paint")
    for x0, w in ((-wl, wl), (L, wr)):
        q = Rect(x0, -150, x0 + w, 3150)
        t.rect(q.x0, q.y0, q.w, q.h, "A-WALL"); D._hatch_region(t, q, [], 1.2 * s, "A-WALL-PATT")
    sl = Rect(-wl, 3000, L + wr, 3150); t.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL"); D._rcc_hatch(t, sl)
    t.rect(-wl, -150, L + wl + wr, 150, "A-FLOR"); D._hatch_region(t, Rect(-wl, -150, L + wr, 0), [], 1.0 * s, "A-FLOR-PATT")
    t.line(0, 0, L, 0, "A-FLOR"); t.line(0, 100, L, 100, "A-FLOR")
    t.line(0, Z, L, Z, "A-CEIL"); t.rect(0, Z, L, BT, "A-CEIL"); t.fill_rect(0, Z, L, BT, "gypsum")
    clip = extras.get("clip")  # (lo, hi): the beam box hides the cornice there
    spans = [(0, L)] if not clip else [(0, clip[0]), (clip[1], L)]
    for a, c in spans:
        t.rect(a, 2550, c - a, 150, "A-CEIL"); t.fill_rect(a, 2550, c - a, 150, "laminate")
        t.rect(a, 2700, c - a, 100, "A-CEIL"); t.fill_rect(a, 2700, c - a, 100, "texture")
        t.dashed(a + 20, 2750, c - 20, 2750, "E-LITE", 1.5, 1.0)
    if clip:
        t.rect(clip[0], 2550, clip[1] - clip[0], 150, "A-CEIL"); t.fill_rect(clip[0], 2550, clip[1] - clip[0], 150, "tile")
        t.text((clip[0] + clip[1]) / 2, 2600, "BEAM BOX +2550", 1.8, "A-CEIL", "center")
    inner = max(L - 900, 0)
    n = max(1, math.ceil(inner / 1200))
    for k in range(n + 1):  # the hangers in the void
        hx = 450 + inner * k / n
        t.line(hx, 2812.5 + 35, hx, 3000, "A-CEIL")
    for u in extras.get("panel", []):  # the floating panel's edge, in front of the cornice
        t.rect(u[0], 2620, u[1] - u[0], BT, "A-CEIL"); t.fill_rect(u[0], 2620, u[1] - u[0], BT, "linen")
    for u in extras.get("cob", []):  # adjustable COB trims, flush in the band
        t.rect(u - 45, 2537.5, 90, 12.5, "E-LITE")
    if "fan" in extras:
        fx = extras["fan"]
        t.line(fx, 2540, fx, 2620, "A-FURN"); t.rect(fx - 110, 2470, 220, 70, "A-FURN"); t.rect(fx - 610, 2450, 1220, 20, "A-FURN")
        t.fill_rect(fx - 610, 2450, 1220, 20, "wood")
    for u in extras.get("pend", []):
        F._pendant(t, u, 2550, 1700)
    if "window" in extras:
        a, c = extras["window"]
        F._window_elev(t, a, c - a, 900, 2100, True)
        t.text((a + c) / 2, 2150 + 30, "CURTAIN POCKET 200 ABOVE", 1.8, "A-ANNO", "center")
    if "door" in extras:
        F._door_elev(t, extras["door"][0], 900)
    if "bed" in extras:
        a, c = extras["bed"]
        F._headboard(t, a, c, 300, 1150)
        t.rect(a, 120, c - a, 180, "A-FURN"); t.fill_rect(a, 120, c - a, 180, "wood")
        t.text((a + c) / 2, 1250, "BED HEAD 1800", 2.0, "A-ANNO", "center")
        for tb in extras["tables"]:
            F._bedside(t, tb, 450)
    _emit(sh, t, ox, oy)
    levels = [(oy + 0.0, "FFL +/-0.00"), (oy + 2550, "FC +2550"), (oy + 2620, "PANEL +2620"), (oy + 2700, "TIER 2 +2700"), (oy + 2800, "COVE +2800"), (oy + 3000, "B.O.S +3000")]
    _lvl_right(sh, ox + L + wr + 4 * s, levels)
    D._dim_chain(sh, "x", [ox + p for p in extras["chain"]], oy - 150 - 8 * s, oy - 150)
    D._dim_chain(sh, "x", [ox, ox + L], oy - 150 - 15 * s, oy - 150)
    D._dim_chain(sh, "y", [oy + z for z in extras.get("zs", [0, 2550, 3000])], ox - wl - 8 * s, ox - wl)
    F._title(sh, ox + L / 2, oy - 150 - 25 * s, title, f"SCALE 1:{s}")
    for u in extras.get("cob", []):  # light tags
        sh.text(ox + u, oy + 2370, "L1", 1.8, "A-ANNO", "center")
    for u in extras.get("pend", []):
        sh.text(ox + u + 110, oy + 1900, "L2", 1.8, "A-ANNO")
    if "fan" in extras:
        sh.text(ox + extras["fan"], oy + 2300, "FAN", 1.8, "A-ANNO", "center")
    if extras.get("panel"):
        u = extras["panel"][0][0] + 150
        sh.line(ox + u, oy + 2622, ox + u, oy + 2420, "A-ANNO")
        sh.text(ox + u + 30, oy + 2380, "L5", 1.8, "A-ANNO")
    for gx, gl in ((ox - wl / 2, extras["grid"][0]), (ox + L + wr / 2, extras["grid"][1])):  # grid bubbles at the wall ends
        sh.line(gx, oy + 3150, gx, oy + 3150 + 3 * s, "A-ANNO")
        sh.circle(gx, oy + 3150 + 5.4 * s, 2.4 * s, "A-ANNO"); sh.text(gx, oy + 3150 + 4.6 * s, gl, 2.0, "A-ANNO", "center")


def _elev_defs() -> dict:
    g = geo()
    W, H = g.W, g.H
    lx = [450] + g.lx + [W - 450]
    ly = [450] + g.ly + [H - 450]
    fan = g.panel.cx
    ux = lambda ys: [H - y for y in ys]  # noqa: E731
    pend = [g.pend[0][1], g.pend[1][1]]
    return {
        "A": ("ELEVATION A - NORTH WALL (WINDOW), GRIDS 1-2", W, 230, 150,
              {"window": g.win, "cob": lx, "pend": [375], "fan": fan, "panel": [(g.panel.x0, g.panel.x1)], "chain": [0, g.win[0], g.win[1], W],
               "zs": [0, 900, 2100, 2550, 2700, 3000], "grid": ("1", "2")}),
        "B": ("ELEVATION B - EAST WALL (AC SIDE), GRIDS B-A", H, 230, 150,
              {"cob": ux(ly), "pend": ux(pend), "fan": H - g.cy, "panel": [(H - g.panel.y1, H - g.panel.y0)], "chain": [0, 600, H - 600, H],
               "zs": [0, 2550, 2700, 3000], "grid": ("B", "A")}),
        "C": ("ELEVATION C - SOUTH WALL (DOOR), GRIDS 2-1", W, 150, 230,
              {"door": (W - g.door[1], W - g.door[0]), "cob": [W - x for x in lx], "pend": [W - 375], "fan": W - fan,
               "panel": [(W - g.panel.x1, W - g.panel.x0)], "chain": [0, W - g.door[1], W - g.door[0], W], "zs": [0, 2100, 2550, 2700, 3000], "grid": ("2", "1")}),
        "D": ("ELEVATION D - WEST WALL (BED HEAD), GRIDS A-B", H, 150, 230,
              {"cob": ly, "pend": pend, "fan": g.cy, "panel": [(g.panel.y0, g.panel.y1)], "bed": g.bed, "tables": [g.bed[0] - 450, g.bed[1]],
               "chain": [0, g.bed[0] - 450, g.bed[0], g.bed[1], g.bed[1] + 450, H], "zs": [0, 300, 1150, 2550, 2700, 3000], "grid": ("A", "B")}),
    }


def _elev_sheet(walls: str, scale: int, key: str) -> D.Sheet:
    s = scale
    defs = _elev_defs()
    sh = D.Sheet("halo-elev-" + key.lower(), f"HALO TIERS - {key}. WALL ELEVATIONS " + " AND ".join(walls), scale)
    rowh = 3300 + 36 * s
    for i, w in enumerate(walls):
        title, L, wl, wr, ex = defs[w]
        _elev(sh, 0, -i * rowh, w, title, L, wl, wr, None, ex)
    _key(sh)
    _frame_n(sh, key, f"{key}. WALL ELEVATIONS " + " AND ".join(walls))
    return sh


# -- the set ----------------------------------------------------------------------------------------------------------

_ORDER: list[str] = []


def _frame_n(sh, key, sub):
    D._frame(sh, PROJECT, f"CD-{_ORDER.index(key) + 1:02d}", len(_ORDER), sub)


def halo_tiers_sheets(width_mm: float = 4877, depth_mm: float = 4572) -> list[D.Sheet]:
    """The set: A reflected ceiling plan, B1/B2 sections, C1-C3 details and schedule, D elevations (two walls per sheet when
    they fit A3 at 1:25, else one wall per sheet); each as a line sheet followed by its superhatch twin."""
    if (width_mm, depth_mm) != (4877, 4572):
        raise ValueError("HALO TIERS is set out for the 4877 x 4572 room only")
    _ORDER[:] = ["A", "A2", "B1", "B2", "C1", "C2", "C3", "C4", "C5", "D1", "D2"]
    try:
        _elev_sheet("AB", 25, "D1")
        elev = [(lambda sc, k=k, w=w: _elev_sheet(w, sc, k), (25,)) for k, w in (("D1", "AB"), ("D2", "CD"))]
    except D.SheetFitError:
        _ORDER[:] = ["A", "A2", "B1", "B2", "C1", "C2", "C3", "C4", "C5", "D1", "D2", "D3", "D4"]
        elev = [(lambda sc, k=k, w=w: _elev_sheet(w, sc, k), (25,)) for k, w in (("D1", "A"), ("D2", "B"), ("D3", "C"), ("D4", "D"))]
    out: list[D.Sheet] = []
    builds = [(_plan, (25,)), (_frame_plan, (25, 50)), (lambda sc: _sec("A", sc), (20, 25)), (lambda sc: _sec("B", sc), (20, 25))]
    builds += [(lambda sc, n=n: _detail_one(sc, n), (5, 10, 20)) for n in (1, 2, 3, 4)]
    builds += [(_detail5, (5, 10, 20))] + elev
    for build, scales in builds:
        run = lambda b=build, sc=scales: fit(b, sc)  # noqa: E731
        out += [run(), D._superhatch(run)()]
    return out
