"""Roadmap: construction details, drawn from the same numbers the model is built with.

    detail_sheets(name="Residence", roof=None, stair=None, floors=1) -> [svg text, svg text]: D-01 (wall section, floor,
        bathroom) and D-02 (stair; the eaves when roof is a roofs.plan() dict; the intermediate floor when floors > 1),
        each with a title block; stair: a stairs build info dict
    Text is sized for A3: the sheets print to A3 landscape (pdf_export) with notes at 2.5 mm or more.

Every dimension on a detail is a constant the builder uses (rect_plan EXT / INT, cad_house plaster, slab, floor finish,
plinth, chajja, parapet, screed, stair tread, nosing, waist, handrail), so the drawings and the SketchUp model agree.
Where the model does not build a layer (a footing, a waterproofing membrane, a wet room's sunken slab), the detail
draws the common Indian practice and says "typical" on it: those layers are not in the model and are for the
structural or services engineer to confirm. Visual drawings, not a structural design.
"""

import html

from .plan_edit import INK, LINE
from .rect_plan import EXT, INT

PLASTER_EXT, PLASTER_IN = 18, 12      # cad_house: external sand-faced render, internal plaster incl. putty
SLAB, FIN = 200, 12                    # cad_house build(): slab_mm, floor finish
STOREY = 3000                          # floor to floor, FFL to FFL (elevations.STOREY; cad_house 2800 wall + 200 slab)
WALL_H = STOREY - SLAB - 38 - FIN      # the clear height under the slab once the 38 bed and the tile sit on it
PLINTH, PROUD = 450, 50               # cad_house: the plinth band and how far it stands proud of the render
CHAJJA_OUT, CHAJJA_T, HEAD = 600, 100, 2100
PARAPET_T, PARAPET_H, COPING = 115, 1000, 50  # cad_house: 1000 high (NBC guard height, open terrace)
SCREED_LOW = 40                       # roof screed at its low edge, rising 1:100
TREAD, NOSING, WAIST = 30, 25, 150    # stairs.py
SILL = 900
TXT, SUB, HEADS = 9.2, 9, 12            # px: notes / levels / dims, subtitles, titles; a sheet ~1520 px wide fits A3 at 0.28 mm/px: 9 px = 2.5 mm
WRAP, PITCH = 54, 11.2                  # callout characters a line, and its line pitch (px)
CW = 290                                # the callout column beside a detail (px)

HATCH = {  # pattern id -> svg pattern body (drawn in sheet px)
    "brick": '<path d="M0,6 L6,0" stroke="#8a5a3c" stroke-width="0.5"/>',
    "rcc": '<circle cx="1.5" cy="1.5" r="0.45" fill="#6e6a64"/><path d="M4,4 l1.2,-2 l1.2,2 z" fill="none" stroke="#6e6a64" stroke-width="0.35"/>',
    "plaster": '<circle cx="1" cy="1" r="0.3" fill="#9a948b"/>',
    "screed": '<circle cx="2" cy="2" r="0.35" fill="#8f8a82"/><circle cx="5" cy="4.5" r="0.35" fill="#8f8a82"/>',
    "soil": '<path d="M0,6 L6,0 M-1,1 L1,-1 M5,7 L7,5" stroke="#9c8a6e" stroke-width="0.45"/>',
    "tile": '<path d="M0,3 L6,3" stroke="#7d8a92" stroke-width="0.4"/>',
    "timber": '<path d="M0,2 Q3,0 6,2 M0,5 Q3,3 6,5" stroke="#a07a52" stroke-width="0.4" fill="none"/>',
    "membrane": '<path d="M0,3 L6,3" stroke="#2f5d8a" stroke-width="1"/>',
}
FILL = {"brick": "#e9d6c4", "rcc": "#d9d6d0", "plaster": "#f2eee6", "screed": "#e6e2da", "soil": "#efe6d4", "tile": "#e3e8ea",
        "timber": "#e8d4b8", "membrane": "#d8e4ef"}


def _defs():
    return "<defs>" + "".join(f'<pattern id="h-{k}" width="6" height="6" patternUnits="userSpaceOnUse">'
                              f'<rect width="6" height="6" fill="{FILL[k]}"/>{v}</pattern>' for k, v in HATCH.items()) + "</defs>"


class _Det:
    """One detail: drawing in mm (x right, z up) on its own origin, scaled s px per mm, with callouts on the right."""

    def __init__(self, ox, oy, s, w_mm, h_mm, title, scale_label):
        self.ox, self.oy, self.s, self.g = ox, oy, s, []
        self.w_mm, self.h_mm, self.title, self.scale_label = w_mm, h_mm, title, scale_label
        self.notes = []

    def X(self, x):
        return self.ox + x * self.s

    def Y(self, z):
        return self.oy + (self.h_mm - z) * self.s

    def rect(self, x0, z0, x1, z1, mat, lw=0.6):
        self.g.append(f'<rect x="{self.X(x0):.1f}" y="{self.Y(z1):.1f}" width="{(x1 - x0) * self.s:.1f}" height="{(z1 - z0) * self.s:.1f}" '
                      f'fill="url(#h-{mat})" stroke="{INK}" stroke-width="{lw}"/>')

    def poly(self, pts, mat, lw=0.6):
        self.g.append('<polygon points="' + " ".join(f"{self.X(x):.1f},{self.Y(z):.1f}" for x, z in pts) +
                      f'" fill="url(#h-{mat})" stroke="{INK}" stroke-width="{lw}"/>')

    def line(self, x0, z0, x1, z1, lw=0.5, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.g.append(f'<line x1="{self.X(x0):.1f}" y1="{self.Y(z0):.1f}" x2="{self.X(x1):.1f}" y2="{self.Y(z1):.1f}" stroke="{INK}" stroke-width="{lw}"{d}/>')

    def note(self, x, z, text):
        """A callout: a leader from the point (x, z) to its text beside the drawing (laid out in svg(), top to bottom
        in the order of the points' heights, so no two leaders cross)."""
        self.notes.append((x, z, text))

    def _lay(self):
        """The callouts top to bottom in the order of their points' heights: [(x, z, lines, y of the first line)]. Each
        sits at its point's height or below the one above; a column too tall for the drawing starts at its top."""
        import textwrap
        rows = sorted(self.notes, key=lambda n: self.Y(n[1]))
        out, last = [], self.oy - 99
        for x, z, text in rows:
            lines = textwrap.wrap(text, WRAP) or [""]
            y = max(self.Y(z) + 3, last)
            out.append([x, z, lines, y])
            last = y + len(lines) * PITCH + 2
        over = last - (self.oy + self.h_mm * self.s)
        if over > 0 and out:  # shift up as far as the top of the drawing, then let it run below
            up = min(over, out[0][3] - (self.oy + TXT))
            for r in out:
                r[3] -= max(up, 0)
        return out

    def extent(self):
        """The detail's height on the sheet: the drawing or its callouts, whichever is taller, plus the title."""
        lay = self._lay()
        bottom = max([self.oy + self.h_mm * self.s] + [y + (len(ls) - 1) * PITCH for _, _, ls, y in lay])
        return bottom - self.oy + 48

    def _callouts(self):
        tx = self.ox + self.w_mm * self.s + 26
        out = []
        for x, z, lines, ty in self._lay():
            out.append(f'<circle cx="{self.X(x):.1f}" cy="{self.Y(z):.1f}" r="1.3" fill="{INK}"/>'
                       f'<polyline points="{self.X(x):.1f},{self.Y(z):.1f} {tx - 10:.1f},{ty - 3:.1f} {tx - 3:.1f},{ty - 3:.1f}" fill="none" stroke="{INK}" stroke-width="0.4"/>')
            for k, line in enumerate(lines):
                out.append(f'<text x="{tx:.1f}" y="{ty + k * PITCH:.1f}" font-size="{TXT}" fill="{INK}" font-family="Arial, sans-serif">{html.escape(line)}</text>')
        return "".join(out)

    def brk(self, x0, z0, x1, z1):
        """A break line where the drawing is cut short: straight, with a zigzag at its middle."""
        import math
        L = math.hypot(x1 - x0, z1 - z0)
        ux, uz = (x1 - x0) / L, (z1 - z0) / L
        a = 6 / self.s                                     # the zigzag, 6 px whatever the detail's scale
        mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
        pts = [(x0, z0), (mx - ux * a, mz - uz * a), (mx - ux * a / 3 - uz * a, mz - uz * a / 3 + ux * a),
               (mx + ux * a / 3 + uz * a, mz + uz * a / 3 - ux * a), (mx + ux * a, mz + uz * a), (x1, z1)]
        self.g.append('<polyline points="' + " ".join(f"{self.X(x):.1f},{self.Y(z):.1f}" for x, z in pts) +
                      f'" fill="none" stroke="#ffffff" stroke-width="3"/>')
        self.g.append('<polyline points="' + " ".join(f"{self.X(x):.1f},{self.Y(z):.1f}" for x, z in pts) +
                      f'" fill="none" stroke="{INK}" stroke-width="0.6"/>')

    def cut(self, x0, z0, x1, z1):
        """A groove or a void cut out of a hatched part."""
        self.g.append(f'<rect x="{self.X(x0):.1f}" y="{self.Y(z1):.1f}" width="{(x1 - x0) * self.s:.1f}" height="{(z1 - z0) * self.s:.1f}" '
                      f'fill="#ffffff" stroke="{INK}" stroke-width="0.5"/>')

    def level(self, x, z, label):
        """A level datum: a filled triangle on the line and its value."""
        X, Y = self.X(x), self.Y(z)
        # the text runs left from the mark, inside the drawing, on a white halo, so it never meets the callout column
        self.g.append(f'<polygon points="{X:.1f},{Y:.1f} {X - 3.5:.1f},{Y - 6:.1f} {X + 3.5:.1f},{Y - 6:.1f}" fill="{INK}"/>'
                      f'<line x1="{X - 70:.1f}" y1="{Y:.1f}" x2="{X + 8:.1f}" y2="{Y:.1f}" stroke="{INK}" stroke-width="0.4"/>'
                      f'<text x="{X - 6:.1f}" y="{Y - 3:.1f}" font-size="{TXT}" fill="{INK}" text-anchor="end" stroke="#ffffff" stroke-width="2.4" '
                      f'paint-order="stroke" font-family="Arial, sans-serif">{html.escape(label)}</text>')

    def dim(self, x0, z0, x1, z1, text=None, off=0):
        """A dimension along x (z0 == z1) or z (x0 == x1), offset `off` mm, with ticks."""
        if z0 == z1:
            zz = z0 + off
            self.line(x0, zz, x1, zz, 0.4)
            for x in (x0, x1):
                self.line(x - 25, zz - 25, x + 25, zz + 25, 0.6)
            self.g.append(f'<text x="{self.X((x0 + x1) / 2):.1f}" y="{self.Y(zz) - 2:.1f}" font-size="{TXT}" fill="{INK}" text-anchor="middle" '
                          f'font-family="Arial, sans-serif">{text or round(abs(x1 - x0))}</text>')
        else:
            xx = x0 + off
            self.line(xx, z0, xx, z1, 0.4)
            for z in (z0, z1):
                self.line(xx - 25, z - 25, xx + 25, z + 25, 0.6)
            cx, cy = self.X(xx) - 2, self.Y((z0 + z1) / 2)
            self.g.append(f'<text x="{cx:.1f}" y="{cy:.1f}" font-size="{TXT}" fill="{INK}" text-anchor="middle" transform="rotate(-90 {cx:.1f} {cy:.1f})" '
                          f'font-family="Arial, sans-serif">{text or round(abs(z1 - z0))}</text>')

    def svg(self, mark):
        yb = self.oy + self.extent() - 48
        head = (f'<text x="{self.ox:.1f}" y="{yb + 24:.1f}" font-size="{HEADS}" fill="{INK}" font-family="Arial, sans-serif" '
                f'font-weight="bold" letter-spacing="1">{mark}  {html.escape(self.title)}</text>'
                f'<text x="{self.ox:.1f}" y="{yb + 37:.1f}" font-size="{SUB}" fill="#6f6a62" font-family="Arial, sans-serif">{html.escape(self.scale_label)}</text>')
        tx, ty = getattr(self, "at", (0, 0))  # placed on its sheet by _sheet()
        return f'<g transform="translate({tx:.1f},{ty:.1f})">' + "".join(self.g) + self._callouts() + head + self._bar(yb) + "</g>"

    def _bar(self, yb):
        """A scale bar in the detail's own millimetres: true however the sheet is printed."""
        L = next(v for v in (1000, 500, 200, 100) if v * self.s <= self.w_mm * self.s * 0.45)
        x0, y0 = self.ox + self.w_mm * self.s + 26 + CW - 40 - L * self.s, yb + 28
        out = []
        for k in range(4):
            out.append(f'<rect x="{x0 + k * L * self.s / 4:.1f}" y="{y0:.1f}" width="{L * self.s / 4:.1f}" height="3" '
                       f'fill="{INK if k % 2 == 0 else "#ffffff"}" stroke="{INK}" stroke-width="0.4"/>')
        out.append(f'<text x="{x0:.1f}" y="{y0 + 12:.1f}" font-size="{SUB}" fill="{INK}" font-family="Arial, sans-serif">0</text>'
                   f'<text x="{x0 + L * self.s + 2:.1f}" y="{y0 + 10:.1f}" font-size="{SUB}" fill="{INK}" font-family="Arial, sans-serif">  {L} mm</text>')
        return "".join(out)


def _m(gl, z):
    """A level in metres above ground, as drawings write it."""
    return f"+{(z - gl) / 1000:.3f}"


def _wall(ox, oy):
    """D1: the external wall from the ground to the parapet: apron, foundation stub, plinth beam, DPC, plinth band, the
    window with its sill, lintel and chajja, the roof slab, the roof build-up turned up the parapet, the coping."""
    s = 0.11
    d = _Det(ox, oy, s, 1700, 4900, "EXTERNAL WALL SECTION", "Ground storey and roof; an upper storey repeats the wall, its floor in D6")
    b0, gl = 600, 300                         # the wall's outer face; ground level above the drawing's base
    ffl = gl + PLINTH
    slab_z = ffl + WALL_H
    d.rect(0, 0, 1700, gl, "soil", 0.3)
    d.poly([(b0 - PROUD - 600, gl - 100), (b0 - PROUD, gl - 100), (b0 - PROUD, gl + 25), (b0 - PROUD - 600, gl)], "rcc", 0.4)  # apron, falls away to GL
    d.rect(b0 - 150, 0, b0 + EXT + 150, gl - 100, "rcc")                                # foundation stub (typical)
    d.rect(b0, gl - 100, b0 + EXT, ffl - 240, "brick")                                   # plinth masonry
    d.rect(b0, ffl - 240, b0 + EXT, ffl - 40, "rcc")                                     # plinth beam 200 deep
    d.rect(b0 + EXT, gl - 100, 1700, ffl - 225, "soil", 0.5)                             # plinth filling
    d.rect(b0, ffl - 40, b0 + EXT, ffl, "rcc", 0.4)                                      # DPC (PCC with a waterproofer) at FFL -0.040
    d.poly([(b0 - PROUD, gl + 25), (b0, gl + 25), (b0, ffl - 40), (b0 - PROUD, ffl - 90)], "plaster", 0.4)  # band to the apron, splayed top
    d.rect(b0, ffl, b0 + EXT, slab_z, "brick")
    d.rect(b0 - PLASTER_EXT, ffl, b0, slab_z, "plaster", 0.3)
    d.rect(b0 + EXT, ffl, b0 + EXT + PLASTER_IN, slab_z, "plaster", 0.3)
    d.rect(b0 + EXT + PLASTER_IN, ffl - 225, 1700, ffl - 150, "soil", 0.3)               # rammed sub-base (typical)
    d.rect(b0 + EXT + PLASTER_IN, ffl - 150, 1700, ffl - 50, "rcc", 0.3)                 # PCC (typical)
    d.rect(b0 + EXT + PLASTER_IN, ffl - 50, 1700, ffl - FIN, "screed", 0.3)
    d.rect(b0 + EXT + PLASTER_IN, ffl - FIN, 1700, ffl, "tile", 0.4)
    w0, w1 = ffl + SILL, ffl + HEAD
    d.g.append(f'<rect x="{d.X(b0 - PLASTER_EXT):.1f}" y="{d.Y(w1):.1f}" width="{(EXT + PLASTER_EXT + PLASTER_IN) * s:.1f}" '
               f'height="{(w1 - w0) * s:.1f}" fill="#ffffff" stroke="none"/>')
    d.rect(b0 + 60, w0, b0 + 120, w0 + 60, "timber")         # sill member of the frame
    d.rect(b0 + 60, w1 - 60, b0 + 120, w1, "timber")         # head member of the frame
    d.line(b0 + 90, w0 + 60, b0 + 90, w1 - 60, 0.8)          # glazing
    d.poly([(b0 - 75, w0 - 50), (b0 + EXT + 20, w0 - 50), (b0 + EXT + 20, w0), (b0, w0), (b0 - 75, w0 - 15)], "rcc")  # sill sloped out
    d.rect(b0, w1, b0 + EXT, w1 + 150, "rcc")
    d.rect(b0 + EXT, w1 - PLASTER_IN, b0 + EXT + PLASTER_IN, w1, "plaster", 0.3)   # the reveal's plaster returns under the lintel
    cz = w1 + 50
    d.poly([(b0 - PLASTER_EXT - CHAJJA_OUT, cz), (b0, cz), (b0, cz + CHAJJA_T), (b0 - PLASTER_EXT - CHAJJA_OUT, cz + CHAJJA_T - 25)], "rcc")
    d.cut(b0 - PLASTER_EXT - CHAJJA_OUT + 40, cz, b0 - PLASTER_EXT - CHAJJA_OUT + 60, cz + 20)  # drip groove
    d.cut(b0 - 60, w0 - 50, b0 - 40, w0 - 30)                # sill drip groove
    d.rect(b0 - PLASTER_EXT, slab_z, 1700, slab_z + SLAB, "rcc")
    r0 = slab_z + SLAB
    p1 = b0 + PARAPET_T                       # the parapet's inner face: flush with the wall's outer face, 115 thick
    d.poly([(p1, r0), (1700, r0), (1700, r0 + SCREED_LOW + 9), (p1, r0 + SCREED_LOW)], "screed", 0.4)  # screed to fall
    d.poly([(p1, r0 + SCREED_LOW), (1700, r0 + SCREED_LOW + 9), (1700, r0 + SCREED_LOW + 15), (p1 + 6, r0 + SCREED_LOW + 6)], "membrane", 0.3)
    d.rect(p1, r0 + SCREED_LOW, p1 + 6, r0 + SCREED_LOW + 300, "membrane", 0.3)   # turned 300 up into the chase
    d.poly([(p1 + 6, r0 + SCREED_LOW + 6), (p1 + 81, r0 + SCREED_LOW + 6), (p1 + 6, r0 + SCREED_LOW + 81)], "screed", 0.3)
    d.poly([(p1 + 6, r0 + SCREED_LOW + 6), (1700, r0 + SCREED_LOW + 15), (1700, r0 + SCREED_LOW + 35), (p1 + 6, r0 + SCREED_LOW + 26)], "screed", 0.4)
    d.poly([(p1 + 6, r0 + SCREED_LOW + 26), (1700, r0 + SCREED_LOW + 35), (1700, r0 + SCREED_LOW + 45), (p1 + 6, r0 + SCREED_LOW + 36)], "tile", 0.4)
    d.rect(b0, r0, p1, r0 + PARAPET_H, "brick")
    d.rect(b0 - PLASTER_EXT, r0, b0, r0 + PARAPET_H, "plaster", 0.3)
    d.rect(p1, r0 + SCREED_LOW + 6, p1 + PLASTER_IN, r0 + PARAPET_H, "plaster", 0.3)   # inner plaster, behind the membrane upturn
    top = r0 + PARAPET_H
    d.cut(b0 - PLASTER_EXT, r0 + SCREED_LOW + 6, p1 + 6, r0 + SCREED_LOW + 106)            # scupper through the parapet (at the low edge)
    d.rect(b0 - PLASTER_EXT - 75, r0 + SCREED_LOW + 6, b0 - PLASTER_EXT, r0 + SCREED_LOW + 16, "rcc", 0.4)  # spout 75 out
    d.cut(b0 - PLASTER_EXT - 60, r0 + SCREED_LOW + 6, b0 - PLASTER_EXT - 50, r0 + SCREED_LOW + 11)          # its drip
    d.cut(p1 - 20, r0 + SCREED_LOW + 290, p1, r0 + SCREED_LOW + 310)                       # the chase the membrane tucks into
    d.poly([(b0 - PLASTER_EXT - 50, top), (p1 + 50, top), (p1 + 50, top + COPING - 15), (b0 - PLASTER_EXT - 50, top + COPING)], "rcc")  # falls to the roof
    d.cut(b0 - PLASTER_EXT - 45, top, b0 - PLASTER_EXT - 25, top + 20)                    # drip, outer
    d.cut(p1 + 25, top, p1 + 45, top + 20)                                                # drip, inner
    d.note(b0 - 400, gl + 40, "PCC apron 600 wide, sloped away from the wall (typical)")
    d.note(b0 + 115, gl + 60, "Plinth masonry on the foundation (by the structural engineer)")
    d.note(b0 + 115, ffl - 140, "RCC plinth beam 200 deep (typical)")
    d.note(1200, gl + 20, "Plinth filling: earth or sand, compacted in 150 layers")
    d.note(b0 + 115, ffl - 20, "DPC 40 at FFL -0.040, the full wall width (typical)")
    d.note(b0 - 25, gl + 220, f"Plinth band {PLINTH}, {PROUD} proud, splayed top")
    d.note(1200, ffl - 160, "PCC 100 on a rammed sub-base with anti-termite treatment (typical)")
    d.note(1200, ffl - 30, f"{FIN} vitrified tile on a 38 cement-sand bed")
    d.note(b0 + 115, ffl + 600, f"{EXT} mm brick wall, {PLASTER_EXT} ext render / {PLASTER_IN} int plaster")
    d.note(b0 - 40, w0 - 20, f"RCC sill sloped outward, 75 drip projection; sill FFL +{SILL}")
    d.note(b0 + 90, (w0 + w1) / 2, "Aluminium or uPVC window frame and glazing (typical)")
    d.note(b0 + 115, w1 + 75, "RCC lintel 150, 150 bearing each side")
    d.note(b0 - 300, cz + 60, f"RCC chajja {CHAJJA_OUT} out, {CHAJJA_T} at the wall, top sloped, drip groove")
    d.note(1200, slab_z + 100, f"RCC roof slab {SLAB}")
    d.note(1400, r0 + 20, f"Screed (coba) {SCREED_LOW} at the low edge, 1:100 fall to the outlet")
    d.note(1300, r0 + SCREED_LOW + 10, "Membrane on a 75 fillet, turned 300 up into a chase (typical)")
    d.note(p1 - 10, r0 + SCREED_LOW + 300, "Chase, membrane tucked and sealed; 12 plaster behind the membrane")
    d.note(1100, r0 + SCREED_LOW + 25, "Protective screed 20 (typical)")
    d.note(1000, r0 + SCREED_LOW + 48, "China mosaic 10 (typical)")
    d.note(b0 + 60, r0 + 600, f"Parapet {PARAPET_T} brick, {PARAPET_H} high, flush with the wall face; RCC stiffener posts at 2 m centres tied to the coping")
    d.note(b0 + 60, top + 30, f"RCC coping {COPING}, sloped inward to the roof, drips both sides")
    d.note(b0 + 20, r0 + SCREED_LOW + 60, "Scupper 100 high at the low edge, membrane dressed into it; spout 75 out with a drip")
    d.level(1660, gl, "GL +0.000")
    d.level(1660, ffl, "FFL " + _m(gl, ffl))
    d.level(1660, w1, "Lintel soffit " + _m(gl, w1))
    d.level(1660, slab_z, "Soffit " + _m(gl, slab_z))
    d.level(1660, r0, "Slab top " + _m(gl, r0))
    d.dim(b0, gl, b0, ffl, f"{PLINTH}", off=-450)
    d.dim(b0, ffl, b0, w0, f"{SILL}", off=-450)
    d.dim(b0, w0, b0, w1, f"{HEAD - SILL}", off=-450)
    d.dim(b0, ffl, b0, slab_z, f"{WALL_H}", off=-560)
    d.dim(b0, r0, b0, top, f"{PARAPET_H}", off=-450)
    d.dim(b0, ffl + 1400, b0 + EXT, ffl + 1400, f"{EXT}")
    d.dim(b0 - PLASTER_EXT - CHAJJA_OUT, cz + CHAJJA_T + 60, b0 - PLASTER_EXT, cz + CHAJJA_T + 60, f"{CHAJJA_OUT}")
    d.brk(1700, gl - 120, 1700, ffl + 40)
    d.brk(1700, slab_z - 40, 1700, r0 + SCREED_LOW + 80)
    d.brk(b0 - 220, 0, b0 + EXT + 220, 0)
    return d


def _floor(ox, oy):
    """D2: the floor build-up on the slab, at a skirting."""
    s = 0.42
    d = _Det(ox, oy, s, 500, 420, "FLOOR AND SKIRTING", "At a skirting")
    d.rect(0, 0, 500, SLAB, "rcc")
    w1 = PLASTER_IN + 115                     # the wall's brick face on this side; plaster on both faces
    f0 = w1 + PLASTER_IN
    d.rect(f0, SLAB, 500, SLAB + 38, "screed", 0.4)
    d.rect(f0, SLAB + 38, 500, SLAB + 38 + FIN, "tile")
    d.rect(0, SLAB, PLASTER_IN, 420, "plaster", 0.3)
    d.rect(PLASTER_IN, SLAB, w1, 420, "brick")
    d.rect(w1, SLAB, f0, 420, "plaster", 0.3)
    d.rect(f0, SLAB + 38 + FIN, f0 + 10, SLAB + 38 + FIN + 100, "tile")   # skirting on the plaster face
    d.note(300, 100, f"RCC slab {SLAB}")
    d.note(300, SLAB + 19, "38 cement-sand bed (typical)")
    d.note(300, SLAB + 44, f"{FIN} vitrified tile set in the bed, joints grouted")
    d.note(70, 330, f"Internal wall: 115 brick + 12 plaster both sides")
    d.note(f0 + 5, SLAB + 100, "100 tile skirting")
    d.level(400, SLAB + 38 + FIN, "FFL")
    d.dim(450, 0, 450, SLAB, f"{SLAB}", off=20)
    d.dim(470, SLAB, 470, SLAB + 38 + FIN, f"{38 + FIN}", off=20)
    d.brk(500, 0, 500, SLAB + 60)
    d.brk(-10, 420, f0 + 20, 420)
    return d


def _wet(ox, oy):
    """D3: a bathroom floor: 20 below the room outside at a stone threshold, falls to the trap, membrane up the walls."""
    s = 0.36
    d = _Det(ox, oy, s, 900, 560, "BATHROOM FLOOR (TYPICAL)", "The model keeps one floor level; detail for the site")
    d.rect(0, 0, 900, SLAB, "rcc")
    d.rect(0, SLAB, 900, SLAB + 6, "membrane", 0.4)
    S = SLAB
    d.poly([(150, S + 6), (734, S + 6), (734, S + 36), (550, S + 32), (450, S + 32), (150, S + 39)], "screed", 0.4)  # about 1:45 to the trap both ways
    d.poly([(150, S + 39), (450, S + 32), (550, S + 32), (734, S + 36), (734, S + 46), (550, S + 42), (450, S + 42), (150, S + 49)], "tile", 0.4)
    d.rect(734, S + 6, 740, S + 46, "membrane", 0.3)                     # turned up at the threshold
    d.rect(740, S + 6, 790, S + 46, "screed", 0.4)                        # the threshold's mortar bed
    d.rect(740, S + 46, 790, S + 66, "rcc", 0.4)                          # stone threshold
    d.rect(790, S + 6, 900, S + 56, "screed", 0.4)
    d.rect(790, S + 56, 900, S + 66, "tile", 0.4)
    d.rect(0, SLAB, 150 - PLASTER_IN, 560, "brick")
    d.rect(150 - PLASTER_IN, SLAB + 6, 150, SLAB + 306, "plaster", 0.3)
    d.rect(150, SLAB + 6, 156, SLAB + 6 + 300, "membrane", 0.3)
    d.poly([(156, SLAB + 6), (206, SLAB + 6), (156, SLAB + 39)], "screed", 0.3)
    d.rect(150 - PLASTER_IN, SLAB + 306, 150, 560, "plaster", 0.3)
    d.rect(156, SLAB + 49, 166, 560, "tile")
    d.cut(450, SLAB + 6, 550, SLAB + 42)                     # the floor trap, 100 grating
    d.cut(462, 0, 538, SLAB + 6)                             # its 75 pipe through a sleeve in the slab
    d.note(450, 100, f"RCC slab {SLAB}")
    d.note(450, SLAB + 3, "Membrane; 300 up the walls, 1800 in the shower; 48 h pond test")
    d.note(190, SLAB + 20, "Corner fillet under the membrane")
    d.note(450, SLAB + 20, "Screed falling about 1:45 to the trap, from the wall and the threshold")
    d.note(450, SLAB + 40, "Anti-skid floor tile")
    d.note(500, SLAB + 31, "Floor trap, 100 grating; 75 pipe in a sleeve through the slab")
    d.note(765, SLAB + 56, "Stone threshold on a mortar bed; floor 20 below the room outside; membrane turned up")
    d.note(161, 450, "Masonry, 12 plaster, membrane, adhesive, wall tile to 2100 in the shower")
    d.dim(720, SLAB + 46, 720, SLAB + 66, "20", off=0)
    d.brk(900, 0, 900, SLAB + 80)
    d.brk(-10, 560, 180, 560)
    return d


def _stair(ox, oy, info=None):
    """D4: three steps of the stair: oak treads with anti-slip nosings on the RCC waist, the handrail height."""
    r = (info or {}).get("riser_mm", 175)
    gng = (info or {}).get("going_mm", 280)
    s = 0.22
    d = _Det(ox, oy, s, 3 * gng + 200, 3 * r + 1500, "STAIR TREAD AND HANDRAIL", f"{r} riser, {gng} going (2R+G = {2 * r + gng})")
    import math
    c = math.hypot(1, r / gng)                # a waist measured square to the pitch is WAIST * c deep on a vertical
    pts = [(0, -TREAD)]
    for k in range(3):
        pts += [(k * gng, (k + 1) * r - TREAD), ((k + 1) * gng, (k + 1) * r - TREAD)]
    pts += [(3 * gng, 3 * r - TREAD - WAIST * c), (0, -TREAD - WAIST * c)]
    d.poly([(x + 100, z + 200) for x, z in pts], "rcc")
    for k in range(3):
        d.rect(100 + k * gng - NOSING, 200 + (k + 1) * r - TREAD, 100 + (k + 1) * gng, 200 + (k + 1) * r, "timber")
        d.rect(100 + k * gng - NOSING, 200 + (k + 1) * r - 4, 100 + k * gng + 25, 200 + (k + 1) * r, "rcc", 0.3)
    def nose(x):  # the nosing line through each step's nosing corner
        return 200 + r + (x - (100 - NOSING)) * r / gng
    d.line(100 - NOSING, nose(100 - NOSING) + 1000, 100 + 3 * gng, nose(100 + 3 * gng) + 1000, 1.6)
    for k in range(3):
        for j in range(3):  # three a tread: gaps under 100 on a 280-300 going
            bx = 100 + k * gng + (j + 0.5) * gng / 3
            d.line(bx, 200 + (k + 1) * r, bx, nose(bx) + 1000, 0.8)
    d.note(100 + gng / 2, 200 + r - 15, f"Oak tread {TREAD}, glued and screwed, {NOSING} nosing")
    d.note(100 - NOSING + 20, 200 + 2 * r - 2, "Anti-slip insert in the nosing")
    d.note(100 + 1.5 * gng, 200 + r, f"RCC waist {WAIST}")
    d.note(100 + gng / 2, 200 + r + 500, "Balusters, gaps under 100")
    d.note(100 + gng, nose(100 + gng) + 1000, "Handrail 1000 above the nosing line and at landings; verify with the local code")
    d.dim(100 + 3 * gng + 40, 200 + 2 * r, 100 + 3 * gng + 40, 200 + 3 * r, f"{r}", off=0)
    d.dim(100 + gng, 200 + 3 * r + 60, 100 + 2 * gng, 200 + 3 * r + 60, f"{gng}")
    return d


def _eaves(ox, oy, roof):
    """D5 (sloped roof): the eaves: clay tiles on battens over a membrane on the sloped RCC slab, fascia and gutter."""
    import math
    s = 0.12
    p = roof["pitch"]
    o = roof["overhang"]
    d = _Det(ox, oy, s, o + EXT + 1400, 1500, "EAVES (SLOPED ROOF)", f"{p} deg pitch, {o} eaves")
    t = math.tan(math.radians(p))
    c = 1 / math.cos(math.radians(p))
    x_w, z0 = o + 200, 500
    L = o + EXT + 1400

    def zs(x, off=0):  # the slab soffit line at x, plus an offset measured square to the slope
        return z0 + (x - x_w) * t + off * c
    d.rect(x_w, 0, x_w + EXT, z0, "brick")
    d.poly([(x_w, z0 - 230), (x_w + EXT, z0 - 230), (x_w + EXT, zs(x_w + EXT)), (x_w, z0)], "rcc")  # top to the slope
    d.poly([(200, zs(200)), (L, zs(L)), (L, zs(L, 150)), (200, zs(200, 150))], "rcc")
    d.poly([(200, zs(200, 150)), (L, zs(L, 150)), (L, zs(L, 156)), (200, zs(200, 156))], "membrane", 0.3)
    d.poly([(200, zs(200, 156)), (L, zs(L, 156)), (L, zs(L, 176)), (200, zs(200, 176))], "timber")  # counter-batten 20
    import math as _m
    step = 320 * _m.cos(_m.radians(p))       # battens at about 320 along the slope
    xb = 230
    while xb < L - 40:
        d.poly([(xb, zs(xb, 176)), (xb + 40, zs(xb + 40, 176)), (xb + 40, zs(xb + 40, 201)), (xb, zs(xb, 201))], "timber")
        xb += step
    d.poly([(120, zs(120, 201)), (L, zs(L, 201)), (L, zs(L, 241)), (120, zs(120, 241))], "tile")
    d.rect(170, zs(200) - 60, 200, zs(200, 160), "timber")
    gt = zs(120, 201) - 25                    # the gutter's rim, under the tile's drip edge
    for a, b in (((60, gt), (60, gt - 110)), ((60, gt - 110), (170, gt - 110)), ((170, gt - 110), (170, gt))):
        d.line(*a, *b, 1.2)
    d.line(170, gt - 110, 190, gt - 110, 0.8)                # bracket screwed to the fascia
    d.note(x_w + 115, 150, f"{EXT} brick wall")
    d.note(x_w + 115, z0 - 115, "RCC ring beam 230 (typical)")
    d.note(L * 0.55, zs(L * 0.55, 75), "Sloped RCC slab 150")
    d.note(L * 0.7, zs(L * 0.7, 153), "Membrane on the slab (typical)")
    d.note(L * 0.85, zs(L * 0.85, 190), "Clay tiles on treated battens and counter-battens on sealed plugs; tile 50 into the gutter (typical)")
    d.note(185, zs(200, 50), "Timber fascia, bolted to the slab edge")
    d.note(110, gt - 100, "Eaves gutter on brackets to the fascia, to a down pipe")
    d.dim(200, 80, x_w, 80, f"{o}")
    d.brk(L, zs(L) - 30, L, zs(L, 260))
    d.brk(x_w - 40, 0, x_w + EXT + 40, 0)
    return d


def _mid_floor(ox, oy):
    """D6 (two storeys and more): the external wall at an upper floor: the RCC floor beam and slab, the walls above and
    below, render over the brick and RCC joint, the floor build-up and the soffit."""
    s = 0.2
    d = _Det(ox, oy, s, 1300, 1400, "INTERMEDIATE FLOOR AT THE WALL", "Upper floor slab on the external wall beam")
    b0, bt, st = 300, 950, 950                  # the wall's outer face; the beam and slab top
    d.rect(b0, 0, b0 + EXT, bt - 450, "brick")
    d.poly([(b0, bt - 450), (b0 + EXT, bt - 450), (b0 + EXT, st - SLAB), (1300, st - SLAB), (1300, st), (b0, st)], "rcc")  # beam and slab, one pour
    d.rect(b0, bt, b0 + EXT, 1400, "brick")
    d.rect(b0 - PLASTER_EXT, 0, b0, 1400, "plaster", 0.3)
    d.cut(b0 - PLASTER_EXT, bt - 460, b0, bt - 440)              # render groove at the brick / RCC joint
    d.cut(b0 - PLASTER_EXT, bt - 10, b0, bt + 10)
    d.rect(b0 + EXT, 0, b0 + EXT + PLASTER_IN, st - SLAB, "plaster", 0.3)
    d.rect(b0 + EXT + PLASTER_IN, st - SLAB - PLASTER_IN, 1300, st - SLAB, "plaster", 0.3)   # soffit plaster
    f0 = b0 + EXT + PLASTER_IN
    d.rect(f0, st, 1300, st + 38, "screed", 0.4)
    d.rect(f0, st + 38, 1300, st + 38 + FIN, "tile")
    d.rect(b0 + EXT, st, f0, 1400, "plaster", 0.3)
    d.rect(f0, st + 38 + FIN, f0 + 10, st + 38 + FIN + 100, "tile")
    d.note(b0 + 115, 250, f"{EXT} brick wall, ground floor")
    d.note(b0 + 115, bt - 225, "RCC floor beam 230 x 450 (by the structural engineer)")
    d.note(1000, st - 75, f"RCC floor slab {SLAB}, cast with the beam")
    d.note(900, st - SLAB - 6, f"{PLASTER_IN} soffit plaster")
    d.note(1000, st + 19, "38 cement-sand bed (typical)")
    d.note(1000, st + 44, f"{FIN} vitrified tile, 100 skirting")
    d.note(b0 + 115, 1200, f"{EXT} brick wall, first floor, on the beam")
    d.note(b0 - 9, bt - 450, "Render groove at each brick / RCC joint, mesh across the joint")
    d.level(1150, st + 38 + FIN, f"First floor FFL +{(PLINTH + STOREY) / 1000:.3f}")
    d.dim(b0 + EXT, bt - 450, b0 + EXT, bt, "450", off=60)
    d.dim(1250, st - SLAB, 1250, st, f"{SLAB}", off=0)
    d.dim(b0 + EXT, bt - 450, b0 + EXT, st - SLAB, f"{450 - SLAB} downstand", off=140)
    d.brk(1300, st - SLAB - 40, 1300, st + 110)
    d.brk(b0 - 60, 1400, b0 + EXT + 60, 1400)
    d.brk(b0 - 60, 0, b0 + EXT + 60, 0)
    return d


def _title_block(tb, H, name, sheet, contents):
    """The title block, 260 px wide at the sheet's right; returns its svg and the height it needs."""
    import datetime
    import textwrap
    rows = [("PROJECT", name.upper()), ("DRAWING", "CONSTRUCTION DETAILS"), ("CONTENTS", contents), ("SHEET", sheet),
            ("SCALE", "SEE SCALE BARS"), ("UNITS", "MILLIMETRES"), ("DRAWN / CHECKED", "ARCHITECT AI  /  NOT CHECKED"),
            ("DATE / REV", f"{datetime.date.today():%d.%m.%Y}  /  R0 FOR REVIEW")]
    t, y = [], 44
    for k, v in rows:
        t.append(f'<text x="{tb + 12}" y="{y}" font-size="{SUB}" fill="#6f6a62" font-family="Arial, sans-serif" letter-spacing="1">{k}</text>')
        for j, line in enumerate(textwrap.wrap(v, 40)):
            t.append(f'<text x="{tb + 12}" y="{y + 13 + j * PITCH:.1f}" font-size="9" fill="{INK}" font-family="Arial, sans-serif">{html.escape(line)}</text>')
        y += 13 + len(textwrap.wrap(v, 40)) * PITCH + 4
        t.append(f'<line x1="{tb}" y1="{y - 6}" x2="{tb + 260}" y2="{y - 6}" stroke="{INK}" stroke-width="0.4"/>')
        y += 6
    notes = ["Dimensions are the model's own (the SketchUp build uses the same values).",
             "Layers marked typical are not in the model: confirm with the structural / services engineer.",
             "Not a structural design. Scale only from the bars; verify on site."]
    y += 4
    for i, n in enumerate(notes):
        for line in textwrap.wrap(f"{i + 1}. {n}", 46):
            y += PITCH
            t.append(f'<text x="{tb + 12}" y="{y:.1f}" font-size="{TXT}" fill="{INK}" font-family="Arial, sans-serif">{html.escape(line)}</text>')
    y += 24
    t.append(f'<text x="{tb + 12}" y="{y:.1f}" font-size="9" fill="{INK}" font-family="Arial, sans-serif" font-weight="bold" letter-spacing="1">MATERIAL KEY</text>')
    for i, (k, lab) in enumerate((("rcc", "RCC"), ("brick", "Brickwork"), ("plaster", "Plaster / render"), ("screed", "Screed / bed"),
                                  ("tile", "Tile"), ("timber", "Timber"), ("membrane", "Membrane"), ("soil", "Earth / filling"))):
        yy = y + 10 + i * 17
        t.append(f'<rect x="{tb + 12}" y="{yy:.1f}" width="22" height="12" fill="url(#h-{k})" stroke="{LINE}" stroke-width="0.4"/>'
                 f'<text x="{tb + 42}" y="{yy + 9:.1f}" font-size="{TXT}" fill="{INK}" font-family="Arial, sans-serif">{lab}</text>')
    need = yy + 40
    H = max(H, need)
    return [f'<rect x="{tb}" y="20" width="260" height="{H - 40:.0f}" fill="#ffffff" stroke="{INK}" stroke-width="0.8"/>'] + t, H


def _sheet(name, number, contents, left, right):
    """One sheet: a detail on the left, the others stacked on the right, the title block beside them."""
    parts, x2 = [], 40 + left.w_mm * left.s + 26 + CW + 30
    y = 40
    left.at = (40, 40)
    for d in right:
        d.at = (x2, y)
        y += d.extent() + 24
    parts.append(left.svg(left.mark))
    parts += [d.svg(d.mark) for d in right]
    W = max([x2 + d.w_mm * d.s + 26 + CW for d in right] or [x2]) + 20
    H = max(40 + left.extent(), y) + 30
    t, H = _title_block(W, H, name, number, contents)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 280:.0f}" height="{H:.0f}" viewBox="0 0 {W + 280:.0f} {H:.0f}">'
            f'{_defs()}<rect width="100%" height="100%" fill="#ffffff"/>{"".join(parts)}{"".join(t)}</svg>')


def detail_sheets(name="Residence", roof=None, stair=None, floors=1):
    """Two sheets: D-01 the wall section, floor and bathroom; D-02 the stair, the eaves when the roof is sloped and the
    intermediate floor at the wall when there is more than one storey."""
    d1, d2, d3 = _wall(0, 0), _floor(0, 0), _wet(0, 0)
    d1.mark, d2.mark, d3.mark = "D1", "D2", "D3"
    d4 = _stair(0, 0, stair)
    d4.mark = "D4"
    more = []
    if roof:
        d5 = _eaves(0, 0, roof)
        d5.mark = "D5"
        more.append(d5)
    if floors > 1:
        d6 = _mid_floor(0, 0)
        d6.mark = "D6"
        more.append(d6)
    names = ", ".join(["D4 stair"] + (["D5 eaves"] if roof else []) + (["D6 intermediate floor"] if floors > 1 else []))
    return [_sheet(name, "D-01 OF 02", "D1 external wall section, D2 floor and skirting, D3 bathroom floor", d1, [d2, d3]),
            _sheet(name, "D-02 OF 02", names, d4, more)]
