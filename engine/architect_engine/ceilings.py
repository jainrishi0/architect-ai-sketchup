"""AI7-M1: ceiling features over the base ceiling (flat, false or cove): what reference photos show and the base
types cannot: timber slats, baffles, exposed beams, a layered two-step board.

    feature(face, z_soffit, kind, finish=None, lod=2) -> {tree, avoid: [rects], linear: [(x0, y0, x1, y1)], bom, note}

`face` is the room's finished wall outline (orthogonal rooms only); `z_soffit` the underside of the finished ceiling
the feature hangs from. `avoid` are plan rectangles the downlight grid keeps clear of; `linear` are lines a linear
light runs along (slat panels). Sizes are typical joinery sections (configurable here), not a structural design.
"""

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("slats", "baffles", "beams", "layered")
SLAT = {"w": 40, "d": 60, "pitch": 100, "inset": 450}  # a slatted panel in the middle of the room
BAFFLE = {"w": 30, "d": 200, "pitch": 300, "inset": 100}  # baffles across the whole ceiling
BEAM = {"w": 150, "d": 220, "pitch": 1200}  # exposed beams across the short span, wall to wall
LAYER = ((600, 100), (1100, 50))  # (inset from the walls, thickness) of each step of a layered ceiling


def _bbox(face):
    xs, ys = [p[0] for p in face], [p[1] for p in face]
    return min(xs), min(ys), max(xs), max(ys)


def feature(face, z_soffit, kind, finish=None, lod=2):
    if kind not in KINDS:
        raise ValueError(f"ceiling feature: one of {', '.join(KINDS)}")
    x0, y0, x1, y1 = _bbox(face)
    W, D = x1 - x0, y1 - y0
    along_x = W >= D  # members run along the long side (slats, baffles); beams span the short side
    mat = FINISHES.get(finish or ("gypsum" if kind == "layered" else "oak")) or FINISHES["oak"]
    kids, avoid, linear, bom = [], [], [], []
    if kind in ("slats", "baffles"):
        c = SLAT if kind == "slats" else BAFFLE
        px0, py0, px1, py1 = x0 + c["inset"], y0 + c["inset"], x1 - c["inset"], y1 - c["inset"]
        if px1 - px0 < 900 or py1 - py0 < 900:
            return None
        across = (py1 - py0) if along_x else (px1 - px0)
        n = int((across - c["w"]) // c["pitch"]) + 1
        start = ((across - c["w"]) - (n - 1) * c["pitch"]) / 2
        for i in range(n):
            o = start + i * c["pitch"]
            if along_x:
                b = g.box(px0, py0 + o, z_soffit - c["d"], px1, py0 + o + c["w"], z_soffit)
            else:
                b = g.box(px0 + o, py0, z_soffit - c["d"], px0 + o + c["w"], py1, z_soffit)
            kids.append(P.node(f"{kind[:-1].title()} {i + 1}", [(b, False)], role="ceiling batten", material=mat))
        length = (px1 - px0) if along_x else (py1 - py0)
        bom.append({"type": "item", "item": f"{n} {kind} {c['w']} x {c['d']} mm, {round(length)} mm long, at {c['pitch']} mm centres",
                    "qty": n, "basis": "calculated"})
        avoid.append((px0, py0, px1, py1))
        if kind == "slats":  # linear lights along the panel's long edges
            linear = [(px0, py0 - 60, px1, py0 - 60), (px0, py1 + 60, px1, py1 + 60)] if along_x else \
                     [(px0 - 60, py0, px0 - 60, py1), (px1 + 60, py0, px1 + 60, py1)]
    elif kind == "beams":  # beams cross the short dimension, spaced along the long one
        length_side = (W if along_x else D)
        n = max(1, int(length_side // BEAM["pitch"]))
        step = length_side / (n + 1)
        for i in range(1, n + 1):
            o = step * i - BEAM["w"] / 2
            if along_x:  # the room is long in x: beams run in y at intervals along x
                b = g.box(x0 + o, y0, z_soffit - BEAM["d"], x0 + o + BEAM["w"], y1, z_soffit)
                avoid.append((x0 + o - 150, y0, x0 + o + BEAM["w"] + 150, y1))
            else:
                b = g.box(x0, y0 + o, z_soffit - BEAM["d"], x1, y0 + o + BEAM["w"], z_soffit)
                avoid.append((x0, y0 + o - 150, x1, y0 + o + BEAM["w"] + 150))
            kids.append(P.node(f"Beam {i}", [(b, False)], role="ceiling beam", material=mat))
        bom.append({"type": "item", "item": f"{n} exposed timber beams {BEAM['w']} x {BEAM['d']} mm, {round(D if along_x else W)} mm span "
                    f"(decorative casing; not structural)", "qty": n, "basis": "calculated"})
    else:  # layered: two stepped boards under the soffit
        z = z_soffit
        for k, (inset, t) in enumerate(LAYER, 1):
            bx0, by0, bx1, by1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
            if bx1 - bx0 < 900 or by1 - by0 < 900:
                break
            kids.append(P.node(f"Step {k}", [(g.box(bx0, by0, z - t, bx1, by1, z), False)], role="ceiling", material=mat))
            bom.append({"type": "item", "item": f"Ceiling step {k}: {round(bx1 - bx0)} x {round(by1 - by0)} mm board, {t} mm",
                        "qty": 1, "basis": "calculated"})
            z -= t
        if not kids:
            return None
    note = {"slats": "a slatted timber panel", "baffles": "timber baffles", "beams": "exposed timber beams (decorative)",
            "layered": "a layered two-step ceiling"}[kind]
    return {"tree": P.node(f"Ceiling {kind}", children=kids, role="ceiling", bom=bom), "avoid": avoid, "linear": linear, "bom": bom,
            "note": note}
