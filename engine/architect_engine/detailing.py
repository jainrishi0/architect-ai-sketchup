"""Interior detailing in INTERIOR coordinates (x 0..W, y 0..D from the inside faces of the walls, z from the floor):
skirting, cornices, false ceilings (flat, cove, tray; drops, cove pockets, light pockets), optional GI suspension
framing, lighting fittings and electrical points.

Every element is a closed solid that touches what carries it. Lighting is GEOMETRY ONLY. An emitter face carries the
material "LED Emitter (assign light in renderer)", but no renderer light object is created and no illumination is
claimed. Electrical points are plates on wall faces. Wiring, conduits and circuits are not designed here (schedule
only)."""

import math

from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES

SKIRTING_PROFILES = ("flat", "bevel", "rounded")
CORNICE_PROFILES = ("cove", "step")
CEILING_DESIGNS = ("flat", "cove", "tray")


# ---------- linear profiles (skirting, cornice) ----------------------------------------------------------------

def _skirting_profile(kind, t, h):
    """(u, z): u = distance from the wall face into the room, z up from the floor."""
    if kind == "flat":
        return [(0, 0), (t, 0), (t, h), (0, h)]
    if kind == "bevel":
        return [(0, 0), (t, 0), (t, h - t), (0, h)]
    arc = [(t * math.cos(math.radians(a)), h - t + t * math.sin(math.radians(a))) for a in range(0, 91, 15)]
    return [(0, 0), (t, 0)] + arc + [(0, h)]


def _cornice_profile(kind, s, ceiling):
    """(u, z) below the ceiling line: cove = concave quarter round; step = two stepped bands."""
    if kind == "cove":  # concave fillet: arc about (s, c - s) from the wall point (0, c - s) to the ceiling point (s, c)
        arc = [(s + s * math.cos(math.radians(a)), ceiling - s + s * math.sin(math.radians(a))) for a in range(170, 90, -10)]
        return [(0, ceiling - s)] + arc + [(s, ceiling), (0, ceiling)]
    return [(0, ceiling - s), (s / 2, ceiling - s), (s / 2, ceiling - s / 2), (s, ceiling - s / 2), (s, ceiling), (0, ceiling)]


def _run(prof, face, a, b):
    """Extrude a (u, z) profile from a to b along a wall face. face: ("y", y0, +1/-1) or ("x", x0, +1/-1); the sign is
    the direction into the room."""
    axis, f0, sgn = face
    if axis == "y":  # runs along x; u maps to y
        pts = [(f0 + sgn * u, z) for u, z in prof]
        return g.translate(g.extrude(pts, b - a, "YZ"), a, 0, 0)
    pts = [(f0 + sgn * u, z) for u, z in prof]  # runs along y; u maps to x
    return g.translate(g.extrude(pts, b - a, "XZ"), 0, a, 0)


def _cut(a, b, blocked, min_len=50):
    """[a, b] minus the blocked intervals -> list of (a, b) segments at least min_len long."""
    segs = [(a, b)]
    for c, d in sorted(blocked):
        out = []
        for s, e in segs:
            if d <= s or c >= e:
                out.append((s, e))
                continue
            if c > s:
                out.append((s, c))
            if d < e:
                out.append((d, e))
        segs = out
    return [(s, e) for s, e in segs if e - s >= min_len]


def wall_lines(W, D, partitions, tk):
    """Room faces for skirting / cornice: (name, face, along range, cross-ranges to skip). partitions: list of
    full-width east-west partitions {y, thickness}. Corner rule: south / north lines and partition lines run full
    length; west / east lines stop tk short of the lines they meet, so no two profiles overlap at a corner."""
    skip = [(p["y"] - tk, p["y"] + p["thickness"] + tk) for p in partitions]
    out = [("South", ("y", 0, 1), (0, W), []), ("North", ("y", D, -1), (0, W), []),
           ("West", ("x", 0, 1), (tk, D - tk), list(skip)), ("East", ("x", W, -1), (tk, D - tk), list(skip))]
    for k, p in enumerate(partitions):
        label = "Partition" if len(partitions) == 1 else f"Partition {k + 1}"
        out += [(f"{label} south face", ("y", p["y"], -1), (tk, W - tk), []),
                (f"{label} north face", ("y", p["y"] + p["thickness"], 1), (tk, W - tk), [])]
    return out


def skirting(W, D, partition, spec, doors, furniture, mat):
    """Skirting on every wall and partition face, stopped at door openings and behind floor-standing furniture
    that backs onto the face (furniture positions are never moved for it)."""
    t, h, kind = spec.get("thickness_mm", 12), spec.get("height_mm", 100), spec.get("profile", "bevel")
    if kind not in SKIRTING_PROFILES:
        raise ValueError(f"skirting profile must be one of {SKIRTING_PROFILES}")
    prof = _skirting_profile(kind, t, h)
    out, length = [], 0.0
    for name, face, (a, b), skip in wall_lines(W, D, partition, t):
        axis, f0, sgn = face
        blocked = list(skip)
        for d_axis, d_face, (c, e) in doors:  # door openings on this face
            if d_axis == axis and abs(d_face - f0) < 1:
                blocked.append((c, e))
        for lo, hi in furniture:  # items standing on the floor with their back within 13 mm of this face
            if lo[2] > h:
                continue
            dist = (lo[1] - f0 if sgn > 0 else f0 - hi[1]) if axis == "y" else (lo[0] - f0 if sgn > 0 else f0 - hi[0])
            if -1 <= dist <= t + 1:
                blocked.append((lo[0], hi[0]) if axis == "y" else (lo[1], hi[1]))
        for s, e in _cut(a, b, blocked):
            out.append((f"Skirting - {name}", _run(prof, face, s, e)))
            length += e - s
    return out, {"item": f"Skirting {h} x {t} mm, {kind} profile", "length_m": round(length / 1000, 2), "material": mat}


def cornice(W, D, partition, spec, ceiling_z, mat):
    s, kind = spec.get("size_mm", 60), spec.get("profile", "cove")
    if kind not in CORNICE_PROFILES:
        raise ValueError(f"cornice profile must be one of {CORNICE_PROFILES}")
    prof = _cornice_profile(kind, s, ceiling_z)
    out, length = [], 0.0
    for name, face, (a, b), skip in wall_lines(W, D, partition, s):
        for st, e in _cut(a, b, list(skip)):
            out.append((f"Cornice - {name}", _run(prof, face, st, e)))
            length += e - st
    return out, {"item": f"Cornice {s} mm, {kind} profile", "length_m": round(length / 1000, 2), "material": mat}


# ---------- ceilings --------------------------------------------------------------------------------------------

def plate(x0, y0, x1, y1, z, t, holes=()):
    """Horizontal board x0..x1 x y0..y1, z..z + t, with rectangular through-holes (hx0, hy0, hx1, hy1)."""
    L, Dp = x1 - x0, y1 - y0
    m = g.wall(L, t, Dp, [(hx0 - x0, hx1 - x0, y1 - hy1, y1 - hy0) for hx0, hy0, hx1, hy1 in holes])
    # wall frame (x, y = thickness, z = plan depth) -> plan: x, y = y1 - z, z = level + thickness (a rotation: windings kept)
    return m.transformed(lambda p: (p[0] + x0, y1 - p[2], z + p[1]))


def _box(b):
    return g.box(*b[0], *b[1])


def ceiling(zone, design, z, t, ring, points, pockets):
    """One ceiling zone (x0, y0, x1, y1) at underside level z.
    flat: one board; points / pockets = holes for recessed fittings.
    cove: perimeter drop band `ring` wide at z, an upturned lip at the band's inner edge, a riser 200 mm outside the lip
          carrying a raised centre panel 150 mm higher; cove LED strip in the pocket between lip and riser.
    tray: as cove without lip and LED (a plain raised centre).
    Returns (parts [(name, role, box-or-mesh)], obstacles [boxes], led strips [boxes])."""
    if design not in CEILING_DESIGNS:
        raise ValueError(f"ceiling design must be one of {CEILING_DESIGNS}")
    x0, y0, x1, y1 = zone
    holes = [(px - hs, py - hs, px + hs, py + hs) for px, py, hs in points] + list(pockets)
    parts, obstacles, leds = [], [], []
    if design == "flat":
        parts.append(("Ceiling board", "ceiling", plate(x0, y0, x1, y1, z, t, holes)))
        return parts, obstacles, leds
    hx0, hy0, hx1, hy1 = x0 + ring, y0 + ring, x1 - ring, y1 - ring
    parts.append(("Ceiling drop band", "ceiling", plate(x0, y0, x1, y1, z, t, holes + [(hx0, hy0, hx1, hy1)])))
    top = z + t
    rise, gap, lip_h = 150, 200, 75
    rx0, ry0, rx1, ry1 = hx0 - gap - t, hy0 - gap - t, hx1 + gap + t, hy1 + gap + t  # riser outer faces
    ring_boxes = lambda a0, b0, a1, b1, z0, z1: [  # noqa: E731  4 boards round a rectangle (S/N full, W/E between)
        ((a0, b0, z0), (a1, b0 + t, z1)), ((a0, b1 - t, z0), (a1, b1, z1)),
        ((a0, b0 + t, z0), (a0 + t, b1 - t, z1)), ((a1 - t, b0 + t, z0), (a1, b1 - t, z1))]
    for k, b in enumerate(ring_boxes(rx0, ry0, rx1, ry1, top, z + rise)):
        parts.append((f"Cove riser {k + 1}", "ceiling", _box(b)))
        obstacles.append(b)
    panel = ((rx0, ry0, z + rise), (rx1, ry1, z + rise + t))
    parts.append(("Raised ceiling panel", "ceiling", _box(panel)))
    obstacles.append(panel)
    if design == "cove":
        for k, b in enumerate(ring_boxes(hx0 - t, hy0 - t, hx1 + t, hy1 + t, top, top + lip_h)):
            parts.append((f"Cove lip {k + 1}", "ceiling", _box(b)))
            obstacles.append(b)
        o = 60  # LED strip 60 mm outside the lip, 10 x 8 mm
        for b in ring_boxes(hx0 - t - o - 10, hy0 - t - o - 10, hx1 + t + o + 10, hy1 + t + o + 10, top, top + 8):
            leds.append(b)
    return parts, obstacles, leds


GI_T = 0.8  # sheet thickness of the GI sections (mm)


def _member(kind, b, axis, flip=False):
    """GI member as its real cross-section, extruded along `axis` ("x" or "y") inside the box b = (lo, hi):
    "C_up" ceiling section (web on the board, lips up), "C_down" intermediate channel (web on top, lips down),
    "L" wall angle (horizontal leg on the board, vertical leg against the wall; flip = wall on the far side)."""
    (lx, ly, lz), (hx, hy, hz) = b
    W = (hy - ly) if axis == "x" else (hx - lx)
    H, t = hz - lz, GI_T
    if kind == "C_up":
        prof = [(0, 0), (W, 0), (W, H), (W - t, H), (W - t, t), (t, t), (t, H), (0, H)]
    elif kind == "C_down":
        prof = [(0, 0), (t, 0), (t, H - t), (W - t, H - t), (W - t, 0), (W, 0), (W, H), (0, H)]
    else:
        prof = [(0, 0), (W, 0), (W, H), (W - t, H), (W - t, t), (0, t)] if flip else [(0, 0), (W, 0), (W, t), (t, t), (t, H), (0, H)]
    if axis == "x":
        return g.translate(g.extrude([(ly + u, lz + v) for u, v in prof], hx - lx, "YZ"), lx, 0, 0)
    return g.translate(g.extrude([(lx + u, lz + v) for u, v in prof], hy - ly, "XZ"), 0, ly, 0)


def framing(region, holes, board_top, soffit, obstacles, wall_side=True):
    """GI suspension framing for one board region (x0, y0, x1, y1) whose top is at board_top: perimeter wall angles
    (L 25 x 25) on the board along its edges, ceiling sections (C 80 x 26, lips up) along x at 450 mm, intermediate
    channels (C 45 x 15, lips down) along y at 1200 mm on top of them, 6 mm hangers from the channel webs to the slab
    soffit. Sections are 0.8 mm sheet profiles; spacings are a rule (not an engineered layout). Every member is
    cut back 10 mm clear of holes and obstacles, so nothing passes through a fitting. Returns parts and their total
    lengths (m)."""
    x0, y0, x1, y1 = region
    blocked = [((h[0], h[1], board_top - 1), (h[2], h[3], soffit)) for h in holes] + list(obstacles)
    parts, lengths = [], {"wall angle": 0.0, "ceiling section": 0.0, "intermediate channel": 0.0, "hanger": 0.0}

    def free(lo, hi):  # does the box (lo, hi) stay clear of every blocked box (10 mm)?
        return all(not all(min(hi[i], b[1][i] + (10 if i < 2 else 0)) - max(lo[i], b[0][i] - (10 if i < 2 else 0)) > 0 for i in range(3))
                   for b in blocked)

    def along(axis, c, half, z0, z1, a, b):  # segments of a member along `axis` at cross-position c
        cuts = []
        for (lx, ly, lz), (hx, hy, hz) in blocked:
            if min(z1, hz) - max(z0, lz) <= 0:
                continue
            lo_c, hi_c = (ly, hy) if axis == "x" else (lx, hx)
            if min(c + half, hi_c + 10) - max(c - half, lo_c - 10) <= 0:
                continue
            cuts.append(((lx, hx) if axis == "x" else (ly, hy)))
        return _cut(a, b, [(p - 10, q + 10) for p, q in cuts], 100)

    wa = 25
    if wall_side:
        for (a, b), y, flip in (((x0, x1), y0, False), ((x0, x1), y1 - wa, True)):
            for s, e in along("x", y + wa / 2, wa / 2, board_top, board_top + wa, a, b):
                box = ((s, y, board_top), (e, y + wa, board_top + wa))
                parts.append(("Wall angle", _member("L", box, "x", flip)))
                blocked.append(box)
                lengths["wall angle"] += e - s
        for x, flip in ((x0, False), (x1 - wa, True)):
            for s, e in along("y", x + wa / 2, wa / 2, board_top, board_top + wa, y0 + wa, y1 - wa):
                box = ((x, s, board_top), (x + wa, e, board_top + wa))
                parts.append(("Wall angle", _member("L", box, "y", flip)))
                blocked.append(box)
                lengths["wall angle"] += e - s
    secs = []
    y = y0 + 225
    while y + 40 <= y1 - wa:
        for s, e in along("x", y, 40, board_top, board_top + 26, x0 + wa, x1 - wa):
            box = ((s, y - 40, board_top), (e, y + 40, board_top + 26))
            parts.append(("Ceiling section", _member("C_up", box, "x")))
            secs.append(box)
            lengths["ceiling section"] += e - s
        y += 450
    chans = []
    x = x0 + 300
    while x + 22.5 <= x1 - wa:
        for s, e in along("y", x, 22.5, board_top + 26, board_top + 41, y0 + wa, y1 - wa):
            # a channel is kept only where it rests on at least one ceiling section
            if not any(sb[0][0] < x < sb[1][0] and s < sb[1][1] and e > sb[0][1] for sb in secs):
                continue
            box = ((x - 22.5, s, board_top + 26), (x + 22.5, e, board_top + 41))
            parts.append(("Intermediate channel", _member("C_down", box, "y")))
            chans.append(box)
            lengths["intermediate channel"] += e - s
        x += 1200
    for cb in chans:  # hangers where a channel crosses a ceiling section, at least 1000 mm apart along the channel
        xc = (cb[0][0] + cb[1][0]) / 2
        last = None
        for sb in sorted(secs, key=lambda b: b[0][1]):
            yh = (sb[0][1] + sb[1][1]) / 2
            if not (sb[0][0] + 3 <= xc <= sb[1][0] - 3 and cb[0][1] + 3 <= yh <= cb[1][1] - 3):
                continue
            if last is not None and yh - last < 1000:
                continue
            lo, hi = (xc - 3, yh - 3, board_top + 41), (xc + 3, yh + 3, soffit)
            if free(lo, hi):
                parts.append(("Hanger", _box((lo, hi))))
                lengths["hanger"] += soffit - board_top - 41
                last = yh
    return parts, {k: round(v / 1000, 2) for k, v in lengths.items()}


# ---------- lighting and electrical -----------------------------------------------------------------------------

def _fitting(name, kind, pieces, bom, note):
    """A fitting = separate child parts (pieces touching face to face cannot share a definition)."""
    kids = [P.node(n, [(m, smooth)], role=role, material=FINISHES[mat]) for n, role, m, mat, smooth in pieces]
    node = P.node(name, children=kids, role=kind, bom=bom)
    node["light"] = {"kind": kind, "renderer_light": "none (assign a light to the emitter in the renderer)", "spec": note}
    return node


def downlight(x, y, z, square=False, label="Downlight"):
    """Recessed fitting through a 76 mm square cut-out: body above the board, trim and emitter below it."""
    body = g.frustum((x, y, z), (x, y, z + 80), 37, 37, 16)
    trim = g.box(x - 45, y - 45, z - 5, x + 45, y + 45, z) if square else g.frustum((x, y, z - 5), (x, y, z), 55, 55, 24)
    lens = g.box(x - 30, y - 30, z - 6, x + 30, y + 30, z - 5) if square else g.frustum((x, y, z - 6), (x, y, z - 5), 30, 30, 24)
    return _fitting(label, "spotlight" if square else "downlight",
                    [("Body", "light body", body, "light_white", True), ("Trim", "light trim", trim, "light_white", not square),
                     ("Emitter", "emitter", lens, "led_emitter", not square)],
                    [P.hardware(f"{label} (recessed, 76 mm cut-out)", 1, modelled=True, note="wattage / colour temperature to be specified")],
                    "to be specified")


def surface_downlight(x, y, z, label="Downlight"):
    """Surface-mounted downlight for a ceiling without a void (paint on the slab soffit): a slim 14 mm disc fixed to
    the ceiling underside at z, emitter below. Nothing enters the slab."""
    body = g.frustum((x, y, z - 14), (x, y, z), 60, 60, 24)  # a slim surface panel: it reads flush, not as a puck
    lens = g.frustum((x, y, z - 15), (x, y, z - 14), 52, 52, 24)
    return _fitting(label, "downlight",
                    [("Body", "light body", body, "light_white", True), ("Emitter", "emitter", lens, "led_emitter", True)],
                    [P.hardware(f"{label} (slim surface panel, 120 mm)", 1, modelled=True, note="wattage / colour temperature to be specified")],
                    "to be specified")


def profile_light(x0, x1, y, z):
    """Linear profile light filling a 50 mm wide light pocket in the board; lens flush with the board underside."""
    body = g.box(x0, y - 25, z, x1, y + 25, z + 40)
    lens = g.box(x0 + 5, y - 20, z - 1, x1 - 5, y + 20, z)
    return _fitting("Profile light", "profile light",
                    [("Profile", "light body", body, "aluminium", False), ("Emitter", "emitter", lens, "led_emitter", False)],
                    [P.hardware(f"Aluminium LED profile {round(x1 - x0)} mm with diffuser", 1, modelled=True)], "to be specified")


def pendant(x, y, ceiling, drop):
    """Ceiling canopy, cable, conical shade with an emitter disc under it."""
    canopy = g.frustum((x, y, ceiling - 15), (x, y, ceiling), 60, 60, 24)
    shade_top = ceiling - drop + 250
    cable = g.frustum((x, y, shade_top), (x, y, ceiling - 15), 2, 2, 8)
    shade = g.lathe([(150, 0), (40, 250)], 32, x, y)
    shade = g.translate(shade, 0, 0, ceiling - drop)
    lens = g.frustum((x, y, ceiling - drop - 1), (x, y, ceiling - drop), 120, 120, 32)
    return _fitting("Pendant light", "pendant",
                    [("Canopy", "light body", canopy, "black_metal", True), ("Cable", "light body", cable, "black_metal", True),
                     ("Shade", "light shade", shade, "black_metal", True), ("Emitter", "emitter", lens, "led_emitter", True)],
                    [P.hardware("Pendant light (canopy, cable, shade)", 1, modelled=True)], "to be specified")


def table_lamp(x, y, z):
    base = g.frustum((x, y, z), (x, y, z + 20), 60, 60, 24)
    stem = g.frustum((x, y, z + 20), (x, y, z + 270), 8, 8, 12)
    shade = g.translate(g.lathe([(140, 0), (100, 200)], 32, x, y), 0, 0, z + 270)
    return _fitting("Bedside lamp", "table lamp",
                    [("Base", "light body", base, "brass", True), ("Stem", "light body", stem, "brass", True),
                     ("Shade", "light shade", shade, "lampshade_linen", True)],
                    [P.hardware("Bedside table lamp (plug-in)", 1, modelled=True)], "to be specified")


def wall_light(face, along, z):
    """Wall light: back plate on the wall face and a half-drum shade; face = ("x"|"y", value, sign into the room)."""
    axis, f0, sgn = face
    if axis == "x":
        plate_b = g.box(min(f0, f0 + sgn * 10), along - 60, z - 60, max(f0, f0 + sgn * 10), along + 60, z + 60)
        shade_b = g.box(min(f0 + sgn * 10, f0 + sgn * 110), along - 80, z - 100, max(f0 + sgn * 10, f0 + sgn * 110), along + 80, z + 100)
    else:
        plate_b = g.box(along - 60, min(f0, f0 + sgn * 10), z - 60, along + 60, max(f0, f0 + sgn * 10), z + 60)
        shade_b = g.box(along - 80, min(f0 + sgn * 10, f0 + sgn * 110), z - 100, along + 80, max(f0 + sgn * 10, f0 + sgn * 110), z + 100)
    return _fitting("Wall light", "wall light",
                    [("Back plate", "light body", plate_b, "brass", False), ("Diffuser", "light shade", shade_b, "lampshade_linen", False)],
                    [P.hardware("Wall light (up/down)", 1, modelled=True)], "to be specified")


def plate_on_wall(name, face, along, z, modules, what):
    """Modular switch / socket plate (86 mm high, 100 mm per 2 modules, 10 mm proud) on a wall face."""
    axis, f0, sgn = face
    w = 50 * modules
    lo_f, hi_f = min(f0, f0 + sgn * 10), max(f0, f0 + sgn * 10)
    b = g.box(lo_f, along - w / 2, z, hi_f, along + w / 2, z + 86) if axis == "x" else g.box(along - w / 2, lo_f, z, along + w / 2, hi_f, z + 86)
    node = P.node(name, [(b, False)], role="electrical", material=FINISHES["switch_white"],
                  bom=[P.hardware(f"{modules}-module plate: {what}", 1, modelled=True,
                                  note="circuit, wiring and conduits not designed (schedule only)")])
    node["electrical"] = {"kind": name, "modules": modules, "contents": what}
    return node


def junction_box(x, y, soffit):
    return P.node("Ceiling junction box", [(g.box(x - 37.5, y - 37.5, soffit - 40, x + 37.5, y + 37.5, soffit), False)],
                  role="electrical", material=FINISHES["gi_steel"],
                  bom=[P.hardware("Ceiling junction box 75 x 75 mm (on the slab soffit)", 1, modelled=True)])
