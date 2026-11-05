"""Milestone B: the universal room pipeline (building.build) and its presets."""

import unittest

from architect_engine import demo
from architect_engine.architecture import room_operations
from architect_engine.interior import layout
from architect_engine.building import room_job as _room
from test_architecture import clashes, world_parts

ROOM = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}


class PipelineTest(unittest.TestCase):
    def test_demo_preset_skirting_stops_at_door_d1(self):
        # parity with the D1 generator was proven at d3a53f7 (identical except this fix): D1 cut the west skirting at
        # the wrong place (y 4090-4990), so it ran across door D1 (y 550-1450)
        for detail in ("construction", "finish"):
            a = demo.demo_room({"detail": detail})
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


class UpgradeTest(unittest.TestCase):
    def test_upgrade_keeps_clear_of_existing_furniture(self):
        plain = _room(dict(ROOM))
        d = layout({"room_type": "bedroom", "room": plain["room"]})
        # footprints as the plugin reads them: bounds of each furniture group, [[min], [max]] in the room group's frame
        boxes = {}
        for k, _n, _r, lo, hi, _v, _f in world_parts([o for o in d["operations"] if o["op"] in ("furniture", "box")]):  # built + placeholder
            b = boxes.setdefault(k, [list(lo), list(hi)])
            b[0], b[1] = [min(p) for p in zip(b[0], lo)], [max(p) for p in zip(b[1], hi)]
        foot = list(boxes.values())
        bare = _room({**ROOM, "preset": "finished", "openings": plain["room"]["openings"]})
        up = _room({**ROOM, "preset": "finished", "openings": plain["room"]["openings"], "existing_furniture": foot})
        self.assertFalse(up["warnings"])

        def skirting_overlaps(r):  # skirting pieces that run under a furniture footprint (plan overlap > 1 mm)
            n = 0
            for o in (o for o in r["operations"] if o["name"].startswith("Skirting")):
                vs = [(v[0] + o["at"][0], v[1] + o["at"][1]) for v in o["mesh"]["v"]]
                lo, hi = [min(v[k] for v in vs) for k in (0, 1)], [max(v[k] for v in vs) for k in (0, 1)]
                n += any(all(min(hi[k], f[1][k]) - max(lo[k], f[0][k]) > 1 for k in (0, 1)) for f in foot)
            return n

        self.assertGreater(skirting_overlaps(bare), 0)  # the test furniture really stands where skirting would run
        self.assertEqual(skirting_overlaps(up), 0)  # upgraded: skirting stops at every piece
        self.assertEqual(clashes(world_parts(up["operations"] + d["operations"])), [])


class D1LimitsTest(unittest.TestCase):
    """Milestone B fixes for the D1 limitations, through the shared pipeline (demo and finished rooms alike)."""

    def test_reveals_paint_profiles(self):
        from architect_engine.furniture import geom as g
        from test_architecture import mesh

        r = demo.demo_room()
        ops = {o["name"]: o for o in r["operations"]}
        for oid in ("D1", "W1", "W2", "W3"):  # every wall opening has plaster returns on both jambs and the head
            for side in ("left", "right", "head"):
                o = ops[f"Reveal plaster {oid} {side}"]
                self.assertTrue(o.get("face_finish"), (oid, side))  # finished with the inside paint
        # the stone sill covers the whole reveal depth: from 30 mm outside the outer face to 30 mm inside the inner face
        w1 = ops["W1 - Window - sliding"]["tree"]
        sill = next(c for c in w1["children"] if c["name"] == "Window sill")
        ys = [v[1] for v in sill["meshes"][0]["v"]]
        self.assertEqual((min(ys), max(ys)), (-30, 230 + 30))
        # paint is measured below the false ceiling only; plaster keeps the full height
        p = ops["Plaster S inside"]
        self.assertLess(p["finish_quantity"]["value"], p["quantity"]["value"])
        paint = next(l for l in r["schedule"] if l["item"] == "AI Warm White Paint on Plaster S inside")
        self.assertEqual(paint["quantity"], p["finish_quantity"]["value"])
        self.assertIn("above it left unfinished", paint["note"])
        # GI members are sheet profiles (hollow C / L), not solid bars
        fr = next(o for o in r["operations"] if o["name"] == "GI framing - dressing")["tree"]
        sec = next(c for c in fr["children"] if c["name"] == "Ceiling section")
        m = mesh(sec["meshes"][0])
        vs = sec["meshes"][0]["v"]
        bbox = 1.0
        for i in range(3):
            bbox *= max(v[i] for v in vs) - min(v[i] for v in vs)
        self.assertEqual(g.check(m), (True, True))
        self.assertLess(g.volume(m), 0.2 * bbox)


if __name__ == "__main__":
    unittest.main()
