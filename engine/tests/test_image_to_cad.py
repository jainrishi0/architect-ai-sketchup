"""Image to CAD on pictures drawn here, where the true plan is known. The owner's own plan images are run separately (see
docs/PANEL_ACTIONS_DRAWINGS.md): coloured concept plans are expected to fail in this version, and the report says so."""

import tempfile
import unittest
from pathlib import Path

import ezdxf
from PIL import Image, ImageDraw

from architect_engine.cad_inventory import inventory
from architect_engine.image_to_cad import vectorise

# the drawn plan, in pixels (inclusive ink): outer walls 12 thick, one vertical and one horizontal partition 8 thick
W, H = 1000, 700
LEFT = (62, 62, 496, 639)  # free space edges x0, y0, x1, y1 of the three rooms
TOP_RIGHT = (504, 62, 938, 346)
BOTTOM_RIGHT = (504, 354, 938, 639)


def room_px(r):
    return (r[2] - r[0]) * (r[3] - r[1])


def draw_plan(path, invert=False, closed=True):
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    d.rectangle([50, 50, 950, 650], outline=0, width=12)
    d.rectangle([496, 50, 503, 650], fill=0)
    d.rectangle([504, 346, 938, 353], fill=0)
    d.line([50, 25, 950, 25], fill=0, width=2)  # a thin dimension line above the plan
    d.arc([100, 400, 220, 520], 270, 360, fill=0, width=2)  # a door swing: not straight
    d.line([600, 100, 800, 250], fill=0, width=2)  # a diagonal
    if not closed:
        d.rectangle([496, 100, 503, 160], fill=255)  # a door gap in the partition, above the horizontal wall: joins the left and top-right rooms
    if invert:
        im = Image.eval(im, lambda v: 255 - v)
    im.save(path)


class ImageToCadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.png = self.tmp / "plan.png"
        draw_plan(self.png)

    def run_it(self, **params):
        return vectorise(self.png, self.tmp / "out", params)

    def test_round_trip_scaled(self):
        r = self.run_it(mm_per_px=10)
        self.assertTrue(r["scaled"])
        self.assertEqual(r["units"], "mm")
        self.assertEqual(r["walls"], 1)
        self.assertEqual(len(r["rooms"]), 3)
        want = (room_px(LEFT) + room_px(TOP_RIGHT) + room_px(BOTTOM_RIGHT)) * 100 / 1e6
        got = sum(x["area_m2"] for x in r["rooms"])
        self.assertAlmostEqual(got, want, delta=want * 0.03)
        x0, y0, x1, y1 = r["bbox"]
        self.assertAlmostEqual(x1 - x0, 901 * 10, delta=901 * 10 * 0.01)
        self.assertAlmostEqual(y1 - y0, 651 * 10 - 250, delta=651 * 10 * 0.05)  # the dimension line sits above the walls
        self.assertGreaterEqual(r["lines"], 1)
        self.assertGreaterEqual(r["unclassified_boxes"], 1)  # the door swing and the diagonal are counted, not lost
        self.assertGreater(r["ink_explained"], 0.9)

    def test_dxf_is_real_editable_geometry(self):
        r = self.run_it(mm_per_px=10)
        doc = ezdxf.readfile(r["dxf"])
        self.assertEqual(doc.header["$INSUNITS"], 4)
        kinds = {}
        for e in doc.modelspace():
            kinds.setdefault((e.dxf.layer, e.dxftype()), 0)
            kinds[(e.dxf.layer, e.dxftype())] += 1
        self.assertEqual(kinds[("A-WALL", "LWPOLYLINE")], 4)  # the outline and three room rings
        self.assertGreaterEqual(kinds[("A-LINE", "LINE")], 1)
        self.assertTrue(all(t in ("LWPOLYLINE", "LINE") for (_, t) in kinds))  # no picture, no image entity
        inv = inventory(r["dxf"], lambda p, m="": None)
        self.assertFalse(inv["units"]["needs_user"])
        self.assertEqual(inv["units"]["mm_per_unit"], 1.0)
        self.assertTrue(Path(r["overlay"]).is_file() and Path(r["report"]).is_file())

    def test_y_is_up(self):
        r = self.run_it(mm_per_px=10)
        doc = ezdxf.readfile(r["dxf"])
        ys = [p[1] for e in doc.modelspace() if e.dxf.layer == "A-LINE" for p in (e.dxf.start, e.dxf.end)]
        wall_ys = [p[1] for e in doc.modelspace() if e.dxf.layer == "A-WALL" for p in e.get_points("xy")]
        self.assertGreater(min(ys), max(wall_ys))  # the dimension line was above the plan in the picture, so it is higher in CAD

    def test_unscaled_is_pixels_and_says_so(self):
        r = self.run_it()
        self.assertFalse(r["scaled"])
        self.assertEqual(r["units"], "pixels")
        self.assertEqual(ezdxf.readfile(r["dxf"]).header["$INSUNITS"], 0)
        self.assertTrue(any("No scale" in w for w in r["warnings"]))
        self.assertEqual(r["rooms_found"], 3)  # the rooms are still counted, but there are no areas without a scale
        self.assertTrue(all(x["area_m2"] is None for x in r["rooms"]))

    def test_scale_sources_agree(self):
        a = self.run_it(mm_per_px=10)
        b = self.run_it(known_mm=1000, known_px=100)
        c = self.run_it(overall_width_mm=9010)
        self.assertEqual(b["scale_source"], "known_mm / known_px")
        self.assertEqual(c["scale_source"], "overall_width_mm")
        self.assertAlmostEqual(a["mm_per_px"], b["mm_per_px"], places=3)
        self.assertAlmostEqual(a["mm_per_px"], c["mm_per_px"], delta=0.05)

    def test_bad_scale_is_refused_in_words(self):
        for p, word in (({"known_mm": 1000}, "go together"), ({"mm_per_px": -1}, "above zero"), ({"mm_per_px": "wide"}, "must be a number"),
                        ({"mm_per_px": "inf"}, "above zero"), ({"mm_per_px": 10, "overall_width_mm": 9000}, "one scale only")):
            with self.assertRaises(ValueError) as e:
                self.run_it(**p)
            self.assertIn(word, str(e.exception).lower())

    def test_light_on_dark_reads_the_same(self):
        inv = self.tmp / "inv.png"
        draw_plan(inv, invert=True)
        r = vectorise(inv, self.tmp / "o2", {"mm_per_px": 10})
        self.assertEqual((r["walls"], len(r["rooms"])), (1, 3))

    def test_a_door_gap_opens_a_room(self):
        gap = self.tmp / "gap.png"
        draw_plan(gap, closed=False)
        r = vectorise(gap, self.tmp / "o3", {"mm_per_px": 10})
        self.assertEqual(len(r["rooms"]), 2)  # the left and top-right rooms are one through the gap: rooms count only where walls close

    def test_refusals(self):
        blank = self.tmp / "blank.png"
        Image.new("L", (400, 300), 255).save(blank)
        dark = self.tmp / "photo.png"
        Image.effect_noise((400, 300), 90).save(dark)
        text = self.tmp / "not.png"
        text.write_text("hello")
        for path, word in ((blank, "no drawing"), (dark, "not a line drawing"), (text, "not a readable"), (self.tmp / "gone.png", "no such")):
            with self.assertRaises(ValueError) as e:
                vectorise(path, self.tmp / "o4", {})
            self.assertIn(word, str(e.exception).lower())

    def test_curves_only_drawing_warns(self):
        circ = self.tmp / "circ.png"
        im = Image.new("L", (600, 600), 255)
        d = ImageDraw.Draw(im)
        for r in (60, 120, 180, 240):
            d.ellipse([300 - r, 300 - r, 300 + r, 300 + r], outline=0, width=3)
        im.save(circ)
        r = vectorise(circ, self.tmp / "o5", {"mm_per_px": 5})
        self.assertLess(r["ink_explained"], 0.6)
        self.assertTrue(any("explained" in w for w in r["warnings"]))

    def test_a_stroke_is_not_shifted(self):
        one = self.tmp / "one.png"
        im = Image.new("L", (800, 500), 255)
        ImageDraw.Draw(im).rectangle([100, 100, 399, 111], fill=0)  # one wall: 300 wide, 12 thick, exact pixels
        im.save(one)
        r = vectorise(one, self.tmp / "o6", {"mm_per_px": 1})
        x0, y0, x1, y1 = r["bbox"]
        self.assertAlmostEqual(x1 - x0, 300, delta=0.6)
        self.assertAlmostEqual(y1 - y0, 12, delta=0.6)
        self.assertAlmostEqual(x0, 100, delta=0.6)

    def test_a_slanted_band_is_not_a_wall(self):
        sl = self.tmp / "slant.png"
        im = Image.new("L", (900, 500), 255)
        ImageDraw.Draw(im).polygon([(100, 200), (800, 300), (800, 330), (100, 230)], fill=0)  # a shallow thick diagonal
        im.save(sl)
        r = vectorise(sl, self.tmp / "o7", {"mm_per_px": 5})
        self.assertEqual(r["walls"], 0)
        self.assertLess(r["ink_explained"], 0.5)
        self.assertGreaterEqual(r["unclassified_boxes"], 1)  # counted, not passed off as a filled wall

    def test_room_boxes_are_y_up_like_the_dxf(self):
        r = self.run_it(mm_per_px=1)
        doc = ezdxf.readfile(r["dxf"])
        rings = [e for e in doc.modelspace() if e.dxf.layer == "A-WALL"]
        boxes = sorted([min(p[0] for p in e.get_points("xy")), min(p[1] for p in e.get_points("xy")),
                        max(p[0] for p in e.get_points("xy")), max(p[1] for p in e.get_points("xy"))] for e in rings)
        for room in r["rooms"]:
            self.assertTrue(any(all(abs(a - b) < 1.5 for a, b in zip(room["bbox"], bx)) for bx in boxes), room["bbox"])

    def test_exif_turn_and_sixteen_bit_pictures(self):
        up = self.tmp / "turned.jpg"
        im = Image.new("L", (400, 200), 255)
        ImageDraw.Draw(im).rectangle([30, 30, 370, 170], outline=0, width=10)
        ex = Image.Exif()
        ex[0x0112] = 6  # stored sideways: shown turned a quarter
        im.save(up, exif=ex, quality=95)
        r = vectorise(up, self.tmp / "o8", {})
        self.assertEqual(r["image_px"], [200, 400])  # stood up: the picture as it is shown
        x0, y0, x1, y1 = r["bbox"]
        self.assertGreater(y1 - y0, x1 - x0)  # taller than wide once stood up
        import numpy as np

        deep = self.tmp / "deep.png"
        a = np.full((300, 400), 65535, dtype=np.uint16)
        a[40:50, 40:360] = 0
        a[250:260, 40:360] = 0
        a[40:260, 40:50] = 0
        a[40:260, 350:360] = 0
        Image.fromarray(a).save(deep)
        r2 = vectorise(deep, self.tmp / "o9", {"mm_per_px": 10})
        self.assertEqual((r2["walls"], r2["rooms_found"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
