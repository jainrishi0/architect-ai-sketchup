"""Site and climate: location, surroundings, 10-year climate, sun path, overshadowing, design recommendations.

Free, no-key services only (OpenStreetMap Nominatim + Overpass, Open-Meteo), stdlib urllib, cached on disk. Everything
else (sun position, obstruction profile, Koppen, degree days, wind rose, recommendations) is computed here.
Entry points: lookup(params, report), sun_job(params), job(params, report) for the job manager.
"""

import datetime as dt
import hashlib
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "ArchitectAI/1.0"
CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ArchitectAI", "site_cache")
GAP_S = {"nominatim.openstreetmap.org": 1.1, "overpass-api.de": 1.0, "overpass.kumi.systems": 1.0, "overpass.private.coffee": 1.0}  # polite per-host gap
TTL = {"geocode": 30 * 86400, "overpass": 7 * 86400, "archive": 30 * 86400, "forecast": 1800, "elevation": 365 * 86400}
FLOOR_H = 3.0  # metres per storey, also OSM levels -> height
SECTORS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
WIND_BINS = [(0.5, 2.0, "0.5-2"), (2.0, 4.0, "2-4"), (4.0, 6.0, "4-6"), (6.0, 8.0, "6-8"), (8.0, 1e9, ">8")]  # m/s
CAPS = {"building": 250, "road": 120, "water": 30, "green": 60, "poi": 80, "tree": 60}

_state = {"refresh": False}
_last_hit = {}
_lock = threading.Lock()


def _utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


class SiteError(Exception):
    pass


# ---------------------------------------------------------------- network + cache
def _cache_path(key):
    return os.path.join(CACHE_DIR, hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def _fetch(url, data=None, ttl=3600, timeout=30):
    """GET (or POST form data) JSON with disk cache, per-host spacing and one retry. Raises SiteError."""
    key = url + "|" + (data or "")
    path = _cache_path(key)
    if not _state["refresh"]:
        try:
            if time.time() - os.path.getmtime(path) < ttl:
                with open(path, "r", encoding="utf-8") as f:
                    body = json.load(f)
                _state.setdefault("cached", set()).add(urllib.parse.urlparse(url).netloc)
                return body
        except (OSError, ValueError):
            pass
    host = urllib.parse.urlparse(url).netloc
    last_err = None
    for attempt in range(2):
        with _lock:  # one request at a time per process keeps the gap honest
            wait = GAP_S.get(host, 0.3) - (time.time() - _last_hit.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            _last_hit[host] = time.time()
        req = urllib.request.Request(url, data=data.encode("utf-8") if data else None,
                                     headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode("utf-8"))
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(body, f)
            except OSError:
                pass
            return body
        except urllib.error.HTTPError as e:
            reason = ""
            try:
                reason = json.loads(e.read().decode("utf-8")).get("reason", "")
            except Exception:
                pass
            last_err = f"{host} answered HTTP {e.code} {reason}".strip()
            if e.code not in (429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, OSError, ValueError) as e:
            last_err = f"{host} could not be reached ({getattr(e, 'reason', e)})"
        time.sleep(2.0)
    # offline or the service is down: an older saved answer for the same request is better than nothing (the page says so)
    try:
        with open(path, "r", encoding="utf-8") as f:
            body = json.load(f)
        _state.setdefault("stale", []).append(f"{host}: {last_err or 'failed'}; using the copy saved {dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%d %b %Y')}")
        return body
    except (OSError, ValueError):
        pass
    raise SiteError(last_err or f"{host} failed")


# ---------------------------------------------------------------- location
_NUM = r"(-?\d{1,3}(?:\.\d+)?)"


def parse_maps_url(text):
    """Lat/lon from a pasted Google Maps link, an OSM link or plain 'lat, lon'. Returns {lat, lon[, name]} or None."""
    if not isinstance(text, str):
        return None
    t = urllib.parse.unquote(text.strip())
    out = None
    for pat in (r"!3d" + _NUM + r"!4d" + _NUM, r"@" + _NUM + r"," + _NUM,
                r"[?&](?:q|ll|query|center|destination|mlat)=" + _NUM + r"[,\s+&mlon=]+" + _NUM,
                r"#map=\d+/" + _NUM + r"/" + _NUM, r"^\s*" + _NUM + r"\s*[,; ]\s*" + _NUM + r"\s*$"):
        m = re.search(pat, t)
        if m:
            lat, lon = float(m.group(1)), float(m.group(2))
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                out = {"lat": lat, "lon": lon}
                break
    if out is None:
        return None
    m = re.search(r"/maps/place/([^/@?]+)", t)
    if m:
        out["name"] = m.group(1).replace("+", " ").strip()
    return out


def _place_from_url(text):
    """A Google Maps link with a place name but no coordinates -> the name (to geocode), else None."""
    m = re.search(r"/maps/(?:place|search)/([^/@?]+)", urllib.parse.unquote(text))
    return m.group(1).replace("+", " ").strip() if m else None


def _resolve_short(url):
    """maps.app.goo.gl / goo.gl/maps links: follow the redirect (no key, no API) to the long link."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.geturl()
    except (urllib.error.URLError, OSError) as e:
        raise SiteError(f"The short Google Maps link could not be opened ({getattr(e, 'reason', e)}); paste the full link or lat, lon")


def parse_geocode(rows):
    """First Nominatim search result -> location dict. Raises SiteError when nothing was found."""
    if not isinstance(rows, list) or not rows:
        raise SiteError("No place found for that text. Try a fuller address, add the city, or paste lat, lon.")
    r = rows[0]
    a = r.get("address") or {}
    return {"lat": float(r["lat"]), "lon": float(r["lon"]), "name": r.get("name") or r.get("display_name", "").split(",")[0],
            "display_name": r.get("display_name", ""), "country": a.get("country"), "country_code": (a.get("country_code") or "").lower(),
            "state": a.get("state"), "city": a.get("city") or a.get("town") or a.get("village") or a.get("county"),
            "suburb": a.get("suburb") or a.get("neighbourhood"), "postcode": a.get("postcode"), "osm_type": r.get("osm_type"), "osm_id": r.get("osm_id")}


def geocode(query):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"format": "jsonv2", "limit": 1, "addressdetails": 1, "q": query})
    return parse_geocode(_fetch(url, ttl=TTL["geocode"]))


def reverse(lat, lon):
    url = "https://nominatim.openstreetmap.org/reverse?" + urllib.parse.urlencode(
        {"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 16, "addressdetails": 1})
    r = _fetch(url, ttl=TTL["geocode"])
    a = r.get("address") or {}
    return {"name": r.get("name") or (r.get("display_name", "").split(",")[0]), "display_name": r.get("display_name", ""),
            "country": a.get("country"), "country_code": (a.get("country_code") or "").lower(), "state": a.get("state"),
            "city": a.get("city") or a.get("town") or a.get("village") or a.get("county"), "suburb": a.get("suburb") or a.get("neighbourhood")}


def resolve_location(params):
    """query (address / place / pasted link) or lat+lon -> location dict with source."""
    if params.get("lat") is not None and params.get("lon") is not None:
        lat, lon = float(params["lat"]), float(params["lon"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise SiteError("lat must be -90..90 and lon -180..180")
        loc = {"lat": lat, "lon": lon, "source": "latlon"}
        try:
            loc.update(reverse(lat, lon))
        except SiteError:
            loc["name"] = f"{lat:.5f}, {lon:.5f}"
        return loc
    q = str(params.get("query") or "").strip()
    if not q:
        raise SiteError("Give an address, a place name, a Google Maps link or lat and lon.")
    if re.search(r"(maps\.app\.goo\.gl|goo\.gl/maps)", q):
        q = _resolve_short(q if q.startswith("http") else "https://" + q)
    hit = parse_maps_url(q)
    if hit:
        loc = {"lat": hit["lat"], "lon": hit["lon"], "source": "maps_url" if "http" in q else "latlon", "name": hit.get("name")}
        try:
            rv = reverse(hit["lat"], hit["lon"])
            loc.update({k: v for k, v in rv.items() if v and not (k == "name" and loc.get("name"))})
        except SiteError:
            loc.setdefault("name", f"{hit['lat']:.5f}, {hit['lon']:.5f}")
        return loc
    if q.startswith("http"):
        q = _place_from_url(q) or q
    loc = geocode(q)
    loc["source"] = "nominatim"
    return loc


def search_job(params):
    """Address search for the page: up to 8 Nominatim hits (street level when the text has one) as {display_name, lat, lon, type}."""
    q = str(params.get("query") or "").strip()
    if not q:
        raise ValueError("Type an address to search")
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"format": "jsonv2", "limit": 8, "addressdetails": 1, "q": q})
    try:
        rows = _fetch(url, ttl=TTL["geocode"], timeout=20)
    except SiteError as e:
        raise ValueError(f"The address search did not answer ({e}). Click the map or type lat, lon instead.")
    return {"query": q, "hits": [{"display_name": r.get("display_name", ""), "lat": float(r["lat"]), "lon": float(r["lon"]),
                                  "type": r.get("type") or r.get("category") or "", "category": r.get("category") or ""} for r in rows or []]}


def _line_x(p, d, q, e):
    """Intersection of the lines p + t d and q + s e, or None when parallel."""
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1])


def plot_geometry(latlon, lat0, lon0, front_edge=None, setbacks=None, roads=None):
    """The plot outline the owner drew on the map -> metres round the pin, area, perimeter, every edge with the compass direction it faces,
    the front edge (given, else the edge nearest a mapped road, else the first) and the buildable outline inside the setbacks
    (front / rear / side, metres; each edge moved in by its setback, corners re-intersected: exact for convex plots)."""
    pts = [(float(a), float(b)) for a, b in latlon if a is not None and b is not None]
    if len(pts) < 3:
        return None
    proj = _project(lat0, lon0)
    xy = [proj(a, b) for a, b in pts]
    sgn = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(xy, xy[1:] + xy[:1]))
    if sgn < 0:  # counter-clockwise, so (dy, -dx) is the outward normal of every edge
        xy, pts = xy[::-1], pts[::-1]
        if front_edge is not None:
            front_edge = len(xy) - 2 - int(front_edge) if int(front_edge) < len(xy) - 1 else len(xy) - 1
    n = len(xy)
    edges = []
    for i in range(n):
        a, b = xy[i], xy[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1e-9
        nx, ny = dy / ln, -dx / ln
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        road_d = None
        for r in roads or []:
            rxy = r["xy"]
            for p, q in zip(rxy, rxy[1:]):
                d = _seg_dist((p[0] - mid[0], p[1] - mid[1]), (q[0] - mid[0], q[1] - mid[1]))
                road_d = d if road_d is None or d < road_d else road_d
        fd = math.degrees(math.atan2(nx, ny)) % 360
        edges.append({"i": i, "length_m": round(ln, 2), "facing_deg": round(fd, 1), "facing": compass(fd), "n": (nx, ny), "road_m": None if road_d is None else round(road_d, 1)})
    rule = "chosen on the map"
    if front_edge is None or not (0 <= int(front_edge) < n):
        rule = "the edge nearest a mapped road" if any(e["road_m"] is not None for e in edges) else "the first edge drawn"
        near = [e for e in edges if e["road_m"] is not None]
        front_edge = min(near, key=lambda e: e["road_m"])["i"] if near else 0
    fe = edges[int(front_edge)]
    sb = {"front": 3.0, "rear": 1.5, "side": 1.5}
    sb.update({k: float(v) for k, v in (setbacks or {}).items() if k in sb and v is not None})
    rear = min(edges, key=lambda e: e["n"][0] * fe["n"][0] + e["n"][1] * fe["n"][1])["i"]
    for e in edges:
        e["role"] = "front" if e["i"] == fe["i"] else "rear" if e["i"] == rear else "side"
        e["setback_m"] = sb[e["role"]]
    lines = []
    for e in edges:
        a, b = xy[e["i"]], xy[(e["i"] + 1) % n]
        lines.append(((a[0] - e["n"][0] * e["setback_m"], a[1] - e["n"][1] * e["setback_m"]), (b[0] - a[0], b[1] - a[1])))
    inner = []
    for i in range(n):
        p = _line_x(lines[i - 1][0], lines[i - 1][1], lines[i][0], lines[i][1])
        if p is None:
            p = lines[i][0]
        inner.append((round(p[0], 2), round(p[1], 2)))
    ok = all(_inside(p, xy) for p in inner) and sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(inner, inner[1:] + inner[:1])) > 0
    cx, cy = sum(p[0] for p in xy) / n, sum(p[1] for p in xy) / n
    for e in edges:
        e.pop("n")
    return {"latlon": [[round(a, 7), round(b, 7)] for a, b in pts], "xy": [list(p) for p in xy], "area_m2": round(_area(xy), 1),
            "area_ft2": round(_area(xy) * 10.7639), "perimeter_m": round(sum(e["length_m"] for e in edges), 1), "edges": edges,
            "front_edge": fe["i"], "front_facing_deg": fe["facing_deg"], "front_facing": fe["facing"],
            "front_rule": rule,
            "setbacks_m": sb, "buildable_xy": [list(p) for p in inner] if ok else None,
            "buildable_area_m2": round(_area(inner), 1) if ok else None, "centroid_m": [round(cx, 1), round(cy, 1)],
            "note": "Setbacks are inputs (check the local bye-laws); the buildable outline is exact for a convex plot."}


def map_links(lat, lon):
    return {"google_maps": f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}",
            "openstreetmap": f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=18/{lat:.6f}/{lon:.6f}"}


# ---------------------------------------------------------------- sun (NOAA solar position algorithm)
def _terms(jd):
    """Solar declination (deg) and equation of time (minutes) for a Julian day."""
    T = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360
    M = 357.52911 + T * (35999.05029 - 0.0001537 * T)
    e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T)
    Mr = math.radians(M)
    C = (math.sin(Mr) * (1.914602 - T * (0.004817 + 0.000014 * T)) + math.sin(2 * Mr) * (0.019993 - 0.000101 * T)
         + math.sin(3 * Mr) * 0.000289)
    om = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(om))
    eps0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(om))
    decl = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam))))
    y = math.tan(math.radians(eps / 2)) ** 2
    l0 = math.radians(L0)
    eq = 4 * math.degrees(y * math.sin(2 * l0) - 2 * e * math.sin(Mr) + 4 * e * y * math.sin(Mr) * math.cos(2 * l0)
                          - 0.5 * y * y * math.sin(4 * l0) - 1.25 * e * e * math.sin(2 * Mr))
    return decl, eq


def _jd(d):
    """Julian day of a naive UTC datetime."""
    return d.toordinal() + 1721424.5 + (d.hour + d.minute / 60 + d.second / 3600 + d.microsecond / 3.6e9) / 24


def solar_position(lat, lon, when_utc):
    """(altitude_deg, azimuth_deg clockwise from north), geometric (no refraction), for a naive UTC datetime."""
    decl, eq = _terms(_jd(when_utc))
    minutes = when_utc.hour * 60 + when_utc.minute + when_utc.second / 60
    ha = ((minutes + eq + 4 * lon) % 1440) / 4 - 180
    la, de, hr = math.radians(lat), math.radians(decl), math.radians(ha)
    cz = max(-1.0, min(1.0, math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(hr)))
    zen = math.acos(cz)
    sz = math.sin(zen)
    if sz < 1e-9 or abs(math.cos(la)) < 1e-9:
        az = 180.0
    else:
        a = math.degrees(math.acos(max(-1.0, min(1.0, (math.sin(la) * cz - math.sin(de)) / (math.cos(la) * sz)))))
        az = (a + 180) % 360 if ha > 0 else (540 - a) % 360
    return 90 - math.degrees(zen), az


def sun_times(lat, lon, day, offset_h):
    """Sunrise / solar noon / sunset (local 'HH:MM'), day length in hours. Polar day/night -> None times."""
    base = dt.datetime(day.year, day.month, day.day)
    noon_utc = 720 - 4 * lon
    for _ in range(2):  # the equation of time is evaluated at the estimate itself
        decl, eq = _terms(_jd(base + dt.timedelta(minutes=noon_utc)))
        noon_utc = 720 - 4 * lon - eq
    la, de = math.radians(lat), math.radians(decl)
    c = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(de)) - math.tan(la) * math.tan(de)

    def clock(m):
        m = (m + offset_h * 60) % 1440
        return f"{int(m // 60):02d}:{int(m % 60):02d}"

    if c >= 1:
        return {"sunrise": None, "sunset": None, "solar_noon": clock(noon_utc), "day_length_h": 0.0, "polar": "night"}
    if c <= -1:
        return {"sunrise": None, "sunset": None, "solar_noon": clock(noon_utc), "day_length_h": 24.0, "polar": "day"}
    h = math.degrees(math.acos(c))
    return {"sunrise": clock(noon_utc - 4 * h), "sunset": clock(noon_utc + 4 * h), "solar_noon": clock(noon_utc),
            "day_length_h": round(2 * h / 15, 3), "polar": None}


def _local_to_utc(day, hour_float, offset_h):
    return dt.datetime(day.year, day.month, day.day) + dt.timedelta(hours=hour_float - offset_h)


def shadow_ratio(alt):
    return round(1 / math.tan(math.radians(alt)), 3) if alt > 0.5 else None


def compass(az):
    return SECTORS[int(((az % 360) + 11.25) // 22.5) % 16]


def guess_offset(lat, lon, country_code=None):
    """Standard-time offset when Open-Meteo gave none: India 5.5, else lon/15 rounded to half hours. No daylight saving."""
    if country_code == "in" or (6 <= lat <= 37.5 and 68 <= lon <= 97.5 and not country_code):
        return 5.5
    return round(lon / 15 * 2) / 2


def sun_job(params):
    lat, lon = float(params["lat"]), float(params["lon"])
    off = params.get("utc_offset_h")
    off = guess_offset(lat, lon) if off is None else float(off)
    now_local = _utcnow() + dt.timedelta(hours=off)
    day = dt.date.fromisoformat(params["date"]) if params.get("date") else now_local.date()
    if params.get("time"):
        hh, mm = (str(params["time"]).split(":") + ["0"])[:2]
        hour = int(hh) + int(mm) / 60
    else:
        hour = now_local.hour + now_local.minute / 60 if not params.get("date") else 12.0
    alt, az = solar_position(lat, lon, _local_to_utc(day, hour, off))
    out = {"lat": lat, "lon": lon, "utc_offset_h": off, "date": day.isoformat(), "time": f"{int(hour):02d}:{int(round((hour % 1) * 60)) % 60:02d}",
           "altitude_deg": round(alt, 2), "azimuth_deg": round(az, 2), "compass": compass(az), "above_horizon": alt > 0,
           "shadow_ratio": shadow_ratio(alt)}
    out.update(sun_times(lat, lon, day, off))
    return out


def sun_paths(lat, lon, offset_h, year):
    """Hourly sun altitude/azimuth on the solstices, equinoxes and the 21st of every month, plus unit-disc SVG points."""
    days = [(dt.date(year, m, 21), "solstice" if m in (6, 12) else "month") for m in range(1, 13)]
    days += [(dt.date(year, 3, 20), "equinox"), (dt.date(year, 9, 23), "equinox")]
    days.sort(key=lambda x: x[0])
    paths = []
    for d, kind in days:
        rows = []
        for hr in range(0, 24):
            alt, az = solar_position(lat, lon, _local_to_utc(d, hr, offset_h))
            if alt > 0:
                r = (90 - alt) / 90
                rows.append({"hour": hr, "alt": round(alt, 2), "az": round(az, 2), "x": round(math.sin(math.radians(az)) * r, 4),
                             "y": round(-math.cos(math.radians(az)) * r, 4), "shadow_ratio": shadow_ratio(alt)})
        t = sun_times(lat, lon, d, offset_h)
        nh = int(t["solar_noon"][:2]) + int(t["solar_noon"][3:5]) / 60
        noon_alt = round(solar_position(lat, lon, _local_to_utc(d, nh, offset_h))[0], 2)  # at solar noon, not the nearest whole hour
        paths.append({"date": d.isoformat(), "label": d.strftime("%d %b"), "kind": kind, "sunrise": t["sunrise"], "sunset": t["sunset"],
                      "solar_noon": t["solar_noon"], "day_length_h": t["day_length_h"], "noon_alt": noon_alt, "points": rows})
    return {"year": year, "utc_offset_h": offset_h, "paths": paths,
            "svg_note": "x,y on a unit disc, north up, centre = zenith, edge = horizon: x = sin(az)*(90-alt)/90, y = -cos(az)*(90-alt)/90"}


# ---------------------------------------------------------------- surroundings (Overpass)
def _num(v):
    if v is None:
        return None
    m = re.match(r"\s*(-?\d+(?:[.,]\d+)?)\s*(m|ft|')?", str(v))
    if not m:
        return None
    x = float(m.group(1).replace(",", "."))
    return x * 0.3048 if m.group(2) in ("ft", "'") else x


def _overpass_query(lat, lon, r):
    a = f"(around:{r},{lat:.5f},{lon:.5f})"
    amen = "^(school|college|university|kindergarten|hospital|clinic|doctors|pharmacy|marketplace|bus_station|place_of_worship)$"
    parts = [f'way["building"]{a}', f'way["highway"]{a}', f'way["natural"="water"]{a}', f'way["waterway"]{a}',
             f'way["landuse"="reservoir"]{a}', f'way["natural"="wood"]{a}', f'way["leisure"~"^(park|garden|playground|pitch)$"]{a}',
             f'way["landuse"~"^(forest|grass|recreation_ground|village_green|meadow)$"]{a}', f'node["natural"="tree"]{a}',
             f'node["amenity"~"{amen}"]{a}', f'way["amenity"~"{amen}"]{a}', f'node["shop"]{a}', f'way["shop"]{a}',
             f'node["highway"="bus_stop"]{a}', f'node["railway"~"^(station|halt|subway_entrance|tram_stop)$"]{a}',
             f'node["public_transport"="station"]{a}']
    return "[out:json][timeout:40];(" + ";".join(parts) + ";);out geom qt;"


def fetch_overpass(lat, lon, r):
    q = "data=" + urllib.parse.quote(_overpass_query(lat, lon, r))
    err = None
    for host in ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            return _fetch(host, data=q, ttl=TTL["overpass"], timeout=45)
        except SiteError as e:
            err = e
    raise err


def _project(lat0, lon0):
    mx, my = 111320.0 * math.cos(math.radians(lat0)), 110540.0
    return lambda lat, lon: (round((lon - lon0) * mx, 2), round((lat - lat0) * my, 2))


def _area(xy):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(xy, xy[1:] + xy[:1]))) / 2


def _inside(pt, xy):
    x, y, c = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(xy, xy[1:] + xy[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _dist_az(xy):
    cx, cy = sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)
    d = min(math.hypot(x, y) for x, y in xy)
    if _inside((0, 0), xy):
        d = 0.0
    return round(d, 1), round(math.degrees(math.atan2(cx, cy)) % 360, 1)


LOW_BUILDINGS = {"roof", "shed", "garage", "garages", "carport", "hut", "kiosk", "cabin", "service", "toilets"}
HW_RANK = {"motorway": 0, "trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3, "residential": 4, "unclassified": 4, "service": 5}


def parse_overpass(data, lat, lon, default_levels=2):
    """Overpass JSON -> classified features in local metres (x east, y north of the site)."""
    proj = _project(lat, lon)
    out = {"building": [], "road": [], "water": [], "green": [], "poi": [], "tree": []}
    site_building = None
    for el in (data or {}).get("elements", []):
        tags = el.get("tags") or {}
        if el["type"] == "node":
            xy = [proj(el["lat"], el["lon"])]
            ll = [(el["lon"], el["lat"])]
        else:
            g = el.get("geometry") or []
            if len(g) < 2:
                continue
            xy = [proj(p["lat"], p["lon"]) for p in g]
            ll = [(p["lon"], p["lat"]) for p in g]
        base = {"id": f"{el['type']}/{el['id']}", "name": tags.get("name"), "xy": xy, "ll": ll}
        closed = len(xy) > 3 and xy[0] == xy[-1]
        if "building" in tags and el["type"] == "way" and closed:
            ring = xy[:-1]
            lv, h = _num(tags.get("building:levels")), _num(tags.get("height"))
            if h is not None and h > 0:
                height, src = h, "height_tag"
            elif lv is not None and lv > 0:
                height, src = lv * FLOOR_H, "levels_tag"
            else:
                height, src = (1 if tags["building"] in LOW_BUILDINGS else default_levels) * FLOOR_H, "assumed"
            d, az = _dist_az(ring)
            b = dict(base, xy=ring, ll=ll[:-1], kind=tags["building"], levels=lv, height_m=round(height, 1), height_src=src, dist_m=d, az_deg=az,
                     area_m2=round(_area(ring), 1))
            if d == 0.0:
                site_building = b
            else:
                out["building"].append(b)
            if tags.get("amenity") or tags.get("shop"):
                out["poi"].append(dict(base, kind=tags.get("amenity") or "shop", group=_poi_group(tags), dist_m=d, az_deg=az))
            continue
        if el["type"] == "node" and tags.get("natural") == "tree":
            d, az = _dist_az(xy)
            out["tree"].append(dict(base, dist_m=d, az_deg=az))
        elif tags.get("natural") == "water" or tags.get("waterway") or tags.get("landuse") == "reservoir":
            d, az = _dist_az(xy)
            out["water"].append(dict(base, kind=tags.get("water") or tags.get("waterway") or "water", dist_m=d, az_deg=az))
        elif tags.get("natural") == "wood" or tags.get("leisure") in ("park", "garden", "playground", "pitch") or tags.get("landuse") in (
                "forest", "grass", "recreation_ground", "village_green", "meadow"):
            d, az = _dist_az(xy)
            out["green"].append(dict(base, kind=tags.get("leisure") or tags.get("landuse") or "wood", dist_m=d, az_deg=az,
                                     area_m2=round(_area(xy), 1) if closed else None))
        elif tags.get("highway") and tags["highway"] != "bus_stop" and el["type"] == "way":
            d = round(min(_seg_dist(a, b) for a, b in zip(xy, xy[1:])), 1)
            out["road"].append(dict(base, kind=tags["highway"], dist_m=d, az_deg=None, lanes=tags.get("lanes"), oneway=tags.get("oneway")))
        elif tags.get("amenity") or tags.get("shop") or tags.get("railway") or tags.get("public_transport") or tags.get("highway") == "bus_stop":
            d, az = _dist_az(xy)
            out["poi"].append(dict(base, kind=tags.get("amenity") or tags.get("shop") or tags.get("railway") or tags.get("highway") or "station",
                                   group=_poi_group(tags), dist_m=d, az_deg=az))
    for k in out:
        out[k].sort(key=lambda f: (HW_RANK.get(f.get("kind"), 6), f["dist_m"]) if k == "road" else f["dist_m"])
    return {"features": out, "site_building": site_building}


def _seg_dist(a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx, ay + t * dy)


def _poi_group(tags):
    a = tags.get("amenity")
    if a in ("school", "college", "university", "kindergarten"):
        return "school"
    if a in ("hospital", "clinic", "doctors", "pharmacy"):
        return "health"
    if a == "place_of_worship":
        return "worship"
    if tags.get("shop") or a == "marketplace":
        return "shop"
    return "transit"


def summarize_surroundings(parsed, radius):
    f = parsed["features"]
    bl = f["building"]
    hs = [b["height_m"] for b in bl]
    area_circle = math.pi * radius * radius
    srcs = {k: sum(1 for b in bl if b["height_src"] == k) for k in ("height_tag", "levels_tag", "assumed")}
    groups = {}
    for p in f["poi"]:
        groups.setdefault(p["group"], []).append(p)
    poi = {g: {"count": len(v), "nearest_m": v[0]["dist_m"], "nearest_name": v[0].get("name"), "nearest_kind": v[0]["kind"]} for g, v in groups.items()}
    roads = {}
    for r in f["road"]:
        roads[r["kind"]] = roads.get(r["kind"], 0) + 1
    major = [r for r in f["road"] if HW_RANK.get(r["kind"], 6) <= 3]
    green_area = sum(g["area_m2"] or 0 for g in f["green"])
    return {"radius_m": radius, "buildings": {"count": len(bl), "height_sources": srcs, "mean_height_m": round(sum(hs) / len(hs), 1) if hs else None,
                                                "max_height_m": max(hs) if hs else None,
                                                "built_coverage_pct": round(100 * sum(b["area_m2"] for b in bl) / area_circle, 1),
                                                "tallest": [{"name": b.get("name"), "height_m": b["height_m"], "dist_m": b["dist_m"], "az_deg": b["az_deg"],
                                                             "height_src": b["height_src"]} for b in sorted(bl, key=lambda b: -b["height_m"])[:5]]},
            "roads": {"count": len(f["road"]), "by_class": roads,
                      "nearest_major": ({"name": major[0].get("name"), "kind": major[0]["kind"], "dist_m": major[0]["dist_m"]} if major else None)},
            "water": {"count": len(f["water"]), "nearest_m": f["water"][0]["dist_m"] if f["water"] else None,
                      "nearest_name": f["water"][0].get("name") if f["water"] else None},
            "green": {"count": len(f["green"]), "trees_tagged": len(f["tree"]), "green_area_m2": round(green_area), "green_cover_pct_approx": round(min(100, 100 * green_area / area_circle), 1)},
            "poi": poi,
            "site_building": ({"height_m": parsed["site_building"]["height_m"], "levels": parsed["site_building"]["levels"], "name": parsed["site_building"].get("name")}
                              if parsed["site_building"] else None),
            "note": "OpenStreetMap is volunteer-mapped: untagged building heights are assumed (default levels x 3 m); trees and shops are incomplete."}


def feature_list(parsed):
    """GeoJSON-ish features, nearest first, capped per class. ll = lon/lat geometry; xy = metres east/north of the site."""
    feats, totals = [], {}
    for cls, lst in parsed["features"].items():
        totals[cls] = len(lst)
        for f in lst[:CAPS[cls]]:
            if cls in ("tree", "poi") or len(f["ll"]) == 1:
                geom = {"type": "Point", "coordinates": list(f["ll"][0])}
            elif cls == "building" or (cls in ("green", "water") and len(f["xy"]) > 3 and f["xy"][0] == f["xy"][-1]):
                ring = [list(p) for p in f["ll"]]
                geom = {"type": "Polygon", "coordinates": [ring + [ring[0]]]}
            else:
                geom = {"type": "LineString", "coordinates": [list(p) for p in f["ll"]]}
            props = {"class": cls, "id": f["id"], "name": f.get("name"), "kind": f.get("kind"), "dist_m": f["dist_m"], "az_deg": f.get("az_deg")}
            for k in ("height_m", "levels", "height_src", "group"):
                if k in f:
                    props[k] = f[k]
            feats.append({"type": "Feature", "properties": props, "geometry": geom, "xy": [list(p) for p in f["xy"]]})
    return feats, totals, {k: totals[k] > CAPS[k] for k in totals}


# ---------------------------------------------------------------- overshadowing
def horizon_profile(buildings, z_obs, step=2):
    """Obstruction elevation angle per azimuth (every `step` deg) seen from the observer at the site, height z_obs above ground."""
    n = 360 // step
    best, who = [0.0] * n, [None] * n
    for b in buildings:
        rise = b["height_m"] - z_obs
        if rise <= 0:
            continue
        pts = list(b["xy"])
        if pts[0] != pts[-1]:
            pts.append(pts[0])
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            a1 = math.degrees(math.atan2(x1, y1)) % 360
            a2 = math.degrees(math.atan2(x2, y2)) % 360
            d = ((a2 - a1 + 540) % 360) - 180
            if abs(d) < 1e-6 or abs(d) > 179:
                continue
            start, span = (a1 if d > 0 else a2), abs(d)
            ex, ey = x2 - x1, y2 - y1
            k = math.ceil(start / step - 1e-9)
            while k * step <= start + span + 1e-9:
                az = math.radians(k * step)
                ux, uy = math.sin(az), math.cos(az)
                den = ux * ey - uy * ex
                if abs(den) > 1e-9:
                    t = (x1 * ey - y1 * ex) / den
                    if t > 0.5:
                        alt = math.degrees(math.atan2(rise, t))
                        i = k % n
                        if alt > best[i]:
                            best[i], who[i] = alt, b
                k += 1
    return best, who


def _h_at(prof, az, step=2):
    n = len(prof)
    x = (az % 360) / step
    i = int(x) % n
    f = x - int(x)
    return prof[i] * (1 - f) + prof[(i + 1) % n] * f


def obstruction(buildings, z_obs, lat, lon, offset_h, year, facing_deg=None, step=2):
    prof, who = horizon_profile(buildings, z_obs, step)
    per = {}
    for i, b in enumerate(who):
        if b is not None:
            e = per.setdefault(b["id"], {"id": b["id"], "name": b.get("name"), "height_m": b["height_m"], "height_src": b["height_src"],
                                         "dist_m": b["dist_m"], "az_deg": b["az_deg"], "alt_deg": 0.0, "az_from": i * step, "az_to": i * step})
            e["alt_deg"] = round(max(e["alt_deg"], prof[i]), 1)
            e["az_to"] = i * step
    blockers = sorted(per.values(), key=lambda e: -e["alt_deg"])[:12]
    svf = round(100 * sum(math.cos(math.radians(h)) ** 2 for h in prof) / len(prof), 1)
    horizon = {"step_deg": step, "alt_deg": [round(h, 1) for h in prof],
               "svg": [[round(math.sin(math.radians(i * step)) * (90 - h) / 90, 4), round(-math.cos(math.radians(i * step)) * (90 - h) / 90, 4)]
                       for i, h in enumerate(prof)]}
    # sun positions of the 21st of each month at 10 minute steps, reused for every facade
    sun = []
    for m in range(1, 13):
        d = dt.date(year, m, 21)
        sun.append([solar_position(lat, lon, _local_to_utc(d, (mi + 5) / 60, offset_h)) for mi in range(0, 1440, 10)])
    facades = [("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)]
    if facing_deg is not None:
        facades.append(("main", float(facing_deg) % 360))
    res = []
    for name, f in facades:
        months = []
        for m, pos in enumerate(sun, 1):
            poss = lit = 0
            for alt, az in pos:
                if alt > 0 and math.cos(math.radians(az - f)) >= 0.05:
                    poss += 10
                    if alt >= _h_at(prof, az, step):
                        lit += 10
            months.append({"month": m, "possible_h": round(poss / 60, 2), "lit_h": round(lit / 60, 2), "lost_h": round((poss - lit) / 60, 2)})
        tp, tl = sum(x["possible_h"] for x in months), sum(x["lit_h"] for x in months)
        worst = max(months, key=lambda x: x["lost_h"])
        res.append({"facade": name, "normal_deg": f, "monthly": months, "possible_h_day_mean": round(tp / 12, 2), "lit_h_day_mean": round(tl / 12, 2),
                    "lost_h_day_mean": round((tp - tl) / 12, 2), "lost_pct": round(100 * (tp - tl) / tp, 1) if tp else 0.0, "worst_month": worst["month"]})
    return {"observer_height_m": round(z_obs, 2), "horizon": horizon, "max_alt_deg": round(max(prof), 1), "sky_view_pct": svf,
            "blockers": blockers, "facades": res, "sun_samples": "21st of each month, 10 minute steps, direct sun only (cos of incidence >= 0.05)"}


# ---------------------------------------------------------------- climate (Open-Meteo)
def _om(host, path, **q):
    return f"https://{host}/v1/{path}?" + urllib.parse.urlencode(q, safe=",")


def fetch_forecast(lat, lon):
    return _fetch(_om("api.open-meteo.com", "forecast", latitude=lat, longitude=lon, timezone="auto", forecast_days=7, wind_speed_unit="ms",
                      current="temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,cloud_cover,wind_speed_10m,wind_direction_10m",
                      daily="temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,sunrise,sunset,uv_index_max,shortwave_radiation_sum"),
                  ttl=TTL["forecast"])


def fetch_elevation(lat, lon):
    r = _fetch(_om("api.open-meteo.com", "elevation", latitude=lat, longitude=lon), ttl=TTL["elevation"])
    return float(r["elevation"][0])


DAILY_FULL = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,shortwave_radiation_sum,sunshine_duration,cloud_cover_mean,relative_humidity_2m_mean,wind_speed_10m_mean"
DAILY_BASE = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,shortwave_radiation_sum,sunshine_duration"
DAILY_MIN = "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum"


def fetch_archive_daily(lat, lon, y0, y1):
    err = None
    for var in (DAILY_FULL, DAILY_BASE, DAILY_MIN):
        try:
            return _fetch(_om("archive-api.open-meteo.com", "archive", latitude=lat, longitude=lon, start_date=f"{y0}-01-01", end_date=f"{y1}-12-31",
                              daily=var, timezone="auto", wind_speed_unit="ms"), ttl=TTL["archive"], timeout=90)
        except SiteError as e:
            err = e
    raise err


def fetch_archive_wind(lat, lon, y0, y1):
    times, spd, dirs = [], [], []
    for a in range(y0, y1 + 1, 5):
        b = min(a + 4, y1)
        h = _fetch(_om("archive-api.open-meteo.com", "archive", latitude=lat, longitude=lon, start_date=f"{a}-01-01", end_date=f"{b}-12-31",
                       hourly="wind_speed_10m,wind_direction_10m", timezone="auto", wind_speed_unit="ms"), ttl=TTL["archive"], timeout=120)["hourly"]
        times += h["time"]
        spd += h["wind_speed_10m"]
        dirs += h["wind_direction_10m"]
    return times, spd, dirs


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def _r(x, n=1):
    return None if x is None else round(x, n)


def monthly_climate(daily):
    """Daily archive -> 12-month table, annual totals and heating/cooling degree days (base 18 / 24 C), averaged over the years."""
    d = daily["daily"]
    t = d["time"]
    g = lambda k: d.get(k) or [None] * len(t)
    tmax, tmin, tmean, pr = g("temperature_2m_max"), g("temperature_2m_min"), g("temperature_2m_mean"), g("precipitation_sum")
    rad, sun, cld, rh, wnd = g("shortwave_radiation_sum"), g("sunshine_duration"), g("cloud_cover_mean"), g("relative_humidity_2m_mean"), g("wind_speed_10m_mean")
    years = sorted({x[:4] for x in t})
    per = {m: {"tmax": [], "tmin": [], "tmean": [], "rad": [], "sun": [], "cld": [], "rh": [], "wnd": [], "pr": {}, "rd": {}, "hdd": {}, "cdd": {}} for m in range(1, 13)}
    for i, ds in enumerate(t):
        m, y = int(ds[5:7]), ds[:4]
        p = per[m]
        for key, arr in (("tmax", tmax), ("tmin", tmin), ("tmean", tmean), ("rad", rad), ("sun", sun), ("cld", cld), ("rh", rh), ("wnd", wnd)):
            if arr[i] is not None:
                p[key].append(arr[i])
        if pr[i] is not None:
            p["pr"][y] = p["pr"].get(y, 0) + pr[i]
            p["rd"][y] = p["rd"].get(y, 0) + (1 if pr[i] >= 1.0 else 0)
        tm = tmean[i] if tmean[i] is not None else (None if tmax[i] is None or tmin[i] is None else (tmax[i] + tmin[i]) / 2)
        if tm is not None:
            p["hdd"][y] = p["hdd"].get(y, 0) + max(0.0, 18 - tm)
            p["cdd"][y] = p["cdd"].get(y, 0) + max(0.0, tm - 24)
    rows = []
    for m in range(1, 13):
        p = per[m]
        sm = lambda dct: sum(dct.values()) / len(dct) if dct else None
        rows.append({"month": m, "tmin_mean_c": _r(_mean(p["tmin"])), "tmean_c": _r(_mean(p["tmean"] or [(a + b) / 2 for a, b in zip(p["tmax"], p["tmin"])])),
                     "tmax_mean_c": _r(_mean(p["tmax"])), "tmax_abs_c": _r(max(p["tmax"], default=None)), "tmin_abs_c": _r(min(p["tmin"], default=None)),
                     "precip_mm": _r(sm(p["pr"])), "rain_days": _r(sm(p["rd"])), "rh_pct": _r(_mean(p["rh"]), 0),
                     "wind_ms": _r(_mean(p["wnd"]), 1), "radiation_kwh_m2_day": _r(None if not p["rad"] else _mean(p["rad"]) / 3.6, 2),
                     "sunshine_h_day": _r(None if not p["sun"] else _mean(p["sun"]) / 3600, 1), "cloud_pct": _r(_mean(p["cld"]), 0),
                     "hdd18": _r(sm(p["hdd"]), 0), "cdd24": _r(sm(p["cdd"]), 0)})
    ny = max(len(years), 1)
    days = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    annual = {"years": f"{years[0]}-{years[-1]}" if years else None, "tmean_c": _r(_mean([r["tmean_c"] for r in rows if r["tmean_c"] is not None]), 1),
              "tmax_mean_c": _r(max((r["tmax_mean_c"] or -99) for r in rows)), "tmin_mean_c": _r(min((r["tmin_mean_c"] or 99) for r in rows)),
              "precip_mm": _r(sum(r["precip_mm"] or 0 for r in rows), 0), "rain_days": _r(sum(r["rain_days"] or 0 for r in rows), 0),
              "hdd18": _r(sum(r["hdd18"] or 0 for r in rows), 0), "cdd24": _r(sum(r["cdd24"] or 0 for r in rows), 0),
              "radiation_kwh_m2_year": _r(sum((r["radiation_kwh_m2_day"] or 0) * dd for r, dd in zip(rows, days)), 0),
              "sunshine_h_year": _r(sum((r["sunshine_h_day"] or 0) * dd for r, dd in zip(rows, days)), 0),
              "rh_pct": _r(_mean([r["rh_pct"] for r in rows]), 0)}
    return rows, annual


def wind_rose(times, speeds, dirs):
    """16-sector rose: percent of all hours per sector per speed bin (m/s), calm share, prevailing direction by season."""
    nb = len(WIND_BINS)
    cnt = [[0] * nb for _ in range(16)]
    seasons = {"Dec-Feb": (12, 1, 2), "Mar-May": (3, 4, 5), "Jun-Sep": (6, 7, 8, 9), "Oct-Nov": (10, 11)}
    sea = {s: [0] * 16 for s in seasons}
    sea_n = {s: 0 for s in seasons}
    total = calm = 0
    ssum = 0.0
    for tm, v, a in zip(times, speeds, dirs):
        if v is None or a is None:
            continue
        total += 1
        ssum += v
        if v < WIND_BINS[0][0]:
            calm += 1
            continue
        i = int(((a % 360) + 11.25) // 22.5) % 16
        for b, (lo, hi, _) in enumerate(WIND_BINS):
            if lo <= v < hi:
                cnt[i][b] += 1
                break
        m = int(tm[5:7])
        for s, ms in seasons.items():
            if m in ms:
                sea[s][i] += 1
                sea_n[s] += 1
    if total == 0:
        return None
    sectors = [{"name": SECTORS[i], "deg": i * 22.5, "total_pct": round(100 * sum(cnt[i]) / total, 2), "bins_pct": [round(100 * c / total, 2) for c in cnt[i]]} for i in range(16)]
    best = max(range(16), key=lambda i: sectors[i]["total_pct"])
    prev = {s: ({"name": SECTORS[max(range(16), key=lambda i: v[i])], "deg": max(range(16), key=lambda i: v[i]) * 22.5,
                 "pct_of_season": round(100 * max(v) / sea_n[s], 1)} if sea_n[s] else None) for s, v in sea.items()}
    return {"bins_ms": [b[2] for b in WIND_BINS], "sectors": sectors, "calm_pct": round(100 * calm / total, 2), "mean_speed_ms_10m": round(ssum / total, 2),
            "prevailing": {"name": SECTORS[best], "deg": best * 22.5, "pct": sectors[best]["total_pct"]}, "prevailing_by_season": prev,
            "convention": "direction the wind blows FROM, degrees clockwise from north, at 10 m", "hours": total}


def koppen(temps, precip, lat):
    """Koppen-Geiger class (Peel et al. 2007) from 12 monthly mean temperatures (C) and precipitation (mm), month 1 = January."""
    tann, pann = sum(temps) / 12, sum(precip)
    tmax, tmin = max(temps), min(temps)
    north = lat >= 0
    summer = list(range(3, 9)) if north else [9, 10, 11, 0, 1, 2]  # Apr-Sep or Oct-Mar
    winter = [i for i in range(12) if i not in summer]
    ps, pw = [precip[i] for i in summer], [precip[i] for i in winter]
    psum, pwin = sum(ps), sum(pw)
    pdry = min(precip)
    if pann > 0 and pwin >= 0.7 * pann:
        pth = 2 * tann
    elif pann > 0 and psum >= 0.7 * pann:
        pth = 2 * tann + 28
    else:
        pth = 2 * tann + 14
    if tmax < 10:
        code = "ET" if tmax >= 0 else "EF"
    elif pann < 10 * pth:
        code = ("BW" if pann < 5 * pth else "BS") + ("h" if tann >= 18 else "k")
    elif tmin >= 18:
        if pdry >= 60:
            code = "Af"
        elif pdry >= 100 - pann / 25:
            code = "Am"
        else:
            code = "Aw" if precip.index(pdry) in winter else "As"
    else:
        grp = "C" if tmin > 0 else "D"
        s_dry, w_dry = min(ps), min(pw)
        s_wet, w_wet = max(ps), max(pw)
        if s_dry < 40 and s_dry < w_wet / 3:
            second = "s"
        elif w_dry < s_wet / 10:
            second = "w"
        else:
            second = "f"
        warm = sum(1 for x in temps if x >= 10)
        if tmax >= 22:
            third = "a"
        elif warm >= 4:
            third = "b"
        elif grp == "D" and tmin < -38:
            third = "d"
        else:
            third = "c"
        code = grp + second + third
    return {"code": code, "name": KOPPEN_NAMES.get(code) or KOPPEN_NAMES.get(code[:2]) or KOPPEN_NAMES.get(code[0], "Koppen " + code),
            "tann_c": round(tann, 1), "pann_mm": round(pann), "pdry_mm": round(pdry, 1)}


KOPPEN_NAMES = {"Af": "Tropical rainforest", "Am": "Tropical monsoon", "Aw": "Tropical savanna (dry winter)", "As": "Tropical savanna (dry summer)",
                "BWh": "Hot desert", "BWk": "Cold desert", "BSh": "Hot semi-arid steppe", "BSk": "Cold semi-arid steppe",
                "Csa": "Hot-summer Mediterranean", "Csb": "Warm-summer Mediterranean", "Cwa": "Humid subtropical (dry winter)",
                "Cwb": "Subtropical highland (dry winter)", "Cfa": "Humid subtropical", "Cfb": "Temperate oceanic", "Cfc": "Subpolar oceanic",
                "Dfa": "Hot-summer humid continental", "Dfb": "Warm-summer humid continental", "Dwa": "Monsoon-influenced continental",
                "ET": "Tundra", "EF": "Ice cap", "C": "Temperate", "D": "Continental", "A": "Tropical", "B": "Arid", "E": "Polar"}


def india_zone(rows):
    """NBC-style climatic zone from monthly mean max temperature and RH; the zone holding six or more months, else composite."""
    cnt = {}
    for r in rows:
        tm, rh = r["tmax_mean_c"], r["rh_pct"]
        if tm is None or rh is None:
            continue
        z = ("hot-dry" if rh < 55 else "warm-humid") if tm > 30 else ("temperate" if rh < 75 else "warm-humid") if tm >= 25 else "cold"
        cnt[z] = cnt.get(z, 0) + 1
    if not cnt:
        return None
    z = max(cnt, key=cnt.get)
    return {"zone": z if cnt[z] >= 6 else "composite", "months_by_class": cnt, "note": "approximate: reanalysis daily-mean RH, NBC thresholds"}


# ---------------------------------------------------------------- recommendations
def rainwater(monthly_mm, roof_area_m2=100.0, runoff=0.8):
    lit = [round(roof_area_m2 * (m or 0) * runoff) for m in monthly_mm]
    return {"roof_area_m2": roof_area_m2, "runoff_coeff": runoff, "annual_litres": sum(lit), "monthly_litres": lit,
            "storage_peak_10day_litres": round(max(lit) / 3), "formula": "litres = roof area (m2) x rain (mm) x runoff coefficient; 1 mm on 1 m2 = 1 litre"}


def overhangs(lat, lon, offset_h, year, facing, hot_month, window_h=1.0):
    """Overhang depth that fully shades a window of height window_h on a facade at 10:00-15:00 on the 21st of the hottest month,
    and the vertical profile angle of the Dec 21 / Jun 21 noon sun on that facade."""
    angs = []
    for hr in range(10, 16):
        alt, az = solar_position(lat, lon, _local_to_utc(dt.date(year, hot_month, 21), hr + 0.5, offset_h))
        c = math.cos(math.radians(az - facing))
        if alt > 3 and c > 0.1:
            angs.append(math.degrees(math.atan(math.tan(math.radians(alt)) / c)))
    if not angs:
        return {"sun_on_facade_in_hot_month": False}
    pm = sum(angs) / len(angs)
    return {"sun_on_facade_in_hot_month": True, "profile_angle_deg": round(pm, 1), "profile_angle_min_deg": round(min(angs), 1),
            "overhang_depth_m_per_m_window": round(window_h / math.tan(math.radians(pm)), 2),
            "vertical_fins_better": bool(min(angs) < 30)}


def recommend(ctx):
    """Plain design recommendations. ctx has lat, lon, offset, year, facing, height_m, climate rows/annual, koppen, wind, obstruction, zone."""
    lat = ctx["lat"]
    rows, ann, wind, obs, kp = ctx.get("rows"), ctx.get("annual"), ctx.get("wind"), ctx.get("obstruction"), ctx.get("koppen")
    rec = []
    north = lat >= 0
    hot_month = 5
    if rows:
        hot_month = max(rows, key=lambda r: r["tmax_mean_c"] if r["tmax_mean_c"] is not None else -99)["month"]
    cdd, hdd = (ann or {}).get("cdd24") or 0, (ann or {}).get("hdd18") or 0
    mode = "cooling" if cdd > 2 * hdd else "heating" if hdd > 2 * cdd else "mixed"
    # orientation + overhang per facade
    oh = {}
    for name, f in (("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)):
        oh[name] = overhangs(lat, ctx["lon"], ctx["offset"], ctx["year"], f, hot_month)
    if ctx.get("facing") is not None:
        oh["main"] = overhangs(lat, ctx["lon"], ctx["offset"], ctx["year"], ctx["facing"], hot_month)
    sun_facing = "S" if north else "N"
    far = "N" if north else "S"
    txt = (f"Longest facades facing {far} and {sun_facing}; keep east and west walls short and mostly solid. " if mode != "heating" else
           f"Open the {sun_facing} facade to the winter sun; keep east and west glazing modest. ")
    if lat < 23.4 and lat > -23.4:
        txt += "In the tropics the sun passes both sides of the zenith in the year, so the sun-side facade needs shading in summer and the other side also gets some sun."
    rec.append({"topic": "orientation", "text": txt, "data": {"mode": mode, "hot_month": hot_month}})
    rec.append({"topic": "overhangs", "text": "Overhang depth per metre of window height that fully shades the window 10:00-15:00 on the 21st of the hottest month "
                "(deeper than about 0.8 m per m of window: use a fin or louvre instead).", "data": oh})
    if ctx.get("facing") is not None and oh.get("main", {}).get("vertical_fins_better"):
        rec.append({"topic": "main facade", "text": "The main facade gets low sun from the side in the hot months: vertical fins or louvres shade it better than a flat overhang."})
    # ventilation
    if wind:
        pv = wind["prevailing"]
        pm = (wind["prevailing_by_season"].get("Jun-Sep") or pv)
        h = max(ctx.get("height_m") or 10, 10)
        factor = round((h / 10) ** 0.25, 2)
        lee = SECTORS[int(((pm["deg"] + 180) % 360 + 11.25) // 22.5) % 16]
        v = {"prevailing_annual": pv, "monsoon": wind["prevailing_by_season"].get("Jun-Sep"), "winter": wind["prevailing_by_season"].get("Dec-Feb"),
             "wind_speed_at_height_ms": round(wind["mean_speed_ms_10m"] * factor, 2), "height_factor": factor, "leeward": lee}
        t = (f"Main wind comes from the {pm['name']} in Jun-Sep (annual {pv['name']}). Put the large inlets on the {pm['name']} side and the outlets on the {lee} side, "
             f"keeping the path free of partitions; outlet area at least as large as the inlet. Mean wind at {h:.0f} m is about {v['wind_speed_at_height_ms']} m/s.")
        if ctx.get("facing") is not None:
            ang = abs(((pm["deg"] - ctx["facing"] + 180) % 360) - 180)
            v["wind_to_main_facade_deg"] = round(ang)
            t += (" The main facade faces the wind well (within 45 deg)." if ang <= 45 else
                  " The main facade is oblique to the wind (45-70 deg): use wing walls or side-hung windows to catch it." if ang <= 70 else
                  " The main facade is nearly parallel to the wind: ventilate from side or corner windows and wing walls.")
        rec.append({"topic": "ventilation", "text": t, "data": v})
    # glazing
    if mode == "cooling":
        g = "Low-SHGC glazing (0.25 or lower, visible transmittance 0.4 or higher), window-to-wall about 15-20% on E and W, up to 25-30% on the shaded long facades, always shaded or recessed."
    elif mode == "heating":
        g = f"Double glazing (U about 1.8 W/m2K or lower); keep SHGC 0.5 or higher on the {sun_facing} facade for winter sun, smaller windows on the cold side."
    else:
        g = "Balanced: low-SHGC (about 0.3) glazing on E and W, higher SHGC allowed on the winter-sun facade; shade everything in the hot months."
    rec.append({"topic": "glazing", "text": g, "data": {"mode": mode, "cdd24": cdd, "hdd18": hdd}})
    if rows and ann and (ann.get("rh_pct") or 0) >= 65:
        rec.append({"topic": "humidity", "text": "Humid climate: keep air moving (cross-ventilation), lift floors off damp ground, use mould-resistant finishes and plan for dehumidification in the monsoon."})
    if ann and rows:
        rec.append({"topic": "rainwater", "text": f"Rain about {ann['precip_mm']:.0f} mm a year on {ann['rain_days']:.0f} days: a 100 m2 roof can harvest roughly "
                    f"{rainwater([r['precip_mm'] for r in rows], 100.0)['annual_litres']:,} litres a year. Put the tank for the wettest 10 days; use first-flush diverters.",
                    "data": rainwater([r["precip_mm"] for r in rows], ctx.get("roof_area_m2") or 100.0)})
        rec.append({"topic": "solar", "text": f"Solar resource {ann['radiation_kwh_m2_year']:.0f} kWh/m2/year on a horizontal plane: PV tilted about {abs(lat):.0f} deg facing "
                    f"{'south' if north else 'north'} is a good start.", "data": {"tilt_deg": round(abs(lat)), "facing": "S" if north else "N"}})
    if obs:
        worst = max(obs["facades"], key=lambda f: f["lost_pct"])
        if obs["max_alt_deg"] > 0:
            rec.append({"topic": "overshadowing", "text": f"Neighbouring buildings rise to {obs['max_alt_deg']} deg above the horizon at {obs['observer_height_m']} m height; "
                        f"the {worst['facade']} facade loses {worst['lost_pct']}% of its possible direct-sun hours (worst in month {worst['worst_month']}). "
                        f"Sky view {obs['sky_view_pct']}%.", "data": {"worst_facade": worst["facade"]}})
        else:
            rec.append({"topic": "overshadowing", "text": f"No mapped building blocks the sun at {obs['observer_height_m']} m height. (OSM heights can be missing; check on site.)"})
    if kp:
        rec.append({"topic": "climate", "text": f"Koppen class {kp['code']} ({kp['name']}); mean {kp['tann_c']} C, {kp['pann_mm']} mm a year."
                    + (f" India climatic zone (approx.): {ctx['zone']['zone']}." if ctx.get("zone") else "")})
    return rec


# ---------------------------------------------------------------- orchestration
def _sources(now, forecast=True):
    d = now.strftime("%Y-%m-%d")
    s = [{"name": "OpenStreetMap Nominatim", "url": "https://nominatim.openstreetmap.org", "use": "geocoding", "accessed": d, "licence": "ODbL, (c) OpenStreetMap contributors"},
         {"name": "OpenStreetMap Overpass", "url": "https://overpass-api.de", "use": "buildings, roads, water, green, POIs", "accessed": d, "licence": "ODbL, (c) OpenStreetMap contributors"},
         {"name": "Open-Meteo archive (ERA5 reanalysis)", "url": "https://open-meteo.com", "use": "10-year climate, wind, radiation", "accessed": d, "licence": "CC BY 4.0"},
         {"name": "NOAA solar position algorithm", "url": "https://gml.noaa.gov/grad/solcalc/calcdetails.html", "use": "sun path (computed locally)", "accessed": d}]
    if forecast:
        s.insert(3, {"name": "Open-Meteo forecast + elevation", "url": "https://open-meteo.com", "use": "forecast, elevation, time zone", "accessed": d, "licence": "CC BY 4.0"})
    return s


def lookup(params, report=None):
    rep = report or (lambda p, m="": None)
    _state["refresh"] = bool(params.get("refresh"))
    _state["cached"], _state["stale"] = set(), []
    now = _utcnow()
    warnings = []
    radius = int(max(100, min(600, float(params.get("radius_m") or 300))))
    rep(0.03, "Finding the place")
    loc = resolve_location(params)
    lat, lon = round(loc["lat"], 5), round(loc["lon"], 5)
    loc.update(lat=lat, lon=lon)
    if params.get("height_m") is not None:
        z = float(params["height_m"])
        floor = params.get("floor")
    else:
        floor = params.get("floor")
        z = (float(floor) * FLOOR_H + 1.5) if floor is not None else 1.5
    facing = None if params.get("facing_deg") in (None, "") else float(params["facing_deg"]) % 360
    height = {"floor": None if floor is None else float(floor), "height_m": round(z, 2), "facing_deg": facing, "radius_m": radius,
              "rule": "height_m wins; else floor x 3 m + 1.5 m (floor 0 = ground, window mid-height)"}

    rep(0.12, "Time zone, elevation and forecast")
    forecast = None
    try:
        forecast = fetch_forecast(lat, lon)
        off = forecast.get("utc_offset_seconds")
        loc["timezone"] = forecast.get("timezone")
        loc["utc_offset_h"] = off / 3600 if off is not None else guess_offset(lat, lon, loc.get("country_code"))
    except SiteError as e:
        warnings.append(f"Forecast not available: {e}")
        loc["utc_offset_h"] = guess_offset(lat, lon, loc.get("country_code"))
    try:
        loc["elevation_m"] = fetch_elevation(lat, lon)
    except SiteError as e:
        loc["elevation_m"] = (forecast or {}).get("elevation")
        warnings.append(f"Elevation service not available: {e}")
    off = loc["utc_offset_h"]
    year = now.year

    rep(0.25, "Surroundings from OpenStreetMap")
    parsed = None
    try:
        parsed = parse_overpass(fetch_overpass(lat, lon, radius), lat, lon, int(params.get("default_levels") or 2))
    except SiteError as e:
        warnings.append(f"Surroundings not available (Overpass): {e}. Overshadowing assumes an open site.")
    surroundings, feats, totals, trunc, obs = None, [], {}, {}, None
    rep(0.45, "Overshadowing")
    if parsed:
        surroundings = summarize_surroundings(parsed, radius)
        feats, totals, trunc = feature_list(parsed)
        if parsed["site_building"] and parsed["site_building"]["height_src"] != "assumed" and params.get("height_m") is None and params.get("floor") is None:
            surroundings["site_building"]["note"] = "the mapped building on the site"
    plot = None
    if params.get("plot"):
        try:
            plot = plot_geometry(params["plot"], lat, lon, params.get("front_edge"), params.get("setbacks_m"), parsed["features"]["road"] if parsed else None)
        except (TypeError, ValueError, KeyError) as e:
            warnings.append(f"The plot outline could not be read ({e})")
        if plot and facing is None:
            facing = plot["front_facing_deg"]
            height.update(facing_deg=facing, facing_source="the front edge of the plot outline")
    obs = obstruction(parsed["features"]["building"] if parsed else [], z, lat, lon, off, year, facing)

    rep(0.55, "Ten years of climate")
    rows = annual = kp = wind = zone = None
    y1 = now.year - 1
    y0 = y1 - 9
    try:
        rows, annual = monthly_climate(fetch_archive_daily(lat, lon, y0, y1))
        if all(r["tmean_c"] is not None and r["precip_mm"] is not None for r in rows):
            kp = koppen([r["tmean_c"] for r in rows], [r["precip_mm"] for r in rows], lat)
        if loc.get("country_code") == "in" or (6 <= lat <= 37.5 and 68 <= lon <= 97.5):
            zone = india_zone(rows)
    except SiteError as e:
        warnings.append(f"Climate history not available (Open-Meteo archive): {e}")
    rep(0.78, "Wind rose")
    wind_h = None
    try:
        wind_h = fetch_archive_wind(lat, lon, y0, y1)
        wind = wind_rose(*wind_h)
    except SiteError as e:
        warnings.append(f"Wind history not available: {e}")

    rep(0.9, "Sun path and recommendations")
    sun = sun_paths(lat, lon, off, year)
    td = sun_job({"lat": lat, "lon": lon, "utc_offset_h": off})
    ctx = {"lat": lat, "lon": lon, "offset": off, "year": year, "facing": facing, "height_m": z, "rows": rows, "annual": annual, "wind": wind,
           "obstruction": obs, "koppen": kp, "zone": zone, "roof_area_m2": params.get("roof_area_m2") and float(params["roof_area_m2"])}
    rec = recommend(ctx)
    rep(0.98, "Done")
    fc = None
    if forecast:
        fc = {"current": forecast.get("current"), "current_units": forecast.get("current_units"), "daily": forecast.get("daily"), "daily_units": forecast.get("daily_units")}
    out = {"query": params.get("query"), "generated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "location": loc, "height": height, "links": map_links(lat, lon),
            "plot": plot, "cached_parts": sorted(_state.get("cached", set())),
            "surroundings": {"summary": surroundings, "features": feats, "feature_totals": totals, "features_truncated": trunc,
                             "projection": {"origin_lonlat": [lon, lat], "xy": "metres east, north of the site"}},
            "forecast": fc,
            "climate": {"period": annual and annual["years"], "monthly": rows, "annual": annual, "koppen": kp, "india_zone": zone,
                        "degree_days": annual and {"hdd_base_18": annual["hdd18"], "cdd_base_24": annual["cdd24"],
                                                   "monthly_hdd": [r["hdd18"] for r in rows], "monthly_cdd": [r["cdd24"] for r in rows]}},
            "wind_rose": wind, "sun": dict(sun, today=td), "obstruction": obs, "recommendations": rec, "sources": _sources(now, forecast is not None),
            "warnings": warnings}
    # the detailed climate the page and the climate sheets draw: sun times per month, typical day, comfort, season wind roses from the
    # hourly record, radiation on every facade, monsoon, advice per facade
    for w in _state.get("stale") or []:
        warnings.append("No answer from the service, saved data shown: " + w)
    rep(0.99, "Typical day, comfort, facades")
    try:
        from . import climate_data
        out["detail"] = climate_data.detail(out, lat, lon, off, year, fetch=True, facing=facing, obs=obs, wind_hourly=wind_h)
    except Exception as e:  # noqa: BLE001 - the lookup stands without the detail
        warnings.append(f"Detailed climate not worked out ({str(e)[:160]})")
    return out


def job(params, report):
    try:
        return lookup(params, report)
    except SiteError as e:
        raise ValueError(str(e))


def __getattr__(name):
    # The plot site (boundary wall, gates, drive, steps: plan, build, sheet, plot_from_brief, FRONT ...) lives in plot_site.py;
    # site.py was overwritten by this climate module, so callers that still say `site.plan` land there.
    from . import plot_site
    try:
        return getattr(plot_site, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None
