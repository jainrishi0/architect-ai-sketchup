"""Stage 2: plain-language instructions -> validated design edits; unknown clauses are reported, never guessed."""

import unittest

from architect_engine import design_spec as DS
from architect_engine import instructions as I

ROOMS = [{"id": "G-R1", "name": "Ground living", "type": "living"}, {"id": "F-R2", "name": "First bathroom", "type": "bathroom"}]


class InstructionsTest(unittest.TestCase):
    def run_(self, text, design=None):
        r = I.apply(text, design, ROOMS)
        DS.validate({k: v for k, v in r["design"].items() if k != "concept"})
        return r

    def test_whole_house_concept(self):
        r = self.run_("make the house japandi")
        self.assertEqual(r["design"]["concept"], "japandi_calm")
        self.assertEqual(r["design"]["room_types"]["living"]["walls"], "limewash")

    def test_room_and_type_edits(self):
        r = self.run_("dark parquet floor in G-R1; cove ceiling in the bedrooms, no skirting in the kitchen")
        d = r["design"]
        self.assertEqual(d["rooms"]["G-R1"]["floor"], "parquet_dark")
        self.assertEqual(d["rooms"]["G-R1"]["sources"]["floor"], "user")
        self.assertEqual(d["room_types"]["bedroom"]["ceiling"]["type"], "cove")
        self.assertIs(d["room_types"]["kitchen"]["skirting"], False)
        self.assertEqual(r["not_understood"], [])

    def test_room_by_name_and_everywhere(self):
        d = self.run_("travertine walls in the first bathroom. sage paint everywhere")["design"]
        self.assertEqual(d["rooms"]["F-R2"]["walls"], "travertine")
        self.assertEqual(d["room_types"]["study"]["walls"], "sage_paint")
        self.assertNotEqual(d["room_types"]["bathroom"]["walls"], "sage_paint")  # wet rooms are not "everywhere"

    def test_keeps_earlier_user_decisions(self):
        first = self.run_("dark parquet floor in G-R1")["design"]
        d = self.run_("cove ceiling in the bedrooms", first)["design"]
        self.assertEqual(d["rooms"]["G-R1"]["floor"], "parquet_dark")

    def test_unknown_is_reported(self):
        r = self.run_("build me a swimming pool")
        self.assertEqual(r["applied"], [])
        self.assertEqual(r["not_understood"], ["build me a swimming pool"])
        for bad in ("", "x" * 2001, None):
            with self.assertRaises(ValueError):
                I.apply(bad)


if __name__ == "__main__":
    unittest.main()
