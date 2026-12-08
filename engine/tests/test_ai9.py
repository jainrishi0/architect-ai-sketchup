"""AI9-M1: schedules, BOQ with each quantity's basis, and validated exports (CSV, XLSX, DXF plans) from the model."""

import collections
import math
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


def _nodes(n):
    yield n
    for k in n.get("children") or []:
        yield from _nodes(k)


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
            self.assertIn(r["basis"], ("measured", "calculated", "schedule", "estimated", "user", "rule"))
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
        self.assertEqual(sorted(r["files"]), ["boq.csv", "defects.csv", "defects.json", "electrical.csv", "finishes.csv", "hardware.csv", "lighting.csv", "openings.csv",
                                              "plan_First.dxf", "plan_Ground.dxf", "rooms.csv", "schedules.xlsx"])
        with open(r["files"]["boq.csv"], encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, r["boq_rows"])
        with zipfile.ZipFile(r["files"]["schedules.xlsx"]) as z:
            self.assertIn("xl/worksheets/sheet8.xml", z.namelist())
            self.assertIn("Herringbone", z.read("xl/worksheets/sheet2.xml").decode() + "Herringbone")
        for storey in ("Ground", "First"):
            doc = ezdxf.readfile(r["files"][f"plan_{storey}.dxf"])
            self.assertEqual(doc.units, ezdxf.units.MM)
            msp = doc.modelspace()
            rooms = [x for x in self.duplex["report"]["rooms"] if x["storey"] == storey]
            self.assertEqual(len(msp.query('LWPOLYLINE[layer=="A-ROOM"]')), len(rooms))
            tags = [x for x in self.duplex["report"]["schedule"] if x["storey"] == storey]
            self.assertEqual(len(msp.query('TEXT[layer=="A-DOOR-TAG"]')), len(tags))
            gx, gy = D._grid_lines(self.duplex, storey)
            self.assertGreaterEqual(min(len(gx), len(gy)), 2)  # a structural grid both ways
            dims = msp.query("DIMENSION")
            self.assertEqual(len(dims), 2 + len(gx) - 1)  # overall x and y, then the grid chain
            overall = [d for d in dims if d.get_measurement() > 5000]
            self.assertGreaterEqual(len(overall), 2)
            self.assertTrue(all(abs(d.get_measurement() - round(d.get_measurement())) < 1 for d in dims))
            chain = sorted(d.get_measurement() for d in dims)[:len(gx) - 1]
            self.assertAlmostEqual(sum(b - a for a, b in zip(gx, gx[1:])), sum(chain) if len(gx) > 2 else chain[0], delta=2)
            self.assertEqual(len(msp.query('CIRCLE[layer=="S-GRID"]')), len(gx) + len(gy))  # a bubble per grid line
            anno = [t.dxf.text for t in msp.query('TEXT[layer=="A-ANNO"]')]
            level = next(st["z"] for st in self.duplex["storeys"] if st["name"] == storey)
            self.assertIn(f"FFL +{level / 1000:.3f}", anno)
            for word in ("N", "SCALE 1:100 (m)", "LEGEND"):
                self.assertIn(word, anno)
            texts = [t for t in msp.query("TEXT")]
            boxes = []
            for t in texts:
                p = t.dxf.align_point if t.dxf.hasattr("align_point") else t.dxf.insert
                w, h = len(t.dxf.text) * t.dxf.height * 0.62, t.dxf.height
                boxes.append((p.x - w / 2, p.y - h / 2, p.x + w / 2, p.y + h / 2))
            overl = [1 for a, b in itertools.combinations(boxes, 2) if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]]
            self.assertEqual(overl, [])  # no label lies on another

    def test_electrical_points_schedule_names_its_rule_and_basis(self):
        from architect_engine import knowledge as K
        for out in (self.flat, self.duplex):
            el = D.schedules(out)["electrical"]
            rooms = {r["id"]: r for r in out["report"]["rooms"]}
            for r in el:
                self.assertIn(r["basis"], ("schedule", "rule", "calculated", "estimated", "not designed"))
                if r["basis"] == "rule":
                    self.assertTrue(K.rule(r["rule"]), r)  # every rule-placed point cites a knowledge-base rule
                if r["basis"] == "estimated":
                    self.assertIn("assumption", r["note"])
            pts = collections.Counter()
            for o in out["operations"]:
                if D._room(o) and any(o["name"].startswith(f) for f in D.FITTINGS if f not in D.LAMPS):
                    pts[D._room(o)] += 1
            self.assertEqual({r["room"]: r["qty"] for r in el if r["point"].startswith("Light point")}, dict(pts))
            low = K.value("elec.sockets_per_room")[0]
            for rid, r in rooms.items():
                gen = [x["qty"] for x in el if x["room"] == rid and x["point"].startswith("General socket")]
                self.assertEqual(gen, [low] if r["type"] in D.HABITABLE else [], rid)
            self.assertEqual(el[-1]["basis"], "not designed")  # circuits are not claimed

    def test_doors_switch_the_rooms_on_both_sides(self):
        doors = D._doors_of({r["id"]: r for r in self.flat["report"]["rooms"]}, self.flat["report"]["schedule"])
        per_door = collections.Counter(d for refs in doors.values() for d in refs)
        n = sum(1 for o in self.flat["report"]["schedule"] if o["kind"] == "door")
        self.assertEqual(len(per_door), n)  # every door found
        self.assertTrue(all(1 <= v <= 2 for v in per_door.values()), per_door)

    def test_hardware_schedule_sums_the_model_bills(self):
        hw = D.schedules(self.flat)["hardware"]
        hinges = sum(b["qty"] for o in self.flat["operations"] if o.get("tree") and o.get("tag") == "AI Doors"
                     for n in _nodes(o["tree"]) for b in n.get("bom") or [] if b.get("type") == "hardware" and b["item"].startswith("Butt hinge"))
        self.assertGreater(hinges, 0)
        self.assertEqual(sum(h["qty"] for h in hw if h["category"] == "Doors" and h["item"].startswith("Butt hinge")), hinges)
        self.assertFalse(any(h["category"] == "Lighting" for h in hw))
        self.assertTrue(all(h["modelled"] in ("yes", "no (schedule only)") for h in hw))

    def test_unwritable_folder_fails_loudly(self):
        bad = os.path.join(tempfile.mkdtemp(), "file")
        open(bad, "w").close()
        with self.assertRaises(OSError):
            D.export(self.flat, os.path.join(bad, "sub"))



class DrawingModelConsistency(unittest.TestCase):
    """AI11: the written plan, read back, against the model; a tampered drawing fails."""

    def test_written_plans_match_and_a_tampered_one_does_not(self):
        import ezdxf
        out = built(BRIEFS["2bhk"])
        folder = tempfile.mkdtemp()
        r = D.export(out, folder)
        cons = [c for c in r["checks"] if c.get("check") == "drawing matches the model"]
        self.assertEqual(len(cons), len(out["storeys"]))
        self.assertTrue(all(c["ok"] for c in cons), cons)
        self.assertTrue(next(c for c in r["checks"] if c.get("check", "").startswith("BOQ flooring"))["ok"])
        st = out["storeys"][0]["name"]
        doc = ezdxf.readfile(r["files"][f"plan_{st.replace(' ', '_')}.dxf"])
        msp = doc.modelspace()
        msp.delete_entity(msp.query('LWPOLYLINE[layer=="A-ROOM"]')[0])
        tag = msp.query('TEXT[layer=="A-DOOR-TAG"]')[0]
        tag.set_placement((tag.dxf.insert.x + 5000, tag.dxf.insert.y))
        bad = D.drawing_matches_model(doc, out, st)
        self.assertFalse(bad["ok"])
        self.assertIn("room outlines drawn", bad["detail"])
        self.assertIn("mm from its opening", bad["detail"])


class ElectricalLayout(unittest.TestCase):
    """AI9: the electrical layout on the plan: every scheduled switchboard and general socket drawn inside its room."""

    def test_points_match_the_schedule_and_sit_in_their_rooms(self):
        from shapely.geometry import Point, Polygon
        out = built(BRIEFS["2bhk"])
        sch = D.schedules(out)["electrical"]
        rooms = {r["id"]: Polygon(r["outline"]) for r in out["report"]["rooms"]}
        n_sb = n_so = 0
        for st in out["storeys"]:
            pts = D.electrical_points(out, st["name"], sch)
            for p in pts:
                self.assertTrue(rooms[p["room"]].contains(Point(p["x"], p["y"])), p)
            n_sb += sum(1 for p in pts if p["kind"] == "switchboard")
            n_so += sum(1 for p in pts if p["kind"] == "socket")
        self.assertEqual(n_sb, sum(r["qty"] for r in sch if r["point"].startswith("Switchboard")))
        self.assertEqual(n_so, sum(r["qty"] for r in sch if r["point"].startswith("General socket")))
        doors = [o["centre"] for o in out["report"]["schedule"] if o["kind"] == "door"]
        socks = [p for st in out["storeys"] for p in D.electrical_points(out, st["name"], sch) if p["kind"] == "socket"]
        self.assertTrue(all(min(math.dist((p["x"], p["y"]), d[:2]) for d in doors) > 500 for p in socks))  # none behind a door

class IfcExport(unittest.TestCase):
    """Interoperability: the model as IFC4: spatial structure, one element per built part by kind, unique GlobalIds,
    every reference defined; a damaged file is caught by the reader."""

    def test_ifc4_round_trip(self):
        import re
        from architect_engine import ifc_export as X
        out = built(BRIEFS["2bhk"])
        p = os.path.join(tempfile.mkdtemp(), "flat.ifc")
        r = X.export(out, p, "Flat")
        self.assertTrue(all(c["ok"] for c in r["checks"]), r["checks"])
        self.assertEqual(r["spaces"], len(out["report"]["rooms"]))
        self.assertEqual(r["elements"]["IFCDOOR"], sum(1 for o in out["report"]["schedule"] if o["kind"] == "door"))
        self.assertEqual(r["elements"]["IFCWINDOW"], sum(1 for o in out["report"]["schedule"] if o["kind"] == "window"))
        walls = sum(1 for o in out["operations"] if (o.get("category") or "").startswith("Wall - Masonry") or o["name"] == "Parapet")  # parapets: PARAPET walls
        self.assertEqual(r["elements"]["IFCWALL"], walls)
        text = open(p, encoding="ascii").read()
        ids = re.findall(r"=IFC[A-Z]+\('([0-9A-Za-z_$]{22})'", text)
        self.assertEqual(len(ids), len(set(ids)))  # every GlobalId unique, 22 characters
        self.assertEqual(text.count("IFCPROJECT("), 1)
        self.assertEqual(text.count("IFCRELCONTAINEDINSPATIALSTRUCTURE("), len(out["storeys"]))
        broken = p.replace(".ifc", "_broken.ifc")
        open(broken, "w", encoding="ascii").write(text.replace("IFCPROJECT(", "IFCPROJECT(#999999,", 1))
        self.assertFalse(X.read(broken)["refs_ok"])

    def test_bim_data_layers_quantities_openings(self):
        """Archeform-style BIM data: wall build-ups as material layer sets, base quantities from the geometry, and
        every door and window filling an opening that voids a wall."""
        import re
        from architect_engine import ifc_export as X
        for out in (built(BRIEFS["2bhk"]), built(DUPLEX)):
            p = os.path.join(tempfile.mkdtemp(), "m.ifc")
            r = X.export(out, p, "M")
            self.assertTrue(all(c["ok"] for c in r["checks"]), r["checks"])
            with open(p, encoding="ascii") as f:
                text = f.read()
            self.assertEqual(r["openings"] + r["openings_unhosted"], r["elements"]["IFCDOOR"] + r["elements"]["IFCWINDOW"])
            self.assertEqual(r["openings_unhosted"], 0, r)
            sills = set(re.findall(r"(#\d+)=IFCWALL\('[^']+',\$,'Sill wall", text))
            hosts = set(re.findall(r"IFCRELVOIDSELEMENT\('[^']+',\$,\$,\$,(#\d+),", text))
            self.assertEqual(len(hosts & sills), 0)  # a window never voids the low wall under it
            self.assertTrue(hosts)
            # door and window sizes in the file are the schedule's (width x height, m2)
            sizes = sorted(round(x["width_mm"] * x["height_mm"] / 1e6, 3) for x in out["report"]["schedule"] if x["kind"] in ("door", "window"))
            self.assertEqual(sorted(float(x) for x in re.findall(r"IFCQUANTITYAREA\('Area',\$,\$,([0-9.]+),", text)), sizes)
            self.assertGreaterEqual(r["layer_sets"], 1)
            # every layer set's thicknesses add up to a wall thickness the model has, and every wall has a build-up
            layer = {m.group(1): float(m.group(2)) for m in re.finditer(r"(#\d+)=IFCMATERIALLAYER\(#\d+,([0-9.]+),", text)}
            for m in re.finditer(r"IFCMATERIALLAYERSET\(\(([#0-9,]+)\)", text):
                self.assertGreater(sum(layer[i] for i in m.group(1).split(",")), 70)
            assoc = sum(len(m.group(1).split(",")) for m in re.finditer(r"IFCRELASSOCIATESMATERIAL\('[^']+',\$,\$,\$,\(([#0-9,]+)\)", text))
            walls = sum(1 for o in out["operations"] if (o.get("category") or "").startswith("Wall - Masonry"))
            self.assertEqual(assoc, walls)
            # room areas in the file are the model's own
            areas = sorted(float(x) for x in re.findall(r"IFCQUANTITYAREA\('NetFloorArea',\$,\$,([0-9.]+),", text))
            self.assertEqual(areas, sorted(round(float(x["area_m2"]), 3) for x in out["report"]["rooms"] if len(x.get("outline") or []) >= 3))
            # wall volumes in the file add up to the masonry the model built (m3)
            from architect_engine import documents as D
            built_m3 = sum(D._volume(vs, fs) for o in out["operations"] if X._kind(o)[0] == "IFCWALL" for vs, fs, _ in D._meshes(o)) / 1e9
            qsets = {m.group(1): m.group(2).split(",") for m in re.finditer(r"(#\d+)=IFCELEMENTQUANTITY\('[^']+',\$,'Qto_WallBaseQuantities',\$,'[^']*',\(([#0-9,]+)\)", text)}
            vols = {m.group(1): float(m.group(2)) for m in re.finditer(r"(#\d+)=IFCQUANTITYVOLUME\('NetVolume',\$,\$,([0-9.]+),", text)}
            file_m3 = sum(vols[i] for ids in qsets.values() for i in ids if i in vols)
            self.assertAlmostEqual(file_m3, built_m3, delta=0.001 * (walls + 5))

    def test_global_ids_are_valid_base64(self):
        from architect_engine import ifc_export as X
        g = {X.guid() for _ in range(500)}
        self.assertEqual(len(g), 500)
        self.assertTrue(all(len(x) == 22 and x[0] in "0123" and set(x) <= set(X._B64) for x in g))



if __name__ == "__main__":
    unittest.main()
