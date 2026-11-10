"""The model library: which library model stands in for a generated piece (engine side; SketchUp places the file)."""

import unittest

from architect_engine import models as M
from architect_engine.furniture import fixtures as FX
from architect_engine.furniture import geom as g
from architect_engine.furniture import parts as P


def op(name, w, d, h, item=None):
    return {"op": "furniture", "name": name, "at": [0, 0, 0], "rot": 0, "item": item or {"type": "furniture"},
            "tree": P.node(name, [(g.box(0, 0, 0, w, d, h), False)])}


LIB = [{"kind": "sofa", "path": r"C:\lib\sofa\a.skp", "w": 2000, "d": 900, "h": 800},
       {"kind": "sofa", "path": r"C:\lib\sofa\wide.skp", "w": 3400, "d": 1000, "h": 800},
       {"kind": "vase", "path": r"C:\lib\vase\v1.skp", "w": 150, "d": 150, "h": 300},
       {"kind": "vase", "path": r"C:\lib\vase\v2.skp", "w": 160, "d": 160, "h": 300},
       {"kind": "side_table", "path": r"C:\lib\side_table\s.skp", "w": 500, "d": 500, "h": 550}]


class Library(unittest.TestCase):
    def test_a_model_that_fits_stands_in_and_the_tree_stays(self):
        ops = [op("3-seat sofa", 2300, 950, 850), op("Vase 1", 170, 170, 320), op("Vase 2", 170, 170, 320),
               op("Coffee table 500 mm", 500, 500, 500), op("Wall finish - A", 4000, 12, 3000, {"kind": "finish"})]
        r = M.apply(ops, LIB)
        sofa = ops[0]["model"]
        self.assertEqual(sofa["path"], r"C:\lib\sofa\a.skp")
        self.assertEqual(sofa["scale"], [1.15, 1.15, 1.15])  # 2000 -> 2300 mm wide, uniformly
        self.assertEqual(sofa["size_mm"], [2300, 1035, 920])
        self.assertEqual(sofa["centre"], [1150.0, 475.0])
        self.assertIn("tree", ops[0])  # checks, rugs and views go on using the generated footprint
        self.assertNotEqual(ops[1]["model"]["path"], ops[2]["model"]["path"])  # equal fits rotate: no repeated vase
        self.assertEqual(ops[3]["model"]["kind"], "side_table")  # a small square "coffee table" is a side table
        self.assertNotIn("model", ops[4])
        self.assertEqual(r["used"], {"sofa": 1, "vase": 2, "side_table": 1})

    def test_no_fit_keeps_the_generated_piece(self):
        ops = [op("3-seat sofa", 1500, 900, 850), op("Custom bed - upholstered", 2000, 2200, 1200)]
        r = M.apply(ops, LIB)
        self.assertNotIn("model", ops[0])  # 2000 mm cannot shrink below 85 %: it would no longer be that sofa
        self.assertNotIn("model", ops[1])  # no bed in the library
        self.assertEqual(r["no_fit"], {"sofa": 1})

    def test_the_index_is_cleaned_and_wrong_units_repaired(self):
        bad = [{"kind": "spaceship", "path": "x.skp", "w": 1, "d": 1, "h": 1}, {"kind": "sofa", "path": "sofa.exe", "w": 2000, "d": 900, "h": 800},
               {"kind": "sofa", "path": "metres.skp", "w": 2.0, "d": 0.9, "h": 0.8}, "junk", {"kind": "sofa", "path": "ok.skp", "w": "2000", "d": 900, "h": 800},
               {"kind": "sofa", "path": "cm_x100.skp", "w": 164972, "d": 55547, "h": 43766},  # drawn 100 x too big (a real 3D Warehouse file)
               {"kind": "armchair", "path": "nonsense.skp", "w": 5, "d": 40000, "h": 3},
               {"kind": "armchair", "path": "with_floor.skp", "w": 3658, "d": 3697, "h": 3689},  # 3x too big: extras, not units
               {"kind": "tv_unit", "path": "room.skp", "w": 19284, "d": 19189, "h": 2477},  # 10x, but square: a room, not a TV unit
               {"kind": "art", "path": "art_shelf.skp", "w": 6212, "d": 1146, "h": 2117}]
        got = {m["path"]: m for m in M.clean(bad)}
        self.assertEqual(sorted(got), ["cm_x100.skp", "metres.skp", "ok.skp"])
        self.assertEqual(got["metres.skp"]["unit"], 1000.0)  # metres read as mm: x 1000
        self.assertEqual(got["cm_x100.skp"]["unit"], 0.01)
        self.assertAlmostEqual(got["cm_x100.skp"]["w"], 1649.72)
        ops = [op("3-seat sofa", 1700, 600, 450)]
        M.apply(ops, [{"kind": "sofa", "path": "cm_x100.skp", "w": 164972, "d": 55547, "h": 43766}])
        self.assertAlmostEqual(ops[0]["model"]["scale"][0], 0.01 * 1700 / 1649.72, places=5)  # the repair times the fit
        self.assertEqual(M.apply([op("3-seat sofa", 2300, 950, 850)], "nonsense")["models"], 0)

    def test_fit_rules_by_kind(self):
        lib = M.clean([{"kind": "dining_table", "path": "t.skp", "w": 2000, "d": 800, "h": 760},
                       {"kind": "coffee_table", "path": "round.skp", "w": 1350, "d": 1350, "h": 480},
                       {"kind": "bed", "path": "bed.skp", "w": 2675, "d": 2676, "h": 1200, "rot": 180},
                       {"kind": "plant", "path": "fig.skp", "w": 880, "d": 870, "h": 2100},
                       {"kind": "sofa", "path": "side.skp", "w": 950, "d": 2300, "h": 800, "rot": 90}])
        m, sc = M.choose(lib, "dining_table", 3000, 1100, 760)
        self.assertEqual([round(v, 3) for v in sc], [1.5, 1.375, 1.0])  # stretched along its length, its height kept
        m, sc = M.choose(lib, "coffee_table", 1200, 700, 450)
        self.assertAlmostEqual(sc[0], (1.25 * 700 + 50) / 1350, places=3)  # a round table shrinks into the slot
        m, sc = M.choose(lib, "bed", 2000, 2300, 1200)
        self.assertEqual((m["path"], m["rot"]), ("bed.skp", 180))  # by length; the wide headboard is allowed
        m, sc = M.choose(lib, "plant", 500, 500, 1050)
        self.assertAlmostEqual(sc[0], 800 / 880, places=3)  # near real size (about 1.9 m), not shrunk to the planned 1 m
        m, sc = M.choose(lib, "sofa", 2300, 950, 850)
        self.assertEqual((m["w"], m["d"], m["rot"]), (2300, 950, 90))  # a model drawn sideways: sizes swapped by its turn
        self.assertIsNone(M.choose(lib, "dining_table", 4000, 1100, 760))  # twice the length is not that table

    def test_rugs_art_mirrors_pendants(self):
        lib = M.clean([{"kind": "rug", "path": "rug.skp", "w": 2000, "d": 3000, "h": 12},
                       {"kind": "art", "path": "art.skp", "w": 900, "d": 30, "h": 600},
                       {"kind": "pendant", "path": "p.skp", "w": 300, "d": 300, "h": 900}])
        m, sc = M.choose(lib, "rug", 2900, 3400, 15)
        self.assertEqual([round(v, 3) for v in sc], [1.45, 1.133, 1.0])  # laid to the planned size, thickness kept
        m, sc = M.choose(lib, "art", 1200, 30, 800)
        self.assertAlmostEqual(sc[0], 1200 / 900, places=3)
        self.assertIsNone(M.choose(lib, "art", 1200, 30, 300))  # a portrait canvas for a landscape slot
        pend = op("Pendant 1", 350, 350, 700, {"type": "part", "kind": "lighting"})
        pend["tree"]["meshes"] = []
        pend["tree"] = P.node("Pendant 1", [(g.box(0, 0, 2000, 350, 350, 2700), False)])
        M.apply([pend], lib)
        self.assertEqual(pend["model"]["kind"], "pendant")
        self.assertAlmostEqual(pend["model"]["base"] + pend["model"]["size_mm"][2], 2700, delta=1)  # hangs from the planned top
        self.assertIsNone(M.kind_of(op("Downlight", 90, 90, 80, {"kind": "lighting"})))

    def test_kinds(self):
        self.assertEqual(M.kind_of(op("Bedside table 1", 500, 400, 550)), "bedside")
        self.assertEqual(M.kind_of(op("Single bed - upholstered", 1000, 2000, 900)), "bed_single")
        self.assertEqual(M.kind_of(op("Coffee table 1500 mm", 1500, 450, 500)), "console")
        self.assertEqual(M.kind_of({"op": "furniture", "name": "Potted plant", "tree": FX.plant(500), "item": {"kind": "decor"}}), "plant")
        self.assertIsNone(M.kind_of(op("Basin vanity 700 mm", 700, 500, 850)))


if __name__ == "__main__":
    unittest.main()
