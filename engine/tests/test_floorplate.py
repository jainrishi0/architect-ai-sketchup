"""CI-001 2e: a typical floor of two flats mirrored about a stair and lift core."""

import unittest

from architect_engine import floorplate as F
from architect_engine import programme as P

from tests.test_layout_solver import BRIEFS


class FloorPlate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = F.plate(P.from_brief(BRIEFS["3bhk"]), "3BHK typical floor")

    def test_two_flats_open_onto_one_lift_lobby_and_every_core_check_passes(self):
        rep = self.r["report"]
        self.assertTrue(rep["flat_gates_passed"])
        self.assertTrue(rep["core_passed"], [c for c in rep["core_checks"] if not c[1]])
        p = self.r["plan"]
        ents = [d for d in p.doors if d[0].endswith("D-ENT")]
        self.assertEqual(sorted(d[1] for d in ents), ["CLB", "CLB"])
        self.assertTrue(any(d[0] == "D-LFT" for d in p.doors))
        self.assertTrue(any(q[:2] == ("CLB", "STR") for q in p.passages))

    def test_the_flats_mirror_about_the_core(self):
        a, b = self.r["flats"]
        self.assertEqual((a.W, a.D), (b.W, b.D))
        self.assertEqual(a.rect("FOY")[2], a.W)  # flat A's foyer on its east wall, B's on its west wall
        self.assertEqual(b.rect("FOY")[0], 0)

    def test_a_flat_entered_from_its_front_or_rear_is_refused_not_forced(self):
        with self.assertRaises(F.Unsupported):
            F.plate(P.from_brief(BRIEFS["1bhk"]))


if __name__ == "__main__":
    unittest.main()
