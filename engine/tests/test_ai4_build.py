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


if __name__ == "__main__":
    unittest.main()
