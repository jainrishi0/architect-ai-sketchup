import unittest

from archcad.city_rules import _cars_needed, detect, rules
from archcad.commercial import from_text, parse


class CityRulesTest(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(detect("3 bhk tower in Bangalore"), "bengaluru")
        self.assertEqual(detect("flats in New Delhi"), "delhi")
        self.assertIsNone(detect("flats in a small town"))
        self.assertEqual(parse("office for 40 people in Pune")["city"], "pune")

    def test_national_fallback(self):
        r = rules(None)  # no city: every value from the national baseline
        self.assertTrue(r and all(v["from"] == "national" for v in r.values()))
        self.assertEqual(rules("mumbai")["high_rise_mm"]["from"], "mumbai")
        self.assertEqual(rules("kolkata")["ceiling_min_mm"]["from"], "kolkata")

    def test_cars_needed(self):
        self.assertEqual(_cars_needed("pune", 10, 100), 10)
        self.assertEqual(_cars_needed("pune", 10, 60), 5)
        self.assertEqual(_cars_needed("kolkata", 9, 40), 4 / 6)
        self.assertIsNone(_cars_needed("delhi", 10, 100))
        self.assertEqual(_cars_needed("bengaluru", 4, 100), 4)  # RMP 2015: 1 per flat of 50-150 m2
        self.assertEqual(_cars_needed("bengaluru", 4, 240), 8)  # 150 m2 + a part of 90 (above half): 2 each
        self.assertEqual(_cars_needed("bengaluru", 2, 40), 1)
        self.assertIsNone(detect("flats in Thane"))  # Thane is its own corporation (UDCPR), not Mumbai

    def test_visitors_round_exactly(self):
        s, _ = from_text("stilt + 2 apartment block 2 flats per floor 2bhk in Chennai")  # 4 flats: no Chennai visitors
        self.assertEqual(s["programme"]["car_bays_needed"], 6)  # 4 x 102.2 / 75 = 5.45

    def test_mumbai(self):
        from archcad.city_rules import stair_flight_mm
        self.assertEqual(_cars_needed("mumbai", 8, 40), 2)  # 1 per 4 flats up to 45 m2
        self.assertEqual(_cars_needed("mumbai", 3, 100), 6)  # 2 per flat above 90 m2
        self.assertEqual([_cars_needed("mumbai", 4, a) for a in (45, 60, 90)], [1, 2, 4])  # band tops are inclusive
        from archcad.city_rules import apply
        def needed(flats, carpet):
            spec = {"levels": [{"storeys": [{"name": "Ground", "height_mm": 3000, "ceiling_mm": 2750}], "rooms": []}],
                    "programme": {"car_bays": 0, "flats": flats, "flat_carpet_m2": carpet}}
            apply(spec, "mumbai")
            return spec["programme"]["car_bays_needed"]
        self.assertEqual(needed(1, 40), 1)  # 0.25 + one visitor = 1.25, a quarter dropped
        self.assertEqual(needed(2, 40), 1)  # 0.5 + one visitor = 1.5: only a fraction above a half rounds up
        self.assertEqual(needed(3, 40), 2)  # 0.75 + one visitor = 1.75
        self.assertEqual(needed(0, 40), 0)  # no flats, no visitor minimum
        self.assertEqual(stair_flight_mm("mumbai", 4, True), 1500)  # every common stair, not only high-rise
        self.assertEqual(stair_flight_mm("mumbai", 26, True), 2000)  # above 70 m
        s, r = from_text("stilt + 3 apartment block 2 flats per floor 2bhk in Mumbai")
        self.assertEqual(s["programme"]["car_bays_needed"], 15)  # 6 flats x 2 = 12, visitors 25% = 3
        stairs = [x for x in s["levels"][1]["rooms"] if x["name"].startswith("Fire Stair")]
        self.assertTrue(stairs and all((min(x["width_mm"], x["depth_mm"]) - 150) / 2 >= 1500 for x in stairs))
        self.assertFalse([w for w in r["warnings"] if "stair" in w and "mm asked" in w])

    def test_floor_to_floor_limits(self):
        s, _ = from_text("stilt + 2 apartment block 2 flats per floor 2bhk in Ahmedabad")  # 2.9 m and 3.0 m floor to floor
        self.assertEqual([lv["storeys"][0]["height_mm"] for lv in s["levels"]], [3000.0] * 3)

    def test_high_rise_stairs_widened(self):
        s, r = from_text("stilt + 9 apartment block 4 flats per floor 2bhk in Pune")  # 27 m, above Pune's 24 m line
        stairs = [x for x in s["levels"][1]["rooms"] if x["name"].startswith("Fire Stair")]
        self.assertTrue(stairs and all((min(x["width_mm"], x["depth_mm"]) - 150) / 2 >= 1500 for x in stairs))
        self.assertFalse([w for w in r["warnings"] if "stair flights" in w])

    def test_city_bay_size_drawn(self):
        from archcad.building import load_building
        from archcad.interiors import fixtures
        s, r = from_text("stilt + 2 apartment block 2 flats per floor 2bhk in Ahmedabad")  # 2.5 x 5.5 m bays
        cars = [f for f in fixtures(load_building(s["levels"][0])) if f.kind == "car"]
        self.assertTrue(cars and all(max(f.rect.w, f.rect.h) == 5500 for f in cars))
        self.assertFalse([w for w in r["warnings"] if "fewer bays fit" in w])

    def test_heights_applied(self):
        s, r = from_text("stilt + 3 apartment block 2 flats per floor 2bhk in Kolkata")
        st = [lv["storeys"][0] for lv in s["levels"]]
        self.assertTrue(all(x["ceiling_mm"] >= 2900 for x in st[1:]))
        self.assertTrue(all(b["elevation_mm"] == a["elevation_mm"] + a["height_mm"] for a, b in zip(st, st[1:])))
        self.assertEqual(s["programme"]["city_rules"]["city"], "kolkata")
        s, r = from_text("stilt + 3 apartment block 2 flats per floor 2bhk in Delhi")
        self.assertLessEqual(s["levels"][0]["storeys"][0]["ceiling_mm"], 2700)  # the stilt's maximum
        self.assertFalse([w for w in r["warnings"] if "habitable ceiling" in w])


if __name__ == "__main__":
    unittest.main()
