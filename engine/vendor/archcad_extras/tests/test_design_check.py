import copy
import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.design_check import check_building, check_sheets, check_zoning, standards, summarise
from archcad.drawing import build_sheets
from archcad.layout import generate_spec
from archcad.parametric import apply_edits

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk.json").read_text(encoding="utf-8"))


def failures(spec):
    return [f for f in check_building(load_building(spec)) if f["status"] == "fail"]


class DesignCheckTests(unittest.TestCase):
    def test_benchmark_dining_width_is_flagged_and_an_edit_fixes_it(self):
        fails = [f for f in failures(SPEC) if not f["rule"].startswith(("zoning", "bath:"))]
        self.assertEqual([(f["subject"], f["measured"]) for f in fails], [("Dining", 2200.0)])
        fixed, _ = apply_edits(SPEC, ["Dining.depth_mm=2400@N"])
        self.assertEqual([f for f in failures(fixed) if not f["rule"].startswith(("zoning", "bath:"))], [])

    def test_benchmark_master_bedroom_without_an_attached_bath_is_flagged(self):
        # the pinned benchmark's only bath opens off the passage; the count rule wants the master's attached
        fails = [(f["subject"], f["rule"]) for f in failures(SPEC) if f["rule"].startswith("bath:")]
        self.assertEqual(fails, [("Bedroom 01", "bath: master bedroom has an attached bath")])

    def test_benchmark_entrance_into_passage_is_flagged_by_zoning(self):
        # the pinned benchmark enters through the bedroom passage; the generator no longer does
        rules = {(f["subject"], f["rule"]) for f in failures(SPEC) if f["rule"].startswith("zoning")}
        self.assertEqual(rules, {("Passage", "zoning: entrance opens into the public zone"),
                                 ("Bedroom 01", "zoning: master bedroom is the deepest bedroom"),
                                 # the front door looks straight down the passage at both bedroom doors and the bath door
                                 ("Bedroom 01", "zoning: bedroom door out of sight of the front door"),
                                 ("Bedroom 02", "zoning: bedroom door out of sight of the front door"),
                                 ("Common Bath", "zoning: toilet door out of sight of the entry, living and dining")})

    def test_generated_plan_keeps_the_intimacy_gradient(self):
        spec, report = generate_spec(BRIEF)
        b = load_building(spec)
        entrance = next(o for o in b.openings if o.kind == "door" and o.exterior)
        self.assertEqual(b.room(entrance.room).occupancy, "living")
        zoning = {f["rule"]: f for f in check_zoning(b)}
        self.assertEqual(zoning["zoning: master bedroom is the deepest bedroom"]["status"], "pass")
        self.assertGreaterEqual(zoning["zoning: private door distance from entrance"]["measured"], 3000)
        self.assertFalse([w for w in report["warnings"] if w.startswith("privacy")])

    def test_generated_3bhk_meets_every_encoded_minimum(self):
        spec, _ = generate_spec(BRIEF)
        self.assertEqual(failures(spec), [])

    def test_undersized_rooms_low_ceiling_and_poor_daylight_are_caught(self):
        spec = copy.deepcopy(SPEC)
        spec["storeys"][0]["ceiling_mm"] = 2600
        spec["openings"] = [o for o in spec["openings"] if o["name"] not in ("W06", "W07")]  # Bedroom 01 loses its windows
        rules = {(f["subject"], f["rule"].split(" ", 1)[1]) for f in failures(spec)}
        self.assertIn(("all habitable rooms", "habitable ceiling height"), rules)
        self.assertIn(("Bedroom 01", "daylight opening ratio"), rules)

    def test_all_sheet_text_plots_at_least_1_8_mm_at_standard_scales(self):
        for spec in (SPEC, generate_spec(BRIEF)[0]):
            fails = [f for f in check_sheets(build_sheets(spec)) if f["status"] == "fail"]
            self.assertEqual(fails, [])

    def test_every_rule_profile_cites_sources_and_confidence(self):
        data = standards()
        for name, profile in data["profiles"].items():
            self.assertTrue(profile["sources"], name)
            for section in ("rooms", "heights", "daylight"):
                for key in profile[section]:
                    self.assertTrue(any(k == f"{section}.{key}" or k == section for k in profile["confidence"]), f"{name} {section}.{key}")
        for key in ("line_widths_mm", "lettering_heights_mm", "scales", "layer_naming"):
            self.assertIn("confidence", data["drafting"][key])

    def test_summary_counts(self):
        s = summarise(check_building(load_building(SPEC)))
        self.assertEqual((s["failed"], s["passed"] + s["failed"]), (7, s["checked"]))


if __name__ == "__main__":
    unittest.main()
