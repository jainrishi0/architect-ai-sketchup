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

    from shapely.geometry import LineString, Point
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
                # the pair overlap stops at the faces of the crossing wall: run on through the junction square while the
                # hatch is there, so corners and T-junctions stay closed (Coohom joins walls on their centrelines)
                ends = []
                for e, sgn in ((mid[0], -1), (mid[1], 1)):
                    x = 0
                    for step in (10, 1):  # coarse, then to the millimetre (opening faces must match exactly)
                        while x < thick[1]:
                            seg = LineString([(e[0] + d[0] * sgn * x, e[1] + d[1] * sgn * x),
                                              (e[0] + d[0] * sgn * (x + step), e[1] + d[1] * sgn * (x + step))]).buffer(abs(t) / 2, cap_style="flat")
                            if seg.difference(poly).area > 0.05 * seg.area:
                                break
                            x += step
                    ends.append((e[0] + d[0] * sgn * x, e[1] + d[1] * sgn * x))
                out.append((ends[0], ends[1], abs(t)))
    return out


def export(storeys, wall_height=2800, sill=900, head=2100, name="ARCHITECT AI plan"):
    """One Coohom Plan per storey. `storeys` items: name, walls (triangle lists), columns, openings, rooms (loops),
    kinds ({room index: our type}). Returns {"plans": [...], "unmapped": [...]}."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    plans, unmapped, passages = [], [], []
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
            if o["kind"] == "passage":  # an open gap: no Coohom hole type, no wall across it. Kept outside the plan body
                c, d, w = o["centre"], o["dir"], o["width"]  # (ours only), so a rebuild still closes the room there
                passages.append({"plan": len(plans), "start": _pt((c[0] - d[0] * w / 2, c[1] - d[1] * w / 2)),
                                 "end": _pt((c[0] + d[0] * w / 2, c[1] + d[1] * w / 2)), "thickness": round(o["thickness"] / 1000, 4)})
                continue
            c, d, w = o["centre"], o["dir"], o["width"]
            a, b = (c[0] - d[0] * w / 2, c[1] - d[1] * w / 2), (c[0] + d[0] * w / 2, c[1] + d[1] * w / 2)
            walls.append({"start": _pt(a), "end": _pt(b), "type": "LINE", "thickness": round(o["thickness"] / 1000, 4),
                          "height": wall_height / 1000})
            door = o["kind"] == "door"
            sv = (o["u"][0] * o.get("swing_sign", 1), o["u"][1] * o.get("swing_sign", 1))  # the side the leaf swings to
            side = "LEFT" if d[0] * sv[1] - d[1] * sv[0] > 0 else "RIGHT"  # our convention: left of start -> end
            holes.append({"start": _pt(a), "end": _pt(b), "openSide": side,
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
        # what the straight walls cannot express (junction nubs, ragged ends of a drawn hatch) goes out as pillar polygons,
        # so the plan keeps every millimetre of the wall hatch and every opening keeps both of its faces
        from shapely.geometry import LineString
        hatch = unary_union([Polygon(t) for tris in list(s["walls"]) + list(s["columns"]) for t in tris if len(t) >= 3]).buffer(0)
        covered = unary_union([LineString([_mm(w["start"]), _mm(w["end"])]).buffer(w["thickness"] * 500, cap_style="flat")
                               for w in walls] + [Polygon([_mm(q) for q in pl["polygon"]]) for pl in pillars])
        rest = hatch.difference(covered).buffer(-0.5, join_style="mitre").buffer(0.5, join_style="mitre")
        for g in (list(rest.geoms) if hasattr(rest, "geoms") else [rest]):
            if g.geom_type == "Polygon" and g.area > 20:
                pillars.append({"polygon": [_pt(q) for q in list(g.exterior.coords)[:-1]]})
                unmapped.append({"storey": s["name"], "pillar": len(pillars), "reason": "wall remnant written as a pillar polygon",
                                 "area_mm2": round(g.area)})
        plans.append({"name": f"{name} - {s['name']}", "height": wall_height / 1000, "rooms": rooms, "walls": walls,
                      "holes": holes, "pillars": pillars, "flues": [], "beams": []})
    return {"plans": plans, "unmapped": unmapped, "passages": passages}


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
                      "sill": need(h, "groundClearance", f"hole {i}") * 1000, "open_side": h.get("openSide", "LEFT"),
                      **({"style": h["style"]} if h.get("style") else {})})
    rooms = []
    for i, r in enumerate(plan.get("rooms", [])):
        tid = r.get("roomTypeId", 17)  # optional in the import schema: custom
        if tid not in COOHOM_ROOM_TYPES:
            raise ValueError(f"room {i}: roomTypeId {tid!r}")
        rooms.append({"name": r.get("name"), "type": COOHOM_ROOM_TYPES[tid][1], "coohom_type": COOHOM_ROOM_TYPES[tid][0],
                      "position": _mm(need(r, "position", f"room {i}"))})
    pillars = [[_mm(p) for p in need(pl, "polygon", "pillar")] for pl in plan.get("pillars", [])]
    return {"name": plan.get("name"), "height": H, "walls": walls, "holes": holes, "rooms": rooms, "pillars": pillars}


SLAB_MM = 200
SHEET_GAP = 20000  # floors are laid side by side on the "sheet", as in a real drawing, and stacked by the profile's dx


def to_build(plans, storey_names=None, passages=None):
    """Coohom Plan bodies (one per floor, lowest first) -> (dump, profile) for cad_house.build: the same input a DWG gives.

    - walls: each centreline becomes its rectangle; all of them (and the pillars) are unioned into the wall hatch, the
      holes are cut out of it, and it is triangulated like an imported hatch;
    - holes: given to the build as its openings (dump["openings"]), so nothing is re-detected from geometry; a door
      hole also gets a door-handle marker and a door-swing line to its `openSide` (left of start -> end, the convention
      `export` writes), so it is classed as a door; a window hole in an exterior wall is classed as a window;
    - rooms: their types go to the profile's room_types at their positions (the drawing's room-name texts, in effect);
    - sill and head come from the window holes (median), the wall height from the plan.
    Curved walls (ARC / QUADRATIC_BEZIER_CURVE), flues and beams are not built: they are listed in profile["unbuilt"]
    rather than straightened. A plan has no stairs, so none are built."""
    import math
    import statistics

    import shapely
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    from . import design_spec as DS

    faces, edges, inserts, storeys, room_types, unbuilt, openings = [], [], [], [], {}, [], {}
    sills, heads, H = [], [], None
    names = storey_names or (["Ground", "First", "Second", "Third"] + [f"Level {k}" for k in range(4, 40)])
    loaded = [load(p) for p in plans]
    for ps in passages or []:  # our own export's open passages (not part of Coohom's schema): openings with no hole
        loaded[ps["plan"]]["holes"].append({"kind": "passage", "start": _mm(ps["start"]), "end": _mm(ps["end"]),
                                            "thickness": ps["thickness"] * 1000, **({"screen": ps["screen"]} if ps.get("screen") else {}),
                                            **({"frame": True} if ps.get("frame") else {})})
    span = max((abs(w[k][0]) for pl in loaded for w in pl["walls"] for k in ("start", "end")), default=0) + SHEET_GAP
    for k, pl in enumerate(loaded):
        ox, comp, name = k * span * 2, f"Component#{k + 1}", names[k]
        H = H or pl["height"]
        pieces, given = [], []
        for w in pl["walls"]:
            if w["type"] != "LINE":
                unbuilt.append({"storey": name, "wall": [w["start"], w["end"]], "reason": f"{w['type']} wall not supported yet"})
                continue
            if math.dist(w["start"], w["end"]) < 1:
                continue
            pieces.append(LineString([w["start"], w["end"]]).buffer(w["thickness"] / 2, cap_style="flat"))
        pieces += [Polygon(p) for p in pl["pillars"] if len(p) >= 3]
        body = unary_union(pieces).buffer(0)
        for h in pl["holes"]:
            (ax, ay), (bx, by) = h["start"], h["end"]
            L = math.dist(h["start"], h["end"])
            if L < 1:
                continue
            d = ((bx - ax) / L, (by - ay) / L)
            n = (-d[1], d[0])
            # the wall the hole is in: its own gap wall (same ends, as `export` writes), else parallel walls through its
            # centre; never a crossing wall (that would cut the opening as deep as the crossing wall is long)
            own = [w for w in pl["walls"] if {tuple(w["start"]), tuple(w["end"])} == {tuple(h["start"]), tuple(h["end"])}]
            par = [w for w in pl["walls"] if w["type"] == "LINE" and math.dist(w["start"], w["end"]) > 1
                   and abs(d[0] * (w["end"][1] - w["start"][1]) - d[1] * (w["end"][0] - w["start"][0])) < 0.05 * math.dist(w["start"], w["end"])
                   and LineString([w["start"], w["end"]]).distance(LineString([h["start"], h["end"]]).centroid) <= w["thickness"] / 2 + 1]
            t = h.get("thickness") or max((w["thickness"] for w in own or par), default=240)
            r = t / 2 + 2  # through the whole wall, a hair over
            body = body.difference(Polygon([(ax - n[0] * r, ay - n[1] * r), (bx - n[0] * r, by - n[1] * r),
                                            (bx + n[0] * r, by + n[1] * r), (ax + n[0] * r, ay + n[1] * r)]))
            u = (-d[1], d[0])  # across the wall; the gap runs to the right of a -> b, as cad_house.openings() finds them
            given.append({"a": (ax - u[0] * t / 2, ay - u[1] * t / 2), "b": (ax + u[0] * t / 2, ay + u[1] * t / 2),
                          "c": (bx + u[0] * t / 2, by + u[1] * t / 2), "d": (bx - u[0] * t / 2, by - u[1] * t / 2),
                          "dir": d, "u": u, "width": round(L, 1), "thickness": round(t, 1),
                          "centre": [round((ax + bx) / 2, 1), round((ay + by) / 2, 1)], "sill": h.get("sill", 0),
                          **({"screen": h["screen"]} if h.get("screen") else {}),
                          **({"style": h["style"], "head": h["sill"] + h["height"]} if h.get("style") and h.get("height") else {}),
                          **({"frame": True} if h.get("frame") else {})})
            c = ((ax + bx) / 2 + ox, (ay + by) / 2)
            if h["kind"] == "door":
                s = 1 if h["open_side"] == "LEFT" else -1
                inserts.append({"id": len(inserts), "block": "door-handle", "tag": "furniture", "path": "coohom#0",
                                "world_mm": [[c[0] - 20, c[1] - 20, 0], [c[0] + 20, c[1] + 20, 0]], "rot_deg": 0, "mirrored": False})
                edges.append(["doors", "coohom#0", [c[0], c[1], 0], [c[0] + n[0] * s * 300, c[1] + n[1] * s * 300, 0]])
            elif h["kind"] == "window" and not h.get("style"):  # a French window or an opening has its own sill and head
                sills.append(h["sill"])
                heads.append(h["sill"] + h["height"])
        body = shapely.set_precision(body, 1.0).buffer(0).simplify(0.5, preserve_topology=True)  # one edge per wall end face
        for pg in ([body] if body.geom_type == "Polygon" else [g for g in getattr(body, "geoms", []) if g.geom_type == "Polygon"]):
            for t in shapely.constrained_delaunay_triangles(pg).geoms:
                tri = [list(p) + [0] for p in t.exterior.coords[:3]]
                faces.append({"tag": "HATCH", "path": f"coohom#0/{comp}#{k + 1}", "loops": [[[p[0] + ox, p[1], 0] for p in tri]]})
        # opening corners onto the hatch's own (millimetre-snapped) vertices: the gap closes the wall loop exactly
        verts = [v for pg in ([body] if body.geom_type == "Polygon" else list(getattr(body, "geoms", [])))
                 if pg.geom_type == "Polygon" for ring in [pg.exterior, *pg.interiors] for v in ring.coords]
        for o in given:
            for key in "abcd":
                q = o[key]
                near = min(verts, key=lambda v: (v[0] - q[0]) ** 2 + (v[1] - q[1]) ** 2, default=None)
                o[key] = tuple(near) if near and math.dist(near, q) <= 3 else (round(q[0]), round(q[1]))
        openings[comp] = given
        for rm in pl["rooms"]:
            kind = rm["type"]
            if kind == "room":  # Coohom "custom" etc.: the name `export` writes ("G-R6 garage") says which of ours, if any
                word = (rm.get("name") or "").split()[-1:]
                kind = word[0] if word and word[0] in DS.ROOM_TYPES and word[0] != "room" else None
            if kind:  # an unknown room is left to the plan reader's own inference (stair hall, shaft, ...)
                room_types.setdefault(kind, []).append([name, rm["position"][0], rm["position"][1]])
        bx = body.bounds if not body.is_empty else (0, 0, 0, 0)
        storeys.append({"name": name, "hatch": comp, "x_range": [ox + bx[0] - SHEET_GAP / 2, ox + bx[2] + SHEET_GAP / 2], "dx": -ox,
                        "z": k * ((H or 2800) + SLAB_MM)})
    sill = statistics.median(sills) if sills else 900
    head = statistics.median(heads) if heads else 2100
    profile = {"root_block": "coohom", "wall_height": H or 2800, "slab_mm": SLAB_MM, "sill": sill, "head": head, "door_head": 2100,
               "passage_head": 2400, "storeys": storeys, "room_types": room_types, "blocks": {}, "unbuilt": unbuilt,
               "source": "Coohom floor-plan import JSON"}
    # with our own passages list every opening is stated: detection then only finds false gaps (column nubs facing
    # each other across a room split it in two); a plain Coohom plan has no passages, so detection still finds them
    return {"wall_faces": faces, "edges": edges, "inserts": inserts, "texts": [], "openings": openings,
            "openings_complete": passages is not None}, profile
