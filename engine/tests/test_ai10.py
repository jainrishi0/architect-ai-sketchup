"""AI10: material audit for renderers, and composed views beyond the eye-level room views (axonometrics, walkthrough)."""

import json
import math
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
        self.assertTrue(all(r["alpha"] < 1 for r in rows.values() if r["category"] == "Glass" and (r.get("metallic") or 0) < 0.9))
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



def _png(path, img, filters=(0,)):
    """Write an 8-bit RGB PNG, row filters cycling through `filters` (encoder for the decoder test)."""
    import struct
    import zlib
    import numpy as np
    a = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.int64)
    h, w, ch = a.shape
    rows, prev = [], np.zeros(w * ch, dtype=np.int64)
    for y in range(h):
        ft, line = filters[y % len(filters)], a[y].reshape(-1)
        left = np.concatenate([np.zeros(ch, dtype=np.int64), line[:-ch]])
        upleft = np.concatenate([np.zeros(ch, dtype=np.int64), prev[:-ch]])
        if ft == 0:
            pred = np.zeros_like(line)
        elif ft == 1:
            pred = left
        elif ft == 2:
            pred = prev
        elif ft == 3:
            pred = (left + prev) // 2
        else:
            pa, pb, pc = np.abs(prev - upleft), np.abs(left - upleft), np.abs(left + prev - 2 * upleft)
            pred = np.where((pa <= pb) & (pa <= pc), left, np.where(pb <= pc, prev, upleft))
        rows.append(bytes([ft]) + ((line - pred) & 255).astype(np.uint8).tobytes())
        prev = line

    def chunk(k, b):
        return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


class RenderQC(unittest.TestCase):
    """AI10: renders are measured automatically: blank, size, exposure, clipped highlights, crushed shadows, grain."""

    def setUp(self):
        import numpy as np
        self.np = np
        y, x = np.mgrid[0:200, 0:320]
        y, x = y / 200.0, x / 320.0
        self.good = np.stack([0.25 + 0.4 * x, 0.25 + 0.4 * y, 0.35 + 0.2 * x * y], axis=2)  # smooth, mid-grey

    def test_the_png_reader_undoes_every_row_filter(self):
        import tempfile
        from architect_engine import render_qc as Q
        rng = self.np.random.default_rng(1)
        img = rng.random((12, 17, 3))
        p = tempfile.mkdtemp() + "/f.png"
        _png(p, img, filters=(0, 1, 2, 3, 4))
        self.assertTrue(self.np.allclose(Q.read_png(p), self.np.round(img * 255) / 255, atol=1e-9))

    def test_a_sound_render_passes_and_each_fault_is_named(self):
        from architect_engine import render_qc as Q
        np = self.np
        lim = {"min_long_side": 300}
        self.assertEqual(Q.check(self.good, lim)["verdict"], "pass")
        cases = {"blank": np.full_like(self.good, 0.5), "exposure": self.good * 0.3, "highlights": np.clip(self.good * 2.2, 0, 1),
                 "shadows": np.where(self.good < 0.45, 0.0, self.good),
                 "noise": np.clip(self.good + np.random.default_rng(2).normal(0, 0.05, self.good.shape), 0, 1)}
        for want, img in cases.items():
            r = Q.check(img, lim)
            self.assertIn(want, [i["id"] for i in r["issues"]], (want, r["metrics"]))
            self.assertFalse(r["ok"])
        self.assertEqual(Q.check(cases["blank"], lim)["verdict"], "fail")
        self.assertIn("size", [i["id"] for i in Q.check(self.good)["issues"]])  # 320 px is under the delivery size

    def test_a_folder_report_and_an_unreadable_file(self):
        import os
        import tempfile
        from architect_engine import render_qc as Q
        d = tempfile.mkdtemp()
        _png(os.path.join(d, "a.png"), self.good)
        with open(os.path.join(d, "b.png"), "wb") as f:
            f.write(b"\xff\xd8\xff not a png")
        r = Q.folder(d, limits={"min_long_side": 300})
        self.assertEqual([v["verdict"] for _, v in sorted(r.items())], ["pass", "unreadable"])

class DetailViews(unittest.TestCase):
    """AI10: close-up cameras on the key pieces: inside their room, square-on to the front, at eye height."""

    def test_detail_cameras(self):
        r = S.from_brief(DUPLEX, tempfile.mkdtemp())
        o = r.get("options", [r])[0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        det = [v for v in out["report"]["views_extra"] if v["kind"] == "detail"]
        self.assertGreaterEqual(len(det), 4)
        self.assertEqual(len({v["name"] for v in det}), len(det))  # one per kind of piece
        z_of = {s["name"]: s["z"] for s in out["storeys"]}
        rooms = [(z_of[r["storey"]], Polygon(r["outline"]).buffer(0)) for r in out["report"]["rooms"]]
        for v in det:
            inside = [(z, pg) for z, pg in rooms if pg.buffer(-299).contains(Point(v["eye"][:2]))]
            self.assertTrue(inside, v)  # the camera stands in a room, clear of its walls
            self.assertTrue(any(abs(v["eye"][2] - (z + 1300)) < 1 for z, _ in inside), v)
            d = math.dist(v["eye"][:2], v["target"][:2])
            self.assertTrue(1000 < d < 4000, v)
            self.assertTrue(abs(v["eye"][0] - v["target"][0]) < 1 or abs(v["eye"][1] - v["target"][1]) < 1, v)  # square-on
            self.assertEqual(v["fov"], 40)



if __name__ == "__main__":
    unittest.main()
