"""Suspended-ceiling construction details, drawn in real mm (origin per detail, z up).

The build-ups follow the owner's 28 reference details (A:\\AUTO CAD\\reference_details\\ceiling\\CEILING_DETAIL_SPEC.md):
M8 anchor, 8 dia HDG full-thread rod @ <= 1200, V-type main carrier @ <= 1200, C50x20 light steel @ <= 400,
12 MgO + 9.5 paper-faced gypsum, putty + latex paint. Callouts sit in one column, in build-up order (top down),
with leaders to the part, and dimension chains along the bottom and the side, as in the references.

Each detail function draws at (ox, oy) on any Sheet and returns its model bounds (x0, y0, x1, y1).
`details_sheet` lays out up to four of them on one A3 sheet at 1:10.
"""
from __future__ import annotations

import math

from archcad.drawing import Sheet

FRAME = "A-CEIL-FRM"
BOARD = "A-CEIL"
LDR = "A-ANNO-LDR"
GYP, MGO, C50H, MAINH = 9.5, 12.0, 20.0, 12.0


class _D:
    """Drawing helper in detail mm, offset to (ox, oy)."""

    def __init__(self, s: Sheet, ox: float, oy: float):
        self.s, self.ox, self.oy = s, ox, oy
        self.notes: list[tuple[float, float, str]] = []

    def P(self, x, z):
        return (self.ox + x, self.oy + z)

    def ln(self, x0, z0, x1, z1, layer=BOARD):
        self.s.line(*self.P(x0, z0), *self.P(x1, z1), layer)

    def rc(self, x0, z0, x1, z1, layer=BOARD):
        self.s.polyline([self.P(x0, z0), self.P(x1, z0), self.P(x1, z1), self.P(x0, z1)], layer)

    def pl(self, pts, layer=BOARD, closed=False):
        self.s.polyline([self.P(x, z) for x, z in pts], layer, closed)

    def hatch(self, x0, z0, x1, z1, sp, layer="A-CONC-PATT"):
        c = z0 - x1
        while c < z1 - x0:
            xa, xb = max(x0, z0 - c), min(x1, z1 - c)
            if xb - xa > 1:
                self.ln(xa, xa + c, xb, xb + c, layer)
            c += sp

    def brk_v(self, x, z0, z1, layer="A-DETL"):          # break line across a vertical member's end (horizontal cut)
        m = (z0 + z1) / 2
        self.pl([(x, z0), (x, m - 15), (x + 12, m - 5), (x - 12, m + 5), (x, m + 15), (x, z1)], layer)

    def brk_h(self, z, x0, x1, layer="A-DETL"):
        m = (x0 + x1) / 2
        self.pl([(x0, z), (m - 15, z), (m - 5, z + 12), (m + 5, z - 12), (m + 15, z), (x1, z)], layer)

    def slab(self, x0, x1, z0, t=150):
        self.rc(x0, z0, x1, z0 + t, "A-SECT")
        self.hatch(x0, z0, x1, z0 + t, 40)

    def boards(self, x0, x1, z, layers=(GYP, MGO)):
        """Board build-up on top of soffit z: gypsum first (exposed), then MgO. Returns the top."""
        for t in layers:
            self.rc(x0, z, x1, z + t)
            z += t
        return z

    def c50(self, x, z):                                     # C50x20 secondary, in section (open to the side)
        self.pl([(x + 25, z + 20), (x - 25, z + 20), (x - 25, z), (x + 25, z)], FRAME)

    def carrier(self, x, z):                                 # V-type main carrier with its hanger clip
        self.rc(x - 19, z, x + 19, z + MAINH, FRAME)
        self.pl([(x - 6, z + MAINH), (x, z + MAINH + 14), (x + 6, z + MAINH)], FRAME)
        return z + MAINH + 14

    def rod(self, x, z0, z1, anchor=True):                   # 8 dia full-thread rod, M8 anchor in the slab soffit
        self.ln(x - 4, z0, x - 4, z1, FRAME); self.ln(x + 4, z0, x + 4, z1, FRAME)
        if anchor:
            self.rc(x - 7, z1, x + 7, z1 + 55, FRAME)
        self.rc(x - 9, z0, x + 9, z0 + 8, FRAME)             # nut + washer at the clip

    def led(self, x, z, to):                                 # LED strip + aluminium profile, light wash (dashed)
        self.rc(x - 8, z, x + 8, z + 10, "E-LITE")
        for tx, tz in to:
            self.s.dashed(*self.P(x, z + 10), *self.P(tx, tz), "E-LITE", 2, 1.5)

    def dim(self, axis, pts, at, side=1, fmt=None):
        """Dimension chain along x (at = z) or z (at = x), with ticks and mm text."""
        s, k = self.s, self.s.scale
        pts = sorted(pts)
        for p in pts:
            a = self.P(p, at) if axis == "x" else self.P(at, p)
            s.line(a[0] - 1.0 * k, a[1] - 1.0 * k, a[0] + 1.0 * k, a[1] + 1.0 * k, "A-DIMS")
            if axis == "x":
                s.line(a[0], a[1] - 1.5 * k, a[0], a[1] + 1.5 * k, "A-DIMS")
            else:
                s.line(a[0] - 1.5 * k, a[1], a[0] + 1.5 * k, a[1], "A-DIMS")
        a, b = (self.P(pts[0], at), self.P(pts[-1], at)) if axis == "x" else (self.P(at, pts[0]), self.P(at, pts[-1]))
        s.line(*a, *b, "A-DIMS")
        n = len(pts) - 1
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            t = fmt(q - p) if fmt else f"{q - p:g}"
            tw = 1.15 * len(t) * 1.8 * k
            if q - p < tw + 1.0 * k:                              # short run: text outside the chain end, else across
                if i == 0:
                    c = p - 1.5 * k - tw / 2
                elif i == n - 1:
                    c = q + 1.5 * k + tw / 2
                else:
                    c = (p + q) / 2
                    side = -side
                if axis == "x":
                    x, y = self.P(c, at)
                    s.text(x, y + 0.6 * k * side - (2.2 * k if side < 0 else 0), t, 1.8, "A-DIMS", "center")
                else:
                    x, y = self.P(at, c)
                    s.text(x - 0.6 * k * (1 if side > 0 else -3.5), y, t, 1.8, "A-DIMS", "center", 90)
                continue
            if axis == "x":
                x, y = self.P((p + q) / 2, at)
                s.text(x, y + 0.6 * k * side - (2.2 * k if side < 0 else 0), t, 1.8, "A-DIMS", "center")
            else:
                x, y = self.P(at, (p + q) / 2)
                s.text(x - 0.6 * k, y, t, 1.8, "A-DIMS", "center", 90)

    def note(self, x, z, t):
        self.notes.append((x, z, t))

    def callouts(self, xt, ztop, pitch=None):
        """Notes in one column at xt, top down in the order of their targets' height; leaders to the parts."""
        s, k = self.s, self.s.scale
        pitch = pitch or 3.4 * k
        h = 1.8 * k
        bus = xt - 4 * k                                   # leaders run level from the part to here, then step to the text
        items = sorted(self.notes, key=lambda n: (-n[1], n[0]))
        ty = ztop + pitch
        for x, z, t in items:
            ty = min(z - 0.35 * h, ty - pitch)              # text at its part's height where the stack allows
            s.text(*self.P(xt, ty), t, 1.8, "A-ANNO")
            s.polyline([self.P(x, z), self.P(bus, z), self.P(xt - 0.8 * k, ty + 0.35 * h)], LDR, closed=False)
            s.circle(*self.P(x, z), 0.45 * k, LDR)
        return ty

    def title(self, x, z, n, text, scale_txt):
        s, k = self.s, self.s.scale
        cx, cy = self.P(x + 5 * k, z)
        s.circle(cx, cy, 5 * k, "A-ANNO-SYMB")
        s.line(cx - 5 * k, cy, cx + 5 * k, cy, "A-ANNO-SYMB")
        s.text(cx, cy + 1.2 * k, str(n), 3.0, "A-ANNO-SYMB", "center")
        s.text(cx, cy - 3.8 * k, "A-17", 1.8, "A-ANNO-SYMB", "center")
        s.text(cx + 7 * k, cy + 0.5 * k, text, 3.0, "A-ANNO")
        s.text(cx + 7 * k, cy - 3.8 * k, scale_txt, 2.0, "A-ANNO")
        s.line(cx + 7 * k, cy - 0.6 * k, cx + 7 * k + len(text) * 2.9 * k, cy - 0.6 * k, "A-ANNO")


def cove_at_wall(s: Sheet, ox: float, oy: float, band=350.0, pocket=150.0, step=260.0, gap=10.0):
    """1: perimeter LED cove - dropped band off the wall (10 x 5 shadow gap), upstand lip, pocket, main ceiling."""
    d = _D(s, ox, oy)
    SL = step + 200                                      # slab soffit shown 200 over the main ceiling (plenum broken)
    d.rc(-230, -100, 0, SL + 150, "A-SECT"); d.hatch(-230, -100, 0, SL + 150, 45, "A-WALL-PATT")
    d.brk_h(-100, -230, 0)
    d.slab(0, band + pocket + 330, SL)
    d.brk_v(band + pocket + 330, step, SL + 150)
    # wall angle + shadow gap
    d.pl([(0, 25), (0, 0), (25, 0)], FRAME)
    # band: soffit, face/lip, pocket floor
    top = d.boards(gap, band, 0)
    d.rc(band - GYP - MGO, top, band, 160)                    # lip: 12 MgO + 9.5 gypsum, corner bead on the nosing
    d.pl([(band - 6, 166), (band + 6, 166), (band + 6, 154)], FRAME)
    d.rc(gap + 20, 100, band - GYP - MGO, 100 + MGO)        # pocket floor 12 MgO on C50
    for x in (80, 220):
        d.c50(x, top); d.c50(x, 100 + MGO)
    d.rc(gap + 20, top, gap + 40, 100, FRAME)                # C50 stud at the back of the band
    d.rod(170, 100 + MGO + C50H, SL)
    d.led(band - 60, 100 + MGO, [(band + pocket + 20, step), (band + pocket + 330, step)])
    # main ceiling
    x0 = band + pocket
    t2 = d.boards(x0, x0 + 330, step)
    d.pl([(x0 - 6, step + 6), (x0 - 6, step - 6), (x0 + 6, step - 6)], FRAME)
    d.c50(x0 + 60, t2); d.c50(x0 + 250, t2)
    zc = d.carrier(x0 + 160, t2 + C50H)
    d.rod(x0 + 160, zc, SL)
    for x, z, t in ((200, SL + 75, "RCC SLAB 150"), (x0 + 160, SL + 30, "M8 EXPANSION ANCHOR"),
                    (x0 + 156, (zc + SL) / 2, "8 DIA HDG FULL-THREAD ROD @ <= 1200"),
                    (x0 + 175, t2 + C50H + 6, "V-TYPE MAIN CARRIER @ <= 1200"), (x0 + 270, t2 + 10, "C50 x 20 LIGHT STEEL @ <= 400"),
                    (x0 + 300, step + GYP + 6, "12 MgO BOARD"), (x0 + 310, step + 4, "9.5 PAPER-FACED GYPSUM + PUTTY + LATEX (PT-01)"),
                    (band - 3, 150, "12 MgO LIP + CORNER BEAD"), (band - 60, 105 + MGO, "CONCEALED LED STRIP 3000K IN ALU PROFILE"),
                    (gap / 2, 3, "10 x 5 SHADOW GAP + WALL ANGLE @ 300"), (-115, -50, "230 BRICK WALL, PLASTER")):
        d.note(x, z, t)
    d.dim("x", [0, gap, band, band + pocket], -60, -1)
    d.dim("y", [0, 100, 160, step], -300)
    d.title(-330, -270, 1, "PERIMETER LED COVE AT WALL", "SCALE 1:10 (DIMENSIONS mm)")
    d.callouts(band + pocket + 420, SL + 150)
    return (ox - 340, oy - 380, ox + band + pocket + 1000, oy + SL + 160)


def void_bullnose(s: Sheet, ox: float, oy: float, r=300.0, groove=10.0):
    """2: R300 radius edge at a ceiling void - 20 GRG bullnose, 10 x 5 groove, void lining up to the curb."""
    d = _D(s, ox, oy)
    top = 500.0
    t = d.boards(-700, -r - groove, 0)
    for x in (-640, -480):
        d.c50(x, t)
    zc = d.carrier(-560, t + C50H)
    d.rod(-560, zc, top, anchor=False); d.brk_h(top, -580, -540, FRAME)
    # GRG bullnose: outer face radius r about (-r, r), 20 thick
    for rr in (r, r - 20):
        d.pl([(-r + rr * math.cos(math.radians(a)), r - rr * math.sin(math.radians(a))) for a in range(90, -1, -6)])
    d.ln(-r, 0, -r, 20); d.ln(0, r, -20, r)
    # steel angle carrying the GRG, hung from a rod
    d.pl([(-r - 20, 120), (-r + 30, 120), (-r + 30, 125), (-r - 15, 125), (-r - 15, 170), (-r - 20, 170)], FRAME, True)
    d.rod(-r + 5, 125, top, anchor=False); d.brk_h(top, -r - 15, -r + 25, FRAME)
    # void lining: C50 stud + 2 x 9.5 gypsum up to the skylight curb
    d.rc(-20 - 2 * GYP, r, -20, top); d.ln(-20 - GYP, r, -20 - GYP, top)
    d.rc(-20 - 2 * GYP - 50, r, -20 - 2 * GYP, top, FRAME)
    d.brk_h(top, -100, 10)
    # radius dimension
    cx, cz = -r, r
    a = math.radians(-45)
    d.ln(cx, cz, cx + r * math.cos(a), cz + r * math.sin(a), "A-DIMS")
    s.text(*d.P(cx + 0.45 * r * math.cos(a) + 10, cz + 0.45 * r * math.sin(a)), f"R{r:g}", 1.8, "A-DIMS")
    for x, z, tx in ((-560, (zc + top) / 2, "8 DIA HDG FULL-THREAD ROD @ <= 1200"), (-545, t + C50H + 6, "V-TYPE MAIN CARRIER @ <= 1200"),
                     (-460, t + 10, "C50 x 20 LIGHT STEEL @ <= 400"), (-650, GYP + 6, "12 MgO + 9.5 GYPSUM, PUTTY + LATEX (PT-01)"),
                     (-r - groove / 2, 3, "10 x 5 SHADOW GROOVE"), (-r + 25, 122, "L50 x 5 HDG ANGLE + M8 BOLTS @ 600"),
                     (-r + r * math.cos(math.radians(60)) * 0.97, r - r * math.sin(math.radians(60)) * 0.97, "20 GRG BULLNOSE R300, FACTORY MADE"),
                     (-20 - GYP, 420, "2 x 9.5 GYPSUM ON C50 STUD @ 400 TO SKYLIGHT CURB")):
        d.note(x, z, tx)
    d.dim("x", [-700, -r - groove, -r, 0], -60, -1)
    d.title(-720, -270, 2, "R300 EDGE AT ATRIUM VOID", "SCALE 1:10 (DIMENSIONS mm)")
    d.callouts(140, top)
    return (ox - 730, oy - 380, ox + 140 + 620, oy + top + 20)


def slat_raft(s: Sheet, ox: float, oy: float, drop=3500.0):
    """3: bar bulkhead - timber slat raft hung from the main ceiling; drop > 1250 so the hangers are braced SHS."""
    d = _D(s, ox, oy)
    zt = 480.0                                           # main ceiling soffit as drawn (true drop broken)
    d.boards(-60, 760, zt)
    d.brk_v(-60, zt - 20, zt + 40); d.brk_v(760, zt - 20, zt + 40)
    for x in (100, 600):                                 # SHS 40x40 drops, base plates, diagonal brace
        d.rc(x - 20, 120, x + 20, zt, FRAME)
        d.rc(x - 40, zt - 6, x + 40, zt, FRAME)
        d.brk_h(300, x - 30, x + 30, FRAME)
    d.ln(120, 180, 580, 500, FRAME)
    d.rc(-40, 100, 740, 120, FRAME)                        # C50 raft frame
    d.rc(-40, 82, 740, 100)                              # 18 ply base
    for x in range(-30, 735, 60):                         # 40 x 20 slats @ 60
        d.rc(x, 42, x + 20, 82, "A-ELEV-PATT")
    d.rc(330, 0, 370, 42, "E-LITE"); d.ln(350, 0, 350, -80, "E-LITE")   # pendant drop
    for x, z, t in ((300, zt + 15, "DINING CEILING +20'-6\" (DETAIL 1 BUILD-UP)"), (100, 390, "SHS 40 x 40 HANGER, BASE PLATE + M8 TO RCC"),
                    (350, 340, "DIAGONAL BRACE, DROP > 1250"), (600, 110, "C50 RAFT FRAME"), (650, 91, "18 PLY BASE, FIRE-RETARDANT"),
                    (690, 60, "40 x 20 TEAK SLATS @ 60, 20 GAP"), (350, -40, "PENDANT DROP, SHADE AT 6'-6\" (A-08)")):
        d.note(x, z, t)
    d.dim("y", [42, 120], -150)
    d.title(-170, -270, 3, "BAR BULKHEAD SLAT RAFT +9'-0\"", "SCALE 1:10 (DIMENSIONS mm)")
    d.callouts(860, zt + 40)
    return (ox - 190, oy - 380, ox + 860 + 620, oy + zt + 60)


def curtain_pocket(s: Sheet, ox: float, oy: float, width=200.0, depth=250.0):
    """4: blind / curtain pocket at a window head - 18 MgO pocket wall, track, LED wash, driver in an access box."""
    d = _D(s, ox, oy)
    SL = depth + 200
    d.rc(-230, -150, 0, SL + 150, "A-SECT"); d.hatch(-230, -150, 0, SL + 150, 45, "A-WALL-PATT")
    d.rc(-230, -250, 0, -150, "A-GLAZ"); d.ln(-115, -250, -115, -150, "A-GLAZ")   # window head + frame below
    d.brk_h(-250, -230, 0)
    d.slab(0, 700, SL); d.brk_v(700, 0, SL + 150)
    d.rc(width, 0, width + 18, depth)                      # 18 MgO pocket wall
    d.rc(width + 18, depth - 18, width + 68, depth, FRAME)
    d.rc(0, depth, width + 18, depth + 12)                 # pocket top plate
    d.rc(20, depth - 30, 65, depth, FRAME)                 # track
    d.ln(50, depth - 30, 50, -240, "A-FURN"); d.ln(35, depth - 30, 35, -240, "A-FURN")   # blind / curtain
    t = d.boards(width + 18, 700, 0)
    d.c50(320, t); d.c50(560, t)
    zc = d.carrier(440, t + C50H)
    d.rod(440, zc, SL); d.rod(width + 43, depth, SL)
    d.led(width - 20, 6, [(20, depth - 40), (0, -150)])
    d.rc(380, t + 60, 520, t + 110, "E-LITE")              # driver box over an access panel
    for x, z, tx in ((300, SL + 75, "RCC SLAB 150"), (440, (zc + SL) / 2, "8 DIA HDG FULL-THREAD ROD @ <= 1200"),
                     (width + 9, 160, "18 MgO POCKET WALL + 9.5 GYPSUM"), (42, depth - 15, "CURTAIN / BLIND TRACK"),
                     (450, t + 85, "LED DRIVER, ACCESS PANEL BELOW"), (width - 20, 12, "LINEAR LED WASH ON THE CURTAIN"),
                     (600, 5, "12 MgO + 9.5 GYPSUM ON C50 x 20 @ 400"), (-115, -200, "RIBBON WINDOW HEAD +19'-0\" (A-07)")):
        d.note(x, z, tx)
    d.dim("x", [0, width], -60, -1)
    d.dim("y", [0, depth], -290)
    d.title(-250, -330, 4, "CURTAIN POCKET AT RIBBON WINDOW", "SCALE 1:10 (DIMENSIONS mm)")
    d.callouts(820, SL + 150)
    return (ox - 260, oy - 460, ox + 820 + 620, oy + SL + 160)


DETAILS = (cove_at_wall, void_bullnose, slat_raft, curtain_pocket)
