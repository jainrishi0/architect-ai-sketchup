"""Premium 3BHK features (2026-11-10): island, wall panelling, Art Deco feature wall, track light, the concept, the
generator clamp, double doors to 1800 mm, and the new room types."""

import unittest

from architect_engine import arch_treatments as AT, cad_house, concepts, design_spec as DS
from architect_engine.furniture import fixtures as FX
from architect_engine.furniture.catalog import tree_bounds


def meshes(t):
    out = list(t["meshes"])
    for c in t["children"]:
        out += meshes(c)
    return out


def closed(m):
    e = {}
    for f in m["f"]:
        for a, b in zip(f, f[1:] + f[:1]):
            e[(a, b)] = e.get((a, b), 0) + 1
    return all(c == 1 and e.get((b, a)) == 1 for (a, b), c in e.items())


class Fixtures(unittest.TestCase):
    def test_new_fixtures_are_watertight_and_sized(self):
        for t, lo_hi in ((FX.kitchen_island(2400, 1000), None), (FX.wall_mouldings(3000, 3000), None),
                         (FX.deco_panels(3600, 3000), ([0, -9, 0], [3600, 20, 2980])), (FX.track_light(3000), None)):
            self.assertTrue(all(closed(m) for m in meshes(t)), t["name"])
            if lo_hi:
                lo, hi = tree_bounds(t)
                self.assertEqual([round(v) for v in lo], lo_hi[0])
                self.assertEqual([round(v) for v in hi], lo_hi[1])

    def test_island_has_stools_on_the_bar_side(self):
        t = FX.kitchen_island(2400, 1000)
        lo, hi = tree_bounds(t)
        self.assertGreater(hi[1], 1000)  # stools stand beyond the 1000 mm body, on the breakfast-bar side

    def test_deco_panels_inlays_between_panels(self):
        t = FX.deco_panels(3600, 3000)  # 6 panels of ~590 mm: 12 panel halves and 5 inlays
        self.assertEqual(len(meshes(t)), 17)


class Walls(unittest.TestCase):  # the owner's references: niche walls and timber wainscot
    def test_niche_wall_and_wainscot_are_watertight_and_proportioned(self):
        n = FX.niche_wall(8000, 3000)
        w = FX.wainscot(4000, 3000)
        for t in (n, w, FX.niche_wall(1500, 2700)):
            self.assertTrue(all(closed(m) for m in meshes(t)), t["name"])
        lo, hi = tree_bounds(n)
        self.assertEqual([round(lo[0]), round(hi[0]), round(hi[1])], [0, 8000, 20])  # the span's length, back on the wall face
        self.assertEqual(round(hi[2]), 2980)  # a shadow gap under the ceiling
        names = [c["name"] for c in n["children"]]
        self.assertEqual(names[:4], ["Veneer panels", "Niche backs", "Divider strips", "Niche shelves"])
        self.assertEqual(len(n["children"][1]["meshes"]), 3)  # 8 m: three niches between four panels
        self.assertEqual(round(tree_bounds(w)[1][2]), 1000)  # a third of a 3 m wall

    def test_every_panel_style_has_a_generator(self):
        self.assertEqual(set(cad_house.PANEL_STYLES), set(DS.PANELS))
        for plain, feat in cad_house.PANEL_STYLES.values():
            for f in (plain, feat):
                # built by arch_treatments when it knows the name, else by a fixtures function (cad_house panel dispatch)
                self.assertTrue(f is None or ((f in AT.TREATMENTS or hasattr(FX, f)) and f in cad_house.PANEL_NAMES), f)


class Concept(unittest.TestCase):
    def test_art_deco_concept_sets_panels_and_validates(self):
        d = concepts.apply("art_deco_neoclassical")
        self.assertEqual(d["style"], "neoclassical")
        self.assertEqual(d["room_types"]["bedroom"]["panels"], "art_deco")
        self.assertEqual(d["room_types"]["dining"]["panels"], "neoclassical")
        self.assertIsNone(d["room_types"]["kitchen"]["panels"])
        self.assertEqual(d["room_types"]["theatre"]["walls"], "fabric_charcoal")

    def test_panels_validation(self):
        with self.assertRaises(ValueError):
            DS.validate({"version": 1, "room_types": {"living": {"panels": "gothic"}}})
        for t in ("wardrobe", "theatre", "utility", "pantry"):
            self.assertIn(t, DS.ROOM_TYPES)


class Generator(unittest.TestCase):
    def test_out_of_range_parameters_are_clamped_and_noted(self):
        cad_house._GEN_NOTES.clear()
        r, _item = cad_house._gen("bedside", {"width": 5000}, 1)
        self.assertLessEqual(r["size_mm"][0], 900)
        self.assertTrue(cad_house._GEN_NOTES and "width" in cad_house._GEN_NOTES[0])


class Plan(unittest.TestCase):
    def test_premium_plan_passes_its_own_checks(self):  # the plan data (tools/premium_3bhk.py) after the v5 review
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        import premium_3bhk as P

        res, _depth, _carpet = P.checks()
        self.assertEqual([n for n, ok, _ in res if not ok], [])
        self.assertGreaterEqual(len(res), 105)


if __name__ == "__main__":
    unittest.main()
