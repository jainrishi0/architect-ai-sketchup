"""W2: per-piece shop drawing sheet drawn with the cadkit engine (A:\\AUTO CAD\\cadkit), plotted to a true-scale PDF + PNG and QC'd.

    shop_sheet(data, out_dir) -> {dxf, dwg, pdf, png, sheet, scale, rows, qc}

Sheet: plan, front elevation (doors, gaps, hinge cups, handle, plinth), side view, section A-A through a door leaf (true board
thickness, hatched; datum levels from the floor), section B-B through a drawer bay (when the piece has drawers), a 1:5 joint /
back-panel detail, a carcass exploded view and one drawer exploded view (tags on the parts), banding + grain key, fitting notes,
part schedule and hardware schedule (fasteners), title block.

data = {"piece": {name, template, W, D, H, material, door_style?},
        "parts": [{name, kind, board, t, len, wid, band, grain, box: [[xmin,ymin,zmin],[xmax,ymax,zmax]]}],   # mm
        "hardware": [{item, qty, unit?, spec?}], "cut_list": [...]?,
        "fittings": [{type: "cup_hinge", x, y, z, d?} | {type: "handle"|"rod", box: [[..],[..]]}]?}     # optional, same frame
Model axes: x = width, y = depth (front at y = 0), z = height. Parts are axis-aligned boards.
`from_generated(catalog.generate(...))` builds the same dict from the engine-A tree, so the sheet runs headless.
"""
import datetime
import math
import os
import re
import sys
from types import SimpleNamespace

CADKIT = os.environ.get("CADKIT_DIR", r"A:\AUTO CAD\cadkit")
SCALES = (5, 10, 20, 25, 50)          # main drawing scales tried, largest first
AXO_SCALES = (5, 10, 20, 25, 50, 100)
SHEET_ORDER = ("A3", "A2", "A1")
HIDDEN_FRONT = {"shelf_fixed", "shelf_adj", "partition"}  # hidden edges that carry information (positions behind doors)
HIDDEN_PLAN = {"partition"}
RH, FH = 5.0, 2.5                      # table row height / text height (paper mm; text is at least 2.5 mm at print size)
GAP = 26                               # front elevation top -> plan baseline (paper mm)
BOT = 48                               # below a view's baseline: three dimension rows + the view title
GREY = (115, 115, 115)
HW_SPEC = (  # typical fasteners for hardware lines the caller gave without a spec (marked typical in the table header)
    ("cam", "M6 x 34 cam bolt + 15 mm cam, 8 x 30 dowel"), ("dowel", "8 mm fluted, 30 mm long, glued"),
    ("hinge", "35 mm cup, 13 mm deep, 2 x 4 x 16 plate screws"), ("runner", "4 x 16 screws, 3 per runner"),
    ("handle", "M4 x 30 machine screws through the door"), ("leg", "M8 thread, 4 x 16 screws to plinth"),
    ("rod", "d25, 2 x 4 x 16 screws per support"), ("support", "4 x 16 screws"), ("pin", "5 mm shelf pin, 32 mm system"))


def _ck():
    if CADKIT not in sys.path:
        sys.path.insert(0, CADKIT)
    from cadkit import drawing, output, qc, standards
    from cadkit.geom import lines_of
    return SimpleNamespace(drawing=drawing, output=output, qc=qc, std=standards, lines_of=lines_of)


# ------------------------------------------------------------------------------------------------ input
def _short(name):
    """drop parenthesised standard references (nested brackets too) and filler words: 'Plywood, BWR grade (IS 303) - finish Oak' -> 'Plywood BWR - Oak'"""
    out, depth = [], 0
    for c in name:
        depth += c == "("
        if not depth:
            out.append(c)
        depth -= c == ")" and depth > 0
    t = re.sub(r"\s+", " ", "".join(out)).replace(",", "")
    return re.sub(r"\s+", " ", t.replace(" grade", "").replace("finish ", "")).strip()


def parts_from_tree(tree):
    """Engine-A component tree -> shop-sheet parts: every board BOM line becomes one part with the world-space box of its node
    (the same lines schedule.py counts, so the sheet's part schedule equals schedule()['cutting_list'])."""
    from .catalog import world_meshes
    pts = {}
    for n, vs, _ in world_meshes(tree):
        pts.setdefault(id(n), [n, []])[1].extend(vs)
    out = []
    for n, vs in pts.values():
        lo = [min(p[i] for p in vs) for i in range(3)]
        hi = [max(p[i] for p in vs) for i in range(3)]
        rec = n.get("part") or {}
        for line in n.get("bom", []):
            if line["type"] != "board":
                continue
            out.append({"name": line["part"], "kind": rec.get("kind", ""), "board": line["material"], "t": line["thickness_mm"],
                        "len": line["length_mm"], "wid": line["width_mm"], "band": line.get("band", ""),
                        "grain": line.get("grain", "L"), "box": [lo, hi]})
    return out


def fittings_from_tree(tree):
    """cup hinges (centre), handles and hanging rods (box) from the engine-A tree, world frame."""
    from .catalog import world_meshes
    pts = {}
    for n, vs, _ in world_meshes(tree):
        pts.setdefault(id(n), [n, []])[1].extend(vs)
    out = []
    for n, vs in pts.values():
        hw = n.get("hw") or {}
        lo = [min(p[i] for p in vs) for i in range(3)]
        hi = [max(p[i] for p in vs) for i in range(3)]
        t = hw.get("type")
        if t == "cup_hinge":
            out.append({"type": "cup_hinge", "x": (lo[0] + hi[0]) / 2, "y": (lo[1] + hi[1]) / 2, "z": (lo[2] + hi[2]) / 2, "d": hw.get("d", 35.0)})
        elif t == "handle":
            out.append({"type": "handle", "box": [lo, hi], "style": hw.get("style", "")})
        elif "hanging rod" in n["name"].lower():
            out.append({"type": "rod", "box": [lo, hi]})
    return out


def from_generated(res):
    """catalog.generate(...) result -> shop-sheet input."""
    w, d, h = res["size_mm"]
    spec = res.get("spec", {})
    sch = res["schedule"]
    return {"piece": {"name": res["name"], "template": res["template"], "W": w, "D": d, "H": h,
                      "material": "; ".join(sorted({_short(m["material"]) for m in sch["materials"]})),
                      "door_style": (spec.get("params") or {}).get("door_style")},
            "parts": parts_from_tree(res["tree"]),
            "hardware": [{"item": x["item"], "qty": x["qty"]} for x in sch["hardware"]],
            "cut_list": sch["cutting_list"], "fittings": fittings_from_tree(res["tree"])}


def _spec_for(item):
    low = item.lower()
    return next((s for k, s in HW_SPEC if k in low), "")


def _norm(data):
    parts = []
    for i, p in enumerate(data.get("parts") or []):
        if not p.get("box"):
            raise ValueError(f"part {p.get('name', i)!r} has no box")
        lo, hi = ([float(c) for c in b] for b in p["box"])
        parts.append(SimpleNamespace(
            name=p.get("name") or p.get("part") or f"Part {i + 1}", kind=p.get("kind") or "", board=p.get("board") or "",
            t=round(float(p.get("t", 0)), 1), len=round(float(p.get("len", 0)), 1), wid=round(float(p.get("wid", 0)), 1),
            band=p.get("band") or "", grain=p.get("grain") or "L", lo=lo, hi=hi, tag=0))
    if not parts:
        raise ValueError("no parts")
    mn = [min(p.lo[i] for p in parts) for i in range(3)]  # front-left-bottom of the piece is the origin
    for p in parts:
        p.lo = [p.lo[i] - mn[i] for i in range(3)]
        p.hi = [p.hi[i] - mn[i] for i in range(3)]
    size = [max(p.hi[i] for p in parts) for i in range(3)]
    fits = []
    for f in data.get("fittings") or []:
        g = dict(f)
        if "box" in g:
            g["lo"], g["hi"] = ([float(b[i]) - mn[i] for i in range(3)] for b in g["box"])
        if "x" in g:
            g["x"], g["y"], g["z"] = float(g["x"]) - mn[0], float(g["y"]) - mn[1], float(g["z"]) - mn[2]
        fits.append(SimpleNamespace(**g))
    pc = dict(data.get("piece") or {})
    pc.setdefault("name", "Furniture piece")
    pc.setdefault("template", "")
    pc["W"], pc["D"], pc["H"] = size  # drawn size is the size of the parts (what is built)
    hw = [{"item": h["item"], "qty": h["qty"], "unit": h.get("unit") or "nos", "spec": h.get("spec") or _spec_for(h["item"])}
          for h in data.get("hardware") or []]
    return pc, parts, hw, fits


FRAME = ("shutter_stile", "shutter_rail", "shutter_panel", "glass")


def _doors(parts):
    """door leaves: slab shutters, plus each shaker / glass leaf assembled from its frame parts (one box per leaf)."""
    out = [p for p in parts if p.kind == "shutter"]
    groups = {}
    for p in parts:
        if p.kind in FRAME:  # "S1 shutter 1 stile L" / "... rail top" / "... panel" / "... glass" -> "S1 shutter 1"
            groups.setdefault(re.sub(r"\s+(stile|rail|panel|glass)( .*)?$", "", p.name), []).append(p)
    for name, ps in groups.items():
        ref = next((q for q in ps if q.kind in ("shutter_panel", "glass")), ps[0])  # the leaf is tagged and grained by its panel
        out.append(SimpleNamespace(name=name, kind="shutter", t=max(q.t for q in ps), lo=[min(q.lo[i] for q in ps) for i in range(3)],
                                   hi=[max(q.hi[i] for q in ps) for i in range(3)], tag=getattr(ref, "tag", 0), grain=ref.grain))
    return out


def _key(name, board, t, ln, wid):
    return (name, board, round(float(t), 1), round(float(ln), 1), round(float(wid), 1))


def part_rows(parts, cut_list=None):
    """Grouped part schedule rows, ordered exactly like schedule.py's cutting list (board, thickness desc, length desc).
    Tags every part with its row number."""
    groups = {}
    for p in parts:
        g = groups.setdefault(_key(p.name, p.board, p.t, p.len, p.wid),
                              {"part": p.name, "kind": p.kind, "material": p.board, "thickness_mm": p.t, "length_mm": p.len,
                               "width_mm": p.wid, "band": p.band, "grain": p.grain, "qty": 0})
        g["qty"] += 1
    if cut_list:  # caller's own cutting list wins; kind comes from the matching parts
        rows = [{"part": r["part"], "kind": groups.get(_key(r["part"], r["material"], r["thickness_mm"], r["length_mm"], r["width_mm"]), {}).get("kind", ""),
                 "material": r["material"], "thickness_mm": r["thickness_mm"], "length_mm": r["length_mm"], "width_mm": r["width_mm"],
                 "band": r.get("band", ""), "grain": r.get("grain", "L"), "qty": r["qty"]} for r in cut_list]
    else:
        rows = sorted(groups.values(), key=lambda b: (b["material"], -b["thickness_mm"], -b["length_mm"]))
    tags = {_key(r["part"], r["material"], r["thickness_mm"], r["length_mm"], r["width_mm"]): i + 1 for i, r in enumerate(rows)}
    for r in rows:
        r["tag"] = tags[_key(r["part"], r["material"], r["thickness_mm"], r["length_mm"], r["width_mm"])]
    for p in parts:
        p.tag = tags.get(_key(p.name, p.board, p.t, p.len, p.wid), 0)
    return rows


# ------------------------------------------------------------------------------------------------ helpers
def _fmt(v):
    return str(int(round(v))) if abs(v - round(v)) < 0.05 else f"{v:.1f}"


_FONTS = {}


def _tw(s, h=FH, bold=False):
    """text width in paper mm at paper height h (no Drawing needed, used for layout fitting)."""
    from ezdxf.fonts import fonts
    k = (bold, h)
    if k not in _FONTS:
        _FONTS[k] = fonts.make_font("arialbd.ttf" if bold else "arial.ttf", h)
    return _FONTS[k].text_width(s)


def _part_table(rows):
    header = ["No.", "Part", "Kind", "Board", "T", "L x W", "Banding", "Grain", "Qty"]
    body = [[r["tag"], r["part"], r["kind"] or "-", _short(r["material"]), _fmt(r["thickness_mm"]),
             f"{_fmt(r['length_mm'])} x {_fmt(r['width_mm'])}", r["band"] or "-", r["grain"], r["qty"]] for r in rows]
    return header, body, [4, 5, 8]  # right-aligned columns


def _hw_table(hw):
    return ["Hardware item", "Qty", "Unit", "Fastener / spec (typical)"], [[h["item"], h["qty"], h["unit"], h["spec"] or "-"] for h in hw], [1]


def _colw(header, body):
    return [max([_tw(header[j], FH, True)] + [_tw(str(r[j])) for r in body]) + 3.2 for j in range(len(header))]


def _rect(x0, y0, x1, y1):
    from shapely.geometry import box
    return box(x0, y0, x1, y1)


def _iso(p):
    """true isometric from front-right-above: x -> right-down, y -> right-up, z -> up (mm)."""
    x, y, z = p
    return ((x + y) / math.sqrt(2), (-x + y + 2 * z) / math.sqrt(6))


def _explode(parts, size, mode):
    """exploded box per part (lo, hi): each kind moves out along its own axis; shelves / partitions spread in proportion.
    mode 'carcass' pulls every part but the drawer boxes; mode 'drawer' pulls a drawer box apart."""
    W, D, H = size
    E = max(110.0, 0.11 * max(W, D, H)) if mode == "carcass" else max(60.0, 0.5 * max(p.hi[1] - p.lo[1] for p in parts))
    out = []
    for p in parts:
        c = [(p.lo[i] + p.hi[i]) / 2 for i in range(3)]
        d = [0.0, 0.0, 0.0]
        k = p.kind
        if mode == "drawer":
            if k == "drawer_back":
                d[1] = E
            elif k in ("drawer_side",):
                d[0] = E * (1 if c[0] > sum((q.lo[0] + q.hi[0]) / 2 for q in parts) / len(parts) else -1)
            elif k == "drawer_bottom":
                d[2] = -E * 0.8
            else:
                d[1] = -E
        elif k == "side":
            d[0] = E * (1 if c[0] > W / 2 else -1)
        elif k == "partition":
            d[0] = 1.4 * E * (c[0] - W / 2) / (W / 2) if W else 0
        elif k == "top":
            d[2] = E * 1.1
        elif k == "bottom":
            d[2] = -E * 0.8
        elif k == "plinth":
            d[2] = -E * 1.7
        elif k == "back":
            d[1] = E * 1.3
        elif k == "shutter":
            d[1] = -E * 1.4
        elif k in ("shelf_fixed", "shelf_adj"):
            d[2] = 1.2 * E * (c[2] - H / 2) / (H / 2) if H else 0
            d[1] = -0.3 * E
        else:  # unknown kind: legs, rails, seat ...  pushed out from the piece centre in plan, lifted by height
            d[0] = 0.6 * E * (c[0] - W / 2) / (W / 2 or 1)
            d[1] = 0.6 * E * (c[1] - D / 2) / (D / 2 or 1)
            d[2] = 0.5 * E * (c[2] - H / 2) / (H / 2 or 1)
        out.append(([p.lo[i] + d[i] for i in range(3)], [p.hi[i] + d[i] for i in range(3)]))
    return out


def _paint_order(boxes):
    """nearest-first order of boxes for the front-right-above camera (separating-axis rule, centre depth breaks cycles)."""
    n, eps = len(boxes), 0.5
    cdepth = [sum((b[0][i] + b[1][i]) / 2 * s for i, s in enumerate((1, -1, 1))) for b in boxes]

    def nearer(a, b):  # a cannot be hidden by b
        A, B = boxes[a], boxes[b]
        return A[0][0] >= B[1][0] - eps or A[1][1] <= B[0][1] + eps or A[0][2] >= B[1][2] - eps
    before = [set() for _ in range(n)]
    for a in range(n):
        for b in range(n):
            if a != b and nearer(a, b) and not nearer(b, a):
                before[b].add(a)
    done, order = set(), []
    while len(order) < n:
        ready = [i for i in range(n) if i not in done and before[i] <= done]
        i = min(ready or [j for j in range(n) if j not in done], key=lambda j: -cdepth[j])
        done.add(i)
        order.append(i)
    return order


def _axo_faces(box):
    (x0, y0, z0), (x1, y1, z1) = box
    P = lambda x, y, z: _iso((x, y, z))  # noqa: E731
    return {"top": [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)],
            "front": [P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)],
            "side": [P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)]}


def _axo_extent(parts, size, mode):
    pts = [pt for lo, hi in _explode(parts, size, mode) for f in _axo_faces((lo, hi)).values() for pt in f]
    return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)


def _drawer_groups(parts):
    g = {}
    for p in parts:
        if p.kind.startswith("drawer"):
            m = re.match(r"(.*?drawer\s*\d+)", p.name, re.I)
            g.setdefault(m.group(1) if m else "drawer", []).append(p)
    return g


def _levels(parts, H, pitch):
    """z levels of the horizontal boards / drawer boxes, thinned so datum figures never touch (tops of boards)."""
    zs = {H}
    for p in parts:
        if p.kind in ("bottom", "plinth", "shelf_fixed", "shelf_adj", "top", "drawer_box_front"):
            zs.add(p.hi[2])
    out = []
    for z in sorted(zs):
        if not out or z - out[-1] >= pitch:
            out.append(z)
    if out[-1] != H:
        out[-1] = H
    return out


def _bays(parts, W, H):
    """x ranges between tall vertical boards (sides, partitions)."""
    vert = sorted((p for p in parts if p.kind in ("side", "partition") and p.hi[2] - p.lo[2] >= 0.5 * H), key=lambda p: p.lo[0])
    return [(a.hi[0], b.lo[0]) for a, b in zip(vert, vert[1:]) if b.lo[0] - a.hi[0] > 30] or [(0.0, W)]


def _leaves(parts, bay):
    """centres of the door leaves of a bay (or the bay centre when it has no doors)."""
    sh = sorted(((p.lo[0] + p.hi[0]) / 2 for p in _doors(parts) if bay[0] - 1 <= (p.lo[0] + p.hi[0]) / 2 <= bay[1] + 1))
    return sh or [(bay[0] + bay[1]) / 2]


def _section_planes(parts, fits, W, H):
    """A-A through a door leaf of the bay with the rod (else nearest the centre); B-B through a leaf of the drawer bay.
    Never on a door joint, a hinge line or a partition (asserted)."""
    bays = _bays(parts, W, H)
    rod = next((f for f in fits if f.type == "rod"), None)
    pick = [b for b in bays if rod and b[0] <= (rod.lo[0] + rod.hi[0]) / 2 <= b[1]] or [min(bays, key=lambda b: abs((b[0] + b[1]) / 2 - W / 2))]
    bayA = pick[0]
    la = _leaves(parts, bayA)
    xa = la[0]
    dr = [p for p in parts if p.kind.startswith("drawer")]
    xb = None
    zwin = None
    if dr:
        dc = sum((p.lo[0] + p.hi[0]) / 2 for p in dr if p.kind == "drawer_box_front") / max(1, sum(1 for p in dr if p.kind == "drawer_box_front"))
        bayB = next((b for b in bays if b[0] <= dc <= b[1]), bayA)
        lb = _leaves(parts, bayB)
        xb = lb[-1] if bayB == bayA and len(lb) > 1 else min(lb, key=lambda x: abs(x - dc))
        if abs(xb - xa) < 1.0:
            xb = lb[-1] if len(lb) > 1 else xa + 50
        zwin = min(H, max(p.hi[2] for p in dr) + 160)
    edges = [e for p in [*_doors(parts), *(q for q in parts if q.kind in ("partition", "side"))] for e in (p.lo[0], p.hi[0])]
    for x in (xa, xb):
        if x is not None:
            assert all(abs(x - e) > 20 for e in edges), f"section plane x={x} runs along a door joint or board edge"
    return xa, xb, zwin


# ------------------------------------------------------------------------------------------------ drawing primitives
def _hatch(d, ck, v, poly, pattern, k):
    h = d.msp.add_hatch(color=256, dxfattribs={"layer": "A-SECT-PATT"})
    h.set_pattern_fill(pattern, color=256, scale=ck.std.hatch_scale(k, d.S), angle=0)
    h.paths.add_polyline_path(v.Xs(list(poly.exterior.coords)[:-1]), is_closed=True)


def _elevation(v, items, hidden_kinds, ck):
    """items: [(part, rect, depth)] -> outlines with hidden-line removal (heavy silhouette, medium front parts, light beyond) and
    dashed hidden edges for the kinds in hidden_kinds."""
    from shapely.ops import unary_union
    sc = v.scene()
    dmin = min(i[2] for i in items)
    for p, g, dep in items:
        sc.add(g, "A-ELEV" if dep <= dmin + 1.0 else "A-SECT-BYND", depth=dep)
    sc.draw()
    sil = unary_union([i[1] for i in items])
    for poly in (sil.geoms if hasattr(sil, "geoms") else [sil]):
        v.pl(list(poly.exterior.coords)[:-1], "A-SECT-CUT", closed=True)
    for p, g, dep in items:
        if p.kind not in hidden_kinds:
            continue
        near = [q[1] for q in items if q[2] < dep - 0.5]
        if not near:
            continue
        cover = unary_union(near)
        x0, y0, x1, y1 = g.bounds
        if min(x1 - x0, y1 - y0) / v.scale < 2.0:  # thin board: one dashed centre line, not two lines touching
            from shapely.geometry import LineString
            ln = LineString([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)]) if x1 - x0 >= y1 - y0 else LineString([((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)])
        else:
            ln = g.boundary
        for pts in ck.lines_of(ln.intersection(cover.buffer(-0.6))):
            if len(pts) > 1:
                v.pl(pts, "A-SECT-FAR", linetype="HIDDEN", ltscale=0.6, lineweight=13)


def _arrow(d, tip, dirx, size):
    x, y = tip
    h = d.msp.add_hatch(color=256, dxfattribs={"layer": "A-SECT-CUT"})
    h.set_solid_fill(color=256)
    h.paths.add_polyline_path([(x, y), (x - dirx * size, y + size * 0.3), (x - dirx * size, y - size * 0.3)], is_closed=True)


def _cut_marker(d, v, xc, zlo, zhi, s, letter, avoid=()):
    """section line on the front elevation: heavy ends, view arrows pointing left (-x), letters."""
    S = d.S
    msp = d.msp
    zt = zhi + 6 * s
    while any(zt + 0.2 * s <= z <= zt + 6.4 * s for z in avoid):  # keep the letter clear of dashed hidden shelf lines
        zt += 1 * s
    for z0, z1, up in ((zhi + 1 * s, zt, 1), (zlo - 1 * s, zlo - 6 * s, -1)):
        msp.add_line(v.X((xc, z0)), v.X((xc, z1)), dxfattribs={"layer": "A-SECT-CUT"})
        a = v.X((xc, z1))
        msp.add_line(a, (a[0] - 5 * S, a[1]), dxfattribs={"layer": "A-SECT-CUT"})
        _arrow(d, (a[0] - 5 * S, a[1]), -1, 1.6 * S)
        d._t(letter, (a[0] + 2.0 * S, a[1] + (1.4 if up > 0 else -5.0) * S), 3.5, "A-ANNO-TEXT", bold=True, mask=True)
    msp.add_line(v.X((xc, zlo)), v.X((xc, zhi)), dxfattribs={"layer": "A-ANNO-CNTR", "ltscale": 0.5})


def _bubble(d, v, c, text, r_paper=2.3):
    """white disk, ring and a centred number at local point c."""
    p = v.X(c)
    r = r_paper * d.S
    h = d.msp.add_hatch(color=256, dxfattribs={"layer": "A-ANNO-SYMB"})
    h.set_solid_fill(color=256, rgb=__import__("ezdxf").colors.RGB(255, 255, 255))
    h.paths.add_edge_path().add_arc(p, r, 0, 360)
    d.msp.add_circle(p, r, dxfattribs={"layer": "A-ANNO-SYMB"})
    d._t(str(text), p, 2.3 if len(str(text)) < 3 else 1.9, "A-ANNO-TEXT", align="MC", bold=True)


def _datum(d, v, x, levels, side=-1):
    """vertical datum line with a tick and a figure at every level (cumulative height from the floor)."""
    sc = v.scale
    v.line((x, 0), (x, levels[-1]), "A-ANNO-DIMS")
    for z in [0.0] + list(levels):
        v.line((x - 1.0 * sc, z - 1.0 * sc), (x + 1.0 * sc, z + 1.0 * sc), "A-ANNO-DIMS")
        d._t(str(int(round(z))), v.X((x + side * 1.8 * sc, z)), 2.2, "A-ANNO-TEXT", align="MR" if side < 0 else "ML")


def _section(d, ck, v, parts, xc, win, size, fits, show_pins):
    """vertical section at x = xc looking towards -x: boards at true thickness, cut boards hatched, boards beyond in outline."""
    W, D, H = size
    sc = v.scene()
    cut = []
    for p in parts:
        r = _rect(p.lo[1], p.lo[2], p.hi[1], p.hi[2])
        if win is not None:
            r = r.intersection(win)
            if r.is_empty:
                continue
        if p.lo[0] < xc - 0.1 and p.hi[0] > xc + 0.1:
            sc.add(r, "A-SECT-CUT", depth=0)
            cut.append((p, r))
        elif p.hi[0] <= xc + 0.1:
            sc.add(r, "A-SECT-BYND", depth=1 + xc - p.hi[0])
    sc.draw()
    for p, r in cut:
        for poly in (r.geoms if hasattr(r, "geoms") else [r]):
            if poly.area > 1e-3 and poly.geom_type == "Polygon":
                _hatch(d, ck, v, poly, "ANSI37" if p.kind == "back" else "ANSI31", 0.15 if p.kind == "back" else 0.25)
    adj = [p for p in parts if p.kind == "shelf_adj"]
    if show_pins and adj:  # 32 mm system hole columns on the side board beyond, 37 mm from front and rear edges
        z0, z1 = min(p.lo[2] for p in adj) - 100, max(p.hi[2] for p in adj) + 100
        for y in (37.0, D - 37.0):
            v.line((y, max(z0, 0)), (y, min(z1, H)), "A-SECT-FAR", linetype="DASHDOT" if False else "CENTER", ltscale=0.4)
    for f in fits:
        if f.type == "rod" and f.lo[0] - 1 <= xc <= f.hi[0] + 1:
            cy, cz = (f.lo[1] + f.hi[1]) / 2, (f.lo[2] + f.hi[2]) / 2
            if win is not None and not win.covers(_rect(cy, cz, cy, cz)):  # a partial section (B-B) is clipped: the rod may be above it
                continue
            v.circle((cy, cz), (f.hi[2] - f.lo[2]) / 2, "A-SECT-CUT")
            v.circle((cy, cz), (f.hi[2] - f.lo[2]) / 2 * 0.55, "A-SECT-BYND")
    return cut


def _axonometric(d, v, parts, size, mode, ck):
    """exploded axonometric with hidden-line removal; one numbered bubble per schedule row, on the part or a short leader."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union
    boxes = _explode(parts, size, mode)
    order = _paint_order(boxes)
    cover = None
    sc = v.scene()
    vis = {}  # tag -> best visible polygon
    for rank, i in enumerate(order):
        faces = {k: Polygon(pts) for k, pts in _axo_faces(boxes[i]).items()}
        best = (0.0, None)
        for g in faces.values():
            vp = g if cover is None else g.difference(cover)
            if vp.area > best[0]:
                best = (vp.area, vp)
            sc.add(g, "A-ELEV" if parts[i].kind in ("shutter", "drawer_front", *FRAME) else "A-SECT-BYND", depth=rank)
        tag = parts[i].tag
        if tag and tag not in vis and best[1] is not None and best[0] > 1e-6:
            big = max(best[1].geoms, key=lambda q: q.area) if best[1].geom_type == "MultiPolygon" else best[1]
            vis[tag] = big
        elif tag and tag not in vis:
            vis[tag] = Point(_iso([(boxes[i][0][k] + boxes[i][1][k]) / 2 for k in range(3)])).buffer(1.0)  # fully hidden: leader only
        for g in faces.values():
            cover = g if cover is None else unary_union([cover, g])
    sc.draw()
    x0, y0, x1, y1 = _axo_extent(parts, size, mode)
    centre = ((x0 + x1) / 2, (y0 + y1) / 2)
    r = 2.3 * v.scale
    placed, leaders, out = [], [], []

    def ok(c, ln=None):
        if any(math.hypot(c[0] - p[0], c[1] - p[1]) < 2 * r + 0.8 * v.scale for p in placed):
            return False
        if any(l.distance(Point(c)) < r * 1.1 for l in leaders):
            return False
        return not (ln is not None and any(ln.crosses(l) or ln.distance(Point(p)) < r for l in leaders for p in placed))
    for tag in sorted(vis):
        poly = vis[tag]
        pos = None
        inner = poly.buffer(-r * 1.2) if poly.area > 4 * r * r else poly.buffer(-1e9)
        if not inner.is_empty:
            for g in (inner.geoms if hasattr(inner, "geoms") else [inner]):
                for c in (g.representative_point().coords[0], g.centroid.coords[0]):
                    if ok(c):
                        pos = (c, None)
                        break
                if pos:
                    break
        if not pos:
            anc = poly.representative_point().coords[0]
            cands = []
            for L in (6, 9, 13, 18, 26, 36):
                for k in range(16):
                    a = k * math.pi / 8
                    cands.append((anc[0] + math.cos(a) * L * v.scale, anc[1] + math.sin(a) * L * v.scale))
            cands.sort(key=lambda c: (round(math.hypot(c[0] - anc[0], c[1] - anc[1]) / v.scale / 3), -math.hypot(c[0] - centre[0], c[1] - centre[1])))
            for c in cands:
                ln = LineString([anc, c])
                if ok(c, ln) and not Point(c).buffer(r * 1.15).intersects(cover):
                    pos = (c, (anc, ln))
                    break
        if not pos:
            continue
        placed.append(pos[0])
        if pos[1]:
            leaders.append(pos[1][1])
        out.append((tag, pos))
    for tag, (c, lead) in out:
        if lead:
            anc, ln = lead
            ang = math.atan2(c[1] - anc[1], c[0] - anc[0])
            e = (c[0] - math.cos(ang) * r, c[1] - math.sin(ang) * r)
            v.line(anc, e, "A-ANNO-LDR")
            v.circle(anc, 0.45 * v.scale, "A-ANNO-LDR")
    for tag, (c, lead) in out:
        _bubble(d, v, c, tag)


def _swatch(d, ck):
    import ezdxf

    def f(m, r):
        h = d.msp.add_hatch(color=256, dxfattribs={"layer": "A-SECT-PATT"})
        pat, k = ("ANSI37", 0.15) if m == "back" else ("ANSI31", 0.25)
        h.set_pattern_fill(pat, color=256, scale=ck.std.hatch_scale(k, d.S), angle=0)
        h.paths.add_polyline_path([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], is_closed=True)
        d.msp.add_lwpolyline([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], close=True, dxfattribs={"layer": "A-SECT-CUT"})
    return f


def _draw_table(d, P, x, y, title, header, body, right):
    """table with its top-left corner at paper (x, y); returns (width, height) in paper mm."""
    cols = _colw(header, body)
    wt = sum(cols)
    d._t(title, P(x, y - 4.2), 3.5, "A-ANNO-TEXT", bold=True)
    top = y - 7
    rows = [header] + body
    msp = d.msp
    for i in range(len(rows) + 1):
        msp.add_line(P(x, top - i * RH), P(x + wt, top - i * RH), dxfattribs={"layer": "A-SCHED", "lineweight": 35 if i in (0, 1, len(rows)) else 13})
    cx = x
    for j, cw in enumerate(cols + [0]):
        msp.add_line(P(cx, top), P(cx, top - len(rows) * RH), dxfattribs={"layer": "A-SCHED", "lineweight": 35 if j in (0, len(cols)) else 13})
        cx += cw
    for i, r in enumerate(rows):
        cx = x
        for j, cell in enumerate(r):
            ry = top - (i + 1) * RH + 1.5
            if j in right:
                d._t(str(cell), P(cx + cols[j] - 1.6, ry), FH, "A-ANNO-TEXT", bold=i == 0, align="RIGHT")
            else:
                d._t(str(cell), P(cx + 1.6, ry), FH, "A-ANNO-TEXT", bold=i == 0)
            cx += cols[j]
    return wt, 7 + len(rows) * RH


def _fit_notes(parts, fits, size):
    """fitting notes computed from the model: doors, gaps, reveals, hinges, handle, plinth, drawer fronts, pins, rod."""
    W, D, H = size
    L = []
    doors = sorted(_doors(parts), key=lambda p: (round(p.lo[2]), p.lo[0]))
    if doors:
        gaps = [b.lo[0] - a.hi[0] for a, b in zip(doors, doors[1:]) if abs(a.lo[2] - b.lo[2]) < 1 and 0 < b.lo[0] - a.hi[0] < 20]
        ws = sorted({round(p.hi[0] - p.lo[0]) for p in doors})
        pl = next((p for p in parts if p.kind == "plinth"), None)
        L.append(f"DOORS: {len(doors)} leaves, width {'/'.join(map(str, ws))}, height {_fmt(doors[0].hi[2] - doors[0].lo[2])}, {doors[0].t:g} thick.")
        L.append("DOOR GAPS " + (f"{_fmt(min(gaps))}-{_fmt(max(gaps))}" if gaps else "-") + f" mm; reveal top {_fmt(H - max(p.hi[2] for p in doors))}, "
                 f"bottom {_fmt(min(p.lo[2] for p in doors))} above floor" + (f" ({_fmt(min(p.lo[2] for p in doors) - pl.hi[2])} above the plinth)." if pl else "."))
    hin = sorted((f for f in fits if f.type == "cup_hinge"), key=lambda f: (f.x, f.z))
    if hin and doors:
        d0 = min(doors, key=lambda p: abs((p.lo[0] + p.hi[0]) / 2 - hin[0].x))
        zs = sorted(f.z for f in hin if d0.lo[0] - 1 <= f.x <= d0.hi[0] + 1)
        L.append(f"HINGES: {_fmt(hin[0].d if hasattr(hin[0], 'd') else 35)} mm cups (13 deep), {len(zs)} per leaf, from door bottom "
                 + " / ".join(str(round(z - d0.lo[2])) for z in zs) + f"; top hinge {round(d0.hi[2] - zs[-1])} from door top.")  # whole mm, as dimensioned
    hd = [f for f in fits if f.type == "handle"]
    if hd and doors:
        h0 = hd[0]
        c = (h0.lo[0] + h0.hi[0]) / 2
        d0 = min(doors, key=lambda p: abs((p.lo[0] + p.hi[0]) / 2 - c))
        L.append(f"HANDLES: {getattr(h0, 'style', '') or 'bar'}, {_fmt(h0.hi[2] - h0.lo[2])} long, centre {_fmt((h0.lo[2] + h0.hi[2]) / 2)} above floor, "
                 f"{_fmt(min(abs(c - d0.lo[0]), abs(d0.hi[0] - c)))} from the nearest door edge.")
    dr = [p for p in parts if p.kind == "drawer_box_front"]
    if dr:
        L.append(f"DRAWERS: {len(dr)} boxes, front {_fmt(dr[0].hi[2] - dr[0].lo[2])} high, telescopic runners.")
    rod = next((f for f in fits if f.type == "rod"), None)
    if rod:
        L.append(f"HANGING RODS: d{_fmt(rod.hi[2] - rod.lo[2])} at {_fmt((rod.lo[2] + rod.hi[2]) / 2)} above floor.")
    pl = next((p for p in parts if p.kind == "plinth"), None)
    if pl:
        L.append(f"PLINTH: {_fmt(pl.hi[2] - pl.lo[2])} high, set back {_fmt(pl.lo[1])} from the front.")
    if any(p.kind == "shelf_adj" for p in parts):
        L.append("ADJUSTABLE SHELVES: 32 mm system holes, 37 mm from front and rear edges, 5 mm pins.")
    return L


def _wrap(text, width, h=FH):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if _tw(t, h) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + ([cur] if cur else [])


# ------------------------------------------------------------------------------------------------ layout
def _pack(blocks, aw, ah, gap=5.0):
    """first-fit-decreasing-height shelf packing: returns {key: (x, y_top)} (paper offsets from the area's top-left) or None."""
    rows = []
    for b in sorted(blocks, key=lambda b: -b["h"]):
        if b["w"] > aw or b["h"] > ah:
            return None
        for r in rows:
            if r["w"] + gap + b["w"] <= aw and b["h"] <= r["h"]:
                b["_x"] = r["w"] + gap
                r["w"] += gap + b["w"]
                r["blocks"].append(b)
                break
        else:
            rows.append({"h": b["h"], "w": b["w"], "blocks": [b]})
            b["_x"] = 0.0
    if sum(r["h"] for r in rows) + gap * (len(rows) - 1) > ah:
        return None
    y, out = 0.0, {}
    for r in rows:
        for b in r["blocks"]:
            out[b["key"]] = (b["_x"], y, r["h"])
        y += r["h"] + gap
    return out


def _tt(title):
    """paper width a view title needs (bubble + bold 5 mm text + margin)"""
    return 12.5 + _tw(title, 5.0, True) + 6


def _blocks(c, s, ss, ssb, a_c, a_d, k):
    W, D, H = c.size
    w, d, h = W / s, D / s, H / s
    bl = [{"key": "pf", "w": max(26 + w + 4, 14 + _tt("FRONT ELEVATION")), "h": BOT + h + GAP + d + 21},
          {"key": "side", "w": max(2 + d + 22, _tt("SIDE VIEW")), "h": BOT + h + 8},
          {"key": "secA", "w": max(26 + D / ss + 14, _tt("SECTION A-A")), "h": BOT + H / ss + 8}]
    if c.xb is not None:
        bl.append({"key": "secB", "w": max(26 + D / ssb + 14, _tt("SECTION B-B")), "h": BOT + c.zwin / ssb + 12})
    bl.append({"key": "det", "w": 126, "h": 66 + 48 + 8})
    ex = c.ext_c
    bl.append({"key": "expC", "w": max((ex[2] - ex[0]) / a_c + 14, _tt("CARCASS EXPLODED")), "h": (ex[3] - ex[1]) / a_c + 24})
    if c.ext_d:
        ed = c.ext_d
        bl.append({"key": "expD", "w": max((ed[2] - ed[0]) / a_d + 14, _tt("DRAWER 1 EXPLODED")), "h": (ed[3] - ed[1]) / a_d + 24})
    bl.append({"key": "keys", "w": 76, "h": 58})
    if c.fit_lines:
        bl.append({"key": "fit", "w": 118, "h": 12 + 4.4 * c.fit_nlines})
    n = len(c.pb)
    per = -(-n // k)
    for i in range(k):
        bl.append({"key": f"pt{i}", "w": c.ptab_w, "h": 7 + RH * (1 + len(c.pb[i * per:(i + 1) * per])) + 3})
    bl.append({"key": "hw", "w": c.htab_w, "h": 7 + RH * (1 + len(c.hb)) + 3})
    return bl


HALF = {50: 25, 25: 10, 20: 10, 10: 5}   # section scale options: the elevation scale, or a standard larger one


def choose_layout(c, ck, trace=None):
    """smallest sheet (A3 < A2 < A1) that packs every block at an elevation scale <= 1:20, largest scale first; sections go one
    standard step larger than the elevations (1:10 for 1:20) when that still packs."""
    fallback = None
    for sheet in SHEET_ORDER:
        SW, SH = ck.drawing.SHEETS[sheet]
        aw, ah = SW - 10 - 82 - 20 - 2, SH - 20 - 3
        for s in SCALES:
            for ssx in ((HALF[s], s) if s in HALF else (s,)):
                ssb = HALF.get(ssx, ssx)
                for a_c in [a for a in AXO_SCALES if a >= s][:3]:
                    for a_d in dict.fromkeys((HALF.get(a_c, a_c), a_c)):
                        for k in (1, 2, 3, 4):
                            pk = _pack(_blocks(c, s, ssx, ssb, a_c, a_d, k), aw, ah)
                            if trace is not None:
                                trace.append((sheet, s, ssx, a_c, a_d, k, bool(pk)))
                            if pk:
                                lay = {"sheet": sheet, "s": s, "ss": ssx, "ssb": ssb, "a_c": a_c, "a_d": a_d, "k": k, "pos": pk, "aw": aw, "ah": ah}
                                if s <= 20:
                                    return lay
                                fallback = fallback or lay
    if fallback:
        return fallback
    raise ValueError(f"piece {c.size} does not fit an A1 shop sheet at 1:50")


# ------------------------------------------------------------------------------------------------ build
def build(data, out_dir, name=None, sheet_no="SH-01", plot=True):
    """Draw, save, plot and QC one shop sheet. Returns {dxf, dwg, pdf, png, sheet, scale, rows, qc}."""
    ck = _ck()
    pc, parts, hw, fits = _norm(data)
    rows = part_rows(parts, data.get("cut_list"))
    size = (pc["W"], pc["D"], pc["H"])
    W, D, H = size
    ph, pb, pright = _part_table(rows)
    hh, hb, hright = _hw_table(hw)
    xa_, xb_, zwin = _section_planes(parts, fits, W, H)
    carcass = [p for p in parts if not p.kind.startswith("drawer")] or parts
    dg = _drawer_groups(parts)
    dparts = dg[sorted(dg)[0]] if dg else []
    fit_lines = _fit_notes(parts, fits, size)
    c = SimpleNamespace(size=size, pb=pb, hb=hb, xb=xb_, zwin=zwin, fit_lines=fit_lines,
                        ptab_w=sum(_colw(ph, pb)), htab_w=sum(_colw(hh, hb)),
                        ext_c=_axo_extent(carcass, size, "carcass"), ext_d=_axo_extent(dparts, size, "drawer") if dparts else None)
    c.fit_nlines = sum(len(_wrap(t, 112)) for t in fit_lines)
    lay = choose_layout(c, ck)
    s, ss, ssb, a_c, a_d, k, sheet = lay["s"], lay["ss"], lay["ssb"], lay["a_c"], lay["a_d"], lay["k"], lay["sheet"]
    d = ck.drawing.Drawing("furniture", sheet, s)
    S = d.S
    for lt in ("HIDDEN", "CENTER"):
        pass
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name or f"{pc['template'] or pc['name']}_{int(W)}x{int(D)}x{int(H)}").strip("_")
    today = datetime.date.today().isoformat()
    P = d.frame(0, 0, {
        "project": pc["name"], "drawing": "SHOP DRAWING\n" + (pc.get("template") or "casework"),
        "scale": f"1:{s} elevations\n1:{ss} sections, 1:5 detail\n1:{a_c} exploded", "units": "mm", "date": today,
        "number": sheet_no, "rev": "A", "status": "FOR REVIEW\nDrawn: ARCHITECT AI   Checked: -",
        "revisions": [("A", "First issue for review", today)],
        "notes": [f"All dimensions in mm. Overall {_fmt(W)} W x {_fmt(D)} D x {_fmt(H)} H. Tolerance +/- 1 mm on board sizes and positions unless noted.",
                  "Boards: " + (pc.get("material") or "per part schedule") + (f". Door style: {ds.get('value') if isinstance(ds := pc['door_style'], dict) else ds}." if pc.get("door_style") else "."),
                  "Finish and grain: pre-laminated boards, grain along the board length (L); door grain runs vertically and is matched across leaves.",
                  "Edge banding per schedule: L1 L2 along the length, W1 W2 along the width (key on this sheet); 2 mm PVC on exposed edges, "
                  "0.8 mm on hidden edges. Schedule sizes are finished sizes: cut size = finished size less the band on each banded edge.",
                  f"Section A-A at x = {_fmt(xa_)}" + (f", B-B at x = {_fmt(xb_)}" if xb_ is not None else "") + "; neither runs on a door joint. Dashed lines are hidden edges.",
                  "Numbers in circles are part numbers of the schedule."]}, strip=82)
    xa, xb, ya, yb = 20.0, lay["aw"] + 20.0, 10.0, d.H - 10.0
    top = yb - 3
    rects = {}

    def org(key):
        x, y, rh = lay["pos"][key]
        return xa + 1 + x, top - y - rh, rh        # block bottom-left (paper) and the row height

    def box(key, ox, oy, w_, h_):
        rects[key] = (ox, oy, ox + w_, oy + h_)

    bsize = {b["key"]: b for b in _blocks(c, s, ss, ssb, a_c, a_d, k)}
    w, dd, h = W / s, D / s, H / s
    title = lambda v, ox, oy, num, ttl, sc_txt, wp=None: v.title(P(ox, oy + 8), num, ttl, sheet_no, sc_txt, width_paper=wp)  # noqa: E731
    # tidy shorthand
    shutters = _doors(parts)
    levels_main = _levels(parts, H, 4.0 * ss)

    # ---- plan + front elevation ------------------------------------------------------------------
    ox, oy, _ = org("pf")
    box("pf", ox, oy, bsize["pf"]["w"], bsize["pf"]["h"])
    xA, yf = ox + 26, oy + BOT
    ypl = yf + h + GAP
    vp = d.view("plan", P(xA, ypl), s)
    _elevation(vp, [(p, _rect(p.lo[0], p.lo[1], p.hi[0], p.hi[1]), H - p.hi[2]) for p in parts], HIDDEN_PLAN, ck)
    vp.dim((0, D), (W, D), (0, D + 8 * s))
    vp.dim((0, 0), (0, D), (-8 * s, 0), angle=90)
    dr_ = _doors(parts)
    if dr_:
        t_ = max(p.hi[1] - p.lo[1] for p in dr_)
        vp.dim((W, 0), (W, t_), (W + 7 * s, 0), angle=90)
    bk = [p for p in parts if p.kind == "back"]
    if bk:
        vp.dim((W, min(p.lo[1] for p in bk)), (W, max(p.hi[1] for p in bk)), (W + 7 * s, 0), angle=90)
    vf = d.view("front", P(xA, yf), s)
    _elevation(vf, [(p, _rect(p.lo[0], p.lo[2], p.hi[0], p.hi[2]), p.lo[1]) for p in parts], HIDDEN_FRONT, ck)
    gx = [e for p in shutters for e in (p.lo[0], p.hi[0])]
    # door widths (one dimension per leaf) and bays / overall below the elevation
    for p in sorted(shutters, key=lambda p: p.lo[0]):
        if abs(p.lo[2] - shutters[0].lo[2]) < 1:
            vf.dim((p.lo[0], 0), (p.hi[0], 0), (p.lo[0], -15 * s))
    bays = _bays(parts, W, H)
    pcs = [0.0, W] + [(p.lo[0] + p.hi[0]) / 2 for p in parts if p.kind == "partition"]
    pcs = sorted(set(round(v_, 1) for v_ in pcs))
    for a_, b_ in zip(pcs, pcs[1:]):
        vf.dim((a_, 0), (b_, 0), (a_, -22 * s))
    vf.dim((0, 0), (W, 0), (0, -29 * s))
    # left: hinge positions of the first door leaf from its bottom / top, overall height
    hin = sorted((f for f in fits if f.type == "cup_hinge"), key=lambda f: (f.x, f.z))
    if hin and shutters:
        d0 = min(shutters, key=lambda p: abs((p.lo[0] + p.hi[0]) / 2 - hin[0].x))
        zs = sorted(f.z for f in hin if d0.lo[0] - 1 <= f.x <= d0.hi[0] + 1)
        ys = [d0.lo[2]] + zs + [d0.hi[2]]
        for a_, b_ in zip(ys, ys[1:]):
            vf.dim((d0.lo[0], a_), (d0.lo[0], b_), (-10 * s, a_), angle=90)
        pl_ = next((p for p in parts if p.kind == "plinth"), None)
        if pl_:
            vf.dim((d0.lo[0], 0), (d0.lo[0], d0.lo[2]), (-10 * s, 0), angle=90)
        for f in hin:
            vf.circle((f.x, f.z), getattr(f, "d", 35.0) / 2, "A-SECT-FAR", linetype="HIDDEN", ltscale=0.5, lineweight=13)
    vf.dim((0, 0), (0, H), (-18 * s, 0), angle=90)
    ds_ = sorted(shutters, key=lambda p: (round(p.lo[2]), p.lo[0]))
    gp = next(((a, b) for a, b in zip(ds_, ds_[1:]) if abs(a.lo[2] - b.lo[2]) < 1 and 0 < b.lo[0] - a.hi[0] < 20), None)
    if gp:  # door gap: figure beside the first joint
        d._t(f"GAP {_fmt(gp[1].lo[0] - gp[0].hi[0])}", vf.X((gp[1].lo[0] + 3 * s, H + 3 * s)), 2.2, "A-ANNO-TEXT", mask=True)  # above the top: frame doors have rails there
    for f in fits:  # handles: outline on the door face
        if f.type == "handle":
            vf.pl([(f.lo[0], f.lo[2]), (f.hi[0], f.lo[2]), (f.hi[0], f.hi[2]), (f.lo[0], f.hi[2])], "A-SECT-BYND", closed=True)
    for p in shutters:  # tag bubble and grain arrow on every door leaf
        cx = (p.lo[0] + p.hi[0]) / 2
        _bubble(d, vf, (cx, p.lo[2] + 0.72 * (p.hi[2] - p.lo[2])), p.tag)
        if p.grain != "-":
            z0 = p.lo[2] + 0.22 * (p.hi[2] - p.lo[2])
            ln = 14 * s
            vf.line((cx, z0 - ln / 2), (cx, z0 + ln / 2), "A-ANNO-SYMB")
            for sg in (1, -1):
                vf.line((cx, z0 + sg * ln / 2), (cx - 1.1 * s, z0 + sg * (ln / 2 - 2.5 * s)), "A-ANNO-SYMB")
                vf.line((cx, z0 + sg * ln / 2), (cx + 1.1 * s, z0 + sg * (ln / 2 - 2.5 * s)), "A-ANNO-SYMB")
    _cut_marker(d, vf, xa_, 0, H, s, "A")
    if xb_ is not None:
        _cut_marker(d, vf, xb_, 0, zwin, s, "B", [(p.lo[2] + p.hi[2]) / 2 for p in parts if p.kind in HIDDEN_FRONT])
    title(vf, xA - 12, oy, "1", "FRONT ELEVATION", f"1:{s}", max(w, 40))
    vf.title(P(xA - 12, ypl - 8), "4", "PLAN", sheet_no, f"1:{s}", width_paper=max(w, 40))

    # ---- side view ---------------------------------------------------------------------------------
    ox, oy, _ = org("side")
    box("side", ox, oy, bsize["side"]["w"], bsize["side"]["h"])
    xB = ox + 2
    vs = d.view("side", P(xB, oy + BOT), s)
    _elevation(vs, [(p, _rect(p.lo[1], p.lo[2], p.hi[1], p.hi[2]), W - p.hi[0]) for p in parts], set(), ck)
    vs.dim((0, 0), (D, 0), (0, -12 * s))
    vs.dim((D, 0), (D, H), (D + 9 * s, 0), angle=90)
    title(vs, xB - 2, oy, "2", "SIDE VIEW", f"1:{s}", max(dd, 30))

    # ---- sections ----------------------------------------------------------------------------------
    sw = D / ss
    ox, oy, _ = org("secA")
    box("secA", ox, oy, bsize["secA"]["w"], bsize["secA"]["h"])
    xC = ox + 26
    vc = d.view("secA", P(xC, oy + BOT), ss)
    _section(d, ck, vc, parts, xa_, None, size, fits, True)
    vc.dim((0, 0), (D, 0), (0, -12 * ss))
    vc.dim((0, 0), (0, H), (-21 * ss, 0), angle=90)
    _datum(d, vc, -5 * ss, levels_main, side=-1)
    # detail circle at the rear bottom corner
    bt = next((p for p in parts if p.kind == "bottom"), None)
    zc = (bt.hi[2] if bt else 100.0)
    rc = 150.0
    vc.callout((D - 90, zc), rc, "6", sheet_no, (D + 9 * ss, zc + 12 * ss))
    title(vc, xC - 2, oy, "3", "SECTION A-A", f"1:{ss}", max(sw, 40))
    rod = next((f for f in fits if f.type == "rod" and f.lo[0] - 1 <= xa_ <= f.hi[0] + 1), None)
    if rod:
        rx, rz = (rod.lo[1] + rod.hi[1]) / 2 + 4 * ss, (rod.lo[2] + rod.hi[2]) / 2
        d._t(f"ROD d{_fmt(min(rod.hi[1] - rod.lo[1], rod.hi[2] - rod.lo[2]))}", vc.X((rx, rz + 0.5 * ss)), 2.2, "A-ANNO-TEXT")
        d._t(f"{_fmt(rz)} AFF", vc.X((rx, rz - 3.2 * ss)), 2.2, "A-ANNO-TEXT")
    if xb_ is not None:
        ox, oy, _ = org("secB")
        box("secB", ox, oy, bsize["secB"]["w"], bsize["secB"]["h"])
        xD = ox + 26
        vb = d.view("secB", P(xD, oy + BOT), ssb)
        win = _rect(-1, -1, D + 1, zwin)
        _section(d, ck, vb, parts, xb_, win, size, fits, False)
        vb.break_line((-D * 0.02, zwin), (D * 1.02, zwin)) if False else vb.pl([(-D * 0.03, zwin + 2 * ssb), (D * 1.03, zwin + 2 * ssb)], "A-SECT-FAR", linetype="CENTER", ltscale=0.4)
        vb.dim((0, 0), (D, 0), (0, -12 * ssb))
        vb.dim((0, 0), (0, zwin), (-21 * ssb, 0), angle=90)
        _datum(d, vb, -5 * ssb, [z for z in _levels(parts, H, 4.0 * ssb) if z <= zwin], side=-1)
        title(vb, xD - 2, oy, "7", "SECTION B-B", f"1:{ssb}", max(D / ssb, 40))

    # ---- detail 1:5: rear bottom corner of the carcass -----------------------------------------------
    ox, oy, _ = org("det")
    box("det", ox, oy, bsize["det"]["w"], bsize["det"]["h"])
    xE = ox + 28
    wy0, wz0 = D - 300, max(0.0, zc - 160)
    vd = d.view("det", P(xE - wy0 / 5, oy + 48 - wz0 / 5), 5)
    win = _rect(wy0, wz0, D + 10, wz0 + 330)
    _detail(d, ck, vd, parts, xa_, win, hw)
    title(vd, xE - 8, oy, "6", "JOINT AND BACK PANEL", "1:5", 70)
    bk = next((p for p in parts if p.kind == "back"), SimpleNamespace(t=8.0))
    for i, line_ in enumerate(_wrap(f"Back {_fmt(bk.t)} mm captured between the sides, behind top and bottom (they stop {_fmt(bk.t)} short of the rear edge); "
                                    "screwed at 150 c/c to top, bottom, partitions and fixed shelves. Carcass joints: cam-lock + 8 x 30 dowel.", 104, 2.2)):
        d._t(line_, P(xE - 8, oy + 28 - i * 3.6), 2.2, "A-ANNO-TEXT") if i < 3 else None

    # ---- exploded views ------------------------------------------------------------------------------
    def explode_block(key, plist, mode, a, num, ttl):
        ox, oy, _ = org(key)
        bs = bsize[key]
        box(key, ox, oy, bs["w"], bs["h"])
        ex = _axo_extent(plist, size, mode)
        v = d.view(key, P(ox + 7 - ex[0] / a, oy + 4 - ex[1] / a), a)
        _axonometric(d, v, plist, size, mode, ck)
        title(v, ox + 2, oy + bs["h"] - 18, num, ttl, f"1:{a}", 60)
    explode_block("expC", carcass, "carcass", a_c, "5", "CARCASS EXPLODED")
    if dparts:
        explode_block("expD", dparts, "drawer", a_d, "8", "DRAWER 1 EXPLODED")

    # ---- banding + grain key -------------------------------------------------------------------------
    ox, oy, _ = org("keys")
    box("keys", ox, oy, 76, 58)
    kx, ky = ox + 14, oy + 14
    msp = d.msp
    msp.add_lwpolyline([P(kx, ky), P(kx + 44, ky), P(kx + 44, ky + 28), P(kx, ky + 28)], close=True, dxfattribs={"layer": "A-SECT-CUT"})
    d._t("L1", P(kx + 22, ky + 30), 2.5, "A-ANNO-TEXT", align="CENTER", bold=True)
    d._t("L2", P(kx + 22, ky - 4.5), 2.5, "A-ANNO-TEXT", align="CENTER", bold=True)
    d._t("W1", P(kx - 2, ky + 13), 2.5, "A-ANNO-TEXT", align="RIGHT", bold=True)
    d._t("W2", P(kx + 46, ky + 13), 2.5, "A-ANNO-TEXT", bold=True)
    msp.add_line(P(kx + 6, ky + 14), P(kx + 38, ky + 14), dxfattribs={"layer": "A-ANNO-SYMB"})
    for sg, ex_ in ((1, kx + 38), (-1, kx + 6)):
        msp.add_line(P(ex_, ky + 14), P(ex_ - sg * 2.5, ky + 15.2), dxfattribs={"layer": "A-ANNO-SYMB"})
        msp.add_line(P(ex_, ky + 14), P(ex_ - sg * 2.5, ky + 12.8), dxfattribs={"layer": "A-ANNO-SYMB"})
    d._t("GRAIN (L)", P(kx + 22, ky + 16), 2.2, "A-ANNO-TEXT", align="CENTER")
    d._t("BANDING + GRAIN KEY", P(ox + 2, oy + 52), 3.0, "A-ANNO-TEXT", bold=True)
    d._t("L = length edge, W = width edge; length = longer side", P(ox + 2, oy + 4), 2.0, "A-ANNO-TEXT")

    # ---- fitting notes ---------------------------------------------------------------------------------
    if fit_lines:
        ox, oy, _ = org("fit")
        bs = bsize["fit"]
        box("fit", ox, oy, bs["w"], bs["h"])
        y = oy + bs["h"] - 5
        d._t("FITTING NOTES", P(ox + 1, y), 3.0, "A-ANNO-TEXT", bold=True)
        y -= 6
        for t in fit_lines:
            for j, ln in enumerate(_wrap(t, 112)):
                d._t(ln, P(ox + 1 + (0 if j == 0 else 3), y), FH, "A-ANNO-TEXT")
                y -= 4.4

    # ---- tables ----------------------------------------------------------------------------------------
    per = -(-len(pb) // k)
    for i in range(k):
        ox, oy, _ = org(f"pt{i}")
        bs = bsize[f"pt{i}"]
        box(f"pt{i}", ox, oy, bs["w"], bs["h"])
        _draw_table(d, P, ox, oy + bs["h"], "PART SCHEDULE" + (f" ({i + 1}/{k})" if k > 1 else ""), ph, pb[i * per:(i + 1) * per], pright)
    ox, oy, _ = org("hw")
    box("hw", ox, oy, bsize["hw"]["w"], bsize["hw"]["h"])
    _draw_table(d, P, ox, oy + bsize["hw"]["h"], "HARDWARE SCHEDULE", hh, hb, hright)
    d.legend([("ply", "Cut board (section)"), ("back", "Cut back panel (section)"), ("line:A-SECT-FAR", "Hidden edge")], _swatch(d, ck))
    os.makedirs(out_dir, exist_ok=True)
    dxf = os.path.join(out_dir, slug + ".dxf")
    d.save(dxf)
    try:
        os.remove(os.path.join(out_dir, "_sheet.json"))
    except OSError:
        pass
    res = {"dxf": dxf, "sheet": sheet, "scale": s, "section_scale": ss, "axo_scale": a_c, "rows": rows, "dwg": None, "pdf": None, "png": None,
           "section_planes": {"A": xa_, "B": xb_}}
    res["qc"] = _qc(d, ck, dxf, rects, xa, lay)
    if plot:
        _plot(res, d, ck, dxf)
    return res


def _detail(d, ck, v, parts, xc, win, hw):
    """1:5 detail: the section at x = xc clipped to the rear bottom corner, with board thicknesses dimensioned."""
    sc = v.scene()
    cut = []
    for p in parts:
        r = _rect(p.lo[1], p.lo[2], p.hi[1], p.hi[2]).intersection(win)
        if r.is_empty or r.area < 1e-3:
            continue
        if p.lo[0] < xc - 0.1 and p.hi[0] > xc + 0.1:
            sc.add(r, "A-SECT-CUT", depth=0)
            cut.append((p, r))
        elif p.hi[0] <= xc + 0.1:
            sc.add(r, "A-SECT-BYND", depth=1 + xc - p.hi[0])
    sc.draw()
    for p, r in cut:
        for poly in (r.geoms if hasattr(r, "geoms") else [r]):
            if poly.area > 1e-3 and poly.geom_type == "Polygon":
                _hatch(d, ck, v, poly, "ANSI37" if p.kind == "back" else "ANSI31", 0.15 if p.kind == "back" else 0.25)
    x0, z0, x1, z1 = win.bounds
    bt = next((p for p in cut if p[0].kind == "bottom"), None)
    bk = next((p for p in cut if p[0].kind == "back"), None)
    sc5 = v.scale
    if bt:
        b = bt[0]
        v.dim((x0, b.lo[2]), (x0, b.hi[2]), (x0 - 8 * sc5, b.lo[2]), angle=90)
    if bk:
        b = bk[0]
        v.dim((b.lo[1], b.lo[2]), (b.hi[1], b.lo[2]), (b.lo[1], b.lo[2] - 8 * sc5), angle=0)
    for p, r in cut:
        if p.kind in ("plinth", "bottom"):
            c = r.representative_point().coords[0]
            v.label(c, f"{p.name}, {_fmt(p.t)} thk", side="R")
    if bk:
        v.label(bk[1].representative_point().coords[0], f"{bk[0].name}, {_fmt(bk[0].t)} thk", side="R")
    v.place_labels(x0 - 6 * sc5, x1 + 8 * sc5, z0 + 5 * sc5, z1 - 3 * sc5, gap_paper=5.0)


def _qc(d, ck, dxf, rects, xa, lay):
    """cadkit QC (text overlaps, text outside the frame, small text, leaders, empty hatches ...) + own view-overlap and border checks."""
    rep = ck.qc.run(dxf, d.S, d.draw_area)
    over = []
    keys = list(rects)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            A, B = rects[a], rects[b]
            if min(A[2], B[2]) - max(A[0], B[0]) > 0.5 and min(A[3], B[3]) - max(A[1], B[1]) > 0.5:
                over.append(f"{a} x {b}")
    out = [k for k, r in rects.items() if r[0] < xa - 1 or r[2] > xa + lay["aw"] + 2 or r[1] < 9 or r[3] > d.H - 10]
    issues = list(rep.get("issues", []))
    return {"cadkit": {"score_technical": rep.get("score_technical"), "counts": rep.get("counts"), "issues": issues},
            "view_overlaps": over, "out_of_border": out, "audit_errors": [], "pass": not (issues or over or out)}


def _rasterise(pdf, png, dpi=150):
    """PDF -> PNG with pymupdf; the engine's Python may have none, so fall back to cadkit's own venv."""
    try:
        import pymupdf
        pymupdf.open(pdf)[0].get_pixmap(dpi=dpi).save(png)
        return
    except ImportError:
        pass
    import subprocess
    py = os.path.join(CADKIT, ".venv", "Scripts", "python.exe")
    subprocess.run([py, "-c", "import sys,pymupdf;pymupdf.open(sys.argv[1])[0].get_pixmap(dpi=int(sys.argv[3])).save(sys.argv[2])", pdf, png, str(dpi)],
                   check=True, capture_output=True, timeout=120)


def _plot(res, d, ck, dxf):
    """AutoCAD Core Console (windowless): audit + DWG + true-scale PDF, then PNG. Without AutoCAD: matplotlib PNG, no PDF."""
    base = os.path.splitext(dxf)[0]
    png = base + "_preview.png"
    x0, y0 = getattr(d, "_x0", 0), getattr(d, "_y0", 0)
    for attempt in range(2):  # Core Console fails now and then (a busy or slow start): one retry before the fallback
        try:
            r = ck.output.dwg_and_pdf(dxf, d.sheet, d.S, [x0, y0, x0 + d.W * d.S, y0 + d.H * d.S])
            break
        except Exception as e:  # noqa: BLE001
            r, err = None, e
    try:
        if r is None:
            raise err
        res["dwg"], res["pdf"] = r["dwg"], r["pdf"]
        res["qc"]["audit_errors"] = r["audit_errors"]
        if r["pdf"]:
            _rasterise(r["pdf"], png)
            res["png"] = png if os.path.exists(png) else None
            if any(r["audit_errors"]):
                res["qc"]["pass"] = False
    except Exception as e:  # noqa: BLE001  AutoCAD missing or failed: keep the DXF, preview through matplotlib
        res["qc"]["plot_error"] = str(e)[:200]
    for junk in (base + ".bak",):  # AutoCAD's backup of the DXF it plotted
        if os.path.exists(junk):
            os.remove(junk)
    if not res["png"]:
        try:
            import matplotlib
        except ImportError:  # no plotter at all: the DXF stays, the sheet is not passed without a plot
            res["qc"]["pass"] = False
            res["qc"]["plot_error"] = (res["qc"].get("plot_error", "") + "; no PNG: matplotlib missing").lstrip("; ")
            return
        import ezdxf
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from ezdxf.addons.drawing import Frontend, RenderContext
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        doc = ezdxf.readfile(dxf)
        fig = plt.figure(figsize=(d.W / 25.4 * 1.5, d.H / 25.4 * 1.5))
        ax = fig.add_axes([0, 0, 1, 1])
        Frontend(RenderContext(doc), MatplotlibBackend(ax)).draw_layout(doc.modelspace())
        fig.savefig(png, dpi=150)
        plt.close(fig)
        res["png"] = png


def shop_sheet(data, out_dir, name=None, sheet_no="SH-01", plot=True):
    """data: the dict above, or {"template": ..., "params": {...}} to generate the piece headless first."""
    if "parts" not in data and data.get("template"):
        from .catalog import generate
        data = from_generated(generate(data["template"], data.get("params")))
    return build(data, out_dir, name, sheet_no, plot)
