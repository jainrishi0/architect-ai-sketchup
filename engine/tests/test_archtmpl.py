"""archtmpl skills (MIT) wired into ARCHITECT AI: KB chunks, plan_review route / extract checks, interior_review checks."""

import unittest

from architect_engine import interior_review as IR, plan_review as PR
from architect_engine.interior_kb import kb
from architect_engine.rect_plan import Plan


def plan(doors, windows=(), shafts=(), passages=()):
    rooms = {"FOY": ("Foyer", "hall", "public", 0, 0, 2000, 2000), "LIV": ("Living", "living", "public", 2000, 0, 5000, 4000),
             "BR1": ("Bed 1", "bedroom", "private", 0, 2000, 2000, 4000), "BR2": ("Bed 2", "bedroom", "private", 0, 4000, 2000, 6000),
             "KIT": ("Kitchen", "kitchen", "service", 2000, 4000, 4000, 6000)}
    return Plan("t", 5000, 6000, rooms, doors, list(passages), list(windows), shafts=shafts)


class Kb(unittest.TestCase):
    def test_all_23_chunks_load_with_the_source_tag(self):
        cs = [c for c in kb.chunks() if c["id"].startswith("at-")]
        self.assertEqual(len(cs), 23)
        self.assertTrue(all(c["source"].startswith("archtmpl:") and c["source"].endswith("MIT") for c in cs))
        self.assertTrue(kb.verify()["ok"])

    def test_retrieval_finds_them(self):
        self.assertIn("at-design-ceiling", [c["id"] for c in kb.retrieve("ceiling beam duct height")])
        self.assertIn("at-circulation-study", [c["id"] for c in kb.retrieve("guest route through bedroom")])


class Routes(unittest.TestCase):
    def ids(self, rs):
        return {a["id"]: a for a in rs}

    def test_public_route_crossing_a_bedroom_is_flagged(self):
        # kitchen only reached through bedroom 2, which is only reached through bedroom 1: both journeys cross sleeping rooms
        doors = [("D1", "OUT", "FOY", 0, 0), ("D2", "FOY", "LIV", 0, 0), ("D3", "FOY", "BR1", 0, 0), ("D4", "BR1", "BR2", 0, 0), ("D5", "BR2", "KIT", 0, 0)]
        a = self.ids(PR.circulation_routes(plan(doors), "FOY"))
        self.assertFalse(a["adv:public-route"]["ok"])
        self.assertIn("Kitchen", a["adv:public-route"]["detail"])
        self.assertFalse(a["adv:bedroom-through-bedroom"]["ok"])
        self.assertIn("Bed 2", a["adv:bedroom-through-bedroom"]["detail"])
        self.assertTrue(all(x["explained"] for x in a.values()))  # a miss carries numbers, cause and fix: no score cost

    def test_clean_plan_passes(self):
        doors = [("D1", "OUT", "FOY", 0, 0), ("D2", "FOY", "LIV", 0, 0), ("D3", "FOY", "BR1", 0, 0), ("D4", "LIV", "BR2", 0, 0), ("D5", "LIV", "KIT", 0, 0)]
        self.assertTrue(all(a["ok"] for a in PR.circulation_routes(plan(doors), "FOY")))

    def test_wet_room_extract_needs_a_window_or_shaft(self):
        doors = [("D1", "OUT", "FOY", 0, 0)]
        self.assertFalse(PR.wet_room_extract(plan(doors))["ok"])
        self.assertTrue(PR.wet_room_extract(plan(doors, windows=[("KIT", 3000, 6000, 900)]))["ok"])
        self.assertTrue(PR.wet_room_extract(plan(doors, shafts=[("KIT", 0, 0, 1, 1)]))["ok"])

    def test_real_options_carry_the_new_checks(self):
        from tests.test_plan_review import options
        prog, opts = options()
        got = {a["id"] for a in PR.review_option(opts[0], prog)["advisory"]}
        for want in ("adv:public-route", "adv:bedroom-through-bedroom", "adv:wet-room-extract"):
            self.assertIn(want, got)


class Interior(unittest.TestCase):
    def test_ceiling_beam_governs_and_height_is_stated(self):
        r = IR.ceiling_check(2900, 150, beam_mm=400)
        self.assertEqual((r["governing"], r["height_mm"], r["ok"]), ("beam", 2500, False))
        self.assertTrue(IR.ceiling_check(3000, 150)["ok"])
        self.assertFalse(IR.ceiling_check(2700, 150, beam_mm=400)["ok"])  # 2300 left is under the 2400 habitable minimum

    def test_duct_needs_drop_plus_services_void(self):
        self.assertFalse(IR.ceiling_check(3000, 250, duct_mm=200)["ok"])
        self.assertTrue(IR.ceiling_check(3000, 400, duct_mm=200)["ok"])

    def test_lighting_layers(self):
        self.assertEqual(IR.lighting_layers(["downlight"], "kitchen")["missing"], ["task"])
        self.assertTrue(IR.lighting_layers(["downlight", "under_cabinet"], "kitchen")["ok"])
        self.assertEqual(IR.lighting_layers(["cove"], "living")["missing"], ["accent"])

    def test_millwork_wall_unit_gap_and_swing(self):
        self.assertFalse(IR.millwork_check("wall unit", 1300, 700, counter_mm=850)["ok"])  # 450 over the counter, under 600
        self.assertTrue(IR.millwork_check("wall unit", 1450, 700, counter_mm=850)["ok"])
        self.assertFalse(IR.millwork_check("wardrobe", 0, 2100, door_open_into="the bedroom door")["ok"])

    def test_review_room_and_job(self):
        room = {"type": "kitchen", "slab_mm": 3000, "drop_mm": 150, "light_kinds": ["downlight"], "units": [{"kind": "wall unit", "mount_mm": 1450, "height_mm": 700, "counter_mm": 850}]}
        r = IR.review_room(room)
        self.assertFalse(r["ok"])  # no task light
        from architect_engine import server
        self.assertIn("interior.review", server.KINDS)


if __name__ == "__main__":
    unittest.main()
