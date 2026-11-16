"""Beams and columns at feature walls: beam_strategy picks furr / clad / tray / dummy / pilaster / none, and a house with a
beam along the bed wall and one crossing the living ceiling builds the geometry and says why (report["beams"])."""
import copy
import unittest

from architect_engine import arch_treatments as A
from architect_engine import cad_house as H
from architect_engine import design_spec as DS

from house_fixture import dump, profile


class TestStrategy(unittest.TestCase):
    def test_cases(self):
        s = A.beam_strategy
        self.assertEqual(s(0, 300, 2800, 12, True)["strategy"], "none")  # in the wall thickness
        self.assertEqual(s(100, 300, 2800, 12, True)["strategy"], "furr")
        self.assertEqual(s(100, 300, 2800, 12, True)["furr_mm"], 125)
        self.assertEqual(s(200, 300, 2800, 12, True)["strategy"], "clad")  # build-out too deep
        self.assertEqual(s(100, 300, 2800, 6, True)["strategy"], "clad")  # small room
        self.assertEqual(s(0, 300, 2800, 12, False, gap_to_wall=400)["strategy"], "tray")
        self.assertEqual(s(0, 300, 2800, 12, False, gap_to_wall=1500)["strategy"], "dummy")
        self.assertEqual(s(0, 500, 2800, 12, False, gap_to_wall=400)["strategy"], "dummy")  # soffit 2300: no tray / drop
        self.assertIn("below 2400", s(100, 500, 2800, 12, True)["why"])
        c = s(0, 0, 2800, 12, column=True, has_pair=False)
        self.assertEqual((c["strategy"], c["dummy"]), ("pilaster", True))


def _design():
    d = copy.deepcopy(DS.DEFAULT)
    d["room_types"]["bedroom"]["panels"] = "veneer_wall"
    d["room_types"]["living"]["panels"] = "slab"
    return d


def _beam(storey, poly, width=230, depth=300):
    return {"storey": storey, "poly": poly, "width": width, "depth": depth}


class TestBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = _design()
        cls.base = H.build(dump(), profile(), design=cls.design)
        feat = next(o for o in cls.base["operations"] if o["name"].startswith("Feature wall") and "First" in o["name"])
        cls.feat0 = feat
        x, y = feat["at"][0], feat["at"][1]
        # the bedroom is x 5150..9700, y 4150..7700; the bed-head feature wall sits on one of its four walls
        d = {"S": abs(y - 4150), "N": abs(y - 7700), "W": abs(x - 5150), "E": abs(x - 9700)}
        cls.wall = min(d, key=d.get)
        p = 100  # the beam stands 100 mm out from the wall face
        rect = {"S": (5150, 4150 + p - 230, 9700, 4150 + p), "N": (5150, 7700 - p, 9700, 7700 - p + 230),
                "W": (5150 + p - 230, 4150, 5150 + p, 7700), "E": (9700 - p, 4150, 9700 - p + 230, 7700)}[cls.wall]
        poly = [[rect[0], rect[1]], [rect[2], rect[1]], [rect[2], rect[3]], [rect[0], rect[3]]]
        cls.prof = profile()
        cls.prof["beams"] = [_beam(1, poly),  # along the bed wall, first floor
                             _beam(0, [[300, 2500], [5000, 2500], [5000, 2730], [300, 2730]])]  # crossing the living ceiling
        cls.out = H.build(dump(), cls.prof, design=cls.design)
        cls.ops = cls.out["operations"]
        cls.rep = cls.out["report"]["beams"]

    def test_report_says_which_and_why(self):
        bed = next(v for k, v in self.rep.items() if "bedroom" in k)
        self.assertEqual(bed[0]["strategy"], "furr", bed)
        self.assertIn("furred out 125 mm", bed[0]["why"])
        liv = next(v for k, v in self.rep.items() if "living" in k)
        self.assertEqual(liv[0]["strategy"], "dummy", liv)

    def test_feature_wall_is_furred_to_the_beam_face(self):
        feat = next(o for o in self.ops if o["name"].startswith("Feature wall") and "First" in o["name"])
        moved = abs(feat["at"][0] - self.feat0["at"][0]) + abs(feat["at"][1] - self.feat0["at"][1])
        self.assertAlmostEqual(moved, 125, delta=1)
        self.assertTrue(any(c["name"] == "Furring build-out" for c in feat["tree"]["children"]))

    def test_crossing_beam_is_clad_and_mirrored(self):
        names = [o["name"] for o in self.ops]
        self.assertTrue(any(n.startswith("Cladding - beam cladding B02") for n in names))
        self.assertTrue(any(n.startswith("Cladding - dummy beam B02") for n in names))

    def test_structure_untouched(self):
        n0 = sorted(o["name"] for o in self.base["operations"] if o["name"].startswith(("Walls", "Beam B", "Column")))
        n1 = sorted(o["name"] for o in self.ops if o["name"].startswith(("Walls", "Beam B", "Column")))
        self.assertEqual([n for n in n1 if not n.startswith("Beam B")], [n for n in n0 if not n.startswith("Beam B")])
        self.assertEqual(sum(n.startswith("Beam B") for n in n1), 2)  # the real beams stay


if __name__ == "__main__":
    unittest.main()
