"""AI4: the local model, tested with recorded Ollama responses (no model needed). The model's answers are untrusted:
these tests prove edits outside the schema, unknown values and remote hosts are refused."""

import json
import os
import unittest
from unittest import mock

from architect_engine import instructions, llm

ROOMS = [{"id": "A-R1", "name": "Master bedroom", "type": "bedroom"}, {"id": "A-R2", "name": "Living room", "type": "living"}]


def fake(answer, models=("qwen3:8b",)):
    """A stand-in for llm._post: version, tags, then one chat reply whose content is `answer` (JSON-encoded)."""
    calls = []

    def post(path, body, timeout=0):
        calls.append((path, body))
        if path == "/api/version":
            return {"version": "0.40.15"}
        if path == "/api/tags":
            return {"models": [{"name": m} for m in models]}
        return {"message": {"role": "assistant", "content": answer if isinstance(answer, str) else json.dumps(answer)}}
    return post, calls


class Status(unittest.TestCase):
    def test_prefers_the_larger_model_and_reports_missing_ones(self):
        post, _ = fake({}, models=("qwen3:8b", "qwen3:14b", "nomic-embed-text:latest"))
        with mock.patch.object(llm, "_post", post):
            self.assertEqual(llm.status()["model"], "qwen3:14b")
        post, _ = fake({}, models=("llama3:8b",))
        with mock.patch.object(llm, "_post", post):
            s = llm.status()
            self.assertTrue(s["available"])
            self.assertIsNone(s["model"])
            self.assertIn("qwen3", s["note"])

    def test_ollama_down(self):
        def down(*a, **k):
            raise OSError("connection refused")
        with mock.patch.object(llm, "_post", down):
            self.assertFalse(llm.status()["available"])

    def test_only_this_computer(self):
        with mock.patch.dict(os.environ, {"ARCHITECT_AI_OLLAMA": "http://example.com:11434"}):
            with self.assertRaises(ValueError):
                llm._base()
        with mock.patch.dict(os.environ, {"ARCHITECT_AI_OLLAMA": "http://127.0.0.1:12000"}):
            self.assertEqual(llm._base(), "http://127.0.0.1:12000")


class Interpret(unittest.TestCase):
    def test_valid_edits_applied_invalid_rejected(self):
        answer = {"clauses": [
            {"clause": "make the master bedroom feel warmer", "expressible": True, "edits": [
                {"target": "room:A-R1", "field": "floor", "value": "parquet_dark"},
                {"target": "room:A-R1", "field": "walls", "value": "wallpaper_linen"}]},
            {"clause": "a cosy hidden-light ceiling in the living room", "expressible": True, "edits": [
                {"target": "room:A-R2", "field": "ceiling", "value": "cove"},
                {"target": "room:A-R1", "field": "floor", "value": "cove"},             # a ceiling is not a floor
                {"target": "type:bedroom", "field": "concept", "value": "japandi_calm"},  # concepts are whole-house
                {"target": "room:A-R1", "field": "colour", "value": "red"}]},           # not a field
            {"clause": "move the sofa", "expressible": False, "edits": [                # a model that edits anyway is ignored
                {"target": "room:A-R2", "field": "style", "value": "modern"}]},
        ]}
        post, calls = fake(answer)
        with mock.patch.object(llm, "_post", post):
            r = llm.interpret(["make the master bedroom feel warmer", "a cosy hidden-light ceiling in the living room"], None, ROOMS)
        d = r["design"]
        self.assertEqual(d["rooms"]["A-R1"]["floor"], "parquet_dark")
        self.assertEqual(d["rooms"]["A-R1"]["sources"]["walls"], "user")
        self.assertEqual(d["rooms"]["A-R2"]["ceiling"]["type"], "cove")
        self.assertEqual(len(r["applied"]), 3)
        self.assertEqual(len(r["rejected"]), 3)
        chat = next(b for p, b in calls if p == "/api/chat")
        self.assertEqual(chat["options"]["temperature"], 0)
        self.assertIn("room:A-R1", chat["format"]["properties"]["clauses"]["items"]["properties"]["edits"]["items"]["properties"]["target"]["enum"])
        self.assertNotIn("style", d["rooms"]["A-R2"])  # the non-expressible clause changed nothing

    def test_a_mood_word_alone_is_not_a_finish(self):  # the rule parser: "warm" is a mood, not Warm White Paint
        r = instructions.apply("make the master bedroom feel warm and cosy", None, ROOMS)
        self.assertEqual(r["applied"], [])

    def test_not_json_is_an_error_not_a_guess(self):
        post, _ = fake("Sure! I'd make it warmer with oak.")
        with mock.patch.object(llm, "_post", post):
            with self.assertRaises(ValueError):
                llm.interpret(["make it warmer"], None, ROOMS)

    def test_instructions_hand_left_over_clauses_to_the_model(self):
        answer = {"clauses": [{"clause": "make the bedrooms feel calm", "expressible": True,
                               "edits": [{"target": "type:bedroom", "field": "walls", "value": "wallpaper_linen"},
                                         {"target": "house", "field": "concept", "value": "japandi_calm"},  # beyond the clause
                                         {"target": "type:bedroom", "field": "ceiling", "value": "flat"}]}]}  # not asked
        post, _ = fake(answer)
        with mock.patch.object(llm, "_post", post):
            r = instructions.apply("cove ceiling in the living; make the bedrooms feel calm", None, ROOMS, ai=True)
        self.assertEqual(r["design"]["room_types"]["bedroom"]["walls"], "wallpaper_linen")
        self.assertEqual(len(r["ai"]["rejected"]), 2)
        self.assertIsNone(r["design"].get("concept"))
        self.assertEqual(r["design"]["room_types"]["living"]["ceiling"]["type"], "cove")  # the rule parser's own edit
        self.assertEqual(r["not_understood"], [])
        self.assertEqual(r["ai"]["model"], "qwen3:8b")
        # without ai the same clause stays not understood and no model is called
        with mock.patch.object(llm, "_post", side_effect=AssertionError("no model call without ai")):
            r = instructions.apply("make the bedrooms feel calm", None, ROOMS)
        self.assertEqual(r["not_understood"], ["make the bedrooms feel calm"])


class Brief(unittest.TestCase):
    def test_brief_is_cleaned_to_known_values(self):
        answer = {"bhk": 3, "carpet_sqft": 2800, "floors": 1, "style": "neoclassical", "concept": "nonsense",
                  "rooms": [{"type": "bedroom", "count": 3}, {"type": "theatre", "count": 1}, {"type": "spaceship", "count": 1}],
                  "must_have": ["island kitchen"], "avoid": ["rooms at the entrance"], "unclear": ["budget?"]}
        post, _ = fake(answer)
        with mock.patch.object(llm, "_post", post):
            b = llm.extract_brief("Premium 3BHK, single floor, about 2800 sq ft, Art Deco, island kitchen, home theatre.")["brief"]
        self.assertEqual(b["bhk"], 3)
        self.assertEqual([r["type"] for r in b["rooms"]], ["bedroom", "theatre"])  # the unknown room type is dropped
        self.assertIsNone(b["concept"])
        self.assertEqual(b["avoid"], ["rooms at the entrance"])

    def test_rooms_the_client_never_named_become_questions(self):
        answer = {"bhk": 3, "rooms": [{"type": "bedroom", "count": 3}, {"type": "garage", "count": 1}, {"type": "study", "count": 1},
                                      {"type": "theatre", "count": 1}], "style": None, "must_have": [], "avoid": [], "unclear": []}
        post, _ = fake(answer)
        with mock.patch.object(llm, "_post", post):
            b = llm.extract_brief("A 3BHK with a home theatre.")["brief"]
        self.assertEqual([r["type"] for r in b["rooms"]], ["bedroom", "theatre"])
        self.assertIn("add a garage? (not in the brief)", b["unclear"])

    def test_stated_area_is_read_when_the_model_misses_it(self):
        post, _ = fake({"bhk": 3, "carpet_sqft": None, "rooms": [], "style": None, "must_have": [], "avoid": [], "unclear": []})
        with mock.patch.object(llm, "_post", post):
            self.assertEqual(llm.extract_brief("A 3BHK of about 3,000 sq ft.")["brief"]["carpet_sqft"], 3000)
            self.assertIsNone(llm.extract_brief("A 3BHK, size open.")["brief"]["carpet_sqft"])

    def test_malformed_brief_rejected(self):
        post, _ = fake({"bhk": "three", "rooms": []})
        with mock.patch.object(llm, "_post", post):
            with self.assertRaises(ValueError):
                llm.extract_brief("3BHK please")


class Conversation(unittest.TestCase):  # AI4b: follow-ups refer to the conversation so far
    def test_it_and_the_same_refer_back_without_a_model(self):
        r1 = instructions.apply("dark parquet floor in the master bedroom", None, ROOMS)
        self.assertEqual(r1["turn"]["targets"], [["room", "A-R1"]])
        self.assertEqual(r1["turn"]["edits"], [{"field": "floor", "value": "parquet_dark"}])
        r2 = instructions.apply("cove ceiling there", r1["design"], ROOMS, history=[r1["turn"]])
        self.assertEqual(r2["design"]["rooms"]["A-R1"]["ceiling"]["type"], "cove")
        r3 = instructions.apply("the same in the living room", r2["design"], ROOMS, history=[r1["turn"], r2["turn"]])
        self.assertEqual(r3["design"]["rooms"]["A-R2"]["ceiling"]["type"], "cove")
        self.assertNotEqual(r3["design"]["rooms"]["A-R2"].get("floor"), "parquet_dark")  # only the last turn repeats
        # without history "cove ceiling there" has no room: the dry rooms, as before
        self.assertNotIn("A-R1", instructions.apply("cove ceiling there", None, ROOMS)["design"]["rooms"])

    def test_history_from_the_model_file_is_cleaned(self):
        bad = [{"said": "x", "targets": [["room", "Z-9"], ["type", "spaceship"], "junk"], "edits": [{"field": "colour", "value": "red"}]}, 5]
        r = instructions.apply("cove ceiling there", None, ROOMS, history=bad)
        self.assertEqual(r["design"]["rooms"], {})  # nothing pointed back to: the dry rooms

    def test_model_sees_the_conversation_and_it_means_the_last_rooms(self):
        h = instructions.apply("dark parquet floor in the master bedroom", None, ROOMS)["turn"]
        answer = {"clauses": [{"clause": "make it a bit warmer", "expressible": True, "edits": [
            {"target": "room:A-R1", "field": "walls", "value": "wallpaper_linen"},
            {"target": "room:A-R2", "field": "walls", "value": "wallpaper_linen"}]}]}  # not the room "it" means
        post, calls = fake(answer)
        with mock.patch.object(llm, "_post", post):
            r = instructions.apply("make it a bit warmer", None, ROOMS, ai=True, history=[h])
        self.assertEqual(r["design"]["rooms"]["A-R1"]["walls"], "wallpaper_linen")
        self.assertNotIn("walls", r["design"]["rooms"].get("A-R2", {}))
        self.assertEqual(len(r["ai"]["rejected"]), 1)
        self.assertIn({"field": "walls", "value": "wallpaper_linen"}, r["turn"]["edits"])
        system = next(b for p, b in calls if p == "/api/chat")["messages"][0]["content"]
        self.assertIn("dark parquet floor in the master bedroom", system)
        self.assertIn("room:A-R1", system)


class Programme(unittest.TestCase):  # AI4b: brief -> room programme (no model)
    BRIEF = {"bhk": 3, "carpet_sqft": 3958, "floors": 1, "rooms": [{"type": "theatre", "count": 1}],
             "must_have": ["island kitchen with breakfast bar", "walk-in wardrobes", "staff room", "pooja"],
             "avoid": ["rooms at the entrance"], "unclear": []}

    def test_premium_3bhk_programme_fits_its_carpet(self):
        from architect_engine import programme
        p = programme.from_brief(self.BRIEF)
        names = [r["name"] for r in p["rooms"]]
        for n in ("Foyer", "Living room", "Dining", "Kitchen", "Master bedroom", "Master bedroom dressing", "Bedroom 3 bath",
                  "Powder room", "Home theatre", "Utility", "Staff room", "Staff WC", "Pooja"):
            self.assertIn(n, names)
        self.assertTrue(p["fits"])
        self.assertAlmostEqual(p["rooms_m2"] + p["circulation_m2"], p["carpet_m2"], delta=6)
        kit = next(r for r in p["rooms"] if r["type"] == "kitchen")
        self.assertGreaterEqual(kit["min_width_mm"], 3600)  # an island needs the width
        master = next(r for r in p["rooms"] if r["name"] == "Master bedroom")
        self.assertGreater(master["area_m2"], max(r["area_m2"] for r in p["rooms"] if r["name"] in ("Bedroom 2", "Bedroom 3")))
        self.assertIn("client: avoid rooms at the entrance", p["rules"])

    def test_too_small_and_no_area_are_flagged_never_shrunk_below_nbc(self):
        from architect_engine import programme
        p = programme.from_brief(dict(self.BRIEF, carpet_sqft=500))
        self.assertFalse(p["fits"])
        self.assertTrue(all(r["area_m2"] >= 9.5 for r in p["rooms"] if r["name"] == "Master bedroom"))
        self.assertTrue(any("cannot hold" in w for w in p["warnings"]))
        p = programme.from_brief(dict(self.BRIEF, carpet_sqft=None))
        self.assertTrue(any("no carpet area" in w for w in p["warnings"]))
        with self.assertRaises(ValueError):
            programme.from_brief({"bhk": "three"})


if __name__ == "__main__":
    unittest.main()
