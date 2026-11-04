"""Inventory tests on small generated drawings. Layer and block names here are arbitrary test labels,
not drafting conventions; real-drawing acceptance tests come from the user's own DXF files."""

import tempfile
import unittest
from pathlib import Path

import ezdxf

from architect_engine.cad_inventory import inventory, summary


def drawing(units=4, build=None):
    doc = ezdxf.new("R2018", units=units)
    if units == 0:
        doc.header["$INSUNITS"] = 0
    if build:
        build(doc, doc.modelspace())
    path = Path(tempfile.mkdtemp()) / "t.dxf"
    doc.saveas(path)
    return path


class InventoryTest(unittest.TestCase):
    def test_counts_layers_blocks_texts_and_raw_extents(self):
        def build(doc, msp):
            doc.layers.add("L1")
            doc.layers.add("L2").off()
            blk = doc.blocks.new("B1")
            blk.add_line((0, 0), (900, 0))
            blk.add_arc((0, 0), 900, 0, 90)
            msp.add_line((100000, 200000), (104000, 200000), dxfattribs={"layer": "L1"})
            msp.add_lwpolyline([(100000, 200000), (100000, 203000)], dxfattribs={"layer": "L1"})
            msp.add_blockref("B1", (101000, 200000), dxfattribs={"layer": "L2"})
            msp.add_blockref("B1", (102000, 200000), dxfattribs={"layer": "L2"})
            msp.add_text("Kitchen", dxfattribs={"layer": "L2", "insert": (101500, 201500)})

        inv = inventory(drawing(build=build))
        self.assertEqual(inv["units"], {"insunits": 4, "name": "Millimeters", "measurement": inv["units"]["measurement"],
                                        "mm_per_unit": 1.0, "needs_user": False})
        self.assertEqual(inv["entities_by_type"], {"LINE": 1, "LWPOLYLINE": 1, "INSERT": 2, "TEXT": 1})
        layers = {l["name"]: l for l in inv["layers"]}
        self.assertEqual(layers["L1"]["entities"], {"LINE": 1, "LWPOLYLINE": 1})
        self.assertTrue(layers["L2"]["off"])
        block = next(b for b in inv["blocks"] if b["name"] == "B1")
        self.assertEqual((block["inserts_in_model"], block["entities"]), (2, {"LINE": 1, "ARC": 1}))
        self.assertEqual(inv["texts"][0]["text"], "Kitchen")
        self.assertEqual(inv["extents"]["min"], [100000.0, 200000.0])  # raw coordinates, never moved
        self.assertEqual(inv["issues"], [])
        self.assertIn("B1", summary(inv))

    def test_missing_units_block_and_are_never_guessed(self):
        inv = inventory(drawing(units=0, build=lambda d, m: m.add_line((0, 0), (3000, 0))))
        self.assertTrue(inv["units"]["needs_user"])
        self.assertIsNone(inv["units"]["mm_per_unit"])
        self.assertEqual(inv["issues"][0]["severity"], "blocking")

    def test_flags_duplicates_zero_length_and_unsupported(self):
        def build(doc, msp):
            doc.layers.add("L1")
            msp.add_line((0, 0), (5, 0))
            msp.add_line((5, 0), (0, 0), dxfattribs={"layer": "L1"})  # same line, reversed, other layer
            msp.add_line((7, 7), (7, 7))
            msp.add_spline([(0, 0), (1, 2), (3, 1), (4, 4)])

        inv = inventory(drawing(build=build))
        self.assertEqual(len(inv["duplicates"]), 1)
        self.assertEqual(inv["duplicates"][0]["layers"], ["0", "L1"])
        self.assertEqual(len(inv["zero_length"]), 1)
        self.assertEqual(inv["unsupported"]["SPLINE"]["count"], 1)
        self.assertEqual({i["severity"] for i in inv["issues"]}, {"warning"})

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            inventory("plan.dwg")
        with self.assertRaises(ValueError):
            inventory("C:/does/not/exist.dxf")
        bad = Path(tempfile.mkdtemp()) / "bad.dxf"
        bad.write_text("this is not a drawing")
        with self.assertRaises(ValueError):
            inventory(bad)

    def test_existing_sample_fixture(self):
        fixture = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "sample_plan.dxf"
        inv = inventory(fixture)
        self.assertEqual(inv["entities_by_type"], {"LINE": 4})
        self.assertTrue(inv["units"]["needs_user"])  # this minimal file has no header: units must be asked


if __name__ == "__main__":
    unittest.main()
