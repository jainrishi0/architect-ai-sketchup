"""AI7-M9: facade elements on a building's outer wall faces: stone or brick cladding, vertical fins, louvred
sunshades over windows, perforated (jaali) screens, an entrance canopy and a pergola.

A facade is one straight outer wall face: `face(a, b, out)` with a, b its ends in plan (mm) and `out` the unit
outward normal. Every element is a component tree in world millimetres, standing clear of or bonded to that face:

    cladding(face, z0, z1, kind="stone", openings=())  -> panels in courses, 40 mm stone or 20 mm brick slip, cut round openings
    fins(face, z0, z1, pitch=600, depth=300)            -> vertical aluminium fins standing off the face
    louvres(face, opening, z0, depth=450, d0=0)         -> horizontal blades over a window head, on two side brackets
    screen(face, x0, x1, z0, z1)                        -> a perforated panel (jaali) 150 mm out, on four brackets
    canopy(face, door, z0, depth=1200, d0=0)            -> a cantilevered glass canopy over a door on two steel arms

`d0`: where the fixings start, out from the face (the cladding's thickness on a clad face).
    pergola(rect, z0, height=2700)                      -> posts, two beams and rafters over a terrace rectangle

`opening` / `door` / openings: {"offset": centre along the face from a (mm), "width", "sill", "head"} (levels above
z0 of the storey). Sizes are typical joinery and fabrication sections, not a structural design; the bom lines say so.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

CLAD = {"stone": {"t": 40, "course": 600, "length": 1200, "gap": 6, "finish": "sandstone"},
        "brick": {"t": 20, "course": 75, "length": 230, "gap": 10, "finish": "brick_red"}}
FIN = {"t": 40}
LOUVRE = {"blade": 120, "t": 10, "pitch": 100, "bracket": 40}


def face(a, b, out):
    L = math.dist(a, b)
    if L < 1:
        raise ValueError("a facade face needs two distinct ends")
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    if abs(u[0] * out[0] + u[1] * out[1]) > 1e-6:
        raise ValueError("the outward normal must be perpendicular to the face")
    return {"a": tuple(a), "u": u, "n": tuple(out), "L": L}


def _box(f, s0, s1, d0, d1, z0, z1):
    """A box in facade coordinates (s along the face from a, d out from the face, z up) as a world mesh."""
    (ax, ay), (ux, uy), (nx, ny) = f["a"], f["u"], f["n"]

    def P_(s, d, z):
        return (ax + ux * s + nx * d, ay + uy * s + ny * d, z)
    m = g.Mesh()
    c = [P_(s, d, z) for z in (z0, z1) for d in (d0, d1) for s in (s0, s1)]
    # corners: 0 (s0,d0,z0) 1 (s1,d0,z0) 2 (s0,d1,z0) 3 (s1,d1,z0) 4..7 the same at z1
    quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    # the winding above is outward for a right-handed (s, d, z) frame; flip it when (u, n) is left-handed
    flip = (ux * ny - uy * nx) < 0
    for q in quads:
        m.poly([c[i] for i in (q[::-1] if flip else q)])
    return m


def _mat(fid, default):
    return FINISHES.get(fid) or FINISHES[default]


def cladding(f, z0, z1, kind="stone", openings=()):
    if kind not in CLAD:
        raise ValueError(f"cladding must be one of {', '.join(CLAD)}")
    c = CLAD[kind]
    holes = [(o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2, z0 + o.get("sill", 0), z0 + o["head"]) for o in openings]
    mat = _mat(c["finish"], "paint_warm_white")
    kids, area, n = [], 0.0, 0
    z, row = z0, 0
    while z < z1 - 1:
        zt = min(z1, z + c["course"])
        s = -(c["length"] / 2 if row % 2 else 0)  # stretcher bond: every other course starts half a unit in
        # a course an opening's sill or head passes through is split there: units above the head and below the sill
        cuts = sorted({z, zt} | {v for h in holes for v in (h[2], h[3]) if z < v < zt})
        while s < f["L"] - 1:
            s0, s1 = max(0.0, s), min(f["L"], s + c["length"])
            for zb, ze in zip(cuts, cuts[1:]):
                pieces = [(s0, s1)]
                for h0, h1, hz0, hz1 in holes:  # cut round the openings this band crosses
                    if hz0 < ze and hz1 > zb:
                        pieces = [p for a_, b_ in pieces for p in ((a_, min(b_, h0)), (max(a_, h1), b_)) if p[1] - p[0] > 1]
                for a_, b_ in pieces:
                    w, hgt = b_ - a_ - c["gap"], ze - zb - c["gap"]
                    if w > 20 and hgt > 20:
                        kids.append(P.node(f"Cladding {n + 1}", [(_box(f, a_ + c["gap"] / 2, a_ + c["gap"] / 2 + w, 0, c["t"], zb + c["gap"] / 2, ze - c["gap"] / 2), False)],
                                           role="cladding", material=mat))
                        area += w * hgt / 1e6
                        n += 1
            s += c["length"]
        z, row = zt, row + 1
    return P.node(f"Facade cladding ({kind})", children=kids, role="cladding",
                  bom=[{"type": "item", "item": f"{kind.capitalize()} cladding {c['t']} mm, {c['length']} x {c['course']} mm units",
                        "qty": round(area, 2), "unit": "m2", "basis": "modelled", "note": f"{n} pieces, fixed with clamps / adhesive (to detail)"}])


def fins(f, z0, z1, pitch=600, depth=300, s0=0.0, s1=None):
    s1 = f["L"] if s1 is None else s1
    n = max(1, int((s1 - s0 - FIN["t"]) // pitch) + 1)
    start = s0 + ((s1 - s0 - FIN["t"]) - (n - 1) * pitch) / 2
    kids = [P.node(f"Fin {i + 1}", [(_box(f, start + i * pitch, start + i * pitch + FIN["t"], 50, 50 + depth, z0, z1), False)],
                   role="fin", material=_mat("aluminium", "paint_warm_white")) for i in range(n)]
    return P.node("Facade fins", children=kids, role="fin",
                  bom=[{"type": "item", "item": f"Aluminium fin {FIN['t']} x {depth} mm", "qty": round(n * (z1 - z0) / 1000, 2), "unit": "m",
                        "basis": "modelled", "note": f"{n} fins at {pitch} mm, 50 mm off the wall on brackets (brackets to detail)"}])


def louvres(f, o, z0=0.0, depth=450, d0=0.0):
    """Horizontal blades over a window head, stacked outward from the wall face, between two side brackets."""
    L = LOUVRE
    a, b = o["offset"] - o["width"] / 2 - 150, o["offset"] + o["width"] / 2 + 150
    zt = z0 + o["head"] + 150
    n = max(2, int((depth - 50) // L["pitch"]))
    kids = [P.node(f"Louvre {k + 1}", [(_box(f, a + L["bracket"], b - L["bracket"], d0 + 50 + k * L["pitch"], d0 + 50 + k * L["pitch"] + L["blade"],
                                             zt - L["t"], zt), False)], role="louvre", material=_mat("aluminium", "paint_warm_white"))
            for k in range(n)]
    d_end = d0 + 50 + (n - 1) * L["pitch"] + L["blade"]
    for s in (a, b - L["bracket"]):
        kids.append(P.node("Louvre bracket", [(_box(f, s, s + L["bracket"], d0, d_end, zt - 60, zt + 20), False)], role="bracket",
                           material=_mat("black_metal", "paint_warm_white")))
    return P.node("Window louvres", children=kids, role="louvre",
                  bom=[{"type": "item", "item": f"Aluminium louvre blade {L['blade']} x {L['t']} mm", "qty": round(n * (b - a - 2 * L['bracket']) / 1000, 2),
                        "unit": "m", "basis": "modelled", "note": f"{n} blades, {round(d_end)} mm deep over a {o['width']} mm window"}])


def screen(f, s0, s1, z0, z1, bar=25, hole=75):
    """A perforated (jaali) screen: a frame and a square grid of bars 150 mm off the wall on four brackets."""
    if s1 - s0 < 300 or z1 - z0 < 300:
        raise ValueError("a screen needs at least 300 x 300 mm")
    d0, d1 = 150, 150 + bar
    mat = _mat("black_metal", "paint_warm_white")
    kids = [P.node("Screen frame", [(_box(f, s0, s1, d0, d1, z0, z0 + 50), False), (_box(f, s0, s1, d0, d1, z1 - 50, z1), False),
                                    (_box(f, s0, s0 + 50, d0, d1, z0 + 50, z1 - 50), False), (_box(f, s1 - 50, s1, d0, d1, z0 + 50, z1 - 50), False)],
                   role="screen", material=mat)]
    pitch = bar + hole
    bars = []
    nv = int((s1 - s0 - 100 - bar) // pitch)
    for i in range(1, nv + 1):  # vertical bars between the stiles
        s = s0 + 50 + i * pitch - bar
        bars.append(_box(f, s, s + bar, d0 + 5, d1 - 5, z0 + 50, z1 - 50))
    nh = int((z1 - z0 - 100 - bar) // pitch)
    xs = [s0 + 50] + [s0 + 50 + i * pitch - bar for i in range(1, nv + 1)] + [s1 - 50]
    for j in range(1, nh + 1):  # horizontal bars in the bays between the vertical ones (no two bars overlap)
        z = z0 + 50 + j * pitch - bar
        for k in range(len(xs) - 1):
            lo, hi = xs[k] + (bar if k else 0), xs[k + 1]
            if hi - lo > 1:
                bars.append(_box(f, lo, hi, d0 + 5, d1 - 5, z, z + bar))
    kids.append(P.node("Screen bars", [(m, False) for m in bars], role="screen", material=mat))
    for s in (s0 + 100, s1 - 140):
        for z in (z0 + 100, z1 - 140):
            kids.append(P.node("Screen bracket", [(_box(f, s, s + 40, 0, d0, z, z + 40), False)], role="bracket", material=mat))
    return P.node("Facade screen (jaali)", children=kids, role="screen",
                  bom=[{"type": "item", "item": f"Perforated metal screen {round(s1 - s0)} x {round(z1 - z0)} mm, {bar} mm bars, {hole} mm openings",
                        "qty": 1, "basis": "modelled", "note": "powder-coated MS; fixings to detail"}])


def canopy(f, door, z0=0.0, depth=1200, d0=0.0):
    a, b = door["offset"] - door["width"] / 2 - 300, door["offset"] + door["width"] / 2 + 300
    zt = z0 + door["head"] + 300
    glass = _mat("clear_glass", "paint_warm_white")
    steel = _mat("black_metal", "paint_warm_white")
    kids = [P.node("Canopy glass", [(_box(f, a, b, d0, d0 + depth, zt, zt + 21.5), False)], role="canopy", material=glass)]
    for s in (a + 150, b - 200):
        kids.append(P.node("Canopy arm", [(_box(f, s, s + 50, d0, d0 + depth - 100, zt - 120, zt), False)], role="bracket", material=steel))
    return P.node("Entrance canopy", children=kids, role="canopy",
                  bom=[{"type": "item", "item": f"Laminated toughened glass canopy {round(b - a)} x {depth} mm, 21.5 mm", "qty": 1, "basis": "modelled"},
                       {"type": "item", "item": "Steel cantilever arm with wall plate", "qty": 2, "basis": "modelled", "note": "structural design by others"}])


def pergola(rect, z0=0.0, height=2700, pitch=450):
    x0, y0, x1, y1 = rect
    if x1 - x0 < 1500 or y1 - y0 < 1500:
        raise ValueError("a pergola needs at least 1500 x 1500 mm")
    wood = _mat("teak", "paint_warm_white")
    along_x = (x1 - x0) >= (y1 - y0)
    post, beam_d, raf_w, raf_d = 120, 200, 50, 150
    kids = [P.node("Post", [(g.box(x - post / 2, y - post / 2, z0, x + post / 2, y + post / 2, z0 + height - beam_d), False)], role="post", material=wood)
            for x in (x0 + post / 2, x1 - post / 2) for y in (y0 + post / 2, y1 - post / 2)]
    zb = z0 + height - beam_d
    for y in (y0, y1 - post) if along_x else ():
        kids.append(P.node("Beam", [(g.box(x0, y, zb, x1, y + post, zb + beam_d), False)], role="beam", material=wood))
    for x in (x0, x1 - post) if not along_x else ():
        kids.append(P.node("Beam", [(g.box(x, y0, zb, x + post, y1, zb + beam_d), False)], role="beam", material=wood))
    run = (x1 - x0) if along_x else (y1 - y0)
    n = int((run - raf_w) // pitch) + 1
    st = ((run - raf_w) - (n - 1) * pitch) / 2
    for i in range(n):  # rafters across the beams, on top of them
        o = st + i * pitch
        b = (g.box(x0 + o, y0 - 150, zb + beam_d, x0 + o + raf_w, y1 + 150, zb + beam_d + raf_d) if along_x
             else g.box(x0 - 150, y0 + o, zb + beam_d, x1 + 150, y0 + o + raf_w, zb + beam_d + raf_d))
        kids.append(P.node(f"Rafter {i + 1}", [(b, False)], role="rafter", material=wood))
    return P.node("Pergola", children=kids, role="pergola",
                  bom=[{"type": "item", "item": f"Timber pergola {round(x1 - x0)} x {round(y1 - y0)} mm: 4 posts {post} x {post}, 2 beams, {n} rafters {raf_w} x {raf_d}",
                        "qty": 1, "basis": "modelled", "note": "posts on footing plates (to detail)"}])
