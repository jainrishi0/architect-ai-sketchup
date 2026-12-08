"""Roadmap: exterior elevations and a section from the planner's plans; CI-001 phase 3 explained scores."""

import unittest

from architect_engine import elevations as EL
from architect_engine import plan_quality as Q
from architect_engine import planner as N
from architect_engine import programme as P

from tests.test_layout_solver import BRIEFS


class Elevations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests.test_project import DUPLEX
        rep, p = N.alternatives(P.from_brief(DUPLEX))[0]
        cls.floors = [p, rep["upper"]]
        cls.svg = EL.building_sheet(cls.floors, "Duplex")

    def test_four_elevations_a_section_and_levels_for_each_floor(self):
        for word in ("SOUTH (FRONT) ELEVATION", "NORTH (REAR) ELEVATION", "EAST ELEVATION", "WEST ELEVATION", "SECTION A-A",
                     "FFL +0.450", "FFL +3.450", "TOS +6.450"):
            self.assertIn(word, self.svg)

    def test_every_facade_window_is_drawn(self):
        p = self.floors[0]
        on_facade = [w for f in self.floors for w in f.windows if EL._side_of(f, w[1], w[2])]
        self.assertGreaterEqual(self.svg.count('fill="#cfdbe1"'), len(on_facade))

    def test_every_down_pipe_is_drawn_on_its_facade(self):
        from architect_engine import drainage as DR
        from architect_engine import roofs as RF
        p = self.floors[0]
        dr = DR.plan([(0, 0), (p.W, 0), (p.W, p.D), (0, p.D)])
        self.assertEqual(self.svg.count('fill="#f4f4f2"'), 2 * dr["pipes"])  # a pipe and its shoe each
        roof = RF.plan("hip", (0, 0, p.W, p.D), 30)
        hip = EL.building_sheet(self.floors, "Duplex", roof=roof)
        self.assertEqual(hip.count('fill="#f4f4f2"'), 2 * DR.plan(None, roof)["pipes"])


class PdfExport(unittest.TestCase):
    def test_the_sheets_print_to_one_a3_landscape_pdf_page_each(self):
        import re
        import tempfile
        from architect_engine import pdf_export as X
        try:
            X._browser()
        except X.ExportError:
            self.skipTest("no Chrome or Edge on this machine")
        from tests.test_project import DUPLEX
        rep, p = N.alternatives(P.from_brief(DUPLEX))[0]
        out = tempfile.mkdtemp() + "/drawings.pdf"
        r = X.export([EL.building_sheet([p, rep["upper"]], "Duplex"), "<svg xmlns='http://www.w3.org/2000/svg' width='100' height='50'/>"], out)
        self.assertEqual(r["pages"], 2)
        box = re.search(rb"MediaBox \[0 0 ([0-9.]+) ([0-9.]+)\]", open(out, "rb").read())
        self.assertGreater(float(box.group(1)), float(box.group(2)))  # landscape


class Scores(unittest.TestCase):
    def test_each_score_rests_on_stated_facts(self):
        _, p = N.alternatives(P.from_brief(BRIEFS["2bhk"]))[0]
        s = Q.scores(p)
        for k in ("adjacency", "privacy", "daylight", "structure"):
            self.assertTrue(s[k]["facts"], k)
            self.assertTrue(0 <= s[k]["score"] <= 10, k)
        self.assertTrue(any("glazing" in f for f in s["daylight"]["facts"]))



class SpiralStair(unittest.TestCase):
    def test_a_spiral_in_a_2_2_m_stair_room_meets_every_stair_rule(self):
        from architect_engine import stairs as ST
        lay = ST.plan("spiral", (0, 0, 2200, 2200), 3150)
        tree, info = ST.build(lay, 50, 3150)
        self.assertTrue(all(info["checks"].values()), info["rules"])
        self.assertEqual(info["risers"], 17)
        self.assertLess(info["sweep_deg"], 360)  # one turn: the stair never passes under itself
        self.assertEqual(sum(1 for k in tree["children"] if k["name"].startswith("Tread")), 16)

    def test_a_room_too_small_is_refused_with_the_size_it_needs(self):
        from architect_engine import stairs as ST
        with self.assertRaisesRegex(ValueError, "1500 mm across"):
            ST.plan("spiral", (0, 0, 1200, 1200), 3150)

    def test_the_owner_can_ask_for_one_in_words(self):
        from architect_engine import plan_edit as E
        _, p = N.alternatives(P.from_brief(BRIEFS["1bhk"]))[0]
        self.assertEqual(E.parse(p, "make the staircase a spiral"), {"op": "stair", "type": "spiral"})

    def test_the_plan_sheet_draws_the_stair_type_that_is_built(self):
        """Before: every stair room was drawn as a U dogleg on the plan sheet, even after "make it a spiral"."""
        from architect_engine import plan_edit as E
        from architect_engine import stairs as ST
        from tests.test_project import DUPLEX
        rep, p = N.alternatives(P.from_brief(DUPLEX))[0]
        r = next(k for k in p.rooms if p.kind(k) == "stair")
        self.assertNotIn("stair-", E.svg([p]))  # no type given: the U dogleg, as before
        for kind in ("spiral", "L"):
            sheet = E.svg([p], stair={"type": kind})
            self.assertIn(f'class="stair-{kind}"', sheet)
            lay = ST.plan(kind, p.inner_box(r), (p.ceiling or 3000) + 150)
            g = sheet.split(f'class="stair-{kind}"')[1].split("</g>")[0]
            edges = lay["risers"] if kind == "spiral" else sum(f["n"] for f in lay["flights"])
            self.assertGreaterEqual(g.count("<line"), edges, kind)  # every riser edge drawn
            self.assertIn(">UP<", g)
            if kind == "spiral":
                self.assertGreaterEqual(g.count("<circle"), 3)  # outer edge, the column, the walk line's start dot
        too_small = E.svg([p], stair={"type": "straight"})  # a straight flight does not fit 3.6 m: the dogleg is drawn
        self.assertNotIn('class="stair-straight"', too_small)


class SlopedRoof(unittest.TestCase):
    def test_closed_outward_meshes_for_gable_and_hip_on_long_and_deep_plans(self):
        import collections
        from architect_engine import roofs as RF
        from architect_engine.furniture import parts as PT
        for kind in ("gable", "hip", "shed", "barrel"):
            for rect in ((0, 0, 12000, 9000), (0, 0, 8000, 12000)):
                roof = RF.plan(kind, rect, 18 if kind == "barrel" else 25)
                for n, _ in PT.walk(RF.build(roof, 6000)):
                    for md in n["meshes"]:
                        e = collections.Counter((a, b) for f in md["f"] for a, b in zip(f, f[1:] + f[:1]))
                        self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()), (kind, rect, n["name"]))

    def test_a_shed_roof_is_one_slope_with_one_gutter_and_exports_as_an_ifc_roof(self):
        import json
        import math
        import os
        import tempfile
        from architect_engine import cad_house as C
        from architect_engine import ifc_export as X
        from architect_engine import layout_solver as S
        from architect_engine import plan_edit as E
        from architect_engine import roofs as RF
        from tests.test_project import DUPLEX
        rf = RF.plan("shed", (0, 0, 12000, 9000), 25, 600)
        self.assertEqual(rf["rise"], round((9000 + 1200) * math.tan(math.radians(25))))  # low eave to high eave
        self.assertEqual(RF.outline(rf, "E"), [(-600, 0), (9600, 0), (9600, rf["rise"])])   # the end: high on the north
        self.assertEqual(RF.outline(rf, "W"), [(-600, 0), (9600, 0), (-600, rf["rise"])])
        d = tempfile.mkdtemp()
        S.from_brief(DUPLEX, d)
        b = E.load(d)
        _, p = N.alternatives(P.from_brief(BRIEFS["1bhk"]))[0]
        self.assertEqual(E.parse(p, "give it a shed roof at 25 degrees"), {"op": "roof", "type": "shed", "pitch": 25})
        self.assertEqual(E.parse(p, "a lean-to roof"), {"op": "roof", "type": "shed", "pitch": None})
        b["roof"] = {"type": "shed", "pitch": 25, "overhang": 600}
        paths = E.save(b, tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        names = [o["name"] for o in out["operations"]]
        self.assertIn("Shed roof", names)
        self.assertNotIn("Parapet", names)
        from architect_engine import drainage as DR
        self.assertEqual(len(DR.plan(None, rf)["gutters"]), 1)  # one gutter, on the low eave
        self.assertEqual(len(DR.plan(None, RF.plan("gable", (0, 0, 12000, 9000), 25))["gutters"]), 2)
        self.assertTrue(all(c["pass"] for c in out["report"]["drainage"]["checks"]), out["report"]["drainage"])
        r = X.export(out, os.path.join(tempfile.mkdtemp(), "shed.ifc"), "Shed")
        self.assertTrue(all(c["ok"] for c in r["checks"]), r["checks"])
        self.assertEqual(r["elements"].get("IFCROOF"), 1)
        with open(r["path"], encoding="ascii") as f:
            self.assertIn(".SHED_ROOF.", f.read())

    def test_a_built_house_carries_the_roof_instead_of_a_parapet(self):
        import json
        import tempfile
        from architect_engine import cad_house as C
        from architect_engine import layout_solver as S
        from architect_engine import plan_edit as E
        from tests.test_project import DUPLEX
        d = tempfile.mkdtemp()
        S.from_brief(DUPLEX, d)
        b = E.load(d)
        b["roof"] = {"type": "gable", "pitch": 25, "overhang": 600}
        paths = E.save(b, tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        names = [o["name"] for o in out["operations"]]
        self.assertIn("Gable roof", names)
        self.assertNotIn("Parapet", names)
        self.assertTrue(all(c["pass"] for c in out["report"]["roof"]["checks"]))
        self.assertIn("Roof drainage", names)  # eaves gutters to down pipes
        self.assertIn("gutters", out["report"]["drainage"]["kind"])
        self.assertTrue(all(c["pass"] for c in out["report"]["drainage"]["checks"]))

    def test_the_owner_asks_in_words_and_a_flat_pitch_is_refused(self):
        from architect_engine import plan_edit as E
        _, p = N.alternatives(P.from_brief(BRIEFS["1bhk"]))[0]
        self.assertEqual(E.parse(p, "give it a hip roof at 30 degrees"), {"op": "roof", "type": "hip", "pitch": 30})
        with self.assertRaisesRegex(E.Refuse, "22-45"):
            E.op_roof({}, "gable", 15, p)

    def test_a_curved_roof_is_a_barrel_shell_sized_by_its_rise(self):
        from architect_engine import drainage as DR
        from architect_engine import plan_edit as E
        from architect_engine import roofs as RF
        _, p = N.alternatives(P.from_brief(BRIEFS["1bhk"]))[0]
        self.assertEqual(E.parse(p, "make it a curved roof"), {"op": "roof", "type": "barrel", "pitch": None})
        self.assertEqual(E.parse(p, "a barrel vault roof rising 20%"), {"op": "roof", "type": "barrel", "pitch": 20})
        b = {}
        self.assertIn("crown", E.op_roof(b, "barrel", None, p))
        self.assertEqual(b["roof"]["type"], "barrel")
        self.assertEqual(E.parse(p, "give the house a barrel vault")["type"], "barrel")
        with self.assertRaisesRegex(E.Refuse, "not by degrees"):
            E.parse(p, "a barrel roof at 20 degrees")
        with self.assertRaisesRegex(E.Refuse, "1/8 to 1/5"):
            E.op_roof({}, "barrel", 30, p)
        with self.assertRaises(ValueError):
            RF.plan("barrel", (0, 0, 12000, 9000), 0)
        roof = RF.plan("barrel", (0, 0, 12000, 9000), 18)
        self.assertEqual(roof["rise"], round(9000 * 0.18))  # springing at the wall lines
        self.assertEqual(len(DR.plan(None, roof)["gutters"]), 2)  # gutters on the two springing eaves
        end = RF.outline(roof, "E")
        self.assertAlmostEqual(max(h for _, h in end), roof["rise"], delta=1)  # the crown at the middle of the end face


class ConstructionDetails(unittest.TestCase):
    def test_the_details_carry_the_models_own_dimensions(self):
        from architect_engine import cad_house as C
        from architect_engine import details as DT
        from architect_engine import rect_plan as RP
        from architect_engine import stairs as ST
        self.assertEqual((DT.EXT, DT.INT, DT.PLASTER_EXT, DT.PLASTER_IN), (RP.EXT, RP.INT, C.PLASTER_EXT, C.PLASTER_IN))
        self.assertEqual((DT.TREAD, DT.NOSING, DT.WAIST), (ST.TREAD, ST.NOSING, ST.WAIST))
        svg = "".join(DT.detail_sheets("Test"))
        for word in ("EXTERNAL WALL SECTION", "FLOOR AND SKIRTING", "BATHROOM FLOOR (TYPICAL)", "STAIR TREAD AND HANDRAIL",
                     "230 mm brick wall", "RCC chajja 600 out", "Parapet 115 brick, 1000 high", "typical"):
            self.assertIn(word, svg)
        self.assertNotIn("EAVES", svg)  # a flat roof has a parapet, not eaves
        self.assertNotIn("INTERMEDIATE FLOOR", svg)
        two = "".join(DT.detail_sheets("Test", floors=2))
        self.assertIn("INTERMEDIATE FLOOR AT THE WALL", two)
        self.assertIn("RCC floor beam 230 x 450", two)

    def test_a_sloped_roof_adds_its_eaves_detail(self):
        from architect_engine import details as DT
        from architect_engine import roofs as RF
        svg = "".join(DT.detail_sheets("Test", roof=RF.plan("gable", (0, 0, 10000, 9000), 30, 750)))
        self.assertIn("EAVES (SLOPED ROOF)", svg)
        self.assertIn("30 deg pitch, 750 eaves", svg)


if __name__ == "__main__":
    unittest.main()


class RoofDrainage(unittest.TestCase):
    def test_a_flat_terrace_drains_at_its_low_edge_by_area(self):
        from architect_engine import drainage as DR
        dr = DR.plan([(0, 0), (10000, 0), (10000, 12000), (0, 12000)])  # 120 m2, 10 m deep: one way
        self.assertEqual(dr["pipes"], 3)
        self.assertTrue(all(x == 0 and side == "W" for x, y, side in dr["outlets"]))  # the screed falls to the lowest x
        self.assertEqual(sorted(round(y) for _, y, _ in dr["outlets"]), [2000, 6000, 10000])
        self.assertTrue(all(c["pass"] for c in dr["checks"]))
        self.assertFalse(dr["gutters"])
        wide = [(0, 0), (16000, 0), (16000, 10000), (0, 10000)]  # falls across its 10 m side, one way
        self.assertEqual(DR.axis(wide), "y")
        self.assertEqual({side for _, _, side in DR.plan(wide)["outlets"]}, {"N"})  # to the rear, not the prime facade
        self.assertTrue(all(y == 10000 for _, y, _ in DR.plan(wide)["outlets"]))
        deep = [(0, 0), (16000, 0), (16000, 13000), (0, 13000)]  # 13 m even across: one way would be a 170 screed
        self.assertTrue(DR.two_way(deep))
        dd = DR.plan(deep)
        self.assertEqual({side for _, _, side in dd["outlets"]}, {"S", "N"})
        self.assertTrue(all(c["pass"] for c in dd["checks"]), dd["checks"])
        small = DR.plan([(0, 0), (5000, 0), (5000, 6000), (0, 6000)])  # 30 m2: still two outlets
        self.assertEqual(small["pipes"], 2)

    def test_an_l_shaped_terrace_drains_at_every_low_edge(self):
        from architect_engine import drainage as DR
        L = [(0, 0), (6000, 0), (6000, 4000), (10000, 4000), (10000, 12000), (0, 12000)]  # the notch faces west at x 6000
        dr = DR.plan(L)
        self.assertEqual(DR.axis(L), "x")
        xs = {x for x, _, side in dr["outlets"]}
        self.assertEqual(xs, {0})  # the notch at x 6000 faces east (+x): water runs away from it
        U = [(0, 0), (10000, 0), (10000, 12000), (0, 12000), (0, 8000), (4000, 8000), (4000, 4000), (0, 4000)]  # a west notch
        du = DR.plan(U)
        self.assertEqual({round(x) for x, _, _ in du["outlets"]}, {0, 4000})  # the notch's back wall gets its own outlet
        self.assertTrue(all(4000 <= y <= 8000 for x, y, _ in du["outlets"] if x == 4000))
        # a chajja over the notch's outlet: the pipe slides along its own wall (4000..8000), never past its end
        cl = DR.clear(DR.plan(U), [[(3000, 5500), (4000, 5500), (4000, 6500), (3000, 6500)]], U)
        notch = [y for x, y, _ in cl["outlets"] if x == 4000]
        self.assertTrue(notch and all(4300 <= y <= 7700 and not 5400 < y < 6600 for y in notch), notch)
        self.assertEqual(cl["blocked"], 0)

    def test_a_two_way_screed_is_a_closed_solid_rising_to_the_middle(self):
        import collections
        from architect_engine import cad_house as C
        for ax in ("x", "y"):
            m = C._screed([(0, 0), (16000, 0), (16000, 4000), (8000, 4000), (8000, 16000), (0, 16000)], 0, 40, 0.01, True, ax)
            e = collections.Counter((a, b) for f in m.f for a, b in zip(f, f[1:] + f[:1]))
            self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()), ax)
            self.assertAlmostEqual(max(v[2] for v in m.v), 120)
            def det(a, b, c):
                return (a[0] * (b[1] * c[2] - c[1] * b[2]) - a[1] * (b[0] * c[2] - c[0] * b[2]) + a[2] * (b[0] * c[1] - c[0] * b[1])) / 6
            vol = sum(det(m.v[f[0]], m.v[f[k]], m.v[f[k + 1]]) for f in m.f for k in range(1, len(f) - 1))
            self.assertGreater(vol, 0, ax)  # faces point outward after the mirror

    def test_a_sloped_roof_gets_gutters_and_pipes_and_every_mesh_is_closed(self):
        import collections
        from architect_engine import drainage as DR
        from architect_engine import roofs as RF
        from architect_engine.furniture import parts as PT
        for kind, sides in (("gable", 2), ("hip", 4)):
            dr = DR.plan(None, RF.plan(kind, (0, 0, 12000, 9000), 25))
            self.assertEqual(len(dr["gutters"]), sides)
            self.assertGreaterEqual(dr["pipes"], sides)
            self.assertTrue(all(c["pass"] for c in dr["checks"]), dr["checks"])
            tree = DR.build(dr, 6000, -450)
            self.assertEqual(tree["bom"][0]["qty"], dr["pipes"])
            for n, _ in PT.walk(tree):
                for md in n["meshes"]:
                    e = collections.Counter((a, b) for f in md["f"] for a, b in zip(f, f[1:] + f[:1]))
                    self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()), (kind, n["name"]))



class Site(unittest.TestCase):
    def test_a_plot_gets_its_wall_gates_drive_and_steps(self):
        import collections
        from architect_engine import plot_site as SI
        from architect_engine.furniture import parts as PT
        self.assertEqual(SI.plot_from_brief({"plot_ft": [30, 80]}), [9144, 24384])
        st = SI.plan([9144, 24384], (0, 0, 7144, 16000), {"x": 3000, "y": 0, "w": 1000, "side": "S"})
        ok = {c["id"]: c["pass"] for c in st["checks"]}
        self.assertTrue(ok["site.inside"] and ok["site.steps"] and ok["site.gates"] and ok["site.walk_gate"] and ok["site.clear"])
        self.assertFalse(ok["site.parking"])  # a 3 m front setback is short of a 5 m car: said, not hidden
        self.assertEqual((st["steps"]["n"], st["steps"]["riser"]), (3, 150))
        landing = st["steps"]["parts"][0][0]
        self.assertEqual(landing[3] - landing[1], SI.LANDING)  # a full landing at the door, not a 300 tread
        walk = next(gt["span"] for gt in st["gates"] if gt["kind"] == "pedestrian")
        car = next(gt["span"] for gt in st["gates"] if gt["kind"] == "vehicle")
        self.assertTrue(walk[0] <= 3000 <= walk[1])  # the pedestrian gate in line with the door
        self.assertGreaterEqual(min(abs(car[0] - walk[1]), abs(walk[0] - car[1])), SI.PIER)  # a pier between the gates
        self.assertEqual(st["plot"], (-1000, -3000, 8144, 21384))
        names = []
        for n, _ in PT.walk(SI.build(st)):
            names.append(n["name"])
            for md in n["meshes"]:
                e = collections.Counter((a, b) for f in md["f"] for a, b in zip(f, f[1:] + f[:1]))
                self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()), n["name"])
        for part in ("Gate (vehicle)", "Gate (pedestrian)", "Driveway (pavers)", "Entry landing", "Entry step 2", "Lawn 1", "Pier 1"):
            self.assertIn(part, names)
        svg = SI.sheet(st, "Narrow house")
        for word in ("SITE PLAN", "ROAD", "FRONT 3000", "PEDESTRIAN GATE 1000", "VEHICLE GATE 3000", "2 STEPS + LANDING", "CHECK",
                     "GROUND COVERAGE", "5 m", "ENTRANCE"):
            self.assertIn(word, svg)

    def test_a_side_entrance_and_a_front_balcony(self):
        from architect_engine import plot_site as SI
        balcony = [(4500, -115), (7000, -115), (7000, -1615), (4500, -1615)]
        st = SI.plan([9144, 24384], (0, -115, 7400, 20185), {"x": 0, "y": 750, "w": 1000, "side": "W"}, avoid=[balcony], facing="E")
        ok = {c["id"]: c["pass"] for c in st["checks"]}
        self.assertIn("along the wall", st["steps"]["layout"])  # a 1 m side margin cannot take steps straight out
        self.assertFalse(ok["site.steps"])  # and the flight is narrower than 1.2 m: said
        self.assertTrue(ok["site.clear"] and ok["site.walk_gate"], st["checks"])  # the drive clear of the balcony
        wide = SI.plan([9144, 24384], (0, -115, 7400, 20185), {"x": 0, "y": 750, "w": 1000, "side": "W"},
                       avoid=[[(2700, -115), (5700, -115), (5700, -1615), (2700, -1615)]])
        self.assertFalse({c["id"]: c["pass"] for c in wide["checks"]}["site.clear"])  # no 3 m clear of it: said, not hidden
        self.assertTrue(all(q[0] < 0 for q, _ in st["steps"]["parts"]))  # the steps stand in the west margin
        self.assertIn("ENTRANCE", SI.sheet(st))

    def test_asked_for_in_words_and_a_small_plot_is_refused(self):
        from architect_engine import plan_edit as E
        _, p = N.alternatives(P.from_brief(BRIEFS["1bhk"]))[0]
        self.assertEqual(E.parse(p, "the plot is 40 x 60 ft"), {"op": "site", "plot_mm": [12192, 18288]})
        self.assertEqual(E.parse(p, "site 12.5 by 20 m"), {"op": "site", "plot_mm": [12500, 20000]})
        b = {}
        self.assertIn("boundary wall", E.op_site(b, [p.W + 4000, p.D + 8000], p))
        self.assertEqual(b["site"]["plot_mm"], [p.W + 4000, p.D + 8000])
        with self.assertRaisesRegex(E.Refuse, "needs at least"):
            E.op_site({}, [p.W + 2000, p.D + 4500], p)  # enough for the wall centres, not for the outer faces

    def test_a_built_house_on_its_plot_carries_the_site(self):
        import json
        import tempfile
        from architect_engine import cad_house as C
        from architect_engine import layout_solver as S
        from architect_engine import plan_edit as E
        from tests.test_project import DUPLEX
        d = tempfile.mkdtemp()
        S.from_brief(DUPLEX, d)
        b = E.load(d)
        p = E.Plan.from_dict(b["floors"][0]["plan"])
        E.op_site(b, [p.W + 3000, p.D + 7000], p)
        paths = E.save(b, tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        self.assertIn("Site", [o["name"] for o in out["operations"]])
        ok = {c["id"]: c["pass"] for c in out["report"]["site"]["checks"]}
        self.assertTrue(ok["site.inside"] and ok["site.gates"] and ok["site.clear"], out["report"]["site"]["checks"])
