"""W1: the part contract of Studio casework (kind, band tokens, grain, floats), one cam count, trim-safe back pieces, hinge rule."""
import re
import unittest

from architect_engine.furniture import hardware as HWD
from architect_engine.furniture import parts as P
from architect_engine.furniture.catalog import generate
from architect_engine.furniture.joinery import joints
from architect_engine.furniture.parts import walk
from architect_engine.furniture.spec import load_standards

SECTIONS = [{"type": "hanging_drawers", "drawers": 2}, {"type": "shelves", "shelves": 4, "adjustable": True}]


def boards(tree):
    return [n for n, _ in walk(tree) if n.get("part")]


class PartContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = {w: generate("wardrobe", {"width": w, "sections": SECTIONS}, lod=2) for w in (1800, 2400)}

    def test_every_board_has_a_kind_and_the_wardrobe_kinds_are_complete(self):
        for w, r in self.r.items():
            bs = boards(r["tree"])
            self.assertTrue(all(b["part"]["kind"] in P.KINDS for b in bs), f"{w}: a board has no kind")
            kinds = {b["part"]["kind"] for b in bs}
            for k in ("side", "partition", "top", "bottom", "plinth", "back", "shelf_fixed", "shelf_adj", "shutter", "drawer_box_front",
                      "drawer_side", "drawer_back", "drawer_bottom"):
                self.assertIn(k, kinds, f"{w}: no {k}")
            # A's side names are kept (schedules and tests key on them); the kind is what the CNC side matches
            self.assertEqual({b["part"]["part"] for b in bs if b["part"]["kind"] == "side"}, {"Side - left", "Side - right"})

    def test_band_tokens_have_a_thickness_from_the_standards_and_match_the_schedule_metres(self):
        std = load_standards("india")[0]["boards"]
        for r in self.r.values():
            hidden_tokens = 0
            m = {2.0: 0.0, 0.8: 0.0}
            for b in boards(r["tree"]):
                rec = b["part"]
                toks = rec["band"].split()
                self.assertTrue(all(re.fullmatch(r"[LW][12]", t) for t in toks), rec)
                self.assertEqual(set(rec["band_t"]), set(toks))
                self.assertTrue(set(rec["band_t"].values()) <= {std["edge_band_visible_mm"], std["edge_band_hidden_mm"]})
                for t, mm in rec["band_t"].items():
                    m[mm] += (rec["len"] if t[0] == "L" else rec["wid"]) / 1000
                hidden_tokens += sum(1 for mm in rec["band_t"].values() if mm == std["edge_band_hidden_mm"])
            self.assertGreater(hidden_tokens, 0, "no hidden edge is banded")
            s = r["schedule"]["materials"]
            self.assertAlmostEqual(m[2.0], sum(x["edge_band_visible_m"] for x in s), delta=0.05)
            self.assertAlmostEqual(m[0.8], sum(x["edge_band_hidden_m"] for x in s), delta=0.05)
            self.assertGreater(sum(x["edge_band_hidden_m"] for x in s), 0.0)  # was 0.0 m in the audit

    def test_grain_and_floats(self):
        for r in self.r.values():
            for b in boards(r["tree"]):
                rec = b["part"]
                self.assertIn(rec["grain"], ("L", "-"))
                for k in ("t", "len", "wid"):
                    self.assertIsInstance(rec[k], float, f"{rec['part']}.{k}")
                if rec["kind"] in ("back", "drawer_bottom"):
                    self.assertEqual(rec["grain"], "-", rec["part"])
            rows = {c["part"]: c for c in r["schedule"]["cutting_list"]}
            for b in boards(r["tree"]):  # the schedule row is the record: row for row (part, t, len, wid, band, grain)
                rec, row = b["part"], rows[b["part"]["part"]]
                self.assertEqual((rec["t"], rec["len"], rec["wid"], rec["band"], rec["grain"]),
                                 (row["thickness_mm"], row["length_mm"], row["width_mm"], row["band"], row["grain"]))

    def test_cam_locks_are_counted_once(self):
        for r in self.r.values():
            hw = {h["item"]: h for h in r["schedule"]["hardware"]}
            self.assertFalse([i for i in hw if "Cam-lock (minifix) +" in i], "the flat estimate is gone")
            cams = sum(j["hardware"].get("Cam-lock (minifix) set", 0) for j in joints(r["tree"])["joints"] if j["method"].startswith("cam-lock"))
            self.assertEqual(hw["Cam-lock (minifix) set"]["qty"], cams)
            self.assertEqual(hw["Cam-lock (minifix) set"]["basis"], "calculated")
            for j in joints(r["tree"])["joints"]:
                if j["method"].startswith("cam-lock"):
                    n, d = HWD.joint_fittings(j["length_mm"])
                    self.assertEqual((j["hardware"]["Cam-lock (minifix) set"], j["hardware"].get("Dowel 8 x 30 mm", 0)), (n, d))

    def test_back_pieces_fit_the_trimmed_sheet(self):
        std = load_standards("india")[0]["boards"]
        ul, uw = [v - 2 * std["trim_mm"] for v in std["sheet_mm"]]
        for w in (1800, 2400, 3000, 4200, 6000):
            r = generate("wardrobe", {"width": w}, lod=2)
            backs = [b["part"] for b in boards(r["tree"]) if b["part"]["kind"] == "back"]
            self.assertTrue(backs)
            for rec in backs:
                self.assertTrue(max(rec["len"], rec["wid"]) <= max(ul, uw) and min(rec["len"], rec["wid"]) <= min(ul, uw), (w, rec["part"], rec["len"], rec["wid"]))

    def test_hinges_follow_the_one_rule_and_each_has_a_real_cup_in_its_mover(self):
        rule = load_standards("india")[0]["casework"]["hinge_rule"]
        for r in self.r.values():
            for n, _ in walk(r["tree"]):
                if n["role"] != "shutter":
                    continue
                leaf = next(c for c in n["children"] if c.get("part"))
                h = leaf["part"]["len"]
                want = next(q for limit, q in rule if h <= limit)
                booked = sum(x["qty"] for x in leaf["bom"] if x.get("item", "").startswith("Concealed hinge"))
                cups = [c for c in n["children"] if c["role"] == "hinge"]
                self.assertEqual(booked, want, n["name"])
                for c in cups:  # a 35 x 13 cup, node origin at its centre
                    self.assertEqual((c["hw"]["type"], c["hw"]["d"], c["hw"]["depth"]), ("cup_hinge", 35.0, 13.0))
                    self.assertTrue(c["meshes"])
                self.assertLessEqual(len(cups), want)
            self.assertTrue(any(c["role"] == "hinge" for n, _ in walk(r["tree"]) for c in n["children"]))

    def test_fittings_carry_their_records(self):
        r = self.r[1800]
        hw = [n["hw"] for n, _ in walk(r["tree"]) if n.get("hw")]
        self.assertTrue({"cup_hinge", "handle", "runner"} <= {h["type"] for h in hw})
        self.assertTrue(all(h["holes"] for h in hw if h["type"] == "handle"))
        self.assertTrue(all(h["boxes"] for h in hw if h["type"] == "runner"))

    def test_hardware_json_prices_are_marked_indicative(self):
        self.assertEqual(HWD.HW["price_basis"], "indicative")
        for item in ("Concealed hinge 35 mm, soft-close", "Cam-lock (minifix) set", "Handle (bar, 599 mm)", "Telescopic runner pair 500 mm, soft-close"):
            self.assertIsNotNone(HWD.price(item), item)
        self.assertEqual((HWD.HW["hinges"]["cup"]["cup_d_mm"], HWD.HW["hinges"]["cup"]["cup_depth_mm"]), (35, 13))


if __name__ == "__main__":
    unittest.main()
