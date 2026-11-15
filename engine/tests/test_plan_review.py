"""CI-002: option review (rules cited, advisory checks, honest score), AI cross-check grounding and ranking, the smaller-plan fallback."""

import json
import os
import tempfile
import unittest

from architect_engine import plan_review as PR, planner, programme

BRIEF = {"bhk": 2, "carpet_sqft": 900, "floors": 1, "rooms": [], "must_have": [], "avoid": [], "unclear": []}
_cache = {}


def options(brief=BRIEF, facing="S"):
    k = json.dumps(brief, sort_keys=True) + facing
    if k not in _cache:
        prog = programme.from_brief(brief)
        _cache[k] = (prog, planner.options(prog, facing))
    return _cache[k]


class Review(unittest.TestCase):
    def test_every_code_check_cites_a_known_rule(self):
        prog, opts = options()
        rv = PR.review_option(opts[0], prog)
        self.assertTrue(rv["code"])
        ids = PR.known_ids()
        for c in rv["code"]:
            self.assertIn(c["id"], ids, c["name"])
        self.assertTrue(any(c["rules"] for c in rv["code"]))  # numeric rules from knowledge/rules.json ride along

    def test_advisory_checks_cover_the_brief_list(self):
        prog, opts = options()
        got = {a["id"] for a in PR.review_option(opts[0], prog)["advisory"]}
        for want in ("adv:kitchen-dining", "adv:bedroom-privacy", "adv:toilet-kitchen", "adv:wardrobe-wall", "adv:bed-window",
                     "adv:furniture-fit", "adv:circulation"):
            self.assertIn(want, got)

    def test_every_advisory_miss_carries_numbers_and_a_fix(self):
        prog, opts = options()
        for o in opts:
            for a in PR.review_option(o, prog)["advisory"]:
                if not a["ok"]:
                    self.assertTrue(a["detail"] and a["fix"] and a["why"], a)

    def test_score_follows_the_stated_formula(self):
        prog, opts = options()
        rv = PR.review_option(opts[0], prog)
        want = max(0.0, round(10 - 2 * len(rv["code_failed"]) - 0.5 * rv["advisory_unexplained"], 1))
        self.assertEqual(rv["score"], want)

    def test_a_failed_code_check_costs_two_points(self):
        prog, opts = options()
        o = dict(opts[0])
        p = o["plan"].copy()
        p.windows = []  # no daylight anywhere: a code check fails
        o["plan"], o["floors"] = p, None
        rv = PR.review_option(o, prog)
        self.assertTrue(any(c["id"] == "plan:daylight" for c in rv["code_failed"]))
        self.assertLessEqual(rv["score"], 8.0)

    def test_plot_fit_fails_a_footprint_larger_than_the_buildable_box(self):
        prog, opts = options()
        small = dict(prog, buildable_mm=[3000, 3000])
        self.assertFalse(PR.plot_fit(opts[0], small)["ok"])
        self.assertIsNone(PR.plot_fit(opts[0], dict(prog, buildable_mm=None)))
        rv = PR.review_option(opts[0], small)
        self.assertTrue(any(c["id"] == "plan:plot-fit" for c in rv["code_failed"]))

    def test_vastu_is_advice_and_never_scored(self):
        prog, opts = options()
        a = PR.review_option(opts[0], prog)
        self.assertTrue(a["vastu"])
        self.assertNotIn("vastu", a["headline"].lower())


class Cross(unittest.TestCase):
    def fake(self, score, rule="bedroom.width_min", cited=True):
        seen = []

        def asker(req):
            seen.append(req)
            return {"reviews": [{"reviewer": "Local AI (x)", "model": "x", "score": score, "approve": False, "error": None,
                                 "findings": ([{"severity": "medium", "where": "Bedroom", "problem": "narrow", "fix": "widen", "rule": rule},
                                              {"severity": "low", "where": "Kitchen", "problem": "feels dark", "fix": "lighter finish", "rule": ""},
                                              {"severity": "low", "where": "Hall", "problem": "invented", "fix": "x", "rule": "made.up"}] if cited else [])}],
                    "asked": 1, "answered": 1, "approved": False}
        return asker, seen

    def test_facts_hold_the_rules_and_no_personal_data(self):
        prog, opts = options()
        rv = PR.review_option(opts[0], prog)
        facts = PR.facts_for(opts[0], prog, rv, BRIEF)
        self.assertIn("RULES", facts)
        self.assertIn("bedroom.width_min: Least width of a bedroom = 3050 mm", facts)
        self.assertIn("circulation.share", facts)
        self.assertIn("[plan:daylight]", facts)
        self.assertNotIn("RISHI", facts.upper())
        self.assertNotIn(":\\", facts)

    def test_findings_without_a_known_rule_are_marked_advisory(self):
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]
        asker, seen = self.fake(7.0)
        cc = PR.ai_cross_check(opts, revs, prog, BRIEF, asker)
        self.assertEqual(len(seen), len(opts))  # every option is asked
        f = cc["per_option"][0]["findings"]
        self.assertFalse(f[0]["advisory"])
        self.assertIn("3050", f[0]["basis"])
        self.assertTrue(f[1]["advisory"] and f[2]["advisory"])
        self.assertEqual(f[2]["rule"], "")  # a rule id that does not exist is not a citation

    def test_a_finding_the_plans_own_passing_check_contradicts_is_not_counted(self):
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]
        asker, _ = self.fake(5.0, rule="room.width_min")  # tied to the room-size check, which passes
        cc = PR.ai_cross_check(opts, revs, prog, BRIEF, asker)
        f = cc["per_option"][0]["findings"][0]
        self.assertTrue(f["advisory"] and f["contradicted"])
        self.assertEqual(cc["per_option"][0]["rule_findings"], 0)
        self.assertEqual(cc["per_option"][0]["effective"], 10.0)

    def test_the_ai_can_only_lower_the_combined_score_and_only_by_cited_findings(self):
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]
        cited, _ = self.fake(2.0)
        clean, _ = self.fake(2.0, cited=False)  # a low raw score with no finding at all moves nothing
        lo = PR.rank(opts, revs, PR.ai_cross_check(opts, revs, prog, BRIEF, cited))
        hi = PR.rank(opts, revs, PR.ai_cross_check(opts, revs, prog, BRIEF, clean))
        for r in lo:
            self.assertLessEqual(r["combined"], r["rule_score"])
            self.assertEqual(r["ai_effective"], 9.0)  # one rule-cited medium finding; the other two are advisory
        self.assertTrue(any(r["combined"] < r["rule_score"] for r in lo if r["rule_score"] > 9))
        for r in hi:
            self.assertEqual(r["combined"], r["rule_score"])

    def test_options_are_asked_concurrently_with_one_local_model_and_a_time_budget(self):
        import time
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]
        seen = []

        def slow(req):
            seen.append(req.get("one_local"))
            time.sleep(5)
            return {"reviews": [], "asked": 0}
        old = PR.AI_BUDGET_S
        PR.AI_BUDGET_S = 0.5
        try:
            t = time.time()
            cc = PR.ai_cross_check(opts, revs, prog, BRIEF, slow)
            self.assertLess(time.time() - t, 3)
        finally:
            PR.AI_BUDGET_S = old
        self.assertTrue(all(s_ is True for s_ in seen))
        self.assertEqual(cc["answered"], 0)
        self.assertTrue(all(x["skipped"] == "AI check skipped (time)" for x in cc["per_option"]))
        self.assertIn("AI check skipped (time)", " ".join(PR.rank(opts, revs, cc)[0]["why"]))

    def test_a_failed_reviewer_is_reported_not_approved(self):
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]

        def boom(req):
            raise RuntimeError("Ollama is not running")
        cc = PR.ai_cross_check(opts, revs, prog, BRIEF, boom)
        self.assertEqual(cc["answered"], 0)
        self.assertIn("Ollama", cc["per_option"][0]["error"])
        order = PR.rank(opts, revs, cc)
        self.assertTrue(all("not cross-checked" in " ".join(r["why"]) for r in order))

    def test_ranking_orders_by_combined_then_fewer_advisory_misses(self):
        prog, opts = options()
        revs = [PR.review_option(o, prog) for o in opts]
        order = PR.rank(opts, revs, {"per_option": [None] * len(opts)})
        keys = [(-r["combined"], r["advisory_missed"]) for r in order]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual([r["rank"] for r in order], list(range(1, len(order) + 1)))
        self.assertTrue(all(r["why"] for r in order))

    def test_review_ai_keeps_the_rule_a_reviewer_cites(self):
        ra = PR._review_module()
        self.assertIsNotNone(ra)
        c = ra.clean({"score": 8, "approve": True, "findings": [{"severity": "low", "problem": "x", "fix": "y", "rule": "room.width_min"}]})
        self.assertEqual(c["findings"][0]["rule"], "room.width_min")


class Fallback(unittest.TestCase):
    def test_a_plot_that_cannot_hold_the_brief_offers_the_largest_that_fits(self):
        b = dict(BRIEF, bhk=8, carpet_sqft=4000, plot_ft=[30, 40])
        c = PR.fit_candidates(b)
        self.assertTrue(c)
        self.assertLess(c[0][1], 8)
        self.assertEqual([k for _, k in c], sorted((k for _, k in c), reverse=True))  # largest first
        self.assertEqual(len({json.dumps(x, sort_keys=True) for x, _ in c}), len(c))  # no candidate twice
        self.assertIn("largest that fits", PR._reason(b, *c[0]))

    def test_a_one_floor_brief_that_does_not_fit_is_offered_on_two_floors(self):
        b = dict(BRIEF, bhk=3, carpet_sqft=1800, plot_ft=[30, 40])
        x, k = PR.fit_candidates(b)[0]
        self.assertEqual((k, x["floors"]), (3, 2))
        self.assertLess(x["carpet_sqft"], 1800)  # lowered to what the box holds, and said so
        self.assertIn("lowered from 1800", PR._reason(b, x, k))

    def test_a_brief_that_fits_is_offered_as_asked(self):
        b = dict(BRIEF, bhk=2, carpet_sqft=1100, plot_ft=[40, 60])
        c = PR.fit_candidates(b)
        self.assertEqual(c[0][1], 2)
        self.assertEqual(c[0][0]["carpet_sqft"], 1100)
        self.assertEqual(c[0][0]["floors"], 1)

    def test_a_plot_too_small_for_any_flat_refuses_with_the_number(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError) as e:
                PR.draft(dict(BRIEF, bhk=2, plot_ft=[8, 10]), d, ai=False)
        self.assertIn("m2", str(e.exception))
        self.assertIn("buildable box", str(e.exception))


class Draft(unittest.TestCase):
    def test_draft_attaches_a_review_to_every_option_and_writes_review_json(self):
        with tempfile.TemporaryDirectory() as d:
            r = PR.draft(BRIEF, d, ai=False)
            self.assertTrue(r["options"])
            for o in r["options"]:
                self.assertIn("rank", o["review"])
                self.assertTrue(o["review"]["why"])
            self.assertEqual(r["options"][0]["review"]["rank"], 1)
            self.assertTrue(os.path.isfile(os.path.join(d, "review.json")))
            self.assertEqual(r["recommended"], r["options"][0]["key"])

    def test_the_ai_plan_job_runs_the_review(self):
        from architect_engine import server

        class Job:
            def __init__(self):
                self.said = []

            def report(self, progress, message=""):
                float(progress)
                self.said.append(message)
        job = Job()
        with tempfile.TemporaryDirectory() as d:
            r = server.KINDS["ai.plan"]({"brief": BRIEF, "out_dir": d, "review": False}, job)
            self.assertIn("review", r)
            self.assertEqual(r["options"][0]["review"]["rank"], 1)
            self.assertTrue(job.said)

    def test_draft_reports_progress_in_the_jobs_own_form(self):
        calls = []

        def report(progress, message=""):  # Job.report's signature: a float first
            calls.append((float(progress), str(message)))
        with tempfile.TemporaryDirectory() as d:
            PR.draft(BRIEF, d, ai=False, report=report)
        self.assertTrue(calls)
        self.assertTrue(all(0 <= p <= 1 and m for p, m in calls))


class Compact(unittest.TestCase):
    def test_a_narrow_front_plot_gets_a_compact_plan_that_fits_and_passes(self):
        prog = programme.from_brief(dict(BRIEF, bhk=1, carpet_sqft=500, plot_ft=[30, 50]))
        opts = PR.compact_options(prog, "S")
        self.assertTrue(opts)
        best = min(opts, key=lambda o: len(PR.review_option(o, prog)["code_failed"]))
        rv = PR.review_option(best, prog)
        self.assertEqual(rv["code_failed"], [], rv["code_failed"])
        self.assertTrue(PR.plot_fit(best, prog)["ok"])
        self.assertTrue(best["assess"]["compact"])

    def test_the_narrow_arrangement_and_compact_limits_stay_off_by_default(self):
        self.assertFalse(planner.NARROW)
        self.assertIs(planner.LIM, planner.LIM_OFFICE)
        prog = programme.from_brief(dict(BRIEF, bhk=1, carpet_sqft=500, plot_ft=[30, 50]))
        PR.compact_options(prog, "S")
        self.assertFalse(planner.NARROW)  # restored after a compact draft
        self.assertIs(planner.LIM, planner.LIM_OFFICE)
        self.assertIsNone(planner.PICK_FILTER)


if __name__ == "__main__":
    unittest.main()
