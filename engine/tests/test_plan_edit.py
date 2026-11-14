"""AI4-1 to AI4-6: a drafted plan edited by instruction, plan options, balconies, bays, chamfers, duplex floors."""

import json
import os
import tempfile
import unittest

from architect_engine import layout_solver as S, plan_edit as E, programme
from architect_engine.rect_plan import Plan

from tests.test_layout_solver import BRIEFS, PREMIUM


def draft(brief=PREMIUM):
    d = tempfile.mkdtemp()
    S.from_brief(brief, d)
    return d, E.load(d)


def plan_of(bundle, k=0):
    return Plan.from_dict(bundle["floors"][k]["plan"])


def failing(p, entry="FOY"):
    return Plan.failing(p.checks(entry))  # the rules; advisory misses (rect_plan.ADVISORY) are reported apart


class Edits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder, cls.bundle = draft()

    def run_edit(self, text, **kw):
        return E.edit(self.bundle, text, **kw)

    def test_grow_a_room_moves_one_inner_wall_and_keeps_every_check(self):
        r = self.run_edit("make the kitchen bigger")
        self.assertEqual(len(r["applied"]), 1, r)
        before, after = plan_of(self.bundle), plan_of(r["bundle"])
        self.assertGreater(after.area("KIT"), before.area("KIT") + 2)
        self.assertLess(after.area("DIN"), before.area("DIN"))  # the space came from the neighbour across the wall
        self.assertEqual(failing(after), [])
        self.assertEqual(after.rect("LIV"), before.rect("LIV"))  # unrelated rooms untouched

    def test_a_named_wall_moves_by_the_stated_distance_or_is_refused_with_the_reason(self):
        r = self.run_edit("increase the bedroom 2 width by 300")
        self.assertEqual(len(r["applied"]), 1, r)
        p0, p1 = plan_of(self.bundle), plan_of(r["bundle"])
        d0, d1 = p0.rect("BR2"), p1.rect("BR2")
        self.assertEqual((d1[3] - d1[1]) - (d0[3] - d0[1]), 300)
        r = self.run_edit("move the wall between the kitchen and the dining 300 mm north")
        self.assertEqual(r["applied"], [])
        self.assertIn("leaves sweep", r["refused"][0]["why"])  # it would make two door leaves clash: refused, plan unchanged

    def test_outer_walls_are_the_footprint_and_are_not_moved(self):
        r = E.edit(self.bundle, "make the living room deeper to the south")
        self.assertEqual(plan_of(r["bundle"]).rect("LIV")[1], 0)

    def test_furniture_moves_rotates_and_respects_doors(self):
        r = self.run_edit("rotate the dining table by 90 degrees")
        self.assertEqual(len(r["applied"]), 1, r)
        t0 = next(f for f in plan_of(self.bundle).furniture if f[0] == "dining table")
        t1 = next(f for f in plan_of(r["bundle"]).furniture if f[0] == "dining table")
        self.assertEqual((t1[5] - t0[5]) % 360, 90)
        r = self.run_edit("move the bed in the master bedroom to the opposite wall")
        self.assertEqual(r["applied"], [])  # the bed would block the bedroom door: refused, with the check named
        self.assertIn("600 mm clear", r["refused"][0]["why"])

    def test_ambiguous_pieces_and_rooms_become_questions(self):
        r = self.run_edit("move the sofa beside the window")
        self.assertEqual(r["applied"], [])
        self.assertTrue(r["questions"] and "Which sofa" in r["questions"][0])
        r = self.run_edit("move the sofa beside the window", selected="LIV")  # the selected room answers it
        self.assertEqual(len(r["applied"]), 1, r)

    def test_doors_shift_along_their_wall_only(self):
        r = self.run_edit("shift the master bath door 200 mm east")
        self.assertEqual(len(r["applied"]) + len(r["refused"]), 1)
        r = self.run_edit("shift the master bath door 200 mm south")
        self.assertEqual(r["applied"], [])
        self.assertIn("moves east or west", r["refused"][0]["why"])

    def test_balcony_bay_chamfer_and_open_plan(self):
        r = self.run_edit("add a balcony to the living room; add a curved bay to the master bedroom; open the dining and the kitchen")
        self.assertEqual(len(r["applied"]), 3, r)
        p = plan_of(r["bundle"])
        self.assertEqual(len(p.balconies), 1)
        self.assertTrue(any(w[0] == "LIV" and w[4] == 0 for w in p.windows))  # a glazed door onto the balcony
        self.assertEqual(p.bays[0][5], "curved")
        self.assertGreater(p.area("BRM"), plan_of(self.bundle).area("BRM"))
        self.assertTrue(any({q[0], q[1]} == {"DIN", "KIT"} for q in p.passages))
        self.assertEqual(failing(p), [])
        segs = p.walls()
        self.assertTrue(any(s[0] != s[2] and s[1] != s[3] for s in segs))  # angled facets
        f, b = tempfile.mkdtemp(), r["bundle"]
        paths = E.save(b, f)
        self.assertTrue(os.path.isfile(paths["dump_path"]))
        with open(paths["profile_path"], encoding="utf-8") as fh:
            self.assertIn("balconies", json.load(fh))

    def test_chamfer_trims_windows_clear_of_the_cut(self):
        _, b = draft(BRIEFS["1bhk"])
        r = E.edit(b, "chamfer the south-west corner of the bedroom")
        self.assertEqual(len(r["applied"]), 1, r)
        p = plan_of(r["bundle"])
        self.assertEqual(p.chamfers[0][1], "SW")
        self.assertTrue(all(w[1] - w[3] / 2 >= 900 + 300 - 1 for w in p.windows if w[0] == "BRM" and w[2] == 0))

    def test_unsupported_requests_say_why(self):
        r = self.run_edit("replace the kitchen with an L-shaped kitchen")
        self.assertIn("counters", r["refused"][0]["why"])
        r = self.run_edit("make the gym a guest bedroom")
        self.assertIn("no gym", r["refused"][0]["why"])

    def test_facing_turns_the_whole_plan_and_rechecks(self):
        r = self.run_edit("face the plan east")
        self.assertEqual(len(r["applied"]), 1, r)
        p0, p1 = plan_of(self.bundle), plan_of(r["bundle"])
        self.assertEqual((p1.W, p1.D), (p0.D, p0.W))
        self.assertEqual(p1.rect("LIV")[2], p1.W)  # the living room now on the east facade
        self.assertEqual(failing(p1), [])

    def test_versions_and_the_same_in_another_room(self):
        r = E.run(self.folder, "add a bay window to bedroom 2", out_dir=tempfile.mkdtemp())
        self.assertEqual(r["version"], 2)
        self.assertTrue(r["before_svg_text"].startswith("<svg") and r["compare"])
        b2 = E.load(r["folder"])
        r2 = E.edit(b2, "the same in bedroom 3", history=b2["log"])
        self.assertEqual(len(r2["applied"]), 1, r2)
        self.assertTrue(any(b[0] == "BR3" for b in plan_of(r2["bundle"]).bays))

    def test_round_trip_and_turns(self):
        p = plan_of(self.bundle)
        self.assertEqual(Plan.from_dict(p.to_dict()).to_dict(), p.to_dict())
        q = p.transformed(90).transformed(270)
        self.assertEqual(q.rooms, p.rooms)
        self.assertEqual(p.mirrored().mirrored().rooms, p.rooms)


class Options(unittest.TestCase):
    def test_every_option_and_facing_passes_its_checks(self):
        for name in ("2bhk", "3bhk premium", "4bhk"):
            for facing in "SENW":
                with self.subTest(name=name, facing=facing):
                    opts = S.options(programme.from_brief(BRIEFS[name]), facing)
                    self.assertEqual([o["key"] for o in opts if o["assess"]["failing"]], [])
                    self.assertGreaterEqual(len(opts), 3)
                    self.assertTrue(all(o["assess"]["pros"] for o in opts))

    def test_from_brief_saves_every_option_editable(self):
        d = tempfile.mkdtemp()
        r = S.from_brief(dict(BRIEFS["2bhk"], facing="E"), d)
        self.assertEqual(r["facing"], "E")
        for o in r["options"]:
            self.assertTrue(os.path.isfile(os.path.join(o["folder"], "plan.json")))
            self.assertTrue(o["svg_text"].startswith("<svg"))


class Floors(unittest.TestCase):
    def test_a_duplex_stacks_walls_wet_rooms_and_the_stair(self):
        b = {"bhk": 4, "carpet_sqft": 4200, "floors": 2, "rooms": [], "must_have": ["lift", "pooja"], "avoid": [], "unclear": []}
        r = S.solve(programme.from_brief(b))
        self.assertEqual(Plan.failing(r["checks"]), [])  # the rules; advisory misses (rect_plan.ADVISORY) are reported apart
        g, up = r["plan"], r["upper"][0]["plan"]
        self.assertEqual(up.rect("STR"), g.rect("STR"))  # the stair in the same place on both floors
        self.assertEqual(up.rect("LFT"), g.rect("LFT"))
        for rid in up.rooms:
            if up.kind(rid) == "bathroom":
                self.assertEqual(g.kind(rid), "bathroom")  # wet over wet
        self.assertIsNotNone(r["upper"][0]["terrace"])
        self.assertEqual(sum(1 for v in up.rooms.values() if v[1] == "bedroom"), 2)

    def test_duplex_options_turned_and_mirrored_place_floors_over_each_other(self):
        b = {"bhk": 3, "carpet_sqft": 2600, "floors": 2, "rooms": [], "must_have": [], "avoid": [], "unclear": []}
        for facing in "SE":
            for o in S.options(programme.from_brief(b), facing):
                with self.subTest(facing=facing, option=o["key"]):
                    self.assertEqual(o["assess"]["failing"], [])
                    g, u = o["floors"][0], o["floors"][1]
                    ox, oy = u["origin"]
                    gs, us = g["plan"].rect("STR"), u["plan"].rect("STR")
                    self.assertEqual((us[0] + ox, us[1] + oy, us[2] + ox, us[3] + oy), gs)  # stair over stair


if __name__ == "__main__":
    unittest.main()
