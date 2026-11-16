import unittest

from archcad.building import load_building
from archcad.commercial import from_text
from archcad.describe import describe
from archcad.design_check import check_building
from archcad.interiors import fixtures
from archcad.layout import generate_spec
from archcad.rules import check_rules, clear_in_front, find, rule, rule_base, side_clear, value


def _building(text):
    brief, _, _ = describe(text, use_llm=False)
    spec, _ = generate_spec(brief)
    return [load_building(lv) for lv in (spec.get("levels") or [spec])]


class RuleBaseTests(unittest.TestCase):
    def test_every_rule_is_complete_and_sourced(self):
        rules = rule_base()
        self.assertGreaterEqual(len(rules), 130)
        for r in rules.values():
            with self.subTest(r["id"]):
                self.assertTrue(r["statement"] and r["topic"] and r["sources"])
                self.assertIn(r["status"], ("checked", "generated", "reference"))
                self.assertIn(r["region"].split("/")[0], ("IN", "INTL", "INTL-US", "INTL-EU", "GUIDE"))

    def test_lookup_and_search(self):
        self.assertEqual(value("bed.side_min"), 600)
        self.assertEqual(rule("bath.wc_side")["topic"], "bathroom")
        self.assertIn("wardrobe.front_min", [r["id"] for r in find("wardrobe front")])
        self.assertTrue(all(r["topic"] == "plumbing" for r in find("stack", topic="plumbing")))

    def test_every_topic_the_owner_listed_has_rules(self):
        topics = {r["topic"] for r in rule_base().values()}
        for t in ("bedroom", "living", "dining", "kitchen", "bathroom", "circulation", "furniture", "flooring", "ceiling",
                  "hvac", "plumbing", "electrical", "lighting", "drafting", "structure", "hospitality", "commercial"):
            self.assertIn(t, topics)


class ClearanceTests(unittest.TestCase):
    CASES = ("1 bhk flat", "2 bhk flat", "3 bhk house", "4 bhk house", "2 bhk house on 30x50 plot",
             "3 bhk house on 40x60 plot", "4 bhk house on 50x80 plot", "3 bhk duplex on 30x40 plot")

    def test_enforced_rules_pass_on_generated_houses(self):
        for text in self.CASES:
            for b in _building(text):
                fails = [(f["subject"], f["rule_id"], f["measured"]) for f in check_rules(b) if f["status"] == "fail"]
                self.assertEqual(fails, [], text)

    def test_rules_are_measured_not_vacuous(self):
        seen = set()
        for text in self.CASES[:4]:
            for b in _building(text):
                seen |= {f["rule_id"] for f in check_rules(b)}
        for rid in ("bed.side_min", "wardrobe.front_min", "bath.wc_side", "bath.wc_front", "bath.basin_front",
                    "bath.shower_min", "bedroom.door_min", "bath.door_min", "door.main_min", "kitchen.sink_hob_min"):
            self.assertIn(rid, seen)

    def test_bed_keeps_600_beside_it_and_wardrobe_750_in_front(self):
        for b in _building("3 bhk house on 40x60 plot"):
            fs = fixtures(b)
            for room in (x for x in b.rooms if x.occupancy == "sleeping"):
                mine = [f for f in fs if f.room == room.name and f.z0 == 0]
                for f in mine:
                    others = [o.rect for o in mine if o is not f and o.kind != "side-table"]
                    if f.kind == "bed":
                        self.assertGreaterEqual(max(side_clear(f, room.rect, others)), 599, room.name)
                    if f.kind == "wardrobe":
                        self.assertGreaterEqual(clear_in_front(f, room.rect, others), 749, room.name)

    def test_powder_room_has_no_shower_and_a_hand_basin(self):
        (b,) = _building("4 bhk house")
        powder = [f for f in fixtures(b) if f.room == "Powder Room"]
        self.assertNotIn("shower", [f.kind for f in powder])
        basin = next(f for f in powder if f.kind == "basin")
        self.assertEqual(sorted((round(basin.rect.w), round(basin.rect.h))), [400, 450])

    def test_design_check_includes_the_rule_findings(self):
        (b,) = _building("2 bhk flat")
        self.assertTrue(any(f.get("rule_id") == "bed.side_min" for f in check_building(b)))

    def test_commercial_buildings_run_without_house_rules(self):
        spec, _ = from_text("hotel floor with 20 rooms")
        ids = {f["rule_id"] for f in check_rules(load_building(spec))}
        self.assertNotIn("bedroom.door_min", ids)
        self.assertIn("bath.wc_front", ids)


class RecommendationTests(unittest.TestCase):
    def test_recommendations_are_reported_as_advice_never_failures(self):
        from archcad.rules import _free_run
        from archcad.building import Rect
        self.assertEqual(_free_run(Rect(0, 0, 3000, 600), [Rect(500, 0, 1100, 600), Rect(2000, 0, 2600, 600)]), 900)
        for text in ("3 bhk house on 40x60 plot", "2 bhk flat", "4 bhk duplex on 40x60 plot"):
            for b in _building(text):
                found = check_rules(b)
                ids = {f["rule_id"] for f in found}
                self.assertTrue({"bed.side_rec", "bedroom.width_min"} <= ids, ids)  # every level has a bedroom; kitchens and wardrobes vary
                for f in found:
                    if f["rule_id"] in ("bed.side_rec", "wardrobe.front_rec", "bedroom.width_min", "kitchen.prep_run",
                                        "bath.wc_shower_gap", "furn.desk_behind", "bed.twin_gap"):
                        self.assertIn(f["status"], ("pass", "advice"))
                    if f["rule_id"] == "stair.headroom":
                        self.assertEqual(f["status"], "pass", f)


class ResearchRuleTests(unittest.TestCase):
    def test_conflicting_values_stay_region_tagged(self):
        for rid in ("bath.shower_drop_range", "bath.threshold_drop", "plumb.drain_gradient", "fire.refuge", "elec.point_heights"):
            r = rule(rid)
            self.assertTrue(r["sources"] and r["region"])
        self.assertEqual(value("plumb.drain_gradient")["100"], 57)
        self.assertEqual(value("elec.switch_height"), [1200, 1350])

    def test_primary_text_values(self):
        # values read from the BIS / MoHUA texts themselves, with clause numbers in the statement
        self.assertEqual(value("bath.area_min"), [1.8, 1.1, 2.8])  # NBC Part 3 cl. 12.4.2
        self.assertEqual(value("plumb.drain_gradient")["150"], 100)  # IS 1742 cl. 4.6.1.2
        self.assertIn("cl. 12.2.2", rule("room.habitable_min")["statement"])
        for rid in ("room.loft", "bath.ventilation", "elec.socket_heights", "elec.socket_schedule", "elec.geyser_switch"):
            self.assertIn("NBC 2016", rule(rid)["statement"], rid)
        self.assertNotIn("summaries", " ".join(r["statement"] for r in rule_base().values()))

    def test_nbc_widths_and_office_counts(self):
        # NBC Part 3 widths are checked as advice on every wet room, kitchen and bedroom; office WCs use Part 9 Table 1
        self.assertEqual(value("toilet.office_counts")["wc_women"], 15)
        found = [f for b in _building("3 bhk house on 40x60 plot") for f in check_rules(b) if f["rule_id"] == "room.width_min"]
        self.assertGreaterEqual(len(found), 6)
        self.assertTrue(all(f["status"] in ("pass", "advice") for f in found))
        need = [f["required"] for f in found if f["subject"].lower().startswith("kitchen")]
        self.assertEqual(need, [1800])

    def test_long_rooms_get_two_fans(self):
        from archcad.building import Rect
        from archcad.mep import fan_points
        class R:  # minimal room stand-in
            def __init__(self, w, h, occ):
                self.rect, self.occupancy = Rect(0, 0, w, h), occ
        self.assertEqual(fan_points(R(4000, 3500, "sleeping")), [(2000, 1750)])
        self.assertEqual(fan_points(R(7000, 4000, "living")), [(1750, 2000), (5250, 2000)])
        self.assertEqual(fan_points(R(7000, 4000, "kitchen")), [])

    def test_minimum_areas_reported_as_advice(self):
        (b,) = _building("2 bhk flat")
        found = [f for f in check_rules(b) if f["rule_id"] in ("room.habitable_min", "room.kitchen_min")]
        self.assertTrue(found)
        self.assertTrue(all(f["status"] in ("pass", "advice") for f in found))


class RuleDrivenDrawingTests(unittest.TestCase):
    """Rules that change what is drawn: ceiling drops, wet-floor steps and the switch board schedule."""

    @classmethod
    def setUpClass(cls):
        from archcad.drawing import build_sheets
        brief, _, _ = describe("3 bhk house on 40x60 plot", use_llm=False)
        spec, _ = generate_spec(brief)
        cls.b = load_building(spec)
        cls.sheets = {sh.name: sh for sh in build_sheets(spec)}

    def _texts(self, name):
        return [str(e.values[3]) for e in self.sheets[name].entities if e.kind == "TEXT"]

    def test_ceiling_drop_comes_from_the_rule_base(self):
        from archcad.drawing import ceiling_drop
        drops = value("ceil.drop_by_room")
        for room in self.b.rooms:
            if room.occupancy == "living":
                self.assertEqual(ceiling_drop(self.b, room), drops["living"])
            if room.occupancy == "sleeping" and "master" in room.name.lower():
                self.assertEqual(ceiling_drop(self.b, room), drops["master"])
        texts = self._texts("reflected-ceiling-plan")
        self.assertTrue(any(f"GYP. DROP {drops['living']} FROM SLAB" in t for t in texts))
        self.assertTrue(any("CEILING FAN" in t for t in texts))

    def test_wet_rooms_step_down_25_and_showers_50(self):
        texts = self._texts("flooring-layout")
        self.assertTrue(any(t.startswith("FFL") and "-0.025" in t for t in texts), texts[:20])
        self.assertTrue(any(t.startswith("SH ") and t.endswith("-0.050") for t in texts))
        self.assertFalse(any("-0.012" in t for t in texts))

    def test_wardrobe_elevation_names_its_zones_and_draws_the_loft(self):
        from archcad.drawing import wardrobe_loft
        lo, hi = value("furn.wardrobe_internals")["loft"]
        loft = wardrobe_loft(self.b)
        self.assertTrue(loft == 0 or lo <= loft <= hi)
        texts = self._texts("joinery-shop-drawings")
        for zone in ("DRAWERS", "HANGING", "SHELVES") + (("LOFT",) if loft else ()):
            self.assertIn(zone, texts)

    def test_every_switch_point_is_numbered_and_scheduled(self):
        from archcad.drawing import switch_boards
        rows = switch_boards(self.b)
        self.assertEqual([r[0] for r in rows], [f"SB{i + 1}" for i in range(len(rows))])
        plan, sched = self._texts("lighting-plan"), self._texts("switch-board-schedule")
        for sb, room, items, plate, height in rows:
            self.assertIn(sb, plan)
            self.assertIn(sb, sched)
            self.assertIn("LIGHT", items)
            self.assertTrue(plate.endswith(" M") and height.endswith(" AFF"))
        bed = next(r for r in rows if "BEDROOM" in r[1])
        self.assertIn("FAN + REGULATOR", bed[2])
        bath = next(r for r in rows if "BATH" in r[1] or "TOILET" in r[1])
        self.assertIn("EXHAUST FAN", bath[2])
        self.assertNotIn("FAN + REGULATOR", bath[2])


if __name__ == "__main__":
    unittest.main()
