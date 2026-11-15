"""Apartment generator (apartment.py) and commercial programmes (commercial.py), through planner.from_brief like the engine job.

Run: cd engine; .venv\\Scripts\\python -m unittest tests.test_apartment_commercial
"""
import json
import tempfile
import unittest

from architect_engine import cad_house, planner
from architect_engine.rect_plan import Plan

APT = {"bhk": 2, "floors": 3, "facing": "S", "plot_ft": [80, 110], "rooms": [], "must_have": [], "avoid": [],
       "apartment": {"flats_per_floor": 4, "bhk": 2}}


def com(kind, **kw):
    return {"commercial": dict(type=kind, **kw), "floors": 1, "facing": "S", "bhk": 0, "rooms": [], "must_have": [], "avoid": [], **{k: v for k, v in kw.items() if k == "carpet_sqft"}}


def plans(folder):
    with open(f"{folder}/plan.json", encoding="utf-8") as f:
        b = json.load(f)
    return b, [Plan.from_dict(fl["plan"]) for fl in b["floors"]]


class Apartment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.r = planner.from_brief(APT, cls.dir)

    def test_four_flats_three_floors_with_core_and_site(self):
        b, ps = plans(self.dir)
        self.assertEqual(len(ps), 3)
        self.assertEqual(b["site"]["plot_mm"], [24384, 33528])           # plot_ft reached the bundle: the site is drawn round the block
        for p in ps:
            flats = {r.split("_")[0] for r in p.rooms if "_" in r}
            self.assertEqual(flats, {"A1", "A2", "B1", "B2"})
            self.assertTrue({"STAIR", "LOB"} <= set(p.rooms))
            g = p.graph()                                               # the lobby reaches every room: no flat is cut off
            seen, todo = set(), ["LOB"]
            while todo:
                u = todo.pop()
                if u not in seen:
                    seen.add(u)
                    todo += list(g[u])
            self.assertEqual(seen, set(p.rooms))
            for f in flats:                                              # each flat's front door is on the lobby
                self.assertTrue(any(d[1] == "LOB" and d[2].startswith(f + "_") for d in p.doors), f)
        self.assertTrue(any(d[1] == "OUT" for d in ps[0].doors) and not any(d[1] == "OUT" for d in ps[1].doors))  # entrance on the ground floor only
        self.assertEqual(self.r["report"]["kind"], "apartment")
        self.assertIsNotNone(self.r["profile_path"])

    def test_checks_name_their_rules_and_the_block_ones_pass(self):
        names = {c["check"]: c["pass"] for c in self.r["checks"]}
        for key in ("MBBL Table 5.1", "MBBL 5.4.3", "MBBL cl. 1, 5.1", "ground coverage"):
            hit = [n for n in names if key in n]
            self.assertTrue(hit and all(names[n] for n in hit), key)
        self.assertTrue(any(n.startswith("flat A1: the planner's checks") for n in names))   # per-flat QA is reported, pass or fail

    def test_lift_from_ten_metres(self):
        low = planner.from_brief(dict(APT, floors=2), tempfile.mkdtemp())
        self.assertFalse(low["report"]["lift"])
        high = planner.from_brief(dict(APT, floors=4, plot_ft=[80, 120]), tempfile.mkdtemp())
        self.assertTrue(high["report"]["lift"])
        _, ps = plans(high["folder"])
        self.assertTrue({"LIFT", "POCKET"} <= set(ps[0].rooms))

    def test_a_plot_too_small_is_refused_naming_the_rule_and_the_size_needed(self):
        with self.assertRaisesRegex(ValueError, r"do not fit.*3 m front, 1\.5 m rear and 1 m side.*plot of about .* ft.*40 x 60 ft") as cm:
            planner.from_brief(dict(APT, plot_ft=[40, 60]), tempfile.mkdtemp())
        self.assertIn("MBBL", str(cm.exception))

    def test_more_than_four_storeys_is_refused_as_high_rise(self):
        with self.assertRaisesRegex(ValueError, "high-rise"):
            planner.from_brief(dict(APT, floors=5), tempfile.mkdtemp())

    def test_the_site_step_builds_with_a_plot(self):
        """The root cause of the Apartment Generator failure: site.plan was missing, so a plot_ft brief failed in the build."""
        r = planner.from_brief({"bhk": 2, "carpet_sqft": 1400, "floors": 1, "facing": "S", "plot_ft": [40, 60], "rooms": [], "must_have": [], "avoid": []},
                               tempfile.mkdtemp())
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            out = cad_house.build(json.load(f1), json.load(f2))
        self.assertIn("Site", [o["name"] for o in out["operations"]])
        self.assertTrue(out["report"]["site"]["checks"])


class Commercial(unittest.TestCase):
    def test_restaurant_has_its_zones_and_passes_every_check(self):
        d = tempfile.mkdtemp()
        r = planner.from_brief(com("restaurant", covers=40, carpet_sqft=1800), d)
        _, (p,) = plans(d)
        for room in ("ENT", "HOST", "BAR", "DIN", "GEN", "LAD", "ACC", "STAFF", "STF", "WASH", "HOT", "COLD", "STORE", "SVC"):
            self.assertIn(room, p.rooms)
        failing = [c["check"] for c in r["checks"] if not c["pass"]]
        self.assertEqual(failing, [])
        self.assertGreaterEqual(len(r["checks"]), 15)
        self.assertGreaterEqual(sum(1 for f in p.furniture if f[0] == "dining table") * 4, 40)       # covers placed
        self.assertGreaterEqual(len([d_ for d_ in p.doors if d_[1] == "OUT"]), 2)                    # guest door, service entry, fire exit
        text = " ".join(c["check"] for c in r["checks"])
        for cite in ("CEILING_DINING_REFERENCES", "FSSAI", "NBC 2016 Part 9", "NBC 2016 Part 3", "MBBL 5.4.5"):
            self.assertIn(cite, text)

    def test_restaurant_area_too_small_is_refused(self):
        with self.assertRaisesRegex(ValueError, r"120 covers does not fit .* m2.*1\.2 to 1\.8 m2 a cover"):
            planner.from_brief(com("restaurant", covers=120, carpet_sqft=900), tempfile.mkdtemp())

    def test_cafe_office_shop(self):
        for kind, kw in (("cafe", {"covers": 24}), ("office", {"staff": 25}), ("shop", {"staff": 2, "carpet_sqft": 800})):
            r = planner.from_brief(com(kind, **kw), tempfile.mkdtemp())
            self.assertEqual([c["check"] for c in r["checks"] if not c["pass"]], [], kind)

    def test_office_rooms(self):
        d = tempfile.mkdtemp()
        planner.from_brief(com("office", staff=25), d)
        _, (p,) = plans(d)
        for room in ("OPEN", "CAB1", "MEET", "PANTRY", "GEN", "LAD", "ACC", "ENT"):
            self.assertIn(room, p.rooms)

    def test_office_builds(self):  # regression: the wall hatch split never ended on this plan (house.build timed out)
        r = planner.from_brief(com("office", staff=25), tempfile.mkdtemp())
        with open(r["dump_path"], encoding="utf-8") as f1, open(r["profile_path"], encoding="utf-8") as f2:
            out = cad_house.build(json.load(f1), json.load(f2))
        self.assertGreater(len(out["operations"]), 100)

    def test_split_t_junctions_ends_on_slivers(self):
        tris = [[(0.0, 0.0), (1000.0, 0.0), (500.0, 0.02)], [(500.0, 0.01), (1000.0, 0.0), (1000.0, 500.0)]]
        self.assertTrue(cad_house._split_t_junctions(tris))

    def test_unknown_type_and_tiny_shop_are_refused(self):
        with self.assertRaisesRegex(ValueError, "clinic"):
            planner.from_brief(com("clinic", seats=3), tempfile.mkdtemp())
        with self.assertRaisesRegex(ValueError, "too small"):
            planner.from_brief(com("shop", staff=1, carpet_sqft=200), tempfile.mkdtemp())


if __name__ == "__main__":
    unittest.main()
