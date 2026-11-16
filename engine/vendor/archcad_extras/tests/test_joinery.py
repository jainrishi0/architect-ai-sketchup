import unittest

import json
from pathlib import Path

from archcad.building import load_building
from archcad.interiors import fixtures
from archcad.joinery import carcass_parts, cutting_list, hinges, modules, shutters, wardrobe_parts


class JoineryTests(unittest.TestCase):
    def test_modules_fill_the_run_without_exceeding_600(self):
        for length in (600, 1750, 2350, 3500, 4700):
            mods = modules(length)
            self.assertAlmostEqual(sum(mods), length)
            self.assertTrue(all(0 < m <= 600 for m in mods), mods)

    def test_hinge_count_grows_with_door_height(self):
        self.assertEqual([hinges(h) for h in (700, 1500, 2000, 2100)], [2, 3, 4, 5])

    def test_base_carcass_parts_fit_the_module(self):
        parts = {p.name: p for p in carcass_parts(600, 720, 560, "base")}
        self.assertEqual(parts["side panel"].qty, 2)
        self.assertEqual(parts["bottom"].length, 600 - 2 * 18)
        self.assertEqual(parts["shutter"].qty, shutters(600))
        self.assertLess(parts["shutter"].width, 600)

    def test_wide_module_gets_two_shutters(self):
        self.assertEqual(shutters(900), 2)

    def test_wardrobe_has_rod_drawers_and_shelves(self):
        names = {p.name for p in wardrobe_parts(600)}
        self.assertTrue({"hanging rod (oval, SS)", "drawer front", "shelf (above rod)"} <= names)

    def test_cutting_list_side_panels_match_module_count(self):
        spec = json.loads((Path(__file__).resolve().parents[1] / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
        fx = fixtures(load_building(spec))
        run = max((f for f in fx if f.kind == "base-unit"), key=lambda f: max(f.rect.w, f.rect.h))
        rows = cutting_list(fx)
        sides = sum(int(r[2]) for r in rows if r[0] == "KITCHEN BASE" and r[1] == "side panel")
        self.assertEqual(sides, 2 * len(modules(max(run.rect.w, run.rect.h))))


if __name__ == "__main__":
    unittest.main()
