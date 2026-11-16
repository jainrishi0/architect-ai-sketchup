"""Preliminary RCC frame: columns, beams, structural grid and slab thickness.

Indian residential practice (standards.json -> structure, with sources): columns
stand at the junctions of the main walls, never inside a room or in a door; beams
run over the walls so they are hidden; spans of 3.0-4.5 m are preferred, so long
walls get an intermediate column where a cross wall meets them; the structural
grid is read off the column lines. Sizes are thumb rules for a preliminary
layout, not a structural design (an engineer designs to IS 456 / IS 1893).
"""
from __future__ import annotations

from functools import lru_cache
import math
from dataclasses import dataclass, field
from typing import Any

from archcad.building import Building, Rect
from archcad.design_check import standards

GRID_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
MAJOR_WALL_MM = 3000  # walls shorter than this (bath and wardrobe partitions) carry no column of their own


@dataclass
class Frame:
    xs: list[float]                       # grid 1, 2, 3 ... (x positions of column lines)
    ys: list[float]                       # grid A, B, C ... (y positions)
    columns: list[tuple[str, Rect]]       # mark ("C1"), footprint
    column_mm: tuple[float, float]
    beams: list[dict[str, Any]]           # {"mark", "a", "b", "span", "depth", "width"}
    slab_mm: float
    max_span: float
    findings: list[dict[str, Any]] = field(default_factory=list)
    points: list[tuple[float, float]] = field(default_factory=list)  # column centres on the wall lines (before nudging)


def _in_wall(b: Building, x: float, y: float) -> bool:
    """A point is in a wall when no room contains it and no opening cuts it."""
    if any(r.rect.x0 + 1 < x < r.rect.x1 - 1 and r.rect.y0 + 1 < y < r.rect.y1 - 1 for r in b.rooms):
        return False
    # commercial facades are glazed between columns: there a column may split a window, never a door
    glazed = b.building_type != "residential"
    return not any(o.rect.x0 - 1 <= x <= o.rect.x1 + 1 and o.rect.y0 - 1 <= y <= o.rect.y1 + 1
                   for o in b.openings if not (glazed and o.kind == "window"))


def walls(b: Building) -> list[tuple[str, float, float, float]]:
    """Wall centre lines as merged segments: ("v", x, y0, y1) or ("h", y, x0, x1)."""
    fp, inner, t, part = b.footprint, b.interior, b.exterior_wall, b.partition
    raw: dict[tuple[str, float], list[tuple[float, float]]] = {}

    def half(v: float, edge: float) -> float:
        return t / 2 if math.isclose(v, edge) else part / 2

    for room in b.rooms:
        r = room.rect
        x0 = r.x0 - half(r.x0, inner.x0)
        x1 = r.x1 + half(r.x1, inner.x1)
        y0 = r.y0 - half(r.y0, inner.y0)
        y1 = r.y1 + half(r.y1, inner.y1)
        for key, lo, hi in ((("v", round(x0)), y0, y1), (("v", round(x1)), y0, y1),
                            (("h", round(y0)), x0, x1), (("h", round(y1)), x0, x1)):
            raw.setdefault(key, []).append((lo, hi))
    out = []
    for (axis, c), spans in raw.items():
        merged: list[list[float]] = []
        for lo, hi in sorted(spans):
            if merged and lo <= merged[-1][1] + t:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        out += [(axis, float(c), lo, hi) for lo, hi in merged]
    return out


@lru_cache(maxsize=128)  # every plan sheet asks for the same building
def frame(b: Building, storeys: int = 1) -> Frame:
    st = standards()["structure"]
    pref, smax = st["span_preferred_mm"][1], st["span_max_mm"]
    segs = walls(b)
    v = [s for s in segs if s[0] == "v"]
    h = [s for s in segs if s[0] == "h"]
    # junctions: where a vertical and a horizontal wall meet or cross
    junctions: dict[tuple[float, float], int] = {}
    for _, x, ylo, yhi in v:
        for _, y, xlo, xhi in h:
            if xlo - 1 <= x <= xhi + 1 and ylo - 1 <= y <= yhi + 1:
                major = (yhi - ylo >= MAJOR_WALL_MM) + (xhi - xlo >= MAJOR_WALL_MM)
                junctions[(x, y)] = max(junctions.get((x, y), 0), major)
    cols = {p for p, major in junctions.items() if major == 2 and _in_wall(b, *p)}
    cols |= {p for p in _corners(b) if p in junctions or _in_wall(b, *p)}  # every external corner
    for p in _corners(b):
        junctions.setdefault(p, 2)
    # columns closer than 1.2 m: keep one
    kept: list[tuple[float, float]] = []
    corners = set(_corners(b))
    for p in sorted(cols, key=lambda p: (p not in corners, -junctions[p], p[1], p[0])):  # corners are always kept
        if all(math.dist(p, q) >= st["column_min_spacing_mm"] for q in kept):  # closer columns merge into one
            kept.append(p)
    cols = set(kept)
    # long spans: add the junction nearest the middle of the gap on that wall; repeat until nothing changes,
    # since a column added for one wall can open a new long gap on a wall crossing it
    for _ in range(6):
        before = len(cols)
        _split_long(b, segs, cols, junctions, pref)
        if len(cols) == before:
            break
    if not b.columns_above and b.building_type == "residential":
        cols = _thin_close(cols, corners, st["column_min_spacing_mm"], pref)
    # Large halls of offices and restaurants: free-standing columns on an internal grid, with beams across the
    # hall between them and to the walls (downstand beams above the false ceiling are normal there).
    free: set[tuple[float, float]] = set()
    hall_beams: list[tuple[tuple[float, float], tuple[float, float]]] = []
    panels: list[float] = []
    stilt = any(r_.occupancy == "parking" for r_ in b.rooms)  # open stilt parking under a block of flats
    if b.building_type != "residential" or stilt:
        for room in b.rooms:
            r = room.rect
            if room.occupancy not in ("open office", "dining hall", "sales floor", "foyer", "parking") or min(r.w, r.h) <= pref:
                continue
            front = next((o.side for o in b.openings if o.room == room.name and o.kind == "opening" and o.side in "NS"), None)
            gx, gy = _hall_lines(room, pref, front)
            panels.append(max(min(b_ - a for a, b_ in zip([r.x0] + gx, gx + [r.x1])), min(b_ - a for a, b_ in zip([r.y0] + gy, gy + [r.y1]))))
            free |= {(x, y) for x in gx for y in gy}
            inner = b.interior
            half = lambda v, e: b.exterior_wall / 2 if math.isclose(v, e) else b.partition / 2  # noqa: E731
            wall_x0, wall_x1 = r.x0 - half(r.x0, inner.x0), r.x1 + half(r.x1, inner.x1)
            wall_y0, wall_y1 = r.y0 - half(r.y0, inner.y0), r.y1 + half(r.y1, inner.y1)
            def wall_end(px: float, py: float, along: str) -> tuple[float, float]:
                """The beam's bearing column in the wall: here, or slid along the wall out of an opening."""
                for d in range(0, 1501, 100):
                    for s_ in (d, -d):
                        q = (px, py + s_) if along == "y" else (px + s_, py)
                        if _in_wall(b, *q):
                            return q
                return px, py
            for y in gy:  # beam lines across the hall, ending on columns in the side walls
                ends = [wall_end(wall_x0, y, "y"), wall_end(wall_x1, y, "y")]
                pts = [ends[0]] + [(x, y) for x in gx] + [ends[1]]
                hall_beams += list(zip(pts, pts[1:]))
                cols |= {q for q in ends if _in_wall(b, *q)}
            for x in gx:
                ends = [wall_end(x, wall_y0, "x"), wall_end(x, wall_y1, "x")]
                pts = [ends[0]] + [(x, y) for y in gy] + [ends[1]]
                hall_beams += list(zip(pts, pts[1:]))
                cols |= {q for q in ends if _in_wall(b, *q)}
    cols |= free
    if b.columns_above:  # the columns of the floor above come straight down (no transfer beams); the beams above
        cols = set(b.columns_above)  # repeat here, so the open floor (stilt parking, a hall) is framed like the floors
        free = {p for p in cols if not _in_wall(b, *p)}  # it carries
        hall_beams = list(b.beams_above)
        panels = []
        for _ in range(6):  # a long stretch of ground wall between those columns takes one more in the wall
            before = len(cols)
            _split_long(b, segs, cols, junctions, smax)
            if len(cols) == before:
                break
    if not b.columns_above:  # snap near-collinear columns onto one grid line so beams run straight between them
        cols = _snap_grid(b, cols, free, st["grid_snap_mm"])
    # beams: along each wall between neighbouring columns standing on it
    beams_raw: list[tuple[tuple[float, float], tuple[float, float]]] = list(hall_beams)
    tol = st["grid_snap_mm"] + 1  # a column snapped onto a grid line stays on its wall segment
    for axis, c, lo, hi in segs:
        on = sorted(((p[1], p[0]) if axis == "v" else (p[0], p[1])) for p in cols if abs((p[0] if axis == "v" else p[1]) - c) < tol
                    and lo - 1 <= (p[1] if axis == "v" else p[0]) <= hi + 1)
        for (a, ca), (z, cz) in zip(on, on[1:]):
            seg = ((ca, a), (cz, z)) if axis == "v" else ((a, ca), (z, cz))
            if seg not in beams_raw:
                beams_raw.append(seg)
    longest = max((math.dist(*s) for s in beams_raw), default=0.0)
    if b.columns_above:  # deep beams on the party-wall lines may span a hall below (up to 7.5 m), judged apart
        over = lambda s_: _crosses_room(b, s_)  # noqa: E731
        hall_long = max((math.dist(*s_) for s_ in beams_raw if over(s_)), default=0.0)
        longest = max((math.dist(*s_) for s_ in beams_raw if not over(s_)), default=0.0)
    rules = st["column_mm"]
    size = next((r["size_mm"] for r in rules if storeys <= r["storeys_max"] and longest <= r["span_max_mm"]), rules[-1]["size_mm"])
    cw, cd = size
    ratio = st["beam_depth_span_ratio"]
    dmin = st["beam_depth_min_mm"] if storeys <= 2 else st["beam_depth_min_3_storeys_mm"] if storeys == 3 else st["beam_depth_min_3plus_storeys_mm"]
    # a transfer beam (across a room below, carrying the floors above) is deeper: span / 8
    def carries(s_):  # a column from the floor above stands on this beam between its ends
        (ax, ay), (zx, zy) = s_
        return any(min(ax, zx) - 1 <= px <= max(ax, zx) + 1 and min(ay, zy) - 1 <= py <= max(ay, zy) + 1
                   and math.dist((px, py), (ax, ay)) > 300 and math.dist((px, py), (zx, zy)) > 300
                   and abs((zx - ax) * (py - ay) - (zy - ay) * (px - ax)) / max(math.dist((ax, ay), (zx, zy)), 1) < 150
                   for px, py in (b.loads_above or b.columns_above))
    deep = (lambda s_: carries(s_) or _crosses_room(b, s_)) \
        if b.columns_above else (lambda s_: False)
    beams = [{"mark": f"B{i + 1}", "a": a, "b": z, "span": round(math.dist(a, z)), "width": min(cw, st["beam_width_mm"]),
              "depth": max(dmin, math.ceil(math.dist(a, z) / (8 if deep((a, z)) else ratio) / 50) * 50)}
             for i, (a, z) in enumerate(beams_raw)]
    # column footprints: the long side along the longer wall through it, kept inside the footprint
    fp = b.footprint
    columns: list[tuple[str, Rect]] = []
    ordered = sorted(cols, key=lambda p: (round(p[1]), p[0]))
    for i, (x, y) in enumerate(ordered):
        lv = max((s[3] - s[2] for s in v if abs(s[1] - x) < tol and s[2] - 1 <= y <= s[3] + 1), default=0 if (x, y) not in free else 1)
        lh = max((s[3] - s[2] for s in h if abs(s[1] - y) < tol and s[2] - 1 <= x <= s[3] + 1), default=0)
        w, d = (cd, cw) if lh >= lv else (cw, cd)
        r = Rect(x - w / 2, y - d / 2, x + w / 2, y + d / 2)
        dx = max(0.0, fp.x0 - r.x0) - max(0.0, r.x1 - fp.x1)
        dy = max(0.0, fp.y0 - r.y0) - max(0.0, r.y1 - fp.y1)
        columns.append((f"C{i + 1}", Rect(r.x0 + dx, r.y0 + dy, r.x1 + dx, r.y1 + dy)))
    # structural grid: the distinct column lines
    xs = _cluster([p[0] for p in cols])
    ys = _cluster([p[1] for p in cols])
    halls = {r.name for r in b.rooms if r.occupancy in ("open office", "dining hall", "sales floor", "foyer", "parking")} if free else set()
    slab_span = max([min(r.rect.w, r.rect.h) for r in b.rooms if r.name not in halls] + panels, default=0.0)
    slab = next((mm for limit, mm in st["slab_mm_by_span"] if slab_span <= limit), st["slab_mm_by_span"][-1][1])
    conf = st["confidence"]
    pref_ = pref if b.building_type == "residential" else smax
    if stilt and not b.columns_above:  # stilt parking on its own grid: two 2.5 m car bays between columns
        pref_ = max(pref_, 5200.0)
    def held(p):  # a column of the floor above stands on a column here or on a beam here
        if any(math.dist(p, q) < 150 for q in cols):
            return True
        for a_, z_ in beams_raw:
            L = math.dist(a_, z_)
            if L and min(a_[0], z_[0]) - 1 <= p[0] <= max(a_[0], z_[0]) + 1 and min(a_[1], z_[1]) - 1 <= p[1] <= max(a_[1], z_[1]) + 1                     and abs((z_[0] - a_[0]) * (p[1] - a_[1]) - (z_[1] - a_[1]) * (p[0] - a_[0])) / L < 150:
                return True
        return False
    loose = [p for p in (b.loads_above or b.columns_above) if not held(p)]
    findings = ([_f("structure: every column above stands on a column or a beam", "frame", str(len(loose)) + " unsupported",
                    "0", not loose, conf)] if b.columns_above else []) + ([_f("structure: deep beams across rooms below within 9 m (span/8 deep)", "frame", f"{hall_long:.0f}", "<= 9000", hall_long <= 9000, conf)]
                if b.columns_above else []) + [
        _f("structure: column to column span within the limit", "frame", f"{longest:.0f}", f"<= {smax}", longest <= smax, conf),
        # (3.0-4.5 m is the house range; a commercial frame on a 6 m office or retail grid is judged by the limit)
        _f("structure: spans within the preferred range", "frame", f"{longest:.0f}", f"<= {pref_}", longest <= pref_, conf),
        _f("structure: a column at every external corner", "frame",
           "yes" if all(any(math.dist(p, q) < 1 for q in cols) for p in _corners(b)) else "no", "yes",
           all(any(math.dist(p, q) < 1 for q in cols) for p in _corners(b)), conf),
        _f("structure: every column stands in a wall (not in a room or opening)", "frame",
           ", ".join(m for (m, _), p in zip(columns, ordered) if not _in_wall(b, *p) and p not in free) or "all", "all",
           all(_in_wall(b, *p) or p in free for p in ordered), conf),
    ]
    return Frame([float(x) for x in xs], [float(y) for y in ys], columns, (cw, cd), beams, slab, longest, findings,
                 [(float(x), float(y)) for x, y in ordered])


def _snap_grid(b: Building, cols: set, free: set, snap: float) -> set:
    """Columns whose x (or y) differ by less than `snap` share one grid line, if the column still stands in a wall."""
    pts = [p for p in cols if p not in free]
    out = set(free & cols)
    for k in (0, 1):
        vals = sorted({p[k] for p in pts})
        line: dict[float, float] = {}
        for v_ in vals:
            near = [w for w in line.values() if abs(w - v_) <= snap]
            line[v_] = near[0] if near else v_
        pts = [tuple(line[p[j]] if j == k and _in_wall(b, *(line[p[0]], p[1]) if k == 0 else (p[0], line[p[1]])) else p[j] for j in (0, 1)) for p in pts]
    return out | set(pts)


def _thin_close(cols: set, corners: set, spacing: float, pref: float) -> set:
    """Drop a non-corner column within `spacing` of another when the gaps it leaves on its two grid lines stay within pref."""
    def gaps_ok(rest: set, p: tuple[float, float]) -> bool:
        for k in (0, 1):  # the column line (same x, then same y) through p
            line = sorted(q[1 - k] for q in rest if abs(q[k] - p[k]) < 1)
            below = [v for v in line if v < p[1 - k]]
            above = [v for v in line if v > p[1 - k]]
            if below and above and above[0] - below[-1] > pref:
                return False
        return True
    near = lambda p, c: min((math.dist(p, q) for q in c if q != p), default=1e9)  # noqa: E731
    for p in sorted(cols - corners, key=lambda p: near(p, cols)):
        if near(p, cols) >= spacing:
            break
        if gaps_ok(cols - {p}, p):
            cols = cols - {p}
    return cols


def _crosses_room(b: Building, s_) -> bool:
    """Whether a beam runs across a room below (a transfer beam) rather than along a wall: tested at its quarter points."""
    (ax, ay), (zx, zy) = s_
    return any(not _in_wall(b, ax + t * (zx - ax), ay + t * (zy - ay)) for t in (0.25, 0.5, 0.75))


def _split_long(b: Building, segs: list, cols: set, junctions: dict, pref: float) -> None:
    """One pass over the walls: a column at the junction (or wall point) nearest the middle of each gap longer than pref."""
    for axis, c, lo, hi in sorted(segs, key=lambda s: -(s[3] - s[2])):
        if hi - lo < MAJOR_WALL_MM:
            continue
        def on_line() -> list[float]:
            return sorted((p[1] if axis == "v" else p[0]) for p in cols if abs((p[0] if axis == "v" else p[1]) - c) < 1
                          and lo - 1 <= (p[1] if axis == "v" else p[0]) <= hi + 1)
        stops = on_line()
        k = 0
        while k < len(stops) - 1:
            a, z = stops[k], stops[k + 1]
            if z - a > pref:
                mid = (a + z) / 2
                for edge in (2400, 1500, 1000):  # keep 2.4 m from the neighbours where a clear spot allows; junction first, then any clear wall point
                    cand = [q for q in junctions if abs((q[0] if axis == "v" else q[1]) - c) < 1
                            and a + edge <= (q[1] if axis == "v" else q[0]) <= z - edge and _in_wall(b, *q)]
                    if not cand:
                        for d in range(0, int(max(1500, (z - a) / 2 - edge)) + 1, 100):
                            for m in (mid - d, mid + d):
                                q = (c, m) if axis == "v" else (m, c)
                                if min(m - a, z - m) >= edge and _in_wall(b, *q):
                                    cand = [q]
                                    junctions.setdefault(q, 1)
                                    break
                            if cand:
                                break
                    if cand:
                        break
                if cand:
                    q = min(cand, key=lambda q: abs((q[1] if axis == "v" else q[0]) - mid))
                    if q not in cols:
                        cols.add(q)
                        stops = on_line()
                        continue
            k += 1


def _hall_lines(room, pref: float, front: str | None = None) -> tuple[list[float], list[float]]:
    """Column lines inside a hall, in the aisles of its furniture grid (between desk clusters or table rows),
    no further apart than pref where the grid allows."""
    from archcad.commercial import CLUSTER
    r = room.rect
    if room.occupancy == "open office":
        cw, ch = CLUSTER
        ncol, nrow = int((r.w - 1000) // cw), int((r.h - 1300) // ch)
        xs = [r.x0 + (r.w - ncol * cw) / 2 + i * cw for i in range(0, ncol + 1)]
        ys = [r.y0 + 1500 + j * ch for j in range(0, nrow + 1)]  # from the main-aisle edge: aisle centres between rows
    else:  # dining hall or sales floor: 2100 table or gondola grid, columns every second aisle; parking: 2500 car bays
        pitch = 2500.0 if room.occupancy == "parking" else 2100.0
        ncol, nrow = int((r.w - 300) // pitch), int((r.h - 300) // pitch)
        st_ = 1 if room.occupancy == "parking" else 2  # parking: any bay line, thinned below to the span limit
        xs = [r.x0 + (r.w - ncol * pitch) / 2 + i * pitch for i in range(2 if r.w > 2 * pref and st_ == 2 else 1, ncol, st_)]
        ys = [r.y0 + (r.h - nrow * pitch) / 2 + j * pitch for j in range(2 if r.h > 2 * pref and st_ == 2 else 1, nrow, st_)]

    def thin(vals: list[float], lo: float, hi: float) -> list[float]:
        """Keep lines so no span exceeds pref (when the grid allows), dropping the rest."""
        out, last = [], lo
        for k, v in enumerate(vals):
            nxt = vals[k + 1] if k + 1 < len(vals) else hi
            if nxt - last > pref:
                out.append(v)
                last = v
        return out
    inside = lambda v, lo, hi: [x for x in v if lo + 1000 <= x <= hi - 1000]  # noqa: E731
    if room.occupancy == "parking" and front:  # stilt: columns on the lines between car bays, behind the bay row
        n = int((r.w - 200) // 2500)
        x0 = r.x0 + (r.w - n * 2500) / 2
        return thin([x0 + k * 2500 for k in range(1, n)], r.x0, r.x1), [r.y0 + 5000 if front == "S" else r.y1 - 5000]
    return thin(inside(xs, r.x0, r.x1), r.x0, r.x1), thin(inside(ys, r.y0, r.y1), r.y0, r.y1)


def _free(r: Rect, free: set[tuple[float, float]]) -> bool:
    """A free-standing hall column (by design, not a misplaced one)."""
    return any(abs(r.cx - x) < 300 and abs(r.cy - y) < 300 for x, y in free)


def _cluster(vals: list[float], tol: float = 400) -> list[float]:
    """Column lines closer than `tol` share one grid line (the columns stay on their walls, a little off it)."""
    groups: list[list[float]] = []
    for v in sorted(vals):
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [float(round(max(set(g), key=g.count))) for g in groups]  # the line most columns stand on


def _corners(b: Building) -> list[tuple[float, float]]:
    fp, t = b.footprint, b.exterior_wall
    return [(fp.x0 + t / 2, fp.y0 + t / 2), (fp.x1 - t / 2, fp.y0 + t / 2), (fp.x0 + t / 2, fp.y1 - t / 2), (fp.x1 - t / 2, fp.y1 - t / 2)]


def _f(rule: str, subject: str, measured: str, required: str, ok: bool, confidence: str) -> dict[str, Any]:
    from archcad.design_check import _finding  # severity and the common finding shape
    return _finding(rule, subject, measured, required, ok, confidence)


def grid_label(i: int) -> str:
    return GRID_LETTERS[i % len(GRID_LETTERS)]
