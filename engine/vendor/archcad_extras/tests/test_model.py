import unittest

from archcad.model import Opening, Point2D, Project, Room, Wall, validate_project


class ProjectValidationTests(unittest.TestCase):
    def test_valid_project_passes(self):
        project = Project(
            name="sample",
            rooms=[Room("Living", Point2D(0, 0), 4000, 5000)],
            walls=[Wall("W1", Point2D(0, 0), Point2D(4000, 0), 200, 3000)],
            openings=[Opening("D1", "W1", 500, 900, 2100)],
        )
        validate_project(project)

    def test_unknown_wall_reference_fails(self):
        project = Project(name="sample", openings=[Opening("D1", "missing", 0, 900, 2100)])
        with self.assertRaisesRegex(ValueError, "unknown wall"):
            validate_project(project)

    def test_room_area_is_square_metres(self):
        room = Room("Bedroom", Point2D(0, 0), 4000, 3000)
        self.assertEqual(room.area_m2, 12)


if __name__ == "__main__":
    unittest.main()
