"""Curved forms: every tool gives a closed, outward solid whose size and volume are the analytic ones."""

import math
import unittest

from architect_engine.furniture import curves as C
from architect_engine.furniture import geom as g


def poly_area(ring):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))) / 2


class Curves(unittest.TestCase):
    def ok(self, m):
        self.assertEqual(g.check(m), (True, True))

    def test_spline_runs_through_its_points(self):
        pts = [(0, 0, 0), (100, 50, 0), (200, 0, 80), (300, 120, 80)]
        line = C.spline(pts, 6)
        self.assertEqual(len(line), 3 * 6 + 1)
        for p in pts:
            self.assertTrue(any(math.dist(p, q) < 1e-6 for q in line), p)
        loop = C.spline([(0, 0), (100, 0), (100, 100), (0, 100)], 5, closed=True)
        self.assertEqual(len(loop), 20)
        self.assertGreater(poly_area(loop), 100 * 100)  # a closed spline bulges outside its corner points

    def test_superellipse_goes_from_ellipse_to_soft_square(self):
        self.assertAlmostEqual(poly_area(C.superellipse(300, 200, 2, 256)), math.pi * 300 * 200, delta=100)
        soft = poly_area(C.superellipse(300, 200, 4, 256))
        self.assertTrue(math.pi * 300 * 200 < soft < 4 * 300 * 200)
        xs, ys = zip(*C.superellipse(300, 200, 3, 24))
        self.assertEqual((round(max(xs)), round(max(ys))), (300, 200))

    def test_loft_of_two_squares_is_a_box_and_a_point_ring_makes_a_tip(self):
        sq = lambda z, k=1.0: [(-50 * k, -50 * k, z), (50 * k, -50 * k, z), (50 * k, 50 * k, z), (-50 * k, 50 * k, z)]
        m = C.loft([sq(0), sq(200)])
        self.ok(m)
        self.assertAlmostEqual(g.volume(m), 100 * 100 * 200, delta=1)
        tip = C.loft([sq(0), sq(300, 0.0)])  # a pyramid
        self.ok(tip)
        self.assertAlmostEqual(g.volume(tip), 100 * 100 * 300 / 3, delta=1)

    def test_sweep_carries_a_section_along_straight_tilted_and_curved_paths(self):
        sec = C.superellipse(20, 20, 2, 24)
        A = poly_area(sec)
        for path in ([(0, 0, 0), (0, 0, 700)], [(0, 0, 0), (400, 0, 0)], [(0, 0, 0), (120, 80, 700)]):  # upright, level, splayed
            m = C.sweep(path, sec)
            self.ok(m)
            self.assertAlmostEqual(g.volume(m), A * math.dist(*path), delta=A * 0.5)
        arc = [(x, y, 400.0) for x, y in C.arc_path(0, 0, 300, 0, 180, 48)]
        m = C.sweep(arc, sec)
        self.ok(m)
        self.assertAlmostEqual(g.volume(m), A * math.pi * 300, delta=A * math.pi * 300 * 0.02)  # Pappus: section x path length
        leg = C.sweep([(0, 0, 0), (0, 0, 400)], sec, scale=lambda f: 0.5 + 0.5 * f)  # thin at the foot, full at the top
        self.ok(leg)
        self.assertAlmostEqual(g.volume(leg), A * 400 * (1 + 0.5 + 0.25) / 3, delta=A * 400 * 0.02)

    def test_pebble_is_a_soft_solid_of_its_size(self):
        m = C.pebble(600, 500, 200, 2, 2, rings=24, seg=48, z=100)
        self.ok(m)
        lo, hi = g.bounds(m)
        self.assertEqual([round(hi[i] - lo[i]) for i in range(3)], [600, 500, 200])
        self.assertAlmostEqual(lo[2], 100, places=3)
        self.assertAlmostEqual(g.volume(m), 4 / 3 * math.pi * 300 * 250 * 100, delta=4 / 3 * math.pi * 300 * 250 * 100 * 0.02)
        self.assertGreater(g.volume(C.pebble(600, 500, 200, 4, 4)), g.volume(C.pebble(600, 500, 200, 2, 2)))  # squarer holds more

    def test_band_is_a_curved_wall_whose_height_changes(self):
        path = C.arc_path(0, 0, 320, 200, -20, 32)  # a horseshoe open to the front
        back = C.band(path, lambda f: 300 + 250 * math.sin(math.pi * f), 90, z=400)  # low arms, high back
        self.ok(back)
        lo, hi = g.bounds(back)
        self.assertAlmostEqual(lo[2], 400, places=3)
        self.assertAlmostEqual(hi[2], 400 + 550, delta=2)
        self.assertGreater(hi[0] - lo[0], 2 * 320)
        self.ok(C.band(path, 300, 60, round_top=0))  # a square-topped one

    def test_slab_takes_any_outline_and_rolls_its_edge(self):
        outline = C.superellipse(900, 450, 2.6, 64)
        square = C.slab(outline, 40, z=720)
        self.ok(square)
        self.assertAlmostEqual(g.volume(square), poly_area(outline) * 40, delta=poly_area(outline) * 40 * 1e-6)
        eased = C.slab(outline, 40, z=720, edge=12)
        self.ok(eased)
        self.assertLess(g.volume(eased), g.volume(square))
        self.assertGreater(g.volume(eased), g.volume(square) * 0.97)
        lo, hi = g.bounds(eased)
        self.assertEqual((round(lo[2]), round(hi[2])), (720, 760))


    def test_rounded_outline_is_a_rectangle_less_its_corners(self):
        ring = C.rounded_outline(2400, 1000, 300, 32)
        self.assertAlmostEqual(poly_area(ring), 2400 * 1000 - (4 - math.pi) * 300 ** 2, delta=400)
        xs, ys = zip(*ring)
        self.assertEqual((round(max(xs) - min(xs)), round(max(ys) - min(ys))), (2400, 1000))
        self.ok(C.slab(C.rounded_outline(2400, 1000, 500, 16), 46, z=680, edge=20))  # a stadium top with a bullnose


if __name__ == "__main__":
    unittest.main()
