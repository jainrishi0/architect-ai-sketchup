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
        status, data = self.call("/v1/demo/room", {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200})
        self.assertEqual(status, 200)
        ops = {o["name"]: o for o in data["operations"]}
        self.assertEqual(len(ops), 5)
        self.assertEqual(ops["Wall North"]["origin"], [0, 4800, 0])
        self.assertEqual(ops["Wall East"]["size"], [200, 4600, 3000])
        self.assertEqual(ops["Floor"]["origin"], [0, 0, -100])

    def test_rejects_bad_values(self):
        for bad in ({"width_mm": -1}, {"width_mm": "4000"}, {"width_mm": True}, {"width_mm": 300}):
            status, data = self.call("/v1/demo/room", bad)
            self.assertEqual(status, 400, bad)
            self.assertIn("error", data)

    def test_rejects_non_json_post(self):
        status, _ = self.call("/v1/demo/room", {}, {"Content-Type": "text/plain"})
        self.assertEqual(status, 415)

    def test_rejects_foreign_host(self):
        status, _ = self.call("/health", headers={"Host": "evil.example:8765"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
