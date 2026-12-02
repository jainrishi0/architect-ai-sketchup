"""W4: room-aware fit and clearance / ergonomic checks for Studio furniture. Plan units: millimetres, Z up.

Room   {"polygon": [[x, y], ...],
        "doors":   [{"position": [x, y]  centre of the opening on its wall, "width": 900, "swing": "in" | "out",
                     "hinge": "left" | "right"  seen from inside the room looking at the door}],
        "windows": [{"position": [x, y]  centre on its wall, "span": 1500, "sill": 900, "height": 1200}]}
Piece  {"id", "kind", "center": [x, y], "w": width, "d": depth (mm, the unit's own size), "height", "z0": 0,
        "front": "N" | "E" | "S" | "W"  or  "rot": degrees,  "open_depth": optional door / drawer reach, "door_style": optional}
       A Studio item is built with its front at y = 0 and its depth along +y, so rot 0 faces S (-y), 90 faces E, 180 N, 270 W.

check(room, pieces)  -> {ok, issues: [{piece, rule, need_mm, have_mm, fix}], checked}
place(room, piece, wall=None, others=()) -> {ok, x, y, rot, front, origin, wall, ...}: the piece's back on a wall, clear of
                       doors, windows and the other pieces.

Sources of the numbers (the repo's own):
  walkway 900                    interior_kb architecture.json (exit paths free of furniture, 1.0 m; 900 mm used inside a room)
  wardrobe / drawer front        open_depth + 600  (cad_knowledge.json: keep 900-1000 in front of hinged shutters; the leaf
                                 reach is the standards/india.json shutter_max_width_mm 600 and a drawer pulls out its depth)
  bed sides 600                  cad_knowledge.json bedroom layout (600 beside a bed); one side of a single bed may be a wall
  kitchen aisle 1067             extension/architect_ai/procedural/kitchen.rb RULES 'Work aisle' (NKBA 42 in, one cook)
  work triangle legs 1219-2743 mm, total <= 7925 mm   same file (NKBA 4 to 9 ft each leg, 26 ft total)
  door landing 900 deep          the walkway rule applied to the clear zone inside a door opening
"""

import math

WALKWAY = 900.0
FRONT_EXTRA = 600.0
BED_SIDE = 600.0
KITCHEN_AISLE = 1067.0
TRI_LEG = (1219.0, 2743.0)
TRI_TOTAL = 7925.0
LEAF = 600.0
EPS = 1.0
FRONT = {"S": (0.0, -1.0), "E": (1.0, 0.0), "N": (0.0, 1.0), "W": (-1.0, 0.0)}
ROT = {"S": 0.0, "E": 90.0, "N": 180.0, "W": 270.0}
Z_DEFAULT = {"kitchen_wall": 1400.0}
KITCHEN_KINDS = {"sink": "sink", "kitchen_sink": "sink", "hob": "hob", "cooktop": "hob", "cooker": "hob", "fridge": "fridge",
                 "refrigerator": "fridge"}


def _ccw(poly):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
    return [list(map(float, p)) for p in (poly if a >= 0 else poly[::-1])]


def _rot_of(p):
    if p.get("rot") is not None:
        return float(p["rot"]) % 360
    return ROT[str(p.get("front", "S")).upper()[:1]]


def _rect(p):
    """Corners of the footprint (counter-clockwise) and the front unit vector."""
    r = math.radians(_rot_of(p))
    c, s = math.cos(r), math.sin(r)
    cx, cy = p["center"]
    hw, hd = p["w"] / 2.0, p["d"] / 2.0
    pts = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]
    out = [[cx + c * x - s * y, cy + s * x + c * y] for x, y in pts]
    return out, (s, -c)  # local front (0, -1) rotated


def _z(p):
    z0 = p.get("z0")
    z0 = Z_DEFAULT.get(p.get("kind"), 0.0) if z0 is None else float(z0)
    return z0, z0 + float(p.get("height") or 0.0)


def _seg_x(p, d, a, b):
    """Distance t >= 0 along the ray p + t d (unit d) to segment ab, or None."""
    ex, ey = b[0] - a[0], b[1] - a[1]
    den = d[0] * ey - d[1] * ex
    if abs(den) < 1e-12:
        return None
    qx, qy = a[0] - p[0], a[1] - p[1]
    t = (qx * ey - qy * ex) / den
    u = (qx * d[1] - qy * d[0]) / den
    return t if t >= -1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def _edges(poly):
    return list(zip(poly, poly[1:] + poly[:1]))


def _inside(pt, poly, tol=EPS):
    for a, b in _edges(poly):  # on the boundary counts as inside
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey) or 1e-9
        if abs((pt[0] - a[0]) * ey - (pt[1] - a[1]) * ex) / ln <= tol and -tol <= ((pt[0] - a[0]) * ex + (pt[1] - a[1]) * ey) / ln <= ln + tol:
            return True
    x, y, ins = pt[0], pt[1], False
    for a, b in _edges(poly):
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            ins = not ins
    return ins


def _sat(p, q, tol=0.0):
    """Do two convex polygons overlap by more than tol (mm of penetration)?"""
    for poly in (p, q):
        for a, b in _edges(poly):
            nx, ny = b[1] - a[1], a[0] - b[0]
            ln = math.hypot(nx, ny) or 1e-9
            nx, ny = nx / ln, ny / ln
            pa = [x * nx + y * ny for x, y in p]
            pb = [x * nx + y * ny for x, y in q]
            if max(pa) <= min(pb) + tol or max(pb) <= min(pa) + tol:
                return False
    return True


def _free_run(origin, d, room, obstacles, limit=6000.0):
    """Free distance from origin along d: to a wall (polygon edge) or the first obstacle rectangle."""
    best = limit
    for a, b in _edges(room):
        t = _seg_x(origin, d, a, b)
        if t is not None:
            best = min(best, t)
    for rect in obstacles:
        for a, b in _edges(rect):
            t = _seg_x(origin, d, a, b)
            if t is not None:
                best = min(best, t)
    return max(best, 0.0)


def _clear(room, piece, pieces, origin_side, rect, f):
    """Smallest free run over 5 rays across the given side of the piece. origin_side: 'front' | 'left' | 'right' | 'back'."""
    cx, cy = piece["center"]
    fx, fy = f
    lx, ly = -fy, fx  # left of the front vector
    side = {"front": ((fx, fy), (lx, ly), piece["d"] / 2.0, piece["w"]), "back": ((-fx, -fy), (lx, ly), piece["d"] / 2.0, piece["w"]),
            "left": ((lx, ly), (fx, fy), piece["w"] / 2.0, piece["d"]), "right": ((-lx, -ly), (fx, fy), piece["w"] / 2.0, piece["d"])}[origin_side]
    d, t, off, span = side
    runs = []
    for k in range(5):
        u = (k / 4.0 - 0.5) * (span - 2 * EPS)
        o = (cx + d[0] * (off + EPS) + t[0] * u, cy + d[1] * (off + EPS) + t[1] * u)
        runs.append(_free_run(o, d, room, rect))
    return min(runs)


def _blockers(piece, pieces):
    """Rectangles of the other pieces that stand in the way of someone walking at floor level."""
    out = []
    for q in pieces:
        if q is piece or q.get("id") == piece.get("id"):
            continue
        z0, z1 = _z(q)
        if z0 < 1200.0 and z1 > 100.0:
            out.append(_rect(q)[0])
    return out


def _quarter(hinge, e1, n, r, steps=12):
    pts = [list(hinge)]
    for i in range(steps + 1):
        a = math.radians(90.0 * i / steps)
        pts.append([hinge[0] + r * (math.cos(a) * e1[0] + math.sin(a) * n[0]), hinge[1] + r * (math.cos(a) * e1[1] + math.sin(a) * n[1])])
    return pts


def _wall_of(room, pt):
    """(edge index, a, b, unit along, inward normal, distance) of the room edge nearest to pt (room counter-clockwise)."""
    best = None
    for i, (a, b) in enumerate(_edges(room)):
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey) or 1e-9
        t = max(0.0, min(1.0, ((pt[0] - a[0]) * ex + (pt[1] - a[1]) * ey) / (ln * ln)))
        dist = math.hypot(pt[0] - (a[0] + t * ex), pt[1] - (a[1] + t * ey))
        if best is None or dist < best[5]:
            best = (i, a, b, (ex / ln, ey / ln), (-ey / ln, ex / ln), dist)
    return best


def _door_zones(room, door):
    """(swing polygon or None, landing rectangle) of a door, both inside the room."""
    _, a, b, u, n, _ = _wall_of(room, door["position"])
    wd = float(door.get("width", 900))
    c = door["position"]
    left = str(door.get("hinge", "left")).lower() != "right"
    hinge = [c[0] + u[0] * wd / 2 * (1 if left else -1), c[1] + u[1] * wd / 2 * (1 if left else -1)]
    e1 = (-u[0], -u[1]) if left else (u[0], u[1])
    swing = _quarter(hinge, e1, n, wd) if str(door.get("swing", "in")).lower() == "in" else None
    h = WALKWAY
    land = [[c[0] - u[0] * wd / 2, c[1] - u[1] * wd / 2], [c[0] + u[0] * wd / 2, c[1] + u[1] * wd / 2],
            [c[0] + u[0] * wd / 2 + n[0] * h, c[1] + u[1] * wd / 2 + n[1] * h], [c[0] - u[0] * wd / 2 + n[0] * h, c[1] - u[1] * wd / 2 + n[1] * h]]
    return swing, land


def _seg_rect_dist(a, b, rect):
    """Smallest distance between segment ab and a convex rectangle (0 when they cross)."""
    best = 1e18
    for p, q in _edges(rect):
        best = min(best, _seg_seg(a, b, p, q))
    if _inside(a, rect, 0) and _inside(b, rect, 0):
        return 0.0
    return best


def _pt_seg(p, a, b):
    ex, ey = b[0] - a[0], b[1] - a[1]
    ln2 = ex * ex + ey * ey or 1e-9
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ex + (p[1] - a[1]) * ey) / ln2))
    return math.hypot(p[0] - a[0] - t * ex, p[1] - a[1] - t * ey)


def _seg_seg(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cr(a, b, c) * cr(a, b, d) < 0 and cr(c, d, a) * cr(c, d, b) < 0:
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def _open_depth(p):
    if p.get("open_depth") is not None:
        return float(p["open_depth"])
    k = p.get("kind")
    if k in ("wardrobe", "bookcase", "kitchen_wall"):
        return 0.0 if p.get("door_style") == "sliding" else min(LEAF, float(p["w"]))
    if k in ("dresser", "bedside", "kitchen_base", "tv_unit"):
        return float(p["d"])  # a drawer pulls out about its own depth
    return 0.0


def _issue(piece, rule, need, have, fix):
    return {"piece": piece.get("id"), "rule": rule, "need_mm": round(need, 1), "have_mm": round(have, 1), "fix": fix}


def check(room, pieces):
    poly = _ccw(room["polygon"])
    pieces = [dict(p) for p in pieces]
    issues = []
    rects = {id(p): _rect(p) for p in pieces}
    for p in pieces:
        rect, f = rects[id(p)]
        z0, z1 = _z(p)
        pid = p.get("id")
        # inside the room
        out = [c for c in rect if not _inside(c, poly)]
        if out:
            issues.append(_issue(p, "inside_room", 0, 0, "move the piece inside the room outline"))
        # overlap with another piece in plan and height
        for q in pieces:
            if q is p:  # both pieces of a pair report it: place() looks only at the piece it places
                continue
            q0, q1 = _z(q)
            if z0 < q1 - EPS and q0 < z1 - EPS and _sat(rect, rects[id(q)][0], 2.0):
                issues.append(_issue(p, "overlap", 0, 0, f"separate {pid} and {q.get('id')} or stack them (different heights)"))
        # doors: swing and landing
        for door in room.get("doors", []):
            swing, land = _door_zones(poly, door)
            if z0 < 2000 and swing and _sat(rect, swing, 5.0):
                issues.append(_issue(p, "door_swing", float(door.get("width", 900)), 0, "move the piece out of the door swing, or swing the door outwards"))
            elif z0 < 2000 and _sat(rect, land, 5.0):
                _, a, b, u, n, _d = _wall_of(poly, door["position"])
                have = min(((x - a[0]) * n[0] + (y - a[1]) * n[1]) for x, y in rect)
                issues.append(_issue(p, "walkway", WALKWAY, max(have, 0.0), "keep 900 mm clear inside the door opening"))
        # windows: a piece that reaches the glass
        for w in room.get("windows", []):
            _, a, b, u, n, _d = _wall_of(poly, w["position"])
            sp = float(w.get("span", 1200)) / 2
            wa = (w["position"][0] - u[0] * sp, w["position"][1] - u[1] * sp)
            wb = (w["position"][0] + u[0] * sp, w["position"][1] + u[1] * sp)
            sill = float(w.get("sill", 900))
            head = sill + float(w.get("height", 1200))
            if _seg_rect_dist(wa, wb, rect) <= 100.0 and z1 > sill and z0 < head:
                issues.append(_issue(p, "window_sill", sill, z1, f"lower the piece below the {round(sill)} mm sill, move it off the window or mount it above {round(head)} mm"))
        # front clearance
        k = p.get("kind")
        blockers = _blockers(p, pieces)
        if z0 < 1200 and k not in ("bed",):
            if k == "kitchen_base":
                need, rule = KITCHEN_AISLE, "kitchen_aisle"
            elif k in ("wardrobe", "dresser", "bedside", "bookcase") and _open_depth(p):
                need, rule = _open_depth(p) + FRONT_EXTRA, "front_clearance"
            elif k in ("kitchen_wall",):
                need, rule = 0.0, None
            else:
                need, rule = WALKWAY, "walkway"
            if rule:
                have = _clear(poly, p, pieces, "front", blockers, f)
                if have < need - EPS:
                    issues.append(_issue(p, rule, need, have, f"free {round(need - have)} mm in front: move the piece back or the obstacle away, or reduce its depth"))
        if k == "bed":
            for side in ("left", "right"):
                have = _clear(poly, p, pieces, side, blockers, f)
                single_wall = p["w"] < 1200 and have < EPS
                if have < BED_SIDE - EPS and not single_wall:
                    issues.append(_issue(p, "bed_side", BED_SIDE, have, f"keep 600 mm free at the {side} side of the bed"))
            have = _clear(poly, p, pieces, "front", blockers, f)
            if have < WALKWAY - EPS:
                issues.append(_issue(p, "walkway", WALKWAY, have, "keep 900 mm at the foot of the bed"))
    # kitchen work triangle (centres of sink, hob, fridge)
    tri = {}
    for p in pieces:
        t = KITCHEN_KINDS.get(p.get("kind"))
        if t:
            tri[t] = p
    if len(tri) == 3:
        names = ("sink", "hob", "fridge")
        pts = [tri[n]["center"] for n in names]
        legs = [math.hypot(pts[i][0] - pts[(i + 1) % 3][0], pts[i][1] - pts[(i + 1) % 3][1]) for i in range(3)]
        for i, leg in enumerate(legs):
            a, b = names[i], names[(i + 1) % 3]
            if leg < TRI_LEG[0] - EPS:
                issues.append(_issue(tri[a], "work_triangle_leg", TRI_LEG[0], leg, f"{a} to {b} is too close: move them apart"))
            elif leg > TRI_LEG[1] + EPS:
                issues.append(_issue(tri[a], "work_triangle_leg", TRI_LEG[1], leg, f"{a} to {b} is too far: bring them closer"))
        if sum(legs) > TRI_TOTAL + EPS:
            issues.append(_issue(tri["sink"], "work_triangle_total", TRI_TOTAL, sum(legs), "the three legs add up to more than 7925 mm"))
    return {"ok": not issues, "issues": issues, "checked": len(pieces)}


def _wall_index(poly, wall):
    n = len(poly)
    if wall is None:
        return None
    if isinstance(wall, int) or (isinstance(wall, str) and wall.lstrip("-").isdigit()):
        return int(wall) % n
    want = FRONT[str(wall).upper()[:1]]  # a compass side: the wall whose inward normal faces away from it
    best = None
    for i, (a, b) in enumerate(_edges(poly)):
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey) or 1e-9
        inward = (-ey / ln, ex / ln)
        s = inward[0] * -want[0] + inward[1] * -want[1]  # wall on the N side has inward normal pointing S = front S
        if best is None or s > best[0]:
            best = (s, i)
    return best[1]


def place(room, piece, wall=None, others=(), step=100.0):
    """Put `piece` (kind, w, d, height ...) with its back on a wall and its front into the room, clear of doors, windows and
    `others`. `wall`: an edge index of the polygon, a side 'N'/'E'/'S'/'W' (the wall on that side) or None (try all, longest first).
    Returns {ok, x, y (centre), rot, front, origin (where the item's own origin goes), wall, alternatives}; ok False with
    `issues` (the least bad spot) when nothing fits."""
    poly = _ccw(room["polygon"])
    edges = _edges(poly)
    want = _wall_index(poly, wall)
    order = [want] if want is not None else sorted(range(len(edges)), key=lambda i: -math.hypot(edges[i][1][0] - edges[i][0][0], edges[i][1][1] - edges[i][0][1]))
    best = None
    for i in order:
        a, b = edges[i]
        ex, ey = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(ex, ey)
        if ln < piece["w"] - EPS:
            continue
        u, n = (ex / ln, ey / ln), (-ey / ln, ex / ln)
        rot = math.degrees(math.atan2(n[0], -n[1])) % 360
        lo, hi = piece["w"] / 2, ln - piece["w"] / 2
        spots = [lo, hi, ln / 2]
        k = lo + step
        while k < hi:
            spots.append(k)
            k += step
        for s in spots:
            c = [a[0] + u[0] * s + n[0] * piece["d"] / 2, a[1] + u[1] * s + n[1] * piece["d"] / 2]
            cand = {**piece, "id": piece.get("id") or "new", "center": c, "rot": rot}
            cand.pop("front", None)
            r = check(room, [*others, cand])
            mine = [x for x in r["issues"] if x["piece"] == cand["id"]]
            if not mine:
                rect, _f = _rect(cand)
                th = math.radians(rot)
                ox = c[0] + math.cos(th) * (-piece["w"] / 2) - math.sin(th) * (-piece["d"] / 2)
                oy = c[1] + math.sin(th) * (-piece["w"] / 2) + math.cos(th) * (-piece["d"] / 2)
                front = min(ROT, key=lambda k2: min(abs(ROT[k2] - rot), 360 - abs(ROT[k2] - rot)))
                return {"ok": True, "x": round(c[0], 1), "y": round(c[1], 1), "rot": round(rot, 1), "front": front,
                        "origin": [round(ox, 1), round(oy, 1)], "wall": i, "offset_mm": round(s, 1)}
            if best is None or len(mine) < len(best[0]):
                best = (mine, i, c, rot)
    if best is None:
        return {"ok": False, "issues": [{"piece": piece.get("id"), "rule": "wall_length", "need_mm": piece["w"], "have_mm": 0,
                                         "fix": "no wall is long enough for this piece"}]}
    return {"ok": False, "issues": best[0], "wall": best[1], "x": round(best[2][0], 1), "y": round(best[2][1], 1), "rot": round(best[3], 1)}
