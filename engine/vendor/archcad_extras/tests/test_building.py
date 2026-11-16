import copy
import json
from pathlib import Path
import unittest

from archcad.building import BuildingError, load_building

SPEC = json.loads((Path(__file__).resolve().parents[1] / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))


def spec_with(**changes):
    spec = copy.deepcopy(SPEC)
    for path, value in changes.items():
        target = spec
        keys = path.split("__")
        for key in keys[:-1]:
            target = target[int(key)] if key.isdigit() else target[key]
        target[int(keys[-1]) if keys[-1].isdigit() else keys[-1]] = value
    return spec


class BuildingTests(unittest.TestCase):
    def test_benchmark_loads_with_rooms_openings_and_area(self):
        b = load_building(SPEC)
        self.assertEqual((b.footprint.w, b.footprint.h), (9000, 12000))
        self.assertEqual(len(b.rooms), 8)
        self.assertEqual(len(b.openings), 19)
        self.assertAlmostEqual(sum(r.area_m2 for r in b.rooms), 95.99, places=2)

    def test_walls_along_a_cut_are_the_footprint_minus_rooms(self):
        b = load_building(SPEC)
        self.assertEqual(b.wall_intervals("y", 8000, 0, 9000), [(0, 200), (4000, 4100), (5700, 5800), (8800, 9000)])

    def test_openings_resolve_to_exterior_and_interior_walls(self):
        b = load_building(SPEC)
        w01 = next(o for o in b.openings if o.name == "W01")
        self.assertTrue(w01.exterior)
        self.assertEqual((w01.rect.y0, w01.rect.y1), (0, 200))
        d06 = next(o for o in b.openings if o.name == "D06")
        self.assertFalse(d06.exterior)
        self.assertEqual((d06.rect.x0, d06.rect.x1), (5700, 5800))

    def test_overlapping_rooms_fail(self):
        with self.assertRaisesRegex(BuildingError, "overlap"):
            load_building(spec_with(rooms__5__y_mm=6000))

    def test_rooms_without_room_for_a_partition_fail(self):
        with self.assertRaisesRegex(BuildingError, "partition needs"):
            load_building(spec_with(rooms__7__x_mm=5750, rooms__7__width_mm=3050))

    def test_room_outside_the_footprint_fails(self):
        with self.assertRaisesRegex(BuildingError, "outside the building footprint"):
            load_building(spec_with(rooms__0__width_mm=9000))

    def test_duplicate_room_fails(self):
        with self.assertRaisesRegex(BuildingError, "Duplicate room"):
            load_building(spec_with(rooms__1__name="Living"))

    def test_non_finite_coordinate_fails(self):
        with self.assertRaisesRegex(BuildingError, "finite"):
            load_building(spec_with(rooms__0__x_mm="nan"))

    def test_window_on_a_partition_fails(self):
        with self.assertRaisesRegex(BuildingError, "interior partition"):
            load_building(spec_with(openings__9__side="N"))

    def test_opening_past_the_room_side_fails(self):
        with self.assertRaisesRegex(BuildingError, "runs past"):
            load_building(spec_with(openings__9__offset_mm=4000))

    def test_window_above_ceiling_fails(self):
        with self.assertRaisesRegex(BuildingError, "above the ceiling"):
            load_building(spec_with(openings__9__sill_mm=1500))


if __name__ == "__main__":
    unittest.main()
