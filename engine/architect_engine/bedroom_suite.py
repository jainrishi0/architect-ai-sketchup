"""Wall side of the "Beige glass-wardrobe bedroom" recipe (owner reference 39): the bed wall composed of a fabric pillar,
a lit glass wardrobe WITH its contents, a black-and-cream swirl feature panel, a flat panel grid with 5 mm shadow joints
and a split AC, two full-height smoked bronze mirror strips and an LED wash; plus a full-height brass-trimmed wall mirror.

Frame of every wall generator (same as arch_treatments): x 0..length along the wall, the wall face at y = 20, the room at
y < 20 (front faces -y), z from the finished floor. Every generator returns a component tree. The swirl is made of real
ribbons of black geometry on a cream panel, generated procedurally here: no photograph is cropped or projected.
`RECIPE` / `RECIPES` is the named room recipe; `compose(...)` lists the ops of a whole room (see `room_ops`).
"""

import math

from . import arch_treatments as AT
from . import bedroom_furn as BF
from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

W0 = AT.W0
BF._reg("beige_lacquer", "Beige Lacquer", "Paint", (206, 192, 170), 0.3)
BF._reg("shadow_black", "Shadow Joint", "Paint", (18, 16, 16), 0.9)
BF._reg("wardrobe_back", "Wardrobe Back Panel", "Wood", (118, 102, 88), 0.5)
BF._reg("shirt_ivory", "Ivory Shirt", "Fabric", (226, 220, 206), 0.9)
BF._reg("shirt_taupe", "Taupe Jacket", "Fabric", (120, 108, 96), 0.9)
BF._reg("shirt_charcoal", "Charcoal Jacket", "Fabric", (58, 56, 58), 0.9)
BF._reg("shirt_sand", "Sand Knit", "Fabric", (178, 160, 134), 0.95)
FINISHES["smoked_glass"].update({"color": [52, 44, 38], "alpha": 0.42})
RECIPE = "beige_glass_bedroom"
RECIPE_LABEL = "Beige glass-wardrobe bedroom"
_grp, _wrap, SEG = BF._grp, BF._wrap, BF.SEG


def _led(x0, z0, x1, z1, y0, y1):
    return g.box(x0, y0, z0, x1, y1, z1)


# ---- swirl -----------------------------------------------------------------------------------------------------------
def _swirl_field(x, z, cell_z):
    """Domain-warped stripe field: bold organic bands (marble / zebra-wave), different in the upper and lower cell."""
    k = 0.0 if z < cell_z else 1.0
    zz = z + 380 * k
    u = x / 300.0 + 0.85 * math.sin(zz / 340.0 + x / 200.0 + 1.3 * k) + 0.5 * math.sin(zz / 170.0 + 1.8 * math.sin(x / 140.0)) + 0.25 * math.sin(zz / 90.0 + x / 90.0)
    return math.sin(2 * math.pi * u)


def swirl_panel(length=550, height=2700, lod=2, thickness=18, **_):
    """Full-height feature panel in two large cells: cream lacquer with bold black organic ribbons (about 45 % of the area) that swell,
    pinch and flow. The ribbons are 4 mm real geometry (row runs of boxes whose ends follow the pattern), generated here; no picture is used."""
    row = {1: 30.0, 2: 18.0, 3: 12.0}[lod]
    cell_z = height * 0.52
    base = g.box(0, W0 - thickness, 0, length, W0, height)
    gap = g.box(0, W0 - thickness - 3, cell_z - 3, length, W0 - thickness, cell_z + 3)  # the joint between the two cells
    runs = []
    nz = int((height - 60) / row)
    for i in range(nz):
        z0 = 30 + i * row
        if abs(z0 - cell_z) < 8:
            continue
        zm = z0 + row / 2
        inside, x0 = False, 0.0
        steps = int(length / 3)
        for j in range(steps + 1):
            x = j * 3.0
            on = _swirl_field(x, zm, cell_z) > 0.18 and 6 < x < length - 6
            if on and not inside:
                inside, x0 = True, x
            if (not on or j == steps) and inside:
                inside = False
                if x - x0 > 6:
                    runs.append(g.box(x0, W0 - thickness - 4, z0, x, W0 - thickness, z0 + row))
    return _wrap("Swirl feature panel", [_grp("Swirl base", [base], "cream_lacquer", role="feature wall"),
                                          _grp("Swirl joint", [gap], "shadow_black", role="feature wall"),
                                          _grp("Swirl ribbons", runs, "black_gloss", role="feature wall")],
                 role="feature wall", bom=f"Black and cream swirl feature panel {round(length)} x {round(height)} mm")


# ---- flat panel grid ---------------------------------------------------------------------------------------------------
def flat_panel_grid(length, height, lod=2, material="beige_lacquer", target_w=1150, split=1400, joint=5.0, **_):
    """Large flat panels in a grid, 5 mm dark shadow joints (a black backer shows through the joint), edges eased."""
    top = height - 30
    cols = max(1, round(length / target_w))
    pw = (length - (cols - 1) * joint) / cols
    rows = ((30, split - joint / 2), (split + joint / 2, top))
    pan = []
    for c in range(cols):
        for z0, z1 in rows:
            pan.append(g.translate(P.eased((pw, 14, z1 - z0), 1.2), c * (pw + joint), W0 - 16, z0))
    back = g.box(0, W0 - 3, 30, length, W0, top)
    return _wrap("Flat panel grid", [_grp("Lacquer panels", pan, material, role="feature wall"),
                                     _grp("Shadow joints", [back], "shadow_black", role="feature wall")], role="feature wall",
                 bom=f"Flat lacquer panel grid {round(length)} mm: {cols} x 2 panels, {joint:g} mm shadow joints")


# ---- mirror strips and wall mirror -----------------------------------------------------------------------------------
def bronze_mirror_strips(height, n=2, width=300, gap=40, lod=2, **_):
    """Full-height smoked bronze mirror strips with a thin black reveal; each strip starts at x = k * (width + gap)."""
    top = height - 40
    glass, frames, leds = [], [], []
    for k in range(n):
        x0 = k * (width + gap)
        frames.append(g.box(x0 - 6, W0 - 28, 34, x0 + width + 6, W0 - 14, top + 6))
        glass.append(g.box(x0, W0 - 40, 40, x0 + width, W0 - 28, top))
    leds.append(_led(n * (width + gap) - gap + 14, 40, n * (width + gap) - gap + 22, top, W0 - 34, W0 - 28))
    return _wrap("Bronze mirror strips", [_grp("Strip reveals", frames, "black_metal", role="mirror"),
                                          _grp("Smoked bronze mirror", glass, "bronze_mirror", role="mirror"),
                                          _grp("Strip LED wash", leds, "led_emitter", role="emitter")], role="mirror",
                 bom=f"{n} full-height smoked bronze mirror strips {width} mm")


def wall_mirror(length, height, lod=2, panel=1100, **_):
    """Full-height wall mirror in panels with thin brass trims between them and top and bottom."""
    top = min(height - 60, 2600)
    n = max(1, round(length / panel))
    w = (length - (n + 1) * 8) / n
    gl, tr = [], [g.box(0, W0 - 22, 40, length, W0 - 12, 48), g.box(0, W0 - 22, top - 8, length, W0 - 12, top)]
    for k in range(n):
        x0 = 8 + k * (w + 8)
        gl.append(g.box(x0, W0 - 18, 48, x0 + w, W0 - 12, top - 8))
    for k in range(n + 1):
        x0 = k * (w + 8)
        tr.append(g.box(x0, W0 - 22, 40, x0 + 8, W0 - 12, top))
    return _wrap("Full-height wall mirror", [_grp("Mirror glass", gl, "mirror_clear", role="mirror"),
                                             _grp("Brass trims", tr, "brass", role="mirror")], role="mirror",
                 bom=f"Full-height mirror {round(length)} mm, {n} panels, brass trims")


# ---- pillar ---------------------------------------------------------------------------------------------------------------
def fabric_pillar(height, width=300, depth=300, lod=2, **_):
    """Beige fabric-wrapped pillar, full height: rounded body, vertical piping seams, a warm LED at its head."""
    top = height - 20
    body = g.translate(g.rounded_box(width, depth, top, 22, 3), 0, W0 - depth, 0)
    seams = [g.box(width * f - 2, W0 - depth - 3, 40, width * f + 2, W0 - depth, top - 40) for f in (0.28, 0.5, 0.72)]
    glow = g.box(width * 0.12, W0 - depth - 2, top - 70, width * 0.88, W0 - depth + 4, top - 30)
    return _wrap("Fabric pillar", [_grp("Pillar fabric", [body], "fabric_beige", role="joinery", smooth=True),
                                   _grp("Pillar seams", seams, "wardrobe_back", role="joinery"),
                                   _grp("Pillar LED head", [glow], "led_emitter", role="emitter")], role="joinery",
                 bom=f"Fabric pillar {width} x {depth} x {round(top)} mm with LED head")


# ---- glass wardrobe with contents -----------------------------------------------------------------------------------------
def glass_wardrobe_filled(length, height, lod=2, **_):
    """The built-in glass wardrobe of arch_treatments with smoked glass, a dark back and sides, a hanging rail with
    clothes, folded stacks, a drawer bank with LED slit handles and an LED strip under every shelf. Depth 430."""
    top = min(height - 20, 2700)
    shell = AT.glass_wardrobe(length, height, lod, frame="black_metal", glass="smoked_glass")
    yb, yf = W0 - 4, W0 - 424  # back face, front line behind the doors
    n = max(2, round(length / 800))
    bw = length / n
    kids = [shell]
    back = [g.box(0, yb - 8, 100, length, yb, top), g.box(0, yf, 100, 18, yb, top), g.box(length - 18, yf, 100, length, yb, top)]
    kids.append(_grp("Wardrobe back and sides", back, "wardrobe_back", role="joinery"))
    shelves, leds, rails, drawers, slits = [], [], [], [], []
    z_dr = 780
    shelves.append(g.box(18, yf, z_dr - 20, length - 18, yb - 8, z_dr))
    shelf_z = [2060, top - 40]
    for z in shelf_z:
        shelves.append(g.box(18, yf, z, length - 18, yb - 8, z + 22))
        leds.append(_led(40, z - 8, length - 40, z - 2, yf + 14, yf + 30))
    leds.append(_led(40, z_dr + 1500 - 8, length - 40, z_dr + 1500 - 2, yf + 14, yf + 30))
    for k in range(1, n):  # fixed dividers between bays
        shelves.append(g.box(k * bw - 9, yf, z_dr, k * bw + 9, yb - 8, top))
    kids.append(_grp("Shelves", shelves, "oak", role="joinery"))
    kids.append(_grp("Shelf LED strips", leds, "led_emitter", role="emitter"))
    cl, fold, sh = [], [], []
    tones = ["shirt_ivory", "shirt_taupe", "shirt_charcoal", "shirt_sand"]
    for k in range(n):  # hanging bay or folded bay, alternating (as the reference shows both)
        x0 = k * bw
        if k % 2 == 0:
            rails.append(g.frustum((x0 + 40, yf + 150, 1840), (x0 + bw - 40, yf + 150, 1840), 9, 9, 8))
            m = int((bw - 100) // 62)
            for i in range(m):
                L = 1020 - (i * 53 % 160)
                gx = x0 + 60 + i * (bw - 120) / max(1, m - 1)
                cl.append((tones[(i + k) % 4], g.translate(g.rounded_box(44, 360, L, 8, 1), gx - 22, yf + 150 - 180, 1840 - 20 - L)))
        else:
            shelves.append(g.box(x0 + 18, yf, z_dr + 750, x0 + bw - 18, yb - 8, z_dr + 770))  # a second shelf in the folded bay
            for j in range(2):
                for h in range(5):
                    fold.append((tones[(j + h) % 4], g.translate(g.rounded_box(bw / 2 - 40, 320, 56, 6, 1), x0 + 24 + j * (bw / 2 - 20), yf + 40, z_dr + 20 + h * 58)))
            for j in range(2):
                for h in range(4):
                    fold.append((tones[(j + h + 1) % 4], g.translate(g.rounded_box(bw / 2 - 40, 320, 56, 6, 1), x0 + 24 + j * (bw / 2 - 20), yf + 40, 2082 + h * 58)))
    kids.append(_grp("Hanging rails", rails, "brushed_steel", role="joinery"))
    for tn in tones:
        kids.append(_grp("Garments", [m for t, m in cl if t == tn], tn, role="clothes", smooth=True))
        kids.append(_grp("Folded stacks", [m for t, m in fold if t == tn], tn, role="clothes"))
    nd = max(4, int((z_dr - 140) // 160))  # drawer bank: dark fronts with a lit slit as the handle
    dh = (z_dr - 130) / nd
    for k in range(n):
        for d in range(nd):
            z0 = 110 + d * dh
            drawers.append(g.box(k * bw + 22, yf - 4, z0 + 3, (k + 1) * bw - 22, yf + 14, z0 + dh - 3))
            slits.append(_led(k * bw + bw * 0.3, z0 + dh - 30, k * bw + bw * 0.7, z0 + dh - 26, yf - 6, yf - 4))
    kids.append(_grp("Drawer fronts", drawers, "black_gloss", role="joinery"))
    kids.append(_grp("Drawer slit LEDs", slits, "led_emitter", role="emitter"))
    return _wrap("Glass wardrobe with contents", kids, role="joinery",
                 bom=f"Built-in glass wardrobe {round(length)} mm with rail, shelves, drawers and LED under every shelf")


# ---- composition -------------------------------------------------------------------------------------------------------------
def _bake(node, dx, dy=0.0, dz=0.0):
    """Move a tree by (dx, dy, dz) by shifting its vertices (the wall frame carries no child offsets, so a treatment's bounds are its real extent)."""
    for m in node["meshes"]:
        m["v"] = [[round(v[0] + dx, 5), round(v[1] + dy, 5), round(v[2] + dz, 5)] for v in m["v"]]
    for c in node["children"]:
        _bake(c, dx, dy, dz)
    return node


def bed_wall(length, height, lod=2, bed_x0=None, bed_x1=None, **_):
    """The whole bed wall for a free span `length`. bed_x0 / bed_x1: where the bed (mattress plus headboard) stands along the span.
    Left of the bed (from the left end): pillar, wardrobe, swirl panel; over and right of the bed: the panel grid with the AC;
    right of the bed head: the two bronze mirror strips. A zone that does not fit is dropped, never squeezed. Returns
    (tree, parts_used) with the parts that were placed."""
    top = height
    used = []
    if bed_x0 is None:
        bed_x0 = length * 0.4
    if bed_x1 is None:
        bed_x1 = length * 0.8
    kids = []
    x = 0.0
    left = bed_x0 - 560  # a 520 mm block with the bust stands against the wall at the left of the bed
    pillar_w, swirl_w = 300.0, 560.0
    if left >= pillar_w + 1000 + swirl_w:
        wlen = left - pillar_w - swirl_w
        pl = fabric_pillar(top, pillar_w)
        kids.append(pl)
        used.append("pillar")
        wd = glass_wardrobe_filled(wlen, top, lod)
        _bake(wd, pillar_w, 0, 0)
        kids.append(wd)
        used.append("glass wardrobe")
        sw = swirl_panel(swirl_w, top - 100, lod)
        _bake(sw, pillar_w + wlen, 0, 0)
        kids.append(sw)
        used.append("swirl")
        x = pillar_w + wlen + swirl_w
    elif left >= 1000 + 400:
        wlen = left - 400
        wd = glass_wardrobe_filled(wlen, top, lod)
        kids.append(wd)
        used.append("glass wardrobe")
        sw = swirl_panel(400, top - 100, lod)
        _bake(sw, wlen, 0, 0)
        kids.append(sw)
        used.append("swirl")
        x = left
    else:
        x = max(0.0, bed_x0 - 560)
        if x > 100 and left >= 400:
            sw = swirl_panel(min(500, left), top - 100, lod)
            _bake(sw, x, 0, 0)
            kids.append(sw)
            used.append("swirl")
    strips_w = 0.0
    if length - bed_x1 >= 700:
        strips_w = 640.0
        st = bronze_mirror_strips(top, 2, 300, 40, lod)
        _bake(st, length - strips_w - 60, 0, 0)
        kids.append(st)
        used.append("mirror strips")
    gx0, gx1 = x, length - (strips_w + 100 if strips_w else 0)
    if gx1 - gx0 > 600:
        gr = flat_panel_grid(gx1 - gx0, top, lod)
        _bake(gr, gx0, 0, 0)
        kids.append(gr)
        used.append("panel grid")
        ac = BF.split_ac(900, 290, 215, lod)
        ax = gx0 + min(260.0, max(60.0, (gx1 - gx0 - 900) / 2))
        _bake(ac, ax, W0 - 18 - 215, top - 330 - 330)
        if gx1 - gx0 >= 1000:
            kids.append(ac)
            used.append("split AC")
    wash = [_led(length - 30, 40, length - 18, top - 40, W0 - 22, W0 - 16), _led(0, top - 14, length, top - 4, W0 - 22, W0 - 16)]
    kids.append(_grp("LED wash strips", wash, "led_emitter", role="emitter"))
    used.append("LED wash")
    return _wrap("Beige bed wall", kids, role="feature wall", bom=f"Bed wall {round(length)} mm: " + ", ".join(used)), used


def _treatment(length, height, lod=2, bed_x0=None, bed_x1=None, **_):
    return bed_wall(length, height, lod, bed_x0, bed_x1)[0]


AT.TREATMENTS[RECIPE] = (_treatment, RECIPE_LABEL + " (bed wall)", True)


def _mirror(length, height, lod=2, **kw):
    return wall_mirror(length, height, lod, **kw)


AT.TREATMENTS["wall_mirror"] = (_mirror, "full-height mirror, brass trims", False)
AT.QUIET[RECIPE] = None
