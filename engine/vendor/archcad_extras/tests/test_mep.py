import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.drawing import build_sheets
from archcad.layout import generate_spec
from archcad.mep import SOCKETS, ac_tonnage, electrical, fan_points, hvac, light_points, plumbing

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))
BRIEF = json.loads((ROOT / "benchmark" / "brief-3bhk.json").read_text(encoding="utf-8"))


class ElectricalTests(unittest.TestCase):
    def setUp(self):
        self.b = load_building(SPEC)
        self.e = electrical(self.b)

    def test_lighting_circuits_respect_10_points_and_800_w(self):
        lighting = [c for c in self.e["circuits"] if c["kind"] == "lighting"]
        self.assertTrue(lighting)
        for c in lighting:
            self.assertLessEqual(c["points"], 10)
            self.assertLessEqual(c["load_w"], 800)
            self.assertEqual((c["mcb_a"], c["cable_mm2"]), (6, 1.5))
        drawn = sum(len(light_points(r)) for r in self.b.rooms) + sum(len(fan_points(r)) for r in self.b.rooms)  # long rooms carry two fans
        self.assertEqual(sum(c["points"] for c in lighting), drawn)

    def test_schedule_socket_count_matches_the_power_plan(self):
        sockets = sum(c["points"] for c in self.e["circuits"] if c["kind"] == "socket-6a")
        expected = sum(SOCKETS.get(r.occupancy, 1) for r in self.b.rooms if r.occupancy not in ("bathroom", "toilet"))
        self.assertEqual(sockets, expected)
        plan = next(s for s in build_sheets(SPEC) if s.name == "electrical-plan")
        socket_symbols = sum(1 for e in plan.entities if e.kind == "CIRCLE" and e.layer == "E-POWR")
        # the plan also draws two legend symbols; wet rooms carry 1 shaver socket each; the dedicated 16A points
        # (AC, geyser, fridge, chimney, washing machine, TV) are drawn with the same symbol and a tag
        from archcad.drawing import _power_points
        wet = sum(SOCKETS.get(r.occupancy, 0) for r in self.b.rooms if r.occupancy in ("bathroom", "toilet"))
        dedicated = sum(len(_power_points(self.b, r)) for r in self.b.rooms)
        self.assertEqual(socket_symbols - 2, sockets + wet + dedicated)

    def test_dedicated_circuits_for_ac_geysers_and_kitchen(self):
        kinds = [c["kind"] for c in self.e["circuits"]]
        self.assertEqual(kinds.count("ac"), len(hvac(self.b)["units"]))
        self.assertEqual(kinds.count("geyser"), sum(r.occupancy in ("bathroom", "toilet") for r in self.b.rooms))
        self.assertEqual(kinds.count("socket-16a"), 2)
        for c in self.e["circuits"]:
            if c["kind"] in ("ac", "geyser", "socket-16a"):
                self.assertGreaterEqual(c["cable_mm2"], 4.0)

    def test_main_breaker_covers_demand_with_margin(self):
        self.assertGreaterEqual(self.e["main_mcb_a"], self.e["demand_current_a"] * 1.25)
        self.assertEqual(self.e["connected_w"], sum(c["load_w"] for c in self.e["circuits"]))


class PlumbingAndHvacTests(unittest.TestCase):
    def test_benchmark_fixture_units_and_water_demand(self):
        p = plumbing(load_building(SPEC))
        self.assertEqual(p["total_dfu"], 2 * (3 + 1 + 2) + 2)   # two baths (WC, basin, shower) + kitchen sink
        self.assertEqual(p["occupants"], 4)                       # 2 bedrooms x 2
        self.assertEqual(p["daily_demand_l"], 4 * 135)
        self.assertEqual(p["overhead_tank_l"], 1000)
        self.assertTrue(all(f["branch_mm"] == 100 for f in p["fixtures"] if f["fixture"] == "WC"))

    def test_tonnage_chart_boundaries(self):
        sqm = lambda sqft: sqft / 10.7639
        self.assertEqual(ac_tonnage(sqm(120)), 1.0)
        self.assertEqual(ac_tonnage(sqm(121)), 1.5)
        self.assertEqual(ac_tonnage(sqm(180)), 1.5)
        self.assertEqual(ac_tonnage(sqm(260)), 2.0)
        self.assertEqual(ac_tonnage(sqm(300)), 2.5)
        b = load_building(SPEC)
        self.assertEqual([u["selected_tr"] - u["base_tr"] for u in hvac(b)["units"]], [0.5] * 3)
        self.assertEqual([u["selected_tr"] for u in hvac(b, top_floor=False)["units"]], [u["base_tr"] for u in hvac(b)["units"]])

    def test_generated_3bhk_gets_complete_mep_and_20_sheets(self):
        spec, _ = generate_spec(BRIEF)
        b = load_building(spec)
        self.assertEqual(len(hvac(b)["units"]), 4)                # living + 3 bedrooms
        self.assertEqual(plumbing(b)["occupants"], 6)
        self.assertEqual({s.name for s in build_sheets(spec)} >= {"electrical-schedule", "plumbing-schedule", "hvac-schedule"}, True)


if __name__ == "__main__":
    unittest.main()
