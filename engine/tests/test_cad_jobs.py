"""cad.* jobs: the panel's CAD tools draw the built house (rooms + openings from SketchUp) through cad_jobs."""
import os
import tempfile
import unittest
from unittest import mock

from architect_engine import cad_bridge as B
from architect_engine import cad_jobs as J

SCENE = {"name": "T", "ext_wall_mm": 230, "int_wall_mm": 150, "rooms": [
    {"name": "Living", "type": "living", "x0": 0, "y0": 0, "x1": 4500, "y1": 4000},
    {"name": "Kitchen", "type": "kitchen", "x0": 4650, "y0": 0, "x1": 7000, "y1": 2800},
    {"name": "Master Bedroom", "type": "bedroom", "x0": 0, "y0": 4150, "x1": 4000, "y1": 7500},
    {"name": "Bath", "type": "bathroom", "x0": 4150, "y0": 4150, "x1": 5600, "y1": 6200},
    {"name": "Bedroom 2", "type": "bedroom", "x0": 5750, "y0": 2950, "x1": 7000, "y1": 7500}],
    "openings": [{"kind": "door", "centre": [4575, 2000], "width_mm": 900},
                 {"kind": "window", "centre": [2000, -115], "width_mm": 1800, "sill_mm": 900, "height_mm": 1200},
                 {"kind": "door", "centre": [2000, 4075], "width_mm": 900},
                 {"kind": "window", "centre": [9000, 9000], "width_mm": 1200}]}  # the last one is nowhere near a wall


class CadJobs(unittest.TestCase):
    def test_plan_from_scene_is_a_legal_archcad_plan(self):
        plan = J.plan_from_scene(SCENE)
        self.assertEqual(len(plan["rooms"]), 5)
        self.assertEqual(min(r["x"] for r in plan["rooms"]), 230)  # shifted so the outer wall starts at 0
        self.assertEqual(plan["footprint"]["partition_mm"], 150)
        self.assertEqual(len(plan["openings"]), 3)
        self.assertTrue(any("not in any room wall" in n for n in plan["notes"]))
        spec, b = B._building({"rooms": plan["rooms"], "footprint": plan["footprint"], "openings": plan["openings"]})
        self.assertEqual(len(b.rooms), 5)

    def test_overlap_and_zero_gap_are_repaired(self):
        sc = {"rooms": [{"name": "A", "type": "living", "x0": 0, "y0": 0, "x1": 4000, "y1": 4000},
                        {"name": "A", "type": "bedroom", "x0": 3900, "y0": 0, "x1": 7000, "y1": 4000},  # overlaps, same name
                        {"name": "C", "type": "kitchen", "x0": 0, "y0": 4000, "x1": 3000, "y1": 6000}]}  # touches: no wall
        plan = J.plan_from_scene(sc)
        self.assertEqual(sorted(r["name"] for r in plan["rooms"]), ["A", "A 2", "C"])
        B._building({"rooms": plan["rooms"], "footprint": plan["footprint"]})

    def test_no_rooms_is_a_clear_error(self):
        with self.assertRaises(B.CadBridgeError):
            J.plan_from_scene({"rooms": []})

    def test_feature_walls_from_the_house_write_sheets(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(J, "_png", return_value=False):
            seen = []
            r = J.job("feature_wall_sheets", {"scene": SCENE, "dir": d}, lambda p, m="": seen.append(p))
            self.assertIn("Master Bedroom", r["rooms"])
            self.assertTrue(r["sheets"])
            for s in r["sheets"]:
                self.assertTrue(os.path.getsize(s["svg"]) > 1000 and os.path.getsize(s["dxf"]) > 1000)
            self.assertEqual(seen[-1], 1.0)
            self.assertTrue(r["warnings"])  # no preview pictures: said, not silent

    def test_interiors_and_audit(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(J, "_png", return_value=False):
            r = J.job("interior_sheets", {"scene": SCENE, "dir": d}, lambda p, m="": None)
            self.assertIn("Kitchen", r["rooms"])
            a = J.job("plan_audit", {"scene": SCENE, "dir": d}, lambda p, m="": None)
            self.assertIn("total_fails", a["report"])

    def test_sheets_use_the_models_own_furniture(self):
        import copy
        sc = copy.deepcopy(SCENE)
        sc["rooms"][1]["pieces"] = [{"name": "Kitchen base cabinets", "cat": "Joinery", "x0": 4700, "y0": 0, "x1": 7000, "y1": 600, "z0": 0, "z1": 850},
                                    {"name": "Hob", "x0": 5400, "y0": 20, "x1": 6000, "y1": 560, "z0": 850, "z1": 900}]
        sc["rooms"][3]["pieces"] = [{"name": "WC", "x0": 4200, "y0": 5600, "x1": 4900, "y1": 6150, "z0": 0, "z1": 800}]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(J, "_png", return_value=False):
            r = J.job("interior_sheets", {"scene": sc, "dir": d}, lambda p, m="": None)
            self.assertTrue(any("Kitchen: from the model base-unit, hob" in n for n in r["notes"]), r["notes"])
            self.assertTrue(any(n.startswith("Bath: from the model wc") for n in r["notes"]), r["notes"])
        from archcad import drawing
        self.assertTrue(drawing.fixtures.__module__.endswith("interiors"))  # patched only while the job runs

    def test_unknown_tool_and_library(self):
        with self.assertRaises(B.CadBridgeError):
            J.job("nope", {}, lambda p, m="": None)
        self.assertIn("paths", J.job("block_library_status", {}, lambda p, m="": None))


if __name__ == "__main__":
    unittest.main()
