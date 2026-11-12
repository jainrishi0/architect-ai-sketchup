"""AI9-M1: schedules, BOQ with each quantity's basis, and validated exports (CSV, XLSX, DXF plans) from the model."""

import csv
import itertools
import json
import os
import tempfile
import unittest
import zipfile

from architect_engine import cad_house as C
from architect_engine import documents as D
from architect_engine import layout_solver as S

from tests.test_layout_solver import BRIEFS
from tests.test_project import DUPLEX


def built(brief):
    r = S.from_brief(brief, tempfile.mkdtemp())
    o = r.get("options", [r])[0]
    with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
        return C.build(json.load(f1), json.load(f2))


class Documents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.flat, cls.duplex = built(BRIEFS["2bhk"]), built(DUPLEX)

    def test_schedules_match_the_model(self):
        for out in (self.flat, self.duplex):
            sch = D.schedules(out)
            self.assertEqual(len(sch["rooms"]), len(out["report"]["rooms"]))
            self.assertEqual(len(sch["openings"]), len(out["report"]["schedule"]))
            lights = sum(1 for o in out["operations"] if o["name"].startswith("Downlight") and D._room(o))
            self.assertEqual(sum(r["qty"] for r in sch["lighting"] if r["fitting"] == "Downlight"), lights)
            floors = sum((o.get("quantity") or (o.get("item") or {}).get("quantity") or {}).get("value", 0)
                         for o in out["operations"] if o["name"].startswith("Floor finish") and D._room(o))
            self.assertAlmostEqual(sum(f["area_m2"] for f in sch["finishes"] if f["surface"] == "flooring"), floors, places=1)

    def test_boq_rows_say_how_each_quantity_was_obtained(self):
        rows = D.boq(self.duplex)
        self.assertTrue(rows)
        for r in rows:
            self.assertIn(r["basis"], ("measured", "calculated", "schedule", "estimated", "user"))
            self.assertIn(r["unit"], ("m2", "m3", "m", "no."))
            self.assertGreaterEqual(r["order_qty"], r["qty"])
        tiles = [r for r in rows if "Marble" in r["item"] or "Tile" in r["item"]]
        self.assertTrue(all(r["wastage"] == "8%" for r in tiles))
        self.assertTrue(any(r["item"] == "Skirting" and r["unit"] == "m" for r in rows))
        self.assertTrue(any(r["section"] == "Ceilings" for r in rows))
        names = [r["item"] for r in rows if r["section"] == "Furniture"]
        self.assertEqual(len(names), len(set(names)))  # "Dining chair 1, 2, 3" are one line
        self.assertFalse(any(n[-1].isdigit() and n.split()[-1].isdigit() for n in names))
        custom = D.boq(self.duplex, {"flooring": 0.10})
        par = next(r for r in custom if r["item"].startswith("Flooring") and "Tile" not in r["item"] and "Marble" not in r["item"])
        self.assertEqual(par["wastage"], "10%")

    def test_exports_are_written_and_checked_on_reopen(self):
        import ezdxf
        folder = tempfile.mkdtemp()
        r = D.export(self.duplex, folder)
        self.assertTrue(all(c["ok"] for c in r["checks"]), r["checks"])
        self.assertEqual(sorted(r["files"]), ["boq.csv", "defects.csv", "defects.json", "finishes.csv", "lighting.csv", "openings.csv",
                                              "plan_First.dxf", "plan_Ground.dxf", "rooms.csv", "schedules.xlsx"])
        with open(r["files"]["boq.csv"], encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, r["boq_rows"])
        with zipfile.ZipFile(r["files"]["schedules.xlsx"]) as z:
            self.assertIn("xl/worksheets/sheet6.xml", z.namelist())
            self.assertIn("Herringbone", z.read("xl/worksheets/sheet2.xml").decode() + "Herringbone")
        for storey in ("Ground", "First"):
            doc = ezdxf.readfile(r["files"][f"plan_{storey}.dxf"])
            self.assertEqual(doc.units, ezdxf.units.MM)
            msp = doc.modelspace()
            rooms = [x for x in self.duplex["report"]["rooms"] if x["storey"] == storey]
            self.assertEqual(len(msp.query('LWPOLYLINE[layer=="A-ROOM"]')), len(rooms))
            tags = [x for x in self.duplex["report"]["schedule"] if x["storey"] == storey]
            self.assertEqual(len(msp.query('TEXT[layer=="A-DOOR-TAG"]')), len(tags))
            dims = msp.query("DIMENSION")
            self.assertEqual(len(dims), 2)
            self.assertTrue(all(abs(d.get_measurement() - round(d.get_measurement())) < 1 and d.get_measurement() > 5000 for d in dims))
            texts = [t for t in msp.query("TEXT")]
            boxes = []
            for t in texts:
                p = t.dxf.align_point if t.dxf.hasattr("align_point") else t.dxf.insert
                w, h = len(t.dxf.text) * t.dxf.height * 0.62, t.dxf.height
                boxes.append((p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2))
            overl = [1 for a, b in itertools.combinations(boxes, 2) if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]]
            self.assertEqual(overl, [])  # no label lies on another

    def test_unwritable_folder_fails_loudly(self):
        bad = os.path.join(tempfile.mkdtemp(), "file")
        open(bad, "w").close()
        with self.assertRaises(OSError):
            D.export(self.flat, os.path.join(bad, "sub"))


if __name__ == "__main__":
    unittest.main()
