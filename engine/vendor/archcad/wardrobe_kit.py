"""The wardrobe drawing kit: one parametric wardrobe, drawn the way an Indian joinery shop drawing set shows it
(docs/knowledge/WARDROBE_REFERENCES.md section 2 to 4, WALL_PANELLING.md section 10).

`wardrobe_sheets(width_mm, ...)` returns four sheets, each followed by its superhatch twin (laminate, veneer, glass,
mirror, metal fills):

1. elevations: the shutter (closed) elevation and the internal (open) elevation, 1:25;
2. plan: the plan strip with chained bay widths, shutter swings, wall and skirting, plus the specification table and
   notes, 1:25;
3. sections: one section per bay type (a hanging bay, a drawer or shelf bay), plus the materials and hardware table and
   the finish legend, 1:25;
4. details: shutter edge, handle and gola profiles, drawer, hinge, glass drawer front, LED profile, 1:5.

The layout (bays, compartments, shutters, hinges) is computed once by `wardrobe_plan`, so the drawings and the tables
cannot disagree. The six bay-mix presets are the ones in section 4 of the reference note; no bay is wider than 1000.
Only archcad drawing helpers are used (Sheet, dimension chains, leaders, tables, notes, the A3 frame)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from archcad import drawing as D
from archcad.building import Rect

BOARD, BACK_T, PLINTH, LEAF_T, GAP = 18, 6, 100, 18, 3  # carcass board, back panel, plinth, shutter, gap (mm)
SKIRT_H, SKIRT_T, ROD_D, ROD_BELOW = 50, 12, 25, 50
HANDLE_LEN, HANDLE_CL = 450, 1000  # bar handle length, centre height above the floor
MAX_BAY, MAX_LEAF = 1000, 600  # no bay wider than this without a partition (shelf sag); widest shutter
WALL_T, SLAB_T = 230, 150
PLINTH_SETBACK = 60
PROJECT = "WARDROBE JOINERY KIT"

# clear height of each compartment kind (mm), from the sizes table in WARDROBE_REFERENCES.md section 3
RANGES: dict[str, tuple[int, int]] = {
    "long_hang": (1500, 1700), "tall_hang": (1700, 2000),  # tall hang: extra-tall garments, an extension of the table
    "short_hang": (900, 1050), "shelf": (250, 450), "shoe": (200, 300),
    "drawer": (150, 200), "deep_drawer": (250, 300), "locker": (150, 200),
}
HANG_KINDS = {"long_hang", "tall_hang", "short_hang"}
DRAWER_KINDS = {"drawer", "deep_drawer", "locker"}
HANG_TYPES = {"long_hang", "dual_short", "tall_hang", "hang_drawers"}
LOFT_RANGE = (400, 600)
HEIGHT_RANGE = (2100, 2400)
CHANNELS = (250, 300, 350, 400, 450, 500, 550)  # soft-close channel lengths

# bay mixes (section 4): (bay type, relative width); a bay that would pass 1000 is split into two of the same type
PRESETS: dict[str, list[tuple[str, float]]] = {
    "symmetrical": [("long_hang", 1), ("drawer_shelves", 1), ("long_hang", 1)],
    "shoe_bag": [("dual_short", 1), ("dual_short", 1), ("shoe_tower", 0.7), ("shoe_tower", 0.7)],
    "dresser": [("hang_drawers", 1), ("hang_drawers", 1), ("hang_drawers", 1)],
    "dual_hang": [("dual_short", 1), ("dual_short", 1), ("shelf_tower", 0.6)],
    "long_mix": [("shelf_tower", 0.8), ("long_hang", 1), ("drawers", 0.9), ("tall_hang", 1)],
    "balanced": [("long_hang", 1), ("jewel_stack", 1), ("shoe_tower", 0.8)],
}
TYPE_TITLE = {"long_hang": "HANGING BAY - LONG HANG", "dual_short": "HANGING BAY - DOUBLE SHORT HANG",
              "tall_hang": "HANGING BAY - EXTRA-TALL HANG", "hang_drawers": "HANGING BAY OVER DRAWERS",
              "drawer_shelves": "DRAWER AND SHELF BAY", "jewel_stack": "DRAWER AND JEWELLERY STACK",
              "drawers": "DRAWER BAY", "shelf_tower": "SHELF BAY", "shoe_tower": "SHOE AND BAG BAY"}


def hinge_count(height_mm: float) -> int:
    """Hinges per shutter: 2 up to 900 high, 3 up to 1500, 4 up to 2100, 5 above."""
    return 2 if height_mm <= 900 else 3 if height_mm <= 1500 else 4 if height_mm <= 2100 else 5


@dataclass
class Comp:
    name: str
    kind: str
    y0: float  # floor level of the compartment's clear space
    clear: float  # clear height
    glass: bool = False


@dataclass
class Bay:
    type: str
    x0: float
    w: float
    comps: list[Comp] = field(default_factory=list)


@dataclass
class Leaf:
    x0: float
    x1: float  # module (pitch) edges; the face is 1.5 mm inside each
    hinge: str  # "L" or "R"


@dataclass
class WardrobePlan:
    width: float
    height: float  # floor to the loft line (top of the shutter zone)
    depth: float  # wall to shutter face
    loft: float
    ceiling: float
    preset: str
    bays: list[Bay]
    leaves: list[Leaf]
    mirror_leaf: int | None

    @property
    def carcass_front(self) -> float:
        return self.depth - LEAF_T - GAP

    @property
    def leaf_face(self) -> float:
        return self.leaves[0].x1 - self.leaves[0].x0 - GAP

    @property
    def leaf_h(self) -> float:
        return self.height - PLINTH - GAP

    @property
    def loft_leaf_h(self) -> float:
        return self.loft - GAP

    @property
    def hinges_main(self) -> int:
        return hinge_count(self.leaf_h)

    @property
    def hinges_loft(self) -> int:
        return hinge_count(self.loft_leaf_h)

    @property
    def hinges_total(self) -> int:
        return len(self.leaves) * (self.hinges_main + self.hinges_loft)

    @property
    def loft_clear(self) -> float:
        return self.loft - BOARD

    @property
    def channel(self) -> int:
        room = self.carcass_front - BACK_T - LEAF_T - 30
        return max(c for c in CHANNELS if c <= room)

    def comps(self, *kinds: str) -> list[Comp]:
        return [c for b in self.bays for c in b.comps if not kinds or c.kind in kinds]


# -- layout -----------------------------------------------------------------------------------------------------------

def _specs(kind: str, inner: float) -> list[tuple]:
    """Compartments of a bay type, bottom to top: (name, kind, preferred clear, drop order or 0, glass, flex rank).
    A compartment with a drop order is left out when the height is too short; a low flex rank absorbs spare height first."""
    if kind == "long_hang":
        return [("SHELF", "shelf", 300, 0, False, 2), ("LONG HANG", "long_hang", 1600, 0, False, 1), ("TOP SHELF", "shelf", 350, 1, False, 0)]
    if kind == "dual_short":
        return [("SHORT HANG", "short_hang", 950, 0, False, 1), ("SHORT HANG", "short_hang", 950, 0, False, 2), ("TOP SHELF", "shelf", 300, 1, False, 0)]
    if kind == "tall_hang":
        return [("SHELF", "shelf", 250, 1, False, 1), ("TALL HANG", "tall_hang", 1900, 0, False, 0)]
    if kind == "hang_drawers":
        return [("ACC. DRAWER", "drawer", 170, 0, True, 3), ("ACC. DRAWER", "drawer", 170, 0, True, 4),
                ("LONG HANG", "long_hang", 1600, 0, False, 1), ("TOP SHELF", "shelf", 350, 1, False, 0)]
    if kind in ("drawer_shelves", "jewel_stack"):
        low = ([("DEEP DRAWER", "deep_drawer", 280, 0, False, 9), ("DRAWER", "drawer", 180, 0, False, 9), ("DRAWER", "drawer", 180, 0, False, 9),
                ("ACC. DRAWER", "drawer", 180, 0, True, 9), ("LOCKER", "locker", 150, 0, False, 9)] if kind == "drawer_shelves" else
               [("DEEP DRAWER", "deep_drawer", 280, 0, False, 9), ("DRAWER", "drawer", 180, 0, False, 9), ("DRAWER", "drawer", 180, 0, False, 9),
                ("JEWEL TRAY", "drawer", 150, 0, True, 9), ("LOCKER", "locker", 150, 0, False, 9)])
        used = sum(s[2] for s in low) + BOARD * len(low)
        k = max(1, round((inner + BOARD - used) / (350 + BOARD)))
        return low + [("SHELF", "shelf", 350, 0, False, i) for i in range(k)]
    if kind == "drawers":
        k = max(3, round((inner + BOARD - 2 * (280 + BOARD)) / (180 + BOARD)))
        return ([("DEEP DRAWER", "deep_drawer", 280, 0, False, 9)] * 2 + [("DRAWER", "drawer", 180, 0, False, i) for i in range(k - 1)]
                + [("ACC. DRAWER", "drawer", 180, 0, True, k)])
    if kind == "shoe_tower":
        k = max(1, round((inner + BOARD - 4 * (250 + BOARD)) / (350 + BOARD)))
        return [("SHOES", "shoe", 250, 0, False, 9)] * 4 + [("BAGS", "shelf", 350, 0, False, i) for i in range(k)]
    if kind == "shelf_tower":
        k = max(2, round((inner + BOARD) / (350 + BOARD)))
        return [("SHELF", "shelf", 350, 0, False, i) for i in range(k)]
    raise ValueError(f"unknown bay type {kind}")


def _stack(kind: str, height: float) -> list[Comp]:
    """The compartments of one bay type at a carcass height, each clear height inside its range, boards between them."""
    inner = height - PLINTH - 2 * BOARD  # between the bottom board and the top board
    specs = _specs(kind, inner)
    drops = sorted((s for s in specs if s[3]), key=lambda s: s[3])
    for cut in range(len(drops) + 1):
        use = [s for s in specs if s not in drops[:cut]]
        avail = inner - BOARD * (len(use) - 1)
        if sum(RANGES[s[1]][0] for s in use) <= avail <= sum(RANGES[s[1]][1] for s in use):
            sizes = [float(s[2]) for s in use]
            spare = avail - sum(sizes)
            for i in sorted(range(len(use)), key=lambda i: use[i][5]):
                lo, hi = RANGES[use[i][1]]
                step = max(lo - sizes[i], min(hi - sizes[i], spare))
                sizes[i] += step
                spare -= step
            y, out = PLINTH + BOARD, []
            for s, size in zip(use, sizes):
                out.append(Comp(s[0], s[1], y, size, s[4]))
                y += size + BOARD
            return out
    raise ValueError(f"{kind} does not fit a carcass {height:g} high")


def _bays(width: float, preset: str, height: float) -> list[Bay]:
    seq = list(PRESETS[preset])
    need = lambda t: 600 if t in HANG_TYPES else 450  # noqa: E731 - narrowest sensible bay of this type
    while len(seq) > 1 and any(width * w / sum(x for _, x in seq) < need(t) for t, w in seq):
        seq.pop()  # a narrow wardrobe keeps the first bays of the mix
    while max(width * w / sum(x for _, x in seq) for _, w in seq) > MAX_BAY:
        i = max(range(len(seq)), key=lambda i: seq[i][1])
        t, w = seq[i]
        seq[i:i + 1] = [(t, w / 2), (t, w / 2)]
    tot = sum(w for _, w in seq)
    widths = [round(width * w / tot / 10) * 10 for _, w in seq]
    widths[-1] = width - sum(widths[:-1])
    x, out = 0.0, []
    for (t, _), w in zip(seq, widths):
        out.append(Bay(t, x, w, _stack(t, height)))
        x += w
    return out


def wardrobe_plan(width_mm: float, height_mm: float = 2400, depth_mm: float = 600, preset: str = "symmetrical",
                  loft_mm: float | None = None, ceiling_mm: float = 3000, mirror_leaf: int | None = -1) -> WardrobePlan:
    """The layout of one wardrobe: bays and their compartments, shutters (450 to 600 wide, hinge sides) and the loft.
    height_mm runs to the loft line; the loft stands on it up to the ceiling (or loft_mm, 400 to 600)."""
    if preset not in PRESETS:
        raise ValueError(f"preset must be one of {sorted(PRESETS)}")
    if not 600 <= width_mm <= 6000 or not HEIGHT_RANGE[0] <= height_mm <= HEIGHT_RANGE[1] or not 500 <= depth_mm <= 700:
        raise ValueError("width 600-6000, height 2100-2400, depth 500-700 mm")
    loft = ceiling_mm - height_mm if loft_mm is None else loft_mm
    if not LOFT_RANGE[0] <= loft <= LOFT_RANGE[1] or height_mm + loft > ceiling_mm:
        raise ValueError(f"loft {loft:g} must be 400-600 and the loft top must not pass the ceiling {ceiling_mm:g}")
    n = max(1, math.ceil(width_mm / MAX_LEAF))
    pitch = width_mm / n
    leaves = [Leaf(k * pitch, (k + 1) * pitch, "R" if k == n - 1 or k % 2 else "L") for k in range(n)]
    mirror = None if mirror_leaf is None else mirror_leaf % n
    return WardrobePlan(width_mm, height_mm, depth_mm, loft, ceiling_mm, preset, _bays(width_mm, preset, height_mm), leaves, mirror)


def section_bays(p: WardrobePlan) -> list[Bay]:
    """The bays that get a section: the first hanging bay and the first drawer or shelf bay (one of each type)."""
    hang = next((b for b in p.bays if b.type in HANG_TYPES), None)
    other = next((b for b in p.bays if b.type not in HANG_TYPES and any(c.kind in DRAWER_KINDS for c in b.comps)), None) \
        or next((b for b in p.bays if b.type not in HANG_TYPES), None)
    return [b for b in (hang, other) if b]


# -- small drawing helpers (same styles as the other sheet modules) -----------------------------------------------------

def _title(sh: D.Sheet, cx: float, y: float, text: str, scale_txt: str) -> None:
    s = sh.scale
    sh.text(cx, y, text, 3.2, "A-ANNO", "center")
    w = len(text) * 0.95 * 3.2 * s
    sh.line(cx - w / 2, y - 1.2 * s, cx + w / 2, y - 1.2 * s, "A-ANNO")
    sh.text(cx, y - 5 * s, scale_txt, 2.2, "A-ANNO", "center")


def _callouts(sh: D.Sheet, x_text: float, items: list[tuple[float, float, str]], side: int) -> None:
    """Callouts on one side of a view (side -1 left, +1 right): labels in a column at x_text, leaders to their elements,
    spread so no two labels touch."""
    s = sh.scale
    items = sorted(items, key=lambda t: -t[1])
    prev = None
    for x, y, text in items:
        ty = y if prev is None else min(y, prev - 3.4 * s)
        prev = ty
        sh.circle(x, y, 0.4 * s, "A-ANNO")
        sh.line(x, y, x_text - side * 1 * s, ty, "A-ANNO")
        sh.line(x_text - side * 1 * s, ty, x_text, ty, "A-ANNO")
        sh.text(x_text + side * 1 * s, ty - 0.8 * s, text, 1.8, "A-ANNO", "left" if side > 0 else "right")


def _niche(sh: D.Sheet, ox: float, W: float, ceiling: float) -> None:
    """The wall niche round a wardrobe: cut side walls, the slab over, floor and ceiling lines."""
    s = sh.scale
    for x0 in (ox - WALL_T, ox + W):
        r = Rect(x0, 0, x0 + WALL_T, ceiling)
        sh.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
        D._hatch_region(sh, r, [], 1.2 * s, "A-WALL-PATT")
        sh.fill_rect(r.x0, r.y0, r.w, r.h, "brick")
    sl = Rect(ox - WALL_T, ceiling, ox + W + WALL_T, ceiling + SLAB_T)
    sh.rect(sl.x0, sl.y0, sl.w, sl.h, "A-WALL")
    D._rcc_hatch(sh, sl)
    sh.fill_rect(sl.x0, sl.y0, sl.w, sl.h, "rcc")
    sh.line(ox - WALL_T - 4 * s, 0, ox + W + WALL_T + 4 * s, 0, "A-FLOR")
    sh.line(ox, ceiling, ox + W, ceiling, "A-CEIL")


def _board(sh: D.Sheet, x: float, y: float, w: float, h: float, mat: str = "laminate", layer: str = "A-FURN") -> None:
    sh.rect(x, y, w, h, layer)
    sh.fill_rect(x, y, w, h, mat)


def _clear_chain(sh: D.Sheet, x: float, ref: float, comps: list[Comp], side: int = -1) -> None:
    """Clear heights of one bay's compartments chained on one side (side -1: text left of the line)."""
    s = sh.scale
    tick = 1.2 * s
    sh.line(x, comps[0].y0 - 2 * s, x, comps[-1].y0 + comps[-1].clear + 2 * s, "A-DIMS")
    for c in comps:
        for y in (c.y0, c.y0 + c.clear):
            sh.line(ref + side * 1.5 * s, y, x - side * 2 * s, y, "A-DIMS")
            sh.line(x - tick, y - tick, x + tick, y + tick, "A-DIMS")
        label = D.length(c.clear)
        if len(label) * 0.95 * 1.8 * s <= c.clear:
            sh.text(x + side * 0.8 * s, c.y0 + c.clear / 2, label, 1.8, "A-DIMS", "center", 90)


def _comp_label(sh: D.Sheet, cx: float, c: Comp, width: float, dy: float = 0.0) -> None:
    """A compartment's name and clear height: one line when it fits the bay width, else two."""
    s = sh.scale
    one = f"{c.name} {c.clear:.0f}"
    cy = c.y0 + c.clear / 2 + dy
    if len(one) * 0.95 * 1.8 * s <= width - 2 * s:
        sh.text(cx, cy - 0.7 * s, one, 1.8, "A-ANNO", "center")
    elif c.clear >= 6 * s:
        sh.text(cx, cy + 0.4 * s, c.name, 1.8, "A-ANNO", "center")
        sh.text(cx, cy - 2.4 * s, f"{c.clear:.0f}", 1.8, "A-ANNO", "center")
    else:
        sh.text(cx, cy - 0.7 * s, c.name, 1.8, "A-ANNO", "center")


# -- sheet 1: shutter and internal elevations ----------------------------------------------------------------------------

def _shutter_view(sh: D.Sheet, p: WardrobePlan, ox: float) -> None:
    s, W, Hh, top = sh.scale, p.width, p.height, p.height + p.loft
    _niche(sh, ox, W, p.ceiling)
    _board(sh, ox, 0, W, PLINTH, "wood")
    for k, lf in enumerate(p.leaves):
        a, b = ox + lf.x0 + GAP / 2, ox + lf.x1 - GAP / 2
        mirror = k == p.mirror_leaf
        _board(sh, a, PLINTH + GAP / 2, b - a, Hh - PLINTH - GAP, "mirror" if mirror else "veneer")
        _board(sh, a, Hh + GAP / 2, b - a, p.loft - GAP, "laminate")
        if mirror:  # glint
            sh.line(a + (b - a) * 0.2, 500, a + (b - a) * 0.5, 1300, "A-FURN")
            sh.line(a + (b - a) * 0.35, 500, a + (b - a) * 0.65, 1300, "A-FURN")
        else:
            for z in (600, 1400):  # 6 mm V-grooves across the shutter
                sh.line(a, z, b, z, "A-FURN")
        hx = b - 50 if lf.hinge == "L" else a + 50  # the handle stands on the free edge
        _board(sh, hx - 6, HANDLE_CL - HANDLE_LEN / 2, 12, HANDLE_LEN, "metal")
        # opening swing (dashed V to the hinge side) and the hinge positions on the hinged edge
        hinge_x, free_x = (a, b) if lf.hinge == "L" else (b, a)
        z0, z1 = PLINTH + GAP / 2, Hh - GAP / 2
        sh.dashed(free_x, z0, hinge_x, (z0 + z1) / 2, "A-DOOR", 2, 1.2); sh.dashed(hinge_x, (z0 + z1) / 2, free_x, z1, "A-DOOR", 2, 1.2)
        n = p.hinges_main
        for k in range(n):
            hz = z0 + 100 + (z1 - z0 - 200) * k / max(1, n - 1)
            sh.rect(hinge_x - (0 if lf.hinge == "L" else 35), hz - 25, 35, 50, "A-DETL")
    sh.dashed(ox - WALL_T - 2 * s, Hh, ox + W + WALL_T + 2 * s, Hh, "A-SECT", 3, 1)
    sh.text(ox - WALL_T - 4 * s, Hh + 0.8 * s, "LOFT LINE", 1.8, "A-ANNO", "right")
    D._dim_chain(sh, "x", [ox + lf.x0 for lf in p.leaves] + [ox + W], -6 * s, 0)
    D._dim_chain(sh, "x", [ox, ox + W], -12 * s, 0)
    D._dim_chain(sh, "y", [0, PLINTH, Hh, Hh + p.loft] + ([p.ceiling] if p.ceiling > top else []), ox + W + WALL_T + 8 * s, ox + W + WALL_T)
    D._dim_chain(sh, "y", [0, HANDLE_CL - HANDLE_LEN / 2, HANDLE_CL + HANDLE_LEN / 2], ox + W + WALL_T + 17 * s, ox + W + WALL_T)
    first = p.leaves[0]
    items = [(ox + 100, p.ceiling - 20, "CEILING"), (ox + (first.x0 + first.x1) / 2, Hh + p.loft / 2, "LOFT SHUTTER, 18 MM LAMINATE"),
             (ox + first.x1 - 50, HANDLE_CL + 120, f"HANDLE {HANDLE_LEN} LONG, CL {HANDLE_CL} AFF"),
             (ox + (first.x0 + first.x1) / 2, 1400, "6 MM V-GROOVE"), (ox + 100, 1900, "SHUTTER 18 MM VENEER"),
             (ox + 100, 50, f"PLINTH {PLINTH}")]
    if p.mirror_leaf is not None:
        lf = p.leaves[p.mirror_leaf]
        _callouts(sh, ox + W + WALL_T + 24 * s, [(ox + lf.x1 - 120, 1800, "MIRROR")], 1)
    _callouts(sh, ox - WALL_T - 8 * s, items, -1)
    _title(sh, ox + W / 2, -22 * s, "SHUTTER ELEVATION", "SCALE 1:" + str(s))


def _internal_view(sh: D.Sheet, p: WardrobePlan, ox: float) -> None:
    s, W, Hh, top = sh.scale, p.width, p.height, p.height + p.loft
    _niche(sh, ox, W, p.ceiling)
    _board(sh, ox, 0, W, PLINTH, "wood")
    sh.fill_rect(ox, PLINTH, W, top - PLINTH, "linen")  # the back panel, lighter than the boards
    sh.rect(ox, PLINTH, W, top - PLINTH, "A-FURN")
    _board(sh, ox, PLINTH, W, BOARD)  # bottom board
    _board(sh, ox, Hh - BOARD, W, BOARD)  # top board / loft floor
    _board(sh, ox, top - BOARD, W, BOARD)  # loft top
    _board(sh, ox, PLINTH, BOARD, top - PLINTH)  # sides
    _board(sh, ox + W - BOARD, PLINTH, BOARD, top - PLINTH)
    for i, bay in enumerate(p.bays):
        xl = ox + bay.x0 + (BOARD if i == 0 else BOARD / 2)
        xr = ox + bay.x0 + bay.w - (BOARD if i == len(p.bays) - 1 else BOARD / 2)
        if i:
            _board(sh, ox + bay.x0 - BOARD / 2, PLINTH, BOARD, top - PLINTH)
        cx, cw = (xl + xr) / 2, xr - xl
        for j, c in enumerate(bay.comps):
            if j < len(bay.comps) - 1:
                _board(sh, xl, c.y0 + c.clear, cw, BOARD)  # the shelf over this compartment
            if c.kind in HANG_KINDS:
                yr = c.y0 + c.clear - ROD_BELOW - ROD_D / 2
                _board(sh, xl + 15, yr - ROD_D / 2, cw - 30, ROD_D, "metal")
                for hk in range(1, int((cw - 60) // 120) + 1):                  # coat hangers on the rod
                    hx_ = xl + 30 + hk * 120
                    sh.line(hx_, yr, hx_, yr - 40, "A-FURN")
                    sh.polyline([(hx_ - 50, yr - 110), (hx_, yr - 40), (hx_ + 50, yr - 110)], "A-FURN", closed=False)
                _comp_label(sh, cx, c, cw, dy=-250)
            elif c.kind in DRAWER_KINDS:
                _board(sh, xl + 3, c.y0 + 3, cw - 6, c.clear - 6, "glass" if c.glass else "veneer")
                sh.line(cx - 60, c.y0 + c.clear - 25, cx + 60, c.y0 + c.clear - 25, "A-FURN")  # the pull
                _comp_label(sh, cx, c, cw, dy=-10)
            else:
                _comp_label(sh, cx, c, cw)
        sh.text(cx, (Hh + top) / 2 - 0.7 * s, f"LOFT {p.loft_clear:.0f}", 1.8, "A-ANNO", "center")
    for k, b in enumerate(section_bays(p), 1):  # section marks over the cut bays
        cx = ox + b.x0 + b.w / 2
        sh.circle(cx, p.ceiling + SLAB_T + 5 * s, 2.6 * s, "A-SECT")
        sh.text(cx, p.ceiling + SLAB_T + 5 * s - 0.8 * s, str(k), 2.0, "A-SECT", "center")
        sh.line(cx, p.ceiling + SLAB_T, cx, p.ceiling + SLAB_T + 2.4 * s, "A-SECT")
    sh.dashed(ox - WALL_T - 2 * s, p.ceiling, ox + W + WALL_T + 2 * s, p.ceiling, "A-CEIL", 3, 1)
    sh.text(ox + W + WALL_T + 12 * s, p.ceiling + 1 * s, f"CEILING {p.ceiling:.0f}", 1.8, "A-ANNO")
    D._dim_chain(sh, "x", [ox + b.x0 for b in p.bays] + [ox + W], -6 * s, 0)
    D._dim_chain(sh, "x", [ox, ox + W], -12 * s, 0)
    D._dim_chain(sh, "y", [0, PLINTH, Hh, Hh + p.loft], ox + W + WALL_T + 8 * s, ox + W + WALL_T)
    _clear_chain(sh, ox - WALL_T - 6 * s, ox - WALL_T, p.bays[0].comps)
    sh.text(ox - WALL_T - 6 * s, -4 * s, "CLEAR", 1.8, "A-DIMS", "center")
    _title(sh, ox + W / 2, -22 * s, "INTERNAL ELEVATION (SHUTTERS REMOVED)", "SCALE 1:" + str(s))


def _elevations(p: WardrobePlan, sc: int, number: str, total: int) -> D.Sheet:
    sh = D.Sheet("wardrobe-elevations", "WARDROBE - SHUTTER AND INTERNAL ELEVATIONS", sc)
    s = sh.scale
    _shutter_view(sh, p, 0)
    _internal_view(sh, p, p.width + 2 * WALL_T + 36 * s)
    D._notes(sh, p.width + 2 * WALL_T + 36 * s, -35 * s, [
        "HARDWARE SCHEDULE",
        f"HINGES: {p.hinges_total} x 110 DEG SOFT-CLOSE CONCEALED, 35 CUP, FULL OVERLAY",
        f"HANDLES: {len(p.leaves) * 2} x {HANDLE_LEN} SS BAR, CL {HANDLE_CL} AFF (LOFT: PUSH LATCH)",
        f"DRAWER RUNNERS: {len(p.comps(*DRAWER_KINDS))} PAIRS FULL-EXTENSION SOFT-CLOSE, {p.channel}",
        f"HANGING RODS: {len(p.comps(*HANG_KINDS))} x 25 SS OVAL + END SOCKETS",
        "SHELF SUPPORTS: 5 MM PINS @ 32 SYSTEM; LED: 12 V PROFILE + PIR SWITCH"])
    sh.number = number
    D._frame(sh, PROJECT, number, total, f"{p.width:.0f} W X {p.height:.0f} H X {p.depth:.0f} D - {p.preset.upper().replace('_', ' ')} MIX")
    return sh


# -- sheet 2: plan, specification and notes -------------------------------------------------------------------------------

def spec_rows(p: WardrobePlan) -> list[list[str]]:
    drawers, shelves, rods = p.comps(*DRAWER_KINDS), p.comps("shelf", "shoe"), p.comps(*HANG_KINDS)
    n = len(p.leaves)
    return [
        ["OVERALL W x D x H", f"{p.width:.0f} x {p.depth:.0f} x {p.height:.0f}", "TO LOFT LINE"],
        ["LOFT / CEILING", f"{p.loft:.0f} / {p.ceiling:.0f}", f"CLEAR {p.loft_clear:.0f}"],
        ["BAYS", f"{len(p.bays)}: " + "+".join(f"{b.w:.0f}" for b in p.bays), f"MAX {MAX_BAY}"],
        ["CARCASS", "18 BWP PLY / HDHMR", "BACK 6 MM"],
        ["PLINTH / SKIRTING", f"{PLINTH} / {SKIRT_H}", f"SET BACK {PLINTH_SETBACK}"],
        ["SHUTTERS", f"{n} x {p.leaf_face:.0f} W x {p.leaf_h:.0f} H", "18 THK, 3 GAP"],
        ["LOFT SHUTTERS", f"{n} x {p.leaf_face:.0f} W x {p.loft_leaf_h:.0f} H", "18 THK"],
        ["HINGES / SHUTTER", f"{p.hinges_main} (H {p.leaf_h:.0f})", "2<=900 3<=1500"],
        ["HINGES / LOFT LEAF", f"{p.hinges_loft} (H {p.loft_leaf_h:.0f})", "4<=2100 5 ABOVE"],
        ["HINGES TOTAL", f"{p.hinges_total}", "SOFT-CLOSE"],
        ["HANDLE", f"{HANDLE_LEN} BAR, CL {HANDLE_CL}", "FREE EDGE"],
        ["RODS", f"{len(rods)} x 25 SS", f"{ROD_BELOW} BELOW SHELF"],
        ["SHELVES", f"{len(shelves)}", "18 THK"],
        ["DRAWERS", f"{len(drawers)}", f"BOX {p.channel} DEEP"],
        ["FRONT CLEARANCE", "900-1000", "HINGED SHUTTERS"],
    ]


NOTES = ["1. ALL DIMENSIONS IN MM. VERIFY AT SITE BEFORE CUTTING.",
         "2. NO BAY OVER 1000 WIDE WITHOUT A PARTITION (SHELF SAG).",
         "3. HINGES: 2 UP TO 900 HIGH, 3 TO 1500, 4 TO 2100, 5 ABOVE.",
         "4. ROD 25 MM SS, 50 BELOW THE SHELF ABOVE.",
         "5. SHUTTERS 18 MM, 450-600 WIDE, 3 MM GAPS, HANDLE CL 1000 AFF.",
         "6. KEEP 900-1000 CLEAR IN FRONT OF HINGED SHUTTERS.",
         "7. DRAWERS ON SOFT-CLOSE CHANNELS, BOX 16 MM, BASE 6 MM.",
         "8. SKIRTING 50 CUT AROUND THE CARCASS, PLINTH SET BACK 60.",
         "9. LED 3000 K PROFILE UNDER SHELF FRONTS WHERE DETAILED."]


def _plan_view(sh: D.Sheet, p: WardrobePlan) -> None:
    s, W, dp, cf = sh.scale, p.width, p.depth, p.carcass_front
    back = Rect(-WALL_T, -WALL_T, W + WALL_T, 0)
    for r in (back, Rect(-WALL_T, 0, 0, dp + 200), Rect(W, 0, W + WALL_T, dp + 200)):
        sh.rect(r.x0, r.y0, r.w, r.h, "A-WALL")
        D._hatch_region(sh, r, [], 1.2 * s, "A-WALL-PATT")
        sh.fill_rect(r.x0, r.y0, r.w, r.h, "brick")
    sh.dashed(0, SKIRT_T, W, SKIRT_T, "A-FURN", 2, 1)  # skirting behind the carcass
    sh.dashed(SKIRT_T, 0, SKIRT_T, dp, "A-FURN", 2, 1)
    sh.dashed(W - SKIRT_T, 0, W - SKIRT_T, dp, "A-FURN", 2, 1)
    _board(sh, 0, 0, W, BACK_T, "linen")
    _board(sh, 0, BACK_T, BOARD, cf - BACK_T, "wood")
    _board(sh, W - BOARD, BACK_T, BOARD, cf - BACK_T, "wood")
    for b in p.bays[1:]:
        _board(sh, b.x0 - BOARD / 2, BACK_T, BOARD, cf - BACK_T, "wood")
    swing = 0.0
    for k, lf in enumerate(p.leaves):
        a, b = lf.x0 + GAP / 2, lf.x1 - GAP / 2
        _board(sh, a, dp - LEAF_T, b - a, LEAF_T, "mirror" if k == p.mirror_leaf else "veneer")
        r = b - a
        swing = max(swing, r)
        hx = a if lf.hinge == "L" else b
        sh.arc(hx, dp, r, 0 if lf.hinge == "L" else 90, 90 if lf.hinge == "L" else 180, "A-DOOR")
        sh.dashed(hx, dp, hx, dp + r, "A-DOOR", 2, 1)
    D._dim_chain(sh, "x", [b.x0 for b in p.bays] + [W], -WALL_T - 6 * s, -WALL_T)
    D._dim_chain(sh, "x", [lf.x0 for lf in p.leaves] + [W], -WALL_T - 12 * s, -WALL_T)
    D._dim_chain(sh, "x", [0, W], -WALL_T - 18 * s, -WALL_T)
    D._dim_chain(sh, "y", [0, dp], W + WALL_T + 8 * s, W + WALL_T)
    sh.text(W / 2, dp + swing + 4 * s, f"KEEP 900-1000 CLEAR IN FRONT OF THE SHUTTERS", 1.8, "A-ANNO", "center")
    _callouts(sh, -WALL_T - 8 * s,
              [(-WALL_T / 2, dp / 2, "230 WALL"), (SKIRT_T, dp * 0.4, f"{SKIRT_H} SKIRTING (HIDDEN)"), (BOARD / 2, dp * 0.7, "18 SIDE PANEL"),
               (150, dp - LEAF_T / 2, "18 SHUTTER"), (150, BACK_T / 2, "6 BACK PANEL")], -1)
    _title(sh, W / 2, dp + swing + 16 * s, "PLAN", "SCALE 1:" + str(s))


def _plan_sheet(p: WardrobePlan, sc: int, number: str, total: int) -> D.Sheet:
    sh = D.Sheet("wardrobe-plan", "WARDROBE - PLAN, SPECIFICATION AND NOTES", sc)
    s = sh.scale
    _plan_view(sh, p)
    x0 = p.width + WALL_T + 24 * s
    top = p.depth + p.width * 0 + 600 + 10 * s
    bottom = D._table(sh, x0, top, "SPECIFICATION", [("ITEM", 38), ("SIZE / QTY", 50), ("REMARK", 37)], spec_rows(p))
    D._notes(sh, 0, -WALL_T - 30 * s, ["GENERAL NOTES"] + NOTES)
    sh.number = number
    D._frame(sh, PROJECT, number, total, f"{p.width:.0f} W X {p.height:.0f} H X {p.depth:.0f} D - PLAN")
    return sh


# -- sheet 3: sections, materials and finishes ---------------------------------------------------------------------------

def _section(sh: D.Sheet, p: WardrobePlan, bay: Bay, ox: float, n: int) -> None:
    s, Hh, top, dp, cf = sh.scale, p.height, p.height + p.loft, p.depth, p.carcass_front
    wall = Rect(ox - WALL_T, 0, ox, p.ceiling)
    sh.rect(wall.x0, wall.y0, wall.w, wall.h, "A-WALL")
    D._hatch_region(sh, wall, [], 1.2 * s, "A-WALL-PATT")
    sh.fill_rect(wall.x0, wall.y0, wall.w, wall.h, "brick")
    slab = Rect(ox - WALL_T, p.ceiling, ox + dp + 150, p.ceiling + SLAB_T)
    sh.rect(slab.x0, slab.y0, slab.w, slab.h, "A-WALL")
    D._rcc_hatch(sh, slab)
    sh.fill_rect(slab.x0, slab.y0, slab.w, slab.h, "rcc")
    sh.line(ox - WALL_T - 4 * s, 0, ox + dp + 150, 0, "A-FLOR")
    sh.line(ox, p.ceiling, ox + dp + 150, p.ceiling, "A-CEIL")
    _board(sh, ox + BACK_T, 0, dp - PLINTH_SETBACK - BACK_T, PLINTH, "wood")  # plinth, set back at the front
    sh.dashed(ox, 0, ox, SKIRT_H, "A-FURN", 2, 1)
    sh.dashed(ox + SKIRT_T, 0, ox + SKIRT_T, SKIRT_H, "A-FURN", 2, 1)
    sh.dashed(ox, SKIRT_H, ox + SKIRT_T, SKIRT_H, "A-FURN", 2, 1)
    _board(sh, ox, PLINTH, BACK_T, top - PLINTH, "linen")  # back panel
    for y in (PLINTH, Hh - BOARD, top - BOARD):  # bottom, top and loft boards
        _board(sh, ox + BACK_T, y, cf - BACK_T, BOARD)
    _board(sh, ox + dp - LEAF_T, PLINTH + GAP / 2, LEAF_T, Hh - PLINTH - GAP, "veneer")  # shutters
    _board(sh, ox + dp - LEAF_T, Hh + GAP / 2, LEAF_T, p.loft - GAP, "laminate")
    for j, c in enumerate(bay.comps):
        if j < len(bay.comps) - 1:
            _board(sh, ox + BACK_T, c.y0 + c.clear, cf - BACK_T, BOARD)
        if c.kind in HANG_KINDS:
            rx, ry = ox + BACK_T + (cf - BACK_T) / 2, c.y0 + c.clear - ROD_BELOW - ROD_D / 2
            sh.circle(rx, ry, ROD_D / 2, "A-FURN")
            sh.fill([(rx - 12, ry - 12), (rx + 12, ry - 12), (rx + 12, ry + 12), (rx - 12, ry + 12)], "metal")
            sh.dashed(rx - 50, ry - 12, rx - 50, c.y0 + 260, "A-FURN", 2, 1)  # a garment on its hanger
            sh.dashed(rx + 50, ry - 12, rx + 50, c.y0 + 260, "A-FURN", 2, 1)
        elif c.kind in DRAWER_KINDS:
            fx = ox + cf - 2 - LEAF_T
            _board(sh, fx, c.y0 + 3, LEAF_T, c.clear - 6, "glass" if c.glass else "veneer")  # drawer front
            bx = fx - p.channel
            _board(sh, bx, c.y0 + 22, p.channel, 6, "wood")  # base
            _board(sh, bx, c.y0 + 28, 16, max(c.clear - 70, 20), "wood")  # back
        if c.kind in HANG_KINDS:
            _comp_label(sh, ox + BACK_T + (cf - BACK_T) / 2, c, 250, dy=75 - c.clear / 2)
        elif c.kind not in DRAWER_KINDS:
            _comp_label(sh, ox + BACK_T + (cf - BACK_T) / 2, c, cf - BACK_T)
    _clear_chain(sh, ox - WALL_T - 6 * s, ox - WALL_T, bay.comps)
    D._dim_chain(sh, "y", [0, PLINTH, Hh, top], ox - WALL_T - 16 * s, ox - WALL_T, text_side=-1)
    D._dim_chain(sh, "x", [ox, ox + dp], -8 * s, 0)
    sh.text(ox + dp / 2, -14 * s, f"CARCASS {cf:.0f} + {GAP} GAP + {LEAF_T} SHUTTER", 1.8, "A-ANNO", "center")
    first_hang = next((c for c in bay.comps if c.kind in HANG_KINDS), None)
    first_dr = next((c for c in bay.comps if c.kind in DRAWER_KINDS), None)
    mid = bay.comps[len(bay.comps) // 2]
    items = [(ox + 3, top - 250, "6 BACK PANEL"), (ox + 200, bay.comps[0].y0 + bay.comps[0].clear + BOARD / 2, "18 SHELF"),
             (ox + dp - 9, Hh / 2, "18 SHUTTER, HINGED"), (ox + dp - 9, Hh + p.loft / 2, "LOFT SHUTTER"),
             (ox + dp / 2, 50, f"PLINTH {PLINTH}, SET BACK {PLINTH_SETBACK}"), (ox + 6, 25, f"SKIRTING {SKIRT_H} X {SKIRT_T}"),
             (ox + 200, top - BOARD / 2, "18 LOFT TOP")]
    if first_hang:
        items.append((ox + BACK_T + (cf - BACK_T) / 2, first_hang.y0 + first_hang.clear - ROD_BELOW - ROD_D / 2, f"25 SS ROD, {ROD_BELOW} BELOW SHELF"))
    if first_dr:
        items.append((ox + cf - 2 - LEAF_T - p.channel / 2, first_dr.y0 + 25, f"DRAWER BOX {p.channel} DEEP"))
    _callouts(sh, ox + dp + 10 * s, items, 1)
    _title(sh, ox + dp / 2, -24 * s, f"SECTION {n}-{n}  {TYPE_TITLE[bay.type]}", "SCALE 1:" + str(s))


FINISHES = [("veneer", "VENEER - SHUTTER FACES, DRAWER FRONTS"), ("laminate", "LAMINATE - BOARDS, LOFT SHUTTERS"),
            ("linen", "LIGHT LAMINATE - BACK PANEL"), ("wood", "PLY - PLINTH"), ("mirror", "MIRROR SHUTTER"),
            ("glass", "5 MM GLASS DRAWER FRONT"), ("metal", "STAINLESS STEEL - RODS, HANDLES")]


def hardware_rows(p: WardrobePlan) -> list[list[str]]:
    n, drawers = len(p.leaves), p.comps(*DRAWER_KINDS)
    glass = [c for c in drawers if c.glass]
    return [
        ["CARCASS", "18 MM BWP PLY / HDHMR, 0.8 EDGE BAND", "-"],
        ["BACK PANEL", "6 MM PLY / MDF", "1"],
        ["SHUTTER", "18 MM PLY, 1 MM VENEER, 2 MM EDGE", str(n - (p.mirror_leaf is not None))],
        ["MIRROR SHUTTER", "6 MM MIRROR ON 18 MM PLY", str(int(p.mirror_leaf is not None))],
        ["LOFT SHUTTER", "18 MM PLY, MATT LAMINATE", str(n)],
        ["GLASS DRAWER FRONT", "5 MM GLASS IN ALU FRAME", str(len(glass))],
        ["HINGES", "110 DEG SOFT-CLOSE CONCEALED", str(p.hinges_total)],
        ["DRAWER CHANNELS", f"SOFT-CLOSE TELESCOPIC {p.channel}", f"{len(drawers)} PR"],
        ["ROD", "25 MM SS TUBE, FLANGES", str(len(p.comps(*HANG_KINDS)))],
        ["HANDLE", f"{HANDLE_LEN} SS BAR, 30 STANDOFF", str(n)],
        ["LED PROFILE", "3000 K ALU, UNDER SHELF FRONT", "AS SHOWN"],
    ]


def _legend(sh: D.Sheet, x: float, y: float) -> float:
    s = sh.scale
    sh.text(x, y, "FINISH LEGEND", 3.5, "A-LEGEND")
    sh.line(x, y - 0.8 * s, x + 60 * s, y - 0.8 * s, "A-LEGEND")
    for k, (mat, name) in enumerate(FINISHES):
        yy = y - (8 + 6 * k) * s
        sh.rect(x, yy, 10 * s, 4 * s, "A-LEGEND")
        sh.fill_rect(x, yy, 10 * s, 4 * s, mat)
        sh.text(x + 13 * s, yy + 0.8 * s, name, 2.0, "A-LEGEND")
    return y - (8 + 6 * len(FINISHES)) * s


def _sections_sheet(p: WardrobePlan, sc: int, number: str, total: int) -> D.Sheet:
    sh = D.Sheet("wardrobe-sections", "WARDROBE - SECTIONS, MATERIALS AND HARDWARE", sc)
    s = sh.scale
    ox = 0.0
    for n, bay in enumerate(section_bays(p), 1):
        _section(sh, p, bay, ox, n)
        ox += p.depth + 10 * s + 52 * s + WALL_T + 8 * s
    top = p.height + p.loft + 40 * s
    bottom = D._table(sh, ox + 4 * s, top, "MATERIALS AND HARDWARE", [("ITEM", 32), ("MATERIAL / TYPE", 62), ("QTY", 18)], hardware_rows(p))
    _legend(sh, ox + 4 * s, bottom - 12 * s)
    sh.number = number
    D._frame(sh, PROJECT, number, total, f"{p.width:.0f} W X {p.height:.0f} H X {p.depth:.0f} D - SECTIONS")
    return sh


# -- sheet 4: 1:5 details -----------------------------------------------------------------------------------------------

def _stack_leaders(sh: D.Sheet, x_text: float, y_top: float, items: list[tuple[float, float, str]]) -> None:
    """Callout labels in one column at x_text, at the height of their points (pushed down so none touch), leaders to their points (a detail's own leaders)."""
    s = sh.scale
    prev = None
    for x, y, text in sorted(items, key=lambda it: -it[1]):
        prev = y if prev is None else min(y, prev - 3.6 * s)
        D._leader(sh, x, y, x_text, prev, text)


def _d_edge(sh: D.Sheet, ox: float, oy: float) -> None:
    """Plan section through a partition and the two shutters that meet over it."""
    _board(sh, ox, oy, 260, BACK_T, "linen")
    _board(sh, ox + 121, oy + BACK_T, BOARD, 154, "laminate")  # partition
    _board(sh, ox, oy + 163, 128.5, LEAF_T, "veneer", "A-DETL")
    _board(sh, ox + 131.5, oy + 163, 128.5, LEAF_T, "veneer", "A-DETL")
    _board(sh, ox + 126.5, oy + 163, 2, LEAF_T, "black", "A-DETL")  # 2 mm edge band
    _board(sh, ox + 131.5, oy + 163, 2, LEAF_T, "black", "A-DETL")
    _stack_leaders(sh, ox + 285, oy + 215, [(ox + 130, oy + 190, "3 MM GAP BETWEEN SHUTTERS"), (ox + 127.5, oy + 172, "2 MM EDGE BAND"),
                                            (ox + 40, oy + 172, "18 MM SHUTTER, 1 MM VENEER"), (ox + 130, oy + 90, "18 MM PARTITION"),
                                            (ox + 130, oy + 161.5, "3 MM CARCASS GAP"), (ox + 30, oy + 3, "6 MM BACK PANEL")])
    _title(sh, ox + 130, oy + 235, "1. SHUTTER-TO-CARCASS EDGE", "SCALE 1:5")


def _d_hinge(sh: D.Sheet, ox: float, oy: float) -> None:
    """Plan section through a concealed cup hinge on a partition."""
    _board(sh, ox + 121, oy, BOARD, 160, "laminate")  # partition
    _board(sh, ox, oy + 163, 260, LEAF_T, "veneer", "A-DETL")
    sh.rect(ox + 106, oy + 169, 35, 12, "A-DETL")  # 35 mm cup bored 12 deep from the back of the shutter
    sh.rect(ox + 139, oy + 153, 4, 20, "A-DETL")  # hinge arm
    sh.line(ox + 123, oy + 156, ox + 141, oy + 156, "A-DETL")
    sh.fill_rect(ox + 139, oy + 153, 4, 20, "metal")
    _board(sh, ox + 112, oy + 140, 9, 3, "metal", "A-DETL")  # mounting plate on the partition
    _stack_leaders(sh, ox + 285, oy + 215, [(ox + 124, oy + 176, "35 MM CUP, 12 DEEP"), (ox + 141, oy + 160, "HINGE ARM, FULL OVERLAY"),
                                            (ox + 116, oy + 141, "MOUNTING PLATE"), (ox + 130, oy + 60, "18 MM PARTITION"),
                                            (ox + 200, oy + 172, "18 MM SHUTTER")])
    _title(sh, ox + 130, oy + 235, "4. SOFT-CLOSE HINGE (PLAN)", "SCALE 1:5")


def _d_handle(sh: D.Sheet, ox: float, oy: float) -> None:
    """Bar handle (section across the bar) and J-gola profile (section through the top of a drawer front)."""
    _board(sh, ox, oy, LEAF_T, 150, "veneer", "A-DETL")  # shutter edge-on
    sh.fill([(ox + 18, oy + 72), (ox + 48, oy + 72), (ox + 48, oy + 78), (ox + 18, oy + 78)], "metal")
    sh.rect(ox + 18, oy + 72, 30, 6, "A-DETL")  # stand-off
    sh.circle(ox + 54, oy + 75, 6, "A-DETL")
    sh.dashed(ox - 8, oy + 75, ox + 30, oy + 75, "A-DETL", 2, 1)  # screw
    gx = ox + 300
    _board(sh, gx, oy + 100, 120, BOARD, "laminate", "A-DETL")  # carcass top board over the drawer
    sh.fill([(gx + 40, oy + 98), (gx + 120, oy + 98), (gx + 120, oy + 100), (gx + 40, oy + 100)], "metal")
    sh.rect(gx + 40, oy + 98, 80, 2, "A-DETL")  # profile leg under the board
    sh.fill([(gx + 118, oy + 58), (gx + 120, oy + 58), (gx + 120, oy + 100), (gx + 118, oy + 100)], "metal")
    sh.rect(gx + 118, oy + 58, 2, 42, "A-DETL")  # front lip
    _board(sh, gx + 82, oy - 80, BOARD, 138, "veneer", "A-DETL")  # drawer front, set back from the lip
    _stack_leaders(sh, gx + 150, oy + 215, [(gx + 119, oy + 80, "ALU J-GOLA PROFILE 2 THK"), (gx + 100, oy + 35, "18 FINGER GAP"),
                                            (gx + 91, oy - 20, "18 MM DRAWER FRONT")])
    _stack_leaders(sh, ox + 80, oy + 215, [(ox + 54, oy + 75, "O12 SS BAR, 30 STANDOFF"), (ox + 9, oy + 120, "18 MM SHUTTER")])
    _title(sh, ox + 220, oy + 235, "2. HANDLE AND GOLA PROFILES", "SCALE 1:5")


def _d_drawer(sh: D.Sheet, ox: float, oy: float, channel: int) -> None:
    """Section through a drawer along its depth."""
    _board(sh, ox, oy, channel + 40, BOARD, "laminate", "A-DETL")  # bottom shelf
    _board(sh, ox, oy + 175, channel + 40, BOARD, "laminate", "A-DETL")  # shelf over
    _board(sh, ox + 4, oy + 30, LEAF_T, 138, "veneer", "A-DETL")  # front
    _board(sh, ox + 22, oy + 52, channel - 22, 6, "wood", "A-DETL")  # base 6 mm
    _board(sh, ox + channel - 12, oy + 58, 16, 80, "wood", "A-DETL")  # back 16 mm
    sh.dashed(ox + 22, oy + 100, ox + channel, oy + 100, "A-DETL", 2, 1)  # channel beyond the cut
    sh.dashed(ox + 22, oy + 138, ox + channel - 12, oy + 138, "A-DETL", 2, 1)  # top of the side panel
    D._dim_chain(sh, "x", [ox + 4, ox + channel], oy - 8 * sh.scale, oy)
    _stack_leaders(sh, ox + channel + 35, oy + 215, [(ox + 13, oy + 100, "18 MM DRAWER FRONT"), (ox + 200, oy + 55, "6 MM BASE IN GROOVE"),
                                                     (ox + channel - 4, oy + 110, "16 MM BACK"), (ox + 300, oy + 100, f"{channel} SOFT-CLOSE CHANNEL"),
                                                     (ox + 100, oy + 9, "18 MM SHELF")])
    _title(sh, ox + channel / 2, oy + 235, "3. DRAWER (SECTION ALONG DEPTH)", "SCALE 1:5")


def _d_glass(sh: D.Sheet, ox: float, oy: float) -> None:
    """Glass drawer front: 5 mm glass in an aluminium frame, section through the bottom rail."""
    sh.rect(ox, oy, 35, LEAF_T, "A-DETL")
    sh.fill_rect(ox, oy, 35, LEAF_T, "metal")
    sh.rect(ox + 10, oy + 6.5, 25, 5, "A-DETL")  # glass slot
    _board(sh, ox + 10, oy + 6.5, 140, 5, "glass", "A-DETL")
    _stack_leaders(sh, ox + 180, oy + 215, [(ox + 90, oy + 9, "5 MM CLEAR GLASS"), (ox + 10, oy + 16, "18 X 35 ALU FRAME"), (ox + 22, oy + 9, "SILICONE SEAT")])
    _title(sh, ox + 90, oy + 235, "5. GLASS DRAWER FRONT", "SCALE 1:5")


def _d_led(sh: D.Sheet, ox: float, oy: float) -> None:
    """LED strip in an aluminium profile recessed under a shelf front."""
    _board(sh, ox, oy, 260, BOARD, "laminate", "A-DETL")
    sh.rect(ox + 190, oy - 8, 17, 8, "A-DETL")
    sh.fill_rect(ox + 190, oy - 8, 17, 8, "metal")
    sh.line(ox + 192, oy - 8, ox + 205, oy - 8, "A-DETL")
    sh.dashed(ox + 192, oy - 8, ox + 150, oy - 70, "E-LITE", 2, 1)
    sh.dashed(ox + 205, oy - 8, ox + 245, oy - 70, "E-LITE", 2, 1)
    _stack_leaders(sh, ox + 285, oy + 215, [(ox + 198, oy - 4, "LED STRIP 3000 K, 17 X 8 ALU PROFILE"), (ox + 100, oy + 9, "18 MM SHELF"),
                                           (ox + 198, oy - 40, "DIFFUSER LIGHT CONE")])
    _title(sh, ox + 130, oy + 235, "6. LED PROFILE UNDER SHELF", "SCALE 1:5")


def _details_sheet(p: WardrobePlan, sc: int, number: str, total: int) -> D.Sheet:
    sh = D.Sheet("wardrobe-details", "WARDROBE - JOINERY DETAILS 1:5", sc)
    s = sh.scale
    col, row = 190 * s, 75 * s  # a cell of the 2 x 3 grid, laid out in paper mm so any scale keeps the pattern
    cells = [(_d_edge, 0, 2), (_d_hinge, 1, 2), (_d_handle, 0, 1), (_d_glass, 1, 1), (None, 0, 0), (_d_led, 1, 0)]
    for fn, c, r in cells:
        ox, oy = c * col + 20, r * row + 20
        if fn is _d_handle:
            fn(sh, ox, oy + 40)
        elif fn is None:
            _d_drawer(sh, ox + 20, oy + 40, p.channel)
        else:
            fn(sh, ox, oy + 40)
    sh.number = number
    D._frame(sh, PROJECT, number, total, "JOINERY DETAILS (SCHEMATIC, SIZES AS LABELLED)")
    return sh


# -- the set --------------------------------------------------------------------------------------------------------------

def _fit(build: Callable[[int], D.Sheet], scales: tuple[int, ...]) -> D.Sheet:
    last = None
    for sc in scales:
        try:
            return build(sc)
        except D.SheetFitError as e:  # a coarser scale until A3 holds it
            last = e
    raise last  # type: ignore[misc]


def wardrobe_sheets(width_mm: float, height_mm: float = 2400, depth_mm: float = 600, preset: str = "symmetrical",
                    loft_mm: float | None = None, ceiling_mm: float = 3000, mirror_leaf: int | None = -1) -> list[D.Sheet]:
    """The kit: elevations, plan + specification, sections + materials, 1:5 details; each followed by its superhatch twin."""
    p = wardrobe_plan(width_mm, height_mm, depth_mm, preset, loft_mm, ceiling_mm, mirror_leaf)
    builds = [(_elevations, (25, 50, 75, 100)), (_plan_sheet, (25, 50, 75, 100)), (_sections_sheet, (25, 50, 75, 100)), (_details_sheet, (5, 10, 20))]
    out: list[D.Sheet] = []
    for i, (build, scales) in enumerate(builds, 1):
        run = lambda b=build, sc=scales, i=i: _fit(lambda x: b(p, x, f"WD-{i:02d}", len(builds)), sc)  # noqa: E731
        out += [run(), D._superhatch(run)()]
    return out
