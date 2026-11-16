"""Furniture library toolkit: the registry (room, category, sizes, presets) and a small builder on top of the part
helpers in parts.py, so every library piece is made of real parts (boards, solids, rods, turned and upholstered
parts, real casework carcasses) and never a placeholder block.

Frame of every piece: x across (0..width), y front (0) to back (depth), z up from the floor. Wall pieces have their
wall at the back (y = depth). Handles may stand off the front by up to 60 mm.
"""

import math

from . import geom as g
from . import parts as P
from .casework import cabinet
from .finishes import resolve

LIB = {}  # template id -> metadata + generator
LEG_OK = ["tapered_round", "tapered_square", "block", "turned", "metal_round"]
LEG_NONE = LEG_OK + ["none"]
HANDLE_CH = list(P.HANDLE_STYLES)
MIRROR = "chrome"  # finish for mirror glass until a dedicated mirror finish exists in finishes.py
T = 18  # carcass board thickness used by the small panel builders (mm)


def register(tid, *, room, cat, label, group, room_label, gen, fixed=None, size=None, ints=(), fields=(), roles=(), presets=()):
    """size: {param: (min, default, max)}; fields: extra Studio fields (key, label, kind, choices); presets: [(label, params)]."""
    size = size or {}
    form = [(k, k.replace("_", " ").capitalize(), "int" if k in ints else "length", None) for k in size] + list(fields)
    LIB[tid] = {"id": tid, "room": room, "asset_category": cat, "label": label, "group": group, "room_label": room_label, "gen": gen,
                "fixed": fixed or {}, "size": size, "ints": tuple(ints), "form": form, "roles": list(roles), "presets": list(presets)}


def lib(tid, room, cat, label, group, room_label, size=None, ints=(), fields=(), roles=(), presets=()):
    """Decorator: fn(b, **dims) fills the builder; dims are the numbers in `size` read through the spec (user > style > design)."""
    def deco(fn):
        def run(spec, std, lod):
            b = Build(spec, std, lod)
            dims = {}
            for k, (lo, d, hi) in (size or {}).items():
                v = spec.number(k, design=d, lo=lo, hi=hi)
                dims[k] = int(round(v)) if k in ints else v
            fn(b, **dims)
            return b.finish(label)
        register(tid, room=room, cat=cat, label=label, group=group, room_label=room_label, gen=run, size=size, ints=ints,
                 fields=fields, roles=roles, presets=presets)
        return fn
    return deco


def auto_presets(size, ints=()):
    """Compact / Standard / Large: the default, and a step halfway to each end of the range (rounded to 50 mm)."""
    if not size:
        return []
    def r(v, k):
        return int(round(v)) if k in ints else int(round(v / 50.0) * 50)
    return [("Compact", {k: r((lo + d) / 2, k) for k, (lo, d, hi) in size.items()}),
            ("Standard", {k: r(d, k) for k, (lo, d, hi) in size.items()}),
            ("Large", {k: r((d + hi) / 2, k) for k, (lo, d, hi) in size.items()})]


class Build:
    def __init__(s, spec, std, lod):
        s.spec, s.std, s.lod, s.kids = spec, std, lod, []
        s.seg = P.ROUND_SEG[lod]

    # ---- reading values -------------------------------------------------------------------------
    def m(s, role, default):
        return resolve(s.spec, role, default)

    def choice(s, key, options, default):
        return s.spec.choice(key, options, design=default)

    def num(s, key, default, lo, hi):
        return s.spec.number(key, design=default, lo=lo, hi=hi)

    def add(s, n):
        s.kids.append(n)
        return n

    # ---- parts ----------------------------------------------------------------------------------
    @staticmethod
    def _chk(name, sz):
        if min(sz) < 0.5:
            raise ValueError(f"{name}: part size {tuple(round(c, 2) for c in sz)} must be at least 0.5 mm in every direction")

    def solid(s, name, p, sz, mat, role=None, tilt=0.0, rot=0.0):
        """Timber / metal / glass block with eased edges."""
        s._chk(name, sz)
        return s.add(P.node(name, [(P.eased(tuple(sz)), False)], at=p, tilt=tilt, rot=rot, role=role or name.lower(), material=mat,
                            k=P.key("lib", [round(c, 2) for c in sz], mat["id"]),
                            bom=[{"type": "item", "item": f"{name}, {round(sz[0])} x {round(sz[1])} x {round(sz[2])} mm", "qty": 1, "basis": "fabrication"}]))

    def panel(s, name, p, sz, mat, role=None):
        """Sheet-material board (thickness = the smallest size): goes on the cutting list."""
        s._chk(name, sz)
        ax = min(range(3), key=lambda i: sz[i])
        return s.add(P.board(name, tuple(sz), tuple(p), mat, ax, role=role or "board"))

    def rod(s, name, a, b, r, mat, role=None, square=False, r1=None):
        v = tuple(b[i] - a[i] for i in range(3))
        if sum(c * c for c in v) < 1:
            raise ValueError(f"{name}: rod has no length")
        r1 = r if r1 is None else r1
        m = g.frustum((0, 0, 0), v, r, r1, s.seg, square)
        return s.add(P.node(name, [(m, not square)], at=a, role=role or name.lower(), material=mat,
                            k=P.key("rod", [round(c, 2) for c in v], r, r1, square, s.seg, mat["id"]),
                            bom=[{"type": "item", "item": f"{name}, length {round(math.sqrt(sum(c * c for c in v)))} mm", "qty": 1, "basis": "fabrication"}]))

    def turn(s, name, profile, at, mat, role=None, seg=None, smooth=True, soft=0):
        """Turned (lathe) part: profile [(radius, z), ...] bottom to top. soft=n: n extra points per span through a
        Catmull-Rom curve (round bellies of poufs, vases and lamp bases instead of a faceted barrel)."""
        seg = max(seg or s.seg * 2, 24 if soft else 0)
        if soft:
            profile = soft_profile(profile, soft)
        return s.add(P.node(name, [(g.lathe(profile, seg), smooth)], at=at, role=role or name.lower(), material=mat,
                            k=P.key("turn", [[round(a, 2), round(b, 2)] for a, b in profile], seg, mat["id"]),
                            bom=[{"type": "item", "item": name, "qty": 1, "basis": "fabrication"}]))

    def shell(s, name, loop, at, mat, role=None, seg=None, smooth=True):
        """Thin-walled turned part (lamp shade, bowl, cup): profile LOOP [(radius, z), ...] closed on itself."""
        seg = seg or s.seg * 2
        m = shell_mesh(loop, seg)
        return s.add(P.node(name, [(m, smooth)], at=at, role=role or name.lower(), material=mat,
                            k=P.key("shell", [[round(a, 2), round(b, 2)] for a, b in loop], seg, mat["id"]),
                            bom=[{"type": "item", "item": name, "qty": 1, "basis": "fabrication"}]))

    def mesh(s, name, m, at, mat, role=None, smooth=False):
        return s.add(P.node(name, [(m, smooth)], at=at, role=role or name.lower(), material=mat,
                            k=P.key("mesh", name, len(m.v), len(m.f), [round(c, 1) for c in m.v[0]], [round(c, 1) for c in m.v[-1]], mat["id"]),
                            bom=[{"type": "item", "item": name, "qty": 1, "basis": "fabrication"}]))

    def cushion(s, name, sz, at, mat, r=30, tilt=0.0, rz=None, role="cushion", welt=False):
        s._chk(name, sz)
        return s.add(P.cushion(name, sz[0], sz[1], sz[2], r, s.lod, mat, at, rz=rz, tilt=tilt, role=role, welt=welt))

    def uph(s, name, sz, at, mat, r=30, rz=None, role="upholstered frame"):
        s._chk(name, sz)
        return s.add(P.upholstered(name, sz[0], sz[1], sz[2], r, s.lod, mat, at, rz=rz, role=role))

    def leg(s, style, h, top, xy, mat, z=0.0):
        return s.add(P.leg(style, h, top, (xy[0], xy[1], z), s.lod, mat))

    def handle(s, style, length, at, mat, vertical=True):
        if style != "none":
            s.add(P.handle(style, length, s.lod, mat, at, vertical))

    def cab(s, W, H, D, sections, at=(0, 0, 0), toe=None, **kw):
        """A real casework carcass (boards, shutters / drawers, hinges, runners, back) from casework.cabinet.
        toe: plinth height override (kitchen toe-kick)."""
        kw.setdefault("handle_style", s.choice("handle_style", HANDLE_CH, "profile"))
        std = {**s.std, "casework": {**s.std["casework"], "plinth_mm": toe}} if toe else s.std
        node = cabinet(s.spec, std, s.lod, W, H, D, sections=sections, z0=at[2], **kw)
        node["at"] = [round(c, 3) for c in at]
        return s.add(node)

    def finish(s, name):
        from .catalog import tree_bounds
        node = P.node(name, children=s.kids, role=name.lower())
        lo, hi = tree_bounds(node)
        return node, (round(hi[0] - lo[0], 3), round(hi[1] - lo[1], 3))


# ---- shared pieces -------------------------------------------------------------------------------

def soft_profile(pts, n=3):
    """Catmull-Rom curve through the profile points (radius never below 0); end points stay exactly where they are."""
    p = [tuple(q) for q in pts]
    if len(p) < 3:
        return p
    rmax, zlo, zhi = max(q[0] for q in p), min(q[1] for q in p), max(q[1] for q in p)
    ext = [p[0]] + p + [p[-1]]
    out = [p[0]]
    for i in range(1, len(ext) - 2):
        a, b, c, d = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(1, n + 1):
            t = k / n
            q = tuple(0.5 * ((2 * b[j]) + (-a[j] + c[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t
                             + (-a[j] + 3 * b[j] - 3 * c[j] + d[j]) * t ** 3) for j in range(2))
            out.append((min(max(0.0, q[0]), rmax), min(max(q[1], zlo), zhi)) if k < n else c)
    return out


def shell_mesh(loop, seg):
    """Closed ring solid from a profile loop; faces flipped when the loop runs the wrong way."""
    def build(pts):
        m = g.Mesh()
        rings = [[(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for k in range(seg)] for r, z in pts]
        n = len(rings)
        for q in range(n):
            a, b = rings[q], rings[(q + 1) % n]
            for i in range(seg):
                j = (i + 1) % seg
                m.poly([a[i], a[j], b[j], b[i]])
        return m
    m = build(loop)
    return m if g.volume(m) > 0 else build(loop[::-1])


def outline(shape, w, h, seg=10):
    """Mirror / panel outline in (x, z): rect (soft corners), arch (round top) or round (oval)."""
    if shape == "arch" and h > w * 0.6:
        r = w / 2
        return [(0, 0), (w, 0)] + g.arc_points(w / 2, h - r, r, 0, 180, seg)
    if shape == "round":
        n = seg * 2
        return [(w / 2 + w / 2 * math.cos(2 * math.pi * k / n), h / 2 + h / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return g.rounded_rect(w, h, min(10, w / 4, h / 4), 2)


def framed_mirror(b, name, shape, x, y, z, w, h, frame, frame_mat, mirror_mat, depth=28):
    """Frame (extruded outline, `depth` deep from y) with a mirror pane just proud of its front face."""
    seg = max(6, b.seg)
    b.mesh(f"{name} frame", g.extrude(outline(shape, w, h, seg), depth, "XZ"), (x, y, z), frame_mat, role="mirror frame")
    b.mesh(f"{name} glass", g.extrude(outline(shape, w - 2 * frame, h - 2 * frame, seg), 6, "XZ"), (x + frame, y - 5, z + frame), mirror_mat, role="mirror")


def pedestal(b, name, x, y, z, w, d, h, n, carc, front, metal, hstyle):
    """Drawer pedestal made of boards: 2 sides, back, bottom, top and n drawer fronts with handles (front face at y)."""
    t = T
    b.panel(f"{name} side L", (x, y + t, z), (t, d - t, h), carc)
    b.panel(f"{name} side R", (x + w - t, y + t, z), (t, d - t, h), carc)
    b.panel(f"{name} back", (x + t, y + d - 8, z), (w - 2 * t, 8, h), carc)
    b.panel(f"{name} bottom", (x + t, y + t, z), (w - 2 * t, d - t - 8, t), carc)
    b.panel(f"{name} top", (x + t, y + t, z + h - t), (w - 2 * t, d - t - 8, t), carc)
    fh = h / n
    for k in range(n):
        b.panel(f"{name} drawer front {k + 1}", (x + 1.5, y, z + k * fh + 1.5), (w - 3, t, fh - 3), front)
        hl = min(160, w * 0.5)
        b.handle(hstyle, hl, (x + w / 2 - hl / 2, y, z + k * fh + fh / 2), metal, vertical=False)


def glass_door(b, name, x, y, z, w, h, frame_mat, glass_mat, hstyle=None, metal=None, left=True):
    """Framed glass door leaf (4 frame bars + glass), front face at y (frame 16 mm deep, 22 mm wide)."""
    f = 22
    b.solid(f"{name} stile L", (x, y, z), (f, 16, h), frame_mat, "door frame")
    b.solid(f"{name} stile R", (x + w - f, y, z), (f, 16, h), frame_mat, "door frame")
    b.solid(f"{name} rail top", (x + f, y, z + h - f), (w - 2 * f, 16, f), frame_mat, "door frame")
    b.solid(f"{name} rail bottom", (x + f, y, z), (w - 2 * f, 16, f), frame_mat, "door frame")
    b.solid(f"{name} glass", (x + f, y + 5, z + f), (w - 2 * f, 5, h - 2 * f), glass_mat, "glass")
    if hstyle and hstyle != "none":
        hl = min(300, h * 0.3)
        b.handle(hstyle, hl, (x + (w - 40 if left else 40), y, z + h / 2 - hl / 2), metal)


def stool(b, name, cx, cy, dia, seat_h, seat_mat, leg_mat, leg_style, seat_shape="round", foot=True):
    """Bar / counter stool centred at (cx, cy): seat, 4 legs, foot rails."""
    r = dia / 2
    st = 60
    if seat_shape == "round":
        prof = [(0, seat_h - st), (r * 0.9, seat_h - st), (r, seat_h - st + 12), (r, seat_h - 18), (r * 0.9, seat_h - 5), (r * 0.5, seat_h), (0, seat_h)]
        b.turn(f"{name} seat", prof, (cx, cy, 0), seat_mat, "seat")
    else:
        b.cushion(f"{name} seat", (dia, dia, st), (cx - r, cy - r, seat_h - st), seat_mat, r=min(25, r * 0.4), role="seat")
    pts = [(cx + r * 0.58 * sx, cy + r * 0.58 * sy) for sx in (-1, 1) for sy in (-1, 1)]
    for i, (x, y) in enumerate(pts):
        b.leg(leg_style, seat_h - st, 34, (x, y), leg_mat)
    if foot:
        zf = seat_h * 0.35
        for (a, c) in ((0, 1), (1, 3), (3, 2), (2, 0)):
            b.rod(f"{name} foot rail", (pts[a][0], pts[a][1], zf), (pts[c][0], pts[c][1], zf), 8, leg_mat, "foot rail")


def shade_loop(kind, R, hs, t=2.5):
    """Profile loop (radius, z) of a lamp shade whose bottom rim is at z = 0 and top at z = hs (globe: spans 0..hs)."""
    rt = max(0.28 * R, 22.0)
    if kind == "cone":
        return [(R, 0), (rt, hs), (rt - t, hs), (R - t, 0)]
    if kind == "dome":
        out = [(max(rt, R * math.cos(math.radians(a))), hs * math.sin(math.radians(a))) for a in range(0, 91, 15)]
        return out + [(r - t, max(0.0, z - t)) for r, z in out[::-1]]
    if kind == "globe":  # sphere band with an open top and bottom (cord and bulb)
        zs = [R - R * math.cos(math.radians(a)) for a in (35, 57, 79, 101, 123, 145)]
        out = [(R * math.sin(math.radians(a)), (z - zs[0]) * hs / (zs[-1] - zs[0])) for a, z in zip((35, 57, 79, 101, 123, 145), zs)]
        return out[::-1] + [(r - t, z) for r, z in out]
    return [(R, 0), (R, hs), (R - t, hs), (R - t, 0)]  # drum
