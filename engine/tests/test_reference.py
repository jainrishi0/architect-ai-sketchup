"""Stage 2: reference-photo palette -> concept ranking and nearest finishes (deterministic, colours only)."""

import unittest

from architect_engine import reference as R
from architect_engine.furniture.finishes import FINISHES


def photo(*parts):
    """A synthetic 'photo': (rgb, pixel count) blocks, interleaved like a real image."""
    out = []
    for rgb, n in parts:
        out += [rgb] * n
    return out[::7] + out[1::7] + out[2::7] + out[3::7] + out[4::7] + out[5::7] + out[6::7]


class ReferenceTest(unittest.TestCase):
    def test_palette_is_deterministic_and_shares_add_up(self):
        img = photo(([240, 238, 232], 600), ([150, 110, 70], 300), ([40, 40, 42], 100))
        a, b = R.palette(img, 3), R.palette(img, 3)
        self.assertEqual(a, b)
        self.assertAlmostEqual(sum(c["share"] for c in a), 1.0, places=2)
        self.assertEqual(a[0]["rgb"], [240, 238, 232])
        self.assertEqual([c["share"] for c in a], [0.6, 0.3, 0.1])

    def test_concept_ranking_follows_the_photo(self):
        def best(*parts):
            return R.match(photo(*parts))["best"]
        # bright white walls + pale oak -> Scandinavian; sage walls + beige marble -> Modern Indian
        self.assertEqual(best((FINISHES["white_paint"]["color"], 700), (FINISHES["laminate_oak"]["color"], 300)), "scandinavian_light")
        self.assertEqual(best((FINISHES["sage_paint"]["color"], 600), (FINISHES["marble_beige"]["color"], 400)), "modern_indian")

    def test_nearest_finishes_are_real_wall_and_floor_materials(self):
        m = R.match(photo((FINISHES["parquet_dark"]["color"], 500), (FINISHES["limewash"]["color"], 500)))
        self.assertIn("parquet_dark", [c["floor_finish"] for c in m["palette"]])
        self.assertIn("limewash", [c["wall_finish"] for c in m["palette"]])
        self.assertTrue(all(c["wall_finish"] in R.WALLS and c["floor_finish"] in R.FLOORS for c in m["palette"]))
        self.assertIn("not read", m["limits"])

    def test_bad_input(self):
        for bad in ([], [[300, 0, 0]], [[-1, 0, 0]]):
            with self.assertRaises(ValueError):
                R.palette(bad)


if __name__ == "__main__":
    unittest.main()
