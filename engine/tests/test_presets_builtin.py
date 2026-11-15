"""Inspiration library: every built-in preset of extension/architect_ai/presets.rb is a design the engine can plan in full.

The presets are JSON inside the Ruby file (LIBRARY). Each one is planned here for one room of its engine room type, the
way presets_apply sends it (a given intent, scope room:<id>): nothing unresolved, rejected, unsupported or asked.
"""

import json
import os
import re
import unittest

from architect_engine import assets
from architect_engine import concepts as C
from architect_engine import design_plan as DP
from architect_engine import design_spec as DS
from architect_engine import intent as I
from architect_engine.furniture.styles import STYLES

RB = os.path.join(os.path.dirname(__file__), "..", "..", "extension", "architect_ai", "presets.rb")


def library():
    with open(RB, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"<<~'JSON'\)\.freeze\n(.*?)\n\s*JSON\n", src, re.S)
    return json.loads(m.group(1))


def plan(p, room_type):
    rooms = [{"id": "G-R1", "name": "Room", "type": room_type}]
    raw = {"expressible": True, "scope": ["room:G-R1"], "style": p["style"], "concept": p["concept"], "mood": [], "variation": "none",
           "asks": p["asks"], "avoid": [], "unclear": []}
    intent, problems = I.clean(raw, rooms)
    return intent, problems, DP.make_plan(intent, None, rooms)


class BuiltinPresets(unittest.TestCase):
    def setUp(self):
        self.lib = library()
        self.types = {t["id"]: t for t in self.lib["room_types"]}

    def test_room_types_are_engine_room_types_and_each_has_presets(self):
        for t in self.lib["room_types"]:
            self.assertTrue(t["types"] and set(t["types"]) <= set(DS.ROOM_TYPES), t)
            re.compile(t["match"])
            n = sum(p["room_type"] == t["id"] for p in self.lib["presets"])
            self.assertTrue(3 <= n <= 5, f"{t['id']}: {n} presets")

    def test_ids_are_unique_and_text_is_safe(self):
        ids = [p["id"] for p in self.lib["presets"]]
        self.assertEqual(len(ids), len(set(ids)))
        for p in self.lib["presets"]:
            self.assertNotIn("'", json.dumps(p))
            self.assertEqual(DP.wants_options(p["prompt"]), 0, p["prompt"])  # a preset is one design, never "options"
            self.assertTrue(1 <= len(p["prompt"]) <= 2000)

    def test_every_preset_plans_in_full_for_its_room_type(self):
        for p in self.lib["presets"]:
            with self.subTest(p["id"]):
                self.assertIn(p["style"], STYLES)
                self.assertIn(p["concept"], C.CONCEPTS)
                for ty in self.types[p["room_type"]]["types"]:
                    intent, problems, pl = plan(p, ty)
                    self.assertEqual(problems, [])
                    self.assertEqual(intent["asks"], p["asks"])
                    self.assertTrue(pl["edits"])
                    for k in ("rejected", "unresolved", "unsupported", "questions"):
                        self.assertEqual(pl[k], [], f"{k}: {pl[k]}")
                    self.assertTrue(all(e["target"] == "room:G-R1" for e in pl["edits"]))  # the chosen room only

    def test_the_palette_is_the_colour_of_the_planned_finishes(self):
        def hexes(v):
            ids = [v["lower"], v["upper"]] if isinstance(v, dict) else [v]
            return ["#%02x%02x%02x" % tuple(assets.FINISHES[i]["color"][:3]) for i in ids if i in assets.FINISHES]
        for p in self.lib["presets"]:
            with self.subTest(p["id"]):
                ty = self.types[p["room_type"]]["types"][0]
                r = DS.room(plan(p, ty)[2]["design"], "G-R1", ty)
                want = hexes(r["walls"]) + hexes(r["floor"])
                self.assertTrue(p["palette"] and all(re.fullmatch(r"#[0-9a-f]{6}", c) for c in p["palette"]))
                self.assertEqual(p["palette"][:len(set(want))], list(dict.fromkeys(want)))


if __name__ == "__main__":
    unittest.main()
