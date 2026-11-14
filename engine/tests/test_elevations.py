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
        for kind in ("gable", "hip"):
            for rect in ((0, 0, 12000, 9000), (0, 0, 8000, 12000)):
                roof = RF.plan(kind, rect, 25)
                for n, _ in PT.walk(RF.build(roof, 6000)):
                    for md in n["meshes"]:
                        e = collections.Counter((a, b) for f in md["f"] for a, b in zip(f, f[1:] + f[:1]))
                        self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()), (kind, rect, n["name"]))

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
        deep = [(0, 0), (16000, 0), (16000, 10000), (0, 10000)]  # 16 m deep: one way would be a 200 screed
        self.assertTrue(DR.two_way(deep))
        dd = DR.plan(deep)
        self.assertEqual({side for _, _, side in dd["outlets"]}, {"W", "E"})
        self.assertTrue(all(c["pass"] for c in dd["checks"]), dd["checks"])

    def test_a_two_way_screed_is_a_closed_solid_rising_to_the_middle(self):
        import collections
        from architect_engine import cad_house as C
        m = C._screed([(0, 0), (16000, 0), (16000, 4000), (8000, 4000), (8000, 10000), (0, 10000)], 0, 40, 0.01, True)
        e = collections.Counter((a, b) for f in m.f for a, b in zip(f, f[1:] + f[:1]))
        self.assertTrue(all(c == 1 and e[(b, a)] == 1 for (a, b), c in e.items()))
        self.assertAlmostEqual(max(v[2] for v in m.v), 120)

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

