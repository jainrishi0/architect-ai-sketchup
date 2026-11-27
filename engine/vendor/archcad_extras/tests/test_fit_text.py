"""fit_text never cuts a label short with "..." (cadkit audit 2026-11-21 found "K05...", "RECEIVI..." on sheets)."""
import unittest

from archcad.drawing import MIN_TEXT_MM, Sheet


def _texts(sheet):
    return [e.values[3] for e in sheet.entities if e.kind == "TEXT"]


class FitTextTests(unittest.TestCase):
    def test_tagged_item_keeps_its_tag(self):
        s = Sheet("t", "t", scale=50)
        s.fit_text(0, 0, "K05 POT SINK 3-BOWL 6'-0\" x 2'-6\"", 2.5, max_width=600)
        self.assertEqual(_texts(s), ["K05"])

    def test_long_name_is_kept_whole(self):
        s = Sheet("t", "t", scale=50)
        s.fit_text(0, 0, "RECEIVING DRY STORE AND STAFF LOCKERS", 2.5, max_width=1500)
        out = _texts(s)
        self.assertTrue(out and all("..." not in t for t in out), out)
        self.assertEqual(" ".join(out).replace("  ", " ").split(), " ".join(out).split())
        heights = {e.values[2] for e in s.entities if e.kind == "TEXT"}
        self.assertTrue(all(h >= MIN_TEXT_MM * 50 - 1e-6 for h in heights))


if __name__ == "__main__":
    unittest.main()
