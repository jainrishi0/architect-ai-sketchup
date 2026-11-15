"""Floor-plan screen: plan operations given as data (plan_edit `ops`): doors and windows added, resized, moved and
taken out, two rooms named by a room and its wall, and the room height / slab thickness of the house."""

import json
import os
import tempfile
import unittest

from architect_engine import plan_edit as E
from architect_engine import plan_features as PF
from architect_engine.rect_plan import Plan, build_floors

from tests.test_plan_edit import draft, failing, plan_of


def _walk(node):
    yield node
    for c in node.get("children", []) or []:
        yield from _walk(c)


class FloorplanOps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder, cls.bundle = draft()

    def ops(self, *ops, **kw):
        return E.edit(self.bundle, "", ops_in=list(ops), **kw)

    def one(self, op):
        r = self.ops(op)
        self.assertEqual(len(r["applied"]), 1, r)
        self.assertEqual(failing(plan_of(r["bundle"])), failing(plan_of(self.bundle)))
        return plan_of(r["bundle"]), r

    def refused(self, op, word):
        r = self.ops(op)
        self.assertEqual((r["applied"], len(r["refused"])), ([], 1), r)
        self.assertIn(word, r["refused"][0]["why"])
        self.assertEqual(r["bundle"]["floors"][0]["plan"], self.bundle["floors"][0]["plan"])  # nothing changed

    # ---- windows ----------------------------------------------------------------------------------------------------
    def test_window_added_on_an_outer_wall_clear_of_the_others(self):
        before = plan_of(self.bundle)
        p, r = self.one({"op": "window", "action": "add", "room": "LIV", "side": "S", "width": 1200, "offset": 1000})
        new = [w for w in p.windows if w not in before.windows]
        self.assertEqual(len(new), 1)
        room, x, y, w, sill, head = new[0]
        self.assertEqual((room, y, w, x), ("LIV", 0, 1200, p.rect("LIV")[0] + 1000))
        for o in before.windows:
            if o[0] == "LIV" and o[2] == 0:
                self.assertGreaterEqual(abs(o[1] - x), (o[3] + w) / 2 + 300)
        self.assertIn(sill, [v[4] for v in before.windows])  # the plan's usual sill and head, not a new pair
        self.assertIn(head, [v[5] for v in before.windows])

    def test_window_refused_on_an_inner_wall_and_over_another_window(self):
        self.refused({"op": "window", "action": "add", "room": "LIV", "side": "N"}, "not an outer wall")
        self.refused({"op": "window", "action": "add", "room": "HAL"}, "no outer wall")
        x = next(w[1] for w in plan_of(self.bundle).windows if w[0] == "LIV" and w[2] == 0)
        self.refused({"op": "window", "action": "add", "room": "LIV", "side": "S", "offset": x - plan_of(self.bundle).rect("LIV")[0]}, "does not fit")

    def test_window_resized_moved_and_taken_out(self):
        p, _ = self.one({"op": "window", "action": "resize", "room": "STO", "width": 1500})
        self.assertEqual([w[3] for w in p.windows if w[0] == "STO"], [1500])
        p, _ = self.one({"op": "window", "action": "move", "room": "STO", "offset": 1000})
        self.assertEqual([w[1] for w in p.windows if w[0] == "STO"], [p.rect("STO")[0] + 1000 + 300])  # kept 400 off the corner: 400 + 900
        r = self.ops({"op": "window", "action": "remove", "room": "STO"})  # the study's only window: daylight keeps it
        self.assertEqual(r["applied"], [], r)
        self.assertIn("then", r["refused"][0]["why"])

    def test_which_window_is_asked_when_two_walls_have_one(self):
        r = self.ops({"op": "window", "action": "resize", "room": "BRM", "width": 1800})
        self.assertEqual(len(r["questions"]), 1, r)
        p, _ = self.one({"op": "window", "action": "resize", "room": "BRM", "side": "E", "width": 1800})
        self.assertIn(("BRM", 24000, 1800), [(w[0], w[1], w[3]) for w in p.windows])

    # ---- doors ------------------------------------------------------------------------------------------------------
    def test_door_added_between_two_rooms_and_to_the_outside(self):
        p, r = self.one({"op": "door", "action": "add", "room": "BR2", "side": "S", "width": 900})  # bedroom 2 - master bedroom wall
        d = p.doors[-1]
        self.assertEqual((d[0], d[1], d[2], d[4], d[5]), ("D-BR2-2", "BRM", "BR2", p.rect("BR2")[1], 900))
        (ax0, _, ax1, _), (bx0, _, bx1, _) = p.inner_box("BR2"), p.inner_box(d[1])
        self.assertGreaterEqual(d[3] - 450, max(ax0, bx0) + 100)  # 100 mm nibs
        self.assertLessEqual(d[3] + 450, min(ax1, bx1) - 100)
        self.assertEqual(len({x[0] for x in p.doors}), len(p.doors))  # a door id of its own
        p, r = self.one({"op": "door", "action": "add", "room": "DIN", "side": "W"})  # an outer wall: a door to the outside
        self.assertEqual(p.doors[-1][1:3] + (p.doors[-1][3], p.doors[-1][5]), ("OUT", "DIN", 0, 900))
        w = next(v for v in p.windows if v[0] == "DIN" and v[1] == 0)
        self.assertGreaterEqual(abs(p.doors[-1][4] - w[2]), (900 + w[3]) / 2 + 300)  # clear of the window on that wall
        self.refused({"op": "door", "action": "add", "room": "THR", "side": "N", "width": 1500}, "double door")  # the plan checks refuse it

    def test_door_refused_where_one_exists_or_the_width_is_wrong(self):
        self.refused({"op": "door", "action": "add", "room": "KIT", "to": "DIN"}, "already have a door")
        self.refused({"op": "door", "action": "add", "room": "LIV", "to": "HAL"}, "already open")
        self.refused({"op": "door", "action": "add", "room": "STO", "side": "S", "width": 2400}, "outside 700 to 1800")
        self.refused({"op": "door", "action": "add", "room": "NOPE", "side": "S"}, "no room NOPE")
        r = self.ops({"op": "door", "action": "add", "room": "STO"})
        self.assertEqual(len(r["questions"]), 1, r)
        r = self.ops({"op": "door", "action": "add"})  # no room at all: refused, not a crash
        self.assertIn("missing", r["refused"][0]["why"])

    def test_door_named_by_its_other_room_is_widened_and_taken_out(self):
        p, _ = self.one({"op": "door", "action": "widen", "room": "KIT", "to": "UTL", "width": 900})
        self.assertEqual(next(d[5] for d in p.doors if d[0] == "D-UTL"), 900)
        r = self.ops({"op": "door", "action": "remove", "room": "KIT", "to": "DIN"})  # the kitchen keeps its hall door
        if r["applied"]:
            self.assertNotIn("D-KDN", [d[0] for d in plan_of(r["bundle"]).doors])
        r = self.ops({"op": "door", "action": "remove", "room": "STO"})  # its only door: the room would be cut off
        self.assertEqual(r["applied"], [], r)

    # ---- two rooms by a room and its wall ---------------------------------------------------------------------------
    def test_partition_between_a_room_and_the_room_across_its_wall(self):
        p, r = self.one({"op": "partition", "room": "DIN", "side": "E", "spec": {"type": "glass", "door": "sliding"}})
        self.assertEqual([(a, b, s["type"]) for a, b, s in p.screens], [("DIN", "LIV", "glass")])
        r = self.ops({"op": "partition", "room": "DIN", "spec": {"type": "glass"}})
        self.assertEqual(len(r["questions"]), 1, r)

    # ---- heights ----------------------------------------------------------------------------------------------------
    def test_room_height_and_slab_reach_the_build_profile(self):
        r = self.ops({"op": "heights", "room_height": 3300, "slab": 150})
        self.assertEqual(len(r["applied"]), 1, r)
        self.assertEqual((r["bundle"]["floors"][0]["plan"]["ceiling"], r["bundle"]["slab_mm"], r["bundle"]["version"]), (3300, 150, 2))
        out = tempfile.mkdtemp()
        paths = E.save(r["bundle"], out)
        with open(paths["profile_path"], encoding="utf-8") as f:
            prof = json.load(f)
        self.assertEqual((prof["wall_height"], prof["slab_mm"]), (3300, 150))
        self.assertEqual([s["z"] for s in prof["storeys"]], [k * 3450 for k in range(len(prof["storeys"]))])
        self.assertEqual(Plan.from_dict(E.load(out)["floors"][0]["plan"]).ceiling, 3300)

    def test_heights_outside_their_limits_are_refused(self):
        self.refused({"op": "heights", "room_height": 2300}, "outside 2400 to 4500")
        self.refused({"op": "heights", "room_height": 4600}, "outside 2400 to 4500")
        self.refused({"op": "heights", "slab": 90}, "outside 100 to 300")
        self.refused({"op": "heights", "slab": 350}, "outside 100 to 300")
        self.refused({"op": "heights", "room_height": 3000, "slab": 200}, "already")
        self.refused({"op": "heights", "room_height": 2400}, "no lintel")  # this plan's windows and passages stand 2400 high

    def test_run_writes_the_next_version_from_ops(self):
        res = E.run(self.folder, "", ops=[{"op": "window", "action": "add", "room": "LIV", "side": "S", "offset": 1000},
                                         {"op": "heights", "slab": 150}], out_dir=tempfile.mkdtemp())
        self.assertEqual((len(res["applied"]), res["version"]), (2, 2), res.get("refused"))
        self.assertTrue(os.path.isfile(res["profile_path"]))
        with open(res["profile_path"], encoding="utf-8") as f:
            self.assertEqual(json.load(f)["slab_mm"], 150)
        self.assertEqual(E.load(res["folder"])["log"][-1]["ops"][0]["op"], "window")

    # ---- review fixes -----------------------------------------------------------------------------------------------
    def test_door_refused_when_side_and_to_name_rooms_that_do_not_touch_there(self):
        p = plan_of(self.bundle)
        far = next(r for r in p.rooms if r != "BR2" and E._shared_side(p, "BR2", r) is None)
        self.refused({"op": "door", "action": "add", "room": "BR2", "side": "S", "to": far}, "do not share")
        self.one({"op": "door", "action": "add", "room": "BR2", "side": "S", "to": "BRM"})  # the wall they do share

    def test_refused_heights_leave_the_bundle_untouched(self):
        from unittest import mock
        with mock.patch.object(E, "_stacking_clash", return_value="a wall above"):
            r = self.ops({"op": "heights", "room_height": 3300, "slab": 150})
        self.assertEqual((r["applied"], len(r["refused"])), ([], 1), r)
        self.assertEqual(r["bundle"], self.bundle)  # neither the slab nor a ceiling kept the refused values

    def test_fields_of_the_wrong_kind_are_refused_and_the_batch_goes_on(self):
        for bad in ({"room": ["LIV"]}, {"to": 7}, {"width": "900"}, {"width": True}, {"offset": float("nan")}):
            self.refused({"op": "door", "action": "add", "room": "DIN", "side": "W", **bad}, next(iter(bad)))
        self.refused({"op": "heights", "slab": float("inf")}, "slab")
        r = self.ops({"op": "door", "action": "add", "room": "DIN", "side": {"x": 1}},  # a TypeError inside the operation
                     {"op": "window", "action": "add", "room": "LIV", "side": "S", "offset": 1000})
        self.assertEqual((len(r["applied"]), len(r["refused"])), (1, 1), r)
        self.assertIn("not a valid operation", r["refused"][0]["why"])

    def test_server_takes_at_most_20_ops_and_only_the_screen_ones(self):
        from architect_engine import server
        run = server._design("plan_edit")
        win = {"op": "window", "action": "add", "room": "LIV", "side": "S"}
        for ops in ([win] * 21, [{"op": "roof", "type": "hip"}], [{"op": "face", "to": "N"}]):
            with self.assertRaises(ValueError):
                run({"folder": self.folder, "ops": ops}, None)
        self.assertLessEqual({"heights", "door", "window", "open", "partition", "wall"}, E.SCREEN_OPS)

    def test_last_entrance_door_last_room_door_and_last_window_stay(self):
        p = plan_of(self.bundle)
        out = next(d for d in p.doors if d[1] == "OUT")
        q = p.copy()
        q.doors = [d for d in q.doors if d == out or (d[1] != "OUT" and out[2] not in (d[1], d[2]))]  # no service door either
        with self.assertRaisesRegex(E.Refuse, "only entrance door"):
            E.op_door(q, out[2], "remove")
        room = next(r for r in p.rooms if not any(r in (g[0], g[1]) for g in p.passages)
                    and [d[1] != "OUT" for d in p.doors if r in (d[1], d[2])] == [True])
        self.refused({"op": "door", "action": "remove", "room": room}, "only door")
        bed = next(r for r in p.rooms if p.kind(r) == "bedroom" and not any(b[0] == r for b in p.bays))
        q = p.copy()
        keep = next(w for w in q.windows if w[0] == bed)
        q.windows = [w for w in q.windows if w[0] != bed] + [keep]
        with self.assertRaisesRegex(E.Refuse, "only window"):
            E.op_window(q, bed, "remove")
        self.assertEqual(len(q.windows), len([w for w in p.windows if w[0] != bed]) + 1)


class Storeys(unittest.TestCase):
    def test_a_taller_storey_is_refused_when_the_stair_would_be_too_steep(self):
        from tests.test_layout_solver import BRIEFS
        _, bundle = draft(dict(BRIEFS["3bhk"], floors=2))
        self.assertTrue(bundle.get("stair") and len(bundle["floors"]) == 2)
        r = E.edit(bundle, "", ops_in=[{"op": "heights", "room_height": 4500, "slab": 300}])
        self.assertEqual(r["applied"], [], r)
        self.assertIn("risers", r["refused"][0]["why"])
        r = E.edit(bundle, "", ops_in=[{"op": "heights", "slab": 150}])  # a thinner slab: lower risers, every floor
        self.assertEqual(len(r["applied"]), 1, r)
        self.assertEqual({fl["plan"]["ceiling"] for fl in r["bundle"]["floors"]}, {3000})
        out = tempfile.mkdtemp()
        with open(E.save(r["bundle"], out)["profile_path"], encoding="utf-8") as f:
            self.assertEqual([s["z"] for s in json.load(f)["storeys"]][:2], [0, 3150])


class PlanTools(unittest.TestCase):
    """The floor-plan tools beyond doors and windows (plan_features.py): plan data, validation and the built parts."""

    @classmethod
    def setUpClass(cls):
        cls.folder, cls.bundle = draft()

    def ops(self, *ops, bundle=None):
        return E.edit(bundle or self.bundle, "", ops_in=list(ops))

    def one(self, op, bundle=None):
        r = self.ops(op, bundle=bundle)
        self.assertEqual(len(r["applied"]), 1, r)
        p = plan_of(r["bundle"])
        self.assertEqual(failing(p), failing(plan_of(bundle or self.bundle)))
        return p, r

    def refused(self, op, word, bundle=None):
        r = self.ops(op, bundle=bundle)
        self.assertEqual((r["applied"], len(r["refused"])), ([], 1), r)
        self.assertIn(word, r["refused"][0]["why"])
        self.assertEqual(r["bundle"]["floors"][0]["plan"], (bundle or self.bundle)["floors"][0]["plan"])

    def built(self, bundle):
        """(profile, dump) of a bundle, as the build takes them."""
        plans = [Plan.from_dict(f["plan"]) for f in bundle["floors"]]
        _b, _p, dump, profile = build_floors(plans, [f["name"] for f in bundle["floors"]], bundle.get("stair"))
        return profile, dump

    # ---- columns and beams ------------------------------------------------------------------------------------------
    def test_column_on_an_outer_wall_is_flush_snapped_and_built(self):
        p, r = self.one({"op": "column", "room": "LIV", "side": "S", "offset": 1013, "size": 300})
        self.assertEqual(p.extras["posts"], [[6250, -115, 6550, 185]])  # 1013 -> 1000 on the 50 mm grid; flush with the outer face
        body = Plan.from_dict(r["bundle"]["floors"][0]["plan"]).coohom_plan()[0]["pillars"]
        self.assertIn([{"x": 6.25, "y": -0.115}, {"x": 6.55, "y": -0.115}, {"x": 6.55, "y": 0.185}, {"x": 6.25, "y": 0.185}],
                      [pl["polygon"] for pl in body])

    def test_column_refused_over_an_opening_twice_or_too_thin(self):
        self.refused({"op": "column", "room": "LIV", "side": "S", "offset": 3000}, "stand in")  # under the 4800 mm window
        self.refused({"op": "column", "room": "LIV", "corner": "NW"}, "already")  # the engine's own column
        self.refused({"op": "column", "room": "LIV", "side": "S", "offset": 1000, "size": 100}, "230 to 600")
        r = self.ops({"op": "column", "room": "LIV"})  # no corner and no wall: asks
        self.assertEqual((r["applied"], len(r["questions"])), ([], 1), r)

    def test_beam_along_a_wall_between_columns_and_checked_against_the_openings(self):
        p, r = self.one({"op": "beam", "room": "LIV", "side": "S", "between": True, "depth": 300})  # columns stand at both ends
        self.assertEqual(p.extras["beams"], [[5400, 0, 14300, 0, 230, 300]])
        prof, _ = self.built(r["bundle"])
        self.assertEqual([(b["storey"], b["depth"], b["width"]) for b in prof["beams"]], [(0, 300, 230)])
        self.refused({"op": "beam", "room": "LIV", "side": "S", "depth": 400}, "would hang to 2600")  # the 2700 high window
        self.refused({"op": "beam", "room": "BR2", "side": "E", "between": True}, "no column")
        self.refused({"op": "beam", "room": "LIV", "side": "S", "depth": 100}, "200 to 600")

    # ---- doorways, framed doorways, opening styles ----------------------------------------------------------------
    def test_doorway_cuts_the_wall_and_a_frame_is_kept(self):
        p, r = self.one({"op": "cut", "kind": "door", "room": "STF", "side": "S", "width": 1000})
        new = [q for q in p.passages if q not in plan_of(self.bundle).passages]
        self.assertEqual(len(new), 1)
        self.assertEqual({new[0][0], new[0][1]}, {"KIT", "STF"})
        self.assertEqual((new[0][3], new[0][5]), (9550, 9550))  # a cut in the wall between them
        self.assertEqual(abs(new[0][4] - new[0][2]), 1000)
        p, r = self.one({"op": "cut", "kind": "frame", "room": "STF", "side": "S", "width": 1000})
        self.assertEqual(len(p.extras["pframes"]), 1)
        _prof, dump = self.built(r["bundle"])
        self.assertTrue(any(o.get("frame") for o in dump["openings"]["Component#1"]))

    def test_doorway_refused_for_an_outer_wall_and_a_pair_with_a_door(self):
        self.refused({"op": "cut", "kind": "door", "room": "PWD", "side": "S"}, "already")
        self.refused({"op": "cut", "kind": "door", "room": "LIV", "side": "S"}, "outer wall")
        self.refused({"op": "cut", "kind": "door", "room": "KIT", "to": "DIN"}, "already")

    def test_sliding_and_unequal_doors_carry_their_style_into_the_build(self):
        p, r = self.one({"op": "dstyle", "style": "sliding", "room": "BR3", "side": "S", "width": 1200})
        did = next(d[0] for d in p.doors if d not in plan_of(self.bundle).doors)
        self.assertEqual(p.extras["dstyle"][did][0], "sliding")
        self.assertIn(p.extras["dstyle"][did][1], "ENSW")
        _prof, dump = self.built(r["bundle"])
        hole = next(h for h in Plan.from_dict(r["bundle"]["floors"][0]["plan"]).coohom_plan()[0]["holes"] if h.get("style") == "sliding")
        self.assertEqual(hole["type"], "SLIDE_DOOR")
        self.assertTrue(any(o.get("style") == "sliding" for o in dump["openings"]["Component#1"]))
        p, r = self.one({"op": "dstyle", "style": "unequal", "room": "STF", "side": "S", "width": 1500})
        self.assertEqual([v[0] for v in p.extras["dstyle"].values()], ["unequal"])
        self.refused({"op": "dstyle", "style": "unequal", "room": "STF", "side": "S", "width": 1000}, "1300 to 1800")
        self.refused({"op": "dstyle", "style": "sliding", "room": "BR3", "side": "S", "width": 2400}, "800 to 1800")

    def test_door_leaf_families_unequal_and_frame(self):
        from architect_engine import openings as O
        from architect_engine.furniture.spec import load_standards
        a = load_standards("india")[0]["architecture"]
        names = lambda tree: {n["name"] for n in _walk(tree)}  # noqa: E731
        self.assertIn("Door leaf R", names(O.door("unequal", 0, 1500, 2100, 230, a)))
        fr = O.door("frame", 0, 1000, 2100, 230, a)
        self.assertFalse({"Door leaf", "Door shutter"} & names(fr))
        self.assertIn("Door frame", names(fr))

    def test_french_window_and_unglazed_openings_have_their_own_sill_and_head(self):
        p, r = self.one({"op": "wstyle", "style": "french", "room": "LIV", "side": "S", "width": 1200})
        new = [w for w in p.windows if w not in plan_of(self.bundle).windows]
        self.assertEqual(len(new), 1)
        self.assertEqual((new[0][4], new[0][5]), (300, 2100))
        self.assertEqual(p.extras["wstyle"], [[new[0][1], new[0][2], "french"]])
        _prof, dump = self.built(r["bundle"])
        self.assertTrue(any(o.get("style") == "french" and o["head"] == 2100 for o in dump["openings"]["Component#1"]))
        p, r = self.one({"op": "cut", "kind": "custom", "room": "LIV", "side": "S", "width": 1200, "sill": 1500, "height": 600})
        w = [w for w in p.windows if w not in plan_of(self.bundle).windows][0]
        self.assertEqual((w[4], w[5]), (1500, 2100))
        self.refused({"op": "cut", "kind": "custom", "room": "LIV", "side": "S", "width": 1200, "sill": 1500, "height": 400}, "under 600")
        self.refused({"op": "cut", "kind": "window", "room": "LIV", "side": "S", "width": 1200, "sill": 2000, "height": 900}, "lintel")

    def test_styles_follow_a_window_that_moves_or_goes(self):
        p, r = self.one({"op": "wstyle", "style": "french", "room": "LIV", "side": "S", "width": 1200})
        x = p.extras["wstyle"][0][0]
        p2, _ = self.one({"op": "window", "action": "resize", "room": "LIV", "side": "S", "width": 3000}, bundle=r["bundle"])  # the wide one
        self.assertEqual(p2.extras["wstyle"], [[x, 0, "french"]])  # the French window keeps its style
        q = p.copy()  # a French window moved along its wall (as a wall move does): the style goes with it
        i = next(k for k, w in enumerate(q.windows) if (w[1], w[2]) == (x, 0))
        w = q.windows[i]
        q.windows[i] = (w[0], x - 100, 0, w[3], w[4], w[5])
        PF.resync(p, q)
        self.assertEqual(q.extras["wstyle"], [[x - 100, 0, "french"]])
        del q.windows[i]  # taken out: the style goes
        PF.resync(p, q)
        self.assertEqual(q.extras["wstyle"], [])

    def test_extras_survive_save_and_load_and_a_turn(self):
        p, r = self.one({"op": "column", "room": "LIV", "side": "S", "offset": 1000})
        again = Plan.from_dict(json.loads(json.dumps(p.to_dict())))
        self.assertEqual(again.extras, p.extras)
        turned = p.transformed(90)
        self.assertEqual(len(turned.extras["posts"]), 1)
        self.assertNotEqual(turned.extras["posts"], p.extras["posts"])
        self.assertEqual(turned.transformed(270).extras["posts"], p.extras["posts"])

    # ---- the flue and the new wall ----------------------------------------------------------------------------------
    def test_flue_is_a_shaft_of_four_walls_with_the_slab_cut_through_it(self):
        p, r = self.one({"op": "flue", "room": "BR2", "corner": "SE", "size": 300})
        self.assertEqual(p.extras["flues"], [[23585, 5075, 23885, 5375]])
        prof, _ = self.built(r["bundle"])
        self.assertEqual(prof["flues"], [{"storey": 0, "rect": [23585, 5075, 23885, 5375]}])
        self.refused({"op": "flue", "room": "BR2", "corner": "SE", "size": 100}, "200 to 900")

    def test_new_wall_splits_a_room_and_keeps_its_openings(self):
        before = plan_of(self.bundle)
        p, r = self.one({"op": "split", "room": "STF", "side": "S", "at": 1500, "kind": "store"})
        new = [k for k in p.rooms if k not in before.rooms]
        self.assertEqual(len(new), 1)
        self.assertEqual(p.rect(new[0]), (1200, 9550, 3850, 11050))
        self.assertEqual(p.rect("STF"), (1200, 11050, 3850, 13700))
        self.assertEqual(len(p.doors), len(before.doors) + 1)  # the door in the new wall
        self.assertEqual(sorted(w for w in p.windows if w[0] == "STF"), sorted(w for w in before.windows if w[0] == "STF"))
        self.assertIn(("D-STF", "UTL", new[0]), [(d[0], d[1], d[2]) for d in p.doors])  # the door on the strip's wall went with it
        prof, _ = self.built(r["bundle"])
        self.assertTrue(prof["storeys"])

    def test_new_wall_refused_for_the_entrance_a_tiny_part_and_a_crossed_door(self):
        self.refused({"op": "split", "room": "FOY", "side": "S", "at": 3000}, "entrance")
        self.refused({"op": "split", "room": "STF", "side": "S", "at": 800}, "1200 mm")
        self.refused({"op": "split", "room": "STF", "side": "W", "at": 1300, "kind": "ghost"}, "no room use")

    def test_a_styled_door_loses_its_style_when_taken_out_and_is_checked_when_widened(self):
        p, r = self.one({"op": "dstyle", "style": "sliding", "room": "BR3", "side": "S", "width": 1200})
        did = next(iter(p.extras["dstyle"]))
        p2, _ = self.one({"op": "door", "action": "widen", "room": "BR3", "to": "BR2", "width": 1500}, bundle=r["bundle"])
        self.assertEqual(p2.extras["dstyle"][did][0], "sliding")
        self.assertEqual(next(d[5] for d in p2.doors if d[0] == did), 1500)
        self.refused({"op": "door", "action": "widen", "room": "BR3", "to": "BR2", "width": 1800}, "clear wall", bundle=r["bundle"])  # no room left to park
        p3, _ = self.one({"op": "door", "action": "remove", "room": "BR3", "to": "BR2"}, bundle=r["bundle"])
        self.assertEqual(p3.extras["dstyle"], {})

    def test_unknown_styles_are_refused(self):
        self.refused({"op": "dstyle", "style": "pocket", "room": "BR3", "side": "S"}, "sliding or unequal")
        self.refused({"op": "wstyle", "style": "round", "room": "LIV", "side": "S"}, "french or open")
        self.refused({"op": "cut", "kind": "arch", "room": "STF", "side": "S"}, "no opening kind")

    # ---- niche, the plan drawing, unglazed openings, last door and window --------------------------------------------
    def test_niche_is_furred_out_of_the_wall_face_and_built_as_four_pieces(self):
        p, r = self.one({"op": "niche", "room": "LIV", "side": "N", "width": 600, "height": 900, "depth": 100, "sill": 900})
        n = p.extras["niches"][0]
        self.assertEqual((n[2], n[3:7], n[7]), ("N", [600, 900, 900, 100], "LIV"))
        pcs = PF.niche_pieces(p, n)
        self.assertEqual(len(pcs), 4)
        bottom = pcs[0]
        self.assertEqual((bottom[1], bottom[2]), (800, 900))  # a 100 mm border under the sill
        self.assertEqual((bottom[0][1], bottom[0][3]), (4875, 4975))  # 100 mm out from the face of the 150 mm wall (y = 5050 - 75)
        from architect_engine import cad_house as C
        import tempfile
        paths = E.save(r["bundle"], tempfile.mkdtemp())
        out = C.build(json.load(open(paths["dump_path"])), json.load(open(paths["profile_path"])))
        self.assertEqual(sorted(o["name"] for o in out["operations"] if o["name"].startswith("Wall niche")),
                         [f"Wall niche N01.{i} - Apartment" for i in range(1, 5)])

    def test_niche_refused_when_it_does_not_fit(self):
        self.refused({"op": "niche", "room": "LIV", "side": "N", "sill": 100}, "300 mm above the floor")
        self.refused({"op": "niche", "room": "LIV", "side": "N", "depth": 400}, "60 to 250")
        self.refused({"op": "niche", "room": "LIV", "side": "N", "offset": 200}, "corner")
        self.refused({"op": "niche", "room": "LIV", "side": "S", "offset": 4800, "width": 800}, "less than 100 mm")  # the 4800 window

    def test_plan_svg_draws_columns_beams_flues_and_niches(self):
        plain = E.svg([plan_of(self.bundle)])
        b = self.bundle
        for op in ({"op": "column", "room": "LIV", "side": "S", "offset": 1000}, {"op": "beam", "room": "LIV", "side": "S", "between": True},
                   {"op": "flue", "room": "BR2", "corner": "SE"}, {"op": "niche", "room": "LIV", "side": "N"}):
            r = E.edit(b, "", ops_in=[op])
            self.assertEqual(len(r["applied"]), 1, r)
            b = r["bundle"]
        drawn = E.svg([plan_of(b)])
        self.assertGreater(len(drawn) - len(plain), 500)
        self.assertIn('stroke-dasharray="3 2"', drawn)  # the beam

    def test_an_unglazed_opening_is_not_glazing(self):
        p, _ = self.one({"op": "cut", "kind": "custom", "room": "LIV", "side": "S", "width": 1200, "sill": 1500, "height": 600})
        self.assertEqual(len(p.glazed()), len(p.windows) - 1)
        self.assertTrue(p.is_open([w for w in p.windows if w not in plan_of(self.bundle).windows][0]))
        from architect_engine import validation as V
        rep = {"schedule": [{"kind": "window", "family": "open (unglazed)", "glazed": False}, {"kind": "window", "family": "casement", "glazed": True},
                            {"kind": "passage", "family": "open passage"}]}
        self.assertEqual(len(V.glazed_windows(rep)), 1)

    def test_a_bedroom_keeps_its_door_beside_an_open_way_and_a_room_with_a_bay_keeps_a_window(self):
        p = plan_of(self.bundle).copy()
        p.passages.append(("DRM", "BRM", 19000, 500, 19000, 1500))
        with self.assertRaises(E.Refuse) as cm:
            E.op_door(p, "BRM", "remove")
        self.assertIn("keeps its door", str(cm.exception))
        q = plan_of(self.bundle).copy()
        q.bays.append(("BR2", "E", 5500, 8500, 750, "angled"))
        with self.assertRaises(E.Refuse) as cm:
            E.op_window(q, "BR2", "remove", "E")
        self.assertIn("only window", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
