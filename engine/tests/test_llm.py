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


if __name__ == "__main__":
    unittest.main()
