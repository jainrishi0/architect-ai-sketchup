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
BF._reg("wardrobe_back", "Wardrobe Back Panel", "Wood", (74, 64, 56), 0.5)
BF._reg("beige_lacquer_low", "Beige Lacquer Lower Panel", "Paint", (196, 181, 159), 0.3)
BF._reg("bronze_glass_smoked", "Smoked Bronze Glass", "Glass", (96, 78, 64), 0.05, 0.0, alpha=0.55)
BF._reg("wardrobe_glass", "Lit Wardrobe Bronze Glass", "Glass", (70, 58, 48), 0.05, 0.0, alpha=0.7)
BF._reg("display_glass", "Black Display Glass", "Glass", (22, 19, 17), 0.03, 0.0, alpha=0.84)
BF._reg("drape_taupe", "Taupe Drape", "Fabric", (158, 138, 116), 0.95)
BF._reg("display_back", "Display Column Back", "Paint", (34, 30, 28), 0.5)
BF._reg("shirt_ivory", "Ivory Shirt", "Fabric", (226, 220, 206), 0.9)
BF._reg("shirt_taupe", "Taupe Jacket", "Fabric", (120, 108, 96), 0.9)
BF._reg("shirt_charcoal", "Charcoal Jacket", "Fabric", (58, 56, 58), 0.9)
BF._reg("shirt_sand", "Sand Knit", "Fabric", (178, 160, 134), 0.95)
FINISHES["shirt_ivory"]["color"] = [238, 234, 222]
FINISHES["shirt_charcoal"]["color"] = [38, 38, 42]
FINISHES["shirt_taupe"]["color"] = [128, 108, 90]
FINISHES["smoked_glass"].update({"color": [44, 38, 34], "alpha": 0.32})
FINISHES["smoked_glass_light"] = {"id": "smoked_glass_light", "name": "AI Light Bronze Glass", "category": "Glass", "color": [110, 98, 86], "alpha": 0.5, "roughness": 0.05, "metallic": 0}
BF.PBR.setdefault("smoked_glass_light", (0.05, 0.0, None, False))  # every finish has a PBR record (test_materials_pbr in any order)
RECIPE = "beige_glass_bedroom"
RECIPE_LABEL = "Beige glass-wardrobe bedroom"
_grp, _wrap, SEG = BF._grp, BF._wrap, BF.SEG


def _led(x0, z0, x1, z1, y0, y1):
    return g.box(x0, y0, z0, x1, y1, z1)


# ---- swirl -----------------------------------------------------------------------------------------------------------
def _swirl_field(x, z, cell_z):
    """Domain-warped stripe field (marble flow): many fine ribbons (about 80 mm pitch) that swell and pinch, different in each of the two cells.
    Positive = black. About 43 % of the area."""
    k = 0.0 if z < cell_z else 1.0
    zz = z + 380 * k
    u = (x + 0.5 * zz * (1 - 2 * k)) / 80.0 + 0.9 * math.sin(zz / 190.0 + x / 130.0 + 1.3 * k) + 0.5 * math.sin(zz / 95.0 + 1.8 * math.sin(x / 70.0))
    swell = 0.1 + 0.65 * math.sin(zz / 170.0 + x / 220.0 + 2.0 * k) * math.cos(x / 120.0 + zz / 300.0)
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
def flat_panel_grid(length, height, lod=2, material="beige_lacquer", target_w=1150, split=1400, joint=5.0, inset=0.0, low_material="beige_lacquer_low", **_):
    """Large flat panels in a grid, 5 mm dark shadow joints (a black backer shows through the joint). `inset` pulls the outer panel edges in, so two
    grids standing side by side show the dark backer between them. The panels under the split are a slightly darker lacquer, as in the photo."""
    top = height - 30
    cols = max(1, round(length / target_w))
    pw = (length - (cols - 1) * joint - 2 * inset) / cols
    rows = ((30, split - joint / 2, low_material), (split + joint / 2, top, material))
    up, low = [], []
    for c in range(cols):
        for z0, z1, mat in rows:
            (up if mat == material else low).append(g.box(inset + c * (pw + joint), W0 - 16, z0, inset + c * (pw + joint) + pw, W0 - 2, z1))
    back = [g.box(0, W0 - 3, 30, length, W0, top)]
    for c in range(1, cols):  # the joints are filled with a dark strip, so they read dark from any angle (not the lit side of a panel)
        back.append(g.box(inset + c * (pw + joint) - joint, W0 - 17, 30, inset + c * (pw + joint), W0 - 3, top))
    back.append(g.box(0, W0 - 17, split - joint / 2, length, W0 - 3, split + joint / 2))
    return _wrap("Flat panel grid", [_grp("Lacquer panels", up, material, role="feature wall"), _grp("Lacquer panels lower", low, low_material, role="feature wall"),
                                     _grp("Shadow joints", back, "shadow_black", role="feature wall")], role="feature wall",
                 bom=f"Flat lacquer panel grid {round(length)} mm: {cols} x 2 panels, {joint:g} mm shadow joints")


# ---- mirror strips and wall mirror -----------------------------------------------------------------------------------
def bronze_mirror_strips(height, n=2, width=300, gap=40, lod=2, split=None, bottom=40, **_):
    """Full-height smoked bronze mirror strips with a thin black reveal; each strip starts at x = k * (width + gap)."""
    top = height - 40
    glass, frames, leds = [], [], []
    for k in range(n):
        x0 = k * (width + gap)
        frames.append(g.box(x0 - 6, W0 - 28, 34, x0 + width + 6, W0 - 14, top + 6))
        for z0, z1 in (((bottom, split - 2.5), (split + 2.5, top)) if split else ((bottom, top),)):  # a horizontal joint at the grid split
            glass.append(g.box(x0, W0 - 40, z0, x0 + width, W0 - 28, z1))
    if gap:
        leds.append(_led(n * (width + gap) - gap + 14, 40, n * (width + gap) - gap + 22, top, W0 - 34, W0 - 28))
    return _wrap("Bronze mirror strips", [_grp("Strip reveals", frames, "black_metal", role="mirror"),
                                          _grp("Smoked bronze mirror glass", glass, "mirror_bronze_1", role="mirror"),
                                          _grp("Strip LED wash", leds, "led_emitter", role="emitter")], role="mirror",
                 bom=f"{n} full-height smoked bronze mirror strips {width} mm")


_MIRROR_TONES = [(204, 188, 166), (194, 177, 154), (184, 166, 142), (172, 154, 130), (160, 142, 118), (148, 130, 108)]  # warm bronze, lightest at the eye line, darker toward the head
for _i, _c in enumerate(_MIRROR_TONES):
    BF._reg(f"mirror_bronze_{_i}", f"Warm Bronze Glass {_i + 1}", "Glass", _c, 0.1, 1.0, alpha=0.30)  # alpha: the plain viewport sees the reflection copy through it; renders ignore it (true mirror)


def wall_mirror(length, height, lod=2, panel=1100, **_):
    """Full-height wall mirror in panels with thin brass trims between them and top and bottom. The viewport shows no reflections, so each
    panel is four stacked bands of a light warm bronze that darkens toward the top: it reads as mirror glass, not a dark block."""
    top = round(WARD["step"] * height)  # the mirror runs up to the ceiling step over it (measured: 0.954 of the ceiling height)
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
def fabric_pillar(height, width=300, depth=550, lod=2, wash_x=None, **_):
    """Beige travertine-toned pillar, full height, 300 wide, at the recess front corner: rounded body (library travertine), a warm LED wash down
    its edge and a glow band at its head. No pleats or seams: the photo shows a plain stone-toned post with a warm back glow."""
    top = height  # full height, up to the ceiling
    body = g.translate(g.rounded_box(width, depth, top, 22, 3), 0, W0 - depth, 0)
    yf = W0 - depth
    wx = width - 22 if wash_x is None else wash_x  # where the LED wash runs down the face
    wash = g.box(wx, yf - 4, 50, wx + 10, yf + 2, top - 60)
    glow = g.box(width * 0.1, yf - 3, top - 70, width * 0.9, yf + 3, top - 30)
    return _wrap("Fabric pillar", [_grp("Pillar stone", [body], "travertine", role="joinery", smooth=True),
                                   _grp("Pillar LED wash", [wash, glow], "led_emitter", role="emitter")], role="joinery",
                 bom=f"Travertine-toned pillar {width} x {depth} x {round(top)} mm with LED wash")


# ---- glass wardrobe with contents -----------------------------------------------------------------------------------------
def glass_wardrobe_filled(length, height, lod=2, top=None, z_dr=780.0, rail=1840.0, shelf=2060.0, hang_all=False, **_):
    """The built-in glass wardrobe of arch_treatments with smoked glass, a dark back and sides, a hanging rail with
    clothes, folded stacks, a drawer bank with LED slit handles and an LED strip under every shelf. Depth 430."""
    top = min(height - 20, 2700) if top is None else top
    shell = AT.glass_wardrobe(length, height, lod, frame="black_metal", glass="wardrobe_glass", top=top)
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
    kids.append(_grp("Glass smoked bays", gl_dark, "wardrobe_glass", role="glass"))
    back = [g.box(0, yb - 8, 100, length, yb, top), g.box(0, yf, 100, 18, yb, top), g.box(length - 18, yf, 100, length, yb, top)]
    kids.append(_grp("Wardrobe back and sides", back, "wardrobe_back", role="joinery"))
    shelves, leds, rails, drawers, slits = [], [], [], [], []
    shelves.append(g.box(18, yf, z_dr - 20, length - 18, yb - 8, z_dr))
    shelf_z = [shelf, top - 40]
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
        if k % 2 == 0 or hang_all:
            rails.append(g.frustum((x0 + 40, yf + 150, rail), (x0 + bw - 40, yf + 150, rail), 9, 9, 8))
            ng = 6 if bw >= 780 else 3  # a narrow bay holds three garments, inside its own width
            pitch = 108.0 if bw >= 780 else (bw - 450.0) / 2
            for i in range(ng):  # garments face the room, staggered in depth and across the bay so every one reads
                L = min(1020, rail - z_dr - 150) - (i * 53 % 160)
                gx = x0 + bw / 2 + (i - (ng - 1) / 2) * pitch  # round 7: grey and charcoal garments as in the photo (no ivory shirt)
                cl.append((tones[(2, 1, 2, 3, 1, 2)[i]], g.translate(_garment(L, i), gx, yf + 40 + i * (58 if ng == 6 else 120), rail - 14)))
        if k % 2 or hang_all:  # folded stacks: a full folded bay, or (every bay hanging, as in the reference) a low pile on the drawer top and piles on the top shelf
            if not hang_all:
                shelves.append(g.box(x0 + 18, yf, z_dr + 750, x0 + bw - 18, yb - 8, z_dr + 770))  # a second shelf in the folded bay
            for j in range(2 if not hang_all else k % 2):
                for h in range(5 if not hang_all else 2):
                    fold.append((tones[(j + h) % 4], g.translate(g.rounded_box(bw / 2 - 40, 320, 56, 6, 1), x0 + 24 + j * (bw / 2 - 20), yf + 40, z_dr + 20 + h * 58)))
            for j in range(2):
                for h in range(4 if top - shelf > 330 else max(1, int((top - shelf - 80) // 58))):
                    fold.append((tones[(j + h + 1) % 4], g.translate(g.rounded_box(bw / 2 - 40, 320, 56, 6, 1), x0 + 24 + j * (bw / 2 - 20), yf + 40, shelf + 22 + h * 58)))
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
def curtain_pocket(height, width=440, lod=2, depth=480.0, pleat=140.0, gap=64.0, **_):
    """The window end of the bed wall, as in the photo: a vertical warm LED wash on the pocket edge, then taupe pleated drapes (sinusoidal pleats,
    arch_treatments.drape) and, further right, the window with a white sheer in front of a pale glow. A short pocket (under 900) is the wash and a
    drape only. Frame x 0..width; the front stands `depth` in front of the structural wall."""
    top = height - 40
    yf = W0 - depth
    body = [g.box(0, yf, 20, width, W0, top + 20)]
    wash = [_led(0, 40, 14, top - 10, yf - 8, yf), _led(14, 40, 30, top - 10, yf - 3, yf)]
    kids = [_grp("Curtain pocket body", body, "beige_lacquer", role="curtain"), _grp("Pocket LED wash", wash, "led_emitter", role="emitter")]
    dw = min(width * 0.55, 900.0) if width >= 900 else width - 60
    dr = [g.translate(AT.drape(dw, top - 150, pleat, 85), 36, yf - gap - pleat, 40)]  # measured: the drapes stop about 110 under the ceiling, in the pocket
    sh, win = [], []
    wx = 36 + dw + 10
    if width - wx >= 300:
        win = [g.box(wx, yf - 3, 100, width - 20, yf, top - 80)]
        sh = [g.translate(AT.drape(width - wx - 20, top - 150, 46, 150), wx, yf - min(50.0, gap + 40.0), 40)]
    rail = [g.box(30, yf - gap - pleat - 11, top - 110, width, yf - gap - pleat + 9, top - 90)]
    kids += [_grp("Window glow", win, "light_white", role="curtain"), _grp("Sheer", sh, "sheer_white", role="curtain", smooth=True),
             _grp("Drape", dr, "drape_taupe", role="curtain", smooth=True), _grp("Curtain track", rail, "black_metal", role="curtain")]
    return _wrap("Curtain pocket and drapes", kids, role="curtain",
                 bom="Warm LED wash, taupe pleated drapes and a white sheer window on a curtain track")


# ---- black glass cladding beside the wardrobe -------------------------------------------------------------------------------
BG = dict(dx0=-15.0, dx1=0.0, z0=0.0, dtop=60.0)  # fitted to the photo mask (v5 scan): offsets of the black glass cladding, mm


def black_glass(x0, x1, top, y_front):
    """The black glass of the photo between the wardrobe return and the swirl: three full-height back-painted glass panels on a black backer,
    flush with the bed-wall panels (measured 53 mm proud). Panel widths in the measured proportions; no shelves: the bright lines in the photo
    are reflections of the pendant."""
    x0, x1 = x0 + BG["dx0"], x1 + BG["dx1"]
    w = x1 - x0
    cuts = [x0, x0 + w * 0.398, x0 + w * 0.759, x1]
    back = [g.box(x0, y_front + 8, BG["z0"], x1, W0, top - 10 - BG["dtop"])]
    glass = [g.box(a + 2.5, y_front, 30 + BG["z0"], b - 2.5, y_front + 8, top - 20 - BG["dtop"]) for a, b in zip(cuts, cuts[1:])]
    return _wrap("Black glass panels", [_grp("Glass backer", back, "shadow_black", role="feature wall"), _grp("Column glass", glass, "display_glass", role="glass")],
                 role="feature wall", bom=f"Black back-painted glass cladding {round(w)} mm, 3 panels")


# ---- composition -------------------------------------------------------------------------------------------------------------
def _bake(node, dx, dy=0.0, dz=0.0):
    """Move a tree by (dx, dy, dz) by shifting its vertices (the wall frame carries no child offsets, so a treatment's bounds are its real extent)."""
    for m in node["meshes"]:
        m["v"] = [[round(v[0] + dx, 5), round(v[1] + dy, 5), round(v[2] + dz, 5)] for v in m["v"]]
    for c in node["children"]:
        _bake(c, dx, dy, dz)
    return node


def _turn(node, x_back, run):
    """Quarter-turn a wall-frame tree into a return wing that faces +x: its back plane goes to x = x_back, its length runs from the bed wall
    face out to `run` in front of it (its own x = 0 end is the far end). A rotation, so the faces stay outward."""
    for m in node["meshes"]:
        m["v"] = [[round(x_back + W0 - v[1], 5), round(W0 - run + v[0], 5), v[2]] for v in m["v"]]
    for c in node["children"]:
        _turn(c, x_back, run)
    return node


# Measured layout of reference 39. Source: the vanishing points of the photo itself (level camera with a vertical lens shift, focal 862 px, view
# axis 41.5 degrees off the bed-wall normal) and MoGe-2 metric depth for the scale; every length was ray-cast onto the floor or the bed-wall
# plane. Widths in mm; heights as fractions of the ceiling height (3180 in the photo). See tools/photo_match.
ZONE = dict(swirl=685.0, beige=1414.0, strip_l=102.0, bronze=281.0, strip_r=110.0,  # along the bed wall, left to right; the beige field is centred on the bed
            display=1467.0,  # black glass between the wardrobe return and the swirl
            split=0.746,  # the horizontal joint
            ac_w=1180.0, ac_h=410.0, ac_d=230.0, ac_dx=110.0, ac_z=0.791)  # split AC: size, start after the left edge of the beige field, underside
WARD = dict(depth=460.0, run=1230.0, top=0.975, z_dr=0.366, rail=0.762, shelf=0.81,  # the wardrobe is a RETURN: perpendicular to the bed wall, facing the bed
            pillar_out=977.0, pillar_near=1911.0, pillar_w=272.0, pillar_d=300.0,  # pillar face in front of the wardrobe glass; its span from the bed wall
            step=0.954)  # underside of the ceiling step that runs along the mirror wall, over the pillar and on to the bed wall
FURR = 0.0  # the panels sit on the wall: the black glass is flush with them (measured), so the old 600 recess behind the panel plane does not exist
MIN_FREE_DEPTH = 4300.0


def furring_for(depth):
    """How far the bed-wall panels stand in front of the structural wall (0 since the measured layout; kept for the callers)."""
    return FURR if depth is None or depth - FURR >= MIN_FREE_DEPTH else 0.0


def _hits(keepout, x0, x1, d0, d1, pad=100.0):
    """Keep-out rectangles (x0, x1, d0, d1) of doors, windows and door swings, in the wall frame (x along the wall, d in front of it) that the box
    x0..x1 / d0..d1 (grown by `pad`) overlaps."""
    return [k for k in keepout or () if k[0] < x1 + pad and k[1] > x0 - pad and k[2] < d1 + pad and k[3] > d0 - pad]


def bed_wall(length, height, lod=2, bed_x0=None, bed_x1=None, furr=None, keepout=None, notes=None, **_):
    """The whole bed wall for a free span `length`, laid out as measured on the photo (ZONE, WARD). On the wall, left to right: black glass
    cladding, the swirl, the beige lacquer field centred on the bed with the split AC, a strip, one smoked bronze mirror strip, a strip, then the
    LED wash and the curtain pocket with its drapes at the window end. The glass wardrobe is a return wing at the left end of the black glass:
    perpendicular to the bed wall, facing the bed, 1.23 m long; it backs onto the side wall when that is within reach. The pillar stands 0.98 m
    in front of the glass line of the wardrobe, 1.91 to 2.18 m from the bed wall, under a ceiling step that runs on to the bed wall. A zone that does not fit is dropped, never squeezed.
    `keepout` lists the doors, windows and door swings of the room in the wall frame; the return, the pillar and its ceiling step never stand on one
    (the return is shortened, or the return / the pillar skipped, and `notes` says so). Returns (tree, parts_used)."""
    top = height
    used, kids = [], []
    notes = notes if notes is not None else []
    Z, Wd = ZONE, WARD
    if bed_x0 is None:
        cx = length * 0.55
    else:
        cx = (bed_x0 + (bed_x1 if bed_x1 is not None else bed_x0 + 2500.0)) / 2
    swirl_w, beige_w = Z["swirl"], Z["beige"]
    x_s = min(max(0.0, cx - beige_w / 2 - swirl_w), max(0.0, length - swirl_w))
    x_g = x_s + swirl_w  # beige field
    group_w = Z["strip_l"] + Z["bronze"] + Z["strip_r"]  # strip, bronze glass strip, strip (the 2.5 mm insets of the grids make the dark joints)
    pocket_w = length - (x_g + beige_w + group_w)  # LED wash, curtain pocket and drapes take the rest of the wall
    with_group = True
    if pocket_w < 440.0:  # a short wall: the beige field gives way first, then the strips and the mirror strip, never the swirl or the pocket
        beige_w = max(600.0, beige_w - (440.0 - pocket_w))
        pocket_w = length - (x_g + beige_w + group_w)
    if pocket_w < 440.0:
        with_group = False
        beige_w = max(0.0, min(Z["beige"], length - x_g - 440.0))
        pocket_w = length - (x_g + beige_w) if beige_w >= 600 else 0.0
        if beige_w < 600:
            beige_w = 0.0
        if x_g + beige_w + 440.0 > length:
            pocket_w = 0.0
    panel_h = top - 20.0
    split = round(Z["split"] * top)
    sw = swirl_panel(swirl_w, panel_h, lod, joint=split)
    _bake(sw, x_s, 0, 0)
    kids.append(sw)
    used.append("swirl")
    if beige_w >= 600:
        gr = flat_panel_grid(beige_w, panel_h, lod, target_w=beige_w + 1, split=split, inset=2.5)
        _bake(gr, x_g, 0, 0)
        kids.append(gr)
        used.append("panel grid")
        ac_w = min(Z["ac_w"], beige_w - 200.0)
        ac = BF.split_ac(ac_w, Z["ac_h"], Z["ac_d"], lod)
        _bake(ac, x_g + min(Z["ac_dx"], (beige_w - ac_w) / 2 + 35.0), W0 - 18 - Z["ac_d"], Z["ac_z"] * top)
        kids.append(ac)
        used.append("split AC")
    xr = x_g + beige_w
    for xx, sw_ in (((xr, Z["strip_l"]), (xr + Z["strip_l"] + Z["bronze"], Z["strip_r"])) if with_group else ()):
        st = flat_panel_grid(sw_, panel_h, lod, target_w=sw_ + 1, split=split, inset=2.5)
        _bake(st, xx, 0, 0)
        kids.append(st)
    if with_group:
        ms = bronze_mirror_strips(panel_h, 1, int(Z["bronze"]), 0, lod, split=split, bottom=1100)  # the strip runs down behind the headboard
        _bake(ms, xr + Z["strip_l"], 0, 0)
        kids.append(ms)
        used.append("mirror strips")
    if pocket_w >= 440.0:
        pk = curtain_pocket(top, pocket_w, lod, 20.0, pleat=100.0, gap=6.0)  # tight to the wall: the headboard's back pad passes in front of the drapes, as in the photo
        _bake(pk, length - pocket_w, 0, 0)
        kids.append(pk)
        used.append("curtain pocket and drapes")
        used.append("LED wash")
    # left zone: black glass on the wall, the wardrobe return at its left end, the pillar in front of the glass line of the wardrobe
    room = x_s - Wd["depth"]  # what is left for the black glass once the return has its depth
    if room >= 700:
        dw = room if room <= Z["display"] + 500.0 else Z["display"]  # reach the side wall when it is near, else the measured width and a free-standing return
        gx0 = x_s - dw
        kids.append(black_glass(gx0, x_s, top, W0 - 53.0))
        used.append("black glass panel")
        xb = gx0 - Wd["depth"]  # back plane of the return (the side wall when the black glass reaches it)
        wtop = round(Wd["top"] * top)
        xp = gx0 + Wd["pillar_out"]
        run = Wd["run"]
        hit = _hits(keepout, xb, xb + Wd["depth"], 0.0, run)
        if hit:  # a door, window or swing at the return: shorten it to stop short of the nearest one, or leave it out
            run = min(k[2] for k in hit) - 100.0
            if run >= 700.0:
                notes.append(f"glass wardrobe return shortened to {round(run)} mm: a door or window on the side wall is in the way")
            else:
                run = 0.0
                notes.append("glass wardrobe return not built: it would cover a door or window on the side wall (or its swing)")
        if run:
            wd = glass_wardrobe_filled(run, top, lod, top=wtop, z_dr=round(Wd["z_dr"] * top), rail=round(Wd["rail"] * top), shelf=round(Wd["shelf"] * top), hang_all=True)
            _turn(wd, xb, run)
            kids.append(wd)
            used.append("glass wardrobe")
        pn = Wd["pillar_near"] + Wd["pillar_w"]
        if _hits(keepout, xp - Wd["pillar_d"], xp, 0.0, pn) or _hits(keepout, xp - 150.0, xp, 0.0, pn):
            notes.append("pillar and ceiling step not built: they would clash with a door or window on the side wall (or its swing)")
        else:
            zst = round(Wd["step"] * top)  # underside of the ceiling step: the pillar stands under it
            pl = fabric_pillar(zst, Wd["pillar_w"], Wd["pillar_d"], wash_x=12.0)
            _turn(pl, gx0 + Wd["pillar_out"] - Wd["pillar_d"], Wd["pillar_near"] + Wd["pillar_w"])
            kids.append(pl)
            used.append("pillar")
            kids.append(_grp("Ceiling step over the alcove", [g.box(xp - 150.0, W0 - pn, zst, xp, W0, top)], "paint_warm_white", role="ceiling"))
        for fr_ in (0.3, 0.75):  # two downlights in the ceiling in front of the wardrobe
            dl = AT.recessed_downlight(lod, 90)
            _bake(dl, gx0 + 300.0, W0 - Wd["run"] * fr_, top)
            kids.append(dl)
        used.append("recess downlights")
    # 1 mm cubes at both ends of the span, hidden at the floor line in the wall: the bounds of the tree are the whole span, so it is placed where the plan says
    kids.append(_wrap("Span datum", [_grp("Datum", [g.box(0, W0 - 1, 0, 1, W0, 1), g.box(length - 1, W0 - 1, 0, length, W0, 1)], "greige_paint_pale", role="feature wall")], role="feature wall", bom="span datum"))
    return _wrap("Beige bed wall", kids, role="feature wall", bom=f"Bed wall {round(length)} mm: " + ", ".join(used)), used


def _treatment(length, height, lod=2, bed_x0=None, bed_x1=None, furr=None, keepout=None, notes=None, **_):
    return bed_wall(length, height, lod, bed_x0, bed_x1, furr, keepout, notes)[0]


AT.TREATMENTS[RECIPE] = (_treatment, RECIPE_LABEL + " (bed wall)", True)


def _mirror(length, height, lod=2, **kw):
    return wall_mirror(length, height, lod, **kw)


AT.TREATMENTS["wall_mirror"] = (_mirror, "full-height mirror, brass trims", False)
AT.QUIET[RECIPE] = None
