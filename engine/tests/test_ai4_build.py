"""AI4 NL: the room-level decisions a plan writes (design.rooms[rid] light / furniture / materials) built by cad_house on the
synthetic two-storey house: pieces removed, decor added, every lamp given the asked colour, fewer downlights when dim, a
model material on the floor, and every structural part unchanged."""

import unittest

from architect_engine import cad_house as H
from house_fixture import dump, profile

ROOM = "G-R3"  # the living room
DESIGN = {"rooms": {ROOM: {"furniture": {"remove": ["sofa", "coffee table"], "add": ["mirror"]}, "light": {"kelvin": 3000, "level": "dim"},
                           "materials": {"floor": "Architextures Oak Herringbone 01", "walls": "AmbientCG Plaster 003"}},
                    # the review's cases: a patterned floor (a furniture op, not a slab) and a feature wall (built by the panels pass)
                    "F-R1": {"floor_pattern": "herringbone", "wall_feature": {"side": "longest", "finish": "walnut_panel"},
                             "materials": {"floor": "Cosmos Walnut Parquet", "feature_wall": "Architextures Fluted Oak"},
                             "sources": {"floor_pattern": "user", "wall_feature": "user"}}}}


def in_room(ops, rid):
    return [o for o in ops if len(o.get("path") or []) > 1 and (o["path"][1] or {}).get("room_id") == rid]


def structure(ops):
    return sorted(o["name"] for o in ops if H._structural(o["name"]) and " - " not in o["name"])


class RoomLevelBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = H.build(dump(), profile())["operations"]
        out = H.build(dump(), profile(), design=DESIGN)
        cls.ops, cls.rep = out["operations"], out["report"]

    def test_pieces_removed_and_added(self):
        before = {o["name"] for o in in_room(self.base, ROOM)}
        after = {o["name"] for o in in_room(self.ops, ROOM)}
        self.assertTrue(any("sofa" in n.lower() for n in before), before)
        self.assertFalse(any("sofa" in n.lower() or "coffee table" in n.lower() for n in after), after)
        self.assertEqual(sorted(self.rep["ai4_rooms"][ROOM]["removed"]), sorted(n for n in before if "sofa" in n.lower() or "coffee table" in n.lower()))
        self.assertTrue(any("mirror" in n.lower() for n in after) or "living: mirror" in self.rep["decor"]["no_room_for"], self.rep["decor"])

    def test_every_lamp_has_the_colour_and_dim_means_fewer(self):
        lamps = [o for o in in_room(self.ops, ROOM) if (o.get("item") or {}).get("kind") == "lighting"]
        self.assertTrue(lamps)
        self.assertTrue(all(o["item"]["kelvin"] == 3000 for o in lamps))
        n0 = sum(1 for o in in_room(self.base, ROOM) if o["name"].startswith("Downlight"))
        n1 = sum(1 for o in in_room(self.ops, ROOM) if o["name"].startswith("Downlight"))
        self.assertLess(n1, n0)

    def test_model_materials_on_floor_and_walls(self):
        floor = next(o for o in in_room(self.ops, ROOM) if o["name"].startswith("Floor finish"))
        self.assertEqual((floor["material"]["name"], floor["material"]["model_material"]), ("Architextures Oak Herringbone 01", True))
        wall = next(o for o in in_room(self.ops, ROOM) if o["name"].startswith("Wall finish"))
        self.assertTrue(any((c.get("material") or {}).get("name") == "AmbientCG Plaster 003" for c in wall["tree"]["children"]))
        other = next(o for o in in_room(self.ops, "G-R1") if o["name"].startswith("Floor finish"))
        self.assertFalse(other["material"].get("model_material"))  # only the room asked about

    def test_patterned_floor_and_feature_wall_take_the_model_material(self):
        mine = in_room(self.ops, "F-R1")
        names = lambda o: {n["material"]["name"] for n, _ in H.P.walk(o["tree"]) if n.get("material")} if "tree" in o else {o["material"]["name"]}  # noqa: E731
        floors = [o for o in mine if o["name"].startswith("Floor finish")]
        lining = next(o for o in mine if o["name"].startswith("Wall finish"))
        self.assertTrue(floors, [o["name"] for o in mine])
        self.assertTrue(all(names(o) == {"Cosmos Walnut Parquet"} for o in floors), [names(o) for o in floors])
        # the lining's feature wall (walnut panelling) takes the feature material; its other walls keep their paint
        self.assertIn("Architextures Fluted Oak", names(lining))
        self.assertGreater(len(names(lining)), 1, names(lining))
        self.assertNotIn("not_applied", self.rep["ai4_rooms"]["F-R1"])

    def test_what_cannot_be_applied_is_reported(self):
        out = H.build(dump(), profile(), design={"rooms": {"F-R2": {"materials": {"feature_wall": "X"}}}})
        self.assertIn("feature_wall material: this room has no feature wall finish to paint", out["report"]["ai4_rooms"]["F-R2"]["not_applied"])

    def test_structure_and_other_rooms_unchanged(self):
        self.assertEqual(structure(self.ops), structure(self.base))
        for rid in ("G-R1", "G-R2", "F-R2", "F-R3"):
            self.assertEqual(sorted(o["name"] for o in in_room(self.ops, rid)), sorted(o["name"] for o in in_room(self.base, rid)), rid)



class MainFurniture(unittest.TestCase):
    """AI4: main pieces added where they fit (clear of doors, windows and furniture) or refused with the reason; the owner's own
    library models used; every structural part unchanged."""

    @classmethod
    def setUpClass(cls):
        from architect_engine import ai4_furniture as AF
        cls.AF = AF
        cls.base = H.build(dump(), profile())["operations"]
        cls.design = {"rooms": {"F-R1": {"furniture": {"add": ["wardrobe", "bookcase", "side table"], "remove": ["bedside"]}},
                                "F-R2": {"furniture": {"add": ["bed"]}},
                                "G-R3": {"furniture": {"add": ["armchair", "coffee table"], "use": {"sofa": "sofa/grey.skp"}}}}}
        out = H.build(dump(), profile(), design=cls.design)
        cls.ops, cls.rep = out["operations"], out["report"]
        cls.rooms = {r["id"]: r for r in cls.rep["rooms"]}

    def new_names(self, rid):
        return sorted({o["name"] for o in in_room(self.ops, rid)} - {o["name"] for o in in_room(self.base, rid)})

    def test_wardrobe_added_inside_the_room_and_clear_of_furniture(self):
        from shapely.geometry import Polygon
        names = self.new_names("F-R1")
        self.assertTrue(any(n.startswith("Wardrobe") for n in names), (names, self.rep["ai4_rooms"]["F-R1"]))
        room = Polygon(self.rooms["F-R1"]["outline"])
        mine = [o for o in in_room(self.ops, "F-R1") if o["op"] == "furniture" and "tree" in o]
        new = [o for o in mine if o["name"].startswith(("Wardrobe", "Bookcase", "Side table"))]
        self.assertTrue(new)
        for o in new:
            fp, zl, zh = self.AF.op_footprint(o)
            self.assertTrue(room.buffer(1).contains(fp), (o["name"], fp.bounds, room.bounds))
            for q in mine:
                if q is o or q["name"].startswith(self.AF._NOT_BLOCKS) or (q.get("item") or {}).get("kind") in self.AF.KIND_ITEMS:
                    continue
                f2, l2, h2 = self.AF.op_footprint(q)
                if l2 < zh and h2 > zl + 60:
                    self.assertLess(fp.intersection(f2).area, 1.0, (o["name"], q["name"]))

    def test_bedside_removed_in_the_same_request(self):
        self.assertFalse(any("bedside" in o["name"].lower() for o in in_room(self.ops, "F-R1")))
        self.assertTrue(any("bedside" in o["name"].lower() for o in in_room(self.base, "F-R1")))

    def test_armchair_and_coffee_table_added_near_the_sofa(self):
        names = self.new_names("G-R3")
        self.assertTrue(any(n.startswith("Armchair") for n in names), names)
        self.assertTrue(any(n.startswith("Coffee table") for n in names), names)

    def test_a_piece_that_does_not_belong_is_refused_with_the_reason(self):
        r = self.rep["ai4_rooms"]["F-R2"]["refused"][0]
        self.assertEqual(r["piece"], "bed")
        self.assertIn("bathroom", r["reason"])
        self.assertFalse(any(o["name"].lower().startswith(("custom bed", "bed")) for o in in_room(self.ops, "F-R2")))

    def test_a_piece_that_does_not_fit_is_refused_not_squeezed(self):
        out = H.build(dump(), profile(), design={"rooms": {"F-R1": {"furniture": {"add": ["wardrobe"] * 12}}}})
        rec = out["report"]["ai4_rooms"]["F-R1"]
        added = [n for n in rec["added"] if n.startswith("Wardrobe")]
        self.assertTrue(0 < len(added) < 12, rec)
        self.assertTrue(rec["refused"] and all(r["reason"].startswith("no free place") for r in rec["refused"]), rec["refused"])
        self.assertEqual(structure(out["operations"]), structure(self.base))

    def test_door_swing_and_windows_are_kept_clear(self):
        AF = self.AF
        room = [(0, 0), (4000, 0), (4000, 3000), (0, 3000)]
        door = {"kind": "door", "a": (100, 0), "b": (1000, 0), "c": (1000, 150), "d": (100, 150), "centre": (550, 75), "width": 900}
        win = {"kind": "window", "a": (0, 1000), "b": (0, 2000), "c": (150, 2000), "d": (150, 1000), "centre": (75, 1500), "width": 1000}
        c, back, why = AF.fit("wardrobe", 1200, 600, room, [door, win], [], 1.0, None, (0, 2100))
        self.assertIsNone(why)
        rect = AF.footprint(1200, 600, c, back)
        self.assertEqual(rect.intersection(AF.door_swings([door], AF.Polygon(room))[0]).area, 0)
        self.assertEqual(rect.intersection(AF.window_polys([win])[0]).area, 0)  # a tall piece never covers a window
        full = [(AF.Polygon([(0, 0), (4000, 0), (4000, 3000), (0, 3000)]), 0, 2000)]
        c, back, why = AF.fit("wardrobe", 1200, 600, room, [door, win], full, 1.0, None, (0, 2100))
        self.assertIsNone(c)
        self.assertTrue(why.startswith("no free place"))

    def test_structure_and_other_rooms_unchanged(self):
        self.assertEqual(structure(self.ops), structure(self.base))
        for rid in ("G-R1", "G-R2", "F-R3"):
            self.assertEqual(sorted(o["name"] for o in in_room(self.ops, rid)), sorted(o["name"] for o in in_room(self.base, rid)), rid)

    def test_owner_library_sofa_stands_in_for_the_rooms_sofa(self):
        from architect_engine import models as M
        self.assertEqual(self.rep["ai4_rooms"]["G-R3"]["use"], {"sofa": "sofa/grey.skp"})
        ops = H.build(dump(), profile(), design=self.design)["operations"]
        lib = [{"kind": "sofa", "path": "X:/lib/sofa/grey.skp", "w": 2000, "d": 900, "h": 800, "faces": 100},
               {"kind": "sofa", "path": "X:/lib/sofa/other.skp", "w": 2100, "d": 950, "h": 820, "faces": 100}]
        rep = M.apply(ops, lib)
        sofas = [o for o in ops if o["name"].lower().endswith("sofa") and "model" in o]
        self.assertEqual([o["model"]["path"] for o in sofas], ["X:/lib/sofa/grey.skp"])  # that file, not the closer-sized one
        self.assertEqual(rep["owner"], {"used": 1, "refused": []})
        self.assertFalse(any("_use" in o for o in ops))

    def test_owner_model_missing_from_the_library_is_reported(self):
        from architect_engine import models as M
        ops = H.build(dump(), profile(), design=self.design)["operations"]
        rep = M.apply(ops, [{"kind": "sofa", "path": "X:/lib/sofa/other.skp", "w": 2100, "d": 950, "h": 820, "faces": 100}])
        self.assertEqual(rep["owner"]["used"], 0)
        self.assertIn("not in the model library", rep["owner"]["refused"][0])
        self.assertEqual(M.apply(H.build(dump(), profile(), design=self.design)["operations"], [])["owner"]["refused"], ["sofa/grey.skp: the model library is empty"])

    def test_use_adds_the_piece_only_in_its_home_room_type(self):
        d = {"rooms": {"G-R3": {"furniture": {"remove": ["sofa"], "use": {"sofa": "sofa/grey.skp"}}}, "F-R1": {"furniture": {"use": {"sofa": "sofa/grey.skp"}}}}}
        rep = H.build(dump(), profile(), design=d)["report"]["ai4_rooms"]
        self.assertTrue(any(n.endswith("sofa") for n in rep["G-R3"].get("added", [])), rep["G-R3"])  # a living room without a sofa gets one
        self.assertNotIn("added", rep["F-R1"])  # a bedroom does not
        self.assertIn("no sofa", rep["F-R1"]["not_applied"][0])

    def test_design_spec_and_builder_agree_on_the_main_pieces(self):
        from architect_engine import design_spec as DS
        self.assertEqual(sorted(DS.MAIN_ADD), sorted(self.AF.MAIN))
        DS.validate({"rooms": {"G-R3": {"furniture": {"add": ["sofa", "bed"], "use": {"sofa": "sofa/My Grey (2).skp"}}}}})


if __name__ == "__main__":
    unittest.main()
