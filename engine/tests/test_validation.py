"""V1: the validation rule engine. Every rule has a complete record; on the test house the known, real findings are
reported; and each rule is shown to FIRE on a planted fault (a rule that can never fail would prove nothing)."""

import copy
import unittest

from architect_engine import cad_house as H
from architect_engine import validation as V
from house_fixture import dump, profile


def result(out, rid):
    return next(r for r in V.run(out["operations"], out["report"])["results"] if r["id"] == rid)


class ValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = H.build(dump(), profile())

    def test_registry(self):
        ids = [r["id"] for r in V.RULES]
        self.assertEqual(len(ids), len(set(ids)))
        for r in V.RULES:
            self.assertIn(r["severity"], V.SEVERITIES)
            for k in ("category", "description", "expected", "fix"):
                self.assertTrue(r[k], (r["id"], k))
            if r["category"] == "code":
                self.assertTrue(r["human_review"] and r["source"], r["id"])  # code rules are never automatic compliance

    def test_known_findings_on_the_test_house(self):
        v = self.out["report"]["validation"]
        fails = sorted(r["id"] for r in v["results"] if r["result"] == "fail")
        # all real: the fixture drawing's chair / table / vanity block doors; a mirror with no room; no cove over a stair well
        self.assertEqual(fails, ["CEL-001", "CLR-001", "CLR-002", "DEC-001"])
        self.assertFalse(v["summary"]["by_severity"].get("error") or v["summary"]["by_severity"].get("blocker"))

    def test_each_rule_fires_on_a_planted_fault(self):
        def plant(fn):
            o = copy.deepcopy(self.out)
            fn(o)
            return o
        ops = lambda o: o["operations"]  # noqa: E731
        first = lambda o, pre: next(x for x in o["operations"] if x["name"].startswith(pre))  # noqa: E731
        faults = {
            "GEO-001": lambda o: first(o, "Walls - ")["mesh"]["f"].pop(),
            "GEO-002": lambda o: first(o, "Walls - ")["mesh"].update(v=[], f=[]),
            "HIE-001": lambda o: first(o, "Walls - ").pop("tag"),
            "HIE-002": lambda o: first(o, "Walls - ").update(name="Group#12"),
            "WAL-001": lambda o: o["report"]["walls"].update(Ground=0),
            "WAL-002": lambda o: first(o, "Walls - ")["mesh"].update(v=[[x * 10, y * 10, z] for x, y, z in first(o, "Walls - ")["mesh"]["v"]]),
            "ROM-001": lambda o: o["report"]["storeys"][0].update(rooms=0),
            "ROM-002": lambda o: o["report"]["rooms"][0].update(area_m2=1.0),
            "ROM-003": lambda o: o["report"]["rooms"][0].update(type="room"),
            "ROM-004": lambda o: o["report"].update(unresolved=["G-R1 floor"]),
            "OPN-001": lambda o: o["report"]["schedule"][0].update(width_mm=500),
            "OPN-002": lambda o: next(r for r in o["report"]["schedule"] if r["kind"] == "window").update(sill_mm=200),
            "OPN-003": lambda o: o["report"]["schedule"].append(dict(o["report"]["schedule"][0])),
            "LGT-001": lambda o: next(iter(o["report"]["lighting"].values())).update(design_lux=10),
            "LGT-002": lambda o: next(iter(o["report"]["lighting"].values())).update(downlights=0),
            "STR-001": lambda o: o["report"]["stairs"]["checks"].update({"riser <= 190": False}),
            "STR-002": lambda o: o["report"]["stairs"]["checks"].update({"going >= 250": False}),
            "STR-003": lambda o: o["report"]["stairs"]["checks"].update({"550 <= 2R + G <= 700": False}),
            "STR-004": lambda o: o["report"]["stairs"].update(rail_points=[]),
            "STR-005": lambda o: o["report"]["stairs"].update(rules=[{"id": "stair.headroom", "pass": False, "value": 1410, "limit": ">= 2030"}]),
            "KIT-001": lambda o: o["operations"].remove(first(o, "Kitchen sink")),
            "BTH-001": lambda o: [o["operations"].remove(x) for x in list(ops(o)) if "vanity" in x["name"].lower()],
            "MAT-001": lambda o: first(o, "Walls - ").pop("material"),
            "MAT-002": lambda o: first(o, "Walls - ").update(material={"name": "AI Test", "texture": {"available": False}}),
            "CLR-003": lambda o: o["report"]["circulation"]["fronts_blocked"].append({"item": "Wardrobe", "front": "S1 shutter 1", "kind": "hinge", "by": ["Bed"]}),
            "RUL-001": lambda o: next(r for r in o["report"]["rooms"] if r["type"] in ("bedroom", "kitchen", "bathroom")).update(area_m2=1.2),
        }
        for rid, fn in faults.items():
            with self.subTest(rule=rid):
                self.assertEqual(result(self.out, rid)["result"], "pass", rid)  # clean house passes it
                self.assertEqual(result(plant(fn), rid)["result"], "fail", rid)  # and the planted fault is caught
        covered = set(faults) | {"CEL-001", "CLR-001", "CLR-002", "DEC-001"}  # those four already fail on real data
        self.assertEqual(covered, {r["id"] for r in V.RULES})


if __name__ == "__main__":
    unittest.main()
