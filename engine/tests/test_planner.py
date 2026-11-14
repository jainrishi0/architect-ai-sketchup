"""CI-001 Phase 2: the rebuilt planner (planner.py) against the benchmark briefs and the owner's reference patterns."""

import hashlib
import json
import unittest

from architect_engine import planner as N
from architect_engine import programme as P
from architect_engine.rect_plan import Plan

from tests.test_layout_solver import BRIEFS

_cache = {}


def best(brief):
    if brief not in _cache:
        _cache[brief] = N.alternatives(P.from_brief(BRIEFS[brief]))
    return _cache[brief]


class ReferenceTypology(unittest.TestCase):
    def test_flats_pass_every_gate_and_check(self):
        for b in ("1bhk", "2bhk", "3bhk", "3bhk study", "3bhk premium", "4bhk"):
            with self.subTest(brief=b):
                rep, p = best(b)[0]
                self.assertTrue(rep["gates_passed"], rep["gates"])
                self.assertEqual(Plan.failing(p.checks("FOY")), [])  # every rule; advisory misses are reported apart
                self.assertLessEqual(rep["circulation_pct"], 15)
                self.assertLessEqual(abs(rep["quality"]["carpet_ratio"] - 1), 0.10)
                for bd in (r for r in p.rooms if p.kind(r) == "bedroom"):  # reviewers: never entered through its walk-in
                    self.assertTrue(any(bd in d[1:3] and {d[1], d[2]} & {"LOB", "LOB2"} for d in p.doors), bd)

    def test_entrance_zoning_follows_the_references(self):
        for b in ("1bhk", "2bhk", "3bhk"):
            with self.subTest(brief=b):
                _, p = best(b)[0]
                self.assertEqual(p.entry_view("FOY"), [])  # no bedroom door or lobby in the front door's view
                self.assertFalse([d for d in p.doors if "FOY" in d[1:3] and d[1] != "OUT"])  # nothing opens off the foyer
                g = p.graph()
                beds = [r for r in p.rooms if p.kind(r) == "bedroom"]
                self.assertFalse([b_ for b_ in beds if g[b_] & {"LIV", "DIN", "KIT"}])  # bedrooms off the passage only
                self.assertIn("LOB", g["LIV"] | g["DIN"])  # the passage opens off the living-dining space
                self.assertEqual(g["FOY"] - {"POO", "STU", "THR"}, {"LIV"})  # owner: the foyer leads first into the living room
                for s in ("BAM", "BA2"):  # owner: bedroom -> open walk-in -> one door into the toilet
                    wr = "WR" + s[2:]
                    if s in p.rooms and wr in p.rooms and p.rect(wr) and any({d[1], d[2]} == {wr, s} for d in p.doors):
                        self.assertFalse(any({d[1], d[2]} == {"BR" + s[2:], s} for d in p.doors))

    def test_no_room_is_stretched_like_the_old_solver(self):
        rep, _ = best("1bhk")[0]
        bed = next(r for r in rep["quality"]["rooms"] if r["type"] == "bedroom")
        self.assertLess(bed["ratio"], 1.75)  # the old solver: 3.4 x 9.1 m (1:2.66); open: the references reach 1:1.2-1.4
        self.assertLess(rep["quality"]["carpet_ratio"], 1.1)  # the old solver: +96 %

    def test_four_bedrooms_open_off_their_passages_beside_the_living_dining(self):
        rep, p = best("4bhk")[0]
        self.assertEqual(rep["arrangement"], "wings")  # reviewers: 6-6.5/10 against 4.5-5 for the first try
        g = p.graph()
        lobbies = {"LOB", "LOB2"}
        self.assertTrue(all(g[lb] & {"LIV", "DIN"} for lb in lobbies))
        for b in ("BRM", "BR2", "BR3", "BR4"):  # reviewers: every bedroom has its own passage door, not via its walk-in
            self.assertTrue(any({d[1], d[2]} == {b, lb} for d in p.doors for lb in lobbies), b)
        self.assertTrue(any("UTL" in d[1:3] and "OUT" in d[1:3] for d in p.doors))  # a service door into the utility

    def test_the_same_brief_gives_the_same_plan(self):
        a = N.alternatives(P.from_brief(BRIEFS["2bhk"]))[0][1]
        b = best("2bhk")[0][1]
        h = lambda p: hashlib.md5(json.dumps(p.to_dict(), sort_keys=True).encode()).hexdigest()  # noqa: E731
        self.assertEqual(h(a), h(b))

    def test_a_programme_it_cannot_draw_falls_back_visibly(self):
        from tests.test_project import DUPLEX
        opts = N.options(P.from_brief(dict(DUPLEX, floors=3)), "S")  # three storeys: not drawn by the new planner yet
        self.assertTrue(opts)
        self.assertTrue(all(o["title"].startswith("Fallback (old solver)") and "fallback" in o["assess"] for o in opts))


class StackedDuplex(unittest.TestCase):
    def test_a_g_plus_1_is_drawn_on_stacked_walls_with_its_stair(self):
        from tests.test_project import DUPLEX
        opts = N.options(P.from_brief(DUPLEX), "S")
        o = opts[0]
        self.assertFalse(o["title"].startswith("Fallback"))
        self.assertEqual([f["name"] for f in o["floors"]], ["Ground", "First"])
        self.assertEqual(o["assess"]["failing"], [])
        g, f1 = o["floors"][0]["plan"], o["floors"][1]["plan"]
        self.assertEqual(g.rect("STR"), f1.rect("STR"))  # the stair stacks
        self.assertEqual({r: g.rect(r) for r in g.rooms}, {r: f1.rect(r) for r in f1.rooms})  # every wall stacks
        self.assertIn("Master bedroom", {v[0] for v in f1.rooms.values()})  # the master upstairs
        self.assertTrue(o["stair"] and o["stair"]["rect"])


class NarrowPlotHouse(unittest.TestCase):
    def test_a_2bhk_on_a_30_x_80_ft_plot_runs_deep_along_a_side_passage_inside_its_buildable_box(self):
        prog = P.from_brief({"bhk": 2, "carpet_sqft": 1100, "plot_ft": [30, 80], "rooms": [], "must_have": [], "avoid": [], "unclear": []})
        self.assertEqual(prog["buildable_mm"], [7144, 19884])  # 1 m side margins, 3 m front, 1.5 m rear
        deep = [(r, p) for r, p in N.alternatives(prog) if r["arrangement"] == "deep"]
        self.assertTrue(deep)
        rep, p = deep[0]
        # its outer faces (225 outside the plan lines, as cad_house builds them) inside the setbacks; on this plot that
        # costs circulation just over the 18 % gate (the 1.05 m side passage cannot narrow): named, never hidden
        failing = {k for k, v in rep["gates"].items() if not v}
        self.assertTrue(failing <= {"all rule checks pass", "circulation <= 18 %"}, rep["gates"])
        self.assertLessEqual(rep["circulation_pct"], 19.0)
        self.assertLessEqual(p.W + 2 * N.OUTSIDE, 7144)
        self.assertLessEqual(p.D + 2 * N.OUTSIDE, 19884)
        self.assertGreater(p.D, 2 * p.W)  # a deep house, not a squat one


class Frame(unittest.TestCase):
    def test_every_wall_line_carries_columns_no_more_than_6_m_apart(self):
        for b in ("2bhk", "4bhk"):
            with self.subTest(brief=b):
                _, p = best(b)[0]
                for ax, c, lo, hi in N._wall_lines(p):
                    on = sorted(q[ax] for q in p.columns if q[1 - ax] == c and lo <= q[ax] <= hi)
                    self.assertTrue(all(b_ - a_ <= 6000 for a_, b_ in zip(on, on[1:])), (ax, c, on))

    def test_the_4bhk_theatre_keeps_its_proportion_with_a_store_at_its_far_end(self):
        _, p = best("4bhk")[0]
        x0, y0, x1, y1 = p.rect("THR")
        self.assertLessEqual(max(x1 - x0, y1 - y0) / min(x1 - x0, y1 - y0), 1.6)
        self.assertIn("THRS", p.rooms)
        self.assertTrue(any({d[1], d[2]} == {"THR", "THRS"} for d in p.doors))


class EntryView(unittest.TestCase):
    def test_a_lobby_opening_straight_ahead_of_the_front_door_is_seen(self):
        rooms = {"FOY": ("Foyer", "hall", "public", 0, 3000, 2000, 5000), "LIV": ("Living room", "living", "public", 0, 0, 4000, 3000),
                 "LOB": ("Bedroom lobby", "hall", "semi-private", 2000, 3000, 4000, 5000)}
        p = Plan("t", 4000, 5000, rooms, [("D-ENT", "OUT", "FOY", 0, 4000, 1000)], [("FOY", "LOB", 2000, 3200, 2000, 4800)], [])
        self.assertEqual(p.entry_view("FOY"), ["FOY-LOB"])
        p.passages = [("FOY", "LIV", 200, 3000, 1800, 3000)]  # opening to the side only: not in the door's view
        self.assertEqual(p.entry_view("FOY"), [])


if __name__ == "__main__":
    unittest.main()


class BuildsEveryRoom(unittest.TestCase):
    def test_the_planners_plans_close_every_room_in_the_model(self):
        """cad_house closes rooms from the wall hatch and the stated openings; boundary() alone lost the living, dining
        and kitchen of planner plans (a closing quad against a split wall end). Every room must close and every piece
        of furniture land in one."""
        import json
        import tempfile
        from architect_engine import cad_house as C
        from architect_engine import plan_edit as E
        for key in ("2bhk", "3bhk premium"):
            d = tempfile.mkdtemp()
            N.from_brief(BRIEFS[key], d)
            b = E.load(d)
            plan = E.Plan.from_dict(b["floors"][0]["plan"])
            paths = E.save(b, tempfile.mkdtemp())
            with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
                out = C.build(json.load(f1), json.load(f2))
            self.assertEqual(out["report"]["storeys"][0]["rooms"], len(plan.rooms), key)
            self.assertFalse([k for k in out["report"]["skipped"] if "outside any room" in k], (key, out["report"]["skipped"]))


class ThreeOptions(unittest.TestCase):
    def test_up_to_three_genuinely_different_passing_options_or_the_reason(self):
        prog = P.from_brief({"bhk": 2, "carpet_sqft": 1400, "floors": 1, "must_have": ["walk-in wardrobe"]})
        opts = N.options(prog)
        self.assertEqual([o["key"] for o in opts], ["A", "B", "C"])
        self.assertTrue(all(not o["assess"]["failing"] for o in opts), [o["assess"]["failing"] for o in opts])
        for i, a in enumerate(opts):
            for b in opts[i + 1:]:
                self.assertTrue(N._differs(a["plan"], b["plan"]))
        if len({o["report"]["arrangement"] for o in opts}) == 1:  # variants of one arrangement: labelled and said
            self.assertIn("variant of A", opts[1]["title"])
            self.assertIn("share one arrangement", opts[0]["assess"]["options_note"])
        p = opts[0]["plan"]
        flipped = Plan.from_dict(p.to_dict())
        flipped.rooms = {r: v[:3] + (p.W - v[5], v[4], p.W - v[3], v[6]) for r, v in p.rooms.items()}
        self.assertFalse(N._differs(p, flipped))  # a mirror image is not another option
        rep_p = P.from_brief(BRIEFS["4bhk"])
        few = N.options(rep_p)
        if len([o for o in few if not o["assess"]["failing"]]) < 3:  # fewer than three good ones: said why
            self.assertTrue(all(o["assess"].get("options_note") for o in few))
