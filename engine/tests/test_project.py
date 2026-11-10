"""AI6: the project record, relations, impact, the stacking guard, coherence, recommendations, budget, memory."""

import json
import os
import tempfile
import unittest

from architect_engine import ai_design as A
from architect_engine import budget as B
from architect_engine import layout_solver as S
from architect_engine import plan_edit as E
from architect_engine import project as PR

from tests.test_layout_solver import BRIEFS, PREMIUM

DUPLEX = {"bhk": 3, "carpet_sqft": 2600, "floors": 2, "rooms": [], "must_have": ["lift"], "avoid": [], "unclear": []}


def draft(brief):
    d = tempfile.mkdtemp()
    S.from_brief(brief, d)
    return d, E.load(d)


class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder, cls.bundle = draft(DUPLEX)
        cls.rec = PR.build({}, cls.bundle)

    def test_the_record_holds_the_whole_house(self):
        r = self.rec
        self.assertEqual((r["project"]["type"], r["project"]["floors"]), ("duplex", 2))
        self.assertEqual(len(r["architecture"]["floors"]), 2)
        self.assertGreater(len(r["relations"]["shared_walls"]), 20)
        self.assertTrue(any(s["service"] for s in r["relations"]["shared_walls"]))  # wet rooms back to back
        self.assertTrue(r["relations"]["stacked"])  # rooms over rooms
        self.assertFalse(any(s["wet_over_dry"] for s in r["relations"]["stacked"]))  # the solver stacks wet over wet
        self.assertIn("0:LIV", r["relations"]["furniture"])

    def test_impact_reaches_neighbours_rooms_above_documents_and_quantities(self):
        im = PR.impact(self.rec, ["0:LIV"])
        self.assertIn("0:HAL", im["rooms"]["neighbours"])
        self.assertTrue(any(x.startswith("1:") for x in im["rooms"]["above_or_below"]))
        self.assertIn("floor plan, floor 0", im["documents"])
        self.assertIn("skirting (m)", im["quantities"])

    def test_house_rooms_are_matched_to_plan_rooms_by_their_centre(self):
        p = self.bundle["floors"][0]["plan"]["rooms"]["LIV"]
        cx, cy = (p[3] + p[5]) / 2, (p[4] + p[6]) / 2
        rec = PR.build({"zones": [{"id": "G-R5", "storey": "Ground", "point": [cx, cy]}], "storeys": [{"name": "Ground"}, {"name": "First"}]},
                       self.bundle)
        self.assertEqual(rec["architecture"]["plan_room"], {"G-R5": "0:LIV"})

    def test_a_drawing_house_without_a_plan_still_has_a_record(self):
        rec = PR.build({"rooms": [{"id": "G-R1", "type": "bedroom", "area_m2": 12, "storey": "Ground"}]})
        self.assertIsNone(rec["relations"])
        self.assertEqual(rec["project"]["source"], "build report (drawing)")
        self.assertIn("G-R1", rec["interior"]["rooms"])


class Coordination(unittest.TestCase):
    def test_walls_carrying_the_floor_above_are_not_moved(self):
        _, b = draft(DUPLEX)
        r = E.edit(b, "make the living room bigger")
        self.assertEqual(r["applied"], [])
        self.assertIn("lines up with a wall of the First floor", r["refused"][0]["why"])
        r = E.edit(b, "make the kitchen bigger")  # the service column has a terrace over it: free to change
        self.assertEqual(len(r["applied"]), 1, r)

    def test_plan_edit_reports_its_impact_and_whether_it_is_furniture_only(self):
        folder, _ = draft(BRIEFS["2bhk"])
        r = E.run(folder, "rotate the dining table 90", out_dir=tempfile.mkdtemp())
        self.assertTrue(r["furniture_only"])
        self.assertEqual([c["room"] for c in r["changed_rects"]], ["DIN"])
        self.assertIn("0:DIN", r["impact"]["rooms"]["changed"])
        r = E.run(folder, "make the kitchen bigger", out_dir=tempfile.mkdtemp())
        self.assertFalse(r["furniture_only"])

    def test_coherence_and_recommendations_come_from_this_project(self):
        _, b = draft(dict(PREMIUM, must_have=PREMIUM["must_have"] + ["balcony"]))
        p = b["floors"][0]["plan"]["rooms"]
        zones = [{"id": f"A-R{i}", "point": [(v[3] + v[5]) / 2, (v[4] + v[6]) / 2], "storey": "Apartment"} for i, v in enumerate(p.values(), 1)]
        ids = {z["id"]: k for z, k in zip(zones, p)}
        rooms = [{"id": z["id"], "type": p[ids[z["id"]]][1] if p[ids[z["id"]]][1] in ("living", "hall") else "room"} for z in zones]
        liv = next(z["id"] for z in zones if ids[z["id"]] == "LIV")
        design = {"rooms": {liv: {"floor": "marble_statuario", "sources": {"floor": "user"}}}}
        rec = PR.build({"zones": zones, "storeys": [{"name": "Apartment"}], "rooms": rooms, "design": design}, b)
        self.assertTrue(any("open to each other but have different floors" in c["finding"] for c in PR.coherence(rec)))
        recs = PR.recommendations(rec, b)
        self.assertTrue(any("balcony" in x["recommendation"] for x in recs))
        self.assertEqual(recs[0]["severity"], "major")


class Stair(unittest.TestCase):
    def test_the_duplex_stair_risers_stay_within_190_mm(self):  # regression: QA STR-001 found 200 mm risers (CI register)
        from architect_engine import cad_house as C
        r = S.from_brief(DUPLEX, tempfile.mkdtemp())
        o = r["options"][0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        st = out["report"]["stairs"]
        self.assertLessEqual(st["riser_mm"], 190)
        self.assertGreaterEqual(st["going_mm"], 250)


class Budget(unittest.TestCase):
    def test_quantities_tiers_and_no_invented_prices(self):
        _, b = draft(BRIEFS["2bhk"])
        q = B.quantities(b)
        liv = next(x for x in q if x["room"] == "LIV")
        self.assertGreater(liv["floor_m2"], 10)
        self.assertGreater(liv["walls_m2"], 20)
        self.assertGreater(liv["furniture"], 2)
        self.assertEqual(B.estimate(q)["lines"], [])  # no rates: nothing priced
        path = os.path.join(tempfile.mkdtemp(), "rates.json")
        B.rates_template(path)
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        self.assertTrue(all(v is None for v in r["rates"].values()))
        r["rates"]["skirting"] = 450
        r.update(source="test", date="2026-11-11")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(r, f)
        e = B.estimate(q, B.load_rates(path))
        self.assertTrue(e["lines"] and all(x["item"] == "skirting" for x in e["lines"]))
        self.assertAlmostEqual(e["total"], round(sum(x["skirting_m"] for x in q if x["skirting_m"]) * 450, 2), places=0)
        self.assertEqual(e["rates"]["source"], "test")
        c = B.compare(b, None, ["economy", "luxury"])
        self.assertTrue(c["changes"])
        with self.assertRaises(ValueError):
            B.apply_tier(None, "royal")


class Memory(unittest.TestCase):
    def test_reject_and_reuse_an_approved_finish(self):
        ctx = {"room": {"id": "A-R1", "type": "bedroom"}, "memory": {"finishes": ["walnut_panel", "marble_statuario"]}}
        self.assertEqual(A.assistant(ctx, "reject option C")["key"], "C")
        r = A.assistant(ctx, "use the approved walnut on the walls")
        self.assertEqual((r["action"], r["finish"], r["field"]), ("reuse_finish", "walnut_panel", "walls"))
        self.assertEqual(A.assistant(ctx, "the same marble floor")["field"], "floor")


if __name__ == "__main__":
    unittest.main()
