"""CI-001 Phase 1: the measure that reproduces the owner's "totally wrong" judgement on the current solver. These are
the baseline failures the rebuilt planner must remove (docs/CI001_ROOT_CAUSES.md)."""

import tempfile
import unittest

from architect_engine import layout_solver as S
from architect_engine import plan_edit as E
from architect_engine import plan_quality as Q
from architect_engine.rect_plan import Plan

from tests.test_layout_solver import BRIEFS


def drafted(brief):
    d = tempfile.mkdtemp()
    S.from_brief(brief, d)
    return Plan.from_dict(E.load(d)["floors"][0]["plan"])


class Baseline(unittest.TestCase):
    def test_the_current_solver_reproduces_the_reported_failures(self):
        m = Q.measure(drafted(BRIEFS["1bhk"]), BRIEFS["1bhk"])
        self.assertGreater(m["carpet_ratio"], 1.5)  # +96 %: the plan is twice the brief
        bed = next(r for r in m["rooms"] if r["type"] == "bedroom")
        self.assertGreater(bed["ratio"], 2.0)  # 3.4 x 9.1 m: stretched to the footprint depth (G1)
        self.assertTrue(any(f["issue"] == "proportion" for f in m["findings"]))

    def test_the_measure_names_its_source_and_judges_known_room_types(self):
        m = Q.measure(drafted(BRIEFS["2bhk"]), BRIEFS["2bhk"])
        self.assertIn("825 builder unit plans", m["source"])
        judged = [r for r in m["rooms"] if "median" in r]
        self.assertTrue(any(r["type"] == "bedroom" for r in judged))
        self.assertTrue(all(r["ratio"] >= 1 for r in m["rooms"] if r["ratio"]))


if __name__ == "__main__":
    unittest.main()
