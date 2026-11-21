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
                # diff_src: the photo's own colour map when diff is the baked copy (tools/bake_finish_textures.py)
                self.assertEqual(set(t["maps"]) - {"diff_src"}, {"diff", "nor_gl", "rough"})
                self.assertEqual("diff_src" in t["maps"], t["baked"], fid)
                self.assertTrue(all(Path(p).is_file() for p in t["maps"].values()), fid)
            else:
                self.assertNotIn("maps", t)
        from architect_engine import bedroom_furn, bedroom_suite  # noqa: F401  (register the bedroom-39 finishes counted below)
        self.assertEqual(sum("texture" in m for m in FINISHES.values()), 73)  # +19 bedroom-39 finishes (2026-11-21 round 8: +1, the duvet skirt, the duvet weave fitted to the photo's hanging-cloth region; earlier +2, a second pillow cloth and the back-pad velvet, so each fitted colour has its own finish) carry a library scan (2026-11-16: 11 fabrics are the raw scan tinted to the finish colour, 3 keep the baked picture; bedroom_furn registers them on import); 37 Poly Haven + 14 ambientCG (2026-11-09) + 3 brushed metals (2026-11-15)
        self.assertEqual(FINISHES["chrome"]["metallic"], 1)
        self.assertNotIn("texture", FINISHES["white_paint"])

    def test_opencutlist_records(self):
        # OpenCutList material types: 1 solid wood, 2 sheet good, 5 hardware; floors / walls / stone carry none
        types = {fid: m["ocl"]["type"] for fid, m in FINISHES.items() if "ocl" in m}
        self.assertEqual(types["laminate_white"], 2)
        self.assertEqual(types["oak"], 1)
        self.assertEqual(types["brass"], 5)
        self.assertNotIn("white_paint", types)
        for fid, t in types.items():
            o = FINISHES[fid]["ocl"]
            self.assertTrue(o["description"].startswith("ARCHITECT AI: "), fid)
            if t in (1, 2):  # board / timber: thickness list in OpenCutList's "a;b;c" format, 18 mm (India carcass) present
                self.assertIn("18mm", o["std_thicknesses"].split(";"), fid)


if __name__ == "__main__":
    unittest.main()
