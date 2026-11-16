"""Real CAD blocks from the owner's own AutoCAD install: the DesignCenter sample libraries that ship with AutoCAD
(Home - Space Planner, House Designer, Kitchens, Landscaping). They are read from the install on this machine at run
time and never copied into this repository. Each library is exported once to DXF R12 with AutoCAD Core Console into
a local cache, then its block definitions are read here (lines, arcs, circles, polylines with bulges, solids and
nested inserts, flattened to polylines) and fitted into an item's footprint through `symbols.Pen`, so a placed item
is still one block reference turned to its wall. Where AutoCAD or the libraries are missing, the generator falls back
to its own drawn blocks (`symbols.py`); ARCHCAD_DESIGNCENTER=0 forces that."""
from __future__ import annotations

import glob
import math
import os
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

FILES = ("Home - Space Planner", "House Designer", "Kitchens", "Landscaping")
Poly = list[tuple[float, float]]


def _library_dir() -> Path | None:
    env = os.environ.get("ARCHCAD_DESIGNCENTER_DIR")
    if env:
        return Path(env) if Path(env).is_dir() else None
    hits = sorted(glob.glob(r"C:\Program Files\Autodesk\AutoCAD 20*\Sample\en-us\DesignCenter"), reverse=True)
    return Path(hits[0]) if hits else None


def _cache_dir() -> Path:
    env = os.environ.get("ARCHCAD_BLOCK_CACHE")
    if env:
        return Path(env)
    if Path("A:/AUTO CAD").is_dir():  # the owner's CAD drive
        return Path("A:/AUTO CAD/blocks/designcenter")
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "archcad" / "blocks"


def _export(lib: Path, cache: Path, name: str) -> Path | None:
    """One library to DXF R12 with Core Console (once; the DXF stays in the local cache)."""
    out = cache / f"{name.replace(' ', '_')}.dxf"
    if out.exists():
        return out
    acc = lib.parents[2] / "accoreconsole.exe"
    if not acc.exists() or not (lib / f"{name}.dwg").exists():
        return None
    cache.mkdir(parents=True, exist_ok=True)
    scr = cache / f"export_{name.replace(' ', '_')}.scr"
    scr.write_text(f'_.DXFOUT\n"{out.as_posix()}"\n_V\nR12\n16\n_.QUIT\n_Y\n', encoding="ascii")
    try:
        subprocess.run([str(acc), "/i", str(lib / f"{name}.dwg"), "/s", str(scr), "/l", "en-US"],
                       capture_output=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out if out.exists() else None


def _pairs(path: Path) -> list[tuple[int, str]]:
    raw = path.read_text(encoding="latin-1").splitlines()
    return [(int(raw[i].strip()), raw[i + 1].strip()) for i in range(0, len(raw) - 1, 2)]


def _read_blocks(path: Path) -> dict[str, list[tuple[str, dict[int, Any]]]]:
    """The BLOCKS section of a DXF R12: block name -> its entities as (type, {group code: value(s)})."""
    pairs, blocks, i = _pairs(path), {}, 0
    while i < len(pairs) and pairs[i] != (2, "BLOCKS"):
        i += 1
    cur: list | None = None
    ent: tuple[str, dict] | None = None
    for code, val in pairs[i + 1:]:
        if code == 0:
            if ent is not None and cur is not None:
                cur.append(ent)
            ent = None
            if val == "ENDSEC":
                break
            if val == "BLOCK":
                cur, ent = [], ("BLOCK", {})
                continue
            if val == "ENDBLK":
                cur = None
                continue
            ent = (val, {})
            continue
        if ent is None:
            continue
        d = ent[1]
        if ent[0] == "BLOCK" and code == 2 and cur is not None:
            blocks[val] = cur
            ent = None
            continue
        if code in (10, 20, 11, 21, 12, 22, 13, 23, 40, 41, 42, 50, 51, 70):
            d.setdefault(code, []).append(float(val) if code != 70 else int(float(val)))
        elif code == 2:
            d[2] = val
    return blocks


def _arc_pts(cx: float, cy: float, r: float, a0: float, a1: float) -> Poly:
    if a1 <= a0:
        a1 += 360.0
    n = max(2, int((a1 - a0) / 12) + 1)
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def _bulge(p: tuple[float, float], q: tuple[float, float], b: float) -> Poly:
    """Points along a polyline segment with bulge b (tan of a quarter of its included angle), excluding p."""
    if abs(b) < 1e-9 or (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < 1e-18:  # straight, or no length to bulge over
        return [q]
    ang = 4 * math.atan(b)
    dx, dy = q[0] - p[0], q[1] - p[1]
    c = math.hypot(dx, dy)
    r = c / (2 * math.sin(ang / 2))
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    h = r * math.cos(ang / 2)
    nx, ny = -dy / c, dx / c
    cx, cy = mx + nx * h, my + ny * h
    a0 = math.atan2(p[1] - cy, p[0] - cx)
    n = max(2, int(abs(math.degrees(ang)) / 12) + 1)
    return [(cx + abs(r) * math.cos(a0 + ang * k / n), cy + abs(r) * math.sin(a0 + ang * k / n)) for k in range(1, n)] + [q]


def _flatten(blocks: dict, name: str, m: tuple[float, ...] = (1, 0, 0, 0, 1, 0), depth: int = 0) -> list[Poly]:
    """A block's geometry as polylines through affine m = (a, b, c, d, e, f): x' = a x + b y + c, y' = d x + e y + f."""
    a, b_, c, d, e, f = m

    def T(x: float, y: float) -> tuple[float, float]:
        return a * x + b_ * y + c, d * x + e * y + f
    out: list[Poly] = []
    ents = blocks.get(name, [])
    i = 0
    while i < len(ents):
        typ, g = ents[i]
        if typ == "LINE":
            out.append([T(g[10][0], g[20][0]), T(g[11][0], g[21][0])])
        elif typ == "CIRCLE":
            out.append([T(*p) for p in _arc_pts(g[10][0], g[20][0], g[40][0], 0, 360)])
        elif typ == "ARC":
            out.append([T(*p) for p in _arc_pts(g[10][0], g[20][0], g[40][0], g[50][0], g[51][0])])
        elif typ in ("SOLID", "TRACE") and 13 in g:
            pts = [(g[10][0], g[20][0]), (g[11][0], g[21][0]), (g[13][0], g[23][0]), (g[12][0], g[22][0])]
            out.append([T(*p) for p in pts + pts[:1]])
        elif typ == "POLYLINE":
            closed = bool(g.get(70, [0])[0] & 1)
            verts = []
            i += 1
            while i < len(ents) and ents[i][0] == "VERTEX":
                vg = ents[i][1]
                verts.append(((vg[10][0], vg[20][0]), vg.get(42, [0.0])[0]))
                i += 1
            if len(verts) >= 2:
                pts = [verts[0][0]]
                seq = verts + ([verts[0]] if closed else [])
                for (p, bl), (q, _) in zip(seq, seq[1:]):
                    pts += _bulge(p, q, bl)
                out.append([T(*p) for p in pts])
            continue  # i already sits on SEQEND (or the next entity)
        elif typ == "INSERT" and depth < 6 and g.get(2) in blocks:
            sx, sy = g.get(41, [1.0])[0], g.get(42, [1.0])[0]
            r = math.radians(g.get(50, [0.0])[0])
            ix, iy = g[10][0], g[20][0]
            cr, sr = math.cos(r), math.sin(r)
            # child: x_p = ix + cr*sx*x - sr*sy*y ; y_p = iy + sr*sx*x + cr*sy*y ; then the parent's m
            ca, cb, cc, cd, ce, cf = cr * sx, -sr * sy, ix, sr * sx, cr * sy, iy
            out += _flatten(blocks, g[2], (a * ca + b_ * cd, a * cb + b_ * ce, a * cc + b_ * cf + c,
                                           d * ca + e * cd, d * cb + e * ce, d * cc + e * cf + f), depth + 1)
        i += 1
    return out


@lru_cache(maxsize=1)
def _library() -> dict[str, list[tuple[str, dict]]]:
    if os.environ.get("ARCHCAD_DESIGNCENTER", "1") == "0":
        return {}
    lib, cache = _library_dir(), _cache_dir()
    blocks: dict = {}
    for name in FILES:
        path = cache / f"{name.replace(' ', '_')}.dxf"
        if not path.exists() and lib is not None:
            path = _export(lib, cache, name) or path
        if path.exists():
            try:
                blocks.update(_read_blocks(path))
            except (ValueError, IndexError, KeyError):
                continue
    return blocks


@lru_cache(maxsize=None)
def geometry(name: str) -> tuple[tuple[Poly, ...], tuple[float, float, float, float]] | None:
    """A DesignCenter block's polylines (in its own units) and their bounding box, or None where it is not here."""
    lib = _library()
    if name not in lib:
        return None
    polys = [p for p in _flatten(lib, name) if len(p) >= 2]
    if not polys:
        return None
    xs = [x for p in polys for x, _ in p]
    ys = [y for p in polys for _, y in p]
    return tuple(polys), (min(xs), min(ys), max(xs), max(ys))


def available(name: str) -> bool:
    return geometry(name) is not None


def fit(pen: Any, name: str, turn: int = 0, u0: float = 0.0, v0: float = 0.0, w: float | None = None,
        d: float | None = None, keep: bool = False) -> bool:
    """Draw block `name` into the pen's frame (or the box u0, v0, w, d of it), turned by `turn` degrees (0/90/180/270)
    first so that its back lies at the frame's top. Stretched to the box, or scaled evenly and centred when `keep`."""
    return fit_geometry(pen, geometry(name), turn, u0, v0, w, d, keep)


def fit_geometry(pen: Any, g: Any, turn: int = 0, u0: float = 0.0, v0: float = 0.0, w: float | None = None,
                 d: float | None = None, keep: bool = False) -> bool:
    """`fit` for geometry in hand: (polylines, bounding box)."""
    if g is None:
        return False
    polys, (x0, y0, x1, y1) = g
    w = pen.W if w is None else w
    d = pen.D if d is None else d

    def rot(x: float, y: float) -> tuple[float, float]:  # turn about the bounding box, into a box from (0, 0)
        x, y = x - x0, y - y0
        bw, bh = x1 - x0, y1 - y0
        return {0: (x, y), 90: (bh - y, x), 180: (bw - x, bh - y), 270: (y, bw - x)}[turn % 360]
    bw, bh = (x1 - x0, y1 - y0) if turn % 180 == 0 else (y1 - y0, x1 - x0)
    if bw <= 0 or bh <= 0:
        return False
    kx, ky = w / bw, d / bh
    ou, ov = u0, v0
    if keep:
        k = min(kx, ky)
        ou, ov = u0 + (w - bw * k) / 2, v0 + (d - bh * k) / 2
        kx = ky = k
    for p in polys:
        pts = [rot(x, y) for x, y in p]
        pen.poly([(ou + x * kx, ov + y * ky) for x, y in pts], closed=False)
    return True


class _Frame:
    """A plain box on the sheet (x, y, w, h), shaped like `symbols.Pen` so `fit` can draw into it; `flip` mirrors."""

    def __init__(self, sheet: Any, x: float, y: float, w: float, h: float, layer: str, flip: bool = False) -> None:
        self.s, self.x, self.y, self.W, self.D, self.layer, self.flip = sheet, x, y, w, h, layer, flip

    def poly(self, pts: list[tuple[float, float]], closed: bool = True, layer: str | None = None) -> None:
        self.s.polyline([(self.x + (self.W - u if self.flip else u), self.y + v) for u, v in pts], layer or self.layer, closed)


def place(sheet: Any, name: str, x: float, y: float, w: float, h: float, layer: str, keep: bool = True,
          floor: bool = True, flip: bool = False) -> bool:
    """Draw block `name` in the box (x, y, w, h) of an elevation or plan: scaled evenly, centred across and standing on
    the box's floor (or centred both ways) when `keep`, else stretched to the box."""
    g = geometry(name)
    if g is None:
        return False
    _, (x0, y0, x1, y1) = g
    if keep and floor:
        k = min(w / (x1 - x0), h / (y1 - y0))
        bw, bh = (x1 - x0) * k, (y1 - y0) * k
        return fit(_Frame(sheet, x + (w - bw) / 2, y, bw, bh, layer, flip), name)
    return fit(_Frame(sheet, x, y, w, h, layer, flip), name, keep=keep)


# plan blocks: the generator's item kind -> (the block for a footprint W x D, drawn to keep its proportions)
PLAN = {
    "bed": (lambda W, D: "BED_-_QUEEN", False),
    "sofa": (lambda W, D: "SOFA_-_ROUNDBACK_7_FT_" if W >= 1700 else "SOFA_-_ROUNDBACK_LOVESEAT_", False),
    "office-chair": (lambda W, D: "CHAIR_-_DESK", True),
    "task-chair": (lambda W, D: "CHAIR_-_DESK", True),
    "table": (lambda W, D: "TABLE_-_SQUARE_WOODGRAIN_4" if max(W, D) < 1.3 * min(W, D) else "TABLE_-_RECTANGULAR_WOODGR", False),
    "coffee-table": (lambda W, D: "TABLE_-_SQUARE_WOODGRAIN_4" if max(W, D) < 1.3 * min(W, D) else "TABLE_-_RECTANGULAR_WOODGR", False),
    "tv-unit": (lambda W, D: "ENTERTAINMENT_CENTER", False),
    "desk": (lambda W, D: "DESK_-_30_X_60_IN_", False),
    "sink": (lambda W, D: "SINK-DOUBLE_-_36_IN_TOP" if W >= 800 else "SINK-SINGLE_-_30_IN_TOP", True),
    "hob": (lambda W, D: "RANGE-OVEN_-_30_IN_TOP", True),
    "range": (lambda W, D: "RANGE-OVEN_-_30_IN_TOP", False),
    "fridge": (lambda W, D: "REFRIGERATOR-2_DOOR_-_36_0", False),
    "wc": (lambda W, D: "TOILET_-_TOP", True),
    "basin": (lambda W, D: "SINK_-_OVAL_TOP", True),
    "bathtub": (lambda W, D: "BATH_TUB_-_26_X_60_IN_", False),
}


def draw_plan(pen: Any, kind: str) -> bool:
    """The DesignCenter block for a plan item, into its pen (turned to its wall); False where there is none here."""
    key = {"bed": "bed", "sofa": "sofa", "wc": "wc-plan", "sink": "sink", "hob": "hob", "wardrobe": "wardrobe-plan",
           "armchair": "armchair", "chair": "dining-chair", "office-chair": "office-chair", "task-chair": "office-chair",
           "coffee-table": "coffee-table", "bathtub": "bathtub", "car": "car-plan"}.get(kind)
    if key and draw_library(pen, key):  # the owner's own downloaded blocks first
        return True
    pick = PLAN.get(kind)
    if pick is None:
        return False
    name = pick[0](pen.W, pen.D)
    return fit(pen, name, keep=pick[1])


# -- block libraries the owner downloaded (kept on the owner's drive, never in this repository) ---------------------

def _read_entities(path: Path) -> list[tuple[str, dict[int, Any]]]:
    """The ENTITIES section of a DXF R12 (model space), in the same form as `_read_blocks`."""
    pairs, i = _pairs(path), 0
    while i < len(pairs) and pairs[i] != (2, "ENTITIES"):
        i += 1
    out: list[tuple[str, dict[int, Any]]] = []
    ent: tuple[str, dict] | None = None
    for code, val in pairs[i + 1:]:
        if code == 0:
            if ent is not None:
                out.append(ent)
            if val == "ENDSEC":
                return out
            ent = (val, {})
            continue
        if ent is None:
            continue
        d = ent[1]
        if code in (10, 20, 11, 21, 12, 22, 13, 23, 40, 41, 42, 50, 51, 70):
            d.setdefault(code, []).append(float(val) if code != 70 else int(float(val)))
        elif code in (2, 8):
            d[code] = val
    return out


SKIP = ("TEXT", "MTEXT", "ATTRIB", "ATTDEF", "DIMENSION", "POINT", "VIEWPORT")


def items(path: Path, gap: float | None = None) -> list[tuple[list[Poly], tuple[float, float, float, float]]]:
    """The separate drawings on a library sheet: model-space geometry grouped into items wherever pieces touch or lie
    within `gap` of each other (default 1.5% of the sheet's extent); text and dimensions left out. Largest first."""
    blocks, ents = _read_blocks(path), _read_entities(path)
    units: list[list[tuple[str, dict]]] = []  # each top-level entity with its vertices
    for typ, g in ents:
        if typ in ("VERTEX", "SEQEND") and units:
            units[-1].append((typ, g))
        else:
            units.append([(typ, g)])
    pieces = []
    work: list[tuple[list, tuple[float, ...]]] = [(u, (1, 0, 0, 0, 1, 0)) for u in units]
    expanded: list[tuple[list, tuple[float, ...]]] = []
    for u, m0 in work:  # a sheet drawn as one big block: its pieces opened one level, each kept in place
        typ, g = u[0]
        sub = blocks.get(g.get(2, "")) if typ == "INSERT" else None
        if sub and len(sub) > 20:
            sx, sy = g.get(41, [1.0])[0], g.get(42, [1.0])[0]
            r = math.radians(g.get(50, [0.0])[0])
            cr, sr = math.cos(r), math.sin(r)
            mm = (cr * sx, -sr * sy, g[10][0], sr * sx, cr * sy, g[20][0])
            subunits: list[list] = []
            for t2, g2 in sub:
                if t2 in ("VERTEX", "SEQEND") and subunits:
                    subunits[-1].append((t2, g2))
                else:
                    subunits.append([(t2, g2)])
            expanded += [(su, mm) for su in subunits]
        else:
            expanded.append((u, m0))
    for u, m0 in expanded:
        if u[0][0] in SKIP:
            continue
        polys = [p for p in _flatten(blocks | {"*U*": u}, "*U*", m0) if len(p) >= 2]
        if polys:
            xs = [x for p in polys for x, _ in p]
            ys = [y for p in polys for _, y in p]
            pieces.append([polys, [min(xs), min(ys), max(xs), max(ys)]])
    if not pieces:
        return []
    cx = sorted((p[1][0] + p[1][2]) / 2 for p in pieces)
    cy = sorted((p[1][1] + p[1][3]) / 2 for p in pieces)
    q = lambda v: v[int(0.95 * (len(v) - 1))] - v[int(0.05 * (len(v) - 1))]  # noqa: E731  (stray far pieces ignored)
    m = gap if gap is not None else 0.015 * max(q(cx), q(cy), 1e-9)
    parent = list(range(len(pieces)))

    def find(k: int) -> int:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    order = sorted(range(len(pieces)), key=lambda k: pieces[k][1][0])
    for a_i, a in enumerate(order):  # sweep along x: pieces whose boxes (grown by m) overlap join one item
        ba = pieces[a][1]
        for b in order[a_i + 1:]:
            bb = pieces[b][1]
            if bb[0] > ba[2] + m:
                break
            if bb[1] <= ba[3] + m and ba[1] <= bb[3] + m:
                parent[find(b)] = find(a)
    groups: dict[int, list[int]] = {}
    for k in range(len(pieces)):
        groups.setdefault(find(k), []).append(k)
    out = []
    for ks in groups.values():
        polys = [p for k in ks for p in pieces[k][0]]
        out.append((polys, (min(pieces[k][1][0] for k in ks), min(pieces[k][1][1] for k in ks),
                            max(pieces[k][1][2] for k in ks), max(pieces[k][1][3] for k in ks))))
    return sorted(out, key=lambda it: -(it[1][2] - it[1][0]) * (it[1][3] - it[1][1]))


def _library_root() -> Path:
    return Path(os.environ.get("ARCHCAD_BLOCK_LIBRARY", "A:/AUTO CAD/blocks/library/dxf"))


@lru_cache(maxsize=None)
def _file_items(name: str) -> tuple:
    path = _library_root() / f"{name}.dxf"
    if os.environ.get("ARCHCAD_DESIGNCENTER", "1") == "0" or not path.is_file():
        return ()
    try:
        return tuple(items(path))
    except (ValueError, IndexError, KeyError, OSError):
        return ()


@lru_cache(maxsize=1)
def catalog() -> dict[str, list[dict[str, Any]]]:
    """The owner's block picks (data/block_catalog.json): item -> candidates (library file, item size, how it is turned)."""
    import json
    return json.loads((Path(__file__).parent / "data" / "block_catalog.json").read_text(encoding="utf-8"))["items"]


def library_geometry(key: str, W: float | None = None, H: float | None = None) -> tuple[Any, dict[str, Any]] | tuple[None, None]:
    """The picked library block for `key`, found on the owner's drive by its recorded size: of the candidates whose
    width range takes W, the one whose shape is closest to W x H (so a bed is never stretched out of proportion), else
    the first; (None, None) where the library is not on this machine."""
    cands = [c for c in catalog().get(key, []) if W is None or c.get("min_w", 0) <= W <= c.get("max_w", 1e12)]
    if W and H:
        def misfit(c: dict[str, Any]) -> float:
            w_, h_ = c["size"] if c.get("turn", 0) % 180 == 0 else c["size"][::-1]
            return abs(math.log((w_ / h_) / (W / H)))
        cands.sort(key=misfit)
    for c in cands:
        its = _file_items(c["file"])
        if not its:
            continue
        cw, chh = c["size"]
        tol = 0.01 * max(cw, chh) + 1e-6
        same = [it for it in its if abs((it[1][2] - it[1][0]) - cw) <= tol and abs((it[1][3] - it[1][1]) - chh) <= tol]
        same.sort(key=lambda it: (-round(it[1][3], 0), it[1][0]))  # reading order: rows top-down, left to right
        hit = same[min(c.get("index", 0), len(same) - 1)] if same else None
        if hit is not None:
            return (tuple(hit[0]), hit[1]), c
    return None, None


def draw_library(pen: Any, key: str, keep: bool | None = None) -> bool:
    """Draw the owner's library block for `key` into a plan pen (back at the frame's top); False where it is not here."""
    g, c = library_geometry(key, pen.W, pen.D)
    if g is None:
        return False
    return fit_geometry(pen, g, c.get("turn", 0), keep=c.get("keep", False) if keep is None else keep)


def place_library(sheet: Any, key: str, x: float, y: float, w: float, h: float, layer: str, keep: bool = True) -> bool:
    """`place` for the owner's library block for `key` (elevations: standing on the box's floor when `keep`)."""
    g, c = library_geometry(key, w)
    if g is None:
        return False
    _, (x0, y0, x1, y1) = g
    if keep:
        k = min(w / (x1 - x0), h / (y1 - y0))
        bw, bh = (x1 - x0) * k, (y1 - y0) * k
        return fit_geometry(_Frame(sheet, x + (w - bw) / 2, y, bw, bh, layer), g, c.get("turn", 0))
    return fit_geometry(_Frame(sheet, x, y, w, h, layer), g, c.get("turn", 0))
