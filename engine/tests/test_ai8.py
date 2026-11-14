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



class Boards(unittest.TestCase):
    """AI8: board materials and stock thicknesses; the board for each casework role is chosen, checked and scheduled."""

    def test_catalogue_covers_the_command_s_board_materials(self):
        from architect_engine.furniture import boards as BD
        for bid in ("ply_bwp", "ply_bwr", "mdf", "hdf", "particle", "solid_wood", "veneer", "laminate", "acrylic", "glass",
                    "metal", "stone", "upholstery"):
            b = BD.get(bid)
            self.assertTrue(b["thicknesses"] and b["name"] and b["standard"], bid)
        with self.assertRaisesRegex(ValueError, "choose one of"):
            BD.get("cardboard")

    def test_defaults_dry_and_wet(self):
        wr = generate("wardrobe", {"width": 1200})
        mats = {m["material"] for m in wr["schedule"]["materials"]}
        self.assertTrue(any("BWR" in m for m in mats), mats)
        self.assertEqual(wr["spec"]["params"]["board_carcass"]["value"], "ply_bwr")
        kb = generate("kitchen_base", {"width": 600})
        self.assertEqual(kb["spec"]["params"]["board_carcass"]["value"], "ply_bwp")  # a sink base is wet
        self.assertTrue(any("BWP" in m["material"] for m in kb["schedule"]["materials"]))

    def test_a_chosen_board_and_thickness_reach_the_cutting_list(self):
        wr = generate("wardrobe", {"width": 1200, "board_carcass": "mdf_hmr", "carcass_thickness": 25})
        sides = [b for b in wr["schedule"]["cutting_list"] if b["part"].startswith("Side")]
        self.assertTrue(sides and all(b["thickness_mm"] == 25 and "HMR MDF" in b["material"] for b in sides), sides)
        self.assertEqual(wr["spec"]["params"]["board_carcass"]["source"], "user")
        self.assertAlmostEqual(wr["size_mm"][0], 1200, delta=1)  # still the asked width with thicker sides

    def test_unstocked_thickness_and_interior_board_in_a_wet_place(self):
        with self.assertRaisesRegex(ValueError, "stocked in"):
            generate("wardrobe", {"board_carcass": "hdf", "carcass_thickness": 18})
        kb = generate("kitchen_base", {"width": 600, "board_carcass": "particle"})
        self.assertTrue(any("wet location" in a for a in kb["spec"]["assumptions"]))


class FrontClearance(unittest.TestCase):
    """AI8: a mechanism's swept area is checked against the room, not only inside its own unit."""

    def _ops(self, template, gap):
        from architect_engine.furniture import geom as G
        tree = generate(template, {"width": 900} if template == "wardrobe" else {})["tree"]
        wall = G.box(-2000, -gap - 150, 0, 3000, -gap, 2800)  # a wall facing the unit's front (front at y = 0)
        return [{"op": "furniture", "name": template, "tree": tree, "at": [0, 0, 0], "rot": 0, "item": {"kind": "furniture"}},
                {"op": "solid", "name": "Wall", "category": "Wall - Masonry", "mesh": {"v": wall.v, "f": wall.f}, "at": [0, 0, 0], "rot": 0}]

    def test_a_shutter_swinging_into_a_wall_is_reported_and_a_clear_one_is_not(self):
        from architect_engine import cad_house as C
        near = C._fronts(self._ops("wardrobe", 300))
        self.assertTrue(near["fronts_blocked"] and all(b["by"] == ["Wall"] for b in near["fronts_blocked"]), near)
        self.assertIn("hinge", {b["kind"] for b in near["fronts_blocked"]})  # the shutters, and the drawers behind them
        far = C._fronts(self._ops("wardrobe", 1000))  # wider than a 450 mm shutter leaf
        self.assertEqual(far["fronts_blocked"], [])
        self.assertEqual(far["furniture_fronts"], near["furniture_fronts"])

    def test_a_hinged_sweep_is_the_whole_sector_not_spokes(self):
        import math
        from architect_engine import cad_house as C
        hinged = [x for x in C.front_sweeps(generate("wardrobe", {"width": 900})["tree"]) if x[1] == "hinge"]
        self.assertTrue(hinged)
        for name, _, sw, closed, _, _ in hinged:
            x0, y0, x1, y1 = closed.bounds
            w = max(x1 - x0, y1 - y0)  # the leaf's width: the sector's radius
            self.assertGreater(sw.difference(closed).area, 0.95 * math.pi * w * w * 90 / 360, name)

    def test_a_drawer_is_checked_through_its_pull_out(self):
        from architect_engine import cad_house as C
        sweeps = C.front_sweeps(generate("dresser")["tree"])
        self.assertTrue(sweeps and all(k == "slide" for _, k, *_ in sweeps))
        travel = max(sw.bounds[3] - sw.bounds[1] - (cl.bounds[3] - cl.bounds[1]) for _, _, sw, cl, _, _ in sweeps)
        self.assertGreater(travel, 300)  # pulled out most of its depth
        self.assertTrue(C._fronts(self._ops("dresser", 200))["fronts_blocked"])
        self.assertEqual(C._fronts(self._ops("dresser", 700))["fronts_blocked"], [])

    def test_the_validation_rule_reads_the_report(self):
        from architect_engine import validation as V
        r = V._clr3({"report": {"circulation": {"furniture_fronts": 2, "fronts_blocked": [{"item": "W", "front": "S", "by": ["Wall"]}]}}})
        self.assertFalse(r["ok"])
        self.assertIn("W / S: Wall", r["evidence"])


if __name__ == "__main__":
    unittest.main()
