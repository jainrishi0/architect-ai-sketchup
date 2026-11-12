"""Presentation sheets: the reflected ceiling plan and the interior elevation board."""

import unittest

from architect_engine import plan_edit as E
from architect_engine import planner as N
from architect_engine import programme as P
from architect_engine import sheets as SH

from tests.test_layout_solver import BRIEFS


class Sheets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = N.alternatives(P.from_brief(BRIEFS["2bhk"]))[0][1]

    def test_ceiling_plan_has_coves_lights_and_a_legend(self):
        svg = E.svg([self.p], ["2BHK"], mode="rcp")
        for word in ("REFLECTED CEILING PLAN", "CEILING LEGEND", "LED cove strip", "KEY PLAN", "REVISIONS", "FCL"):
            self.assertIn(word, svg)
        self.assertGreater(svg.count('r="2.2"'), 10)  # downlights

    def test_elevation_board_has_levels_dimensions_callouts_and_legend(self):
        svg = SH.elevation_sheet(self.p, "BRM", "2BHK")
        for word in ("FFL +0.000", "AFFL +2.750", "FLUTED WOOD VENEER PANEL", "UPHOLSTERED HEADBOARD", "FINISH MATERIAL LEGEND",
                     "BED HEAD WALL"):
            self.assertIn(word, svg)

    def test_the_tv_is_never_on_a_glazed_wall(self):
        tv = next(f for f in self.p.furniture if f[0] == "tv unit")
        side = "S" if tv[5] == 0 else "N" if tv[5] == 180 else "W" if tv[5] == 90 else "E"
        self.assertNotIn(side, N._glazed_sides(self.p, "LIV"))


if __name__ == "__main__":
    unittest.main()
