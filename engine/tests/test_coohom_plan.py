"""I1: the house exported in Coohom's public floor-plan import schema, and read back (round trip)."""

import json
import unittest

from architect_engine import cad_house as H
from architect_engine import coohom_plan as C
from house_fixture import dump, profile


class CoohomPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = H.build(dump(), profile())

    def test_export_schema(self):
        plans = self.out["coohom"]["plans"]
        self.assertEqual(len(plans), len(self.out["storeys"]))
        json.dumps(plans)  # a JSON body as sent to the import endpoint
        for pl in plans:
            self.assertTrue(pl["walls"] and pl["rooms"] and pl["holes"])
            self.assertTrue(all(h["type"] in C.HOLE_TYPES for h in pl["holes"]))
            self.assertTrue(all(r["roomTypeId"] in C.COOHOM_ROOM_TYPES for r in pl["rooms"]))
            self.assertTrue(all(0.05 <= w["thickness"] <= 0.7 for w in pl["walls"]))  # metres
        self.assertEqual(self.out["coohom"]["unmapped"], [])

    def test_round_trip(self):
        for pl, st in zip(self.out["coohom"]["plans"], self.out["storeys"]):
            back = C.load(json.loads(json.dumps(pl)))
            self.assertEqual((len(back["walls"]), len(back["holes"])), (len(pl["walls"]), len(pl["holes"])))
            self.assertAlmostEqual(back["walls"][0]["thickness"], pl["walls"][0]["thickness"] * 1000, places=3)
            ours = [r for r in self.out["report"]["rooms"] if r["storey"] == st["name"]]
            self.assertEqual([r["type"] for r in back["rooms"]],
                             ["room" if r["type"] in ("garage", "shaft") else r["type"] for r in ours])
            for h in back["holes"]:  # every hole sits on a wall across its own opening
                self.assertTrue(any(w["start"] == h["start"] and w["end"] == h["end"] for w in back["walls"]))

    def test_load_rejects_bad_enums(self):
        with self.assertRaises(ValueError):
            C.load({"holes": [{"type": "POCKET", "start": {"x": 0, "y": 0}, "end": {"x": 1, "y": 0}, "height": 2, "groundClearance": 0}]})
        with self.assertRaises(ValueError):
            C.load({"rooms": [{"roomTypeId": 15, "position": {"x": 0, "y": 0}}]})  # 15 is not in the documented enum
        self.assertEqual(C.load({"rooms": [{"position": {"x": 1, "y": 2}}]})["rooms"][0]["type"], "room")  # roomTypeId is optional


if __name__ == "__main__":
    unittest.main()
