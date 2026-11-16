"""AI7-M1: ceiling features over the base ceiling (flat, false or cove): what reference photos show and the base
types cannot: timber slats, baffles, exposed beams, a layered two-step board. AI7-M7 (2026-11-14): a suspended
600 x 600 grid ceiling (lay-in tiles in an exposed T-grid), a linear metal strip ceiling and a curved (barrel vault)
ceiling.

    feature(face, z_soffit, kind, finish=None, lod=2) -> {tree, avoid: [rects], linear: [(x0, y0, x1, y1)], bom, note, soffit}

`soffit` (grid and metal ceilings): the new underside the room's lights are fitted to; None for the others.

`face` is the room's finished wall outline (orthogonal rooms only); `z_soffit` the underside of the finished ceiling
the feature hangs from. `avoid` are plan rectangles the downlight grid keeps clear of; `linear` are lines a linear
light runs along (slat panels). Sizes are typical joinery sections (configurable here), not a structural design.
"""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

KINDS = ("slats", "baffles", "beams", "layered", "grid", "metal", "vault", "raft", "coffer")
GRID = {"module": 600, "tee_w": 24, "tee_d": 38, "tile_t": 15, "drop": 150}  # exposed T-grid, lay-in tiles, hung 150 below the soffit
STRIP = {"w": 84, "pitch": 100, "d": 16, "carrier_pitch": 1200, "drop": 120}  # aluminium linear strips on carriers
VAULT = {"rise_ratio": 0.12, "rise_max": 450, "t": 12, "segments": 12, "inset": 300}  # a gypsum barrel vault along the long side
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
    if kind in ("raft", "coffer"):  # arch_treatments: curved-corner raft with LED lip, coffered beams
        from . import arch_treatments as AT
        node = AT.CEILING_FEATURES[kind](face, z_soffit, lod)
        if node is None:
            return None
        x0, y0, x1, y1 = _bbox(face)
        return {"tree": node, "avoid": [(x0 + 400, y0 + 400, x1 - 400, y1 - 400)] if kind == "raft" else [], "linear": [], "bom": node["bom"],
                "note": f"{kind} ceiling feature"}
    x0, y0, x1, y1 = _bbox(face)
    W, D = x1 - x0, y1 - y0
    along_x = W >= D  # members run along the long side (slats, baffles); beams span the short side
    mat = FINISHES.get(finish or ("gypsum" if kind == "layered" else "oak")) or FINISHES["oak"]
    kids, avoid, linear, bom, soffit = [], [], [], [], None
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
    elif kind == "grid":  # tiles centred on the room, cut tiles at the walls (none under 150 mm), main and cross tees
        mod, tw, zb = GRID["module"], GRID["tee_w"], z_soffit - GRID["drop"]
        soffit = zb  # the room's ceiling is now the tiles: lights go in them

        def lines(lo, hi):
            n = int((hi - lo) // mod)
            off = ((hi - lo) - n * mod) / 2
            if 0 < off < 150:  # a sliver at the wall: shift half a module so the edge tiles are wider
                off += mod / 2
            return [lo + off + i * mod for i in range(n + 1) if lo + 1 < lo + off + i * mod < hi - 1]
        gx, gy = lines(x0, x1), lines(y0, y1)
        if not gx or not gy:
            return None
        xs, ys = [x0] + gx + [x1], [y0] + gy + [y1]
        tee = FINISHES.get("aluminium") or mat
        tile = FINISHES.get(finish or "gypsum") or mat
        for i, x in enumerate(gx):
            kids.append(P.node(f"Main tee {i + 1}", [(g.box(x - tw / 2, y0, zb, x + tw / 2, y1, zb + GRID["tee_d"]), False)], role="ceiling grid", material=tee))
        for j, y in enumerate(gy):  # cross tees between the mains, so no two members overlap
            for a, b in zip(xs, xs[1:]):
                kids.append(P.node(f"Cross tee {j + 1}", [(g.box(a + (tw / 2 if a > x0 else 0), y - tw / 2, zb, b - (tw / 2 if b < x1 else 0), y + tw / 2,
                                                                 zb + GRID["tee_d"] - 10), False)], role="ceiling grid", material=tee))
        whole = cut = 0
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(ys, ys[1:]):
                kids.append(P.node("Ceiling tile", [(g.box(a + (tw / 2 if a > x0 else 0), c + (tw / 2 if c > y0 else 0), zb,
                                                          b - (tw / 2 if b < x1 else 0), d - (tw / 2 if d < y1 else 0), zb + GRID["tile_t"]), False)],
                                   role="ceiling tile", material=tile))
                if abs(b - a - mod) < 1 and abs(d - c - mod) < 1:
                    whole += 1
                else:
                    cut += 1
        bom += [{"type": "item", "item": f"Lay-in ceiling tile {mod} x {mod} x {GRID['tile_t']} mm", "qty": whole + cut, "basis": "calculated",
                 "note": f"{whole} whole, {cut} cut at the walls"},
                {"type": "item", "item": f"Main tee {tw} mm", "qty": round(len(gx) * D / 1000, 2), "unit": "m", "basis": "calculated"},
                {"type": "item", "item": f"Cross tee {tw} mm", "qty": round(len(gy) * W / 1000, 2), "unit": "m", "basis": "calculated"},
                {"type": "item", "item": "Wall angle 24 x 24 mm", "qty": round(2 * (W + D) / 1000, 2), "unit": "m", "basis": "calculated"},
                {"type": "item", "item": "Hanger rod with clip", "qty": math.ceil(W / 1200) * math.ceil(D / 1200), "basis": "estimate",
                 "note": "about one per 1.2 x 1.2 m; not modelled"}]
    elif kind == "metal":  # linear strips along the long side, on carriers across it
        zb = z_soffit - STRIP["drop"]
        soffit = zb
        across, L = (D, W) if along_x else (W, D)
        n = int((across - STRIP["w"]) // STRIP["pitch"]) + 1
        start = ((across - STRIP["w"]) - (n - 1) * STRIP["pitch"]) / 2
        metal = FINISHES.get(finish or "aluminium") or mat
        for i in range(n):
            o = start + i * STRIP["pitch"]
            b = (g.box(x0, y0 + o, zb, x1, y0 + o + STRIP["w"], zb + STRIP["d"]) if along_x
                 else g.box(x0 + o, y0, zb, x0 + o + STRIP["w"], y1, zb + STRIP["d"]))
            kids.append(P.node(f"Strip {i + 1}", [(b, False)], role="ceiling strip", material=metal))
        nc = max(2, int(L // STRIP["carrier_pitch"]) + 1)
        for k in range(nc):
            c = (L - 40) * k / (nc - 1)
            b = (g.box(x0 + c, y0, zb + STRIP["d"], x0 + c + 40, y1, zb + STRIP["d"] + 30) if along_x
                 else g.box(x0, y0 + c, zb + STRIP["d"], x1, y0 + c + 40, zb + STRIP["d"] + 30))
            kids.append(P.node(f"Carrier {k + 1}", [(b, False)], role="ceiling grid", material=FINISHES.get("gi_steel") or metal))
        bom += [{"type": "item", "item": f"Aluminium linear strip {STRIP['w']} mm at {STRIP['pitch']} mm centres", "qty": round(n * L / 1000, 2),
                 "unit": "m", "basis": "calculated", "note": f"{n} strips of {round(L)} mm"},
                {"type": "item", "item": "Strip carrier", "qty": round(nc * across / 1000, 2), "unit": "m", "basis": "calculated"}]
    elif kind == "vault":  # a barrel vault along the long side: the curved board as a closed arched shell
        ins = VAULT["inset"]
        vx0, vy0, vx1, vy1 = x0 + ins, y0 + ins, x1 - ins, y1 - ins
        span, run = ((vy1 - vy0), (vx1 - vx0)) if along_x else ((vx1 - vx0), (vy1 - vy0))
        if span < 1500 or run < 1500:
            return None
        rise = min(VAULT["rise_max"], VAULT["rise_ratio"] * span)
        R = (span * span / 4 + rise * rise) / (2 * rise)  # the circle through the springing points and the crown
        half = math.asin(span / 2 / R)
        t, n = VAULT["t"], VAULT["segments"]
        outer = [(span / 2 + R * math.sin(-half + 2 * half * i / n), R * math.cos(-half + 2 * half * i / n) - (R - rise)) for i in range(n + 1)]
        prof = outer + [(u, v - t) for u, v in outer][::-1]  # (across, up from the springing): a closed band
        z_spring = z_soffit - rise
        if along_x:
            m = g.translate(g.extrude(prof, run, "YZ"), vx0, vy0, z_spring)  # profile (y, z) along +x
        else:
            m = g.translate(g.extrude(prof, run, "XZ"), vx0, vy0, z_spring)  # profile (x, z) along +y
        kids.append(P.node("Vault shell", [(m, False)], role="ceiling", material=FINISHES.get(finish or "gypsum") or mat))
        bom.append({"type": "item", "item": f"Curved gypsum ceiling (barrel vault), rise {round(rise)} mm over {round(span)} mm",
                    "qty": round(2 * half * R * run / 1e6, 2), "unit": "m2", "basis": "calculated",
                    "note": "flexible 6 mm board on curved GI framing (framing not modelled)"})
        avoid.append((vx0, vy0, vx1, vy1))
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
            "layered": "a layered two-step ceiling", "grid": "a 600 x 600 grid ceiling (lay-in tiles)",
            "metal": "a linear metal strip ceiling", "vault": "a curved (barrel vault) ceiling"}[kind]
    return {"tree": P.node(f"Ceiling {kind}", children=kids, role="ceiling", bom=bom), "avoid": avoid, "linear": linear, "bom": bom,
            "note": note, "soffit": soffit}
