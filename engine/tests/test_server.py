import json
import os
import threading
import time
import unittest
import urllib.error
import urllib.request

os.environ["ARCHITECT_ENGINE_TEST"] = "1"  # enables the test.slow job kind; must precede the import

from architect_engine import PROTOCOL  # noqa: E402
from architect_engine import server as engine_server  # noqa: E402
from architect_engine.server import make_server  # noqa: E402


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
        self.assertEqual(len(ops), 21)  # floor, 4 columns, 4 walls, 4 beams, 3 lintels, 2 chajjas, 3 doors/windows
        self.assertEqual((ops["Wall North"]["at"], ops["Wall North"]["rot"]), ([3800, 5000, 0], 180))
        self.assertEqual((ops["Wall East"]["at"], ops["Wall East"]["rot"]), ([4000, 200, 0], 90))
        self.assertEqual(ops["Floor"]["origin"], [0, 0, -100])
        self.assertEqual({k: data["room"][k] for k in ("width_mm", "depth_mm", "height_mm", "wall_mm")},
                         {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200})
        self.assertEqual(len(data["room"]["openings"]), 3)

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

    @staticmethod
    def footprint(op):
        """World plan rectangle of a layout op: generated furniture (rotated tree bounds + at) or a placeholder box."""
        import math

        from architect_engine.furniture.catalog import tree_bounds
        if op["op"] == "box":
            (x, y, _), (w, d, _) = op["origin"], op["size"]
            return (x, y, x + w, y + d)
        lo, hi = tree_bounds(op["tree"])
        c, s = round(math.cos(math.radians(op["rot"]))), round(math.sin(math.radians(op["rot"])))
        pts = [(px * c - py * s + op["at"][0], px * s + py * c + op["at"][1]) for px in (lo[0], hi[0]) for py in (lo[1], hi[1])]
        return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))

    def test_room_layouts_use_real_furniture_inside_the_walls(self):
        # every piece is a real generator now (desk, coffee table, office chair and bookcase replaced the blocks)
        expect = {"bedroom": {"bed", "bedside", "wardrobe", "desk"}, "living": {"sofa_straight", "tv_unit", "coffee_table"},
                  "dining": {"dining_table", "dining_chair"}, "kitchen": {"kitchen_base", "kitchen_wall"},
                  "office": {"desk", "office_chair", "bookcase"}}
        for kind, templates in expect.items():
            status, data = self.call("/v1/interior/layout", {"room_type": kind, "room": self.ROOM})
            self.assertEqual(status, 200, data)
            self.assertFalse(data["warnings"], (kind, data["warnings"]))
            built = [o for o in data["operations"] if o["op"] == "furniture" and o["item"]["type"] == "furniture"]
            self.assertEqual({o["item"]["template"] for o in built}, templates, kind)  # the F0-F3 generators, not boxes
            styled = [o for o in data["operations"] if o["op"] == "furniture" and o["item"].get("kind") == "styling"]
            self.assertEqual(len(styled), len(data["styling"]), kind)  # A5 rugs / curtains, all inside the walls
            for o in styled:
                r = self.footprint(o)
                self.assertTrue(r[0] >= 199.5 and r[1] >= 199.5 and r[2] <= 3800.5 and r[3] <= 4800.5, (kind, o["name"], r))
            self.assertFalse([o for o in data["operations"] if o["op"] == "box"], kind)  # no placeholder blocks
            self.assertTrue(all(i["generated"] for i in data["items"]), kind)
            rects = [(o["item"]["template"], self.footprint(o)) for o in built]
            for name, r in rects:  # inside the 3600 x 4600 interior, offset by the 200 mm wall
                self.assertTrue(r[0] >= 199.5 and r[1] >= 199.5 and r[2] <= 3800.5 and r[3] <= 4800.5, (kind, name, r))
            for i, (a, ra) in enumerate(rects):
                for b, rb in rects[i + 1:]:
                    if {a, b} == {"kitchen_base", "kitchen_wall"}:
                        continue  # wall cabinets hang above the base run
                    overlap = min(ra[2], rb[2]) - max(ra[0], rb[0]), min(ra[3], rb[3]) - max(ra[1], rb[1])
                    self.assertFalse(overlap[0] > 0.5 and overlap[1] > 0.5, (kind, a, b))
            painted = {o["target"] for o in data["operations"] if o["op"] == "paint"}
            self.assertTrue({"Floor", "Wall South", "Wall North", "Wall West", "Wall East"} <= painted)
            # the RCC frame is painted with the walls (no bare concrete band or lintel inside the room)
            self.assertTrue({"Beam S", "Beam N", "Column SW", "Column NE"} <= painted, painted)
        _, bed = self.call("/v1/interior/layout", {"room_type": "bedroom", "room": self.ROOM})
        rot = {o["item"]["template"]: o["rot"] for o in bed["operations"] if o["op"] == "furniture" and o["item"]["type"] == "furniture"}
        self.assertEqual((rot["bed"], rot["wardrobe"]), (0, 180))  # headboard on the north wall; wardrobe faces the room
        wr = self.footprint(next(o for o in bed["operations"] if o.get("item", {}).get("template") == "wardrobe"))
        self.assertAlmostEqual(wr[1], 200, delta=0.5)  # wardrobe back against the south wall

    def test_small_room_skips_items_with_warning(self):
        small = {**self.ROOM, "width_mm": 2200, "depth_mm": 2600}
        _, data = self.call("/v1/interior/layout", {"room_type": "bedroom", "room": small})
        self.assertTrue(data["warnings"])
        self.assertLess(len(data["items"]), 5)

    def test_furniture_item(self):
        _, data = self.call("/v1/furniture/item", {"item": "desk", "room": self.ROOM})
        op = data["operations"][0]
        self.assertEqual((op["op"], op["item"]["template"]), ("furniture", "desk"))  # the real desk, not a block
        self.assertEqual(self.footprint(op), (200 + 1200, 200 + 2000, 200 + 2400, 200 + 2600))  # centred in the 3600 x 4600 interior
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


    # --- Phase 2: jobs, cancellation, health, error handling ---

    def wait_job(self, job_id, until=("done", "failed", "cancelled"), timeout=10):
        deadline = time.time() + timeout
        while time.time() < deadline:
            _, data = self.call(f"/v1/jobs/{job_id}")
            if data["job"]["status"] in until:
                return data["job"]
            time.sleep(0.05)
        self.fail(f"job {job_id} did not reach {until}")

    def test_job_runs_room(self):
        status, data = self.call("/v1/jobs", {"kind": "architecture.room", "params": {"width_mm": 3000}})
        self.assertEqual(status, 202)
        job = self.wait_job(data["job"]["id"])
        self.assertEqual(job["status"], "done")
        self.assertEqual(job["progress"], 1.0)
        self.assertEqual(job["result"]["room"]["width_mm"], 3000)

    def test_job_validation_failure_is_reported(self):
        _, data = self.call("/v1/jobs", {"kind": "architecture.room", "params": {"width_mm": -5}})
        job = self.wait_job(data["job"]["id"])
        self.assertEqual(job["status"], "failed")
        self.assertIn("width_mm", job["error"])

    def test_job_progress_and_cancel(self):
        _, data = self.call("/v1/jobs", {"kind": "test.slow", "params": {"steps": 50, "step_s": 0.05}})
        jid = data["job"]["id"]
        running = self.wait_job(jid, until=("running",))
        time.sleep(0.3)
        _, mid = self.call(f"/v1/jobs/{jid}")
        self.assertGreater(mid["job"]["progress"], running["progress"])
        _, cancelled = self.call(f"/v1/jobs/{jid}/cancel", {})
        self.assertEqual(self.wait_job(jid)["status"], "cancelled")
        self.assertLess(cancelled["job"]["progress"], 1.0)

    def test_unknown_job_kind_and_missing_job(self):
        status, _ = self.call("/v1/jobs", {"kind": "launch.rockets"})
        self.assertEqual(status, 400)
        status, _ = self.call("/v1/jobs/nope")
        self.assertEqual(status, 404)
        status, _ = self.call("/v1/jobs/nope/cancel", {})
        self.assertEqual(status, 404)

    def test_health_reports_process(self):
        _, data = self.call("/health")
        self.assertEqual(data["pid"], os.getpid())
        self.assertIn("running", data["jobs"])

    def test_cad_inventory_job(self):
        fixture = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "fixtures", "sample_plan.dxf")
        _, data = self.call("/v1/jobs", {"kind": "cad.inventory", "params": {"path": os.path.abspath(fixture)}})
        job = self.wait_job(data["job"]["id"])
        self.assertEqual(job["status"], "done", job["error"])
        self.assertEqual(job["result"]["entity_count"], 4)
        _, bad = self.call("/v1/jobs", {"kind": "cad.inventory", "params": {"path": "nope.dwg"}})
        self.assertIn(".dxf", self.wait_job(bad["job"]["id"])["error"])

    def test_second_engine_cannot_share_the_port(self):
        with self.assertRaises(OSError):
            make_server(port=self.server.server_address[1])

    def test_unexpected_error_returns_json_500(self):
        def boom():
            raise RuntimeError("kaboom")
        engine_server.GET_ROUTES["/v1/boom"] = boom
        try:
            status, data = self.call("/v1/boom")
        finally:
            del engine_server.GET_ROUTES["/v1/boom"]
        self.assertEqual(status, 500)
        self.assertIn("kaboom", data["error"])
        self.assertEqual(self.call("/health")[0], 200)  # engine still serving


if __name__ == "__main__":
    unittest.main()
