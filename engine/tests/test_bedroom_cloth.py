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


if __name__ == "__main__":
    unittest.main()
