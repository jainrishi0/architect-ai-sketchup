"""TRELLIS geometry helpers: a closed box mesh voxelises to a signed distance field (negative inside), and the aligner
finds a rotated, shifted copy of a box silhouette."""
import os
import struct
import json
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
try:
    import cv2
    import scipy  # noqa: F401
    HAVE = True
except ImportError:  # shortcut: needs opencv + scipy
    HAVE = False


def box():
    v = np.array([[x, y, z] for x in (-.3, .3) for y in (-.2, .2) for z in (-.1, .1)], float)
    f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    return v, f


def write_glb(path, v, f):
    pos = v.astype("<f4").tobytes()
    idx = f.astype("<u4").tobytes()
    js = {"asset": {"version": "2.0"}, "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
          "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(v), "type": "VEC3"},
                        {"bufferView": 1, "componentType": 5125, "count": f.size, "type": "SCALAR"}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos)}, {"buffer": 0, "byteOffset": len(pos), "byteLength": len(idx)}],
          "buffers": [{"byteLength": len(pos) + len(idx)}]}
    j = json.dumps(js).encode()
    j += b" " * (-len(j) % 4)
    blob = pos + idx
    blob += b"\0" * (-len(blob) % 4)
    open(path, "wb").write(b"glTF" + struct.pack("<II", 2, 12 + 8 + len(j) + 8 + len(blob)) + struct.pack("<I4s", len(j), b"JSON") + j + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


@unittest.skipUnless(HAVE, "opencv + scipy needed")
class TrellisHelpers(unittest.TestCase):
    def test_glb_roundtrip_and_sdf(self):
        from architect_engine import organic_trellis as OT
        v, f = box()
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "b.glb")
            write_glb(p, v, f)
            v2, f2 = OT.load_glb(p)
        self.assertEqual(v2.shape, (8, 3))
        self.assertEqual(f2.shape, (12, 3))
        axes, sdf = OT.voxel_sdf(v2, f2, ((-.5, .5), (-.4, .4), (-.3, .3)), 0.02)
        c = [len(a) // 2 for a in axes]
        self.assertLess(sdf[c[0], c[1], c[2]], 0)  # inside
        self.assertGreater(sdf[0, 0, 0], 0)        # outside

    def test_align_recovers_a_shifted_box(self):
        from architect_engine import organic_lattice as OL, organic_trellis as OT
        cam = OL.Cam(f=1529.2, pitch=13, z0=2.2)
        v, f = box()
        P = OT.surface_points(v * 3, f, 4000)
        par_true = [0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 0.15, 0.0, 0.05]
        pts = OT.place(P, par_true, OT.UP_FIXES["zup"])
        mask = np.zeros((cam.h, cam.w), np.uint8)
        u, vv, _ = cam.project(pts[:, 0], pts[:, 1], pts[:, 2])
        for a, b in zip(u, vv):
            cv2.circle(mask, (int(a), int(b)), 4, 255, -1)
        par, name, iou = OT.align(P, cam, mask, size_m=1.8, log=lambda *a: None)
        self.assertGreater(iou, 0.6)


if __name__ == "__main__":
    unittest.main()
