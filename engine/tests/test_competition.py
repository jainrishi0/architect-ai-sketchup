"""The design competition (directive v2, Parts 9-12) on a real 2BHK programme: proposals, critique, jury, synthesis."""

import copy
import unittest

from architect_engine import competition as C
from architect_engine import planner as N
from architect_engine import programme as P

FIELDS = ("issue", "affects", "reason", "severity", "constraint", "improvement", "verify")


class CompetitionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prog = P.from_brief({"bhk": 2, "carpet_sqft": 1000, "floors": 1})
        cls.res = C.run(cls.prog, per=3)
        cls.pool = C._pool(cls.prog, 3)

    def test_studios_are_real_different_plans(self):
        st = self.res["studios"]
        self.assertGreaterEqual(len(st), 2)
        self.assertEqual(len({s["id"] for s in st}), len(st))
        for s in st:
            self.assertGreater(s["measured"]["carpet_m2"], 0)
            self.assertTrue(s["versions"])

    def test_every_criticism_is_complete_and_answered(self):
        crit = [c for r in self.res["rounds"] for c in r["critique"]]
        self.assertTrue(crit)
        for c in crit:
            for f in FIELDS:
                self.assertTrue(c[f], (f, c))
            self.assertNotEqual(c["by"], c["to"])
            self.assertIn(c["response"], ("accepted", "defended"))
            self.assertTrue(c["response_reason"])
            self.assertNotEqual(c["reason"], c["response_reason"])  # the criticism's own reason is kept

    def test_jury_has_fifteen_critics_with_reasons_and_honest_weights(self):
        for s in self.res["studios"]:
            j = s["jury"]
            self.assertEqual(len(j["critics"]), 15)
            self.assertTrue(all(c["reason"] for c in j["critics"]))
            self.assertEqual(j["coverage_pct"], 70)  # aesthetics and originality (30) cannot be scored from a plan
            self.assertIn("aesthetics", j["not_scored"])  # never scored from a plan alone
            self.assertTrue(0 <= j["score"] <= 10)
        self.assertTrue(any("needs renders" in x for x in self.res["not_scored"]))

    def test_final_is_the_best_proposal_that_passes_the_gates(self):
        rk = self.res["jury"]["ranking"]
        ok = [r for r in rk if r["passes_gates"]]
        self.assertEqual([r["score"] for r in ok], sorted((r["score"] for r in ok), reverse=True))
        f = self.res["final"]
        if self.res["synthesis"]["adopted"]:
            self.assertEqual(f["source"], "synthesis")
        else:
            self.assertEqual(f["studio"], ok[0]["studio"])
        self.assertIn("Jury ranking", C.report_md(self.res))

    def test_a_failed_gate_rejects_whatever_the_score(self):
        ev = C._evaluate(self.prog, *self.pool[0])
        bad = copy.copy(ev)
        bad["review"] = dict(ev["review"], code_failed=[{"name": "x", "detail": "", "id": "t"}])
        j = C.judge(bad)
        self.assertFalse(j["passes_gates"])
        self.assertFalse(j["gates"]["compliance: every code check passes"])

    def test_synthesis_draws_the_winners_zoning_at_the_others_proportion(self):
        a, b = self.pool[0], self.pool[-1]
        win = {"id": "A", "arrangement": a[0]["arrangement"], "ev": C._evaluate(self.prog, *a)}
        oth = {"id": "B", "arrangement": b[0]["arrangement"], "ev": C._evaluate(self.prog, *b)}
        ev, what = C._synthesise(self.prog, win, oth, None)
        self.assertIn("zoning", what)
        self.assertEqual(sorted(ev["plan"].rooms), sorted(win["ev"]["plan"].rooms))
        self.assertAlmostEqual(ev["plan"].W / ev["plan"].D, b[1].W / b[1].D, delta=0.15)
        self.assertEqual(len(C.judge(ev)["critics"]), 15)

    def test_rebuttal_defends_only_inside_the_gate(self):
        c = {"kind": "compare", "metric": "circulation", "value": 12.0}
        self.assertEqual(C._rebut(c)["response"], "defended")
        self.assertEqual(C._rebut(dict(c, value=19.0))["response"], "accepted")
        self.assertEqual(C._rebut({"kind": "compare", "metric": "span", "value": 5600})["response"], "accepted")
        self.assertEqual(C._rebut({"kind": "rule"})["response"], "accepted")

    def test_revision_takes_an_own_variant_with_fewer_open_points(self):
        evs = [(t, C._evaluate(self.prog, *t)) for t in self.pool]
        same = [x for x in evs if x[0][0]["arrangement"] == evs[0][0][0]["arrangement"]]
        st = lambda sid, ev: {"id": sid, "arrangement": ev["rep"]["arrangement"], "versions": [{}], "ev": ev}
        reviewer = st("R", evs[-1][1])
        pts = sorted(same, key=lambda x: C._open_points(st("S", x[1]), [reviewer]))
        if C._open_points(st("S", pts[0][1]), [reviewer]) == C._open_points(st("S", pts[-1][1]), [reviewer]):
            self.skipTest("this programme's variants carry equal open points")
        worse = st("S", pts[-1][1])
        spare = [pts[0][0]]
        msg = C._revise(worse, [reviewer], [], self.prog, spare, {})
        self.assertTrue(msg.startswith("revised"), msg)
        self.assertEqual(len(worse["versions"]), 2)
        self.assertEqual(spare, [])
        keep = st("S", pts[0][1])
        self.assertFalse(C._revise(keep, [reviewer], [], self.prog, [pts[-1][0]], {}).startswith("revised"))

    def test_synthesis_is_adopted_only_when_it_wins_and_rejection_of_all_is_reported(self):
        real_s, real_j = C._synthesise, C.judge

        def synth(prog, win, other, w):
            return dict(other["ev"], synth=True), "test combination"

        def judge(ev, w=None):
            j = real_j(ev, w)
            return dict(j, score=j["score"] + 5) if ev.get("synth") else j
        C._synthesise, C.judge = synth, judge
        try:
            res = C.run(self.prog, per=3, rounds=1)
        finally:
            C._synthesise, C.judge = real_s, real_j
        self.assertTrue(res["synthesis"]["tried"], res["synthesis"])
        self.assertTrue(res["synthesis"]["adopted"])
        self.assertEqual(res["final"]["source"], "synthesis")
        C.judge = lambda ev, w=None: dict(real_j(ev, w), passes_gates=False)
        try:
            res = C.run(self.prog, per=3, rounds=1)
        finally:
            C.judge = real_j
        self.assertTrue(res["jury"]["rejected_all"])
        self.assertIsNone(res["final"])
        self.assertIn("rejected every proposal", C.report_md(res))

    def test_a_synthesis_that_cannot_be_drawn_is_recorded_not_raised(self):
        a, b = self.pool[0], self.pool[-1]
        win = {"id": "A", "arrangement": a[0]["arrangement"], "ev": C._evaluate(self.prog, *a)}
        oth = {"id": "B", "arrangement": b[0]["arrangement"], "ev": C._evaluate(self.prog, *b)}
        old = C.N.draw

        def bad(*a, **k):
            raise C.N.Refuse("no room for a door")
        C.N.draw = bad
        try:
            ev, what = C._synthesise(self.prog, win, oth, None)
        finally:
            C.N.draw = old
        self.assertIsNone(ev)
        self.assertIn("cannot be drawn", what)

    def test_revision_never_copies_another_studio(self):
        t = self.pool[0]
        ev = C._evaluate(self.prog, *t)
        me = {"id": "S", "arrangement": ev["rep"]["arrangement"], "versions": [{}], "ev": C._evaluate(self.prog, *self.pool[-1])}
        other = {"id": "O", "ev": ev}  # the spare variant is this other studio's plan
        msg = C._revise(me, [other], [other], self.prog, [t], {})
        self.assertFalse(msg.startswith("revised"), msg)

    def test_zero_weights_do_not_crash(self):
        j = C.judge(C._evaluate(self.prog, *self.pool[0]), {k: 0 for k in C.DEFAULT_WEIGHTS})
        self.assertEqual((j["score"], j["coverage_pct"]), (0.0, 0))

    def test_no_plan_means_a_clear_refusal(self):
        old = C.N.alternatives
        C.N.alternatives = lambda prog, per=None: []
        try:
            with self.assertRaises(N.Unsupported):
                C.run(self.prog)
        finally:
            C.N.alternatives = old


if __name__ == "__main__":
    unittest.main()
