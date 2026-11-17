"""Interior-architecture treatments as real geometry (work packages B and C of docs/MODELLING_PLAN_2026-11-15.md).

Every generator returns a component tree (parts.node) in the frame the wall generators of furniture/fixtures.py use:
x 0..length along the wall, the wall face at y = 20, the room at y < 20 (front faces -y), z from the finished floor.
`TREATMENTS` maps the treatment's name to (generator, label, default feature-wall flag); cad_house._panelling and the
presets / AI4 design vocabulary (design_spec.PANELS) both read it, so a name works everywhere.

Curves are low-poly arcs (segments by LOD: 6 / 10 / 16 per quarter turn at most); every mesh is closed and outward
(g.check) because flutes, radiused corners and arches are real faces, not textures.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

W0 = 20.0  # wall face y
GAP = 12.0  # reveal / shadow gap between panels
SEG = {1: 3, 2: 5, 3: 8}  # segments per quarter turn


def _fix(m):
    """Flip every face when the mesh is closed but wound inward."""
    if g.check(m) == (True, False):
        m.f = [list(reversed(f)) for f in m.f]
    return m


def _prism(profile, z0, z1):
    """Prism of a simple (x, y) polygon between z0 and z1."""
    return _fix(g.translate(g.extrude(profile, z1 - z0, "XY"), 0, 0, z0))


def _rr(x0, x1, y_front, y_back, r, seg):
    """(x, y) outline of a panel plan: radiused front corners (r), square back. Counter-clockwise."""
    r = max(0.0, min(r, (x1 - x0) / 2 - 0.5, (y_back - y_front) - 0.5))
    if r < 0.5:
        return [(x0, y_front), (x1, y_front), (x1, y_back), (x0, y_back)]
    return (g.arc_points(x0 + r, y_front + r, r, 180, 270, seg) + g.arc_points(x1 - r, y_front + r, r, 270, 360, seg)
            + [(x1, y_back), (x0, y_back)])


def _ring(outer, inner, yf, yb):
    """Closed ring (a frame) between two (x, z) outlines with the same point count, from y = yf (front) to yb (back)."""
    m = g.Mesh()
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        (ox, oz), (oxj, ozj), (ix, iz), (ixj, izj) = outer[i], outer[j], inner[i], inner[j]
        m.poly([(ox, yf, oz), (oxj, yf, ozj), (ixj, yf, izj), (ix, yf, iz)])
        m.poly([(ix, yb, iz), (ixj, yb, izj), (oxj, yb, ozj), (ox, yb, oz)])
        m.poly([(ox, yf, oz), (ox, yb, oz), (oxj, yb, ozj), (oxj, yf, ozj)])
        m.poly([(ixj, yf, izj), (ixj, yb, izj), (ix, yb, iz), (ix, yf, iz)])
    return _fix(m)


def _rr_xz(x0, z0, x1, z1, r, seg):
    return [(x0 + x, z0 + z) for x, z in g.rounded_rect(x1 - x0, z1 - z0, r, seg)]


def _arch_xz(x0, z0, x1, z1, seg):
    """Arched opening outline (x, z): square springing, semicircular head of radius (x1-x0)/2."""
    r = (x1 - x0) / 2
    cz = z1 - r
    return [(x1, z0)] + g.arc_points((x0 + x1) / 2, cz, r, 0, 180, 4 * seg) + [(x0, z0)]


def _frame_rr(x0, z0, x1, z1, bar, r, yf, yb, seg):
    """Rounded-corner moulded frame ring."""
    r = max(bar + 1.0, r)
    return _ring(_rr_xz(x0, z0, x1, z1, r, seg), _rr_xz(x0 + bar, z0 + bar, x1 - bar, z1 - bar, r - bar, seg), yf, yb)


def _arch_frame(x0, z0, x1, z1, bar, yf, yb, seg):
    return _ring(_arch_xz(x0, z0, x1, z1, seg), _arch_xz(x0 + bar, z0 + bar * 0, x1 - bar, z1 - bar, seg), yf, yb)


def _led(x0, z0, x1, z1, y0, y1):
    return g.box(x0, y0, z0, x1, y1, z1)


def _wrap(name, kids, bom, role="feature wall"):
    return P.node(name, [], children=[k for k in kids if k], role=role,
                  bom=[{"type": "item", "item": bom, "qty": 1, "basis": "estimate"}])


def _grp(name, meshes, mat, role="feature wall"):
    meshes = [m for m in meshes if m is not None]
    return P.node(name, [(m, False) for m in meshes], role=role, material=(FINISHES[mat] if isinstance(mat, str) else mat)) if meshes else None


# ---- wall treatments ---------------------------------------------------------------------------------------------
def veneer_wall(length, height, lod=2, material="walnut_panel", bay=900, T=34, radius=90, trim="brass", **_):
    """Full-height veneer panel wall: bays `bay` wide, 34 mm proud, every outside corner radiused (a quarter-round of
    `radius`), 12 mm reveals with a slim metal trim, a shadow gap under the ceiling and a recessed plinth."""
    seg, top = SEG[lod], height - 20
    n = max(1, round((length + GAP) / (bay + GAP)))
    w = (length - (n - 1) * GAP) / n
    panels, trims = [], []
    for k in range(n):
        x0 = k * (w + GAP)
        panels.append(_prism(_rr(x0, x0 + w, W0 - T, W0 - 4, radius, seg), 60, top))
        if k:
            trims.append(g.box(x0 - GAP / 2 - 1.5, W0 - T + 6, 60, x0 - GAP / 2 + 1.5, W0 - 4, top))
    return _wrap("Veneer panel wall", [_grp("Veneer bays", panels, material), _grp("Reveal trims", trims, trim)],
                 f"Veneer panel wall {round(length)} mm: {n} full-height bays {round(w)} mm, radiused corners {radius} mm, metal reveals")


def curved_veneer_wall(length, height, lod=2, material="walnut_panel", T=60, **_):
    """Wave-profile veneer wall (the owner's curved panels): a sine front, amplitude T, one wave about every 700 mm."""
    seg, top = SEG[lod], height - 20
    waves = max(1, round(length / 700))
    pts_n = waves * 4 * seg
    front = [(length * i / pts_n, W0 - T / 2 - T / 2 * math.cos(2 * math.pi * waves * i / pts_n)) for i in range(pts_n + 1)]
    prof = front + [(length, W0 - 4), (0, W0 - 4)]
    return _wrap("Curved veneer wall", [_grp("Wave veneer", [_prism(prof, 60, top)], material)],
                 f"Wave-profile veneer wall {round(length)} mm, {waves} waves, full height")


def fluted_wall(length, height, lod=2, material="walnut", pitch=60, depth=28, framed=True, led=True, **_):
    """Fluted wall: half-round flutes on a backing board at `pitch`, optionally inside a moulded frame with a backlit
    reveal (LED strip in the gap behind the frame). Real half-cylinders, not a texture."""
    seg, top = max(3, SEG[lod] * 2), height - 20
    inset = 70 if framed else 0
    usable = length - 2 * inset
    n = max(1, int(usable // pitch))
    x0 = inset + (usable - n * pitch) / 2
    z0, z1 = (90, top - 70) if framed else (0, top)
    r = pitch / 2 - 1.5
    prof = [(x0, W0 - 4)]
    for k in range(n):
        prof += g.arc_points(x0 + k * pitch + pitch / 2, W0 - 12, r, 180, 360, seg)
    prof += [(x0 + n * pitch, W0 - 4)]
    flutes = _prism(prof, z0, z1)
    kids = [_grp("Flutes", [flutes], material)]
    if framed:
        bar = 45
        fr = [_frame_rr(0, 40, length, top, bar, 40, W0 - 26, W0 - 2, seg)]
        kids.append(_grp("Moulded frame", fr, material))
        if led:
            kids.append(_grp("Backlight", [g.box(bar + 4, W0 - 8, 52, length - bar - 4, W0 - 4, 56), g.box(bar + 4, W0 - 8, top - 56, length - bar - 4, W0 - 4, top - 52)],
                             "led_emitter", role="emitter"))
    return _wrap("Fluted wall", kids, f"Fluted wall {round(length)} mm: {n} half-round flutes at {pitch} mm pitch" + (", moulded frame, LED reveal" if framed else ""))


def moulded_frames(length, height, lod=2, material="paint_warm_white", target=900, **_):
    """Moulded panel frames with rounded corners over the full wall: tall frames, 30 mm bars, 14 mm proud."""
    seg, top = SEG[lod], height - 220
    n = max(1, round((length - 200) / target))
    w = (length - 200 - (n - 1) * 100) / n
    fr = [_frame_rr(100 + k * (w + 100), 180, 100 + k * (w + 100) + w, top, 30, 60, W0 - 14, W0, seg) for k in range(n)]
    return _wrap("Moulded frames", [_grp("Frames", fr, material, role="wall panelling")], f"{n} rounded moulded frames {round(w)} mm", role="wall panelling")


def arch_niche_wall(length, height, lod=2, panel="walnut", back="marble_beige", niche=700, **_):
    """Veneer wall with arched niches: each niche has an arched surround, a stone back and glass-edged shelves."""
    seg, top = SEG[lod], height - 20
    n = max(1, round(length / 1500))
    pw = (length - n * niche) / (n + 1)
    panels, backs, surrounds, shelves, leds = [], [], [], [], []
    for k in range(n + 1):
        x0 = k * (pw + niche)
        panels.append(_prism(_rr(x0, x0 + pw, W0 - 30, W0 - 4, 40, seg), 0, top))
        if k == n:
            break
        nx0, nx1 = x0 + pw, x0 + pw + niche
        hz = min(top - 150, 2300)
        surrounds.append(_arch_frame(nx0, 40, nx1, hz, 40, W0 - 34, W0 - 4, seg))
        # stone back: arch-shaped slab = arch outline prism seen in XZ
        arch = _arch_xz(nx0 + 40, 40, nx1 - 40, hz - 40, seg)
        m = g.Mesh()
        c = [(x, W0 - 8, z) for x, z in arch]
        m.poly(c[::-1])  # front face -y
        bk = [(x, W0 - 2, z) for x, z in arch]
        m.poly(bk)
        for i in range(len(arch)):
            j = (i + 1) % len(arch)
            m.poly([c[i], c[j], bk[j], bk[i]])
        backs.append(_fix(m))
        for z in (700, 1200, 1700):
            if z + 60 < hz - niche / 2:
                shelves.append(g.box(nx0 + 45, W0 - 220, z, nx1 - 45, W0 - 8, z + 18))
                leds.append(g.box(nx0 + 50, W0 - 12, z - 6, nx1 - 50, W0 - 8, z))
    return _wrap("Arched niche wall", [_grp("Veneer", panels, panel), _grp("Arched surrounds", surrounds, panel),
                                       _grp("Niche backs", backs, back), _grp("Shelves", shelves, "clear_glass"), _grp("Shelf LED", leds, "led_emitter", role="emitter")],
                 f"Arched niche wall {round(length)} mm: {n} arched niches {niche} mm, stone backs, lit glass shelves")


def slab_wall(length, height, lod=2, material="marble_statuario", trim="brass", slab_w=1200, **_):
    """Stone slab wall: full-height slabs about `slab_w` wide, 4 mm joints, brass joint inlays, 20 mm thick, a polished
    edge. Pairs are mirrored about their joint (book-match): the pair centre line is marked by the wider brass inlay."""
    top = height - 20
    n = max(1, round(length / slab_w))
    w = length / n
    slabs, inlays = [], []
    for k in range(n):
        x0 = k * w
        slabs.append(g.box(x0 + 2, W0 - 22, 50, x0 + w - 2, W0 - 2, top - 50))
        if k:
            inlays.append(g.box(x0 - (5 if k % 2 else 2), W0 - 24, 50, x0 + (5 if k % 2 else 2), W0 - 22 + 2, top - 50))
    return _wrap("Stone slab wall", [_grp("Slabs", slabs, material), _grp("Joint inlays", inlays, trim)],
                 f"Stone slab wall {round(length)} mm: {n} book-matched slabs {round(w)} mm, brass joint inlays")


def shelving_wall(length, height, lod=2, fin="walnut", back="walnut_panel", led=True, bay=700, **_):
    """Shelving wall: vertical fins (28 x 200 mm) between bays of `bay`, 25 mm shelves at 380 mm, LED strip lip under each
    shelf, a plinth cabinet band 600 mm high below, open above."""
    top = height - 20
    n = max(2, round(length / bay))
    pitch = length / n
    fins, shelves, leds, backs = [], [], [], [g.box(0, W0 - 10, 0, length, W0 - 2, top)]
    for k in range(n + 1):
        x = min(max(k * pitch, 14), length - 14)
        fins.append(g.box(x - 14, W0 - 220, 0, x + 14, W0 - 10, top))
    for k in range(n):
        x0, x1 = k * pitch + 14, (k + 1) * pitch - 14
        z = 640
        while z < top - 200:
            shelves.append(g.box(x0, W0 - 210, z, x1, W0 - 10, z + 25))
            if led:
                leds.append(g.box(x0 + 8, W0 - 200, z - 6, x1 - 8, W0 - 192, z))
            z += 380
    cab = g.box(0, W0 - 420, 0, length, W0 - 10, 600)
    return _wrap("Shelving wall", [_grp("Fins", fins, fin), _grp("Shelves", shelves, fin), _grp("Back panel", backs, back),
                                   _grp("Plinth cabinet", [cab], fin), _grp("Shelf LED", leds, "led_emitter", role="emitter")],
                 f"Shelving wall {round(length)} mm: {n + 1} fins, {len(shelves)} shelves with LED lips")


def fireplace_wall(length, height, lod=2, panel="walnut_panel", stone="marble_beige", **_):
    """Fireplace wall: veneer to full height with a stone surround (jambs, lintel, mantel shelf) around a dark firebox,
    centred; stone-faced pilasters either side."""
    top = height - 20
    cx = length / 2
    ow, oh = 1100, 900
    panels = [g.box(0, W0 - 30, 0, length, W0 - 4, top)]
    sj = [g.box(cx - ow / 2 - 120, W0 - 80, 0, cx - ow / 2, W0 - 30, oh + 120), g.box(cx + ow / 2, W0 - 80, 0, cx + ow / 2 + 120, W0 - 30, oh + 120),
          g.box(cx - ow / 2 - 120, W0 - 80, oh, cx + ow / 2 + 120, W0 - 30, oh + 120),
          g.box(cx - ow / 2 - 170, W0 - 130, oh + 120, cx + ow / 2 + 170, W0 - 30, oh + 160)]
    box = [g.box(cx - ow / 2, W0 - 34, 0, cx + ow / 2, W0 - 30, oh)]
    pil = [g.box(x, W0 - 34, 0, x + 300, W0 - 30, top) for x in (0, length - 300)] if length > 3000 else []
    return _wrap("Fireplace wall", [_grp("Veneer", panels, panel), _grp("Stone surround", sj + pil, stone), _grp("Firebox", box, "black_metal")],
                 f"Fireplace wall {round(length)} mm: stone surround {ow} x {oh} mm, mantel, veneer")


def tv_wall(length, height, lod=2, panel="walnut_panel", **_):
    """TV wall: a full-height back panel with a recessed centre field, LED reveal around it and a floating plinth shelf
    line at 400 mm (the console itself is furniture)."""
    seg, top = SEG[lod], height - 20
    fw = min(length - 400, 2600)
    x0 = (length - fw) / 2
    side = [_prism(_rr(0, x0, W0 - 28, W0 - 4, 30, seg), 0, top), _prism(_rr(x0 + fw, length, W0 - 28, W0 - 4, 30, seg), 0, top)]
    field = [g.box(x0, W0 - 14, 0, x0 + fw, W0 - 4, top)]
    leds = [g.box(x0 - 2, W0 - 22, 0, x0 + 2, W0 - 16, top), g.box(x0 + fw - 2, W0 - 22, 0, x0 + fw + 2, W0 - 16, top)]
    return _wrap("TV wall", [_grp("Side bays", side, panel), _grp("Recessed field", field, panel), _grp("Reveal LED", leds, "led_emitter", role="emitter")],
                 f"TV wall {round(length)} mm: recessed field {round(fw)} mm with LED reveals")


def classical_wall(length, height, lod=2, material="paint_warm_white", **_):
    """Classical panelling: pilasters with plinth and capital at both ends and between bays, rounded-corner panel frames
    in each bay, dado rail, cornice band. Painted with the wall; read by shadow."""
    seg, top = SEG[lod], height - 20
    n = max(1, round(length / 1400))
    pw = 160
    bay = (length - (n + 1) * pw) / n
    pil, fr, rails = [], [], []
    for k in range(n + 1):
        x0 = k * (bay + pw)
        pil += [g.box(x0, W0 - 40, 0, x0 + pw, W0, 180), g.box(x0 + 14, W0 - 28, 180, x0 + pw - 14, W0, top - 200),
                g.box(max(0, x0 - 10), W0 - 52, top - 200, min(length, x0 + pw + 10), W0, top - 140)]
        if k < n:
            bx0, bx1 = x0 + pw, x0 + pw + bay
            fr += [_frame_rr(bx0 + 70, 260, bx1 - 70, 880, 28, 50, W0 - 16, W0, seg), _frame_rr(bx0 + 70, 1100, bx1 - 70, top - 300, 28, 60, W0 - 16, W0, seg)]
    rails += [g.box(0, W0 - 28, 910, length, W0, 960), g.box(0, W0 - 60, top - 140, length, W0, top)]
    return _wrap("Classical wall", [_grp("Pilasters", pil, material, role="wall panelling"), _grp("Panel frames", fr, material, role="wall panelling"),
                                    _grp("Rails and cornice", rails, material, role="wall panelling")],
                 f"Classical panelling {round(length)} mm: {n + 1} pilasters, {len(fr)} rounded frames", role="wall panelling")


def upholstered_grid(length, height, lod=2, panel="fabric_beige", inlay="brass", **_):
    """Upholstered wall panel grid with bronze mirror strips in the vertical reveals."""
    seg, top = SEG[lod], height - 20
    n = max(2, round(length / 600))
    w = (length - (n - 1) * 24) / n
    rows = [(60, 1250), (1274, top - 60)]
    pan, strips = [], []
    for k in range(n):
        x0 = k * (w + 24)
        for z0, z1 in rows:
            pan.append(g.translate(g.rounded_box(w, 56, z1 - z0, 24, seg + 1), x0, W0 - 60, z0))  # soft: every edge rounded, 56 mm proud
        if k:
            strips.append(g.box(x0 - 20, W0 - 34, 60, x0 - 4, W0 - 28, top - 60))
    return _wrap("Upholstered grid wall", [_grp("Upholstered panels", pan, panel), _grp("Mirror strips", strips, inlay)],
                 f"Upholstered panel grid {round(length)} mm: {n} x 2 panels with bronze strips")


def pleated_wall(length, height, lod=2, material="fabric_beige", pleat=70, **_):
    """Pleated fabric wall: a zig-zag section, folds 70 mm, 28 mm deep."""
    top = height - 20
    n = max(2, int(length // pleat))
    d = 28
    pts = [(length * i / n, W0 - 4 - (d if i % 2 else 0)) for i in range(n + 1)]
    return _wrap("Pleated wall", [_grp("Pleats", [_prism(pts + [(length, W0 - 2), (0, W0 - 2)], 60, top - 40)], material)],
                 f"Pleated fabric wall {round(length)} mm, {n} folds")


def lattice_wall(length, height, lod=2, material="walnut", cell=260, **_):
    """Cube-lattice shelving wall: crossing 20 mm rails at `cell` pitch, 180 mm deep, open."""
    top = height - 200
    nx, nz = max(2, round(length / cell)), max(2, round(top / cell))
    dx, dz = length / nx, top / nz
    m = []
    for i in range(nx + 1):
        x = min(max(i * dx, 10), length - 10)
        m.append(g.box(x - 10, W0 - 180, 100, x + 10, W0 - 6, 100 + top))
    for j in range(nz + 1):
        m.append(g.box(0, W0 - 180, 100 + j * dz - 10, length, W0 - 6, 100 + j * dz + 10))
    return _wrap("Lattice wall", [_grp("Lattice", m, material), _grp("Back", [g.box(0, W0 - 6, 100, length, W0 - 2, 100 + top)], "limewash")],
                 f"Lattice shelving wall {round(length)} mm, {nx} x {nz} cubes")


def dado_fluted(length, height, lod=2, material="marble_beige", upper="ceramic_tile", **_):
    """Half-height fluted stone dado with an LED ledge above it and glossy stacked tile over."""
    seg, top = max(3, SEG[lod] * 2), height - 20
    h = 1000
    pitch = 36
    n = max(1, int(length // pitch))
    x0 = (length - n * pitch) / 2
    prof = [(x0, W0 - 4)]
    for k in range(n):
        prof += g.arc_points(x0 + k * pitch + pitch / 2, W0 - 12, pitch / 2 - 1.2, 180, 360, seg)
    prof += [(x0 + n * pitch, W0 - 4)]
    flutes = _prism(prof, 60, h)
    ledge = [g.box(0, W0 - 70, h, length, W0 - 2, h + 25)]
    ledl = [g.box(10, W0 - 12, h + 25, length - 10, W0 - 6, h + 31)]
    tiles = [g.box(0, W0 - 8, h + 31, length, W0 - 2, top)]
    return _wrap("Fluted dado wall", [_grp("Fluted dado", [flutes], material), _grp("Ledge", ledge, material), _grp("Ledge LED", ledl, "led_emitter", role="emitter"),
                                      _grp("Tile above", tiles, upper)], f"Fluted dado {h} mm with LED ledge and tile above, {round(length)} mm")


def cane_panel(length, height, lod=2, material="oak", pitch=22, **_):
    """Cane / rattan panel: a framed grid of 5 mm rods on a dark backing."""
    h = min(height - 20, 2100)
    n, m_ = max(2, int(length // pitch)), max(2, int(h // pitch))
    frame = _frame_rr(0, 0, length, h, 30, 6, W0 - 20, W0 - 2, 1)
    rods = [g.box(x - 2.5, W0 - 14, 30, x + 2.5, W0 - 10, h - 30) for x in [30 + i * (length - 60) / n for i in range(n + 1)]]
    rods += [g.box(30, W0 - 10, z - 2.5, length - 30, W0 - 6, z + 2.5) for z in [30 + j * (h - 60) / m_ for j in range(m_ + 1)]]
    return _wrap("Cane panel", [_grp("Frame", [frame], material), _grp("Cane weave", rods, "fabric_beige"), _grp("Backing", [g.box(30, W0 - 6, 30, length - 30, W0 - 2, h - 30)], "charcoal_paint")],
                 f"Cane panel {round(length)} x {round(h)} mm")


def glass_wardrobe(length, height, lod=2, frame="black_metal", glass="clear_glass", top=None, **_):
    """Built-in glass-fronted wardrobe wall: black-framed glass doors on a 450 mm carcass line with LED strips at the jambs
    (a built-in; loose wardrobes belong to the furniture generators)."""
    top = min(height - 20, 2700) if top is None else top  # top: a taller carcass (the bedroom recipe's wardrobe runs to the ceiling)
    n = max(2, round(length / 600))
    w = length / n
    fr, gl, leds = [], [], []
    for k in range(n):
        x0 = k * w
        fr.append(_frame_rr(x0 + 3, 100, x0 + w - 3, top, 28, 4, W0 - 460, W0 - 430, 1))
        gl.append(g.box(x0 + 31, W0 - 448, 128, x0 + w - 31, W0 - 444, top - 28))
        leds.append(g.box(x0 + 8, W0 - 430, 130, x0 + 14, W0 - 426, top - 30))
    plinth = [g.box(0, W0 - 450, 0, length, W0 - 4, 100)]
    return _wrap("Glass wardrobe wall", [_grp("Door frames", fr, frame), _grp("Glass", gl, glass), _grp("Plinth", plinth, frame), _grp("Jamb LED", leds, "led_emitter", role="emitter")],
                 f"Built-in glass wardrobe {round(length)} mm: {n} framed glass doors", role="joinery")


# name -> (generator, label, feature wall?). Every key is a valid design_spec.PANELS value.
TREATMENTS = {
    "veneer_wall": (veneer_wall, "full-height veneer panels, radiused corners", True),
    "curved_veneer": (curved_veneer_wall, "wave-profile veneer wall", True),
    "fluted": (fluted_wall, "fluted wall in a moulded frame, LED reveal", True),
    "moulded_frames": (moulded_frames, "rounded moulded panel frames", False),
    "arch_niche": (arch_niche_wall, "veneer wall with arched niches", True),
    "slab": (slab_wall, "book-matched stone slab wall", True),
    "shelving": (shelving_wall, "shelving wall with fins and LED lips", True),
    "fireplace": (fireplace_wall, "fireplace wall with stone surround", True),
    "tv_wall": (tv_wall, "TV wall with recessed field and LED reveal", True),
    "classical": (classical_wall, "classical pilasters and panel frames", False),
    "upholstered": (upholstered_grid, "upholstered panel grid with metal strips", True),
    "pleated": (pleated_wall, "pleated fabric wall", True),
    "lattice": (lattice_wall, "cube lattice shelving wall", True),
    "dado_fluted": (dado_fluted, "fluted stone dado with LED ledge, tile above", False),
    "cane": (cane_panel, "framed cane panel", True),
    "glass_wardrobe": (glass_wardrobe, "built-in glass wardrobe wall", True),
}


# the quieter treatment on the other walls of a room whose feature wall is `key` (composed scheme, not one loud wall)
QUIET = {"arch_niche": "wainscot", "lattice": "wainscot", "fireplace": "classical", "glass_wardrobe": "moulded_frames"}


def build(name, length, height, lod=2, **kw):
    """The tree for treatment `name` on a span `length` x `height`."""
    return TREATMENTS[name][0](length, height, lod, **kw)


# ---- ceilings (the face is the finished wall outline of the room, mm, counter-clockwise or not) ------------------------
def _bbox(face):
    xs, ys = [p[0] for p in face], [p[1] for p in face]
    return min(xs), min(ys), max(xs), max(ys)


def _rr_ring(x0, y0, x1, y1, r, w, z0, z1, seg):
    """Plan ring (outer rounded rectangle x0..x1 / y0..y1 radius r, bar width w) between z0 and z1."""
    outer = [(x0 + x, y0 + y) for x, y in g.rounded_rect(x1 - x0, y1 - y0, r, seg)]
    inner = [(x0 + w + x, y0 + w + y) for x, y in g.rounded_rect(x1 - x0 - 2 * w, y1 - y0 - 2 * w, max(1.0, r - w), seg)]
    m = g.Mesh()
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        (ax, ay), (bx, by), (cx, cy), (dx, dy) = outer[i], outer[j], inner[j], inner[i]
        m.poly([(ax, ay, z0), (bx, by, z0), (cx, cy, z0), (dx, dy, z0)][::-1])
        m.poly([(ax, ay, z1), (bx, by, z1), (cx, cy, z1), (dx, dy, z1)])
        m.poly([(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)])
        m.poly([(dx, dy, z0), (dx, dy, z1), (cx, cy, z1), (cx, cy, z0)])
    return _fix(m)


def raft_ceiling(face, ceiling, lod=2, inset=500, drop=150, radius=300, led=True):
    """Curved-corner raft: a rounded-rectangle drop ring `inset` in from the walls, `drop` below the soffit, with an
    upturned LED lip (emitter strip on its inner top edge) and a shadow gap. Returns the node, or None if too small."""
    x0, y0, x1, y1 = _bbox(face)
    X0, Y0, X1, Y1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
    if X1 - X0 < 1500 or Y1 - Y0 < 1500:
        return None
    seg, z1 = SEG[lod], ceiling
    ring = _rr_ring(X0, Y0, X1, Y1, radius, 160, z1 - drop, z1 - drop + 14, seg)
    lip = _rr_ring(X0 + 148, Y0 + 148, X1 - 148, Y1 - 148, max(1.0, radius - 148), 12, z1 - drop, z1 - drop + 90, seg)
    kids = [_grp("Raft board", [ring], "gypsum", role="ceiling"), _grp("Raft lip", [lip], "gypsum", role="ceiling")]
    if led:
        kids.append(_grp("Raft LED", [_rr_ring(X0 + 130, Y0 + 130, X1 - 130, Y1 - 130, max(1.0, radius - 130), 12, z1 - drop + 14, z1 - drop + 22, seg)], "led_emitter", role="emitter"))
    return _wrap("Raft ceiling", kids, f"Curved-corner raft {round(X1 - X0)} x {round(Y1 - Y0)} mm, LED lip", role="ceiling")


def coffer_ceiling(face, ceiling, lod=2, bay=1100, beam=120, depth=110):
    """Coffered ceiling: crossing beams (beam wide, depth deep) on a `bay` grid across the room's bounding box."""
    x0, y0, x1, y1 = _bbox(face)
    nx, ny = max(2, round((x1 - x0) / bay)), max(2, round((y1 - y0) / bay))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    bars = [g.box(x0 + i * dx - beam / 2, y0, ceiling - depth, x0 + i * dx + beam / 2, y1, ceiling) for i in range(1, nx)]
    bars += [g.box(x0, y0 + j * dy - beam / 2, ceiling - depth, x1, y0 + j * dy + beam / 2, ceiling) for j in range(1, ny)]
    return _wrap("Coffered ceiling", [_grp("Coffer beams", bars, "paint_warm_white", role="ceiling")], f"Coffered ceiling {nx} x {ny} bays", role="ceiling")


def slat_ceiling(face, ceiling, lod=2, slat=40, gap=30, drop=160, material="oak"):
    """Timber slat ceiling: 40 mm slats at 70 mm pitch hung `drop` below the soffit over the room."""
    x0, y0, x1, y1 = _bbox(face)
    x0, y0, x1, y1 = x0 + 150, y0 + 150, x1 - 150, y1 - 150
    n = max(1, int((x1 - x0) // (slat + gap)))
    s = [g.box(x0 + i * (slat + gap), y0, ceiling - drop - 60, x0 + i * (slat + gap) + slat, y1, ceiling - drop) for i in range(n)]
    return _wrap("Slat ceiling", [_grp("Slats", s, material, role="ceiling")], f"Slat ceiling {n} slats {slat} mm", role="ceiling")


def cornice_ring(face, ceiling, lod=2, h=140, d=110, material="paint_warm_white"):
    """Stepped cornice (three-step crown) around an orthogonal outline: boards at the walls' bounding box."""
    x0, y0, x1, y1 = _bbox(face)
    steps = [(h, d), (h * 0.6, d * 0.6), (h * 0.3, d * 0.3)]
    meshes = []
    for hh, dd in steps:
        meshes.append(_rr_ring(x0, y0, x1, y1, 0.5, dd, ceiling - hh, ceiling, 1))
    return _wrap("Cornice", [_grp("Cornice steps", meshes, material, role="ceiling")], "Stepped cornice, painted", role="ceiling")


CEILING_FEATURES = {"raft": raft_ceiling, "coffer": coffer_ceiling, "slats": slat_ceiling, "cornice": cornice_ring}


# ---- lighting fittings (x, y, z in the room frame; each node carries role "light" + lumen / colour temperature) ----
def _light(name, kids, lm, kelvin, w):
    n = P.node(name, [], children=[k for k in kids if k], role="light",
               bom=[{"type": "item", "item": f"{name} {w} W, {lm} lm, {kelvin} K", "qty": 1, "basis": "estimate"}])
    n["light"] = {"lumens": lm, "kelvin": kelvin, "watts": w}
    return n


def globe_pendant_cluster(count=3, lod=2, drop=900, glass="frosted_glass"):
    """Cluster of globe pendants on brass rods at staggered drops; top at z = 0 (the soffit), hangs down."""
    seg = SEG[lod] * 2
    kids = []
    for i in range(count):
        x = (i - (count - 1) / 2) * 260
        d = drop - (i % 2) * 220
        kids.append(_grp(f"Rod {i + 1}", [g.frustum((x, 0, 0), (x, 0, -d), 3, 3, 6)], "brass", role="pendant"))
        kids.append(_grp(f"Globe {i + 1}", [g.frustum((x, 0, -d), (x, 0, -d - 2 * 90), 90, 90, 3 * seg)], glass, role="pendant"))
        kids.append(_grp(f"Globe cap {i + 1}", [g.frustum((x, 0, -d), (x, 0, -d + 40), 20, 20, 8)], "brass", role="pendant"))
    return _light("Globe pendant cluster", kids, 900 * count, 2700, 8 * count)


def linear_pendant(length=1500, lod=2, drop=900):
    """Linear pendant: a slim bar with an emitter strip, two suspension cables."""
    kids = [_grp("Bar", [g.box(-length / 2, -30, -drop - 50, length / 2, 30, -drop)], "black_metal", role="pendant"),
            _grp("Emitter", [g.box(-length / 2 + 20, -20, -drop - 52, length / 2 - 20, 20, -drop - 50)], "led_emitter", role="emitter"),
            _grp("Cables", [g.frustum((x, 0, 0), (x, 0, -drop), 1.5, 1.5, 6) for x in (-length / 2 + 120, length / 2 - 120)], "black_metal", role="pendant")]
    return _light("Linear pendant", kids, 2400, 3000, 24)


def wall_sconce(lod=2):
    """Wall sconce: brass backplate, arm and a half-cylinder opal diffuser; back at y = 0, projects toward -y."""
    seg = SEG[lod] * 2
    kids = [_grp("Backplate", [g.frustum((0, 0, 0), (0, -14, 0), 55, 55, 3 * seg)], "brass", role="sconce"),
            _grp("Diffuser", [g.frustum((0, -14, -110), (0, -14, 110), 50, 50, 3 * seg)], "frosted_glass", role="sconce")]
    return _light("Wall light - sconce", kids, 300, 2700, 4)


def strip_light(length, lod=2):
    """LED strip in an aluminium profile (niches, under shelves, coves): x 0..length."""
    kids = [_grp("Profile", [g.box(0, -8, 0, length, 8, 6)], "aluminium", role="strip"), _grp("Strip", [g.box(2, -6, -2, length - 2, 6, 0)], "led_emitter", role="emitter")]
    return _light("LED strip", kids, round(length / 1000 * 700), 2700, round(length / 1000 * 8))


def recessed_downlight(lod=2, trim=95):
    """Recessed downlight: a 95 mm trim ring flush with the ceiling and the 70 mm recess (z 0 = ceiling face)."""
    seg = SEG[lod] * 2
    kids = [_grp("Trim ring", [g.frustum((0, 0, -2), (0, 0, 0), trim / 2, trim / 2, 3 * seg)], "white_paint" if "white_paint" in FINISHES else "light_white", role="downlight"),
            _grp("Recess", [g.frustum((0, 0, 0), (0, 0, 70), trim / 2 - 8, trim / 2 - 10, 3 * seg)], "black_metal", role="downlight"),
            _grp("Lens", [g.frustum((0, 0, -2.2), (0, 0, -2), trim / 2 - 14, trim / 2 - 14, 3 * seg)], "led_emitter", role="emitter")]
    return _light("Recessed downlight", kids, 850, 2700, 10)


# spoken names -> treatment key (design_plan reads this for "panels" asks)
ALIASES = {"slats": "fluted", "slatted": "fluted", "ribbed": "fluted", "flutes": "fluted", "fins": "shelving", "bookcase": "shelving",
           "stone": "slab", "marble": "slab", "arched": "arch_niche", "arch": "arch_niche", "arches": "arch_niche", "wave": "curved_veneer",
           "curved": "curved_veneer", "veneer": "veneer_wall", "tv": "tv_wall", "pilasters": "classical", "pilaster": "classical",
           "frames": "moulded_frames", "mouldings": "moulded_frames", "fabric": "upholstered", "tufted": "upholstered", "pleats": "pleated",
           "grid": "lattice", "cube": "lattice", "rattan": "cane", "dado": "dado_fluted", "wardrobe": "glass_wardrobe", "fire": "fireplace"}


# ---- window dressing (frame: x 0..width along the wall, y into the room, z up from the bottom edge) ------------------
def drape(width, height, depth=130, fold=95):
    """Drape panel with real folds: deep cosine pleats (one per `fold` mm) plus a slower second wave so the folds are
    unequal, 8 mm fabric, x 0..width, y 0..depth, z 0..height. Closed prism."""
    n = max(4, int(round(width / fold)))
    a = (depth - 8) / 2
    steps = 6 * n
    front = [(width * s / steps, a - a * math.cos(2 * math.pi * s * n / steps) * (0.85 + 0.15 * math.sin(2 * math.pi * s * 2.3 / steps))) for s in range(steps + 1)]
    back = [(x, y + 8) for x, y in reversed(front)]
    return g.extrude(front + back, height, "XY")


def roman_blind(width, height, folds=5, depth=70):
    """Roman blind: `folds` horizontal soft folds stacked at the head (sloping fabric, each `depth` deep), the rest hangs flat;
    x 0..width, top of the headrail at z = height. Fabric 8 mm."""
    pts = [(0, 0)]
    fh = (height * 0.55) / folds
    z = 0.0
    for k in range(folds):  # folds from the hem up: out and back in
        pts += [(depth * (0.6 if k % 2 else 1.0), z + fh * 0.5), (0, z + fh)]
        z += fh
    pts += [(0, height)]
    back = [(y + 8, z) for y, z in reversed(pts)]
    return g.extrude(pts + back, width, "YZ")


def venetian_blind(width, height, pitch=28):
    """Venetian blind: 25 mm slats at `pitch`, tilted 25 degrees, headrail on top; returns (slats mesh list, rail mesh)."""
    n = max(3, int(height // pitch))
    t = math.radians(25)
    slats = []
    for i in range(n):
        z = i * pitch
        dz, dy = 12 * math.sin(t), 12 * math.cos(t)
        slats.append(g.box(0, 0, z, width, 0.1, z + 0.1) if False else _slat(width, z, dy, dz))
    return slats, g.box(0, 0, height, width, 40, height + 30)


def _slat(width, z, dy, dz):
    m = g.Mesh()
    quad = [(0, -dy, z - dz), (width, -dy, z - dz), (width, dy, z + dz), (0, dy, z + dz)]
    top = [(x, y, zz + 1.5) for x, y, zz in quad]
    # a 1.5 mm thick tilted board as an extruded quad prism
    pts = [(0, 0, 0)]
    m.poly(quad[::-1])
    m.poly(top)
    for i in range(4):
        j = (i + 1) % 4
        m.poly([quad[i], quad[j], top[j], top[i]])
    return _fix(m)


def pelmet(width, height=180, depth=160):
    """Plain box pelmet / recessed-track cover above the drapes (painted with the wall)."""
    return g.box(-20, -10, 0, width + 20, depth, height)


def window_dressing(kind, span, glass_w, height, bottom=0.0):
    """Tree for a window's dressing: 'drapes' (two drapes + sheer + rod + pelmet), 'roman', 'venetian' or 'roller'."""
    kids = []
    if kind == "roman":
        kids.append(_grp("Roman blind", [roman_blind(glass_w, height * 0.7)], "curtain_linen", role="blind"))
        kids.append(_grp("Headrail", [g.box(0, 0, height * 0.7, glass_w, 45, height * 0.7 + 40)], "white_paint" if "white_paint" in FINISHES else "light_white", role="blind"))
    elif kind == "venetian":
        sl, rail = venetian_blind(glass_w, height * 0.8)
        kids.append(_grp("Slats", sl, "oak", role="blind"))
        kids.append(_grp("Headrail", [rail], "aluminium", role="blind"))
    elif kind == "roller":
        kids.append(_grp("Roller", [g.frustum((0, 25, height * 0.9), (glass_w, 25, height * 0.9), 28, 28, 16)], "aluminium", role="blind"))
        kids.append(_grp("Roller fabric", [g.box(0, 22, height * 0.35, glass_w, 30, height * 0.9)], "sheer_white", role="blind"))
    return P.node(f"{kind} blind", [], children=[k for k in kids if k], role="blind",
                  bom=[{"type": "item", "item": f"{kind} blind {round(glass_w)} mm wide", "qty": 1, "basis": "estimate"}])


# ---- beams, columns and feature walls (a dropped beam must never land half under a panel grid) ------------------------
MIN_CLEAR = 2400  # habitable rooms keep at least this clear height under any soffit
FURR_MAX = 150  # a furred-out feature wall deeper than this is too heavy: the beam is clad instead
SMALL_ROOM_M2 = 9


def beam_strategy(projection, depth, H, room_m2, along_wall=False, gap_to_wall=None, column=False, has_pair=True, cove=False):
    """How a beam (or column) at a feature wall is made seamless. Returns {strategy, why, furr_mm, clear_mm}:
    none     the beam hides in the wall thickness: panelling just runs to the false ceiling
    furr     the wall treatment is built out (projection + 25 mm) to the beam face, full height, so the beam disappears
    clad     the beam is wrapped in the same finish as the panels with matching joints, a shadow gap / LED lip at its soffit
    tray     a crossing beam close to a wall: a bulkhead fills the gap to the wall, the beam becomes the tray edge
    dummy    a crossing beam elsewhere: clad it and add a matching dummy beam on the opposite side for symmetry
    pilaster a column at the wall: clad as a pilaster (and a dummy one opposite when it has no pair)
    projection: mm the beam stands out from the wall face into the room; depth: mm below the slab; H: slab soffit height."""
    clear = round(H - depth)
    low = clear < MIN_CLEAR
    note = f" (soffit at {clear} mm is below {MIN_CLEAR}: cladding only, the ceiling is not dropped further)" if low else ""
    if column:
        return {"strategy": "pilaster", "furr_mm": 0, "clear_mm": clear, "dummy": not has_pair,
                "why": "column beside the feature wall: clad as a pilaster in the panel finish" + ("" if has_pair else ", with a matching dummy pilaster opposite")}
    if along_wall:
        if projection <= 5:
            return {"strategy": "none", "furr_mm": 0, "clear_mm": clear, "why": "beam sits inside the wall thickness: hidden, panelling runs to the false ceiling" + note}
        if projection <= FURR_MAX and room_m2 >= SMALL_ROOM_M2:
            return {"strategy": "furr", "furr_mm": round(projection + 25), "clear_mm": clear,
                    "why": f"beam projects {round(projection)} mm: wall treatment furred out {round(projection + 25)} mm to the beam face, full height" + note}
        reason = f"build-out of {round(projection + 25)} mm is deeper than {FURR_MAX} mm" if projection > FURR_MAX else f"room is small ({room_m2:.1f} m2)"
        return {"strategy": "clad", "furr_mm": 0, "clear_mm": clear, "why": f"{reason}: beam clad in the panel finish as a header, LED lip at its soffit" + note}
    if gap_to_wall is not None and gap_to_wall <= 700 and not low:
        return {"strategy": "tray", "furr_mm": 0, "clear_mm": clear, "why": f"beam {round(gap_to_wall)} mm from the wall: a bulkhead fills the gap, the beam is the tray edge"}
    return {"strategy": "dummy", "furr_mm": 0, "clear_mm": clear, "why": "beam crosses the ceiling: clad it and add a matching dummy beam opposite for symmetry" + note}


def clad_box(x0, y0, x1, y1, z0, z1, finish, name="Beam cladding", led=True, skin=20):
    """A box cladding round the plan rectangle (x0, y0, x1, y1) from z0 to z1 (mm, world), skin mm proud all round; an LED
    lip (emitter strip) along the soffit's long edge when led. Returns a tree."""
    X0, Y0, X1, Y1 = x0 - skin, y0 - skin, x1 + skin, y1 + skin
    kids = [_grp(name, [g.box(X0, Y0, z0 - skin, X1, Y1, z1)], finish, role="ceiling")]
    if led:
        if (X1 - X0) >= (Y1 - Y0):
            kids.append(_grp("Soffit LED", [g.box(X0 + 40, Y0 - 6, z0 - skin - 4, X1 - 40, Y0 + 14, z0 - skin)], "led_emitter", role="emitter"))
        else:
            kids.append(_grp("Soffit LED", [g.box(X0 - 6, Y0 + 40, z0 - skin - 4, X0 + 14, Y1 - 40, z0 - skin)], "led_emitter", role="emitter"))
    return _wrap(name, kids, f"{name} {round(X1 - X0)} x {round(Y1 - Y0)} mm", role="ceiling")


from . import bedroom_suite  # noqa: E402,F401  registers the beige_glass_bedroom and wall_mirror treatments
