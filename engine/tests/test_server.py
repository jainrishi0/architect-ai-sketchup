import json
import threading
import unittest
import urllib.error
import urllib.request

from architect_engine import PROTOCOL
from architect_engine.server import make_server


class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(port=0)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, path, body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        hdrs = {"Content-Type": "application/json"} if body is not None else {}
        hdrs.update(headers or {})
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_health(self):
        status, data = self.call("/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["protocol"], PROTOCOL)

    def test_room_geometry(self):
        status, data = self.call("/v1/architecture/room", {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200})
        self.assertEqual(status, 200)
        ops = {o["name"]: o for o in data["operations"]}
        self.assertEqual(len(ops), 5)
        self.assertEqual(ops["Wall North"]["origin"], [0, 4800, 0])
        self.assertEqual(ops["Wall East"]["size"], [200, 4600, 3000])
        self.assertEqual(ops["Floor"]["origin"], [0, 0, -100])
        self.assertEqual(data["room"], {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200})

    def test_rejects_bad_values(self):
        for bad in ({"width_mm": -1}, {"width_mm": "4000"}, {"width_mm": True}, {"width_mm": 300}):
            status, data = self.call("/v1/architecture/room", bad)
            self.assertEqual(status, 400, bad)
            self.assertIn("error", data)

    def test_rejects_non_json_post(self):
        status, _ = self.call("/v1/architecture/room", {}, {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)

    def test_materials_and_catalog(self):
        _, mats = self.call("/v1/materials")
        self.assertTrue(all({"id", "name", "color"} <= m.keys() for m in mats["materials"]))
        _, cat = self.call("/v1/furniture/catalog")
        self.assertIn("bedroom", cat["room_types"])
        self.assertIn("bed_double", [i["id"] for i in cat["items"]])

    ROOM = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}

    def test_bedroom_layout_fits_and_keeps_clearance(self):
        status, data = self.call("/v1/interior/layout", {"room_type": "bedroom", "room": self.ROOM})
        self.assertEqual(status, 200)
        boxes = [o for o in data["operations"] if o["op"] == "box"]
        self.assertEqual(len(boxes), 3, data["warnings"])
        for b in boxes:  # inside the 3600 x 4600 interior, offset by the 200 mm wall
            self.assertGreaterEqual(min(b["origin"][:2]), 200)
            self.assertLessEqual(b["origin"][0] + b["size"][0], 3800)
            self.assertLessEqual(b["origin"][1] + b["size"][1], 4800)
        self.assertEqual({o["target"] for o in data["operations"] if o["op"] == "paint"},
                         {"Floor", "Wall South", "Wall North", "Wall West", "Wall East"})

    def test_small_room_skips_items_with_warning(self):
        small = {**self.ROOM, "width_mm": 2200, "depth_mm": 2600}
        _, data = self.call("/v1/interior/layout", {"room_type": "bedroom", "room": small})
        self.assertTrue(data["warnings"])
        self.assertLess(len([o for o in data["operations"] if o["op"] == "box"]), 3)

    def test_furniture_item(self):
        _, data = self.call("/v1/furniture/item", {"item": "desk", "room": self.ROOM})
        op = data["operations"][0]
        self.assertEqual(op["origin"], [200 + 1200, 200 + 2000, 0])
        status, _ = self.call("/v1/furniture/item", {"item": "wardrobe", "room": {**self.ROOM, "width_mm": 1500}})
        self.assertEqual(status, 400)
        status, _ = self.call("/v1/furniture/item", {"item": "spaceship"})
        self.assertEqual(status, 400)

    def test_boq_groups_parts(self):
        parts = [
            {"category": "Wall", "name": "Wall South", "material": "AI White Paint", "volume_m3": 2.4},
            {"category": "Wall", "name": "Wall North", "material": "AI White Paint", "volume_m3": 2.4},
            {"category": "Furniture", "name": "Furniture - Desk", "material": "AI Walnut", "volume_m3": 0.54},
        ]
        _, data = self.call("/v1/boq", {"parts": parts})
        self.assertEqual(data["part_count"], 3)
        self.assertEqual(data["total_volume_m3"], 5.34)
        wall = next(r for r in data["rows"] if r["category"] == "Wall")
        self.assertEqual((wall["count"], wall["volume_m3"]), (2, 4.8))
        self.assertIn("Desk", [r["item"] for r in data["rows"]])
        status, _ = self.call("/v1/boq", {"parts": [{"volume_m3": -1}]})
        self.assertEqual(status, 400)

    def test_rejects_foreign_host(self):
        status, _ = self.call("/health", headers={"Host": "evil.example:8765"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
