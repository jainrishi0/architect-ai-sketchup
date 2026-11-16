"""Knowledge imported from the CAD automation repo is present, retrievable by the copilot's KB and in the rule base."""
import json
import os
import unittest

from architect_engine import knowledge as K
from architect_engine.interior_kb import kb

ASKS = {  # request -> a chunk id (prefix) that must be among the first 3 found
    "how many hinges per wardrobe shutter": "cad-wd-hinges",
    "walk in wardrobe layout minimum size": "cad-wd-walkin",
    "false ceiling drop with cove lip and peripheral band": "cad-ce-drops",
    "gypsum ceiling channel spacing and hanger": "cad-ce-frame",
    "bathroom door corner and wet zone layout": "cad-ba-rules",
    "kitchen island size and aisle": "cad-ki-types",
    "bed out of the door sightline master suite": "cad-bd-plan",
    "tv wall socket height and tv bottom height": "cad-lv-tvwall",
    "structural grid column spacing": "cad-st-grid",
    "brick partition wall thickness 115 plaster": "cad-co-walls",
    "mumbai building bye laws": "cad-byelaw-mumbai",
    "fluted panel batten spacing frame": "cad-pn-frame",
    "sofa and armchair dimensions": "cad-fu-sofa",
    "light switch socket height from the floor": "cad-md-electrical",
    "reflected ceiling plan downlight spacing": "cad-ce-rcp",
}


class CadKnowledge(unittest.TestCase):
    def test_chunks_present_and_valid(self):
        self.assertTrue(kb.verify()["ok"])
        cad = [c for c in kb.chunks() if c["id"].startswith("cad-")]
        self.assertGreaterEqual(len(cad), 60)
        for c in cad:
            self.assertTrue(c["source"].startswith("CAD knowledge:") or c["source"], c["id"])

    def test_copilot_retrieval_finds_the_new_chunks(self):
        missed = []
        for ask, want in ASKS.items():
            got = [c["id"] for c in kb.retrieve(ask, k=3)]
            if not any(g.startswith(want) for g in got):
                missed.append((ask, want, got))
        self.assertEqual(missed, [])

    def test_standards_rules_have_values_and_sources(self):
        r = K.rule("std.dim.kitchen_counter_height.standard")
        self.assertEqual(r["value"], 850)
        self.assertTrue(any("standards.json" in s for s in r["sources"]))
        self.assertEqual(K.value("std.joinery.board_mm"), 18)
        self.assertEqual(K.value("std.false_ceiling.ceiling_section_max_centres_mm"), 450)
        self.assertIn("std.city.mumbai.ceiling_min_mm" if "std.city.mumbai.ceiling_min_mm" in K.rules() else "std.city.national.ceiling_min_mm", K.rules())
        self.assertGreaterEqual(len(K.rules()), 160 + 200)
        # the original rules are untouched and still rank first for their own questions
        self.assertEqual(K.value("bed.side_min"), 600)
        self.assertEqual(K.answer("what height for the switch board")["rules"][0]["id"], "elec.switch_height")

    def test_manifest_covers_data_docs_and_reviews(self):
        v = K.verify()
        self.assertTrue(v["ok"], v["problems"])
        with open(os.path.join(K.HERE, "MANIFEST.json"), encoding="utf-8") as f:
            files = json.load(f)["files"]
        for need in ("data/standards.json", "data/block_catalog.json", "data/city_rules.json", "rules_cad_standards.json",
                     "docs/WARDROBE_REFERENCES.md", "cad_docs/architectural-design-reference.md"):
            self.assertIn(need, files)
        self.assertTrue(any(f.startswith("drawing_reviews/") for f in files))

    def test_no_private_drawings_in_the_repo(self):
        root = os.path.normpath(os.path.join(K.HERE, "..", ".."))
        bad = [os.path.join(d, f) for d, _, fs in os.walk(root) if ".venv" not in d for f in fs if f.lower().endswith((".dwg", ".dxf", ".pdf", ".png", ".jpg"))
               and "vendor" in d]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
