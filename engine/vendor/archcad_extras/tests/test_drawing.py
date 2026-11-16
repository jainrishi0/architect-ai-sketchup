import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import archcad.cli as cli
from archcad.cli import generate_benchmark
from archcad.drawing import build_sheets

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json"


def _sheets():
    return {sheet.name: sheet for sheet in build_sheets(json.loads(SPEC.read_text(encoding="utf-8")))}


class DrawingGenerationTests(unittest.TestCase):
    def test_plan_is_drawn_at_true_size(self):
        plan = _sheets()["floor-plan"]
        walls = [e.values for e in plan.entities if e.kind == "LINE" and e.layer == "A-WALL"]
        xs = [v for line in walls for v in (line[0], line[2])]
        ys = [v for line in walls for v in (line[1], line[3])]
        self.assertEqual((min(xs), max(xs), min(ys), max(ys)), (0, 9000, 0, 12000))

    def test_every_door_has_a_swing_and_plan_text_prints_at_paper_size(self):
        plan = _sheets()["floor-plan"]
        doors = [e for e in plan.entities if e.kind == "ARC" and e.layer == "A-DOOR"]
        self.assertEqual(len(doors), 6)
        for arc in doors:
            self.assertAlmostEqual((arc.values[4] - arc.values[3]) % 360, 90, places=3)
        from archcad.drawing import ROOM_ABBREV, SMALL_ROOM
        rooms = {}
        for r in json.loads(SPEC.read_text(encoding="utf-8"))["rooms"]:  # a tag prints the name or its drafting short form
            n = r["name"].upper()
            short = " ".join(ROOM_ABBREV.get(w, w) for w in n.split(" "))
            for k in (n, short, SMALL_ROOM.get(n, ""), SMALL_ROOM.get(short, "")):
                if k:
                    rooms.setdefault(k, r)
        for tag in (e for e in plan.entities if e.kind == "TEXT" and e.layer == "A-AREA-IDEN" and not str(e.values[3]).endswith(" m2")):
            with self.subTest(room=tag.values[3]):
                height = tag.values[2]
                self.assertLessEqual(height, 3.0 * plan.scale)
                self.assertGreaterEqual(height, 1.2 * plan.scale)
                self.assertLessEqual(len(tag.values[3]) * 0.95 * height, rooms[tag.values[3]]["width_mm"] - 300 + 1)  # +1: heights are rounded to 0.001

    def test_every_sheet_fits_a3_at_its_declared_scale(self):
        for sheet in _sheets().values():
            with self.subTest(sheet=sheet.name):
                frame, content = sheet.frame, sheet.bounds()
                self.assertLessEqual(max(frame.w, frame.h) / sheet.scale, 395)
                self.assertLessEqual(min(frame.w, frame.h) / sheet.scale, 272)
                self.assertTrue(frame.contains(content), "content spills outside the frame")

    def test_room_sheets_carry_a_key_plan_in_the_title_strip(self):
        rooms = [sh for name, sh in _sheets().items() if name.startswith("interior-elevations-")]
        self.assertTrue(rooms)
        for sheet in rooms:
            with self.subTest(sheet=sheet.name):
                keys = [e for e in sheet.entities if e.kind == "TEXT" and str(e.values[3]).startswith("KEY PLAN - ")]
                self.assertEqual(len(keys), 1)
                strip_top = sheet.frame.y0 + 32 * sheet.scale
                self.assertLess(keys[0].values[1], strip_top)  # inside the title strip, not the drawing area
        self.assertFalse(any(str(e.values[3]).startswith("KEY PLAN") for e in _sheets()["floor-plan"].entities if e.kind == "TEXT"))

    def test_every_bedroom_has_a_false_ceiling_sheet_with_sections(self):
        sheets = _sheets()
        for name in ("ceiling-bedroom-01", "superhatch-ceiling-bedroom-01"):
            texts = [e.values[3] for e in sheets[name].entities if e.kind == "TEXT"]
            self.assertTrue(any("SECTION A" in t for t in texts), name)

    def test_plan_elevation_markers_are_lettered_to_match_the_room_sheets(self):
        sheets = _sheets()
        rooms = [sh for name, sh in sheets.items() if name.startswith("interior-elevations-")]
        plan = sheets["floor-plan"]
        # marker letters print at the 1.8 mm minimum; the section-cut labels on the same layer are larger
        letters = [e.values[3] for e in plan.entities if e.kind == "TEXT" and e.layer == "A-SECT" and e.values[3] in "ABCD"
                   and abs(e.values[2] - 1.8 * plan.scale) < 1]
        self.assertEqual(sorted(letters), sorted("ABCD" * len(rooms)))
        for sheet in rooms:
            titles = [str(e.values[3]) for e in sheet.entities if e.kind == "TEXT" and str(e.values[3]).startswith("ELEVATION ")]
            self.assertEqual(sorted(t.split()[1] for t in titles), list("ABCD"), sheet.name)

    def test_sections_and_elevations_come_from_the_same_openings(self):
        sheets = _sheets()
        south = sheets["elevation-s"]
        tags = {e.values[3] for e in south.entities if e.kind == "TEXT" and e.layer == "A-ANNO"}
        self.assertTrue({"W01", "W03"} <= tags)
        section_a = sheets["section-1"]
        cut = {e.values[3] for e in section_a.entities if e.kind == "TEXT" and e.layer == "A-ANNO"}
        # the cut goes through the most openings it can; every opening it passes through is tagged
        from archcad.building import load_building
        from archcad.drawing import section_cuts
        b = load_building(json.loads(SPEC.read_text(encoding="utf-8")))
        _, axis, at = section_cuts(b)[0]
        through = {o.name for o in b.openings_cut(axis, at)}
        self.assertGreaterEqual(len(through), 2)
        self.assertTrue(through <= cut)

    def test_benchmark_makes_editable_dxf_and_svg_set_with_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            run = generate_benchmark(SPEC, Path(temp) / "out")
            manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["status"], "generated-unverified")
            self.assertEqual(len(manifest["sheets"]), 87)  # + superhatch twins, 4-wall bedroom and living elevations, + cover, door & window types, terrace plan, feature walls, wardrobe joinery
            self.assertEqual(len(manifest["outputs"]), 174)
            self.assertIn("floor-plan.dxf", {p.name for p in run.glob("*.dxf")})
            dxf = (run / "floor-plan.dxf").read_text(encoding="ascii")
            self.assertIn("$ACADVER", dxf)
            self.assertIn("AC1009", dxf)
            self.assertIn("A-WALL-PATT", dxf)
            self.assertIn("<svg", (run / "floor-plan.svg").read_text(encoding="utf-8"))
            for svg_path in run.glob("*.svg"):
                root = ET.parse(svg_path).getroot()
                self.assertTrue(root.get("viewBox"), svg_path.name)
                self.assertGreater(len(root), 1, svg_path.name)
            self.assertIn("not_generated", manifest)

    def test_each_invocation_uses_new_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "out"
            first = generate_benchmark(SPEC, root)
            second = generate_benchmark(SPEC, root)
            self.assertNotEqual(first, second)
            self.assertTrue((first / "manifest.json").exists())
            self.assertTrue((second / "manifest.json").exists())

    def test_failed_generation_does_not_publish_partial_run(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "out"
            with patch.object(cli, "save_svg", side_effect=OSError("simulated write failure")):
                with self.assertRaisesRegex(OSError, "simulated"):
                    generate_benchmark(SPEC, output)
            self.assertEqual(list(output.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
