import json
from pathlib import Path
import unittest

from archcad.building import Rect, load_building
from archcad.drawing import build_sheets
from archcad.layout import generate_spec
from archcad.vastu import Mandala, check_vastu

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
VASTU_BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk-vastu.json").read_text(encoding="utf-8"))


class MandalaTests(unittest.TestCase):
    def test_nine_zones_with_plan_north_up(self):
        m = Mandala(Rect(0, 0, 9000, 9000))
        self.assertEqual([m.zone(x, y) for x, y in ((1500, 7500), (4500, 7500), (7500, 7500), (4500, 4500), (1500, 1500), (7500, 1500))],
                         ["NW", "N", "NE", "C", "SW", "SE"])

    def test_true_north_rotation(self):
        # true north points to plan +x: the plan's right-hand side is north
        m = Mandala(Rect(0, 0, 9000, 9000), north_deg=90)
        self.assertEqual(m.zone(7500, 4500), "N")
        self.assertEqual(m.zone(4500, 7500), "W")
        self.assertEqual(m.true_face("E", 90), "N")

    def test_padas_run_clockwise_from_each_corner(self):
        m = Mandala(Rect(0, 0, 8000, 8000))
        self.assertEqual(m.pada(8000, 7900), "E1")   # east face, at the north-east corner
        self.assertEqual(m.pada(7900, 0), "S1")      # south face, at the south-east corner
        self.assertEqual(m.pada(0, 100), "W1")       # west face, at the south-west corner
        self.assertEqual(m.pada(100, 8000), "N1")    # north face, at the north-west corner


class VastuPlanTests(unittest.TestCase):
    def test_vastu_brief_generates_a_plan_with_no_vastu_failures(self):
        spec, report = generate_spec(VASTU_BRIEF)
        b = load_building(spec)
        fails = [f for f in check_vastu(b, spec["site"]["north_deg"]) if f["status"] == "fail"]
        self.assertEqual(fails, [])
        zones = {f["subject"]: f["measured"].split()[0] for f in check_vastu(b) if "zone" in f["rule"]}
        self.assertEqual(zones["Kitchen"], "SE")
        self.assertEqual(zones["Master Bedroom"], "SW")
        self.assertFalse([w for w in report["warnings"] if w.startswith(("privacy", "kitchen"))])

    def test_vastu_sheet_only_when_asked(self):
        self.assertNotIn("vastu-analysis", [s.name for s in build_sheets(SPEC)])
        spec, _ = generate_spec(VASTU_BRIEF)
        self.assertEqual(build_sheets(spec)[-2].name, "vastu-analysis")  # the terrace plan closes the set

    def test_every_vastu_finding_is_labelled_traditional(self):
        for f in check_vastu(load_building(SPEC)):
            self.assertTrue(f["rule"].startswith("vastu:"))
            self.assertIn("medium", f["confidence"])


if __name__ == "__main__":
    unittest.main()
