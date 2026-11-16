import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.describe import describe
from archcad.design_check import check_accessibility, check_building, check_sheets, search_dimensions, severity, summarise
from archcad.drawing import build_sheets
from archcad.layout import generate_spec
from archcad.mep import electrical

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))


class SeverityAndQaTests(unittest.TestCase):
    def test_every_finding_has_a_severity_and_fire_is_critical(self):
        findings = check_building(load_building(SPEC))
        self.assertTrue(all("severity" in f for f in findings))
        self.assertEqual(severity("fire: exit door clear width"), "critical")
        self.assertEqual(severity("vastu: kitchen zone"), "minor")
        s = summarise(findings)
        self.assertEqual(sum(s["by_severity"].values()), s["failed"])

    def test_generated_sheets_have_no_duplicate_or_zero_length_lines(self):
        fails = [f for f in check_sheets(build_sheets(SPEC)) if f["rule"].startswith("drafting: duplicate") and f["status"] == "fail"]
        self.assertEqual(fails, [])


class SheetTests(unittest.TestCase):
    def test_bubble_diagram_and_plumbing_isometric_are_in_every_set(self):
        names = [s.name for s in build_sheets(SPEC)]
        self.assertIn("bubble-diagram", names)
        self.assertIn("plumbing-isometric", names)

    def test_site_plan_only_with_a_plot_and_far_is_reported(self):
        self.assertNotIn("site-plan", [s.name for s in build_sheets(SPEC)])
        brief, _, _ = describe("3 bhk on 40 by 60 feet plot", use_llm=False)
        spec, _ = generate_spec(brief)
        site = next(s for s in build_sheets(spec) if not s.name.startswith(("cover", "drawing-list")))  # first sheet after the cover and drawing lists
        self.assertEqual(site.name, "site-plan")
        texts = " ".join(str(e.values[3]) for e in site.entities if e.kind == "TEXT")
        self.assertIn("FAR / FSI", texts)


class ElectricalTests(unittest.TestCase):
    def test_voltage_drop_within_limits_and_lengths_estimated(self):
        for c in electrical(load_building(SPEC))["circuits"]:
            self.assertGreater(c["length_m"], 3)
            self.assertLessEqual(c["vd_pct"], c["vd_limit_pct"])


class AccessibilityAndSamplesTests(unittest.TestCase):
    def test_accessible_brief_widens_wet_room_doors(self):
        brief, intent, _ = describe("2 bhk for a wheelchair user", use_llm=False)
        self.assertTrue(intent["accessible"])
        spec, _ = generate_spec(brief)
        doors = [f for f in check_accessibility(load_building(spec)) if f["rule"] == "accessibility: door clear width"]
        self.assertTrue(doors)
        self.assertTrue(all(f["status"] == "pass" for f in doors))

    def test_studio_and_one_bhk_generate_full_sets(self):
        for text, beds in (("studio apartment", 0), ("1 bhk flat", 1)):
            brief, _, _ = describe(text, use_llm=False)
            spec, _ = generate_spec(brief)
            b = load_building(spec)
            self.assertEqual(sum(r.occupancy == "sleeping" for r in b.rooms), beds)
            self.assertGreaterEqual(len(build_sheets(spec)), 30)

    def test_dimension_search(self):
        self.assertTrue(search_dimensions("door bath"))
        self.assertEqual(search_dimensions("no such thing"), [])


class HeatFloorToiletTests(unittest.TestCase):
    def test_heat_load_grows_with_glass_and_roof(self):
        from archcad.mep import heat_load, hvac
        b = load_building(SPEC)
        living = b.room("Living")
        self.assertGreater(heat_load(b, living, top_floor=True), heat_load(b, living, top_floor=False))
        for u in hvac(b)["units"]:
            self.assertGreater(u["calc_tr"], 0.3)

    def test_flooring_and_toilet_detail_sheets(self):
        names = [s.name for s in build_sheets(SPEC)]
        self.assertIn("flooring-layout", names)
        self.assertTrue(any(n.startswith("toilet-detail-") for n in names))


class ProfessionalContentTests(unittest.TestCase):
    def test_floor_plan_has_grids_room_numbers_levels_and_resolved_sheet_references(self):
        sheets = build_sheets(SPEC)
        numbers = {s.name: s.number for s in sheets}
        plan = next(s for s in sheets if s.name == "floor-plan")
        texts = [str(e.values[3]) for e in plan.entities if e.kind == "TEXT"]
        self.assertTrue(any(e.layer == "A-GRID" for e in plan.entities))
        self.assertIn("01", texts)
        self.assertTrue(any(t.startswith("FFL") for t in texts))
        self.assertIn(numbers["section-1"], texts)
        self.assertIn(numbers["interior-elevations-kitchen"], texts)
        self.assertFalse(any("{sheet:" in str(e.values[3]) for s in sheets for e in s.entities if e.kind == "TEXT"))

    def test_service_zone_wet_cluster_and_circulation_are_checked(self):
        from archcad.design_check import check_zoning, zone_of
        self.assertEqual(zone_of("kitchen"), "service")
        rules = {f["rule"] for f in check_zoning(load_building(SPEC))}
        for r in ("zoning: service room not reached through a private room", "zoning: wet rooms cluster round one stack",
                  "zoning: circulation share of the carpet area", "zoning: kitchen adjoins utility (essential)"):
            if "utility" in r:
                continue  # the benchmark has no utility room
            self.assertIn(r, rules)


if __name__ == "__main__":
    unittest.main()
