"""AI5: reference images read by the local vision model, tested with recorded answers (no model needed). The model's
answer is untrusted: unknown values are dropped, colours come from pixels, every design edit is validated."""

import base64
import json
import os
import tempfile
import unittest
from unittest import mock

from architect_engine import llm, vision as V

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg==")


def fake(answer, models=("qwen3:14b", "qwen2.5vl:7b")):
    calls = []

    def post(path, body, timeout=0):
        calls.append((path, body))
        if path == "/api/version":
            return {"version": "0.40.15"}
        if path == "/api/tags":
            return {"models": [{"name": m} for m in models]}
        return {"message": {"role": "assistant", "content": answer if isinstance(answer, str) else json.dumps(answer)}}
    return post, calls


ROOM = {"room_type": "bedroom", "style": "modern", "concept": "spaceship_luxe",
        "floor": {"material": "wood_planks", "tone": "dark"}, "walls": {"treatment": "paint", "tone": "light"},
        "ceiling": {"type": "cove", "tone": "light"}, "feature_wall": {"where": "bed_wall", "treatment": "upholstered_panels"},
        "furniture": [{"piece": "bed", "material": "fabric", "tone": "light"}, {"piece": "hoverboard"}, "junk"],
        "lighting": ["track", "lasers"], "notes": "x"}


class Read(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        self.tmp.write(PNG)
        self.tmp.close()

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_room_reading_is_cleaned_and_sent_with_the_image(self):
        post, calls = fake(ROOM)
        with mock.patch.object(llm, "_post", post):
            r = V.read(self.tmp.name, "room")
        rd = r["reading"]
        self.assertEqual(r["model"], "qwen2.5vl:7b")  # the vision model, not the text model
        self.assertIsNone(rd["concept"])  # an unknown concept is dropped
        self.assertEqual([p["piece"] for p in rd["furniture"]], ["bed"])
        self.assertEqual(rd["lighting"], ["track"])
        chat = next(b for p, b in calls if p == "/api/chat")
        self.assertEqual(chat["messages"][0]["images"], [base64.b64encode(PNG).decode()])
        self.assertEqual(chat["options"]["temperature"], 0)
        self.assertIn("feature_wall", chat["format"]["properties"])

    def test_bad_inputs_and_answers(self):
        with self.assertRaises(ValueError):
            V.read("C:/does/not/exist.png")
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(b"not an image at all, just text" * 10)
        try:
            with self.assertRaises(ValueError):
                V._image(f.name)
        finally:
            os.unlink(f.name)
        post, _ = fake("I see a lovely room!")
        with mock.patch.object(llm, "_post", post):
            with self.assertRaises(ValueError):
                V.read(self.tmp.name)
        post, _ = fake({}, models=("qwen3:14b",))
        with mock.patch.object(llm, "_post", post):
            self.assertIsNone(V.status()["model"])
            with self.assertRaises(RuntimeError):
                V.read(self.tmp.name)


class Design(unittest.TestCase):
    def test_room_reading_becomes_validated_edits(self):
        rd = V.clean(ROOM)
        pal = [{"rgb": [236, 230, 220], "share": 0.55}, {"rgb": [96, 66, 44], "share": 0.3}, {"rgb": [40, 40, 42], "share": 0.15}]
        r = V.room_design(rd, None, "type:bedroom", pal)
        t = r["design"]["room_types"]["bedroom"]
        self.assertEqual(t["style"], "modern")
        self.assertEqual(t["panels"], "art_deco")  # upholstered panels on the feature wall
        self.assertEqual(t["ceiling"]["type"], "cove")
        from architect_engine.furniture.finishes import FINISHES
        self.assertEqual(FINISHES[t["floor"]]["category"] in ("Wood", "Laminate"), True)
        self.assertLess(sum(FINISHES[t["floor"]]["color"]) / 3, 120)  # a dark wood, from the dark palette colour
        self.assertEqual(FINISHES[t["walls"]]["category"], "Paint")
        self.assertNotIn("Exterior", FINISHES[t["walls"]]["name"])
        r2 = V.room_design(dict(rd, ceiling={"type": "slats"}, floor={"material": "herringbone", "tone": "mid"}), None, "type:living")
        lv = r2["design"]["room_types"]["living"]["ceiling"]  # AI7-M1: a slatted ceiling is built now
        self.assertEqual((lv["type"], lv["feature"]), ("false", "slats"))
        self.assertEqual(r2["design"]["room_types"]["living"]["floor_pattern"], "herringbone")  # AI7-M2: laid as planks now
        self.assertFalse(any("herringbone" in m for m in r2["not_applied"]))
        with self.assertRaises(ValueError):
            V.room_design(rd, None, "kitchen")

    def test_furniture_reading_becomes_a_generator_spec_that_builds(self):
        rd = V.clean({"piece": "sofa", "arm": "track", "legs": "plinth", "material": "boucle", "frame": "brass", "tone": "light",
                      "style": "contemporary", "shape": "curved"}, "furniture")
        s = V.furniture_spec(rd)
        self.assertEqual(s["template"], "sofa_curved")  # a curved sofa is built curved (AI5), not substituted
        self.assertEqual(s["params"]["arm_style"], "track")
        self.assertEqual(s["params"]["leg_style"], "none")
        self.assertEqual(s["params"]["material_fabric"], "fabric_boucle")
        self.assertEqual(V.furniture_spec(dict(rd, shape="rectangular"))["template"], "sofa_straight")
        from architect_engine.furniture.catalog import generate
        g = generate(s["template"], s["params"], 1, s["style"])
        self.assertGreater(g["faces"], 0)
        bed = V.furniture_spec(V.clean({"piece": "bed", "headboard": "curved", "material": "velvet", "tone": "dark"}, "furniture"))
        self.assertEqual((bed["template"], bed["params"]["headboard"], bed["params"]["bed_type"]), ("bed", "curved", "upholstered"))
        with self.assertRaises(ValueError):
            V.furniture_spec(V.clean({"piece": "pendant", "material": "brass", "tone": "mid"}, "furniture"))


if __name__ == "__main__":
    unittest.main()
