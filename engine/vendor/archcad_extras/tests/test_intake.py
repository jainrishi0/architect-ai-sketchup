import re
import tempfile
import unittest
from pathlib import Path

from archcad import intake as ik
from archcad.cli import main


class IntakeTests(unittest.TestCase):
    def test_a_description_answers_what_it_says(self):
        a = ik.prefill("3bhk on a 40 by 60 feet plot east facing with pooja, vastu, in Mumbai")
        self.assertEqual((a["type"], a["bhk"], a["plot_width"], a["plot_depth"], a["unit"], a["facing"]), ("house", "3", "40", "60", "ft", "E"))
        self.assertEqual((a["extras"], a["vastu"], a["city"]), ("pooja", "yes", "mumbai"))
        self.assertNotIn("bhk", {q.key for q in ik.missing(a)})

    def test_questions_follow_the_building_type(self):
        house = {q.key for q in ik.missing({"type": "house"})}
        office = {q.key for q in ik.missing({"type": "office"})}
        self.assertIn("vastu", house)
        self.assertNotIn("people", house)
        self.assertIn("people", office)
        self.assertNotIn("plot_width", office)
        self.assertNotIn("bhk", office)

    def test_bad_answers_are_asked_again(self):
        replies = iter(["office", "", "", "forty", "-3", "40"] + [""] * 30)
        said: list[str] = []
        a = ik.ask({}, read=lambda _p: next(replies), write=said.append)
        self.assertEqual((a["type"], a["people"]), ("office", "40"))
        self.assertEqual(len(said), 2)  # "forty" and -3 were refused, each with what is expected

    def test_choices_accept_a_unique_start(self):
        self.assertEqual(ik.check(ik.BY_KEY["facing"], "w"), "W")
        self.assertEqual(ik.check(ik.BY_KEY["style"], "trad"), "traditional indian")
        with self.assertRaises(ValueError):
            ik.check(ik.BY_KEY["budget"], "cheap")
        with self.assertRaises(ValueError):
            ik.check(ik.BY_KEY["plot_width"], "")  # no default: the plot must be given

    def test_answers_make_the_same_brief_as_the_sentence(self):
        a = ik.prefill("2bhk on a 30 by 50 feet plot north facing") | {"name": "Plot 7", "style": "minimal", "ceiling_mm": "2900"}
        a |= {q.key: q.default for q in ik.missing(a)}
        b = ik.to_brief(a)
        self.assertEqual(b["name"], "Plot 7")
        self.assertEqual(b["entrance"], "N")
        self.assertEqual(b["ceiling_mm"], 2900.0)
        self.assertGreaterEqual(b["storey_height_mm"], 3150)
        self.assertEqual(b["preferences"]["style"], "minimal")
        self.assertTrue(any("do not yet follow" in n for n in b["notes"]))  # said plainly, not implied
        self.assertEqual(sum(r["occupancy"] == "sleeping" for r in b["rooms"]), 2)

    def test_apartment_answers_give_a_commercial_brief(self):
        a = {"type": "apartment", "storeys": "5", "flats": "2", "bhk": "2", "stilt": "yes", "city": "mumbai", "name": "Tower A"}
        b = ik.to_brief(a | {q.key: q.default for q in ik.missing(a)})
        c = b["commercial"]
        self.assertEqual((c["type"], c["flats"], c["floors"], c["bhk"], c["stilt"], c["name"]), ("apartment", 2, 5, 2, True, "Tower A"))

    def test_questions_for_autocad_are_valid_lisp(self):
        text = ik.questions_lisp(ik.missing({"type": "house"}))
        self.assertTrue(text.startswith("(setq archai-questions '("))
        self.assertEqual(text.count("("), text.count(")"))
        self.assertEqual(len(re.findall(r'^\s*\("', text, re.M)), len(ik.missing({"type": "house"})))

    def test_cli_asks_the_type_alone_first(self):
        with tempfile.TemporaryDirectory() as t:
            q = Path(t) / "q.lsp"
            self.assertEqual(main(["intake", "--questions-lsp", str(q)]), 0)
            self.assertEqual(len(re.findall(r'^\s*\("', q.read_text(encoding="utf-8"), re.M)), 1)
            self.assertIn('"type"', q.read_text(encoding="utf-8"))

    def test_make_writes_the_drawing_set_and_its_sheet_list(self):
        with tempfile.TemporaryDirectory() as t:
            ans = Path(t) / "a.txt"
            ans.write_text("type=house\nname=Studio Test\nbhk=0\nplot_width=20\nplot_depth=40\nunit=ft\nfacing=S\n", encoding="utf-8")
            lsp = Path(t) / "sheets.lsp"
            self.assertEqual(main(["make", "--answers", str(ans), "--out", str(Path(t) / "out"), "--sheets-lsp", str(lsp)]), 0)
            text = lsp.read_text(encoding="utf-8")
            rows = re.findall(r'^\s*\("([^"]+)" "([^"]+)" (\d+)(?: -?[\d.]+){4}\)', text, re.M)
            self.assertGreater(len(rows), 20)
            self.assertTrue(all(Path(p).is_file() and p.endswith(".dxf") for _, p, _ in rows))
            self.assertIn("floor-plan", [n for n, _, _ in rows])
            self.assertEqual(text.count("("), text.count(")"))


if __name__ == "__main__":
    unittest.main()
