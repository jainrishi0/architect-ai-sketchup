"""AI10: material audit for renderers, and composed views beyond the eye-level room views (axonometrics, walkthrough)."""

import json
import tempfile
import unittest

from shapely.geometry import Point, Polygon

from architect_engine import cad_house as C
from architect_engine import layout_solver as S
from architect_engine import materials as M

from tests.test_project import DUPLEX


class Materials(unittest.TestCase):
    def test_every_finish_carries_what_a_renderer_needs(self):
        a = M.audit()
        self.assertEqual(a["gaps"], [])
        rows = {r["id"]: r for r in a["finishes"]}
        self.assertTrue(all(r["roughness"] is not None and r["metallic"] is not None for r in rows.values()))
        self.assertTrue(all(r["alpha"] < 1 for r in rows.values() if r["category"] == "Glass"))
        tex = [r for r in rows.values() if r["textured"]]
        self.assertGreater(len(tex), 40)
        self.assertTrue(all(r["license"] and r["source"] and r["tile_mm"] for r in tex))  # provenance and real size
        self.assertTrue(all(any(m.startswith("nor") for m in r["maps"]) for r in tex if r["available"]))
        self.assertTrue(rows["oak"]["grain"])  # wood grain runs one way

    def test_a_gap_is_reported(self):
        from architect_engine.furniture.finishes import FINISHES
        saved = FINISHES["clear_glass"].pop("alpha")
        try:
            self.assertIn("clear_glass: glass without transparency", M.audit()["gaps"])
        finally:
            FINISHES["clear_glass"]["alpha"] = saved


class Views(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        o = S.from_brief(DUPLEX, tempfile.mkdtemp())["options"][0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            cls.out = C.build(json.load(f1), json.load(f2))

    def test_an_axonometric_per_storey(self):
        axo = [v for v in self.out["report"]["views_extra"] if v["kind"] == "axonometric"]
        self.assertEqual([v["name"] for v in axo], [f"{s['name']} axonometric" for s in self.out["storeys"]])
        for v in axo:
            self.assertTrue(v["parallel"])
            self.assertGreater(v["eye"][2], v["target"][2])  # from above
            self.assertLess(v["eye"][0], v["target"][0])
            self.assertLess(v["eye"][1], v["target"][1])  # from the south-west

    def test_the_walkthrough_goes_room_to_room_through_doorways(self):
        w = next(v for v in self.out["report"]["views_extra"] if v["kind"] == "walkthrough")
        rooms = [Polygon(r["outline"]).buffer(5) for r in self.out["report"]["rooms"] if r["storey"] == "Ground"]
        doors = [tuple(s["centre"]) for s in self.out["report"]["schedule"] if s["storey"] == "Ground" and s["kind"] in ("door", "passage")]
        pts = w["path"]
        self.assertGreaterEqual(len(pts), 7)
        self.assertTrue(all(p[2] == 1600 for p in pts))
        self.assertTrue(any(rm.contains(Point(pts[0][:2])) for rm in rooms))
        for a, door, b in zip(pts[1::3], pts[2::3], pts[3::3]):
            self.assertIn(tuple(door[:2]), doors)
            self.assertTrue(any(rm.contains(Point(a[:2])) for rm in rooms) and any(rm.contains(Point(b[:2])) for rm in rooms))
        self.assertNotIn("bathroom", w["rooms"])  # no dead-end service rooms on a presentation walk
        self.assertIn("living", w["rooms"])


if __name__ == "__main__":
    unittest.main()
