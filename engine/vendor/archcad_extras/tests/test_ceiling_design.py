import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from archcad import drawing as D
from archcad.ceiling_design import _cross, chains, geo, halo_tiers_sheets
from archcad.dxf import validate_dxf


class HaloTiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sheets = halo_tiers_sheets()

    def test_sheet_set(self):
        self.assertEqual(len(self.sheets), 22)  # 11 drawings, each line + superhatch
        self.assertEqual(sum(s.name.startswith("superhatch-") for s in self.sheets), 11)
        by = {s.name: s.scale for s in self.sheets}
        for n in ("halo-rcp", "halo-frame", "halo-elev-d1", "halo-elev-d2"):
            self.assertEqual(by[n], 25, n)  # standard plot scale
        for n in ("halo-section-aa", "halo-section-bb"):
            self.assertEqual(by[n], 20, n)  # cropped to the ceiling zone, so they plot larger
        for n in range(1, 6):
            self.assertEqual(by[f"halo-detail-{n}"], 5)

    def test_dxf_validates_and_text_min(self):
        with tempfile.TemporaryDirectory() as d:
            for s in self.sheets:
                p = Path(d) / f"{s.name}.dxf"
                D.save_dxf(s, p)
                self.assertGreater(validate_dxf(p).entity_count, 100)
                for e in s.entities:
                    if e.kind == "TEXT":
                        self.assertGreaterEqual(e.values[2], D.MIN_TEXT_MM * s.scale - 1e-6)

    def test_levels_present(self):
        for s in self.sheets:
            if "detail" in s.name:  # details carry only the levels they show
                continue
            texts = " ".join(str(e.values[3]) for e in s.entities if e.kind == "TEXT")
            for lv in ("+2550", "+2620", "+2700", "+3000"):
                self.assertIn(lv, texts, f"{s.name} {lv}")

    def test_section_leaders_do_not_cross(self):
        for s in self.sheets:
            if "section" not in s.name:
                continue
            lead = s.native["leaders"]
            self.assertGreaterEqual(len(lead), 9, s.name)
            for i, a in enumerate(lead):
                for b in lead[i + 1:]:
                    for p, q in zip(a, a[1:]):
                        for r, u in zip(b, b[1:]):
                            self.assertFalse(_cross(p, q, r, u), s.name)
            self.assertEqual([p[-1][1] for p in lead], sorted((p[-1][1] for p in lead), reverse=True))  # labels top to bottom
            self.assertEqual([p[0][1] for p in lead], sorted((p[0][1] for p in lead), reverse=True))  # same order as target heights

    def test_frame_plan_members_and_colours(self):
        fr = next(s for s in self.sheets if s.name == "halo-frame")
        layers = {e.layer for e in fr.entities}
        self.assertTrue({"A-CEIL-FRM-PERI", "A-CEIL-FRM-INTR", "A-CEIL-FRM-CSEC"} <= layers)
        self.assertEqual([D.LAYER_COLORS[k] for k in ("A-CEIL-FRM-PERI", "A-CEIL-FRM-INTR", "A-CEIL-FRM-CSEC")], [1, 3, 5])
        texts = " ".join(str(e.values[3]) for e in fr.entities if e.kind == "TEXT")
        for w in ("26 x 20", "45 x 15 x 0.9", "80 x 26 x 0.5", "6 MM GI ROD", "COMPONENTS LIST", "ISOMETRIC", "@150"):
            self.assertIn(w, texts)

    def test_chains_sum_to_room(self):
        g = geo()
        for k, c in chains(g).items():
            self.assertEqual(c[-1] - c[0], g.W if k.startswith("x") else g.H, k)
        # band + curve + setback + tray + setback + curve + band
        self.assertEqual(750 + 250 + 150 + g.tray.w + 150 + 250 + 600, g.W)
        self.assertEqual(600 + 250 + 150 + g.tray.h + 150 + 250 + 600, g.H)
        plan = self.sheets[0]
        groups = defaultdict(list)
        for axis, a, c, at, ref in plan.native["dims"]:
            groups[(axis, at)].append((a, c))
        sums = {(ax, round(sum(c - a for a, c in v))) for (ax, _), v in groups.items()}
        self.assertIn(("x", 4877), sums)
        self.assertIn(("y", 4572), sums)
        full = [v for (ax, _), v in groups.items() if ax == "x" and round(sum(c - a for a, c in v)) == 4877]
        self.assertGreaterEqual(len(full), 4)  # levels, panel, lights, overall


if __name__ == "__main__":
    unittest.main()
