"""Small plots (30 x 40, 25 x 40, 20 x 30 ft): one set of margins for the planner, the site and the plan edit; an honest refusal when no
drawn plan can stand on the plot; a reason that does not say the arithmetic fails when the drawing did."""

import re
import unittest
from types import SimpleNamespace
from unittest import mock

from architect_engine import layout_solver as S
from architect_engine import plan_edit, plan_review as PR, plot_site, programme

FT = 304.8
BRIEF = {"bhk": 2, "carpet_sqft": 1100, "floors": 1, "rooms": [], "must_have": [], "avoid": [], "unclear": []}


class Margins(unittest.TestCase):
    def test_a_plot_under_120_m2_takes_the_small_plot_margins_and_a_larger_one_the_usual(self):
        self.assertEqual(programme.margins(30 * FT, 40 * FT), (1500, 1000, 600, True))
        self.assertEqual(programme.margins(20 * FT, 30 * FT), (1500, 1000, 600, True))
        self.assertEqual(programme.margins(40 * FT, 60 * FT), (3000, 1500, 1000, False))

    def test_the_programme_reads_them_and_says_so(self):
        p = programme.from_brief(dict(BRIEF, plot_ft=[30, 40]))
        self.assertEqual(p["buildable_mm"], [round(30 * FT - 1200), round(40 * FT - 2500)])
        self.assertTrue(any("small-plot margins" in w and "0.6 m side" in w for w in p["warnings"]), p["warnings"])
        big = programme.from_brief(dict(BRIEF, plot_ft=[40, 60]))
        self.assertEqual(big["buildable_mm"], [round(40 * FT - 2000), round(60 * FT - 4500)])


class Site(unittest.TestCase):
    def test_a_house_in_a_30_x_40_ft_buildable_box_stands_inside_its_plot(self):
        plot = [round(30 * FT), round(40 * FT)]
        bu = programme.from_brief(dict(BRIEF, plot_ft=[30, 40]))["buildable_mm"]
        house = (600, 1500, 600 + bu[0], 1500 + bu[1])  # the outer faces, 1.5 m from the road
        st = plot_site.plan(plot, house)
        got = {c["id"]: c for c in st["checks"]}
        self.assertTrue(got["site.inside"]["pass"], got["site.inside"])
        self.assertEqual(got["site.inside"]["value"][1], 1500)
        self.assertTrue(got["site.coverage"]["pass"], got["site.coverage"])
        self.assertIn("small-plot", got["site.inside"]["note"])
        self.assertEqual(st["plot"][1], house[1] - 1500)  # the road edge is the front margin before the house, as the planner drew it

    def test_a_house_too_wide_for_its_small_plot_fails_the_site_check(self):
        plot = [round(30 * FT), round(40 * FT)]
        st = plot_site.plan(plot, (300, 1500, plot[0] - 300, 10000))
        self.assertFalse({c["id"]: c for c in st["checks"]}["site.inside"]["pass"])

    def test_the_plan_edit_refuses_on_the_same_margins(self):
        plot = [round(30 * FT), round(40 * FT)]
        plan_edit.op_site({}, plot, SimpleNamespace(W=7000, D=9000))  # 7.0 + 0.5 outer + 2 x 0.6 m <= 9.14 m: held
        with self.assertRaises(Exception) as e:
            plan_edit.op_site({}, plot, SimpleNamespace(W=8200, D=9000))
        self.assertIn("setbacks", str(e.exception))


class Refusal(unittest.TestCase):
    PLOT_FIT = {"id": "plan:plot-fit", "name": "the footprint fits the plot's buildable box", "ok": False,
                "detail": "footprint 14.6 x 11.2 m (outer faces) in a buildable box of 7.9 x 9.7 m"}

    def fake(self, detail):
        bad = dict(self.PLOT_FIT, detail=detail)
        return {"options": [{"review": {"code_failed": [bad]}, "folder": "x"}], "folder": "x"}

    def test_plans_far_over_the_plot_are_refused_with_the_numbers_not_offered(self):
        b = dict(BRIEF, plot_ft=[30, 40])
        with mock.patch.object(S, "from_brief", side_effect=lambda *a, **k: self.fake(self.PLOT_FIT["detail"])):
            with self.assertRaises(ValueError) as e:
                PR.draft(b, "unused", ai=False)
        msg = str(e.exception)
        self.assertIn("no plan that fits this plot", msg)
        self.assertRegex(msg, r"7\.9 x 9\.7 m")
        self.assertIn("m2", msg)

    def test_the_reason_does_not_blame_the_arithmetic_when_the_rooms_fit_on_paper(self):
        b = dict(BRIEF, plot_ft=[30, 40])
        text = PR._reason(b, dict(b, bhk=1, floors=2), 1)
        self.assertIn("could not draw", text)
        self.assertNotIn("holds less", text)
        small = PR._reason(dict(BRIEF, bhk=4, carpet_sqft=3000, plot_ft=[20, 30]), dict(BRIEF, bhk=1, floors=2, plot_ft=[20, 30]), 1)
        self.assertIn("holds less", small)

    def test_up_to_three_runs_are_spent(self):
        self.assertGreaterEqual(PR.MAX_RUNS, 3)


class Compact(unittest.TestCase):
    """The standard Indian small-plot 2BHK programme, used when the full one does not fit the buildable box."""

    def test_the_programme_has_one_attached_bath_one_common_bath_no_utility_and_no_wardrobe_alcoves(self):
        p = programme.from_brief(dict(BRIEF, plot_ft=[30, 40], carpet_sqft=600, compact=True))
        names = [r["name"] for r in p["rooms"]]
        self.assertIn("Common bath", names)
        self.assertIn("Master bedroom bath", names)
        self.assertNotIn("Bedroom 2 bath", names)
        self.assertNotIn("Utility", names)
        self.assertFalse([n for n in names if "dressing" in n])
        full = [r["name"] for r in programme.from_brief(dict(BRIEF, plot_ft=[30, 40], carpet_sqft=600))["rooms"]]
        self.assertIn("Utility", full)  # the full programme is untouched

    def test_the_compact_programme_is_tried_after_the_full_one_for_two_or_more_bedrooms_only(self):
        c = PR.fit_candidates(dict(BRIEF, carpet_sqft=800, plot_ft=[30, 40]))
        flags = [(k, x["floors"], bool(x.get("compact"))) for x, k in c]
        self.assertLess(flags.index((2, 1, False)), flags.index((2, 1, True)))
        self.assertFalse([1 for x, k in c if k == 1 and x.get("compact")])

    def test_a_2bhk_is_drawn_inside_a_30_x_40_ft_plot_and_passes_every_code_check(self):
        b = dict(BRIEF, plot_ft=[30, 40], carpet_sqft=640, compact=True, facing="S")
        prog = programme.from_brief(b)
        opts = PR.compact_options(prog, "S")
        self.assertTrue(opts)
        rv = PR.review_option(opts[0], prog, "S")
        self.assertEqual(rv["code_failed"], [])
        self.assertLessEqual(opts[0]["plan"].W + 450, prog["buildable_mm"][0] + PR.FIT_TOL)
        self.assertLessEqual(opts[0]["plan"].D + 450, prog["buildable_mm"][1] + PR.FIT_TOL)

    def test_the_reason_names_the_programme_used(self):
        b = dict(BRIEF, plot_ft=[30, 40])
        text = PR._reason(b, dict(b, compact=True), 2)
        self.assertIn("small-plot programme", text)
        self.assertIn("common bath", text)


if __name__ == "__main__":
    unittest.main()
