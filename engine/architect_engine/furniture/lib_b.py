"""Furniture library part B: kitchen, bathroom, office, hallway, prayer room. Real parts only; sizes in mm, India first."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES
from .lib_core import MIRROR, HANDLE_CH, LEG_OK, T, framed_mirror, lib, outline, pedestal, shell_mesh

C, L, I = "choice", "length", "int"


# ===================================================== KITCHEN ===========================================
def _base_run(b, x0, W, D, H, bank, hs, z0=0.0):
    """Base cabinets for a run: one carcass of shutter modules, with an optional centred bank of 3 drawers."""
    k = b.std["kitchen"]
    toe = k["toe_kick_mm"]
    n = max(1, round(W / 600))
    mw = W / n
    if bank == "centre" and n >= 3:
        left = (n - 1) // 2
        right = n - 1 - left
        spans = [(0.0, left * mw, "shut"), (left * mw, mw, "drawers"), ((left + 1) * mw, right * mw, "shut")]
    else:
        spans = [(0.0, W, "shut")]
    for i, (x, w, kind) in enumerate(spans):
        if w < 150:
            continue
        if kind == "drawers":
            b.cab(w, H, D, [{"type": "drawers", "drawers": 3}], at=(x0 + x, 0, z0), shutters=False, external_drawers=True, wet=True, toe=toe,
                  name="Drawer base", handle_style=hs)
        else:
            m = max(1, round(w / 600))
            b.cab(w, H, D, [{"type": "shelves", "shelves": 1}] * m, at=(x0 + x, 0, z0), shutters=True, wet=True, toe=toe, name="Base cabinets", handle_style=hs)


@lib("kitchen_tall", "kitchen", "kitchen", "Tall kitchen cabinet (pantry / oven)", "lib", "Kitchen",
     size={"width": (450, 600, 900), "depth": (500, 560, 650), "height": (2000, 2200, 2400)},
     fields=[("layout", "Layout", C, ["pantry", "oven"]), ("handle_style", "Handles", C, HANDLE_CH)], roles=["carcass", "shutter", "hardware"])
def kitchen_tall(b, width, depth, height):
    W, D, H = width, depth, height
    hs, layout = b.choice("handle_style", HANDLE_CH, "profile"), b.choice("layout", ["pantry", "oven"], "pantry")
    toe = b.std["kitchen"]["toe_kick_mm"]
    if layout == "pantry":
        b.cab(W, H, D, [{"type": "shelves", "shelves": 5}], shutters=True, toe=toe, name="Pantry unit", handle_style=hs, wet=True)
        return
    dark, glass, metal = FINISHES["black_metal"], FINISHES["clear_glass"], b.m("hardware", "brushed_steel")
    b.cab(W, 700, D, [{"type": "drawers", "drawers": 2}], at=(0, 0, 0), shutters=False, external_drawers=True, toe=toe, name="Drawer base", handle_style=hs)
    for name, z, h in (("Oven", 700.0, 600.0), ("Microwave", 1300.0, 400.0)):
        b.cab(W, h, D, [{"type": "open"}], at=(0, 0, z), shutters=False, plinth=False, name=f"{name} niche", handle_style="none")
        iw, ih = W - 2 * T - 6, h - 2 * T - 6
        b.solid(f"{name} body", (T + 3, 60, z + T + 3), (iw, D - 150, ih), dark, "appliance")
        b.solid(f"{name} door glass", (T + 3 + 25, 52, z + T + 3 + 25), (iw - 50, 8, ih * 0.62), glass, "appliance glass")
        b.rod(f"{name} handle", (T + 3 + 40, 40, z + T + 3 + ih - 22), (T + 3 + iw - 40, 40, z + T + 3 + ih - 22), 9, metal, "handle")
    b.cab(W, H - 1700, D, [{"type": "shelves", "shelves": 1}], at=(0, 0, 1700), shutters=True, plinth=False, name="Top cupboard", handle_style=hs)


@lib("kitchen_run", "kitchen", "kitchen", "Kitchen run (base + wall + counter)", "lib", "Kitchen",
     size={"width": (1800, 3000, 4800), "depth": (550, 600, 650), "height": (2000, 2100, 2300)},
     fields=[("drawer_bank", "Drawer bank", C, ["centre", "none"]), ("handle_style", "Handles", C, HANDLE_CH),
             ("splash", "Splashback", C, ["stone", "tile"]), ("fittings", "Hob, sink, tap and hood", C, ["yes", "no"]),
             ("end", "Run end", C, ["square", "curved"])],
     roles=["carcass", "shutter", "hardware", "counter"])
def kitchen_run(b, width, depth, height):
    W, D, H = width, depth, height
    k = b.std["kitchen"]
    hs, bank = b.choice("handle_style", HANDLE_CH, "profile"), b.choice("drawer_bank", ["centre", "none"], "centre")
    ct, total, ov = k["counter_mm"], k["counter_height_mm"], k["counter_overhang_mm"]
    counter = b.m("counter", "quartz_white")
    splash = counter if b.choice("splash", ["stone", "tile"], "stone") == "stone" else b.m("splash", "tile_grey")  # full stone splashback
    curved = b.choice("end", ["square", "curved"], "square") == "curved" and W >= 2100
    _base_run(b, 0.0, W - 600 if curved else W, D, total - ct, bank, hs)
    if curved:  # a rounded end unit closes the run (references 01, 17)
        b.mesh("Curved end unit", g.rounded_box(600, D, total - ct, 290, 8, rz=0), (W - 600, 0, 0), b.m("shutter", "walnut"), "shutter", smooth=True)
    b.solid("Countertop", (0, -ov, total - ct), (W, D + ov, ct), counter, "countertop")
    zw, wd = k["wall_mount_height_mm"], k["wall_depth_mm"]
    b.panel("Backsplash", (0, D - 10, total), (W, 10, zw - total), splash)
    if b.choice("fittings", ["yes", "no"], "yes") == "yes" and W >= 1800:
        black, steel, brass = FINISHES["black_metal"], FINISHES["brushed_steel"], b.m("hardware", "brass")
        hx = W * 0.68
        hy = D * 0.1
        b.solid("Hob", (hx - 290, hy, total), (580, 460, 8), black, "hob")
        for i, (dx, dy) in enumerate(((-140, 115), (140, 115), (-140, 345), (140, 345))):  # four burner rings
            b.turn(f"Burner {i + 1}", [(0, 0), (70, 0), (70, 3), (0, 3)], (hx + dx, hy + dy, total + 8), steel, "hob ring")
        sx = W * 0.28
        b.solid("Sink", (sx - 380, D * 0.18, total), (760, 440, 6), steel, "sink")
        b.solid("Sink drainer grooves", (sx + 40, D * 0.18 + 30, total + 6), (300, 380, 2), black, "sink")
        b.rod("Tap stem", (sx - 380 + 40, D - 90, total), (sx - 380 + 40, D - 90, total + 280), 14, brass, "tap")
        b.rod("Tap spout", (sx - 380 + 40, D - 90, total + 280), (sx - 380 + 40, D - 260, total + 250), 11, brass, "tap")
        b.mesh("Hood housing", g.rounded_box(760, 460, H - zw - 120, 150, 8, rz=0), (hx - 380, D - 470, zw + 120),
               b.m("shutter", "walnut"), "hood", smooth=True)
    n = max(1, round(W / 600))
    b.cab(W, H - zw, wd, [{"type": "shelves", "shelves": 1}] * n, at=(0, D - wd, zw), shutters=True, plinth=False, name="Wall cabinets", handle_style=hs)


@lib("kitchen_island", "kitchen", "kitchen", "Kitchen island with breakfast overhang", "lib", "Kitchen",
     size={"width": (1200, 2000, 3000), "depth": (800, 1000, 1200), "height": (850, 920, 1000)},
     fields=[("drawer_bank", "Drawer bank", C, ["centre", "none"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "counter"])
def kitchen_island(b, width, depth, height):
    W, D, H = width, depth, height
    hs, bank = b.choice("handle_style", HANDLE_CH, "profile"), b.choice("drawer_bank", ["centre", "none"], "centre")
    counter, back = b.m("counter", "marble_white"), b.m("shutter", "walnut")
    bd, tt = 600.0, 40.0
    _base_run(b, 0.0, W, bd, H - tt, bank, hs)
    b.panel("Seating side panel", (0, bd, 100), (W, 18, H - tt - 100), back)
    b.mesh("Island top", g.rounded_box(W, D + 20, tt, 55, 8, rz=tt * 0.35), (0, -20, H - tt), counter, "countertop", smooth=True)
    for nm, x in (("Waterfall end - left", 0.0), ("Waterfall end - right", W - 40.0)):  # stone falls to the floor at both ends
        b.solid(nm, (x, -20, 0), (40, bd + 20, H - tt), counter, "countertop")
    ov = D - bd - 18
    nb = int(W // 800) + 2
    for i in range(nb):
        x = 60 + (W - 160) * i / (nb - 1)
        b.solid("Bracket", (x, bd + 18, H - tt - 70), (40, min(300.0, ov - 20), 70), FINISHES["black_metal"], "bracket")


@lib("breakfast_counter", "kitchen", "table", "Breakfast counter (wall bar)", "lib", "Kitchen",
     size={"width": (1000, 1600, 2400), "depth": (350, 450, 550), "height": (950, 1050, 1150)},
     fields=[("leg_style", "Legs", C, LEG_OK)], roles=["top", "legs", "hardware"])
def breakfast_counter(b, width, depth, height):
    W, D, H = width, depth, height
    top_m, leg_m, metal = b.m("top", "walnut"), b.m("legs", "black_metal"), b.m("hardware", "brass")
    ls = b.choice("leg_style", LEG_OK, "metal_round")
    tt = 38.0
    b.solid("Counter top", (0, 0, H - tt), (W, D, tt), top_m, "countertop")
    for x in (60, W - 60):
        b.leg(ls, H - tt, 55, (x, 60), leg_m)
        b.solid("Wall bracket", (x - 20, 100, H - tt - 40), (40, D - 100, 40), leg_m, "bracket")
    b.rod("Foot rail", (60, 60, 230), (W - 60, 60, 230), 20, metal, "foot rail")
    b.solid("Wall plate", (60, D - 20, H - tt - 90), (W - 120, 20, 90), leg_m, "wall plate")


# ===================================================== BATHROOM ==========================================
@lib("vanity_basin", "bathroom", "sanitary", "Vanity with basin and tap", "lib", "Bathroom",
     size={"width": (600, 900, 1500), "depth": (400, 480, 550), "height": (1000, 1060, 1250)},
     fields=[("basin", "Basin", C, ["vessel_round", "vessel_square", "shell", "stone_trough"]), ("fronts", "Fronts", C, ["doors", "drawers"]),
             ("mount", "Mounting", C, ["floor", "wall_hung"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "counter"])
def vanity_basin(b, width, depth, height):
    W, D, H = width, depth, height
    hs, basin = b.choice("handle_style", HANDLE_CH, "bar"), b.choice("basin", ["vessel_round", "vessel_square", "shell", "stone_trough"], "vessel_round")
    fronts, mount = b.choice("fronts", ["doors", "drawers"], "doors"), b.choice("mount", ["floor", "wall_hung"], "floor")
    counter, chrome, cer = b.m("counter", "quartz_white"), b.m("hardware", "chrome"), b.m("ceramic", "porcelain_white")
    ct, tap_h = 30.0, 260.0
    zc = H - tap_h
    z0 = 250.0 if mount == "wall_hung" else 0.0
    ch = zc - ct - z0
    if fronts == "drawers":
        b.cab(W, ch, D, [{"type": "drawers", "drawers": 2}], at=(0, 0, z0), shutters=False, external_drawers=True, plinth=mount == "floor", wet=True,
              name="Vanity", handle_style=hs)
    else:
        b.cab(W, ch, D, [{"type": "shelves", "shelves": 1}] * max(1, round(W / 600)), at=(0, 0, z0), shutters=True, plinth=mount == "floor", wet=True,
              name="Vanity", handle_style=hs)
    b.solid("Vanity top", (0, -20, zc - ct), (W, D + 20, ct), counter, "countertop")
    b.solid("Stone upstand", (0, D - 14, zc), (W, 14, 100), counter, "countertop")
    cx, cy, bh = W / 2, D / 2 - 20, 130.0
    if basin in ("vessel_round", "shell"):
        r = min(220.0 if basin == "vessel_round" else 270.0, W * 0.36, D * 0.5 - 20)
        prof = [(0, 0), (r * .45, 0), (r * .78, bh * .45), (r, bh), (r - 12, bh), (r * .72, bh * .55), (r * .3, bh * .2), (0, bh * .2)]
        if basin == "shell":  # a shallow shell-shaped dish with a rolled rim
            prof = [(0, 0), (r * .55, 0), (r * .9, bh * .30), (r, bh * .58), (r - 12, bh * .58), (r * .85, bh * .30), (r * .5, bh * .10), (0, bh * .10)]
        b.turn("Vessel basin", prof, (cx, cy, zc), cer, "basin", soft=3 if basin == "shell" else 0)
    else:
        trough = basin == "stone_trough"
        cer = counter if trough else cer  # a long stone trough in the stone top
        sw, sd = (min(W * 0.85, 900.0), min(300.0, D - 110)) if trough else (min(520.0, W * 0.7), min(380.0, D - 90))
        b.solid("Basin floor", (cx - sw / 2, cy - sd / 2, zc), (sw, sd, 22), cer, "basin")
        b.solid("Basin wall front", (cx - sw / 2, cy - sd / 2, zc + 22), (sw, 14, bh - 22), cer, "basin")
        b.solid("Basin wall back", (cx - sw / 2, cy + sd / 2 - 14, zc + 22), (sw, 14, bh - 22), cer, "basin")
        b.solid("Basin wall L", (cx - sw / 2, cy - sd / 2 + 14, zc + 22), (14, sd - 28, bh - 22), cer, "basin")
        b.solid("Basin wall R", (cx + sw / 2 - 14, cy - sd / 2 + 14, zc + 22), (14, sd - 28, bh - 22), cer, "basin")
    yt = D - 50
    b.rod("Tap stem", (cx, yt, zc), (cx, yt, zc + tap_h - 14), 14, chrome, "tap")
    b.rod("Tap spout", (cx, yt, zc + tap_h - 14), (cx, yt - 150, zc + tap_h - 14), 14, chrome, "tap")
    b.rod("Tap lever", (cx, yt, zc + 60), (cx + 70, yt, zc + 60), 8, chrome, "tap")


@lib("mirror_cabinet", "bathroom", "storage", "Bathroom mirror cabinet", "lib", "Bathroom",
     size={"width": (450, 600, 1000), "height": (600, 750, 900), "depth": (100, 140, 170)},
     fields=[("shape", "Shape", C, ["rect", "arch", "round"]), ("lit", "Lighting", C, ["none", "led"])], roles=["carcass", "hardware"])
def mirror_cabinet(b, width, height, depth):
    W, H, D = width, height, depth
    carc, metal, mir = b.m("carcass", "laminate_white"), b.m("hardware", "chrome"), FINISHES[MIRROR]
    shape, lit = b.choice("shape", ["rect", "arch", "round"], "rect"), b.choice("lit", ["none", "led"], "none")
    t = 12.0
    if shape == "rect":
        b.panel("Side L", (0, 0, 0), (t, D, H), carc)
        b.panel("Side R", (W - t, 0, 0), (t, D, H), carc)
        b.panel("Top", (t, 0, H - t), (W - 2 * t, D, t), carc)
        b.panel("Bottom", (t, 0, 0), (W - 2 * t, D, t), carc)
        b.panel("Back", (t, D - 6, t), (W - 2 * t, 6, H - 2 * t), carc)
        b.panel("Shelf", (t, 20, H / 2), (W - 2 * t, D - 26, t), carc)
        nd = 1 if W <= 650 else 2
        dw = W / nd
        for i in range(nd):
            b.panel(f"Mirror door {i + 1}", (i * dw + 1, -8, 1), (dw - 2, 8, H - 2), mir, "mirror")
        b.solid("Door pull", (W / 2 - 6 if nd == 2 else W - 40, -16, H / 2 - 40), (12, 8, 80), metal, "handle")
    else:
        b.mesh("Cabinet body", g.extrude(outline(shape, W, H, max(6, b.seg)), D - 6, "XZ"), (0, 6, 0), carc, "carcass")
        b.mesh("Mirror", g.extrude(outline(shape, W - 40, H - 40, max(6, b.seg)), 6, "XZ"), (20, 0, 20), mir, "mirror")
        b.panel("Inner shelf", (W * 0.2, 24, H * 0.3), (W * 0.6, D - 36, 12), carc)
        b.solid("Wall cleat", (W * 0.25, D - 6, H * 0.75), (W * 0.5, 6, 30), metal, "cleat")
        b.turn("Pull knob", [(0, 0), (8, 0), (8, 14), (13, 18), (0, 22)], (W / 2, 0, H * 0.12), metal, "handle", seg=max(8, b.seg))
    if lit == "led":
        b.solid("LED strip", (W * 0.15, 4, H - 40), (W * 0.7, 6, 6), FINISHES["led_emitter"], "light strip")


@lib("shower_partition", "bathroom", "sanitary", "Shower glass partition", "lib", "Bathroom",
     size={"width": (800, 1000, 1500), "height": (1800, 1950, 2100), "depth": (400, 900, 1200)},
     fields=[("type", "Type", C, ["hinged", "fixed", "sliding", "corner"])], roles=["hardware"])
def shower_partition(b, width, height, depth):
    W, H, D = width, height, depth
    metal, glass = b.m("hardware", "brushed_steel"), FINISHES["clear_glass"]
    typ = b.choice("type", ["hinged", "fixed", "sliding", "corner"], "hinged")
    gh = H - 40
    b.solid("Floor channel", (0, 0, 0), (W, 30, 20), metal, "channel")
    if typ == "fixed":
        b.solid("Glass panel", (0, 11, 20), (W, 8, gh - 20), glass, "glass")
        b.solid("Support bar", (W * 0.7, 15, H - 70), (14, 14, 70), metal, "support")
        b.solid("Header bar", (0, 8, H - 40), (W, 14, 14), metal, "support")
    elif typ == "sliding":
        pw = W / 2 + 40
        b.solid("Top track", (0, 0, H - 40), (W, 40, 40), metal, "track")
        b.solid("Glass panel fixed", (0, 6, 20), (pw, 8, gh - 20), glass, "glass")
        b.solid("Glass panel sliding", (W - pw, 22, 20), (pw, 8, gh - 20), glass, "glass")
        b.solid("Sliding pull", (W - pw + 40, 12, 900), (14, 40, 220), metal, "handle")
    else:
        fw = W * 0.4
        b.solid("Glass panel fixed", (0, 11, 20), (fw, 8, gh - 20), glass, "glass")
        b.solid("Glass door", (fw + 4, 11, 20), (W - fw - 4, 8, gh - 20), glass, "glass")
        for z in (200.0, H - 340):
            b.solid("Hinge", (fw - 4, 4, z), (16, 22, 80), metal, "hinge")
        b.rod("Door handle", (W - 100, -20, 900), (W - 100, -20, 1200), 9, metal, "handle")
        if typ == "corner":
            b.solid("Return glass panel", (0, 11, 20), (8, D - 11, gh - 20), glass, "glass")
            b.solid("Return channel", (0, 0, 0), (30, D, 20), metal, "channel")


@lib("towel_rail", "bathroom", "sanitary", "Towel rail", "lib", "Bathroom",
     size={"width": (300, 600, 900), "height": (100, 700, 1400), "depth": (80, 110, 180)},
     fields=[("type", "Type", C, ["single_bar", "double_bar", "ladder"])], roles=["hardware"])
def towel_rail(b, width, height, depth):
    W, H, D = width, height, depth
    metal = b.m("hardware", "chrome")
    typ = b.choice("type", ["single_bar", "double_bar", "ladder"], "single_bar")
    if typ == "ladder":
        rw = 16.0
        for x in (rw, W - rw):
            b.rod("Ladder post", (x, D / 2, 0), (x, D / 2, H), rw, metal, "post")
        n = max(2, int(H // 150))
        for k in range(n):
            z = 60 + (H - 120) * k / max(1, n - 1)
            b.rod("Ladder rung", (rw, D / 2, z), (W - rw, D / 2, z), 11, metal, "rung")
        return
    bars = 1 if typ == "single_bar" else 2
    hp = min(H, 100.0 + 120 * (bars - 1))
    for x in (30, W - 30):
        b.solid("Wall plate", (x - 18, D - 6, 0), (36, 6, hp), metal, "plate")
        for k in range(bars):
            z = hp / 2 + (k - (bars - 1) / 2) * 120
            b.rod("Bracket", (x, D - 6, z), (x, 18 + 0, z), 8, metal, "bracket")
    for k in range(bars):
        z = hp / 2 + (k - (bars - 1) / 2) * 120
        b.rod("Rail bar", (30, 18, z), (W - 30, 18, z), 11, metal, "rail")


@lib("wc_fitting", "bathroom", "plumbing fixture", "WC (water closet) fitting", "lib", "Bathroom",
     size={"width": (340, 370, 420), "depth": (520, 650, 720), "height": (700, 780, 850)},
     fields=[("type", "Type", C, ["close_coupled", "wall_hung"])], roles=["ceramic", "fitting"])
def wc_fitting(b, width, depth, height):
    W, D, H = width, depth, height
    cer, chrome = b.m("ceramic", "porcelain_white"), b.m("fitting", "chrome")
    typ = b.choice("type", ["close_coupled", "wall_hung"], "close_coupled")

    def slab(name, w, ln, x, y, z, h, mat, role):
        b.mesh(name, g.rounded_box(w, ln, h, w * 0.48, 3, rz=min(h * 0.4, 36.0)), (x, y, z), mat, role, smooth=True)  # soft eased top edge
    if typ == "close_coupled":
        cd = 190.0
        bl = D - cd + 40
        slab("Pedestal", W * 0.6, bl * 0.6, W * 0.2, bl * 0.12, 0, 270, cer, "pedestal")
        slab("Pan", W, bl, 0, 0, 260, 160, cer, "pan")
        slab("Seat", W * 0.96, bl * 0.97, W * 0.02, 0, 420, 22, FINISHES["white_paint"], "seat")
        b.solid("Cistern", (W * 0.03, D - cd, 400), (W * 0.94, cd, H - 400 - 25), cer, "cistern")
        b.solid("Cistern lid", (W * 0.01, D - cd - 4, H - 25), (W * 0.98, cd + 4, 25), cer, "cistern")
        b.turn("Flush button", [(0, 0), (26, 0), (26, 6), (0, 6)], (W / 2, D - cd / 2, H - 6), chrome, "flush button", seg=max(8, b.seg))
    else:
        bl = D - 50
        slab("Pan", W, bl, 0, 0, 260, 160, cer, "pan")
        slab("Seat", W * 0.96, bl * 0.97, W * 0.02, 0, 420, 22, FINISHES["white_paint"], "seat")
        b.panel("Wall panel", (0, D - 50, 0), (W, 50, H - 80), FINISHES["laminate_white"], "wall panel")
        b.solid("Flush plate", (W / 2 - 100, D - 58, H - 280), (200, 8, 120), chrome, "flush plate")


# ===================================================== OFFICE ============================================
@lib("l_desk", "study", "table", "L-shaped office desk", "lib", "Home office",
     size={"width": (1400, 1600, 2200), "depth": (1200, 1500, 2000), "height": (720, 750, 780)},
     fields=[("desk_depth", "Main desk depth", L, None), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["top", "carcass", "shutter", "hardware"])
def l_desk(b, width, depth, height):
    W, D, H = width, depth, height
    top_m, carc, front, metal = b.m("top", "oak"), b.m("carcass", "laminate_grey"), b.m("shutter", "laminate_grey"), b.m("hardware", "black_metal")
    hs, dd = b.choice("handle_style", HANDLE_CH, "profile"), b.num("desk_depth", 700, 550, 900)
    rw, tt = 600.0, 30.0
    poly = [(0, 0), (W, 0), (W, dd), (rw, dd), (rw, D), (0, D)]
    b.mesh("Desk top", g.extrude(poly, tt, "XY"), (0, 0, H - tt), top_m, "table top")
    b.panel("Side panel left", (0, 20, 0), (25, D - 40, H - tt), carc)
    b.panel("Side panel return end", (25, D - 25, 0), (rw - 25 - 20, 25, H - tt), carc)
    b.panel("Side panel right", (W - 25, 20, 0), (25, dd - 40, H - tt), carc)
    pw = 400.0
    pedestal(b, "Drawer unit", W - 25 - pw, 20, 0, pw, dd - 40, H - tt - 0, 3, carc, front, metal, hs)
    b.panel("Modesty panel", (rw + 20, dd - 25, 150), (W - rw - 25 - pw - 20, 18, H - tt - 150), carc)


@lib("executive_chair", "study", "chair", "Executive high-back chair", "lib", "Home office",
     size={"width": (600, 680, 750), "depth": (620, 700, 780), "height": (1100, 1200, 1300)}, roles=["fabric", "hardware"])
def executive_chair(b, width, depth, height):
    W, D, H = width, depth, height
    fab, metal = b.m("fabric", "leather_tan"), b.m("hardware", "chrome")
    cx, cy, sh = W / 2, D / 2, 480.0
    ar = min(W / 2 - 32, D / 2 - 32, 330.0)
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        ex, ey = cx + ar * math.cos(a), cy + ar * math.sin(a)
        b.rod("Base arm", (cx, cy, 100), (ex, ey, 62), 18, metal, "base")
        b.turn("Castor", [(0, 0), (20, 0), (24, 10), (24, 44), (0, 44)], (ex, ey, 0), FINISHES["black_metal"], "castor", seg=max(8, b.seg))
    b.rod("Gas column", (cx, cy, 100), (cx, cy, sh - 60), 30, metal, "column")
    sw = W - 130.0
    ang = 12.0
    bh = (H - sh - 20) * 0.9
    yp = D - 110 * math.cos(math.radians(ang)) - bh * math.sin(math.radians(ang)) - 4
    b.cushion("Seat cushion", (sw, yp + 110 - 90, 110), ((W - sw) / 2, 90, sh - 60), fab, r=35, role="seat cushion", welt=True)
    b.cushion("Back cushion", (sw - 20, 110, bh), ((W - sw + 20) / 2, yp, sh), fab, r=35, tilt=-ang, role="back cushion")
    for x in (2, W - 52):
        b.solid("Arm post", (x + 10, D * 0.40, sh - 40), (30, 30, 200), metal, "arm post")
        b.cushion("Arm pad", (50, 300, 40), (x, D * 0.32, sh + 160), fab, r=18, role="arm pad")


@lib("filing_cabinet", "study", "storage", "Filing cabinet", "lib", "Home office",
     size={"width": (400, 460, 520), "depth": (550, 620, 700), "height": (700, 1320, 1400), "drawers": (2, 4, 5)}, ints=("drawers",),
     fields=[("handle_style", "Handles", C, HANDLE_CH)], roles=["carcass", "shutter", "hardware"])
def filing_cabinet(b, width, depth, height, drawers):
    b.cab(width, height, depth, [{"type": "drawers", "drawers": drawers}], shutters=False, external_drawers=True, plinth=True, name="Filing cabinet",
          carcass_mat=b.m("carcass", "laminate_grey"), front_mat=b.m("shutter", "laminate_grey"), handle_style=b.choice("handle_style", HANDLE_CH, "profile"))


@lib("open_shelf", "study", "storage", "Open shelving unit", "lib", "Home office",
     size={"width": (600, 800, 1200), "depth": (250, 320, 400), "height": (1200, 1700, 2000), "shelves": (3, 5, 7)}, ints=("shelves",),
     fields=[("shelf_style", "Style", C, ["frame", "ladder"])], roles=["top", "legs", "hardware"])
def open_shelf(b, width, depth, height, shelves):
    W, D, H = width, depth, height
    wood, frame = b.m("top", "oak"), b.m("hardware", "black_metal")
    style = b.choice("shelf_style", ["frame", "ladder"], "frame")
    st = 25.0
    if style == "frame":
        for x in (0, W - 30):
            for y in (0, D - 30):
                b.solid("Post", (x, y, 0), (30, 30, H), frame, "post")
        for k in range(shelves):
            z = 150 + (H - 150 - st) * k / (shelves - 1) if shelves > 1 else 150
            b.solid(f"Shelf {k + 1}", (30, 0, z), (W - 60, D, st), wood, "shelf")
        b.rod("Back brace", (30, D - 15, 150), (W - 30, D - 15, H - 200), 7, frame, "brace")
        b.rod("Back brace 2", (W - 30, D - 15, 150), (30, D - 15, H - 200), 7, frame, "brace")
    else:
        for x in (0, W - 30):
            b.rod("Leaning post", (x + 15, 12, 6), (x + 15, D - 80, H - 10), 15, frame, "post", square=True)
            b.solid("Back stile", (x, D - 30, 0), (30, 30, H), frame, "stile")
        for k in range(shelves):
            z = 120 + (H - 120 - st - 40) * k / (shelves - 1) if shelves > 1 else 120
            yf = (D - 80) * (z / H)
            b.solid(f"Shelf {k + 1}", (30, yf, z), (W - 60, D - yf, st), wood, "shelf")


# ===================================================== HALLWAY ===========================================
@lib("shoe_cabinet_seat", "any", "storage", "Shoe cabinet with seat cushion", "lib", "Hallway",
     size={"width": (800, 1000, 1400), "depth": (300, 350, 420), "height": (420, 500, 650)},
     fields=[("front", "Front", C, ["doors", "open"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "fabric"])
def shoe_cabinet_seat(b, width, depth, height):
    W, D, H = width, depth, height
    fab, front = b.m("fabric", "fabric_grey"), b.choice("front", ["doors", "open"], "doors")
    n = max(1, round(W / 500))
    ch = H - 60
    b.cab(W, ch, D, [{"type": "shelves", "shelves": 2 if ch > 350 else 1}] * n, shutters=front == "doors", plinth=True, name="Shoe cabinet",
          handle_style=b.choice("handle_style", HANDLE_CH, "knob"))
    b.cushion("Seat cushion", (W - 10, D - 10, 54), (5, 5, ch), fab, r=15, role="seat cushion", welt=True)


@lib("console_table", "any", "table", "Console table with drawers", "lib", "Hallway",
     size={"width": (800, 1200, 1600), "depth": (250, 320, 400), "height": (750, 800, 900), "drawers": (0, 1, 2)}, ints=("drawers",),
     fields=[("lower_shelf", "Lower shelf", C, ["none", "shelf"]), ("leg_style", "Legs", C, LEG_OK), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["top", "legs", "carcass", "shutter", "hardware"])
def console_table(b, width, depth, height, drawers):
    W, D, H = width, depth, height
    top_m, leg_m, carc, front, metal = b.m("top", "walnut"), b.m("legs", "walnut"), b.m("carcass", "laminate_oak"), b.m("shutter", "laminate_oak"), b.m("hardware", "brass")
    ls, hs = b.choice("leg_style", LEG_OK, "tapered_square"), b.choice("handle_style", HANDLE_CH, "knob")
    shelf = b.choice("lower_shelf", ["none", "shelf"], "none")
    tt, ah, ins, lw = 28.0, 110.0, 30.0, 45.0
    b.solid("Top", (0, 0, H - tt), (W, D, tt), top_m, "table top")
    for x in (ins, W - ins):
        for y in (ins, D - ins):
            b.leg(ls, H - tt, lw, (x, y), leg_m)
    e = ins + lw / 2
    b.solid("Apron back", (e, D - ins - 10, H - tt - ah), (W - 2 * e, 20, ah), leg_m, "apron")
    b.solid("Apron left", (ins - 10, e, H - tt - ah), (20, D - 2 * e, ah), leg_m, "apron")
    b.solid("Apron right", (W - ins - 10, e, H - tt - ah), (20, D - 2 * e, ah), leg_m, "apron")
    if drawers:
        dw = (W - 2 * e) / drawers
        for i in range(drawers):
            x = e + i * dw
            b.panel(f"Drawer front {i + 1}", (x + 2, ins - 9, H - tt - ah + 4), (dw - 4, 18, ah - 8), front)
            b.panel(f"Drawer box bottom {i + 1}", (x + 12, ins + 9, H - tt - ah + 4), (dw - 24, D - 2 * ins - 18 - 20, 12), carc)
            b.handle(hs, min(120.0, dw * 0.4), (x + dw / 2 - min(120.0, dw * 0.4) / 2, ins - 9, H - tt - ah / 2), metal, vertical=False)
    else:
        b.solid("Apron front", (e, ins - 10, H - tt - ah), (W - 2 * e, 20, ah), leg_m, "apron")
    if shelf == "shelf":
        b.solid("Lower shelf", (e, e, 160), (W - 2 * e, D - 2 * e, 22), leg_m, "shelf")


@lib("coat_rack_wall", "any", "storage", "Wall coat rack with hat shelf", "lib", "Hallway",
     size={"width": (600, 900, 1500), "depth": (120, 180, 250), "height": (250, 380, 500)},
     fields=[("hook", "Hooks", C, ["knob", "peg", "double"])], roles=["top", "hardware"])
def coat_rack_wall(b, width, depth, height):
    W, D, H = width, depth, height
    wood, metal = b.m("top", "oak"), b.m("hardware", "brass")
    hook = b.choice("hook", ["knob", "peg", "double"], "knob")
    b.panel("Back board", (0, D - 20, 0), (W, 20, H - 20), wood)
    b.panel("Hat shelf", (0, 0, H - 20), (W, D, 20), wood)
    n = max(2, round(W / 180))
    for i in range(n):
        x, z = W * (i + 0.5) / n, (H - 20) * 0.45
        if hook == "knob":
            b.turn("Knob hook", [(0, 0), (9, 0), (9, 40), (16, 48), (16, 60), (0, 66)], (x, D - 20, z), metal, "hook", seg=max(8, b.seg))
        else:
            b.rod("Peg hook", (x, D - 20, z), (x, D - 20 - 80, z + (0 if hook == "peg" else 30)), 8, metal, "hook")
            if hook == "double":
                b.rod("Peg hook low", (x, D - 20, z - 40), (x, D - 20 - 60, z - 40), 8, metal, "hook")


@lib("coat_stand", "any", "storage", "Standing coat rack", "lib", "Hallway",
     size={"width": (400, 500, 600), "height": (1600, 1750, 1900)}, fields=[("leg_style", "Base", C, ["block", "metal_round"])], roles=["legs", "hardware"])
def coat_stand(b, width, height):
    W, H = width, height
    wood, metal = b.m("legs", "walnut"), b.m("hardware", "brass")
    r = W / 2
    b.turn("Base", [(0, 0), (r * .9, 0), (r, 14), (r, 36), (r * .3, 60), (0, 60)], (r, r, 0), wood, "base")
    b.rod("Pole", (r, r, 60), (r, r, H - 20), 22, wood, "pole")
    b.turn("Finial", [(0, 0), (20, 0), (28, 12), (22, 24), (0, 30)], (r, r, H - 30), metal, "finial", seg=max(8, b.seg))
    for z, ln in ((H - 120.0, r - 20), (H - 420.0, r * 0.7)):
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            b.rod("Coat hook", (r, r, z), (r + ln * math.cos(a), r + ln * math.sin(a), z + 60), 9, metal, "hook")


@lib("key_mirror_unit", "any", "decor", "Key and mirror wall unit", "lib", "Hallway",
     size={"width": (400, 600, 900), "height": (600, 900, 1300), "depth": (70, 110, 180)},
     fields=[("shape", "Mirror", C, ["rect", "arch", "round"])], roles=["top", "hardware"])
def key_mirror_unit(b, width, height, depth):
    W, H, D = width, height, depth
    wood, metal = b.m("top", "walnut"), b.m("hardware", "brass")
    shape = b.choice("shape", ["rect", "arch", "round"], "rect")
    b.panel("Back board", (0, D - 18, 0), (W, 18, H), wood)
    mh = H * 0.68
    framed_mirror(b, "Mirror", shape, W * 0.1, D - 18 - 24, H - mh - 20, W * 0.8, mh, 22, wood, FINISHES[MIRROR], depth=24)
    zs = H * 0.24
    b.panel("Key shelf", (0, 0, zs), (W, D, 22), wood)
    b.panel("Letter tray front", (W * 0.1, 0, zs + 22), (W * 0.8, 14, 70), wood)
    n = max(3, round(W / 130))
    for i in range(n):
        b.turn("Key hook", [(0, 0), (8, 0), (8, 30), (13, 38), (0, 44)], (W * (i + 0.5) / n, D - 18, zs - 60), metal, "hook", seg=max(8, b.seg))


# ===================================================== PRAYER ============================================
def _pooja(b, W, D, H, base_h):
    carc, front, metal, top_m = b.m("carcass", "laminate_oak"), b.m("shutter", "walnut"), b.m("hardware", "brass"), b.m("top", "walnut")
    hs = b.choice("handle_style", HANDLE_CH, "knob")
    fr, roof = b.choice("front", ["open", "doors", "jaali"], "open"), b.choice("roof", ["shikhara", "dome", "flat"], "shikhara")
    if base_h:
        b.cab(W, base_h, D, [{"type": "shelves", "shelves": 1}] * max(1, round(W / 450)), shutters=True, plinth=True, name="Base cupboard", handle_style=hs)
    z = base_h
    b.solid("Platform", (0, 0, z), (W, D, 30), top_m, "platform")
    z += 30
    roof_h = (H - z) * 0.30
    mh = H - z - roof_h
    px = min(70.0, W * 0.12)
    for x in (px / 2, W - px / 2):
        r = px / 2
        b.turn("Pillar", [(r * .8, 0), (r, 50), (r * .7, 150), (r * .7, mh - 150), (r, mh - 50), (r * .8, mh)], (x, px / 2, z), top_m, "pillar", seg=max(8, b.seg))
    b.panel("Back panel", (px, D - 18, z), (W - 2 * px, 18, mh), top_m)
    sd = D - px
    for x in (0.0, W - 18):
        b.panel("Side panel", (x, px, z), (18, sd, mh), top_m)
    b.panel("Idol shelf", (18, px, z + mh * 0.42), (W - 36, sd - 18, 18), top_m)
    zs = mh * 0.64
    ry = min((W - 2 * px) / 2, mh - zs - 40)
    if ry > 20:
        pts = [(0, zs), (px, zs)] + [(W / 2 + (W / 2 - px) * math.cos(math.radians(a)), zs + ry * math.sin(math.radians(a))) for a in range(180, -1, -15)][1:-1]
        pts += [(W - px, zs), (W, zs), (W, mh), (0, mh)]
    else:
        pts = [(0, zs), (W, zs), (W, mh), (0, mh)]
    b.mesh("Arch lintel", g.extrude(pts, 40, "XZ"), (0, 0, z), top_m, "lintel")
    if fr != "open":
        lw = (W - 2 * px) / 2
        zl = zs - 10
        for i in range(2):
            x = px + i * lw
            if fr == "doors":
                b.panel(f"Door leaf {i + 1}", (x + 1, 2, z + 10), (lw - 2, 18, zl - 10), front)
                b.handle("knob", 40, (x + (lw - 22 if i == 0 else 22), 2, z + zl / 2), metal)
            else:
                step = {1: 80.0, 2: 55.0, 3: 40.0}[b.lod]
                f = 14.0
                for nm, p, sz in (("stile L", (x + 1, 2, z + 10), (f, 14, zl - 10)), ("stile R", (x + lw - 1 - f, 2, z + 10), (f, 14, zl - 10)),
                                  ("rail top", (x + 1 + f, 2, z + zl - f), (lw - 2 - 2 * f, 14, f)), ("rail bottom", (x + 1 + f, 2, z + 10), (lw - 2 - 2 * f, 14, f))):
                    b.solid(f"Jaali {nm} {i + 1}", p, sz, front, "jaali frame")
                nx, nz = max(2, int((lw - 2 - 2 * f) // step)), max(2, int((zl - 10 - 2 * f) // step))
                for k in range(1, nx):
                    b.solid("Jaali bar V", (x + 1 + f + (lw - 2 - 2 * f) * k / nx - 3, 6, z + 10 + f), (6, 6, zl - 10 - 2 * f), front, "jaali")
                for k in range(1, nz):
                    b.solid("Jaali bar H", (x + 1 + f, 8, z + 10 + f + (zl - 10 - 2 * f) * k / nz - 3), (lw - 2 - 2 * f, 6, 6), front, "jaali")
    zr = z + mh
    tt = min(40.0, roof_h * 0.18)
    fin = min(70.0, roof_h * 0.25)
    if roof == "flat":
        b.solid("Roof slab", (0, 0, zr), (W, D, tt * 1.4), top_m, "roof")
        b.solid("Roof cornice", (0, 0, zr + tt * 1.4), (W, D, tt * 0.6), metal, "roof")
        tip = zr + tt * 2
    else:
        sc = (1.0, 0.82, 0.62)
        for i, s in enumerate(sc):
            b.solid(f"Roof tier {i + 1}", (W * (1 - s) / 2, D * (1 - s) / 2, zr + i * tt), (W * s, D * s, tt), top_m, "roof")
        zb = zr + 3 * tt
        ap = max(10.0, roof_h - 3 * tt - fin)
        hw = min(W, D) * 0.28
        if roof == "shikhara":
            b.rod("Shikhara spire", (W / 2, D / 2, zb), (W / 2, D / 2, zb + ap), hw, top_m, "roof", square=True, r1=14)
        else:
            rr = hw * 1.15
            prof = [(0, 0), (rr * .6, ap * .04), (rr * .96, ap * .35), (rr, ap * .45), (rr * .86, ap * .72), (rr * .45, ap * .93), (0, ap)]
            b.turn("Dome", prof, (W / 2, D / 2, zb), metal, "roof", seg=max(12, b.seg * 2))
        tip = zb + ap
    k = fin / 70.0
    b.turn("Kalash finial", [(0, 0), (14 * k, 0), (26 * k, 18 * k), (26 * k, 34 * k), (10 * k, 46 * k), (18 * k, 56 * k), (0, 70 * k)], (W / 2, D / 2, tip), metal, "finial", seg=max(8, b.seg))


@lib("pooja_unit", "any", "storage", "Pooja (mandir) unit with canopy", "lib", "Prayer room",
     size={"width": (600, 900, 1500), "depth": (350, 420, 500), "height": (1200, 1800, 2100)},
     fields=[("front", "Front", C, ["open", "doors", "jaali"]), ("roof", "Roof", C, ["shikhara", "dome", "flat"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "top"])
def pooja_unit(b, width, depth, height):
    _pooja(b, width, depth, height, 800.0)


@lib("pooja_wall_unit", "any", "storage", "Pooja wall mandir (wall-hung)", "lib", "Prayer room",
     size={"width": (400, 600, 900), "depth": (250, 300, 350), "height": (600, 800, 1000)},
     fields=[("front", "Front", C, ["open", "doors", "jaali"]), ("roof", "Roof", C, ["shikhara", "dome", "flat"]), ("handle_style", "Handles", C, HANDLE_CH)],
     roles=["carcass", "shutter", "hardware", "top"])
def pooja_wall_unit(b, width, depth, height):
    _pooja(b, width, depth, height, 0.0)
