import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.drawing import build_sheets
from archcad.fire import check_fire, exit_door
from archcad.layout import generate_spec
from archcad.stairs import design

ROOT = Path(__file__).resolve().parents[1]
DUPLEX = json.loads((ROOT / "benchmark" / "brief-duplex.json").read_text(encoding="utf-8"))


class StairTests(unittest.TestCase):
    def test_risers_meet_nbc_and_comfort_rule(self):
        for h in (2850, 3000, 3150, 3300):
            st = design(h)
            self.assertLessEqual(st.riser, 190)
            self.assertAlmostEqual(st.riser * st.risers, h)
            self.assertGreaterEqual(st.tread, 250)
            self.assertTrue(600 <= 2 * st.riser + st.tread <= 645, (h, st))
            self.assertEqual(sum(st.flights), st.risers)


class DuplexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec, cls.report = generate_spec(DUPLEX)
        cls.levels = [load_building(lv) for lv in cls.spec["levels"]]

    def test_levels_share_footprint_and_stair_core(self):
        g, f = self.levels
        self.assertEqual(g.footprint, f.footprint)
        self.assertEqual(g.room("Stair").rect, f.room("Stair").rect)
        self.assertEqual([b.elevation for b in self.levels], [0, 3000])

    def test_stair_core_holds_the_designed_stair(self):
        st = design(self.levels[0].storey_height)
        r = self.levels[0].room("Stair").rect
        self.assertGreaterEqual(min(r.w, r.h), st.core_w)
        self.assertGreaterEqual(max(r.w, r.h), st.core_l)

    def test_only_the_ground_floor_has_an_entrance_and_upper_exit_is_the_stair(self):
        g, f = self.levels
        self.assertTrue(any(o.exterior and o.kind == "door" for o in g.openings))
        self.assertFalse(any(o.exterior and o.kind == "door" for o in f.openings))
        self.assertIn("Stair", {f.room(n).name for n in [exit_door(f).room]} | {r.name for r in f.rooms if r.occupancy == "stair"})
        for b in self.levels:
            fails = [x["rule"] for x in check_fire(b) if x["status"] == "fail"]
            self.assertEqual(fails, [])

    def test_sheet_set_has_one_set_per_level_plus_stair_detail(self):
        names = [s.name for s in build_sheets(self.spec)]
        self.assertIn("l0-floor-plan", names)
        self.assertIn("l1-floor-plan", names)
        self.assertEqual(names[-2:], ["stair-detail", "terrace-plan"])
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
