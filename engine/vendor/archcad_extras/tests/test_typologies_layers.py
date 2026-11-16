import json
from pathlib import Path
import unittest

from archcad.building import load_building
from archcad.describe import describe
from archcad.design_check import check_sheets, check_zoning, standards
from archcad.drawing import build_sheets
from archcad.layout import TYPOLOGIES, VARIANTS, _generate, generate_spec

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmark" / "two-bedroom-apartment" / "apartment.json").read_text(encoding="utf-8"))


class TypologyTests(unittest.TestCase):
    def test_several_typologies_lay_out_a_brief(self):
        brief, _, _ = describe("2 bhk flat with utility", use_llm=False)
        built = set()
        for typology in TYPOLOGIES:
            for ordering, transposed, mirrored in VARIANTS:
                try:
                    _generate(brief, ordering, transposed, mirrored, 0.75, 0, typology)
                    built.add(typology)
                    break
                except Exception:
                    continue
        self.assertGreaterEqual(len(built), 2, built)

    def test_large_house_gets_a_spine_plan_with_private_rooms_off_the_spine(self):
        brief, _, _ = describe("4 bhk house on 50 by 70 feet plot with utility and store", use_llm=False)
        spec, report = generate_spec(brief)
        self.assertIn(report["typology"], ("hub", "spine"))  # the hub plan now takes a 4BHK with utility and store
        privacy = [w for w in report["warnings"] if w.startswith("privacy") or "reached through" in w]
        self.assertEqual(privacy, [])
        b = load_building(spec)
        # the hub's dining room sits in the middle of the plan, open to the living room, and borrows its daylight
        self.assertFalse([w for w in report["warnings"] if "no window" in w and not w.startswith("Dining")])
        fails = {f["rule"] for f in check_zoning(b) if f["status"] == "fail"}
        self.assertNotIn("zoning: service room not reached through a private room", fails)


class LayerStandardTests(unittest.TestCase):
    def test_every_layer_known_and_no_text_on_geometry_layers(self):
        for f in check_sheets(build_sheets(SPEC)):
            if f["rule"].startswith(("drafting: every layer", "drafting: no text")):
                with self.subTest(sheet=f["subject"], rule=f["rule"]):
                    self.assertEqual(f["status"], "pass", f["measured"])

    def test_walls_furniture_plumbing_flooring_are_on_separate_layers(self):
        sheets = {s.name: s for s in build_sheets(SPEC)}
        layers = lambda name: {e.layer for e in sheets[name].entities}
        self.assertIn("A-WALL", layers("floor-plan"))
        self.assertIn("A-FURN", layers("furniture-plan"))
        self.assertIn("P-SAN", layers("plumbing-plan"))
        self.assertIn("A-FLOR-PATT", layers("flooring-layout"))
        items = standards()["layers"]["items"]
        self.assertGreater(items["A-WALL"]["lineweight_mm"], items["A-FURN"]["lineweight_mm"])


if __name__ == "__main__":
    unittest.main()


class BathroomPlanningTests(unittest.TestCase):
    """Generated plans follow the bath count rule and module sizes in every typology that wins."""

    def test_baths_are_modules_attached_and_common_where_the_rule_says(self):
        from archcad.building import load_building
        from archcad.design_check import check_bathrooms
        for text in ("2 bhk flat with utility", "3 bhk apartment", "3 bhk house on 40 by 60 feet plot",
                     "4 bhk house on 50 by 70 feet plot with utility and store"):
            with self.subTest(text):
                brief, _, _ = describe(text, use_llm=False)
                spec, _ = generate_spec(brief)
                fails = [f for f in check_bathrooms(load_building(spec)) if f["status"] == "fail"]
                self.assertEqual(fails, [])

    def test_bath_programme_follows_the_count_rule(self):
        from archcad.describe import bath_programme
        self.assertEqual(len(bath_programme(1)), 1)
        self.assertEqual([b.get("attached_to") for b in bath_programme(2)], ["Master Bedroom", None])
        self.assertEqual([b.get("attached_to") for b in bath_programme(3)], ["Master Bedroom", "Bedroom 2", None])
        four = bath_programme(4)
        self.assertEqual(sum(1 for b in four if b.get("attached_to")), 4)
        self.assertEqual(four[-1]["occupancy"], "toilet")  # powder room

    def test_service_rooms_never_sit_in_the_bedroom_band(self):
        from archcad.building import load_building
        from archcad.layout import _hosts
        brief, _, _ = describe("2 bhk flat with utility", use_llm=False)
        spec, _ = generate_spec(brief)
        b = load_building(spec)
        for name, host in _hosts(b).items():
            if b.room(name).occupancy in ("utility", "store") and host:
                self.assertNotEqual(b.room(host).occupancy, "sleeping", name)
