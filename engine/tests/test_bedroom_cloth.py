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
    """Round 8: duvet.npz and throw.npz come from the Blender cloth sim (tools/bed_cloth_sim.py + bed_cloth_bake.py); the duvet covers the whole mattress and its skirt is its own closed slab."""

    def test_assets_exist_and_duvet_covers_the_mattress(self):
        import os
        import numpy as np
        for n in ("duvet", "throw"):
            self.assertTrue(os.path.isfile(os.path.join(bf.CLOTH_DIR, n + ".npz")), n)
        v = np.load(os.path.join(bf.CLOTH_DIR, "duvet.npz"))["verts"]
        B = bf.BED
        self.assertLess(v[:, 0].min(), B["fm_x"] + 30)                 # reaches the mattress' left edge and beyond (hangs over the side)
        self.assertGreater(v[:, 0].max(), B["fm_x"] + B["mw"] - 30)
        self.assertLess(v[:, 1].min(), B["fm_y"] + 60)                 # and the foot
        self.assertLess(v[:, 2].min(), B["mt"] - 100)                  # skirt hangs down the mattress side

    def test_skirt_split_halves_are_closed(self):
        import architect_engine.furniture.geom as g
        r = bf._cloth_asset("duvet", 30.0, split_z=bf.BED["mt"] - 30.0)
        self.assertIsInstance(r, tuple)
        for h in r:
            self.assertEqual(g.check(h), (True, True))


if __name__ == "__main__":
    unittest.main()
