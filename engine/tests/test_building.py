"""Milestone B: the universal room pipeline (building.build) and its presets."""

import unittest

from architect_engine import demo, demo_legacy
from architect_engine.architecture import room_operations
from architect_engine.interior import layout
from architect_engine.building import room_job as _room
from test_architecture import clashes, world_parts

ROOM = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}


class PipelineTest(unittest.TestCase):
    def test_demo_preset_reproduces_d1_except_the_skirting_fix(self):
        # the demo built by the pipeline equals the D1 generator in every operation, item and schedule line, except the
        # west skirting: D1 cut it at the wrong place (y 4090-4990) so it ran across door D1 (y 550-1450)
        for detail in ("construction", "finish"):
            a, b = demo.demo_room({"detail": detail}), demo_legacy.demo_room({"detail": detail})
            self.assertEqual([o for o in a["operations"] if not o["name"].startswith("Skirting")],
                             [o for o in b["operations"] if not o["name"].startswith("Skirting")], detail)
            self.assertEqual(a["items"], b["items"])
            self.assertEqual(a["warnings"], b["warnings"])
            self.assertEqual(a["schedule"][1:], b["schedule"][1:])
            west = [o for o in a["operations"] if o["name"] == "Skirting - West"]
            ranges = [(min(v[1] for v in o["mesh"]["v"]), max(v[1] for v in o["mesh"]["v"])) for o in west]
            self.assertFalse(any(lo < 1450 and hi > 550 for lo, hi in ranges), ranges)  # stops at door D1
            self.assertTrue(any(lo <= 12.5 and hi >= 549 for lo, hi in ranges) and any(lo <= 1451 and hi > 3000 for lo, hi in ranges))

    def test_plain_preset_is_exactly_the_a1_room(self):
        self.assertEqual(_room(dict(ROOM)), room_operations(dict(ROOM)))
        self.assertEqual(_room({**ROOM, "preset": "plain"}), room_operations(dict(ROOM)))
        with self.assertRaises(ValueError):
            _room({**ROOM, "preset": "palace"})

    def test_finished_room_is_complete_clean_and_furnishable(self):
        r = _room({**ROOM, "preset": "finished"})
        self.assertFalse(r["warnings"])
        names = {o["name"] for o in r["operations"]}
        for n in ("Plaster S inside", "Plaster W outside", "Ceiling board (room)", "D1 - Door - flush", "Switchboard - D1"):
            self.assertIn(n, names)
        self.assertTrue(any(n.startswith("Skirting") for n in names) and any(n.startswith("Cornice") for n in names))
        self.assertEqual(sum(o["name"] == "Downlight" for o in r["operations"]), 9)
        self.assertEqual(r["room"]["schema"], 1)
        parts = world_parts(r["operations"])
        self.assertEqual(clashes(parts), [])
        for kind in ("bedroom", "living", "dining", "kitchen", "office"):  # furnishing a finished room stays clean
            d = layout({"room_type": kind, "room": r["room"]})
            self.assertFalse(d["warnings"], (kind, d["warnings"]))
            self.assertFalse([o for o in d["operations"] if o["op"] == "paint"])  # finishes are not repainted
            self.assertEqual(clashes(world_parts(r["operations"] + d["operations"])), [], kind)

    def test_finished_room_respects_size_options_and_openings(self):
        r = _room({**ROOM, "width_mm": 3600, "depth_mm": 4200, "preset": "finished", "openings": []})
        self.assertFalse([o for o in r["operations"] if o["name"].startswith("Switchboard")])  # no door, no switch
        self.assertEqual(clashes(world_parts(r["operations"])), [])
        r2 = _room({**ROOM, "preset": "finished", "options": {"ceiling_design": "cove", "detail": "construction"}})
        self.assertTrue(any(o["name"].startswith("Raised ceiling panel") for o in r2["operations"]))
        self.assertTrue(any(o["op"] == "furniture" and o["item"].get("kind") == "framing" for o in r2["operations"]))
        self.assertEqual(clashes(world_parts(r2["operations"])), [])


if __name__ == "__main__":
    unittest.main()
