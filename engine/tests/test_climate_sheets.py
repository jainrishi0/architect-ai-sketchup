"""Climate sheets engine: sun vectors, shadow projection, sun patches, airflow network, daylight, radiation, options from words, and a full
SVG + DXF build of a 2BHK scene. No network, no browser."""

import datetime as dt
import json
import math
import os
import tempfile
import unittest

from shapely.geometry import Polygon, box

try:
    from architect_engine import climate_canvas as K
    from architect_engine import climate_data as D
    from architect_engine import climate_geom as G
    from architect_engine import climate_sheets as CS
except ImportError:  # flat copy beside the tests
    import climate_canvas as K
    import climate_data as D
    import climate_geom as G
    import climate_sheets as CS

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "climate_scene.json")
if not os.path.isfile(FIX):
    FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scene_nolookup.json")
LAT, LON, OFF = 18.52, 73.86, 5.5


def two_rooms(win_s=True, win_n=True, door=True):
    """Two 4 x 4 m rooms side by side with a window in the south wall of the left room and the north wall of the right room, a door between."""
    rooms = [{"id": "A", "name": "West", "type": "bedroom", "storey": "G", "outline": [[0, 0], [4000, 0], [4000, 4000], [0, 4000]]},
             {"id": "B", "name": "East", "type": "living", "storey": "G", "outline": [[4150, 0], [8150, 0], [8150, 4000], [4150, 4000]]}]
    ops = []
    if win_s:
        ops.append({"ref": "W1", "kind": "window", "exterior": True, "width_mm": 1500, "wall_mm": 230, "family": "casement", "height_mm": 1200, "sill_mm": 900, "storey": "G", "glazed": True, "centre": [2000, -115]})
    if win_n:
        ops.append({"ref": "W2", "kind": "window", "exterior": True, "width_mm": 1500, "wall_mm": 230, "family": "casement", "height_mm": 1200, "sill_mm": 900, "storey": "G", "glazed": True, "centre": [6150, 4115]})
    if door:
        ops.append({"ref": "D1", "kind": "door", "exterior": False, "width_mm": 900, "wall_mm": 150, "family": "flush", "height_mm": 2100, "sill_mm": 0, "storey": "G", "glazed": True, "centre": [4075, 2000]})
    return {"name": "t", "north_angle": 0.0, "rooms": rooms, "openings": ops, "storeys": [{"name": "G", "z": 0, "top": 3000}]}


class SunTest(unittest.TestCase):
    def test_noon_sun_pune(self):
        alt, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 12, 21), 12.4, 0.0)
        self.assertAlmostEqual(alt, 48.1, delta=1.5)
        self.assertAlmostEqual(az, 180, delta=8)
        alt, az, _ = G.sun_at(LAT, LON, OFF, dt.date(2026, 6, 21), 12.4, 0.0)
        self.assertAlmostEqual(alt, 85.0, delta=1.5)

    def test_north_angle_turns_model_azimuth(self):
        _, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 12, 21), 10.0, 40.0)
        self.assertAlmostEqual((am - az) % 360, 40.0, places=6)


class ShadowTest(unittest.TestCase):
    def test_shadow_length_and_direction(self):
        foot = box(0, 0, 1000, 1000)
        sh = G.shadow_of(foot, 3000, 45.0, 180.0)  # sun due south: shadow falls north, 3 m long
        self.assertAlmostEqual(sh.bounds[3], 1000 + 3000, delta=5)
        self.assertAlmostEqual(sh.bounds[1], 0, delta=5)
        sh = G.shadow_of(foot, 3000, 45.0, 90.0)  # sun in the east: shadow falls west
        self.assertAlmostEqual(sh.bounds[0], -3000, delta=5)

    def test_low_sun_and_night_give_none(self):
        self.assertIsNone(G.shadow_of(box(0, 0, 1000, 1000), 3000, 2.0, 90.0))
        self.assertIsNone(G.shadow_of(box(0, 0, 1000, 1000), 3000, -10.0, 90.0))

    def test_l_shaped_footprint_is_swept(self):
        foot = Polygon([(0, 0), (4000, 0), (4000, 1000), (1000, 1000), (1000, 4000), (0, 4000)])
        sh = G.shadow_of(foot, 3000, 45.0, 180.0)
        self.assertTrue(sh.contains(box(100, 4100, 900, 6500).representative_point()))
        self.assertGreater(sh.area, foot.area)


class PatchTest(unittest.TestCase):
    def setUp(self):
        self.plan = G.Plan(two_rooms(), "G")
        self.win = next(o for o in self.plan.openings if o["ref"] == "W1")

    def test_window_faces_south_outward_normal(self):
        self.assertLess(self.win["normal"][1], -0.99)
        self.assertAlmostEqual(self.win["az_compass"], 180, delta=1)

    def test_winter_sun_enters_south_window_summer_overhang_blocks(self):
        room = self.plan.room("A")
        alt, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 12, 21), 12.4, 0.0)
        p = G.window_patch(self.win, room["poly"], alt, am, az, 600.0)
        self.assertIsNotNone(p)
        self.assertTrue(room["poly"].buffer(1).contains(p))
        # high sun on 21 June comes from the north: nothing through a south window
        alt, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 6, 21), 12.4, 0.0)
        self.assertIsNone(G.window_patch(self.win, room["poly"], alt, am, az, 600.0))

    def test_chajja_shortens_patch(self):
        room = self.plan.room("A")
        alt, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 3, 21), 11.0, 0.0)
        a0 = G.window_patch(self.win, room["poly"], alt, am, az, 0.0)
        a1 = G.window_patch(self.win, room["poly"], alt, am, az, 600.0)
        self.assertIsNotNone(a0)
        self.assertTrue(a1 is None or a1.area < a0.area)

    def test_horizon_blocks_sun(self):
        room = self.plan.room("A")
        alt, az, am = G.sun_at(LAT, LON, OFF, dt.date(2026, 12, 21), 12.4, 0.0)
        obs = {"horizon": {"step_deg": 2, "alt_deg": [80.0] * 180}}
        self.assertIsNone(G.window_patch(self.win, room["poly"], alt, am, az, 0.0, obs))

    def test_required_overhang_larger_on_west_than_south_in_winter_is_zero(self):
        self.assertGreater(G.required_overhang(LAT, LON, OFF, dt.date(2026, 3, 21), 180.0), 0)
        self.assertEqual(G.required_overhang(LAT, LON, OFF, dt.date(2026, 6, 21), 180.0), 0)  # sun is north of a south wall in June


class AirflowTest(unittest.TestCase):
    def test_through_flow_conserves_mass_and_follows_wind(self):
        plan = G.Plan(two_rooms(), "G")
        res = G.airflow(plan, 180.0, 3.0)  # wind from the south: enters W1 (south), crosses the door, leaves W2 (north)
        q = {f["ref"]: f["q_m3s"] for f in res["flows"]}
        self.assertGreater(q["W1"], 0.01)  # into room A
        self.assertLess(q["W2"], -0.01)  # out of room B
        self.assertAlmostEqual(q["W1"], -q["W2"], delta=0.01 * q["W1"] + 1e-3)
        self.assertAlmostEqual(q["W1"], abs(q["D1"]), delta=0.02 * q["W1"] + 1e-3)
        self.assertEqual(res["rooms"]["A"]["through"], "cross-ventilated")
        self.assertGreater(res["rooms"]["A"]["ach"], 1)

    def test_no_outlet_means_inlet_only_or_stagnant(self):
        plan = G.Plan(two_rooms(win_n=False, door=False), "G")
        res = G.airflow(plan, 180.0, 3.0)
        self.assertIn(res["rooms"]["A"]["through"], ("stagnant", "inlet only"))
        self.assertLess(res["rooms"]["A"]["ach"], 1.0)

    def test_airpaths_and_stagnant_zone(self):
        plan = G.Plan(two_rooms(), "G")
        res = G.airflow(plan, 180.0, 3.0)
        paths = G.airpaths(plan, res)
        self.assertTrue(any(p["room"] == "A" for p in paths))
        st = G.stagnant_zones(plan, paths, reach_mm=500)
        self.assertTrue(any(v is not None for v in st.values()))

    def test_cp_windward_positive_leeward_negative(self):
        self.assertGreater(G.cp_wall(180, 180), 0.5)
        self.assertLess(G.cp_wall(0, 180), 0)


class DaylightTest(unittest.TestCase):
    def test_df_falls_with_distance_from_the_window(self):
        plan = G.Plan(two_rooms(), "G")
        f = G.daylight_field(plan, plan.room("A"), None, cell_mm=250)
        near = [df for x, y, df in f["cells"] if y < 900 and 1500 < x < 2500]
        far = [df for x, y, df in f["cells"] if y > 3100 and 1500 < x < 2500]
        self.assertGreater(sum(near) / len(near), 1.8 * sum(far) / len(far))
        self.assertTrue(0 < f["avg"] < 15)

    def test_no_window_no_daylight_beyond_reflected(self):
        sc = two_rooms(win_s=False, win_n=False)
        plan = G.Plan(sc, "G")
        f = G.daylight_field(plan, plan.room("A"), None)
        self.assertLess(f["max"], 0.01)


class RadiationTest(unittest.TestCase):
    def test_south_beats_north_in_december_and_roof_in_june(self):
        res, kt = G.daily_on_surfaces(LAT, LON, OFF, dt.date(2026, 12, 15), 5.0, [0.0, 90.0, 180.0, 270.0])
        self.assertGreater(res[180.0], res[0.0])
        res2, _ = G.daily_on_surfaces(LAT, LON, OFF, dt.date(2026, 6, 15), 5.0, [0.0, 180.0])
        self.assertGreater(res2["roof"], res2[180.0])
        self.assertAlmostEqual(res["roof"], 5.0, delta=0.15)  # the horizontal total is preserved

    def test_monsoon_months(self):
        rows = [{"month": m, "precip_mm": p} for m, p in enumerate([2, 1, 5, 20, 60, 200, 380, 260, 220, 100, 20, 8], 1)]
        mo = D.monsoon(rows)
        self.assertEqual(mo["months"], [6, 7, 8, 9, 10])


class SpecTest(unittest.TestCase):
    def test_words_to_options(self):
        r = CS.spec_job({"prompt": "make the airflow arrows blue and thicker, add a monsoon wind diagram, A2 landscape", "no_ai": True})
        s = r["spec"]
        self.assertEqual(s["airflow"]["color"], "#1f7fd1")
        self.assertGreater(s["airflow"]["width"], 1.2)
        self.assertTrue(s["show"]["monsoon_wind"])
        self.assertEqual(s["paper"], "A2")
        self.assertEqual(s["orientation"], "landscape")
        self.assertEqual(r["via"], "rules")

    def test_sanitize_drops_unknown_and_clamps(self):
        s, bad = CS.sanitize_spec({"paper": "A9", "line_weight": 50, "evil": 1, "hours": [3, 9, 12, 22], "scale": 77, "airflow": {"color": "red", "width": 9}})
        self.assertNotIn("paper", s)
        self.assertEqual(s["line_weight"], 3.0)
        self.assertEqual(s["hours"], [9, 12])
        self.assertNotIn("scale", s)
        self.assertEqual(s["airflow"], {"width": 4.0})

    def test_dates_and_scale(self):
        r = CS.spec_job({"prompt": "shadows on 21 June and 21 December at 10, 14 and scale 1:75", "no_ai": True})
        self.assertEqual(r["spec"]["dates"], ["06-21", "12-21"])
        self.assertEqual(r["spec"]["scale"], 75)


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        with open(FIX, encoding="utf-8") as f:
            sc = json.load(f)
        sc.update(lat=LAT, lon=LON, utc_offset_h=OFF)
        rows = [{"month": m, "tmin_mean_c": 16 + 4 * math.sin(m / 2), "tmean_c": 25 + 4 * math.sin(m / 2), "tmax_mean_c": 33 + 4 * math.sin(m / 2), "tmax_abs_c": 40, "tmin_abs_c": 10,
                 "precip_mm": [2, 1, 5, 20, 60, 200, 380, 260, 220, 100, 20, 8][m - 1], "rain_days": 8, "rh_pct": 60, "wind_ms": 2.5, "radiation_kwh_m2_day": 5.5, "sunshine_h_day": 8, "cloud_pct": 40,
                 "hdd18": 0, "cdd24": 90} for m in range(1, 13)]
        wind = {"prevailing": {"name": "W", "deg": 270, "pct": 15}, "mean_speed_ms_10m": 2.9, "calm_pct": 3,
                "prevailing_by_season": {"Jun-Sep": {"name": "WSW", "deg": 247.5, "pct_of_season": 40}, "Mar-May": {"name": "W", "deg": 270, "pct_of_season": 28},
                                         "Dec-Feb": {"name": "E", "deg": 90, "pct_of_season": 20}, "Oct-Nov": {"name": "E", "deg": 90, "pct_of_season": 20}}}
        sc["site"] = {"climate": {"monthly": rows, "annual": {"cdd24": 1000, "hdd18": 0, "precip_mm": 1276, "rain_days": 96, "rh_pct": 60, "tmean_c": 25, "radiation_kwh_m2_year": 2000, "sunshine_h_year": 2900},
                                  "koppen": {"code": "Aw", "name": "x"}}, "wind_rose": wind, "obstruction": {"horizon": {"step_deg": 2, "alt_deg": [0.0] * 180}, "sky_view_pct": 100, "max_alt_deg": 0}}
        cls.res = CS.build({"scene": sc, "versions": ["rendered", "cad", "custom"], "dir": cls.tmp, "formats": ["svg", "dxf"], "no_network": True,
                            "spec": {"base": "cad", "airflow": {"color": "#1f7fd1", "width": 1.6}, "paper": "A2", "show": {"monsoon_wind": True}}})

    def test_every_sheet_in_every_version(self):
        self.assertEqual(self.res["warnings"], [w for w in self.res["warnings"] if "not drawn" not in w])
        got = {(b["sheet"], b["version"]) for b in self.res["built"]}
        self.assertEqual(len(got), 36)  # 12 sheets x 3 versions
        for b in self.res["built"]:
            self.assertGreater(os.path.getsize(b["files"]["svg"]), 5000, b["sheet"])
            self.assertTrue(b["files"]["svg"].endswith(".svg"))

    def test_dxf_only_for_cad_looks_with_layers(self):
        for b in self.res["built"]:
            if b["version"] == "rendered":
                self.assertNotIn("dxf", b["files"])
            else:
                d = open(b["files"]["dxf"], encoding="ascii").read()
                self.assertTrue(d.startswith("0\nSECTION"))
                self.assertIn("A-ANNO-TEXT", d)
                self.assertTrue(d.rstrip().endswith("EOF"))

    def test_custom_uses_the_spec(self):
        b = next(x for x in self.res["built"] if x["version"] == "custom" and x["sheet"] == "ventilation")
        self.assertEqual(b["paper"], "A2")
        svg = open(b["files"]["svg"], encoding="utf-8").read()[:2_000_000]
        self.assertIn("#1f7fd1", svg)
        self.assertIn("MONSOON WIND", svg)
        self.assertIn('width="594mm"', svg)


class TwoStoreyTest(unittest.TestCase):
    """A G+1 house: the floor sheets are drawn for both storeys, the section cuts both, the axonometric draws the exported model faces."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        with open(FIX, encoding="utf-8") as f:
            sc = json.load(f)
        sc.update(lat=LAT, lon=LON, utc_offset_h=OFF)
        g = sorted({r.get("storey") for r in sc["rooms"]}, key=str)[0]
        up = [dict(r, id=r["id"] + "u", storey="Upper") for r in sc["rooms"]]
        sc["rooms"] = [r for r in sc["rooms"] if r.get("storey") == g] + up
        sc["openings"] = [o for o in sc["openings"] if o.get("storey") in (g, None)] + [dict(o, ref=str(o.get("ref")) + "u", storey="Upper") for o in sc["openings"] if o.get("storey") in (g, None)]
        sc["storeys"] = [{"name": g, "z": 0.0, "top": 3000.0}, {"name": "Upper", "z": 3200.0, "top": 6200.0}]
        box_ = [(0, 0, 0), (9000, 0, 0), (9000, 8000, 0), (0, 8000, 0), (0, 0, 6200), (9000, 0, 6200), (9000, 8000, 6200), (0, 8000, 6200)]
        quad = lambda *ix: [0, 15] + [c for i in ix for c in box_[i]]  # noqa: E731
        sc["mesh"] = {"pal": [[240, 236, 226, "Walls"]], "polys": [quad(0, 1, 5, 4), quad(1, 2, 6, 5), quad(2, 3, 7, 6), quad(3, 0, 4, 7), quad(4, 5, 6, 7)], "n": 5}
        rows = [{"month": m, "tmin_mean_c": 16, "tmean_c": 25, "tmax_mean_c": 33, "tmax_abs_c": 40, "tmin_abs_c": 10, "precip_mm": 50, "rain_days": 8, "rh_pct": 60, "wind_ms": 2.5,
                 "radiation_kwh_m2_day": 5.5, "sunshine_h_day": 8, "cloud_pct": 40, "hdd18": 0, "cdd24": 90} for m in range(1, 13)]
        wind = {"prevailing": {"name": "W", "deg": 270, "pct": 15}, "mean_speed_ms_10m": 2.9, "calm_pct": 3, "prevailing_by_season": {"Jun-Sep": {"name": "WSW", "deg": 247.5, "pct_of_season": 40}}}
        sc["site"] = {"climate": {"monthly": rows, "annual": {"cdd24": 1000, "hdd18": 0, "precip_mm": 600, "rain_days": 96, "rh_pct": 60, "tmean_c": 25, "radiation_kwh_m2_year": 2000, "sunshine_h_year": 2900},
                                  "koppen": {"code": "Aw", "name": "x"}}, "wind_rose": wind, "obstruction": {"horizon": {"step_deg": 2, "alt_deg": [0.0] * 180}, "sky_view_pct": 100, "max_alt_deg": 0}}
        cls.res = CS.build({"scene": sc, "versions": ["rendered", "cad"], "sheets": ["ventilation", "daylight", "axon", "envsection", "section"], "dir": cls.tmp, "formats": ["svg"], "no_network": True, "storey": "all"})

    def test_floor_sheets_for_both_storeys_and_one_house_sheet(self):
        self.assertEqual([w for w in self.res["warnings"] if "not drawn" in w], [])
        got = sorted((b["sheet"], b["storey"], b["version"]) for b in self.res["built"])
        self.assertEqual(sum(1 for g in got if g[0] == "ventilation" and g[2] == "cad"), 2)
        self.assertEqual(sum(1 for g in got if g[0] == "axon" and g[2] == "cad"), 1)
        self.assertTrue(any(b["files"]["svg"].endswith("_Upper.svg") for b in self.res["built"]))

    def test_section_cuts_both_floors(self):
        b = next(x for x in self.res["built"] if x["sheet"] == "envsection" and x["version"] == "rendered")
        svg = open(b["files"]["svg"], encoding="utf-8").read()
        self.assertIn("UPPER FLOOR +3.200", svg)
        self.assertIn("ROOF +", svg)

    def test_axon_draws_the_exported_faces(self):
        b = next(x for x in self.res["built"] if x["sheet"] == "axon" and x["version"] == "rendered")
        self.assertIn("#3a3d42", open(b["files"]["svg"], encoding="utf-8").read())  # the edge colour only the mesh path uses

    def test_ach_is_printed_not_capped(self):
        try:
            from architect_engine import climate_sheet_set as S
        except ImportError:
            import climate_sheet_set as S
        self.assertEqual(S._ach(87.34), "87.3")
        self.assertEqual(S._ach(143.4), "143")


class ImportAndSunTests(unittest.TestCase):
    def test_every_module_imports_alone(self):
        import subprocess
        import sys
        eng = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for m in ("climate_canvas", "climate_data", "climate_draw", "climate_geom", "climate_sheet_set", "climate_sheet_more", "climate_sheets"):
            r = subprocess.run([sys.executable, "-c", f"import architect_engine.{m}"], cwd=eng, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{m}: {r.stderr[-300:]}")

    def test_twelve_sheets_registered(self):
        self.assertEqual(len(CS.ALL_SHEETS), 12)
        self.assertEqual(len(set(c for c, _ in CS.ALL_SHEETS.values())), 12)

    def test_sun_against_astronomical_almanac_and_solstice_noon(self):
        from architect_engine import site

        def almanac(lat, lon, utc):  # Astronomical Almanac low-precision series, independent of site._terms
            n = (utc - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400.0
            g = math.radians((357.528 + 0.9856003 * n) % 360)
            lam = math.radians((280.460 + 0.9856474 * n) % 360 + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))
            eps = math.radians(23.439 - 0.0000004 * n)
            ra = math.degrees(math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))) % 360
            dec = math.asin(math.sin(eps) * math.sin(lam))
            ha = math.radians(((280.46061837 + 360.98564736629 * n) % 360 + lon - ra) % 360)
            la = math.radians(lat)
            alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
            az = math.atan2(-math.sin(ha) * math.cos(dec), math.sin(dec) * math.cos(la) - math.cos(dec) * math.sin(la) * math.cos(ha))
            return math.degrees(alt), math.degrees(az) % 360

        for lat, lon in ((19.06, 72.83), (28.6, 77.2), (12.97, 77.59)):
            for m, d in ((3, 21), (6, 21), (12, 21)):
                for h in (7, 9, 12, 15, 17):
                    utc = dt.datetime(2026, m, d, h) - dt.timedelta(hours=5.5)
                    a1, z1 = site.solar_position(lat, lon, utc)
                    a2, z2 = almanac(lat, lon, utc)
                    if a2 > 3:
                        self.assertLess(abs(a1 - a2), 0.15)
                        self.assertLess(min(abs(z1 - z2), 360 - abs(z1 - z2)), 0.15)
        noon = max(site.solar_position(19.06, 72.83, dt.datetime(2026, 6, 21, 7, 9) + dt.timedelta(minutes=i))[0] for i in range(-20, 20))
        self.assertAlmostEqual(noon, 90 - abs(19.06 - 23.44), delta=0.15)  # solstice solar noon altitude = 90 - |lat - declination|

    def test_shadow_length_and_direction_match_the_sun_angle(self):
        sh = G.shadow_of(box(0, 0, 10000, 10000), 6200.0, 30.0, 287.0)  # sun WNW at 30 deg: shadow ESE, length H / tan(alt)
        tip = max(sh.exterior.coords, key=lambda p: p[0] * math.sin(math.radians(107)) + p[1] * math.cos(math.radians(107)))
        base = max(box(0, 0, 10000, 10000).exterior.coords, key=lambda p: p[0] * math.sin(math.radians(107)) + p[1] * math.cos(math.radians(107)))
        self.assertAlmostEqual(math.hypot(tip[0] - base[0], tip[1] - base[1]), 6200 / math.tan(math.radians(30)), delta=5)
        self.assertGreater(tip[0], base[0])  # towards the east

    def test_clip_repairs_a_free_hole(self):
        from shapely.geometry import Polygon
        bad = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)], [[(2, 2), (4, 2), (4, 4), (2, 4)], [(2, 2), (4, 2), (4, 4), (2, 4)]])
        out = __import__("architect_engine.climate_draw", fromlist=["x"]).clip_to(bad, (0, 0, 20, 20))
        self.assertFalse(out.is_empty)


if __name__ == "__main__":
    unittest.main()
