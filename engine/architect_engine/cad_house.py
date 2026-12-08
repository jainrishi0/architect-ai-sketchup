"""Milestone H (first cut): a whole house from a CAD plan imported by SketchUp's own DWG/DXF importer.

Input: the intake dump written by the SketchUp harness (edges with layer and block path, block inserts with world
bounds and rotation, wall-hatch faces) and a drawing profile (which plan is which storey, which block means what).
Output: builder operations (walls, openings, slabs, finishes, stairs, furniture, styling, lights) and a report of
what was recognised and what was not.

Geometry rules (stated, nothing guessed beyond them):
- Walls are the wall hatch of each storey: SketchUp imports it as triangles; their union is extruded to the wall height
  (exact outline, diagonal walls included).
- An opening is a gap between two wall ends that face each other: two short, antiparallel, equal boundary edges (the
  wall thickness) on one line, 450-3500 mm apart, with no wall between them.
- A door is an opening with door-layer lines or a door-handle block beside it; an opening in the outer wall without
  one is a window; an interior one is an open passage.
- With every opening closed, the outer loop of the wall union is the building outline and each inner loop is a room.
"""

import collections
import math
import re

from .furniture import fixtures as FX
from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES


# ---- 2D helpers -----------------------------------------------------------------------------------------------
def _area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2


def _inside_tri(p, t):
    def s(a, b, c):
        return (a[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (a[1] - c[1])
    d1, d2, d3 = s(p, t[0], t[1]), s(p, t[1], t[2]), s(p, t[2], t[0])
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


def inside(p, poly):
    """Point in polygon (even-odd)."""
    c, n = False, len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def _clip(poly, keep):
    """Sutherland-Hodgman clip against a half-plane keep(p) -> signed distance (>= 0 kept)."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i - 1], poly[i]
        da, db = keep(a), keep(b)
        if db >= 0:
            if da < 0:
                t = da / (da - db)
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            out.append(b)
        elif da >= 0:
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out


def _simplify(loop):
    """Drop collinear vertices."""
    out = []
    n = len(loop)
    for i in range(n):
        a, b, c = loop[i - 1], loop[i], loop[(i + 1) % n]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-3 * (math.dist(a, b) + math.dist(b, c)):
            out.append(b)
    return out


# ---- AI2a: ceilings for any room outline ----------------------------------------------------------------------------
def _offset(poly, d):
    """The polygon moved inward by d (mitred corners), or None when that is not a valid room outline any more (an edge
    reversed or the outline crosses itself): the caller then reports the room instead of drawing a broken ceiling."""
    n = len(poly)
    ccw = _area(poly) > 0
    lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = math.dist(a, b)
        if L < 1e-6:
            return None
        nx, ny = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L) if ccw else ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)  # inward normal
        lines.append(((a[0] + nx * d, a[1] + ny * d), (b[0] - a[0], b[1] - a[1])))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:  # collinear neighbours: the shared vertex just moves inward
            out.append(p2)
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    for i in range(n):  # every edge keeps its direction
        a0, b0 = poly[i], poly[(i + 1) % n]
        a1, b1 = out[i], out[(i + 1) % n]
        if (b1[0] - a1[0]) * (b0[0] - a0[0]) + (b1[1] - a1[1]) * (b0[1] - a0[1]) <= 0:
            return None
    if (_area(out) > 0) != ccw or abs(_area(out)) < 1e4 or _self_crossing(out):
        return None
    return out


def _self_crossing(poly):
    n = len(poly)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = poly[j], poly[(j + 1) % n]
            if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
                return True
    return False


def _orthogonal(poly, tol=3.0):  # drawings and stated openings carry 1-2 mm jitter; 3 mm (0.07 deg over 2.4 m) still rejects any real skew
    return all(abs(poly[i][0] - poly[i - 1][0]) < tol or abs(poly[i][1] - poly[i - 1][1]) < tol for i in range(len(poly)))


def _boards(poly, holes, z0, z1):
    """An orthogonal region minus rectangular holes as few boxes as practical (grid cells merged into strips, equal
    strips merged across rows). Each box becomes its own part: boxes touching inside one SketchUp group would merge."""
    xs = sorted({round(p[0], 2) for p in poly} | {round(v, 2) for h in holes for v in (h[0], h[2])})
    ys = sorted({round(p[1], 2) for p in poly} | {round(v, 2) for h in holes for v in (h[1], h[3])})
    rows = []
    for j in range(len(ys) - 1):
        cy = (ys[j] + ys[j + 1]) / 2
        runs, start = [], None
        for i in range(len(xs) - 1):
            cx = (xs[i] + xs[i + 1]) / 2
            on = inside((cx, cy), poly) and not any(h[0] < cx < h[2] and h[1] < cy < h[3] for h in holes)
            if on and start is None:
                start = xs[i]
            if not on and start is not None:
                runs.append((start, xs[i]))
                start = None
        if start is not None:
            runs.append((start, xs[-1]))
        rows.append((ys[j], ys[j + 1], runs))
    out, open_ = [], {}
    for y0, y1, runs in rows:
        nxt = {}
        for r in runs:
            nxt[r] = (open_.pop(r)[0], y1) if r in open_ else (y0, y1)
        out += [(r[0], a, r[1], b) for r, (a, b) in open_.items()]
        open_ = nxt
    out += [(r[0], a, r[1], b) for r, (a, b) in open_.items()]
    return [g.box(x0, y0, z0, x1, y1, z1) for x0, y0, x1, y1 in sorted(out)]


def _band(outer, inner, z0, z1):
    """Ring between two offset outlines of the same polygon as one mitred trapezoid prism per edge (closed solids)."""
    n = len(outer)
    return [slab([outer[i], outer[(i + 1) % n], inner[(i + 1) % n], inner[i]], z0, z1) for i in range(n)]


def _light_points(poly, margin, step=1500):
    """Downlight grid (<= step apart): points inside the outline and at least the margin from every wall (exact for any
    shape). Narrow rooms (corridors) step the margin down to 450 / 300 mm, with one centred row across a span under
    600 mm; a room too small even for that gets one light at its centre. Returns (points, note or None)."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    n = len(poly)

    def clear(q, m):
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0.0, min(1.0, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1.0)))
            if math.dist(q, (a[0] + dx * t, a[1] + dy * t)) < m - 1:
                return False
        return True

    def axis(lo, hi):
        span = hi - lo
        k = 1 if span < 600 else math.ceil(span / step) + 1
        return [lo + span * (i / (k - 1)) if k > 1 else (lo + hi) / 2 for i in range(k)]
    for m in sorted({margin, min(margin, 450), min(margin, 300)}, reverse=True):
        pts = [(x, y) for x in axis(min(xs) + m, max(xs) - m) for y in axis(min(ys) + m, max(ys) - m)]
        keep = [q for q in pts if inside(q, poly) and clear(q, m)]
        if keep:
            return keep, (None if m == margin else f"light grid {m} mm from the walls (narrow room)")
    mid = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    return ([mid] if inside(mid, poly) else []), "one centre light: room too small for the light grid"


# P1 lighting design: target maintained illuminance per room type (lux; SP 72 / EN 12464-1 residential practice),
# a 10 W LED downlight of 850 lm, utilisation factor 0.5 (light-coloured room), maintenance factor 0.8
LUX = {"kitchen": 300, "study": 200, "bathroom": 200, "living": 150, "dining": 150, "bedroom": 100, "hall": 100, "landing": 100, "room": 150,
       "wardrobe": 200, "theatre": 50, "utility": 200, "pantry": 150}  # dressing needs colour-true light; a theatre is dimmed
DL_LUMENS, UF, MF = 850, 0.5, 0.8
COVE_SHARE = 0.5  # downlights still needed under a lit cove: the cove carries half the ambient light (KNOWLEDGE_BASE: how many lights)

# Plaster (owner, 2026-11-09: walls are built "+ plaster"): internal cement plaster on every room face, external render
PLASTER_IN, PLASTER_EXT = 12, 18  # mm: 12 mm internal (incl. putty / paint), 18 mm external sand-faced render

RAFT_INSET, RAFT_DROP, RAFT_THICK = 900, 170, 50  # island ceiling: off the walls, underside below the soffit, thickness
CENTRE_DROP = 100  # raised centre / false ceiling board underside below the slab soffit: room for an 80 mm downlight body


# ---- walls, openings, loops -------------------------------------------------------------------------------------
def triangles(dump, component, dx=0.0):
    out = []
    for f in dump["wall_faces"]:
        if f["path"].split("/")[-1].rsplit("#", 1)[0] != component:  # path parts are "<block name>#<insert id>"
            continue
        for loop in f["loops"]:
            pts = [(round(p[0] + dx, 2), round(p[1], 2)) for p in loop]
            if len(pts) == 3 and abs(_area(pts)) >= 1:
                out.append(pts if _area(pts) > 0 else pts[::-1])
    return _split_t_junctions(out)


def _split_t_junctions(tris):
    """Hatch pieces that touch along a line where only one has a vertex leave a T-junction; split the triangle whose
    edge carries that vertex, so shared edges match exactly (the union then has no false inner boundary)."""
    verts = {p for t in tris for p in t}
    todo, out = list(tris), []
    budget = 50 * len(tris) + 1000  # a vertex that sits within the tolerance of a sliver's edge could split it forever
    while todo:
        t = todo.pop()
        budget -= 1
        if budget < 0:
            out.append(t)
            continue
        for i in range(3):
            a, b, c = t[i], t[(i + 1) % 3], t[(i + 2) % 3]
            L = math.dist(a, b)
            p = next((v for v in verts if v not in t and math.dist(a, v) > 0.05 and math.dist(v, b) > 0.05
                      and abs(math.dist(a, v) + math.dist(v, b) - L) < 0.05), None)
            if p:
                todo += [s for s in ([a, p, c], [p, b, c]) if abs(_area(s)) >= 0.01]  # no zero-area slivers
                break
        else:
            out.append(t)
    return out


def boundary(tris):
    """Directed boundary edges of the union (direction of the counter-clockwise polygon they belong to)."""
    seen = collections.Counter(frozenset((t[i], t[(i + 1) % len(t)])) for t in tris for i in range(len(t)))
    return [(t[i], t[(i + 1) % len(t)]) for t in tris for i in range(len(t)) if seen[frozenset((t[i], t[(i + 1) % len(t)]))] == 1]


def loops(edges):
    nxt = collections.defaultdict(list)
    for a, b in edges:
        nxt[a].append(b)
    out, used = [], set()
    for a, b in edges:
        if (a, b) in used:
            continue
        loop, cur, prev = [a], b, a
        used.add((a, b))
        while cur != a and len(loop) < 100000:
            loop.append(cur)
            cands = [c for c in nxt[cur] if (cur, c) not in used]
            if not cands:
                break
            prev, cur = cur, cands[0]
            used.add((prev, cur))
        if cur == a and len(loop) >= 3:
            out.append(loop)
    return out


def in_wall(p, tris):
    return any(_inside_tri(p, t) for t in tris)


def openings(tris, gap=(450, 3500), thick=(80, 700)):
    ends = [(a, b, math.dist(a, b)) for a, b in boundary(tris) if thick[0] <= math.dist(a, b) <= thick[1]]
    found, used = [], set()
    for i, (a, b, L) in enumerate(ends):
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (u[1], -u[0])  # right of a->b: away from the wall material, into the gap
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        best = None
        for j, (c, d, L2) in enumerate(ends):
            if j == i or abs(L2 - L) > 5:
                continue
            m2 = ((c[0] + d[0]) / 2, (c[1] + d[1]) / 2)
            v = (m2[0] - m[0], m2[1] - m[1])
            along, side = v[0] * n[0] + v[1] * n[1], v[0] * u[0] + v[1] * u[1]
            u2 = ((d[0] - c[0]) / L2, (d[1] - c[1]) / L2)
            if abs(side) > 5 or not gap[0] <= along <= gap[1] or abs(u[0] * u2[0] + u[1] * u2[1] + 1) > 0.01:
                continue
            if any(in_wall((m[0] + n[0] * along * f, m[1] + n[1] * along * f), tris) for f in (0.25, 0.5, 0.75)):
                continue
            if best is None or along < best[0]:
                best = (along, j, c, d)
        if best and frozenset((i, best[1])) not in used:
            used.add(frozenset((i, best[1])))
            found.append({"a": a, "b": b, "c": best[2], "d": best[3], "dir": n, "u": u, "width": round(best[0], 1),
                          "thickness": round(L, 1), "centre": [round(m[0] + n[0] * best[0] / 2, 1), round(m[1] + n[1] * best[0] / 2, 1)]})
    return found


def _gap_quad(o):
    q = [o["a"], o["b"], o["c"], o["d"]]
    return q if _area(q) > 0 else q[::-1]


def standardise_walls(tris, std):
    """The project's wall standard applied to the drawn wall hatch (owner, 2026-11-09: exterior 9" = 230 mm, interior
    6" = 150 mm, plaster extra). Exterior walls keep their ROOM-side face (rooms stay as drawn) and become `exterior_mm`
    thick, the extra drawn thickness coming off the outside; interior partitions drawn thinner than `keep_above_mm`
    become `interior_mm` about their centreline; thicker interior walls (shafts, structure) stay as drawn. Openings are
    cut back through the new walls. Returns the new hatch as triangles (the rest of the pipeline is unchanged)."""
    import shapely
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    ext_t, int_t, keep = std.get("exterior_mm", 230), std.get("interior_mm", 150), std.get("keep_above_mm", 200)
    U = unary_union([Polygon(t) for t in tris if abs(_area(t)) > 1e-6]).buffer(0)
    ops_ = openings(tris)
    gaps = [Polygon(_gap_quad(o)) for o in ops_]
    closed = unary_union([U] + gaps).buffer(0)
    parts = [closed] if closed.geom_type == "Polygon" else sorted(closed.geoms, key=lambda p_: -p_.area)
    out = []
    for part in parts:
        outline = Polygon(part.exterior)
        walls, cols = wall_segments([[tuple(p) for p in t.exterior.coords[:3]] for t in shapely.constrained_delaunay_triangles(part).geoms])
        pieces = [unary_union([Polygon(t) for t in w]).buffer(0) for w in walls + cols]
        on_edge = lambda pc: pc.boundary.intersection(outline.exterior.buffer(2)).length > 50  # noqa: E731
        ext = [pc for pc in pieces if on_edge(pc)]
        # exterior walls: trim the OUTER slice so each is ext_t thick from its room-side face; rooms, shafts, thick inner
        # walls and doorways are never touched (only material beyond ext_t from the inside is removed)
        tks = sorted(round((pc.length - math.sqrt(max(pc.length ** 2 - 16 * pc.area, 0.0))) / 4) for pc in ext)
        d_mode = max(0.0, (tks[len(tks) // 2] if tks else ext_t) - ext_t)  # typical excess, for corner / junction pieces
        ring = outline.difference(outline.buffer(-d_mode, join_style=2, mitre_limit=10)) if d_mode > 1 else None
        new = []
        for pc in ext:
            t = (pc.length - math.sqrt(max(pc.length ** 2 - 16 * pc.area, 0.0))) / 4
            box = pc.minimum_rotated_rectangle
            if pc.area > 0.9 * box.area and t > ext_t + 1:  # a straight strip: its outer face moves in by its own excess
                cut = pc.intersection(outline.difference(outline.buffer(-(t - ext_t), join_style=2, mitre_limit=10)))
                new.append(pc.difference(cut))
            elif ring is not None and t > ext_t + 1:
                new.append(pc.difference(ring))
            else:
                new.append(pc)
        band = unary_union(new)
        for pc in pieces:
            if on_edge(pc):
                continue
            t = (pc.length - math.sqrt(max(pc.length ** 2 - 16 * pc.area, 0.0))) / 4
            if t < keep:  # a partition (straight or a junction piece): thickened evenly to the standard on both faces
                grow = round((int_t - round(t / 5) * 5) / 2)  # drawn thickness to the nearest 5 mm: every face lands on a whole mm
                new.append(pc.buffer(grow, join_style=2, mitre_limit=5) if grow > 0 else pc)
            else:
                new.append(pc)  # shafts, structure and thick interior walls as drawn
        body = unary_union(new).buffer(0)
        # openings in the exterior walls: cut back through the new band, exactly as deep as the drawn wall (interior
        # openings keep their gaps: partitions are thickened across, never along)
        for o in ops_:  # every opening keeps its drawn width: exterior ones through the band, interior ones through the partition
            mid, uu, t0 = o["centre"], o["u"], o["thickness"]
            reach = t0 / 2 + 2 if Polygon(_gap_quad(o)).intersection(band).area >= 1 else max(t0, int_t) / 2 + 40  # covers thickened ends
            dvec = o["dir"]
            hw = o["width"] / 2
            cut = Polygon([(mid[0] + dvec[0] * s1 * hw + uu[0] * s2 * reach, mid[1] + dvec[1] * s1 * hw + uu[1] * s2 * reach)
                           for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            body = body.difference(cut)
        body = shapely.set_precision(body.buffer(0), 1.0)  # whole millimetres: faces of different pieces line up exactly
        body = body.simplify(0.5, preserve_topology=True)  # collinear vertices out: an end face stays ONE edge
        for pg in ([body] if body.geom_type == "Polygon" else [g_ for g_ in body.geoms if g_.geom_type == "Polygon"]):
            for t in shapely.constrained_delaunay_triangles(pg).geoms:
                tri = [tuple(p) for p in t.exterior.coords[:3]]
                out.append(tri if _area(tri) > 0 else tri[::-1])
    return out


def _union_loops(pieces):
    """(outline, rooms) of the union of wall triangles and closing quads, by shapely: outline counter-clockwise, rooms
    clockwise (as boundary() gives them); None when the union is not one piece."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    polys = [Polygon(p) for p in pieces if len(p) >= 3 and abs(_area(p)) > 1e-6]
    u = unary_union([q if q.is_valid else q.buffer(0) for q in polys])
    if u.geom_type == "MultiPolygon":
        u = max(u.geoms, key=lambda q: q.area)
    if u.geom_type != "Polygon":
        return None
    u = orient(u, 1.0)
    outline = _simplify([tuple(c) for c in u.exterior.coords[:-1]])
    rooms = [_simplify([tuple(c) for c in r.coords[:-1]]) for r in u.interiors]
    return outline, [r for r in rooms if len(r) >= 3 and abs(_area(r)) > 1e6]


def storey(dump, component, dx, door_points, std=None):
    """Walls, openings (classified), building outline and room loops of one storey."""
    tris = triangles(dump, component, dx)
    ops = openings(tris)
    given = dump.get("openings", {}).get(component)  # I1: openings the plan states (Coohom holes) win over detection;
    if given:  # detected gaps no stated opening covers (open passages, which Coohom has no hole type for) stay
        ops = [{**o, **{k: tuple(o[k]) for k in ("a", "b", "c", "d", "dir", "u")}} for o in given] + ([] if dump.get("openings_complete") else
                                                               [o for o in ops if all(math.dist(o["centre"], g["centre"]) > max(o["width"], g["width"]) / 2
                                                                                      for g in given)])
    closed = tris + [q for o in ops for q in (_gap_quad(o)[:3], [_gap_quad(o)[0]] + _gap_quad(o)[2:])]
    lps = [_simplify(lp) for lp in loops(boundary(closed))]
    lps = [lp for lp in lps if len(lp) >= 3]
    outline = max(lps, key=lambda lp: abs(_area(lp)))
    rooms = [lp for lp in lps if lp is not outline and abs(_area(lp)) > 1e6]
    # boundary() cancels only identical triangle edges: a closing quad against a wall end that a junction vertex splits
    # leaves stray edges and the room never closes (the planner's plans: living, dining, kitchen lost). The union of the
    # same pieces finds every room; it is used when it finds more, so plans that already close keep their exact loops.
    alt = _union_loops(closed)
    if alt and len(alt[1]) > len(rooms):
        outline, rooms = alt
    for o in ops:
        mid, u, t = o["centre"], o["u"], o["thickness"]
        probe = [(mid[0] + u[0] * s * (t / 2 + 300), mid[1] + u[1] * s * (t / 2 + 300)) for s in (-1, 1)]
        out = [not inside(p, outline) for p in probe]
        o["detached"] = all(out)  # outside on both sides: a gap between detached hatch pieces (a garden wall), not in the house
        o["exterior"] = any(out) and not all(out)
        o["inside_sign"] = (1 if out[0] else -1) if o["exterior"] else 0  # interior is towards +u (1) or -u (-1)
        near = [p for p in door_points if abs((p[0] - mid[0]) * o["dir"][0] + (p[1] - mid[1]) * o["dir"][1]) <= o["width"] / 2 + 60
                and abs((p[0] - mid[0]) * u[0] + (p[1] - mid[1]) * u[1]) <= t / 2 + o["width"] + 50]
        o["kind"] = "door" if near and o["width"] <= 1800 else "window" if o["exterior"] else "passage"  # double doors to 1800 mm
        if near:  # the door leaf swings to the side where the door-layer lines are
            o["swing_sign"] = 1 if sum((p[0] - mid[0]) * u[0] + (p[1] - mid[1]) * u[1] for p in near) > 0 else -1
    ops = [o for o in ops if not o["detached"]]
    from shapely.geometry import Polygon as _P
    rooms = [r for r in rooms if inside(tuple(_P(r).representative_point().coords[0]), outline)]  # loops outside the house are not rooms
    if std:  # the project wall standard: detection above stays on the drawing; solids, openings and rooms follow the new walls
        tris, outline, rooms = _apply_standard(tris, ops, outline, rooms, std)
    return {"triangles": tris, "openings": ops, "outline": outline, "rooms": rooms}


def _apply_standard(tris, ops, outline, rooms, std):
    """Rebuild the walls to the wall standard and carry the drawing's openings, rooms and outline over to them.
    Each opening's end faces are re-measured on the new walls (an exterior wall keeps its room-side face, a partition
    grows evenly), so frames, lintels, sills and reveals are built to the real thickness."""
    import shapely
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    new = standardise_walls(tris, std)
    body = unary_union([Polygon(t) for t in new if abs(_area(t)) > 1e-6]).buffer(0.5)

    def clip(a, b):  # the end face a-b on the new walls (extended 60 mm: partitions grow up to 15 mm a side)
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        seg = LineString([(a[0] - u[0] * 60, a[1] - u[1] * 60), (b[0] + u[0] * 60, b[1] + u[1] * 60)]).intersection(body)
        if seg.is_empty:
            return a, b
        parts = [seg] if seg.geom_type == "LineString" else [g_ for g_ in getattr(seg, "geoms", []) if g_.geom_type == "LineString"]
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        best = min(parts, key=lambda g_: g_.distance(LineString([a, b]).interpolate(0.5, normalized=True)))
        c = list(best.coords)
        p0, p1 = (c[0], c[-1]) if math.dist(c[0], a) <= math.dist(c[-1], a) else (c[-1], c[0])
        return (round(p0[0], 2), round(p0[1], 2)), (round(p1[0], 2), round(p1[1], 2))
    keep = std.get("keep_above_mm", 200)
    ring = Polygon(outline).exterior.buffer(5)
    changed = []  # openings re-measured on the new walls: rooms are trimmed by these (passage zones in thick walls stay)
    for o in ops:
        if o["thickness"] >= keep and not Polygon(_gap_quad(o)).buffer(0).intersects(ring):
            continue  # an opening in a thick interior wall: that wall is kept as drawn, and so is the opening
        a, b = clip(tuple(o["a"]), tuple(o["b"]))
        t = math.dist(a, b)
        if t < 40:
            continue
        w, n = o["width"], o["dir"]  # the far face parallel to the near one: lintel, sill and frame stay true boxes
        c, d = (b[0] + n[0] * w, b[1] + n[1] * w), (a[0] + n[0] * w, a[1] + n[1] * w)
        o["a"], o["b"], o["c"], o["d"] = list(a), list(b), list(c), list(d)
        o["u"] = [(b[0] - a[0]) / t, (b[1] - a[1]) / t]
        o["thickness"] = round(t, 1)
        changed.append(Polygon(_gap_quad(o)).buffer(0))
        o["centre"] = [round((a[0] + b[0] + c[0] + d[0]) / 4, 1), round((a[1] + b[1] + c[1] + d[1]) / 4, 1)]
    walls_poly = unary_union([Polygon(t) for t in new if abs(_area(t)) > 1e-6]).buffer(0)
    gaps = unary_union([Polygon(_gap_quad(o)).buffer(0) for o in ops]).buffer(0)
    fp = unary_union([walls_poly, gaps]).buffer(0)
    fp = max(fp.geoms, key=lambda g_: g_.area) if fp.geom_type == "MultiPolygon" else fp
    new_outline = [tuple(p) for p in fp.exterior.coords[:-1]]
    new_rooms = []
    for r in rooms:  # each drawn room trimmed to the new wall faces (its largest remaining piece)
        rp = shapely.set_precision(Polygon(r).difference(walls_poly).difference(unary_union(changed) if changed else Polygon()).buffer(0), 1.0)
        rp = max(rp.geoms, key=lambda g_: g_.area) if rp.geom_type == "MultiPolygon" else rp
        if rp.area > 1e6:
            new_rooms.append([tuple(p) for p in rp.simplify(3).exterior.coords[:-1]])  # 3 mm: slivers from the trim out
    return new, (new_outline if _area(new_outline) else outline), new_rooms


# ---- Q2: the wall union split into wall elements ------------------------------------------------------------------
def wall_segments(tris, thick=(60, 700), min_len=100):
    """The storey's wall hatch as separate walls: each pair of opposite, parallel faces 60-700 mm apart (any angle)
    bounds one wall strip; junction squares and wall ends join the neighbour they share most edge with. Returns a list
    of triangle lists (one per wall), longest first, and the corner squares as RCC columns (Q3). Exact: walls + columns
    must equal the hatch (0.1 % area), else the whole hatch is returned as one wall and no columns, so a plan this cannot
    split is never distorted. Returns (walls, columns)."""
    import shapely
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    P = unary_union([Polygon(t) for t in tris if abs(_area(t)) > 1e-6]).buffer(0)
    whole = [tris], []
    if P.is_empty:
        return whole
    rings = [P] if P.geom_type == "Polygon" else list(P.geoms)
    edges = []
    for poly in rings:
        for ring in [poly.exterior, *poly.interiors]:
            c = list(ring.coords)
            edges += [(c[i], c[i + 1]) for i in range(len(c) - 1) if math.dist(c[i], c[i + 1]) >= min_len]
    strips = []
    for i, (a, b) in enumerate(edges):
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        for c, d in edges[i + 1:]:
            M = math.dist(c, d)
            v = ((d[0] - c[0]) / M, (d[1] - c[1]) / M)
            if u[0] * v[0] + u[1] * v[1] > -0.9995:  # opposite faces of one wall run antiparallel
                continue
            off = [(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in (c, d)]
            if abs(off[0] - off[1]) > 2 or not thick[0] <= abs(off[0]) <= thick[1]:
                continue
            ts = sorted((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] for p in (c, d))
            t0, t1 = max(0.0, ts[0]), min(L, ts[1])
            if t1 - t0 < min_len:
                continue
            h = off[0]
            q = [(a[0] + u[0] * t, a[1] + u[1] * t) for t in (t0, t1)]
            rect = Polygon([q[0], q[1], (q[1][0] + n[0] * h, q[1][1] + n[1] * h), (q[0][0] + n[0] * h, q[0][1] + n[1] * h)])
            if rect.difference(P).area < 0.01 * rect.area:  # the strip is wall, not a room between two walls
                strips.append((t1 - t0, abs(h), rect))
    # longest run first; a thinner pair wins over a thicker one of the same length (the real wall, not a junction)
    strips.sort(key=lambda s: (-round(s[0]), s[1]))
    segs, taken = [], None
    for _, _, rect in strips:
        piece = rect if taken is None else rect.difference(taken)
        if piece.area > 0.2 * rect.area:
            seg_ = piece.intersection(P)
            if seg_.geom_type == "GeometryCollection":  # lines / points from touching edges: keep the area
                seg_ = unary_union([g_ for g_ in seg_.geoms if g_.geom_type in ("Polygon", "MultiPolygon")])
            if seg_.is_empty:
                continue
            segs.append(seg_)
            taken = piece if taken is None else unary_union([taken, piece])
    if not segs:
        return whole
    rest = P.difference(unary_union(segs))
    columns = []
    for r in ([] if rest.is_empty else [rest] if rest.geom_type == "Polygon" else [g_ for g_ in rest.geoms if g_.geom_type == "Polygon"]):
        if r.area < 1:
            continue
        share = [s.boundary.intersection(r.boundary).length for s in segs]
        if max(share) <= 0:
            if r.area >= 5000:
                return whole  # an island of wall touching no strip: keep the hatch whole
            # a sliver (a mitre at an angled or faceted wall bend) goes to the nearest wall it joins into one piece;
            # one touching nothing but a point is dropped (well inside the 0.1 % area check below)
            for k in sorted(range(len(segs)), key=lambda i: segs[i].distance(r)):
                un = unary_union([segs[k], r]).buffer(0)
                if un.geom_type == "Polygon":
                    segs[k] = un
                    break
            continue
        # Q3: a corner square (walls meeting on two sides, near-square, no wider than a wall) is an RCC column
        box = r.minimum_rotated_rectangle
        c = list(box.exterior.coords)
        a_, b_ = sorted((math.dist(c[0], c[1]), math.dist(c[1], c[2])))
        if sum(x > thick[0] / 2 for x in share) >= 2 and b_ <= thick[1] and b_ <= 1.6 * a_ and box.area - r.area < 0.02 * box.area:
            columns.append(r)
            continue
        k = share.index(max(share))
        segs[k] = unary_union([segs[k], r]).buffer(0)
    # a wall runs on through a T junction: touching pieces whose union is still one straight strip become one wall
    merged = True
    while merged:
        merged = False
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                if segs[i].boundary.intersection(segs[j].boundary).length < thick[0]:
                    continue
                un = unary_union([segs[i], segs[j]]).buffer(0)
                box = un.minimum_rotated_rectangle
                c = list(box.exterior.coords)
                short = min(math.dist(c[0], c[1]), math.dist(c[1], c[2]))
                if un.geom_type == "Polygon" and box.area - un.area < 0.002 * box.area and short <= thick[1]:
                    segs[i] = un
                    del segs[j]
                    merged = True
                    break
            if merged:
                break
    out = []
    for s in segs + columns:
        if s.geom_type != "Polygon" or not s.is_valid:
            return whole
        tri = shapely.constrained_delaunay_triangles(s)
        tl = [[tuple(p) for p in t.exterior.coords[:3]] for t in tri.geoms]
        out.append([t if _area(t) > 0 else t[::-1] for t in tl])  # prism() needs counter-clockwise triangles
    if abs(sum(s.area for s in segs + columns) - P.area) > 0.001 * P.area:
        return whole
    return out[:len(segs)], out[len(segs):]


# ---- Q7: ceiling framing and access panels --------------------------------------------------------------------------
CEIL_SECTION, CEIL_SECTION_H, CEIL_PITCH = 80, 26, 457  # GI ceiling section 80 x 26 at 457 c/c (typical gypsum system)
INTER, INTER_H, INTER_PITCH = 45, 15, 1220  # GI intermediate channel 45 x 15 at 1220 c/c, on top, the other way
LIGHT_CLEAR = 60  # framing stops this far from a downlight cut-out (housing + clips)


def _framing(board, lights, z, hatch=None):
    """GI framing on top of a gypsum board ceiling (polygon `board`, top face at z): ceiling sections along x, then
    intermediate channels along y on top of them, each cut back clear of every downlight and the access hatch.
    Returns (meshes of the sections, meshes of the channels, total length in m)."""
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union

    P_ = Polygon(board).buffer(-20)  # 20 mm in from the wall line (perimeter channel zone)
    if P_.is_empty:
        return [], [], 0.0
    keep_out = [box(p[0] - 38 - LIGHT_CLEAR, p[1] - 38 - LIGHT_CLEAR, p[0] + 38 + LIGHT_CLEAR, p[1] + 38 + LIGHT_CLEAR) for p in lights]
    if hatch:
        keep_out.append(box(hatch[0] - 30, hatch[1] - 30, hatch[2] + 30, hatch[3] + 30))
    free = P_.difference(unary_union(keep_out)) if keep_out else P_
    x0, y0, x1, y1 = P_.bounds
    out, length = ([], []), 0.0
    for idx, (w, h, pitch, along_x, z0) in enumerate(((CEIL_SECTION, CEIL_SECTION_H, CEIL_PITCH, True, z),
                                                      (INTER, INTER_H, INTER_PITCH, False, z + CEIL_SECTION_H))):
        span0, span1 = (y0, y1) if along_x else (x0, x1)
        n = max(1, int((span1 - span0) // pitch) + 1)
        start = (span0 + span1) / 2 - (n - 1) * pitch / 2
        for k in range(n):
            c = start + k * pitch
            strip = box(x0, c - w / 2, x1, c + w / 2) if along_x else box(c - w / 2, y0, c + w / 2, y1)
            piece = strip.intersection(free)
            for pg in ([piece] if piece.geom_type == "Polygon" else list(getattr(piece, "geoms", []))):
                if pg.geom_type != "Polygon" or pg.area < w * 100:  # stubs under 100 mm are not fitted
                    continue
                out[idx].append(slab(list(pg.exterior.coords)[:-1], z0, z0 + h))
                bx = pg.bounds
                length += (bx[2] - bx[0]) if along_x else (bx[3] - bx[1])
    return out[0], out[1], round(length / 1000, 2)


def _hatch_spot(board, lights, size=600):
    """Where a size x size access hatch fits on the board, as far from every light as possible (None if nowhere)."""
    from shapely.geometry import Polygon, box

    P_ = Polygon(board).buffer(-150)
    if P_.is_empty:
        return None
    x0, y0, x1, y1 = P_.bounds
    best, score = None, -1.0
    for i in range(9):
        for j in range(9):
            cx, cy = x0 + (x1 - x0) * (i + 0.5) / 9, y0 + (y1 - y0) * (j + 0.5) / 9
            h = box(cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2)
            if not P_.contains(h):
                continue
            d = min((math.dist((cx, cy), p) for p in lights), default=1e9)
            if d > score:
                best, score = (cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2), d
    return best if best and score >= size / 2 + 38 + LIGHT_CLEAR else None


# ---- Q8: stair ----------------------------------------------------------------------------------------------------
TREAD, NOSING, WAIST, STRING_T, RAIL, BAL, BAL_GAP = 30, 25, 150, 30, 50, 18, 100
HANDRAIL_H, GUARD_H = 900, 1000  # above the nosing line / the floor: typical values; check the local building code


def _rail(p, q, size=RAIL):
    """Square handrail between two 3D points (centre of its top face), vertical end cuts."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1.0
    sx, sy = -dy / L * size / 2, dx / L * size / 2  # horizontal, across the rail

    def sec(c):
        return [(c[0] - sx, c[1] - sy, c[2] - size), (c[0] + sx, c[1] + sy, c[2] - size), (c[0] + sx, c[1] + sy, c[2]), (c[0] - sx, c[1] - sy, c[2])]
    return _loft(sec(p), sec(q))


def _balusters(p, q, z_foot, size=BAL, gap=BAL_GAP):
    """Square balusters under the rail p -> q, clear gap <= `gap`; z_foot(t) = foot level at fraction t along the run."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    n = max(1, math.ceil((L - gap - size) / (size + gap)) + 1)  # centres <= size + gap apart, ends gap / 2 from each end
    out = []
    for i in range(n):
        t = (gap / 2 + size / 2 + i * (L - gap - size) / max(n - 1, 1)) / L if n > 1 else 0.5
        x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
        top = p[2] + (q[2] - p[2]) * t - RAIL
        out.append(g.box(x - size / 2, y - size / 2, z_foot(t), x + size / 2, y + size / 2, top))
    return out


def _stair(sx0, sy0, sx1, sy1, land_y, going, rise_total, fin, upper_tris):
    """U dogleg: RCC waist flights (white risers), oak treads with nosing, half landing, closed strings on the well side,
    a continuous handrail (flight 1, round the landing, flight 2) on balusters, and a guard on the open edges of the
    upper-floor well. Levels are finished levels (floor finish `fin` on both floors). Returns (tree, report)."""
    n = max(1, int(round((land_y - sy0) / going)))
    G = (land_y - sy0) / n  # exact fit: flight 2 arrives at the well edge
    risers = 2 * (n + 1)
    r = rise_total / risers
    xm = (sx0 + sx1) / 2
    L = fin + (n + 1) * r  # landing finished level
    slope = r / G
    cos_t = G / math.hypot(G, r)
    white, oak = FINISHES["paint_warm_white"], FINISHES["oak"]
    kids = []

    def flight(name, y0, d, x0, x1, z0, side_x):
        """n treads from y0 in direction d (+1 / -1) between x0 and x1, base finished level z0; the last riser reaches
        z0 + (n + 1) r. side_x: x of the well-side string's outer face."""
        Y = lambda s: y0 + d * s
        zb = lambda s: z0 + s * slope - WAIST / cos_t - TREAD  # soffit, parallel to the pitch
        s_floor = (WAIST / cos_t + TREAD) / slope  # where the soffit meets the base level
        prof = [(Y(0), z0)]
        for k in range(n):
            prof += [(Y(k * G), z0 + (k + 1) * r - TREAD), (Y((k + 1) * G), z0 + (k + 1) * r - TREAD)]
        prof += [(Y(n * G), zb(n * G)), (Y(s_floor), z0)]
        struct = g.translate(g.extrude(prof, x1 - x0, "YZ"), x0, 0, 0)
        out = [P.node(f"{name} structure", [(struct, False)], role="structure", material=white)]
        for k in range(n):
            ya, yb = sorted((Y(k * G - NOSING), Y((k + 1) * G)))
            out.append(P.node("Tread", [(g.box(x0, ya, z0 + (k + 1) * r - TREAD, x1, yb, z0 + (k + 1) * r), False)], role="tread", material=oak))
        # closed string on the well side: from the soffit to 60 above the nosing line, full flight length
        nl = lambda s: z0 + r + s * slope  # nosing line
        sx_a, sx_b = sorted((side_x, side_x - STRING_T if side_x > x0 else side_x + STRING_T))
        sp = [(Y(-NOSING), z0), (Y(-NOSING), nl(-NOSING) + 60), (Y(n * G), nl(n * G) + 60), (Y(n * G), zb(n * G)), (Y(s_floor), z0)]
        out.append(P.node("String", [(g.translate(g.extrude(sp, sx_b - sx_a, "YZ"), sx_a, 0, 0), False)], role="string", material=oak))
        cx = (sx_a + sx_b) / 2
        a, b = (cx, Y(-NOSING), nl(-NOSING) + HANDRAIL_H), (cx, Y(n * G), nl(n * G) + HANDRAIL_H)
        return out, a, b, (lambda t: nl(-NOSING + t * (n * G + NOSING)) + 60)

    f1, a1, b1, foot1 = flight("Flight 1", sy0, 1, xm + 50 + STRING_T, sx1, fin, xm + 50)
    f2, a2, b2, foot2 = flight("Flight 2", land_y, -1, sx0, xm - 50 - STRING_T, L, xm - 50)
    kids += f1 + f2
    # landing: RCC slab under an oak finish (nosing on the flight-1 edge), the strings' gap closed by the slab
    kids.append(P.node("Landing", [(g.box(sx0, land_y, L - TREAD - 200, sx1, sy1, L - TREAD), False)], role="structure", material=white))
    kids.append(P.node("Landing finish", [(g.box(sx0, land_y, L - TREAD, sx1, sy1, L), False)], role="tread", material=oak))
    kids.append(P.node("Landing nosing", [(g.box(xm + 50 + STRING_T, land_y - NOSING, L - TREAD, sx1, land_y, L), False)], role="tread", material=oak))
    # one continuous handrail: up flight 1, along the landing one going, across the well, back to flight 2
    turn = land_y + G
    p1, p2 = (a1[0], b1[1], L + HANDRAIL_H), (a1[0], turn, L + HANDRAIL_H)
    p3 = (a2[0], turn, L + HANDRAIL_H)
    rail_pts = [a1, p1, p2, p3, b2]
    rails = [_rail(a1, p1), _rail(p1, p2), _rail(p2, p3), _rail(p3, b2)]
    bals = _balusters(a1, p1, foot1) + _balusters(p1, p2, lambda t: L) + _balusters(p2, p3, lambda t: L)
    # flight 2 rail starts one going back over the landing: balusters on the landing part, then on the string
    yl = land_y
    frac = (p3[1] - yl) / (p3[1] - b2[1])
    mid = (p3[0], yl, p3[2] + (b2[2] - p3[2]) * frac)
    bals += _balusters(p3, mid, lambda t: L) + _balusters(mid, b2, lambda t: foot2((t * n * G + NOSING) / (n * G + NOSING)))
    kids += [P.node("Handrail", [(m, False)], role="handrail", material=oak) for m in rails]  # one group per segment: joints touch
    kids += [P.node("Baluster", [(m, False)], role="baluster", material=FINISHES["black_metal"]) for m in bals]
    # guard round the open edges of the upper-floor well (an edge against a wall needs none; flight 2 arrives on the west half)
    top = rise_total + fin
    guards, glen = [], 0.0
    edges = [((xm - 50, sy0 - 40), (sx1 - 40, sy0 - 40), (0, -1)), ((sx1 + 40, sy0), (sx1 + 40, sy1 + 40), (1, 0)),
             ((sx1, sy1 + 40), (sx0, sy1 + 40), (0, 1)), ((sx0 - 40, sy1 + 40), (sx0 - 40, sy0), (-1, 0))]  # the well is the whole stair (AI7-M6)
    for a, b, o in edges:
        mid_pt = ((a[0] + b[0]) / 2 + o[0] * 160, (a[1] + b[1]) / 2 + o[1] * 160)
        if upper_tris and in_wall(mid_pt, upper_tris):
            continue
        ga, gb = (a[0], a[1], top + GUARD_H), (b[0], b[1], top + GUARD_H)
        guards.append(_rail(ga, gb))
        kids += [P.node("Guard baluster", [(m, False)], role="baluster", material=FINISHES["black_metal"]) for m in _balusters(ga, gb, lambda t: top)]
        glen += math.dist(a, b)
    if guards:
        kids += [P.node("Guard rail", [(m, False)], role="handrail", material=oak) for m in guards]
    blondel = 2 * r + G
    info = {"risers": risers, "riser_mm": round(r), "going_mm": round(G), "landing_mm": round(sy1 - land_y), "handrail_mm": HANDRAIL_H,
            "guard_mm": GUARD_H, "guard_m": round(glen / 1000, 2), "rail_points": [[round(v, 1) for v in q] for q in rail_pts],
            "checks": {"riser <= 190": r <= 190, "going >= 250": G >= 250, "550 <= 2R + G <= 700": 550 <= blondel <= 700}}
    return P.node("Staircase", children=kids, role="stair",
                  bom=[{"type": "item", "item": f"Oak tread {TREAD} mm with {NOSING} mm nosing", "qty": 2 * n, "basis": "modelled"},
                       {"type": "item", "item": f"Handrail {RAIL} x {RAIL} mm oak, continuous", "qty": round(sum(math.dist(rail_pts[i][:2], rail_pts[i + 1][:2]) for i in range(4)) / 1000, 2),
                        "unit": "m", "basis": "modelled"}]), info


# ---- meshes ----------------------------------------------------------------------------------------------------
def _screed(poly, z0, base, fall, two_way=False, axis="x"):
    """Closed solid over `poly`: bottom flat at z0, top sloping up from `base` mm at the lowest-x edge by `fall` per mm;
    two_way: falling from a ridge at the middle x to both the lowest- and the highest-x edges (a long terrace);
    axis "y": falling to the highest-y edge (the rear), built on the plan turned (u, v) = (-y, x) and turned back."""
    if axis == "y":
        t = _screed([(-p[1], p[0]) for p in poly], z0, base, fall, two_way)
        m = g.Mesh()
        for f in t.f:  # a rotation keeps every face's winding
            m.poly([(t.v[i][1], -t.v[i][0], t.v[i][2]) for i in f])
        return m
    import shapely
    from shapely.geometry import Polygon, box
    x0, x1 = min(p[0] for p in poly), max(p[0] for p in poly)
    xm = (x0 + x1) / 2
    top = (lambda p: z0 + base + min(p[0] - x0, x1 - p[0]) * fall) if two_way else (lambda p: z0 + base + (p[0] - x0) * fall)
    ring = list(poly) if _area(poly) > 0 else list(poly)[::-1]
    if two_way:  # a vertex where the boundary crosses the ridge, so the sides follow the top
        out = []
        for a, b in zip(ring, ring[1:] + ring[:1]):
            out.append(a)
            if (a[0] - xm) * (b[0] - xm) < 0:
                out.append((xm, a[1] + (b[1] - a[1]) * (xm - a[0]) / (b[0] - a[0])))
        ring = out
    P0 = Polygon(ring)
    halves = [P0.intersection(box(x0 - 1, -1e9, xm, 1e9)), P0.intersection(box(xm, -1e9, x1 + 1, 1e9))] if two_way else [P0]
    m = g.Mesh()
    for h in halves:  # each half's top is one plane, so its triangles lie on it
        for piece in getattr(h, "geoms", [h]):
            if piece.geom_type != "Polygon" or piece.area < 1:
                continue
            for t in shapely.constrained_delaunay_triangles(piece).geoms:
                c = list(t.exterior.coords)[:3]
                c = c if _area(c) > 0 else c[::-1]
                m.poly([(p[0], p[1], top(p)) for p in c])
                m.poly([(p[0], p[1], z0) for p in c[::-1]])
    for a, b in zip(ring, ring[1:] + ring[:1]):
        m.poly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], top(b)), (a[0], a[1], top(a))])
    return m


def prism(tris, z0, z1):
    """Closed solid: the triangle union extruded from z0 to z1 (top/bottom triangles, side quads on the boundary)."""
    m = g.Mesh()
    for t in tris:
        m.poly([(p[0], p[1], z1) for p in t])
        m.poly([(p[0], p[1], z0) for p in t[::-1]])
    for a, b in boundary(tris):
        m.poly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])
    return m


def slab_cut(poly, cuts, z0, z1):
    """A slab over `poly` with the boxes `cuts` (x0, y0, x1, y1) cut clean through it."""
    import shapely
    from shapely.geometry import Polygon as _SP, box as _box
    body = _SP(poly).buffer(0)
    for c in cuts:
        body = body.difference(_box(*c))
    tris_ = [[tuple(q) for q in t.exterior.coords[:3]] for pg in (getattr(body, "geoms", None) or [body])
             if pg.geom_type == "Polygon" for t in shapely.constrained_delaunay_triangles(pg).geoms]
    tris_ = [t if _area(t) > 0 else t[::-1] for t in tris_ if abs(_area(t)) > 1]
    return prism(tris_, z0, z1)


def slab(poly, z0, z1):
    pts = list(poly) if _area(poly) > 0 else list(poly)[::-1]
    return g.translate(g.extrude(pts, z1 - z0, "XY"), 0, 0, z0)


RF_KINDS = ("gable", "hip", "shed", "barrel")  # roofs.KINDS (imported where used)


def _solid(name, category, mesh, mat, note=None, qty=None):
    op = {"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True, "at": [0, 0, 0], "rot": 0,
          "material": FINISHES[mat]}
    if note:
        op["note"] = note
    if qty:
        op["quantity"] = qty
    return op


# ---- placing generated trees --------------------------------------------------------------------------------------
def place(tree, centre, back, z=0.0):
    """Furniture op for a tree whose front faces -y: rotated so its back (+y) points along `back`, centred on `centre`."""
    from .furniture.catalog import tree_bounds

    rot = round(math.degrees(math.atan2(back[1], back[0])) - 90, 3)
    lo, hi = tree_bounds(tree)
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    at = [centre[0] - (cx * c - cy * s), centre[1] - (cx * s + cy * c), z]
    return {"op": "furniture", "tree": tree, "name": tree["name"], "at": [round(v, 2) for v in at], "rot": rot}


_GEN_NOTES = []  # sizes clamped to a generator's range during the current build (copied into the report)


def _gen(template, params, lod, style=None):
    """A generator call for a plan block. A block outside the generator's range (a 450 mm side table, a 1600 mm basin
    vanity) is clamped to the nearest valid size and noted in the report, not a failed build: one odd block in a
    drawing must never stop the whole house."""
    import re
    from .furniture.catalog import generate

    params = dict(params or {})
    for _ in range(6):
        try:
            r = generate(template, params, lod, style=style)
            break
        except ValueError as e:
            m = re.match(r"(\w+) must be a number between ([\d.]+) and ([\d.]+)", str(e))
            if not m or m.group(1) not in params:
                raise
            key, lo, hi = m.group(1), float(m.group(2)), float(m.group(3))
            new = min(max(float(params[key]), lo), hi)
            _GEN_NOTES.append(f"{template}: {key} {params[key]} -> {new:g} mm (generator range {lo:g}-{hi:g})")
            params[key] = new
    else:
        raise ValueError(f"{template}: parameters out of range after clamping: {params}")
    return r, {"type": "furniture", "template": r["template"], "status": r["status"], "spec": r["spec"], "schedule": r["schedule"]}


def _nearest_wall(p, room, dirs):
    """The direction (from dirs) in which the room boundary is closest to p."""
    return min(dirs, key=lambda d: _ray(p, room, d))


def _ray(p, room, d):
    """Distance from p along d to the room boundary."""
    best = 1e9
    n = len(room)
    for i in range(n):
        a, b = room[i], room[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-9:
            continue
        t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
        s = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den
        if t > 0 and 0 <= s <= 1:
            best = min(best, t)
    return best


# soft-furnishing accents per style: (cushion 1, cushion 2, bed throw); others use the default
ACCENTS = {None: ("accent_terracotta", "accent_ochre", "accent_sage"),
           "neoclassical": ("accent_terracotta", "fabric_charcoal", "leather_tan")}  # rust and charcoal on greige, a tan throw (the references)


def _decorate(tree, kind, lod, style=None):
    """Soft furnishing on a generated tree, in its own frame (front -y, back +y): beds get two scatter cushions and a
    throw; sofas two cushions on the seat at the arms. Colours follow the style (ACCENTS)."""
    acc = ACCENTS.get(style, ACCENTS[None])
    from .furniture.catalog import tree_bounds, world_meshes

    def bounds(pred):
        pts = [p for n, vs, _ in world_meshes(tree) if pred(n) for p in vs]
        return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]
    if kind in ("bed", "bed_single"):
        (mx0, my0, _), (mx1, my1, mtop) = bounds(lambda n: n["name"] == "Mattress")
        mw = mx1 - mx0
        n_c = 2 if mw > 1100 else 1
        for k in range(n_c):
            cx = mx0 + mw * (k + 0.5) / n_c - 225
            tree["children"].append(P.node("Scatter cushion", children=[FX.scatter_cushion(450, 150, acc[k], lod)],
                                           at=(cx, my1 - 700, mtop + 30), tilt=-14, role="cushion"))
        tree["children"].append(P.node("Bed throw", children=[FX.throw(mw + 16, 550, acc[2], lod)], at=(mx0 - 8, my0 + 140, mtop + 45),
                                       role="bedding"))
    elif kind in ("sofa", "loveseat"):
        (sx0, sy0, _), (sx1, sy1, stop) = bounds(lambda n: n.get("role") == "seat cushion")
        for k, x in enumerate((sx0 + 40, sx1 - 440)):
            tree["children"].append(P.node("Scatter cushion", children=[FX.scatter_cushion(400, 140, acc[k], lod)],
                                           at=(x, sy1 - 260, stop - 20), tilt=-16, role="cushion"))
    return tree


def _axes(w, d):
    return ((1, 0), (-1, 0)) if w >= d else ((0, 1), (0, -1))


# ---- the house ---------------------------------------------------------------------------------------------------
def build(dump, profile, lod=2, design=None):
    """design: an AI0 design specification (design_spec.py); None = the defaults, identical to the pre-AI0 house."""
    from . import design_spec as DS
    from .detailing import downlight, pendant, surface_downlight, wall_light
    from shapely.geometry import Polygon as SP
    from .furniture.catalog import world_meshes
    from .furniture.spec import load_standards
    from .openings import door, window
    from . import styling as S

    a = load_standards("india")[0]["architecture"]
    H, SL = profile.get("wall_height", 2800), profile.get("slab_mm", 200)
    FIN = 12  # floor finish thickness
    spec = DS.complete(design)
    _GEN_NOTES.clear()
    ops, report = [], {"storeys": [], "skipped": collections.Counter(), "placed": collections.Counter(), "rooms": [], "unresolved": [],
                       "cove_unsupported": [], "ceiling_notes": {}, "opening_zones": []}
    storeys = []
    for st in profile["storeys"]:
        x0, x1 = st["x_range"]
        dx = st["dx"]
        points = []
        for i in dump["inserts"]:
            lo, hi = i["world_mm"]
            if i["block"] == "door-handle" and x0 <= lo[0] < x1:
                points.append(((lo[0] + hi[0]) / 2 + dx, (lo[1] + hi[1]) / 2))
        for tag, path, p, q in dump["edges"]:
            if tag == "doors" and x0 <= p[0] < x1:
                points += [(p[0] + dx, p[1]), (q[0] + dx, q[1])]
        s = storey(dump, st["hatch"], dx, points, profile.get("wall_standard"))
        s.update(st)
        s["initial"] = st["name"][0].upper()
        s["footprint"] = _footprint(s)
        storeys.append(s)
    if len({s["initial"] for s in storeys}) < len(storeys):  # two storeys with the same initial: number them
        for k, s in enumerate(storeys):
            s["initial"] = f"L{k}"

    # stairs (Q8): U-shaped dogleg in the stairs-layer rectangle of the lowest storey. Flight 1 up the east half to a
    # half landing, flight 2 back up the west half to the upper floor at the well edge.
    sr = profile.get("stairs")
    void = None
    if sr:
        sx0, sy0, sx1, sy1 = sr["rect"]
        land_y = sr["landing_y"]
        turn = int(sr.get("turn") or 0) % 360  # AI4-3: a drafted plan turned to its facing: the stair is drawn in the
        W0, D0 = sr.get("W0", 0), sr.get("D0", 0)  # plan's own frame (flights along y) and turned into place with it
        at = {0: (0, 0), 90: (D0, 0), 180: (W0, D0), 270: (0, W0)}[turn]
        # AI7-M6: the stair type (U dogleg, straight, L with a quarter landing) and one stair per storey pair (CI-012)
        from . import stairs as ST
        kind = sr.get("type") or "U"
        lay = None
        if kind != "U":
            try:
                lay = ST.plan(kind, (sx0, sy0, sx1, sy1), H + SL)
            except ValueError as e:
                report.setdefault("stair_notes", []).append(f"{kind} stair not built ({e}): the U dogleg instead")
                kind = "U"
        info = None
        for k in range(len(storeys) - 1):
            upper = storeys[k + 1]["triangles"] if not turn else []
            if lay:
                tree, info_k = ST.build(lay, FIN, H + SL, H, upper)
            else:
                tree, info_k = _stair(sx0, sy0, sx1, sy1, land_y, sr["going"], H + SL, FIN, upper)
                w_u = (sx1 - sx0) / 2 - 50 - STRING_T
                info_k["width_mm"] = round(w_u)
                info_k["headroom_mm"] = None  # the well opens over both flights and the landing
                info_k["rules"] = ST.checks(info_k["riser_mm"], info_k["going_mm"], w_u, math.inf)
            info = info or info_k
            label = {"U": "U, dogleg", "straight": "straight", "L": "L, quarter landing"}[kind]
            ops.append({"op": "furniture", "name": f"Staircase ({label})" + (f" - {storeys[k]['name']} to {storeys[k + 1]['name']}" if k else ""),
                        "at": [at[0], at[1], storeys[k]["z"]], "rot": turn, "tag": "AI Stairs",
                        "tree": tree, "item": {"type": "part", "category": "Stairs (RCC flights, oak treads, balustrade; visual)", "kind": "stair"},
                        "_zone": (k, None)})
        fpt = {0: lambda x, y: (x, y), 90: lambda x, y: (D0 - y, x), 180: lambda x, y: (W0 - x, D0 - y), 270: lambda x, y: (y, W0 - x)}[turn]

        def _box(x0, y0, x1, y1):
            (a0, b0), (a1, b1) = fpt(x0, y0), fpt(x1, y1)
            return (min(a0, a1), min(b0, b1), max(a0, a1), max(b0, b1))
        # the well: over the whole stair, landing included. Before AI7-M6 it stopped at the half landing, which left about
        # 1.4 m of headroom on the landing under the upper slab (the stair.headroom rule asks 2030 mm)
        void = _box(*lay["void"]) if lay else _box(sx0, sy0, sx1, sy1)
        sr = dict(sr, rect=list(_box(sx0, sy0, sx1, sy1)))
        report["stairs"] = dict(info, type=kind, flights_between=len(storeys) - 1)

    drain_avoid = []  # roadmap: chajja and balcony outlines the down pipes must run clear of
    for k, s in enumerate(storeys):
        z, name = s["z"], s["name"]
        n0 = len(ops)
        refs = collections.Counter()
        walls, cols = wall_segments(s["triangles"])  # Q2: one solid per wall (one for the whole hatch if it cannot be split exactly)
        s["walls"], s["columns"] = walls, cols  # I1: kept for the Coohom-schema plan export
        report.setdefault("walls", {})[name] = len(walls)
        report.setdefault("columns", {})[name] = len(cols)
        for i, ct in enumerate(cols, 1):  # Q3: corner columns, the wall height (the slab bears on them)
            ops.append(_solid(f"Column C{i:02d} - {name}", "Column (RCC, visual - not structural design)", prism(ct, z, z + H), "rcc",
                              "corner of the wall hatch; size and position are visual, not a structural design"))
        for i, wt in enumerate(walls, 1):
            ops.append(_solid(f"Walls - {name} W{i:02d}", "Wall - Masonry (plastered, painted)", prism(wt, z, z + H), "paint_warm_white",
                              "wall hatch of the plan extruded to the wall height, split into walls at their faces"))
            if k == 0:  # AI7: the plinth beam the ground-floor wall stands on, under the ground slab (columns pass through it)
                ops.append(_solid(f"Plinth beam - {name} B{i:02d}", "Beam (RCC plinth beam, visual - not structural design)",
                                  prism(wt, z - SL - PLINTH_BEAM_D, z - SL), "rcc",
                                  f"under the wall, {PLINTH_BEAM_D} mm deep below the slab; size is visual, not a structural design"))
        # slab under this storey: ground slab on grade, upper slabs the outline of the storey below (stair void cut)
        base = storeys[k - 1]["footprint"] if k else s["footprint"]
        cuts = ([tuple(void)] if k and void else []) + [tuple(b["rect"]) for b in profile.get("flues", []) + profile.get("voids", [])
                                                       if k and b["storey"] == k]  # the stair well, flue shafts, floor openings
        if cuts:  # one slab with its holes as real holes (four clipped pieces left seams across the slab)
            ops.append(_solid(f"Floor slab - {name} 1", "Slab (RCC, visual)", slab_cut(base, cuts, z - SL, z), "rcc"))
        elif len(base) >= 3 and abs(_area(base)) > 1e4:
            ops.append(_solid(f"Floor slab - {name} 1", "Slab (RCC, visual)", slab(base, z - SL, z), "rcc"))
        for bi, bm in enumerate([b for b in profile.get("beams", []) if b["storey"] == k], 1):  # beams of the floor-plan tool
            bq = [tuple(c_) for c_ in bm["poly"]]
            if bm["width"] <= 230:  # as wide as its wall: kept 2 mm inside it, so no two faces share a plane
                bq = [tuple(c_) for c_ in _offset(bq if _area(bq) > 0 else bq[::-1], 2)] or bq
            ops.append(_solid(f"Beam B{bi:02d} - {name}", "Beam (RCC, visual - not structural design)",
                              slab(bq if _area(bq) > 0 else bq[::-1], z + H - bm["depth"], z + H), "rcc",
                              f"{bm['width']:.0f} x {bm['depth']:.0f} mm under the slab; size is visual, not a structural design"))
        for ni, nc in enumerate([n_ for n_ in profile.get("niches", []) if n_["storey"] == k], 1):  # furred niches (floor-plan tool)
            for pi, (rc, nz0, nz1) in enumerate(nc["pieces"], 1):
                nq = [(rc[0], rc[1]), (rc[2], rc[1]), (rc[2], rc[3]), (rc[0], rc[3])]
                ops.append(_solid(f"Wall niche N{ni:02d}.{pi} - {name}", "Wall niche (furred out, plasterboard on GI frame; visual)",
                                  slab(nq, z + nz0, z + nz1), "paint_warm_white", "built out from the wall face: the wall behind is not cut"))
        # openings: infill above / below and the door or window
        for o in s["openings"]:
            q = _gap_quad(o)
            refs[o["kind"]] += 1  # opening reference for schedules: G-D1 = ground floor, door 1
            o["ref"] = ref = f"{s['initial']}-{o['kind'][0].upper()}{refs[o['kind']]}"
            style = o.get("style")
            if o["kind"] == "window":
                sill, head = profile.get("sill", 900), profile.get("head", 2100)
                if style and o.get("head"):  # a French window or an opening of its own sill and head
                    sill, head = o.get("sill", sill), o["head"]
                o["sill_mm"], o["head_mm"] = sill, head
                wtree = None if style == "open" else window("french" if style == "french" else "sliding" if o["width"] >= 1800 else "casement",
                                                            0, o["width"], sill, head - sill, o["thickness"], a, {"window_frame": "black_metal"},
                                                            **({"transom": 450} if style != "french" and o["width"] < 1800 and head - sill >= 1200 else {}))  # casement: a fixed top light over a transom bar
                parts = collections.defaultdict(list)  # every node of a name (frame and sash jambs share names)
                for n, vs, _ in (world_meshes(wtree) if wtree else []):
                    parts[n["name"]] += vs
                if wtree is None:  # an unglazed opening: a sill wall below, the lintel above, no frame
                    parts["Window sill"] = [(0, 0, sill)]
                    parts["Jamb left"] = parts["Jamb right"] = [(0, o["thickness"], sill)]
                # the stone sill is bedded ON the sill wall (not sunk into it); the frame sits mid-wall: the inner reveal
                # runs from the frame to the room face (AI2c)
                o["sill_bottom"] = min(v[2] for v in parts["Window sill"])
                o["frame_inner"] = max(v[1] for k in ("Jamb left", "Jamb right") for v in parts[k])
                o["frame_outer"] = min(v[1] for k in ("Jamb left", "Jamb right") for v in parts[k])  # Q2: external reveal depth
                if wtree is None:
                    o["frame_outer"] = 0
                ops.append(_solid(f"Sill wall under {ref}", "Wall - Masonry (plastered, painted)", slab(q, z, z + o["sill_bottom"]), "paint_warm_white"))
            else:
                head = profile.get("door_head", 2100) if o["kind"] == "door" or o.get("frame") else profile.get("passage_head", 2400)
                o["head_mm"] = head
            ops.append(_solid(f"Lintel over {ref}", "Lintel (RCC, visual)", slab(q, z + head, z + H), "paint_warm_white"))
            if k == 0:  # the plinth beam runs on under the opening's gap in the wall hatch
                ops.append(_solid(f"Plinth beam - {name} under {ref}", "Beam (RCC plinth beam, visual - not structural design)",
                                  slab(q, z - SL - PLINTH_BEAM_D, z - SL), "rcc"))
            # opening frame: x along the gap (dir), y across the wall (+90 deg of dir)
            n, w, t = o["dir"], o["width"], o["thickness"]
            yax = (-n[1], n[0])
            org = o["a"] if (o["b"][0] - o["a"][0]) * yax[0] + (o["b"][1] - o["a"][1]) * yax[1] > 0 else o["b"]
            rot = math.degrees(math.atan2(n[1], n[0]))
            if o["kind"] == "door":
                swing = "in" if o.get("swing_sign", 1) * ((o["u"][0] * yax[0] + o["u"][1] * yax[1])) > 0 else "out"
                # Q4: architraves on each room face (6 mm lining); an exterior door only on its inside face
                ext_t = o["exterior"] and -o["inside_sign"] * (o["u"][0] * yax[0] + o["u"][1] * yax[1]) > 0  # y = t face is outside
                faces = [f for f in ("t", "0") if not o["exterior"] or (f == "t") != ext_t]
                fam = {"sliding": "sliding", "unequal": "unequal"}.get(style) or ("double" if w > 1250 else "panelled" if o["exterior"] else "flush")  # Q5: a panelled entrance door, flush doors inside; pairs over 1250
                tree = door(fam, 0, w, profile.get("door_head", 2100), t, a, None, swing=swing,
                            architraves=[(f, PLASTER_IN) for f in faces], base=FIN)
                ops.append({"op": "furniture", "tree": tree, "name": f"Door {ref}", "at": [org[0], org[1], z], "rot": rot, "tag": "AI Openings",
                            "item": {"type": "opening", "kind": "door", "template": fam}})
            screen = None
            if o["kind"] == "passage" and o.get("frame") and not o.get("screen"):  # a doorway with a timber frame and no leaf
                tree = door("frame", 0, w, head, t, a, None, swing="in", architraves=[(f, PLASTER_IN) for f in ("t", "0")], base=FIN)
                ops.append({"op": "furniture", "tree": tree, "name": f"Doorway frame {ref}", "at": [org[0], org[1], z], "rot": rot, "tag": "AI Openings",
                            "item": {"type": "opening", "kind": "door", "template": "frame"}})
            if o["kind"] == "passage" and o.get("screen"):  # AI7-M3: a glass or timber partition fills the passage
                from . import partitions as PT
                try:
                    scr = PT.screen(o["screen"], w, t, head - FIN, PLASTER_IN)
                except ValueError as e:
                    report.setdefault("partition_notes", {})[ref] = f"not built: {e}"
                else:
                    sp = PT.validate(o["screen"])
                    screen = f"{sp['type']} partition" + (f", {sp['door']} door" if sp["door"] in ("hinged", "sliding") else ", open walkway" if sp["door"] else "")
                    ops.append({"op": "furniture", "tree": scr["tree"], "name": f"Partition {ref}", "at": [org[0], org[1], z + FIN], "rot": rot,
                                "tag": "AI Openings", "item": {"type": "opening", "kind": "partition", "template": sp["type"]}})
                    report.setdefault("partition_notes", {})[ref] = scr["note"]
            # Q5: opening schedule (door / window / passage), per storey, in plan order
            report.setdefault("schedule", []).append({
                "ref": ref, "storey": name, "kind": o["kind"], "exterior": o["exterior"], "width_mm": round(w), "wall_mm": round(t),
                "centre": [round(o["centre"][0]), round(o["centre"][1])],  # AI9: opening tags on the plans
                "family": ({"sliding": "sliding", "unequal": "unequal double"}.get(style) or ("double" if w > 1250 else "panelled" if o["exterior"] else "flush"))
                if o["kind"] == "door" else ("french" if style == "french" else "open (unglazed)" if style == "open" else "sliding" if w >= 1800 else "casement")
                if o["kind"] == "window" else screen or ("door frame" if o.get("frame") else "open passage"),
                "height_mm": o["head_mm"] - o["sill_mm"] if o["kind"] == "window" else o["head_mm"],
                "sill_mm": o["sill_mm"] if o["kind"] == "window" else 0,
                "glazed": o["kind"] == "window" and style != "open"})
            if o["kind"] == "window" and wtree is not None:
                tree = wtree
                ops.append({"op": "furniture", "tree": tree, "name": f"Window {ref}", "at": [org[0], org[1], z], "rot": rot, "tag": "AI Openings",
                            "item": {"type": "opening", "kind": "window", "template": "french" if style == "french" else "sliding" if w >= 1800 else "casement"}})
        render = _render(s, z, H, profile)
        if render:
            ops.append(render)
        louvred = _facade(ops, s, k, z, H, profile, spec.get("facade") or {}, report)  # AI7-M9: cladding, fins, louvres, canopy
        # Q3 (visual, not structural design): a chajja (sunshade) over every window, 600 mm out from the render
        for o in s["openings"]:
            if o["kind"] != "window" or not o.get("inside_sign") or o.get("ref") in louvred:  # louvres replace the chajja
                continue
            e = (-o["inside_sign"] * o["u"][0], -o["inside_sign"] * o["u"][1])
            c, d_, hw = o["centre"], o["dir"], o["width"] / 2 + 150
            f = (c[0] + e[0] * (o["thickness"] / 2 + PLASTER_EXT), c[1] + e[1] * (o["thickness"] / 2 + PLASTER_EXT))
            quad = [(f[0] + d_[0] * a + e[0] * b, f[1] + d_[1] * a + e[1] * b) for a, b in ((-hw, 0), (hw, 0), (hw, 588), (-hw, 588))]
            hz = z + o.get("head_mm", profile.get("head", 2100))
            drain_avoid.append(quad)
            ops.append(_solid(f"Chajja over {o['ref']}", "Chajja (RCC sunshade, visual)", slab(quad, hz, hz + 100), "rcc",
                              "600 mm projection over the window, 150 mm past each side; visual, not structural design"))
        if k == 0:  # plinth: 450 mm exposed band, 50 mm proud of the render line
            outer, inner = _offset(s["outline"], -(50 + PLASTER_EXT)), list(s["outline"])
            if outer and inner:
                ops.append({"op": "furniture", "name": "Plinth", "at": [0, 0, 0], "rot": 0, "tag": "AI Structure",
                            "tree": P.node("Plinth", children=[P.node("Plinth band", [(m, False)], role="structure", material=FINISHES["rcc"])
                                                               for m in _band(outer, inner, z - 450, z)], role="structure"),
                            "item": {"type": "part", "category": "Plinth (visual)", "kind": "structure"}})
        report["storeys"].append({"name": name, "openings": dict(collections.Counter(o["kind"] for o in s["openings"])),
                                  "rooms": len(s["rooms"])})
        for op in ops[n0:]:
            op["_zone"] = (k, None)
    # roof slab over the top storey
    # AI4-5: balconies and terraces from a drafted plan: an RCC slab 50 mm below the room floor (modelled flat: lay the
    # tile to a 1:100 fall outward to a spout on site; drainage is not designed here), a tile finish, and a 1000 mm guard of
    # square balusters (clear gap <= 100 mm) under a top rail. Visual, not a structural or safety certification.
    for i, b in enumerate(profile.get("balconies", []), 1):
        drain_avoid.append(b["poly"])
        k = min(b.get("storey", 0), len(storeys) - 1)
        z = storeys[k]["z"] - 50
        kids = []
        if b.get("slab", True):
            kids.append(P.node("Balcony slab", [(slab(b["poly"], z - 150, z - 12), False)], role="structure", material=FINISHES["rcc"]))
            kids.append(P.node("Balcony floor (outdoor tile; 1:100 fall to a spout on site)", [(slab(b["poly"], z - 12, z), False)], role="finish", material=FINISHES["tile_grey"]))
        rail = b["rail"]
        for p_, q_ in zip(rail, rail[1:]):
            top_p, top_q = (p_[0], p_[1], z + GUARD_H), (q_[0], q_[1], z + GUARD_H)
            kids.append(P.node("Top rail", [(_rail(top_p, top_q), False)], role="structure", material=FINISHES["black_metal"]))
            kids += [P.node("Baluster", [(m, False)], role="structure", material=FINISHES["black_metal"]) for m in _balusters(top_p, top_q, lambda t: z)]
        ops.append({"op": "furniture", "name": f"{'Balcony' if b.get('slab', True) else 'Terrace railing'} {i} - {b.get('room', '')}",
                    "at": [0, 0, 0], "rot": 0, "tag": "AI Structure", "_zone": (k, None),
                    "tree": P.node(f"{'Balcony' if b.get('slab', True) else 'Terrace railing'} {i}", children=kids, role="structure"),
                    "item": {"type": "part", "category": "Balcony (RCC slab, tile, metal guard 1000 mm; visual)", "kind": "structure"}})
        report.setdefault("balconies", []).append({"room": b.get("room"), "storey": k, "area_m2": round(abs(_area(b["poly"])) / 1e6, 2) if b.get("slab", True) else None,
                                                   "guard_mm": GUARD_H, "note": "visual: slab, flat tile (lay to 1:100 fall on site), 1000 mm guard; not a structural or safety certification"})
    top = storeys[-1]
    top_cuts = [tuple(b["rect"]) for b in profile.get("flues", []) if b["storey"] == len(storeys) - 1]  # shafts run up through the roof slab
    ops.append(_solid("Roof slab", "Slab (RCC, visual)", slab_cut(top["footprint"], top_cuts, top["z"] + H, top["z"] + H + SL) if top_cuts
                      else slab(top["footprint"], top["z"] + H, top["z"] + H + SL), "rcc"))
    # Q3: parapet (115 mm, 1000 high: NBC guard height for an open terrace) with a 50 mm coping, and a screed laid to a 1:100 fall towards the lowest edge
    rz = top["z"] + H + SL
    pin, cout, cin = _offset(top["footprint"], 115), _offset(top["footprint"], -25), _offset(top["footprint"], 140)
    roof = profile.get("roof") or {}
    if roof.get("type") in RF_KINDS:  # roadmap: a sloped or curved roof over the top storey, in place of the parapet
        from . import roofs as RF
        xs, ys = [q[0] for q in top["footprint"]], [q[1] for q in top["footprint"]]
        rf = RF.plan(roof["type"], (min(xs), min(ys), max(xs), max(ys)), roof.get("pitch", 25), roof.get("overhang", 600))
        ops.append({"op": "furniture", "name": f"{roof['type'].capitalize()} roof", "at": [0, 0, 0], "rot": 0, "tag": "AI Structure",
                    "tree": RF.build(rf, rz), "item": {"type": "part", "category": "Curved RCC shell roof (visual)" if rf["kind"] == "barrel"
                                                        else "Sloped roof, clay tiles on RCC (visual)", "kind": "structure"}})
        fill = abs(_area(top["footprint"])) / ((max(xs) - min(xs)) * (max(ys) - min(ys)))
        rf["checks"].append({"id": "roof.footprint", "statement": "a sloped or curved roof covers a rectangular top storey", "value": round(fill, 2),
                             "pass": fill > 0.97, "note": "the roof is planned on the plan's bounding box; an L or U plan needs it split"})
        report["roof"] = {"type": rf["kind"], ("rise_pct" if rf["kind"] == "barrel" else "pitch_deg"): rf["pitch"], "overhang_mm": rf["overhang"],
                          "rise_mm": rf["rise"], "checks": rf["checks"],
                          "note": "visual: not a structural design" + ("; the top slab stays as the ceiling under the shell" if rf["kind"] == "barrel" else "")}
        pin = None  # no parapet or terrace screed under a pitched roof
    if pin and cout and cin:
        ops.append({"op": "furniture", "name": "Parapet", "at": [0, 0, 0], "rot": 0, "tag": "AI Structure",
                    "tree": P.node("Parapet", children=[P.node("Parapet wall", [(m, False)], role="structure", material=FINISHES["paint_warm_white"])
                                                        for m in _band(top["footprint"], pin, rz, rz + 1000)]
                                   + [P.node("Coping", [(m, False)], role="structure", material=FINISHES["rcc"]) for m in _band(cout, cin, rz + 1000, rz + 1050)],
                                   role="structure"),
                    "item": {"type": "part", "category": "Parapet and coping (visual)", "kind": "structure"}})
        from . import drainage as DR
        ax = DR.axis(top["footprint"])
        two = DR.two_way(top["footprint"], ax)
        ops.append(_solid("Roof screed (1:100 fall)", "Roof screed (visual)", _screed(pin, rz, 40, 0.01, two, ax), "concrete",
                          "40 mm at the low edge, rising 10 mm per metre" + ("; falls both ways from a ridge at the middle" if two else "")))
    # roadmap: roof drainage: scuppers at the terrace's low edge, or eaves gutters, to 100 mm down pipes to the ground
    from . import drainage as DR
    dr = DR.clear(DR.plan(top["footprint"], rf if roof.get("type") in RF_KINDS else None), drain_avoid, top["footprint"])
    ops.append({"op": "furniture", "name": "Roof drainage", "at": [0, 0, 0], "rot": 0, "tag": "AI Structure",
                "tree": DR.build(dr, rz, storeys[0]["z"] - 450), "item": {"type": "part", "category": "Rainwater pipes (visual)", "kind": "structure"}})
    dr["checks"].append({"id": "drainage.clear", "statement": "every down pipe runs clear of chajjas and balconies", "value": dr["blocked"],
                         "limit": "0", "pass": dr["blocked"] == 0, "note": "pipes slide along their wall up to 3 m to find a clear run"})
    report["drainage"] = {k: dr[k] for k in ("kind", "area_m2", "pipes", "checks")}
    if (profile.get("site") or {}).get("plot_mm"):  # roadmap: the site round a house on its plot (site.py)
        from . import plot_site as SI
        g0 = storeys[0]
        fx, fy = [q[0] for q in g0["footprint"]], [q[1] for q in g0["footprint"]]
        hb = (min(fx), min(fy), max(fx), max(fy))
        balc = [b["poly"] for b in profile.get("balconies", []) if b.get("storey", 0) == 0]

        def side_of(c):  # the outline edge an exterior door stands in
            return min((abs(c[1] - hb[1]), "S"), (abs(c[1] - hb[3]), "N"), (abs(c[0] - hb[0]), "W"), (abs(c[0] - hb[2]), "E"))[1]

        def on_balcony(o):
            bx = [SI._bbox(q) for q in balc]
            return any(q[0] - 1 <= o["centre"][0] <= q[2] + 1 and q[1] - 400 <= o["centre"][1] <= q[3] + 400 for q in bx)
        doors = [o for o in g0["openings"] if o["kind"] == "door" and o.get("exterior") and not on_balcony(o)]
        door = min(doors, key=lambda o: ("SWEN".index(side_of(o["centre"])), o["centre"][1])) if doors else None  # the entrance
        st = SI.plan(profile["site"]["plot_mm"], hb, {"x": door["centre"][0], "y": door["centre"][1], "w": door["width"],
                                                      "side": side_of(door["centre"])} if door else None,
                     avoid=balc, facing=profile["site"].get("facing", "S"))
        ops.append({"op": "furniture", "name": "Site", "at": [0, 0, g0["z"]], "rot": 0, "tag": "AI Structure", "tree": SI.build(st),
                    "item": {"type": "part", "category": "Site: boundary wall, gates, drive, path, steps, lawn (visual)", "kind": "structure"}})
        report["site"] = {"plot_mm": profile["site"]["plot_mm"], "checks": st["checks"], "note": "visual; setbacks and heights are assumptions"}

    # ---- rooms: type from the furniture in them, finishes, furniture, kitchen, styling, lights ----------------------
    blocks = profile["blocks"]
    items = []
    for i in dump["inserts"]:
        if i["path"].count("/") or i["block"] not in blocks:
            continue
        lo, hi = i["world_mm"]
        st = next((s for s in storeys if s["x_range"][0] <= lo[0] < s["x_range"][1]), None)
        if not st:
            continue
        c = ((lo[0] + hi[0]) / 2 + st["dx"], (lo[1] + hi[1]) / 2)
        room = next((r for r in st["rooms"] if inside(c, r)), None)
        items.append({"block": i["block"], "kind": blocks[i["block"]], "c": c, "w": hi[0] - lo[0], "d": hi[1] - lo[1], "storey": st,
                      "room": room, "rot": i["rot_deg"]})
    for i in dump["inserts"]:
        if not i["path"].count("/") and i["path"].startswith(profile.get("root_block", "house.dwg")) and i["block"] not in blocks:
            report["skipped"][i["block"]] += 1

    typed, decided, ceiling_z, skirt_jobs = {}, {}, {}, []
    lined = set()  # Q9: rooms whose walls carry a 6 mm lining (furniture stands off it)
    pendant_at = collections.defaultdict(list)  # pendants over dining tables (same points as built below): the downlight grid keeps clear
    for it in items:
        if it["kind"] == "dining_table" and it["room"] is not None:
            pendant_at[id(it["room"])] += _pendant_points(it)
    pre = _room_kinds(storeys, items, profile, sr, void)
    # CI-016: room ids follow the order the room loops are found in, which a plan edit can change. A room's own design
    # follows its anchor (a point inside the room, saved with it) to the room that holds that point now.
    from shapely.geometry import Point as _Pt, Polygon as _SPa
    holders = {f"{s['initial']}-R{ri + 1}": (s["initial"], _SPa(r).buffer(0)) for s in storeys for ri, r in enumerate(s["rooms"])}
    moved = {}
    for rid_, own in spec["rooms"].items():
        a = own.get("anchor")
        hit = a and next((k for k, (ini, pg) in holders.items() if ini == a[2] and pg.contains(_Pt(a[0], a[1]))), None)
        if hit and hit != rid_:
            moved[rid_] = hit
    if moved:
        kept = {k: v for k, v in spec["rooms"].items() if k not in moved and k not in moved.values()}
        spec["rooms"] = {**kept, **{moved[k]: v for k, v in spec["rooms"].items() if k in moved}}
        report["room_remap"] = moved
    for rid_, own in spec["rooms"].items():
        if rid_ in holders:
            pt = holders[rid_][1].representative_point()
            own["anchor"] = [round(pt.x), round(pt.y), holders[rid_][0]]
    for si, s in enumerate(storeys):
        for ri, r in enumerate(s["rooms"]):
            n0 = len(ops)
            kind, source = pre[(si, ri)]
            rid = f"{s['initial']}-R{ri + 1}"
            dec = DS.room(spec, rid, kind)  # every interior decision for this room comes from the design specification
            if dec["type"] != kind:
                kind, source = dec["type"], "design"
            typed[id(r)], decided[id(r)] = kind, dec
            s.setdefault("kinds", {})[ri] = kind
            report["rooms"].append({"id": rid, "storey": s["name"], "type": kind, "type_source": source, "name": dec.get("name"),
                                    "area_m2": round(abs(_area(r)) / 1e6, 2), "vertices": len(r),
                                    "outline": [[round(p_[0]), round(p_[1])] for p_ in r]})  # AI9: drawings label and outline the room
            report["unresolved"] += [{"room": rid, "decision": f} for f in dec["unresolved"]]
            z = s["z"]
            fin = dec["floor"]
            if "floor" not in dec["unresolved"]:
                ops.append(_solid(f"Floor finish - {s['name']} {kind}", f"Floor finish - {FINISHES[fin]['name'][3:]}", slab(r, z, z + FIN), fin,
                                  qty={"value": round(abs(_area(r)) / 1e6, 2), "unit": "m2", "basis": "modelled", "note": f"{kind}, inside the walls"}))
            patterned = False
            pat, bord = dec.get("floor_pattern"), dec.get("floor_border")
            if (pat or bord) and "floor" not in dec["unresolved"] and ops and ops[-1]["name"].startswith("Floor finish"):
                # AI7-M2 / M4: every plank its own piece, clipped to the room (and round the stair well over it); a border
                # band along the walls in its own finish, mitred at the corners
                from . import floors as FL
                over_well = [void] if void and si >= 1 and _overlap(void, r) else []
                bw = (bord or {}).get("width_mm", 0)
                lay = FL.lay(pat, r, over_well, bw) if pat else None
                band, field = (lay["band"], lay["field"]) if lay else FL.border(r, bw, over_well)
                if not lay and field is not None and not field.is_empty:  # a border round a plain floor: the field is one board
                    field = [field] if field.geom_type == "Polygon" else [q for q in field.geoms if q.geom_type == "Polygon"]
                bfin = (bord or {}).get("finish") or ("walnut" if fin != "walnut" else "oak")
                if field or band:
                    ff = ops.pop()
                    kids = [P.node(f"Plank {i + 1}", [(m, False)], role="floor finish", material=FINISHES[fin])
                            for i, m in enumerate(FL.meshes(field or [], z, z + FIN))]
                    kids += [P.node(f"Border {i + 1}", [(m, False)], role="floor finish", material=FINISHES[bfin])
                             for i, m in enumerate(FL.meshes(band, z, z + FIN))]
                    note = lay["info"]["note"] if lay else f"plain floor with a {bw} mm border band in {FINISHES[bfin]['name'][3:]}"
                    bom = [{"type": "item", "item": note, "qty": lay["info"]["planks"] if lay else 1, "basis": "calculated"}]
                    if band:
                        bom.append({"type": "item", "item": f"Border band {bw} mm, {FINISHES[bfin]['name'][3:]}, mitred corners",
                                    "qty": len(band), "basis": "calculated"})
                    q_ = dict(ff["quantity"])
                    if over_well:
                        q_["note"] += ", less the stair well"
                        q_["value"] = round(FL._room(r, over_well).area / 1e6, 2)
                    ops.append({"op": "furniture", "name": ff["name"], "at": [0, 0, 0], "rot": 0, "tag": "AI Floor finishes",
                                "tree": P.node("Floor finish", children=kids, role="floor finish", bom=bom),
                                "item": {"type": "part", "category": ff["category"] + f" ({pat or 'plain'}{', border' if band else ''})",
                                         "kind": "finish", "quantity": q_}})
                    report.setdefault("floor_patterns", {})[rid] = note
                    patterned = True
            if _opening_cover(r, s["openings"]) >= 0.5:  # a passage zone inside a thick wall, not a room: floor finish only
                report["opening_zones"].append(rid)
                report["rooms"][-1]["opening_zone"] = True
                for op in ops[n0:]:
                    op["_zone"] = (si, ri)
                continue
            # the stair well: the ceiling under it (lowest storey) and the floor finish over it (next storey) stop at it
            well = [void] if void and _overlap(void, r) else []  # every storey: a stair rises from all but the top one
            if well and si >= 1 and not patterned and ops[-1]["name"].startswith("Floor finish"):  # floor finish over the well: rebuilt with the hole
                ff = ops.pop()
                ops.append({"op": "furniture", "name": ff["name"], "at": [0, 0, 0], "rot": 0, "tag": "AI Floor finishes",
                            "tree": P.node("Floor finish", children=[P.node("Floor board", [(b, False)], role="floor finish", material=FINISHES[fin])
                                                                     for b in _boards(r, well, z, z + FIN)], role="floor finish"),
                            "item": {"type": "part", "category": ff["category"], "kind": "finish",
                                     "quantity": {**ff["quantity"], "value": round((abs(_area(r)) - abs(_area(_clip(_clip(_clip(_clip(r, lambda q: q[0] - void[0]), lambda q: void[2] - q[0]),
                                                                                         lambda q: q[1] - void[1]), lambda q: void[3] - q[1]) or [(0, 0)] * 3))) / 1e6, 2),
                                                  "note": ff["quantity"]["note"] + ", less the stair well"}}})
            # a door or passage in the room's own wall has its centre on the outline (notched by the reveal): only an opening
            # whose centre lies well inside the outline is a lintel the cove or raft must keep clear of
            from shapely.geometry import LineString as _LS, Point as _Pt
            _edge = _LS(list(r) + [r[0]])
            lintels = [lb for lb in (_bbox(_gap_quad(o)) for o in s["openings"])
                       if _overlap(lb, r) and _edge.distance(_Pt((lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2)) > 250]  # passages crossing the outline
            holes = (well if si < len(storeys) - 1 else []) + lintels
            if holes and _orthogonal(r):
                ops.append({"op": "furniture", "name": f"Ceiling - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings",
                            "tree": P.node("Ceiling", children=[P.node("Ceiling paint", [(b, False)], role="ceiling", material=FINISHES["white_paint"])
                                                                for b in _boards(r, holes, z + H - 6, z + H)], role="ceiling"),
                            "item": {"type": "part", "category": "Ceiling (paint on slab soffit)", "kind": "ceiling"}})
            else:
                ops.append(_solid(f"Ceiling - {s['name']} {kind}", "Ceiling (paint on slab soffit)", slab(r, z + H - 6, z + H), "white_paint"))
            # wall lining (6 mm paint / plaster / marble) in the room's palette on every wall face: full height on the solid
            # wall, above doors, above and below windows, and returned into each window reveal (jambs and head) from the
            # frame to the room face. Each edge is split at the openings that lie on it (AI2c: an edge is not "all
            # opening" because its midpoint is). Skirting runs are recorded with the door / passage spans they stop at.
            skirt_edges, lining = [], []
            gaps = [(_gap_quad(o), o) for o in s["openings"]]
            pal = None if "walls" in dec["unresolved"] else dec["walls"]
            if pal:
                lined.add(id(r))
            # AI7-M5 (CI-010): one wall in its own finish: the longest edge facing the named side (or the longest edge)
            wf, feat_i = dec.get("wall_feature"), None
            if wf and pal:
                cand = []
                for i in range(len(r)):
                    p0, p1 = r[i], r[(i + 1) % len(r)]
                    L = math.dist(p0, p1)
                    if L < 600:
                        continue
                    nx, ny = (p1[1] - p0[1]) / L, -(p1[0] - p0[0]) / L
                    mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                    if inside((mid[0] + nx * 30, mid[1] + ny * 30), r):
                        nx, ny = -nx, -ny  # (nx, ny) points out of the room, towards the wall's side
                    side = ("E" if nx > 0 else "W") if abs(nx) > abs(ny) else ("N" if ny > 0 else "S")
                    if wf["side"] in ("longest", side):  # ranked by the solid wall left between its doors and windows
                        u0 = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
                        solid = sum(t1 - t0 for t0, t1 in _cut_spans(L, _edge_gaps(p0, u0, (-nx, -ny), L, gaps)))
                        cand.append((solid, i))
                feat_i = max(cand)[1] if cand else None
                report.setdefault("wall_features", {})[rid] = (f"{wf['side']} wall in {FINISHES[wf['finish']]['name'][3:]}" if feat_i is not None
                                                               else f"no {wf['side']} wall long enough: not applied")
            rails = {} if dec.get("panels") in PANEL_STYLES else dec.get("rails") or {}  # panelling carries its own dado
            rail_z = [(z + 900 - 25, z + 900 + 25, "Dado rail")] * bool(rails.get("dado")) + \
                     [(z + H - 300 - 20, z + H - 300 + 20, "Picture rail")] * bool(rails.get("picture"))
            rail_parts = []
            for i in range(len(r)):
                p0, p1 = r[i], r[(i + 1) % len(r)]
                L = math.dist(p0, p1)
                mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
                if L < 20:
                    skirt_edges.append(None)
                    continue
                nrm = ((p1[1] - p0[1]) / L, -(p1[0] - p0[0]) / L)
                if not inside((mid[0] + nrm[0] * 30, mid[1] + nrm[1] * 30), r):
                    nrm = (-nrm[0], -nrm[1])
                u_ = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
                at = lambda t: (p0[0] + u_[0] * t, p0[1] + u_[1] * t)  # noqa: E731

                def strip(t0, t1, d, z0, z1):  # the face from t0 to t1, d thick (d < 0: into the wall)
                    q0, q1 = at(t0), at(t1)
                    return slab([q0, q1, (q1[0] + nrm[0] * d, q1[1] + nrm[1] * d), (q0[0] + nrm[0] * d, q0[1] + nrm[1] * d)], z0, z1)
                spans = _edge_gaps(p0, u_, nrm, L, gaps)
                # on under windows; Q4: stops at a door's architrave (70 mm wide, lapping the frame by 10)
                skirt_edges.append(None if L < 120 else [(t0 - 25 - PLASTER_IN, t1 + 25 + PLASTER_IN) if o["kind"] == "door" else (t0, t1)
                                                         for t0, t1, o in spans if o["kind"] != "window"])
                if not pal:
                    continue
                for t0, t1 in _cut_spans(L, spans) if rail_z and i != feat_i else []:  # solid wall only (not the feature wall)
                    t0 = t0 + (PLASTER_IN + 20 if t0 < 1 else 0)  # butt joint at the corner: the next wall's rail runs past it
                    if t1 - t0 < 100:
                        continue
                    q0, q1 = at(t0), at(t1)
                    quad = [(q0[0] + nrm[0] * PLASTER_IN, q0[1] + nrm[1] * PLASTER_IN), (q1[0] + nrm[0] * PLASTER_IN, q1[1] + nrm[1] * PLASTER_IN),
                            (q1[0] + nrm[0] * (PLASTER_IN + 20), q1[1] + nrm[1] * (PLASTER_IN + 20)),
                            (q0[0] + nrm[0] * (PLASTER_IN + 20), q0[1] + nrm[1] * (PLASTER_IN + 20))]
                    rail_parts += [(nm_, slab(quad, z0, z1), round(t1 - t0)) for z0, z1, nm_ in rail_z]
                if i == feat_i:
                    pal_keep, pal = pal, wf["finish"]  # this wall only
                pieces = [(t0, t1, [(z + FIN, z + H - 6)]) for t0, t1 in _cut_spans(L, spans)]
                for t0, t1, o in spans:
                    head = o.get("head_mm") or (profile.get("door_head", 2100) if o["kind"] == "door" else profile.get("head", 2100) if o["kind"] == "window"
                                                else profile.get("passage_head", 2400))
                    pieces.append((t0, t1, [(z + head, z + H - 6)] + ([(z + FIN, z + o["sill_bottom"])] if o["kind"] == "window" else [])))
                    if o["kind"] == "window" and t1 - t0 > 20 and o.get("style") != "open":  # reveal returns from the frame to the room face
                        dep = -(o["thickness"] - o["frame_inner"])
                        rmat = pal["upper"] if isinstance(pal, dict) else pal
                        lining.append((strip(t0, t0 + PLASTER_IN, dep, z + o.get("sill_mm", profile.get("sill", 900)), z + head - PLASTER_IN), rmat))
                        lining.append((strip(t1 - PLASTER_IN, t1, dep, z + o.get("sill_mm", profile.get("sill", 900)), z + head - PLASTER_IN), rmat))
                        lining.append((strip(t0, t1, dep, z + head - PLASTER_IN, z + head), rmat))
                for t0, t1, bands in pieces:
                    for z0, z1 in bands:
                        if isinstance(pal, dict):  # e.g. bathroom: marble to 1200, paint above
                            lo_m, hi_m, sp = pal["lower"], pal["upper"], z + pal["split_mm"]
                            if z0 < sp:
                                lining.append((strip(t0, t1, PLASTER_IN, z0, min(z1, sp)), lo_m))
                            if z1 > sp:
                                lining.append((strip(t0, t1, PLASTER_IN, max(z0, sp), z1), hi_m))
                        else:
                            lining.append((strip(t0, t1, PLASTER_IN, z0, z1), pal))
                if i == feat_i:
                    pal = pal_keep
            if rail_parts:  # AI7-M5: hardwood rails, 50 x 20 (dado) and 40 x 20 (picture), painted to the trim
                ops.append({"op": "furniture", "name": f"Wall rails - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Finishes",
                            "tree": P.node("Wall rails", children=[P.node(f"{nm_} {k + 1}", [(m, False)], role="trim", material=FINISHES["white_paint"])
                                                                   for k, (nm_, m, _) in enumerate(rail_parts)], role="trim",
                                           bom=[{"type": "item", "item": f"{nm_}, hardwood, primed and painted", "unit": "m", "basis": "modelled",
                                                 "qty": round(sum(l_ for n2, _, l_ in rail_parts if n2 == nm_) / 1000, 2)}
                                                for nm_ in sorted({n2 for n2, _, _ in rail_parts})]),
                            "item": {"type": "part", "category": "Finish - wall rails", "kind": "finish"}})
                report.setdefault("wall_rails", {})[rid] = sorted({n2 for n2, _, _ in rail_parts})
            if lining:
                ops.append({"op": "furniture", "name": f"Wall finish - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Finishes",
                            "tree": P.node("Wall finish", children=[P.node("Wall lining", [(m, False)], role="wall finish", material=FINISHES[mat])
                                                                    for m, mat in lining], role="wall finish"),
                            "item": {"type": "part", "category": "Finish - wall lining", "kind": "finish"}})
            ceil = dec["ceiling"]
            if (PANEL_STYLES.get(dec.get("panels")) or (None, None))[1] == "beige_glass_bedroom":  # that recipe's ceiling is flat warm white (no cove), as the reference
                ceil = {**ceil, "type": "flat"}
            ctype = "flat" if "ceiling" in dec["unresolved"] else ceil["type"]
            wall_face = (_offset(r, PLASTER_IN) if pal else r) or r  # the finished wall face: ceilings start at the lining
            if _offset(wall_face, 300) is None and _orthogonal(wall_face):  # door reveals notch the outline: ceilings follow the wall planes
                wall_face = _room_rect(wall_face) or wall_face
            if ctype in ("cove", "false") and (well or lintels or not _orthogonal(r)):
                report["cove_unsupported"].append(rid)
                report["ceiling_notes"][rid] = ("stair well in the room" if well else "passage lintel inside the room outline" if lintels
                                                else "room outline not orthogonal")
                ctype = "flat"
            if ctype == "cove":
                cv = _cove(wall_face, z + H, s["name"], kind, ceil["width_mm"], ceil["drop_mm"])
                if cv is None:
                    report["cove_unsupported"].append(rid)
                    report["ceiling_notes"][rid] = f"room too small or narrow for a {ceil['width_mm']} mm cove"
                    ctype = "flat"
                else:
                    ops.append(cv)
                    centre, lights_in = _offset(wall_face, ceil["width_mm"] - 100), (wall_face, ceil["width_mm"] + 400)
                    if centre is None:  # ring fits but the raised centre board does not: no cove
                        ops.pop()
                        report["cove_unsupported"].append(rid)
                        report["ceiling_notes"][rid] = "raised centre does not fit the room outline"
                        ctype = "flat"
            if ctype == "false":
                centre, lights_in = wall_face, (wall_face, 600)
            if ctype == "flat":
                centre, lights_in = None, (r, 600)
            raft = None
            if ceil["type"] == "cove" and ctype == "flat" and lintels and not well and _orthogonal(r) and abs(_area(r)) >= 20e6:
                # a cove cannot run past a passage beam: an island ceiling instead (KNOWLEDGE_BASE, false ceilings): a raft
                # with rounded corners hung 120 mm under the slab, 900 mm off the walls, an LED line on its top edge
                from shapely.geometry import Polygon as _SP, box as _sbox
                xs_, ys_ = [q[0] for q in wall_face], [q[1] for q in wall_face]
                rb = (min(xs_) + RAFT_INSET, min(ys_) + RAFT_INSET, max(xs_) - RAFT_INSET, max(ys_) - RAFT_INSET)
                if rb[2] - rb[0] >= 1800 and rb[3] - rb[1] >= 1800 and _SP(wall_face).buffer(0).contains(_sbox(*rb)) \
                        and not any(lb[0] - 300 < rb[2] and rb[0] < lb[2] + 300 and lb[1] - 300 < rb[3] and rb[1] < lb[3] + 300 for lb in lintels):
                    raft = rb + (z + H - RAFT_DROP,)
                    w_, d_ = rb[2] - rb[0], rb[3] - rb[1]
                    raft_slab = g.translate(g.rounded_box(w_, d_, RAFT_THICK, 220, 6, rz=0), rb[0], rb[1], raft[4])
                    raft_led = g.translate(g.rounded_box(w_ - 80, d_ - 80, 10, 180, 6, rz=0), rb[0] + 40, rb[1] + 40, raft[4] + RAFT_THICK)
                    ops.append({"op": "furniture", "name": f"Island ceiling - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings",
                                "tree": P.node("Island ceiling", children=[
                                    P.node("Raft", [(raft_slab, False)], role="ceiling", material=FINISHES["gypsum"]),
                                    P.node("Raft LED line", [(raft_led, False)], role="emitter", material=FINISHES["led_emitter"])], role="ceiling",
                                    bom=[{"type": "item", "item": f"Island ceiling raft {round(w_)} x {round(d_)} mm, gypsum on GI frame, "
                                                                  f"rounded corners, LED strip {round(2 * (w_ + d_) / 1000, 1)} m on its top edge",
                                          "qty": 1, "basis": "estimate"}]),
                                "item": {"type": "part", "category": "Ceiling - island raft", "kind": "ceiling"}})
                    report["ceiling_notes"][rid] += "; an island ceiling raft instead"
            cdrop = ceil.get("drop_mm", 100) if ctype == "false" else CENTRE_DROP
            ceiling_z[id(r)] = z + H - cdrop if centre else z + H - 6
            feat_avoid = []
            if ceil.get("feature") and _orthogonal(r) and not well:  # AI7-M1: slats, baffles, beams or a layered board
                from . import ceilings as CL
                fx = CL.feature(wall_face, ceiling_z[id(r)], ceil["feature"], ceil.get("feature_finish"))
                if fx is None:
                    report["ceiling_notes"][rid] = (report["ceiling_notes"].get(rid, "") + f"; room too small for {ceil['feature']}").lstrip("; ")
                else:
                    ops.append({"op": "furniture", "name": f"Ceiling {ceil['feature']} - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0,
                                "tag": "AI Ceilings", "tree": fx["tree"],
                                "item": {"type": "part", "category": f"Ceiling - {ceil['feature']}", "kind": "ceiling"}})
                    feat_avoid = fx["avoid"]
                    if fx.get("soffit"):  # AI7-M7: a suspended grid or strip ceiling: the lights and cornice go to its underside
                        ceiling_z[id(r)] = fx["soffit"]
                    for lx0, ly0, lx1, ly1 in fx["linear"]:
                        from .detailing import profile_light
                        if ly0 == ly1:
                            ops.append({"op": "furniture", "name": f"Linear light - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0,
                                        "tag": "AI Lighting & Electrical", "tree": profile_light(lx0, lx1, ly0, ceiling_z[id(r)]),
                                        "item": {"type": "part", "category": "Lighting - linear", "kind": "lighting"}})
                    report["ceiling_notes"][rid] = (report["ceiling_notes"].get(rid, "") + "; " + fx["note"]).lstrip("; ")
            if any(e is not None for e in skirt_edges) and dec["skirting"] and "skirting" not in dec["unresolved"]:  # built once the furniture stands
                sk = dec["skirting"] if isinstance(dec["skirting"], dict) else {}
                skirt_jobs.append({"zone": (si, ri), "name": f"Skirting - {s['name']} {kind}", "z": z + FIN, "edges": skirt_edges,
                                   "face": (_offset(r, PLASTER_IN) if pal else r) or r, "profile": sk.get("profile", "bevel"), "height": sk.get("height_mm", 80)})
            if ctype in ("flat", "false") and kind not in ("bathroom", "garage") and any(e is not None for e in skirt_edges):
                # Q4: 90 mm cove cornice where the lined wall meets a flat or false ceiling, mitred at every corner
                from .detailing import _cornice_profile
                cz = ceiling_z[id(r)] - z
                skirt_jobs.append({"zone": (si, ri), "name": f"Cornice - {s['name']} {kind}", "z": z, "kind": "Cornice", "height": 90,
                                   "edges": [None if e is None else [] for e in skirt_edges], "face": (_offset(r, PLASTER_IN) if pal else r) or r,
                                   "prof": _cornice_profile("cove", 90, cz), "material": "gypsum", "profile": "cove",
                                   "bom_item": "Cornice 90 x 90 mm gypsum cove, mitred corners", "no_obstacles": True})
            # lights: a downlight grid (<= 1500 mm apart, >= 600 mm from the walls); recessed into a gypsum board with a
            # void above it (cove centre / false ceiling, cut-outs in the board), surface-mounted on a painted slab soffit
            # P1 lighting design (lumen method): N = E x A / (lumens x UF x MF) downlights for the room's target
            # illuminance; a cove supplies about 30 % of a cove room's ambient light. The grid is opened up (wider steps)
            # until it holds no more than N, so the ceiling reads as designed, not as an office grid.
            area_m2 = abs(_area(r)) / 1e6
            lux = LUX.get(kind, 150) * {"dim": 0.6, "bright": 1.4}.get((dec.get("light") or {}).get("level"), 1.0)  # AI4 NL: light level
            need = max(1, math.ceil(lux * area_m2 / (DL_LUMENS * UF * MF) * (COVE_SHARE if ctype == "cove" and centre else 1.0)))
            options = [_light_points(*lights_in, step=st_) for st_ in range(900, 4001, 100)]  # 900: small rooms can reach their lux
            grid, note = min(options, key=lambda gn: (abs(len(gn[0]) - need), -len(gn[0])))  # nearest to N, ties: brighter
            if kind == "shaft":
                grid, note = [], None  # a service shaft gets no lighting
            lt = dec.get("lighting") or {}  # AI5: the room's lighting decision (from a reference image or the user)
            if lt.get("downlights") == "none":
                grid, note = [], None
            elif lt.get("downlights") == "few":
                grid = grid[::2]  # every other point of the designed grid: a softer, darker room
            if lt.get("pendants") and kind not in ("dining", "shaft", "bathroom") and abs(_area(r)) > 6e6:
                pc = SP(r).representative_point() if not centre else SP(centre).centroid
                pz = z + H - cdrop if centre else ceiling_z[id(r)]  # a suspended grid / strip ceiling: from its underside
                ops.append({"op": "furniture", "tree": pendant(pc.x, pc.y, pz, max(500, pz - z - 2100)), "name": "Pendant",
                            "at": [0, 0, 0], "rot": 0, "tag": "AI Lighting & Electrical", "_zone": (si, ri),
                            "item": {"type": "part", "category": "Lighting", "kind": "lighting"}})
                pendant_at[id(r)].append((pc.x, pc.y))
            if lt.get("wall_lights") and _orthogonal(r):
                xs, ys = [q[0] for q in r], [q[1] for q in r]
                bx0, by0, bx1, by1 = min(xs) + PLASTER_IN, min(ys) + PLASTER_IN, max(xs) - PLASTER_IN, max(ys) - PLASTER_IN
                horiz = bx1 - bx0 >= by1 - by0
                ys_, xs_ = [("y", by1, -1, bx0, bx1), ("y", by0, 1, bx0, bx1)], [("x", bx1, -1, by0, by1), ("x", bx0, 1, by0, by1)]
                spans = ys_ + xs_ if horiz else xs_ + ys_  # the longer walls first
                for ax, f0, sg, lo, hi in spans:  # the longest wall with no opening near the two lights
                    alongs = (lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3)
                    near = [o for o in s["openings"] if abs((o["centre"][1] if ax == "y" else o["centre"][0]) - f0) < 400
                            and any(abs((o["centre"][0] if ax == "y" else o["centre"][1]) - al) < o["width"] / 2 + 300 for al in alongs)]
                    if near:
                        continue
                    for al in alongs:
                        ops.append({"op": "furniture", "tree": wall_light((ax, f0, sg), al, z + 1800), "name": "Wall light", "at": [0, 0, 0],
                                    "rot": 0, "tag": "AI Lighting & Electrical", "_zone": (si, ri),
                                    "item": {"type": "part", "category": "Lighting", "kind": "lighting"}})
                    break
            # a room too small for the lights it needs (600 mm from every wall leaves room for one) gets brighter ones
            lm = DL_LUMENS if not grid or len(grid) >= need else math.ceil(DL_LUMENS * need / len(grid) / 50) * 50
            report.setdefault("lighting", {})[rid] = {"type": kind, "area_m2": round(area_m2, 1), "target_lux": lux, "downlights": len(grid),
                                                     "lumens_each": lm, "design_lux": round(len(grid) * lm * UF * MF / max(area_m2, 0.1)),
                                                     "plus": "cove LED" if ctype == "cove" and centre else None}
            if note:
                report["ceiling_notes"].setdefault(rid, note)
            pts = [p for p in grid if all(math.dist(p, q) >= 300 for q in pendant_at[id(r)])
                   if not any(fa[0] <= p[0] <= fa[2] and fa[1] <= p[1] <= fa[3] for fa in feat_avoid)
                   if not any(lb[0] - 300 < p[0] < lb[2] + 300 and lb[1] - 300 < p[1] < lb[3] + 300 for lb in lintels)
                   if not (sr and void and s is not storeys[-1] and void[0] - 300 < p[0] < void[2] + 300 and void[1] - 300 < p[1] < sr["rect"][3] + 300)]
            if centre:
                zc = z + H - cdrop
                hatch = _hatch_spot(centre, pts) if ctype == "false" else None  # Q7: access to the ceiling void
                cut = [(p[0] - 38, p[1] - 38, p[0] + 38, p[1] + 38) for p in pts] + ([hatch] if hatch else [])  # 76 mm cut-outs
                ops.append({"op": "furniture", "name": f"{'Cove centre board' if ctype == 'cove' else 'False ceiling'} - {s['name']} {kind}",
                            "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings",
                            "tree": P.node("Ceiling board", children=[P.node("Gypsum board", [(b, False)], role="ceiling", material=FINISHES["gypsum"])
                                                                      for b in _boards(centre, cut, zc, zc + 12)], role="ceiling",
                                           bom=[{"type": "item", "item": f"Gypsum board ceiling {round(abs(_area(centre)) / 1e6, 2)} m2, 12.5 mm, "
                                                 f"{len(cut)} downlight cut-outs, GI framing to be detailed", "qty": 1, "basis": "estimate"}]),
                            "item": {"type": "part", "category": "Ceiling - board", "kind": "ceiling"}})
                secs, chans, glen = _framing(centre, pts, zc + 12, hatch)
                if secs or chans:  # Q7: GI framing on the board, clear of every light and the hatch
                    ops.append({"op": "furniture", "name": f"Ceiling framing - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings",
                                "tree": P.node("GI framing", children=[P.node("Ceiling section", [(m, False)], role="framing", material=FINISHES["aluminium"]) for m in secs]
                                               + [P.node("Intermediate channel", [(m, False)], role="framing", material=FINISHES["aluminium"]) for m in chans],
                                               role="framing", bom=[{"type": "item", "item": f"GI ceiling sections {CEIL_SECTION} x {CEIL_SECTION_H} at {CEIL_PITCH} "
                                                                     f"c/c and intermediate channels at {INTER_PITCH} c/c", "qty": glen, "unit": "m", "basis": "modelled"}]),
                                "item": {"type": "part", "category": "Ceiling - framing", "kind": "ceiling"}})
                if hatch:  # 600 mm access panel: a gypsum lid in an aluminium frame, flush with the board
                    hx0, hy0, hx1, hy1 = hatch
                    fr = [g.box(hx0, hy0, zc, hx1, hy0 + 20, zc + 12), g.box(hx0, hy1 - 20, zc, hx1, hy1, zc + 12),
                          g.box(hx0, hy0 + 20, zc, hx0 + 20, hy1 - 20, zc + 12), g.box(hx1 - 20, hy0 + 20, zc, hx1, hy1 - 20, zc + 12)]
                    ops.append({"op": "furniture", "name": f"Access panel - {s['name']} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings",
                                "tree": P.node("Access panel", children=[P.node("Hatch frame", [(m, False)], role="ceiling", material=FINISHES["aluminium"]) for m in fr]
                                               + [P.node("Hatch lid", [(g.box(hx0 + 22, hy0 + 22, zc, hx1 - 22, hy1 - 22, zc + 12), False)], role="ceiling",
                                                         material=FINISHES["gypsum"])], role="ceiling",
                                               bom=[P.hardware("Ceiling access panel 600 x 600 mm, aluminium frame, gypsum lid", 1, modelled=True)]),
                                "item": {"type": "part", "category": "Ceiling - access panel", "kind": "ceiling"}})
                    report.setdefault("access_panels", []).append(rid)
            for p in pts:
                on_raft = raft and raft[0] + 150 < p[0] < raft[2] - 150 and raft[1] + 150 < p[1] < raft[3] - 150
                tree = downlight(p[0], p[1], z + H - cdrop) if centre else surface_downlight(p[0], p[1], raft[4] if on_raft else ceiling_z[id(r)])
                ops.append({"op": "furniture", "tree": tree, "name": "Downlight", "at": [0, 0, 0], "rot": 0,
                            "tag": "AI Lighting & Electrical", "item": {"type": "part", "category": "Lighting", "kind": "lighting"}})
            report["placed"][f"room:{kind}"] += 1
            for op in ops[n0:]:
                op["_zone"] = (si, ri)

    # AI7-M4: the floor across every open passage (a door has its stone threshold): the rooms' own finish when both
    # sides match, a black granite saddle where two finishes meet. Before this the passage showed the bare slab.
    from shapely.geometry import Polygon as _SPg
    for si, s in enumerate(storeys):
        for o in s["openings"]:
            if o["kind"] != "passage":
                continue
            gp = _SPg(_gap_quad(o)).buffer(0)
            if gp.area < 1e4 or any(_SPg(r).buffer(0).intersection(gp).area > 0.5 * gp.area for r in s["rooms"]) or \
                    (void and si >= 1 and _overlap(void, _gap_quad(o))):
                continue  # a passage zone that is a room of its own (thick wall) has its finish; none over the stair well
            sides = [decided[id(r)] for r in s["rooms"] if id(r) in decided and _SPg(r).buffer(0).distance(gp) < 20]
            fins_ = {d_["floor"] for d_ in sides if "floor" not in d_["unresolved"]}
            if not fins_:
                continue
            fin_ = fins_.pop() if len(fins_) == 1 else "granite_black"
            what = "continuous with both rooms" if fin_ != "granite_black" else "saddle where two floor finishes meet"
            ops.append(_solid(f"Floor transition - {o.get('ref', 'passage')}", f"Floor finish - {FINISHES[fin_]['name'][3:]}",
                              slab(_gap_quad(o), s["z"], s["z"] + FIN), fin_, f"passage floor, {what}",
                              qty={"value": round(gp.area / 1e6, 3), "unit": "m2", "basis": "modelled", "note": f"passage {o.get('ref', '')}, {what}"}))
            report.setdefault("floor_transitions", {})[o.get("ref", "passage")] = what

    # furniture from the plan blocks, rebuilt by the generators
    tables = [it for it in items if it["kind"] in ("dining_table", "coffee_table", "side_table", "desk")]
    for it in items:
        k, c, w, d, st, room = it["kind"], it["c"], it["w"], it["d"], it["storey"], it["room"]
        z = st["z"] + FIN
        long_, short = max(w, d), min(w, d)
        tree, item = None, None
        if room is None and k not in ("paving",):
            report["skipped"][f"{it['block']} (outside any room)"] += 1
            continue
        sty = decided[id(room)]["style"] if room is not None else spec["style"]
        if k in ("bed", "bed_single"):
            r, item = _gen("bed", {"size": "single"} if k == "bed_single" else {"size": "custom", "mattress_width": round(short - 150),
                                                                                       "mattress_length": round(long_ - 190)}, lod, sty)
            back = _nearest_wall(c, room, _axes(w, d))
        elif k in ("sofa", "loveseat"):
            r, item = _gen("sofa_straight", {"width": round(long_), "depth": round(short), **({"seats": 2} if k == "loveseat" else {})}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k == "armchair":
            aw, ad = round(min(w, 950)), round(min(d, 950))
            # owner references: boucle swivel tub chairs in modern rooms, cane-sided chairs in japandi / scandi / mid-century
            atpl = "armchair_swivel" if sty in ("contemporary", "modern") and min(aw, ad) >= 720 else                 "armchair_cane" if sty in ("japandi", "scandinavian", "mid_century") and aw >= 660 and ad >= 660 else                 "armchair_tub" if aw >= 620 and ad >= 600 else "armchair"  # a curved tub chair wherever one fits: the block armchair only in a tight spot
            if atpl == "armchair_tub":
                aw, ad = min(aw, 800), min(ad, 780)
            r, item = _gen(atpl, {"width": aw, "depth": ad}, lod, sty)
            tgt = min(tables, key=lambda t: math.dist(t["c"], c)) if tables else None
            back = _unit((c[0] - tgt["c"][0], c[1] - tgt["c"][1])) if tgt and math.dist(tgt["c"], c) < 2500 else \
                _nearest_wall(c, room, ((1, 0), (-1, 0), (0, 1), (0, -1)))
        elif k == "dining_table":
            r, item = _gen("dining_table", {"seats": 8, "length": round(long_), "depth": round(short)}, lod, sty)
            back = (0, 1) if w >= d else (1, 0)
        elif k in ("coffee_table", "side_table"):
            r, item = _gen("coffee_table", {"length": round(long_), "depth": round(short), **({"height": 500} if k == "side_table" else {})}, lod, sty)
            back = (0, 1) if w >= d else (1, 0)
        elif k == "desk":
            r, item = _gen("desk", {"width": round(long_), "depth": round(short)}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k in ("dining_chair", "office_chair"):
            r, item = _gen("dining_chair" if k == "dining_chair" else "office_chair", {}, lod, sty)
            want = "dining_table" if k == "dining_chair" else "desk"
            tgt = min((t for t in tables if t["kind"] == want), key=lambda t: math.dist(t["c"], c), default=None)
            back = _unit((c[0] - tgt["c"][0], c[1] - tgt["c"][1])) if tgt else (0, 1)
            if tgt:  # axis-aligned facing (chairs stand square to the table / desk edge)
                back = (math.copysign(1, back[0]), 0) if abs(back[0]) > abs(back[1]) else (0, math.copysign(1, back[1]))
        elif k == "bedside":
            bw = round(min(long_, short))
            if sty in ("contemporary", "modern", "neoclassical") and 350 <= bw <= 550:  # a round drum / stone bedside (references)
                r, item = _gen("bedside_round", {"width": bw}, lod, sty)
            else:
                r, item = _gen("bedside", {"width": round(long_), "depth": round(short)}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k == "tv_unit":
            r, item = _gen("tv_unit", {"width": round(min(max(long_, 900), 3000)), "depth": round(min(max(short, 350), 600))}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k == "wardrobe":  # the plan's footprint, the standard height
            r, item = _gen("wardrobe", {"width": round(min(max(long_, 600), 3600)), "depth": round(min(max(short, 450), 700))}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k == "shelves":
            r, item = _gen("bookcase", {"width": round(long_), "depth": round(short), "height": 2000}, lod, sty)
            back = _nearest_wall(c, room, _axes(d, w))
        elif k == "wc":
            tree, back = FX.toilet(lod), _nearest_wall(c, room, ((1, 0), (-1, 0), (0, 1), (0, -1)))
        elif k == "basin":
            vw = min(round(long_), 1200)  # the vanity unit's range; a longer drawn vanity is noted, not a failed build
            if vw < round(long_):
                _GEN_NOTES.append(f"basin vanity: width {round(long_)} -> {vw} mm (unit range up to 1200)")
            tree, back = FX.basin_vanity(vw, round(short), lod), _nearest_wall(c, room, _axes(d, w))
        elif k == "shower":  # a corner shower: the tree's +y to the nearest wall, its +x (the screen's open end) to the other
            dirs = sorted(((1, 0), (-1, 0), (0, 1), (0, -1)), key=lambda v: _ray(c, room, v))
            back = dirs[0]
            side_ = next(v for v in dirs[1:] if v[0] * back[0] + v[1] * back[1] == 0)
            if (back[1], -back[0]) != side_:
                back = side_
            tree = FX.shower(round(short))
        elif k == "table_lamp":
            under = [o for o in items if o["kind"] in ("bedside", "desk") and abs(o["c"][0] - c[0]) < o["w"] / 2 + 150 and abs(o["c"][1] - c[1]) < o["d"] / 2 + 150]
            z += 560 if under and under[0]["kind"] == "bedside" else 750 if under else 0
            tree, back = FX.table_lamp(lod), (0, 1)
        elif k == "floor_lamp":
            tree, back = FX.floor_lamp(lod), (0, 1)
        elif k == "plant":
            tree, back = FX.plant(round(long_), lod), (0, 1)
        elif k == "kitchen_island":  # the bar (stool) side faces the block's rot + 90 deg: rot 0 = stools to +y
            tree = FX.kitchen_island(round(long_), 1000, lod)
            ra = math.radians(it.get("rot", 0) + 90)
            back = (round(math.cos(ra)), round(math.sin(ra)))
        else:
            report["skipped"][it["block"]] += 1
            continue
        if tree is None:
            tree = r["tree"]
        if k == "tv_unit":  # the screen on the wall above the unit: 65" in a living room, a 2.7 m projection screen in a theatre
            theatre = (decided.get(id(room)) or {}).get("type") == "theatre"
            tree = FX.with_screen(tree, 2700 if theatre else 1450, 600 if theatre else None)
        if k in ("bed", "bed_single", "sofa", "loveseat"):
            tree = _decorate(tree, k, lod, sty)
        extra = []
        perp = (-back[1], back[0])
        half = (long_ if k in ("bed", "bed_single") else short) / 2  # depth of the item along `back`
        wall = _ray(c, room, back) if room else 1e9
        if room is not None and id(room) in lined and wall - half < PLASTER_IN + 1:  # Q9: off the 6 mm lining (1 mm clear)
            c = (c[0] - back[0] * (PLASTER_IN + 1 - (wall - half)), c[1] - back[1] * (PLASTER_IN + 1 - (wall - half)))
            wall = PLASTER_IN + 1 + half
        if room is not None and id(room) in lined:  # Q9: and off the side walls' linings
            side = (short if k in ("bed", "bed_single") else long_) / 2
            for dvec in (perp, (-perp[0], -perp[1])):
                gap_ = _ray(c, room, dvec) - side
                if gap_ < PLASTER_IN + 1:
                    c = (c[0] - dvec[0] * (PLASTER_IN + 1 - gap_), c[1] - dvec[1] * (PLASTER_IN + 1 - gap_))
        deco = room is not None and bool(PANEL_STYLES.get((decided.get(id(room)) or {}).get("panels"), (None, None))[1])  # a feature wall takes this place
        if k in ("bed", "bed_single", "sofa") and wall - half < 150 and not deco:
            # feature wall: a fluted walnut panel on the wall behind, the item pulled forward to stand against it
            wp = (c[0] + back[0] * wall, c[1] + back[1] * wall)
            probe = (wp[0] - back[0] * 60, wp[1] - back[1] * 60)
            lo_s = -_ray(probe, room, (-perp[0], -perp[1])) + 10  # free span along the wall, from the probe
            hi_s = _ray(probe, room, perp) - 10
            off = PLASTER_IN + 1 if id(room) in lined else 0  # Q9: the panel stands on the 6 mm lining, not in it
            ph = 2400 if k != "sofa" else 1100
            for o in st["openings"]:  # Q9: a feature panel stops short of a window (its stone sill projects into the room)
                if o["kind"] != "window" or ph <= o.get("sill_bottom", 880) - 20:
                    continue
                v = (o["centre"][0] - wp[0], o["centre"][1] - wp[1])
                if abs(v[0] * back[0] + v[1] * back[1]) > o["thickness"] / 2 + 60:
                    continue  # not in this wall
                t_ = v[0] * perp[0] + v[1] * perp[1]
                a_, b_ = t_ - o["width"] / 2 - 40, t_ + o["width"] / 2 + 40
                if b_ <= 0:
                    lo_s = max(lo_s, b_)
                elif a_ >= 0:
                    hi_s = min(hi_s, a_)
                else:
                    lo_s, hi_s = 0, 0  # the item stands in front of the window: no panel
            want = (long_ if k == "sofa" else short) + 900
            pw = min(want, 2 * min(-lo_s, hi_s)) if lo_s < 0 < hi_s else 0
            if pw > 600:
                extra.append(place(FX.slatted_panel(round(pw), ph, lod=lod, material="rosewood" if k != "sofa" else "walnut"),
                                   (wp[0] - back[0] * (17 + off), wp[1] - back[1] * (17 + off)),
                                   back, st["z"] + FIN))
                shift = 34 + off - (wall - half) if wall - half < 34 + off else 0
                c = (c[0] - back[0] * shift, c[1] - back[1] * shift)
            aw = round(min(1400, long_ * 0.6))
            over_opening = any(  # L4: art never hangs over a window or door in the wall behind the sofa
                abs((o["centre"][0] - wp[0]) * back[0] + (o["centre"][1] - wp[1]) * back[1]) <= o["thickness"] / 2 + 60
                and abs((o["centre"][0] - wp[0]) * perp[0] + (o["centre"][1] - wp[1]) * perp[1]) < aw / 2 + o["width"] / 2 + 100
                for o in st["openings"])
            if k == "sofa" and not over_opening:
                extra.append(place(FX.art(aw, 800), (wp[0] - back[0] * 50, wp[1] - back[1] * 50), back, st["z"] + 1300))
            elif k == "sofa":
                report["skipped"]["art over the sofa (a window or door in that wall)"] += 1
            if k in ("bed", "bed_single"):  # bench at the foot of the bed if there is floor for it
                bc = (c[0] - back[0] * (half + 80 + 210), c[1] - back[1] * (half + 80 + 210))
                doors_ = [o_["centre"] for o_ in st["openings"] if o_["kind"] in ("door", "passage")]
                if inside(bc, room) and _ray(bc, room, (-back[0], -back[1])) > 800 and all(math.dist(bc, d_) > 1700 for d_ in doors_):  # door clear: 1.2 m + half the bench
                    extra.append(place(FX.bench(round(min(1300, short - 200)), lod=lod), bc, back, st["z"] + FIN))
        if k in ("coffee_table", "side_table", "dining_table"):  # styling on the table top
            top = st["z"] + FIN + {"coffee_table": 420, "side_table": 500, "dining_table": 750}[k]
            ax = (1, 0) if w >= d else (0, 1)
            sgn_ = -1
            lamps = [o_["c"] for o_ in items if o_["kind"] in ("table_lamp", "floor_lamp") and o_["storey"] is st]
            vp = lambda sg: (c[0] + sg * ax[0] * long_ / 5 * (k != "dining_table"), c[1] + sg * ax[1] * long_ / 5 * (k != "dining_table"))
            if lamps and k != "dining_table":  # Q9: the vase goes to the end away from a lamp, and is left out under one
                sgn_ = max((-1, 1), key=lambda sg: min(math.dist(vp(sg), q) for q in lamps))
            spot = vp(sgn_)
            if k == "dining_table":  # Q9: between two pendants, never under a shade
                pp = _pendant_points(it)
                if len(pp) >= 2:
                    spot = ((pp[0][0] + pp[1][0]) / 2, (pp[0][1] + pp[1][1]) / 2)
            if not lamps or min(math.dist(spot, q) for q in lamps) > 350:
                extra.append(place(FX.vase(260 if k != "dining_table" else 320, lod), spot, (0, 1), top))
            if k == "coffee_table":
                extra.append(place(FX.books(lod), vp(-sgn_), (0, 1), top))
            if k == "dining_table":  # three pendants over the table, shade bottoms 1.5 m above the floor
                for px, py in _pendant_points(it):
                    cz = ceiling_z.get(id(room), st["z"] + H - 6)  # the finished ceiling (board or painted soffit)
                    extra.append({"op": "furniture", "tree": pendant(px, py, cz, H - 1500 - (st["z"] + H - cz)),
                                  "name": "Pendant", "at": [0, 0, 0], "rot": 0, "tag": "AI Lighting & Electrical",
                                  "item": {"type": "part", "category": "Lighting", "kind": "lighting"}})
        cz_ = ceiling_z.get(id(room), st["z"] + H - 6) if room else st["z"] + H - 6
        lamp_item = {"type": "part", "category": "Lighting - pendant", "kind": "lighting"}
        if k == "bed" and room and sty not in ("neoclassical", "contemporary"):  # a globe pendant each side of the bed head, shade bottoms 1.5 m above the floor
            perp = (-back[1], back[0])
            L_, Wd_ = abs(back[0]) * w + abs(back[1]) * d, abs(back[0]) * d + abs(back[1]) * w
            for sg in (-1, 1):
                p_ = (c[0] + back[0] * (L_ / 2 - 200) + perp[0] * sg * (Wd_ / 2 + 330), c[1] + back[1] * (L_ / 2 - 200) + perp[1] * sg * (Wd_ / 2 + 330))
                cd_ = (decided.get(id(room)) or {}).get("ceiling") or {}
                from shapely.geometry import LineString as _LS2, Point as _Pt2
                cz_p = cz_
                if cd_.get("type") == "cove" and _LS2(list(room) + [room[0]]).distance(_Pt2(p_)) < cd_.get("width_mm", 420) + 60:
                    cz_p = cz_ - cd_.get("drop_mm", 220)  # over the cove ring: the rod starts under its board
                dr = cz_p - st["z"] - 1500 - 180
                if inside(p_, room) and dr >= 300:
                    extra.append({"op": "furniture", "tree": AT.globe_pendant_cluster(1, lod, drop=dr), "name": "Pendant - bedside", "at": [round(p_[0], 1), round(p_[1], 1), round(cz_p, 1)],
                                  "rot": 0, "tag": "AI Lighting & Electrical", "item": lamp_item})
        if k == "bed" and room and sty in ("neoclassical", "contemporary") and wall < 1e8:  # wall sconces each side of the bed head (styles that ask for them)
            perp2 = (-back[1], back[0])
            Wd2 = abs(back[0]) * d + abs(back[1]) * w
            for sg in (-1, 1):
                sx, sy = c[0] + back[0] * (wall - 15) + perp2[0] * sg * (Wd2 / 2 + 330), c[1] + back[1] * (wall - 15) + perp2[1] * sg * (Wd2 / 2 + 330)
                if inside((sx - back[0] * 60, sy - back[1] * 60), room):
                    extra.append({"op": "furniture", "tree": AT.wall_sconce(lod), "name": "Wall light - bedside sconce", "at": [round(sx, 1), round(sy, 1), round(st["z"] + FIN + 1550, 1)],
                                  "rot": round(math.degrees(math.atan2(-back[0], back[1])), 2), "tag": "AI Lighting & Electrical", "item": lamp_item})
        if k == "coffee_table" and room:  # a three-globe cluster over the coffee table, lowest shade 2.1 m above the floor
            dr = cz_ - st["z"] - 2100 - 180
            if dr >= 150:
                extra.append({"op": "furniture", "tree": AT.globe_pendant_cluster(3, lod, drop=dr), "name": "Pendant - cluster", "at": [round(c[0], 1), round(c[1], 1), round(cz_, 1)],
                              "rot": 0 if w >= d else 90, "tag": "AI Lighting & Electrical", "item": lamp_item})
        op = place(tree, c, back, z)
        op["item"] = item or {"type": "furniture", "template": k, "status": "fixture"}
        op["_zone"] = _zone_of(storeys, st, room)
        ops.append(op)
        for e in extra:
            e["_zone"] = op["_zone"]
            e.setdefault("item", {"type": "part", "category": "Styling - Decor", "kind": "styling"})
            e.setdefault("tag", "AI Styling")
        ops += extra
        report["placed"][k] += 1
        report["placed"]["decor"] += len(extra)

    # kitchen: a base-unit run with wall units along the longest kitchen wall clear of openings
    for s in storeys:
        for r in s["rooms"]:
            if typed.get(id(r)) == "kitchen":
                for op in _kitchen(r, s, FIN, lod, report, decided[id(r)]["style"], H):
                    op["_zone"] = _zone_of(storeys, s, r)
                    ops.append(op)

    # styling: rugs under beds and seating groups; curtains at the windows of living rooms, bedrooms and studies, hung
    # OPEN (L1, interior styling practice): a drape stacked each side of the glass, so the window and its daylight read
    rug_m, cur_m, rod_m = S.materials()
    for it in items:
        if it["kind"] in ("bed", "coffee_table", "dining_table") and it["room"]:
            m = {"bed": 600, "coffee_table": 1300, "dining_table": 750}[it["kind"]]  # seating: the group's front legs on the rug
            c, w, d, room = it["c"], it["w"], it["d"], it["room"]
            xs, ys = [p[0] for p in room], [p[1] for p in room]
            rx0, ry0 = max(c[0] - w / 2 - m, min(xs) + 300), max(c[1] - d / 2 - m, min(ys) + 300)
            rx1, ry1 = min(c[0] + w / 2 + m, max(xs) - 300), min(c[1] + d / 2 + m, max(ys) - 300)
            if rx1 - rx0 >= 1200 and ry1 - ry0 >= 900:
                op = S.rug((rx0, ry0, rx1, ry1), (0, 0), rug_m)
                op["at"][2] = it["storey"]["z"] + FIN
                op["_zone"] = _zone_of(storeys, it["storey"], room)
                ops.append(op)
                report["placed"]["rug"] += 1
    for s in storeys:
        for o in s["openings"]:
            if o["kind"] != "window" or not o["inside_sign"]:
                continue
            w, t = o["width"], o["thickness"]
            stack = 300  # the rod runs past the opening so the open drapes stack mostly on the wall, not the glass
            span = w + 2 * stack
            n = o["dir"]
            ins = (o["u"][0] * o["inside_sign"], o["u"][1] * o["inside_sign"])  # into the room
            mid = o["centre"]
            face = (mid[0] + ins[0] * (t / 2 + S.CURTAIN_OFF_MM), mid[1] + ins[1] * (t / 2 + S.CURTAIN_OFF_MM))
            room = next((rm for rm in s["rooms"] if inside(face, rm)), None)
            if typed.get(id(room)) in ("kitchen", "bathroom", "landing", "hall", "garage", "shaft", "utility", "pantry", "wardrobe", "theatre"):
                report["skipped"]["curtains (kitchen, bathroom or circulation: none, by practice)"] += 1
                continue
            # curtain frame: x along the wall, y into the room
            xdir = (ins[1], -ins[0])
            org = (face[0] - xdir[0] * span / 2, face[1] - xdir[1] * span / 2)
            # furniture standing in the curtain band (a desk under the window): hang the curtain clear above it, or not
            band = [(org[0] + xdir[0] * a_ + ins[0] * b_, org[1] + xdir[1] * a_ + ins[1] * b_) for a_ in (0, span)
                    for b_ in (0, S.CURTAIN_DEPTH_MM)]
                    # four corners of the band in plan
            bx0, by0 = min(p[0] for p in band), min(p[1] for p in band)
            bx1, by1 = max(p[0] for p in band), max(p[1] for p in band)
            under = [it for it in items if it["storey"] is s and it["kind"] not in ("table_lamp", "plant")
                     and abs(it["c"][0] - (bx0 + bx1) / 2) < (it["w"] + bx1 - bx0) / 2 and abs(it["c"][1] - (by0 + by1) / 2) < (it["d"] + by1 - by0) / 2]
            bottom = 15.0
            if under:
                tops = {"desk": 750, "bedside": 560, "bed": 1100, "sofa": 850, "loveseat": 850, "shelves": 2000, "basin": 1070, "wc": 780}
                bottom = max(tops.get(it["kind"], 900) for it in under) + 40
                if bottom > profile.get("sill", 900) + 20:
                    report["skipped"]["curtains (tall furniture in front of the window)"] += 1
                    continue
            # hung high (the references): the rod 280 mm under the ceiling, never lower than 150 mm above the window head
            top = min(H - 60, max(profile.get("head", 2100) + 150, H - 280))
            cdec_ = (decided.get(id(room)) or {}).get("ceiling") or {}
            limit_ = H - 10 - (cdec_.get("drop_mm", 220) if cdec_.get("type") == "cove" and cdec_.get("drop_mm") else 0)  # the drapes hang under a cove
            top = min(top, limit_ - 130)
            h = top - 40 - bottom
            pw = round(max(350.0, stack + w * 0.12))  # each open drape: the stack plus 12 % of the glass
            panel = AT.drape(pw, h)
            rk = typed.get(id(room))
            if rk in ("dining", "study", "office"):  # blinds by room: roman over the dining window, venetian in a study
                sill_, head_ = profile.get("sill", 900), profile.get("head", 2100)
                bh = (head_ - sill_ + 200) / 0.7
                kids = [P.node("Window blind", [], children=[AT.window_dressing("roman" if rk == "dining" else "venetian", span, w, bh)], role="blind", at=(stack, 40, sill_ - 100))]
                ops.append({"op": "furniture", "tree": P.node("Blind", children=kids, role="blind"), "name": f"Curtains - {o['ref']} blind",
                            "_zone": _zone_of(storeys, s, room),
                            "at": [round(org[0], 2), round(org[1], 2), s["z"] + FIN], "rot": round(math.degrees(math.atan2(xdir[1], xdir[0])), 3),
                            "tag": "AI Styling", "item": {"type": "part", "category": "Styling - Blinds", "kind": "styling"}})
                report["placed"]["blinds"] += 1
                continue
            kids = [P.node(f"Curtain - {sd}", [(panel, True)], at=(x, 0, bottom), role="curtain", material=cur_m, k=P.key("curtain", pw, h))
                    for sd, x in (("left", 0), ("right", span - pw))]
            # a full-width sheer behind the drapes, floor length: daylight through it, the window never bare
            # (between the open drapes, inside the curtain band already checked clear of sills, panels and furniture)
            kids.append(P.node("Sheer curtain", [(S.pleats(span - 2 * pw, h, depth=45, fold_mm=60.0), True)], at=(pw, 30, bottom), role="curtain",
                               material=FINISHES["sheer_white"], k=P.key("sheer", round(span - 2 * pw), round(h))))
            kids.append(P.node("Pelmet", [(AT.pelmet(span, max(60, min(170, limit_ - (h + bottom + 60))), 150), False)], at=(0, 0, h + bottom + 60), role="curtain", material=FINISHES["paint_warm_white"], k=P.key("pelmet", round(span))))
            kids.append(P.node("Curtain rod", [(g.frustum((0, S.CURTAIN_DEPTH_MM / 2, h + bottom + 40), (span, S.CURTAIN_DEPTH_MM / 2, h + bottom + 40), 12, 12, 16), True)],
                               role="curtain rod", material=rod_m, k=P.key("rod", span)))
            ops.append({"op": "furniture", "tree": P.node("Curtains", children=kids, role="curtains"), "name": f"Curtains - {o['ref']}",
                        "_zone": _zone_of(storeys, s, room),
                        "at": [round(org[0], 2), round(org[1], 2), s["z"] + FIN], "rot": round(math.degrees(math.atan2(xdir[1], xdir[0])), 3),
                        "tag": "AI Styling", "item": {"type": "part", "category": "Styling - Curtains", "kind": "styling"}})
            report["placed"]["curtains"] += 1
    # skirting: profiled, mitred at corners, on the finished wall face; stops at door openings and behind anything
    # standing against the wall (casework, panels) - furniture positions are never moved for it
    _decor(ops, storeys, typed, lined, FIN, H, lod, report)  # Q11 review: fuller rooms (before the skirting finds obstacles)
    _panelling(ops, storeys, decided, FIN, H, lod, report)  # design "panels": wall mouldings on the free wall spans
    _beams(ops, storeys, profile, decided, typed, H, FIN, lod, report)  # dropped beams and columns at feature walls: furr / clad / tray / dummy / pilaster
    _ai4_rooms(ops, storeys, decided, typed, lined, FIN, H, lod, report)  # AI4 NL, after the panels: feature walls and track lights exist by then
    obstacles = _floor_obstacles(ops)
    for job in skirt_jobs:
        op = _skirting(job, [] if job.get("no_obstacles") else obstacles)
        if op:
            ops.append(op)
    report["circulation"] = _circulation(ops, obstacles)
    report["circulation"].update(_fronts(ops))  # AI8: furniture shutters and drawers opened through their full travel

    # eye-level views, composed by interior-photography practice (L1, docs/mastery/KNOWLEDGE_BASE.md): one per main
    # room type, in the room of that type with the best view. Corner shot: the camera stands 0.25-1 m off a wall with
    # its back to it, eye 1.2 m, level (verticals stay vertical), 55 deg vertical field (24 mm full frame). The whole
    # 74 deg frame must be open: 9 sight rays, none cut short by a wall, jamb or tall piece near the camera, and deep on
    # average, so a doorway or a near wall never fills the frame. Score: the room's principal pieces (sofa, bed, table,
    # kitchen, vanity, shower: 3) and accents (1) in frame; minus pieces cut off in the foreground (< 1.3 m) and a
    # principal piece too close (< 1.8 m); plus depth.
    MAIN = ("sofa", "bed", "dining", "kitchen", "vanity", "shower", "wardrobe", "desk", "tv", "bench", "armchair")
    HERO = {"bedroom": ("bed",), "living": ("sofa", "loveseat", "armchair"), "dining": ("dining table", "dining"),  # each view's subject
            "kitchen": ("kitchen", "sink", "hob"), "study": ("desk",), "bathroom": ("vanity", "basin", "shower"), "theatre": ("sofa",)}
    views, best_of = [], {}
    for si, s in enumerate(storeys):
        for ri, r in enumerate(s["rooms"]):
            kind = typed.get(id(r))
            if kind in ("room", "garage", "landing", "wardrobe", "utility", "pantry", "shaft", None) or abs(_area(r)) < 6e6:
                continue
            items, fronts, features = [], [], []  # features: centres of this room's feature walls
            for o in ops:
                if o.get("_zone") == (si, ri) and o["op"] == "furniture" and o["name"].startswith("Feature wall"):
                    from .furniture.catalog import tree_bounds as _tb  # the view should show the room's designed wall
                    flo, fhi = _tb(o["tree"])
                    fc, fs = math.cos(math.radians(o["rot"])), math.sin(math.radians(o["rot"]))
                    fx, fy = (flo[0] + fhi[0]) / 2, (flo[1] + fhi[1]) / 2
                    features.append((fx * fc - fy * fs + o["at"][0], fx * fs + fy * fc + o["at"][1]))
                if o.get("_zone") != (si, ri) or o["op"] != "furniture" or (o.get("item") or {}).get("kind") in ("lighting", "finish", "ceiling", "trim", "structure"):
                    continue
                nm = o["name"].lower()
                if nm.startswith(("wall finish", "floor finish", "ceiling", "cove", "false ceiling", "skirting", "cornice", "access panel", "curtains", "rug")):
                    continue
                from .furniture.catalog import tree_bounds
                lo, hi = tree_bounds(o["tree"])
                c_, s_ = math.cos(math.radians(o["rot"])), math.sin(math.radians(o["rot"]))
                cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
                items.append(((cx * c_ - cy * s_ + o["at"][0], cx * s_ + cy * c_ + o["at"][1]), 3 if any(m in nm for m in MAIN) else 1,
                              max(hi[0] - lo[0], hi[1] - lo[1]) / 2, nm))
                # the way a sofa or a bed faces (its back is the tree's +y): a view from behind it shows its back
                fronts.append((s_, -c_) if ("sofa" in nm or "loveseat" in nm or nm.split()[-1:] == ["bed"] or " bed " in f" {nm} ") else None)
            xs, ys = [p[0] for p in r], [p[1] for p in r]
            # everything standing on this storey (the stair too, which belongs to the shell): the eye keeps 400 mm from
            # it, and anything over 1 m high blocks the view
            from shapely.geometry import LineString, Point as SPoint, Polygon as SPoly
            from .furniture.catalog import tree_bounds as tb_
            solid_ = []
            for o in ops:
                if o["op"] != "furniture" or "tree" not in o or (o.get("_zone") or (None,))[0] != si:
                    continue
                if (o.get("item") or {}).get("kind") in ("lighting", "finish", "ceiling", "trim") or o["name"].startswith(
                        ("Wall finish", "Floor finish", "Ceiling", "Cove", "False ceiling", "Skirting", "Cornice", "Rug", "Curtains", "External render", "Plinth")):
                    continue
                lo_, hi_ = tb_(o["tree"])
                c2, s2 = math.cos(math.radians(o["rot"])), math.sin(math.radians(o["rot"]))
                q = [(x * c2 - y * s2 + o["at"][0], x * s2 + y * c2 + o["at"][1]) for x, y in ((lo_[0], lo_[1]), (hi_[0], lo_[1]), (hi_[0], hi_[1]), (lo_[0], hi_[1]))]
                if hi_[2] + o["at"][2] > s["z"] + 200:
                    solid_.append((SPoly(q).buffer(0), hi_[2] + o["at"][2] - s["z"] > 1000))
            room_poly = SPoly(r)
            diag = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
            near_min, mean_min = min(1800.0, 0.4 * diag), min(3200.0, 0.55 * diag)  # small rooms: in proportion
            eyes = [(x, y) for x in range(int(min(xs)) + 250, int(max(xs)) - 249, 250) for y in range(int(min(ys)) + 250, int(max(ys)) - 249, 250)
                    if inside((x, y), r) and all(pl.distance(SPoly([(x - 1, y - 1), (x + 1, y - 1), (x + 1, y + 1)])) > 400 for pl, tall in solid_)]
            tall_ = [pl for pl, tall in solid_ if tall]

            def sight(e, d, L):  # room depth along d, cut short by the first tall object
                ln = LineString([e, (e[0] + d[0] * L, e[1] + d[1] * L)])
                hits = [ln.intersection(pl) for pl in tall_ if ln.intersects(pl)]
                return min([L] + [math.dist(e, (h.coords[0] if h.geom_type == "Point" else list(h.geoms)[0].coords[0]) if h.geom_type != "LineString" else h.coords[0])
                                  for h in hits if not h.is_empty])

            def ray_at(e, deg):
                d_ = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
                return sight(e, d_, _ray(e, r, d_))
            best = None
            for strict in (True, False):  # corner shots first; anywhere on free floor only if no corner frames the room
                for e in eyes:
                    wall_gap = room_poly.exterior.distance(SPoint(e))
                    if strict and not 250 <= wall_gap <= 1000:
                        continue
                    for deg in range(0, 360, 5):
                        d = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
                        if strict and _ray(e, r, (-d[0], -d[1])) > 1200:
                            continue  # the camera stands with its back to a wall, looking into the room
                        fan = [ray_at(e, deg + a_) for a_ in (-35, -26, -17, -8, 0, 8, 17, 26, 35)]  # the whole 74 deg frame
                        if min(fan) < near_min * (0.75 if not strict else 1) or sum(fan) / len(fan) < mean_min:
                            continue  # a near wall, a door jamb or a tall object would fill part of the frame
                        score, nearest_main, fore = 0.0, None, 0
                        hero_seen = not any(any(h in it[3] for h in HERO.get(kind, ())) for it in items)  # nothing to show: free
                        framed = []  # (signed angle, half angle, distance, is the subject, is small) of pieces in frame
                        behind = 0
                        for (c, w, rad, nm_), front in zip(items, fronts):
                            v = (c[0] - e[0], c[1] - e[1])
                            dist = math.hypot(*v)
                            if front and dist < 6000 and d[0] * front[0] + d[1] * front[1] > 0.8 and (v[0] * d[0] + v[1] * d[1]) > 0:
                                behind += 1  # in front of the lens and facing away from it
                            ang = abs(math.degrees(math.atan2(v[0] * d[1] - v[1] * d[0], v[0] * d[0] + v[1] * d[1])))
                            half_ang = math.degrees(math.atan2(rad, max(dist, 1)))
                            small = rad < 250 or any(t in nm_ for t in ("art", "mirror", "vase", "lamp", "plant", "rug"))
                            hero = any(h in nm_ for h in HERO.get(kind, ()))
                            if not (small or hero) and dist < min(2500.0, 0.35 * diag) and ang - half_ang < 37 < ang + half_ang:  # "near" scales with the room
                                fore += 1  # a near piece straddles the frame edge: cut off in the foreground
                                continue
                            if ang > 37 or dist > 9000:
                                continue
                            if dist < (1300 if small or hero else 1800):
                                fore += 1  # too near the lens: a large piece within 1.8 m dominates the foreground
                                continue
                            score += w * (1.2 - ang / 74)  # nearer the centre of the frame counts more
                            framed.append((math.degrees(math.atan2(v[0] * d[1] - v[1] * d[0], v[0] * d[0] + v[1] * d[1])), half_ang, dist, hero, small))
                            if ang <= 30 and any(h in nm_ for h in HERO.get(kind, ())):
                                hero_seen = True
                            if w == 3:
                                nearest_main = dist if nearest_main is None else min(nearest_main, dist)
                        if not hero_seen:
                            continue  # a bedroom view shows the bed, a living view the seating: the room's subject in frame
                        for a_, ha_, d_, is_hero, is_small in framed:  # a large piece standing in front of the subject hides it
                            if not (is_hero or is_small) and any(h_ and dh > d_ + 500 and abs(a_ - ah) < ha_ + hh * 0.6
                                                                 for ah, hh, dh, h_, _ in framed):
                                fore += 1
                        if strict and (fore or behind):
                            continue  # a piece cut off in the foreground, or a sofa seen from behind: only if nothing else frames the room
                        if nearest_main is not None and nearest_main < 1800:
                            score -= 1.5  # the principal piece too close: it fills the frame instead of the room
                        score -= 4.0 * fore  # a cut-off piece spoils the frame more than any extra piece in it adds
                        score -= 3.0 * behind  # the back of a sofa or a bed head is not the room's best side
                        for fc_ in features:  # the feature wall well inside the frame, far enough to read whole
                            fv = (fc_[0] - e[0], fc_[1] - e[1])
                            fd = math.hypot(*fv)
                            if fd > 2500 and (fv[0] * d[0] + fv[1] * d[1]) / fd > 0.9:
                                score += 6.0
                        score += min(sum(fan) / len(fan), 7000) / 2500  # a deep, open frame reads the room
                        if best is None or score > best[0]:
                            best = (score, e, d)
                if best:
                    break
            if best and (kind not in best_of or best[0] > best_of[kind][0]):
                best_of[kind] = (best[0], s, best[1], best[2])
    for kind, (score, s, e, d) in best_of.items():  # L1: eye 1.2 m, level camera, 55 deg vertical (24 mm full frame)
        views.append({"name": f"{s['name']} {kind}", "eye": [e[0], e[1], s["z"] + 1200],
                      "target": [e[0] + d[0] * 3000, e[1] + d[1] * 3000, s["z"] + 1200], "fov": 55, "score": round(score, 2)})
    # a room wholly inside the stair well has no floor (upper storey) or no ceiling (lower storey) left: those parts are
    # dropped and the room is reported as open to the well (AI11 GEO-002 caught the empty parts after AI7-M6)
    def _empty(o):
        if o.get("mesh") is not None:
            return not o["mesh"].get("v")
        return "tree" in o and not any(vs for _, vs, _ in world_meshes(o["tree"]))
    gone = [o for o in ops if o["name"].startswith(("Floor finish", "Ceiling")) and _empty(o)]
    if gone:
        ops[:] = [o for o in ops if not any(o is g_ for g_ in gone)]
        report["open_to_stair_well"] = sorted(o["name"] for o in gone)
    report["views_extra"] = _more_views(storeys, typed, H)  # AI10: an axonometric per storey and a walkthrough path
    report["views_extra"] += _detail_views(ops, storeys)  # AI10: close-ups of the key pieces
    report["skipped"] = dict(report["skipped"])
    report["placed"] = dict(report["placed"])
    report["adjusted"] = list(_GEN_NOTES)  # plan blocks resized to a generator's range
    report["organisation"] = _organise(ops, storeys, typed, {k: d.get("name") for k, d in decided.items()})
    from . import validation  # V1: every rule over the finished build, with evidence
    report["validation"] = validation.run(ops, report)
    from . import coohom_plan  # I1: the same plan in Coohom's public floor-plan import schema (metres)
    coohom = coohom_plan.export(storeys, H, profile.get("sill", 900), profile.get("head", 2100))
    return {"operations": ops, "report": report, "views": views, "coohom": coohom, "design": spec,
            "storeys": [{"name": s["name"], "z": s["z"], "top": s["z"] + H} for s in storeys]}


DETAILS = (("Custom bed", "bed"), ("Bed", "bed"), ("Kitchen base cabinet", "kitchen counter"), ("Wardrobe", "wardrobe"),
           ("3-seat sofa", "sofa"), ("Dining table", "dining table"), ("Basin vanity", "vanity"), ("Desk", "desk"), ("Staircase", "stair"))


def _detail_views(ops, storeys, limit=8):
    """AI10: detail close-ups: the first of each key piece (bed, kitchen counter, wardrobe, sofa, dining table, vanity,
    desk, stair) seen square-on from its front at 1.3 m eye height, 1.2-2.4 m away and never outside its room, with
    a narrow 40 degree lens. [{name, kind: "detail", eye, target, fov}]"""
    from shapely.geometry import Point, Polygon as SPg
    from .documents import _meshes as _m
    rooms = [(s["z"], SPg(r).buffer(0)) for s in storeys for r in s["rooms"]]
    out, seen = [], set()
    for op in ops:
        hit = next((lab for pre, lab in DETAILS if op["name"].startswith(pre)), None)
        if not hit or hit in seen or op.get("op") != "furniture":
            continue
        group = [op] if hit != "kitchen counter" else             [o for o in ops if o["name"].startswith("Kitchen base cabinet") and (o.get("rot") or 0) == (op.get("rot") or 0)]  # the whole run, one wall
        vs = [v for o in group for vv, _, _ in _m(o) for v in vv]
        if not vs:
            continue
        lo = [min(v[i] for v in vs) for i in range(3)]
        hi = [max(v[i] for v in vs) for i in range(3)]
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]
        a = math.radians(op.get("rot") or 0)
        front = (math.sin(a), -math.cos(a))  # the piece's local -y (its front), turned with it
        if hit == "stair":
            front = (0.0, -1.0)
        room = next((pg for z0, pg in rooms if pg.contains(Point(c[0], c[1])) and z0 - 100 <= lo[2] <= z0 + 600), None)
        if room is None:
            continue
        half_depth = abs(front[0]) * (hi[0] - lo[0]) / 2 + abs(front[1]) * (hi[1] - lo[1]) / 2
        eye = None
        for d in (2400, 2000, 1600, 1200):  # the farthest stand-off that keeps the camera 300 mm inside the room
            p = (c[0] + front[0] * (half_depth + d), c[1] + front[1] * (half_depth + d))
            if room.buffer(-300).contains(Point(p)):
                eye = p
                break
        if eye is None:
            continue
        floor = min(z0 for z0, pg in rooms if pg is room)
        seen.add(hit)
        out.append({"name": f"Detail - {hit}", "kind": "detail", "eye": [round(eye[0]), round(eye[1]), round(floor + 1300)],
                    "target": [round(c[0]), round(c[1]), round(min(hi[2], floor + 1300) * 0.5 + c[2] * 0.5)], "fov": 40})
        if len(out) >= limit:
            break
    return out


def _more_views(storeys, typed, H):
    """AI10: per storey an axonometric (parallel projection, from the south-west, above the walls) and one walkthrough
    path on the ground floor: from the room the main entrance opens into, room centre to doorway to room centre, every
    room reached through the openings (breadth first), eye 1.6 m. Rooms with no way in are left out of the path."""
    from shapely.geometry import LineString, Polygon as SPg
    out = []
    for s in storeys:
        if not s["rooms"]:
            continue
        xs = [p[0] for r in s["rooms"] for p in r]
        ys = [p[1] for r in s["rooms"] for p in r]
        c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, s["z"] + H / 2)
        d = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        out.append({"name": f"{s['name']} axonometric", "kind": "axonometric", "eye": [c[0] - d, c[1] - d, c[2] + 1.2 * d],
                    "target": [c[0], c[1], c[2]], "parallel": True, "height": round(d * 0.75)})
    s = storeys[0]
    polys = [SPg(r).buffer(0) for r in s["rooms"]]
    links = collections.defaultdict(list)  # room index -> [(other room, opening centre)]
    entry = None
    for o in s["openings"]:
        if o["kind"] not in ("door", "passage"):
            continue
        gap = SPg(_gap_quad(o)).buffer(30)
        near = [i for i, pg in enumerate(polys) if pg.intersects(gap)]
        if o.get("exterior") and near and entry is None:
            entry = near[0]
        for a in near:
            for b in near:
                if a != b:
                    links[a].append((b, tuple(o["centre"])))
    if entry is None or not polys:
        return out
    seen, order, path = {entry}, [entry], []
    queue = collections.deque([entry])
    via = {}
    while queue:
        a = queue.popleft()
        for b, c in links[a]:
            if b not in seen:
                seen.add(b)
                via[b] = (a, c)
                order.append(b)
                queue.append(b)
    eye = s["z"] + 1600

    def centre(i):
        p = polys[i].representative_point()
        return [round(p.x), round(p.y), eye]
    path.append(centre(entry))
    parents = {via[b][0] for b in order[1:]}
    service = ("bathroom", "wardrobe", "utility", "pantry", "shaft", "room", None)
    order = [order[0]] + [b for b in order[1:] if b in parents or typed.get(id(s["rooms"][b])) not in service]  # no dead-end service rooms
    for b in order[1:]:  # each new room reached from its parent through the doorway
        a, c = via[b]
        path += [centre(a), [round(c[0]), round(c[1]), eye], centre(b)]
    names = [typed.get(id(s["rooms"][i])) or "room" for i in order]
    out.append({"name": f"{s['name']} walkthrough", "kind": "walkthrough", "path": path, "rooms": names, "eye_mm": 1600})
    return out


def _room_rect(poly):
    """The wall-plane rectangle of an orthogonal outline notched by door reveals: each side is the line carrying the most
    wall length. None when the outline is not close to that rectangle (an L or U room keeps its own outline)."""
    from shapely.geometry import Polygon as SP
    xs, ys = collections.Counter(), collections.Counter()
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if abs(a[0] - b[0]) < 3:
            xs[round(a[0])] += abs(a[1] - b[1])
        elif abs(a[1] - b[1]) < 3:
            ys[round(a[1])] += abs(a[0] - b[0])
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    lo_x, hi_x = [k for k in xs if k < cx], [k for k in xs if k > cx]
    lo_y, hi_y = [k for k in ys if k < cy], [k for k in ys if k > cy]
    if not (lo_x and hi_x and lo_y and hi_y):
        return None
    x0, x1 = max(lo_x, key=xs.get), max(hi_x, key=xs.get)
    y0, y1 = max(lo_y, key=ys.get), max(hi_y, key=ys.get)
    rect = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ra, pa = abs((x1 - x0) * (y1 - y0)), abs(SP(poly).area)
    return rect if pa > 0 and abs(ra - pa) / pa < 0.12 else None


def _cove(face, ceiling, storey, kind, width=420, drop=220):
    """Cove ceiling for any orthogonal or polygonal room outline `face` (the finished wall face): a 12 mm gypsum ring
    `width` wide dropped `drop` below the soffit (one mitred board per wall), an upturned lip on its inner edge and an
    LED strip in the pocket behind the lip washing the raised centre board (built separately, CENTRE_DROP below the
    soffit). None when the outline cannot take a ring of this width."""
    inner = _offset(face, width)
    lip_in = _offset(face, width + 12)
    led_out, led_in = _offset(face, width - 60), _offset(face, width - 30)
    if not all((inner, lip_in, led_out, led_in)):
        return None
    zb = ceiling - drop
    kids = [P.node("Cove board", [(m, False)], role="ceiling", material=FINISHES["gypsum"]) for m in _band(face, inner, zb, zb + 12)]
    kids += [P.node("Cove lip", [(m, False)], role="ceiling", material=FINISHES["gypsum"]) for m in _band(inner, lip_in, zb + 12, zb + 90)]
    kids += [P.node("LED strip", [(m, False)], role="emitter", material=FINISHES["led_emitter"]) for m in _band(led_out, led_in, zb + 12, zb + 22)]
    ch_o, ch_i = _offset(face, width - 66), _offset(face, width - 24)  # Q7: aluminium channel walls either side of the strip
    if ch_o and ch_i:
        kids += [P.node("LED channel", [(m, False)], role="ceiling", material=FINISHES["aluminium"]) for m in _band(ch_o, led_out, zb + 12, zb + 30)]
        kids += [P.node("LED channel", [(m, False)], role="ceiling", material=FINISHES["aluminium"]) for m in _band(led_in, ch_i, zb + 12, zb + 30)]
    perim = round(sum(math.dist(inner[i], inner[(i + 1) % len(inner)]) for i in range(len(inner))) / 1000, 2)
    return {"op": "furniture", "name": f"Cove ceiling - {storey} {kind}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceiling",
            "tree": P.node("Cove ceiling", children=kids, role="ceiling",
                           bom=[{"type": "item", "item": f"Cove ceiling ring {width} mm, LED strip {perim} m (warm white, light set in renderer)",
                                 "qty": 1, "basis": "estimate"}]),
            "item": {"type": "part", "category": "Ceiling - cove", "kind": "ceiling"}}


def _unit(v):
    L = math.hypot(*v) or 1.0
    return (v[0] / L, v[1] / L)


def _merge(meshes):
    out = g.Mesh()
    for m in meshes:
        for f in m.f:
            out.poly([m.v[i] for i in f])
    return out


def _kitchen(room, s, fin, lod, report, style=None, H=2800):
    """Base units (600 mm) and wall units along the longest side of the kitchen with no opening in front of it."""
    xs, ys = [p[0] for p in room], [p[1] for p in room]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    sides = {"S": ((x0, y0), (1, 0), (0, -1), x1 - x0), "N": ((x1, y1), (-1, 0), (0, 1), x1 - x0),
             "W": ((x0, y1), (0, -1), (-1, 0), y1 - y0), "E": ((x1, y0), (0, 1), (1, 0), y1 - y0)}

    over = {}  # side -> along-spans of windows high enough for the counter to run under (sill >= 1000 mm)

    def blocked(side):
        start, along, back, L = sides[side]
        for o in s["openings"]:
            c = o["centre"]
            v = (c[0] - start[0], c[1] - start[1])
            if abs(v[0] * back[0] + v[1] * back[1]) < o["thickness"] / 2 + 400 and -300 < v[0] * along[0] + v[1] * along[1] < L + 300:
                if o["kind"] == "window" and o.get("sill", 0) >= 1000:  # the classic sink window: the base run passes under it
                    a = v[0] * along[0] + v[1] * along[1]
                    over.setdefault(side, []).append((a - o["width"] / 2, a + o["width"] / 2))
                    continue
                return True
        return False
    free = [sd for sd in sides if not blocked(sd)]
    if not free:
        report["skipped"]["kitchen (every wall has an opening)"] += 1
        return []
    side = max(free, key=lambda sd: sides[sd][3])
    start, along, back, L = sides[side]
    n = int((L - 100) // 600)
    from .furniture.catalog import tree_bounds

    out = []
    for k in range(n):
        for tpl in ("kitchen_base", "kitchen_wall"):
            r, item = _gen(tpl, {}, lod, style)
            cx = start[0] + along[0] * (50 + 300 + k * 600) - back[0] * (300 + PLASTER_IN + 1)  # Q9: off the plaster (1 mm clear)
            cy = start[1] + along[1] * (50 + 300 + k * 600) - back[1] * (300 + PLASTER_IN + 1)
            blo, bhi = tree_bounds(r["tree"])
            depth = bhi[1] - blo[1]
            cx += back[0] * (300 - depth / 2)
            cy += back[1] * (300 - depth / 2)
            op = place(r["tree"], (cx, cy), back, s["z"] + fin)
            op["item"] = item
            out.append(op)
    report["placed"]["kitchen units"] += 2 * n
    spans = over.get(side, [])
    under = [k for k in range(n) if any(a - 50 < 50 + k * 600 + 300 < b + 50 for a, b in spans)]  # modules under the window
    res = _kitchen_fit_out(out, n, s, fin, H, report, sink_at=under[len(under) // 2] if under else None)
    if under:  # no wall cabinet in front of the glass
        skip = {id(out[2 * k + 1]) for k in range(n) if any(a - 50 < 50 + (k + 1) * 600 and 50 + k * 600 < b + 50 for a, b in spans)}
        res = [o for o in res if id(o) not in skip]
        report["placed"]["kitchen units"] -= len(skip)
    return res


def _kitchen_fit_out(out, n, s, fin, H, report, sink_at=None):
    """P2: a working kitchen on the unit run (ops alternate base, wall per 600 mm module): a sink and a hob set into the
    counter, a chimney hood in place of the wall unit over the hob, a fridge in place of the last module, a tiled
    backsplash between counter and wall units, and LED task light under the wall units. Each piece is built in its
    unit's own frame (counter top at 850, wall side at y = 600 / 350) and placed with that unit."""
    if n < 3:
        return out
    steel, black, chrome = FINISHES["brushed_steel"], FINISHES["black_metal"], FINISHES["chrome"]
    bases, walls = out[0::2], out[1::2]
    sink_k, hob_k = max(0, n // 3 - 1), n - 2 if n >= 4 else n - 1
    fridge_k = n - 1 if n >= 5 else None
    hob_k = hob_k - 1 if fridge_k is not None and hob_k == fridge_k else hob_k
    if sink_at is not None and sink_at not in (hob_k, fridge_k):
        sink_k = sink_at  # the sink under the window
    elif sink_at is not None and sink_at == hob_k and hob_k > 0:
        sink_k, hob_k = sink_at, max(0, sink_at - 2)  # never the hob under a window (curtain / draught); keep a landing between
    extra = []

    def unit_op(ref, name, tree, cat):
        return {"op": "furniture", "name": name, "tree": tree, "at": list(ref["at"]), "rot": ref["rot"], "_zone": ref.get("_zone"),
                "item": {"type": "part", "category": cat, "kind": "fixture"}}
    sink = P.node("Sink", children=[P.node("Sink rim", [(g.box(90, 60, 850, 510, 500, 860), False)], role="sanitaryware", material=steel),
                                    P.node("Sink bowl", [(g.box(120, 90, 860, 480, 470, 861), False)], role="sanitaryware", material=black),
                                    P.node("Sink tap", [(g.frustum((300, 540, 861), (300, 540, 1130), 16, 12, 16), True),
                                                        (g.frustum((300, 540, 1110), (300, 380, 1120), 9, 9, 12), True)], role="hardware", material=chrome)],
                  role="sink", bom=[{"type": "item", "item": "Stainless sink 420 x 440 mm with pull-out mixer (bowl not cut into the model counter)", "qty": 1, "basis": "estimate"}])
    extra.append(unit_op(bases[sink_k], "Kitchen sink", sink, "Kitchen - sink"))
    rings = [(g.frustum((x, y, 856), (x, y, 862), 55, 50, 24), True) for x, y in ((170, 170), (430, 170), (170, 410), (430, 410))]
    hob = P.node("Hob", children=[P.node("Hob glass", [(g.box(30, 50, 850, 570, 530, 856), False)], role="appliance", material=black),
                                  P.node("Burners", rings, role="appliance", material=steel)],
                 role="hob", bom=[{"type": "item", "item": "4-burner glass hob 600 mm", "qty": 1, "basis": "estimate"}])
    extra.append(unit_op(bases[hob_k], "Kitchen hob", hob, "Kitchen - hob"))
    flue_top = H - 6 - 100 - fin  # stops under the cornice
    hood = P.node("Chimney hood", children=[P.node("Hood canopy", [(g.box(0, -150, 1550, 600, 343, 1650), False)], role="appliance", material=steel),
                                            P.node("Hood flue", [(g.box(170, 143, 1650, 430, 343, flue_top), False)], role="appliance", material=steel)],
                  role="hood", bom=[{"type": "item", "item": "Chimney hood 600 mm, ducted", "qty": 1, "basis": "estimate"}])
    drop = {id(walls[hob_k])}
    extra.append(unit_op(walls[hob_k], "Kitchen chimney", hood, "Kitchen - chimney"))
    if fridge_k is not None:
        fr = P.node("Fridge", children=[P.node("Fridge body", [(g.box(5, 0, 0, 595, 600, 1850), False)], role="appliance", material=steel),
                                        P.node("Fridge handle", [(g.box(520, -30, 900, 540, 0, 1500), False)], role="handle", material=black)],
                    role="fridge", bom=[{"type": "item", "item": "Refrigerator 600 mm, 1850 mm high", "qty": 1, "basis": "estimate"}])
        extra.append(unit_op(bases[fridge_k], "Refrigerator", fr, "Kitchen - fridge"))
        drop |= {id(bases[fridge_k]), id(walls[fridge_k])}
    tile = FINISHES["porcelain_white"]
    for k in range(n):
        if k == fridge_k:
            continue
        b = bases[k]
        extra.append(unit_op(b, "Backsplash", P.node("Backsplash", [(g.box(0, 600.05, 850, 600, 600.95, 1450), False)], role="wall finish", material=tile),
                             "Kitchen - backsplash"))
        if k != hob_k:
            extra.append(unit_op(walls[k], "Under-cabinet light", P.node("Under-cabinet LED", [(g.box(20, 300, 1442, 580, 320, 1450), False)], role="emitter",
                                                                      material=FINISHES["led_emitter"]), "Lighting"))
    report["placed"]["kitchen fit-out"] += len(extra)
    return [o for o in out if id(o) not in drop] + extra


# ---- Q1: model organisation -----------------------------------------------------------------------------------------
# Every part gets one system tag (what it is) and a place in the hierarchy  House / <Storey> / <Room or Shell> / part
# (where it is). The storey and zone containers carry their own tags, so a part is shown only when its system, storey
# and zone tags are all visible: category, storey and room visibility all work from the Tags panel.
SYSTEMS = "ARCHITECT AI - Systems"
STOREYS = "ARCHITECT AI - Storeys"
ZONES = "ARCHITECT AI - Rooms"
SYSTEM_TAGS = ("AI Walls", "AI Structure", "AI Stairs", "AI Doors", "AI Windows", "AI Floor finishes", "AI Wall finishes",
               "AI Ceilings", "AI Trim", "AI Lighting", "AI Furniture", "AI Joinery", "AI Sanitary", "AI Soft furnishings", "AI Decor")


def _zone_of(storeys, s, room):
    k = storeys.index(s)
    return (k, next((j for j, r in enumerate(s["rooms"]) if r is room), None) if room is not None else None)


def _system(op):
    n, item = op["name"], op.get("item") or {}
    tpl = str(item.get("template", ""))
    rules = (("Walls - ", "AI Walls"), ("Wall niche ", "AI Walls"), ("Sill wall ", "AI Walls"), ("Lintel ", "AI Structure"), ("Floor slab ", "AI Structure"),
             ("Roof slab", "AI Structure"), ("Gable roof", "AI Structure"), ("Hip roof", "AI Structure"), ("Shed roof", "AI Structure"), ("Barrel roof", "AI Structure"), ("Beam ", "AI Structure"), ("Doorway frame ", "AI Doors"), ("Column ", "AI Structure"), ("Chajja ", "AI Structure"), ("Plinth", "AI Structure"),
             ("Facade ", "AI Facade"), ("Louvres over ", "AI Facade"), ("Entrance canopy", "AI Facade"),
             ("Parapet", "AI Structure"), ("Coping", "AI Structure"), ("Roof screed", "AI Structure"), ("Staircase", "AI Stairs"), ("Door ", "AI Doors"), ("Window ", "AI Windows"),
             ("Floor finish ", "AI Floor finishes"), ("Wall finish ", "AI Wall finishes"), ("External render ", "AI Wall finishes"), ("Ceiling ", "AI Ceilings"), ("Cove ceiling ", "AI Ceilings"), ("Cove centre board ", "AI Ceilings"), ("False ceiling ", "AI Ceilings"),
             ("Ceiling framing ", "AI Ceilings"), ("Access panel ", "AI Ceilings"), ("Skirting ", "AI Trim"), ("Cornice ", "AI Trim"), ("Downlight", "AI Lighting"), ("Pendant", "AI Lighting"), ("Curtains", "AI Soft furnishings"), ("Rug ", "AI Soft furnishings"),
             ("Walk-in shower", "AI Sanitary"), ("Kitchen sink", "AI Sanitary"), ("Kitchen hob", "AI Furniture"),
             ("Kitchen chimney", "AI Furniture"), ("Refrigerator", "AI Furniture"), ("Backsplash", "AI Wall finishes"),
             ("Under-cabinet light", "AI Lighting"), ("Mirror", "AI Decor"), ("Potted plant", "AI Decor"), ("Wall art", "AI Decor"))
    for prefix, tag in rules:
        if n.startswith(prefix):
            return tag
    if tpl in ("table_lamp", "floor_lamp"):
        return "AI Lighting"
    if tpl.startswith("kitchen") or tpl == "basin" or n.startswith("Kitchen") or n.startswith("Basin vanity"):
        return "AI Joinery"
    if tpl == "wc":
        return "AI Sanitary"
    if item.get("kind") == "styling" or tpl == "plant":
        return "AI Decor"
    return "AI Furniture"


def _organise(ops, storeys, typed, names=None):
    """Tag, place and name every operation (in place); returns the organisation report."""
    labels = []  # room labels per storey: Bedroom, Bedroom 2 ...
    for s in storeys:
        kinds = [typed[id(r)] for r in s["rooms"]]
        seen = collections.Counter()
        out = []
        for r, kd in zip(s["rooms"], kinds):
            seen[kd] += 1
            out.append((names or {}).get(id(r)) or kd.capitalize() + (f" {seen[kd]}" if kinds.count(kd) > 1 else ""))
        labels.append(out)
    for op in ops:
        zone = op.pop("_zone", None)
        tag = _system(op)
        op["tag"], op["tag_folder"] = tag, SYSTEMS
        if zone is None:  # above the top storey: the roof
            st_name, z_name, z_tag, kind = "Roof", "Roof structure", "AI Roof structure", "roof"
        else:
            k, j = zone
            s = storeys[k]
            st_name = s["name"] if "floor" in s["name"].lower() else f"{s['name']} floor"
            if j is None:
                z_name, z_tag, kind = "Shell", f"AI Shell - {s['name']}", "shell"
            else:
                z_name, z_tag, kind = labels[k][j], f"AI Room - {s['name']} {labels[k][j].lower()}", "room"
                room_kind = typed[id(s["rooms"][j])]
                if op["name"].endswith(f"{s['name']} {room_kind}"):  # Floor finish - Ground bedroom -> ... Ground bedroom 2
                    op["name"] = op["name"][: -len(room_kind)] + labels[k][j].lower()
        op["path"] = [{"name": st_name, "tag": f"AI Storey - {st_name.replace(' floor', '')}", "folder": STOREYS, "type": "storey"},
                      {"name": z_name, "tag": z_tag, "folder": ZONES, "type": "zone", "zone": kind}]
        if kind == "room":  # AI1: the stable room id lets one room be rebuilt in place (same id as the design spec)
            op["path"][1]["room_id"] = f"{storeys[zone[0]]['initial']}-R{zone[1] + 1}"
    # unique names inside each zone: repeated names are numbered in build order (Dining chair 1 .. 4)
    by = collections.defaultdict(list)
    for op in ops:
        by[(op["path"][0]["name"], op["path"][1]["name"], op["name"])].append(op)
    for (_, _, name), group in by.items():
        if len(group) > 1:
            for i, op in enumerate(group, 1):
                op["name"] = f"{name} {i:02d}" if len(group) > 9 else f"{name} {i}"
    return {"parts": len(ops), "storeys": sorted({o["path"][0]["name"] for o in ops}),
            "zones": len({(o["path"][0]["name"], o["path"][1]["name"]) for o in ops}),
            "tags": dict(sorted(collections.Counter(o["tag"] for o in ops).items()))}


# ---- AI1: the house as an engine job --------------------------------------------------------------------------------
def job(params, report=lambda p, m: None):
    """Engine job "house.build". The plan dump can be larger than a request body, so it is read from a local file the
    SketchUp side wrote (the engine is local-only). Returns the operations, or with inventory_only the report and the
    completed design specification only (the panel's room inventory)."""
    import json
    import os

    from . import design_spec as DS
    from .furniture.finishes import FINISHES

    def json_file(key):
        path = params.get(key)
        if not isinstance(path, str) or not path.lower().endswith(".json") or not os.path.isfile(path):
            raise ValueError(f"{key}: an existing .json file is required")
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    coohom = None
    if params.get("coohom_path"):  # I1: a floor plan in Coohom's import schema; its dump and profile are saved beside it
        from . import coohom_plan  # so the house can be rebuilt and redesigned later like one from a drawing

        data = json_file("coohom_path")
        plans = data["plans"] if isinstance(data, dict) and "plans" in data else data if isinstance(data, list) else [data]
        dump, profile = coohom_plan.to_build(plans, passages=data.get("passages") if isinstance(data, dict) else None)
        base = params["coohom_path"][:-5]
        params = {**params, "dump_path": base + ".coohom_dump.json", "profile_path": base + ".coohom_profile.json"}
        for key, obj in (("dump_path", dump), ("profile_path", profile)):
            with open(params[key], "w", encoding="utf-8") as f:
                json.dump(obj, f)
        coohom = {"dump_path": params["dump_path"], "profile_path": params["profile_path"], "floors": len(plans),
                  "unbuilt": profile["unbuilt"]}
    else:
        dump = json_file("dump_path")
    auto = None
    if params.get("auto_profile"):  # one-click: the profile is worked out from the drawing and saved beside the dump
        from . import cad_profile

        profile, auto = cad_profile.auto_profile(dump)
        ppath = params["dump_path"][: -len(".sketchup_import.json")] if params["dump_path"].endswith(".sketchup_import.json") else params["dump_path"][:-5]
        ppath += ".auto_profile.json"  # never over a hand-written <drawing>.profile.json
        with open(ppath, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=1)
    else:
        profile = profile if coohom else params["profile"] if isinstance(params.get("profile"), dict) else json_file("profile_path")
    design = params.get("design")
    if design is not None:
        DS.validate(design)
    lod = params.get("lod", 2)
    if lod not in (1, 2, 3):
        raise ValueError("lod: 1, 2 or 3")
    report(0.2, "reading the plan")
    out = build(dump, profile, lod, design)
    if params.get("models") or any("_use" in o for o in out["operations"]):  # the owner's model library (.skp files, indexed by SketchUp): real models where one fits
        from . import models as M
        out["report"]["models"] = M.apply(out["operations"], params["models"])
    report(0.9, "done")
    out["design"] = out.get("design") or DS.complete(design)  # with each room's anchor (CI-016)
    out["choices"] = {"room_types": list(DS.ROOM_TYPES), "styles": sorted(DS.STYLES),
                      "finishes": sorted(([k, v["name"][3:]] for k, v in FINISHES.items()), key=lambda p: p[1])}
    if auto is not None:
        out["profile_report"], out["profile_path"] = auto, ppath
    if coohom:
        out["coohom_import"] = coohom
    if params.get("inventory_only"):
        out.pop("operations")
    return out


def _overlap(rect, poly):
    """True when the rectangle (x0, y0, x1, y1) and the polygon share area (sampled: rect corners / centre in the polygon,
    or a polygon vertex in the rectangle)."""
    x0, y0, x1, y1 = rect
    probe = [(x0 + 1, y0 + 1), (x1 - 1, y0 + 1), (x1 - 1, y1 - 1), (x0 + 1, y1 - 1), ((x0 + x1) / 2, (y0 + y1) / 2)]
    return any(inside(q, poly) for q in probe) or any(x0 < p[0] < x1 and y0 < p[1] < y1 for p in poly)


# ---- AI2b: profiled skirting -----------------------------------------------------------------------------------------
def _pendant_points(it):
    """The three pendant points over a dining table item (shared by the pendants and the downlight grid)."""
    c, w, d = it["c"], it["w"], it["d"]
    ax, long_ = ((1, 0) if w >= d else (0, 1)), max(w, d)
    return [(c[0] + ax[0] * long_ * f, c[1] + ax[1] * long_ * f) for f in (-1 / 3, 0, 1 / 3)]


def _loft(start, end):
    """Closed prism between two sections with the same point order (a mitred or square-ended profile run)."""
    m = g.Mesh()
    k = len(start)
    m.poly(start)
    m.poly(list(reversed(end)))
    for i in range(k):
        j = (i + 1) % k
        m.poly([start[j], start[i], end[i], end[j]])
    if g.check(m) == (True, False):  # wound inward: flip every face
        m.f = [list(reversed(f)) for f in m.f]
    return m


# ---- Q11 review: fuller rooms -----------------------------------------------------------------------------------------
DECOR = {"bathroom": ("shower", "mirror"), "living": ("plant", "art"), "dining": ("plant", "art"), "bedroom": ("plant", "art"),
         "study": ("plant", "art"), "hall": ("plant",)}


# wall panelling styles (design_spec.PANELS): (the treatment of every free span, the feature wall's), as FX generators
PANEL_STYLES = {"neoclassical": ("wall_mouldings", None), "art_deco": ("wall_mouldings", "deco_panels"),
                "wainscot": ("wainscot", None), "niche": (None, "niche_wall")}
from . import arch_treatments as AT  # noqa: E402
PANEL_STYLES.update({k: ((AT.QUIET.get(k, "moulded_frames"), k) if feat else (k, None)) for k, (_gen, _lbl, feat) in AT.TREATMENTS.items()})
PANEL_NAMES = {"wall_mouldings": "wall panelling (applied mouldings)", "deco_panels": "feature wall (upholstered panels, metal inlays)",
               "wainscot": "timber wainscot", "niche_wall": "feature wall (veneer panels, stone-backed shelf niches)",
               **{k: lbl for k, (_gen, lbl, _f) in AT.TREATMENTS.items()}}


def _panelling(ops, storeys, decided, fin, H, lod, report):
    """Rooms whose design says panels = "neoclassical": applied mouldings (dado rail, framed lower and upper panels) on
    every free span of every wall, 1 m or longer: spans stop 100 mm short of corners, 120 mm short of a door, window or
    passage, and 50 mm short of anything over 1 m tall standing against the wall (wardrobes, shelving, kitchen units).
    Low pieces (sofas, beds, consoles) stand in front of the panelling, as in a real room."""
    from shapely.geometry import LineString, Polygon as SP
    from .furniture.catalog import tree_bounds
    from . import bedroom_room as BR
    for si, s in enumerate(storeys):
        tall, beds, tall_nm = [], [], []
        for o in ops:
            if o["op"] != "furniture" or "tree" not in o or (o.get("_zone") or (None,))[0] != si:
                continue
            nm = o["name"]
            if nm.startswith(("Wall finish", "Floor finish", "Ceiling", "Cove", "Skirting", "Cornice", "Curtains", "Rug", "External", "Wall panelling")):
                continue
            lo, hi = tree_bounds(o["tree"])
            c2, s2 = math.cos(math.radians(o["rot"])), math.sin(math.radians(o["rot"]))
            foot = SP([(x * c2 - y * s2 + o["at"][0], x * s2 + y * c2 + o["at"][1]) for x, y in
                       ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]).buffer(0)
            is_bed = (o["tree"].get("role") or "") == "bed" or re.search(r"\bbed\b", nm.lower()) is not None  # "Custom bed", not "Bedside"
            if is_bed:
                beds.append(foot)
            # beds (a headboard is over 1 m), wall-hung TV units and their screens stand in front of the panelling
            if hi[2] - lo[2] >= 1000 and not is_bed and not nm.startswith(("TV unit", "Potted plant")):
                tall.append(foot)
                tall_nm.append(nm)
        gaps = [SP(_gap_quad(o)).buffer(0) for o in s["openings"]]
        for ri, r in enumerate(s["rooms"]):
            dec = decided.get(id(r))
            if not dec or dec.get("panels") not in PANEL_STYLES or not _orthogonal(r):
                continue
            face = _offset(r, PLASTER_IN + 1) or r
            ccw = _area(face) > 0
            n_sets = 0
            todo = []  # (a, u, nn, t0, t1, score): the art_deco feature wall is the bed-head span, else the longest
            rp = SP(face).buffer(0)
            rbeds = [b for b in beds if rp.contains(b.centroid)]
            for i in range(len(face)):
                a, b = face[i], face[(i + 1) % len(face)]
                L = math.dist(a, b)
                if L < 1200:
                    continue
                u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                nn = (-u[1], u[0]) if ccw else (u[1], -u[0])  # into the room
                edge = LineString([a, b])
                blocked = []
                for q, pad in [(gq, 120) for gq in gaps] + [(tp, 50) for tp, tn in zip(tall, tall_nm) if not (dec.get("panels") == BR.RECIPE and re.search(r"bedside|lamp", tn.lower()))]:
                    if q.distance(edge) > (300 if pad == 120 else 150):
                        continue
                    ts = [((x - a[0]) * u[0] + (y - a[1]) * u[1]) for x, y in q.exterior.coords]
                    blocked.append((min(ts) - pad, max(ts) + pad))
                spans, t = [], 100.0
                for b0, b1 in sorted(blocked):
                    if b0 > t:
                        spans.append((t, b0))
                    t = max(t, b1)
                if L - 100 > t:
                    spans.append((t, L - 100))
                for t0, t1 in spans:
                    if t1 - t0 < 1000:
                        continue
                    seg = LineString([(a[0] + u[0] * t0, a[1] + u[1] * t0), (a[0] + u[0] * t1, a[1] + u[1] * t1)])
                    near_bed = any(b.distance(seg) < 250 for b in rbeds)
                    todo.append((a, u, nn, t0, t1, (2 if near_bed else 1) * 1e6 + (t1 - t0)))
            # the feature wall only in rooms of 12 m2 or more (a staff room typed "bedroom" by its bed gets mouldings only)
            plain, feat = PANEL_STYLES[dec["panels"]]  # (every span, the feature wall)
            feature = max(todo, key=lambda x: x[5]) if feat and todo and abs(_area(face)) >= (8e6 if feat in AT.TREATMENTS else 12e6) else None
            if feat == "glass_wardrobe":  # a built-in wardrobe wall: the longest free span away from the bed head, 2 m or longer
                far = [x for x in todo if x[5] < 2e6 and x[4] - x[3] >= 1500]
                feature = max(far, key=lambda x: x[5]) if far and abs(_area(face)) >= 9e6 else None
            wall_notes = []  # what the recipe's bed wall left out (a door or window in the way)
            for a, u, nn, t0, t1, _sc in todo:
                is_f = feature is not None and (a, t0) == (feature[0], feature[3])
                make = feat if is_f else plain
                if make:  # a style without a plain treatment (niche) leaves the other walls painted
                    kw = BR.wall_kw(rbeds, a, u, t0, nn, face=face, openings=s["openings"], quads=[_gap_quad(o_) for o_ in s["openings"]], notes=wall_notes) if is_f and make == BR.RECIPE else {}  # the beige glass-wardrobe bedroom wants the bed's place on the wall
                    tree = AT.build(make, t1 - t0, H, lod, **kw) if make in AT.TREATMENTS else getattr(FX, make)(t1 - t0, H, lod)
                    tm = (t0 + t1) / 2
                    lo_, hi_ = tree_bounds(tree)
                    off = max(10.0, (hi_[1] - lo_[1]) / 2 - 4.5)  # place() centres the tree: its back stays 4.5 mm in the wall face
                    centre = (a[0] + u[0] * tm + nn[0] * off, a[1] + u[1] * tm + nn[1] * off)
                    op = place(tree, centre, (-nn[0], -nn[1]), s["z"] + fin)
                    op["at"][2] = s["z"] + fin  # the tree's own z (dado and frames) is measured from the floor
                    op.update({"name": f"{'Feature wall' if is_f else 'Wall panelling'} - {s['name']}", "tag": "AI Wall finishes", "_zone": (si, ri),
                               "item": {"type": "part", "category": f"Finish - {PANEL_NAMES[make]}", "kind": "finish"}})
                    ops.append(op)
                    n_sets += 1
                    if is_f:  # art hung on this wall earlier comes off: the panels and niches are the composition
                        wa, wb = (a[0] + u[0] * t0, a[1] + u[1] * t0), (a[0] + u[0] * t1, a[1] + u[1] * t1)
                        wall_ln = LineString([wa, wb])
                        ops[:] = [o for o in ops if not (o.get("_zone") == (si, ri) and o.get("name") == "Wall art"
                                                         and wall_ln.distance(SP([(o["at"][0] - 1, o["at"][1] - 1), (o["at"][0] + 1, o["at"][1] - 1),
                                                                                  (o["at"][0], o["at"][1] + 1)])) < 400)]
                    if is_f and (dec.get("lighting") or {}).get("track", True):  # a magnetic track washing the feature wall, 80 % of its length
                        tl = 0.8 * (t1 - t0)
                        tr = FX.track_light(tl, lod)
                        tc = (a[0] + u[0] * tm + nn[0] * 600, a[1] + u[1] * tm + nn[1] * 600)  # 600: grazes the wall, clear of an island raft
                        top = place(tr, tc, (-nn[0], -nn[1]), s["z"] + H)
                        top["at"][2] = s["z"] + H
                        top.update({"name": f"Track light - {s['name']}", "tag": "AI Lighting", "_zone": (si, ri),
                                    "item": {"type": "item", "category": "Lighting - magnetic track", "kind": "light"}})
                        ops.append(top)
                        report["placed"]["track lights"] += 1
            if feat == BR.RECIPE and feature is not None:  # the rest of the room: bed, bedsides, rug, bench, pendants, wall mirror
                report.setdefault("recipe", {})[s["name"]] = BR.finish_room(ops, (si, ri), s["z"] + fin, H, feature, todo, face, dec, place, lod, tree_bounds, AT.build, wall_notes)
            report["placed"]["wall panelling sets"] += n_sets


# ---- beams and columns at feature walls (arch_treatments.beam_strategy) -------------------------------------------------
def _beams(ops, storeys, profile, decided, typed, H, fin, lod, report):
    """Every dropped beam (floor-plan beam tool) and column in a habitable room is made seamless: furred into the feature
    wall, clad as a header in the panel finish, filled to the wall as a tray edge, or mirrored by a dummy beam; columns become
    pilasters. The report says which was used and why (report["beams"][room])."""
    import os
    if os.environ.get("ARCHITECT_AI_NO_BEAMS"):  # proof switch: build the "before" images without the beam treatment
        return
    from .furniture.catalog import tree_bounds
    habitable = ("living", "dining", "bedroom", "study", "kitchen", "hall", "theatre", "room")
    beams = profile.get("beams") or []
    for bn, bm in enumerate(beams, 1):
        si = bm.get("storey", 0)
        if si >= len(storeys):
            continue
        s = storeys[si]
        xs, ys = [p[0] for p in bm["poly"]], [p[1] for p in bm["poly"]]
        bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)
        horiz = (bx1 - bx0) >= (by1 - by0)
        for ri, r in enumerate(s["rooms"]):
            if typed.get(id(r)) not in habitable:
                continue
            rect = _room_rect(r) if _orthogonal(r) else None
            if rect is None:
                continue
            x0, y0, x1, y1 = rect[0][0], rect[0][1], rect[2][0], rect[2][1]
            if not (bx1 > x0 - 250 and bx0 < x1 + 250 and by1 > y0 - 250 and by0 < y1 + 250):
                continue
            span_ov = (min(bx1, x1) - max(bx0, x0)) if horiz else (min(by1, y1) - max(by0, y0))
            if span_ov < 0.5 * ((x1 - x0) if horiz else (y1 - y0)):
                continue
            lo, hi = (y0, y1) if horiz else (x0, x1)
            b0, b1 = (by0, by1) if horiz else (bx0, bx1)
            along, proj, nn, wall_at = False, 0.0, None, None
            if lo - 400 <= b0 <= lo + 200:
                along, proj, wall_at = True, max(0.0, b1 - lo), lo
                nn = (0, 1) if horiz else (1, 0)
            elif hi - 200 <= b1 <= hi + 400:
                along, proj, wall_at = True, max(0.0, hi - b0), hi
                nn = (0, -1) if horiz else (-1, 0)
            gap = min(b0 - lo, hi - b1)
            room_m2 = abs(_area(r)) / 1e6
            st = AT.beam_strategy(proj, bm["depth"], H, room_m2, along_wall=along, gap_to_wall=None if along else gap)
            zone = (si, ri)
            feat = None
            if along:
                for o in ops:
                    if o.get("_zone") == zone and o["name"].startswith("Feature wall") and "tree" in o:
                        cx_, cy_ = o["at"][0], o["at"][1]
                        d_wall = abs(cy_ - wall_at) if horiz else abs(cx_ - wall_at)
                        along_ok = (x0 - 50 <= cx_ <= x1 + 50) if horiz else (y0 - 50 <= cy_ <= y1 + 50)
                        if d_wall < 160 and along_ok:
                            feat = o
                            break
                if feat is None and st["strategy"] in ("furr", "clad"):
                    st = dict(st, strategy="exposed", why=f"no feature wall on this wall: the {round(proj)} mm beam is left as the structure (" + st["why"] + ")")
            zb = s["z"] + H - bm["depth"]
            top = s["z"] + H
            made = []

            def clad(rx0, ry0, rx1, ry1, name, finish):
                tree = AT.clad_box(rx0, ry0, rx1, ry1, zb, top, finish, name)
                ops.append({"op": "furniture", "name": f"Cladding - {name.lower()} B{bn:02d} - {s['name']}", "at": [0, 0, 0], "rot": 0, "tag": "AI Ceilings", "tree": tree, "_zone": zone,
                            "item": {"type": "part", "category": "Ceiling - beam cladding", "kind": "ceiling"}})
                made.append(name)
            if st["strategy"] == "furr" and feat is not None:
                f = st["furr_mm"]
                feat["at"][0] += nn[0] * f
                feat["at"][1] += nn[1] * f
                tlo, thi = tree_bounds(feat["tree"])
                feat["tree"]["children"].append(P.node("Furring build-out", [(g.box(tlo[0], thi[1], 0, thi[0], thi[1] + f, thi[2]), False)], role="feature wall",
                                                       material=FINISHES["gypsum"]))
                made.append("furring")
            elif st["strategy"] == "clad":
                m_ = (feat["tree"]["children"][0].get("material") if feat is not None and feat["tree"]["children"] else None) or FINISHES["gypsum"]
                clad(bx0, by0, bx1, by1, "Beam cladding", m_)
            elif st["strategy"] == "tray":
                if horiz:
                    rx0, rx1 = bx0, bx1
                    ry0, ry1 = (y0, by1) if by0 - y0 <= y1 - by1 else (by0, y1)
                else:
                    ry0, ry1 = by0, by1
                    rx0, rx1 = (x0, bx1) if bx0 - x0 <= x1 - bx1 else (bx0, x1)
                if horiz:
                    clad(rx0, ry0, rx1, ry1, "Bulkhead", FINISHES["gypsum"])
                else:
                    clad(rx0, ry0, rx1, ry1, "Bulkhead", FINISHES["gypsum"])
            elif st["strategy"] == "dummy":
                clad(bx0, by0, bx1, by1, "Beam cladding", FINISHES["gypsum"])
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                mx0, mx1, my0, my1 = (bx0, bx1, 2 * cy - by1, 2 * cy - by0) if horiz else (2 * cx - bx1, 2 * cx - bx0, by0, by1)
                centred = abs((by0 + by1) / 2 - cy) < 500 if horiz else abs((bx0 + bx1) / 2 - cx) < 500
                inside_ok = (my0 >= y0 + 300 and my1 <= y1 - 300) if horiz else (mx0 >= x0 + 300 and mx1 <= x1 - 300)
                other = any(not (mx1 < min(p[0] for p in c_["poly"]) - 300 or mx0 > max(p[0] for p in c_["poly"]) + 300
                                 or my1 < min(p[1] for p in c_["poly"]) - 300 or my0 > max(p[1] for p in c_["poly"]) + 300)
                            for c_ in beams if c_ is not bm and c_.get("storey") == si)
                if not centred and inside_ok and not other:
                    clad(mx0, my0, mx1, my1, "Dummy beam", FINISHES["gypsum"])
            report.setdefault("beams", {}).setdefault(f"{s['name']} {typed.get(id(r))}", []).append(
                {"beam": f"B{bn:02d}", "size": f"{bm['width']:.0f} x {bm['depth']:.0f}", "strategy": st["strategy"], "why": st["why"], "clear_mm": st["clear_mm"], "built": made})
    # columns against a feature wall become pilasters (clad in the feature finish)
    for si, s in enumerate(storeys):
        for ri, r in enumerate(s["rooms"]):
            if typed.get(id(r)) not in habitable or not _orthogonal(r):
                continue
            rect = _room_rect(r)
            feats = [o for o in ops if o.get("_zone") == (si, ri) and o["name"].startswith("Feature wall") and "tree" in o]
            if not rect or not feats:
                continue
            x0, y0, x1, y1 = rect[0][0], rect[0][1], rect[2][0], rect[2][1]
            for col in s.get("columns") or []:
                try:
                    cb = _bbox([p_ for tri_ in col for p_ in tri_])  # a column is a list of triangles
                except Exception:  # noqa: BLE001 - a column in an unknown shape is skipped, never guessed
                    continue
                if not (x0 - 60 <= cb[0] and cb[2] <= x1 + 60 and y0 - 60 <= cb[1] and cb[3] <= y1 + 60):
                    continue
                m_ = feats[0]["tree"]["children"][0].get("material") if feats[0]["tree"]["children"] else FINISHES["gypsum"]
                tree = AT.clad_box(cb[0], cb[1], cb[2], cb[3], s["z"] + fin, s["z"] + H - 20, m_, "Pilaster", led=False, skin=15)
                ops.append({"op": "furniture", "name": f"Pilaster - {s['name']} {ri}", "at": [0, 0, 0], "rot": 0, "tag": "AI Finishes", "tree": tree, "_zone": (si, ri),
                            "item": {"type": "part", "category": "Finish - pilaster (column cladding)", "kind": "finish"}})
                report.setdefault("beams", {}).setdefault(f"{s['name']} {typed.get(id(r))}", []).append(
                    {"beam": "column", "strategy": "pilaster", "why": AT.beam_strategy(0, 0, H, 12, column=True)["why"], "clear_mm": H, "built": ["pilaster"]})


# ---- AI4 NL: room-level decisions from the owner's words -------------------------------------------------------------
STRUCTURAL_OPS = ("Wall", "Walls", "Column", "Beam", "Slab", "Window", "Door", "Opening", "Partition", "Staircase", "Stair", "Roof", "Plinth")


def _structural(name):
    """A wall, column, beam, slab, opening, stair, roof or plinth part: never removed or repainted by a design request."""
    return name.startswith(STRUCTURAL_OPS) and not name.startswith(("Wall finish", "Wall art", "Wall light", "Wall rails", "Wall panel"))


def _model_material(spec, name):
    """A finish record pointing at a SketchUp material the owner already has in the model (kept as it is by the builder;
    if it is gone, the builder makes one from the finish record under that name)."""
    return {**(spec or {}), "name": name, "model_material": True}


def _ai4_rooms(ops, storeys, decided, typed, lined, fin, H, lod, report):
    """design.rooms[rid] light / furniture / materials (design_spec AI4_ROOM): pieces removed by name, decor pieces added where
    they fit (the same placement as _decor), every lamp of the room given the asked colour, and the floor, wall lining or
    feature wall painted with a model material. Structure is never touched: a structural op is never removed or repainted."""
    from . import ai4_furniture as AF
    from . import design_spec as DS

    extra, done = {}, report.setdefault("ai4_rooms", {})
    for si, s in enumerate(storeys):
        for ri, r in enumerate(s["rooms"]):
            dec = decided.get(id(r)) or {}
            if not any(dec.get(f) for f in DS.AI4_ROOM):
                continue
            rid, zone = f"{s['initial']}-R{ri + 1}", (si, ri)
            mine = [o for o in ops if o.get("_zone") == zone]
            out = done.setdefault(rid, {})
            fu = dec.get("furniture") or {}
            if fu.get("remove"):
                pat = re.compile(r"\b(" + "|".join(re.escape(p) for p in fu["remove"]) + r")s?\b", re.I)
                gone = [o for o in mine if o["op"] == "furniture" and pat.search(o["name"]) and not _structural(o["name"])
                        and (o.get("item") or {}).get("kind") not in ("finish", "ceiling", "trim")]
                for o in gone:
                    ops.remove(o)
                out["removed"] = sorted({o["name"] for o in gone})
                out["not_found"] = [p for p in fu["remove"] if not any(re.search(rf"\b{re.escape(p)}s?\b", o["name"], re.I) for o in gone)]
            main = [p for p in (fu.get("add") or []) if p in AF.MAIN and p not in (fu.get("remove") or [])]  # main pieces: where they fit, or refused
            main += [p for p in (fu.get("use") or {}) if typed.get(id(r)) in AF.HOME.get(p, ()) and p not in main and not AF.has_piece(ops, zone, p)]
            if main:
                AF.add_pieces(ops, s, zone, r, typed.get(id(r)), main, id(r) in lined, fin, lod, decided[id(r)]["style"], out)
            if fu.get("use"):
                AF.apply_use(ops, zone, fu["use"], out)
            if dec.get("adjust"):  # AI4: "make the bed 200 mm wider", "the wardrobe walnut and handle-less"
                from . import ai4_adjust as AA

                AA.adjust(ops, zone, r, s["openings"], dec["adjust"], lod, decided[id(r)]["style"], out)
            decor = tuple(p for p in (fu.get("add") or []) if p not in (fu.get("remove") or []) and p not in AF.MAIN)
            if decor:
                extra[id(r)] = decor
            k = (dec.get("light") or {}).get("kelvin")
            if k:
                lamps = [o for o in mine if (o.get("item") or {}).get("kind") == "lighting"]
                for o in lamps:
                    o["item"] = {**o["item"], "kelvin": int(k)}
                out["kelvin"], out["lamps"] = int(k), len(lamps)
                if not lamps:
                    out.setdefault("not_applied", []).append("lamp colour: this room has no lamps")
            mats = dec.get("materials") or {}
            wf = dec.get("wall_feature")  # one wall of the lining in its own finish (AI7-M5): it is the room's feature wall too
            wf_name = wf and FINISHES.get(wf.get("finish"), {}).get("name")
            for o in mine if mats else ():
                if _structural(o["name"]):
                    continue
                if wf_name and o["op"] == "furniture" and o["name"].startswith("Wall finish") and "tree" in o:
                    for n, _ in P.walk(o["tree"]):  # the lining: its feature wall and its other walls take their own materials
                        if not n.get("material"):
                            continue
                        key = "feature_wall" if n["material"].get("name") == wf_name else "walls"
                        if mats.get(key):
                            n["material"] = _model_material(n["material"], mats[key])
                            out.setdefault("materials", []).append(key)
                    continue
                for key, prefix in (("floor", "Floor finish"), ("walls", "Wall finish"), ("feature_wall", "Feature wall")):
                    if not mats.get(key) or not o["name"].startswith(prefix):
                        continue
                    if o["op"] == "solid":  # a plain floor slab
                        o["material"] = _model_material(o.get("material"), mats[key])
                    elif "tree" in o:  # a patterned floor, the wall lining, a feature wall: every finished part of it
                        for n, _ in P.walk(o["tree"]):
                            if n.get("material"):
                                n["material"] = _model_material(n["material"], mats[key])
                    else:
                        continue
                    out.setdefault("materials", []).append(key)
            for key in mats:  # asked for and nothing in this room to carry it: said, never silent
                if key not in out.get("materials", []):
                    out.setdefault("not_applied", []).append(f"{key} material: this room has no {key.replace('_', ' ')} finish to paint")
            if "materials" in out:
                out["materials"] = sorted(set(out["materials"]))
    if extra:
        count = lambda z: collections.Counter(o["name"] for o in ops if o.get("_zone") == z)  # noqa: E731 (a second plant has the first one's name)
        before = {(si, ri): count((si, ri)) for si, s in enumerate(storeys) for ri, _ in enumerate(s["rooms"])}
        _decor(ops, storeys, typed, lined, fin, H, lod, report, extra=extra)
        for si, s in enumerate(storeys):
            for ri, r in enumerate(s["rooms"]):
                if id(r) in extra:  # only the pieces this pass placed (a room that already had art reports it as already there)
                    new = set(count((si, ri)) - before[(si, ri)])
                    rec = done[f"{s['initial']}-R{ri + 1}"]
                    rec["added"] = sorted(set(rec.get("added", [])) | new)
                    missed = [p for p in extra[id(r)] if not any(p in n.lower() for n in new)]
                    if missed:
                        rec.setdefault("not_applied", []).append("no free place, or already there: " + ", ".join(missed))
# ---- end AI4 NL ---------------------------------------------------------------------------------------------------


def _decor(ops, storeys, typed, lined, fin, H, lod, report, extra=None):
    """Finishing pieces by room type, each placed only where it fits: inside the room, clear of every door (1.2 m), of
    windows for wall pieces, and of everything already standing there (100 mm). Bathroom: a corner walk-in shower and a
    mirror over the vanity; living / dining / bedroom / study: a plant in a free corner and art on the longest free wall.
    Nothing is moved to make room: a piece that does not fit is left out (and counted in the report)."""
    from shapely.geometry import Point, Polygon, box as sbox
    from shapely.affinity import rotate as srot

    from .furniture.catalog import tree_bounds

    added, skipped = collections.Counter(), collections.Counter()

    def footprint(op):
        lo, hi = tree_bounds(op["tree"])
        c_, s_ = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
        pts = [(x * c_ - y * s_ + op["at"][0], x * s_ + y * c_ + op["at"][1]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        return Polygon(pts), lo[2] + op["at"][2], hi[2] + op["at"][2]

    for si, s in enumerate(storeys):
        z = s["z"]
        doors = [o["centre"] for o in s["openings"] if o["kind"] in ("door", "passage")]
        wins = [o for o in s["openings"] if o["kind"] == "window"]
        for r in s["rooms"]:
            kind = typed.get(id(r))
            want = DECOR.get(kind, ()) if extra is None else extra.get(id(r), ())  # AI4 NL: extra = the owner's added pieces only
            if not want:
                continue
            room = Polygon(r)
            inset = PLASTER_IN + 1 if id(r) in lined else 1
            mine = [footprint(o) for o in ops if o["op"] == "furniture" and o.get("_zone") == (si, storeys[si]["rooms"].index(r)) and "tree" in o
                    and (o.get("item") or {}).get("kind") not in ("lighting", "finish", "ceiling", "trim")
                    and not o["name"].startswith(("Wall finish", "Floor finish", "Ceiling", "Cove", "False ceiling", "Skirting", "Cornice", "Rug", "Downlight", "Pendant"))]
            mine += [footprint(o) for o in ops if o["name"].startswith("Staircase")]  # its upper-floor guard stands in this storey too (AI7-M6)
            feats = [footprint(o)[0] for o in ops if o["op"] == "furniture" and o.get("_zone") == (si, storeys[si]["rooms"].index(r))
                     and o["name"].startswith("Feature wall")]  # a designed wall carries no extra art
            n = len(r)
            ccw = _area(r) > 0
            corners = []
            for i in range(n):  # convex corners with their two inward wall normals
                a, b, c = r[i - 1], r[i], r[(i + 1) % n]
                e1, e2 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
                L1, L2 = math.hypot(*e1), math.hypot(*e2)
                if L1 < 1200 or L2 < 1200 or (e1[0] * e2[1] - e1[1] * e2[0] > 0) != ccw:
                    continue
                n1 = (-e1[1] / L1, e1[0] / L1) if ccw else (e1[1] / L1, -e1[0] / L1)
                n2 = (-e2[1] / L2, e2[0] / L2) if ccw else (e2[1] / L2, -e2[0] / L2)
                corners.append((b, n1, n2))

            def clear(poly, z0, z1, door_gap=1200):
                if not room.buffer(-inset + 0.5).contains(poly):
                    return False
                if any(poly.distance(Point(d)) < door_gap for d in doors):
                    return False
                return not any(fp.distance(poly) < 100 and zl < z1 and zh > z0 for fp, zl, zh in mine)

            zone = (si, storeys[si]["rooms"].index(r))
            have = {o["name"] for o in ops if o.get("_zone") == zone}
            for what in want:
                if what == "shower" and "Walk-in shower" in have:
                    continue  # the plan drew its own shower
                if what == "art" and "Wall art" in have:
                    continue  # the room already has its art (above the sofa)
                op = None
                if what in ("plant", "shower"):
                    size = 500 if what == "plant" else 900
                    best = None
                    for b, n1, n2 in sorted(corners, key=lambda cn: -min((math.dist(cn[0], d) for d in doors), default=1e9)):
                        off = inset + (150 if what == "plant" else 0)
                        q = [(b[0] + n1[0] * u + n2[0] * v, b[1] + n1[1] * u + n2[1] * v) for u, v in
                             ((off, off), (off + size, off), (off + size, off + size), (off, off + size))]
                        poly = Polygon(q)
                        if clear(poly, z, z + (1100 if what == "plant" else 2100)):
                            best = (poly, n1, n2)
                            break
                    if best:
                        poly, n1, n2 = best
                        cxy = (poly.centroid.x, poly.centroid.y)
                        if what == "plant":
                            op = place(FX.plant(size, lod), cxy, (0, 1), z + fin)
                        else:  # the tree's +y goes to one wall and its +x to the other (the screen's open end into the room)
                            back = (-n1[0], -n1[1])
                            if abs((back[1], -back[0])[0] + n2[0]) > 1e-6 or abs((back[1], -back[0])[1] + n2[1]) > 1e-6:
                                back = (-n2[0], -n2[1])
                            op = place(FX.shower(size), cxy, back, z + fin)
                elif what == "mirror":
                    van = next((o for o in ops if o.get("_zone") == (si, storeys[si]["rooms"].index(r)) and o["name"].startswith("Basin vanity")), None)
                    if van:
                        lo, hi = tree_bounds(van["tree"])
                        bk = (math.cos(math.radians(van["rot"] + 90)), math.sin(math.radians(van["rot"] + 90)))
                        cc = footprint(van)[0].centroid
                        wall = _ray((cc.x, cc.y), r, bk)
                        if wall < 2000:
                            at = (cc.x + bk[0] * (wall - inset - 10), cc.y + bk[1] * (wall - inset - 10))
                            side = (bk[1], -bk[0])
                            vw = hi[0] - lo[0]
                            tries = [(mw, sh) for mw in (min(800, round(vw - 100)), 600, 450) for sh in (0, 150, -150, 300, -300)
                                     if abs(sh) + mw / 2 <= vw / 2 + 50]  # over the vanity, narrower / shifted until clear of casings
                            for mw, sh in tries:
                                ends = [Point(at[0] + side[0] * (sh + t), at[1] + side[1] * (sh + t)) for t in (-mw / 2, 0, mw / 2)]
                                if all(min(e.distance(Point(o["centre"])) for e in ends) > o["width"] / 2 + 130 for o in s["openings"]):
                                    op = place(FX.mirror(mw, 800), (at[0] + side[0] * sh, at[1] + side[1] * sh), bk, z + fin + 1150)
                                    break
                elif what == "art":
                    for i in sorted(range(n), key=lambda i: -math.dist(r[i], r[(i + 1) % n])):
                        a, b = r[i], r[(i + 1) % n]
                        L = math.dist(a, b)
                        if L < 2400:
                            break
                        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                        nn = (-u[1], u[0]) if ccw else (u[1], -u[0])
                        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                        band = Polygon([(mid[0] + u[0] * t + nn[0] * d, mid[1] + u[1] * t + nn[1] * d) for t, d in
                                        ((-800, inset), (800, inset), (800, 400), (-800, 400))])
                        if any(band.distance(Point(o["centre"])) < 600 for o in s["openings"]):
                            continue  # a door or window in this wall's middle
                        if any(fp.distance(band) < 50 and zh > z + 900 for fp, zl, zh in mine):
                            continue  # something tall stands against it
                        if any(fp.distance(band) < 150 for fp in feats):
                            continue  # the feature wall: its panels and niches are the composition
                        at = (mid[0] + nn[0] * (inset + 15), mid[1] + nn[1] * (inset + 15))
                        op = place(FX.art(1200, 800, "accent_sage" if kind in ("bedroom", "study") else "accent_ochre"), at, (-nn[0], -nn[1]), z + fin + 1100)
                        break
                if what == "mirror" and op is None and kind != "bathroom":  # AI4 NL: a mirror the owner added, on a free wall as art is
                    for i in sorted(range(n), key=lambda i: -math.dist(r[i], r[(i + 1) % n])):
                        a, b = r[i], r[(i + 1) % n]
                        L = math.dist(a, b)
                        if L < 1600:
                            break
                        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                        nn = (-u[1], u[0]) if ccw else (u[1], -u[0])
                        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                        band = Polygon([(mid[0] + u[0] * t + nn[0] * d, mid[1] + u[1] * t + nn[1] * d) for t, d in
                                        ((-500, inset), (500, inset), (500, 400), (-500, 400))])
                        if any(band.distance(Point(o["centre"])) < 600 for o in s["openings"]) or \
                                any(fp.distance(band) < 50 and zh > z + 900 for fp, zl, zh in mine) or any(fp.distance(band) < 150 for fp in feats):
                            continue
                        at = (mid[0] + nn[0] * (inset + 10), mid[1] + nn[1] * (inset + 10))
                        op = place(FX.mirror(800, 1100), at, (-nn[0], -nn[1]), z + fin + 1000)
                        break
                if op:
                    op["item"] = {"type": "part", "category": "Decor", "kind": "decor"}
                    op["_zone"] = (si, storeys[si]["rooms"].index(r))
                    ops.append(op)
                    fp_, zl_, zh_ = footprint(op)
                    mine.append((fp_, zl_, zh_))
                    added[what] += 1
                else:
                    skipped[f"{kind}: {what}"] += 1
    if extra is not None:  # AI4 NL: the owner's added pieces join the report of the first pass
        prev = report.setdefault("decor", {"added": {}, "no_room_for": {}})
        for k_, n_ in added.items():
            prev["added"][k_] = prev["added"].get(k_, 0) + n_
        for k_, n_ in skipped.items():
            prev["no_room_for"][k_] = prev["no_room_for"].get(k_, 0) + n_
        return
    report["decor"] = {"added": dict(added), "no_room_for": dict(skipped)}



def _circulation(ops, obstacles):
    """Q9 circulation report: every door's swing (the quarter circle its leaf sweeps, closed through the hinge, from
    its plan symbol) must be free of anything standing on the floor below 1.9 m."""
    from shapely.geometry import Polygon

    def world(op, p):
        c_, s_ = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
        return (p[0] * c_ - p[1] * s_ + op["at"][0], p[0] * s_ + p[1] * c_ + op["at"][1])
    foot = [(Polygon(cs).convex_hull, z, name) for cs, z, name in obstacles]
    blocked, swings, in_way = [], 0, []
    for op in ops:
        if op["op"] != "furniture" or not op["name"].startswith("Door "):
            continue
        sym = next((c for c in op["tree"]["children"] if c["name"] == "Door swing"), None)
        curves = (sym or {}).get("curves") or []
        for arc, leaf in zip(curves[0::2], curves[1::2]):  # _swing: [arc, hinge -> open-leaf line] per leaf
            sweep = Polygon([world(op, leaf[0])] + [world(op, q) for q in arc]).buffer(0)
            swings += 1
            dz = op["at"][2]
            by = sorted({nm for f, z, nm in foot if dz - 100 <= z < dz + 1900 and f.intersection(sweep).area > 100})  # this floor, > 1 cm2
            if by:
                blocked.append({"door": op["name"], "by": by})
        # the doorway itself, 600 mm out on both faces: an item standing there stops anyone using the door
        from .furniture.catalog import tree_bounds
        lo, hi = tree_bounds(op["tree"])
        way = Polygon([world(op, q) for q in ((lo[0] + 60, lo[1] - 600), (hi[0] - 60, lo[1] - 600), (hi[0] - 60, hi[1] + 600), (lo[0] + 60, hi[1] + 600))])
        stand = sorted({nm for f, z, nm in foot if op["at"][2] - 100 <= z < op["at"][2] + 1900 and f.intersection(way).area > 100})
        if stand:
            in_way.append({"door": op["name"], "by": stand})
    # furniture positions come from the drawing and are never moved: a conflict is reported for the designer to decide
    return {"door_swings": swings, "door_swings_blocked": blocked, "doorways_blocked": in_way}


PLINTH_BEAM_D = 300  # visual depth of a plinth beam (a typical 230 x 300 section; not designed)


def _movers(n, parent=None):
    """(mover node, its parent's tree-frame transform) for every node with a motion, anywhere in the tree. A motion's
    axis / direction is in the mover's parent frame (the mover itself sits at the origin of that frame, as every
    casework and opening mover does; front_sweeps relies on it)."""
    from .furniture.catalog import _matrix
    r, t = _matrix(n)
    if parent:
        pr, pt = parent
        r = [[sum(pr[i][k] * r[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        t = [sum(pr[i][k] * t[k] for k in range(3)) + pt[i] for i in range(3)]
    if n.get("motion"):
        yield n, parent or ([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0])
    for c in n["children"]:
        yield from _movers(c, (r, t))


def front_sweeps(tree, steps=8):
    """AI8: the plan area every moving front of a furniture tree sweeps through its full travel, in the tree frame:
    [(name, kind, swept polygon, closed polygon, z_lo, z_hi)]. A shutter on a vertical hinge is rotated about its hinge line in `steps`
    increments (the union of its plan outlines is the swept sector); a drawer or a sliding leaf is moved its full
    travel. Hinges about a horizontal axis (flaps, lift-up lids) sweep upward and are not plan clearances; skipped."""
    from shapely.geometry import MultiPoint
    from shapely.ops import unary_union
    from .furniture.catalog import world_meshes
    out = []
    for n, (r, t) in _movers(tree):
        m = n["motion"]
        pts = [p for _, vs, _ in world_meshes(n, (r, t)) for p in vs]
        if not pts:
            continue
        zl, zh = min(p[2] for p in pts), max(p[2] for p in pts)
        hull = MultiPoint([p[:2] for p in pts]).convex_hull

        def tp(v):  # parent frame -> tree frame
            return [sum(r[i][k] * v[k] for k in range(3)) + t[i] for i in range(3)]
        if m["type"] == "hinge":
            a, b = tp(m["axis"][0]), tp(m["axis"][1])
            if math.hypot(b[0] - a[0], b[1] - a[1]) > 0.1 * abs(b[2] - a[2]) or abs(b[2] - a[2]) < 1:
                continue  # not a vertical hinge
            sgn = 1 if b[2] > a[2] else -1  # rotation about the axis direction (right hand)
            polys = []
            for k in range(steps + 1):
                th = math.radians(m["max"] * k / steps) * sgn
                c_, s_ = math.cos(th), math.sin(th)
                polys.append(MultiPoint([(a[0] + (x - a[0]) * c_ - (y - a[1]) * s_, a[1] + (x - a[0]) * s_ + (y - a[1]) * c_)
                                         for x, y in hull.exterior.coords]).convex_hull)
            sweep = unary_union([a_.union(b_).convex_hull for a_, b_ in zip(polys, polys[1:])]).buffer(0)  # each step's hull closes the wedge between two positions
        elif m["type"] == "slide":
            d = [sum(r[i][k] * m["dir"][k] for k in range(3)) for i in range(3)]
            if abs(d[2]) > 0.5:
                continue  # a vertical slide (sash) moves in its own frame
            dx, dy = d[0] * m["max"], d[1] * m["max"]
            sweep = MultiPoint(list(hull.exterior.coords) + [(x + dx, y + dy) for x, y in hull.exterior.coords]).convex_hull
        else:
            continue
        out.append((n["name"], m["type"], sweep, hull, zl, zh))
    return out


def _fronts(ops, min_area=2500):
    """Every furniture front opened through its whole travel must not run into another item standing at its height,
    or into a wall. Reported, never fixed by moving furniture (positions come from the design). min_area: overlaps
    under 50 x 50 mm are fitting tolerances, not clashes."""
    from shapely.affinity import rotate, translate
    from shapely.geometry import MultiPoint, Polygon
    from shapely.ops import unary_union
    from .furniture.catalog import tree_bounds, world_meshes

    def place(op, poly):
        return translate(rotate(poly, op.get("rot") or 0, origin=(0, 0)), op["at"][0], op["at"][1])
    items = []
    for op in ops:
        if op["op"] == "furniture" and op.get("tree") and (op.get("item") or {}).get("kind") not in ("lighting", "finish", "ceiling", "trim", "opening", "structure")                 and not op["name"].startswith(("Rug", "Curtains", "Door", "Window", "Wall finish", "Floor finish", "Ceiling", "Cove", "False ceiling")):
            meshes = [vs for _, vs, _ in world_meshes(op["tree"]) if vs]
            if meshes:  # the union of each part's hull: an L-shaped run or a corner sofa is not its overall hull
                pts = [p for vs in meshes for p in vs]
                items.append((op, place(op, unary_union([MultiPoint([p[:2] for p in vs]).convex_hull for vs in meshes]).buffer(0)),
                              min(p[2] for p in pts) + op["at"][2], max(p[2] for p in pts) + op["at"][2]))
        elif (op.get("category") or "").startswith("Wall - Masonry") and op.get("mesh"):
            v = op["mesh"]["v"]
            top = max(p[2] for p in v)
            faces = [Polygon([v[i][:2] for i in f]) for f in op["mesh"]["f"] if len(f) >= 3 and all(abs(v[i][2] - top) < 0.01 for i in f)]
            fp = unary_union([f for f in faces if f.is_valid and f.area > 0])
            if not fp.is_empty:
                items.append((op, place(op, fp), min(p[2] for p in v) + op["at"][2], top + op["at"][2]))
    fronts, blocked = 0, []
    for op, _, _, _ in items:
        if op["op"] != "furniture":
            continue
        for name, kind, sweep, closed, zl, zh in front_sweeps(op["tree"]):
            fronts += 1  # only the ground the front moves into: a clash of the closed unit is a placement fault, not this
            sw, zl, zh = place(op, sweep.difference(closed)), zl + op["at"][2], zh + op["at"][2]
            by = sorted({o2["name"] for o2, fp, l2, h2 in items if o2 is not op and l2 < zh - 10 and h2 > zl + 10
                         and fp.intersection(sw).area > min_area})
            if by:
                blocked.append({"item": op["name"], "front": name, "kind": kind, "by": by})
    return {"furniture_fronts": fronts, "fronts_blocked": blocked}


def _floor_obstacles(ops):
    """Plan footprints (4 corners) and lowest level of everything standing on the floor that is not a finish, light,
    ceiling, rug or curtain: the skirting stops behind these."""
    from .furniture.catalog import tree_bounds

    out = []
    for op in ops:
        if op["op"] != "furniture" or (op.get("item") or {}).get("kind") in ("lighting", "finish", "ceiling", "trim", "opening", "structure") \
                or op["name"].startswith(("Rug", "Curtains", "Door", "Window", "Wall finish", "Floor finish", "Ceiling", "Cove", "False ceiling")):
            continue
        lo, hi = tree_bounds(op["tree"])
        c, sn = math.cos(math.radians(op["rot"])), math.sin(math.radians(op["rot"]))
        corners = [(x * c - y * sn + op["at"][0], x * sn + y * c + op["at"][1]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
        out.append((corners, lo[2] + op["at"][2], op["name"]))
    return out


def _skirting(job, obstacles):
    """One skirting op for a room: one mitred profile run per wall segment."""
    from .detailing import _cut, _skirting_profile

    face, zf, h = job["face"], job["z"], job["height"]
    prof = job.get("prof") or _skirting_profile(job["profile"], 12, h)  # Q4: a cornice job brings its own section
    n = len(face)
    ccw = _area(face) > 0
    offs = {d: (face if d == 0 else _offset(face, d)) for d in {u for u, _ in prof}}
    runs = {}
    for i in range(n):
        if job["edges"][i] is None:
            continue
        a, b = face[i], face[(i + 1) % n]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm = (-u[1], u[0]) if ccw else (u[1], -u[0])  # into the room
        blocked = list(job["edges"][i])  # door and passage spans on this edge
        for corners, zmin, _name in obstacles:
            if zmin > zf + h:
                continue
            ts = [(q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1] for q in corners]
            ds = [(q[0] - a[0]) * nrm[0] + (q[1] - a[1]) * nrm[1] for q in corners]
            if min(ds) < 12 + 2 and max(ds) > -2 and max(ts) > 0 and min(ts) < L:  # stands on the skirting line
                blocked.append((min(ts) - 2, max(ts) + 2))
        runs[i] = (a, u, nrm, L, _cut(0, L, blocked))
    meshes, length = [], 0.0
    for i, (a, u, nrm, L, segs) in runs.items():
        prev_ok = (i - 1) % n in runs and runs[(i - 1) % n][4] and runs[(i - 1) % n][4][-1][1] >= runs[(i - 1) % n][3] - 0.5
        next_ok = (i + 1) % n in runs and runs[(i + 1) % n][4] and runs[(i + 1) % n][4][0][0] <= 0.5
        for s0, e0 in segs:
            def section(t, corner):
                pts = []
                for d, zz in prof:
                    o = offs[d]
                    if corner is not None and o is not None:  # mitre: the corner of the outline offset by this depth
                        q = o[corner]
                    else:
                        q = (a[0] + u[0] * t + nrm[0] * d, a[1] + u[1] * t + nrm[1] * d)
                    pts.append((q[0], q[1], zf + zz))
                return pts
            start = section(s0, i if s0 <= 0.5 and prev_ok else None)
            end = section(e0, (i + 1) % n if e0 >= L - 0.5 and next_ok else None)
            meshes.append(_loft(start, end))
            length += e0 - s0
    if not meshes:
        return None
    kind = job.get("kind", "Skirting")
    item = job.get("bom_item") or f"Skirting {h} x 12 mm oak, {job['profile']} profile, mitred corners"
    return {"op": "furniture", "name": job["name"], "at": [0, 0, 0], "rot": 0, "tag": "AI Trim", "_zone": job["zone"],
            "tree": P.node(kind, children=[P.node(f"{kind} run", [(m, False)], role=kind.lower(), material=FINISHES[job.get("material", "oak")])
                                           for m in meshes],
                           role=kind.lower(), bom=[{"type": "item", "item": item, "qty": round(length / 1000, 2), "unit": "m", "basis": "modelled"}]),
            "item": {"type": "part", "category": kind, "kind": "trim"}}


# ---- AI2c: wall layers ---------------------------------------------------------------------------------------------
def _bbox(q):
    xs, ys = [p[0] for p in q], [p[1] for p in q]
    return (min(xs), min(ys), max(xs), max(ys))


def _footprint(s):
    """The storey's whole footprint: wall hatch + every opening gap + every room, closed and filled. The outline (the
    largest boundary loop) can stop short where an opening splits the outer wall ring, which left half a roof missing
    on the owner's first floor; slabs, the roof, the parapet and the external render use this instead. Same winding as
    the outline (the offsets depend on it)."""
    from shapely.geometry import Polygon as _SP
    from shapely.ops import unary_union
    parts = [_SP(t) for t in s["triangles"] if abs(_area(t)) > 1] + [_SP(_gap_quad(o)) for o in s["openings"]]         + [_SP(r).buffer(2) for r in s["rooms"]] + [_SP(s["outline"])]
    u = unary_union([q.buffer(0) for q in parts]).buffer(5, join_style=2).buffer(-5, join_style=2)
    big = max(getattr(u, "geoms", [u]), key=lambda g_: g_.area)
    fp = [tuple(round(c, 1) for c in q) for q in _SP(big.exterior).simplify(1.0).exterior.coords[:-1]]
    return fp if (_area(fp) > 0) == (_area(s["outline"]) > 0) else fp[::-1]


def _side(nrm):
    return ("E" if nrm[0] > 0 else "W") if abs(nrm[0]) >= abs(nrm[1]) else ("N" if nrm[1] > 0 else "S")


def _facade(ops, s, k, z, H, profile, fa, report):
    """AI7-M9: the design's facade elements on this storey's outer faces (on the render line): stone or brick
    cladding cut round the openings, vertical fins, louvres over the windows (in place of their chajjas), an
    entrance canopy over the ground floor's outside door. Returns the refs of the louvred windows."""
    from . import facade as F
    sides, louvred = fa.get("sides") or {}, set()
    if not sides and not fa.get("canopy"):
        return louvred
    ol, n = s["footprint"], len(s["footprint"])
    gaps = [(_gap_quad(o), o) for o in s["openings"]]
    rep = report.setdefault("facade", collections.Counter())
    for i in range(n):
        p0, p1 = ol[i], ol[(i + 1) % n]
        L = math.dist(p0, p1)
        if L < 600:
            continue
        u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        nrm = (u[1], -u[0]) if _area(ol) > 0 else (-u[1], u[0])
        side = _side(nrm)
        a = (p0[0] + nrm[0] * PLASTER_EXT, p0[1] + nrm[1] * PLASTER_EXT)  # on the render's outer face
        fc = F.face(a, (a[0] + u[0] * L, a[1] + u[1] * L), nrm)
        spans = _edge_gaps(p0, u, nrm, L, gaps)
        heads = {"door": profile.get("door_head", 2100), "window": profile.get("head", 2100)}
        opens = [{"offset": (t0 + t1) / 2, "width": t1 - t0, "sill": o.get("sill_mm", profile.get("sill", 900)) - 50 if o["kind"] == "window" else 0,
                  "head": o.get("head_mm") or heads.get(o["kind"], profile.get("passage_head", 2400)), "kind": o["kind"], "ref": o.get("ref")} for t0, t1, o in spans]
        want = sides.get(side) or {}
        d0 = F.CLAD[want["cladding"]]["t"] if want.get("cladding") else 0  # fixings start on the cladding's face
        trees = []
        if want.get("cladding"):
            trees.append((f"Facade cladding - {s['name']} {side}{i + 1}", F.cladding(fc, z, z + H, want["cladding"], opens)))
        if want.get("fins"):
            free = [(0.0, L)]
            for o in opens:  # fins stand in the wall between openings, never across a window or door
                free = [p for a_, b_ in free for p in ((a_, min(b_, o["offset"] - o["width"] / 2 - 100)), (max(a_, o["offset"] + o["width"] / 2 + 100), b_))
                        if p[1] - p[0] > 300]
            for j, (a_, b_) in enumerate(free):
                trees.append((f"Facade fins - {s['name']} {side}{i + 1}.{j + 1}", F.fins(fc, z, z + H, s0=a_, s1=b_)))
        for o in opens:
            if want.get("louvres") and o["kind"] == "window":
                trees.append((f"Louvres over {o['ref']}", F.louvres(fc, o, z, d0=d0)))
                louvred.add(o["ref"])
            if fa.get("canopy") and k == 0 and o["kind"] == "door" and not rep.get("Entrance canopy") and                     not any(t[0].startswith("Entrance canopy") for t in trees):
                trees.append((f"Entrance canopy over {o['ref']}", F.canopy(fc, o, z, d0=d0)))
        for name, tree in trees:
            ops.append({"op": "furniture", "name": name, "at": [0, 0, 0], "rot": 0, "tag": "AI Facade", "tree": tree,
                        "item": {"type": "part", "category": "Facade - " + name.split(" - ")[0].split(" over ")[0].lower(), "kind": "facade"}})
            rep[name.split(" - ")[0].split(" over ")[0]] += 1
    return louvred


def _render(s, z, H, profile):
    """External render: PLASTER_EXT (18 mm) cement plaster (painted) on every outside face of a storey, one mitred piece per wall
    band, open at the openings (above a door, above and below a window), returned into every window reveal (both jambs
    and the head, from the outer face to the frame). None when the outline cannot be offset."""
    out = _offset(s["footprint"], -PLASTER_EXT)  # outward
    if out is None:
        return None
    gaps = [(_gap_quad(o), o) for o in s["openings"]]
    n = len(out)
    ol = s["footprint"]
    pieces = []
    for i in range(n):
        p0, p1 = ol[i], ol[(i + 1) % n]
        L = math.dist(p0, p1)
        if L < 1:
            continue
        u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        nrm = (u[1], -u[0]) if _area(ol) > 0 else (-u[1], u[0])  # outward, perpendicular to the edge (not via the mitred offset)
        spans = _edge_gaps(p0, u, nrm, L, gaps)
        parts = [(t0, t1, [(z, z + H)]) for t0, t1 in _cut_spans(L, spans)]
        for t0, t1, o in spans:
            head = o.get("head_mm") or (profile.get("door_head", 2100) if o["kind"] == "door" else profile.get("head", 2100) if o["kind"] == "window"
                                        else profile.get("passage_head", 2400))
            parts.append((t0, t1, [(z + head, z + H)] + ([(z, z + o["sill_bottom"])] if o["kind"] == "window" else [])))
            dep = o.get("frame_outer", 0)
            if o["kind"] == "window" and dep > 15 and t1 - t0 > 40:  # Q2: external reveal returns, outer face to the frame
                sill = z + o.get("sill_mm", profile.get("sill", 900))

                def plate(a, b, z0, z1):
                    c = [(p0[0] + u[0] * t - nrm[0] * d, p0[1] + u[1] * t - nrm[1] * d) for t, d in ((a, 0), (b, 0), (b, dep), (a, dep))]
                    return slab(c, z0, z1)
                pieces += [plate(t0, t0 + PLASTER_EXT, sill, z + head - PLASTER_EXT), plate(t1 - PLASTER_EXT, t1, sill, z + head - PLASTER_EXT),
                           plate(t0, t1, z + head - PLASTER_EXT, z + head)]
        for t0, t1, bands in parts:
            q0, q1 = (p0[0] + u[0] * t0, p0[1] + u[1] * t0), (p0[0] + u[0] * t1, p0[1] + u[1] * t1)
            o0 = out[i] if t0 <= 0.5 else (q0[0] + nrm[0] * PLASTER_EXT, q0[1] + nrm[1] * PLASTER_EXT)  # mitred at the corners, square at openings
            o1 = out[(i + 1) % n] if t1 >= L - 0.5 else (q1[0] + nrm[0] * PLASTER_EXT, q1[1] + nrm[1] * PLASTER_EXT)
            for z0, z1 in bands:
                pieces.append(slab([q0, q1, o1, o0], z0, z1))
    area = sum(math.dist(ol[i], ol[(i + 1) % n]) for i in range(n)) * H / 1e6
    return {"op": "furniture", "name": f"External render - {s['name']}", "at": [0, 0, 0], "rot": 0, "tag": "AI Wall finishes",
            "tree": P.node("External render", children=[P.node("Render", [(m, False)], role="wall finish", material=FINISHES["paint_warm_white"])
                                                         for m in pieces], role="wall finish",
                           bom=[{"type": "item", "item": "External render, " + str(PLASTER_EXT) + " mm cement plaster, painted (gross face area, openings not deducted)",
                                 "qty": round(area, 2), "unit": "m2", "basis": "estimate"}]),
            "item": {"type": "part", "category": "Finish - external render", "kind": "finish"}}


def _edge_gaps(p0, u, nrm, L, gaps):
    """Openings lying on a wall edge: (t0, t1, opening) along the edge from p0, sorted. An opening's quad lies in the
    wall behind the face line (nrm points away from the wall); passages drawn inside a room outline also count."""
    out = []
    for q, o in gaps:
        ts = [(v[0] - p0[0]) * u[0] + (v[1] - p0[1]) * u[1] for v in q]
        ds = [(v[0] - p0[0]) * nrm[0] + (v[1] - p0[1]) * nrm[1] for v in q]
        if min(ds) > 5 or max(ds) < -5:
            continue
        t0, t1 = max(0.0, min(ts)), min(L, max(ts))
        if t1 - t0 > 20:
            out.append((t0, t1, o))
    return sorted(out, key=lambda x: x[0])


def _cut_spans(L, spans):
    """[0, L] minus the opening spans: the solid-wall intervals of an edge."""
    out, t = [], 0.0
    for t0, t1, _ in spans:
        if t0 - t > 1:
            out.append((t, t0))
        t = max(t, t1)
    if L - t > 1:
        out.append((t, L))
    return out


def _opening_cover(room, openings):
    """Share of a room outline's area covered by opening footprints (passage zones in thick walls score >= 0.5)."""
    area = abs(_area(room)) or 1.0
    cov = 0.0
    for o in openings:
        x0, y0, x1, y1 = _bbox(_gap_quad(o))
        c = _clip(_clip(_clip(_clip(room, lambda p: p[0] - x0), lambda p: x1 - p[0]), lambda p: p[1] - y0), lambda p: y1 - p[1])
        cov += abs(_area(c)) if len(c) >= 3 else 0.0
    return cov / area


def _room_kinds(storeys, items, profile, sr, void):
    """Room use for every room before anything is built: plan furniture, then the drawing profile (room-name texts or a
    hand profile), then plan context for rooms still unknown (each labelled with its basis):
    - the room holding the stair is the hall (lowest storey) or the landing (upper storeys);
    - an unfurnished 5 - 20 m2 room joined to the dining room by a door or opening is the kitchen (one per storey)."""
    pre = {}
    for si, s in enumerate(storeys):
        for ri, r in enumerate(s["rooms"]):
            kinds = {it["kind"] for it in items if it["room"] is r}
            kind = ("bedroom" if kinds & {"bed", "bed_single"} else "bathroom" if "wc" in kinds else "garage" if "car" in kinds
                    else "dining" if "dining_table" in kinds else "living" if kinds & {"sofa", "loveseat"} else "study" if "desk" in kinds
                    else ("wardrobe" if abs(_area(r)) < 9e6 and kinds <= {"wardrobe", "bench", "plant"} else "bedroom") if "wardrobe" in kinds
                    else "room")  # a small room holding only wardrobes is a walk-in wardrobe, not a bedroom
            source = "plan furniture" if kind != "room" else "unknown"
            for rt, pts in profile.get("room_types", {}).items():
                if any(p[0] == s["name"] and inside((p[1], p[2]), r) for p in pts):
                    kind, source = rt, "drawing profile"
            pre[(si, ri)] = (kind, source)
    for si, s in enumerate(storeys):
        rooms = s["rooms"]
        unknown = [ri for ri, r in enumerate(rooms) if pre[(si, ri)][0] == "room" and _opening_cover(r, s["openings"]) < 0.5]
        if sr and void:
            well = (sr["rect"][0], sr["rect"][1], sr["rect"][2], sr["rect"][3]) if si == 0 else void
            for ri in unknown:
                if _overlap(well, rooms[ri]):
                    pre[(si, ri)] = ("hall" if si == 0 else "landing", "inferred: holds the stair")
        dining = [ri for ri in range(len(rooms)) if pre[(si, ri)][0] == "dining"]
        if dining and not any(pre[(si, ri)][0] == "kitchen" for ri in range(len(rooms))):
            links = [_bbox(_gap_quad(o)) for o in s["openings"] if o["kind"] in ("door", "passage")]
            near = [ri for ri in unknown if pre[(si, ri)][0] == "room" and 5e6 <= abs(_area(rooms[ri])) <= 20e6
                    and any(_overlap((b[0] - 60, b[1] - 60, b[2] + 60, b[3] + 60), rooms[ri]) and
                            any(_overlap((b[0] - 60, b[1] - 60, b[2] + 60, b[3] + 60), rooms[d]) for d in dining) for b in links)]
            if near:
                ri = max(near, key=lambda i: abs(_area(rooms[i])))
                pre[(si, ri)] = ("kitchen", "inferred: next to the dining room")
        for ri in unknown:  # a small enclosed space nobody walks into: a service shaft / duct (to confirm in AI Design)
            if pre[(si, ri)][0] == "room" and abs(_area(rooms[ri])) < 2.5e6:
                pre[(si, ri)] = ("shaft", "inferred: enclosed space under 2.5 m2 (service shaft / duct)")
    return pre
