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
BF.LIKE["oak_linen"] = "fabric_beige"
BF._reg("oak_linen", "Oak Linen", "Fabric", (196, 172, 138), 0.9)
BF._reg("pillar_piping", "Pillar Piping Cord", "Fabric", (120, 102, 84), 0.9)
BF._reg("wardrobe_back", "Wardrobe Back Panel", "Wood", (118, 102, 88), 0.5)
BF._reg("shirt_ivory", "Ivory Shirt", "Fabric", (226, 220, 206), 0.9)
BF._reg("shirt_taupe", "Taupe Jacket", "Fabric", (120, 108, 96), 0.9)
BF._reg("shirt_charcoal", "Charcoal Jacket", "Fabric", (58, 56, 58), 0.9)
BF._reg("shirt_sand", "Sand Knit", "Fabric", (178, 160, 134), 0.95)
FINISHES["shirt_ivory"]["color"] = [238, 234, 222]
FINISHES["shirt_charcoal"]["color"] = [38, 38, 42]
FINISHES["shirt_taupe"]["color"] = [128, 108, 90]
FINISHES["smoked_glass"].update({"color": [44, 38, 34], "alpha": 0.52})
FINISHES["smoked_glass_light"] = {"id": "smoked_glass_light", "name": "AI Light Smoked Glass", "category": "Glass", "color": [150, 138, 124], "alpha": 0.16, "roughness": 0.05, "metallic": 0}
BF.PBR.setdefault("smoked_glass_light", (0.05, 0.0, None, False))  # every finish has a PBR record (test_materials_pbr in any order)
RECIPE = "beige_glass_bedroom"
RECIPE_LABEL = "Beige glass-wardrobe bedroom"
_grp, _wrap, SEG = BF._grp, BF._wrap, BF.SEG


def _led(x0, z0, x1, z1, y0, y1):
    return g.box(x0, y0, z0, x1, y1, z1)


# ---- swirl -----------------------------------------------------------------------------------------------------------
def _swirl_field(x, z, cell_z):
    """Domain-warped stripe field (zebra-wave): many parallel flowing ribbons whose width swells and pinches; different in each cell.
    Positive = black. About 45 % of the area."""
    k = 0.0 if z < cell_z else 1.0
    zz = z + 380 * k
    u = (x + 0.45 * zz * (1 - 2 * k)) / 150.0 + 0.9 * math.sin(zz / 310.0 + x / 230.0 + 1.3 * k) + 0.45 * math.sin(zz / 150.0 + 1.6 * math.sin(x / 120.0))
    swell = 0.12 + 0.55 * math.sin(zz / 260.0 + x / 330.0 + 2.0 * k) * math.cos(x / 190.0 + zz / 410.0)
    return math.sin(2 * math.pi * u) - swell


def _contour_loops(fn, x0, z0, x1, z1, step):
    """Marching squares of fn > 0 over a rectangle (extended by two cells, outer ring forced outside so every loop closes).
    Returns closed point loops with linear interpolation along the cell edges."""
    nx, nz = int((x1 - x0) / step) + 5, int((z1 - z0) / step) + 5
    X = lambda i: x0 + (i - 2) * step  # noqa: E731
    Z = lambda j: z0 + (j - 2) * step  # noqa: E731
    v = [[(-1.0 if i in (0, nx - 1) or j in (0, nz - 1) else fn(X(i), Z(j))) for j in range(nz)] for i in range(nx)]
    pos, adj = {}, {}

    def ep(i0, j0, i1, j1):
        k = (min((i0, j0), (i1, j1)), max((i0, j0), (i1, j1)))
        if k not in pos:
            a, b = v[i0][j0], v[i1][j1]
            t = a / (a - b)
            pos[k] = (X(i0) + (X(i1) - X(i0)) * t, Z(j0) + (Z(j1) - Z(j0)) * t)
        return k

    def link(p, q):
        adj.setdefault(p, []).append(q)
        adj.setdefault(q, []).append(p)

    for i in range(nx - 1):
        for j in range(nz - 1):
            a, b, c, d = v[i][j], v[i + 1][j], v[i + 1][j + 1], v[i][j + 1]
            m = (a > 0) + 2 * (b > 0) + 4 * (c > 0) + 8 * (d > 0)
            if m in (0, 15):
                continue
            bot, rig = (i, j, i + 1, j), (i + 1, j, i + 1, j + 1)
            top, lef = (i, j + 1, i + 1, j + 1), (i, j, i, j + 1)
            if m in (5, 10):
                cen = (a + b + c + d) / 4
                for p, q in (((bot, rig), (lef, top)) if (a > 0) == (cen > 0) else ((bot, lef), (rig, top))):
                    link(ep(*p), ep(*q))
                continue
            ends = [e for e, (p, q) in ((bot, (a > 0, b > 0)), (rig, (b > 0, c > 0)), (top, (d > 0, c > 0)), (lef, (a > 0, d > 0))) if p != q]
            link(ep(*ends[0]), ep(*ends[1]))
    loops, seen = [], set()
    for start in adj:
        if start in seen:
            continue
        loop, prev, cur = [], None, start
        while cur not in seen:
            seen.add(cur)
            loop.append(pos[cur])
            nxt = [n for n in adj[cur] if n != prev] or adj[cur]
            prev, cur = cur, nxt[0]
        loops.append(loop)
    return loops


def _chaikin(pts, n=2):
    for _ in range(n):
        m = len(pts)
        pts = [q for i in range(m) for q in ((0.75 * pts[i][0] + 0.25 * pts[(i + 1) % m][0], 0.75 * pts[i][1] + 0.25 * pts[(i + 1) % m][1]),
                                              (0.25 * pts[i][0] + 0.75 * pts[(i + 1) % m][0], 0.25 * pts[i][1] + 0.75 * pts[(i + 1) % m][1]))]
    return pts


def smooth_region(fn, x0, z0, x1, z1, step=8.0):
    """Smooth curved region fn > 0 inside the rectangle: contour, Chaikin-smooth, simplify, clip. Returns a shapely geometry."""
    from shapely.geometry import Polygon, box as sbox
    reg = Polygon()
    for lp in _contour_loops(fn, x0, z0, x1, z1, step):
        if len(lp) < 4:
            continue
        pg = Polygon(_chaikin(lp, 2)).buffer(0)
        if pg.area > 600:
            reg = reg.symmetric_difference(pg)  # even-odd: islands inside ribbons become holes
    return reg.simplify(0.5).intersection(sbox(x0, z0, x1, z1))


def region_mesh(region, y_front, y_back, dx=0.0):
    """Closed, outward-facing prism meshes (one per polygon) from a shapely region in (x, z), front face at y_front (faces -y)."""
    import shapely
    from shapely.geometry import Polygon
    out = []
    for pg in getattr(region, "geoms", [region]):
        if not isinstance(pg, Polygon) or pg.is_empty or pg.area < 40:
            continue
        pg = shapely.geometry.polygon.orient(pg, 1.0)
        m = g.Mesh()
        for t in shapely.constrained_delaunay_triangles(pg).geoms:
            c = list(t.exterior.coords)[:3]
            if (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[0][0]) < 0:
                c.reverse()
            m.poly([(x + dx, y_front, z) for x, z in c])
            m.poly([(x + dx, y_back, z) for x, z in reversed(c)])
        for ring in [pg.exterior] + list(pg.interiors):
            r = list(ring.coords)
            for (px, pz), (qx, qz) in zip(r, r[1:]):
                m.poly([(qx + dx, y_front, qz), (px + dx, y_front, pz), (px + dx, y_back, pz), (qx + dx, y_back, qz)])
        out.append(m)
    return out


def swirl_panel(length=550, height=2700, lod=2, thickness=18, joint=None, ribbon_top=None, **_):
    """Full-height feature panel in two large cells: cream lacquer with bold black organic ribbons (about 45 % of the area) that swell,
    pinch and flow. The ribbons are real 4 mm geometry: the pattern field is contoured (marching squares), Chaikin-smoothed and simplified
    into clean curves, then extruded; no picture is used."""
    cell_z = joint if joint else height * 0.52
    base = g.box(0, W0 - thickness, 0, length, W0, height)
    gap = g.box(0, W0 - thickness - 3, cell_z - 3, length, W0 - thickness, cell_z + 3)  # the joint between the two cells
    step = {1: 12.0, 2: 8.0, 3: 6.0}[lod]
    runs = []
    rt = min(height - 30.0, ribbon_top) if ribbon_top else height - 30.0  # the ribbons stop at ribbon_top, a beige lacquer cap fills the rest
    for z0, z1 in ((30.0, cell_z - 3), (cell_z + 3, rt)):
        reg = smooth_region(lambda x, z: _swirl_field(x, z, cell_z), 0.0, z0, length, z1, step)
        runs += region_mesh(reg, W0 - thickness - 4, W0 - thickness)
    cap = [g.box(0, W0 - thickness - 1, rt + 25, length, W0 - thickness + 2, height - 10)] if height - rt > 80 else []
    return _wrap("Swirl feature panel", [_grp("Swirl base", [base], "cream_lacquer", role="feature wall"),
                                          _grp("Swirl cap", cap, "beige_lacquer", role="feature wall"),
                                          _grp("Swirl joint", [gap], "shadow_black", role="feature wall"),
                                          _grp("Swirl ribbons", runs, "black_gloss", role="feature wall", smooth=True)],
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
            pan.append(g.box(c * (pw + joint), W0 - 16, z0, c * (pw + joint) + pw, W0 - 2, z1))
    back = [g.box(0, W0 - 3, 30, length, W0, top)]
    for c in range(1, cols):  # the joints are filled with a dark strip, so they read dark from any angle (not the lit side of a panel)
        back.append(g.box(c * (pw + joint) - joint, W0 - 17, 30, c * (pw + joint), W0 - 3, top))
    back.append(g.box(0, W0 - 17, split - joint / 2, length, W0 - 3, split + joint / 2))
    return _wrap("Flat panel grid", [_grp("Lacquer panels", pan, material, role="feature wall"),
                                     _grp("Shadow joints", back, "shadow_black", role="feature wall")], role="feature wall",
                 bom=f"Flat lacquer panel grid {round(length)} mm: {cols} x 2 panels, {joint:g} mm shadow joints")


# ---- mirror strips and wall mirror -----------------------------------------------------------------------------------
def bronze_mirror_strips(height, n=2, width=300, gap=40, lod=2, split=None, **_):
    """Full-height smoked bronze mirror strips with a thin black reveal; each strip starts at x = k * (width + gap)."""
    top = height - 40
    glass, frames, leds = [], [], []
    for k in range(n):
        x0 = k * (width + gap)
        frames.append(g.box(x0 - 6, W0 - 28, 34, x0 + width + 6, W0 - 14, top + 6))
        for z0, z1 in (((40, split - 2.5), (split + 2.5, top)) if split else ((40, top),)):  # a horizontal joint at the grid split
            glass.append(g.box(x0, W0 - 40, z0, x0 + width, W0 - 28, z1))
    if gap:
        leds.append(_led(n * (width + gap) - gap + 14, 40, n * (width + gap) - gap + 22, top, W0 - 34, W0 - 28))
    return _wrap("Bronze mirror strips", [_grp("Strip reveals", frames, "black_metal", role="mirror"),
                                          _grp("Smoked bronze mirror", glass, "bronze_mirror", role="mirror"),
                                          _grp("Strip LED wash", leds, "led_emitter", role="emitter")], role="mirror",
                 bom=f"{n} full-height smoked bronze mirror strips {width} mm")


_MIRROR_TONES = [(214, 180, 138), (204, 168, 126), (192, 156, 114), (180, 144, 104), (166, 131, 94), (152, 118, 84)]  # warm bronze, lightest at the eye line, darker toward the head
for _i, _c in enumerate(_MIRROR_TONES):
    BF._reg(f"mirror_bronze_{_i}", f"Warm Bronze Mirror {_i + 1}", "Glass", _c, 0.1, 1.0)


def wall_mirror(length, height, lod=2, panel=1100, **_):
    """Full-height wall mirror in panels with thin brass trims between them and top and bottom. The viewport shows no reflections, so each
    panel is four stacked bands of a light warm bronze that darkens toward the top: it reads as mirror glass, not a dark block."""
    top = min(height - 60, 2600)
    n = max(1, round(length / panel))
    w = (length - (n + 1) * 12) / n
    bands = [[] for _ in _MIRROR_TONES]
    tr = [g.box(0, W0 - 22, 40, length, W0 - 12, 48), g.box(0, W0 - 22, top - 8, length, W0 - 12, top)]
    zs = [48 + (top - 56) * k / len(bands) for k in range(len(bands) + 1)]
    for k in range(n):
        x0 = 12 + k * (w + 12)
        for b_ in range(len(bands)):  # band 0 is the lowest
            bands[b_].append(g.box(x0, W0 - 18, zs[b_], x0 + w, W0 - 12, zs[b_ + 1]))
    for k in range(n + 1):
        x0 = k * (w + 12)
        tr.append(g.box(x0, W0 - 22, 40, x0 + 12, W0 - 12, top))
    step = [g.box(0, W0 - 150, top, length, W0, height)]  # the small ceiling step over the mirror wall, with its LED wash along the underside
    wash = [g.box(0, W0 - 140, top - 2, length, W0 - 126, top + 4)]
    kids = [_grp("Ceiling step", step, "paint_warm_white", role="ceiling"), _grp("Mirror wall LED wash", wash, "led_emitter", role="emitter")]
    kids += [_grp(f"Mirror glass {b_ + 1}", bands[b_], f"mirror_bronze_{b_}", role="mirror") for b_ in range(len(bands) - 1, -1, -1)]
    return _wrap("Full-height wall mirror", kids + [_grp("Brass trims", tr, "brass", role="mirror")], role="mirror",
                 bom=f"Full-height mirror {round(length)} mm, {n} panels, brass trims")


# ---- pillar ---------------------------------------------------------------------------------------------------------------
def fabric_pillar(height, width=300, depth=550, lod=2, **_):
    """Light oak-linen pillar, full height, 300 wide, standing at the recess front corner: rounded body (library linen), fine vertical grain
    lines and two piping seams on the room face, a warm LED wash down its right edge and a glow band at its head."""
    top = height - 20
    body = g.translate(g.rounded_box(width, depth, top, 22, 3), 0, W0 - depth, 0)
    yf = W0 - depth
    seams = [g.box(x - 3, yf - 6, 40, x + 3, yf, top - 100) for x in (width * 0.22, width * 0.5)]
    grain = [g.box(x - 1, yf - 2, 60, x + 1, yf, top - 120) for x in [30 + 16.5 * i for i in range(16)] if abs(x - width * 0.22) > 6 and abs(x - width * 0.5) > 6]
    wash = g.box(width - 22, yf - 4, 50, width - 12, yf + 2, top - 60)
    glow = g.box(width * 0.1, yf - 3, top - 70, width * 0.9, yf + 3, top - 30)
    return _wrap("Fabric pillar", [_grp("Pillar fabric", [body], "oak_linen", role="joinery", smooth=True),
                                   _grp("Pillar piping", seams, "pillar_piping", role="joinery"),
                                   _grp("Pillar grain", grain, "pillar_piping", role="joinery"),
                                   _grp("Pillar LED wash", [wash, glow], "led_emitter", role="emitter")], role="joinery",
                 bom=f"Oak-linen pillar {width} x {depth} x {round(top)} mm with grain, piping and LED wash")


# ---- glass wardrobe with contents -----------------------------------------------------------------------------------------
def glass_wardrobe_filled(length, height, lod=2, **_):
    """The built-in glass wardrobe of arch_treatments with smoked glass, a dark back and sides, a hanging rail with
    clothes, folded stacks, a drawer bank with LED slit handles and an LED strip under every shelf. Depth 430."""
    top = min(height - 20, 2700)
    shell = AT.glass_wardrobe(length, height, lod, frame="black_metal", glass="smoked_glass")
    yb, yf = W0 - 4, W0 - 424  # back face, front line behind the doors
    n = max(2, round(length / 800))
    bw = length / n
    shell["children"] = [c for c in shell["children"] if c["name"] != "Glass"]  # rebuilt below: the first bay reads clearer than the rest
    kids = [shell]
    gl_light, gl_dark = [], []
    for k in range(n):
        gb = g.box(k * bw + 31, W0 - 448, 128, (k + 1) * bw - 31, W0 - 444, top - 28)
        (gl_light if k == 0 else gl_dark).append(gb)
    kids.append(_grp("Glass clear bay", gl_light, "smoked_glass_light", role="glass"))
    kids.append(_grp("Glass smoked bays", gl_dark, "smoked_glass", role="glass"))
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
            for i in range(6):  # garments face the room, staggered in depth and across the bay so every one reads
                L = 1020 - (i * 53 % 160)
                gx = x0 + bw / 2 - 270 + i * 108
                cl.append((tones[(0, 2, 1, 3, 2, 0)[i]], g.translate(_garment(L, i), gx, yf + 40 + i * 58, 1840 - 14)))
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


def _garment(L, i):
    """A hung jacket or shirt facing the room: sloped shoulders, sleeves and a body, 50 mm thick, hanging from z = 0 (profile in x, z, centred on x = 0)."""
    sh = 190 if i % 3 else 165
    ls = min(L - 60, 600)
    pr = [(-18, 0), (18, 0), (sh, -55), (sh + 12, -ls), (sh - 40, -ls), (sh - 45, -260), (sh - 28, -L),
          (-sh + 28, -L), (-sh + 45, -260), (-sh + 40, -ls), (-sh - 12, -ls), (-sh, -55)]
    return g.extrude(pr, 50, "XZ")


# ---- curtain pocket and drapes -------------------------------------------------------------------------------------------
def curtain_pocket(height, width=440, lod=2, depth=480.0, **_):
    """The window-wall end of the bed wall: a dark full-height curtain pocket (front `depth` in front of the structural wall) with a vertical warm LED
    wash, then a beige drape (sinusoidal pleats, arch_treatments.drape) gathered at the end and a white sheer behind it (finer pleats). Frame x 0..width."""
    top = height - 40
    yf = W0 - depth
    pocket = [g.box(0, yf, 20, width, W0, top + 20)]
    leds = [_led(30, 30, 42, top - 10, yf - 4, yf)]
    sh = [g.translate(AT.drape(width - 20, top - 280, 46, 150), 10, yf - 50, 40)]
    dr = [g.translate(AT.drape(width - 60, top - 290, 140, 80), 45, yf - 50 - 14 - 140, 40)]
    rail = [g.box(0, yf - 215, top - 270, width, yf - 195, top - 250)]
    return _wrap("Curtain pocket and drapes", [_grp("Curtain pocket", pocket, "shadow_black", role="curtain"),
                                               _grp("Pocket LED wash", leds, "led_emitter", role="emitter"),
                                               _grp("Sheer", sh, "sheer_white", role="curtain", smooth=True),
                                               _grp("Drape", dr, "curtain_linen", role="curtain", smooth=True),
                                               _grp("Curtain track", rail, "black_metal", role="curtain")], role="curtain",
                 bom="Beige drape and white sheer on a curtain track, in a dark pocket with a vertical LED wash")


# ---- composition -------------------------------------------------------------------------------------------------------------
def _bake(node, dx, dy=0.0, dz=0.0):
    """Move a tree by (dx, dy, dz) by shifting its vertices (the wall frame carries no child offsets, so a treatment's bounds are its real extent)."""
    for m in node["meshes"]:
        m["v"] = [[round(v[0] + dx, 5), round(v[1] + dy, 5), round(v[2] + dz, 5)] for v in m["v"]]
    for c in node["children"]:
        _bake(c, dx, dy, dz)
    return node


FURR = 600.0  # the bed-wall fin's panels stand this far in front of the structural wall: a 0.6 m wardrobe recess (round 6 fit with the vanishing point: wardrobe front 170 behind the fin plane + its 430 depth)
PILLAR_BEHIND = 0.0  # the recess pillar's front face stands on the fin's panel plane (fit)
MIN_FREE_DEPTH = 4300.0  # the free depth left in front of the panels for the bed, the bench and a walkway; under it the recess is dropped


def furring_for(depth):
    """FURR when a room `depth` mm deep (structural wall to the far wall) can give it up, else 0 (the wardrobe then stands flush in front of the wall)."""
    return FURR if depth is None or depth - FURR >= MIN_FREE_DEPTH else 0.0


def _plain_box(x0, y0, z0, x1, y1, z1, mat, name, role="feature wall"):
    return _grp(name, [g.box(x0, y0, z0, x1, y1, z1)], mat, role=role)


def bed_wall(length, height, lod=2, bed_x0=None, bed_x1=None, furr=None, **_):
    """The whole bed wall for a free span `length` (corrected read, SPEC_v2). The panel zone stands FURR in front of the structural wall,
    starting where the bed's back pad starts: a narrow swirl (350), the beige lacquer field with the split AC, a 100 strip, one 300 smoked
    bronze mirror strip, a 100 strip and the curtain pocket with its drapes at the window end. Left of it: a black gloss glass panel (500), the
    glass wardrobe in the recess behind the panel plane (own lower ceiling with 2 downlights) and a 300 linen pillar at the recess front
    corner. A zone that does not fit is dropped, never squeezed. Returns (tree, parts_used)."""
    top = height
    used, kids = [], []
    fu = FURR if furr is None else furr  # 0: the room is too shallow for the recess, the panels stay on the wall and the wardrobe stands proud
    dy = -(fu - 18.0) if fu else 0.0  # panel generators put their back at the wall face; this moves them to the furred plane
    if bed_x0 is None:
        bed_x0 = length * 0.4
    strip_w, mir_w, gap, swirl_w, glass_w, pil_w = 100.0, 300.0, 5.0, 350.0, 600.0, 300.0
    x_s = min(max(0.0, bed_x0 + 80.0), max(0.0, length - swirl_w))  # the swirl starts 80 inside the back pad's left edge, as in the photo
    x_g = x_s + swirl_w + gap  # beige field
    beige_w = 1400.0
    group_w = 4 * gap + 2 * strip_w + mir_w  # strip, bronze mirror strip, strip (with their joints)
    pocket_w = length - (x_g + beige_w + group_w)  # LED wash, curtain pocket and drapes take the rest of the wall
    with_group = True
    if pocket_w < 440.0:  # a short wall: the beige field gives way first, then the strips and the mirror strip, never the swirl or the pocket
        beige_w = max(600.0, beige_w - (440.0 - pocket_w))
        pocket_w = length - (x_g + beige_w + group_w)
    if pocket_w < 440.0:
        with_group = False
        beige_w = max(0.0, min(1400.0, length - x_g - 440.0 - gap))
        pocket_w = length - (x_g + beige_w + gap) if beige_w >= 600 else 0.0
        if beige_w < 600:
            beige_w = 0.0
        if x_g + beige_w + gap + 440.0 > length:
            pocket_w = 0.0
    wlen = min(1320.0, x_s - glass_w - pil_w)  # fitted: the visible wardrobe is about 1.3 m wide
    panel_h = top - 20.0  # the lacquer stops 50 below the ceiling
    # solid furring behind the panel zone (greige) with a thin black plate on its face, so the 5 mm joints read dark
    zx0 = x_s
    if fu:
        kids.append(_wrap("Bed wall furring", [_grp("Furring", [g.box(zx0, W0 - fu + 18, 0, length - pocket_w, W0, top)], "greige_paint_pale", role="feature wall"),
                                               _grp("Joint plate", [g.box(zx0, W0 - fu + 16, 30, length - pocket_w, W0 - fu + 18, top - 50)], "shadow_black", role="feature wall")],
                         role="feature wall", bom="Furred bed wall: greige plastered body"))
    sw = swirl_panel(swirl_w, panel_h, lod, joint=1950.0, ribbon_top=2550.0)
    _bake(sw, x_s, dy, 0)
    kids.append(sw)
    used.append("swirl")
    if beige_w >= 600:
        gr = flat_panel_grid(beige_w, panel_h, lod, target_w=beige_w + 1, split=1950)
        _bake(gr, x_g, dy, 0)
        kids.append(gr)
        used.append("panel grid")
        if beige_w >= 600:
            ac = BF.split_ac(900, 290, 215, lod)
            _bake(ac, x_g + 40.0, W0 - 18 - 215 + dy, top - 330 - 330)  # measured on the photo: its left end sits about 190 right of the beige field's start
            kids.append(ac)
            used.append("split AC")
    xr = x_g + beige_w + gap
    for xx in ((xr, xr + strip_w + gap + mir_w + gap) if with_group else ()):
        st = flat_panel_grid(strip_w, panel_h, lod, target_w=strip_w + 1, split=1950)
        _bake(st, xx, dy, 0)
        kids.append(st)
    if with_group:
        ms = bronze_mirror_strips(panel_h, 1, int(mir_w), 0, lod, split=1850)
        _bake(ms, xr + strip_w + gap, dy, 0)
        kids.append(ms)
        used.append("mirror strips")
    if pocket_w >= 440.0:
        pk = curtain_pocket(top, pocket_w, lod, (fu - 70.0) if fu else 70.0)
        _bake(pk, length - pocket_w, 0, 0)
        kids.append(pk)
        used.append("curtain pocket and drapes")
        used.append("LED wash")
    # left zone: black gloss glass panel at the wardrobe-front plane, wardrobe in the recess, pillar at its front corner
    gx0 = x_s - glass_w
    if wlen >= 700:
        gy = W0 - 452.0
        kids.append(_wrap("Black glass panel", [_grp("Black glass slab", [g.box(gx0, gy - 12, 0, x_s, W0, top - 10)], "black_gloss", role="joinery"),
                                                _grp("Glass LED line", [_led(gx0 + 40, 1900, x_s - 40, 1906, gy - 14, gy - 12), _led(gx0 + 40, 1250, x_s - 40, 1256, gy - 14, gy - 12)],
                                                     "led_emitter", role="emitter")], role="joinery", bom="Black smoked gloss glass panel 500 mm"))
        used.append("black glass panel")
        wx0 = gx0 - wlen
        px0 = wx0 - pil_w
        pd = max(300.0, fu - PILLAR_BEHIND) if fu else 460.0  # pillar depth from the structural wall
        pl = fabric_pillar(top, pil_w, pd)
        _bake(pl, px0, 0, 0)
        kids.append(pl)
        used.append("pillar")
        wd = glass_wardrobe_filled(wlen, top, lod)
        _bake(wd, wx0, 0, 0)
        kids.append(wd)
        used.append("glass wardrobe")
        zt = 2710.0  # own lower ceiling over the recess with two downlights
        soffit = [g.box(px0, W0 - pd - 60.0, zt, gx0, W0, zt + 50)]
        kids.append(_wrap("Recess ceiling", [_grp("Recess soffit", soffit, "paint_warm_white", role="ceiling")], role="ceiling", bom="Lowered ceiling over the wardrobe recess"))
        for dx_ in (wx0 + wlen * 0.25, wx0 + wlen * 0.75):
            dl = AT.recessed_downlight(lod, 90)
            _bake(dl, dx_, W0 - 260.0, zt)
            kids.append(dl)
        used.append("recess downlights")
    # 1 mm cubes at both ends of the span, hidden at the floor line in the wall: the tree's bounds are the whole span, so it is placed where the plan says
    kids.append(_wrap("Span datum", [_grp("Datum", [g.box(0, W0 - 1, 0, 1, W0, 1), g.box(length - 1, W0 - 1, 0, length, W0, 1)], "greige_paint_pale", role="feature wall")], role="feature wall", bom="span datum"))
    return _wrap("Beige bed wall", kids, role="feature wall", bom=f"Bed wall {round(length)} mm: " + ", ".join(used)), used


def _treatment(length, height, lod=2, bed_x0=None, bed_x1=None, furr=None, **_):
    return bed_wall(length, height, lod, bed_x0, bed_x1, furr)[0]


AT.TREATMENTS[RECIPE] = (_treatment, RECIPE_LABEL + " (bed wall)", True)


def _mirror(length, height, lod=2, **kw):
    return wall_mirror(length, height, lod, **kw)


AT.TREATMENTS["wall_mirror"] = (_mirror, "full-height mirror, brass trims", False)
AT.QUIET[RECIPE] = None
