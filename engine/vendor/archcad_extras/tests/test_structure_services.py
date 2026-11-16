import unittest

from archcad.building import load_building
from archcad.describe import describe
from archcad.drawing import build_sheets
from archcad.layout import generate_spec
from archcad.mep import AC_ROOMS
from archcad.services import check_services, outdoor_units, stacks
from archcad.structure import _in_wall, frame

BRIEFS = ("2 bhk flat with utility", "3 bhk apartment", "3 bhk house on 40 by 60 feet plot",
          "4 bhk house on 50 by 70 feet plot with utility and store")


def plan(text):
    return generate_spec(describe(text, use_llm=False)[0])[0]


class FrameTests(unittest.TestCase):
    def test_columns_stand_in_walls_at_every_corner_and_spans_stay_under_6_m(self):
        for text in BRIEFS:
            with self.subTest(text):
                b = load_building(plan(text))
                f = frame(b)
                self.assertTrue(all(_in_wall(b, r.cx, r.cy) for _, r in f.columns))
                fails = [x["rule"] for x in f.findings if x["status"] == "fail" and "preferred" not in x["rule"]]
                self.assertEqual(fails, [])
                self.assertLessEqual(f.max_span, 6000)
                self.assertGreaterEqual(min(x for bm in f.beams for x in [bm["depth"]]), 300)

    def test_grid_sizes_and_beams_follow_indian_practice(self):
        for text in BRIEFS[2:]:
            with self.subTest(text):
                b = load_building(plan(text))
                for storeys in (1, 3, 4):
                    f = frame(b, storeys)
                    self.assertGreaterEqual(max(f.column_mm), 300)  # never 230x230
                    self.assertGreaterEqual(f.column_mm[0], 230)
                    if storeys == 4:
                        self.assertGreaterEqual(f.column_mm[0], 300)
                    self.assertTrue(all(_in_wall(b, r.cx, r.cy) for _, r in f.columns))
                    for bm in f.beams:
                        self.assertEqual(bm["width"], 230)
                        self.assertGreaterEqual(bm["depth"], 300 if storeys <= 2 else 380 if storeys == 3 else 450)
                        self.assertIn(bm["depth"] % 50, (0, 30))  # 380 is the G+2 minimum
                        self.assertGreaterEqual(bm["depth"], bm["span"] / 12)

    def test_framing_sheet_and_columns_on_the_floor_plan(self):
        sheets = {s.name: s for s in build_sheets(plan("2 bhk flat with utility"))}
        self.assertIn("structural-framing-plan", sheets)
        self.assertTrue(any(e.layer == "S-COLS" for e in sheets["floor-plan"].entities))
        self.assertTrue(any(e.layer == "S-BEAM" for e in sheets["structural-framing-plan"].entities))


class ServicesTests(unittest.TestCase):
    def test_every_wet_room_reaches_a_stack_and_internal_baths_get_a_duct(self):
        for text in BRIEFS:
            with self.subTest(text):
                b = load_building(plan(text))
                ac = [r.name for r in b.rooms if r.occupancy in AC_ROOMS]
                self.assertEqual([f for f in check_services(b, ac) if f["status"] == "fail"], [])
                served = {n for st in stacks(b) for n in st["serves"]}
                self.assertTrue({r.name for r in b.rooms if r.occupancy in ("bathroom", "toilet")} <= served)

    def test_outdoor_units_sit_outside_on_the_rooms_own_wall(self):
        b = load_building(plan("3 bhk house on 40 by 60 feet plot"))
        for u in outdoor_units(b, [r.name for r in b.rooms if r.occupancy in AC_ROOMS]):
            self.assertIsNotNone(u["ledge"], u["room"])
            self.assertFalse(u["ledge"].overlaps(b.footprint), u["room"])


if __name__ == "__main__":
    unittest.main()
