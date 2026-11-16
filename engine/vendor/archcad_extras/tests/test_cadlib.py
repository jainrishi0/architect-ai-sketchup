import tempfile
import unittest
from pathlib import Path

from archcad import cadlib

# a tiny DXF R12 BLOCKS section: block A (a line and a half-circle polyline), block B (A inserted twice, the second
# turned 90 degrees and doubled), as AutoCAD's DXFOUT writes them
DXF = """0
SECTION
2
BLOCKS
0
BLOCK
2
A
70
0
10
0.0
20
0.0
0
LINE
10
0.0
20
0.0
11
10.0
21
0.0
0
POLYLINE
66
1
70
0
0
VERTEX
10
0.0
20
0.0
42
1.0
0
VERTEX
10
10.0
20
0.0
0
SEQEND
0
ENDBLK
0
BLOCK
2
B
70
0
10
0.0
20
0.0
0
INSERT
2
A
10
0.0
20
0.0
0
INSERT
2
A
10
100.0
20
0.0
41
2.0
42
2.0
50
90.0
0
ENDBLK
0
ENDSEC
0
EOF
"""


class _Pen:
    def __init__(self, w: float, d: float) -> None:
        self.W, self.D, self.drawn = w, d, []

    def poly(self, pts, closed=True, layer=None):
        self.drawn.append(pts)


class CadLibTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = Path(tempfile.mkdtemp()) / "lib.dxf"
        tmp.write_text(DXF, encoding="latin-1")
        self.blocks = cadlib._read_blocks(tmp)

    def test_reads_blocks_and_flattens_nested_inserts(self) -> None:
        self.assertEqual(set(self.blocks), {"A", "B"})
        a = cadlib._flatten(self.blocks, "A")
        self.assertEqual(len(a), 2)  # the line, and the bulged polyline as an arc of points
        arc = a[1]
        self.assertGreater(len(arc), 3)
        self.assertAlmostEqual(min(y for _, y in arc), -5.0, delta=0.3)  # a half circle of radius 5 below the chord
        b = cadlib._flatten(self.blocks, "B")
        self.assertEqual(len(b), 4)
        turned = b[2]  # A's line, doubled and turned 90 degrees about (100, 0): from (100, 0) up to (100, 20)
        self.assertAlmostEqual(turned[0][0], 100.0, places=6)
        self.assertAlmostEqual(turned[1][1], 20.0, places=6)

    def test_fit_keeps_the_block_inside_the_frame(self) -> None:
        polys = cadlib._flatten(self.blocks, "B")
        xs = [x for p in polys for x, _ in p]
        ys = [y for p in polys for _, y in p]
        orig = cadlib.geometry
        cadlib.geometry = lambda name: (tuple(polys), (min(xs), min(ys), max(xs), max(ys)))  # type: ignore[assignment]
        try:
            for turn in (0, 90, 180, 270):
                for keep in (False, True):
                    pen = _Pen(600.0, 400.0)
                    self.assertTrue(cadlib.fit(pen, "B", turn=turn, keep=keep))
                    pts = [p for poly in pen.drawn for p in poly]
                    self.assertTrue(all(-1e-6 <= u <= 600 + 1e-6 and -1e-6 <= v <= 400 + 1e-6 for u, v in pts))
        finally:
            cadlib.geometry = orig  # type: ignore[assignment]


if __name__ == "__main__":
    unittest.main()
