"""Fixtures and decor built from real parts (no blocks): close-coupled WC, basin vanity, table lamp, floor lamp,
potted plant. Front faces -y like every generator; sizes are typical catalogue sizes, stated in each docstring.
Bought-in items (sanitaryware, lamps) are scheduled as items, not designed for manufacture."""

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
    body = g.lathe([(40, 0), (85, height * 0.35), (60, height * 0.75), (35, height * 0.9), (42, height)], seg)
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
    return P.node("Wall art", children=[P.node("Frame", children=frame, role="frame"),
                                        P.node("Canvas", [(canvas, False)], role="art", material=FINISHES[material])],
                  role="art", bom=[{"type": "item", "item": f"Framed art {width} x {height} mm", "qty": 1, "basis": "estimate"}])


def plant(diameter=600, lod=2):
    """Potted plant: tapered planter and a foliage crown of overlapping soft masses (stylised, not botanical)."""
    seg = P.ROUND_SEG[lod] * 2
    r = diameter / 2
    pot = g.lathe([(r * 0.42, 0), (r * 0.55, 380), (r * 0.58, 400), (r * 0.5, 400)], seg)  # tapered planter with a rim
    leaves = []
    for k, (dx, dy, dz, s) in enumerate(((0, 0, 650, 1.0), (r * 0.35, 0, 560, 0.75), (-r * 0.35, r * 0.1, 580, 0.7),
                                          (0, -r * 0.35, 600, 0.7), (0, r * 0.3, 760, 0.6))):
        w = diameter * 0.55 * s
        leaves.append(g.translate(g.rounded_box(w, w, w * 0.9, w * 0.45, P.SEGMENTS[lod], rz=w * 0.4), dx - w / 2, dy - w / 2, dz - w * 0.45))
    return P.node("Potted plant", children=[P.node("Planter", [(pot, True)], role="planter", material=FINISHES["black_metal"]),
                                            P.node("Foliage", [(m, True) for m in leaves], role="foliage", material=FINISHES["foliage"],
                                                   bom=[{"type": "item", "item": "Indoor plant (stylised)", "qty": 1, "basis": "estimate"}])],
                  role="plant")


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
