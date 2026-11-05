import unittest

from architect_engine.furniture.catalog import TEMPLATES, generate, tree_bounds
from architect_engine.furniture.parts import walk


def roles(tree):
    return [n["role"] for n, _ in walk(tree)]


class FurnitureTest(unittest.TestCase):
    def test_every_template_every_lod_builds_valid_solids(self):
        for t in TEMPLATES:
            faces = []
            for lod in (1, 2, 3):
                r = generate(t, lod=lod)  # generate() itself raises on any open / inward mesh or budget overrun
                faces.append(r["faces"])
                self.assertTrue(r["spec"]["params"], t)
                self.assertTrue(all(p["source"] in ("user", "project", "standard", "design", "assumed")
                                    for p in r["spec"]["params"].values()), t)
            self.assertEqual(faces, sorted(faces), f"{t}: detail must grow with LOD")

    def test_sofa_has_real_upholstery_components(self):
        r = generate("sofa_straight", {"seats": 3})
        rs = roles(r["tree"])
        for needed in ("leg", "upholstered frame", "arm", "seat cushion", "back cushion"):
            self.assertIn(needed, rs)
        self.assertEqual(rs.count("seat cushion"), 3)
        legs = [n for n, _ in walk(r["tree"]) if n["role"] == "leg"]
        self.assertEqual(len({n["key"] for n in legs}), 1, "all legs share one definition")
        self.assertEqual(r["spec"]["params"]["seat_height"]["source"], "standard")
        self.assertTrue(r["spec"]["assumptions"], "unknown frame construction must be declared")
        self.assertEqual(r["schedule"]["upholstery"]["basis"], "estimate")

    def test_l_sofa_footprint(self):
        r = generate("sofa_l", {"width": 3000, "return_length": 1800})
        lo, hi = tree_bounds(r["tree"])
        self.assertAlmostEqual(hi[0] - lo[0], 3000, delta=1)
        self.assertAlmostEqual(hi[1] - lo[1], 1800, delta=1)
        self.assertEqual(r["spec"]["params"]["width"]["source"], "user")

    def test_bed_sizes_from_standards_and_custom(self):
        q = generate("bed", {"size": "queen"})
        self.assertEqual(q["spec"]["params"]["mattress_width"], {"value": 1524.0, "source": "standard", "note": "beds.sizes_mm.queen.0"})
        rs = roles(q["tree"])
        for needed in ("mattress", "pillow", "bedding", "headboard", "leg"):
            self.assertIn(needed, rs)
        with self.assertRaises(ValueError):
            generate("bed", {"size": "custom"})  # custom needs real mattress dimensions: never guessed
        c = generate("bed", {"size": "custom", "mattress_width": 1700, "mattress_length": 2000})
        self.assertEqual(c["spec"]["params"]["mattress_width"]["source"], "user")

    def test_project_override_beats_preset(self):
        r = generate("sofa_straight", overrides={"sofa": {"seat_height_mm": 450}})
        self.assertEqual(r["spec"]["params"]["seat_height"], {"value": 450.0, "source": "project", "note": "sofa.seat_height_mm"})

    def test_wardrobe_is_panel_built_with_exact_cutting_list(self):
        r = generate("wardrobe", {"width": 1800, "height": 2100, "depth": 600})
        cl = {b["part"]: b for b in r["schedule"]["cutting_list"]}
        side = cl["Side - left"]
        self.assertEqual((side["thickness_mm"], side["length_mm"], side["width_mm"]), (18, 2100, 582))  # 600 - 18 shutter
        backs = [b for p, b in cl.items() if p.startswith("Back")]
        self.assertEqual(len(backs), 2)  # 1764 mm back is wider than a sheet: split at the partition
        self.assertTrue(all(b["thickness_mm"] == 8 and b["width_mm"] <= 1220 and b["length_mm"] <= 2440 for b in backs))
        hinges = sum(h["qty"] for h in r["schedule"]["hardware"] if "hinge" in h["item"])
        self.assertEqual(hinges, 4 * 4)  # 4 shutters x 4 hinges (shutter height 1997 mm <= 2000)
        self.assertTrue(any("runner" in h["item"] for h in r["schedule"]["hardware"]))
        mats = r["schedule"]["materials"]
        self.assertTrue(all(m["basis"] == "fabrication" and m["sheets_basis"] == "estimate" for m in mats))
        self.assertIn("hanging rod", roles(r["tree"]))

    def test_f0_f3_corrections_keep_sizes_and_fit_sheets(self):
        # overall sizes of the 16 review prototypes before the correction milestone (must not change)
        before = [("bed", {}, (1604, 2121, 1050)), ("bed", {"bed_type": "upholstered", "headboard": "curved"}, (1674, 2191, 1050)),
                  ("bed", {"bed_type": "storage", "headboard": "panel", "size": "king"}, (1909, 2086, 1050)),
                  ("wardrobe", {}, (1800, 634, 2100)), ("bedside", {}, (450, 430, 500)), ("dresser", {}, (1200, 484, 760)),
                  ("dining_table", {}, (1800, 900, 750)), ("dining_table", {"shape": "round", "seats": 4}, (900, 900, 750)),
                  ("dining_chair", {}, (450, 509, 902)), ("dining_chair", {"back": "slats", "seat": "wood", "leg_style": "turned"}, (450, 509, 902)),
                  ("tv_unit", {}, (1800, 418, 450)), ("kitchen_base", {"drawers": 3}, (600, 620, 850)), ("kitchen_wall", {}, (600, 368, 700)),
                  ("sofa_straight", {}, (2120, 900, 820)), ("armchair", {"arm_style": "rounded"}, (1040, 900, 820)), ("sofa_l", {}, (2700, 1700, 820))]
        for t, p, size in before:
            r = generate(t, p)
            self.assertEqual(tuple(round(x) for x in r["size_mm"]), size, (t, p))
            for b in r["schedule"]["cutting_list"]:
                if "Solid wood" not in b["material"] and b["part"] != "Table top":
                    self.assertTrue(b["length_mm"] <= 2440 and b["width_mm"] <= 1220, (t, b["part"]))
        st = generate("bed", {"bed_type": "storage", "headboard": "panel", "size": "king"})
        hw = {h["item"]: h for h in st["schedule"]["hardware"]}
        self.assertTrue(hw["Gas lift pair (bed storage)"]["modelled"])
        self.assertFalse(hw["Bed storage hinge pair"]["modelled"])  # listed for purchase only
        self.assertIn("Cross batten 1", {b["part"] for b in st["schedule"]["cutting_list"]})

    def test_f2_casework_family_and_dining(self):
        for t in ("bedside", "dresser", "tv_unit", "kitchen_base", "kitchen_wall"):
            r = generate(t)
            self.assertTrue(r["schedule"]["cutting_list"], t)
            self.assertTrue(any(m["basis"] == "fabrication" for m in r["schedule"]["materials"]), t)
        k = generate("kitchen_base", {"drawers": 3})
        self.assertEqual(sum(h["qty"] for h in k["schedule"]["hardware"] if "runner" in h["item"]), 3)
        self.assertEqual(k["size_mm"][2], 850.0)  # counter height from the India preset incl. 20 mm top
        t = generate("dining_table", {"seats": 8})
        self.assertEqual(t["spec"]["params"]["length"]["value"], 2400.0)  # 4 per side x 600 mm
        c = generate("dining_chair")
        self.assertEqual(c["spec"]["params"]["seat_height"]["source"], "standard")
        self.assertIn("leg", roles(c["tree"]))

    def test_styles_change_construction_and_user_values_win(self):
        from architect_engine.furniture.catalog import variations
        from architect_engine.furniture.styles import STYLES
        modern = generate("sofa_straight", style="modern")
        neo = generate("sofa_straight", style="neoclassical")
        self.assertNotEqual(modern["spec"]["params"]["leg_style"]["value"], neo["spec"]["params"]["leg_style"]["value"])
        self.assertEqual(modern["spec"]["params"]["leg_style"]["source"], "style")
        mine = generate("sofa_straight", {"leg_style": "turned", "width": 2400}, style="modern")
        self.assertEqual(mine["spec"]["params"]["leg_style"]["source"], "user")
        for t in TEMPLATES:
            for s in STYLES:
                vs = variations(t, {"width": 2000} if t in ("wardrobe", "tv_unit", "dresser") else {}, 1, s, 3)
                self.assertEqual(len(vs), 3)
                picks = [tuple(sorted((k, str(p["value"])) for k, p in v["spec"]["params"].items() if p["source"] == "style")) for v in vs]
                self.assertEqual(len(set(picks)), 3, (t, s, "three different variations"))
                if t in ("wardrobe", "tv_unit", "dresser"):
                    self.assertTrue(all(abs(v["size_mm"][0] - 2000) < 1 for v in vs), (t, s))  # dimensions preserved

    def test_catalog_lists_forms_and_finishes(self):
        from architect_engine.furniture.catalog import catalog
        c = catalog()
        self.assertEqual(len(c["templates"]), len(TEMPLATES))
        self.assertTrue(all(t["fields"] and t["roles"] for t in c["templates"]))
        self.assertIn("japandi", c["styles"])

    def test_invalid_input_is_refused(self):
        with self.assertRaises(ValueError):
            generate("sofa_straight", {"width": 300})
        with self.assertRaises(ValueError):
            generate("wardrobe", {"handle_style": "laser"})
        with self.assertRaises(ValueError):
            generate("nope")


if __name__ == "__main__":
    unittest.main()
