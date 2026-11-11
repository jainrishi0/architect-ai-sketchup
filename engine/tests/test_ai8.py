"""AI8: furniture and joinery engineering. M1: custom furniture from a text brief. M2: joinery from the geometry and
exploded views (CI-006)."""

import itertools
import unittest

from architect_engine.furniture import brief as B
from architect_engine.furniture import geom as g
from architect_engine.furniture import joinery as J
from architect_engine.furniture.catalog import TEMPLATES, generate, world_meshes

BRIEF = ("Create a 2400 mm wide, 600 mm deep and 2700 mm high wardrobe with three shutters, two drawers, "
         "full-length hanging and adjustable shelves.")


def leaves(tree):
    return [(n, vs) for n, vs, _ in world_meshes(tree) if vs]


class Brief(unittest.TestCase):
    def test_the_owner_s_wardrobe_brief_is_read_exactly(self):
        r = B.read(BRIEF)
        self.assertEqual(r["template"], "wardrobe")
        self.assertEqual(r["params"], {"width": 2400, "depth": 600, "height": 2700})
        self.assertEqual({k: r["layout"][k] for k in ("shutters", "drawers", "full_hanging", "shelves", "adjustable")},
                         {"shutters": 3, "drawers": 2, "full_hanging": True, "shelves": True, "adjustable": True})

    def test_design_asks_about_an_unsound_shutter_and_offers_a_sound_alternative(self):
        d = B.design(BRIEF)
        self.assertTrue(any("600 mm maximum" in q for q in d["questions"]))
        self.assertTrue(any("handles" in a for a in d["assumptions"]))  # not in the brief: assumed and said so
        labels = [a["label"] for a in d["alternatives"]]
        self.assertEqual(len(labels), 3)
        self.assertTrue(labels[0].startswith("As briefed: 3 shutters"))
        self.assertTrue(labels[1].startswith("4 shutters"))
        for a, want in zip(d["alternatives"], (3, 4, 3)):
            self.assertEqual(a["size_mm"][0], 2400.0)
            self.assertEqual(a["size_mm"][2], 2700.0)
            self.assertTrue(a["schedule"]["cutting_list"])
            names = [n["name"] for n, _ in leaves(a["tree"])]
            self.assertEqual(sum(1 for n in names if "shutter" in n and "hinges" not in n), want)
            self.assertEqual(sum(1 for n in names if n.endswith("front")), 2)  # the two drawers
            self.assertTrue(any("hanging rod" in n for n in names))
            self.assertTrue(any("adjustable shelf" in n for n in names))
        secs = [s["type"] for s in d["alternatives"][0]["params"]["sections"]]
        self.assertEqual(secs, ["hanging", "hanging_drawers", "shelves"])
        self.assertEqual([s["type"] for s in d["alternatives"][2]["params"]["sections"]], secs[::-1])  # mirrored

    def test_other_pieces_missing_values_and_nonsense(self):
        d = B.design("a wardrobe")
        self.assertTrue(any("How wide" in q for q in d["questions"]))
        self.assertEqual(B.design("bookshelf 900 mm wide 2000 mm high with adjustable shelves")["template"], "bookcase")
        self.assertEqual(B.read("2400 x 600 x 2100 mm wardrobe")["params"], {"width": 2400, "depth": 600, "height": 2100})
        with self.assertRaises(ValueError):
            B.read("a spaceship")


class Joinery(unittest.TestCase):
    def test_wardrobe_joints_follow_the_parts(self):
        tree = B.design(BRIEF)["alternatives"][0]["tree"]
        j = J.joints(tree)
        methods = {x["method"] for x in j["joints"]}
        self.assertIn("cam-lock (minifix) and dowels", methods)
        self.assertIn("back screwed to the carcass edge, 150 mm centres", methods)
        self.assertIn("dowelled and glued drawer box", methods)
        self.assertNotIn("fixing to confirm", methods)
        self.assertFalse(any("shutter" in x["a"] or "shutter" in x["b"] for x in j["joints"]))  # hinged: not a fixed joint
        self.assertFalse(any("adjustable" in x["a"] or "adjustable" in x["b"] for x in j["joints"]))  # on pins
        for x in j["joints"]:
            if x["method"].startswith("cam-lock"):
                self.assertEqual(x["hardware"]["Cam-lock (minifix) set"], max(2, -(-x["length_mm"] // 400)))
        self.assertEqual(j["hardware"]["Cam-lock (minifix) set"], sum(x["hardware"].get("Cam-lock (minifix) set", 0) for x in j["joints"]))

    def test_adjustable_shelves_sit_clear_on_pins(self):
        tree = B.design(BRIEF)["alternatives"][0]["tree"]
        bs = J._boards(tree)
        sides = [b for b in bs if b["name"].startswith(("Partition 2", "Side - right"))]
        for sh in [b for b in bs if "adjustable" in b["name"]]:
            gap = min(abs(sh["lo"][0] - s["hi"][0]) for s in sides) if sides else 1
            self.assertGreaterEqual(gap, 0.9)
        pins = [h for n, _ in leaves(tree) for h in n.get("bom", []) if "Shelf support pin" in str(h.get("item"))]
        self.assertTrue(pins)

    def test_every_template_reports_joinery_and_explodes_cleanly(self):
        for t in TEMPLATES:
            with self.subTest(t):
                gen = generate(t)
                self.assertIn("joints", gen["joinery"])
                ex = J.exploded(gen["tree"])
                self.assertEqual(len(ex["children"]), len(leaves(gen["tree"])))
                self.assertTrue(all(g.check(_m(c)) == g.check(_m(c)) for c in ex["children"][:3]))
        tree = B.design(BRIEF)["alternatives"][0]["tree"]
        ex = J.exploded(tree)
        boxes = [_m(c) for c in ex["children"] if c["name"].startswith(("Side", "Top", "Bottom", "Partition"))]
        self.assertEqual([1 for a, b in itertools.combinations(boxes, 2) if _ov(a, b) > 1], [])  # spread apart: no carcass parts touch


def _m(node):
    m = g.Mesh()
    m.v, m.f = node["meshes"][0]["v"], node["meshes"][0]["f"]
    return m


def _ov(a, b):
    (a0, a1), (b0, b1) = g.bounds(a), g.bounds(b)
    v = 1.0
    for k in range(3):
        v *= max(0.0, min(a1[k], b1[k]) - max(a0[k], b0[k]))
    return v


if __name__ == "__main__":
    unittest.main()
