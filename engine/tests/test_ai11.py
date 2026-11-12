"""AI11 acceptance: defects planted in a real build are detected, located and classified; the register tracks them to
fixed; only safe corrections are automatic; rule parameters come from a preset with their sources."""

import copy
import json
import tempfile
import unittest

from architect_engine import cad_house as C
from architect_engine import layout_solver as S
from architect_engine import validation as V

from tests.test_project import DUPLEX


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        o = S.from_brief(DUPLEX, tempfile.mkdtemp())["options"][0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            cls.out = C.build(json.load(f1), json.load(f2))

    def seeded(self):
        ops, rep = copy.deepcopy(self.out["operations"]), copy.deepcopy(self.out["report"])
        wall = next(o for o in ops if o["op"] == "solid" and o["name"].startswith("Walls - "))
        wall.pop("material")                                                     # MAT-001
        door = next(r for r in rep["schedule"] if r["kind"] == "door" and r.get("family") != "double")
        door["width_mm"] = 600                                                   # OPN-001
        room = next(r for r in rep["rooms"] if r["type"] == "bedroom")
        room["area_m2"] = 1.0                                                    # ROM-002
        rep["stairs"]["rules"][-1] = dict(rep["stairs"]["rules"][-1], **{"pass": False, "value": 1410})  # STR-005
        ops.append({"op": "solid", "name": "Empty part", "mesh": {"v": [], "f": []}, "tag": "AI Shell",
                    "path": copy.deepcopy(wall["path"]), "material": {"id": "rcc"}})  # GEO-002
        sink = next(o for o in ops if o["name"] == "Kitchen sink")
        ops.remove(sink)                                                         # KIT-001
        art = next(o for o in ops if o["op"] == "furniture" and o["name"] == "Wall art")
        art["name"] = "Group#12"                                                 # HIE-002
        return ops, rep, {"wall": wall["name"], "door": door["ref"], "room": room["id"]}

    def test_seeded_defects_are_detected_located_and_classified(self):
        base = {r["id"] for r in V.run(self.out["operations"], self.out["report"])["results"] if r["result"] == "fail"}
        ops, rep, where = self.seeded()
        val = V.run(ops, rep)
        failing = {r["id"] for r in val["results"] if r["result"] == "fail"}
        planted = {"MAT-001", "OPN-001", "ROM-002", "STR-005", "GEO-002", "KIT-001", "HIE-002"}
        self.assertTrue(planted <= failing, planted - failing)
        self.assertFalse(planted & base)  # none of them was failing before the seeding
        reg = V.defects(val)
        by = {}
        for d in reg:
            by.setdefault(d["rule"], []).append(d)
        self.assertTrue(any(d["component"] == where["wall"] for d in by["MAT-001"]))
        self.assertTrue(any(where["door"] in d["location"]["openings"] for d in by["OPN-001"]))
        self.assertTrue(any(where["room"] in d["location"]["rooms"] for d in by["ROM-002"]))
        self.assertEqual({d["severity"] for d in by["MAT-001"]}, {"major"})       # error -> major
        self.assertEqual({d["severity"] for d in by["OPN-001"]}, {"moderate"})    # warn -> moderate
        for d in reg:
            for k in ("id", "rule", "severity", "location", "component", "evidence", "method", "correction", "status", "regression_test"):
                self.assertIn(k, d)
            self.assertEqual(d["status"], "new")
        self.assertEqual(len({d["id"] for d in reg}), len(reg))

    def test_the_register_tracks_defects_to_fixed(self):
        ops, rep, _ = self.seeded()
        first = V.defects(V.run(ops, rep))
        again = V.defects(V.run(ops, rep), previous=first)
        self.assertTrue(all(d["status"] == "open" for d in again))  # same defects, same ids
        clean = V.defects(V.run(self.out["operations"], self.out["report"]), previous=first)
        fixed = {d["rule"] for d in clean if d["status"] == "fixed"}
        self.assertTrue({"MAT-001", "OPN-001", "ROM-002", "STR-005", "GEO-002", "KIT-001", "HIE-002"} <= fixed)

    def test_only_safe_corrections_are_automatic(self):
        ops, rep, _ = self.seeded()
        val = V.run(ops, rep)
        fx = V.autofix(ops, val)
        self.assertEqual({a.split(":")[0] for a in fx["applied"]}, {"MAT-001", "HIE-002"})
        asked = {x["rule"] for x in fx["needs_approval"]}
        self.assertTrue({"OPN-001", "ROM-002", "STR-005", "KIT-001", "GEO-002"} <= asked)  # the designer decides these
        after = {r["id"]: r["result"] for r in V.run(ops, rep)["results"]}
        self.assertEqual((after["MAT-001"], after["HIE-002"]), ("pass", "pass"))

    def test_presets_and_parameters(self):
        vals, src = V.params_for("IN")
        self.assertIn("knowledge: bath.door_min", src["door_min_mm"])
        _, src_i = V.params_for("INTL")
        self.assertIn("assumption", src_i["door_min_mm"])  # no international source yet: said, not invented
        strict = V.run(self.out["operations"], self.out["report"], params={"door_min_mm": 1000})
        opn = next(r for r in strict["results"] if r["id"] == "OPN-001")
        self.assertEqual(opn["result"], "fail")
        self.assertEqual(opn["parameters"]["door_min_mm"], {"value": 1000, "source": "project override"})
        with self.assertRaises(ValueError):
            V.params_for("IN", {"door_minimum": 900})
        with self.assertRaises(ValueError):
            V.params_for("MARS")
        self.assertEqual(V.run(self.out["operations"], self.out["report"], preset="INTL")["summary"]["preset"], "INTL")


if __name__ == "__main__":
    unittest.main()
