"""AI4 NL design, stage 2: the design intent read by the local model, tested with recorded Ollama answers. The model's
answers are untrusted: out-of-vocabulary scopes, styles and areas are refused, one repair round is given, then dropped."""

import json
import os
import unittest
from unittest import mock

from architect_engine import intent, llm

ROOMS = [{"id": "G-R1", "name": "Master bedroom", "type": "bedroom"}, {"id": "G-R2", "name": "Bedroom 2", "type": "bedroom"},
         {"id": "G-R3", "name": "Living room", "type": "living"}]
GOOD = {"expressible": True, "scope": ["type:bedroom"], "style": None, "concept": "minimalist_calm", "mood": ["warm"], "variation": "none",
        "asks": [{"area": "floor", "phrase": "oak", "action": "set"}], "avoid": [], "unclear": []}


def fake(*answers, models=("qwen3:8b",)):
    """A stand-in for llm._post: version, tags, then each chat call returns the next answer (str as is, else JSON)."""
    calls, queue = [], list(answers)

    def post(path, body, timeout=0):
        calls.append((path, body, timeout))
        if path == "/api/version":
            return {"version": "0.40.15"}
        if path == "/api/tags":
            return {"models": [{"name": m} for m in models]}
        a = queue.pop(0)
        return {"message": {"role": "assistant", "content": a if isinstance(a, str) else json.dumps(a)}}
    return post, calls


def chats(calls):
    return [c for c in calls if c[0] == "/api/chat"]


class Read(unittest.TestCase):
    def test_good_answer_one_attempt_status_once(self):
        post, calls = fake(GOOD)
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("warm minimalist oak bedrooms", ROOMS)
        self.assertEqual(r["attempts"], 1)
        self.assertEqual(r["model"], "qwen3:8b")
        self.assertEqual(r["intent"]["scope"], ["type:bedroom"])
        self.assertEqual(r["intent"]["asks"], [{"area": "floor", "phrase": "oak", "action": "set"}])
        self.assertEqual(sum(1 for c in calls if c[0] == "/api/tags"), 1)
        self.assertEqual(len(chats(calls)), 1)

    def test_explicit_context_timeout_and_schema(self):
        post, calls = fake(GOOD)
        with mock.patch.object(llm, "_post", post), mock.patch.dict(os.environ, {"ARCHITECT_AI_NUM_CTX": "6000", "ARCHITECT_AI_OLLAMA_TIMEOUT": "77"}):
            intent.read_intent("x", ROOMS)
        _, body, timeout = chats(calls)[0]
        self.assertEqual(body["options"]["num_ctx"], 6000)
        self.assertEqual(timeout, 77)
        self.assertEqual((body["options"]["temperature"], body["options"]["seed"], body["think"], body["stream"]), (0, 7, False, False))
        targets = body["format"]["properties"]["scope"]["items"]["enum"]
        self.assertIn("room:G-R1", targets)
        self.assertIn("type:bedroom", targets)
        self.assertIn("G-R1", body["messages"][0]["content"])

    def test_defaults_when_env_unset_or_bad(self):
        post, calls = fake(GOOD)
        with mock.patch.object(llm, "_post", post), mock.patch.dict(os.environ, {"ARCHITECT_AI_NUM_CTX": "lots"}):
            os.environ.pop("ARCHITECT_AI_OLLAMA_TIMEOUT", None)
            intent.read_intent("x", ROOMS)
        _, body, timeout = chats(calls)[0]
        self.assertEqual((body["options"]["num_ctx"], timeout), (intent.NUM_CTX_DEFAULT, intent.TIMEOUT_DEFAULT))

    def test_repair_after_text_that_is_not_json(self):
        post, calls = fake("Sure! Here you go", GOOD)
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("oak floors", ROOMS)
        self.assertEqual((r["attempts"], r["warnings"]), (2, []))
        second = chats(calls)[1][1]["messages"]
        self.assertEqual([m["role"] for m in second], ["system", "user", "assistant", "user"])
        self.assertIn("not JSON", second[-1]["content"])

    def test_repair_after_unknown_scope_and_style(self):
        bad = dict(GOOD, scope=["room:ZZ-R9", "type:bedroom"], style="baroque")
        post, calls = fake(bad, GOOD)
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("x", ROOMS)
        self.assertEqual(r["attempts"], 2)
        self.assertIn("ZZ-R9", chats(calls)[1][1]["messages"][-1]["content"])
        self.assertEqual(r["intent"]["style"], None)

    def test_after_two_bad_answers_the_bad_parts_are_dropped_and_listed(self):
        bad = dict(GOOD, scope=["room:ZZ-R9", "type:bedroom"], style="baroque", asks=[{"area": "roof", "phrase": "tiles", "action": "set"}] + GOOD["asks"])
        post, _ = fake(bad, bad)
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("oak floors", ROOMS)
        i = r["intent"]
        self.assertEqual((r["attempts"], i["scope"], i["style"], len(i["asks"])), (2, ["type:bedroom"], None, 1))
        self.assertEqual(len(r["warnings"]), 3)

    def test_two_non_json_answers_fail(self):
        post, _ = fake("no", "still no")
        with mock.patch.object(llm, "_post", post):
            with self.assertRaises(ValueError):
                intent.read_intent("x", ROOMS)

    def test_no_model_and_bad_text(self):
        post, _ = fake(GOOD, models=("llama3:8b",))
        with mock.patch.object(llm, "_post", post):
            with self.assertRaises(RuntimeError):
                intent.read_intent("x", ROOMS)
        for t in ("", "  ", "x" * 2001, None):
            with self.assertRaises(ValueError):
                intent.read_intent(t, ROOMS)

    def test_history_goes_into_the_prompt(self):
        post, calls = fake(GOOD)
        with mock.patch.object(llm, "_post", post):
            intent.read_intent("darker", ROOMS, history=[{"said": "oak floors in bedrooms", "applied": ["type:bedroom: floor oak"]}])
        self.assertIn("oak floors in bedrooms", chats(calls)[0][1]["messages"][0]["content"])


class Variation(unittest.TestCase):
    def test_palette_variation_the_words_never_asked_for_is_ignored(self):
        post, _ = fake(dict(GOOD, variation="per_room_palette"))
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("Use natural oak flooring throughout the house", ROOMS)
        self.assertEqual((r["intent"]["variation"], r["attempts"]), ("none", 1))
        self.assertIn("ignored", r["warnings"][0])
        post, _ = fake(dict(GOOD, variation="per_room_palette"))
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("a different palette in each bedroom, oak floors", ROOMS)
        self.assertEqual((r["intent"]["variation"], r["warnings"]), ("per_room_palette", []))


class Clean(unittest.TestCase):
    def test_scope_is_required_for_asks(self):
        i, problems = intent.clean(dict(GOOD, scope=[]), ROOMS)
        self.assertTrue(problems)
        self.assertEqual(i["scope"], [])

    def test_not_expressible_needs_no_scope(self):
        i, problems = intent.clean({"expressible": False, "scope": [], "asks": []}, ROOMS)
        self.assertEqual((problems, i["expressible"]), ([], False))

    def test_not_an_object(self):
        self.assertEqual(intent.clean([1], ROOMS)[0], None)


class Selected(unittest.TestCase):
    def test_this_room_is_the_selected_room(self):
        post, calls = fake(dict(GOOD, scope=[]))  # the model read no scope
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("oak floor in this room", ROOMS, selected="G-R2")
        self.assertEqual(r["intent"]["scope"], ["room:G-R2"])
        self.assertEqual(r["attempts"], 1)  # no repair round for the missing scope
        self.assertIn("room:G-R2 selected", chats(calls)[0][1]["messages"][0]["content"])

    def test_unknown_selection_is_ignored(self):
        post, _ = fake(dict(GOOD, scope=[]), dict(GOOD, scope=[]))
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("oak floor in this room", ROOMS, selected="X-9")
        self.assertEqual(r["intent"]["scope"], [])


class Ground(unittest.TestCase):
    """qwen3:14b in SketchUp, 2026-11-14: 'Give me 3 options for the master bedroom' came back with five invented asks."""

    def test_invented_asks_are_dropped(self):
        i = {"asks": [{"area": "floor", "phrase": "natural oak", "action": "set"}, {"area": "walls", "phrase": "sage green", "action": "set"},
                      {"area": "furniture", "phrase": "modern bed", "action": "add"}]}
        out, notes = intent.ground(i, "Give me 3 options for the master bedroom")
        self.assertEqual(out["asks"], [])
        self.assertEqual(len(notes), 3)

    def test_the_owners_own_words_stay(self):
        i = {"asks": [{"area": "lighting", "phrase": "dimmer", "action": "set"}, {"area": "floor", "phrase": "natural oak", "action": "set"},
                      {"area": "walls", "phrase": "darker", "action": "set"}]}
        out, _ = intent.ground(i, "warm dim light and oak floors", history=[{"said": "make the walls darker"}])
        self.assertEqual(len(out["asks"]), 3)

    def test_every_room_is_not_each_room_different(self):
        post, _ = fake(dict(GOOD, scope=["house"], variation="per_room_palette", asks=[{"area": "floor", "phrase": "natural oak", "action": "set"}]))
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("Natural oak flooring in every room except the kitchen", ROOMS)
        self.assertEqual(r["intent"]["variation"], "none")


class Tidy(unittest.TestCase):
    def test_mood_and_style_words_are_not_materials(self):
        i = {"mood": ["luxurious"], "asks": [{"area": "floor", "phrase": "contemporary", "action": "set"},
                                             {"area": "floor", "phrase": "different colour palette", "action": "set"},
                                             {"area": "furniture", "phrase": "simple and functional", "action": "set"},
                                             {"area": "floor", "phrase": "light wood", "action": "set"},
                                             {"area": "walls", "phrase": "sage green", "action": "set"}]}
        out, notes = intent.tidy(i)
        self.assertEqual([a["phrase"] for a in out["asks"]], ["light wood", "sage green"])
        self.assertEqual(len(notes), 3)
        self.assertIn("contemporary", out["mood"])
        self.assertIn("functional", out["mood"])



class OwnLibrary(unittest.TestCase):
    LIB = [{"id": "skp:sofa/grey.skp", "type": "furniture", "name": "Grey Velvet Sofa", "kind": "sofa"},
           {"id": "mat:1", "type": "material", "name": "White Marble", "kind": None}]

    def test_the_prompt_teaches_main_pieces_and_names_the_library(self):
        s = intent.system_prompt(ROOMS, None, (), None, self.LIB)
        for word in ("wardrobe", "TWO asks", "use my grey sofa", "'Grey Velvet Sofa' (sofa)", "'White Marble'"):
            self.assertIn(word, s)
        self.assertNotIn("The owner's own library", intent.system_prompt(ROOMS))  # no library: no section

    def test_the_library_reaches_the_model_and_a_swap_reads_as_two_asks(self):
        swap = dict(GOOD, scope=["type:living"], concept=None, mood=[], asks=[{"area": "furniture", "phrase": "sofa", "action": "remove"},
                                                                              {"area": "furniture", "phrase": "armchair", "action": "add"}])
        post, calls = fake(swap)
        with mock.patch.object(llm, "_post", post):
            r = intent.read_intent("swap the living room sofa for an armchair", ROOMS, library=self.LIB)
        self.assertIn("Grey Velvet Sofa", chats(calls)[0][1]["messages"][0]["content"])
        self.assertEqual([(a["phrase"], a["action"]) for a in r["intent"]["asks"]], [("sofa", "remove"), ("armchair", "add")])
        self.assertEqual(r["warnings"], [])


if __name__ == "__main__":
    unittest.main()
