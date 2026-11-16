import unittest

from archcad.describe import _clean, describe, parse_rules, to_brief
from archcad.layout import generate_spec


class DescribeTests(unittest.TestCase):
    def test_rules_parser_reads_bhk_plot_facing_vastu_and_extras(self):
        i = parse_rules("Create a 3BHK apartment on a 40 by 60 feet plot, east facing, as per vastu, with a pooja room")
        self.assertEqual((i["bhk"], i["plot_width"], i["plot_depth"], i["unit"], i["facing"], i["floors"], i["vastu"]),
                         (3, 40.0, 60.0, "ft", "E", 1, True))
        self.assertEqual(i["extras"], ["pooja"])
        self.assertEqual(parse_rules("duplex 4 bhk on 12 x 18 m")["floors"], 2)

    def test_model_output_is_validated(self):
        i = _clean({"bhk": "nine", "floors": 7, "facing": "north-east", "extras": ["pool", "study"], "plot_width": -3})
        self.assertEqual((i["bhk"], i["floors"], i["facing"], i["extras"], i["plot_width"]), (2, 2, "N", ["study"], None))

    def test_plot_becomes_buildable_footprint_after_setbacks(self):
        brief = to_brief(parse_rules("3 bhk on 40 x 60 ft plot"))
        fp = brief["footprint"]
        sb = brief["plot"]["setbacks_mm"]  # plot > 150 m2: front 12 %, rear 8 % of the depth, 8 % of the width each side
        self.assertEqual((sb["front"], sb["rear"], sb["side"], sb["sides"]), (2200, 1450, 1000, 2))
        self.assertLessEqual(fp["width_mm"], 40 * 304.8 - 2 * sb["side"])
        self.assertLessEqual(fp["depth_mm"], 60 * 304.8 - sb["front"] - sb["rear"])
        small = to_brief(parse_rules("2 bhk on 25 x 40 ft plot"))["plot"]["setbacks_mm"]  # 93 m2: one side only
        self.assertEqual((small["front"], small["rear"], small["sides"]), (900, 700, 1))
        spec, _ = generate_spec(brief)
        self.assertEqual(spec["footprint"]["width_mm"], fp["width_mm"])

    def test_without_ollama_the_rules_parser_is_used(self):
        brief, intent, source = describe("2 bhk flat", use_llm=False)
        self.assertEqual(source, "rules")
        self.assertEqual(sum(r["occupancy"] == "sleeping" for r in brief["rooms"]), 2)

    def test_duplex_description_makes_two_levels(self):
        brief, _, _ = describe("duplex 4 bhk house on 12 x 18 m plot with study", use_llm=False)
        self.assertEqual(len(brief["levels"]), 2)
        spec, _ = generate_spec(brief)
        self.assertEqual(len(spec["levels"]), 2)


if __name__ == "__main__":
    unittest.main()
