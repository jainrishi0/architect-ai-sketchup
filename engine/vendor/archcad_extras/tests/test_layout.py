import json
from pathlib import Path
import random
import unittest

from archcad.building import Rect, load_building
from archcad.drawing import build_sheets
from archcad.layout import BriefError, generate_spec, squarify

ROOT = Path(__file__).resolve().parents[1]
BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk.json").read_text(encoding="utf-8"))


class SquarifyTests(unittest.TestCase):
    def test_tiles_cover_the_rectangle_with_proportional_areas(self):
        rect = Rect(0, 0, 9000, 6000)
        items = [("a", 6), ("b", 6), ("c", 4), ("d", 3), ("e", 2), ("f", 2), ("g", 1)]
        tiles = squarify(items, rect)
        total = sum(a for _, a in items)
        self.assertAlmostEqual(sum(t.w * t.h for t in tiles.values()), rect.w * rect.h, delta=1)
        for name, area in items:
            self.assertAlmostEqual(tiles[name].w * tiles[name].h / (rect.w * rect.h), area / total, places=6)
        names = list(tiles)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                self.assertFalse(tiles[a].overlaps(tiles[b]))


class LayoutTests(unittest.TestCase):
    def test_3bhk_brief_produces_a_valid_reachable_daylit_plan(self):
        spec, report = generate_spec(BRIEF)
        b = load_building(spec)
        self.assertEqual(len(b.rooms), len(BRIEF["rooms"]) + 1)  # + generated passage
        self.assertEqual(report["unreachable"], [])
        self.assertEqual(report["warnings"], [])
        for row in report["rooms"]:
            if row["target_m2"]:
                self.assertLess(abs(row["area_m2"] / row["target_m2"] - 1), 0.25, row["room"])
        # partitions are exactly 100 mm by construction
        part = b.partition
        for i, a in enumerate(b.rooms):
            for c in b.rooms[i + 1:]:
                ra, rc = a.rect, c.rect
                if ra.y0 < rc.y1 and rc.y0 < ra.y1:
                    gap = max(rc.x0 - ra.x1, ra.x0 - rc.x1)
                    if 0 < gap < 1000:
                        self.assertAlmostEqual(gap, part)

    def test_same_brief_gives_the_same_plan(self):
        self.assertEqual(generate_spec(BRIEF)[0], generate_spec(BRIEF)[0])

    def test_generated_plan_drives_the_full_sheet_set(self):
        spec, _ = generate_spec(BRIEF)
        sheets = build_sheets(spec)
        self.assertEqual(len(sheets), 97)  # + superhatch twins, 4-wall bedroom and living elevations, incl. feature-wall elevations and two wardrobe joinery sheets
        for sheet in sheets:
            f, c = sheet.frame, sheet.bounds()  # bounds include the frame itself, rounded to 0.001 mm
            self.assertTrue(f.x0 - 1 <= c.x0 and f.y0 - 1 <= c.y0 and c.x1 <= f.x1 + 1 and c.y1 <= f.y1 + 1, sheet.name)

    def test_given_footprint_is_respected(self):
        brief = dict(BRIEF, footprint={"width_mm": 10200, "depth_mm": 12600})
        spec, report = generate_spec(brief)
        self.assertEqual(report["footprint_mm"], [10200, 12600])
        self.assertEqual(report["unreachable"], [])

    def test_malformed_briefs_fail_clearly(self):
        cases = [
            ({"rooms": []}, "no rooms"),
            ({"rooms": [{"name": "A", "area_m2": 10}, {"name": "A", "area_m2": 10}]}, "unique"),
            ({"rooms": [{"name": "A"}]}, "area_m2 is required"),
            ({"rooms": [{"name": "A", "area_m2": "nan"}]}, "at least 1.5"),
            ({"rooms": [{"name": "Hall", "occupancy": "living", "area_m2": 60}, {"name": "Bed", "occupancy": "sleeping", "area_m2": 9}],
              "footprint": {"width_mm": 6000, "depth_mm": 6000}}, "No valid plan"),
        ]
        for brief, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(BriefError, reason):
                generate_spec(brief)

    def test_random_programmes_yield_valid_plans_or_clear_errors(self):
        rng = random.Random(20261109)
        kinds = [("living", 16, 30), ("dining", 7, 14), ("kitchen", 6, 12), ("sleeping", 9, 18), ("bathroom", 3, 6), ("toilet", 2, 4)]
        valid = 0
        for trial in range(60):
            rooms = [{"name": "Living", "occupancy": "living", "area_m2": rng.uniform(16, 30)}]
            for i in range(rng.randint(3, 8)):
                occ, lo, hi = rng.choice(kinds[1:])
                rooms.append({"name": f"{occ}-{i}", "occupancy": occ, "area_m2": round(rng.uniform(lo, hi), 1)})
            if not any(r["occupancy"] in ("sleeping", "bathroom", "toilet") for r in rooms):
                rooms.append({"name": "Bed", "occupancy": "sleeping", "area_m2": 12})
            with self.subTest(trial=trial):
                try:
                    spec, report = generate_spec({"rooms": rooms})
                except BriefError:
                    continue
                load_building(spec)  # must always be a valid building
                self.assertEqual(report["unreachable"], [])
                valid += 1
        self.assertGreaterEqual(valid, 50, "generator should succeed on most realistic programmes")


if __name__ == "__main__":
    unittest.main()
