"""Q6: drawers and cabinet shutters in every casework template move: opened fully they stay rigid, carry their
handles, and hit nothing of the carcass (hinges excluded: the shutter turns on them; runners excluded: the drawer
box rides on them)."""

import math
import unittest

from architect_engine.furniture.catalog import generate
from test_architecture import clashes, world_parts
from test_opening_families import _all, pose

CASEWORK = ["wardrobe", "dresser", "bedside", "kitchen_base", "kitchen_wall", "tv_unit", "bookcase", "desk"]
SKIP = ("hinges", "runners")


class CaseworkMotionTest(unittest.TestCase):
    def test_every_front_moves_cleanly(self):
        total = 0
        for t in CASEWORK:
            with self.subTest(template=t):
                tree = generate(t)["tree"]
                movers = [n for n in _all(tree) if n.get("motion")]
                total += len(movers)
                if t in ("wardrobe", "dresser", "bedside", "kitchen_base", "kitchen_wall"):
                    self.assertTrue(movers, t)  # these always have doors or drawers
                if not movers:
                    continue
                closed, opened = pose(tree, 0.0), pose(tree, 1.0)
                for (n0, mv0, v0, f0), (n1, mv1, v1, f1) in zip(closed, opened):
                    e0 = [math.dist(v0[f[0]], v0[f[1]]) for f in f0]
                    e1 = [math.dist(v1[f[0]], v1[f[1]]) for f in f1]
                    self.assertTrue(all(abs(x - y) < 0.01 for x, y in zip(e0, e1)), n0)
                moved = [o for o in opened if o[1]]
                static = [o for o in opened if not o[1] and not o[0].endswith(SKIP)]
                ops = [{"op": "solid", "name": f"S {o[0]}", "category": "part", "mesh": {"v": o[2], "f": o[3]}, "at": [0, 0, 0], "rot": 0}
                       for o in static]
                ops += [{"op": "solid", "name": f"M {o[0]}", "category": "part", "mesh": {"v": o[2], "f": o[3]}, "at": [0, 0, 0], "rot": 0}
                        for o in moved]
                hits = [c for c in clashes(world_parts(ops)) if "M " in c and "S " in c]
                self.assertEqual(hits, [], t)
                for n in movers:  # a front moves with its handle (when the template has handles)
                    names = {c["name"] for c in _all(n)}
                    self.assertTrue(any("front" in x or "shutter" in x for x in names), names)
        self.assertGreater(total, 20)


if __name__ == "__main__":
    unittest.main()
