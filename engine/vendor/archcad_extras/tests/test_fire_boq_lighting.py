import json
import math
from pathlib import Path
import unittest

from archcad.boq import boq
from archcad.building import load_building
from archcad.drawing import build_sheets
from archcad.fire import check_fire, escape_routes
from archcad.layout import generate_spec
from archcad.mep import fittings_needed, light_points

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk.json").read_text(encoding="utf-8"))


class FireTests(unittest.TestCase):
    def test_every_room_has_an_escape_route_ending_at_the_entrance(self):
        for spec in (SPEC, generate_spec(BRIEF)[0]):
            b = load_building(spec)
            entrance = next(o for o in b.openings if o.kind == "door" and o.exterior)
            routes = escape_routes(b)
            self.assertEqual(set(routes), {r.name for r in b.rooms})
            for name, (dist, path) in routes.items():
                self.assertEqual(path[-1], (entrance.rect.cx, entrance.rect.cy))
                walked = sum(math.dist(a, c) for a, c in zip(path, path[1:]))
                self.assertAlmostEqual(walked, dist, places=3)

    def test_both_plans_pass_fire_checks(self):
        for spec in (SPEC, generate_spec(BRIEF)[0]):
            fails = [f for f in check_fire(load_building(spec)) if f["status"] == "fail"]
            self.assertEqual(fails, [])

    def test_narrow_exit_door_is_flagged(self):
        spec = json.loads(json.dumps(SPEC))
        spec["openings"][0]["width_mm"] = 800  # D01, the entrance
        rules = {f["rule"] for f in check_fire(load_building(spec)) if f["status"] == "fail"}
        self.assertIn("fire: exit door clear width", rules)


class BoqTests(unittest.TestCase):
    def test_floor_finishes_cover_the_carpet_area_plus_wastage(self):
        b = load_building(SPEC)
        rows = {r["item"]: r["qty"] for r in boq(b)}
        carpet = sum(r.rect.w * r.rect.h for r in b.rooms) / 1e6
        floor = rows["Vitrified floor tiles 600 x 600"] + rows["Anti-skid ceramic floor tiles 300 x 300"]
        self.assertAlmostEqual(floor, carpet * 1.05, delta=0.02)
        self.assertAlmostEqual(rows["Ceiling paint (2 coats)"], carpet, delta=0.01)

    def test_doors_counted_match_the_model(self):
        b = load_building(SPEC)
        doors = sum(r["qty"] for r in boq(b) if r["item"].startswith("Flush door"))
        self.assertEqual(doors, sum(o.kind == "door" for o in b.openings))

    def test_boq_sheet_and_ceiling_sheet_exist(self):
        names = [s.name for s in build_sheets(SPEC)]
        for n in ("boq", "fire-safety-plan", "false-ceiling-details"):
            self.assertIn(n, names)


class LightingTests(unittest.TestCase):
    def test_drawn_points_meet_the_lumen_method_count_on_an_even_grid(self):
        for spec in (SPEC, generate_spec(BRIEF)[0]):
            for r in load_building(spec).rooms:
                n, pts = fittings_needed(r), light_points(r)
                self.assertGreaterEqual(len(pts), n, r.name)
                self.assertLessEqual(len(pts), n + max(1, n // 3), r.name)

    def test_points_sit_inside_their_room(self):
        for r in load_building(SPEC).rooms:
            for x, y in light_points(r):
                self.assertTrue(r.rect.x0 < x < r.rect.x1 and r.rect.y0 < y < r.rect.y1)


if __name__ == "__main__":
    unittest.main()
