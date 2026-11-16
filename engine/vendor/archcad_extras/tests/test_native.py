import json
from pathlib import Path
import unittest

from archcad.building import Rect
from archcad.drawing import build_sheets
from archcad.native import expected, hatch_rects, script

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))


class HatchRegionTests(unittest.TestCase):
    def test_region_minus_holes_is_covered_exactly_once(self):
        outer = Rect(0, 0, 9000, 12000)
        holes = [Rect(200, 200, 5200, 5200), Rect(5300, 200, 8800, 2900), Rect(5300, 3000, 8800, 5200), Rect(0, 1600, 200, 3400)]
        rects = hatch_rects(outer, holes)
        area = sum(r.w * r.h for r in rects)
        self.assertAlmostEqual(area, outer.w * outer.h - sum(h.w * h.h for h in holes), delta=1)
        for i, a in enumerate(rects):
            for c in rects[i + 1:]:
                overlap = max(0, min(a.x1, c.x1) - max(a.x0, c.x0)) * max(0, min(a.y1, c.y1) - max(a.y0, c.y0))
                self.assertEqual(overlap, 0)


class NativeScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sheets = {s.name: s for s in build_sheets(SPEC)}

    def test_floor_plan_rebuilds_dims_hatches_and_tag_blocks(self):
        plan = self.sheets["floor-plan"]
        exp = expected(plan)
        lsp = script(plan)
        self.assertEqual(lsp.count('"_.DIMLINEAR"'), exp["dimensions"])
        self.assertEqual(lsp.count('"_.-HATCH"'), exp["hatches"])
        self.assertEqual(lsp.count('(cons 0 "INSERT")'), exp["inserts"])
        self.assertGreater(exp["dimensions"], 0)
        self.assertGreater(exp["inserts"], 0)
        self.assertIn('"ROOMTAG"', lsp)
        self.assertIn('"GRID"', lsp)
        self.assertEqual(exp["entities"], len(plan.entities) - exp["erased"] + exp["dimensions"] + exp["hatches"] + exp["inserts"])

    def test_every_dimension_line_on_every_sheet_is_replaced(self):
        for sheet in self.sheets.values():
            exp = expected(sheet)
            dims_drawn = any(e.layer == "A-DIMS" for e in sheet.entities)
            with self.subTest(sheet=sheet.name):
                self.assertEqual(dims_drawn, exp["dimensions"] > 0)

    def test_scripts_are_plain_ascii(self):
        for sheet in self.sheets.values():
            script(sheet).encode("ascii")


if __name__ == "__main__":
    unittest.main()
