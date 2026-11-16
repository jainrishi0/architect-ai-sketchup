import unittest

from archcad import drawing as D
from archcad import wardrobe_kit as K


class WardrobeKitTests(unittest.TestCase):
    def test_hinge_count_rule(self):
        got = {h: K.hinge_count(h) for h in (600, 900, 901, 1500, 1501, 2100, 2101, 2294)}
        self.assertEqual(got, {600: 2, 900: 2, 901: 3, 1500: 3, 1501: 4, 2100: 4, 2101: 5, 2294: 5})

    def test_plan_hinges_follow_shutter_height(self):
        p = K.wardrobe_plan(2700, 2400)
        self.assertEqual(p.hinges_main, 5)
        self.assertEqual(p.hinges_loft, 2)
        self.assertEqual(p.hinges_total, len(p.leaves) * 7)
        self.assertEqual(K.wardrobe_plan(1800, 2100, loft_mm=500, ceiling_mm=2600).hinges_main, 4)  # 1997 high

    def test_bay_and_shutter_widths(self):
        for preset in K.PRESETS:
            for w in (900, 1200, 1800, 2400, 2700, 3600, 5000):
                p = K.wardrobe_plan(w, preset=preset)
                self.assertTrue(all(b.w <= K.MAX_BAY for b in p.bays), (preset, w))
                self.assertTrue(all(b.w >= 450 for b in p.bays), (preset, w))
                self.assertEqual(sum(b.w for b in p.bays), w)
                self.assertTrue(all(lf.x1 - lf.x0 <= K.MAX_LEAF for lf in p.leaves))
                if w >= 900:
                    self.assertTrue(all(lf.x1 - lf.x0 >= 450 for lf in p.leaves))

    def test_compartment_clear_heights_in_range_and_stack_closes(self):
        for preset in K.PRESETS:
            for h in (2100, 2250, 2300, 2400):
                p = K.wardrobe_plan(2700, h, preset=preset, ceiling_mm=h + 500)
                for b in p.bays:
                    for c in b.comps:
                        lo, hi = K.RANGES[c.kind]
                        self.assertTrue(lo <= c.clear <= hi, (preset, h, b.type, c.name, c.clear))
                    top = b.comps[-1].y0 + b.comps[-1].clear
                    self.assertAlmostEqual(top, h - K.BOARD, msg=(preset, h, b.type))  # the top board sits on the last compartment
                    ys = [(c.y0, c.y0 + c.clear) for c in b.comps]
                    for (_, t), (n, _) in zip(ys, ys[1:]):
                        self.assertAlmostEqual(n - t, K.BOARD)

    def test_section_rules(self):
        p = K.wardrobe_plan(2700)
        self.assertEqual(K.ROD_BELOW, 50)
        self.assertEqual(p.channel, 500)
        self.assertEqual(p.carcass_front + K.GAP + K.LEAF_T, p.depth)
        self.assertTrue(K.hardware_rows(p) and K.spec_rows(p))
        types = [b.type for b in K.section_bays(p)]
        self.assertEqual(types, ["long_hang", "drawer_shelves"])

    def test_validation(self):
        for kw in ({"width_mm": 300}, {"width_mm": 2700, "height_mm": 2600}, {"width_mm": 2700, "preset": "x"},
                   {"width_mm": 2700, "ceiling_mm": 3500}, {"width_mm": 2700, "ceiling_mm": 2600}):
            with self.assertRaises(ValueError, msg=kw):
                K.wardrobe_plan(**kw)

    def test_sheets_and_superhatch(self):
        for preset in ("symmetrical", "dresser", "long_mix"):
            sheets = K.wardrobe_sheets(2700, preset=preset)
            self.assertEqual(len(sheets), 8)
            self.assertEqual([s.name for s in sheets[::2]], ["wardrobe-elevations", "wardrobe-plan", "wardrobe-sections", "wardrobe-details"])
            for line, hatch in zip(sheets[::2], sheets[1::2]):
                self.assertEqual(hatch.name, "superhatch-" + line.name)
                self.assertFalse([e for e in line.entities if e.kind == "SOLID"])
                mats = {e.layer for e in hatch.entities if e.kind == "SOLID"}
                self.assertTrue({"A-MATL-LAMINATE", "A-MATL-VENEER", "A-MATL-METAL"} & mats or line.name == "wardrobe-plan", (preset, line.name, mats))
                self.assertIsNotNone(line.frame)
                self.assertTrue(all(e.layer in D.LAYER_COLORS or e.layer.endswith("-IDEN") for e in line.entities), line.name)
            allm = {e.layer for s in sheets[1::2] for e in s.entities if e.kind == "SOLID"}
            for m in ("LAMINATE", "VENEER", "GLASS", "MIRROR", "METAL"):
                self.assertIn("A-MATL-" + m, allm, (preset, m))

    def test_every_compartment_is_named_on_the_internal_elevation(self):
        p = K.wardrobe_plan(2700, preset="long_mix")
        text = " ".join(str(e.values[3]) for e in K.wardrobe_sheets(2700, preset="long_mix")[0].entities if e.kind == "TEXT")
        for c in p.comps():
            self.assertIn(c.name, text)

    def test_wide_wardrobe_falls_back_to_a_coarser_scale(self):
        sheets = K.wardrobe_sheets(5200)
        self.assertEqual(len(sheets), 8)
        self.assertGreater(sheets[0].scale, 25)


if __name__ == "__main__":
    unittest.main()
