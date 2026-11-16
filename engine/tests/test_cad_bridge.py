"""The vendored CAD generators run through cad_bridge and write real DXF + SVG files from plain dict input."""
import json
import os
import tempfile
import unittest

from architect_engine import cad_bridge as B

BENCH = os.path.join(B.VENDOR, "archcad_extras", "benchmark")


def load(*parts):
    with open(os.path.join(BENCH, *parts), encoding="utf-8") as f:
        return json.load(f)


def real(files, ext=None):
    return all(os.path.isfile(f) and os.path.getsize(f) > 500 for f in files if not ext or f.endswith(ext))


class CadBridge(unittest.TestCase):
    def test_wardrobe_kit(self):
        with tempfile.TemporaryDirectory() as d:
            r = B.wardrobe_sheets({"width_mm": 2400, "preset": "dresser"}, d)
            self.assertEqual(len(r["sheets"]), 8)  # four drawings, each with its superhatch twin
            self.assertEqual(len(r["files"]), 16)
            self.assertTrue(real(r["files"]))
            self.assertGreater(r["hinges"], 0)
            self.assertIn("symmetrical", r["presets"])
            with open(r["files"][0], encoding="ascii") as fh:
                self.assertTrue(fh.read().startswith("0\nSECTION"))

    def test_wardrobe_bad_input_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(B.CadBridgeError) as cm:
            B.wardrobe_sheets({"width_mm": 100}, d)
        self.assertIn("wardrobe", str(cm.exception))

    def test_halo_ceiling(self):
        with tempfile.TemporaryDirectory() as d:
            r = B.halo_ceiling({}, d)
            self.assertEqual(len(r["sheets"]), 22)
            self.assertTrue(real(r["files"]))
            with self.assertRaises(B.CadBridgeError):
                B.halo_ceiling({"width_mm": 3000, "depth_mm": 3000}, d)

    def test_feature_walls_and_ceilings_from_a_spec(self):
        with tempfile.TemporaryDirectory() as d:
            r = B.feature_wall_sheets({"spec": load("two-bedroom-apartment", "apartment.json"), "rooms_filter": ["Bedroom 01"]}, d)
            self.assertEqual(r["rooms"], ["Bedroom 01"])
            names = [s["name"] for s in r["sheets"]]
            self.assertTrue(any(n.startswith("wall-elevation-bedroom-01") for n in names), names)
            self.assertTrue(any(n.startswith("ceiling-bedroom-01") for n in names), names)
            self.assertTrue(real(r["files"]))

    def test_interiors_from_plain_rooms(self):
        rooms = [{"name": "Kitchen", "type": "kitchen", "x": 200, "y": 200, "w": 3000, "d": 2700},
                 {"name": "Bath", "type": "bathroom", "x": 3300, "y": 200, "w": 1600, "d": 2300}]
        op = [{"name": "D1", "room": "Kitchen", "side": "S", "offset_mm": 300, "width_mm": 900, "kind": "door", "height_mm": 2100},
              {"name": "D2", "room": "Bath", "side": "S", "offset_mm": 400, "width_mm": 750, "kind": "door", "height_mm": 2100}]
        with tempfile.TemporaryDirectory() as d:
            r = B.interior_sheets({"rooms": rooms, "openings": op}, d)
            self.assertEqual(r["rooms"], ["Kitchen", "Bath"])
            self.assertTrue(any(s["name"].startswith("interior-elevations-kitchen") for s in r["sheets"]))
            self.assertTrue(real(r["files"]))

    def test_plan_input_errors_are_clear(self):
        with tempfile.TemporaryDirectory() as d:
            for bad in ({}, {"rooms": [{"name": "A"}]}, {"rooms": [{"name": "A", "x": 0, "y": 0, "w": 100, "d": 100},
                                                                   {"name": "B", "x": 50, "y": 0, "w": 100, "d": 100}]}):
                with self.assertRaises(B.CadBridgeError):
                    B.interior_sheets(bad, d)

    def test_plan_audit_of_a_spec_and_of_briefs(self):
        with tempfile.TemporaryDirectory() as d:
            r = B.plan_audit({"spec": load("two-bedroom-apartment", "apartment.json")}, d)
            self.assertTrue(real(r["files"]))
            self.assertIn("not code compliance", r["caveat"])
            r2 = B.plan_audit({"briefs": ["2bhk 30x40 ft"]}, d)
            self.assertIn("2bhk 30x40 ft", r2["per_plan"])

    def test_block_library_status_names_missing_paths(self):
        keep = {k: os.environ.pop(k, None) for k in ("ARCHCAD_BLOCK_LIBRARY", "ARCHCAD_DESIGNCENTER_DIR")}
        os.environ["ARCHCAD_BLOCK_LIBRARY"] = os.path.join(tempfile.gettempdir(), "no_such_block_library")
        try:
            s = B.block_library_status()
            self.assertFalse(s["all_found"])
            self.assertIn("no_such_block_library", s["message"])
            self.assertIn("ARCHCAD_BLOCK_LIBRARY", s["message"])
            self.assertTrue(s["catalog"])  # the catalogue (picks and sizes) travels with the repo
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
