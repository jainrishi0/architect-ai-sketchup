"""AI0: design decisions are data. The default specification reproduces the house exactly; a room-level change alters
only that room; invalid specifications are rejected naming the bad value; unresolved decisions are never guessed."""

import copy
import hashlib
import json
import unittest

from architect_engine import cad_house as H
from architect_engine import design_spec as D
from house_fixture import dump, profile


def _ops(design=None):
    return H.build(dump(), profile(), design=design)


def _zones(out):
    """operations grouped by zone, as hashes (zone = storey / room)."""
    z = {}
    for o in out["operations"]:
        key = "/".join(p["name"] for p in o["path"])
        z.setdefault(key, []).append(json.dumps(o, sort_keys=True))
    return {k: hashlib.sha256("".join(sorted(v)).encode()).hexdigest() for k, v in z.items()}


class DesignSpecTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = _ops()
        cls.zones = _zones(cls.base)

    def test_default_spec_is_the_pre_ai0_house(self):
        explicit = _ops(copy.deepcopy(D.DEFAULT))
        h = lambda o: hashlib.sha256(json.dumps(o["operations"], sort_keys=True).encode()).hexdigest()  # noqa: E731
        self.assertEqual(h(explicit), h(self.base))
        # pre-AI0 output (commit 0fa69ab, synthetic house): same op count, the same 6 floor finishes and 3 coves
        # AI2a: 200 + 2 centre boards + 4 lights - 1 cove; AI2c: + 2 external renders = 207. Q2: one wall op per wall,
        # 2 x 14 instead of 2 (+26); Q3: 10 columns, 8 chajjas, plinth, parapet, screed (+21); Q4: 3 cornices (+3) = 257;
        # Q7: GI framing over the 2 board ceilings (+2); Q9: no feature panel behind the sofa in front of a window (-1)
        # Q11 review: decor - 4 plants, 3 art, 1 shower (+8) = 266; P1 lighting design: 60 downlights instead of 84 (-24) = 242
        # P2 kitchen fit-out: sink, hob, chimney, fridge, 5 backsplashes, 4 under-cabinet LEDs (+13), less the wall unit over
        # the hob and the base + wall units the fridge replaces (-3) = 252
        # real-house fixes: downlight grids may step down to 900 mm, so rooms reach their lux (+3) = 255
        # the upper slab is one solid with the stair well as a hole (was 4 clipped pieces): -3 = 252
        self.assertEqual(len(self.base["operations"]), 275)  # arch pass 2026-11-16: +2 bedside pendants +1 coffee-table cluster; roof drainage (2026-11-14): +1; P1 (2026-11-10): 2 fewer downlights under the lit cove (COVE_SHARE 0.5); AI7 (2026-11-14): +21 plinth beams (ground walls and openings)
        self.assertEqual(sum(o["name"].startswith("Cove ceiling") for o in self.base["operations"]), 2)  # living: stair well (AI2a)

    def test_room_inventory(self):
        rooms = self.base["report"]["rooms"]
        self.assertEqual([r["id"] for r in rooms], ["G-R1", "G-R2", "G-R3", "F-R1", "F-R2", "F-R3"])
        by = {r["id"]: r for r in rooms}
        for r in rooms:
            self.assertGreater(r["area_m2"], 10)
            self.assertIn(r["type_source"], ("plan furniture", "drawing profile", "unknown", "design"))
        self.assertEqual({r["type"] for r in rooms}, {"living", "kitchen", "dining", "study", "bedroom", "bathroom"})
        kitchen = next(r for r in rooms if r["type"] == "kitchen")
        self.assertEqual(kitchen["type_source"], "drawing profile")  # no kitchen blocks: typed by the profile
        self.assertEqual(by[next(r["id"] for r in rooms if r["type"] == "bedroom")]["type_source"], "plan furniture")

    def test_one_room_change_touches_only_that_room(self):
        bed = next(r for r in self.base["report"]["rooms"] if r["type"] == "bedroom")
        out = _ops({"rooms": {bed["id"]: {"walls": "sage_paint", "floor": "terrazzo", "ceiling": {"type": "flat"}, "sources": {"walls": "user"}}}})
        changed = {k for k, v in _zones(out).items() if self.zones.get(k) != v}
        self.assertEqual(changed, {"First floor/Bedroom"})
        names = [o["name"] for o in out["operations"] if o["path"][1]["name"] == "Bedroom"]
        self.assertNotIn("Cove ceiling - First bedroom", names)
        lining = next(o for o in out["operations"] if o["name"] == "Wall finish - First bedroom")
        mats = {n["material"]["id"] for n in lining["tree"]["children"]}
        self.assertEqual(mats, {"sage_paint"})

    def test_room_type_and_name_override(self):
        study = next(r for r in self.base["report"]["rooms"] if r["type"] == "study")
        out = _ops({"rooms": {study["id"]: {"type": "bedroom", "name": "Guest bedroom"}}})
        zones = {o["path"][1]["name"] for o in out["operations"] if o["path"][0]["name"] == "First floor"}
        self.assertIn("Guest bedroom", zones)
        r = next(r for r in out["report"]["rooms"] if r["id"] == study["id"])
        self.assertEqual((r["type"], r["type_source"], r["name"]), ("bedroom", "design", "Guest bedroom"))

    def test_unresolved_is_left_out_and_reported(self):
        liv = next(r for r in self.base["report"]["rooms"] if r["type"] == "living")
        out = _ops({"rooms": {liv["id"]: {"sources": {"walls": "unresolved", "ceiling": "unresolved"}}}})
        names = [o["name"] for o in out["operations"]]
        self.assertNotIn("Wall finish - Ground living", names)
        self.assertNotIn("Cove ceiling - Ground living", names)
        self.assertIn({"room": liv["id"], "decision": "walls"}, out["report"]["unresolved"])
        self.assertIn({"room": liv["id"], "decision": "ceiling"}, out["report"]["unresolved"])

    def test_style_reaches_the_furniture_generators(self):
        out = _ops({"style": "japandi"})
        sofa = next(o for o in out["operations"] if o.get("item", {}).get("template") == "sofa_straight")
        self.assertEqual(sofa["item"]["spec"]["style"], "japandi")
        base_sofa = next(o for o in self.base["operations"] if o.get("item", {}).get("template") == "sofa_straight")
        self.assertNotEqual(json.dumps(sofa["tree"], sort_keys=True), json.dumps(base_sofa["tree"], sort_keys=True))  # real construction change

    def test_invalid_specs_are_rejected(self):
        bad = [({"colour": "red"}, "unknown keys"), ({"style": "baroque"}, "style"), ({"rooms": {"bedroom": {}}}, "room id"),
               ({"rooms": {"G-R1": {"floor": "gold_leaf"}}}, "unknown finish"), ({"rooms": {"G-R1": {"ceiling": {"type": "cove", "width_mm": 50}}}}, "width_mm"),
               ({"rooms": {"G-R1": {"sources": {"floor": "guess"}}}}, "sources"), ({"room_types": {"ballroom": {}}}, "room type"),
               ({"rooms": {"G-R1": {"walls": {"lower": "marble_tile"}}}}, "walls"), ({"rooms": {"G-R1": {"skirting": "yes"}}}, "skirting")]
        for spec, words in bad:
            with self.assertRaises(ValueError) as e:
                D.validate(spec)
            self.assertIn(words, str(e.exception), spec)

    def test_house_job(self):
        """AI1: the engine job reads the plan dump from a file, validates the design, and in inventory mode returns no
        operations; every room zone carries its stable room id."""
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            dp = os.path.join(tmp, "plan.sketchup_import.json")
            with open(dp, "w", encoding="utf-8") as f:
                json.dump(dump(), f)
            inv = H.job({"dump_path": dp, "profile": profile(), "inventory_only": True})
            self.assertNotIn("operations", inv)
            self.assertEqual(len(inv["report"]["rooms"]), 6)
            self.assertIn("parquet_oak", [k for k, _ in inv["choices"]["finishes"]])
            full = H.job({"dump_path": dp, "profile": profile()})
            self.assertEqual(full["operations"], self.base["operations"])
            rooms = {o["path"][1].get("room_id") for o in full["operations"] if o["path"][1]["type"] == "zone" and o["path"][1]["zone"] == "room"}
            self.assertEqual(rooms, {r["id"] for r in inv["report"]["rooms"]})
            for bad in ({"dump_path": os.path.join(tmp, "missing.json"), "profile": profile()},
                        {"dump_path": dp, "profile": profile(), "design": {"rooms": {"G-R1": {"floor": "gold"}}}},
                        {"dump_path": dp, "profile": profile(), "lod": 9}, {"dump_path": "C:/Windows/win.ini", "profile": profile()}):
                with self.assertRaises(ValueError):
                    H.job(bad)

    def test_geometry_for_any_room_outline(self):
        """AI2a: inward offsets of L-shaped rooms stay valid; a ring too wide for the room is refused; boards cover the
        region exactly minus their holes; a polygon cove builds closed solids for an L-shaped room."""
        from architect_engine.furniture import geom as g
        from architect_engine.furniture.catalog import world_meshes

        L = [(0, 0), (6000, 0), (6000, 3000), (3000, 3000), (3000, 5000), (0, 5000)]
        inner = H._offset(L, 420)
        self.assertEqual(len(inner), 6)
        self.assertAlmostEqual(abs(H._area(inner)), (6000 - 840) * (3000 - 840) + (3000 - 840) * (5000 - 3000), delta=1)
        self.assertIsNone(H._offset([(0, 0), (1000, 0), (1000, 800), (0, 800)], 420))  # ring wider than the room
        holes = [(1000, 1000, 1076, 1076), (4000, 1500, 4076, 1576)]
        boxes = H._boards(L, holes, 0, 12)
        area = sum((max(v[0] for v in b.v) - min(v[0] for v in b.v)) * (max(v[1] for v in b.v) - min(v[1] for v in b.v)) for b in boxes)
        self.assertAlmostEqual(area, abs(H._area(L)) - 2 * 76 * 76, delta=1)
        cove = H._cove(L, 2800, "Ground", "living")
        self.assertIsNotNone(cove)
        for n, vs, fs in world_meshes(cove["tree"]):
            m = g.Mesh()
            m.v, m.f = vs, fs
            self.assertEqual(g.check(m), (True, True), n["name"])
        pts, note = H._light_points(L, 600)
        self.assertIsNone(note)
        self.assertTrue(all(H.inside(p, L) for p in pts) and len(pts) >= 6)
        corridor = [(0, 0), (8000, 0), (8000, 1100), (0, 1100)]
        pts, note = H._light_points(corridor, 600)
        self.assertEqual({round(p[1]) for p in pts}, {550})  # one centred row along a 1100 mm corridor
        self.assertIn("narrow", note)
        self.assertEqual(len(pts), 6)


if __name__ == "__main__":
    unittest.main()
