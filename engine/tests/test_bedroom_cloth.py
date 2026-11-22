"""Round 6: the plump pillow, the wave-line rug and the stale-fit guard (bed cloth)."""
import unittest
from architect_engine import bedroom_furn as bf


class PlumpPillow(unittest.TestCase):
    def test_pillow_is_thick_rounded_and_rests_on_the_bed(self):
        B = bf.BED
        m = bf._plump_pillow(500.0, B['p1w'], 1500.0, B['pd'], B['ph'], B['mt'] + 22, 0, 2.0, B)
        zs = [v[2] for v in m.v]
        self.assertAlmostEqual(min(zs), B['mt'] + 22, delta=0.5)
        thick = max(v[1] for v in m.v) - min(v[1] for v in m.v)
        self.assertGreater(thick, B['pd'])  # slanted body, not a flat slab
        self.assertGreater(len(m.f), 2000)

    def test_rug_has_no_contrasting_band_material(self):
        tree = bf.rug_ribbed()
        mats = {k["material"]["id"] for k in tree["children"]}
        self.assertEqual(mats, {"rug_ribbed"})


class BakedCloth(unittest.TestCase):
    """Duvet.npz and throw.npz come from the Blender cloth sim (tools/bed_cloth_sim.py + bed_cloth_bake.py). Round 10 (photo 39): the white sheet is only the upper part of the bed,
    the foot half is the thick taupe duvet fold (the 'mattress' region), so the baked duvet must NOT reach the foot."""

    def test_assets_exist_and_duvet_is_the_upper_sheet(self):
        import os
        import numpy as np
        for n in ("duvet", "throw"):
            self.assertTrue(os.path.isfile(os.path.join(bf.CLOTH_DIR, n + ".npz")), n)
        v = np.load(os.path.join(bf.CLOTH_DIR, "duvet.npz"))["verts"]
        B = bf.BED
        self.assertLess(v[:, 0].min(), B["fm_x"] + 30)                 # spans the mattress width (hangs over the left side)
        self.assertGreater(v[:, 0].max(), B["fm_x"] + B["mw"] - 30)
        self.assertGreater(v[:, 1].min(), B["fm_y"] + 300)             # the foot of the bed stays the taupe fold, not white sheet
        self.assertGreater(v[:, 1].max(), B["fm_y"] + B["ml"] - 200)   # and the sheet reaches the pillows at the head
        self.assertLess(v[:, 2].min(), B["mt"] - 100)                  # skirt hangs down the mattress side

    def test_skirt_split_halves_are_closed(self):
        import architect_engine.furniture.geom as g
        r = bf._cloth_asset("duvet", 30.0, split_z=bf.BED["mt"] - 30.0)
        self.assertIsInstance(r, tuple)
        for h in r:
            self.assertEqual(g.check(h), (True, True))


if __name__ == "__main__":
    unittest.main()
