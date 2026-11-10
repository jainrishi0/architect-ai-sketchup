"""AI7: architectural modelling families. M1: ceiling features (slats, baffles, beams, layered)."""

import json
import tempfile
import unittest

from architect_engine import cad_house as C
from architect_engine import ceilings as CL
from architect_engine import design_spec as DS
from architect_engine import layout_solver as S
from architect_engine.furniture import geom as g

from tests.test_layout_solver import BRIEFS

FACE = [(0, 0), (5000, 0), (5000, 4000), (0, 4000)]


def meshes(tree):
    for m in tree.get("meshes", []):
        mm = g.Mesh()
        mm.v, mm.f = m["v"], m["f"]
        yield tree["name"], mm
    for c in tree.get("children", []):
        yield from meshes(c)


class CeilingFeatures(unittest.TestCase):
    def test_every_feature_is_closed_sized_and_documented(self):
        for k, n in (("slats", 31), ("baffles", 13), ("beams", 4), ("layered", 2)):
            with self.subTest(k):
                fx = CL.feature(FACE, 2880, k)
                ms = list(meshes(fx["tree"]))
                self.assertEqual(len(ms), n)
                self.assertTrue(all(g.check(m) == (True, True) for _, m in ms))
                lo = min(min(v[2] for v in m.v) for _, m in ms)
                self.assertTrue(all(max(v[2] for v in m.v) <= 2880 + 1e-6 for _, m in ms))  # hung under the soffit
                self.assertGreater(lo, 2880 - 260)
                self.assertTrue(fx["bom"])

    def test_members_run_along_the_long_side_and_beams_span_the_short_one(self):
        slats = list(meshes(CL.feature(FACE, 2880, "slats")["tree"]))
        lo, hi = g.bounds(slats[0][1])
        self.assertGreater(hi[0] - lo[0], hi[1] - lo[1])  # long in x (the room is long in x)
        beam = list(meshes(CL.feature(FACE, 2880, "beams")["tree"]))[0][1]
        lo, hi = g.bounds(beam)
        self.assertEqual(round(hi[1] - lo[1]), 4000)  # wall to wall across the 4 m span

    def test_small_rooms_and_bad_values_are_refused(self):
        self.assertIsNone(CL.feature([(0, 0), (1500, 0), (1500, 1200), (0, 1200)], 2880, "slats"))
        with self.assertRaises(ValueError):
            CL.feature(FACE, 2880, "coffers")
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {"A-R1": {"ceiling": {"type": "flat", "feature": "coffers"}}}})
        DS.validate({"rooms": {"A-R1": {"ceiling": {"type": "false", "drop_mm": 120, "feature": "slats", "feature_finish": "walnut"}}}})

    def test_the_builder_adds_the_feature_and_keeps_downlights_clear(self):
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["2bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        liv = next(x["id"] for x in base["report"]["rooms"] if x["type"] == "living")
        out = C.build(dump, prof, design={"rooms": {liv: {"ceiling": {"type": "false", "drop_mm": 120, "feature": "slats"}}}})
        names = [o["name"] for o in out["operations"]]
        self.assertTrue(any(n.startswith("Ceiling slats") for n in names))
        self.assertEqual(sum(n.startswith("Linear light") for n in names), 2)
        self.assertIn("slatted", out["report"]["ceiling_notes"][liv])
        slat_op = next(o for o in out["operations"] if o["name"].startswith("Ceiling slats"))
        x0 = min(min(v[0] for v in m.v) for _, m in meshes(slat_op["tree"]))
        x1 = max(max(v[0] for v in m.v) for _, m in meshes(slat_op["tree"]))
        y0 = min(min(v[1] for v in m.v) for _, m in meshes(slat_op["tree"]))
        y1 = max(max(v[1] for v in m.v) for _, m in meshes(slat_op["tree"]))
        lights = [o for o in out["operations"] if o["name"].startswith("Downlight") and o.get("tree")]
        for o in lights:  # no downlight inside the slatted panel
            for _, m in meshes(o["tree"]):
                cx, cy = sum(v[0] for v in m.v) / len(m.v), sum(v[1] for v in m.v) / len(m.v)
                self.assertFalse(x0 < cx < x1 and y0 < cy < y1, o["name"])



class HerringboneFloors(unittest.TestCase):  # AI7-M2
    def test_planks_cover_the_room_without_overlap_and_are_closed(self):
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from architect_engine import floors as FL
        pcs, info = FL.herringbone(FACE)
        room = Polygon(FACE)
        self.assertAlmostEqual(unary_union(pcs).area / room.area, 1.0, places=2)
        self.assertLess(sum(p.area for p in pcs) - unary_union(pcs).area, 1.0)  # no plank over another
        self.assertEqual(info["planks"], info["whole"] + info["cut"])
        self.assertGreater(info["whole"], 0)
        self.assertTrue(all(g.check(m) == (True, True) for m in FL.meshes(pcs, 0, 15)))

    def test_spec_words_and_photos_set_the_pattern(self):
        from architect_engine import instructions as I
        DS.validate({"rooms": {"A-R1": {"floor_pattern": "herringbone"}}})
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {"A-R1": {"floor_pattern": "basketweave"}}})
        out = I.apply("herringbone floor in the living room", rooms=[{"id": "G-R1", "name": "Living", "type": "living"}])
        self.assertTrue(any("herringbone" in a for a in out["applied"]), out)

    def test_the_builder_lays_planks_in_place_of_the_slab(self):
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["2bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        liv = next(x["id"] for x in base["report"]["rooms"] if x["type"] == "living")
        out = C.build(dump, prof, design={"rooms": {liv: {"floor_pattern": "herringbone"}}})
        fl = [o for o in out["operations"] if o["name"].startswith("Floor finish") and o.get("tree")
              and "herringbone" in o["item"]["category"]]
        self.assertEqual(len(fl), 1)
        planks = list(meshes(fl[0]["tree"]))
        self.assertGreater(len(planks), 100)
        self.assertIn(liv, out["report"]["floor_patterns"])
        self.assertEqual(len(out["operations"]), len(base["operations"]))  # replaced, not added

if __name__ == "__main__":
    unittest.main()
