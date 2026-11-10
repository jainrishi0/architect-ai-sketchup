"""AI7-M2: floor patterns as real geometry (every plank its own piece, clipped to the room), not an image texture.

    herringbone(face, z0, z1, plank=(600, 100), angle=45) -> [polygon pieces], {planks, cut, note}
    meshes(pieces, z0, z1)                                -> extruded meshes for the builder

Herringbone: planks at 90 degrees to each other in diagonal strands (each plank one plank-width along from the last),
strands repeating every plank length; the whole pattern turned `angle` degrees to the room and clipped to its
outline. Cut planks at the walls are counted for the cutting list.
"""

import math

from .furniture import geom as g

PATTERNS = ("herringbone",)


def herringbone(face, plank=(600, 100), angle=45.0):
    from shapely import affinity
    from shapely.geometry import Polygon, box
    L, w = plank
    room = Polygon(face).buffer(0)
    if room.is_empty:
        return [], {"planks": 0, "cut": 0}
    minx, miny, maxx, maxy = room.bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    R = math.hypot(maxx - minx, maxy - miny) / 2 + L
    k_max = int(R // L) + 2
    t_max = int(R // w) + 2
    pieces, whole, cut = [], 0, 0
    for k in range(-k_max, k_max + 1):
        ox, oy = k * L, -k * L
        reach = t_max + k_max * math.ceil(L / w)  # a strand runs diagonally: its planks reach the room over this many steps
        for t in range(-reach, reach):
            for rect in (box(ox + t * w, oy + t * w, ox + t * w + L, oy + t * w + w),
                         box(ox + t * w, oy + t * w + w, ox + t * w + w, oy + t * w + w + L)):
                # only planks near the room: quick reject in the local frame before turning
                rx, ry = rect.centroid.x, rect.centroid.y
                if abs(rx) > R + L or abs(ry) > R + L:
                    continue
                pl = affinity.translate(affinity.rotate(rect, angle, origin=(0, 0)), cx, cy)
                if not pl.intersects(room):
                    continue
                part = pl.intersection(room)
                if part.area < 200:  # slivers under 200 mm2 are left to the filler
                    continue
                full = abs(part.area - pl.area) < 1
                whole += full
                cut += not full
                pieces += [part] if part.geom_type == "Polygon" else [q for q in getattr(part, "geoms", []) if q.geom_type == "Polygon"]
    return pieces, {"planks": whole + cut, "whole": whole, "cut": cut,
                    "note": f"herringbone {L} x {w} mm planks at {angle:g} deg: {whole} whole, {cut} cut at the walls"}


def meshes(pieces, z0, z1):
    out = []
    for p in pieces:
        pts = list(p.exterior.coords)[:-1]
        if len(pts) < 3 or p.interiors:
            continue
        out.append(g.translate(g.extrude(pts, z1 - z0, "XY"), 0, 0, z0))
    return out
