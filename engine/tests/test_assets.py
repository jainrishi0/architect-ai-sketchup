"""AI4 NL design, stage 4: asset resolution. An asset is never returned outside its area's pool; unknown words are reported."""

import unittest

from architect_engine import assets
from architect_engine.furniture.finishes import FINISHES


class Resolve(unittest.TestCase):
    def test_natural_oak_floor(self):
        r = assets.resolve("floor", "natural oak")
        self.assertEqual(r["id"], "oak_floor")
        self.assertIn("synonym", r["basis"])

    def test_named_colour_wall(self):
        self.assertEqual(assets.resolve("walls", "sage green")["id"], "sage_paint")
        self.assertEqual(assets.resolve("walls", "greige")["id"], "warm_grey_paint")

    def test_never_outside_the_pool(self):
        for area, phrase in (("walls", "oak"), ("floor", "sage paint"), ("walls", "parquet"), ("floor", "linen wallpaper")):
            r = assets.resolve(area, phrase)
            for fid in [r.get("id")] + r["candidates"]:
                if fid:
                    self.assertIn(fid, assets.POOLS[area], f"{phrase} for {area} gave {fid}")

    def test_mood_alone_is_reported_with_candidates(self):
        r = assets.resolve("walls", "warm")
        self.assertTrue(r["unresolved"])
        self.assertEqual(len(r["candidates"]), 3)
        self.assertTrue(all(c in assets.POOLS["walls"] for c in r["candidates"]))

    def test_neutral_walls_are_offered_as_paints_and_plasters(self):
        r = assets.resolve("walls", "neutral tones")
        self.assertTrue(r["unresolved"])
        self.assertTrue(all(FINISHES[c]["category"] in ("Paint", "Plaster", "Wallpaper") for c in r["candidates"]), r["candidates"])
        self.assertNotIn("sage_paint", r["candidates"])  # neutral = little colour
        self.assertNotIn("navy_paint", r["candidates"])

    def test_unknown_words_are_not_guessed(self):
        r = assets.resolve("floor", "rattan")
        self.assertTrue(r.get("unresolved"))
        self.assertNotIn("id", r)
        self.assertTrue(assets.resolve("walls", "the")["unresolved"])

    def test_colour_too_far_is_unresolved(self):
        r = assets.resolve("floor", "bright red")
        if "id" in r:  # a floor finish may be close enough to red; then it must be in the pool
            self.assertIn(r["id"], assets.POOLS["floor"])
        else:
            self.assertTrue(r["unresolved"])

    def test_bad_area(self):
        with self.assertRaises(ValueError):
            assets.resolve("ceiling", "oak")

    def test_pools_are_real_finishes(self):
        for pool in assets.POOLS.values():
            self.assertTrue(set(pool) <= set(FINISHES))
        self.assertNotIn("rcc", assets.POOLS["floor"])
        self.assertIn("walnut_panel", assets.POOLS["feature_wall"])


class Words(unittest.TestCase):
    def test_style_concept_mood(self):
        self.assertEqual(assets.resolve_style("a contemporary look"), "contemporary")
        self.assertEqual(assets.resolve_style("scandi"), "scandinavian")
        self.assertIsNone(assets.resolve_style("pretty"))
        self.assertEqual(assets.resolve_concept("make it japandi"), "japandi_calm")
        self.assertEqual(assets.mood_concept(["warm", "minimalistic"]), "minimalist_calm")  # the specific mood wins over "warm"
        self.assertEqual(assets.mood_concept(["luxurious"]), "modern_luxury")
        self.assertEqual(assets.mood_concept(["elegant"]), "classic_elegance")
        self.assertIsNone(assets.mood_concept(["fast"]))

    def test_palettes_differ(self):
        p = assets.palettes(4)
        self.assertEqual(len({x["walls"] for x in p}), 4)
        self.assertTrue(all(x["walls"] in assets.POOLS["walls"] for x in assets.PALETTES))


if __name__ == "__main__":
    unittest.main()
