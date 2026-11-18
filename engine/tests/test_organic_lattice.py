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
        cam = OL.Cam()
        mask = np.zeros((cam.h, cam.w), np.uint8)
        cv2.rectangle(mask, (500, 400), (1000, 500), 255, -1)
        cv2.ellipse(mask, (750, 450), (45, 28), 0, 0, 360, 0, -1)
        out = [OL.Outlet(560, 500, 40)]
        p = OL.Params(voxel=0.02)
        axes, phi, cav, info, _ = OL.build_field(mask, cam, out, p)
        v, f = OL.mesh_from_field(axes, phi, p.voxel, 3)
        self.assertGreater(len(f), 1000)
        sil = OL.silhouette(v, f, cam)
        self.assertGreater(OL.iou(sil, mask), 0.85)
        res, summ = OL.hole_match(mask, sil, 250)
        self.assertEqual(summ["ref_holes"], 1)
        self.assertEqual(summ["matched_iou>=0.5"], 1)
        cls = OL.classify(v, f, axes, cav, mask, cam)
        self.assertTrue((cls == 1).any())

    def test_clay_texture_tiles(self):
        from architect_engine import organic_lattice as OL
        t = OL.clay_texture(256).astype(int)
        self.assertEqual(t.shape, (256, 256, 3))
        self.assertLess(np.abs(t[0] - t[-1]).mean(), 40)  # wraps: first and last rows are neighbours


if __name__ == "__main__":
    unittest.main()
