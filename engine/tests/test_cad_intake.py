"""Intake pipeline tests on generated drawings. Layer/block names are arbitrary test labels, not conventions."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import ezdxf

from architect_engine.cad_compare import compare
from architect_engine.cad_inventory import inventory, sha256
from architect_engine.cad_preview import preview_svg
from architect_engine.cad_quality import quality

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from cad_intake import intake  # noqa: E402

VERSIONS = ["R12", "R2000", "R2004", "R2007", "R2010", "R2013", "R2018"]


def tmp():
    return Path(tempfile.mkdtemp())


def plan(version="R2018", folder=None, name="plan"):
    """A small but varied drawing: lines, polyline, arc, circle, text, a block with an attribute, hatch, dimension."""
    doc = ezdxf.new(version, units=4, setup=True)
    msp = doc.modelspace()
    for n in ("A", "B", "C"):
        doc.layers.add(n)
    for a, b in [((0, 0), (8000, 0)), ((8000, 0), (8000, 6000)), ((8000, 6000), (0, 6000)), ((0, 6000), (0, 0))]:
        msp.add_line(a, b, dxfattribs={"layer": "A"})
    outline = [(200, 200), (3000, 200), (3000, 2500), (200, 2500)]
    if version == "R12":  # R12 has no LWPOLYLINE: the same outline is a classic POLYLINE
        msp.add_polyline2d(outline, close=True, dxfattribs={"layer": "B"})
    else:
        msp.add_lwpolyline(outline, close=True, dxfattribs={"layer": "B"})
    msp.add_arc((4000, 3000), 900, 0, 90, dxfattribs={"layer": "B"})
    msp.add_circle((6000, 4000), 300, dxfattribs={"layer": "C"})
    msp.add_text("Living", dxfattribs={"layer": "C", "insert": (1000, 1000)})
    blk = doc.blocks.new("B1")
    blk.add_line((0, 0), (900, 0))
    blk.add_attdef("TAG", (0, 100))
    msp.add_blockref("B1", (4000, 0), dxfattribs={"layer": "B"}).add_auto_attribs({"TAG": "D1"})
    if version != "R12":  # R12 has no HATCH
        h = msp.add_hatch(color=1, dxfattribs={"layer": "C"})
        h.paths.add_polyline_path([(5000, 5000), (5500, 5000), (5500, 5500), (5000, 5500)])
    msp.add_linear_dim(base=(0, -500), p1=(0, 0), p2=(8000, 0), dxfattribs={"layer": "C"}).render()
    path = (folder or tmp()) / f"{name}.dxf"
    doc.saveas(path)
    return path


class VersionsTest(unittest.TestCase):
    def test_every_dxf_release_reads_with_the_same_content(self):
        invs = {v: inventory(plan(v)) for v in VERSIONS}
        for v, inv in invs.items():
            self.assertTrue(inv["source_unchanged"], v)
            self.assertEqual(len(inv["dimensions"]), 1, v)
            self.assertEqual(inv["texts"][0]["text"], "Living", v)
            self.assertEqual(inv["attributes"][0]["value"], "D1", v)
        self.assertEqual(invs["R12"]["release"], "R12")
        self.assertEqual(invs["R2018"]["release"], "2018")
        for v in VERSIONS[1:]:  # R2000+ carry the same entities and units
            c = compare(invs["R2018"], invs[v])
            self.assertTrue(c["identical"], (v, c["differences"]))
        self.assertTrue(invs["R12"]["units"]["needs_user"])  # R12 has no $INSUNITS: must be asked
        c12 = compare(invs["R2018"], invs["R12"])
        self.assertIn("units", {d["area"] for d in c12["differences"]})  # differences are reported, not hidden

    def test_compare_reports_scale_and_shift(self):
        a = inventory(plan())
        doc = ezdxf.new("R2018", units=1)  # inches: same numbers, different real size
        doc.modelspace().add_line((10, 10), (8010, 6010))
        p = tmp() / "inches.dxf"
        doc.saveas(p)
        c = compare(a, inventory(p))
        areas = {d["area"] for d in c["differences"]}
        self.assertTrue({"units", "scale", "coordinates", "entities"} <= areas, areas)


class QualityTest(unittest.TestCase):
    def test_finds_drafting_problems_without_changing_the_file(self):
        doc = ezdxf.new("R2018", units=4)
        msp = doc.modelspace()
        doc.layers.add("EMPTY")
        doc.layers.add("W")
        for i in range(30):  # main drawing body
            msp.add_line((i * 100, 0), (i * 100, 5000), dxfattribs={"layer": "W"})
        msp.add_line((0, 6000), (3000, 6000), dxfattribs={"layer": "W"})
        msp.add_line((2000, 6000), (4000, 6000), dxfattribs={"layer": "W"})  # overlaps the previous line
        msp.add_line((5000, 6000), (6000, 6000), dxfattribs={"layer": "W"})
        msp.add_line((6000.05, 6000), (7000, 6000), dxfattribs={"layer": "W"})  # end misses the joint by 0.05
        msp.add_lwpolyline([(0, 7000), (1000, 7000), (1000, 8000), (0, 7000.04)], dxfattribs={"layer": "W"})  # almost closed
        msp.add_line((9e8, 9e8), (9e8 + 10, 9e8), dxfattribs={"layer": "W"})  # stray entity very far away
        doc.add_xref_def("missing_reference.dxf", "XR")
        path = tmp() / "q.dxf"
        doc.saveas(path)
        digest = sha256(path)

        q = quality(path)
        self.assertEqual(q["overlap_count"], 1)
        self.assertGreaterEqual(q["near_miss_count"], 1)
        self.assertEqual(len(q["unclosed_boundaries"]), 1)
        self.assertEqual(len(q["stray_entities"]), 1)
        self.assertIn("EMPTY", q["empty_layers"])
        self.assertEqual(q["missing_xrefs"][0]["block"], "XR")
        self.assertFalse(q["missing_units"])
        self.assertTrue(q["source_unchanged"])
        self.assertEqual(sha256(path), digest)

    def test_clean_plan_has_no_false_alarms(self):
        q = quality(plan())
        s = q["summary"]
        self.assertEqual((s["overlap_count"], s["near_miss_count"], s["stray_entities"], s["damaged_entities"]), (0, 0, 0, 0))


class RobustnessTest(unittest.TestCase):
    def test_damaged_file_is_reported_and_left_untouched(self):
        good = plan()
        bad = tmp() / "damaged.dxf"
        data = good.read_bytes()
        bad.write_bytes(data[: len(data) // 2])  # truncated mid-file, as after a failed copy
        digest = sha256(bad)
        try:
            inv = inventory(bad)
            self.assertTrue(inv["structure_errors"] or inv["entity_count"] < inventory(good)["entity_count"])
        except ValueError as e:
            self.assertIn("not a readable DXF", str(e))
        self.assertEqual(sha256(bad), digest)

    def test_cancel_stops_the_inventory(self):
        class Stop(Exception):
            pass

        def cancel_at_layers(progress, message=""):
            if progress >= 0.85:
                raise Stop()

        with self.assertRaises(Stop):
            inventory(plan(), cancel_at_layers)


class PreviewAndIntakeTest(unittest.TestCase):
    def test_preview_has_every_layer_in_the_legend(self):
        out = tmp() / "p.svg"
        pv = preview_svg(plan(), out)
        svg = out.read_text(encoding="utf-8")
        self.assertTrue({"A", "B", "C"} <= set(pv["layers"]))
        self.assertEqual(len({v["colour"] for v in pv["layers"].values()}), len(pv["layers"]))
        for name in ("A (4)", "B (", "C ("):
            self.assertIn(name, svg)
        # layer C: circle + text + hatch + the dimension's own lines/arrows/text -> more than 3 shapes
        self.assertGreater(pv["layers"]["C"]["entities"], 3)
        self.assertFalse(pv["truncated"])

    def test_intake_end_to_end(self):
        folder = tmp()
        plan(folder=folder, name="house")
        plan("R2000", folder=folder, name="house_r2000")
        (folder / "house.dwg").write_bytes(b"AC1032" + b"\0" * 64)  # header only: we never claim more than that
        (folder / "notes.txt").write_text("x")
        r = intake(folder)
        self.assertTrue(r["originals_unchanged"])
        names = {d["file"]: d for d in r["drawings"]}
        self.assertEqual(names["house.dwg"]["release"], "2018")
        self.assertIn("ODA", names["house.dwg"]["status"])
        self.assertEqual(names["house.dxf"]["units"], "Millimeters")
        self.assertEqual(r["ignored_files"], ["notes.txt"])
        self.assertTrue(any("ODA" in c.get("status", "") for c in r["comparisons"]))
        reports = {p.name for p in (folder / "_reports").iterdir()}
        for n in ("house.dxf.inventory.json", "house.dxf.quality.json", "house.dxf.preview.svg", "house.dxf.truth.json", "INDEX.json"):
            self.assertIn(n, reports)
        truth = folder / "_reports" / "house.dxf.truth.json"
        filled = json.loads(truth.read_text())
        filled["notes"] = "filled in by the user"
        truth.write_text(json.dumps(filled))
        intake(folder)  # a second run must not overwrite the user's ground truth
        self.assertEqual(json.loads(truth.read_text())["notes"], "filled in by the user")


if __name__ == "__main__":
    unittest.main()
