"""Milestone A1: PBR material records (roughness / metallic for all, Poly Haven texture sets with true tile size)."""

import json
import unittest
from pathlib import Path

from architect_engine.furniture.finishes import FINISHES, PBR


class PbrRecordsTest(unittest.TestCase):
    def test_every_finish_has_pbr_values_and_textures_match_the_manifest(self):
        here = Path(__file__).resolve().parents[1] / "architect_engine"
        man = {"sets": {}}
        for name in ("textures.json", "textures_acg.json"):  # Poly Haven, ambientCG
            m = json.loads((here / name).read_text(encoding="utf-8"))
            man["sets"].update({k: {**v, "source": m["source"]} for k, v in m["sets"].items()})
        self.assertEqual(set(PBR), set(FINISHES))
        for fid, m in FINISHES.items():
            self.assertTrue(0 <= m["roughness"] <= 1 and m["metallic"] in (0, 1), fid)
            t = m.get("texture")
            if not t:
                continue
            self.assertEqual(t["tile_mm"], man["sets"][t["set"]]["tile_mm"], fid)
            self.assertEqual((t["license"], t["source"]), ("CC0 1.0", man["sets"][t["set"]]["source"]), fid)
            if t["available"]:  # downloaded: every map is a real file
                self.assertEqual(set(t["maps"]), {"diff", "nor_gl", "rough"})
                self.assertTrue(all(Path(p).is_file() for p in t["maps"].values()), fid)
            else:
                self.assertNotIn("maps", t)
        self.assertEqual(sum("texture" in m for m in FINISHES.values()), 51)  # 37 Poly Haven + 14 ambientCG (2026-11-09)
        self.assertEqual(FINISHES["chrome"]["metallic"], 1)
        self.assertNotIn("texture", FINISHES["white_paint"])


if __name__ == "__main__":
    unittest.main()
