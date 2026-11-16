import json
import unittest
from pathlib import Path

from archcad import symbols
from archcad.building import Rect, load_building
from archcad.drawing import Sheet, _ent_box
from archcad.interiors import _overlap, door_swings, fixtures

SIZES = {"bed": (1500, 2000), "side-table": (450, 450), "wardrobe": (1800, 600), "sofa": (2135, 915),
         "armchair": (840, 840), "chair": (460, 460), "office-chair": (560, 560), "task-chair": (500, 500), "table": (1600, 900),
         "coffee-table": (1220, 610), "tv-unit": (1830, 460), "rug": (2440, 1830), "desk": (1200, 600),
         "workstation": (1500, 700), "sink": (1050, 600), "hob": (600, 520), "range": (1800, 900), "fridge": (700, 700),
         "wc": (450, 700), "basin": (600, 500), "urinal": (400, 350), "shower": (900, 900), "bathtub": (1700, 750),
         "car": (2500, 5000), "lift": (2000, 2000), "ahu": (2400, 1200), "cubicle": (950, 1500)}


class SymbolsTest(unittest.TestCase):
    def test_every_block_is_detailed_and_stays_in_its_footprint(self):
        for kind, (w, d) in SIZES.items():
            for back in "NSEW":
                q = Rect(1000, 2000, 1000 + (w if back in "NS" else d), 2000 + (d if back in "NS" else w))
                sheet = Sheet("t", "t", 50)
                self.assertTrue(symbols.draw(sheet, kind, q, back), kind)
                self.assertGreaterEqual(len(sheet.entities), 6, f"{kind}: a block, not a box")
                pad = 160  # a rug's fringe, a car's mirrors and wheels stand just proud of the outline
                for e in sheet.entities:
                    if e.kind == "ARC":  # (a door swing's box is its whole circle; the swing itself stays inside)
                        continue
                    x0, y0, x1, y1 = _ent_box(e, 50)
                    self.assertTrue(q.x0 - pad <= x0 and x1 <= q.x1 + pad and q.y0 - pad <= y0 and y1 <= q.y1 + pad,
                                    f"{kind} backing {back} spills out of its footprint")

    def test_turning_keeps_the_back_on_the_wall(self):
        # the WC's cistern (its widest part at the back) sits against the wall it backs onto
        for back, edge in (("N", lambda q, b: abs(b[3] - q.y1)), ("S", lambda q, b: abs(b[1] - q.y0)),
                           ("E", lambda q, b: abs(b[2] - q.x1)), ("W", lambda q, b: abs(b[0] - q.x0))):
            q = Rect(0, 0, 450, 700) if back in "NS" else Rect(0, 0, 700, 450)
            sheet = Sheet("t", "t", 50)
            symbols.wc(symbols.Pen(sheet, q, back, "A-FIXT"))
            boxes = [_ent_box(e, 50) for e in sheet.entities]
            self.assertLess(min(edge(q, b) for b in boxes), 1.0, back)

    def test_entourage(self):
        sheet = Sheet("t", "t", 100)
        symbols.person(sheet, 0, 0)
        top = max(_ent_box(e, 100)[3] for e in sheet.entities)
        self.assertAlmostEqual(top, 1750, delta=5)
        for fn in (symbols.tree, symbols.shrub, symbols.car_side):
            sheet = Sheet("t", "t", 100)
            fn(sheet, 0, 0)
            self.assertGreater(len(sheet.entities), 5)


class WetDoorsTest(unittest.TestCase):
    def test_no_sanitary_fixture_in_a_door_swing(self):
        spec = json.loads(Path(__file__).resolve().parents[1].joinpath("benchmark", "two-bedroom-apartment", "apartment.json").read_text())
        b = load_building(spec)
        for room in b.rooms:
            if room.occupancy in ("bathroom", "toilet"):
                for f in fixtures(b):
                    if f.room == room.name and f.kind in ("wc", "basin", "shower"):
                        self.assertFalse(any(_overlap(f.rect, sw) > 0 for sw in door_swings(b, room)), (room.name, f.kind))


if __name__ == "__main__":
    unittest.main()
