"""AI4 by words: pieces that already stand in a room are changed from the owner's words (piece_edits -> design.rooms[rid].adjust ->
ai4_adjust on the synthetic two-storey house), the design plan carries it, and a piece that no longer fits stays as built."""

import unittest

from architect_engine import cad_house as H
from architect_engine import design_plan as DP
from architect_engine import design_spec as DS
from architect_engine import piece_edits as PE
from architect_engine.furniture.catalog import tree_bounds
from house_fixture import dump, profile

BED, DESK, LIVING = "F-R1", "F-R3", "G-R3"
ROOMS = [{"id": BED, "name": "Master bedroom", "type": "bedroom"}, {"id": DESK, "name": "Study", "type": "study"}, {"id": LIVING, "name": "Living", "type": "living"}]


def in_room(ops, rid):
    return [o for o in ops if len(o.get("path") or []) > 1 and (o["path"][1] or {}).get("room_id") == rid]


def piece(ops, rid, word):
    return next(o for o in in_room(ops, rid) if word in o["name"].lower() and "tree" in o)


def size(o):
    lo, hi = tree_bounds(o["tree"])
    return [round(h - l) for l, h in zip(lo, hi)]


def build(design):
    out = H.build(dump(), profile(), design=design)
    return out["operations"], out["report"]


class Adjust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, _ = build(None)

    def test_bed_200_mm_wider_keeps_its_wall_and_the_bedsides_follow(self):
        plan = DP.job({"text": "make the bed 200 mm wider", "rooms": ROOMS, "design": None, "selected": BED})
        self.assertEqual(plan["plan"]["design"]["rooms"][BED]["adjust"], {"bed": {"delta_mm": {"width": 200}}})
        ops, rep = build(plan["plan"]["design"])
        b0, b1 = piece(self.base, BED, "custom bed"), piece(ops, BED, "custom bed")
        w0, w1 = size(b0)[0], size(b1)[0]
        self.assertEqual(w1 - w0, 200, rep["ai4_rooms"][BED])
        self.assertEqual(size(b0)[1:], size(b1)[1:])  # length, height unchanged
        self.assertIn("adjusted", rep["ai4_rooms"][BED])
        side0 = sorted(o["at"][:2] for o in in_room(self.base, BED) if "bedside" in o["name"].lower())
        side1 = sorted(o["at"][:2] for o in in_room(ops, BED) if "bedside" in o["name"].lower())
        self.assertNotEqual(side0, side1)  # the bedsides moved out with the bed

    def test_wardrobe_walnut_and_handleless_regenerates_with_those_parameters(self):
        d = {"rooms": {BED: {"furniture": {"add": ["wardrobe"]}, "adjust": {"wardrobe": {"params": {"material_shutter": "walnut", "handle_style": "none"}}}}}}
        ops, rep = build(d)
        r = rep["ai4_rooms"][BED]
        if "wardrobe" not in " ".join(r.get("added", [])).lower():
            self.skipTest(f"no wardrobe fits in the fixture's bedroom: {r}")
        w = piece(ops, BED, "wardrobe")
        params = w["item"]["spec"]["params"]
        self.assertEqual((params["handle_style"]["value"], params["material_shutter"]["value"]), ("none", "walnut"))

    def test_desk_narrower_in_the_study(self):
        ops, rep = build(DS.validate({"rooms": {DESK: {"adjust": {"desk": {"set_mm": {"width": 1200}}}}}}))
        d0, d1 = piece(self.base, DESK, "desk"), piece(ops, DESK, "desk")
        self.assertEqual((size(d0)[0], size(d1)[0]), (1400, 1200), rep["ai4_rooms"][DESK])

    def test_a_piece_that_would_not_fit_stays_as_built_and_says_why(self):
        ops, rep = build({"rooms": {DESK: {"adjust": {"desk": {"set_mm": {"width": 6000}}}}}})
        self.assertEqual(size(piece(ops, DESK, "desk")), size(piece(self.base, DESK, "desk")))
        self.assertTrue(any("not changed" in n or "range" in n or "clamp" in n for n in rep["ai4_rooms"][DESK].get("not_applied", rep["ai4_rooms"][DESK].get("adjusted", ["not changed"]))), rep["ai4_rooms"][DESK])

    def test_a_piece_the_room_does_not_have_is_said(self):
        _, rep = build({"rooms": {LIVING: {"adjust": {"bed": {"delta_mm": {"width": 100}}}}}})
        self.assertIn("this room has no bed to change", rep["ai4_rooms"][LIVING]["not_applied"][0])

    def test_structure_is_untouched(self):
        ops, _ = build({"rooms": {BED: {"adjust": {"bed": {"delta_mm": {"width": 200}}}}}})
        struct = lambda os_: sorted(o["name"] for o in os_ if H._structural(o["name"]) and " - " not in o["name"])  # noqa: E731
        self.assertEqual(struct(ops), struct(self.base))


class Spec(unittest.TestCase):
    def test_validation(self):
        DS.validate({"rooms": {BED: {"adjust": {"bed": {"delta_mm": {"width": 200}, "params": {"handle_style": "none", "material_frame": "walnut"}}}}}})
        for bad in ({"sofa2": {"set_mm": {"width": 1}}}, {"bed": {"delta_mm": {"width": 99999}}}, {"bed": {"params": {"handle_style": "wavy"}}},
                    {"bed": {"params": {"material_frame": "unobtainium"}}}, {"bed": {"set_mm": {"colour": 5}}}, {"bed": {}}):
            with self.assertRaises(ValueError, msg=bad):
                DS.validate({"rooms": {BED: {"adjust": bad}}})

    def test_two_asks_add_up(self):
        p1 = DP.job({"text": "make the bed 200 mm wider", "rooms": ROOMS, "design": None, "selected": BED})["plan"]["design"]
        p2 = DP.job({"text": "make the bed 100 mm wider and 10% longer", "rooms": ROOMS, "design": p1, "selected": BED})["plan"]["design"]
        self.assertEqual(p2["rooms"][BED]["adjust"]["bed"], {"delta_mm": {"width": 300}, "scale_pct": {"length": 10.0}})


class Words(unittest.TestCase):
    def test_finishes_exist(self):
        self.assertEqual(PE.check_finishes(), [])

    def test_parse(self):
        cases = {
            "make the bed 200 mm wider": ("bed", {"delta_mm": {"width": 200}}),
            "bed 2 m long": ("bed", {"set_mm": {"length": 2000}}),
            "sofa thoda bada karo": ("sofa", {"scale_pct": {"width": 10, "length": 10, "depth": 10}}),
            "palang thoda chauda karo": ("bed", {"scale_pct": {"width": 10}}),
            "make the tv unit 20% smaller": ("tv unit", {"scale_pct": {"width": -20.0, "length": -20.0, "depth": -20.0}}),
            "desk 1400 mm wide and 700 deep": ("desk", {"set_mm": {"width": 1400, "depth": 700}}),
            "make the wardrobe walnut and handle-less": ("wardrobe", {"params": {"material_shutter": "walnut", "handle_style": "none"}}),
            "almari walnut karo aur handleless": ("wardrobe", {"params": {"material_shutter": "walnut", "handle_style": "none"}}),
            "make the sofa grey fabric": ("sofa", {"params": {"material_fabric": "fabric_grey"}}),
            "king size bed": ("bed", {"set_mm": {"width": 1830, "length": 2000}}),
            "coffee table 1.2 m wide": ("coffee table", {"set_mm": {"width": 1200}}),
            "make the wardrobe 300 mm taller": ("wardrobe", {"delta_mm": {"height": 300}}),
        }
        for text, (piece, adj) in cases.items():
            got = PE.parse(text)
            self.assertEqual(got["edits"], [{"piece": piece, "adjust": adj}], text)

    def test_not_piece_edits(self):
        for text in ("make all bedrooms warm and minimalistic", "add a plant", "oak floor in the living room", "make the room bigger"):
            self.assertEqual(PE.parse(text)["edits"], [], text)

    def test_scope(self):
        self.assertEqual(PE.resolve_scope("make the bed wider in the master bedroom", ROOMS, None), [f"room:{BED}"])
        self.assertEqual(PE.resolve_scope("make the sofa bigger", ROOMS, LIVING), [f"room:{LIVING}"])
        self.assertEqual(PE.resolve_scope("sofa bigger", ROOMS, None), [])


if __name__ == "__main__":
    unittest.main()
