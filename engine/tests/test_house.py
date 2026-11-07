"""Q0: full-house integration test on a synthetic two-storey plan (house_fixture.py), through the real pipeline
(cad_house.build): rooms, openings, storeys, finishes, furniture, stairs, closed solids, repeatability and a clash
ratchet - the coordination defects still open are listed with the milestone that removes them; any NEW clash type or a
higher count fails."""

import collections
import hashlib
import json
import re
import unittest

from architect_engine import cad_house as H
from architect_engine.furniture import geom as g
from architect_engine.furniture.catalog import world_meshes
from house_fixture import dump, profile
from test_architecture import clashes, world_parts

# Open clashes (normalised pair -> max count), each with the roadmap milestone that must bring it to zero. NONE of these is
# accepted quality. Two classes:
# INTENTIONAL: one part is really built into the other in construction; still to be modelled with a cut-out / recess so
#   the solids stop overlapping.
INTENTIONAL = {
    ("Body", "Ceiling"): 80,  # Q7: recessed downlight through the ceiling; needs the ceiling cut-out
    ("Sill wall", "Window sill"): 8,  # Q2/Q4: stone sill seated 20 mm into the sill wall; needs the bed recess
    ("Slab", "Staircase (U, dogleg)"): 1,  # Q8: flight monolithic with the landing slab; needs a modelled joint
}
# DEFECTS: genuine clashes, parts in the wrong place or missing a void.
DEFECTS = {
    ("Body", "Roof slab"): 45, ("Body", "Slab"): 35, ("Canopy", "Ceiling"): 3,  # Q7: no false-ceiling void, canopy on the slab not the finish
    ("Slats", "Window sill"): 30, ("Backing board", "Window sill"): 2,  # Q4/Q9: panels stop at reveals
    ("Cove board", "Wall lining"): 24,  # Q7: cove from the lining face
    ("Back", "Wall lining"): 12, ("Side - left", "Wall lining"): 12, ("Side - right", "Wall lining"): 12,
    ("Countertop", "Wall lining"): 6, ("Backing board", "Wall lining"): 3,  # Q9: furniture stands at the finish face
    ("Side - left", "Skirting run"): 6, ("Side - right", "Skirting run"): 6,  # Q4/Q9: skirting stops at casework
    ("Skirting run", "Wall lining"): 8, ("Wall lining", "Window sill"): 8,  # Q2/Q4: layered walls
    ("Door handles", "Wall lining"): 6, ("Tower bolt", "Wall lining"): 6, ("Door stopper", "Floor finish"): 6,  # Q5: door families
    ("Backing board", "Skirting run"): 1,  # Q4/Q9
    ("Cove lip", "Staircase (U, dogleg)"): 1, ("LED strip", "Staircase (U, dogleg)"): 1,  # Q7/Q8: no cove over a stair well
    ("Dried stems", "Shade"): 3,  # Q9: decor placement
    ("Floor finish", "Staircase (U, dogleg)"): 1, ("Ceiling", "Staircase (U, dogleg)"): 1,
    ("Cove board", "Staircase (U, dogleg)"): 1,  # Q8: finishes must stop at the stair well
}
CLASH_BUDGET = {**INTENTIONAL, **DEFECTS}


def _norm(name):
    name = re.sub(r"( - | )(Ground|First)\b.*$", "", name)
    return re.sub(r"\s+\d+$", "", name)


class HouseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = H.build(dump(), profile())
        cls.ops = cls.out["operations"]

    def test_storeys_rooms_openings(self):
        rep = self.out["report"]
        self.assertEqual([s["rooms"] for s in rep["storeys"]], [3, 3])
        for s in rep["storeys"]:
            self.assertEqual(s["openings"], {"door": 3, "window": 4}, s["name"])
        kinds = {k.split(":")[1] for k in rep["placed"] if k.startswith("room:")}
        self.assertEqual(kinds, {"living", "kitchen", "dining", "study", "bedroom", "bathroom"})
        walls = {o["name"]: o for o in self.ops if o["name"].startswith("Walls - ")}
        for name, z0 in (("Walls - Ground", 0), ("Walls - First", 3000)):
            zs = [v[2] for v in walls[name]["mesh"]["v"]]
            self.assertEqual((min(zs), max(zs)), (z0, z0 + 2800))

    def test_furniture_finishes_stairs(self):
        p = self.out["report"]["placed"]
        for k, n in {"sofa": 1, "coffee_table": 1, "dining_table": 1, "dining_chair": 4, "bed": 1, "bedside": 2, "wc": 1, "basin": 1,
                     "desk": 1, "office_chair": 1}.items():
            self.assertEqual(p.get(k), n, k)
        self.assertGreaterEqual(p.get("kitchen units", 0), 8)
        floors = [o for o in self.ops if o["name"].startswith("Floor finish")]
        self.assertEqual(len(floors), 6)
        self.assertTrue(all(o["quantity"]["basis"] == "modelled" for o in floors))
        st = self.out["report"]["stairs"]
        self.assertTrue(st["riser_mm"] <= 190 and st["going_mm"] >= 250, st)
        self.assertGreater(sum(o["name"].startswith("Slab - First") for o in self.ops), 1)  # stair well cut in the upper slab

    def test_every_part_is_a_closed_solid(self):
        bad = []
        for op in self.ops:
            if op["op"] == "solid":
                if op["category"].startswith("Stairs"):
                    continue
                m = g.Mesh()
                m.v, m.f = op["mesh"]["v"], op["mesh"]["f"]
                if g.check(m) != (True, True):
                    bad.append(op["name"])
            else:
                for n, vs, fs in world_meshes(op["tree"]):
                    m = g.Mesh()
                    m.v, m.f = vs, fs
                    if g.check(m) != (True, True):
                        bad.append(f"{op['name']}/{n['name']}")
        self.assertEqual(bad, [])

    def test_repeatable(self):
        again = H.build(dump(), profile())
        h = lambda o: hashlib.sha256(json.dumps(o["operations"], sort_keys=True).encode()).hexdigest()  # noqa: E731
        self.assertEqual(h(self.out), h(again))

    def test_clash_ratchet(self):
        got = collections.Counter(tuple(sorted(map(_norm, c.split(" / ")))) for c in clashes(world_parts(self.ops)))
        new = {k: v for k, v in got.items() if k not in CLASH_BUDGET}
        over = {k: (v, CLASH_BUDGET[k]) for k, v in got.items() if k in CLASH_BUDGET and v > CLASH_BUDGET[k]}
        self.assertEqual((new, over), ({}, {}))
        self.assertFalse(INTENTIONAL.keys() & DEFECTS.keys())  # each pair is in exactly one class


if __name__ == "__main__":
    unittest.main()
