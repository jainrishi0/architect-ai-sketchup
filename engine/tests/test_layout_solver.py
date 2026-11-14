"""AI4c: brief -> room programme -> drafted plan (layout_solver), checked by rect_plan's planning checks."""

import json
import os
import tempfile
import unittest

from architect_engine import layout_solver as S, programme
from architect_engine.rect_plan import Plan

PREMIUM = {"bhk": 3, "carpet_sqft": 3000, "floors": 1, "rooms": [{"type": "theatre", "count": 1}],
           "must_have": ["island kitchen", "walk-in wardrobes", "staff room", "pooja"], "avoid": [], "unclear": [],
           "concept": "art_deco_neoclassical"}
BRIEFS = {
    "1bhk": {"bhk": 1, "carpet_sqft": 650, "rooms": [], "must_have": [], "avoid": [], "unclear": []},
    "2bhk": {"bhk": 2, "carpet_sqft": 1100, "rooms": [], "must_have": [], "avoid": [], "unclear": []},
    "2bhk walk-in": {"bhk": 2, "carpet_sqft": 1400, "rooms": [], "must_have": ["walk-in wardrobe"], "avoid": [], "unclear": []},
    "3bhk": {"bhk": 3, "carpet_sqft": 1800, "rooms": [], "must_have": ["pooja"], "avoid": [], "unclear": []},
    "3bhk study": {"bhk": 3, "carpet_sqft": 2400, "rooms": [{"type": "study", "count": 1}], "must_have": ["walk-in", "staff room"], "avoid": [], "unclear": []},
    "3bhk premium": PREMIUM,
    "4bhk": {"bhk": 4, "carpet_sqft": 4000, "rooms": [{"type": "theatre", "count": 1}, {"type": "study", "count": 1}],
             "must_have": ["island", "walk-in", "staff", "pooja"], "avoid": [], "unclear": []},
    "4bhk large": {"bhk": 4, "carpet_sqft": 5500, "rooms": [{"type": "theatre", "count": 1}], "must_have": ["island", "walk-in", "staff", "pooja", "pantry"],
                   "avoid": [], "unclear": []},
}


class Solver(unittest.TestCase):
    def test_every_brief_drafts_a_plan_that_passes_its_checks(self):
        for name, brief in BRIEFS.items():
            with self.subTest(name):
                r = S.solve(programme.from_brief(brief))
                self.assertEqual(Plan.failing(r["checks"]), [])  # the hard rules; an advisory miss (rect_plan.ADVISORY) is reported, not a failure
                self.assertEqual(r["report"]["not_placed"], [])

    def test_the_premium_plan_keeps_the_owners_rules(self):
        r = S.solve(programme.from_brief(PREMIUM))
        p = r["plan"]
        self.assertEqual([d for d in p.doors if "FOY" in d[1:3] and d[1] != "OUT"], [])  # nothing opens off the foyer
        self.assertEqual(p.rect("BRM")[1], 0)  # the master suite on the south (prime) facade
        self.assertEqual(p.rect("LIV")[1], 0)
        self.assertEqual(p.rect("FOY")[3], p.D)  # the entrance on the north
        for k in ("M", "2", "3"):  # corridor -> dressing -> bedroom, dressing -> bath
            g = p.graph()
            self.assertIn(f"DR{k}", g["COR"])
            self.assertEqual(g[f"BR{k}"], {f"DR{k}"})
            self.assertEqual(g[f"BA{k}"], {f"DR{k}"})
        self.assertLess(r["report"]["carpet_m2"], 1.1 * r["report"]["target_carpet_m2"])
        self.assertTrue(any(f[0] == "island" for f in p.furniture))

    def test_a_small_home_reports_that_it_outgrows_its_area(self):
        r = S.solve(programme.from_brief(BRIEFS["1bhk"]))
        self.assertIn("compact", r["report"]["fit"])

    def test_from_brief_writes_the_build_input_and_the_concept(self):
        with tempfile.TemporaryDirectory() as d:
            out = S.from_brief(PREMIUM, d)
            with open(out["dump_path"], encoding="utf-8") as f:
                dump = json.load(f)
            self.assertTrue(any(i["tag"] == "furniture" for i in dump["inserts"]))
            self.assertTrue(os.path.isfile(out["profile_path"]))
            self.assertEqual(out["design"]["concept"], "art_deco_neoclassical")
            self.assertEqual(Plan.failing([(c["check"], c["pass"], c.get("detail")) for c in out["checks"]]), [])


if __name__ == "__main__":
    unittest.main()
