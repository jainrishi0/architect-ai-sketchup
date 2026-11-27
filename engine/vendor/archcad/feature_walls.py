"""Designed interior elevations and joinery details, drawn the way an interior designer's working drawings are: the
bedroom's headboard wall and the living room's TV wall at 1:25, and a wardrobe's joinery sheet.

Each feature-wall elevation shows the room's construction around the wall (the cut side walls hatched, the RCC slab
and its beams, the gypsum false ceiling with its cove and concealed LED strip, the skirting), level markers (finish
floor, headboard or TV level, false ceiling, slab), the designed wall itself (a fluted arch panel or a stone panel,
moulded wall panelling, an upholstered headboard, bedside units with drawers and knobs, pendant lights, a 65 inch TV,
a floating unit, display shelves, the door with its handle, curtains at the window), material callouts on leaders,
dimension chains of every element and the overall width, a material legend and notes.

The wardrobe sheet carries its front elevation (moulded shutters, loose handles, loft), its internal elevation
(partitions, hanging rail, shelves at their pitch, drawers on soft-close channels, profile lights), its plan section
with board thicknesses and shutter swings, and a section through a bedside unit's drawers.

Sizes come from `standards.json` (joinery, finishes) and the furniture plan; the design moves are the common Indian
residential ones. Everything is drawn from dimensions here (no third-party geometry)."""
from __future__ import annotations

import math
from typing import Any

from archcad.building import Building, Rect, Room

SLAB_T, BEAM_D, BEAM_W, WALL_T = 150.0, 450.0, 230.0, 230.0


def _d():  # the drawing module, imported late (it imports this one)
    from archcad import drawing
    return drawing


def _std() -> dict:
    return _d().standards_data()


# -- shared pieces --------------------------------------------------------------------------------------------------

def _shell(sheet: Any, L: float, soffit: float, fc: float, cove: float = 300.0, ox: float = 0.0, oy: float = 0.0,
           skirting: bool = True, floor: bool = True, beam_d: float = BEAM_D) -> None:
    """The room around the elevated wall, its wall starting at (ox, oy): cut side walls, the slab and its beams, the
    false ceiling (with its cove and LED strip where `cove` > 0, else a flat board on its hangers), the floor and the
    skirting."""
    D = _d()
    s = sheet.scale
    sheet.fill_rect(ox, oy, L, fc, "paint")  # superhatch: the wall's paint behind everything standing on it
    for x0 in (ox - WALL_T, ox + L):  # cut walls at both ends, hatched
        r = Rect(x0, oy - 150, x0 + WALL_T, oy + soffit + SLAB_T)
        sheet.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
        D._hatch_region(sheet, r, [], 1.2 * s, "A-WALL-PATT")  # brick: 45-degree lines
    slab = Rect(ox - WALL_T, oy + soffit, ox + L + WALL_T, oy + soffit + SLAB_T)
    sheet.rect(slab.x0, slab.y0, slab.w, slab.h, "A-WALL")
    D._rcc_hatch(sheet, slab)  # RCC: aggregate
    for x0 in (ox, ox + L - BEAM_W):  # beams under the slab at the wall ends
        bm = Rect(x0, oy + soffit - beam_d, x0 + BEAM_W, oy + soffit)
        sheet.rect(bm.x0, bm.y0, bm.w, bm.h, "S-BEAM")
        D._rcc_hatch(sheet, bm)  # RCC beam: aggregate
    sheet.rect(ox, oy + fc, L, 12, "A-CEIL")  # 12 mm board at the false ceiling level
    sheet.fill_rect(ox, oy + fc, L, 12, "gypsum")
    if cove > 0:
        for x0, sgn in ((ox, 1), (ox + L, -1)):  # the cove: a drop along each end, the LED strip behind its lip
            lip = x0 + sgn * cove
            sheet.polyline([(x0, oy + fc - 100), (lip, oy + fc - 100), (lip, oy + fc - 40), (lip - sgn * 60, oy + fc - 40)], "A-CEIL", closed=False)
            sheet.dashed(x0 + sgn * 40, oy + fc - 70, lip - sgn * 80, oy + fc - 70, "E-LITE", 1, 0.7)
            for r_ in (140.0, 220.0):  # the LED's glow washing the ceiling
                sheet.arc(lip - sgn * 60, oy + fc - 60, r_, 20 if sgn > 0 else 100, 80 if sgn > 0 else 160, "E-LITE")
        sheet.line(ox, oy + fc - 100, ox, oy + fc, "A-CEIL")
        sheet.line(ox + L, oy + fc - 100, ox + L, oy + fc, "A-CEIL")
    else:  # a flat false ceiling hung from the slab on GI hangers: the first and last 450 from the walls, at most 1200 apart
        inner = max(L - 900, 0.0)
        n = max(1, math.ceil(inner / 1200)) if inner > 0 else 0
        xs = [450.0 + inner * k / n for k in range(n + 1)] if n else [L / 2]
        for x_ in xs:
            hx = ox + x_
            sheet.line(hx, oy + fc + 12, hx, oy + soffit, "A-CEIL")
        sheet.line(ox, oy + fc + 12 + 45, ox + L, oy + fc + 12 + 45, "A-CEIL")  # the 45 intermediate channel
    if floor:  # the floor slab (a sunken wet-room floor draws its own build-up instead)
        sheet.rect(ox - WALL_T - 3 * s, oy - 150, L + 2 * WALL_T + 6 * s, 150, "A-FLOR")
        D._hatch_region(sheet, Rect(ox - WALL_T - 3 * s, oy - 150, ox + L + WALL_T + 3 * s, oy), [], 1.0 * s, "A-FLOR-PATT")
    if skirting:
        sheet.line(ox, oy + 100, ox + L, oy + 100, "A-FLOR")  # skirting 100
    sheet.line(ox, oy, ox + L, oy, "A-FLOR")


def tile_grid(sheet: Any, ox: float, oy: float, L: float, z0: float, z1: float, tw: float, th: float,
              holes: list[tuple[float, float, float, float]], layer: str = "A-ELEV-PATT") -> None:
    """Wall tiles tw x th laid from z0 to z1 on a wall starting at (ox, oy), joints staggered by half a tile, stopping
    at the holes (u0, u1, z0, z1 in wall coordinates: fittings standing in front, openings)."""
    from archcad.native import hatch_rects
    for q in hatch_rects(Rect(ox, oy + z0, ox + L, oy + z1), [Rect(ox + a, oy + h0, ox + c, oy + h1) for a, c, h0, h1 in holes]):
        sheet.fill_rect(q.x0, q.y0, q.w, q.h, "tile")  # superhatch: the tiled area

    def free(u0: float, u1: float, z: float) -> list[tuple[float, float]]:  # [u0, u1] at height z less the holes
        out = [(u0, u1)]
        for a, c, h0, h1 in holes:
            if h0 < z < h1:
                out = [piece for p, q in out for piece in ((p, min(q, a)), (max(p, c), q)) if piece[1] - piece[0] > 5]
        return out
    z, row = z0, 0
    while z <= z1 + 1:
        for p, q in free(0.0, L, z):
            sheet.line(ox + p, oy + z, ox + q, oy + z, layer)
        if z + 1 < z1:
            zt = min(z + th, z1)
            u = (tw / 2 if row % 2 else 0.0) + tw
            while u < L - 5:
                zm = (z + zt) / 2
                if not any(a < u < c and h0 < zm < h1 for a, c, h0, h1 in holes):
                    sheet.line(ox + u, oy + z, ox + u, oy + zt, layer)
                u += tw
        z += th
        row += 1


def _levels_left(sheet: Any, x: float, levels: list[tuple[float, str, str]]) -> None:
    """Level markers on the left: a filled-look triangle, the value, and the level's name under it."""
    s = sheet.scale
    for z, value, name in levels:
        sheet.polyline([(x, z), (x - 1.4 * s, z + 2.2 * s), (x + 1.4 * s, z + 2.2 * s)], "A-ANNO-LEVL")
        sheet.line(x - 1.4 * s, z, x + 18 * s, z, "A-ANNO-LEVL")
        sheet.text(x + 3 * s, z + 0.8 * s, value, 2.2, "A-ANNO-LEVL")
        sheet.text(x + 3 * s, z - 3.2 * s, name, 1.8, "A-ANNO-LEVL")


def _callouts(sheet: Any, x_text: float, items: list[tuple[float, float, list[str]]], floor: float | None = None,
              elbow: bool = False) -> float | None:
    """Material callouts down the right side: a dot on the element, a leader to its label, labels kept apart and in
    the order of their elements. With `elbow` each leader runs level from its dot to a common bend in the margin and
    then slants to its label: level runs never cross, and the slants keep the elements' order, so no leaders cross."""
    D = _d()
    s = sheet.scale
    items = sorted(items, key=lambda t: -t[1])
    ys: list[float] = []
    for k, (_, y, lines) in enumerate(items):  # each label clear of the one above it (its lines, then a gap)
        ys.append(min(y, ys[-1] - (len(items[k - 1][2]) * 3.2 + 2.5) * s) if ys else y)
    if floor is not None and items and ys[-1] - (len(items[-1][2]) - 1) * 3.2 * s < floor:  # the column ends above
        up = floor - (ys[-1] - (len(items[-1][2]) - 1) * 3.2 * s)  # `floor`: lift it all, the leaders take it
        ys = [y + up for y in ys]
    xe = x_text - 10 * s
    for (x, y, lines), ty in zip(items, ys):
        sheet.circle(x, y, 0.5 * s, "A-ANNO")
        if elbow and x < xe - 2 * s:
            sheet.line(x, y, xe, y, "A-ANNO")
            sheet.line(xe, y, x_text - 4 * s, ty, "A-ANNO")
        else:
            sheet.line(x, y, x_text - 4 * s, ty, "A-ANNO")
        sheet.line(x_text - 4 * s, ty, x_text - 1 * s, ty, "A-ANNO")
        for k, ln in enumerate(lines):
            sheet.text(x_text, ty - 0.8 * s - k * 3.2 * s, ln, 2.0 if k == 0 else 1.8, "A-ANNO")
    _ = D
    return ys[-1] - (len(items[-1][2]) - 1) * 3.2 * s - 1.0 * s if items else None  # the lowest label's bottom


def _legend(sheet: Any, x: float, y: float, rows: list[tuple[str, str]], title: str = "MATERIAL LEGEND:") -> None:
    """A material legend: a swatch with its pattern, and the material's name."""
    s = sheet.scale
    sheet.text(x, y, title, 2.5, "A-LEGEND")
    sheet.line(x, y - 0.8 * s, x + 30 * s, y - 0.8 * s, "A-LEGEND")
    for k, (pattern, name) in enumerate(rows):
        yy = y - (6 + 6 * k) * s
        sw = Rect(x, yy, x + 10 * s, yy + 4 * s)
        sheet.rect(sw.x0, sw.y0, sw.w, sw.h, "A-LEGEND")
        if pattern == "cross":
            for i in range(1, 6):
                sheet.line(sw.x0 + sw.w * i / 6, sw.y0, sw.x0, sw.y0 + sw.h * i / 6 * 1.0, "A-LEGEND")
                sheet.line(sw.x0 + sw.w * i / 6, sw.y1, sw.x1, sw.y0 + sw.h * i / 6, "A-LEGEND")
        elif pattern == "band":
            sheet.line(sw.x0, sw.cy, sw.x1, sw.cy, "A-LEGEND")
            sheet.line(sw.x0, sw.cy + 0.6 * s, sw.x1, sw.cy + 0.6 * s, "A-LEGEND")
        elif pattern == "grid":
            for i in range(1, 4):
                sheet.line(sw.x0 + sw.w * i / 4, sw.y0, sw.x0 + sw.w * i / 4, sw.y1, "A-LEGEND")
            sheet.line(sw.x0, sw.cy, sw.x1, sw.cy, "A-LEGEND")
        elif pattern == "flute":
            for i in range(1, 10):
                sheet.line(sw.x0 + sw.w * i / 10, sw.y0, sw.x0 + sw.w * i / 10, sw.y1, "A-LEGEND")
        elif pattern == "dots":
            for i in range(1, 6):
                for j in range(1, 3):
                    sheet.circle(sw.x0 + sw.w * i / 6, sw.y0 + sw.h * j / 3, 0.15 * s, "A-LEGEND")
        elif pattern == "diag":
            for i in range(1, 6):
                sheet.line(sw.x0 + sw.w * (i - 1) / 5, sw.y0, sw.x0 + sw.w * i / 5, sw.y1, "A-LEGEND")
        elif pattern == "vein":
            sheet.polyline([(sw.x0, sw.y0 + sw.h * 0.2), (sw.x0 + sw.w * 0.4, sw.y0 + sw.h * 0.6), (sw.x1, sw.y0 + sw.h * 0.7)], "A-LEGEND", closed=False)
        sheet.text(x + 13 * s, yy + 1.2 * s, name, 2.0, "A-LEGEND")


def _title(sheet: Any, cx: float, y: float, text: str, scale_txt: str) -> None:
    s = sheet.scale
    sheet.text(cx, y, text, 3.2, "A-ANNO", "center")
    w = len(text) * 0.95 * 3.2 * s
    sheet.line(cx - w / 2, y - 1.2 * s, cx + w / 2, y - 1.2 * s, "A-ANNO")
    sheet.text(cx, y - 5 * s, scale_txt, 2.2, "A-ANNO", "center")


def _fill_under(sheet: Any, top: list[tuple[float, float]], z0: float, material: str) -> None:
    """Superhatch a panel with a shaped top (an arch, a wavy headboard): vertical strips from z0 up to the outline."""
    for (xa, za), (xb, zb) in zip(top, top[1:]):
        if xb > xa and min(za, zb) > z0:
            sheet.fill([(xa, z0), (xb, z0), (xb, zb), (xa, za)], material)


def _fluting(sheet: Any, x0: float, x1: float, z0: float, top, pitch: float = 45.0, layer: str = "A-ELEV-PATT") -> None:
    """Vertical flutes from z0 up to top(x) (a function, for an arched panel)."""
    x = x0 + pitch
    while x < x1 - pitch / 2:
        sheet.line(x, z0, x, top(x), layer)
        x += pitch


def _moulding(sheet: Any, x0: float, z0: float, w: float, h: float, layer: str = "A-ELEV") -> None:
    """A classical wall moulding frame: two nested rectangles."""
    if w > 200 and h > 200:
        sheet.rect(x0, z0, w, h, layer)
        sheet.rect(x0 + 30, z0 + 30, w - 60, h - 60, layer)


def _pendant(sheet: Any, x: float, fc: float, z: float) -> None:
    """A pendant light: the drop cord from the false ceiling, a canopy, an elongated glass with a cross glint."""
    sheet.rect(x - 40, fc - 15, 80, 15, "E-LITE")
    sheet.line(x, fc - 15, x, z + 260, "E-LITE")
    sheet.polyline([(x, z + 260), (x + 45, z + 130), (x, z), (x - 45, z + 130)], "E-LITE")
    sheet.line(x - 70, z + 130, x + 70, z + 130, "E-LITE")


def _bedside(sheet: Any, x: float, w: float, h: float = 550.0) -> None:
    """A bedside unit on a recessed plinth: the carcass, two drawers with round knobs."""
    sheet.fill_rect(x, 80, w, h - 80, "veneer")
    sheet.rect(x + 30, 0, w - 60, 80, "A-FURN")
    sheet.rect(x, 80, w, h - 80, "A-FURN")
    zz = [80 + (h - 80) * k / 2 for k in range(3)]
    for a, c in zip(zz, zz[1:]):
        sheet.rect(x + 20, a + 15, w - 40, c - a - 30, "A-FURN")
        sheet.circle(x + w / 2, (a + c) / 2, 22, "A-FURN")
        sheet.circle(x + w / 2, (a + c) / 2, 9, "A-FURN")


def _bed_front(sheet: Any, x0: float, x1: float) -> None:
    """A bed seen from its foot: the base on legs, the mattress, the duvet draped with a soft hem, pillows, a cushion."""
    w = x1 - x0
    sheet.fill_rect(x0, 120, w, 200, "wood")
    sheet.fill_rect(x0 - 20, 320, w + 40, 200, "linen")
    sheet.fill_rect(x0 - 30, 400, w + 60, 90, "fabric")
    sheet.rect(x0 + 40, 0, 60, 120, "A-FURN")
    sheet.rect(x1 - 100, 0, 60, 120, "A-FURN")
    sheet.rect(x0, 120, w, 200, "A-FURN")  # base
    sheet.polyline([(x0 + 10, 320), (x0 + 10, 470), (x0 + 40, 500), (x1 - 40, 500), (x1 - 10, 470), (x1 - 10, 320)], "A-FURN", closed=False)
    hem = [(x0 - 20, 360)]  # the duvet's hem, softly scalloped
    n = max(6, int(w / 160))
    for k in range(n + 1):
        hem.append((x0 - 20 + (w + 40) * k / n, 330 + (25 if k % 2 else 0)))
    sheet.polyline(hem + [(x1 + 20, 360), (x1 + 20, 520), (x0 - 20, 520)], "A-FURN")
    for k in range(1, 4):  # folds
        xx = x0 + w * k / 4
        sheet.line(xx, 340, xx + 40, 500, "A-FURN")
    pw = min(650.0, (w - 200) / 2)
    for px in (x0 + 80, x1 - 80 - pw):  # pillows, rounded
        sheet.polyline([(px, 520), (px + 20, 640), (px + pw / 2, 670), (px + pw - 20, 640), (px + pw, 520)], "A-FURN", closed=False)
    cx = (x0 + x1) / 2
    sheet.polyline([(cx - 200, 520), (cx - 180, 610), (cx + 180, 610), (cx + 200, 520)], "A-FURN", closed=False)  # cushion
    sheet.rect(x0 - 30, 400, w + 60, 90, "A-FURN")  # a throw across the bed, its fringe hanging at the sides
    for xe, sg in ((x0 - 30, -1), (x1 + 30, 1)):
        for k in range(4):
            sheet.line(xe, 405 + k * 25, xe + sg * 40, 395 + k * 25, "A-FURN")


def _headboard(sheet: Any, x0: float, x1: float, z0: float, top: float) -> None:
    """An upholstered headboard with a soft, flowing top and channel tufting."""
    w = x1 - x0
    pts = [(x0, z0)]
    n = 24
    for k in range(n + 1):
        t = k / n
        z = top - 160 + 120 * math.sin(math.pi * t) + 70 * math.sin(3 * math.pi * t + 0.6)
        pts.append((x0 + w * t, z))
    pts.append((x1, z0))
    _fill_under(sheet, pts[1:-1], z0, "fabric")
    sheet.polyline(pts, "A-FURN")
    sheet.polyline([(px, z - 45) for px, z in pts[2:-2]], "A-FURN", closed=False)  # the piping inside the edge

    def top_at(xx: float) -> float:
        t = (xx - x0) / w
        return top - 160 + 120 * math.sin(math.pi * t) + 70 * math.sin(3 * math.pi * t + 0.6)
    pitch = 180.0  # diamond tufting: buttons on a staggered grid, quilting lines between them
    rows = int((top - z0) / pitch) + 1
    buttons = []
    for i in range(rows):
        zz = z0 + 380 + i * pitch * 0.8
        off = pitch / 2 if i % 2 else 0.0
        xx = x0 + 90 + off
        while xx < x1 - 90:
            if zz < top_at(xx) - 110:
                buttons.append((xx, zz))
                sheet.circle(xx, zz, 12, "A-FURN")
            xx += pitch
    have = set((round(bx_), round(bz_)) for bx_, bz_ in buttons)
    for bx_, bz_ in buttons:
        for dx in (pitch / 2, -pitch / 2):
            nb = (round(bx_ + dx), round(bz_ + pitch * 0.8))
            if nb in have:
                sheet.line(bx_ + dx * 0.12, bz_ + 18, bx_ + dx * 0.88, bz_ + pitch * 0.8 - 18, "A-ELEV-PATT")


def _door_elev(sheet: Any, x: float, w: float, h: float = 2100.0) -> None:
    """A flush door in its frame: the architrave, the shutter, a lever handle."""
    sheet.fill_rect(x - 60, 0, w + 120, h + 60, "veneer")
    sheet.rect(x - 60, 0, w + 120, h + 60, "A-ELEV")
    sheet.rect(x, 0, w, h, "A-ELEV")
    sheet.rect(x + 40, 40, w - 80, h - 80, "A-ELEV")
    hx = x + w - 120
    sheet.rect(hx - 15, 950, 30, 150, "A-ELEV")
    sheet.line(hx, 1050, hx - 140, 1050, "A-ELEV")
    sheet.line(hx, 1035, hx - 140, 1035, "A-ELEV")


def _window_elev(sheet: Any, x: float, w: float, sill: float, head: float, curtains: bool = True) -> None:
    sheet.fill_rect(x + 50, sill + 50, w - 100, head - sill - 100, "glass")
    if curtains:
        for cx0, cx1 in ((x - 250, x + 150), (x + w - 150, x + w + 250)):
            sheet.fill_rect(cx0, 50, cx1 - cx0, head + 150, "linen")
    sheet.rect(x, sill, w, head - sill, "A-ELEV")
    sheet.rect(x + 50, sill + 50, w - 100, head - sill - 100, "A-ELEV-GLAZ")
    n = max(2, round(w / 600))
    for k in range(1, n):
        sheet.line(x + w * k / n, sill + 50, x + w * k / n, head - 50, "A-ELEV-GLAZ")
    if curtains:  # sheer curtains gathered at both sides, pleats as soft verticals
        for cx0, cx1 in ((x - 250, x + 150), (x + w - 150, x + w + 250)):
            sheet.rect(cx0, 50, cx1 - cx0, head + 200 - 50, "A-ELEV")
            for k in range(1, 6):
                xx = cx0 + (cx1 - cx0) * k / 6
                sheet.polyline([(xx, 60), (xx + 15, (head + 200) * 0.5), (xx, head + 140)], "A-ELEV-PATT", closed=False)
        sheet.line(x - 300, head + 200, x + w + 300, head + 200, "A-ELEV")  # the curtain track


def _j(k: float) -> float:
    """A repeatable jitter in [0, 1) (so a drawing never changes between runs)."""
    v = math.sin(k * 12.9898 + 78.233) * 43758.5453
    return v - math.floor(v)


def _veins(sheet: Any, x0: float, x1: float, z0: float, z1: float, seed: int, avoid) -> None:
    """Marble veining over one slab: two long veins meandering down across it, each with a fine branch."""
    w = x1 - x0
    for v in range(2):
        x = x0 + w * (0.2 + 0.6 * _j(seed * 7 + v))
        pts = [(x, z1 - 30)]
        n = 14
        for k in range(1, n + 1):
            x = min(max(x + w * (_j(seed * 31 + v * 17 + k) - 0.5) * 0.22, x0 + 25), x1 - 25)
            pts.append((x, z1 - 30 - (z1 - z0 - 60) * k / n))
        for (ax, az), (bx, bz) in zip(pts, pts[1:]):
            if not (avoid(ax, az) or avoid(bx, bz)):
                sheet.line(ax, az, bx, bz, "A-ELEV-PATT")
        k0 = 3 + int(_j(seed + v) * 6)  # a branch splitting off the vein
        bx_, bz_ = pts[k0]
        for k in range(1, 5):
            nx = min(max(bx_ + w * 0.07 * (1 if v else -1) + w * (_j(seed + k * 3 + v) - 0.5) * 0.08, x0 + 25), x1 - 25)
            nz = bz_ - (z1 - z0) * 0.05
            if not (avoid(bx_, bz_) or avoid(nx, nz)):
                sheet.line(bx_, bz_, nx, nz, "A-ELEV-PATT")
            bx_, bz_ = nx, nz


def _stipple(sheet: Any, x0: float, x1: float, z0: float, z1: float, skip) -> None:
    """Textured paint: a dense, irregular stipple."""
    k = 0
    z = z0 + 40
    while z < z1 - 30:
        x = x0 + 30 + 35 * _j(z)
        while x < x1 - 30:
            k += 1
            px, pz = x + 30 * _j(k), z + 30 * _j(k + 0.5)
            if not skip(px):
                sheet.circle(px, pz, 4 + 4 * _j(k + 0.25), "A-ELEV-PATT")
            x += 70
        z += 70


def _fan(sheet: Any, x: float, fc: float) -> None:
    """A ceiling fan seen from the side: the canopy, the downrod, the motor and two tapered blades."""
    sheet.rect(x - 60, fc - 40, 120, 40, "E-LITE")
    sheet.line(x - 10, fc - 40, x - 10, fc - 260, "E-LITE")
    sheet.line(x + 10, fc - 40, x + 10, fc - 260, "E-LITE")
    sheet.polyline([(x - 120, fc - 260), (x + 120, fc - 260), (x + 90, fc - 340), (x - 90, fc - 340)], "E-LITE")
    for sg in (1, -1):
        sheet.polyline([(x + sg * 110, fc - 285), (x + sg * 650, fc - 270), (x + sg * 700, fc - 290), (x + sg * 650, fc - 310), (x + sg * 110, fc - 315)], "E-LITE")


def _art(sheet: Any, x: float, z: float, w: float, h: float) -> None:
    """A framed artwork: the frame, its mount, and an abstract composition."""
    sheet.fill_rect(x, z, w, h, "black")
    sheet.fill_rect(x + 40, z + 40, w - 80, h - 80, "linen")
    sheet.fill_rect(x + 90, z + 90, w - 180, h - 180, "texture")
    sheet.rect(x, z, w, h, "A-FURN")
    sheet.rect(x + 40, z + 40, w - 80, h - 80, "A-FURN")
    sheet.rect(x + 90, z + 90, w - 180, h - 180, "A-FURN")
    cx, cz = x + w / 2, z + h / 2
    sheet.polyline([(x + 90, cz - 60), (cx - 40, cz + 80), (cx + 60, cz - 20), (x + w - 90, cz + 90)], "A-ELEV-PATT", closed=False)
    sheet.circle(cx + w * 0.15, cz + h * 0.18, min(w, h) * 0.08, "A-ELEV-PATT")


def _rug(sheet: Any, x0: float, x1: float) -> None:
    """A rug on the floor, seen edge on, with its fringe."""
    sheet.fill_rect(x0, 0, x1 - x0, 15, "rug")
    sheet.rect(x0, 0, x1 - x0, 15, "A-FURN")
    for xe, sg in ((x0, -1), (x1, 1)):
        for k in range(5):
            sheet.line(xe, 3 + k * 3, xe + sg * 60, k * 3, "A-FURN")


def _wall_frame(r: Rect, side: str):
    return _d()._wall_view(r, side)


# -- bedroom headboard wall -----------------------------------------------------------------------------------------

def _sheet_for(b: Building, room: Room, side: str, what: str) -> Any:
    """One wall's elevation sheet, lettered as the plan's marker letters it (A north, B east, C south, D west)."""
    D = _d()
    letter = D.ELEV_LETTER[side]
    return D.Sheet(f"wall-elevation-{D._slug(room.name)}-{letter.lower()}",
                   f"INTERIOR ELEVATION {letter} - {room.name.upper()} ({what})", 25)


def wall_elevation(b: Building, room: Room, kind: str, side: str) -> Any:
    """Elevation of one wall (N, E, S, W) of a bedroom or living room, detailed as the owner's references: the wall's
    feature (headboard, TV, wardrobe, study, dresser), its doors and windows, moulded panelling on the plain spans,
    switch boards and sockets, levels, callouts and chains. On a superhatch sheet every material is filled."""
    return (living_elevation if kind == "living" else bedroom_elevation)(b, room, side)


def bedroom_elevation(b: Building, room: Room, side: str | None = None) -> Any:
    D = _d()
    fx = [f for f in D.fixtures(b) if f.room == room.name]
    bed = next((f for f in fx if f.kind == "bed"), None)
    bed_side = (bed.backs_onto if bed and bed.backs_onto in "NSEW" else "N")
    side = side or bed_side
    if side != bed_side:
        bed = None  # the bed is seen end-on from the other walls: left to the headboard wall's sheet
    sheet = _sheet_for(b, room, side, "HEADBOARD WALL" if bed else D.FACADES[side] + " WALL")
    s = sheet.scale
    r = room.rect
    L, u = _wall_frame(r, side)
    soffit = b.storey_height - b.slab
    fc = min(b.ceiling, soffit - 300)
    beam_d = _beam_depth(b, room)
    _shell(sheet, L, soffit, fc, beam_d=beam_d)
    callouts: list[tuple[float, float, list[str]]] = [
        (L - BEAM_W / 2, soffit - beam_d / 2, ["RCC BEAM", f"(AS/STRUCT., {beam_d:.0f} DEEP)"]),
        (L - 150, fc + 6, ["FALSE CEILING", "(GYPSUM, 12 MM) WITH COVE"]),
        (L - 200, fc - 70, ["CONCEALED LED STRIP", "(3000K)"]),
        (L - 30, 50, ["SKIRTING", "(100 MM HT.)"]),
    ]
    chain = [0.0, L]
    info: dict = {}
    pan0 = pan1 = 0.0
    if bed:
        q = bed.rect
        a, c = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
        bs_w = 450.0
        pan0, pan1 = max(0.0, a - bs_w - 150), min(L, c + bs_w + 150)
        spring = max(1600.0, fc - 150 - 0.42 * (pan1 - pan0))  # the fluted panel rises in an arch toward the ceiling
        arch_h = fc - 150 - spring

        def top(x: float) -> float:
            t = (x - pan0) / (pan1 - pan0) * 2 - 1
            return spring + arch_h * math.sqrt(max(0.0, 1 - t * t))
        # a window behind the bed (a room with no better wall): no arch over the glass - straight fluted panels
        # either side of the window and its curtains, as the reference bed-back walls do it
        gaps = []
        for o in D._face_openings(b, r, side):
            if o.kind == "window":
                a_, c_ = o.along()
                e_ = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
                if e_[0] < pan1 and pan0 < e_[1]:
                    gaps.append((e_[0] - 300, e_[1] + 300))
        if gaps:
            top = lambda x: fc - 150  # noqa: E731
            spans = []
            x_ = pan0
            for g0, g1 in sorted(gaps):
                if g0 - x_ > 150:
                    spans.append((x_, g0))
                x_ = max(x_, g1)
            if pan1 - x_ > 150:
                spans.append((x_, pan1))
            for p0, p1 in spans:
                sheet.fill_rect(p0, 100, p1 - p0, fc - 250, "fluted")
                sheet.rect(p0, 100, p1 - p0, fc - 250, "A-ELEV")
            pts = []
        else:
            spans = [(pan0, pan1)]
            pts = [(pan0, 100)] + [(pan0 + (pan1 - pan0) * k / 32, top(pan0 + (pan1 - pan0) * k / 32)) for k in range(33)] + [(pan1, 100)]
            _fill_under(sheet, pts[1:-1], 100, "fluted")
            sheet.polyline(pts, "A-ELEV")
        in_panel = lambda x: any(p0 < x < p1 for p0, p1 in spans)  # noqa: E731
        hb0, hb1 = a - 120, c + 120

        def hb_top(x: float) -> float:
            t = (x - hb0) / (hb1 - hb0)
            return 1200 - 160 + 120 * math.sin(math.pi * t) + 70 * math.sin(3 * math.pi * t + 0.6)

        def behind(x: float) -> float:  # flutes stop where the headboard and bedside units stand in front
            if hb0 <= x <= hb1:
                return hb_top(x)
            if a - bs_w - 50 <= x <= a - 50 or c + 50 <= x <= c + 50 + bs_w:
                return 550.0
            return 100.0
        x = pan0 + 45
        while x < pan1 - 20:
            z_lo = behind(x)
            if in_panel(x) and top(x) - 20 > z_lo + 20:
                sheet.line(x, z_lo, x, top(x) - 20, "A-ELEV-PATT")
            x += 45
        band = spring - 350
        if pts:
            sheet.polyline([(px, pz - 50) for px, pz in pts[2:-2]], "A-ELEV", closed=False)  # the arch's moulded trim
        for zb in (max(1500.0, band), max(1500.0, band) + 450):  # two moulding bands across the flutes
            if zb < spring - 100:
                for dz in (0.0, 30.0, 45.0):
                    for p0, p1 in spans:
                        sheet.line(p0, zb + dz, p1, zb + dz, "A-ELEV")
        _fan(sheet, L / 2, fc)
        callouts.append((L / 2 + 600, fc - 290, ["CEILING FAN", "(AS/SELECTION)"]))
        _rug(sheet, max(0.0, a - 500), min(L, c + 500))
        callouts.append((min(L, c + 500) - 40, 8, ["RUG", "(WOOL / AS SELECTED)"]))
        for x0, x1 in ((0.0, pan0), (pan1, L)):  # moulded panelling on the walls either side, art where it is wide
            if x1 - x0 > 600:
                m = (x1 - x0 - 200)
                _moulding(sheet, x0 + 100, 1100, m, fc - 1400)
                _moulding(sheet, x0 + 100, 250, m, 700)
                if x1 - x0 > 1000:
                    aw = min(700.0, x1 - x0 - 400)
                    _art(sheet, (x0 + x1) / 2 - aw / 2, 1350, aw, aw * 1.25)
                    callouts.append(((x0 + x1) / 2 + aw / 2 - 20, 1350 + aw * 1.1, ["WALL ART FRAME", "(AS SELECTED)"]))
        _headboard(sheet, hb0, hb1, 320, 1200)
        _bed_front(sheet, a, c)
        for x in (a - bs_w - 50, c + 50):  # bedside units and a pendant over each
            if 0 <= x and x + bs_w <= L:
                _bedside(sheet, x, bs_w)
                _pendant(sheet, x + bs_w / 2, fc, 1250)
        if c + 50 + bs_w <= L:
            callouts.append((c + 50 + bs_w - 30, 400, ["BEDSIDE UNIT", "(18 MM PLY + LAMINATE)"]))
        callouts += [
            ((pan0 + pan1) / 2 + (pan1 - pan0) * 0.2, top((pan0 + pan1) / 2 + (pan1 - pan0) * 0.2) - 300, ["DECORATIVE FLUTED PANEL", "(MDF / VENEER)"]),
            (c + 60, 1000, ["UPHOLSTERED HEADBOARD", "(FABRIC / LEATHERETTE)"]),
            (c + bs_w + 50 - 225, 1400, ["PENDANT LIGHT", "(AS/SELECTION)"]),
        ]
        if pan1 < L - 600:
            callouts.append((L - 300, 1800, ["WALL PANELLING", "WITH MOULDING (PAINT)"]))
        chain = sorted({v for v in (0.0, L, a - bs_w - 50, a, c, c + 50 + bs_w) if 0 <= v <= L})
        for x in (a - bs_w - 50, c + 50 + bs_w):  # a switch board and a socket beside each bedside unit
            sx = x - 150 if x > c else x + 70
            if 0 < sx < L - 80:
                _switch(sheet, sx, 700)
                _socket_box(sheet, sx, 600 - 86)
        callouts.append((c + 50 + bs_w + 40 if c + 50 + bs_w + 200 < L else a - bs_w - 120, 743, ["SWITCH BOARD +700", "WITH USB / SOCKET"]))
    for o in D._face_openings(b, r, side):  # a window or door on this wall
        a_, c_ = o.along()
        e = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
        if o.kind == "window":
            _window_elev(sheet, e[0], e[1] - e[0], o.sill, min(o.head, fc - 150))
        else:
            _door_elev(sheet, e[0], e[1] - e[0], min(o.height, fc - 100))
    wr = next((f for f in fx if f.kind == "wardrobe" and f.backs_onto == side), None)
    if wr:
        q = wr.rect
        a_, c_ = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
        _wardrobe_front(sheet, a_, c_ - a_, fc)
        callouts.append((c_ - 80, 1500, ["WARDROBE SHUTTERS", "(18 MM PLY + 4 MM MDF, PAINT)"]))
        chain += [a_, c_]
    if not bed:  # every other wall: what stands on it, its openings' switch boards, and moulded panelling between
        chain = _plain_wall(sheet, b, room, side, L, u, fc, fx, callouts, chain, skip=("bed", "wardrobe"), openings_done=True,
                            tv=side == D.OPPOSITE.get(bed_side) and not wr, info=info)
    hz = [550.0, 1200.0] if bed else []
    if wr:
        hz += [2100.0, 2175.0]
    info.setdefault("tags", [])
    if bed:
        if pan0 > 420:  # the joinery detail bubbles, each on a free bit of wall (the sheet's detail list says what they are)
            info["tags"] += [(1, pan0 / 2, 175.0), (2, pan0 / 2, fc - 150), (3, pan0 + 130, 1300.0)]
        elif L - pan1 > 420:
            info["tags"] += [(1, (pan1 + L) / 2, 175.0), (2, (pan1 + L) / 2, fc - 150), (3, pan1 - 130, 1300.0)]
    legend = ([("cross", "PAINT / MOULDED WALL PANEL"), ("flute", "FLUTED PANEL (MDF / VENEER)"), ("band", "WOOD / MOULDING"),
               ("grid", "FLOOR TILE"), ("diag", "GYPSUM FALSE CEILING")] if bed else
              [("cross", "PAINT / MOULDED WALL PANEL"), ("band", "WOOD / LAMINATE / MOULDING"), ("grid", "FLOOR TILE"),
               ("diag", "GYPSUM FALSE CEILING")] + ([("flute", "FLUTED PANEL (MDF / VENEER)")] if info.get("tv_panel") else []))
    _finish_elevation(sheet, b, room, side, L, u, soffit, fc, chain, callouts,
                      [(1200.0, "+1.20 m", "HEADBOARD LVL")] if bed else ([(1050.0, "+1.05 m", "TV BOTTOM LVL")] if info.get("tv_panel") else []),
                      "HEADBOARD WALL" if bed else D.FACADES[side] + " WALL", legend, hz, info["tags"], beam_d, info, bool(bed))
    return sheet


def _wardrobe_front(sheet: Any, x: float, w: float, fc: float) -> None:
    """Wardrobe front: moulded shutters to 2100, the loft above to the false ceiling, long loose handles, skirting."""
    n = max(1, round(w / 600))
    sw = w / n
    loft0 = 2175.0
    sheet.fill_rect(x, 75, w, fc - 75, "laminate")
    for k in range(n):
        x0 = x + k * sw
        sheet.rect(x0 + 2, 75, sw - 4, loft0 - 75 - 4, "A-FURN")
        sheet.rect(x0 + 2, loft0, sw - 4, fc - loft0 - 2, "A-FURN")
        for inset in (90, 120, 150):  # raised moulding on each shutter
            if sw - 2 * inset > 100:
                sheet.rect(x0 + inset, 75 + inset + 60, sw - 2 * inset, loft0 - 75 - 2 * inset - 120, "A-FURN")
        if fc - loft0 > 300:
            sheet.rect(x0 + 90, loft0 + 80, sw - 180, fc - loft0 - 160, "A-FURN")
        hx = x0 + (sw - 70 if k % 2 == 0 else 70)
        sheet.rect(hx - 10, 900, 20, 900, "A-FURN")  # loose handle
        hinge_x, latch_x = (x0 + 10, x0 + sw - 10) if k % 2 == 0 else (x0 + sw - 10, x0 + 10)  # opening mark: points to the hinges
        sheet.dashed(latch_x, 85, hinge_x, (75 + loft0) / 2, "A-ANNO", 2, 1.2)
        sheet.dashed(hinge_x, (75 + loft0) / 2, latch_x, loft0 - 10, "A-ANNO", 2, 1.2)
    sheet.line(x, 75, x + w, 75, "A-FURN")


# -- living room TV wall --------------------------------------------------------------------------------------------

def living_elevation(b: Building, room: Room, side: str | None = None) -> Any:
    D = _d()
    group = D._living_group(b, room)
    tv = next(((q, facing) for lb, q, facing in group if lb == "TV UNIT"), None)
    tv_side = D.OPPOSITE.get(tv[1], "N") if tv else "N"
    side = side or tv_side
    if side != tv_side:
        tv = None
    sheet = _sheet_for(b, room, side, "TV WALL" if tv else D.FACADES[side] + " WALL")
    s = sheet.scale
    r = room.rect
    L, u = _wall_frame(r, side)
    soffit = b.storey_height - b.slab
    fc = min(b.ceiling, soffit - 300)
    beam_d = _beam_depth(b, room)
    _shell(sheet, L, soffit, fc, beam_d=beam_d)
    callouts: list[tuple[float, float, list[str]]] = [
        (BEAM_W / 2 + L - BEAM_W, soffit - beam_d / 2, ["RCC BEAM", f"(AS/STRUCT., {beam_d:.0f} DEEP)"]),
        (L - 150, fc + 6, ["FALSE CEILING", "(GYPSUM, 12 MM)"]),
        (L - 30, 50, ["SKIRTING", "(100 MM HT.)"]),
    ]
    chain = [0.0, L]
    hz: list[float] = []
    info: dict = {}
    occupied: list[tuple[float, float]] = []
    for o in D._face_openings(b, r, side):
        a_, c_ = o.along()
        e = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
        occupied.append((e[0] - 150, e[1] + 150))
        if o.kind == "window":
            _window_elev(sheet, e[0], e[1] - e[0], o.sill, min(o.head, fc - 150))
        else:
            _door_elev(sheet, e[0], e[1] - e[0], min(o.height, fc - 100))
            callouts.append((e[0] + 60, 1500, ["DOOR", "(FLUSH, LAMINATE)"]))
        chain += [e[0], e[1]]
    if tv:
        q = tv[0]
        a, c = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
        cx = (a + c) / 2
        sp0, sp1 = max(0.0, cx - 1200), min(L, cx + 1200)  # the stone panel, 2400 wide where the wall allows
        for o0, o1 in occupied:
            if o0 < sp1 and sp0 < o1:
                if cx > (o0 + o1) / 2:
                    sp0 = max(sp0, o1)
                else:
                    sp1 = min(sp1, o0)
        sheet.fill_rect(sp0, 900, sp1 - sp0, fc - 900, "marble")
        sheet.fill_rect(sp0, 550, sp1 - sp0, 350, "fluted")
        sheet.rect(sp0, 900, sp1 - sp0, fc - 900, "A-ELEV")
        n = max(2, round((sp1 - sp0) / 800))
        for k in range(1, n):  # joints of the slabs
            sheet.line(sp0 + (sp1 - sp0) * k / n, 900, sp0 + (sp1 - sp0) * k / n, fc, "A-ELEV")
        behind_tv = lambda px, pz: cx - 735 < px < cx + 735 and 1030 < pz < 1880  # noqa: E731
        for k in range(n):  # marble veining, slab by slab, stopping behind the TV
            _veins(sheet, sp0 + (sp1 - sp0) * k / n, sp0 + (sp1 - sp0) * (k + 1) / n, 900, fc, k + 1, behind_tv)
        _fluting(sheet, sp0, sp1, 550, lambda x: 900, 40)  # the fluted band behind the floating unit
        sheet.line(sp0, 550, sp1, 550, "A-ELEV")
        fu0, fu1 = max(sp0 + 50, a), min(sp1 - 50, c)
        sheet.fill_rect(fu0, 250, fu1 - fu0, 300, "veneer")
        sheet.rect(fu0, 250, fu1 - fu0, 300, "A-FURN")  # the floating unit: four drawers, a handle on each
        m = 4
        for k in range(m):
            d0, d1 = fu0 + (fu1 - fu0) * k / m, fu0 + (fu1 - fu0) * (k + 1) / m
            sheet.rect(d0 + 8, 258, d1 - d0 - 16, 284, "A-FURN")
            sheet.rect((d0 + d1) / 2 - 90, 470, 180, 18, "A-FURN")
        sheet.line(fu0 + 60, 230, fu1 - 60, 230, "A-ELEV-PATT")  # its shadow on the wall: it floats
        tw, th, tz = 1430.0, 810.0, 1050.0
        sheet.fill_rect(cx - tw / 2, tz, tw, th, "black")
        sheet.rect(cx - tw / 2, tz, tw, th, "A-FURN")
        sheet.rect(cx - tw / 2 + 20, tz + 20, tw - 40, th - 40, "A-FURN")
        sheet.text(cx, tz + th / 2 + 1 * s, '65" TV', 2.2, "A-ANNO", "center")
        sheet.text(cx, tz + th / 2 - 3 * s, "(1430 x 810)", 1.8, "A-ANNO", "center")
        sh0, sh1 = sp1 + 50, min(L - 150, sp1 + 650)  # display shelves beside the panel
        if sh1 - sh0 >= 450 and not any(o0 < sh1 and sh0 < o1 for o0, o1 in occupied):
            cells = 4  # framed display cells stacked from a closed base, each with its back panel
            sheet.fill_rect(sh0, 100, sh1 - sh0, fc - 100, "veneer")
            sheet.rect(sh0, 100, sh1 - sh0, 500, "A-FURN")
            sheet.rect(sh0 + 20, 120, sh1 - sh0 - 40, 460, "A-FURN")
            sheet.rect((sh0 + sh1) / 2 - 60, 540, 120, 15, "A-FURN")
            ch_ = (fc - 650) / cells
            for k in range(cells):
                z0_ = 650 + k * ch_
                sheet.rect(sh0, z0_, sh1 - sh0, ch_ - 40, "A-FURN")
                sheet.rect(sh0 + 30, z0_ + 30, sh1 - sh0 - 60, ch_ - 100, "A-FURN")
                mx = (sh0 + sh1) / 2
                if k == 0:  # a few objects on display: books, a vase, a bowl
                    for bk in range(5):
                        sheet.rect(mx - 150 + bk * 45, z0_ + 30, 35, 200 + 30 * _j(bk), "A-FURN")
                elif k == 1:
                    sheet.polyline([(mx - 40, z0_ + 30), (mx - 70, z0_ + 150), (mx - 25, z0_ + 260), (mx + 25, z0_ + 260), (mx + 70, z0_ + 150), (mx + 40, z0_ + 30)], "A-FURN")
                elif k == 2:
                    sheet.arc(mx, z0_ + 110, 110, 180, 360, "A-FURN")
                    sheet.line(mx - 110, z0_ + 110, mx + 110, z0_ + 110, "A-FURN")
            callouts.append((sh1 - 30, fc - 400, ["DISPLAY SHELVES", "(18 MM PLY + LAMINATE / VENEER)"]))
            chain += [sh0, sh1]
        for x0, x1 in ((0.0, sp0), (sp1, L)):  # textured paint on the rest of the wall
            if x1 - x0 > 300:
                _stipple(sheet, x0, x1, 120, fc - 120, lambda px: any(o0 < px < o1 for o0, o1 in occupied) or sh0 - 20 < px < sh1 + 20)
        callouts += [
            (sp1 - 150, fc - 250, ["STONE / MARBLE PANEL", "(AS/SELECTION)"]),
            (cx + tw / 2 - 60, tz + th - 100, ['TV (65")', "(WALL MOUNTED)"]),
            (fu1 - 40, 400, ["FLOATING UNIT", "(18 MM PLY + LAMINATE)"]),
            (sp1 - 80, 700, ["FLUTED PANEL", "(MDF / VENEER)"]),
        ]
        chain += [sp0, sp1]
        hz += [250.0, 550.0, 900.0, tz, tz + th]
        # the electrical points cut through the panel, fixed before the framework: TV / data / power beside the TV
        # at the TV's own height, a socket at +300 in the fluted band's base, and the removable access panel
        px_ = cx - tw / 2 - 150 - 129
        if px_ < sp0 + 40:
            px_ = cx + tw / 2 + 150
        _switch(sheet, px_, 1250, 3)
        _socket_box(sheet, px_ + 20, 1100)
        callouts.append((px_ + 129, 1293, ["TV / DATA POINT +1250", "SOCKET +1100 (CUT THROUGH PANEL)"]))
        ax0 = cx - 350
        _access_panel(sheet, ax0, 600.0, 700.0, 280.0)
        callouts.append((ax0 + 700 - 40, 740, ["REMOVABLE ACCESS PANEL 700 x 280", "BEHIND TV (TV / AC / DATA SERVICES)"]))
        chain += [ax0, ax0 + 700]
        info["tv_panel"] = True
        info["tags"] = [(3, sp0 + 130, 725.0), (4, ax0 + 350, 740.0)]
        free_l = sp0 > 420
        bx_ = sp0 / 2 if free_l else (sp1 + (sh0 if sh1 - sh0 >= 450 else L)) / 2
        if free_l or (sh0 - sp1 > 420 and not any(o0 < bx_ < o1 for o0, o1 in occupied)):
            info["tags"] += [(1, bx_, 175.0), (2, bx_, fc - 150)]
    if not tv:
        fx = [f for f in D.fixtures(b) if f.room == room.name]
        chain = _plain_wall(sheet, b, room, side, L, u, fc, fx, callouts, chain, skip=(), openings_done=True, info=info)
    info.setdefault("tags", [])
    legend = ([("vein", "STONE / MARBLE"), ("flute", "FLUTED PANEL (MDF / VENEER)"), ("dots", "TEXTURE PAINT"), ("band", "WOOD / LAMINATE"),
               ("grid", "FLOOR TILE"), ("diag", "GYPSUM FALSE CEILING")] if tv else
              [("cross", "PAINT / MOULDED WALL PANEL"), ("band", "WOOD / LAMINATE / MOULDING"), ("grid", "FLOOR TILE"), ("diag", "GYPSUM FALSE CEILING")]
              + ([("flute", "FLUTED PANEL (MDF / VENEER)")] if info.get("tv_panel") else []))
    _finish_elevation(sheet, b, room, side, L, u, soffit, fc, chain, callouts,
                      [(1050.0, "+1.05 m", "TV BOTTOM LVL")] if (tv or info.get("tv_panel")) else [],
                      "TV WALL" if tv else D.FACADES[side] + " WALL", legend, hz, info["tags"], beam_d, info, False)
    return sheet


# -- the common end of every wall elevation ---------------------------------------------------------------------------

_FRAMES: dict[int, tuple[Any, Any]] = {}


def _frame(b: Building) -> Any:
    """The structural frame of the floor, worked out once per building (the sheets of one set share it)."""
    hit = _FRAMES.get(id(b))
    if hit is None or hit[0] is not b:
        hit = _FRAMES[id(b)] = (b, _d().frame(b))
    return hit[1]


def _beam_rects(b: Building, rect: Rect) -> list[tuple[str, Rect, float, float]]:
    """The frame's beams that run into `rect` (plan): (mark, the part inside, width, depth). A beam stands on its wall's
    centre line, so on a thin partition it shows inside the room."""
    out = []
    for bm in _frame(b).beams:
        (ax, ay), (zx, zy) = bm["a"], bm["b"]
        w = float(bm["width"])
        if abs(ay - zy) < 1:
            q = Rect(min(ax, zx), ay - w / 2, max(ax, zx), ay + w / 2)
        elif abs(ax - zx) < 1:
            q = Rect(ax - w / 2, min(ay, zy), ax + w / 2, max(ay, zy))
        else:
            continue
        c = Rect(max(q.x0, rect.x0), max(q.y0, rect.y0), min(q.x1, rect.x1), min(q.y1, rect.y1))
        if c.x1 - c.x0 > 1 and c.y1 - c.y0 > 1:
            out.append((bm["mark"], c, w, float(bm["depth"])))
    return out


def _beam_depth(b: Building, room: Room) -> float:
    """How deep the beams round this room drop below the slab (the frame's own figure), else the default."""
    r = room.rect
    near = _beam_rects(b, Rect(r.x0 - 250, r.y0 - 250, r.x1 + 250, r.y1 + 250))
    return max((d for _m, _c, _w, d in near), default=BEAM_D)


def _coffer_level(soffit: float, fc: float) -> float:
    """The raised coffer's board: 200 above the band, less where the slab is close."""
    return fc + (200.0 if soffit - (fc + 200) >= 150 else max(100.0, soffit - 150 - fc))


def _zpts(zs: list[float], keep: set, gap: float = 190.0) -> list[float]:
    """Heights for a dimension chain: sorted, none closer than `gap` to the one before (a `keep` height always stays)."""
    out: list[float] = []
    for z in sorted({round(v) for v in zs if v >= 0} | set(keep)):
        if out and z - out[-1] < gap:
            if z in keep and out[-1] not in keep:
                out[-1] = z
            elif z in keep:
                out.append(z)
            continue
        out.append(z)
    return [float(z) for z in out]


def _access_panel(sheet: Any, x: float, z: float, w: float, h: float) -> None:
    """A removable access panel in a panel's face, dashed: a flush leaf held by two magnetic catches."""
    for a, c, d, e in ((x, z, x + w, z), (x + w, z, x + w, z + h), (x + w, z + h, x, z + h), (x, z + h, x, z)):
        sheet.dashed(a, c, d, e, "A-ELEV", 2.0, 1.0)
    for px in (x + 70, x + w - 70):
        sheet.circle(px, z + h / 2, 12, "A-ELEV")


def _detail_tag(sheet: Any, x: float, z: float, n: int) -> None:
    """A joinery detail bubble: the detail's number in a circle."""
    s = sheet.scale
    sheet.circle(x, z, 2.0 * s, "A-ANNO")
    sheet.text(x, z - 0.8 * s, str(n), 2.2, "A-ANNO", "center")


DETAIL_NAMES = {1: "SKIRTING / FLOOR JUNCTION", 2: "CEILING JUNCTION + LED CHANNEL", 3: "BATTEN FIXING + PANEL JOINT",
                4: "REMOVABLE ACCESS PANEL"}


def _finish_elevation(sheet: Any, b: Building, room: Room, side: str, L: float, u, soffit: float, fc: float, chain: list[float],
                      callouts: list, levels: list[tuple[float, str, str]], what: str, legend: list[tuple[str, str]],
                      hz: list[float], tags: list[tuple[int, float, float]], beam_d: float, info: dict, headboard: bool) -> None:
    """What every wall elevation ends with: the ceiling profile (the band's cove at the ends, the raised coffer's edge
    dashed beyond it), height and width dimension chains of every item, levels, material callouts on elbow leaders,
    the joinery detail bubbles and their list, the finish legend, notes, title, and the key plan's viewed wall."""
    D = _d()
    s = sheet.scale
    r = room.rect
    C = _coffer_level(soffit, fc)
    heights = list(hz) + list(info.get("hz", [])) + [100.0, fc, C, soffit]
    for o in D._face_openings(b, r, side):  # every opening's width and heights, whichever builder drew it
        a_, c_ = o.along()
        e = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
        chain += [e[0], e[1]]
        heights += [o.sill, min(o.head, fc - 150)] if o.kind == "window" else [min(o.height, fc - 100)]
    sheet.dashed(300.0, C, L - 300.0, C, "A-CEIL", 3.0, 1.5)  # the coffer's edge, beyond the band
    callouts.append((L - 520, C, ["FALSE CEILING PROFILE", f"BAND +{fc / 1000:.2f}, COFFER +{C / 1000:.2f} (BEYOND)"]))
    levels = [(0.0, "±0.00 m", "FINISH FLOOR LVL")] + levels + [
        (fc, f"+{fc / 1000:.2f} m", "FALSE CEILING LVL"),  # the coffer's level is in the profile callout and the chain
        (soffit + SLAB_T, f"+{(soffit + SLAB_T) / 1000:.2f} m", "RCC SLAB LVL")]
    _levels_left(sheet, -WALL_T - 52 * s, levels)
    D._dim_chain(sheet, "y", _zpts(heights, {0, round(fc), round(soffit)}), -WALL_T - 8 * s, -WALL_T)  # heights of everything
    D._dim_chain(sheet, "y", [0.0, soffit], -WALL_T - 16 * s, -WALL_T)  # floor to the slab's underside
    bottom = _callouts(sheet, L + WALL_T + 14 * s, callouts, elbow=True)
    pts = _chain_pts(chain, L)
    D._dim_chain(sheet, "x", pts, -14 * s, -150)
    D._dim_chain(sheet, "x", [0.0, L], -24 * s, -150)
    for n, x, z in tags:
        _detail_tag(sheet, x, z, n)
    _title(sheet, L / 2, -36 * s, f"ELEVATION {D.ELEV_LETTER[side]} - {room.name.upper()} ({what})", f"SCALE 1:{s}")
    x_r = L + WALL_T + 14 * s
    y_leg = min(-20 * s, (bottom if bottom is not None else 0.0) - 8 * s)
    _legend(sheet, x_r, y_leg, legend, "FINISH LEGEND:")
    y_det = y_leg - (6 + 6 * len(legend) + 6) * s
    shown = sorted({n for n, _x, _z in tags})
    if shown:
        sheet.text(x_r, y_det, "JOINERY DETAILS (SEE WALL PANEL SECTION):", 2.0, "A-LEGEND")
        for k, n in enumerate(shown):
            _detail_tag(sheet, x_r + 2.4 * s, y_det - (5.5 + 5.5 * k) * s, n)
            sheet.text(x_r + 6 * s, y_det - (6.3 + 5.5 * k) * s, DETAIL_NAMES[n], 1.8, "A-LEGEND")
    D._notes(sheet, -WALL_T - 52 * s, -46 * s, ["NOTES:", "1. ALL DIMENSIONS ARE IN MM.", "2. DIMENSIONS ARE FINISHED DIMENSIONS.",
                                                "3. MATERIAL & FINISHES AS PER APPROVED FINISH SCHEDULE.",
                                                "4. SWITCH, SOCKET AND TV POINTS ARE FIXED BEFORE THE FRAMEWORK AND CUT THROUGH THE PANEL.",
                                                "5. READ WITH PLAN, SECTIONS & JOINERY DETAILS. NOT FOR CONSTRUCTION."])
    sheet.key = (b, room)
    sheet.key_side = side
    _ = (headboard, beam_d)


# -- any wall: fittings, switch boards, panelling ---------------------------------------------------------------------

FIT_CALLOUT = {"tv-unit": ["TV UNIT", "(18 MM PLY + VENEER)"], "desk": ["STUDY TABLE +750", "(18 MM PLY + LAMINATE)"],
               "dresser": ["DRESSER WITH MIRROR", "(18 MM PLY + LAMINATE)"], "sofa": ["SOFA", "(UPHOLSTERED, AS SELECTED)"],
               "armchair": ["LOUNGE CHAIR", "(AS SELECTED)"], "chair": ["CHAIR", "(AS SELECTED)"],
               "side-table": ["SIDE TABLE", "(AS SELECTED)"], "table": ["TABLE", "(AS SELECTED)"],
               "coffee-table": ["COFFEE TABLE", "(AS SELECTED)"]}


def _chain_pts(chain: list[float], L: float) -> list[float]:
    pts = sorted({round(v) for v in chain if 0 <= v <= L} | {0, round(L)})
    return [p for i, p in enumerate(pts) if i == 0 or p - pts[i - 1] >= 150 or p == round(L)]


def _switch(sheet: Any, x: float, z: float, modules: int = 2) -> None:
    """A modular switch board seen on the wall: the plate and its rocker switches."""
    w = 86.0 * modules / 2 + 40
    sheet.fill_rect(x, z, w, 86, "linen")
    sheet.rect(x, z, w, 86, "A-ELEV")
    for k in range(modules):
        sheet.rect(x + 20 + k * (w - 40) / modules + 4, z + 20, (w - 40) / modules - 8, 46, "A-ELEV")


def _socket_box(sheet: Any, x: float, z: float) -> None:
    """A 6/16 A socket outlet on the wall: the plate, its pin holes."""
    sheet.fill_rect(x, z, 86, 86, "linen")
    sheet.rect(x, z, 86, 86, "A-ELEV")
    for dx in (28, 58):
        sheet.circle(x + dx, z + 50, 6, "A-ELEV")
    sheet.circle(x + 43, z + 26, 8, "A-ELEV")


def _plain_wall(sheet: Any, b: Building, room: Room, side: str, L: float, u, fc: float, fx: list, callouts: list,
                chain: list[float], skip: tuple = (), openings_done: bool = False, tv: bool = False,
                info: dict | None = None) -> list[float]:
    """A wall without the room's feature: whatever stands against it (TV unit, study table, dresser, sofa, chairs) as
    elevation blocks, a switch board beside each door's latch and a socket at +300, an AC unit high on the wall, and
    classical moulded panels (dado and upper) with a framed artwork on the widest free span."""
    D = _d()
    r = room.rect
    info = info if info is not None else {}
    info.setdefault("tags", [])
    point = False  # a switch / socket point already on this wall (a door's switch board)
    occupied: list[tuple[float, float]] = []
    for o in D._face_openings(b, r, side):
        a_, c_ = o.along()
        e = sorted((u(a_, r.cy), u(c_, r.cy)) if side in ("N", "S") else (u(r.cx, a_), u(r.cx, c_)))
        occupied.append((e[0] - 150, e[1] + 150))
        chain += [e[0], e[1]]
        if not openings_done:
            if o.kind == "window":
                _window_elev(sheet, e[0], e[1] - e[0], o.sill, min(o.head, fc - 150))
                callouts.append((e[1] - 80, min(o.head, fc - 150) - 200, ["WINDOW (UPVC / ALUMINIUM)", "WITH SHEER CURTAINS"]))
            else:
                _door_elev(sheet, e[0], e[1] - e[0], min(o.height, fc - 100))
                callouts.append((e[0] + 60, 1500, ["DOOR (FLUSH, VENEER)", "WITH ARCHITRAVE"]))
        if o.kind == "door":  # the switch board on the latch side, 150 off the architrave
            sx = e[1] + 150 if e[1] + 400 < L else e[0] - 150 - 126
            if 0 < sx < L - 130:
                _switch(sheet, sx, 1100, 4)
                _socket_box(sheet, sx + 20, 300)
                point = True
                occupied.append((sx - 50, sx + 180))
                callouts.append((sx + 126, 1143, ["SWITCH BOARD +1100", "SOCKET +300"]))
    for f in fx:
        if f.kind in skip or f.kind in ("rug", "mirror", "screen") or (f.backs_onto or "") not in ("", side):
            continue
        if not D.on_wall(f, r, side, 700):
            continue
        q = f.rect
        a, c = sorted((u(q.x0, 0), u(q.x1, 0)) if side in ("N", "S") else (u(0, q.y0), u(0, q.y1)))
        if c - a < 150 or c <= 0 or a >= L:
            continue
        a, c = max(a, 0.0), min(c, L)
        D._elev_item(sheet, f.kind, a, f.z0, c - a, max(f.z1 - f.z0, 300.0), "A-FURN", 0.0)
        occupied.append((a - 100, c + 100))
        chain += [a, c]
        if f.kind in FIT_CALLOUT:
            callouts.append((c - 60, f.z0 + (f.z1 - f.z0) * 0.6, FIT_CALLOUT[f.kind]))
        if f.kind == "desk":  # open shelves over the study table, a socket over its top
            for k in range(3):
                zz = 1250 + k * 350
                if zz < fc - 300:
                    sheet.fill_rect(a, zz, c - a, 25, "veneer")
                    sheet.rect(a, zz, c - a, 25, "A-FURN")
            _socket_box(sheet, a + 80, f.z1 + 150)
            point = True
            callouts.append((c - 40, 1600, ["OPEN SHELVES @ 350", "(18 MM PLY + VENEER)"]))
    if tv and not any(f.kind == "tv-unit" for f in fx):  # the wall the bed faces: a TV on a fluted panel, a floating unit
        occupied.sort()
        gaps_, x_ = [], 0.0
        for o0, o1 in occupied:
            gaps_.append((x_, o0))
            x_ = max(x_, o1)
        gaps_.append((x_, L))
        g0, g1 = max(gaps_, key=lambda t: t[1] - t[0])
        if g1 - g0 >= 1800:
            pw = min(2400.0, g1 - g0 - 300)
            cx = (g0 + g1) / 2
            p0, p1 = cx - pw / 2, cx + pw / 2
            sheet.fill_rect(p0, 100, pw, fc - 250, "fluted")
            sheet.rect(p0, 100, pw, fc - 250, "A-ELEV")
            uw = min(1800.0, pw - 200)
            tw, th, tz = 1110.0, 640.0, 1050.0  # a 50 inch screen, bottom +1050
            xf = p0 + 40
            while xf < p1 - 20:  # flutes stop behind the TV and the floating unit
                cuts = [(z0_, z1_) for (c0, c1, z0_, z1_) in ((cx - tw / 2, cx + tw / 2, tz, tz + th), (cx - uw / 2, cx + uw / 2, 350, 650)) if c0 <= xf <= c1]
                zz = 100.0
                for z0_, z1_ in sorted(cuts) + [(fc - 150, fc - 150)]:
                    if z0_ > zz:
                        sheet.line(xf, zz, xf, z0_, "A-ELEV-PATT")
                    zz = max(zz, z1_)
                xf += 40
            sheet.dashed(p0 + 30, fc - 170, p1 - 30, fc - 170, "E-LITE", 1, 0.7)  # LED profile along the panel top
            sheet.fill_rect(cx - uw / 2, 350, uw, 300, "veneer")
            sheet.rect(cx - uw / 2, 350, uw, 300, "A-FURN")
            for k in range(3):  # three drawers with finger grooves
                d0 = cx - uw / 2 + uw * k / 3
                sheet.rect(d0 + 8, 358, uw / 3 - 16, 284, "A-FURN")
                sheet.line(d0 + 40, 610, d0 + uw / 3 - 40, 610, "A-FURN")
            sheet.line(cx - uw / 2 + 60, 330, cx + uw / 2 - 60, 330, "A-ELEV-PATT")  # its shadow: it floats
            sheet.fill_rect(cx - tw / 2, tz, tw, th, "black")
            sheet.rect(cx - tw / 2, tz, tw, th, "A-FURN")
            sheet.rect(cx - tw / 2 + 15, tz + 15, tw - 30, th - 30, "A-FURN")
            xp = cx + tw / 2 + 120  # the TV / data / power point beside the screen, cut through the panel
            if xp + 129 > p1 - 40:
                xp = cx - tw / 2 - 120 - 129
            _switch(sheet, xp, 1100, 3)
            _socket_box(sheet, xp + 20, 950)
            point = True
            ax0 = cx - 350
            _access_panel(sheet, ax0, 700.0, 700.0, 290.0)  # removable, between the floating unit and the screen
            callouts += [(xp + 129, 1143, ["TV / DATA POINT +1100", "SOCKET +950 (CUT THROUGH PANEL)"]),
                         (ax0 + 660, 780, ["REMOVABLE ACCESS PANEL 700 x 290", "BEHIND TV (TV / AC / DATA SERVICES)"])]
            info["tv_panel"] = True
            info["hz"] = [350.0, 650.0, tz, tz + th]
            info["tags"] += [(4, ax0 + 350, 845.0)]
            occupied.append((p0, p1))
            chain += [p0, cx - uw / 2, cx + uw / 2, p1, ax0, ax0 + 700]
            callouts += [(p1 - 60, fc - 500, ["FLUTED PANEL WITH LED", "(MDF / VENEER)"]),
                         (cx + tw / 2 - 60, tz + th - 80, ['TV 50" (1110 x 640)', "BOTTOM +1050, WALL MOUNTED"]),
                         (cx + uw / 2 - 60, 500, ["FLOATING TV UNIT +350", "(18 MM PLY + VENEER)"])]
    occupied.sort()
    free: list[tuple[float, float]] = []
    x = 0.0
    for o0, o1 in occupied:
        if o0 - x > 600:
            free.append((x, o0))
        x = max(x, o1)
    if L - x > 600:
        free.append((x, L))
    for x0, x1 in free:  # moulded panels: a dado panel and a tall upper panel per bay of at most 1200
        n = max(1, math.ceil((x1 - x0 - 200) / 1200))
        bw = (x1 - x0 - 100) / n
        for k in range(n):
            px = x0 + 100 + k * bw
            _moulding(sheet, px, 250, bw - 100, 650)
            _moulding(sheet, px, 1100, bw - 100, fc - 1400)
    if free:
        x0, x1 = max(free, key=lambda t: t[1] - t[0])
        callouts.append((x1 - 150, fc - 500, ["WALL MOULDING 30 MM", "PAINT (AS SELECTED)"]))
        n = max(1, math.ceil((x1 - x0 - 200) / 1200))
        bw = (x1 - x0 - 100) / n
        k = n // 2  # the middle bay's upper panel carries the art, centred inside its moulding
        pw, ph = bw - 100 - 2 * 150, fc - 1400 - 2 * 200
        px0 = x0 + 100  # the first bay's dado panel: a socket at +300 cut through its moulding, where no point stands yet
        if not point and bw - 100 >= 400:
            _socket_box(sheet, px0 + 60, 300)
            callouts.append((px0 + 60 + 86, 343, ["SOCKET +300", "(CUT THROUGH PANEL)"]))
        if bw - 100 >= 300:  # the joinery detail bubbles in the bands the mouldings leave: skirting, panel fixing, ceiling
            bx_ = x0 + 100 + k * bw + (bw - 100) / 2
            info["tags"] += [(1, bx_, 175.0), (3, bx_, 1000.0), (2, bx_, fc - 150)]
            info["free"] = (x0, x1)
        if pw >= 450 and ph >= 500:
            aw = min(800.0, pw)
            ah = min(aw * 1.25, ph)
            _art(sheet, x0 + 100 + k * bw + (bw - 100) / 2 - aw / 2, 1100 + (fc - 1400) / 2 - ah / 2, aw, ah)
            callouts.append((x0 + 100 + k * bw + (bw - 100) / 2 + aw / 2 - 30, 1100 + (fc - 1400) / 2 + ah / 3, ["WALL ART (AS SELECTED)"]))
    return chain


# -- wardrobe joinery -----------------------------------------------------------------------------------------------

def wardrobe_detail(b: Building, part: int = 1) -> Any:
    """A wardrobe's joinery sheets: (1) its front and internal elevations at 1:25; (2) its plan section and a bedside
    unit's section at 1:20."""
    D = _d()
    j = _std()["joinery"]
    wj, t = j["wardrobe"], j["board_mm"]
    wards = [f for f in D.fixtures(b) if f.kind == "wardrobe"]
    wr = max(wards, key=lambda f: max(f.rect.w, f.rect.h), default=None)
    W = max(wr.rect.w, wr.rect.h) if wr else 1870.0
    depth = wj["carcass_depth_mm"] + 40
    soffit = b.storey_height - b.slab
    fc = min(b.ceiling, soffit - 300)
    sheet = D.Sheet("wardrobe-joinery-elevations" if part == 1 else "wardrobe-joinery-sections",
                    "JOINERY DETAIL - WARDROBE ELEVATIONS" if part == 1 else "JOINERY DETAIL - WARDROBE PLAN & BEDSIDE UNIT", 25 if part == 1 else 20)
    s = sheet.scale
    n = max(2, round(W / 600))
    sw = W / n
    xs = [sw * k for k in range(n + 1)]
    loft0 = wj["height_mm"] + 75
    G = 25.0  # layout spacing in 1:25 sheet units, so the views keep their places whatever scale the sheet ends at
    gap = 34 * G

    def frame(ox: float) -> None:  # the wall niche: side walls cut, the slab above with concrete speckle
        for x0 in (ox - WALL_T, ox + W):
            rr = Rect(x0, 0, x0 + WALL_T, soffit)
            sheet.rect(rr.x0, rr.y0, rr.w, rr.h, "A-WALL")
            D._hatch_region(sheet, rr, [], 1.2 * s, "A-WALL-PATT")
        sl = Rect(ox - WALL_T, soffit, ox + W + WALL_T, soffit + SLAB_T)
        sheet.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL")
        for k in range(int(sl.w / 180)):
            px = sl.x0 + 90 + k * 180
            sheet.polyline([(px, sl.y0 + 40 + (k % 3) * 25), (px + 25, sl.y0 + 70 + (k % 3) * 25), (px - 15, sl.y0 + 75 + (k % 3) * 25)], "A-WALL-PATT")
        sheet.line(ox, fc, ox + W, fc, "A-CEIL")
        sheet.line(ox - WALL_T - 4 * s, 0, ox + W + WALL_T + 4 * s, 0, "A-FLOR")
        sheet.line(ox, 75, ox + W, 75, "A-FURN")

    if part == 1:
        # 1. front elevation
        ox = 0.0
        frame(ox)
        _wardrobe_front(sheet, ox, W, fc)
        for z in (700.0,):
            sheet.dashed(ox - WALL_T - 2 * s, z, ox + W + WALL_T + 2 * s, z, "A-SECT", 3, 1)
            sheet.text(ox - WALL_T - 4 * s, z + 1 * s, "C", 2.5, "A-SECT", "right")
            sheet.text(ox + W + WALL_T + 4 * s, z + 1 * s, "C", 2.5, "A-SECT")
        D._dim_chain(sheet, "x", [ox + v for v in xs], -6 * s, 0)
        D._dim_chain(sheet, "x", [ox, ox + W], -12 * s, 0)
        D._dim_chain(sheet, "y", [0, 75, 900, 1800, loft0, fc], ox + W + WALL_T + 8 * s, ox + W + WALL_T)
        labels_l = [(ox + 100, fc - 30, ["FALSE CEILING LVL"]), (ox + sw / 2, loft0 + 300, ["MOULDING", "F/W WALL PAINT"]),
                    (ox + 150, 1600, ["18 MM THK PLY + 4 MM MDF", "F/W WALL PAINT"]), (ox + sw - 70, 1350, ["LOOSE HANDLE"]),
                    (ox + 300, 40, ["75 MM SKIRTING"])]
        _left_callouts(sheet, ox - WALL_T - 6 * s, labels_l)
        _title(sheet, ox + W / 2, -20 * s, "WARDROBE - FRONT ELEVATION", "SCALE 1:25")

        # 2. internal elevation
        ox = W + 2 * WALL_T + gap + 40 * G
        frame(ox)
        sheet.rect(ox, 75, W, fc - 75, "A-FURN")
        for xv in xs[1:-1]:  # partitions, 18 mm
            sheet.rect(ox + xv - t / 2, 75, t, loft0 - 75, "A-FURN")
        sheet.rect(ox, loft0 - t, W, t, "A-FURN")  # loft bottom
        for k in range(1, n):
            sheet.line(ox + xs[k], loft0, ox + xs[k], fc, "A-FURN")
        for k in range(n):
            x0, x1 = ox + xs[k] + t / 2, ox + xs[k + 1] - t / 2
            sheet.text((x0 + x1) / 2, (loft0 + fc) / 2, "LOFT", 2.0, "A-ANNO", "center")
            sheet.dashed(x1 - 30, 100, x1 - 30, loft0 - 30, "E-LITE", 1, 0.6)  # profile light
            if k == 0:  # the hanging bay: rail, drawers below
                rod = wj["rod_height_mm"]
                sheet.rect(x0 + 20, rod - 12, x1 - x0 - 40, 25, "A-FURN")
                sheet.text((x0 + x1) / 2, rod - 300, "HANGER", 2.0, "A-ANNO", "center")
                for dz in (700.0, 700.0 + wj["drawer_height_mm"]):
                    sheet.rect(x0, dz, x1 - x0, wj["drawer_height_mm"] - 10, "A-FURN")
                    sheet.text((x0 + x1) / 2, dz + 60, "DRAWER", 1.8, "A-ANNO", "center")
                    sheet.line(x0 + 10, dz + 15, x1 - 10, dz + 15, "A-FURN")  # soft-close channel
                sheet.rect(x0, 400 - t, x1 - x0, t, "A-FURN")
                sheet.text((x0 + x1) / 2, 200, "SHELF", 1.8, "A-ANNO", "center")
            else:
                z = 75 + 300
                while z < loft0 - 200:
                    sheet.rect(x0, z - t, x1 - x0, t, "A-FURN")
                    sheet.text((x0 + x1) / 2, z + 120, "SHELF", 1.8, "A-ANNO", "center")
                    z += wj["shelf_pitch_mm"]
        D._dim_chain(sheet, "x", [ox + v for v in xs], -6 * s, 0)
        D._dim_chain(sheet, "y", [0, 75, 375, 700, 700 + 2 * wj["drawer_height_mm"], wj["rod_height_mm"], loft0, fc], ox + W + WALL_T + 8 * s, ox + W + WALL_T)
        _left_callouts(sheet, ox - WALL_T - 6 * s, [
            (ox + 60, fc - 30, ["FALSE CEILING LVL"]), (ox + xs[1], 2400, ["18 MM THK PLY", "F/W INTERNAL LAMINATE"]),
            (ox + xs[1] - 30, 1300, ["PROFILE LIGHTS"]), (ox + 60, 715, ["SOFT CLOSE CHANNELS"]),
            (ox + xs[1] - 9, 500, ["18 MM THK PLY", "F/W INTERNAL LAMINATE"]), (ox + 300, 40, ["75 MM SKIRTING"])])
        _title(sheet, ox + W / 2, -20 * s, "WARDROBE - INTERNAL ELEVATION", "SCALE 1:25")

        by = -30 * G + WALL_T + 34 * s  # the notes then sit just under the titles
    else:
        # 3. plan section C-C
        oy = 0.0
        ox = 0.0
        back = Rect(ox - WALL_T, oy - WALL_T, ox + W + WALL_T, oy)
        sheet.rect(back.x0, back.y0, back.w, back.h, "A-WALL")
        D._hatch_region(sheet, back, [], 1.2 * s, "A-WALL-PATT")
        for x0 in (ox - WALL_T, ox + W):
            rr = Rect(x0, oy, x0 + WALL_T, oy + depth)
            sheet.rect(rr.x0, rr.y0, rr.w, rr.h, "A-WALL")
            D._hatch_region(sheet, rr, [], 1.2 * s, "A-WALL-PATT")
        cd = wj["carcass_depth_mm"]
        sheet.rect(ox, oy, W, j["back_panel_mm"], "A-FURN")
        for xv in xs:  # carcass sides and partitions
            x0 = min(max(ox + xv - t / 2, ox), ox + W - t)
            sheet.rect(x0, oy, t, cd, "A-FURN")
        for k in range(n):  # shutters and their swings
            x0, x1 = ox + xs[k] + 2, ox + xs[k + 1] - 2
            sheet.rect(x0, oy + cd + 2, x1 - x0, 18, "A-FURN")
            hinge_left = k % 2 == 0
            hx = x0 if hinge_left else x1
            sw_ = x1 - x0
            sheet.line(hx, oy + cd + 20, hx, oy + cd + 20 + sw_, "A-DOOR")
            sheet.arc(hx, oy + cd + 20, sw_, 0 if hinge_left else 90, 90 if hinge_left else 180, "A-DOOR")
            sheet.text((x0 + x1) / 2, oy + cd / 2, "SHELF" if k else "HANGING", 1.8, "A-ANNO", "center")
        sheet.dashed(ox, oy + cd - 40, ox + W, oy + cd - 40, "E-LITE", 1, 0.6)
        D._dim_chain(sheet, "x", [ox + v for v in xs], oy - WALL_T - 6 * s, oy - WALL_T)
        D._dim_chain(sheet, "x", [ox, ox + W], oy - WALL_T - 12 * s, oy - WALL_T)
        D._dim_chain(sheet, "y", [oy, oy + j["back_panel_mm"], oy + cd, oy + cd + 20], ox - WALL_T - 6 * s, ox - WALL_T)
        D._dim_chain(sheet, "y", [oy, oy + cd + 20], ox - WALL_T - 14 * s, ox - WALL_T)
        _callouts(sheet, ox + W + WALL_T + 10 * s, [
            (ox + xs[1], oy + cd * 0.7, ["12 MM THK PLY", "F/W INTERNAL LAMINATE"]),
            (ox + W - sw / 2, oy + cd + 11, ["18 MM THK PLY + 4 MM MDF", "F/W WALL PAINT"]),
            (ox + W - 200, oy + cd - 40, ["PROFILE LIGHTS"]),
            (ox + W - t / 2, oy + cd * 0.3, ["18 MM THK PLY", "F/W INTERNAL LAMINATE"])])
        _title(sheet, ox + W / 2, oy - WALL_T - 20 * s, "SECTION C-C (PLAN AT +700)", "SCALE 1:20")

        # 4. bedside unit section
        bx, bw, bh, bd = W + 2 * WALL_T + 70 * G, 450.0, 550.0, 450.0
        by = oy
        wall = Rect(bx + bd, by, bx + bd + WALL_T, by + 1300)
        sheet.rect(wall.x0, wall.y0, wall.w, wall.h, "A-WALL")
        D._hatch_region(sheet, wall, [], 1.2 * s, "A-WALL-PATT")
        sheet.line(bx - 4 * s, by, bx + bd + WALL_T + 2 * s, by, "A-FLOR")
        sheet.rect(bx + 30, by, bd - 60, 100, "A-FURN")  # recessed plinth
        sheet.rect(bx, by + 100, bd, bh - 100, "A-FURN")
        sheet.rect(bx, by + bh - t, bd, t, "A-FURN")  # top
        dz = [by + 100 + t + (bh - 100 - 2 * t) * k / 3 for k in range(4)]
        for a, c in zip(dz, dz[1:]):  # three drawers, each on its soft-close channel
            sheet.rect(bx + 20, a + 10, bd - 40 - 30, c - a - 20, "A-FURN")
            sheet.rect(bx, a + 5, t, c - a - 10, "A-FURN")  # drawer front
            sheet.line(bx + 30, a + 25, bx + bd - 60, a + 25, "A-FURN")
            for k in range(5):
                sheet.circle(bx + 50 + k * (bd - 120) / 4, a + 25, 6, "A-FURN")
        lx = bx + bd - 60  # a reading-light niche at the back with its wiring to the socket
        sheet.rect(lx - 80, by + bh - 150, 80, 110, "A-FURN")
        sheet.polyline([(bx + bd - 10, by + bh), (bx + bd - 10, by + 1200)], "A-FURN", closed=False)
        sheet.rect(bx + bd - 5, by + 300, 80, 80, "E-POWR")
        D._dim_chain(sheet, "y", [by, by + 100, dz[1], dz[2], dz[3], by + bh], bx - 6 * s, bx)
        D._dim_chain(sheet, "x", [bx, bx + bd], by - 6 * s, by)
        _callouts(sheet, bx + bd + WALL_T + 8 * s, [
            (bx + bd / 2, by + bh - 9, ["18 MM PLY TOP", "F/W LAMINATE"]), (bx + 9, dz[1] + 50, ["DRAWER FRONT", "18 MM PLY + LAMINATE"]),
            (bx + bd / 2, dz[0] + 25, ["SOFT CLOSE CHANNEL"]), (bx + bd + 35, by + 340, ["SOCKET FOR LAMP", "& CHARGER"]),
            (bx + bd / 2, by + 50, ["RECESSED PLINTH 100"])])
        _title(sheet, bx + bd / 2, by - 36 * s, "BEDSIDE UNIT - SECTION", "SCALE 1:20")
    D._notes(sheet, 0, by - WALL_T - 34 * s, ["NOTES:", f"1. CARCASS: {j['board_material'].upper()}.",
                                               "2. ALL DIMENSIONS ARE IN MM, FINISHED SIZES; VERIFY ON SITE BEFORE FABRICATION.",
                                               "3. HARDWARE: SOFT-CLOSE HINGES AND CHANNELS, LOOSE HANDLES AS SELECTED.",
                                               "4. NOT FOR CONSTRUCTION WITHOUT THE CARPENTER'S SHOP DRAWING."])
    return sheet


def _left_callouts(sheet: Any, x_text: float, items: list[tuple[float, float, list[str]]]) -> None:
    """Callouts on the left of a view: labels right-aligned at x_text, leaders to their elements."""
    s = sheet.scale
    items = sorted(items, key=lambda t_: -t_[1])
    ys: list[float] = []
    for k, (_, y, lines) in enumerate(items):
        ys.append(min(y, ys[-1] - (len(items[k - 1][2]) * 3.0 + 2.0) * s) if ys else y)
    for (x, y, lines), ty in zip(items, ys):
        sheet.circle(x, y, 0.4 * s, "A-ANNO")
        sheet.line(x, y, x_text + 4 * s, ty, "A-ANNO")
        sheet.line(x_text + 1 * s, ty, x_text + 4 * s, ty, "A-ANNO")
        for k, ln in enumerate(lines):
            sheet.text(x_text, ty - 0.8 * s - k * 3.0 * s, ln, 1.8, "A-ANNO", "right")


def feature_rooms(b: Building) -> list[tuple[Room, str]]:
    """The rooms that get a designed feature-wall elevation: each bedroom with a bed, and the living room."""
    D = _d()
    fx = D.fixtures(b)
    out, seen = [], set()
    for r in b.rooms:
        if r.occupancy == "living" and any(lb == "TV UNIT" for lb, _, _ in D._living_group(b, r)):
            kind = "living"
        elif any(f.kind == "bed" and f.room == r.name for f in fx):
            kind = "bedroom"
        else:
            continue
        key = (kind, round(min(r.rect.w, r.rect.h) / 100), round(max(r.rect.w, r.rect.h) / 100))
        if key in seen:  # identical rooms (flats on a floor, hotel rooms) are drawn once as the typical one
            continue
        seen.add(key)
        out.append((r, kind))
    return out


# -- the section through a panelled wall ------------------------------------------------------------------------------
# docs/knowledge/WALL_PANELLING.md sections 3 and 11: the masonry, the plaster, the framework with its size and spacing,
# the panel thickness, the finish, the skirting and the junction with the ceiling, a removable access panel, and the
# backlight only behind open surfaces (open flutes), never behind solid stone.

def _panel_spec(kind: str) -> dict:
    """What the panelled wall of a room is made of: the living room's TV wall is stone on a GI frame (solid, so no
    backlight); a bedroom's headboard wall is fluted MDF on battens (open flutes, so a LED strip may light it)."""
    if kind == "living":
        return {"batt": 25.0, "core": 12.0, "skin": 18.0, "led": False, "mat_core": "wood", "mat_skin": "marble",
                "frame": ["GI FRAME 25 x 50 @450 C/C", "(HAT CHANNELS, PLUGGED + SCREWED)"], "core_t": ["12 MM BWP PLY BACKING"],
                "skin_t": ["18 MM STONE / MARBLE", "(ADHESIVE + SS CLIPS)"]}
    return {"batt": 25.0, "core": 12.0, "skin": 3.0, "led": True, "mat_core": "fluted", "mat_skin": "veneer",
            "frame": ["25 x 50 BWP / MDF BATTENS @450 C/C", "(PLUGGED + SCREWED, PACKED LEVEL)"],
            "core_t": ["12 MM MDF, FLUTED", "(PITCH 45: RIB 25 + FLUTE 20, 6 DEEP)"], "skin_t": ["3 MM VENEER / PU FINISH"]}


class _Det:
    """One enlarged detail in a box: real mm (u across the wall from the room face, z up) drawn at sheet scale / 5."""

    def __init__(self, sheet: Any, bx: float, by: float, w: float, h: float, ox: float, oy: float):
        self.sh, self.s = sheet, sheet.scale
        self.f = self.s / 5.0
        self.px, self.py = bx + ox * self.s, by + oy * self.s
        sheet.rect(bx, by, w, h, "A-ANNO")

    def P(self, u: float, z: float) -> tuple[float, float]:
        return self.px + self.f * u, self.py + self.f * z

    def box(self, u0: float, z0: float, u1: float, z1: float, layer: str = "A-FURN", mat: str | None = None, hatch: str | None = None) -> None:
        (x0, y0), (x1, y1) = self.P(u0, z0), self.P(u1, z1)
        self.sh.rect(x0, y0, x1 - x0, y1 - y0, layer)
        if mat:
            self.sh.fill_rect(x0, y0, x1 - x0, y1 - y0, mat)
        D = _d()
        if hatch == "brick":
            D._hatch_region(self.sh, Rect(x0, y0, x1, y1), [], 1.2 * self.s, "A-WALL-PATT")
        elif hatch == "rcc":
            D._rcc_hatch(self.sh, Rect(x0, y0, x1, y1))
        elif hatch == "screed":
            D._hatch_region(self.sh, Rect(x0, y0, x1, y1), [], 0.8 * self.s, "A-FLOR-PATT")

    def ln(self, u0: float, z0: float, u1: float, z1: float, layer: str = "A-FURN", dash: bool = False) -> None:
        (x0, y0), (x1, y1) = self.P(u0, z0), self.P(u1, z1)
        if dash:
            self.sh.dashed(x0, y0, x1, y1, layer, 1.6, 0.9)
        else:
            self.sh.line(x0, y0, x1, y1, layer)

    def poly(self, pts: list[tuple[float, float]], layer: str = "A-FURN", closed: bool = False) -> None:
        self.sh.polyline([self.P(u, z) for u, z in pts], layer, closed=closed)

    def brk(self, u0: float, u1: float, z: float) -> None:
        """A break line across [u0, u1] at z: a zigzag."""
        n = max(2, int((u1 - u0) / 18))
        pts = [(u0 + (u1 - u0) * k / n, z + (9 if k % 2 else -9)) for k in range(n + 1)]
        self.poly(pts, "A-ANNO")

    def label(self, pu: float, pz: float, tu: float, tz: float, lines: list[str]) -> None:
        """A label: a dot on the element, a leader to the text, the text's lines (1.8 mm) stepping down."""
        s = self.s
        (x, y), (tx, ty) = self.P(pu, pz), self.P(tu, tz)
        self.sh.circle(x, y, 0.4 * s, "A-ANNO")
        self.sh.line(x, y, tx - 0.8 * s, ty + 0.9 * s, "A-ANNO")
        for k, ln in enumerate(lines):
            self.sh.text(tx, ty - k * 2.8 * s, ln, 1.8, "A-ANNO")

    def callouts(self, items: list[tuple[float, float, list[str]]], tu: float, eu: float) -> None:
        """Labels stacked down at u = tu, in the order of their elements' heights; each leader runs level from its dot
        to the bend at u = eu, then slants to its label, so none cross."""
        s = self.s
        step = 2.8 * s
        items = sorted(items, key=lambda t_: -t_[1])
        ys: list[float] = []
        for k, (_pu, pz, _l) in enumerate(items):
            y = self.P(0, pz)[1]
            ys.append(min(y, ys[-1] - (len(items[k - 1][2]) * step + 2.0 * s)) if ys else y)
        xe, xt = self.P(eu, 0)[0], self.P(tu, 0)[0]
        for (pu, pz, lines), ty in zip(items, ys):
            x, y = self.P(pu, pz)
            self.sh.circle(x, y, 0.4 * s, "A-ANNO")
            if x < xe - 1 * s:
                self.sh.line(x, y, xe, y, "A-ANNO")
                self.sh.line(xe, y, xt - 0.8 * s, ty + 0.9 * s, "A-ANNO")
            else:
                self.sh.line(x, y, xt - 0.8 * s, ty + 0.9 * s, "A-ANNO")
            for k, ln in enumerate(lines):
                self.sh.text(xt, ty - k * step, ln, 1.8, "A-ANNO")

    def vlabels(self, items: list[tuple[float, float, list[str]]], z0: float) -> None:
        """Labels in rows above a detail drawn in plan: the leftmost element's label on the top row, each leader straight
        up from its dot to its row (rows step down to the right, so no leader meets another label)."""
        s = self.s
        step = 2.8 * s
        zk = z0
        for pu, pz, lines in sorted(items, key=lambda t_: t_[0]):
            x, y = self.P(pu, pz)
            ty = self.P(0, zk)[1]
            self.sh.circle(x, y, 0.4 * s, "A-ANNO")
            self.sh.line(x, y, x, ty + 0.9 * s, "A-ANNO")
            for k, ln in enumerate(lines):
                self.sh.text(x + 1.0 * s, ty - k * step, ln, 1.8, "A-ANNO")
            zk -= (len(lines) * step + 1.6 * s) / self.f

    def dim_z(self, z0: float, z1: float, u_at: float, u_ref: float, text: str, flip: bool = False) -> None:
        _dim1(self.sh, "y", self.P(0, z0)[1], self.P(0, z1)[1], self.P(u_at, 0)[0], self.P(u_ref, 0)[0], text, flip)

    def dim_u(self, u0: float, u1: float, z_at: float, z_ref: float, text: str) -> None:
        _dim1(self.sh, "x", self.P(u0, 0)[0], self.P(u1, 0)[0], self.P(0, z_at)[1], self.P(0, z_ref)[1], text)


def _det_skirting(sheet: Any, bx: float, by: float, w: float, h: float, sp: dict, depth: float) -> None:
    """Detail 1: the foot of the wall: the floor build-up, the skirting flush with the panel face, the panel's 8 mm
    shadow gap above it, the lowest batten fixed to the masonry with a plug and screw."""
    s = sheet.scale
    d = _Det(sheet, bx, by, w, h, 34.0, 28.0)
    d.box(-100, -100, -12, 270, "A-WALL", "brick", "brick")  # masonry
    d.box(-100, -100, 100, -50, "A-WALL", "rcc", "rcc")  # floor slab
    d.box(-12, -50, 100, -20, "A-FLOR", "screed", "screed")  # 30 screed
    d.box(-12, -20, 100, 0, "A-FLOR", "tile")  # 20 tile
    d.box(-12, 0, 0, 270, "A-WALL", "paint")  # 12 plaster
    d.box(0, 120, sp["batt"], 170, "A-FURN", "wood")  # the lowest batten
    d.ln(sp["batt"] + 3, 145, -45, 145, "A-FURN")  # screw through the batten into a plug in the masonry
    d.box(-45, 141, -12, 149, "A-FURN", None)
    d.box(sp["batt"], 108, sp["batt"] + sp["core"], 270, "A-ELEV", sp["mat_core"])  # panel
    d.box(sp["batt"] + sp["core"], 108, depth, 270, "A-ELEV", sp["mat_skin"])  # finish
    d.box(0, 0, depth, 100, "A-FURN", "wood")  # skirting
    d.brk(-100, -12, 270)
    d.brk(sp["batt"], depth, 270)
    d.brk(-100, 100, -100)
    d.dim_z(0, 100, -125, -100, "100")
    d.dim_u(0, depth, -125, -100, f"{depth:.0f}")
    d.callouts([(-6, 200, ["12 MM CEMENT PLASTER"]), (sp["batt"] / 2, 145, ["FRAME 25 x 50 (LOWEST BATTEN)", "PLUG + SCREW @ 600"]),
                (depth / 2, 104, ["8 MM SHADOW GAP"]), (depth / 2, 50, [f"MDF SKIRTING 100 x {depth:.0f}", "PAINTED, FLUSH WITH PANEL"]),
                (60, -10, ["20 TILE ON 30 SCREED"]), (-60, -75, ["RCC FLOOR SLAB"]), (-60, 80, ["230 BRICK"])], 118.0, 106.0)
    _title(sheet, bx + w / 2, by + h - 7 * s, "DETAIL 1 - SKIRTING / FLOOR JUNCTION", "SCALE 1:5")


def _det_ceiling(sheet: Any, bx: float, by: float, w: float, h: float, sp: dict, depth: float, fc: float, soffit: float, top: float) -> None:
    """Detail 2: the top of the wall: the panel stopping 150 under the false ceiling (stone runs up to the board), the
    LED strip in its aluminium profile behind open flutes only, the 12.5 gypsum board with its 10 mm shadow gap on a GI
    perimeter channel, the hanger, and the slab, with a break between the two levels."""
    s = sheet.scale
    lo0, lo1, up0, up1 = fc - 200.0, fc + 70.0, soffit - 50.0, soffit + 40.0
    gap = 30.0

    def Z(z: float) -> float:  # the lower and the upper block, the break between them
        return z - lo0 if z <= lo1 else (lo1 - lo0) + gap + (z - up0)
    d = _Det(sheet, bx, by, w, h, 34.0, 8.0)
    d.box(-100, Z(lo0), -12, Z(lo1), "A-WALL", "brick", "brick")
    d.box(-100, Z(up0), -12, Z(up1), "A-WALL", "brick", "brick")
    d.box(-12, Z(lo0), 0, Z(lo1), "A-WALL", "paint")
    d.box(-12, Z(up0), 0, Z(soffit), "A-WALL", "paint")
    d.box(-100, Z(soffit), 230, Z(up1), "A-WALL", "rcc", "rcc")  # slab
    d.box(sp["batt"], Z(lo0), sp["batt"] + sp["core"], Z(top), "A-ELEV", sp["mat_core"])  # panel
    d.box(sp["batt"] + sp["core"], Z(lo0), depth, Z(top), "A-ELEV", sp["mat_skin"])
    d.box(0, Z(top - 110), sp["batt"], Z(top - 60), "A-FURN", "wood")  # the top batten
    d.box(10, Z(fc), 230, Z(fc + 12), "A-CEIL", "gypsum")  # the board, 10 off the wall
    d.box(0, Z(fc + 12), 25, Z(fc + 37), "A-CEIL", "metal")  # GI perimeter channel
    d.box(165, Z(fc + 12), 215, Z(fc + 32), "A-CEIL", "metal")  # C50 x 20 intermediate channel
    d.box(120, Z(fc + 32), 230, Z(fc + 47), "A-CEIL", "metal")  # main channel
    d.ln(190, Z(fc + 47), 190, Z(lo1), "A-CEIL")  # 8 dia hanger, broken between the levels
    d.ln(190, Z(up0), 190, Z(soffit), "A-CEIL")
    d.brk(-100, -12, Z(lo1))
    d.brk(-100, -12, Z(up0))
    d.brk(190 - 18, 190 + 18, Z(lo1) + gap / 2)
    if sp["led"]:
        d.box(4, Z(top - 45), 21, Z(top - 28), "E-LITE", None)  # LED strip in its profile, lighting the open flutes
        for r_ in (16.0, 28.0):
            sheet.arc(*d.P(21, Z(top - 36.5)), r_ * d.f, -50, 50, "E-LITE")
    d.dim_z(Z(top), Z(fc), -125, -100, f"{fc - top:.0f}")
    d.dim_z(Z(lo1), Z(up0), -125, -100, f"{soffit - fc:.0f}")
    below = [(12, Z(fc + 25), ["GI PERIMETER CHANNEL 25 x 25"]), (150, Z(fc + 8), ["12.5 MM GYPSUM BOARD", "(PUTTY + PAINT)"]),
             (5, Z(fc + 3), ["10 MM SHADOW GAP"]),
             (12, Z(top - 36), ["LED STRIP IN ALU PROFILE", "BEHIND OPEN FLUTES ONLY"]) if sp["led"] else
             (depth - 3, Z(top - 30), ["STONE RUNS UP TO THE BOARD", "SOLID STONE: NO BACKLIGHT"])]
    d.callouts(below, 72.0, 60.0)
    d.callouts([(190, Z(soffit - 25), ["8 DIA ROD"]), (150, Z(soffit + 20), ["SLAB"])], 244.0, 236.0)
    _title(sheet, bx + w / 2, by + h - 7 * s, "DETAIL 2 - CEILING JUNCTION", "SCALE 1:5")


def _det_batten(sheet: Any, bx: float, by: float, w: float, h: float, sp: dict, depth: float) -> None:
    """Detail 3: a horizontal section at a batten: masonry, plaster, the batten and its plug and screw, the panel with
    its flutes (rib 25, flute 20, 6 deep) and the 3 mm joint between two panels, the pins hidden in a flute."""
    s = sheet.scale
    d = _Det(sheet, bx, by, w, h, 12.0, 24.0)
    V = 330.0
    d.box(0, -60, V, -12, "A-WALL", "brick", "brick")
    d.box(0, -12, V, 0, "A-WALL", "paint")
    d.box(0, 0, V, sp["batt"], "A-FURN", "wood")  # the batten, cut along its length
    j0, j1 = 168.5, 171.5  # the joint, centred in a flute
    a0, a1 = sp["batt"], sp["batt"] + sp["core"]
    for p0, p1 in ((0.0, j0), (j1, V)):
        d.box(p0, a0, p1, a1 - (6 if sp["led"] else 0), "A-ELEV", sp["mat_core"])
        if sp["led"]:  # fluted: ribs 25 wide every 45, the skin over the ribs
            k = 0
            while 45 * k < p1:
                r0, r1 = max(45.0 * k, p0), min(45.0 * k + 25, p1)
                if r1 - r0 > 1:
                    d.box(r0, a1 - 6, r1, a1, "A-ELEV", sp["mat_core"])
                    d.box(r0, a1, r1, depth, "A-ELEV", sp["mat_skin"])
                k += 1
        else:
            d.box(p0, a1, p1, depth, "A-ELEV", sp["mat_skin"])
    d.ln(100, -50, 100, sp["batt"] - 3, "A-FURN")  # screw and plug into the masonry
    d.box(96, -50, 104, -12, "A-FURN", None)
    d.ln(35, a1 - 6 if sp["led"] else a1, 35, 8, "A-FURN")  # a pin through the panel into the batten, in a flute
    d.brk(0, V, -60)
    d.dim_z(0, sp["batt"], V + 25, V, f"{sp['batt']:.0f}")
    d.dim_z(0, depth, V + 40, V, f"{depth:.0f}", True)
    rows = [(10, 13, [sp["frame"][0].split(" @")[0] + ", CUT ALONG ITS LENGTH", "(@450 C/C VERTICALLY)"]),
            (35, a1, ["PIN 35 MM IN THE FLUTE @300", "(FLUTE 6 DEEP, 20 WIDE, PITCH 45)"] if sp["led"] else ["12 MM BWP PLY BACKING"]),
            (100, -30, ["PLUG + SCREW INTO THE MASONRY", "@ 600, PACKED LEVEL"]),
            (170, a1, ["3 MM PANEL JOINT, ON A BATTEN"] if sp["led"] else ["3 MM STONE JOINT, SILICONE POINTED"])]
    d.vlabels(rows, 175.0)
    _title(sheet, bx + w / 2, by + h - 7 * s, "DETAIL 3 - BATTEN FIXING + PANEL JOINT", "SCALE 1:5")


def _det_access(sheet: Any, bx: float, by: float, w: float, h: float, sp: dict, depth: float) -> None:
    """Detail 4: the top edge of the removable access panel behind the TV or AC: a flush leaf on two magnetic
    catches, 2 mm joints, the 25 mm service void behind it for conduit and AC pipes. Its bottom edge is the same."""
    s = sheet.scale
    d = _Det(sheet, bx, by, w, h, 34.0, 40.0)
    d.box(-100, -200, -12, 100, "A-WALL", "brick", "brick")
    d.box(-12, -200, 0, 100, "A-WALL", "paint")
    d.box(0, 5, sp["batt"], 55, "A-FURN", "wood")  # the frame batten over the opening
    d.box(sp["batt"], 1, sp["batt"] + sp["core"], 100, "A-ELEV", sp["mat_core"])  # the fixed panel above
    d.box(sp["batt"] + sp["core"], 1, depth, 100, "A-ELEV", sp["mat_skin"])
    d.box(sp["batt"], -200, sp["batt"] + sp["core"], -1, "A-ELEV", sp["mat_core"])  # the removable leaf, a flush fit
    d.box(sp["batt"] + sp["core"], -200, depth, -1, "A-ELEV", sp["mat_skin"])
    d.box(sp["batt"] + 3, -9, sp["batt"] + 9, -1, "A-FURN", "metal")  # magnet in the leaf's edge
    d.box(sp["batt"] + 3, 1, sp["batt"] + 9, 5, "A-FURN", "metal")  # steel plate in the fixed panel
    for pu, pz in ((8.0, -60.0), (17.0, -110.0)):  # services in the void: conduit, AC pipes
        sheet.circle(*d.P(pu, pz), 7 * d.f, "A-FURN")
    d.brk(-100, -12, -200)
    d.brk(sp["batt"], depth, -200)
    d.dim_z(-1, 1, depth + 14, depth, "2 MM JOINT", True)
    leaf = f"FLUSH LEAF {sp['core']:.0f}" + (f" + {sp['skin']:.0f}" if sp["skin"] else "")
    d.callouts([(12, 30, ["FRAME BATTEN 25 x 50"]), (sp["batt"] + 6, -5, ["MAGNET + STEEL PLATE", "(2 CATCHES PER LEAF)"]),
                (sp["batt"] + sp["core"] / 2, -100, [leaf, "(NOT GLUED OR NAILED)"]), (8, -60, ["25 MM SERVICE VOID", "CONDUIT / AC PIPES"])], 78.0, 66.0)
    _title(sheet, bx + w / 2, by + h - 7 * s, "DETAIL 4 - REMOVABLE ACCESS PANEL", "SCALE 1:5")


def wall_panel_section(b: Building, room: Room, kind: str = "bedroom") -> Any:
    """The section through a room's panelled wall (docs/knowledge/WALL_PANELLING.md section 11) at 1:20, with the
    four 1:5 details it points to: the foot (skirting and floor), the top (ceiling junction and LED channel), a
    batten fixing with the panel joint, and the removable access panel. The superhatch twin fills the materials."""
    D = _d()
    sheet = D.Sheet(f"wall-section-{D._slug(room.name)}", f"WALL PANEL SECTION - {room.name.upper()}", 20)
    s = sheet.scale
    sp = _panel_spec(kind)
    soffit = b.storey_height - b.slab
    fc = min(b.ceiling, soffit - 300)
    depth = sp["batt"] + sp["core"] + sp["skin"]
    top = fc - 150 if sp["led"] else fc
    bot = 108.0
    XB = 600.0  # the room side is shown to here, then broken
    # the masonry, plaster and slabs
    brick = Rect(-242, -50, -12, soffit)
    sheet.rect(brick.x0, brick.y0, brick.w, brick.h, "A-WALL")
    sheet.fill_rect(brick.x0, brick.y0, brick.w, brick.h, "brick")
    D._hatch_region(sheet, brick, [], 1.2 * s, "A-WALL-PATT")
    sheet.rect(-12, 0, 12, soffit, "A-WALL")
    sheet.fill_rect(-12, 0, 12, soffit, "paint")
    for z0, z1, mat in ((-200, -50, "rcc"), (soffit, soffit + SLAB_T, "rcc")):
        q = Rect(-242, z0, XB, z1)
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-WALL")
        sheet.fill_rect(q.x0, q.y0, q.w, q.h, mat)
        D._rcc_hatch(sheet, q)
    sheet.rect(-12, -50, XB + 12, 50, "A-FLOR")  # the floor finish: 30 screed + 20 tile
    sheet.fill_rect(-12, -50, XB + 12, 30, "screed")
    sheet.fill_rect(-12, -20, XB + 12, 20, "tile")
    sheet.line(-12, -20, XB, -20, "A-FLOR")
    sheet.line(-12, 0, XB, 0, "A-FLOR")
    # the framework, panel, finish, skirting
    n = max(1, math.ceil((top - bot - 50) / 450))
    zs = [bot + 12 + (top - bot - 62) * i / n for i in range(n + 1)]  # battens at most 450 c/c, the last at the panel's top
    for z in zs:
        sheet.rect(0, z, sp["batt"], 50, "A-FURN")
        sheet.fill_rect(0, z, sp["batt"], 50, "wood")
    sheet.rect(sp["batt"], bot, sp["core"], top - bot, "A-ELEV")
    sheet.fill_rect(sp["batt"], bot, sp["core"], top - bot, sp["mat_core"])
    sheet.rect(sp["batt"] + sp["core"], bot, sp["skin"], top - bot, "A-ELEV")
    sheet.fill_rect(sp["batt"] + sp["core"], bot, sp["skin"], top - bot, sp["mat_skin"])
    sheet.rect(0, 0, depth, 100, "A-FURN")
    sheet.fill_rect(0, 0, depth, 100, "wood")
    for zz in (700.0, 990.0):  # the removable access leaf's joints
        sheet.line(sp["batt"], zz, depth, zz, "A-ELEV")
    if sp["led"]:  # the LED strip behind the open flutes at the panel's top
        sheet.rect(4, top - 45, 17, 17, "E-LITE")
    # the false ceiling: the board 10 off the wall on a GI perimeter channel, a hanger 450 from the wall
    sheet.rect(10, fc, XB - 10, 12, "A-CEIL")
    sheet.fill_rect(10, fc, XB - 10, 12, "gypsum")
    sheet.rect(0, fc + 12, 25, 25, "A-CEIL")
    sheet.rect(425, fc + 12, 50, 20, "A-CEIL")
    sheet.rect(250, fc + 32, 400, 15, "A-CEIL")
    sheet.line(450, fc + 47, 450, soffit, "A-CEIL")
    for z in (soffit, -200):  # breaks where the room side is cut
        pts = [(XB + (9 if k % 2 else -9), z + (SLAB_T if z == soffit else 150) * k / 4) for k in range(5)]
        sheet.polyline(pts, "A-ANNO", closed=False)
    # the detail circles: where each 1:5 detail is cut
    spots = {1: (depth / 2, 60.0), 2: (depth / 2, fc - 20.0), 3: (sp["batt"] / 2, zs[len(zs) // 2] + 25), 4: (depth / 2, 845.0)}
    for k_, (px_, pz_) in spots.items():
        sheet.circle(px_, pz_, 150, "A-ANNO")
        sheet.text(px_ + 190, pz_ - 0.8 * s, str(k_), 2.2, "A-ANNO")
    # callouts on the right, in the order of their elements; the stack of leaders runs level, bends, and never crosses
    items = [(300, soffit + SLAB_T / 2, ["RCC SLAB 150"]),
             (450, (fc + soffit) / 2, ["8 DIA GI HANGER @1200 C/C", "(FIRST 450 FROM THE WALL)"]),
             (300, fc + 6, ["12.5 MM GYPSUM BOARD", "(10 MM SHADOW GAP AT THE WALL)"]),
             (12, fc + 25, ["GI PERIMETER CHANNEL 25 x 25"]),
             (12, top - 36, ["LED STRIP IN ALU PROFILE", "(BEHIND OPEN FLUTES ONLY)"]) if sp["led"] else
             (depth - 6, top - 40, ["SOLID STONE TO THE BOARD", "(NO BACKLIGHT)"]),
             (sp["batt"] + sp["core"] + sp["skin"] / 2, 1900, sp["skin_t"]),
             (sp["batt"] + sp["core"] / 2, 1500, sp["core_t"]),
             (sp["batt"] / 2, zs[2 % len(zs)] + 25, sp["frame"]),
             (depth / 2, 845, ["REMOVABLE ACCESS PANEL", "(BEHIND TV / AC, 25 MM VOID)"]),
             (-6, 600, ["12 MM CEMENT PLASTER", "(LEVELLED TO A LASER DATUM)"]),
             (-120, 1100, ["230 BRICK MASONRY"]),
             (depth / 2, 50, [f"MDF SKIRTING 100 x {depth:.0f}", "(PAINTED, 8 MM SHADOW GAP)"]),
             (300, -25, ["20 TILE ON 30 SCREED"]),
             (300, -125, ["RCC FLOOR SLAB"])]
    _callouts(sheet, XB + 14 * s, items, elbow=True)
    # levels and heights on the left
    zl = sorted({0.0, 100.0, bot, top, fc, soffit})
    D._dim_chain(sheet, "y", [z for z in zl if z not in (bot,)], -242 - 9 * s, -242)
    lv = [(0.0, "FFL ±0.00"), (top, f"PANEL TOP +{top / 1000:.2f}"), (fc, f"FC +{fc / 1000:.2f}"), (soffit, f"SLAB +{soffit / 1000:.2f}")]
    _lvl_tags(sheet, -242 - 14 * s, lv)
    _title(sheet, XB / 2 - 100, -200 - 14 * s, f"SECTION THROUGH PANELLED WALL - {room.name.upper()}", "SCALE 1:20")
    # the four 1:5 details, two by two, right of the callouts
    bw, bh = 100 * s, 104 * s
    x0 = XB + 14 * s + 45 * s
    y1_ = soffit + SLAB_T - bh
    y2_ = y1_ - bh - 4 * s
    _det_skirting(sheet, x0, y1_, bw, bh, sp, depth)
    _det_ceiling(sheet, x0 + bw + 4 * s, y1_, bw, bh, sp, depth, fc, soffit, top)
    _det_batten(sheet, x0, y2_, bw, bh, sp, depth)
    _det_access(sheet, x0 + bw + 4 * s, y2_, bw, bh, sp, depth)
    notes = ["NOTES:", "1. DIMENSIONS IN MM. FRAMEWORK AND PANEL SIZES ARE FINISHED SIZES.",
             "2. ELECTRICAL AND TV POINTS ARE FIXED FIRST AND CUT THROUGH THE PANEL (BOXES FLUSH).",
             "3. FRAME FIXED TO A LASER DATUM, PACKED LEVEL, PLUGGED AND SCREWED INTO MASONRY.",
             "4. THE REMOVABLE ACCESS PANEL BEHIND TV / AC / PLUMBING IS NOT GLUED OR NAILED.",
             "5. BACKLIGHT ONLY BEHIND OPEN FLUTES, JALI OR ACRYLIC, NEVER SOLID STONE OR LAMINATE.",
             "6. NOT FOR CONSTRUCTION WITHOUT THE CARPENTER'S SHOP DRAWING."]
    D._notes(sheet, -242 - 52 * s, -200 - 32 * s, notes)
    sheet.key = (b, room)
    return sheet


# -- false-ceiling sheet: reflected ceiling plan, sections A-A and B-B, cove detail ---------------------------------------
# docs/knowledge/CEILING_DINING_REFERENCES.md (sections 1-3, 7-9) and CEILING_PARTITION_BRIEF.md.

def _round_rect(sheet: Any, x0: float, y0: float, x1: float, y1: float, R: float, layer: str, dash: bool = False) -> None:
    """A rectangle with its corners rounded to radius R: four sides and four quarter arcs (the sides dashed on request)."""
    R = max(0.0, min(R, (x1 - x0) / 2, (y1 - y0) / 2))

    def seg(a: float, b_: float, c: float, d: float) -> None:
        if dash:
            sheet.dashed(a, b_, c, d, layer, 2.0, 1.0)
        else:
            sheet.line(a, b_, c, d, layer)
    seg(x0 + R, y0, x1 - R, y0); seg(x1, y0 + R, x1, y1 - R); seg(x1 - R, y1, x0 + R, y1); seg(x0, y1 - R, x0, y0 + R)
    for cx, cy, a0 in ((x0 + R, y0 + R, 180), (x1 - R, y0 + R, 270), (x1 - R, y1 - R, 0), (x0 + R, y1 - R, 90)):
        sheet.arc(cx, cy, R, a0, a0 + 90, layer)


def _round_pts(x0: float, y0: float, x1: float, y1: float, R: float, n: int = 6) -> list[tuple[float, float]]:
    R = max(0.0, min(R, (x1 - x0) / 2, (y1 - y0) / 2))
    pts = []
    for cx, cy, a0 in ((x1 - R, y0 + R, -90), (x1 - R, y1 - R, 0), (x0 + R, y1 - R, 90), (x0 + R, y0 + R, 180)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    return pts


def _dim1(sheet: Any, axis: str, a: float, c: float, at: float, ref: float, text: str, flip: bool = False) -> None:
    """One dimension with its own text (an enlarged detail prints real sizes, not drawn sizes)."""
    s = sheet.scale
    t = 1.0 * s
    if axis == "x":
        for p in (a, c):
            sheet.line(p, ref, p, at + math.copysign(1.5 * s, at - ref), "A-DIMS")
            sheet.line(p - t, at - t, p + t, at + t, "A-DIMS")
        sheet.line(a, at, c, at, "A-DIMS")
        sheet.text((a + c) / 2, at + 0.8 * s, text, 1.8, "A-DIMS", "center")
    else:
        for p in (a, c):
            sheet.line(ref, p, at + math.copysign(1.5 * s, at - ref), p, "A-DIMS")
            sheet.line(at - t, p - t, at + t, p + t, "A-DIMS")
        sheet.line(at, a, at, c, "A-DIMS")
        w = len(text) * 1.8 * 0.82 * s  # the text reads upward, beside the line
        sheet.text(at + (2.6 * s if flip else -0.8 * s), (a + c) / 2 - w / 2, text, 1.8, "A-DIMS", "left", 90)


def _lvl_tags(sheet: Any, x: float, levels: list[tuple[float, str]]) -> None:
    """Level tags down the left of a section: a marker on each level at x, its label (to the left) spread clear of the next one's."""
    s = sheet.scale
    D = _d()
    order = sorted(range(len(levels)), key=lambda i: levels[i][0])
    ys = D._spread([levels[i][0] for i in order], 3.6 * s)
    for k, i in enumerate(order):
        z, label = levels[i]
        sheet.polyline([(x, z), (x - 1.2 * s, z + 2.0 * s), (x + 1.2 * s, z + 2.0 * s)], "A-ANNO-LEVL")
        sheet.line(x, z, x - 3 * s, ys[k], "A-ANNO-LEVL")
        sheet.text(x - 3.5 * s, ys[k] - 0.7 * s, label, 1.8, "A-ANNO-LEVL", "right")


def _cut_mark(sheet: Any, x: float, y: float, look: tuple[int, int], letter: str) -> None:
    """A section mark end: a circle with the letter, and an arrow showing the way the section looks."""
    s = sheet.scale
    sheet.circle(x, y, 2.2 * s, "A-ANNO")
    sheet.text(x, y - 0.8 * s, letter, 2.2, "A-ANNO", "center")
    lx, ly = look
    x1, y1 = x + lx * 9 * s, y + ly * 9 * s
    sheet.line(x + lx * 2.2 * s, y + ly * 2.2 * s, x1, y1, "A-ANNO")
    nx, ny = -ly, lx
    sheet.polyline([(x1 + lx * 2 * s, y1 + ly * 2 * s), (x1 + nx * 1 * s, y1 + ny * 1 * s), (x1 - nx * 1 * s, y1 - ny * 1 * s)], "A-ANNO")


def _ceil_symbols(sheet: Any, x: float, y: float, kind: str) -> None:
    """A ceiling symbol (downlight, pendant, fan, diffuser ...) as one block reference."""
    from archcad.drawing import _as_block
    _as_block(sheet, f"CEIL-{kind}", x, y, lambda: _ceil_symbols_geom(sheet, x, y, kind))


def _ceil_symbols_geom(sheet: Any, x: float, y: float, kind: str) -> None:
    """The legend symbols, at a paper size."""
    s = sheet.scale
    if kind == "light":
        r = max(60.0, 1.1 * s)
        sheet.circle(x, y, r, "E-LITE")
        d = r / math.sqrt(2)
        sheet.line(x - d, y - d, x + d, y + d, "E-LITE"); sheet.line(x - d, y + d, x + d, y - d, "E-LITE")
    elif kind == "fan":
        sheet.circle(x, y, 3.2 * s, "E-LITE"); sheet.circle(x, y, 0.7 * s, "E-LITE")
        for k in range(3):
            a = math.radians(90 + 120 * k)
            sheet.line(x + 0.7 * s * math.cos(a), y + 0.7 * s * math.sin(a), x + 2.9 * s * math.cos(a), y + 2.9 * s * math.sin(a), "E-LITE")
    elif kind == "pendant":
        sheet.circle(x, y, 2.2 * s, "E-LITE"); sheet.circle(x, y, 0.8 * s, "E-LITE")
    elif kind == "cove":
        sheet.dashed(x - 4 * s, y, x + 4 * s, y, "E-LITE", 1.6, 0.9)
    elif kind == "diffuser":
        sheet.rect(x - 4 * s, y - 0.7 * s, 8 * s, 1.4 * s, "M-HVAC-EQPM")
        sheet.line(x - 4 * s, y, x + 4 * s, y, "M-HVAC-EQPM")
    elif kind == "access":
        sheet.rect(x - 1.7 * s, y - 1.7 * s, 3.4 * s, 3.4 * s, "A-CEIL")
        sheet.line(x - 1.7 * s, y - 1.7 * s, x + 1.7 * s, y + 1.7 * s, "A-CEIL"); sheet.line(x - 1.7 * s, y + 1.7 * s, x + 1.7 * s, y - 1.7 * s, "A-CEIL")
    elif kind == "pocket":
        sheet.rect(x - 4 * s, y - 0.7 * s, 8 * s, 1.4 * s, "A-CEIL")
        sheet.text(x, y - 0.8 * s, "CP", 1.8, "A-CEIL", "center")


def _ceil_section(sheet: Any, ox: float, fy: float, L: float, wl: float, wr: float, soffit: float, B: float, C: float, bw: float,
                  pocket_l: bool, pocket_r: bool, fan: bool) -> dict:
    """One ceiling section: the cut walls (brick), the slab (RCC), the floor, the 12.5 gypsum boards of the band and the
    raised coffer with the cove between them (step 100, lip 60, recess 150, LED strip in its profile), the curtain
    pocket at a window wall, C50x20 intermediate channels (at most 400 c/c), the main channel, and the 8 dia hangers (at
    most 1200 c/c, the first and last at most 450 from the walls). Returns the points the callouts point at."""
    D = _d()
    s = sheet.scale
    Z = lambda z: fy + z  # noqa: E731
    for x0, w in ((ox - wl, wl), (ox + L, wr)):  # the cut walls
        q = Rect(x0, Z(-150), x0 + w, Z(soffit + SLAB_T))
        sheet.rect(q.x0, q.y0, q.w, q.h, "A-WALL")
        D._hatch_region(sheet, q, [], 1.2 * s, "A-WALL-PATT")
    slab = Rect(ox - wl, Z(soffit), ox + L + wr, Z(soffit + SLAB_T))
    sheet.rect(slab.x0, slab.y0, slab.w, slab.h, "A-WALL")
    D._rcc_hatch(sheet, slab)
    sheet.rect(ox - wl, Z(-150), L + wl + wr, 150, "A-FLOR")
    D._hatch_region(sheet, Rect(ox - wl, Z(-150), ox + L + wr, Z(0)), [], 1.0 * s, "A-FLOR-PATT")
    sheet.line(ox, Z(0), ox + L, Z(0), "A-FLOR")
    BT = 12.0  # the gypsum board

    def R_(side: int, u0: float, u1: float, z0: float, h: float, layer: str = "A-CEIL", mat: str | None = None) -> None:
        """A rectangle given by its distance u0..u1 from the wall on one side (0 left, 1 right)."""
        xa, xb = (ox + u0, ox + u1) if side == 0 else (ox + L - u1, ox + L - u0)
        sheet.rect(xa, Z(z0), xb - xa, h, layer)
        if mat:
            sheet.fill_rect(xa, Z(z0), xb - xa, h, mat)
    ledge_u1 = bw + 150
    for side, pocket in ((0, pocket_l), (1, pocket_r)):
        p = 200.0 if pocket else 0.0
        R_(side, p, bw + BT, B, BT, mat="gypsum")  # the band's board
        R_(side, bw, bw + BT, B, 160.0, mat="gypsum")  # the riser, up to the top of the lip (60 above the 100 step)
        R_(side, bw, ledge_u1, B + 100, BT, mat="gypsum")  # the ledge the LED sits on: recess 150
        R_(side, ledge_u1 - BT, ledge_u1, B + 100, C + BT - (B + 100), mat="gypsum")  # the coffer's riser
        if pocket:  # the curtain pocket: the board returns up 150 and caps over the 200 slot, the track in it
            R_(side, p, p + BT, B, 150.0 + BT, mat="gypsum")
            R_(side, 0, p + BT, B + 150, BT, mat="gypsum")
            R_(side, 40, 160, B + 150 - 28, 28, "A-FURN")  # the curtain track
            xc = ox + 100 if side == 0 else ox + L - 100
            sheet.dashed(xc, Z(B + 150 - 28), xc, Z(100), "A-ANNO", 2.0, 1.2)  # the curtain, floor length
        # the LED strip in its aluminium profile on the ledge, behind the lip, and its glow washing the coffer
        R_(side, bw + 30, bw + 130, B + 100 + BT, 17.0, "E-LITE")
        xl = ox + bw + 80 if side == 0 else ox + L - bw - 80
        sheet.dashed(xl - 40, Z(B + 100 + BT + 8), xl + 40, Z(B + 100 + BT + 8), "E-LITE", 1, 0.6)
        for r_ in (50.0, 90.0):
            sheet.arc(xl, Z(B + 100 + BT + 17), r_, 55, 125, "E-LITE")
    cu0, cu1 = ledge_u1 - BT, L - ledge_u1 + BT
    sheet.rect(ox + cu0, Z(C), cu1 - cu0, BT, "A-CEIL")  # the coffer's board
    sheet.fill_rect(ox + cu0, Z(C), cu1 - cu0, BT, "gypsum")
    # the suspension: C50x20 intermediate channels every 400 at most, under the main channel; the hangers up to the slab
    coffer_ch: list[float] = []
    runs = [(ox + (200.0 if pocket_l else 0.0), ox + bw, B), (ox + L - bw, ox + L - (200.0 if pocket_r else 0.0), B), (ox + cu0, ox + cu1, C)]
    for xa, xb, zb in runs:
        xa, xb = xa + 25, xb - 25
        n = max(1, math.ceil((xb - xa) / 400))
        for k in range(n + 1):
            xc = xa + (xb - xa) * k / n
            sheet.rect(xc - 25, Z(zb + BT), 50, 20.0, "A-CEIL")
            if zb == C:
                coffer_ch.append(xc)
        sheet.rect(xa - 25, Z(zb + BT + 20), xb - xa + 50, 15.0, "A-CEIL")  # the main channel (V-type carrier), seen along
    first = min(450.0, bw - 100)
    inner = max(L - 2 * first, 0.0)
    n = max(1, math.ceil(inner / 1200)) if inner > 0 else 0
    us = [first + inner * k / n for k in range(n + 1)] if n else [L / 2]
    for u in us:
        zt = (B if (u < bw or u > L - bw) else C) + BT + 35
        sheet.line(ox + u, Z(zt), ox + u, Z(soffit), "A-CEIL")
    if fan:
        _fan(sheet, ox + L / 2, Z(C))
    ch_pick = coffer_ch[-2] if len(coffer_ch) > 1 else coffer_ch[-1]
    return {"hanger": (ox + us[-1], Z((C + BT + 35 + soffit) / 2)), "main": (ox + L - bw - 400, Z(C + BT + 27)),
            "channel": (ch_pick, Z(C + BT + 10)), "board": (max(ox + cu0 + 60, ox + L - bw - 150 - 700), Z(C + BT / 2)),
            "led": (ox + L - bw - 80, Z(B + 100 + BT + 8)), "paint": (ox + L - bw / 2, Z(B)), "cove": (ox + bw + 70, Z(B + 110))}


def _cove_detail(sheet: Any, bx: float, by: float) -> tuple[float, float]:
    """Detail A, the cove at 1:5: the profile drawn enlarged by sheet scale / 5, dimensioned in real mm. (bx, by) is
    the box's lower left; returns the box's width and height."""
    s = sheet.scale
    f = s / 5.0
    mx, mb, mr, mt = 8 * s, 15 * s, 18 * s, 18 * s
    w, h = mx + 330 * f + mr, mb + 270 * f + mt
    sheet.rect(bx, by, w, h, "A-ANNO")
    px, py = bx + mx, by + mb
    P = lambda u, z: (px + f * u, py + f * z)  # noqa: E731

    def box(u0: float, z0: float, u1: float, z1: float, layer: str = "A-CEIL", mat: str | None = None) -> None:
        a, c = P(u0, z0), P(u1, z1)
        sheet.rect(a[0], a[1], c[0] - a[0], c[1] - a[1], layer)
        if mat:
            sheet.fill_rect(a[0], a[1], c[0] - a[0], c[1] - a[1], mat)
    box(0, 0, 112, 12, mat="gypsum"); box(100, 0, 112, 160, mat="gypsum"); box(100, 100, 250, 112, mat="gypsum")
    box(238, 100, 250, 212, mat="gypsum"); box(238, 200, 330, 212, mat="gypsum")
    box(130, 112, 230, 129, "E-LITE")
    a, c = P(140, 121), P(220, 121)
    sheet.dashed(a[0], a[1], c[0], c[1], "E-LITE", 1.2, 0.6)
    cx, cy = P(180, 129)
    for r_ in (45.0, 75.0):  # the glow
        sheet.arc(cx, cy, r_ * f, 55, 125, "E-LITE")
    box(15, 12, 65, 32); box(0, 32, 100, 47); box(270, 212, 320, 232); box(238, 232, 330, 247)  # channels
    for u, z0 in ((40, 47), (300, 247)):  # the 8 dia hangers up to the slab soffit
        a, c = P(u, z0), P(u, 262)
        sheet.line(a[0], a[1], c[0], c[1], "A-CEIL")
    a, c = P(0, 262), P(330, 262)
    sheet.line(a[0], a[1], c[0], c[1], "A-WALL")
    for k in range(0, 13):  # the slab above, hatched
        a, c = P(k * 25, 262), P(k * 25 + 14, 276)
        sheet.line(a[0], a[1], c[0], c[1], "A-WALL-PATT")
    a = P(0, 6)  # the board runs on to the left: a break mark
    sheet.polyline([(a[0] - 1.5 * s, a[1] - 3 * s), (a[0], a[1] + 1 * s), (a[0] - 1.5 * s, a[1] + 5 * s)], "A-ANNO", closed=False)
    # dimensions in real mm
    _dim1(sheet, "y", P(0, 0)[1], P(0, 100)[1], px - 4.5 * s, px, "STEP 100")
    _dim1(sheet, "y", P(0, 100)[1], P(0, 160)[1], px - 4.5 * s, px, "LIP 60")
    _dim1(sheet, "x", P(100, 0)[0], P(250, 0)[0], py - 5 * s, py, "RECESS 150")
    _dim1(sheet, "y", P(0, 0)[1], P(0, 200)[1], px + 330 * f + 6 * s, px + 330 * f, "RISE 200", flip=True)
    a = P(112, 62)
    sheet.text(a[0] + 6 * s, a[1], "12.5 GYPSUM BOARD", 1.8, "A-ANNO")
    sheet.line(P(290, 200)[0], P(290, 200)[1], P(290, 74)[0], P(290, 74)[1] + 0.8 * s, "A-ANNO")
    sheet.text(a[0] + 6 * s, a[1] - 5 * s, "LED STRIP IN AL. PROFILE", 1.8, "A-ANNO")
    sheet.text(a[0] + 6 * s, a[1] - 10 * s, "3000 K, BEHIND 60 LIP", 1.8, "A-ANNO")
    _title(sheet, bx + w / 2, by + h - 7 * s, "DETAIL A - COVE", "SCALE 1:5")
    return w, h


def room_ceiling(b: Building, room: Room) -> Any:
    """The false-ceiling sheet of a bedroom or living room: the reflected ceiling plan (a peripheral band with its
    downlights, a raised coffer with its LED cove, fan, curtain pockets, pendant over a dining table), sections A-A and
    B-B under it with the suspension system and levels, and the cove at 1:5. The superhatch twin fills the band
    (gypsum), the coffer (paint) and the walls (brick)."""
    D = _d()
    sheet = D.Sheet(f"ceiling-{D._slug(room.name)}", f"FALSE CEILING - {room.name.upper()}", 25)
    s = sheet.scale
    r = room.rect
    fp = b.footprint
    ext, par = b.exterior_wall, b.partition
    wt = {"W": ext if r.x0 - fp.x0 < ext + 5 else par, "E": ext if fp.x1 - r.x1 < ext + 5 else par,
          "S": ext if r.y0 - fp.y0 < ext + 5 else par, "N": ext if fp.y1 - r.y1 < ext + 5 else par}
    soffit = b.storey_height - b.slab
    B = min(b.ceiling, soffit - 300)  # the band's board
    rise = 200.0 if soffit - (B + 200) >= 150 else max(100.0, soffit - 150 - B)
    C = B + rise  # the raised coffer's board
    bw = 600.0 if min(r.w, r.h) >= 2700 else 450.0  # the band; shown up to the lip's face
    dl = 450.0 if bw == 600.0 else 300.0  # downlights this far off the walls
    W, H = r.w, r.h
    cx0, cy0, cx1, cy1 = r.x0 + bw + 150, r.y0 + bw + 150, r.x1 - bw - 150, r.y1 - bw - 150  # the coffer
    cw, ch = cx1 - cx0, cy1 - cy0
    face = {sd: D._face_openings(b, r, sd) for sd in "NESW"}
    windows = {sd: [o for o in os_ if o.kind == "window"] for sd, os_ in face.items()}
    # -- the reflected ceiling plan, at the room's own coordinates ------------------------------------------------
    ro = Rect(r.x0 - wt["W"], r.y0 - wt["S"], r.x1 + wt["E"], r.y1 + wt["N"])
    holes = [r]
    for sd, os_ in face.items():
        for o in os_:
            a, c = o.along()
            holes.append({"N": Rect(a, r.y1, c, ro.y1), "S": Rect(a, ro.y0, c, r.y0), "E": Rect(r.x1, a, ro.x1, c), "W": Rect(ro.x0, a, r.x0, c)}[sd])
    D._hatch_region(sheet, ro, holes, 1.2 * s, "A-WALL-PATT")  # the walls, brick; a gap at every door and window
    gp = lambda sd: [o.along() for o in face[sd]]  # noqa: E731
    D._gapped(sheet, "y", r.y1, r.x0, r.x1, gp("N"), "A-WALL"); D._gapped(sheet, "y", r.y0, r.x0, r.x1, gp("S"), "A-WALL")
    D._gapped(sheet, "x", r.x1, r.y0, r.y1, gp("E"), "A-WALL"); D._gapped(sheet, "x", r.x0, r.y0, r.y1, gp("W"), "A-WALL")
    D._gapped(sheet, "y", ro.y1, ro.x0, ro.x1, gp("N"), "A-WALL"); D._gapped(sheet, "y", ro.y0, ro.x0, ro.x1, gp("S"), "A-WALL")
    D._gapped(sheet, "x", ro.x1, ro.y0, ro.y1, gp("E"), "A-WALL"); D._gapped(sheet, "x", ro.x0, ro.y0, ro.y1, gp("W"), "A-WALL")
    for sd, os_ in face.items():
        for o in os_:
            a, c = o.along()
            for p in (a, c):  # the jambs
                if sd in ("N", "S"):
                    sheet.line(p, r.y1 if sd == "N" else ro.y0, p, ro.y1 if sd == "N" else r.y0, "A-WALL")
                else:
                    sheet.line(r.x1 if sd == "E" else ro.x0, p, ro.x1 if sd == "E" else r.x0, p, "A-WALL")
            if o.kind == "window":
                for fr in (0.35, 0.65):
                    if sd in ("N", "S"):
                        y_ = (r.y1 + wt["N"] * fr) if sd == "N" else (r.y0 - wt["S"] * fr)
                        sheet.line(a, y_, c, y_, "A-GLAZ")
                    else:
                        x_ = (r.x1 + wt["E"] * fr) if sd == "E" else (r.x0 - wt["W"] * fr)
                        sheet.line(x_, a, x_, c, "A-GLAZ")
    # the zones: the band (gypsum) round the room, the coffer (paint) inside its rounded outline
    sheet.fill_rect(r.x0, r.y0, W, bw + 150, "gypsum"); sheet.fill_rect(r.x0, r.y1 - bw - 150, W, bw + 150, "gypsum")
    sheet.fill_rect(r.x0, r.y0 + bw + 150, bw + 150, H - 2 * bw - 300, "gypsum"); sheet.fill_rect(r.x1 - bw - 150, r.y0 + bw + 150, bw + 150, H - 2 * bw - 300, "gypsum")
    sheet.fill(_round_pts(cx0, cy0, cx1, cy1, 150.0), "paint")
    _round_rect(sheet, r.x0 + bw, r.y0 + bw, r.x1 - bw, r.y1 - bw, 300.0, "A-CEIL")  # the lip's face, where the band ends
    _round_rect(sheet, cx0, cy0, cx1, cy1, 150.0, "A-CEIL")  # the coffer's edge: R150
    _round_rect(sheet, r.x0 + bw + 75, r.y0 + bw + 75, r.x1 - bw - 75, r.y1 - bw - 75, 225.0, "E-LITE", dash=True)  # the cove LED
    # the curtain pocket: 200 along each window
    for sd, ws in windows.items():
        for o in ws:
            a, c = o.along()
            lo, hi = (r.x0, r.x1) if sd in ("N", "S") else (r.y0, r.y1)
            a, c = max(a - 150, lo), min(c + 150, hi)
            q = {"N": Rect(a, r.y1 - 200, c, r.y1), "S": Rect(a, r.y0, c, r.y0 + 200), "E": Rect(r.x1 - 200, a, r.x1, c), "W": Rect(r.x0, a, r.x0 + 200, c)}[sd]
            sheet.rect(q.x0, q.y0, q.w, q.h, "A-CEIL")
            sheet.text(q.cx, q.cy - 0.8 * s, "CP", 1.8, "A-CEIL", "center")
    # downlights in the band, dl off the walls, 1200 apart at most
    nx = max(1, math.ceil((W - 2 * dl) / 1200)); ny = max(1, math.ceil((H - 2 * dl) / 1200))
    lx = [r.x0 + dl + (W - 2 * dl) * k / nx for k in range(nx + 1)]
    ly = [r.y0 + dl + (H - 2 * dl) * k / ny for k in range(ny + 1)]
    lights = {(x, y) for x in lx for y in (ly[0], ly[-1])} | {(x, y) for y in ly for x in (lx[0], lx[-1])}
    for x, y in sorted(lights):
        _ceil_symbols(sheet, x, y, "light")
    # the fan at the coffer's centre, and the services in the coffer when it is big enough
    fr = max(300.0, min(600.0, min(cw, ch) / 2 - 200))
    cx, cy = r.cx, r.cy
    sheet.circle(cx, cy, fr, "E-LITE"); sheet.circle(cx, cy, 70, "E-LITE")
    for k in range(3):
        th = math.radians(90 + 120 * k)
        d, n_ = (math.cos(th), math.sin(th)), (-math.sin(th), math.cos(th))
        sheet.polyline([(cx + d[0] * 80 + n_[0] * 35, cy + d[1] * 80 + n_[1] * 35), (cx + d[0] * (fr - 50) + n_[0] * 55, cy + d[1] * (fr - 50) + n_[1] * 55),
                        (cx + d[0] * (fr - 50) - n_[0] * 55, cy + d[1] * (fr - 50) - n_[1] * 55), (cx + d[0] * 80 - n_[0] * 35, cy + d[1] * 80 - n_[1] * 35)], "E-LITE")
    if ch / 2 >= fr + 450 and cw >= 1400:  # the AC linear slot diffuser along the coffer's far edge
        y_ = cy1 - 250
        sheet.rect(cx - 600, y_ - 50, 1200, 100, "M-HVAC-EQPM"); sheet.line(cx - 600, y_, cx + 600, y_, "M-HVAC-EQPM")
    if cw >= 1800 and ch >= 1800:  # a 450 x 450 access panel in a coffer corner
        sheet.rect(cx0 + 250, cy0 + 250, 450, 450, "A-CEIL")
        sheet.line(cx0 + 250, cy0 + 250, cx0 + 700, cy0 + 700, "A-CEIL"); sheet.line(cx0 + 250, cy0 + 700, cx0 + 700, cy0 + 250, "A-CEIL")
    for f in D.fixtures(b):  # a pendant centred over a dining table
        if f.room == room.name and f.kind == "table" and cx0 < f.rect.cx < cx1 and cy0 < f.rect.cy < cy1:
            sheet.circle(f.rect.cx, f.rect.cy, 250, "E-LITE"); sheet.circle(f.rect.cx, f.rect.cy, 90, "E-LITE")
            sheet.line(f.rect.cx - 330, f.rect.cy, f.rect.cx + 330, f.rect.cy, "E-LITE"); sheet.line(f.rect.cx, f.rect.cy - 330, f.rect.cx, f.rect.cy + 330, "E-LITE")
            break
    # level tags on the zones, leaders out to the right of the plan
    ys = sorted(ly)
    gap_y = max((ys[k] + ys[k + 1]) / 2 for k in range(len(ys) - 1)) if len(ys) > 1 else cy
    x0R = ro.x1 + 56 * s  # the legend column
    lvl = [(r.x1 - 300, gap_y, [f"BAND FC +{B / 1000:.2f}", f"(-{soffit - B:.0f} FROM SLAB)"]),
           (cx1 - 150, cy, [f"COFFER FC +{C / 1000:.2f}", f"(-{soffit - C:.0f} FROM SLAB)"]),
           (cx1 - 250, cy0 + 250, [f"SLAB SOFFIT +{soffit / 1000:.2f}", "(ALL ZONES HUNG FROM IT)"])]
    _callouts(sheet, ro.x1 + 14 * s, lvl)
    # chains: band / coffer / band both ways, the light spacing along the top
    D._dim_chain(sheet, "x", [r.x0, r.x0 + bw, r.x1 - bw, r.x1], ro.y0 - 14 * s, ro.y0)
    D._dim_chain(sheet, "x", [r.x0, r.x1], ro.y0 - 21 * s, ro.y0)
    D._dim_chain(sheet, "y", [r.y0, r.y0 + bw, r.y1 - bw, r.y1], ro.x0 - 14 * s, ro.x0)
    D._dim_chain(sheet, "y", [r.y0, r.y1], ro.x0 - 21 * s, ro.x0)
    D._dim_chain(sheet, "x", [r.x0] + sorted(lx) + [r.x1], ro.y1 + 14 * s, ro.y1)
    # section marks: A-A across the room looking north, B-B along it looking west
    ma, mb_ = ro.x0 - 7.2 * s, ro.x1 + 7.2 * s
    sheet.dashed(ma, cy, mb_, cy, "A-ANNO", 4.0, 1.5)
    _cut_mark(sheet, ma, cy, (0, 1), "A"); _cut_mark(sheet, mb_, cy, (0, 1), "A")
    mc, md = ro.y0 - 7.2 * s, ro.y1 + 7.2 * s
    sheet.dashed(cx, mc, cx, md, "A-ANNO", 4.0, 1.5)
    _cut_mark(sheet, cx, mc, (-1, 0), "B"); _cut_mark(sheet, cx, md, (-1, 0), "B")
    _title(sheet, r.cx, ro.y1 + 26 * s, f"REFLECTED CEILING PLAN - {room.name.upper()}", f"SCALE 1:{s}")
    # -- the sections, under the plan ------------------------------------------------------------------------------
    y_top = ro.y0 - 32 * s
    fy = y_top - (soffit + SLAB_T)
    pa = (bool(windows["W"]), bool(windows["E"]))
    pb = (bool(windows["S"]), bool(windows["N"]))
    ox_b = ro.x1 + 24 * s + wt["S"]
    anc_a = _ceil_section(sheet, r.x0, fy, W, wt["W"], wt["E"], soffit, B, C, bw, pa[0], pa[1], True)
    anc_b = _ceil_section(sheet, ox_b, fy, H, wt["S"], wt["N"], soffit, B, C, bw, pb[0], pb[1], True)
    zl = lambda z: fy + z  # noqa: E731
    _lvl_tags(sheet, r.x0 - wt["W"] - 4 * s, [(zl(0.0), "FFL +/-0.00"), (zl(B), f"BAND FC +{B / 1000:.2f} (-{soffit - B:.0f})"),
                                                (zl(C), f"COFFER FC +{C / 1000:.2f} (-{soffit - C:.0f})"), (zl(soffit), f"SLAB SOFFIT +{soffit / 1000:.2f}")])
    for ox_, L_, pk in ((r.x0, W, pa), (ox_b, H, pb)):  # a label over each curtain pocket
        for side, has in ((0, pk[0]), (1, pk[1])):
            if has:
                xp = ox_ + 100 if side == 0 else ox_ + L_ - 100
                sheet.line(xp, zl(B + 150), xp, y_top + 5 * s, "A-ANNO")
                sheet.text(xp + (1.5 * s if side == 0 else -1.5 * s), y_top + 5.5 * s, "CURTAIN POCKET 200", 1.8, "A-ANNO", "left" if side == 0 else "right")
    # Detail A's bubble on the left cove of A-A, tagged below it
    cvx, cvz = anc_a["cove"]
    sheet.circle(cvx, cvz, 230, "A-ANNO")
    sheet.line(cvx, cvz - 230, cvx + 60, zl(B - 330) + 2.2 * s, "A-ANNO")
    sheet.circle(cvx + 60, zl(B - 330), 2.2 * s, "A-ANNO")
    sheet.text(cvx + 60, zl(B - 330) - 0.8 * s, "A", 2.2, "A-ANNO", "center")
    # width chains, titles
    for ox_, L_, ti in ((r.x0, W, "A-A"), (ox_b, H, "B-B")):
        D._dim_chain(sheet, "x", [ox_, ox_ + bw, ox_ + L_ - bw, ox_ + L_], fy - 150 - 8 * s, fy - 150)
        D._dim_chain(sheet, "x", [ox_, ox_ + L_], fy - 150 - 15 * s, fy - 150)
        _title(sheet, ox_ + L_ / 2, fy - 150 - 25 * s, f"SECTION {ti} - {room.name.upper()}", f"SCALE 1:{s}")
    D._dim_chain(sheet, "y", [zl(0.0), zl(soffit)], r.x1 + wt["E"] + 6 * s, r.x1 + wt["E"])
    # the callout stack, right of B-B, in the order of the owner's reference sheets
    items = [(*anc_b["hanger"], ["8 DIA GI ROD @1200 C/C,", "FIRST 450 FROM WALL"]), (*anc_b["main"], ["V-TYPE MAIN CHANNEL @1200"]),
             (*anc_b["channel"], ["C50x20 CHANNEL @400"]), (*anc_b["board"], ["12 MM MgO / 12.5 GYPSUM BOARD"]),
             (*anc_b["led"], ["LED STRIP IN ALUMINIUM PROFILE", "(COVE: STEP 100, LIP 60, RECESS 150)"]), (*anc_b["paint"], ["PUTTY + EMULSION PAINT"])]
    _callouts(sheet, ox_b + H + wt["N"] + 22 * s, items)
    # legend, Detail A and notes: the right of the plan, above the sections
    top = y_top + 100 * s
    sheet.text(x0R, top, "CEILING LEGEND:", 2.5, "A-LEGEND")
    sheet.line(x0R, top - 0.8 * s, x0R + 50 * s, top - 0.8 * s, "A-LEGEND")
    rows = [("light", "LED DOWNLIGHT 7 W, 3000 K"), ("fan", "CEILING FAN (COFFER CENTRE)"), ("pendant", "PENDANT / CHANDELIER"),
            ("cove", "COVE LED STRIP 3000 K"), ("diffuser", "AC LINEAR SLOT DIFFUSER"), ("access", "ACCESS PANEL 450 x 450"), ("pocket", "CURTAIN POCKET 200 (CP)")]
    for k, (kind, text) in enumerate(rows):
        yy = top - (7 + 6 * k) * s
        _ceil_symbols(sheet, x0R + 5 * s, yy, kind)
        sheet.text(x0R + 11.5 * s, yy - 0.7 * s, text, 1.8, "A-LEGEND")
    _cove_detail(sheet, x0R + 66 * s, y_top + 8 * s)
    D._notes(sheet, x0R, top - 50 * s, ["NOTES:", "1. DIMENSIONS IN MM.", "2. LEVELS FROM FINISH FLOOR.", "3. 12.5 MM GYPSUM BOARD ON",
                                         "    GI GRID, PUTTY + PAINT.", "4. HANGERS 8 DIA GI @1200,", "    FIRST 450 FROM WALLS.",
                                         "5. KEEP 300 VOID FOR DUCTS.", "6. NOT FOR CONSTRUCTION."])
    sheet.key = (b, room)
    return sheet
