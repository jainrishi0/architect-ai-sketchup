"""Furniture library part D (owner references, 2026-11-15): swivel / cane armchairs, mushroom pouf, boucle bench, round
bedsides, towel ladder, shower set, chandeliers, arc floor lamp, mushroom table lamp, open niche unit and a bolster bar
stool. Soft shapes are lathes through Catmull-Rom profiles (never a faceted barrel); every part is real geometry."""

import math

from . import geom as g
from .finishes import FINISHES
from .lib_core import lib

C = "choice"
FOOT = ("leg_style", "Foot / stem detail", C, ["tapered_round", "tapered_square", "block", "turned", "metal_round"])


def _foot(b, x, y, mat, z=0.0):
    """A small foot / ferrule in the chosen leg style under the piece: the one choice the three style variations change."""
    b.leg(b.choice("leg_style", FOOT[3], "metal_round"), 14, 22, (x, y), mat, z)


def _arc_band(cx, cy, r_out, r_in, a0, a1, seg):
    return g.arc_points(cx, cy, r_out, a0, a1, seg) + g.arc_points(cx, cy, r_in, a1, a0, seg)


# ================================================== seating =========================================================
@lib("armchair_swivel", "living", "chair", "Swivel tub armchair", "lib", "Living",
     size={"width": (700, 850, 1000), "depth": (700, 820, 950), "height": (700, 780, 900)}, roles=["fabric", "base"], fields=[FOOT])
def armchair_swivel(b, width, depth, height):
    R = min(width, depth) / 2
    cx, cy = width / 2, depth / 2
    fab, base = b.m("fabric", "fabric_boucle"), b.m("base", "brass")
    zs = height * 0.42  # seat deck
    b.turn("Swivel plinth", [(R * .40, 0), (R * .42, 40), (R * .30, 50), (0, 50)], (cx, cy, 0), base, "base", soft=2)
    b.turn("Lower shell", [(R * .5, 50), (R * .9, 140), (R * .99, zs * .75), (R * .94, zs)], (cx, cy, 0), fab, "upholstered body", soft=3)
    b.turn("Seat cushion", [(0, zs), (R * .80, zs), (R * .83, zs + 50), (R * .74, zs + 110), (0, zs + 118)], (cx, cy, 0), fab, "seat cushion", soft=3)
    seg = 18 if b.lod >= 2 else 8
    band = g.translate(g.extrude(_arc_band(cx, cy, R * 0.99, R * 0.99 - 95, 8, 172, seg), height - zs - 60, "XY"), 0, 0, zs + 40)
    b.mesh("Tub back", band, (0, 0, 0), fab, "back", smooth=True)
    _foot(b, cx, cy, base)



@lib("armchair_tub", "living", "chair", "Tub armchair on tapered legs", "lib", "Living",
     size={"width": (620, 680, 800), "depth": (600, 660, 780), "height": (700, 780, 880)}, roles=["fabric", "lining", "legs"])
def armchair_tub(b, width, depth, height):
    """A tub chair as it is made (curves.py, no box in it), read from the owner's office reference: one shell for the back
    and arms, flat-topped behind and dropping in a curve to the arms, its outside in one cloth and its lining and cushion
    in another; a thin timber rail under the shell; four slender round legs that taper to the foot and splay."""
    from . import curves as CV
    cx, cy = width / 2, depth / 2
    fab, lining, wood = b.m("fabric", "fabric_weave"), b.m("lining", "leather_tan"), b.m("legs", "walnut_panel")
    seg = 40 if b.lod >= 2 else 16
    leg_h = height * 0.31
    z0 = leg_h + 22                                   # the shell stands on the rail
    rx, ry = width / 2 - 48, depth / 2 - 48           # the shell's centre line on plan
    for sx in (-1, 1):
        for sy in (-1, 1):
            foot, top = (cx + sx * (width / 2 - 34), cy + sy * (depth / 2 - 38), 0), (cx + sx * (width / 2 - 105), cy + sy * (depth / 2 - 105), leg_h)
            ring = CV.superellipse(20, 20, 2.0, 14 if b.lod >= 2 else 8)  # level rings: the foot sits flat on the floor
            b.mesh("Leg", CV.loft([[(p[0] + u * k, p[1] + v * k, p[2]) for u, v in ring] for p, k in ((foot, 0.55), (top, 1.0))]),
                   (0, 0, 0), wood, "leg", smooth=True)
    b.mesh("Rail", g.translate(CV.slab(CV.superellipse(rx + 40, ry + 40, 2.9, seg), 22, z=leg_h, edge=7), cx, cy, 0), (0, 0, 0), wood, "rail", smooth=True)
    b.mesh("Seat deck", g.translate(CV.slab(CV.superellipse(rx + 36, ry + 36, 2.9, seg), 70, z=z0, edge=18), cx, cy, 0), (0, 0, 0), fab, "upholstered body", smooth=True)
    b.mesh("Seat cushion", g.translate(CV.pebble(2 * rx - 120, 2 * ry - 90, 120, 2.7, 2.3, seg=seg, z=z0 + 55), cx, cy - 26, 0), (0, 0, 0), lining, "seat cushion", smooth=True)
    hb, ha = height - z0, (height - z0) * 0.60        # the back's height and the arms'

    def rim(f):  # flat behind, a curve down to the arms, and the arm fronts rolled over
        s = math.sin(math.pi * f)
        t = min(max((s - 0.38) / 0.50, 0.0), 1.0)
        end = min(f, 1 - f) / 0.05
        return (ha + (hb - ha) * t * t * (3 - 2 * t)) * (math.sqrt(max(1 - (1 - end) ** 2, 0.0)) * 0.45 + 0.55 if end < 1 else 1.0)
    plan = lambda r1, r2: [(cx + r1 * math.cos(math.radians(a)), cy + r2 * math.sin(math.radians(a)))
                           for a in (215 - 250 * k / seg for k in range(seg + 1))]  # a horseshoe, open to the front
    b.mesh("Shell", CV.band(plan(rx, ry), rim, lambda f: 64 + 22 * math.sin(math.pi * f), z=z0), (0, 0, 0), fab, "back", smooth=True)
    b.mesh("Lining", CV.band(plan(rx - 34, ry - 34), lambda f: rim(f) - 66, 14, z=z0 + 40), (0, 0, 0), lining, "lining", smooth=True)


@lib("armchair_cane", "living", "chair", "Cane-sided armchair", "lib", "Living",
     size={"width": (650, 720, 820), "depth": (650, 760, 850), "height": (700, 780, 900)}, roles=["frame", "fabric", "cane"], fields=[FOOT])
def armchair_cane(b, width, depth, height):
    frame, fab = b.m("frame", "oak"), b.m("fabric", "fabric_boucle")
    cane = b.m("cane", "teak")
    ls, zs = 42.0, height * 0.42
    for x in (ls / 2, width - ls / 2):
        for y in (ls / 2, depth - ls / 2):
            b.leg(b.choice("leg_style", FOOT[3], "tapered_round"), zs - 90, ls, (x, y), frame)
    for x in (0.0, width - 28.0):  # side panels: rails and a cane weave of vertical strands
        b.solid("Arm rail", (x, 0, zs + 140), (28, depth, 36), frame, "frame")
        b.solid("Side rail low", (x, 0, zs - 90), (28, depth, 36), frame, "frame")
        for k in range(1, 9 if b.lod >= 2 else 3):
            b.solid("Cane strand", (x + 10, k * depth / 9 - 5, zs - 54), (8, 10, 194), cane, "cane")
    b.uph("Seat base", (width - 56, depth - 90, 120), (28, 20, zs - 90), fab, r=30)
    b.cushion("Seat cushion", (width - 70, depth - 140, 90), (35, 40, zs + 25), fab, r=40, rz=30, role="seat cushion", welt=True)
    b.cushion("Back cushion", (width - 70, 110, height - zs - 70), (35, depth - 190, zs + 60), fab, r=50, rz=40, tilt=-5, role="back cushion")


@lib("pouf_mushroom", "bedroom", "chair", "Mushroom stool / pouf", "lib", "Bedroom",
     size={"width": (350, 450, 600), "height": (350, 430, 520)}, roles=["fabric", "stem"], fields=[FOOT])
def pouf_mushroom(b, width, height):
    R = width / 2
    fab, stem = b.m("fabric", "fabric_boucle"), b.m("stem", "walnut")
    b.turn("Stem", [(R * .52, 0), (R * .50, 10), (R * .40, height * .30), (R * .38, height * .55)], (R, R, 0), stem, "leg", soft=3)
    b.turn("Cap", [(R * .45, height * .50), (R * .85, height * .56), (R, height * .76), (R * .88, height * .93), (0, height)], (R, R, 0), fab,
           "upholstered body", soft=4)
    b.turn("Base ring", [(0, 0), (R * .55, 0), (R * .55, 14), (0, 14)], (R, R, 0), stem, "base ring")
    b.turn("Top button", [(0, height - 6), (22, height - 8), (22, height - 2), (0, height - 1)], (R, R, 0), fab, "button")
    b.turn("Welt band", [(R * .86, height * .55), (R * .90, height * .55), (R * .90, height * .58), (R * .86, height * .58)], (R, R, 0), fab, "piping")
    _foot(b, R, R, stem)


@lib("bench_boucle", "bedroom", "chair", "Boucle bench", "lib", "Bedroom",
     size={"width": (900, 1400, 2000), "depth": (350, 450, 550), "height": (380, 450, 520)}, roles=["fabric", "base"],
     fields=[("shape", "Shape", C, ["straight", "serpentine"]), FOOT])
def bench_boucle(b, width, depth, height):
    fab, base = b.m("fabric", "fabric_boucle"), b.m("base", "walnut")
    if b.choice("shape", ["straight", "serpentine"], "straight") == "straight":
        b.uph("Bench body", (width, depth, height - 90), (0, 0, 70), fab, r=depth * 0.4)
        b.cushion("Bench top", (width - 20, depth - 20, 76), (10, 10, height - 90), fab, r=45, rz=40, role="seat cushion", welt=True)
        for x in (width * .12, width * .88):
            b.solid("Plinth foot", (x - 60, depth * .2, 0), (120, depth * .6, 70), base, "leg")
    else:  # an S-curve in plan: the long edges follow a sine wave
        n = 18 if b.lod >= 2 else 8
        wave = depth * 0.2
        d = depth * 0.6
        front = [(width * k / n, wave + wave * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
        poly = front + [(x, y + d * 0.9) for x, y in reversed(front)]
        poly = [(x, max(0.0, min(depth, y))) for x, y in poly]
        b.mesh("Serpentine body", g.translate(g.extrude(poly, height - 60, "XY"), 0, 0, 60), (0, 0, 0), fab, "upholstered body", smooth=True)
        b.solid("Plinth", (width * .1, depth * .3, 0), (width * .8, depth * .3, 60), base, "leg")
    _foot(b, width / 2, depth / 2, base)



@lib("bar_stool_bolster", "kitchen", "chair", "Bar stool with bolster back", "lib", "Kitchen",
     size={"width": (380, 430, 500), "height": (650, 740, 820)}, roles=["fabric", "legs"], fields=[FOOT])
def bar_stool_bolster(b, width, height):
    fab, legs = b.m("fabric", "fabric_boucle"), b.m("legs", "walnut")
    R = width / 2
    zs = height * 0.80 - 60
    for x in (R * 0.35, width - R * 0.35):
        b.rod("Front leg", (x, R * 0.75, 0), (x, R * 0.75, zs), 18, legs, "leg")
        b.rod("Back leg", (x, width * 0.93, 0), (x, width * 0.93, height - 30), 15, legs, "leg")
    b.rod("Footrest", (R * .35, R * .8, height * 0.28), (width - R * .35, R * .8, height * 0.28), 10, legs, "frame")
    b.turn("Seat", [(0, zs), (R * .98, zs), (R, zs + 40), (R * .9, zs + 62), (0, zs + 66)], (R, R * 0.95, 0), fab, "seat cushion", soft=3)
    roll = g.frustum((width * .12, width * .90, height - 100), (width * .88, width * .90, height - 100), 42, 42, 14)
    b.mesh("Bolster back", roll, (0, 0, 0), fab, "back", smooth=True)
    _foot(b, R * 0.35, R * 0.75, legs)



# ================================================== tables ==========================================================
@lib("bedside_round", "bedroom", "table", "Round bedside table", "lib", "Bedroom",
     size={"width": (350, 450, 550), "height": (400, 520, 650)}, roles=["body", "top", "band"],
     fields=[("type", "Type", C, ["drum", "fluted", "stone"]), FOOT])
def bedside_round(b, width, height):
    R = width / 2
    body, top, band = b.m("body", "walnut"), b.m("top", "marble_white"), b.m("band", "brass")
    typ = b.choice("type", ["drum", "fluted", "stone"], "drum")
    _foot(b, R, R, body)
    if typ == "stone":  # a block of stone with a stepped shoulder
        b.mesh("Stone block", g.rounded_box(width, width, height * 0.62, 30, 4), (0, 0, 0), top, "body", smooth=True)
        b.mesh("Stone upper", g.rounded_box(width * 0.86, width * 0.86, height * 0.38, 30, 4), (width * .07, width * .07, height * .62), top, "top", smooth=True)
        return
    if typ == "fluted" and b.lod >= 2:
        n = 28
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = R + (R - 9) * math.cos(a), R + (R - 9) * math.sin(a)
            b.rod("Flute", (x, y, 20), (x, y, height - 30), 9, body, "flute")
        b.turn("Core", [(0, 0), (R * .94, 0), (R * .94, height - 30), (0, height - 30)], (R, R, 0), body, "body")
    else:
        b.turn("Drum", [(0, 0), (R, 0), (R, height * 0.46), (0, height * 0.46)], (R, R, 0), body, "body")
        b.turn("Drum upper", [(0, height * 0.50), (R, height * 0.50), (R, height - 22), (0, height - 22)], (R, R, 0), body, "body")
        b.turn("Brass band", [(0, height * 0.46), (R * .97, height * 0.46), (R * .97, height * 0.50), (0, height * 0.50)], (R, R, 0), band, "band")
    b.turn("Top", [(0, height - 22), (R, height - 22), (R, height - 8), (R * .96, height), (0, height)], (R, R, 0), top, "top")


# ================================================== bathroom ========================================================
@lib("towel_ladder", "bathroom", "storage", "Towel ladder rail", "lib", "Bathroom",
     size={"width": (400, 500, 600), "depth": (50, 80, 120), "height": (900, 1400, 1800)}, roles=["metal"], fields=[FOOT])
def towel_ladder(b, width, depth, height):
    metal = b.m("metal", "brass")
    for x in (14.0, width - 14.0):
        b.rod("Upright", (x, 12, 0), (x, 12, height), 12, metal, "rail")
        b.rod("Wall stand-off", (x, depth - 6, 120), (x, 12, 120), 8, metal, "bracket")
        b.rod("Wall stand-off", (x, depth - 6, height - 120), (x, 12, height - 120), 8, metal, "bracket")
    n = 5
    for k in range(n):
        z = 160 + k * (height - 320) / (n - 1)
        b.rod("Rung", (14, 12, z), (width - 14, 12, z), 9, metal, "rail")
    _foot(b, 14, 12, metal)



@lib("shower_set", "bathroom", "sanitary", "Rain shower set with hand shower", "lib", "Bathroom",
     size={"width": (250, 300, 400), "depth": (300, 400, 500), "height": (1900, 2150, 2400)}, roles=["metal"], fields=[FOOT])
def shower_set(b, width, depth, height):
    metal = b.m("metal", "brushed_steel")
    cx = width / 2
    b.rod("Riser", (cx, 14, 900), (cx, 14, height - 60), 12, metal, "pipe")
    b.rod("Rain arm", (cx, 14, height - 60), (cx, depth * 0.55, height - 60), 10, metal, "pipe")
    b.turn("Rain head", [(0, 0), (min(width, depth) * .35, 0), (min(width, depth) * .35, 14), (0, 14)], (cx, depth * 0.55, height - 78), metal, "head")
    b.solid("Mixer plate", (cx - 70, 0, 1060), (140, 18, 80), metal, "mixer")
    b.rod("Mixer lever", (cx, 18, 1100), (cx + 60, 70, 1100), 8, metal, "mixer")
    b.rod("Hand shower hose bracket", (cx, 14, 1250), (cx, 60, 1250), 8, metal, "pipe")
    b.rod("Hand shower", (cx, 60, 1250), (cx, 60, 1480), 16, metal, "head", r1=22)
    _foot(b, cx, 14, metal, 900)



# ================================================== lighting ========================================================
@lib("chandelier", "any", "light", "Chandelier", "lib", "Lighting",
     size={"width": (400, 700, 1100), "height": (500, 900, 1500)}, roles=["glass", "metal"],
     fields=[("type", "Type", C, ["globe_cluster", "pleated_tiers", "ring_cluster", "tube_cluster"]), FOOT])
def chandelier(b, width, height):
    R = width / 2
    glass, metal = b.m("glass", "frosted_glass"), b.m("metal", "brass")
    typ = b.choice("type", ["globe_cluster", "pleated_tiers", "ring_cluster", "tube_cluster"], "globe_cluster")
    b.turn("Canopy", [(0, height - 25), (70, height - 25), (70, height), (0, height)], (R, R, 0), metal, "canopy")
    top = height - 25
    if typ == "globe_cluster":
        n = 9
        gr = min(70.0, R * 0.2)
        for k in range(n):
            a = 2 * math.pi * k / n + 0.4
            rr = R * 0.8 * (0.3 + ((k * 5) % n) / n * 0.7) - gr
            x, y = R + rr * math.cos(a), R + rr * math.sin(a)
            zc = gr + 10 + (k * 83) % int(max(1, height * 0.5 - 2 * gr))
            b.rod("Drop", (x, y, zc + 2 * gr), (R, R, top), 2.5, metal, "cord")
            b.turn("Globe", [(0, 0), (gr * .55, gr * .06), (gr * .95, gr * .4), (gr, gr), (gr * .95, gr * 1.6), (gr * .55, gr * 1.94), (0, gr * 2)],
                   (x, y, zc), glass, "shade", soft=3)
    elif typ == "pleated_tiers":
        z = top
        for i in range(4):
            rr = R * (0.45 + 0.18 * i) * 0.98
            z -= height * 0.2
            b.turn(f"Pleated tier {i + 1}", [(0, z - 128), (rr * .55, z - 128), (rr * .96, z - 110), (rr, z - 20), (rr * .5, z)], (R, R, 0), glass, "shade", soft=3)
        b.rod("Stem", (R, R, z - 10), (R, R, top), 6, metal, "cord")
    elif typ == "ring_cluster":
        for rr, zz in ((R * .95, height * .28), (R * .72, height * .45), (R * .50, height * .62)):
            n = 36 if b.lod >= 2 else 12
            for k in range(n):
                p0 = (R + rr * math.cos(2 * math.pi * k / n), R + rr * math.sin(2 * math.pi * k / n), zz)
                p1 = (R + rr * math.cos(2 * math.pi * (k + 1) / n), R + rr * math.sin(2 * math.pi * (k + 1) / n), zz)
                b.rod("Ring", p0, p1, 9, metal, "ring")
            b.rod("Ring hanger", (R + rr, R, zz), (R, R, top), 2, metal, "cord")
        b.turn("Core globe", [(0, 0), (60, 30), (70, 70), (60, 110), (0, 140)], (R, R, height * 0.3), glass, "shade", soft=3)
    else:
        n = 11
        for k in range(n):
            a = 2 * math.pi * k / n
            rr = R * 0.7 * (0.3 + ((k * 3) % n) / n)
            x, y = R + rr * math.cos(a), R + rr * math.sin(a)
            ln = 180 + (k * 71) % 260
            b.rod("Cord", (x, y, top - ln - 40), (R, R, top), 2, metal, "cord")
            b.rod("Tube", (x, y, top - ln - 260), (x, y, top - ln - 40), 15, glass, "shade")
    _foot(b, R, R, metal, height - 40)



@lib("floor_lamp_arc", "living", "light", "Arc floor lamp", "lib", "Lighting",
     size={"width": (700, 1000, 1400), "height": (1600, 1900, 2200)}, roles=["metal", "shade", "base"], fields=[FOOT])
def floor_lamp_arc(b, width, height):
    metal, shade, base = b.m("metal", "black_metal"), b.m("shade", "lampshade_linen"), b.m("base", "marble_white")
    b.mesh("Marble base", g.rounded_box(260, 260, 60, 12, 2), (0, 0, 0), base, "base")
    sx, sy, sh_r = 130.0, 130.0, 150.0
    reach = width - 2 * sh_r - 160
    pts = []
    n = 14
    for k in range(n + 1):
        t = k / n
        pts.append((sx + reach * t, sy, 60 + (height - 60 - sh_r * 1.2) * math.sin(t * math.pi / 2) * (1 - 0.25 * t ** 2)))
    for p0, p1 in zip(pts, pts[1:]):
        b.rod("Arc", p0, p1, 9, metal, "arc")
    ex, _, ez = pts[-1]
    b.turn("Dome shade", [(0, 0), (sh_r * .5, 2), (sh_r * .9, sh_r * .55), (sh_r, sh_r), (0, sh_r)], (ex + sh_r, sy, ez - sh_r), shade, "shade", soft=3)
    _foot(b, 130, 130, metal, 60)



@lib("table_lamp_mushroom", "bedroom", "light", "Mushroom table lamp", "lib", "Lighting",
     size={"width": (250, 320, 420), "height": (350, 450, 600)}, roles=["shade", "base"], fields=[FOOT])
def table_lamp_mushroom(b, width, height):
    R = width / 2
    shade, base = b.m("shade", "frosted_glass"), b.m("base", "brass")
    b.turn("Base", [(R * .45, 0), (R * .45, 12), (R * .12, 30), (R * .12, height * .35)], (R, R, 0), base, "base", soft=2)
    b.turn("Mushroom shade", [(R * .2, height * .30), (R * .55, height * .33), (R, height * .62), (R * .92, height * .86), (R * .4, height * .985), (0, height)],
           (R, R, 0), shade, "shade", soft=4)
    b.rod("Neck", (R, R, height * .33), (R, R, height * .40), 9, base, "neck")
    b.turn("Finial", [(0, 0), (9, 0), (9, 10), (0, 12)], (R, R, height - 12), base, "finial")
    _foot(b, R, R, base)



# ================================================== kitchen =========================================================
@lib("kitchen_niche", "kitchen", "storage", "Open niche shelving unit", "lib", "Kitchen",
     size={"width": (300, 450, 700), "depth": (250, 330, 450), "height": (1200, 1800, 2200)}, roles=["carcass"], fields=[FOOT])
def kitchen_niche(b, width, depth, height):
    car = b.m("carcass", "walnut")
    t = 22.0
    b.panel("Side left", (0, 0, 0), (t, depth, height), car)
    b.panel("Side right", (width - t, 0, 0), (t, depth, height), car)
    b.panel("Back", (t, depth - 8, 0), (width - 2 * t, 8, height), car)
    n = 6
    for k in range(n + 1):
        b.panel(f"Shelf {k + 1}", (t, 0, k * (height - t) / n), (width - 2 * t, depth - 8, t), car)
    for k in range(0, n, 2):  # a cup on alternate shelves: it reads as a lived-in niche
        b.turn("Cup", [(0, 0), (34, 0), (38, 80), (32, 82), (0, 78)], (width / 2, depth * 0.45, k * (height - t) / n + t), FINISHES["light_white"], "decor", soft=2)
    _foot(b, width / 2, depth / 2, car)
