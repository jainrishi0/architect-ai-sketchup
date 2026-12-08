"""Material specification: every room gets library finishes, and the owner's wet-room, matte and counter rules bite."""

import unittest

from architect_engine import competition as C
from architect_engine import material_spec as MS
from architect_engine import programme as P


class MaterialSpecTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prog = P.from_brief({"bhk": 2, "carpet_sqft": 1000, "floors": 1})
        cls.plan = C._pool(prog, 3)[0][1]

    def test_every_palette_covers_every_room_and_passes(self):
        for name in MS.PALETTES:
            spec = MS.propose(self.plan, name)
            self.assertEqual(sorted(spec), sorted(self.plan.rooms))
            bad = [r for r in MS.check(spec, self.plan) if not r[1]]
            self.assertFalse(bad, (name, bad))
            self.assertEqual(MS.score(spec, self.plan)[0], 10.0)

    def test_glossy_or_timber_wet_floor_and_marble_counter_fail(self):
        spec = MS.propose(self.plan, "warm timber")
        wet = next(r for r in self.plan.rooms if self.plan.rooms[r][1] == "bathroom")
        kit = next(r for r in self.plan.rooms if self.plan.rooms[r][1] == "kitchen")
        spec[wet]["floor"] = "porcelain_white"  # Tile, but glossy (0.35)
        spec[kit]["counter"] = "marble_white"
        bad = {n for n, ok, _ in MS.check(spec, self.plan) if not ok}
        self.assertIn(f"{wet} floor: matte (roughness >= {MS.WET_ROUGH_MIN})", bad)
        self.assertIn(f"{kit} counter: granite or quartz", bad)
        spec[wet]["floor"] = "oak_floor"
        self.assertIn(f"{wet} floor: tile in a wet room", {n for n, ok, _ in MS.check(spec, self.plan) if not ok})
        s, why = MS.score(spec, self.plan)
        self.assertLess(s, 10)
        self.assertIn("anti-skid", why)  # the missing slip data is always said

    def test_unknown_finish_and_no_spec(self):
        self.assertFalse(MS.check({"FOY": {"floor": "nope"}}, self.plan)[0][1])
        self.assertIsNone(MS.score(None, self.plan)[0])

    def test_lighting_meets_every_rooms_target(self):
        light = MS.lighting(self.plan)
        for rid, v in light.items():
            self.assertGreaterEqual(v["achieved_lux"], v["lux"], rid)
        self.assertLess(sum(v["downlights"] for v in light.values()), 60)  # a 2BHK of about 90 m2, not hundreds
        kit = next(r for r in self.plan.rooms if self.plan.rooms[r][1] == "kitchen")
        self.assertGreater(MS.lighting(self.plan, "bright")[kit]["downlights"], MS.lighting(self.plan, "dim")[kit]["downlights"])

    def test_one_sentence_picks_palette_and_level(self):
        self.assertEqual(MS.from_words("make it warmer with oak, and brighter")[:2], ("warm timber", "bright"))
        self.assertEqual(MS.from_words("a classic marble look, moody")[:2], ("stone", "dim"))
        self.assertEqual(MS.from_words("brighter please")[:2], ("warm timber", "bright"))  # "bright" is not "light"
        self.assertEqual(MS.from_words("clean minimal white")[0], "light porcelain")

    def test_floor_quantities_add_up_to_the_rooms(self):
        q = MS.quantities(MS.propose(self.plan, "stone"), self.plan)
        self.assertAlmostEqual(sum(q.values()), sum(self.plan.area(r) for r in self.plan.rooms), delta=0.05)
        self.assertLess(sum(q.values()), self.plan.W * self.plan.D / 1e6)  # net floor never exceeds the footprint

    def test_a_style_sentence_sets_every_studio(self):
        res = C.run(P.from_brief({"bhk": 2, "carpet_sqft": 1000, "floors": 1}), per=3, rounds=1, style="classic marble, moody")
        self.assertTrue(all(s["palette"] == "stone" for s in res["studios"]))
        self.assertTrue(any("style asked: palette stone, light dim" in n for n in res["notes"]))
        self.assertTrue(all(s["floor_m2"] for s in res["studios"]))

    def test_server_job_is_json_and_refuses_a_bad_brief(self):
        import json
        from architect_engine import server as S
        self.assertIn("design.competition", S.KINDS)
        r = S._competition({"brief": {"bhk": 2, "carpet_sqft": 1000, "floors": 1}, "style": "warm oak", "rounds": 1}, None)
        json.dumps(r)
        self.assertIn("# Design competition record", r["report_md"])
        with self.assertRaises(ValueError):
            S._competition({"brief": "two bhk"}, None)


if __name__ == "__main__":
    unittest.main()
