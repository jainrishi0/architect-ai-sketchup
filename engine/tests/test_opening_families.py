"""Q5: every door and window family generates; every part is a closed solid; section sizes are in range; no part of
a unit overlaps another; the schedule line names the family."""

import unittest

from architect_engine import openings as O
from architect_engine.furniture import geom as g
from architect_engine.furniture.catalog import world_meshes
from architect_engine.furniture.spec import load_standards
from test_architecture import clashes, world_parts

A = load_standards("india")[0]["architecture"]


def unit(tree, name):
    """Each mesh as its own operation: the clash check compares parts of DIFFERENT operations."""
    return [{"op": "solid", "name": n["name"], "category": "part", "mesh": {"v": vs, "f": fs}, "at": [0, 0, 0], "rot": 0}
            for n, vs, fs in world_meshes(tree)]


def solid(tree):
    bad = []
    for n, vs, fs in world_meshes(tree):
        m = g.Mesh()
        m.v, m.f = vs, fs
        if g.check(m) != (True, True):
            bad.append(n["name"])
    return bad


def size(vs):
    return [max(v[k] for v in vs) - min(v[k] for v in vs) for k in range(3)]


class OpeningFamiliesTest(unittest.TestCase):
    def test_clash_check_sees_overlaps(self):
        from architect_engine.furniture import parts as P
        t = P.node("x", children=[P.node("a", [(g.box(0, 0, 0, 10, 10, 10), False)]), P.node("b", [(g.box(5, 5, 5, 15, 15, 15), False)])])
        self.assertEqual(len(clashes(world_parts(unit(t, "x")))), 1)

    def test_doors(self):
        for kind in O.TYPES["door"]:
            for swing in ("in", "out"):
                with self.subTest(kind=kind, swing=swing):
                    w = 1600 if kind in ("double", "bifold") else 900
                    tree = O.door(kind, 0, w, 2100, 230, A, swing=swing, architraves=[("t", 6), ("0", 6)], base=12)
                    self.assertEqual(tree["name"], f"Door - {kind}")
                    self.assertEqual(solid(tree), [])
                    self.assertEqual([c for c in clashes(world_parts(unit(tree, kind)))], [])
                    parts = list(world_meshes(tree))
                    names = {n["name"] for n, vs, fs in parts}
                    self.assertIn("Threshold", names)
                    leaves = [size(vs) for n, vs, fs in parts if n["name"] == "Door shutter"]
                    for n, vs, fs in parts:  # leaf thickness 35-45 (flush 35, framed 40); frame face 60
                        if n["name"] in ("Stile left", "Stile right"):
                            self.assertEqual(round(size(vs)[0]), O.STILE)
                        if n["name"] in ("Jamb left", "Jamb right") and n.get("role") == "frame":
                            self.assertTrue(40 <= round(size(vs)[0]) <= 100)
                    for sz in leaves:
                        self.assertTrue(30 <= round(sz[1]) <= 45, (kind, sz))
                    if kind not in ("sliding",):
                        self.assertTrue(names & {"Door hinges", "Pivot hinges"})
                    if kind == "glazed":
                        self.assertIn("Glass", names)
                        self.assertIn("Glazing bead", {n["name"] for n in _all(tree)})
        with self.assertRaises(ValueError):
            O.door("pocket", 0, 900, 2100, 230, A)

    def test_windows(self):
        cases = [(k, {}) for k in O.TYPES["window"]] + [("casement", {"transom": 400}), ("fixed", {"mullions": 2}), ("sliding", {"mesh": True})]
        for kind, opt in cases:
            with self.subTest(kind=kind, **opt):
                w = 1800 if kind in ("sliding", "fixed") else 1200
                tree = O.window(kind, 0, w, 900, 1200, 230, A, **opt)
                self.assertEqual(solid(tree), [])
                self.assertEqual([c for c in clashes(world_parts(unit(tree, kind)))], [])
                names = {n["name"] for n in _all(tree)}
                self.assertIn("Window sill", names)
                if kind != "fixed" or opt:
                    self.assertTrue(any(x.startswith(("Sash", "Upper sash", "Light", "Top light")) for x in names), names)
                if kind not in ("fixed",):
                    self.assertIn("Glazing bead", names)
                if opt.get("transom"):
                    self.assertTrue({"Transom", "Top light"} <= names)
                if opt.get("mullions"):
                    self.assertEqual(sum(1 for n in _all(tree) if n["name"].startswith("Light ")), 3)
                self.assertIn(kind.split("_")[0], tree["bom"][0]["item"].lower().replace("-", "_").replace(" ", "_")
                              if kind != "tilt_turn" else "tilt")
        with self.assertRaises(ValueError):
            O.window("bay", 0, 1200, 900, 1200, 230, A)


def _all(tree):
    out, stack = [], [tree]
    while stack:
        n = stack.pop()
        out.append(n)
        stack += n.get("children", [])
    return out


if __name__ == "__main__":
    unittest.main()
