"""The synced design knowledge base is present, intact and actually used by the engine."""
import unittest

from architect_engine import knowledge as K
from architect_engine import server, validation


class KnowledgeTests(unittest.TestCase):
    def test_copy_matches_its_manifest(self):
        v = K.verify()
        self.assertTrue(v["ok"], v["problems"])
        self.assertGreaterEqual(v["rules"], 140)
        self.assertTrue(v["source_commit"])

    def test_lookup_search_and_room_rules(self):
        self.assertEqual(K.value("bed.side_min"), 600)
        self.assertIn("plumb.drain_gradient", [r["id"] for r in K.search("drain gradient")])
        self.assertTrue(all(r["region"].startswith("IN") for r in K.search("", region="IN")))
        bath = {r["id"] for r in K.for_room("bathroom")}
        self.assertTrue({"bath.wc_front", "bath.floor_steps", "access.toilet"} <= bath)

    def test_answer_finds_rules_and_notes(self):
        a = K.answer("what height for the switch board")
        self.assertEqual(a["rules"][0]["id"], "elec.switch_height")
        self.assertTrue(a["rules"][0]["sources"])
        self.assertIn("not code compliance", a["caveat"])
        self.assertTrue(K.answer("shower floor drop bathroom")["notes"])

    def test_server_command(self):
        out = server._knowledge({"question": "wardrobe depth"}, None)
        self.assertIn("wardrobe.depth", [r["id"] for r in out["rules"]])
        self.assertEqual(server._knowledge({"id": "fire.refuge"}, None)["rule"]["region"], "IN")
        self.assertTrue(server._knowledge({"verify": True}, None)["ok"])
        self.assertIn("knowledge.query", server.KINDS)

    def test_validation_reads_knowledge_values(self):
        report = {"rooms": [{"id": "R1", "type": "bedroom", "area_m2": 7.0}, {"id": "R2", "type": "bedroom", "area_m2": 11.0},
                            {"id": "R3", "type": "kitchen", "area_m2": 6.0}, {"id": "R4", "type": "bathroom", "area_m2": 1.5}],
                  "storeys": [], "schedule": []}
        rec = next(r for r in validation.run([], report)["results"] if r["id"] == "RUL-001")
        self.assertEqual(rec["result"], "fail")
        self.assertEqual(rec["count"], 2)  # the 7.0 m2 bedroom and the 1.5 m2 bathroom
        self.assertTrue(rec["human_review"])


if __name__ == "__main__":
    unittest.main()
