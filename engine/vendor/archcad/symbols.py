"""Plan block library: furniture, sanitary ware, kitchen appliances and cars drawn the way a drafter's block library
draws them (rounded upholstery, pillows and a turned-back duvet, an elongated WC bowl on its cistern, an oval basin
with its tap, burners with pan supports, a car seen from above), instead of plain boxes and circles.

Every symbol is drawn once in its own frame: width W along u, depth D along v, the back (the wall it stands
against, a headboard, a cistern) at v = D. `Pen` turns that frame to the item's real footprint and the wall it backs
onto (N/S/E/W), so one drawing serves every orientation. Sizes follow the item's footprint; proportions follow
standard trade sizes (drawn here from dimensions, not copied from any third-party library).
"""
from __future__ import annotations

import math
from typing import Any

from archcad import cadlib
from archcad.building import Rect

FURN, FIXT = "A-FURN", "A-FIXT"
ROT = {"N": 0, "S": 180, "E": -90, "W": 90}  # the turn from the frame's "back at the top" to the real wall


class Pen:
    """Draws in an item's own frame (u across, v towards its back) onto `sheet`, turned to the wall `back`."""

    def __init__(self, sheet: Any, q: Rect, back: str = "N", layer: str = FURN) -> None:
        self.s, self.q, self.back, self.layer = sheet, q, back if back in ROT else "N", layer
        self.W, self.D = (q.w, q.h) if self.back in ("N", "S") else (q.h, q.w)

    def p(self, u: float, v: float) -> tuple[float, float]:
        q, b = self.q, self.back
        if b == "N":
            return q.x0 + u, q.y0 + v
        if b == "S":
            return q.x1 - u, q.y1 - v
        if b == "E":
            return q.x0 + v, q.y1 - u
        return q.x1 - v, q.y0 + u

    def line(self, u0: float, v0: float, u1: float, v1: float, layer: str | None = None) -> None:
        self.s.line(*self.p(u0, v0), *self.p(u1, v1), layer or self.layer)

    def poly(self, pts: list[tuple[float, float]], closed: bool = True, layer: str | None = None) -> None:
        self.s.polyline([self.p(u, v) for u, v in pts], layer or self.layer, closed)

    def rect(self, u: float, v: float, w: float, d: float, layer: str | None = None) -> None:
        self.poly([(u, v), (u + w, v), (u + w, v + d), (u, v + d)], layer=layer)

    def circle(self, u: float, v: float, r: float, layer: str | None = None) -> None:
        self.s.circle(*self.p(u, v), r, layer or self.layer)

    def arc(self, u: float, v: float, r: float, a0: float, a1: float, layer: str | None = None) -> None:
        t = ROT[self.back]
        self.s.arc(*self.p(u, v), r, a0 + t, a1 + t, layer or self.layer)

    def rrect(self, u: float, v: float, w: float, d: float, r: float, layer: str | None = None) -> None:
        """A rectangle with rounded corners (four lines, four arcs)."""
        r = max(0.0, min(r, w / 2 - 1, d / 2 - 1))
        if w <= 2 or d <= 2:
            return
        if r <= 0:
            self.rect(u, v, w, d, layer)
            return
        self.line(u + r, v, u + w - r, v, layer); self.line(u + r, v + d, u + w - r, v + d, layer)
        self.line(u, v + r, u, v + d - r, layer); self.line(u + w, v + r, u + w, v + d - r, layer)
        for cu, cv, a0 in ((u + w - r, v + r, 270), (u + w - r, v + d - r, 0), (u + r, v + d - r, 90), (u + r, v + r, 180)):
            self.arc(cu, cv, r, a0, a0 + 90, layer)

    def ellipse(self, u: float, v: float, ru: float, rv: float, a0: float = 0, a1: float = 360, n: int = 28,
                layer: str | None = None) -> None:
        """An ellipse (or part of one, angles in degrees) as a fine polyline: R12 DXF has no ELLIPSE."""
        if abs(ru - rv) < 1 and a1 - a0 >= 360:
            self.circle(u, v, ru, layer)
            return
        pts = [(u + ru * math.cos(math.radians(a0 + (a1 - a0) * i / n)), v + rv * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
               for i in range(n + 1)]
        self.poly(pts[:-1] if a1 - a0 >= 360 else pts, closed=a1 - a0 >= 360, layer=layer)


# -- bedroom -------------------------------------------------------------------

def bed(pen: Pen) -> None:
    """Headboard, mattress, pillows with their seam, the duvet turned back below the pillows and a folded corner."""
    W, D = pen.W, pen.D
    hb = min(90.0, D * 0.05)
    pen.rrect(0, D - hb, W, hb, 25)  # headboard
    pen.rrect(25, 0, W - 50, D - hb, 70)  # mattress
    n = 2 if W >= 1150 else 1  # a double from 4'0" up takes two pillows
    gap = 90.0
    pw = (W - 50 - (n + 1) * gap) / n
    ph = min(420.0, D * 0.2)
    for i in range(n):
        u = 25 + gap + i * (pw + gap)
        v = D - hb - 70 - ph
        pen.rrect(u, v, pw, ph, 90)
        pen.line(u + 90, v + ph / 2, u + pw - 90, v + ph / 2)  # the pillow's seam
    fold = D - hb - 70 - ph - 140  # the duvet turned back
    pen.line(25, fold, W - 25, fold)
    pen.line(25, fold - 90, W - 25, fold - 90)
    c = min(420.0, W * 0.3)  # a folded corner at the foot
    pen.poly([(W - 25 - c, 0), (W - 25, c), (W - 25 - c * 0.55, c * 0.45)], closed=True)


def side_table(pen: Pen) -> None:
    """A bedside table with its lamp."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 30)
    r = min(W, D) * 0.3
    pen.circle(W / 2, D / 2, r)
    pen.circle(W / 2, D / 2, r * 0.35)
    pen.line(W / 2 - r * 1.25, D / 2, W / 2 + r * 1.25, D / 2)
    pen.line(W / 2, D / 2 - r * 1.25, W / 2, D / 2 + r * 1.25)


def wardrobe(pen: Pen) -> None:
    """Carcass, shutters about 600 wide, the hanging rail (dashed) and hangers along it."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 20, W, 20)  # the shutters' face
    n = max(1, round(W / 600))
    for k in range(1, n):
        pen.line(W * k / n, 0, W * k / n, D)
    v = D / 2 + 20
    seg = 120.0
    u = 60.0
    while u < W - 60:  # dashed rail
        pen.line(u, v, min(u + seg, W - 60), v)
        u += seg + 60
    u = 160.0
    while u < W - 120:  # a few hangers on the rail, clear of the middle where the item's name goes
        if abs(u - W / 2) > W * 0.2:
            pen.line(u - 40, v - D * 0.22, u + 40, v + D * 0.22)
        u += 260


# -- living and dining ---------------------------------------------------------

def sofa(pen: Pen, seats: int = 3) -> None:
    """Back cushions along the back, an arm at each end, seat cushions between them, all with rounded corners."""
    W, D = pen.W, pen.D
    arm = min(200.0, W * 0.16)
    back = min(230.0, D * 0.27)
    pen.rrect(0, 0, W, D, 60)  # frame
    pen.rrect(0, 0, arm, D - 20, 70)  # arms, rounded at the front
    pen.rrect(W - arm, 0, arm, D - 20, 70)
    inner = W - 2 * arm
    seats = max(1, seats)
    for i in range(seats):
        u = arm + inner * i / seats
        pen.rrect(u + 15, D - back, inner / seats - 30, back - 25, 50)  # back cushion
        pen.rrect(u + 15, 40, inner / seats - 30, D - back - 60, 60)  # seat cushion


def armchair(pen: Pen) -> None:
    sofa(pen, 1)


def dining_chair(pen: Pen) -> None:
    """Seat with a rounded front, a curved back rail and its posts."""
    W, D = pen.W, pen.D
    rail = min(80.0, D * 0.18)
    pen.rrect(30, 0, W - 60, D - rail - 20, min(W, D) * 0.2)
    pen.rrect(10, D - rail, W - 20, rail, rail / 2)
    pen.line(45, D - rail, 45, D - rail - 20)
    pen.line(W - 45, D - rail, W - 45, D - rail - 20)


def office_chair(pen: Pen) -> None:
    """Round seat, the backrest as a band of arcs, armrests and the five-star base just showing."""
    W, D = pen.W, pen.D
    r = min(W, D) * 0.42
    cu, cv = W / 2, D / 2 - 20
    pen.circle(cu, cv, r)
    pen.arc(cu, cv, r + 70, 35, 145)
    pen.arc(cu, cv, r + 10, 35, 145)
    for a in (35, 145):
        pen.line(cu + (r + 10) * math.cos(math.radians(a)), cv + (r + 10) * math.sin(math.radians(a)),
                 cu + (r + 70) * math.cos(math.radians(a)), cv + (r + 70) * math.sin(math.radians(a)))
    for s in (-1, 1):  # armrests
        pen.rrect(cu + s * (r - 10) - 35, cv - r * 0.5, 70, r, 30)


def task_chair(pen: Pen) -> None:
    """A loose task or meeting chair seen from above, the same whichever way it turns: the seat, its cushion and the
    five-star base just showing beyond it."""
    W, D = pen.W, pen.D
    r = min(W, D) / 2
    pen.circle(W / 2, D / 2, r * 0.82)
    pen.circle(W / 2, D / 2, r * 0.6)
    for k in range(5):
        a = math.radians(90 + 72 * k)
        pen.line(W / 2 + r * 0.82 * math.cos(a), D / 2 + r * 0.82 * math.sin(a), W / 2 + r * 0.98 * math.cos(a),
                 D / 2 + r * 0.98 * math.sin(a))


def table(pen: Pen, round_: bool = False) -> None:
    """A table top with its edge band; round when asked."""
    W, D = pen.W, pen.D
    if round_:
        r = min(W, D) / 2
        pen.circle(W / 2, D / 2, r)
        pen.circle(W / 2, D / 2, r - 40)
        return
    pen.rrect(0, 0, W, D, 50)
    pen.rrect(45, 45, W - 90, D - 90, 25)


def coffee_table(pen: Pen) -> None:
    """A low table: top, a glass inset and a tray on it."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 60)
    pen.rrect(80, 80, W - 160, D - 160, 30)
    pen.ellipse(W * 0.7, D / 2, min(160.0, W * 0.12), min(110.0, D * 0.2))


def daybed(pen: Pen) -> None:
    """Outdoor daybed / sun lounger: plinth, inset cushion with piping, bolster at the back, a folded throw."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 40)
    pen.rrect(50, 50, W - 100, D - 100, 30)
    pen.rrect(80, D - 300, W - 160, 180, 80)                     # bolster
    pen.line(80, D * 0.35, W - 80, D * 0.35)                      # throw folded across
    pen.line(80, D * 0.35 + 60, W - 80, D * 0.35 + 60)


def planter_tree(pen: Pen) -> None:
    """Square stone planter with a multi-stem tree: pot rim, soil, canopy outline and leaf clusters."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D); pen.rect(60, 60, W - 120, D - 120)
    r = min(W, D) * 0.62
    pts = [(W / 2 + r * (1 + 0.12 * math.sin(5 * a)) * math.cos(a), D / 2 + r * (1 + 0.12 * math.sin(5 * a)) * math.sin(a))
           for a in (math.radians(k * 10) for k in range(36))]
    pen.poly(pts)
    for k in range(5):
        a = math.radians(72 * k + 20)
        pen.circle(W / 2 + r * 0.45 * math.cos(a), D / 2 + r * 0.45 * math.sin(a), r * 0.22)
    pen.circle(W / 2, D / 2, 40)


def tv_unit(pen: Pen) -> None:
    """The low unit along the wall, its shutters, and the screen standing on it."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    n = max(2, round(W / 600))
    for k in range(1, n):
        pen.line(W * k / n, 0, W * k / n, D * 0.45)
    sw = min(1450.0, W * 0.75)
    pen.rect((W - sw) / 2, D * 0.55, sw, min(60.0, D * 0.2))  # the screen
    pen.rect(W / 2 - 150, D * 0.4, 300, D * 0.15)  # its stand


def rug(pen: Pen) -> None:
    """A rug with a border and fringes at the short ends."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.rect(90, 90, W - 180, D - 180)
    long_u = W >= D
    L = W if long_u else D
    step = 60.0
    t = step
    while t < (D if long_u else W) - 10:
        if long_u:
            pen.line(0, t, -50, t); pen.line(W, t, W + 50, t)
        else:
            pen.line(t, 0, t, -50); pen.line(t, D, t, D + 50)
        t += step
    _ = L


def desk(pen: Pen) -> None:
    """A desk top with a modesty panel line and a drawer pedestal."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 20)
    pen.line(40, D - 40, W - 40, D - 40)
    pw = min(420.0, W * 0.3)
    pen.rect(W - pw - 40, D * 0.25, pw, D * 0.6)
    for k in (1, 2):
        pen.line(W - pw - 40, D * 0.25 + D * 0.6 * k / 3, W - 40, D * 0.25 + D * 0.6 * k / 3)


def workstation(pen: Pen) -> None:
    """A workstation: worktop, a screen near the back, a keyboard and the partition along the back."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 20)
    pen.rect(0, D - 40, W, 40)  # partition
    sw = min(560.0, W * 0.45)
    pen.rect(W / 2 - sw / 2, D - 200, sw, 40)
    pen.rect(W / 2 - sw / 2 + 60, D - 150, sw - 120, 20)  # its stand
    pen.rrect(W / 2 - 220, D * 0.25, 440, 150, 15)  # keyboard


# -- kitchen ---------------------------------------------------------------------

def sink(pen: Pen) -> None:
    """Bowl(s) with drains, the drainer's grooves and the tap at the back."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    bowls = 2 if W >= 900 else 1
    bw = (W * (0.62 if bowls == 2 else 0.6)) / bowls
    for i in range(bowls):
        u = 50 + i * (bw + 40)
        pen.rrect(u, 70, bw, D - 170, 70)
        pen.circle(u + bw / 2, 70 + (D - 170) / 2, 30)
    u0 = 50 + bowls * (bw + 40) + 40
    for j in range(1, 6):
        pen.line(u0, 70 + (D - 170) * j / 6, W - 50, 70 + (D - 170) * j / 6)
    tu = 50 + (bowls * (bw + 40) - 40) / 2  # the tap over the bowls
    pen.circle(tu, D - 50, 25)
    pen.line(tu, D - 75, tu, D - 200)


def hob(pen: Pen) -> None:
    """Burners as two rings each with their pan supports."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 30)
    n = 4 if W >= 550 else 2
    cols = 2 if n == 4 else n
    rows = n // cols
    for i in range(cols):
        for j in range(rows):
            cu = W * (i + 0.5) / cols
            cv = D * (j + 0.5) / rows if rows > 1 else D / 2
            r = min(W / cols, D / rows) * 0.32
            pen.circle(cu, cv, r)
            pen.circle(cu, cv, r * 0.45)
            for a in (45, 135, 225, 315):
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                pen.line(cu + r * 0.55 * ca, cv + r * 0.55 * sa, cu + r * 1.15 * ca, cv + r * 1.15 * sa)


def cooking_range(pen: Pen) -> None:
    """A commercial range: burners in pairs every 600, the knob strip along the front."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 90, W, 90)
    n = max(1, int(W // 600))
    r = min(110.0, D / 5)
    for i in range(n):
        c = (W - n * 600) / 2 + i * 600 + 300
        for dv in (-D / 4, D / 4):
            pen.circle(c + dv * 0.8, D / 2 + 45, r)
            pen.circle(c + dv * 0.8, D / 2 + 45, r * 0.45)
        for k in (-1, 1):
            pen.circle(c + k * 120, 45, 22)


def fridge(pen: Pen) -> None:
    """Cabinet, the door line at the front, its hinge side and handle."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 50, W, 50)
    pen.line(W - 60, 50, W - 60, D - 60)
    pen.rect(60, 15, W * 0.35, 20)  # handle


# -- sanitary ---------------------------------------------------------------------

def wc(pen: Pen) -> None:
    """European WC: cistern at the wall with its push button, the elongated bowl and its seat."""
    W, D = pen.W, pen.D
    cd = min(190.0, D * 0.28)
    cw = min(W - 20, 480.0)
    pen.rrect((W - cw) / 2, D - cd, cw, cd, 40)  # cistern
    pen.circle(W / 2, D - cd / 2, min(30.0, cd * 0.2))  # push button
    bl = D - cd - 10  # bowl length
    ru = min(W * 0.43, 200.0)
    pen.ellipse(W / 2, bl * 0.48, ru, bl * 0.48)  # seat outline
    pen.ellipse(W / 2, bl * 0.46, ru * 0.68, bl * 0.34)  # bowl opening
    pen.line(W / 2 - ru * 0.8, D - cd - 5, W / 2 + ru * 0.8, D - cd - 5)  # the seat hinge
    pen.line(W / 2 - ru * 0.8, bl * 0.86, W / 2 - ru * 0.8, D - cd - 5)
    pen.line(W / 2 + ru * 0.8, bl * 0.86, W / 2 + ru * 0.8, D - cd - 5)


def basin(pen: Pen) -> None:
    """Counter or ledge, the oval bowl with its overflow and waste, the pillar tap behind it."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 20)
    ru, rv = min(W * 0.36, 260.0), min(D * 0.33, 190.0)
    cv = D * 0.45
    pen.ellipse(W / 2, cv, ru, rv)
    pen.ellipse(W / 2, cv - 10, ru - 40, rv - 35)
    pen.circle(W / 2, cv - 10, 22)  # waste
    pen.circle(W / 2, cv + rv - 30, 10)  # overflow
    pen.circle(W / 2, D - 55, 28)  # tap
    pen.line(W / 2, D - 83, W / 2, cv + rv - 10)


def cubicle(pen: Pen) -> None:
    """A WC cubicle: 30 mm partitions on both sides from the back wall, the front panel with a 600 door opening in,
    its leaf and swing."""
    W, D = pen.W, pen.D
    t = 30.0
    pen.rect(0, 0, t, D)
    pen.rect(W - t, 0, t, D)
    dw = min(600.0, W - 2 * t - 100)
    a = (W - dw) / 2
    pen.rect(t, 0, a - t, t)
    pen.rect(a + dw, 0, W - t - a - dw, t)
    pen.line(a, t, a, t + dw)  # the leaf, open into the cubicle
    pen.arc(a, t, dw, 0, 90, "A-DOOR")


def urinal(pen: Pen) -> None:
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 30)
    pen.ellipse(W / 2, D * 0.42, W * 0.36, D * 0.34)
    pen.circle(W / 2, D * 0.42, 22)
    pen.circle(W / 2, D - 40, 20)


def shower(pen: Pen) -> None:
    """A shower tray: edge, the falls to the waste in the middle, the shower rose at the wall."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.rect(40, 40, W - 80, D - 80)
    cu, cv = W / 2, D / 2
    pen.circle(cu, cv, 45)
    pen.circle(cu, cv, 25)
    for u, v in ((40, 40), (W - 40, 40), (W - 40, D - 40), (40, D - 40)):  # falls, stopped short of the waste
        k = 1 - 45 / math.hypot(cu - u, cv - v)
        pen.line(u, v, u + (cu - u) * k, v + (cv - v) * k, "A-ANNO")
    pen.circle(cu, D - 150, 90)  # rose
    pen.circle(cu, D - 150, 50)


def bathtub(pen: Pen) -> None:
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 60)
    pen.rrect(70, 70, W - 140, D - 140, min(W, D) * 0.3)
    pen.circle(W / 2, D - 160, 25)


# -- parking ------------------------------------------------------------------------

def car(pen: Pen) -> None:
    """A car seen from above, its nose at the back of the frame (the bay's back wall): body with curved ends,
    bonnet line, windscreen, roof, rear glass, side mirrors and the wheels at the corners."""
    W, D = pen.W, pen.D  # W across the car, D along it
    w, L = min(1800.0, W - 500), min(4450.0, D - 400)
    u0, v0 = (W - w) / 2, (D - L) / 2
    r = w * 0.22
    pen.rrect(u0, v0, w, L, r)  # body
    for wv in (v0 + L * 0.17, v0 + L * 0.8):  # wheels just proud of the body
        for s in (0, 1):
            pen.rect(u0 - 45 + s * (w + 45 - 70) + (0 if s == 0 else 0), wv - 330, 115, 660)
    ws0, ws1 = v0 + L * 0.66, v0 + L * 0.53  # windscreen, between bonnet and roof
    pen.poly([(u0 + 110, ws0), (u0 + w - 110, ws0), (u0 + w - 170, ws1), (u0 + 170, ws1)])
    rg0, rg1 = v0 + L * 0.2, v0 + L * 0.29  # rear glass
    pen.poly([(u0 + 170, rg1), (u0 + w - 170, rg1), (u0 + w - 110, rg0), (u0 + 110, rg0)])
    pen.rrect(u0 + 160, rg1 + 40, w - 320, ws1 - rg1 - 80, 60)  # roof
    pen.line(u0 + 60, v0 + L * 0.68, u0 + 60, v0 + L * 0.18)  # door lines
    pen.line(u0 + w - 60, v0 + L * 0.68, u0 + w - 60, v0 + L * 0.18)
    pen.line(u0 + 80, v0 + L * 0.88, u0 + w - 80, v0 + L * 0.88)  # bonnet crease
    for s in (-1, 1):  # mirrors
        mu = u0 - 120 if s < 0 else u0 + w
        pen.rrect(mu, ws0 - 40, 120, 70, 25)


def tree_plan(sheet: Any, x: float, y: float, r: float = 1500.0, layer: str = "L-PLNT") -> None:
    """A tree in plan: the canopy as an irregular scalloped circle, its trunk at the centre."""
    if cadlib.place(sheet, "TREE_-_DECIDUOUS_PLAN", x - r, y - r, 2 * r, 2 * r, layer, floor=False):
        return
    n = 14
    wob = [1.0, 0.92, 1.04, 0.95, 1.02, 0.9, 1.05, 0.97, 0.93, 1.03, 0.96, 1.0, 0.91, 1.04]
    pts = [(x + r * wob[i] * math.cos(2 * math.pi * i / n), y + r * wob[i] * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        ang = math.degrees(math.atan2(my - y, mx - x))
        sheet.arc(mx, my, math.hypot(x1 - x0, y1 - y0) / 2, ang - 100, ang + 100, layer)
    sheet.circle(x, y, r * 0.08, layer)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        sheet.line(x + r * 0.1 * math.cos(a), y + r * 0.1 * math.sin(a), x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a), layer)


# -- plant ---------------------------------------------------------------------------

def ahu(pen: Pen) -> None:
    """An air-handling unit: casing, the fan (a circle with its blades), the coil bank (close lines) and the filter."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    r = min(W * 0.18, D * 0.35)
    cu, cv = W * 0.72, D / 2
    pen.circle(cu, cv, r)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        pen.arc(cu + r * 0.45 * math.cos(a), cv + r * 0.45 * math.sin(a), r * 0.45, math.degrees(a) + 90, math.degrees(a) + 200)
    for k in range(6):  # the coil
        u = W * 0.3 + k * W * 0.03
        pen.line(u, D * 0.1, u, D * 0.9)
    pen.line(W * 0.12, D * 0.1, W * 0.2, D * 0.9)  # the filter, a zigzag
    pen.line(W * 0.2, D * 0.9, W * 0.12, D * 0.9)


# -- vertical transport ------------------------------------------------------------

def lift(pen: Pen) -> None:
    """A lift in its shaft, the landing doors at the front (v = 0): the car with its handrail line, the counterweight
    at the back, the two-panel sliding landing door and its opening in the shaft wall."""
    W, D = pen.W, pen.D
    cw_d = min(250.0, D * 0.15)  # counterweight and guide rails at the back
    pen.rect(W * 0.2, D - cw_d - 60, W * 0.6, cw_d)
    for u in (W * 0.15, W * 0.85):
        pen.line(u - 40, D - cw_d / 2 - 60, u + 40, D - cw_d / 2 - 60)
    car = (120.0, 150.0, W - 240, D - cw_d - 300)  # the car, clear of the shaft
    pen.rect(*car)
    pen.line(car[0] + 60, car[1] + car[3] - 60, car[0] + car[2] - 60, car[1] + car[3] - 60)  # handrail
    pen.line(car[0], car[1], car[0] + car[2], car[1] + car[3], "A-ANNO")  # the car crossed, as drawn by convention
    pen.line(car[0], car[1] + car[3], car[0] + car[2], car[1], "A-ANNO")
    dw = min(1000.0, W * 0.55)  # landing door: two panels sliding to one side
    u0 = (W - dw) / 2
    pen.rect(u0, 40, dw / 2, 40)
    pen.rect(u0 + dw / 2, 80, dw / 2, 40)


# -- entourage on elevations and sections (drawn upright: x along the facade, z up) -------

def person(sheet: Any, x: float, z: float, h: float = 1750.0, layer: str = "A-ENTR") -> None:
    """A standing figure for scale, as an outline: head, shoulders, arms at the sides, legs."""
    k = h / 1750.0
    head = 105 * k
    sheet.circle(x, z + h - head, head, layer)
    pts = [(-40, 1530), (-200, 1460), (-235, 1100), (-215, 820), (-175, 830), (-170, 1080), (-150, 1250),
           (-140, 900), (-130, 40), (-160, 0), (-30, 0), (-20, 820), (20, 820), (30, 0), (160, 0), (130, 40),
           (140, 900), (150, 1250), (170, 1080), (175, 830), (215, 820), (235, 1100), (200, 1460), (40, 1530)]
    sheet.polyline([(x + u * k, z + v * k) for u, v in pts], layer)


def tree(sheet: Any, x: float, z: float, h: float = 6000.0, w: float = 4000.0, layer: str = "L-PLNT") -> None:
    """A tree in elevation: a tapering trunk up to the crown, the crown an irregular outline of small foliage
    bumps (uneven sizes, as a hand-drawn tree reads), and a few inner foliage arcs for depth."""
    if cadlib.place(sheet, "TREE_-_TYPE_2_DECIDUOUS_EL" if w < 0.8 * h else "TREE_-_TYPE_3_EVERGREEN_EL", x - w / 2, z, w, h, layer):
        return
    t = max(90.0, w * 0.035)
    crown_c, rz, rx = z + h * 0.6, h * 0.4, w / 2
    base = crown_c - rz * 0.75
    sheet.line(x - t, z, x - t * 0.5, base, layer)
    sheet.line(x + t, z, x + t * 0.5, base, layer)
    n = 26
    wob = [1.0, 0.93, 1.05, 0.97, 0.9, 1.04, 0.96, 1.0, 0.92, 1.06, 0.98, 0.94, 1.03]
    pts = [(x + rx * wob[i % 13] * math.cos(2 * math.pi * i / n), crown_c + rz * wob[(i + 5) % 13] * math.sin(2 * math.pi * i / n))
           for i in range(n)]
    for i in range(n):  # a bump of foliage between each pair of points, bulging outward
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        r = math.hypot(x1 - x0, y1 - y0) / 2
        ang = math.degrees(math.atan2(my - crown_c, (mx - x) * rz / rx))
        sheet.arc(mx, my, r, ang - 100, ang + 100, layer)
    for du, dv, rr in ((-0.35, 0.2, 0.18), (0.3, -0.15, 0.16), (0.05, 0.45, 0.14)):  # depth inside the crown
        sheet.arc(x + du * rx, crown_c + dv * rz, rr * w, 200, 340, layer)


def shrub(sheet: Any, x: float, z: float, w: float = 1500.0, h: float = 900.0, layer: str = "L-PLNT") -> None:
    """A low shrub: a row of foliage bumps standing on the ground."""
    if cadlib.place(sheet, "SHRUB_-_ELEVATION", x - w / 2, z, w, h, layer):
        return
    n = max(3, round(w / 400))
    r = w / n / 2
    for i in range(n):
        cx = x - w / 2 + r + 2 * r * i
        hz = z + min(h - r, r * (1.2 if i % 2 else 0.8))
        sheet.arc(cx, hz, r, 0, 180, layer)
        if i == 0:
            sheet.line(cx - r, z, cx - r, hz, layer)
        if i == n - 1:
            sheet.line(cx + r, z, cx + r, hz, layer)


def car_side(sheet: Any, x: float, z: float, length: float = 4400.0, layer: str = "A-ENTR", facing: int = 1) -> None:
    """A car seen from the side, x at its middle, `facing` +1 nose to the right: body, cabin glass and wheels."""
    if facing > 0 and cadlib.place_library(sheet, "car-side", x - length / 2, z, length, 1500.0, layer):
        return
    if cadlib.place(sheet, "CAR_-_SEDAN__SIDE", x - length / 2, z, length, 1500.0, layer, flip=facing < 0):
        return
    k, f = length / 4400.0, facing
    body = [(-2200, 300), (-2200, 800), (-1500, 900), (-900, 1450), (700, 1450), (1300, 950), (2150, 850), (2200, 300)]
    sheet.polyline([(x + f * u * k, z + v * k) for u, v in body], layer)
    glass = [(-800, 950), (-750, 1380), (650, 1380), (1150, 950)]
    sheet.polyline([(x + f * u * k, z + v * k) for u, v in glass], layer)
    sheet.line(x - f * 50 * k, z + 950 * k, x - f * 50 * k, z + 1380 * k, layer)
    for u in (-1350, 1350):
        sheet.circle(x + f * u * k, z + 320 * k, 320 * k, layer)
        sheet.circle(x + f * u * k, z + 320 * k, 170 * k, layer)


# kind -> (drawer, layer). Callers pass the footprint and the wall the item backs onto.
# -- commercial kitchen and bar (trade sizes; drawn in the item's frame, back at v = D) ---------------------------------

def _knobs(pen: Pen, n: int, v: float = 45.0, r: float = 18.0) -> None:
    for i in range(n):
        pen.circle(pen.W * (i + 0.5) / n, v, r)


def fryer(pen: Pen) -> None:
    """Twin-basket fryer: the tank, two baskets with their handles to the front, the flue strip at the back."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 90, W, 90); pen.line(0, D - 90, W, D - 90)
    pen.rrect(40, 130, W - 80, D - 260, 30)                       # tank
    bw = (W - 120) / 2
    for i in range(2):
        u = 60 + i * bw
        pen.rect(u + 10, 160, bw - 20, D - 330)                   # basket
        pen.line(u + bw / 2, 160, u + bw / 2, 100)                # handle
    _knobs(pen, 2)


def chargrill(pen: Pen) -> None:
    """Chargrill: the grate bars front to back, the fat channel and knobs at the front."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 90, W, 90); pen.rect(40, 120, W - 80, D - 200)
    n = max(4, int((W - 80) // 45))
    for i in range(1, n):
        u = 40 + (W - 80) * i / n
        pen.line(u, 130, u, D - 90)
    _knobs(pen, 2)


def griddle(pen: Pen) -> None:
    """Griddle plate with splash guard at back and sides, the grease trough and its drain at the front."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 90, W, 90)
    pen.rrect(50, 150, W - 100, D - 230, 25)                     # plate
    pen.line(50, 125, W - 50, 125); pen.circle(W - 80, 125, 14)  # trough + drain
    pen.line(30, D - 30, W - 30, D - 30); pen.line(30, 150, 30, D - 30); pen.line(W - 30, 150, W - 30, D - 30)
    _knobs(pen, 2)


def bain_marie(pen: Pen) -> None:
    """Bain-marie: GN 1/3 wells side by side in the heated top, knobs at the front."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 90, W, 90)
    n = max(1, int((W - 60) // 190))
    ww = (W - 60 - (n - 1) * 20) / n
    for i in range(n):
        u = 30 + i * (ww + 20)
        pen.rrect(u, 130, ww, D - 220, 20); pen.rrect(u + 20, 150, ww - 40, D - 260, 12)
    _knobs(pen, 2)


def sink_bowls(pen: Pen, bowls: int = 1, drainer: bool = True) -> None:
    """Stainless sink unit: n bowls with wastes, a ribbed drainer, the upstand at the back and a tap per bowl."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, D - 60, W, D - 60)                                 # upstand
    dr = min(450.0, W * 0.28) if drainer else 0.0
    bw = (W - dr - 40 - (bowls - 1) * 40) / bowls
    for i in range(bowls):
        u = 30 + i * (bw + 40)
        pen.rrect(u, 60, bw, D - 160, 40)
        pen.circle(u + bw / 2, 60 + (D - 160) / 2, 28)
        pen.circle(u + bw / 2, D - 90, 18)                          # tap
    if dr:
        u0 = W - dr
        for j in range(1, 6):
            pen.line(u0, 60 + (D - 160) * j / 6, W - 40, 60 + (D - 160) * j / 6)


def dish_table(pen: Pen, scrap: bool = False) -> None:
    """Stainless table: rolled front edge, upstand at the wall; the soiled table has a scrap chute."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 40, W, 40); pen.line(0, D - 60, W, D - 60)
    if scrap:
        pen.circle(W / 2, D / 2, min(W, D) * 0.18); pen.circle(W / 2, D / 2, min(W, D) * 0.1)


def hood_dishwasher(pen: Pen) -> None:
    """Pass-through hood dishwasher: cabinet, the 500 x 500 rack, the hood handle."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    a = min(500.0, W - 80, D - 120)
    u0, v0 = (W - a) / 2, (D - a) / 2 + 20
    pen.rect(u0, v0, a, a)
    for k in (1, 2, 3):
        pen.line(u0 + a * k / 4, v0, u0 + a * k / 4, v0 + a); pen.line(u0, v0 + a * k / 4, u0 + a, v0 + a * k / 4)
    pen.line(40, 40, W - 40, 40)


def heated_pass(pen: Pen) -> None:
    """Pass shelf with the heat-lamp gantry over it: lamps as reflectors along the shelf."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, D * 0.5, W, D * 0.5)
    n = max(2, int(W // 600))
    for i in range(n):
        cu = W * (i + 0.5) / n
        pen.circle(cu, D * 0.5, min(90.0, D * 0.3)); pen.circle(cu, D * 0.5, min(40.0, D * 0.12))


def shelving(pen: Pen) -> None:
    """Wire shelving: posts at the ends and every 1200, the wire slats across."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    posts = [0.0] + [1200.0 * k for k in range(1, int(W // 1200) + 1) if 1200 * k < W - 100] + [W - 30]
    for u in posts:
        pen.rect(u, 0, 30, 30); pen.rect(u, D - 30, 30, 30)
    for u in range(150, int(W) - 50, 150):
        pen.line(u, 30, u, D - 30)


def prep_table(pen: Pen) -> None:
    """Worktable: top with the rolled front edge, legs at the corners."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 40, W, 40)
    for u, v in ((40, 60), (W - 80, 60), (40, D - 80), (W - 80, D - 80)):
        pen.rect(u, v, 40, 40)


def island_fridge(pen: Pen) -> None:
    """Chef island on a refrigerated base: worktop, drawer fronts and handles on the working side, condenser grille."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 50, W, 50)
    n = max(2, int(W // 600))
    for i in range(n):
        u0 = W * i / n
        if i:
            pen.line(u0, 0, u0, 50)
        pen.rect(u0 + W / n * 0.25, 12, W / n * 0.5, 18)               # handle
    for k in range(1, 5):
        pen.line(W - 260, D * k / 5, W - 40, D * k / 5)               # grille


def bar_counter(pen: Pen) -> None:
    """Bar counter: stone top with the inlaid water rill, the apron on the guest side and the brass foot rail."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 60, W, 60)                                         # apron
    pen.line(40, D * 0.45, W - 40, D * 0.45, "A-WATR"); pen.line(40, D * 0.55, W - 40, D * 0.55, "A-WATR")
    pen.line(0, -150, W, -150, "A-DETL")                           # foot rail


def back_bar(pen: Pen) -> None:
    """Back bar in modules: tap tower, ice well, two bar sinks, glasswasher, under-counter fridges for the rest."""
    W, D = pen.W, pen.D
    pen.rect(0, 0, W, D)
    pen.line(0, 50, W, 50)
    m = W / 8
    for i in range(1, 8):
        pen.line(m * i, 0, m * i, D)
    for k in range(4):                                             # tap tower
        pen.circle(m * 0.5, D * (k + 1) / 5, min(25.0, m * 0.08))
    pen.rect(m + 40, 80, m - 80, D - 160)                          # ice well
    pen.line(m + 40, 80, 2 * m - 40, D - 80)
    for j in (2, 3):                                               # sinks
        pen.rrect(m * j + 40, 80, m - 80, D - 160, 30); pen.circle(m * j + m / 2, D / 2, 20)
    a = min(m - 80, D - 120)                                       # glasswasher rack
    pen.rect(4 * m + (m - a) / 2, (D - a) / 2, a, a)
    pen.line(4 * m + (m - a) / 2, (D - a) / 2, 4 * m + (m + a) / 2, (D + a) / 2)
    pen.line(4 * m + (m - a) / 2, (D + a) / 2, 4 * m + (m + a) / 2, (D - a) / 2)
    for j in (5, 6, 7):                                            # fridge doors
        pen.rect(m * j + m * 0.3, 15, m * 0.4, 20)


def hand_basin(pen: Pen) -> None:
    """Wall hand-wash basin with knee-operated tap and soap / towel dispensers above."""
    W, D = pen.W, pen.D
    pen.rrect(0, 0, W, D, 30)
    pen.rrect(W * 0.15, D * 0.15, W * 0.7, D * 0.55, 60)
    pen.circle(W / 2, D * 0.42, 20)
    pen.circle(W / 2, D - 50, 20)
    pen.rect(W * 0.1, D - 25, W * 0.2, 25); pen.rect(W * 0.7, D - 25, W * 0.2, 25)


# -- services: point symbols (paper size, the same at every scale; IEC 60617 / BS 1192 style) ---------------------------

def service_point(sheet: Any, kind: str, x: float, y: float, layer: str, size_mm: float = 2.2, face: float = 90.0) -> None:
    """Draw a services symbol at (x, y); `face` is the direction it faces (degrees, 90 = up). Size in paper mm."""
    r = size_mm * sheet.scale / 2
    c, s_ = math.cos(math.radians(face - 90)), math.sin(math.radians(face - 90))

    def P(u: float, v: float) -> tuple[float, float]:
        return (x + u * c - v * s_, y + u * s_ + v * c)

    def L(u0: float, v0: float, u1: float, v1: float) -> None:
        sheet.line(*P(u0, v0), *P(u1, v1), layer)

    def box(a: float, b: float) -> None:
        sheet.polyline([P(-a, -b), P(a, -b), P(a, b), P(-a, b)], layer)

    if kind == "pool_light":                    # underwater / in-ground light: lens with four rays
        sheet.circle(x, y, r * 0.55, layer)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            L(r * 0.7 * math.cos(a), r * 0.7 * math.sin(a), r * 1.1 * math.cos(a), r * 1.1 * math.sin(a))
        return
    if kind == "pool_inlet":                    # wall return inlet: eyeball fitting with the jet direction
        sheet.circle(x, y, r * 0.45, layer); L(0, 0, 0, r * 1.3); L(-r * 0.3, r * 0.9, 0, r * 1.3); L(r * 0.3, r * 0.9, 0, r * 1.3)
        return
    if kind in ("switch", "switch2", "dimmer"):   # IEC 60617 light switch: dot + lever (two-way: lever both ends)
        sheet.circle(x, y, r * 0.35, layer); L(0, r * 0.35, r * 0.7, r * 1.4); L(r * 0.7, r * 1.4, r * 1.1, r * 1.2)
        if kind == "switch2":
            L(0, -r * 0.35, -r * 0.7, -r * 1.4); L(-r * 0.7, -r * 1.4, -r * 1.1, -r * 1.2)
        if kind == "dimmer":
            L(-r * 0.6, -r * 0.6, r * 0.6, -r * 0.6)
    elif kind == "socket2":                       # double switched socket: half circle on the wall, two pins
        sheet.polyline([P(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 181, 15)], layer, closed=False)
        L(-r, 0, r, 0); L(-r * 0.4, r, -r * 0.4, r * 1.6); L(r * 0.4, r, r * 0.4, r * 1.6)
    elif kind == "isolator":                    # switch-disconnector: box, contact, operating bar
        box(r, r); L(-r * 0.6, -r * 0.5, r * 0.5, r * 0.6); L(r * 0.1, r * 0.6, r * 0.6, r * 0.6)
    elif kind == "db":                          # distribution board: rectangle, live half hatched
        box(1.6 * r, r)
        for k in range(1, 4):
            u = -1.6 * r + 1.6 * r * k / 2
            L(u - 0.5 * r, -r, u + 0.5 * r, r)
        L(0, -r, 0, r)
    elif kind == "floorbox":                    # floor box: square with a socket inside
        box(r, r); L(-r * 0.6, -r * 0.3, r * 0.6, -r * 0.3)
        sheet.polyline([P(r * 0.6 * math.cos(math.radians(a)), -r * 0.3 + r * 0.6 * math.sin(math.radians(a))) for a in range(0, 181, 30)], layer, closed=False)
    elif kind == "data":                        # telecom / data outlet
        sheet.polyline([P(-r, 0), P(r, 0), P(0, 1.5 * r)], layer); L(0, 0, 0, -0.5 * r)
    elif kind == "emergency":                   # self-contained emergency luminaire: fitting with the battery dot
        box(1.8 * r, 0.6 * r); L(-1.8 * r, 0, 1.8 * r, 0); sheet.circle(*P(0, 0), r * 0.35, layer)
    elif kind == "exit":                        # exit sign: box with the escape arrow
        box(2 * r, 0.8 * r); L(-1.2 * r, 0, 1.2 * r, 0); L(0.6 * r, 0.5 * r, 1.2 * r, 0); L(0.6 * r, -0.5 * r, 1.2 * r, 0)
    elif kind == "speaker":                     # loudspeaker
        sheet.polyline([P(-0.5 * r, -0.5 * r), P(0, -0.5 * r), P(0, 0.5 * r), P(-0.5 * r, 0.5 * r)], layer)
        sheet.polyline([P(0, -0.5 * r), P(0.9 * r, -r), P(0.9 * r, r), P(0, 0.5 * r)], layer)
    elif kind == "pump":                        # pump: circle with the delivery arrow
        sheet.circle(x, y, r, layer); L(-r * 0.7, -r * 0.7, r, 0); L(-r * 0.7, r * 0.7, r, 0)
    elif kind == "floor_drain":                 # floor gully: square grate with bars
        box(r, r)
        for k in (-0.5, 0.0, 0.5):
            L(k * r, -r, k * r, r)
    elif kind == "cleanout":                    # cleaning eye: circle with the plug cross
        sheet.circle(x, y, r * 0.8, layer); L(-r * 0.55, -r * 0.55, r * 0.55, r * 0.55); L(-r * 0.55, r * 0.55, r * 0.55, -r * 0.55)
    elif kind == "valve":                       # gate valve: bow-tie with the stem
        sheet.polyline([P(-r, -0.7 * r), P(r, 0.7 * r), P(r, -0.7 * r), P(-r, 0.7 * r)], layer); L(0, 0, 0, r)
    elif kind == "meter":                       # water meter
        sheet.circle(x, y, r, layer)
        L(-0.5 * r, -0.4 * r, -0.5 * r, 0.4 * r); L(-0.5 * r, 0.4 * r, 0, 0); L(0, 0, 0.5 * r, 0.4 * r); L(0.5 * r, 0.4 * r, 0.5 * r, -0.4 * r)
    elif kind == "manhole":                     # inspection chamber: frame, cover with lifting keys
        box(2 * r, 2 * r); box(1.6 * r, 1.6 * r); L(-1.6 * r, -1.6 * r, 1.6 * r, 1.6 * r)
        sheet.circle(*P(-r, r), r * 0.2, layer); sheet.circle(*P(r, -r), r * 0.2, layer)
    elif kind == "water_heater":                # storage water heater: cylinder with the HW draw-off
        sheet.circle(x, y, 1.3 * r, layer); sheet.circle(x, y, 0.9 * r, layer); L(0, 0.9 * r, 0, 1.6 * r)
    elif kind == "smoke":                       # optical smoke detector: head with the sensing chamber
        sheet.circle(x, y, r, layer); sheet.circle(x, y, 0.35 * r, layer)
        for a in (30, 150, 270):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            L(0.5 * r * ca, 0.5 * r * sa, 0.85 * r * ca, 0.85 * r * sa)
    elif kind == "heat":                        # heat detector: head with the fixed-temperature element
        sheet.circle(x, y, r, layer); box(0.5 * r, 0.5 * r); L(-0.5 * r, -0.5 * r, 0.5 * r, 0.5 * r)
    elif kind == "call_point":                  # manual call point: box with the break-glass inner panel
        box(r, r); box(0.55 * r, 0.55 * r); L(-0.55 * r, -0.55 * r, 0.55 * r, 0.55 * r)
    elif kind == "sounder":                     # sounder / strobe: body and horn
        sheet.circle(x, y, 0.6 * r, layer); sheet.polyline([P(0.6 * r, -0.4 * r), P(1.3 * r, -0.9 * r), P(1.3 * r, 0.9 * r), P(0.6 * r, 0.4 * r)], layer)
    elif kind == "fire_panel":                  # fire alarm control panel
        box(1.6 * r, r); L(-1.6 * r, -r, 1.6 * r, r); L(-1.6 * r, r, 1.6 * r, -r)
    elif kind == "extinguisher":                # portable extinguisher: cylinder, valve, hose
        sheet.polyline([P(-0.4 * r, -r), P(0.4 * r, -r), P(0.4 * r, 0.6 * r), P(-0.4 * r, 0.6 * r)], layer)
        sheet.circle(*P(0, 0.8 * r), 0.2 * r, layer); L(0.2 * r, 0.8 * r, 0.8 * r, 0.3 * r)
    elif kind == "hose_reel":                   # hose reel: drum and the hose off it
        sheet.circle(x, y, r, layer); sheet.circle(x, y, 0.55 * r, layer); L(0, -r, 1.4 * r, -r)
    elif kind == "camera":                      # CCTV camera: body and lens towards `face`
        sheet.polyline([P(-0.5 * r, -0.4 * r), P(0.5 * r, -0.4 * r), P(0.5 * r, 0.6 * r), P(-0.5 * r, 0.6 * r)], layer)
        sheet.polyline([P(-0.3 * r, 0.6 * r), P(0.3 * r, 0.6 * r), P(0.55 * r, 1.2 * r), P(-0.55 * r, 1.2 * r)], layer)
        L(0, -0.4 * r, 0, -0.9 * r)
    elif kind == "exhaust_fan":                 # ceiling extract fan: grille and three blades
        box(r, r); sheet.circle(x, y, 0.8 * r, layer)
        for a in (90, 210, 330):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            sheet.polyline([P(0, 0), P(0.7 * r * ca - 0.2 * r * sa, 0.7 * r * sa + 0.2 * r * ca), P(0.7 * r * ca, 0.7 * r * sa)], layer, closed=False)
    elif kind == "cassette":                    # 4-way ceiling cassette: panel, four discharge slots, return grille
        box(2.2 * r, 2.2 * r)
        for a, b_, c_, d_ in ((-1.6, 1.8, 1.6, 1.4), (-1.6, -1.8, 1.6, -1.4), (-1.8, -1.6, -1.4, 1.6), (1.4, -1.6, 1.8, 1.6)):
            sheet.polyline([P(a * r, b_ * r), P(c_ * r, b_ * r), P(c_ * r, d_ * r), P(a * r, d_ * r)], layer)
        box(0.9 * r, 0.9 * r)
        for k in (-0.45, 0.0, 0.45):
            L(-0.9 * r, k * r, 0.9 * r, k * r)
    elif kind == "linear_diffuser":             # linear slot diffuser
        box(2.4 * r, 0.35 * r); L(-2.4 * r, 0, 2.4 * r, 0)
    elif kind == "return_grille":               # return air grille: frame and blades
        box(1.2 * r, 0.8 * r)
        for k in (-0.4, 0.0, 0.4):
            L(-1.2 * r, k * r, 1.2 * r, k * r)
    elif kind == "sprinkler":                   # pendent sprinkler head: frame, deflector, bulb
        sheet.circle(x, y, r, layer); sheet.circle(x, y, 0.3 * r, layer)
        for a in (45, 135, 225, 315):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            L(0.3 * r * ca, 0.3 * r * sa, r * ca, r * sa)
    elif kind == "sprinkler_dry":               # dry pendent head (cold rooms): head in a square
        box(r, r); sheet.circle(x, y, 0.7 * r, layer); L(-0.7 * r, 0, 0.7 * r, 0); L(0, -0.7 * r, 0, 0.7 * r)
    elif kind == "alarm_valve":                 # installation control valve set: body, clapper, alarm port
        sheet.polyline([P(0, -r), P(r, 0), P(0, r), P(-r, 0)], layer); L(-r, 0, r, 0); sheet.circle(*P(1.4 * r, 0), 0.35 * r, layer)
    elif kind == "fd_inlet":                    # fire brigade inlet: twin couplings on a breeching piece
        sheet.circle(*P(-0.5 * r, 0.6 * r), 0.4 * r, layer); sheet.circle(*P(0.5 * r, 0.6 * r), 0.4 * r, layer)
        L(-0.5 * r, 0.2 * r, 0, -0.4 * r); L(0.5 * r, 0.2 * r, 0, -0.4 * r); L(0, -0.4 * r, 0, -r)
    elif kind == "roof_outlet":                 # roof rainwater outlet: domed grating
        sheet.circle(x, y, r, layer); sheet.circle(x, y, 0.6 * r, layer); L(-0.6 * r, 0, 0.6 * r, 0); L(0, -0.6 * r, 0, 0.6 * r)
    elif kind == "odu":                         # outdoor condensing unit: casing, fan guard, coil face
        box(1.27 * r, r); sheet.circle(*P(-0.25 * r, 0), 0.75 * r, layer); sheet.circle(*P(-0.25 * r, 0), 0.2 * r, layer)
        for k in (0.75, 0.95, 1.15):
            L(k * r, -0.8 * r, k * r, 0.8 * r)
    else:
        raise ValueError(f"no service symbol {kind!r}")


DRAW = {
    "bed": (bed, FURN), "side-table": (side_table, FURN), "wardrobe": (wardrobe, FURN),
    "sofa": (sofa, FURN), "armchair": (armchair, FURN), "chair": (dining_chair, FURN), "office-chair": (office_chair, FURN), "task-chair": (task_chair, FURN),
    "daybed": (daybed, FURN), "planter-tree": (planter_tree, "A-PLNT"),
    "table": (table, FURN), "coffee-table": (coffee_table, FURN), "tv-unit": (tv_unit, FURN), "rug": (rug, FURN),
    "desk": (desk, FURN), "workstation": (workstation, FURN),
    "sink": (sink, FIXT), "hob": (hob, FIXT), "range": (cooking_range, FIXT), "fridge": (fridge, FIXT),
    "wc": (wc, FIXT), "basin": (basin, FIXT), "urinal": (urinal, FIXT), "cubicle": (cubicle, "A-WALL"), "shower": (shower, FIXT), "bathtub": (bathtub, FIXT),
    "fryer": (fryer, FIXT), "chargrill": (chargrill, FIXT), "griddle": (griddle, FIXT), "bain-marie": (bain_marie, FIXT),
    "sink1": (lambda pen: sink_bowls(pen, 1), FIXT), "sink2": (lambda pen: sink_bowls(pen, 2), FIXT),
    "sink3": (lambda pen: sink_bowls(pen, 3, drainer=False), FIXT), "dish-table": (dish_table, FIXT),
    "dish-table-soiled": (lambda pen: dish_table(pen, True), FIXT), "dishwasher-hood": (hood_dishwasher, FIXT),
    "heated-pass": (heated_pass, FIXT), "shelving": (shelving, FIXT), "prep-table": (prep_table, FIXT),
    "island-fridge": (island_fridge, FIXT), "bar-counter": (bar_counter, FURN), "back-bar": (back_bar, FIXT),
    "hand-basin": (hand_basin, FIXT),
    "car": (car, "A-ANNO"), "lift": (lift, "A-ANNO"), "ahu": (ahu, "M-HVAC-EQPM"),
}


def draw(sheet: Any, kind: str, q: Rect, back: str = "N", layer: str | None = None, **kw: Any) -> bool:
    """Draw the library block for `kind` in footprint `q`, backing onto wall `back`. False when there is none."""
    fn = DRAW.get(kind)
    if fn is None or q.w < 60 or q.h < 60:
        return False
    pen = Pen(sheet, q, back, layer or fn[1])
    if cadlib.draw_plan(pen, kind):  # a real CAD block (the owner's library, else AutoCAD's DesignCenter), where it is here
        return True
    fn[0](pen, **kw)
    return True


def insert(sheet: Any, kind: str, q: Rect, back: str = "N", layer: str | None = None, name: str | None = None, **kw: Any) -> bool:
    """Place the library item `kind` as one AutoCAD block reference (INSERT) - never loose lines."""
    from archcad.drawing import _as_block
    done: list[bool] = []
    _as_block(sheet, name or kind, q.x0, q.y0, lambda: done.append(draw(sheet, kind, q, back, layer, **kw)))
    return bool(done and done[0])


def insert_point(sheet: Any, kind: str, x: float, y: float, layer: str, size_mm: float = 2.2, face: float = 90.0) -> None:
    """A services symbol (socket, isolator, DB, drain, valve ...) as one block reference at (x, y)."""
    from archcad.drawing import _as_block
    _as_block(sheet, f"{kind}-{int(face) % 360}", x, y, lambda: service_point(sheet, kind, x, y, layer, size_mm, face))
