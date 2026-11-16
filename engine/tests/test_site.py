"""Site and climate engine: parsing, NOAA sun position, wind rose, Koppen, obstruction profile. No network: _fetch is faked."""

import datetime as dt
import json
import math
import os
import unittest
from unittest import mock

from architect_engine import site

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def box(x0, y0, x1, y1, h, i=1):
    return {"id": f"way/{i}", "name": None, "xy": [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], "height_m": h, "height_src": "height_tag", "dist_m": 0, "az_deg": 0}


class ParseTest(unittest.TestCase):
    def test_google_maps_urls(self):
        a = site.parse_maps_url("https://www.google.com/maps/place/Andheri+West,+Mumbai/@19.1136,72.8697,15z/data=!3m1!4b1!4d72.8")
        self.assertAlmostEqual(a["lat"], 19.1136)
        self.assertAlmostEqual(a["lon"], 72.8697)
        self.assertEqual(a["name"], "Andheri West, Mumbai")
        b = site.parse_maps_url("https://www.google.com/maps/place/X/@19.1,72.8,17z/data=!3d19.11725!4d72.83397")
        self.assertAlmostEqual(b["lat"], 19.11725)  # the pin beats the map centre
        c = site.parse_maps_url("https://maps.google.com/?q=28.6139,77.2090")
        self.assertEqual((c["lat"], c["lon"]), (28.6139, 77.209))
        self.assertEqual(site.parse_maps_url("28.6139, 77.2090")["lon"], 77.209)
        self.assertEqual(site.parse_maps_url("-33.86, 151.21")["lat"], -33.86)
        self.assertIsNone(site.parse_maps_url("Andheri West, Mumbai"))
        self.assertIsNone(site.parse_maps_url("95.0, 10.0"))

    def test_geocode_parse(self):
        loc = site.parse_geocode(fixture("site_nominatim_andheri.json"))
        self.assertAlmostEqual(loc["lat"], 19.117, places=2)
        self.assertEqual(loc["country_code"], "in")
        self.assertEqual(loc["city"], "Mumbai")
        with self.assertRaises(site.SiteError):
            site.parse_geocode([])

    def test_overpass_parse(self):
        p = site.parse_overpass(fixture("site_overpass_andheri.json"), 19.11725, 72.83397)
        bl = p["features"]["building"]
        self.assertTrue(bl)
        srcs = {b["height_src"] for b in bl}
        self.assertIn("levels_tag", srcs)
        self.assertIn("assumed", srcs)
        for b in bl:
            if b["height_src"] == "levels_tag":
                self.assertAlmostEqual(b["height_m"], b["levels"] * 3.0)
            if b["height_src"] == "assumed":
                self.assertEqual(b["height_m"], 6.0)
        self.assertTrue(p["features"]["road"])
        feats, totals, trunc = site.feature_list(p)
        self.assertTrue(all(f["type"] == "Feature" and f["geometry"]["coordinates"] for f in feats))
        self.assertEqual(totals["building"], len(bl))

    def test_height_tags(self):
        els = {"elements": [
            {"type": "way", "id": 1, "tags": {"building": "yes", "height": "12.5 m"}, "geometry": [{"lat": 0.0001 * a, "lon": 0.0001 * b} for a, b in ((1, 1), (1, 2), (2, 2), (2, 1), (1, 1))]},
            {"type": "way", "id": 2, "tags": {"building": "yes", "height": "30 ft"}, "geometry": [{"lat": 0.001 + 0.0001 * a, "lon": 0.0001 * b} for a, b in ((1, 1), (1, 2), (2, 2), (2, 1), (1, 1))]},
            {"type": "way", "id": 3, "tags": {"building": "garage"}, "geometry": [{"lat": 0.002 + 0.0001 * a, "lon": 0.0001 * b} for a, b in ((1, 1), (1, 2), (2, 2), (2, 1), (1, 1))]}]}
        hs = {b["id"]: b["height_m"] for b in site.parse_overpass(els, 0, 0)["features"]["building"]}
        self.assertEqual(hs["way/1"], 12.5)
        self.assertAlmostEqual(hs["way/2"], 9.1, places=1)
        self.assertEqual(hs["way/3"], 3.0)

    def test_site_building_excluded(self):
        g = [{"lat": a, "lon": b} for a, b in ((-0.0001, -0.0001), (-0.0001, 0.0001), (0.0001, 0.0001), (0.0001, -0.0001), (-0.0001, -0.0001))]
        p = site.parse_overpass({"elements": [{"type": "way", "id": 9, "tags": {"building": "yes", "building:levels": "5"}, "geometry": g}]}, 0, 0)
        self.assertEqual(p["features"]["building"], [])
        self.assertEqual(p["site_building"]["height_m"], 15.0)


class SunTest(unittest.TestCase):
    def noon(self, lat, lon, day, off):
        t = site.sun_times(lat, lon, day, off)["solar_noon"]
        h, m = map(int, t.split(":"))
        return site.solar_position(lat, lon, site._local_to_utc(day, h + m / 60, off))

    def test_delhi_june_noon(self):  # 90 - 28.6139 + 23.44 = 84.83
        alt, _ = self.noon(28.6139, 77.2090, dt.date(2026, 6, 21), 5.5)
        self.assertAlmostEqual(alt, 84.83, delta=0.5)

    def test_mumbai_june_noon(self):  # past the zenith: 90 - (19.076 - 23.44) = 85.64, sun north of the observer
        alt, az = self.noon(19.0760, 72.8777, dt.date(2026, 6, 21), 5.5)
        self.assertAlmostEqual(alt, 85.64, delta=0.5)
        self.assertTrue(az < 30 or az > 330)

    def test_delhi_december_noon(self):  # 90 - 28.6139 - 23.44 = 37.95, due south
        alt, az = self.noon(28.6139, 77.2090, dt.date(2026, 12, 21), 5.5)
        self.assertAlmostEqual(alt, 37.95, delta=0.5)
        self.assertAlmostEqual(az, 180, delta=3)

    def test_day_length_and_sunrise(self):
        d = site.sun_times(28.6139, 77.2090, dt.date(2026, 6, 21), 5.5)  # NOAA: 05:23 - 19:22, 13 h 59 min
        self.assertAlmostEqual(d["day_length_h"], 13.97, delta=0.08)
        self.assertTrue("05:15" <= d["sunrise"] <= "05:30", d["sunrise"])
        m = site.sun_times(19.0760, 72.8777, dt.date(2026, 6, 21), 5.5)  # NOAA: 06:02 - 19:20
        self.assertAlmostEqual(m["day_length_h"], 13.3, delta=0.15)
        self.assertTrue("05:55" <= m["sunrise"] <= "06:10", m["sunrise"])

    def test_equinox_sunrise_east_and_polar(self):
        alt, az = site.solar_position(0.0, 0.0, dt.datetime(2026, 3, 20, 6, 0))
        self.assertAlmostEqual(az, 90, delta=3)
        self.assertEqual(site.sun_times(80.0, 0.0, dt.date(2026, 6, 21), 0)["polar"], "day")
        self.assertEqual(site.sun_times(80.0, 0.0, dt.date(2026, 12, 21), 0)["polar"], "night")

    def test_sun_paths_shape(self):
        sp = site.sun_paths(28.6139, 77.2090, 5.5, 2026)
        self.assertEqual(len(sp["paths"]), 14)
        jun = next(p for p in sp["paths"] if p["date"] == "2026-06-21")
        self.assertTrue(all(math.hypot(r["x"], r["y"]) <= 1.0 for r in jun["points"]))
        self.assertGreater(jun["noon_alt"], 80)  # hourly samples, solar noon falls between them

    def test_sun_job_defaults(self):
        r = site.sun_job({"lat": 28.6139, "lon": 77.2090, "date": "2026-12-21", "time": "12:20"})
        self.assertEqual(r["utc_offset_h"], 5.5)
        self.assertAlmostEqual(r["altitude_deg"], 37.9, delta=0.6)
        self.assertAlmostEqual(r["shadow_ratio"], 1.29, delta=0.05)


class ClimateTest(unittest.TestCase):
    def test_wind_rose_binning(self):
        t = ["2020-07-01T00:00"] * 100
        r = site.wind_rose(t, [3.0] * 60 + [7.0] * 30 + [0.1] * 10, [90.0] * 60 + [95.0] * 30 + [0.0] * 10)
        e = r["sectors"][4]  # E = index 4
        self.assertEqual(e["name"], "E")
        self.assertAlmostEqual(e["total_pct"], 90.0)
        self.assertAlmostEqual(e["bins_pct"][1], 60.0)  # 2-4 m/s
        self.assertAlmostEqual(e["bins_pct"][3], 30.0)  # 6-8 m/s
        self.assertAlmostEqual(r["calm_pct"], 10.0)
        self.assertEqual(r["prevailing"]["name"], "E")
        self.assertEqual(r["prevailing_by_season"]["Jun-Sep"]["name"], "E")
        self.assertIsNone(r["prevailing_by_season"]["Dec-Feb"])
        self.assertEqual(site.wind_rose(["2020-01-01T00:00"], [5.0], [358.0])["prevailing"]["name"], "N")  # 358 wraps to N

    def test_koppen(self):
        mumbai = ([24, 25, 27, 29, 30, 29, 27, 27, 27, 28, 27, 25], [1, 0, 0, 0, 15, 550, 840, 560, 340, 70, 10, 2])
        self.assertEqual(site.koppen(*mumbai, 19.0)["code"], "Aw")
        delhi = ([14, 17, 23, 29, 33, 34, 31, 30, 29, 25, 19, 15], [20, 20, 15, 10, 15, 70, 210, 230, 120, 15, 5, 10])
        self.assertEqual(site.koppen(*delhi, 28.6)["code"], "BSh")
        london = ([5, 5, 8, 10, 13, 16, 18, 18, 15, 11, 8, 5], [55, 40, 41, 44, 49, 45, 45, 49, 49, 69, 59, 55])
        self.assertEqual(site.koppen(*london, 51.5)["code"], "Cfb")
        self.assertEqual(site.koppen([-30] * 12, [20] * 12, 70)["code"], "EF")
        self.assertEqual(site.koppen([25, 26, 27, 27, 26, 25, 25, 25, 25, 25, 25, 25], [250] * 12, 1.3)["code"], "Af")

    def test_monthly_degree_days(self):
        days = [(dt.date(2020, 1, 1) + dt.timedelta(days=i)).isoformat() for i in range(366)]
        d = {"daily": {"time": days, "temperature_2m_max": [30.0] * 366, "temperature_2m_min": [20.0] * 366, "temperature_2m_mean": [26.0] * 366,
                       "precipitation_sum": [2.0] * 366}}
        rows, ann = site.monthly_climate(d)
        self.assertEqual(len(rows), 12)
        self.assertAlmostEqual(ann["cdd24"], 366 * 2.0, delta=1)
        self.assertEqual(ann["hdd18"], 0)
        self.assertAlmostEqual(ann["precip_mm"], 732, delta=1)
        self.assertEqual(rows[0]["rain_days"], 31.0)

    def test_rainwater(self):
        r = site.rainwater([100.0] * 12, 50.0, 0.8)
        self.assertEqual(r["annual_litres"], 48000)


class ObstructionTest(unittest.TestCase):
    def test_wall_south_of_site(self):
        b = box(-20, -10.5, 20, -10.0, 20.0)  # 20 m tall slab, 10 m south
        prof, _ = site.horizon_profile([b], 1.5)
        want = math.degrees(math.atan2(18.5, 10.0))
        self.assertAlmostEqual(prof[180 // 2], want, delta=0.1)
        self.assertEqual(prof[0], 0.0)  # north is open
        self.assertGreater(prof[135 // 2 + 1], 0)  # off-axis rays still hit the slab, further away
        self.assertLess(prof[135 // 2 + 1], want)

    def test_high_floor_clears_low_building(self):
        prof, _ = site.horizon_profile([box(-20, -10.5, 20, -10.0, 20.0)], 31.5)
        self.assertEqual(max(prof), 0.0)

    def test_facade_loses_sun(self):
        o = site.obstruction([box(-60, -10.5, 60, -10.0, 40.0)], 1.5, 28.6139, 77.209, 5.5, 2026, facing_deg=180)
        f = {x["facade"]: x for x in o["facades"]}
        self.assertGreater(f["S"]["lost_pct"], 50)
        self.assertEqual(f["N"]["lost_h_day_mean"], 0.0)
        self.assertEqual(f["main"]["normal_deg"], 180.0)
        self.assertLess(o["sky_view_pct"], 100)
        self.assertEqual(o["blockers"][0]["height_m"], 40.0)

    def test_open_site(self):
        o = site.obstruction([], 1.5, 19.1, 72.8, 5.5, 2026)
        self.assertEqual(o["max_alt_deg"], 0.0)
        self.assertEqual(o["sky_view_pct"], 100.0)
        self.assertTrue(all(f["lost_h_day_mean"] == 0 for f in o["facades"]))


def fake_fetch(url, data=None, ttl=0, timeout=0):
    import urllib.parse as up
    q = up.parse_qs(up.urlparse(url).query)
    if "nominatim" in url and "/search" in url:
        return fixture("site_nominatim_andheri.json")
    if "nominatim" in url:
        return {"display_name": "Andheri West, Mumbai, India", "address": {"city": "Mumbai", "country_code": "in", "country": "India"}}
    if "overpass" in url:
        return fixture("site_overpass_andheri.json")
    if "/elevation" in url:
        return {"elevation": [4.0]}
    if "/forecast" in url:
        return {"utc_offset_seconds": 19800, "timezone": "Asia/Kolkata", "elevation": 4.0, "current": {"temperature_2m": 30}, "daily": {"time": []}}
    y0, y1 = int(q["start_date"][0][:4]), int(q["end_date"][0][:4])
    if "hourly" in q:
        n = sum(366 if y % 4 == 0 else 365 for y in range(y0, y1 + 1)) * 24
        t0 = dt.datetime(y0, 1, 1)
        return {"hourly": {"time": [(t0 + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)], "wind_speed_10m": [4.0] * n,
                           "wind_direction_10m": [250.0] * n}}
    days = [(dt.date(y0, 1, 1) + dt.timedelta(days=i)) for i in range((dt.date(y1, 12, 31) - dt.date(y0, 1, 1)).days + 1)]
    wet = [1.0 if 6 <= d.month <= 9 else 0.0 for d in days]
    return {"daily": {"time": [d.isoformat() for d in days], "temperature_2m_max": [31.0] * len(days), "temperature_2m_min": [22.0] * len(days),
                      "temperature_2m_mean": [26.5] * len(days), "precipitation_sum": [20.0 * w for w in wet], "shortwave_radiation_sum": [18.0] * len(days),
                      "sunshine_duration": [36000.0] * len(days), "cloud_cover_mean": [40.0] * len(days), "relative_humidity_2m_mean": [70.0] * len(days),
                      "wind_speed_10m_mean": [3.5] * len(days)}}


class LookupTest(unittest.TestCase):
    def test_full_pipeline_offline(self):
        prog = []
        with mock.patch.object(site, "_fetch", fake_fetch):
            r = site.lookup({"query": "Andheri West, Mumbai", "floor": 10, "facing_deg": 270, "roof_area_m2": 200}, lambda p, m="": prog.append(p))
        self.assertEqual(r["warnings"], [])
        self.assertEqual(r["height"]["height_m"], 31.5)
        self.assertEqual(r["climate"]["koppen"]["code"], "Aw")
        self.assertEqual(len(r["climate"]["monthly"]), 12)
        self.assertEqual(r["wind_rose"]["prevailing"]["name"], "WSW")
        self.assertEqual(r["location"]["utc_offset_h"], 5.5)
        self.assertIn("google.com/maps", r["links"]["google_maps"])
        self.assertTrue(r["surroundings"]["features"])
        self.assertEqual(r["obstruction"]["facades"][-1]["facade"], "main")
        topics = {x["topic"] for x in r["recommendations"]}
        self.assertTrue({"orientation", "overhangs", "ventilation", "glazing", "rainwater", "solar", "climate"} <= topics)
        rw = next(x for x in r["recommendations"] if x["topic"] == "rainwater")["data"]
        self.assertEqual(rw["roof_area_m2"], 200.0)
        self.assertEqual(sorted(prog), prog)  # progress never goes backwards
        json.dumps(r)

    def test_network_failure_is_a_clear_error(self):
        def boom(*a, **k):
            raise site.SiteError("nominatim.openstreetmap.org could not be reached (timed out)")
        with mock.patch.object(site, "_fetch", boom):
            with self.assertRaises(ValueError) as cm:
                site.job({"query": "Nowhere"}, lambda p, m="": None)
        self.assertIn("could not be reached", str(cm.exception))

    def test_partial_failure_degrades(self):
        def flaky(url, **k):
            if "overpass" in url or "archive" in url:
                raise site.SiteError("down")
            return fake_fetch(url, **k)
        with mock.patch.object(site, "_fetch", flaky):
            r = site.lookup({"lat": 19.1, "lon": 72.8}, None)
        self.assertEqual(len(r["warnings"]), 3)  # surroundings, climate, wind
        self.assertIsNone(r["climate"]["monthly"])
        self.assertEqual(r["obstruction"]["max_alt_deg"], 0.0)
        self.assertTrue(r["sun"]["paths"])

    def test_needs_a_place(self):
        with self.assertRaises(site.SiteError):
            site.lookup({}, None)


class PlotTest(unittest.TestCase):
    def test_square_plot_area_front_and_setbacks(self):
        lat0, lon0 = 19.0596, 72.8295
        dlat, dlon = 20 / 110540.0, 15 / (111320.0 * math.cos(math.radians(lat0)))
        pts = [[lat0, lon0], [lat0, lon0 + dlon], [lat0 + dlat, lon0 + dlon], [lat0 + dlat, lon0]]  # 15 m E-W x 20 m N-S, counter-clockwise
        road = [{"xy": [[-50.0, -5.0], [50.0, -5.0]]}]  # a road just south of the plot
        p = site.plot_geometry(pts, lat0, lon0, None, {"front": 3, "rear": 2, "side": 1}, road)
        self.assertAlmostEqual(p["area_m2"], 300, delta=1)
        self.assertAlmostEqual(p["perimeter_m"], 70, delta=0.5)
        self.assertEqual(p["front_facing"], "S")
        self.assertEqual(p["front_rule"], "the edge nearest a mapped road")
        self.assertAlmostEqual(p["buildable_area_m2"], (15 - 2) * (20 - 3 - 2), delta=1)
        roles = {e["facing"]: e["role"] for e in p["edges"]}
        self.assertEqual(roles, {"S": "front", "N": "rear", "E": "side", "W": "side"})

    def test_clockwise_plot_keeps_the_chosen_front_edge(self):
        lat0, lon0 = 19.0, 72.8
        d = 10 / 110540.0
        ccw = [[lat0, lon0], [lat0, lon0 + d], [lat0 + d, lon0 + d], [lat0 + d, lon0]]
        cw = ccw[::-1]
        # cw edge 0 runs from the NW corner to the NE corner: the north edge
        p = site.plot_geometry(cw, lat0, lon0, 0, None, None)
        self.assertEqual(p["front_facing"], "N")
        self.assertEqual(p["front_rule"], "chosen on the map")

    def test_search_job_and_stale_cache(self):
        rows = [{"display_name": "Carter Road, Bandra West, Mumbai", "lat": "19.066", "lon": "72.822", "type": "residential", "category": "highway"}]
        with mock.patch.object(site, "_fetch", return_value=rows):
            r = site.search_job({"query": "Carter Road"})
        self.assertEqual(r["hits"][0]["lat"], 19.066)
        with self.assertRaises(ValueError):
            site.search_job({"query": " "})


if __name__ == "__main__":
    unittest.main()
