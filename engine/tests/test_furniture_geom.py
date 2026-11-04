import unittest

from architect_engine.furniture import geom as g


class GeometryTest(unittest.TestCase):
    """Every primitive must be watertight with outward faces: SketchUp then shows correct front faces,
    sections cut cleanly, and solids report real volumes."""

    CASES = {
        "box": lambda: g.box(0, 0, 0, 100, 50, 30),
        "rounded_box": lambda: g.rounded_box(600, 550, 180, 40, 3),
        "rounded_box_ellipsoidal": lambda: g.rounded_box(600, 550, 180, 60, 3, rz=30),
        "rounded_plan_only": lambda: g.rounded_box(900, 600, 25, 50, 3, rz=0),
        "rounded_length_only": lambda: g.rounded_box(900, 600, 40, 0, 3, rz=10),
        "lod1_cushion": lambda: g.rounded_box(2000, 900, 250, 80, 1),
        "round_leg": lambda: g.frustum((0, 0, 0), (10, 5, 300), 25, 15, 12),
        "square_leg": lambda: g.frustum((0, 0, 0), (0, 0, 300), 20, 12, square=True),
        "turned_leg": lambda: g.lathe([(20, 0), (25, 50), (15, 150), (22, 300), (18, 320)], 16),
        "headboard_xz": lambda: g.extrude(g.rounded_rect(1600, 900, 150, 4), 60, "XZ"),
        "arm_yz": lambda: g.extrude([(0, 0), (800, 0), (800, 600), (0, 650)], 120, "YZ"),
        "top_xy": lambda: g.extrude(g.rounded_rect(900, 600, 50), 25, "XY"),
    }

    def test_all_primitives_closed_and_outward(self):
        for name, make in self.CASES.items():
            m = make()
            closed, outward = g.check(m)
            self.assertTrue(closed and outward, name)

    def test_sizes_are_exact(self):
        lo, hi = g.bounds(g.rounded_box(600, 550, 180, 40, 3))
        self.assertEqual((lo, hi), ((0, 0, 0), (600, 550, 180)))
        self.assertAlmostEqual(g.volume(g.box(0, 0, 0, 100, 50, 30)), 150000)

    def test_lod_controls_face_count(self):
        counts = [len(g.rounded_box(600, 550, 180, 40, n).f) for n in (1, 2, 4)]
        self.assertEqual(counts, sorted(counts))
        self.assertLess(counts[0], 100)  # warped corner quads are split into triangles for SketchUp


if __name__ == "__main__":
    unittest.main()
