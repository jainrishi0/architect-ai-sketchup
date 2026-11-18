"""Organic lattice pendant: a tiny synthetic mask (a bar with one hole) becomes a mesh whose silhouette at the
fitted camera matches the mask and keeps the hole."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import cv2
    import scipy  # noqa: F401
    import skimage  # noqa: F401
    HAVE = True
except ImportError:  # shortcut: the recipe needs scikit-image; skip where it is not installed
    HAVE = False


@unittest.skipUnless(HAVE, "numpy/scipy/opencv/scikit-image needed")
class OrganicLatticeTest(unittest.TestCase):
    def test_bar_with_hole(self):
        from architect_engine import organic_lattice as OL
        cam = OL.Cam(f=1529.2, pitch=13, z0=2.2)
        mask = np.zeros((cam.h, cam.w), np.uint8)
        cv2.rectangle(mask, (500, 360), (1000, 520), 255, -1)
        cv2.ellipse(mask, (750, 440), (45, 25), 0, 0, 360, 0, -1)
        depth = np.full((cam.h, cam.w), 2.2, np.float32)
        out = [OL.Outlet(560, 520, 40)]
        p = OL.Params(voxel=0.02)
        axes, phi, cav, info = OL.build_lattice(mask, cam, [], p, depth)
        v, f = OL.mesh_from_field(axes, phi, p.voxel, 3)
        info = OL.build_lattice(mask, cam, out, p, depth)[3]  # the outlet only matters for the liner below
        self.assertGreater(len(f), 500)
        sil = OL.silhouette(v, f, cam)
        self.assertGreater(OL.iou(sil, mask), 0.75)
        res, summ = OL.hole_match(mask, sil, 250)
        self.assertEqual(summ["ref_holes"], 1)
        self.assertEqual(summ["matched_iou>=0.5"], 1)
        # a real 3D lattice: it has depth (tubes), not a flat sheet
        self.assertGreater(np.ptp(v[:, 1]), 0.1)
        # glow = separate revolved liners, one per outlet, never a per-face class
        lin = OL.liners(info, p)
        self.assertEqual(len(lin), 1)
        self.assertGreater(len(lin[0][1]), 100)
        # rods all end at one ceiling height
        rods = OL.rods(v, [(600, 400), (900, 420)], cam, p)
        self.assertEqual(len({round(r["z1"], 6) for r in rods}), 1)

    def test_clay_texture_tiles(self):
        from architect_engine import organic_lattice as OL
        t = OL.clay_texture(256).astype(int)
        self.assertEqual(t.shape, (256, 256, 3))
        self.assertLess(np.abs(t[0] - t[-1]).mean(), 40)  # wraps: first and last rows are neighbours


if __name__ == "__main__":
    unittest.main()
