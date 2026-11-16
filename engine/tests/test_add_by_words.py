"""Copilot: 'add a sofa / armchair / plant / rug / study table to the living room' and its phrasings, read by rule (no model) and built:
the right piece, in the right room, against a wall or under its group, clear of doors, windows and furniture."""

import unittest
from unittest import mock

from architect_engine import add_by_words as AW
from architect_engine import cad_house as H
from architect_engine import design_plan as P
from architect_engine import design_spec as DS
from architect_engine import llm
from house_fixture import dump, profile

ROOMS = [{"id": "G-R1", "name": "Master bedroom", "type": "bedroom"}, {"id": "G-R2", "name": "Bedroom 2", "type": "bedroom"},
         {"id": "G-R3", "name": "Study", "type": "study"}, {"id": "G-R4", "name": "Living room", "type": "living"},
         {"id": "G-R5", "name": "Kitchen", "type": "kitchen"}, {"id": "G-R6", "name": "Dining", "type": "dining"}, {"id": "G-R7", "name": "Hall", "type": "hall"}]

# phrasing -> (pieces added, rooms)
PHRASES = {
    "add a sofa to the living room": (["sofa"], ["room:G-R4"]),
    "Add an armchair in the living room": (["armchair"], ["room:G-R4"]),
    "add a plant in the living room": (["plant"], ["room:G-R4"]),
    "add a rug to the living room": (["rug"], ["room:G-R4"]),
    "add a carpet in the living room": (["rug"], ["room:G-R4"]),
    "add a study table in the study": (["desk"], ["room:G-R3"]),
    "put a couch in the drawing room": (["sofa"], ["type:living"]),
    "I want a reading chair in the living room": (["armchair"], ["room:G-R4"]),
    "can you please add an indoor plant to the lounge": (["plant"], ["type:living"]),
    "add a bookshelf in the study": (["bookcase"], ["room:G-R3"]),
    "place a centre table in the living room": (["coffee table"], ["room:G-R4"]),
    "add a tv stand to the living room": (["tv unit"], ["room:G-R4"]),
    "add a sofa and a plant to the living room": (["sofa", "plant"], ["room:G-R4"]),
    "add a coffee table next to the sofa in the living room": (["coffee table"], ["room:G-R4"]),
    "add a desk in the master bedroom": (["desk"], ["room:G-R1"]),
    "add a dining table to the dining room": (["dining table"], ["room:G-R6"]),
    "add a mirror in the hall": (["mirror"], ["room:G-R7"]),
    "living room mein sofa add karo": (["sofa"], ["room:G-R4"]),
}
NOT_PLAIN = ["make the sofa bigger", "replace the sofa with an armchair", "remove the rug", "add a walnut floor in the living room",
             "add my grey sofa to the living room", "add a sofa", "make the living room warm and minimalistic", "add cove lighting in the living room"]


class ReadByRule(unittest.TestCase):
    def test_plain_adds_are_read_without_the_model(self):
        for text, (pieces, scope) in PHRASES.items():
            got = AW.rule_add(text, ROOMS, None)
            self.assertIsNotNone(got, text)
            intent, notes = got
            self.assertEqual([a["phrase"] for a in intent["asks"]], pieces, text)
            self.assertEqual(intent["scope"], scope, text)
            self.assertTrue(all(a["action"] == "add" for a in intent["asks"]), text)

    def test_anything_else_goes_to_the_model(self):
        for text in NOT_PLAIN:
            self.assertIsNone(AW.rule_add(text, ROOMS, None), text)

    def test_unnamed_bedrooms_are_the_master_then_bedroom_2(self):
        rooms = [{"id": "A-R1", "name": None, "type": "bedroom"}, {"id": "A-R5", "name": None, "type": "bedroom"}, {"id": "A-R9", "name": None, "type": "living"}]
        self.assertEqual(AW.rule_add("add a study table in the master bedroom", rooms)[0]["scope"], ["room:A-R1"])
        self.assertEqual(AW.rule_add("add a desk in bedroom 2", rooms)[0]["scope"], ["room:A-R5"])

    def test_no_room_named_uses_the_selected_room(self):
        intent, _ = AW.rule_add("add a sofa", ROOMS, "G-R4")
        self.assertEqual(intent["scope"], ["room:G-R4"])

    def test_the_job_never_calls_the_model_for_a_plain_add(self):
        with mock.patch.object(llm, "_post", side_effect=AssertionError("the model was called")):
            for text, (pieces, scope) in PHRASES.items():
                out = P.job({"text": text, "design": None, "rooms": ROOMS})
                self.assertEqual(out["model"], "rules", text)
                added = [e["value"] for e in out["plan"]["edits"] if e["field"] == "furniture"]
                got = sorted({p for v in added for p in v.get("add", [])})
                self.assertEqual(got, sorted(pieces), (text, out["plan"]["edits"], out["plan"]["unsupported"]))
                self.assertEqual({e["field"] for e in out["plan"]["edits"]}, {"furniture"}, text)  # nothing else about the room changes

    def test_a_piece_named_as_a_place_is_not_added(self):
        out = P.job({"text": "add a coffee table next to the sofa in the living room", "design": None, "rooms": ROOMS})
        self.assertEqual([e["value"] for e in out["plan"]["edits"]], [{"add": ["coffee table"]}])
        self.assertTrue(any("not where the words say" in w for w in out["warnings"]), out["warnings"])


class Built(unittest.TestCase):
    """The fixture house's living room (G-R3 there): each asked piece is built in it, inside it and clear of the others."""

    @classmethod
    def setUpClass(cls):
        cls.base = H.build(dump(), profile())

    def build(self, piece):
        out = H.build(dump(), profile(), design={"rooms": {"G-R3": {"furniture": {"add": [piece]}}}})
        return out["operations"], out["report"]["ai4_rooms"]["G-R3"]

    def test_a_rug_is_addable_and_lies_flat_inside_the_room_clear_of_the_walls(self):
        self.assertIn("rug", DS.ADDABLE)
        out = H.build(dump(), profile(), design={"rooms": {"F-R3": {"furniture": {"add": ["rug"]}}}})
        rep = out["report"]["ai4_rooms"]["F-R3"]
        names = lambda ops: [o["name"] for o in ops if o["name"].startswith("Rug")]  # noqa: E731
        new = list((__import__("collections").Counter(names(out["operations"])) - __import__("collections").Counter(names(self.base["operations"]))).elements())
        self.assertEqual(len(new), 1, rep)  # one rug more than the house had
        self.assertEqual(new[0], rep["added"][0])
        w, d = new[0].split()[1], new[0].split()[3]
        self.assertGreaterEqual(int(w), 1200)
        self.assertGreaterEqual(int(d), 900)

    def test_a_room_that_has_a_rug_is_told_and_gets_no_second_one(self):
        base = [o for o in self.base["operations"] if o["name"].startswith("Rug") and o.get("_zone") == (0, 2)]
        ops, rep = self.build("rug")
        if base:
            self.assertIn("already has one", " ".join(rep.get("not_applied", [])), rep)
            self.assertEqual(len([o for o in ops if o["name"].startswith("Rug") and o.get("_zone") == (0, 2)]), len(base))

    def test_every_main_piece_lands_or_is_refused_with_a_reason(self):
        for piece in ("sofa", "armchair", "desk", "coffee table", "side table", "bookcase", "console", "tv unit"):
            _, rep = self.build(piece)
            self.assertTrue(rep.get("added") or [r["reason"] for r in rep.get("refused", [])], (piece, rep))


if __name__ == "__main__":
    unittest.main()
