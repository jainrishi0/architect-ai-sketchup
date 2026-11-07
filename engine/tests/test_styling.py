"""Milestone A5: rugs and curtains added by Furnish."""

import unittest

from architect_engine import styling as S
from architect_engine.building import room_job
from architect_engine.furniture import geom as g
from architect_engine.interior import layout
from test_architecture import clashes, world_parts

ROOM = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}


class StylingTest(unittest.TestCase):
    def test_furnish_adds_rug_and_curtains_without_clashes(self):
        for preset in ("plain", "finished"):
            r = room_job({**ROOM, "preset": preset})
            for kind in ("bedroom", "living", "dining"):
                d = layout({"room_type": kind, "room": r["room"]})
                self.assertFalse(d["warnings"], (preset, kind))
                self.assertTrue(any(n.startswith("Rug") for n in d["styling"]), (preset, kind))
                self.assertTrue(any(n.startswith("Curtains") for n in d["styling"]), (preset, kind))
                self.assertEqual(clashes(world_parts(r["operations"] + d["operations"])), [], (preset, kind))
            self.assertFalse(layout({"room_type": "bedroom", "room": r["room"], "styling": False})["styling"])
        # plain room: the RCC frame inside the walls (beams, columns, lintels) is painted with the walls
        r = room_job(dict(ROOM))
        painted = {o["target"] for o in layout({"room_type": "bedroom", "room": r["room"]})["operations"] if o["op"] == "paint"}
        frame = {o["name"] for o in r["operations"] if o["name"].startswith(("Beam", "Column", "Lintel"))}
        self.assertTrue(frame and frame <= painted, frame - painted)

    def test_curtain_rules(self):
        win = {"id": "W9", "kind": "window", "wall": "S", "offset": 2000, "width": 1200, "height": 1200, "sill": 900}
        mats = S.materials()
        ops, w = S.curtains([win], 4000, 5000, (200, 200), [], [], 2700, mats[1], mats[2])
        self.assertEqual(len(ops), 1)
        self.assertFalse(w)
        ops, w = S.curtains([win], 4000, 5000, (200, 200), [("Wardrobe", (1500, 0, 2500, 600), (0, 2100))], [], 2700, mats[1], mats[2])
        self.assertEqual(ops, [])
        self.assertIn("Wardrobe stands in front of the window", w[0])  # skipped, never forced through furniture
        ops, w = S.curtains([win], 4000, 5000, (200, 200), [("Bench", (1500, 0, 2500, 400), (0, 450))], [], 2700, mats[1], mats[2])
        bottom = min(n["at"][2] for n in ops[0]["tree"]["children"][:2])
        self.assertEqual(bottom, 490)  # hangs clear above the bench
        self.assertEqual(g.check(S.pleats(900, 2000)), (True, True))


if __name__ == "__main__":
    unittest.main()
