"""Furniture library part E (owner reference, 2026-12-09: an executive office): pieces built from curves.py, with no
box standing in for a curved part. An executive chair whose back is one waisted shell, a soft-cornered two-tier coffee
table, and an executive desk with a rolled oval top on a sculpted blade leg and a return pedestal."""

import math

from . import curves as CV
from . import geom as g
from .finishes import FINISHES
from .lib_core import lib


def _at(m, x, y, z=0.0):
    return g.translate(m, x, y, z)


def _shell(cx, cy, z0, z1, half_w, t, lean, seg, rows=26, bow=0.22):
    """A chair back as one skin: bowed in plan (the sitter sits inside the curve), narrow at the lumbar, full at the
    shoulders, rounded off at the head, leaning back as it rises."""
    rings = []
    for r in range(rows + 1):
        f = r / rows
        z = z0 + (z1 - z0) * f
        w = half_w * (0.80 + 0.20 * math.sin(math.pi * min(f / 0.62, 1.0) / 2)) * (1.0 if f < 0.80 else math.sqrt(max(1 - ((f - 0.80) / 0.20) ** 2, 0.02)))
        tt = t * (1.0 if f < 0.85 else 0.55 + 0.45 * (1 - (f - 0.85) / 0.15))
        y = cy + lean * f * (z1 - z0)
        front = [(cx + w * math.cos(math.pi * s / seg), y - bow * w * math.sin(math.pi * s / seg), z) for s in range(seg + 1)]        # right to left, bowing to the front edge
        rear = [(cx - (w + 0) * math.cos(math.pi * s / seg), y + tt - bow * w * math.sin(math.pi * s / seg) * 0.85, z) for s in range(seg + 1)]
        rings.append(front[::-1] + rear[::-1])
    return CV.loft(rings)


@lib("executive_chair_shell", "study", "chair", "Executive chair, curved high back", "lib", "Home office",
     size={"width": (620, 680, 760), "depth": (640, 700, 780), "height": (1150, 1250, 1350)}, roles=["fabric", "hardware"])
def executive_chair_shell(b, width, depth, height):
    W, D, H = width, depth, height
    fab, metal = b.m("fabric", "fabric_beige"), b.m("hardware", "chrome")
    cx, cy, sh = W / 2, D / 2, 470.0
    seg = 20 if b.lod >= 2 else 10
    ar = min(W / 2 - 30, D / 2 - 30, 320.0)
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        ex, ey = cx + ar * math.cos(a), cy + ar * math.sin(a)
        arm = CV.spline([(cx, cy, 105), ((cx + ex) / 2, (cy + ey) / 2, 96), (ex, ey, 62)], 4)  # the star's arm dips as it runs out
        b.mesh("Base arm", CV.sweep(arm, CV.superellipse(20, 13, 2.4, 10), scale=lambda f: 1.0 - 0.35 * f), (0, 0, 0), metal, "base", smooth=True)
        b.turn("Castor", [(0, 0), (20, 0), (24, 10), (24, 44), (0, 44)], (ex, ey, 0), FINISHES["black_metal"], "castor", seg=max(8, b.seg))
    b.rod("Gas column", (cx, cy, 100), (cx, cy, sh - 70), 28, metal, "column")
    b.mesh("Seat", _at(CV.pebble(W - 150, D - 190, 115, 3.4, 2.6, seg=2 * seg, z=sh - 75), cx, cy - 40), (0, 0, 0), fab, "seat cushion", smooth=True)
    back_y = cy + (D - 190) / 2 - 70
    lean = (D - back_y - 85) / (H - sh)  # as far back as the footprint allows
    b.mesh("Back shell", _shell(cx, back_y, sh - 20, H, (W - 170) / 2, 75, lean, seg), (0, 0, 0), fab, "back", smooth=True)
    b.mesh("Head pad", _at(CV.pebble(W - 330, 60, 150, 3.2, 2.2, seg=seg, z=H - 250), cx, back_y + lean * (H - sh - 150) - 22), (0, 0, 0), fab, "head pad", smooth=True)
    for sx in (-1, 1):
        x = cx + sx * (W / 2 - 34)
        hoop = CV.spline([(cx + sx * (W / 2 - 110), back_y - 20, sh - 30), (x, back_y - 90, sh + 150), (x, cy - 120, sh + 205), (x, cy - 215, sh + 150),
                          (cx + sx * (W / 2 - 100), cy - 190, sh - 30)], 6)
        b.mesh("Arm", CV.sweep(hoop, CV.superellipse(24, 15, 2.6, 10)), (0, 0, 0), fab, "arm", smooth=True)


@lib("coffee_table_soft", "living", "table", "Coffee table, soft corners, two tiers", "lib", "Living",
     size={"width": (700, 900, 1200), "depth": (600, 800, 1000), "height": (360, 420, 480)}, roles=["top", "frame"])
def coffee_table_soft(b, width, depth, height):
    W, D, H = width, depth, height
    top, frame = b.m("top", "marble_black"), b.m("frame", "walnut")
    cx, cy = W / 2, D / 2
    seg = 48 if b.lod >= 2 else 24
    b.mesh("Top", _at(CV.slab(CV.superellipse(W / 2, D / 2, 4.2, seg), 36, z=H - 36, edge=12), cx, cy), (0, 0, 0), top, "top", smooth=True)
    b.mesh("Apron", _at(CV.slab(CV.superellipse(W / 2 - 18, D / 2 - 18, 4.2, seg), 60, z=H - 96), cx, cy), (0, 0, 0), frame, "frame", smooth=True)
    b.mesh("Shelf", _at(CV.slab(CV.superellipse(W / 2 - 14, D / 2 - 14, 4.2, seg), 30, z=70, edge=10), cx, cy), (0, 0, 0), top, "shelf", smooth=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ring = CV.superellipse(22, 22, 2.4, 12)
            px, py = cx + sx * (W / 2 - 62), cy + sy * (D / 2 - 62)
            b.mesh("Leg", CV.loft([[(px + u * k, py + v * k, z) for u, v in ring] for z, k in ((0, 0.75), (70, 1.0), (H - 96, 1.0))]), (0, 0, 0), frame, "leg", smooth=True)


@lib("desk_executive", "study", "table", "Executive desk, oval top on a sculpted leg", "lib", "Home office",
     size={"width": (1800, 2200, 2600), "depth": (800, 950, 1100), "height": (720, 750, 780)}, roles=["top", "body", "hardware"])
def desk_executive(b, width, depth, height):
    W, D, H = width, depth, height
    top, body, metal = b.m("top", "walnut"), b.m("body", "cream_paint"), b.m("hardware", "black_metal")
    cx, cy = W / 2, D / 2
    seg = 64 if b.lod >= 2 else 28
    # the top: a soft oval, a dark slab over a pale rolled band (the reference's two-tone edge)
    b.mesh("Top", _at(CV.slab(CV.superellipse(W / 2, D / 2, 3.0, seg), 30, z=H - 30, edge=8), cx, cy), (0, 0, 0), top, "top", smooth=True)
    b.mesh("Top band", _at(CV.slab(CV.superellipse(W / 2 - 6, D / 2 - 6, 3.0, seg), 46, z=H - 76, edge=20), cx, cy), (0, 0, 0), body, "edge band", smooth=True)
    # the sculpted leg: a blade that stands wide on the floor, waists, and opens again under the top, leaning in
    lx = W * 0.17
    path = CV.spline([(lx - 150, cy, 0), (lx + 20, cy, H * 0.34), (lx + 70, cy, H * 0.66), (lx - 10, cy, H - 76)], 6)
    ring = CV.superellipse(46, D * 0.30, 2.6, 20)  # level rings: the leg stands flat on the floor and meets the band flat
    rings = []
    for i, (px, py, pz) in enumerate(path):
        f = i / (len(path) - 1)
        kx, ky = 1.25 - 0.35 * math.sin(math.pi * f), 1.0 - 0.42 * math.sin(math.pi * f)
        rings.append([(px + u * kx, py + v * ky, pz) for u, v in ring])
    b.mesh("Leg", CV.loft(rings), (0, 0, 0), body, "leg", smooth=True)
    # the modesty box with its drawer line, and the return pedestal that carries the other end
    mw, md, mh = W * 0.36, D * 0.34, 230.0
    b.mesh("Modesty box", _at(g.rounded_box(mw, md, mh, 40), cx - mw / 2, cy - md / 2 + D * 0.08, H - 76 - mh), (0, 0, 0), body, "body", smooth=True)
    for k in (-1, 1):
        b.rod("Pull", (cx + k * mw * 0.30 - 40, cy - md / 2 + D * 0.08 - 6, H - 120), (cx + k * mw * 0.30 + 40, cy - md / 2 + D * 0.08 - 6, H - 120), 5, metal, "pull")
    pw, pd = W * 0.26, D * 0.62
    b.mesh("Return pedestal", _at(g.rounded_box(pw, pd, H - 76, 45), W - pw - W * 0.05, cy - pd / 2, 0), (0, 0, 0), body, "body", smooth=True)
