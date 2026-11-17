"""Every arch treatment, ceiling feature and light fitting: closed outward meshes, inside the wall frame, named."""
import unittest

from architect_engine import arch_treatments as A
from architect_engine.furniture import parts as P


def meshes(node):
    for n, _o in P.walk(node):
        for m in n["meshes"]:
            yield n["name"], m


def closed_outward(m):
    edges = {}
    for f in m["f"]:
        for a, b in zip(f, f[1:] + f[:1]):
            edges[(a, b)] = edges.get((a, b), 0) + 1
    if not all(c == 1 and edges.get((b, a)) == 1 for (a, b), c in edges.items()):
        return False
    vol = 0.0
    for f in m["f"]:
        p0 = m["v"][f[0]]
        for a, b in zip(f[1:], f[2:]):
            p1, p2 = m["v"][a], m["v"][b]
            vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0]) + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])) / 6
    return vol > 0


class TestTreatments(unittest.TestCase):
    def test_every_treatment_builds_real_closed_geometry(self):
        for name in A.TREATMENTS:
            for L in (1800, 3600):
                tree = A.build(name, L, 2800, 2)
                ms = list(meshes(tree))
                self.assertTrue(ms, name)
                for nm, m in ms:
                    self.assertTrue(closed_outward(m), f"{name}/{nm} {L}")
                    ys = [v[1] for v in m["v"]]
                    xs = [v[0] for v in m["v"]]
                    self.assertGreaterEqual(min(xs), -1, name)
                    self.assertLessEqual(max(xs), L + 1, name)
                    self.assertLessEqual(max(ys), 21, f"{name} sticks into the wall")
                    self.assertGreaterEqual(min(ys), -2600 if name == "beige_glass_bedroom" else -520, name)  # that recipe's pillar stands 1.9 to 2.2 m in front of the wall, beside the wardrobe return

    def test_curves_are_real_faces(self):
        n = sum(len(m["f"]) for _nm, m in meshes(A.build("fluted", 3000, 2800, 2)))
        self.assertGreater(n, 600)  # flutes at 40 mm pitch are faces, not a texture
        v = [m for nm, m in meshes(A.build("veneer_wall", 3000, 2800, 2)) if nm == "Veneer bays"]
        self.assertTrue(any(len(f) >= 3 for f in v[0]["f"]) and len(v[0]["v"]) > 20)  # radiused corners add vertices

    def test_ceilings_and_lights(self):
        face = [(0, 0), (4200, 0), (4200, 3600), (0, 3600)]
        for key, fn in A.CEILING_FEATURES.items():
            node = fn(face, 2800, 2)
            self.assertIsNotNone(node, key)
            for nm, m in meshes(node):
                self.assertTrue(closed_outward(m), f"{key}/{nm}")
        for fit in (A.globe_pendant_cluster(), A.linear_pendant(), A.wall_sconce(), A.strip_light(900), A.recessed_downlight()):
            self.assertGreater(fit["light"]["lumens"], 0)
            self.assertTrue(list(meshes(fit)))


if __name__ == "__main__":
    unittest.main()
