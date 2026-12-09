"""Furniture library part E (owner reference, 2026-12-09: an executive office), read part by part from the photo and built
from curves.py, with no box standing in for a curved part:

- executive desk: a walnut top with straight long edges and round ends, laid inside a wider cream bullnose rim; one broad
  cream pylon that curves outward to the floor; a deep drawer box with round lower corners and two bronze pulls; a long
  side cabinet, lower than the desk, with its own walnut top
- executive chair: a padded back that widens to the shoulders, a separate head pad above a seam, arm pads on curved stems
- coffee table: a round-cornered square, dark stone set inside a thin dark rim, four thin posts set in at the corners,
  a lower shelf of the same form
"""

import math

from . import curves as CV
from . import geom as g
from .finishes import FINISHES
from .lib_core import lib


def _at(m, x, y, z=0.0):
    return g.translate(m, x, y, z)


def _pad(cx, y0, z0, z1, w0, w1, t, lean, seg=10, rows=12, crown=0.16):
    """An upholstered panel standing on z0: half-width w0 at the foot growing to w1 at the top, t thick with a soft
    crown to the front, round at its top edge, leaning back `lean` mm per mm of rise. y0 is its front face at the foot."""
    rings = []
    for r in range(rows + 1):
        f = r / rows
        z = z0 + (z1 - z0) * f
        top = 1.0 if f < 0.86 else math.sqrt(max(1 - ((f - 0.86) / 0.14) ** 2, 0.03))  # the top edge rolls over
        w = (w0 + (w1 - w0) * f) * (0.90 + 0.10 * top)
        tt = t * (0.55 + 0.45 * top)
        y = y0 + lean * (z - z0) + (t - tt) / 2
        ring = CV.superellipse(w, tt / 2, 4.0, 4 * seg)
        rings.append([(cx + u, y + tt / 2 + v - crown * tt * (1 - (u / w) ** 2) * (1 if v < 0 else 0), z) for u, v in ring])
    return CV.loft(rings)


@lib("executive_chair_shell", "study", "chair", "Executive chair, tapered back and head pad", "lib", "Home office",
     size={"width": (620, 680, 760), "depth": (640, 700, 780), "height": (1150, 1250, 1350)}, roles=["fabric", "hardware"])
def executive_chair_shell(b, width, depth, height):
    W, D, H = width, depth, height
    fab, metal = b.m("fabric", "fabric_beige"), b.m("hardware", "black_metal")
    cx, cy, sh = W / 2, D / 2, 470.0
    seg = 10 if b.lod >= 2 else 5
    ar = min(W / 2 - 30, D / 2 - 30, 320.0)
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        ex, ey = cx + ar * math.cos(a), cy + ar * math.sin(a)
        arm = CV.spline([(cx, cy, 105), ((cx + ex) / 2, (cy + ey) / 2, 96), (ex, ey, 62)], 4)  # the star's arm dips as it runs out
        b.mesh("Base arm", CV.sweep(arm, CV.superellipse(20, 13, 2.4, 10), scale=lambda f: 1.0 - 0.35 * f), (0, 0, 0), metal, "base", smooth=True)
        b.turn("Castor", [(0, 0), (20, 0), (24, 10), (24, 44), (0, 44)], (ex, ey, 0), FINISHES["black_metal"], "castor", seg=max(8, b.seg))
    b.rod("Gas column", (cx, cy, 100), (cx, cy, sh - 70), 28, metal, "column")
    sd = D * 0.66
    b.mesh("Seat", _at(CV.pebble(W - 150, sd, 120, 3.8, 2.6, seg=4 * seg, z=sh - 80), cx, sd / 2 + 10), (0, 0, 0), fab, "seat cushion", smooth=True)
    by, t = sd - 60, 95.0                                    # the back's front face at the seat
    lean = (D - by - t - 12) / (H - sh)                      # as far back as the footprint allows
    seam = sh + (H - sh) * 0.74                              # the back ends here; the head pad starts above the seam
    b.mesh("Back", _pad(cx, by, sh - 10, seam, (W - 170) * 0.42, (W - 170) * 0.50, t, lean, seg), (0, 0, 0), fab, "back", smooth=True)
    b.mesh("Head pad", _pad(cx, by + lean * (seam + 14 - sh) - 6, seam + 14, H, (W - 170) * 0.49, (W - 170) * 0.50, t + 8, lean, seg, rows=8), (0, 0, 0), fab, "head pad", smooth=True)
    for sx in (-1, 1):
        x = cx + sx * (W / 2 - 42)
        stem = CV.spline([(cx + sx * (W / 2 - 120), sd * 0.62, sh - 45), (x + sx * 6, sd * 0.66, sh + 60), (x, sd * 0.60, sh + 168)], 6)
        b.mesh("Arm stem", CV.sweep(stem, CV.superellipse(15, 24, 2.6, 10)), (0, 0, 0), metal, "arm stem", smooth=True)
        b.mesh("Arm pad", _at(CV.pebble(78, 300, 46, 3.4, 2.4, seg=3 * seg, z=sh + 160), x, sd * 0.52), (0, 0, 0), fab, "arm pad", smooth=True)


@lib("coffee_table_soft", "living", "table", "Coffee table, round-cornered square, two tiers", "lib", "Living",
     size={"width": (700, 900, 1200), "depth": (700, 900, 1200), "height": (340, 380, 460)}, roles=["top", "frame"])
def coffee_table_soft(b, width, depth, height):
    W, D, H = width, depth, height
    stone, frame = b.m("top", "marble_black"), b.m("frame", "black_metal")
    cx, cy = W / 2, D / 2
    seg = 10 if b.lod >= 2 else 5
    rc = 0.18 * min(W, D)
    for name, z in (("Top", H - 30), ("Shelf", 22)):
        b.mesh(f"{name} rim", _at(CV.slab(CV.rounded_outline(W, D, rc, seg), 26, z=z, edge=9), cx, cy), (0, 0, 0), frame, "frame", smooth=True)
        b.mesh(name, _at(CV.slab(CV.rounded_outline(W - 30, D - 30, rc - 15, seg), 10, z=z + 20, edge=3), cx, cy), (0, 0, 0), stone, name.lower(), smooth=True)
    k = (rc - 20) / math.sqrt(2)  # the posts stand inside the corner's curve, on its diagonal
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = cx + sx * (W / 2 - rc + k), cy + sy * (D / 2 - rc + k)
            b.rod("Post", (px, py, 48), (px, py, H - 30), 9, frame, "post")
            b.turn("Foot", [(0, 0), (11, 0), (13, 8), (13, 22), (0, 22)], (px, py, 0), frame, "foot", seg=max(8, b.seg))


@lib("desk_executive", "study", "table", "Executive desk: walnut in a cream rim, sculpted pylon, side cabinet", "lib", "Home office",
     size={"width": (2000, 3110, 3200), "depth": (900, 940, 1900), "height": (720, 750, 780)}, roles=["top", "body", "hardware"])
def desk_executive(b, width, depth, height):
    """The visitor's side is y = 0. Up to 1100 deep the top is the whole depth and the cabinet a pedestal under its right end (the owner's
    reference, measured 2026-12-09: top 3040 x 940); deeper, the top takes the front 1000 mm and the cabinet runs back as a return."""
    W, D, H = width, depth, height
    wood, body, bronze = b.m("top", "walnut_panel"), b.m("body", "cream_paint"), b.m("hardware", "brass")
    seg = 12 if b.lod >= 2 else 6
    dd = D if D <= 1100 else min(1000.0, D - 500)  # the desk top's own depth
    tw = W - 70                               # the top stops short of the cabinet's outer face
    tx, ty = tw / 2, dd / 2
    rim_t, top_t = 46.0, 22.0
    z_rim = H - top_t - rim_t
    r = dd * 0.42
    b.mesh("Rim", _at(CV.slab(CV.rounded_outline(tw, dd, r, seg), rim_t, z=z_rim, edge=20), tx, ty), (0, 0, 0), body, "rim", smooth=True)
    b.mesh("Top", _at(CV.slab(CV.rounded_outline(tw - 76, dd - 76, r - 38, seg), top_t, z=H - top_t, edge=4), tx, ty), (0, 0, 0), wood, "top", smooth=True)
    # the pylon: broad, standing out to the left on the floor, curving in and up to meet the rim
    ring = CV.superellipse(1.0, 1.0, 2.8, 24)
    rings = []
    for i in range(15):
        f = i / 14
        a = 130 + 35 * f ** 2.2 - 8 * math.sin(math.pi * f)    # half-width across: a little waisted, flaring under the rim
        x = max(tw * 0.082 + tw * 0.041 * f ** 2, a)           # centre line: upright from the foot, turning in under the rim
        c = dd * (0.30 - 0.05 * math.sin(math.pi * f))         # half-length front to back
        rings.append([(x + u * a, ty + v * c, z_rim * f) for u, v in ring])
    b.mesh("Pylon", CV.loft(rings), (0, 0, 0), body, "leg", smooth=True)
    # the drawer box: its lower corners round, two pulls near its top
    bw, bh, bd, br = tw * 0.46, 436.0, dd * 0.34, 65.0
    bx0, bz0, by0 = tw * 0.49 - bw / 2, z_rim - bh, dd * 0.16
    prof = [(bx0, z_rim), (bx0, bz0 + br)] + [(bx0 + br - br * math.cos(math.radians(90 * k / seg)), bz0 + br - br * math.sin(math.radians(90 * k / seg))) for k in range(1, seg + 1)]
    prof += [(bx0 + bw - br + br * math.sin(math.radians(90 * k / seg)), bz0 + br - br * math.cos(math.radians(90 * k / seg))) for k in range(seg + 1)] + [(bx0 + bw, z_rim)]
    b.mesh("Drawer box", _at(g.extrude(prof, bd, "XZ"), 0, by0, 0), (0, 0, 0), body, "body", smooth=True)
    for k in (0.14, 0.86):
        b.solid("Pull", (bx0 + bw * k - 7, by0 - 9, z_rim - 105), (14, 9, 75), bronze, "pull")
    # the side cabinet: lower than the desk, running back, its own walnut top
    cw, ch = 727.0, 640.0
    cy0 = dd * 0.083
    cl = min(D - cy0, 560.0) if D <= 1100 else D - cy0
    b.mesh("Cabinet", _at(g.rounded_box(cw, cl, ch - 30, 45), W - cw, cy0, 0), (0, 0, 0), body, "body", smooth=True)
    b.mesh("Cabinet top", _at(CV.slab(CV.rounded_outline(cw, cl, 45, seg), 30, z=ch - 30, edge=6), W - cw / 2, cy0 + cl / 2), (0, 0, 0), wood, "top", smooth=True)
