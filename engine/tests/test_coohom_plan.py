"""I1: the house exported in Coohom's public floor-plan import schema, and read back (round trip)."""

import json
import unittest

from architect_engine import cad_house as H
from architect_engine import coohom_plan as C
from house_fixture import dump, profile


def _swing(h):
    """The world direction a door leaf swings to (unit, rounded): left of start -> end for LEFT."""
    dx, dy = h["end"]["x"] - h["start"]["x"], h["end"]["y"] - h["start"]["y"]
    L = (dx * dx + dy * dy) ** 0.5
    s = 1 if h["openSide"] == "LEFT" else -1
    return (round(-dy / L * s), round(dx / L * s))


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

    def test_house_from_coohom_plan(self):
        """export -> JSON -> to_build -> build: the same walls, rooms (type and area), doors, windows and door swings.
        A Coohom floor plan carries no stairs and no furniture, so those are the only parts that differ."""
        data = json.loads(json.dumps(self.out["coohom"]))
        dump_, prof = C.to_build(data["plans"], passages=data["passages"])
        b = H.build(dump_, prof)
        a = self.out
        self.assertEqual(b["report"]["walls"], a["report"]["walls"])
        rooms = lambda o: sorted((r["storey"], r["type"], r["area_m2"]) for r in o["report"]["rooms"])  # noqa: E731
        self.assertEqual(rooms(b), rooms(a))
        tags = lambda o, t: sum(op.get("tag") == t for op in o["operations"])  # noqa: E731
        for t in ("AI Doors", "AI Windows", "AI Walls"):
            self.assertEqual(tags(b, t), tags(a, t), t)
        self.assertEqual(tags(b, "AI Stairs"), 0)
        self.assertEqual(prof["unbuilt"], [])
        for pa, pb in zip(a["coohom"]["plans"], b["coohom"]["plans"]):  # door swings: the same side at every hole
            self.assertEqual(len(pa["holes"]), len(pb["holes"]))
            sides = lambda pl: sorted((round((h["start"]["x"] + h["end"]["x"]) / 2, 2), round((h["start"]["y"] + h["end"]["y"]) / 2, 2),  # noqa: E731
                                       _swing(h)) for h in pl["holes"] if "DOOR" in h["type"])
            self.assertEqual(sides(pa), sides(pb))

    def test_job_from_coohom_file(self):
        """The engine job builds from a saved Coohom JSON and leaves its dump and profile beside it for rebuilds."""
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "plan.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.out["coohom"], f)
            out = H.job({"coohom_path": path})
            info = out["coohom_import"]
            self.assertEqual(info["floors"], 2)
            self.assertTrue(os.path.isfile(info["dump_path"]) and os.path.isfile(info["profile_path"]))
            again = H.job({"dump_path": info["dump_path"], "profile_path": info["profile_path"]})  # a rebuild reads them
            self.assertEqual(len(again["operations"]), len(out["operations"]))

    def test_curved_walls_listed_not_built(self):
        plan = {"height": 2.8, "walls": [{"start": {"x": 0, "y": 0}, "end": {"x": 4, "y": 0}, "thickness": 0.2},
                                         {"start": {"x": 0, "y": 0}, "end": {"x": 0, "y": 4}, "type": "ARC", "bulge": 0.5, "thickness": 0.2}]}
        _, prof = C.to_build([plan])
        self.assertEqual(len(prof["unbuilt"]), 1)

    def test_load_rejects_bad_enums(self):
        with self.assertRaises(ValueError):
            C.load({"holes": [{"type": "POCKET", "start": {"x": 0, "y": 0}, "end": {"x": 1, "y": 0}, "height": 2, "groundClearance": 0}]})
        with self.assertRaises(ValueError):
            C.load({"rooms": [{"roomTypeId": 15, "position": {"x": 0, "y": 0}}]})  # 15 is not in the documented enum
        self.assertEqual(C.load({"rooms": [{"position": {"x": 1, "y": 2}}]})["rooms"][0]["type"], "room")  # roomTypeId is optional


if __name__ == "__main__":
    unittest.main()
