"""Furniture library part C: outdoor, entertainment, lighting. Real parts only; sizes in mm, India first."""

import math

from . import geom as g
from .finishes import FINISHES
from .lib_core import HANDLE_CH, LEG_OK, T, lib, shade_loop

C, L, I = "choice", "length", "int"


# ===================================================== OUTDOOR ===========================================
@lib("planter_box", "outdoor", "plant", "Planter box with planting", "lib", "Outdoor",
     size={"width": (400, 800, 1500), "depth": (300, 400, 600), "height": (350, 500, 900)},
     fields=[("body", "Body", C, ["slatted", "panel"]), ("planting", "Planting", C, ["soil", "shrubs"])], roles=["wood", "metal", "soil", "foliage"])
def planter_box(b, width, depth, height):
    W, D, H = width, depth, height
    wood, metal, soil, fol = b.m("wood", "teak"), b.m("metal", "black_metal"), b.m("soil", "walnut"), b.m("foliage", "foliage")
    body, plant = b.choice("body", ["slatted", "panel"], "slatted"), b.choice("planting", ["soil", "shrubs"], "shrubs")
    extra = 200.0 if plant == "shrubs" else 0.0
    hb = H - extra
    pt = 40.0
    for x in (0, W - pt):
        for y in (0, D - pt):
            b.solid("Corner post", (x, y, 0), (pt, pt, hb), metal, "post")
    zb = 40.0
    if body == "slatted":
        n = int((hb - zb) // 56)
        pitch = (hb - zb) / n
        for k in range(n):
            z = zb + k * pitch + 4
            for y in (2, D - 20):
                b.solid("Slat front/back", (pt, y, z), (W - 2 * pt, 18, pitch - 8), wood, "slat")
            for x in (2, W - 20):
                b.solid("Slat side", (x, pt, z), (18, D - 2 * pt, pitch - 8), wood, "slat")
    else:
        for y in (2, D - 20):
            b.panel("Panel front/back", (pt, y, zb), (W - 2 * pt, 18, hb - zb), wood)
        for x in (2, W - 20):
            b.panel("Panel side", (x, pt, zb), (18, D - 2 * pt, hb - zb), wood)
    b.panel("Base", (pt, pt, 20), (W - 2 * pt, D - 2 * pt, 18), wood)
    b.solid("Soil", (24, 24, 60), (W - 48, D - 48, hb - 40 - 60), soil, "soil")
    if plant == "shrubs":
        n = max(1, round(W / 330))
        bw = (W - 80) / n
        for i in range(n):
            b.cushion(f"Shrub {i + 1}", (bw - 20, D - 120, extra + 40), (50 + i * bw + 10, 60, hb - 40), fol, r=min(bw - 20, D - 120) * 0.4, rz=(extra + 40) * 0.45, role="foliage")


@lib("garden_bench", "outdoor", "chair", "Garden bench (slatted)", "lib", "Outdoor",
     size={"width": (1000, 1500, 2000), "depth": (500, 600, 700), "height": (800, 850, 950)},
     fields=[("frame", "Frame", C, ["metal", "wood"])], roles=["wood", "metal"])
def garden_bench(b, width, depth, height):
    W, D, H = width, depth, height
    wood, metal = b.m("wood", "teak"), b.m("metal", "black_metal")
    fm = metal if b.choice("frame", ["metal", "wood"], "metal") == "metal" else wood
    sz, lw = 440.0, 45.0
    for x in (0, W - lw):
        b.solid("Front leg", (x, 40, 0), (lw, lw, 640), fm, "leg")
        b.rod("Rear leg", (x + lw / 2, D - 130, 12), (x + lw / 2, D - 30, H - 24), lw / 2, fm, "leg", square=True)
        b.solid("Arm rest", (x, 40, 640), (lw, D - 140, 40), wood, "arm")
        b.solid("Seat rail", (x, 40, sz - 70), (lw, D - 170, 60), fm, "rail")
    for y in (60, D - 150):
        b.solid("Seat cross rail", (lw, y, sz - 70), (W - 2 * lw, 40, 60), fm, "rail")
    n = int((D - 190) // 72)
    for i in range(n):
        b.solid("Seat slat", (lw, 40 + i * 72, sz - 10), (W - 2 * lw, 60, 28), wood, "seat slat")
    for k, z in enumerate((H - 350.0, H - 240.0, H - 130.0)):
        ya = (D - 130) + 100 * (z / (H - 20))
        b.solid(f"Back slat {k + 1}", (lw, ya - 10, z), (W - 2 * lw, 22, 100), wood, "back slat", tilt=-6.0)


@lib("deck_chair", "outdoor", "chair", "Deck chair (reclining)", "lib", "Outdoor",
     size={"width": (550, 600, 680), "depth": (950, 1100, 1250), "height": (780, 900, 1000)}, roles=["wood", "fabric"])
def deck_chair(b, width, depth, height):
    W, D, H = width, depth, height
    wood, fab = b.m("wood", "teak"), b.m("fabric", "fabric_green")
    p0, p1, p2 = (0.06 * D, 0.38 * H), (0.52 * D, 0.27 * H), (0.96 * D, 0.96 * H)
    for x in (15, W - 15):
        b.rod("Sling rail front", (x, p0[0], p0[1]), (x, p1[0], p1[1]), 14, wood, "rail")
        b.rod("Sling rail back", (x, p1[0], p1[1]), (x, p2[0], p2[1]), 14, wood, "rail")
        b.rod("Front leg", (x, 0.12 * D, 12), (x, p0[0], p0[1]), 14, wood, "leg")
        b.rod("Rear leg", (x, 0.84 * D, 12), (x, p1[0], p1[1]), 14, wood, "leg")
        b.rod("Back strut", (x, 0.97 * D, 12), (x, 0.75 * D, 0.58 * H), 14, wood, "strut")
    b.rod("Front cross bar", (15, p0[0], p0[1]), (W - 15, p0[0], p0[1]), 12, wood, "crossbar")
    b.rod("Top cross bar", (15, p2[0], p2[1]), (W - 15, p2[0], p2[1]), 12, wood, "crossbar")
    top = [(p0[0], p0[1] + 20), (p1[0], p1[1] + 20), (p2[0], p2[1] + 20 - 10)]
    prof = top + [(y, z - 12) for y, z in top[::-1]]
    b.mesh("Canvas sling", g.extrude(prof, W - 60, "YZ"), (30, 0, 0), fab, "sling")


@lib("patio_umbrella", "outdoor", "decor", "Patio umbrella with base", "lib", "Outdoor",
     size={"width": (2000, 2700, 3500), "height": (2200, 2500, 2800)}, roles=["fabric", "wood", "metal"])
def patio_umbrella(b, width, height):
    W, H = width, height
    fab, wood, metal = b.m("fabric", "accent_terracotta"), b.m("wood", "teak"), b.m("metal", "black_metal")
    R, c = W / 2, W / 2
    apex = H - 60.0
    drop = min(500.0, 0.2 * W)
    prof = [(0, apex), (R * .2, apex - .05 * drop), (R * .55, apex - .38 * drop), (R * .85, apex - .78 * drop), (R, apex - drop), (R, apex - drop - 60),
            (R - 12, apex - drop - 60), (R - 12, apex - drop - 10), (R * .85 - 10, apex - .78 * drop - 12), (R * .55 - 8, apex - .38 * drop - 12),
            (R * .2 - 5, apex - .05 * drop - 12), (0, apex - 14)]
    b.shell("Canopy", prof, (c, c, 0), fab, "canopy", seg=8, smooth=False)
    b.turn("Base", [(0, 0), (250, 0), (250, 45), (80, 70), (0, 70)], (c, c, 0), metal, "base", seg=max(12, b.seg * 2))
    b.rod("Pole", (c, c, 70), (c, c, apex), 24, wood, "pole", r1=16)
    b.turn("Finial", [(0, 0), (22, 0), (30, 14), (14, 40), (0, 60)], (c, c, apex), metal, "finial", seg=max(8, b.seg))
    if b.lod >= 2:
        for k in range(8):
            a = 2 * math.pi * k / 8
            b.rod("Rib", (c, c, apex - 60), (c + (R - 30) * math.cos(a), c + (R - 30) * math.sin(a), apex - drop - 20), 6, metal, "rib")


# ===================================================== ENTERTAINMENT =====================================
def _bottle(b, name, x, y, z, s, mat):
    prof = [(0, 0), (34 * s, 0), (38 * s, 14 * s), (38 * s, 160 * s), (30 * s, 220 * s), (14 * s, 262 * s), (14 * s, 300 * s), (0, 300 * s)]
    b.turn(name, prof, (x, y, z), mat, "bottle", seg=max(8, b.seg))


@lib("bar_unit", "living", "storage", "Home bar unit with glass shelves", "lib", "Entertainment",
     size={"width": (900, 1200, 1500), "depth": (400, 450, 550), "height": (1500, 1800, 2000)},
     fields=[("back", "Back panel", C, ["mirror", "fluted", "plain"]), ("layout", "Base", C, ["cabinet", "wine_rack"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "top"])
def bar_unit(b, width, depth, height):
    W, D, H = width, depth, height
    hs, metal, top_m = b.choice("handle_style", HANDLE_CH, "bar"), b.m("hardware", "brass"), b.m("top", "walnut")
    back, layout = b.choice("back", ["mirror", "fluted", "plain"], "mirror"), b.choice("layout", ["cabinet", "wine_rack"], "cabinet")
    h1, ct = 870.0, 30.0
    if layout == "cabinet":
        b.cab(W, h1, D, [{"type": "shelves", "shelves": 1}] * max(1, round(W / 500)), shutters=True, plinth=True, name="Bar base", handle_style=hs)
    else:
        wl = max(300.0, W * 0.5)
        wr = W - wl
        b.cab(wl, h1, D, [{"type": "shelves", "shelves": 1}] * max(1, round(wl / 500)), at=(0, 0, 0), shutters=True, plinth=True, name="Bar base", handle_style=hs)
        b.cab(wr, h1, D, [{"type": "open"}], at=(wl, 0, 0), shutters=False, plinth=True, name="Wine rack carcass", handle_style="none")
        cols = max(1, int((wr - 2 * T) // 92))
        for r in range(3):
            zc = 100 + T + 38 + r * 230
            for c in range(cols):
                x = wl + T + 46 * (1 + 2 * c) + ((wr - 2 * T) - cols * 92) / 2
                b.rod(f"Wine bottle {r + 1}-{c + 1}", (x, 40, zc), (x, 40 + min(D - 100, 330), zc), 36, FINISHES["fabric_green"], "bottle")
        for r in range(1, 3):
            b.panel(f"Rack shelf {r}", (wl + T, 18, 100 + T + r * 230 - 12), (wr - 2 * T, D - 18 - 8, 12), b.m("carcass", "laminate_oak"))
    b.solid("Bar top", (0, -20, h1), (W, D + 20, ct), top_m, "countertop")
    z0, hu = h1 + ct, H - h1 - ct
    if back == "mirror":
        b.panel("Back mirror", (0, D - 12, z0), (W, 12, hu), FINISHES["chrome"], "mirror")
    elif back == "fluted":
        b.panel("Back backing", (0, D - 8, z0), (W, 8, hu), top_m)
        n = int(W // 50)
        for i in range(n):
            b.solid("Flute", (W / n * i + 4, D - 8 - 18, z0), (W / n - 8, 18, hu), top_m, "fluting")
    else:
        b.panel("Back panel", (0, D - 18, z0), (W, 18, hu), top_m)
    zs = [z0 + hu * 0.34, z0 + hu * 0.68]
    s = max(0.45, min(1.0, (hu * 0.30 - 20) / 300))
    for k, z in enumerate(zs):
        b.solid(f"Glass shelf {k + 1}", (30, D - 18 - 200, z), (W - 60, 200, 8), FINISHES["clear_glass"], "glass shelf")
        for x in (50, W - 62):
            b.solid(f"Shelf bracket {k + 1}", (x, D - 18 - 170, z - 12), (12, 170, 12), metal, "bracket")
    nb = min(int((W - 160) // 95), 4 if b.lod == 1 else 12)
    for i in range(nb):
        _bottle(b, f"Bottle {i + 1}", 100 + (W - 200) * (i + 0.5) / nb, D - 18 - 100, zs[0] + 8, s, FINISHES["fabric_green" if i % 2 else "walnut"])
    for i in range(max(1, nb // 2)):
        _bottle(b, f"Bottle top {i + 1}", 160 + (W - 320) * (i + 0.5) / max(1, nb // 2), D - 18 - 100, zs[1] + 8, s * 0.9, FINISHES["brass"])


@lib("gaming_desk", "study", "table", "Gaming desk with monitor shelf", "lib", "Entertainment",
     size={"width": (1400, 1600, 2000), "depth": (650, 750, 850), "height": (900, 1000, 1200)},
     roles=["top", "legs", "hardware"])
def gaming_desk(b, width, depth, height):
    W, D, H = width, depth, height
    top_m, frame, metal = b.m("top", "black_metal"), b.m("legs", "black_metal"), b.m("hardware", "chrome")
    led = FINISHES["led_emitter"]
    th, tt = 750.0, 30.0
    b.solid("Desk top", (0, 0, th - tt), (W, D, tt), top_m, "table top")
    for x in (60, W - 100):
        b.solid("Foot bar", (x, 40, 0), (40, D - 80, 40), frame, "leg")
        b.solid("Upright", (x, D / 2 - 20, 40), (40, 40, th - tt - 40), frame, "leg")
        b.rod("Brace", (x + 20, 60, 40), (x + 20, D / 2, th - tt - 60), 10, frame, "brace")
    b.solid("Cross bar", (60, D / 2 - 20, 200), (W - 120, 30, 30), frame, "rail")
    sh = H - 20.0
    b.solid("Monitor shelf", (W * 0.1, D - 270, sh), (W * 0.8, 250, 20), top_m, "shelf")
    for x in (W * 0.1 + 20, W * 0.9 - 50):
        b.solid("Riser post", (x, D - 250, th), (30, 30, sh - th), frame, "riser")
    b.solid("LED strip shelf", (W * 0.1 + 30, D - 270 - 4, sh - 6), (W * 0.8 - 60, 6, 6), led, "light strip")
    b.solid("LED strip desk", (30, D - 14, th - tt - 8), (W - 60, 6, 6), led, "light strip")
    b.solid("Cable tray", (W * 0.2, D - 120, th - tt - 70), (W * 0.6, 80, 50), frame, "cable tray")
    b.turn("Cup holder", [(0, 0), (34, 0), (34, 90), (38, 96), (0, 96)], (W - 90, 110, th), metal, "cup holder", seg=max(8, b.seg))
    b.rod("Headset hook", (W - 150, 60, th - tt), (W - 150, 60, th - tt - 70), 8, metal, "hook")
    b.rod("Headset hook arm", (W - 150, 60, th - tt - 70), (W - 150, 110, th - tt - 70), 8, metal, "hook")


# ===================================================== LIGHTING ==========================================
def _bulb(b, cx, cy, z):
    b.turn("Bulb", [(0, 0), (16, 8), (28, 30), (16, 56), (0, 62)], (cx, cy, z), FINISHES["led_emitter"], "bulb", seg=max(8, b.seg))


@lib("pendant", "any", "light", "Pendant light", "lib", "Lighting",
     size={"width": (200, 400, 900), "height": (400, 900, 1800)},
     fields=[("shade", "Shade", C, ["dome", "drum", "globe", "cone"])], roles=["shade", "fitting", "cord"])
def pendant(b, width, height):
    W, H = width, height
    R, kind = W / 2, b.choice("shade", ["dome", "drum", "globe", "cone"], "dome")
    sm, fit, cord = b.m("shade", "lampshade_linen" if kind != "globe" else "frosted_glass"), b.m("fitting", "brass"), b.m("cord", "black_metal")
    hs = {"dome": 0.7 * R * 1.4, "drum": 0.8 * R * 1.2, "cone": 0.9 * R * 1.4, "globe": 2 * R}[kind]
    hs = min(hs, H - 150)
    b.shell(f"Pendant shade ({kind})", shade_loop(kind, R, hs), (R, R, 0), sm, "shade")
    _bulb(b, R, R, max(0.0, hs * 0.35))
    b.rod("Cord", (R, R, hs - 4), (R, R, H - 30), 3, cord, "cord")
    b.turn("Ceiling canopy", [(0, 0), (60, 0), (64, 10), (60, 30), (0, 30)], (R, R, H - 30), fit, "canopy", seg=max(8, b.seg))


@lib("floor_lamp", "any", "light", "Floor lamp", "lib", "Lighting",
     size={"width": (250, 400, 600), "height": (1400, 1650, 1900)},
     fields=[("type", "Type", C, ["column", "tripod", "torchiere"])], roles=["shade", "fitting"])
def floor_lamp(b, width, height):
    W, H = width, height
    R = W / 2
    typ = b.choice("type", ["column", "tripod", "torchiere"], "column")
    sm, fit = b.m("shade", "lampshade_linen"), b.m("fitting", "black_metal")
    hs = W * 0.55
    c = R
    if typ == "torchiere":
        out = [(R * .25, 0), (R * .62, hs * .3), (R * .9, hs * .7), (R, hs)]
        b.shell("Uplight bowl", out + [(r - 2.5, z) for r, z in out[::-1]], (c, c, H - hs), sm, "shade")
        _bulb(b, c, c, H - hs + 10)
    else:
        b.shell("Floor lamp shade", shade_loop("drum", R, hs), (c, c, H - hs), sm, "shade")
        _bulb(b, c, c, H - hs + 20)
    if typ == "tripod":
        zt = H * 0.62
        rl = R * 0.84
        for a in (90, 210, 330):
            b.rod("Tripod leg", (c, c, zt), (c + rl * math.cos(math.radians(a)), c + rl * math.sin(math.radians(a)), 6), 11, fit, "leg")
        b.rod("Pole", (c, c, zt), (c, c, H - hs + 20), 9, fit, "pole")
    else:
        rb = min(130.0, R * 0.8)
        b.turn("Base", [(0, 0), (rb, 0), (rb, 14), (rb * .5, 34), (0, 34)], (c, c, 0), fit, "base")
        b.rod("Pole", (c, c, 30), (c, c, H - hs + 20), 12, fit, "pole")


@lib("table_lamp", "any", "light", "Table lamp", "lib", "Lighting",
     size={"width": (200, 300, 450), "height": (300, 500, 700)},
     fields=[("type", "Type", C, ["drum", "cone", "globe_base"])], roles=["shade", "fitting"])
def table_lamp(b, width, height):
    W, H = width, height
    R = W / 2
    typ = b.choice("type", ["drum", "cone", "globe_base"], "drum")
    sm, fit = b.m("shade", "lampshade_linen"), b.m("fitting", "brass")
    hs = H * 0.36
    hb = H - hs - 10
    rb = R * 0.8 if typ == "globe_base" else R * 0.42
    if typ == "globe_base":
        prof = [(0, 0), (rb * .4, 0), (rb * .85, hb * .22), (rb, hb * .5), (rb * .8, hb * .8), (rb * .3, hb * .97), (0, hb)]
    else:
        prof = [(0, 0), (rb, 0), (rb, hb * .12), (rb * .6, hb * .45), (rb * .4, hb)]
        prof.append((0, hb))
    b.turn("Lamp base", prof, (R, R, 0), fit, "base", soft=4 if typ == "globe_base" else 0)
    b.rod("Neck", (R, R, hb - 4), (R, R, H - hs * 0.4), 7, fit, "neck")
    b.shell("Lamp shade", shade_loop("cone" if typ == "cone" else "drum", R, hs), (R, R, H - hs), sm, "shade")
    _bulb(b, R, R, H - hs + 6)


@lib("wall_sconce", "any", "light", "Wall sconce", "lib", "Lighting",
     size={"width": (100, 160, 350), "depth": (100, 200, 400), "height": (150, 250, 450)},
     fields=[("type", "Type", C, ["cylinder", "half_moon", "swing_arm", "globe"])], roles=["shade", "fitting"])
def wall_sconce(b, width, depth, height):
    W, D, H = width, depth, height
    typ = b.choice("type", ["cylinder", "half_moon", "swing_arm", "globe"], "cylinder")
    sm, fit = b.m("shade", "frosted_glass"), b.m("fitting", "brass")
    cx = W / 2
    pw, ph = min(W, 90.0), min(H, 120.0)
    zc = H * 0.5
    b.solid("Wall plate", (cx - pw / 2, D - 8, zc - ph / 2), (pw, 8, ph), fit, "plate")
    yw = D - 8
    if typ == "cylinder":
        r = min(W / 2, (D - 8) / 2)
        hs = H * 0.8
        b.shell("Cylinder shade", shade_loop("drum", r, hs, t=2.0), (cx, yw - r, H * 0.1), sm, "shade")
        for nm, zc_ in (("Cap bottom", H * 0.1 - 6), ("Cap top", H * 0.1 + hs)):
            b.turn(nm, [(0, 0), (r, 0), (r, 6), (0, 6)], (cx, yw - r, zc_), fit, "cap", seg=max(8, b.seg))
    elif typ == "half_moon":
        r = min(W / 2, D - 8)
        hs = H * 0.8
        pts = [(cx + r * math.cos(math.radians(a)), yw - r * math.sin(math.radians(a))) for a in range(0, 181, 15)]
        b.mesh("Half-moon shade", g.extrude(pts, hs, "XY"), (0, 0, H * 0.1), sm, "shade", smooth=True)
        b.mesh("Cap bottom", g.extrude(pts, 6, "XY"), (0, 0, H * 0.1 - 6), fit, "cap", smooth=True)
        if H * 0.1 + hs + 6 <= H:
            b.mesh("Cap top", g.extrude(pts, 6, "XY"), (0, 0, H * 0.1 + hs), fit, "cap", smooth=True)
    elif typ == "swing_arm":
        rs = min(W / 2, (D - 8) * 0.3)
        hs = H * 0.3
        ar = (D - 8) - rs - 5
        b.rod("Arm", (cx, yw, zc), (cx, yw - ar, zc), 7, fit, "arm")
        b.rod("Arm joint", (cx, yw - ar, zc), (cx, yw - ar, zc - hs * 0.5), 6, fit, "arm")
        b.shell("Arm shade", shade_loop("dome", rs, hs), (cx, yw - ar - 0, zc - hs * 1.0), sm, "shade")
    else:
        rg = max(30.0, min(W, D - 30, H * 0.9) / 2)
        ar = max(20.0, (D - 8) - 2 * rg - 5)
        b.rod("Arm", (cx, yw, zc), (cx, yw - ar, zc), 7, fit, "arm")
        b.shell("Globe shade", shade_loop("globe", rg, 2 * rg), (cx, yw - ar - rg, max(0.0, zc - rg)), sm, "shade")
        _bulb(b, cx, yw - ar - rg, max(0.0, zc - rg) + rg - 31)
