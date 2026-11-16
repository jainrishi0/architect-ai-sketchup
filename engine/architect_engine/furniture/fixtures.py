"""Fixtures and decor built from real parts (no blocks): close-coupled WC, basin vanity, table lamp, floor lamp,
potted plant. Front faces -y like every generator; sizes are typical catalogue sizes, stated in each docstring.
Bought-in items (sanitaryware, lamps) are scheduled as items, not designed for manufacture."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES


def _oval(m, sx, sy):
    return m.transformed(lambda p: (p[0] * sx, p[1] * sy, p[2]))


def toilet(lod=2):
    """Close-coupled WC, ~380 x 680 x 780 mm: pan (oval bowl), seat and lid, cistern against the wall (+y)."""
    seg = P.ROUND_SEG[lod] * 2
    white = FINISHES["light_white"]
    pan = _oval(g.lathe([(120, 0), (130, 120), (150, 300), (175, 400)], seg), 1.0, 1.45)
    seat = g.translate(g.rounded_box(360, 470, 35, 120, P.SEGMENTS[lod], rz=12), -180, -235, 400)
    cistern = g.translate(g.rounded_box(400, 180, 360, 30, P.SEGMENTS[lod], rz=20), -200, 160, 420)
    kids = [P.node("WC pan", [(g.translate(pan, 0, -20, 0), True)], role="sanitaryware", material=white),
            P.node("Seat and lid", [(seat, True)], role="sanitaryware", material=white),
            P.node("Cistern", [(cistern, True)], role="sanitaryware", material=white,
                   bom=[{"type": "item", "item": "Close-coupled WC with soft-close seat", "qty": 1, "basis": "estimate"}])]
    return P.node("WC", children=kids, at=(190, 340, 0), role="wc")


def basin_vanity(width, depth, lod=2):
    """Vanity: the kitchen base cabinet (carcass, shutter, plinth) at 850 mm with a stone top, a counter-top basin and
    a mixer tap (scheduled as bought-in)."""
    from .catalog import generate

    r = generate("kitchen_base", {"width": width, "depth": max(300, depth - 20), "counter_height": 850, "material_counter": "marble_white",
                                  "material_shutter": "laminate_oak"}, lod)
    tree = r["tree"]
    seg = P.ROUND_SEG[lod] * 2
    bowl = g.lathe([(60, 0), (150, 40), (205, 140)], seg)
    tap = g.frustum((0, 0, 0), (0, 0, 220), 18, 14, P.ROUND_SEG[lod])
    spout = g.frustum((0, 0, 200), (0, -140, 210), 10, 10, P.ROUND_SEG[lod])
    cx, cy = width / 2, depth / 2
    tree["children"] += [P.node("Basin", [(bowl, True)], at=(cx, cy - 10, 850), role="sanitaryware", material=FINISHES["light_white"],
                                bom=[{"type": "item", "item": "Counter-top basin 410 mm", "qty": 1, "basis": "estimate"}]),
                         P.node("Mixer tap", [(tap, True), (spout, True)], at=(cx, cy + 190, 850), role="hardware", material=FINISHES["chrome"],
                                bom=[P.hardware("Basin mixer tap", 1, modelled=True)])]
    tree["name"] = f"Basin vanity {round(width)} mm"
    return tree


def table_lamp(lod=2):
    """Bedside / desk lamp, 450 mm: turned base, stem, linen drum shade, emitter (light assigned in the renderer)."""
    seg = P.ROUND_SEG[lod] * 2
    base = g.lathe([(75, 0), (75, 20), (40, 40), (14, 60)], seg)
    stem = g.frustum((0, 0, 60), (0, 0, 260), 8, 8, P.ROUND_SEG[lod])
    shade = g.lathe([(95, 250), (130, 250), (130, 255), (105, 450), (95, 450)], seg)  # closed thin drum
    bulb = g.frustum((0, 0, 260), (0, 0, 330), 30, 30, P.ROUND_SEG[lod])
    return P.node("Table lamp", children=[P.node("Base", [(base, True), (stem, True)], role="lamp", material=FINISHES["brass"]),
                                          P.node("Shade", [(shade, True)], role="lamp shade", material=FINISHES["lampshade_linen"]),
                                          P.node("Lamp", [(bulb, True)], role="emitter", material=FINISHES["led_emitter"],
                                                 bom=[{"type": "item", "item": "Table lamp (bought in)", "qty": 1, "basis": "estimate"}])],
                  role="table lamp")


def floor_lamp(lod=2):
    """Floor lamp, 1600 mm: disc base, pole, drum shade, emitter."""
    seg = P.ROUND_SEG[lod] * 2
    base = g.frustum((0, 0, 0), (0, 0, 25), 150, 140, seg)
    pole = g.frustum((0, 0, 25), (0, 0, 1350), 12, 12, P.ROUND_SEG[lod])
    shade = g.lathe([(160, 1300), (200, 1300), (200, 1305), (175, 1600), (160, 1600)], seg)
    bulb = g.frustum((0, 0, 1350), (0, 0, 1430), 32, 32, P.ROUND_SEG[lod])
    return P.node("Floor lamp", children=[P.node("Base and pole", [(base, True), (pole, True)], role="lamp", material=FINISHES["black_metal"]),
                                          P.node("Shade", [(shade, True)], role="lamp shade", material=FINISHES["lampshade_linen"]),
                                          P.node("Lamp", [(bulb, True)], role="emitter", material=FINISHES["led_emitter"],
                                                 bom=[{"type": "item", "item": "Floor lamp (bought in)", "qty": 1, "basis": "estimate"}])],
                  role="floor lamp")


def slatted_panel(width, height=2400, slat=45, gap=18, depth=22, lod=2, material="walnut"):
    """Fluted / slatted feature wall: 12 mm backing board and vertical solid slats (front faces -y, wall at +y).
    Depth 34 mm overall; the slats stop 12 mm short of the panel ends."""
    back = P.eased((width, 12, height), 1.0)
    n = max(1, int((width - 24 + gap) // (slat + gap)))
    x0 = (width - (n * slat + (n - 1) * gap)) / 2
    slats = [g.translate(P.eased((slat, depth, height - 24), 2.0), x0 + k * (slat + gap), 0, 12) for k in range(n)]
    m = FINISHES[material]
    return P.node(f"Slatted wall panel {round(width)} mm", children=[
        P.node("Backing board", [(g.translate(back, 0, depth, 0), False)], role="panel", material=m),
        P.node("Slats", [(s, False) for s in slats], role="panel", material=m,
               bom=[{"type": "item", "item": f"Slatted wall panel {round(width)} x {round(height)} mm ({n} slats {slat} x {depth} mm)",
                     "qty": 1, "basis": "estimate"}])], role="wall panel")


def scatter_cushion(size=450, depth=150, material="accent_terracotta", lod=2):
    """Decorative cushion standing up (leaning back): plump rounded pad, front faces -y."""
    m = g.rounded_box(size, depth, size, depth * 0.45, P.SEGMENTS[lod], rz=size * 0.18)
    return P.node("Scatter cushion", [(m, True)], role="cushion", material=FINISHES[material],
                  bom=[{"type": "item", "item": f"Scatter cushion {size} x {size} mm", "qty": 1, "basis": "estimate"}])


def throw(width, length=550, material="accent_sage", lod=2):
    """Bed throw / runner folded across the foot of the bed, hanging 120 mm over both sides."""
    m = g.rounded_box(width, length, 22, 10, P.SEGMENTS[lod], rz=10)
    drops = [g.translate(g.rounded_box(12, length, 140, 6, P.SEGMENTS[lod], rz=5), x, 0, -130) for x in (-8, width - 4)]
    return P.node("Bed throw", [(m, True)] + [(d, True) for d in drops], role="bedding", material=FINISHES[material],
                  bom=[{"type": "item", "item": "Bed throw", "qty": 1, "basis": "estimate"}])


def bench(width=1300, depth=420, height=450, lod=2, fabric="fabric_boucle", wood="walnut"):
    """Upholstered bench: padded top on a solid-wood frame with four tapered legs."""
    top = P.cushion("Bench seat", width, depth, 110, 30, lod, FINISHES[fabric], (0, 0, height - 110), rz=28, role="seat")
    legs = [P.leg("tapered_square", height - 110, 45, (x, y, 0), lod, FINISHES[wood]) for x in (60, width - 60) for y in (60, depth - 60)]
    return P.node("Upholstered bench", children=[top] + legs, role="bench")


def vase(height=320, lod=2, material="light_white"):
    """Ceramic vase (turned) with a few dried stems."""
    seg = P.ROUND_SEG[lod] * 2
    from .lib_core import soft_profile
    body = g.lathe(soft_profile([(40, 0), (85, height * 0.35), (60, height * 0.75), (35, height * 0.9), (42, height)], 5), max(seg, 24))
    stems = [g.frustum((0, 0, height - 20), (dx, dy, height + 280), 3, 2, 6) for dx, dy in ((60, 10), (-40, 50), (10, -70))]
    return P.node("Vase", children=[P.node("Vase body", [(body, True)], role="decor", material=FINISHES[material]),
                                    P.node("Dried stems", [(s, True) for s in stems], role="decor", material=FINISHES["teak"])],
                  role="decor", bom=[{"type": "item", "item": "Decor vase", "qty": 1, "basis": "estimate"}])


def books(lod=2):
    """A stack of three coffee-table books."""
    out, z = [], 0.0
    for k, (w, d, t, mat) in enumerate(((320, 250, 35, "accent_terracotta"), (300, 230, 30, "light_white"), (260, 200, 28, "accent_sage"))):
        out.append(P.node(f"Book {k + 1}", [(g.translate(P.eased((w, d, t), 1.5), -w / 2 + k * 8, -d / 2 - k * 6, z), False)],
                          role="decor", material=FINISHES[mat]))
        z += t
    return P.node("Books", children=out, role="decor")


def art(width=1000, height=700, material="accent_ochre"):
    """Framed canvas: 25 mm black frame, linen canvas tinted to the accent colour (abstract, not a picture)."""
    f, w, h = 25, width, height
    # four mitred rails, each its own solid (touching bars in one group merge into a non-solid in SketchUp)
    rails = {"bottom": [(0, 0), (w, 0), (w - f, f), (f, f)], "top": [(f, h - f), (w - f, h - f), (w, h), (0, h)],
             "left": [(0, 0), (f, f), (f, h - f), (0, h)], "right": [(w, 0), (w, h), (w - f, h - f), (w - f, f)]}
    canvas = g.box(f, 5, f, width - f, 25, height - f)
    frame = [P.node(f"Frame rail - {k}", [(g.extrude(pts, 30, "XZ"), False)], role="frame", material=FINISHES["black_metal"])
             for k, pts in rails.items()]
    # an abstract composition on a linen mount, 2 mm proud of it: a large accent field, a dark block overlapping its
    # corner and a thin brass line (a flat tinted rectangle read as a placeholder in the viewport)
    iw, ih = w - 2 * f, h - 2 * f
    mx, mz = f + iw * 0.12, f + ih * 0.14  # the mount's margin
    aw, ah = iw - 2 * iw * 0.12, ih - 2 * ih * 0.14
    shapes = [("Field", (mx, mz, mx + aw * 0.62, mz + ah), material),
              ("Block", (mx + aw * 0.5, mz + ah * 0.22, mx + aw, mz + ah * 0.78), "fabric_charcoal"),
              ("Line", (mx + aw * 0.08, mz + ah * 0.30, mx + aw * 0.92, mz + ah * 0.30 + max(6, ah * 0.018)), "brass")]
    comp = [P.node(f"Art - {n}", [(g.box(x0, 3 - 2 * (i + 1) * 0.5, z0, x1, 5, z1), False)], role="art", material=FINISHES[m])
            for i, (n, (x0, z0, x1, z1), m) in enumerate(shapes)]
    return P.node("Wall art", children=[P.node("Frame", children=frame, role="frame"),
                                        P.node("Canvas", [(canvas, False)], role="art", material=FINISHES["fabric_beige"])] + comp,
                  role="art", bom=[{"type": "item", "item": f"Framed art {width} x {height} mm", "qty": 1, "basis": "estimate"}])


def _leaf(length, width):
    """One leaf: a flat lens-shaped blade pointing along +y (closed solid, 3 mm thick)."""
    pts = [(0.0, 0.0)]
    for k in range(1, 8):
        t = k / 8
        w = width / 2 * math.sin(math.pi * t ** 0.8)
        pts.append((w, length * t))
    pts.append((0.0, length))
    pts += [(-x, y) for x, y in reversed(pts[1:-1])]
    return g.extrude(pts, 3, "XY")


def plant(diameter=600, lod=2):
    """Potted plant: ceramic planter, three stems and a crown of ~36 large leaves (fiddle-leaf style) in three tiers,
    each leaf one shared definition tilted out and up. Stylised, but reads as a plant from every side."""
    import random
    from .lib_core import soft_profile
    seg = P.ROUND_SEG[lod] * 2
    r = diameter / 2
    pot = g.lathe(soft_profile([(r * 0.40, 0), (r * 0.52, 120), (r * 0.58, 300), (r * 0.56, 380), (r * 0.5, 400), (r * 0.46, 392), (0.0, 392)], 3), max(seg, 24))
    rnd = random.Random(7)
    leaf_m = _leaf(r * 1.05, r * 0.5)
    leaves = []
    tiers = ((520, 28, 10, 0.7), (700, 45, 10, 0.85), (880, 62, 8, 0.65))
    for z0, tilt, n, sc in tiers:
        for i in range(n):
            az = 360.0 * i / n + rnd.uniform(-12, 12) + z0 * 0.1
            leaves.append(P.node("Leaf", [(leaf_m, True)], at=(0, 0, z0 + rnd.uniform(-30, 30)), rot=az, tilt=tilt + rnd.uniform(-10, 10),
                                 role="foliage", material=FINISHES["foliage"], k=P.key("leaf", r, sc)))
    stems = [g.frustum((0, 0, 380), (dx, dy, 900), 7, 4, 8) for dx, dy in ((0, 0), (r * 0.12, 0), (-r * 0.1, r * 0.1))]
    return P.node("Potted plant", children=[P.node("Planter", [(pot, True)], role="planter", material=FINISHES["light_white"]),
                                            P.node("Stems", [(m, True) for m in stems], role="stem", material=FINISHES["teak"])] + leaves,
                  role="plant", bom=[{"type": "item", "item": "Indoor plant (stylised)", "qty": 1, "basis": "estimate"}])


def mirror(width=600, height=800):
    """Wall mirror: a 6 mm silvered pane on a 14 mm backing board (front at y = 0, wall side at y = 20)."""
    return P.node("Mirror", children=[P.node("Mirror glass", [(g.box(0, 0, 0, width, 6, height), False)], role="mirror", material=FINISHES["chrome"]),
                                      P.node("Mirror backing", [(g.box(15, 6, 15, width - 15, 20, height - 15), False)], role="frame",
                                             material=FINISHES["black_metal"])],
                  role="mirror", bom=[{"type": "item", "item": f"Bathroom mirror {width} x {height} mm", "qty": 1, "basis": "estimate"}])


def shower(size=900, height=2000):
    """Walk-in shower for a room corner (back wall at y = size, side wall at x = size): 40 mm tray, an 8 mm fixed
    glass screen on the open front leaving a 300 mm entry, a wall-mounted rain head at 2100 and a mixer at 1100."""
    tray = g.box(0, 0, 0, size, size, 40)
    screen = g.box(300, 0, 40, size, 8, height)
    arm = g.box(size / 2 - 15, size - 350, 2080, size / 2 + 15, size, 2100)
    head = g.box(size / 2 - 100, size - 450, 2060, size / 2 + 100, size - 250, 2080)
    mixer = g.box(size / 2 - 40, size - 60, 1060, size / 2 + 40, size, 1140)
    return P.node("Walk-in shower", children=[
        P.node("Shower tray", [(tray, False)], role="sanitaryware", material=FINISHES["light_white"]),
        P.node("Shower screen", [(screen, False)], role="glass", material=FINISHES["clear_glass"]),
        P.node("Shower arm", [(arm, False)], role="hardware", material=FINISHES["chrome"]),
        P.node("Rain head", [(head, False)], role="hardware", material=FINISHES["chrome"]),
        P.node("Shower mixer", [(mixer, False)], role="hardware", material=FINISHES["chrome"])],
        role="shower", bom=[{"type": "item", "item": f"Walk-in shower {size} x {size} mm: tray, 8 mm toughened screen, rain head, mixer",
                             "qty": 1, "basis": "estimate"}])


def bar_stool(lod=2, seat_h=650, material_seat="leather_tan", material_frame="brass"):
    """Counter stool for a 900 mm island: a 380 mm upholstered round seat with a welt, four splayed metal legs and a
    footrest ring at 300 mm (front faces -y, centred on x = y = 0)."""
    seg = P.ROUND_SEG[lod] * 2
    seat = g.lathe([(0, 0), (175, 0), (190, 20), (190, 55), (175, 70), (0, 72)], seg)  # poles on the axis: 0.01 mm rings left slivers SketchUp drops
    legs, ring = [], []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        legs.append(g.frustum((math.cos(a) * 210, math.sin(a) * 210, 0), (math.cos(a) * 130, math.sin(a) * 130, seat_h), 11, 9, P.ROUND_SEG[lod]))
    rr = 180  # footrest ring radius at 300 mm (between the splayed legs)
    for k in range(16):
        a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        ring.append(g.frustum((math.cos(a0) * rr, math.sin(a0) * rr, 300), (math.cos(a1) * rr, math.sin(a1) * rr, 300), 7, 7, 6))
    return P.node("Counter stool", children=[
        P.node("Stool seat", [(g.translate(seat, 0, 0, seat_h), True)], role="seat", material=FINISHES[material_seat]),
        P.node("Stool frame", [(m, True) for m in legs + ring], role="frame", material=FINISHES[material_frame])],
        role="stool", bom=[{"type": "item", "item": "Counter stool, 650 mm seat", "qty": 1, "basis": "estimate"}])


def kitchen_island(length, depth=1000, lod=2, overhang=300, stools=None, shutter="laminate_oak", top="marble_statuario"):
    """Kitchen island with a breakfast bar: real base cabinets (600 deep, 860 to the cabinet top) facing -y, a finished
    18 mm back panel, one continuous 40 mm stone top (900 mm counter) overhanging `overhang` mm on the seating side
    (+y) for knee room, and counter stools under the overhang (one per 600 mm, at most 4). x 0..length, y 0..depth."""
    from .catalog import generate

    cab_d = depth - overhang - 18
    n = max(1, math.ceil(length / 900))
    w = length / n
    kids = []
    for k in range(n):
        r = generate("kitchen_base", {"width": round(w, 1), "depth": round(cab_d), "counter_height": 860, "counter_thickness": 10,
                                      "material_shutter": shutter, "drawers": 3 if k % 2 == 0 else 0}, lod)
        kids.append({**r["tree"], "at": [k * w, 0, 0], "rot": 0.0})
    kids.append(P.node("Island back panel", [(g.box(0, cab_d, 100, length, cab_d + 18, 860), False)], role="panel", material=FINISHES[shutter]))
    slab = g.rounded_box(length + 50, depth + 25, 40, 4, P.SEGMENTS[lod], rz=4)
    kids.append(P.node("Island top", [(g.translate(slab, -25, -25, 860), False)], role="counter", material=FINISHES[top],
                       bom=[{"type": "item", "item": f"Stone island top {round(length + 50)} x {round(depth + 25)} x 40 mm", "qty": 1, "basis": "fabrication"}]))
    ns = stools if stools is not None else min(4, max(1, int(length // 600)))
    for k in range(ns):
        st = bar_stool(lod)
        kids.append({**st, "at": [length * (k + 0.5) / ns, depth + 60, 0], "rot": 180.0})
    return P.node("Kitchen island with breakfast bar", children=kids, role="kitchen island")


def _ring(X0, Z0, X1, Z1, w, yf, yb):
    """A closed rectangular frame (a picture-frame ring) in the XZ plane: outer X0..X1 x Z0..Z1, bars `w` wide, from
    y = yf (front) to yb (back)."""
    m = g.Mesh()
    a0, a1, c0, c1 = X0 + w, X1 - w, Z0 + w, Z1 - w
    for y, rev in ((yf, False), (yb, True)):  # front ring faces -y, back ring +y
        for q in (((X0, Z0), (X1, Z0), (a1, c0), (a0, c0)), ((X1, Z0), (X1, Z1), (a1, c1), (a1, c0)),
                  ((X1, Z1), (X0, Z1), (a0, c1), (a1, c1)), ((X0, Z1), (X0, Z0), (a0, c0), (a0, c1))):
            pts = [(x, y, z) for x, z in q]
            m.poly(pts[::-1] if rev else pts)
    for x0, x1, z0, z1, inner in ((X0, X1, Z0, Z1, False), (a0, a1, c0, c1, True)):
        sides = [[(x0, yf, z0), (x0, yb, z0), (x1, yb, z0), (x1, yf, z0)],  # bottom, normal -z
                 [(x0, yf, z1), (x1, yf, z1), (x1, yb, z1), (x0, yb, z1)],  # top, +z
                 [(x0, yf, z0), (x0, yf, z1), (x0, yb, z1), (x0, yb, z0)],  # left, -x
                 [(x1, yf, z0), (x1, yb, z0), (x1, yb, z1), (x1, yf, z1)]]  # right, +x
        for f in sides:
            m.poly(f[::-1] if inner else f)  # the hole's faces look into the hole
    return m


def wall_mouldings(length, height, lod=2, dado=900, skirting=150, cornice=200, material="paint_warm_white", target=850):
    """Neoclassical wall panelling for one wall span, as applied mouldings (painted with the wall, read by shadow):
    a 50 mm dado rail at `dado`, framed lower panels between the skirting and the rail, and tall framed upper panels
    from 150 mm above the rail to `cornice` below the ceiling. Frames are 30 mm wide, 12 mm proud, about `target` mm
    apart, inset 90 mm from the span ends and the rails. x 0..length along the wall, back (wall face) at y = 20,
    front faces -y."""
    m = FINISHES[material]
    D = 20  # the rail stands 20 mm proud of the wall; frames 12 mm
    bars = []

    def bar(x0, z0, x1, z1, proud=12):
        return g.translate(g.rounded_box(x1 - x0, proud, z1 - z0, min(3.0, (x1 - x0) / 2 - 0.1, (z1 - z0) / 2 - 0.1), P.SEGMENTS[lod]),
                           x0, D - proud, z0)

    def frames(z0, z1):
        n = max(1, round((length - 180) / target))
        w = (length - 180 - (n - 1) * 90) / n  # 90 mm between frames
        out = []
        for k in range(n):
            x0 = 90 + k * (w + 90)
            out.append(_ring(x0, z0, x0 + w, z1, 30, D - 12, D))  # one closed solid per frame (four abutting bars are not manifold)
        return out
    rail = g.translate(g.rounded_box(length, D, 50, 6, P.SEGMENTS[lod], rz=6), 0, 0, dado - 25)
    lower = frames(skirting + 90, dado - 25 - 90) if dado - skirting > 400 else []
    upper = frames(dado + 25 + 150, height - cornice - 90) if height - cornice - dado > 900 else []
    bars = [(rail, False)] + [(b, False) for b in lower + upper]
    return P.node("Wall panelling", [], children=[P.node("Panel mouldings", bars, role="wall panelling", material=m)], role="wall panelling",
                  bom=[{"type": "item", "item": f"Applied mouldings: dado rail {round(length)} mm and {len(lower + upper) // 4} framed panels", "qty": 1,
                        "basis": "estimate"}])


def deco_panels(length, height, lod=2, panel="fabric_beige", inlay="brass", target=600, split=0.68):
    """Art Deco feature wall for one span: full-height upholstered panels, 25 mm proud of the wall, about `target` mm
    wide with 12 mm reveals, a polished-metal inlay strip (8 mm, 4 mm proud of the panels) in each vertical reveal and
    a horizontal joint at `split` of the height. Floor to `height` - 20 (a shadow gap under the ceiling). x 0..length
    along the wall, back (wall face) at y = 20, front faces -y, like wall_mouldings."""
    Wd, R, T = 12, 3.0, 25  # reveal, edge radius, panel thickness
    n = max(1, round((length + Wd) / (target + Wd)))
    w = (length - (n - 1) * Wd) / n
    top = height - 20
    zj = round(top * split)
    seg = P.SEGMENTS[lod]
    panels, strips = [], []
    for k in range(n):
        x0 = k * (w + Wd)
        for z0, z1 in ((0, zj - Wd / 2), (zj + Wd / 2, top)):
            panels.append((g.translate(g.rounded_box(w, T, z1 - z0, R, seg, rz=R), x0, 20 - T, z0), False))
        if k:
            strips.append((g.box(x0 - Wd / 2 - 4, 20 - T - 4, 0, x0 - Wd / 2 + 4, 20, top), False))
    return P.node("Feature wall", [], children=[P.node("Upholstered panels", panels, role="feature wall", material=FINISHES[panel]),
                                                  P.node("Inlay strips", strips, role="feature wall", material=FINISHES[inlay])],
                  role="feature wall",
                  bom=[{"type": "item", "item": f"Upholstered wall panels {n} x {round(w)} mm, {round(length)} mm run, with {max(0, n - 1)} metal inlays",
                        "qty": 1, "basis": "estimate"}])


def track_light(length, lod=2, spots=None, material="black_metal"):
    """Surface magnetic track (24 x 40 mm, black) with adjustable spot heads hanging from it: x 0..length, the track's
    top at z = 0 (fixed to the ceiling), the heads below it. Heads every ~900 mm, aimed 30 degrees down-outward."""
    seg = P.SEGMENTS[lod]
    m = FINISHES[material]
    n = spots or max(2, round(length / 900))
    rail = g.box(0, -12, -40, length, 12, 0)
    heads = []
    for k in range(n):
        x = length * (k + 0.5) / n
        a = math.radians(30 if k % 2 else -30)
        stem = g.frustum((x, 0, -40), (x, 0, -90), 6, 6, 4 * seg)
        tip = (x, 110 * math.sin(a), -90 - 110 * math.cos(a))
        can = g.frustum((x, 0, -90), tip, 26, 30, 4 * seg)
        heads += [(stem, False), (can, False)]
    return P.node("Track light", [], children=[P.node("Track and heads", [(rail, False)] + heads, role="track light", material=m)],
                  role="track light", bom=[{"type": "item", "item": f"Magnetic track {round(length)} mm with {n} spot heads", "qty": 1, "basis": "estimate"}])


def with_screen(unit, width, z0=None):
    """A TV unit tree with its screen on the wall above it (the tree's frame: front -y, back +y = the wall): a 16:9
    panel `width` wide, 30 mm deep, against the wall, its bottom 250 mm above the unit (or at z0), centred on the unit.
    Wider than the unit (a projection screen) it is still centred. Returns the same tree."""
    from .catalog import tree_bounds
    lo, hi = tree_bounds(unit)
    h = round(width * 9 / 16)
    zb = hi[2] + 250 if z0 is None else z0
    cx = (lo[0] + hi[0]) / 2
    frame = g.box(cx - width / 2, hi[1] - 60, zb, cx + width / 2, hi[1] - 30, zb + h)  # 30 mm off the wall: clears panelling
    glass = g.box(cx - width / 2 + 12, hi[1] - 62, zb + 12, cx + width / 2 - 12, hi[1] - 60, zb + h - 12)
    unit["children"].append(P.node("Screen", [], children=[P.node("Screen frame", [(frame, False)], role="screen", material=FINISHES["black_metal"]),
                                                           P.node("Screen glass", [(glass, False)], role="screen", material=FINISHES["granite_black"])],
                                   role="screen", bom=[{"type": "item", "item": f"{'Projection screen' if width > 2000 else 'TV'} {width} mm wide", "qty": 1,
                                                        "basis": "estimate"}]))
    return unit


def niche_wall(length, height, lod=2, panel="walnut", back="marble_white", strip="black_metal", niche=650):
    """Feature wall with shelf niches (the owner's references, 2026-11-10): full-height veneer panels 30 mm proud of the
    wall alternate with stone-backed niches; three floating shelves in each niche from 1.4 m up (clear of a sofa back or
    a headboard) carry a vase or books; a slim dark strip marks every junction. Panels at both ends, so the rhythm is
    panel - niche - panel. x 0..length along the wall, back (wall face) at y = 20, front faces -y, like deco_panels."""
    T, SD, top = 30, 260, height - 20  # panel thickness, shelf depth (a book lies flat on it), shadow gap under the ceiling
    n = max(1, round(length / 2400))
    while n > 1 and (length - n * niche) / (n + 1) < 500:
        n -= 1
    pw = (length - n * niche) / (n + 1)
    seg = P.SEGMENTS[lod]
    panels, backs, strips, shelves, objects = [], [], [], [], []
    for k in range(n + 1):
        x0 = k * (pw + niche)
        panels.append((g.translate(g.rounded_box(pw, T, top, 2.0, seg, rz=2.0), x0, 20 - T, 0), False))
        if k == n:
            break
        nx0, nx1 = x0 + pw, x0 + pw + niche
        backs.append((g.box(nx0, 20 - 12, 0, nx1, 20, top), False))
        for xs in (nx0, nx1):
            strips.append((g.box(xs - 5, 20 - T - 6, 0, xs + 5, 20 - T, top), False))
        for j, z in enumerate((1400, 1850, 2300)):
            if z + 330 > top:
                break
            shelves.append((g.box(nx0 + 5, 20 - SD, z, nx1 - 5, 20 - 12, z + 30), False))
            piece = vase(260, lod, "fabric_charcoal" if k % 2 else "light_white") if (j + k) % 2 == 0 else books(lod)
            objects.append(P.node(f"Niche object {k + 1}.{j + 1}", children=[piece], at=((nx0 + nx1) / 2, 20 - 12 - (SD - 12) / 2, z + 30)))
    return P.node("Niche wall", [], children=[
        P.node("Veneer panels", panels, role="feature wall", material=FINISHES[panel]),
        P.node("Niche backs", backs, role="feature wall", material=FINISHES[back]),
        P.node("Divider strips", strips, role="feature wall", material=FINISHES[strip]),
        P.node("Niche shelves", shelves, role="feature wall", material=FINISHES[panel])] + objects,
        role="feature wall",
        bom=[{"type": "item", "item": f"Niche wall {round(length)} mm: {n + 1} veneer panels {round(pw)} mm, {n} stone-backed niches {niche} mm "
                                      f"with {len(shelves)} shelves", "qty": 1, "basis": "estimate"}])


def wainscot(length, height, lod=2, material="walnut", bay=600):
    """Timber wainscot for one span (the owner's references): boards to about a third of the wall (900 to 1100 mm, cap
    included), battens at about `bay` centres, a bottom rail and a projecting cap. x 0..length, back at y = 20, front
    faces -y. The wall above stays painted."""
    h = min(1100, max(900, round(height / 3 / 50) * 50))
    n = max(1, round(length / bay))
    w = length / n
    board = [(g.box(0, 20 - 18, 0, length, 20, h - 40), False)]
    xs = [min(max(k * w - 30, 0), length - 60) for k in range(n + 1)]
    battens = [(g.box(x, 20 - 30, 100, x + 60, 20 - 18, h - 40), False) for x in xs]
    rails = [(g.box(0, 20 - 30, 0, length, 20 - 18, 100), False), (g.box(0, 20 - 45, h - 40, length, 20, h), False)]
    m = FINISHES[material]
    return P.node("Wainscot", [], children=[P.node("Wainscot board", board, role="wall panelling", material=m),
                                            P.node("Wainscot battens", battens, role="wall panelling", material=m),
                                            P.node("Wainscot rails", rails, role="wall panelling", material=m)],
                  role="wall panelling",
                  bom=[{"type": "item", "item": f"Timber wainscot {round(length)} mm run, {h} mm high, {n} bays", "qty": 1, "basis": "estimate"}])
