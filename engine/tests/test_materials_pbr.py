"""Milestone A1: PBR material records (roughness / metallic for all, Poly Haven texture sets with true tile size)."""

import json
import unittest
from pathlib import Path

from architect_engine.furniture.finishes import FINISHES, PBR


class PbrRecordsTest(unittest.TestCase):
    def test_every_finish_has_pbr_values_and_textures_match_the_manifest(self):
        man = json.loads((Path(__file__).resolve().parents[1] / "architect_engine" / "textures.json").read_text(encoding="utf-8"))
        self.assertEqual(set(PBR), set(FINISHES))
        for fid, m in FINISHES.items():
            self.assertTrue(0 <= m["roughness"] <= 1 and m["metallic"] in (0, 1), fid)
            t = m.get("texture")
            if not t:
                continue
            self.assertEqual(t["tile_mm"], man["sets"][t["set"]]["tile_mm"], fid)
            self.assertEqual(t["license"], "CC0 1.0")
            if t["available"]:  # downloaded: every map is a real file
                self.assertEqual(set(t["maps"]), {"diff", "nor_gl", "rough"})
                self.assertTrue(all(Path(p).is_file() for p in t["maps"].values()), fid)
            else:
                self.assertNotIn("maps", t)
        self.assertEqual(sum("texture" in m for m in FINISHES.values()), 37)  # 27 (A1) + rug, curtain (A5) + 3 accent linens + 5 design-pass surfaces
        self.assertEqual(FINISHES["chrome"]["metallic"], 1)
        self.assertNotIn("texture", FINISHES["white_paint"])


if __name__ == "__main__":
    unittest.main()
