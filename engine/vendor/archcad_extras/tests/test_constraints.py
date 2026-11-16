import math
import unittest

from archcad.constraints import ConstraintError, Sketch


class ConstraintSolverTests(unittest.TestCase):
    def test_rectangle_from_dimensions_and_orthogonality(self):
        s = Sketch()
        a, b, c, d = (s.point(n, x, y) for n, x, y in (("a", 0, 0), ("b", 3900, 120), ("c", 4050, 3100), ("d", -80, 2900)))
        s.fix(a[0], 0); s.fix(a[1], 0)
        s.horizontal(a, b); s.vertical(b, c); s.horizontal(c, d); s.vertical(d, a)
        s.distance(a, b, 4000); s.distance(b, c, 3000)
        r = s.solve()
        self.assertTrue(r.converged, r.conflicts)
        self.assertEqual(r.dof, 0)  # fully constrained; a mirror image is a discrete choice, not a freedom
        self.assertAlmostEqual(s.value(c[0]), 4000, places=3)
        self.assertAlmostEqual(s.value(c[1]), 3000, places=3)

    def test_triangle_with_three_sides_matches_law_of_cosines(self):
        s = Sketch()
        p, q, t = s.point("p", 0, 0), s.point("q", 5, 0), s.point("t", 2, 3)
        s.fix(p[0], 0); s.fix(p[1], 0); s.fix(q[1], 0)
        s.distance(p, q, 6); s.distance(q, t, 5); s.distance(p, t, 4)
        r = s.solve()
        self.assertTrue(r.converged)
        self.assertEqual(r.dof, 0)
        angle = math.degrees(math.atan2(s.value(t[1]), s.value(t[0])))
        expected = math.degrees(math.acos((6 ** 2 + 4 ** 2 - 5 ** 2) / (2 * 6 * 4)))
        self.assertAlmostEqual(angle, expected, places=4)

    def test_perpendicular_parallel_angle_and_point_on_line(self):
        s = Sketch()
        a, b, c, d = s.point("a", 0, 0), s.point("b", 10, 1), s.point("c", 0, 0.5), s.point("d", 2, 9)
        e, f = s.point("e", 1, 1), s.point("f", 8, 3)
        s.fix(a[0], 0); s.fix(a[1], 0); s.fix(b[1], 0)
        s.perpendicular((a, b), (c, d))
        s.parallel((a, b), (e, f))
        p = s.point("p", 3, 2)
        s.point_on_line(p, (a, b))
        r = s.solve()
        self.assertTrue(r.converged, r.conflicts)
        self.assertAlmostEqual(s.value(d[0]) - s.value(c[0]), 0, places=5)
        self.assertAlmostEqual(s.value(f[1]) - s.value(e[1]), 0, places=5)
        self.assertAlmostEqual(s.value(p[1]), 0, places=5)
        s2 = Sketch()
        o, x, y = s2.point("o", 0, 0), s2.point("x", 5, 0), s2.point("y", 3, 3)
        s2.fix(o[0], 0); s2.fix(o[1], 0); s2.fix(x[1], 0)
        s2.angle((o, x), (o, y), 30)
        self.assertTrue(s2.solve().converged)
        self.assertAlmostEqual(math.degrees(math.atan2(s2.value(y[1]), s2.value(y[0]))), 30, places=4)

    def test_minimum_change_keeps_unconstrained_geometry_still(self):
        s = Sketch()
        x0, x1, x2 = s.var("x0", 0), s.var("x1", 5000), s.var("x2", 9000)
        s.fix(x0, 0); s.equal(x0, x1, 5400)
        r = s.solve()
        self.assertTrue(r.converged)
        self.assertAlmostEqual(s.value(x1), 5400, places=4)
        self.assertEqual(s.value(x2), 9000)  # untouched variable is not disturbed

    def test_redundant_constraints_are_counted_not_rejected(self):
        s = Sketch()
        a, b = s.var("a", 0), s.var("b", 1)
        s.fix(a, 0); s.equal(a, b, 3); s.equal(a, b, 3)
        r = s.solve()
        self.assertTrue(r.converged)
        self.assertEqual(r.redundant, 1)

    def test_conflicting_constraints_are_reported_and_geometry_left_unchanged(self):
        s = Sketch()
        a, b = s.var("a", 0), s.var("b", 1)
        s.fix(a, 0); s.equal(a, b, 3); s.fix(b, 7, name="b fixed at 7")
        r = s.solve()
        self.assertFalse(r.converged)
        self.assertTrue(r.conflicts)
        self.assertEqual((s.value(a), s.value(b)), (0, 1))

    def test_invalid_inputs_are_rejected(self):
        s = Sketch()
        with self.assertRaises(ConstraintError):
            s.var("bad", float("nan"))
        p, q = s.point("p", 0, 0), s.point("q", 1, 0)
        with self.assertRaises(ConstraintError):
            s.distance(p, q, 0)


if __name__ == "__main__":
    unittest.main()
