"""One-click house: the drawing profile worked out from the plan itself must match the hand-written profile of the
synthetic plan (storeys, alignment, every furniture block), and the house built from it must equal the hand-profile
house where the plan carries the information."""

import json
import os
import tempfile
import unittest

from architect_engine import cad_house as H
from architect_engine import cad_profile as CP
from house_fixture import DX, dump, profile


class AutoProfileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.auto, cls.report = CP.auto_profile(dump())

    def test_storeys_and_alignment(self):
        st = self.auto["storeys"]
        self.assertEqual([(s["name"], s["hatch"], s["dx"], s["z"]) for s in st], [("Ground", "Component#1", 0, 0), ("First", "Component#2", -DX, 3000)])
        self.assertEqual(self.auto["root_block"], "house.dwg")

    def test_every_block_classified_like_the_hand_profile(self):
        self.assertEqual(self.auto["blocks"], {**profile()["blocks"]})
        for row in self.report["blocks"]:
            self.assertTrue(row["basis"], row)

    def test_no_stairs_layer_means_no_guessed_stair(self):
        self.assertNotIn("stairs", self.auto)
        self.assertFalse(self.report["stairs"]["found"])

    def test_house_from_auto_profile(self):
        auto_house = H.build(dump(), self.auto)
        hand = profile()
        hand.pop("stairs")  # the synthetic plan draws no stair lines, so a stair can only come from a hand profile
        hand_house = H.build(dump(), {**hand, "room_types": {}, "wall_standard": self.auto["wall_standard"]})  # no room texts; same wall standard
        self.assertEqual(self.auto["wall_standard"], {"exterior_mm": 230, "interior_mm": 150, "keep_above_mm": 200})  # the owner's standard
        self.assertEqual(auto_house["report"]["placed"], hand_house["report"]["placed"])
        self.assertEqual(len(auto_house["operations"]), len(hand_house["operations"]))

    def test_room_names_from_texts(self):
        d = dump()
        d["texts"] = [{"text": "KITCHEN", "tag": "text", "at": [7500, 2000, 0]}, {"text": "Study room", "tag": "text", "at": [DX + 2500, 2000, 0]}]
        prof, rep = CP.auto_profile(d)
        self.assertEqual(prof["room_types"], {"kitchen": [["Ground", 7500, 2000]], "study": [["First", 2500, 2000]]})
        out = H.build(d, prof)
        self.assertGreaterEqual(out["report"]["placed"].get("kitchen units", 0), 8)

    def test_job_writes_the_auto_profile_beside_the_dump(self):
        with tempfile.TemporaryDirectory() as tmp:
            dp = os.path.join(tmp, "plan.sketchup_import.json")
            with open(dp, "w", encoding="utf-8") as f:
                json.dump(dump(), f)
            out = H.job({"dump_path": dp, "auto_profile": True})
            self.assertEqual(out["profile_path"], os.path.join(tmp, "plan.auto_profile.json"))
            self.assertTrue(os.path.isfile(out["profile_path"]))
            self.assertIn("profile_report", out)
            self.assertGreater(len(out["operations"]), 150)

    def test_room_uses_from_plan_context(self):
        """No room names in the plan: the unfurnished room joined to the dining room is the kitchen (inferred, with its
        kitchen units); every inferred use says so."""
        out = H.build(dump(), self.auto)
        rooms = {r["type"]: r for r in out["report"]["rooms"]}
        self.assertEqual(rooms["kitchen"]["type_source"], "inferred: next to the dining room")
        self.assertGreaterEqual(out["report"]["placed"].get("kitchen units", 0), 8)

    def test_more_block_kinds_and_stated_skips(self):
        def ins(block, x0, y0, x1, y1):
            return {"block": block, "tag": "furniture", "path": "house.dwg#0", "world_mm": [[x0, y0, 0], [x1, y1, 0]], "rot_deg": 0, "mirrored": False}
        blocks, rows = CP._classify([
            ins("sofa 3", 0, 0, 2000, 900), ins("Component#2", 0, 1100, 1880, 1554),  # long low unit beside the sofa: TV unit
            ins("Component#3", 5000, 0, 6800, 600),     # 1800 x 600 alone: wardrobe
            ins("t", 9000, 0, 9450, 680), ins("Component#4", 9500, 0, 10200, 700),  # square tray beside the WC: shower
            ins("Component#5", 12000, 0, 15500, 2500),  # room-sized: rug
            ins("My Almirah", 20000, 0, 21500, 600)])
        by = {r["block"]: r for r in rows}
        self.assertEqual((blocks["Component#2"], blocks["Component#3"], blocks["My Almirah"]), ("tv_unit", "wardrobe", "wardrobe"))
        self.assertEqual((by["Component#4"]["kind"], by["Component#5"]["kind"]), ("skip", "skip"))
        self.assertIn("shower", by["Component#4"]["basis"])
        self.assertIn("rug", by["Component#5"]["basis"])

    def test_no_wall_hatch_is_an_error(self):
        with self.assertRaises(ValueError):
            CP.auto_profile({"wall_faces": [], "inserts": [], "edges": [], "texts": []})


if __name__ == "__main__":
    unittest.main()
