import copy
import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.parametric import EditError, apply_edits, parse_edit

SPEC = json.loads((Path(__file__).resolve().parents[1] / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))


def rooms(spec):
    return {r["name"]: (r["x_mm"], r["y_mm"], r["width_mm"], r["depth_mm"]) for r in spec["rooms"]}


class ParametricEditTests(unittest.TestCase):
    def test_widening_a_room_moves_the_shared_wall_and_keeps_exterior_fixed(self):
        original = copy.deepcopy(SPEC)
        new, report = apply_edits(SPEC, ["Living.width_mm=5400"])
        self.assertEqual(SPEC, original, "input spec must not be modified")
        r = rooms(new)
        self.assertEqual(r["Living"], (200, 200, 5400, 5000))
        self.assertEqual(r["Kitchen"], (5700, 200, 3100, 2700))          # east edge still on the exterior wall
        self.assertEqual(r["Dining"][0], r["Kitchen"][0])                 # alignment preserved
        self.assertEqual(r["Bedroom 01"], rooms(SPEC)["Bedroom 01"])      # unrelated rooms untouched
        self.assertIn("D02", report["moved_openings"])                    # door slid back inside the narrower wall
        b = load_building(new)
        self.assertAlmostEqual(sum(x.area_m2 for x in b.rooms), sum(x.area_m2 for x in load_building(SPEC).rooms), delta=1.0)

    def test_anchor_chooses_which_side_moves(self):
        south, _ = apply_edits(SPEC, ["Passage.depth_mm=1500"])
        self.assertEqual(rooms(south)["Passage"], (200, 5300, 8600, 1500))
        self.assertEqual(rooms(south)["Bedroom 01"][1], 6900)
        east, _ = apply_edits(SPEC, ["Bedroom 02.width_mm=3400@E"])
        self.assertEqual(rooms(east)["Bedroom 02"], (5400, 6600, 3400, 5200))
        self.assertEqual(rooms(east)["WC"][2], 1200)

    def test_edits_compose(self):
        new, report = apply_edits(SPEC, ["Living.width_mm=5400", "Bedroom 01.width_mm=4200"])
        self.assertEqual(rooms(new)["Living"][2], 5400)
        self.assertEqual(rooms(new)["Bedroom 01"][2], 4200)
        self.assertEqual(report["solver"]["max_residual_mm"] < 1e-3, True)

    def test_impossible_edits_are_rejected_with_a_reason(self):
        cases = {
            "Living.width_mm=9000": "shrink Kitchen",
            "WC.depth_mm=500": "minimum",
            "Kitchen.depth_mm=1000": "no longer fits",
            "Passage.depth_mm=1500@N": "breaks the building",
            "Garage.width_mm=3000": "Unknown room",
            "Living.width=5400": "must look like",
            "Living.width_mm=5400@N": "anchors",
        }
        for edit, reason in cases.items():
            with self.subTest(edit=edit), self.assertRaisesRegex(EditError, reason):
                apply_edits(SPEC, [edit])

    def test_parse_edit_defaults(self):
        self.assertEqual(parse_edit(" Bedroom 01.width_mm = 4200 "), ("Bedroom 01", "width_mm", 4200.0, "W"))
        self.assertEqual(parse_edit("WC.depth_mm=2400@N")[3], "N")


if __name__ == "__main__":
    unittest.main()
