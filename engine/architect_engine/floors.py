"""AI7-M2 / M4: floor patterns as real geometry (every plank its own piece, clipped to the room), not an image texture.

    herringbone(face, plank=(600, 100), angle=45, holes=())  -> [polygon pieces], {planks, whole, cut, note}
    chevron(face, plank=(600, 100), holes=())                -> the same, for chevron
    border(face, width, holes=())                            -> (band pieces, the field left inside the band)
    lay(pattern, face, holes=(), border_mm=0)                -> {"field": pieces, "band": pieces, "info": {...}}
    meshes(pieces, z0, z1)                                   -> extruded meshes for the builder

Herringbone: rectangular planks at 90 degrees to each other in diagonal strands (each plank one plank-width along
from the last), strands repeating every plank length, the whole turned `angle` degrees to the room.
Chevron: planks with both ends mitred at 45 degrees, laid in columns that slope up and down in turn, so the joints
meet in a continuous V; the V points run along the room's long side.
Border: a band of planks along every wall, mitred at the corners; the pattern fills the field inside it.
`holes`: rectangles (x0, y0, x1, y1) kept clear, e.g. the stair well. Cut planks at the walls are counted.
"""

import math

from .furniture import geom as g

PATTERNS = ("herringbone", "chevron")


def _room(face, holes=()):
    from shapely.geometry import Polygon, box
    room = Polygon(face).buffer(0)
    for h in holes:
        room = room.difference(box(*h))
    return room


def _clip(planks, room, tag=None):
    pieces, whole, cut = [], 0, 0
    for pl in planks:
        if not pl.intersects(room):
            continue
        part = pl.intersection(room)
        if part.area < 200:  # slivers under 200 mm2 are left to the filler
            continue
        full = abs(part.area - pl.area) < 1
        whole += full
        cut += not full
        pieces += [part] if part.geom_type == "Polygon" else [q for q in getattr(part, "geoms", []) if q.geom_type == "Polygon"]
    return pieces, whole, cut


def herringbone(face, plank=(600, 100), angle=45.0, holes=(), room=None):
    from shapely import affinity
    from shapely.geometry import box
    L, w = plank
    room = room if room is not None else _room(face, holes)
    if room.is_empty:
        return [], {"planks": 0, "whole": 0, "cut": 0, "note": "no floor"}
    minx, miny, maxx, maxy = room.bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    R = math.hypot(maxx - minx, maxy - miny) / 2 + L
    k_max = int(R // L) + 2
    t_max = int(R // w) + 2
    reach = t_max + k_max * math.ceil(L / w)  # a strand runs diagonally: its planks reach the room over this many steps

    def planks():
        for k in range(-k_max, k_max + 1):
            ox, oy = k * L, -k * L
            for t in range(-reach, reach):
                for rect in (box(ox + t * w, oy + t * w, ox + t * w + L, oy + t * w + w),
                             box(ox + t * w, oy + t * w + w, ox + t * w + w, oy + t * w + w + L)):
                    c = rect.centroid
                    if abs(c.x) > R + L or abs(c.y) > R + L:  # quick reject in the local frame before turning
                        continue
                    yield affinity.translate(affinity.rotate(rect, angle, origin=(0, 0)), cx, cy)
    pieces, whole, cut = _clip(planks(), room)
    return pieces, {"planks": whole + cut, "whole": whole, "cut": cut,
                    "note": f"herringbone {L} x {w} mm planks at {angle:g} deg: {whole} whole, {cut} cut at the walls"}


def chevron(face, plank=(600, 100), holes=(), room=None):
    """Mitred planks: each a parallelogram whose long sides run at 45 degrees; columns of width L*cos45 alternate
    up and down, so one column's plank ends meet the next column's in a V."""
    from shapely import affinity
    from shapely.geometry import Polygon
    L, w = plank
    room = room if room is not None else _room(face, holes)
    if room.is_empty:
        return [], {"planks": 0, "whole": 0, "cut": 0, "note": "no floor"}
    minx, miny, maxx, maxy = room.bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    turn = 90 if (maxx - minx) > (maxy - miny) else 0  # the V points run along the long side (local y)
    c = L / math.sqrt(2)          # column width
    p = w * math.sqrt(2)          # rise between planks along a column
    R = math.hypot(maxx - minx, maxy - miny) / 2 + L
    K, T = int(R // c) + 2, int((R + c) // p) + 2

    def planks():
        for k in range(-K, K):
            x0, x1 = k * c, (k + 1) * c
            for t in range(-T, T):
                y = t * p
                quad = ([(x0, y), (x1, y + c), (x1, y + c + p), (x0, y + p)] if k % 2 == 0 else
                        [(x0, y + c), (x1, y), (x1, y + p), (x0, y + c + p)])
                yield affinity.translate(affinity.rotate(Polygon(quad), turn, origin=(0, 0)), cx, cy)
    pieces, whole, cut = _clip(planks(), room)
    return pieces, {"planks": whole + cut, "whole": whole, "cut": cut,
                    "note": f"chevron {L} x {w} mm planks, ends mitred at 45 deg: {whole} whole, {cut} cut at the walls"}


def border(face, width, holes=()):
    """A band `width` wide along the walls, one mitred piece per wall, and the field inside it (a shapely geometry)."""
    from shapely.geometry import Polygon
    room = _room(face, holes)
    outer = Polygon(face).buffer(0)
    inner = outer.buffer(-width, join_style=2)
    if inner.is_empty or inner.geom_type != "Polygon":
        return [], room
    band = outer.difference(inner)
    o, i = list(outer.exterior.coords)[:-1], list(inner.exterior.coords)[:-1]
    near = [min(i, key=lambda q, a=a: (q[0] - a[0]) ** 2 + (q[1] - a[1]) ** 2) for a in o]
    pieces = []
    for k in range(len(o)):
        quad = Polygon([o[k], o[(k + 1) % len(o)], near[(k + 1) % len(o)], near[k]]).buffer(0).intersection(band)
        for h in holes:
            from shapely.geometry import box
            quad = quad.difference(box(*h))
        pieces += [quad] if quad.geom_type == "Polygon" and quad.area > 200 else \
            [q for q in getattr(quad, "geoms", []) if q.geom_type == "Polygon" and q.area > 200]
    field = inner
    for h in holes:
        from shapely.geometry import box
        field = field.difference(box(*h))
    return pieces, field


def lay(pattern, face, holes=(), border_mm=0, plank=(600, 100)):
    """The whole floor: the pattern in the field and, when border_mm > 0, a band along the walls."""
    if pattern not in PATTERNS:
        raise ValueError(f"floor pattern must be one of {', '.join(PATTERNS)}")
    band, field = (border(face, border_mm, holes) if border_mm else ([], None))
    fn = herringbone if pattern == "herringbone" else chevron
    pieces, info = fn(face, plank, holes=holes, room=field) if pattern == "chevron" else fn(face, plank, 45.0, holes, room=field)
    if band:
        info = {**info, "border_pieces": len(band), "note": info["note"] + f"; a {border_mm} mm border band, mitred at the corners"}
    return {"field": pieces, "band": band, "info": info}


def meshes(pieces, z0, z1):
    out = []
    for p in pieces:
        pts = list(p.exterior.coords)[:-1]
        if len(pts) < 3 or p.interiors:
            continue
        if sum(pts[k][0] * pts[(k + 1) % len(pts)][1] - pts[(k + 1) % len(pts)][0] * pts[k][1] for k in range(len(pts))) < 0:
            pts = pts[::-1]  # counter-clockwise for the extrusion
        out.append(g.translate(g.extrude(pts, z1 - z0, "XY"), 0, 0, z0))
    return out
