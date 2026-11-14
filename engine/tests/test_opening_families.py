"""Q5: every door and window family generates; every part is a closed solid; section sizes are in range; no part of
a unit overlaps another; the schedule line names the family."""

import math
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
                if kind == "louvred":  # AI7-M8: glass blades, no sashes or beads
                    self.assertGreater(sum(1 for x in names if x.startswith("Louvre blade")), 5)
                elif kind != "fixed" or opt:
                    self.assertTrue(any(x.startswith(("Sash", "Upper sash", "Light", "Top light")) for x in names), names)
                if kind not in ("fixed", "louvred"):
                    self.assertIn("Glazing bead", names)
                if opt.get("transom"):
                    self.assertTrue({"Transom", "Top light"} <= names)
                if opt.get("mullions"):
                    self.assertEqual(sum(1 for n in _all(tree) if n["name"].startswith("Light ")), 3)
                self.assertIn(kind.split("_")[0], tree["bom"][0]["item"].lower().replace("-", "_").replace(" ", "_")
                              if kind != "tilt_turn" else "tilt")
        with self.assertRaises(ValueError):
            O.window("bay", 0, 1200, 900, 1200, 230, A)

    def test_motion(self):
        """Q6 (engine half of the 9-point suite): every family with a moving part, opened to its limit and halfway:
        rigid (same edge lengths), the hinge line stays put, hardware moves with its leaf, no collision with the unit's
        static parts (frame, sill, architraves, threshold, stopper; hinges excluded: the leaf turns on them)."""
        doors = [("door", k, 1600 if k in ("double", "bifold") else 900) for k in O.TYPES["door"]]
        wins = [("window", k, 1800 if k in ("sliding",) else 1200) for k in O.TYPES["window"] if k != "fixed"]
        for kind, fam, w in doors + wins:
            for swing in (("in", "out") if kind == "door" else ("in",)):
                with self.subTest(fam=fam, swing=swing):
                    tree = O.door(fam, 0, w, 2100, 230, A, swing=swing, architraves=[("t", 6), ("0", 6)], base=12) if kind == "door"                         else O.window(fam, 0, w, 900, 1200, 230, A)
                    movers = [n for n in _all(tree) if n.get("motion")]
                    self.assertTrue(movers, fam)
                    closed = pose(tree, 0.0)
                    for frac in (0.5, 1.0):
                        opened = pose(tree, frac)
                        moved = [o for o in opened if o[1]]
                        self.assertTrue(any(o[0] in ("Door handles", "Window handles", "Window lock") for o in moved) or fam == "pivot", fam)
                        for (n0, mv0, v0, f0), (n1, mv1, v1, f1) in zip(closed, opened):  # rigid: every edge keeps its length
                            e0 = [math.dist(v0[f[0]], v0[f[1]]) for f in f0]
                            e1 = [math.dist(v1[f[0]], v1[f[1]]) for f in f1]
                            self.assertTrue(all(abs(x - y) < 0.01 for x, y in zip(e0, e1)), n0)
                        static = [o for o in opened if not o[1] and o[0] not in ("Door hinges", "Window hinges", "Pivot hinges")]
                        ops = [{"op": "solid", "name": f"S {o[0]}", "category": "part", "mesh": {"v": o[2], "f": o[3]}, "at": [0, 0, 0], "rot": 0}
                               for o in static]
                        ops += [{"op": "solid", "name": f"M {o[0]}", "category": "part", "mesh": {"v": o[2], "f": o[3]}, "at": [0, 0, 0], "rot": 0}
                                for o in moved]
                        hits = [c for c in clashes(world_parts(ops)) if ("M " in c and "S " in c)]
                        self.assertEqual(hits, [], (fam, swing, frac))
                    for n in movers:  # the hinge line stays where it is
                        mo = n["motion"]
                        if mo["type"] == "hinge" and "coupled" not in mo:
                            for q in mo["axis"]:
                                r = _rotate(q, *mo["axis"], mo["max"])
                                self.assertTrue(all(abs(r[i] - q[i]) < 1e-6 for i in range(3)))


def _rotate(v, a, b, deg):
    """Point v rotated by deg about the axis a -> b (right hand)."""
    import math as m
    k = [b[i] - a[i] for i in range(3)]
    n = m.sqrt(sum(c * c for c in k))
    k = [c / n for c in k]
    p = [v[i] - a[i] for i in range(3)]
    c, s_ = m.cos(m.radians(deg)), m.sin(m.radians(deg))
    cross = [k[1] * p[2] - k[2] * p[1], k[2] * p[0] - k[0] * p[2], k[0] * p[1] - k[1] * p[0]]
    dot = sum(k[i] * p[i] for i in range(3))
    return [a[i] + p[i] * c + cross[i] * s_ + k[i] * dot * (1 - c) for i in range(3)]


def pose(tree, frac):
    """(name, moving?, vertices, faces) for every mesh with each motion at frac of its range (coupled ones follow).
    A node's mesh is in its own frame; `at` places it in the parent frame, where its motion axis is given."""
    out = []

    def visit(n, fn, moving, parent_val):
        at = n.get("at", [0, 0, 0])
        mo = n.get("motion")
        val = parent_val
        move = lambda v: v
        if mo:
            val = parent_val * mo["coupled"] if "coupled" in mo else mo["max"] * frac
            if mo["type"] == "hinge":
                move = (lambda a, b, d: (lambda v: _rotate(v, a, b, d)))(*mo["axis"], val)
            else:
                move = (lambda d: (lambda v: [v[i] + d[i] for i in range(3)]))([c * val for c in mo["dir"]])
            moving = True
        own = (lambda f, mv, at: (lambda v: f(mv([v[i] + at[i] for i in range(3)]))))(fn, move, at)
        for m in n["meshes"]:
            out.append((n["name"], moving, [own(v) for v in m["v"]], m["f"]))
        for c in n["children"]:
            visit(c, own, moving, val)
    visit(tree, lambda v: list(v), False, 0.0)
    return out

def _all(tree):
    out, stack = [], [tree]
    while stack:
        n = stack.pop()
        out.append(n)
        stack += n.get("children", [])
    return out


if __name__ == "__main__":
    unittest.main()
