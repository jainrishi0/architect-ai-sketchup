"""One small test: a box seen from a known camera is rasterised where the pinhole maths says, and a matching trace scores IoU ~ 1."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import photo_match as pm  # noqa: E402


def _box(x0, y0, z0, x1, y1, z1):
    v = [[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    return {"v": v, "f": f}


class PhotoMatch(unittest.TestCase):
    def test_box_iou(self):
        cam = pm.Camera((0, -3000, 1000), (0, 0, 1000), 60, 400, 400)
        ops = [{"name": "Box", "at": [0, 0, 0], "rot": 0, "tree": {"name": "Box", "meshes": [], "children": [{"name": "Cube", "meshes": [_box(-500, -500, 500, 500, 500, 1500)]}]}}]
        img, names = pm.render(pm.collect(ops), cam)
        half = 500 / 2500 * cam.fl  # the front face is 2500 mm away
        trace = {"order": ["cube"], "polys": {"cube": [[200 - half, 200 - half], [200 + half, 200 - half], [200 + half, 200 + half], [200 - half, 200 + half]]}}
        self.assertGreater(pm.part_iou(img, names, trace, {"cube": ["Cube"]}, 400, 400)["cube"][0], 0.9)
        self.assertAlmostEqual(cam.on_plane_z(200, 200 + half, 500)[1], -500, delta=15)  # bottom edge of the front face lies on y = -500

    def test_level_camera_from_vanishing_points(self):
        import level_camera
        level_camera.selftest()  # a synthetic box room: focal, horizon row and yaw come back from the lines alone



class ScoreGate(unittest.TestCase):
    def test_score_gate(self):
        import score as S
        good = S.score({"parts": {"a": 0.95, "b": 0.93}, "zones": {"x": 2}})
        self.assertTrue(good["verdict"] == "PASS" and good["target_met"], good)
        one_bad = S.score({"parts": {"a": 0.97, "b": 0.97, "c": 0.80}})
        self.assertEqual(one_bad["verdict"], "FAIL")  # one weak piece fails the room
        self.assertTrue(one_bad["fix_first"][0].startswith("c"))
        self.assertAlmostEqual(S.part_score(0.905), 9.0)
        self.assertEqual(S.light_score(5), 9.0)

    def test_colour_term(self):
        import score as S
        base = {"parts": {"a": 0.95}, "zones": {"x": 0}}
        old = S.score(base)
        self.assertEqual(old["overall"], 10.0)
        self.assertNotIn("colour", old)  # no colors -> old formula
        ok = S.score({**base, "colors": {"p": 2.0}})
        self.assertAlmostEqual(ok["colour"], 9.0)
        self.assertAlmostEqual(ok["overall"], 0.6 * 10 + 0.2 * 10 + 0.2 * 9, places=2)
        bad = S.score({**base, "colors": {"pillow": 6.0, "duvet": 1.0}})  # dE 6 -> 7 < 8
        self.assertEqual(bad["verdict"], "FAIL")
        self.assertEqual(bad["fix_first"], ["colour:pillow 7.0"])
        self.assertEqual(S.colour_score(20), 0.0)

    def test_texture_term(self):
        import score as S
        base = {"parts": {"a": 0.95}, "zones": {"x": 0}, "colors": {"p": 0.0}}
        old = S.score(base)
        self.assertNotIn("texture", old)
        good = S.score({**base, "texture": {"p": 0.9}})
        self.assertEqual(good["texture"], 10.0)
        self.assertEqual(good["overall"], 10.0)
        bad = S.score({**base, "texture": {"p": 0.6, "q": 0.9}})  # sim 0.6 -> 2.5
        self.assertEqual(bad["verdict"], "FAIL")
        self.assertEqual(bad["fix_first"], ["texture:p 2.5"])
        self.assertAlmostEqual(S.texture_score(0.86), 9.0)

    def test_texture_denoise_sensitivity(self):
        """Round 8 step 0: texture.similarity of an image with itself is 1; a render denoiser (bilateral / NLM) lowers it only a little, a 1 px Gaussian much more,
        so low texture scores of a clean render are about missing weave, not about the denoiser alone. Synthetic grainy fabric, same kernels as the photo check."""
        import cv2
        import numpy as np
        import texture as T
        rng = np.random.default_rng(3)
        g = cv2.GaussianBlur(rng.normal(128, 40, (400, 400)).astype(np.float32), (0, 0), 1.2) + rng.normal(0, 6, (400, 400))
        img = cv2.cvtColor(np.clip(g, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        m = np.zeros((400, 400), bool); m[50:350, 50:350] = True
        self.assertEqual(T.similarity(img, img, m)["sim"], 1.0)
        mild = T.similarity(img, cv2.bilateralFilter(img, 7, 25, 5), m)["sim"]
        blur = T.similarity(img, cv2.GaussianBlur(img, (0, 0), 1.0), m)["sim"]
        self.assertGreater(mild, blur)
        self.assertLess(blur, 0.86)


if __name__ == "__main__":
    unittest.main()

