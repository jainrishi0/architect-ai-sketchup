"""Geometry and physics behind the climate sheets: sun vectors, ground shadows, sun patches through windows, a wind-driven airflow
network, a simple daylight-factor field and radiation on facades. Millimetres in the plan, metres for heights of neighbours.
Model frame: x east-ish, y up the page; true north is at model azimuth `north_angle` (clockwise from +y), so
model azimuth = compass azimuth + north_angle (the same convention Simulation.rb checks against SketchUp's sun)."""

import datetime as dt
import math

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

try:
    from . import site
except ImportError:  # run from a copy beside the engine package
    from architect_engine import site

EXT_WALL_MM = 230.0
INT_WALL_MM = 150.0
OPENABLE = {"casement": 0.9, "sliding": 0.5, "french": 0.8, "open (unglazed)": 1.0}
SECTOR_NAMES = site.SECTORS
MAX_SHADOW_MM = 45000.0


# ------------------------------------------------------------------ sun
def v_az(az_model):
    """Unit vector (x, y) towards a model azimuth."""
    a = math.radians(az_model)
    return math.sin(a), math.cos(a)


def sun_at(lat, lon, off, day, hour, north=0.0):
    """(alt_deg, compass_az_deg, model_az_deg) of the sun at a local clock hour (float) on a date."""
    alt, az = site.solar_position(lat, lon, site._local_to_utc(day, hour, off))
    return alt, az, (az + north) % 360


def sun_times_h(lat, lon, off, day):
    """(sunrise_h, sunset_h) local decimal hours, or (None, None) in polar night / day."""
    t = site.sun_times(lat, lon, day, off)
    f = lambda s: None if not s else int(s[:2]) + int(s[3:5]) / 60.0  # noqa: E731
    return f(t["sunrise"]), f(t["sunset"]), t


def horizon_alt(obs, az_compass):
    """Obstruction angle (deg) of the site horizon profile at a compass azimuth; 0 with no data."""
    hz = (obs or {}).get("horizon") or {}
    prof = hz.get("alt_deg")
    return site._h_at(prof, az_compass, hz.get("step_deg", 2)) if prof else 0.0


def compass_name(deg):
    return SECTOR_NAMES[int(((deg % 360) + 11.25) // 22.5) % 16]


def angdiff(a, b):
    return abs((a - b + 540) % 360 - 180)


# ------------------------------------------------------------------ shadows
def shadow_of(footprint, height_mm, alt, az_model):
    """Ground shadow (shapely, includes the footprint) of a prism lit by a sun at alt / model azimuth; None when the sun is too low."""
    if alt < 4.0 or footprint is None or footprint.is_empty or height_mm <= 0:
        return None
    ln = min(height_mm / math.tan(math.radians(alt)), MAX_SHADOW_MM)
    sx, sy = v_az(az_model)
    d = (-sx * ln, -sy * ln)
    parts = []
    for poly in (footprint.geoms if hasattr(footprint, "geoms") else [footprint]):
        parts += [poly, affinity.translate(poly, *d)]
        c = list(poly.exterior.coords)
        for a, b in zip(c, c[1:]):
            q = Polygon([a, b, (b[0] + d[0], b[1] + d[1]), (a[0] + d[0], a[1] + d[1])])
            if q.area > 1e-6:
                parts.append(q.buffer(0))
    return unary_union(parts)


def to_model_xy(east_m, north_m, north_angle):
    """A true-north offset in metres (east, north) -> model mm (x, y)."""
    r = math.hypot(east_m, north_m) * 1000.0
    th = math.degrees(math.atan2(east_m, north_m)) + north_angle
    x, y = v_az(th)
    return x * r, y * r


def neighbours(site_data, north_angle, centre=(0.0, 0.0), skip_near=None):
    """Mapped neighbouring buildings of a site lookup as model polygons: [(Polygon mm, height_mm, name, src)]. `skip_near` (a
    polygon) removes the building that is the house itself."""
    out = []
    for f in ((site_data or {}).get("surroundings") or {}).get("features") or []:
        p = f.get("properties") or {}
        if p.get("class") != "building" or not f.get("xy") or len(f["xy"]) < 3:
            continue
        pts = [to_model_xy(e, n, north_angle) for e, n in f["xy"]]
        pts = [(x + centre[0], y + centre[1]) for x, y in pts]
        poly = Polygon(pts).buffer(0)
        if poly.is_empty or poly.area < 4e6:  # under 4 m2: a shed, not a shading building
            continue
        if skip_near is not None and poly.intersects(skip_near.buffer(1500)):
            continue
        h = p.get("height_m") or 6.0
        out.append((poly, float(h) * 1000.0, p.get("name"), p.get("height_src") or "assumed"))
    return out


# ------------------------------------------------------------------ the plan: rooms, walls, openings
class Plan:
    """One storey of the scene as shapely geometry. scene: rooms[{id,name,type,storey,area_m2,outline}], openings[...], storeys, north_angle."""

    def __init__(self, scene, storey=None):
        self.scene = scene
        self.north = float(scene.get("north_angle") or 0.0)
        storeys = scene.get("storeys") or []
        names = [s["name"] for s in storeys] or sorted({r.get("storey") for r in scene["rooms"]}, key=str)
        self.storey = storey if storey in names else (names[0] if names else None)
        self.rooms = []
        for r in scene["rooms"]:
            if r.get("storey") != self.storey or len(r.get("outline") or []) < 3:
                continue
            poly = Polygon([(float(x), float(y)) for x, y in r["outline"]]).buffer(0)
            if poly.is_empty:
                continue
            self.rooms.append(dict(r, poly=poly, centroid=poly.representative_point().coords[0]))
        if not self.rooms:
            raise ValueError(f"no rooms on storey {self.storey!r}")
        lv = next((s for s in storeys if s["name"] == self.storey), {})
        self.z0 = float(lv.get("z") or 0.0)
        self.height_mm = float((lv.get("top") or (self.z0 + 3000.0)) - self.z0)
        self.total_height_mm = float(max([s.get("top") or 0 for s in storeys] + [self.z0 + self.height_mm])) - min([s.get("z") or 0 for s in storeys] + [self.z0])
        self.slab_mm = float(scene.get("slab_mm") or 150.0)
        union = unary_union([r["poly"] for r in self.rooms])
        env = union.buffer(EXT_WALL_MM, join_style=2)
        env = Polygon(env.exterior) if env.geom_type == "Polygon" else unary_union([Polygon(g.exterior) for g in env.geoms])
        self.envelope = env
        self.walls = env.difference(unary_union([r["poly"].buffer(0) for r in self.rooms]))
        self.bounds = env.bounds
        self.centre = ((self.bounds[0] + self.bounds[2]) / 2, (self.bounds[1] + self.bounds[3]) / 2)
        self.openings = [self._opening(o) for o in scene.get("openings", []) if o.get("storey") in (self.storey, None)]
        self.openings = [o for o in self.openings if o]
        # openings cut the poche
        cuts = [o["gap"] for o in self.openings if o.get("gap") is not None]
        if cuts:
            self.walls = self.walls.difference(unary_union(cuts))

    # nearest room edge: distance, outward normal (pointing out of the room), the room
    def _near(self, c, room):
        ring = room["poly"].exterior
        d = ring.distance(Point(c))
        p = ring.interpolate(ring.project(Point(c)))
        coords = list(ring.coords)
        best = None
        for a, b in zip(coords, coords[1:]):
            seg = LineString([a, b])
            dd = seg.distance(Point(c))
            if best is None or dd < best[0]:
                best = (dd, a, b)
        _, a, b = best
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        n = (dy / ln, -dx / ln)
        probe = Point(p.x + n[0] * 60, p.y + n[1] * 60)
        if room["poly"].contains(probe):
            n = (-n[0], -n[1])
        return d, n, (dx / ln, dy / ln)

    def _opening(self, o):
        c = tuple(float(v) for v in o["centre"])
        near = []
        for r in self.rooms:
            d, n, t = self._near(c, r)
            near.append((d, r, n, t))
        near.sort(key=lambda x: x[0])
        reach = float(o.get("wall_mm") or INT_WALL_MM) / 2 + 420
        hit = [x for x in near if x[0] <= reach]
        if not hit:
            return None
        ext = bool(o.get("exterior")) or len(hit) == 1
        d, r, n, t = hit[0]
        if o.get("normal") and ext:
            n = tuple(o["normal"])
            t = (-n[1], n[0])
        w = float(o["width_mm"])
        thk = float(o.get("wall_mm") or (EXT_WALL_MM if ext else INT_WALL_MM))
        a = (c[0] - t[0] * w / 2, c[1] - t[1] * w / 2)
        b = (c[0] + t[0] * w / 2, c[1] + t[1] * w / 2)
        h = thk / 2 + 20
        gap = Polygon([(a[0] - n[0] * h, a[1] - n[1] * h), (b[0] - n[0] * h, b[1] - n[1] * h), (b[0] + n[0] * h, b[1] + n[1] * h), (a[0] + n[0] * h, a[1] + n[1] * h)])
        kind = o.get("kind")
        fam = o.get("family") or ""
        hgt = float(o.get("height_mm") or (1200 if kind == "window" else 2100))
        sill = float(o.get("sill_mm") or 0.0)
        glazed = o.get("glazed", True) and fam != "open (unglazed)" and kind == "window"
        if kind == "window":
            open_m2 = w * hgt / 1e6 * OPENABLE.get(fam, 0.9)
        elif kind == "door":
            open_m2 = (w * hgt / 1e6) if (not ext or fam in ("french", "sliding")) else 0.0
        else:  # passage, door frame, partition screen
            open_m2 = w * hgt / 1e6
        return {"ref": o.get("ref"), "kind": kind, "family": fam, "exterior": ext, "width_mm": w, "height_mm": hgt, "sill_mm": sill, "wall_mm": thk,
                "centre": c, "normal": n, "tangent": t, "a": a, "b": b, "gap": gap, "room": r["id"], "room_b": (hit[1][1]["id"] if (not ext and len(hit) > 1) else None),
                "glazed": bool(glazed), "glazing_m2": (w * hgt / 1e6 if glazed else 0.0), "openable_m2": open_m2,
                "az_model": math.degrees(math.atan2(n[0], n[1])) % 360, "az_compass": (math.degrees(math.atan2(n[0], n[1])) - self.north) % 360}

    def room(self, rid):
        return next((r for r in self.rooms if r["id"] == rid), None)

    def window_openings(self):
        return [o for o in self.openings if o["kind"] == "window" and o["exterior"]]

    def main_room(self, room_id=None):
        """The room the section is cut through: asked for, else the largest habitable room with an exterior window."""
        if room_id:
            r = self.room(room_id) or next((x for x in self.rooms if str(x.get("name", "")).lower() == str(room_id).lower()), None)
            if r:
                return r
        have = {o["room"] for o in self.window_openings()}
        pool = [r for r in self.rooms if r["id"] in have and r.get("type") in ("living", "bedroom", "master bedroom", "dining", "study", "kitchen")] or [r for r in self.rooms if r["id"] in have] or self.rooms
        return max(pool, key=lambda r: r["poly"].area)


# ------------------------------------------------------------------ sun patches through windows
def chajja_cut(z_top, depth, tan_p):
    """Height (mm above the sill datum) above which the sun is blocked by an overhang of `depth` over the window head at z_top."""
    return z_top - depth * tan_p


def window_patch(win, room_poly, alt, az_model, az_compass, overhang_mm=600.0, obs=None):
    """Sunlit floor area (shapely polygon in mm) of one window at a sun position; None when no direct sun enters."""
    if alt < 4.0:
        return None
    if horizon_alt(obs, az_compass) >= alt:
        return None
    sx, sy = v_az(az_model)
    n = win["normal"]
    cosinc = sx * n[0] + sy * n[1]
    if cosinc < 0.03:
        return None
    tanp = math.tan(math.radians(alt)) / cosinc
    z_lo = win["sill_mm"]
    z_top = win["sill_mm"] + win["height_mm"]
    z_hi = min(z_top, chajja_cut(z_top, overhang_mm, tanp)) if overhang_mm > 0 else z_top
    if z_hi - z_lo < 25:
        return None
    k = 1.0 / math.tan(math.radians(alt))

    def off(z):
        return (-sx * z * k, -sy * z * k)

    a, b = win["a"], win["b"]
    q = Polygon([(a[0] + off(z_lo)[0], a[1] + off(z_lo)[1]), (b[0] + off(z_lo)[0], b[1] + off(z_lo)[1]),
                 (b[0] + off(z_hi)[0], b[1] + off(z_hi)[1]), (a[0] + off(z_hi)[0], a[1] + off(z_hi)[1])]).buffer(0)
    p = q.intersection(room_poly)
    return None if p.is_empty or p.area < 2e4 else p


def room_sun_patch(plan, room, alt, az_model, az_compass, overhang_mm=600.0, obs=None):
    ps = []
    for w in plan.window_openings():
        if w["room"] == room["id"] and w["glazed"]:
            p = window_patch(w, room["poly"], alt, az_model, az_compass, overhang_mm, obs)
            if p is not None:
                ps.append(p)
    return unary_union(ps) if ps else None


def sun_hours_room(plan, room, lat, lon, off, day, overhang_mm=600.0, obs=None, step_min=15):
    """Hours with direct sun on the floor of a room on a date, and the peak sunlit area (m2)."""
    hrs = 0.0
    peak = 0.0
    for m in range(0, 24 * 60, step_min):
        alt, az, am = sun_at(lat, lon, off, day, (m + step_min / 2) / 60.0, plan.north)
        if alt < 4:
            continue
        p = room_sun_patch(plan, room, alt, am, az, overhang_mm, obs)
        if p is not None:
            hrs += step_min / 60.0
            peak = max(peak, p.area / 1e6)
    return round(hrs, 2), round(peak, 2)


def facade_sun_hours(lat, lon, off, day, facade_az, north, obs=None, step_min=10):
    """Hours of direct sun on a vertical facade whose outward normal has compass azimuth `facade_az`."""
    h = 0.0
    for m in range(0, 24 * 60, step_min):
        alt, az = site.solar_position(lat, lon, site._local_to_utc(day, (m + step_min / 2) / 60.0, off))
        if alt > 2 and math.cos(math.radians(az - facade_az)) > 0.05 and alt >= horizon_alt(obs, az):
            h += step_min / 60.0
    return round(h, 2)


def required_overhang(lat, lon, off, day, facade_az, hours=range(10, 16), obs=None):
    """Overhang depth per metre of window height that shades the window fully for the daytime hours: 1 / tan(profile angle), worst hour."""
    worst = 0.0
    for hr in hours:
        alt, az = site.solar_position(lat, lon, site._local_to_utc(day, hr + 0.5, off))
        c = math.cos(math.radians(az - facade_az))
        if alt <= 3 or c <= 0.05:
            continue
        tp = math.tan(math.radians(alt)) / c
        worst = max(worst, 1.0 / tp)
    return round(worst, 2)


# ------------------------------------------------------------------ airflow network
CP_TABLE = [(0, 0.60), (30, 0.45), (60, 0.10), (90, -0.45), (135, -0.50), (180, -0.35)]


def cp_wall(wall_az_compass, wind_from):
    """Wind pressure coefficient of a vertical wall (low-rise, isolated; planning values after CIBSE / AIVC tables)."""
    th = angdiff(wall_az_compass, wind_from)
    for (a0, c0), (a1, c1) in zip(CP_TABLE, CP_TABLE[1:]):
        if a0 <= th <= a1:
            return c0 + (c1 - c0) * (th - a0) / (a1 - a0)
    return CP_TABLE[-1][1]


RHO = 1.2
CD = 0.65
# share of an exterior opening that really passes air: insect mesh (about 0.7) x sashes partly open / curtains (about 0.7). Indicative.
EFF_EXT = 0.35


def _q(dp, area):
    return math.copysign(CD * area * math.sqrt(2 * abs(dp) / RHO), dp)


def airflow(plan, wind_from, wind_ms, interior_doors_open=True, ext_doors_open=False):
    """Wind-driven flow through the openings of one storey: pressures of the rooms solved so that every room balances (m3/s).
    Returns {rooms: {id: {in_m3s, out_m3s, ach, through, openable_m2}}, flows: [{ref, from, to, q_m3s, kind, exterior, centre, normal, area_m2, cp?}]}."""
    ids = [r["id"] for r in plan.rooms]
    idx = {r: i for i, r in enumerate(ids)}
    edges = []  # (room i, room j or None, area, pext, opening)
    for o in plan.openings:
        area = o["openable_m2"]
        if o["kind"] == "door" and not o["exterior"] and not interior_doors_open:
            area = 0.0
        if o["kind"] == "door" and o["exterior"] and ext_doors_open:
            area = o["width_mm"] * o["height_mm"] / 1e6
        if area <= 0:
            continue
        if o["exterior"]:
            c = cp_wall(o["az_compass"], wind_from)
            edges.append((idx[o["room"]], None, area * EFF_EXT, 0.5 * RHO * wind_ms ** 2 * c, o, c))
        elif o["room_b"] and o["room_b"] in idx:
            edges.append((idx[o["room"]], idx[o["room_b"]], area, 0.0, o, None))
    n = len(ids)
    p = [0.0] * n
    leak = 0.004  # m2 of cracks to outside so a closed room has a pressure
    for _ in range(400):
        worst = 0.0
        for i in range(n):
            f = 0.0
            dfdp = 1e-9
            for (a, b, area, pe, o, c) in edges:
                if a == i or b == i:
                    other = (p[b] if a == i else p[a]) if b is not None else pe
                    dp = other - p[i]  # positive pressure outside pushes air into room i
                    f += _q(dp, area)
                    dfdp += CD * area * math.sqrt(RHO / (2 * max(abs(dp), 1e-4)))
            f += _q(-p[i], leak)
            dfdp += CD * leak * math.sqrt(RHO / (2 * max(abs(p[i]), 1e-4)))
            step = 0.7 * f / dfdp
            p[i] += step
            worst = max(worst, abs(f))
        if worst < 1e-6:
            break
    flows = []
    rooms = {i: {"in_m3s": 0.0, "out_m3s": 0.0, "openable_m2": 0.0} for i in ids}
    for (a, b, area, pe, o, c) in edges:
        other = p[b] if b is not None else pe
        q = _q(other - p[a], area)  # + = from the other side into room a
        flows.append({"ref": o["ref"], "kind": o["kind"], "exterior": o["exterior"], "room": ids[a], "room_b": ids[b] if b is not None else None,
                      "q_m3s": q, "area_m2": area, "centre": o["centre"], "normal": o["normal"], "cp": c, "az_compass": o["az_compass"]})
        for rid, sgn in ((ids[a], 1), (ids[b], -1) if b is not None else (None, 0)):
            if rid is None:
                continue
            qq = q * sgn
            rooms[rid]["in_m3s" if qq > 0 else "out_m3s"] += abs(qq)
    for o in plan.openings:
        if o["room"] in rooms and o["kind"] in ("window", "door") and o["exterior"] or (o["kind"] == "passage" and o["room"] in rooms):
            rooms[o["room"]]["openable_m2"] += o["openable_m2"]
    for r in plan.rooms:
        d = rooms[r["id"]]
        vol = r["poly"].area / 1e6 * (plan.height_mm / 1000.0)
        flow = max(d["in_m3s"], d["out_m3s"])
        d["ach"] = round(flow * 3600 / vol, 1) if vol else 0.0
        d["volume_m3"] = round(vol, 1)
        d["openable_ratio"] = round(d["openable_m2"] / (r["poly"].area / 1e6), 3) if r["poly"].area else 0.0
        ext_in = sum(1 for f in flows if f["room"] == r["id"] and f["exterior"] and f["q_m3s"] > 1e-4)
        ext_out = sum(1 for f in flows if f["room"] == r["id"] and f["exterior"] and f["q_m3s"] < -1e-4)
        thr_in = d["in_m3s"] > 2e-3
        thr_out = d["out_m3s"] > 2e-3
        d["through"] = "cross-ventilated" if thr_in and thr_out else "inlet only" if thr_in else "outlet only" if thr_out else "stagnant"
        d["ext_inlets"], d["ext_outlets"] = ext_in, ext_out
    return {"rooms": rooms, "flows": flows, "wind_from": wind_from, "wind_ms": wind_ms}


def _chaikin(pts, n=2):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1])
        pts = out
    return pts


def _room_path(poly, a, b):
    """Shortest way from a to b inside a room (mm): straight when the room allows it, else round its inner corners (an L-shaped
    room or a hall goes door to door along its own shape, never through a wall). Visibility graph on the room inset by 250 mm."""
    room_in = poly.buffer(-20)
    if room_in.contains(LineString([a, b])):
        return [a, b]
    inner = poly.buffer(-250)
    if inner.is_empty:
        inner = poly.buffer(-80)
    rings = [inner] if inner.geom_type == "Polygon" else list(getattr(inner, "geoms", []))
    nodes = [tuple(a), tuple(b)] + [tuple(c) for g in rings for c in list(g.exterior.coords)[:-1]]
    n = len(nodes)
    dist = [math.inf] * n
    prev = [None] * n
    dist[0] = 0.0
    done = [False] * n
    for _ in range(n):
        u = min((i for i in range(n) if not done[i]), key=lambda i: dist[i], default=None)
        if u is None or dist[u] == math.inf:
            break
        done[u] = True
        if u == 1:
            break
        for v in range(n):
            if done[v] or v == u:
                continue
            seg = LineString([nodes[u], nodes[v]])
            if seg.length < 1 or not room_in.contains(seg):
                continue
            d = dist[u] + seg.length
            if d < dist[v]:
                dist[v], prev[v] = d, u
    if dist[1] == math.inf:
        return None
    out, i = [], 1
    while i is not None:
        out.append(nodes[i])
        i = prev[i]
    return out[::-1]


def airpaths(plan, result, min_q=2e-4):
    """Streamlines per room from every inlet to every outlet: [{room, pts, q_m3s, from_ref, to_ref}] (mm), clipped to the room."""
    paths = []
    by_room = {}
    for f in result["flows"]:
        for rid, sgn in ((f["room"], 1), (f["room_b"], -1)):
            if rid is None:
                continue
            q = f["q_m3s"] * sgn
            if abs(q) < min_q:
                continue
            by_room.setdefault(rid, []).append((q, f))
    for rid, lst in by_room.items():
        room = plan.room(rid)
        keep_before = len(paths)
        ins = [x for x in lst if x[0] > 0]
        outs = [x for x in lst if x[0] < 0]
        tot_out = sum(-q for q, _ in outs) or 1e-9
        cen = room["centroid"]

        def inside(f, push):
            c, nrm = f["centre"], f["normal"]
            # normal points out of the host room; for the partner room it points in
            sign = -1 if f["room"] == rid else 1
            return (c[0] + nrm[0] * sign * push, c[1] + nrm[1] * sign * push)

        for qi, fi in ins:
            for qo, fo in outs:
                q = min(qi, -qo) * ((-qo) / tot_out) if len(outs) > 1 else min(qi, -qo)
                a, b = inside(fi, 280), inside(fo, 280)
                route = _room_path(room["poly"], a, b)
                if not route:
                    continue
                if len(route) == 2:  # a gentle bow so the stream reads as moving air, kept only when it stays in the room
                    (ax_, ay_), (bx_, by_) = route
                    ln_ = math.hypot(bx_ - ax_, by_ - ay_) or 1.0
                    bow = 0.12 * ln_ * (1 if len(paths) % 2 else -1)
                    mid = ((ax_ + bx_) / 2 - (by_ - ay_) / ln_ * bow, (ay_ + by_) / 2 + (bx_ - ax_) / ln_ * bow)
                    route = [route[0], mid, route[1]] if room["poly"].buffer(-20).contains(LineString([route[0], mid, route[1]])) else [route[0], ((ax_ + bx_) / 2, (ay_ + by_) / 2), route[1]]
                pts = _chaikin(route, 2)
                if not room["poly"].buffer(30).contains(LineString(pts)):
                    pts = route  # smoothing would cut a corner through a wall: keep the straight legs
                paths.append({"room": rid, "pts": [tuple(c) for c in pts], "q_m3s": q, "from_ref": fi["ref"], "to_ref": fo["ref"]})
        mine = sorted(paths[keep_before:], key=lambda p_: -p_["q_m3s"])  # the strongest streams only: a room with many openings stays readable
        top = mine[0]["q_m3s"] if mine else 0.0
        paths[keep_before:] = [p_ for p_ in mine[:3] if p_["q_m3s"] >= 0.25 * top]
    return paths


def stagnant_zones(plan, paths, reach_mm=1900.0):
    """Floor area of each room that no airstream comes within `reach_mm` of (a still-air pocket): {room id: Polygon | None}."""
    out = {}
    for r in plan.rooms:
        ps = [LineString(p["pts"]) for p in paths if p["room"] == r["id"] and len(p["pts"]) > 1]
        if not ps:
            z = r["poly"]
        else:
            z = r["poly"].difference(unary_union(ps).buffer(reach_mm))
        z = z.buffer(-200).buffer(200) if not z.is_empty else z
        out[r["id"]] = z if (not z.is_empty and z.area > 1.2e6) else None
    return out


# ------------------------------------------------------------------ daylight
def daylight_field(plan, room, obs=None, cell_mm=250.0, tau=0.70, work_plane_mm=850.0):
    """Daylight factor (%) on a grid in a room: sky component of each window (CIE overcast sky, split into sample points) + a
    uniform internal reflected component. Returns {cells:[(x, y, df)], avg, min, max, uniformity, area_m2}. Simplified: no side walls
    reveals or furniture; neighbours reduce each window by cos^2 of its obstruction angle."""
    wins = [w for w in plan.window_openings() if w["room"] == room["id"] and w["glazed"]]
    poly = room["poly"]
    minx, miny, maxx, maxy = poly.bounds
    samples = []
    for w in wins:
        nu, nv = max(2, int(w["width_mm"] / 350)), max(2, int(w["height_mm"] / 350))
        az = w["az_compass"]
        ob = horizon_alt(obs, az)
        red = math.cos(math.radians(ob)) ** 2
        da = w["width_mm"] / nu * w["height_mm"] / nv / 1e6
        for i in range(nu):
            for j in range(nv):
                u = (i + 0.5) / nu - 0.5
                z = w["sill_mm"] + (j + 0.5) / nv * w["height_mm"] - work_plane_mm
                c = (w["centre"][0] + w["tangent"][0] * u * w["width_mm"], w["centre"][1] + w["tangent"][1] * u * w["width_mm"])
                samples.append((c, z, w["normal"], da, red))
    a_tot = poly.length / 1e3 * plan.height_mm / 1e3 + 2 * poly.area / 1e6  # all interior surfaces, m2
    win_a = sum(w["glazing_m2"] for w in wins)
    irc = 0.85 * win_a / (a_tot * (1 - 0.5)) * (39.0 * 0.4 + 5.0 * 0.6) if a_tot else 0.0  # BRE split-flux IRC, mean reflectance 0.5, unobstructed
    cells = []
    x = minx + cell_mm / 2
    while x < maxx:
        y = miny + cell_mm / 2
        while y < maxy:
            if poly.buffer(-50).contains(Point(x, y)):
                sc = 0.0
                for c, z, n, da, red in samples:
                    dx, dy = (c[0] - x) / 1000.0, (c[1] - y) / 1000.0
                    dz = z / 1000.0
                    d2 = dx * dx + dy * dy + dz * dz
                    d = math.sqrt(d2)
                    cosb = (dx * n[0] + dy * n[1]) / d  # cosine of the angle between the line point -> window and the window outward normal
                    if cosb <= 0:
                        continue
                    sing = dz / d
                    if sing <= -0.05:
                        continue
                    sing = max(sing, 0.0) + 0.02
                    lum = (1 + 2 * sing) / 3.0
                    sc += lum * da * cosb * sing / d2 * red
                df = 100.0 * tau * sc / (7 * math.pi / 9) + irc
                cells.append((x, y, df))
            y += cell_mm
        x += cell_mm
    vals = [c[2] for c in cells] or [0.0]
    avg = sum(vals) / len(vals)
    return {"cells": cells, "avg": round(avg, 2), "min": round(min(vals), 2), "max": round(max(vals), 2),
            "uniformity": round(min(vals) / avg, 2) if avg else 0.0, "area_m2": round(poly.area / 1e6, 1), "cell_mm": cell_mm, "window_m2": round(win_a, 2)}


def df_band_polys(field, levels):
    """Union of grid cells at or above each daylight-factor level: {level: Polygon}."""
    h = field["cell_mm"] / 2
    out = {}
    for lv in levels:
        cs = [box(x - h, y - h, x + h, y + h) for x, y, df in field["cells"] if df >= lv]
        out[lv] = unary_union(cs).buffer(h * 0.45).buffer(-h * 0.45) if cs else None
    return out


# ------------------------------------------------------------------ radiation on facades
def _erbs(kt):
    if kt < 0.22:
        return 1 - 0.09 * kt
    if kt <= 0.8:
        return 0.9511 - 0.1604 * kt + 4.388 * kt ** 2 - 16.638 * kt ** 3 + 12.336 * kt ** 4
    return 0.165


def daily_on_surfaces(lat, lon, off, day, h_kwh, facade_azimuths):
    """Daily radiation (kWh/m2) on vertical facades (compass azimuths) and the horizontal roof from the measured daily horizontal
    total `h_kwh`. Hourly: extraterrestrial scaled by the daily clearness index, Erbs diffuse split, isotropic sky, ground albedo 0.2."""
    n = day.timetuple().tm_yday
    e0 = 1367.0 * (1 + 0.033 * math.cos(2 * math.pi * n / 365))
    rows = []
    h0 = 0.0
    for hr in range(24):
        alt, az = site.solar_position(lat, lon, site._local_to_utc(day, hr + 0.5, off))
        i0 = max(0.0, e0 * math.sin(math.radians(alt))) if alt > 0 else 0.0
        rows.append((alt, az, i0))
        h0 += i0
    if h0 <= 0:
        return {"roof": 0.0, **{a: 0.0 for a in facade_azimuths}}, 0.0
    kt = max(0.05, min(0.85, h_kwh * 1000.0 / h0))
    kd = _erbs(kt)
    out = {a: 0.0 for a in facade_azimuths}
    roof = 0.0
    for alt, az, i0 in rows:
        if i0 <= 0 or alt <= 2:
            continue
        ih = kt * i0
        idf = kd * ih
        ibn = (ih - idf) / math.sin(math.radians(alt))
        for a in facade_azimuths:
            c = max(0.0, math.cos(math.radians(alt)) * math.cos(math.radians(az - a)))
            out[a] += (ibn * c + idf * 0.5 + 0.2 * ih * 0.5) / 1000.0
        roof += ih / 1000.0
    return {"roof": roof, **out}, kt
