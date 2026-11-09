"""I1: floor plans in the data model of Coohom's public floor-plan import (`POST /floorplan/import/for/partner`), both ways.

The schema is taken from Coohom's public API documentation (docs/coohom-benchmark/VERIFIED_FINDINGS.md): a Plan holds
rooms, walls, holes, pillars, flues and beams; lengths are metres, +Y is north. Nothing here calls Coohom: `export` writes
the JSON body a partner would send, and `load` reads such a body back into millimetres. Their round trip is tested.

Mapping (our model -> Coohom):
- wall: each straight wall solid of the hatch becomes a centreline (`start`, `end`, `thickness`), taken from the solid's
  minimum rotated rectangle. A solid that is not a straight strip (fill < 85 %: a junction, or a hatch the wall split
  left whole) gives one wall per pair of opposite parallel faces; one with no such pair is listed in `unmapped`.
- door / window: a hole on the centreline across the opening, plus a wall across the gap for the hole to sit in (our
  hatch stops at the opening, Coohom cuts holes into a continuous wall). A passage (open gap) has no Coohom hole type,
  so it stays an open gap with no wall and no hole.
- room: `roomTypeId` from ROOM_TYPE_IDS, `position` = a point inside the room (Coohom builds the room from the walls).
- column: a pillar polygon.
"""

ROOM_TYPE_IDS = {"living": 1, "landing": 2, "dining": 3, "bedroom": 4, "study": 6, "kitchen": 7, "bathroom": 8,
                 "hall": 16, "garage": 17, "shaft": 17, "room": 17}  # 17 = Coohom's "custom"
# Coohom room type -> ours. Ids with no counterpart in our room types map to "room" and keep Coohom's name.
COOHOM_ROOM_TYPES = {1: ("living room", "living"), 2: ("corridor", "landing"), 3: ("dining room", "dining"),
                     4: ("bedroom", "bedroom"), 5: ("children room", "bedroom"), 6: ("study", "study"), 7: ("kitchen", "kitchen"),
                     8: ("bathroom", "bathroom"), 9: ("multifunctional room", "room"), 10: ("second bedroom", "bedroom"),
                     11: ("guest bedroom", "bedroom"), 12: ("elderly room", "bedroom"), 13: ("balcony", "room"),
                     14: ("entrance", "hall"), 16: ("entrance hall", "hall"), 17: ("custom", "room"), 18: ("storage room", "room"),
                     19: ("walk-in closet", "room"), 20: ("outdoor", "room"), 21: ("lounge", "living"),
                     22: ("guest dining room", "dining"), 23: ("terrace", "room")}
HOLE_TYPES = ("DOOR", "DOUBLE_DOOR", "SLIDE_DOOR", "WINDOW", "BAY_WINDOW", "FRENCH_WINDOW")
WALL_TYPES = ("LINE", "ARC", "QUADRATIC_BEZIER_CURVE")


def _pt(p):
    return {"x": round(p[0] / 1000, 4), "y": round(p[1] / 1000, 4)}


def _mm(p):
    return (p["x"] * 1000, p["y"] * 1000)


def _centreline(poly):
    """(start, end, thickness) of a strip polygon in mm, or None when the polygon is not a straight strip."""
    r = poly.minimum_rotated_rectangle
    c = list(r.exterior.coords)[:4]
    sides = [((c[i][0] + c[(i + 1) % 4][0]) / 2, (c[i][1] + c[(i + 1) % 4][1]) / 2,
              ((c[(i + 1) % 4][0] - c[i][0]) ** 2 + (c[(i + 1) % 4][1] - c[i][1]) ** 2) ** 0.5) for i in range(4)]
    if not r.area or poly.area / r.area < 0.85:
        return None
    k = 0 if sides[0][2] <= sides[1][2] else 1  # the short sides are the wall ends
    return (sides[k][:2], sides[k + 2][:2], sides[k][2])


def _face_pairs(poly, thick=(40, 700), min_len=100):
    """Centrelines of a wall polygon that is not one strip (a junction cluster, or a hatch the wall split left whole):
    every pair of opposite, parallel boundary edges 40-700 mm apart gives a wall over the length they overlap.
    shortcut: walls overlap at junctions (Coohom joins walls itself); a skeleton would give exact joints if needed."""
    import math

    from shapely.geometry import Point
    polys = [poly] if poly.geom_type == "Polygon" else list(poly.geoms)
    edges = []
    for pg in polys:
        for ring in [pg.exterior, *pg.interiors]:
            c = list(ring.coords)
            edges += [(c[i], c[i + 1]) for i in range(len(c) - 1)
                      if math.dist(c[i], c[i + 1]) >= min_len]
    out = []
    for i, (p0, p1) in enumerate(edges):
        L = math.dist(p0, p1)
        d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        n = (-d[1], d[0])
        for q0, q1 in edges[i + 1:]:
            M = math.dist(q0, q1)
            e = ((q1[0] - q0[0]) / M, (q1[1] - q0[1]) / M)
            if d[0] * e[0] + d[1] * e[1] > -0.999:  # opposite faces of a strip run in opposite directions
                continue
            t = (q0[0] - p0[0]) * n[0] + (q0[1] - p0[1]) * n[1]
            if not thick[0] <= abs(t) <= thick[1]:
                continue
            s0, s1 = sorted(((q0[0] - p0[0]) * d[0] + (q0[1] - p0[1]) * d[1], (q1[0] - p0[0]) * d[0] + (q1[1] - p0[1]) * d[1]))
            a, b = max(0, s0), min(L, s1)
            if b - a < min_len:
                continue
            mid = [(p0[0] + d[0] * x + n[0] * t / 2, p0[1] + d[1] * x + n[1] * t / 2) for x in (a, b)]
            if poly.contains(Point((mid[0][0] + mid[1][0]) / 2, (mid[0][1] + mid[1][1]) / 2)):
                out.append((mid[0], mid[1], abs(t)))
    return out


def export(storeys, wall_height=2800, sill=900, head=2100, name="ARCHITECT AI plan"):
    """One Coohom Plan per storey. `storeys` items: name, walls (triangle lists), columns, openings, rooms (loops),
    kinds ({room index: our type}). Returns {"plans": [...], "unmapped": [...]}."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    plans, unmapped = [], []
    for s in storeys:
        walls, holes, rooms, pillars = [], [], [], []
        for i, tris in enumerate(s["walls"], 1):
            poly = unary_union([Polygon(t) for t in tris if len(t) >= 3]).buffer(0)
            cl = _centreline(poly)
            cls = [cl] if cl else _face_pairs(poly)
            if not cls:
                unmapped.append({"storey": s["name"], "wall": i, "reason": "no pair of parallel wall faces"})
            walls += [{"start": _pt(a), "end": _pt(b), "type": "LINE", "thickness": round(t / 1000, 4),
                       "height": wall_height / 1000} for a, b, t in cls]
        for o in s["openings"]:
            if o["kind"] == "passage":
                continue  # an open gap: no Coohom hole type, no wall across it
            c, d, w = o["centre"], o["dir"], o["width"]
            a, b = (c[0] - d[0] * w / 2, c[1] - d[1] * w / 2), (c[0] + d[0] * w / 2, c[1] + d[1] * w / 2)
            walls.append({"start": _pt(a), "end": _pt(b), "type": "LINE", "thickness": round(o["thickness"] / 1000, 4),
                          "height": wall_height / 1000})
            door = o["kind"] == "door"
            holes.append({"start": _pt(a), "end": _pt(b), "openSide": "RIGHT" if o.get("swing_sign", 1) < 0 else "LEFT",
                          "height": round((head if door else head - sill) / 1000, 3), "groundClearance": 0 if door else sill / 1000,
                          "type": ("DOUBLE_DOOR" if w > 1200 else "DOOR") if door else "WINDOW"})
        for ri, r in enumerate(s["rooms"]):
            kind = s.get("kinds", {}).get(ri, "room")
            p = Polygon(r).representative_point()
            rooms.append({"name": f"{s.get('initial', s['name'][0])}-R{ri + 1} {kind}", "roomTypeId": ROOM_TYPE_IDS.get(kind, 17),
                          "position": _pt((p.x, p.y))})
        for ct in s["columns"]:
            hull = unary_union([Polygon(t) for t in ct if len(t) >= 3]).buffer(0).exterior.coords
            pillars.append({"polygon": [_pt(q) for q in list(hull)[:-1]]})
        plans.append({"name": f"{name} - {s['name']}", "height": wall_height / 1000, "rooms": rooms, "walls": walls,
                      "holes": holes, "pillars": pillars, "flues": [], "beams": []})
    return {"plans": plans, "unmapped": unmapped}


def load(plan):
    """A Coohom Plan body -> millimetres in our terms, checked against the documented schema. Raises ValueError on a
    body the import endpoint would reject (unknown enum, missing required field)."""
    def need(obj, key, what):
        if key not in obj:
            raise ValueError(f"{what}: missing {key}")
        return obj[key]

    H = plan.get("height", 2.8) * 1000
    walls = []
    for i, w in enumerate(plan.get("walls", [])):
        t = w.get("type", "LINE")
        if t not in WALL_TYPES:
            raise ValueError(f"wall {i}: type {t!r}")
        walls.append({"start": _mm(need(w, "start", f"wall {i}")), "end": _mm(need(w, "end", f"wall {i}")), "type": t,
                      "thickness": w.get("thickness", 0.12) * 1000, "height": w.get("height", plan.get("height", 2.8)) * 1000})
    holes = []
    for i, h in enumerate(plan.get("holes", [])):
        t = need(h, "type", f"hole {i}")
        if t not in HOLE_TYPES:
            raise ValueError(f"hole {i}: type {t!r}")
        a, b = _mm(need(h, "start", f"hole {i}")), _mm(need(h, "end", f"hole {i}"))
        holes.append({"kind": "window" if "WINDOW" in t else "door", "coohom_type": t, "start": a, "end": b,
                      "width": ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5, "height": need(h, "height", f"hole {i}") * 1000,
                      "sill": need(h, "groundClearance", f"hole {i}") * 1000, "open_side": h.get("openSide", "LEFT")})
    rooms = []
    for i, r in enumerate(plan.get("rooms", [])):
        tid = r.get("roomTypeId", 17)  # optional in the import schema: custom
        if tid not in COOHOM_ROOM_TYPES:
            raise ValueError(f"room {i}: roomTypeId {tid!r}")
        rooms.append({"name": r.get("name"), "type": COOHOM_ROOM_TYPES[tid][1], "coohom_type": COOHOM_ROOM_TYPES[tid][0],
                      "position": _mm(need(r, "position", f"room {i}"))})
    pillars = [[_mm(p) for p in need(pl, "polygon", "pillar")] for pl in plan.get("pillars", [])]
    return {"name": plan.get("name"), "height": H, "walls": walls, "holes": holes, "rooms": rooms, "pillars": pillars}
