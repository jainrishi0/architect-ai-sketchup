import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from archcad.plotcheck import decode_png, png_ink_fraction


def make_png(width: int, height: int, pixel, filter_type: int = 0) -> bytes:
    """RGB 8-bit PNG; every row uses one filter type so unfiltering is exercised."""
    rows = []
    prev = bytes(width * 3)
    for y in range(height):
        raw = b"".join(bytes(pixel(x, y)) for x in range(width))
        if filter_type == 1:  # Sub
            enc = bytes((raw[i] - (raw[i - 3] if i >= 3 else 0)) & 0xFF for i in range(len(raw)))
        elif filter_type == 2:  # Up
            enc = bytes((raw[i] - prev[i]) & 0xFF for i in range(len(raw)))
        else:
            enc = raw
        rows.append(bytes([filter_type]) + enc)
        prev = raw

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")


class PlotCheckTests(unittest.TestCase):
    def _measure(self, data: bytes) -> dict:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plot preview.png"
            path.write_bytes(data)
            return png_ink_fraction(path)

    def test_blank_white_sheet_has_no_ink(self):
        result = self._measure(make_png(20, 10, lambda x, y: (255, 255, 255)))
        self.assertEqual(result["inked_pixels"], 0)

    def test_drawn_line_is_counted_through_each_filter(self):
        line = lambda x, y: (0, 0, 0) if y == 4 else (255, 255, 255)
        for filter_type in (0, 1, 2):
            with self.subTest(filter_type=filter_type):
                result = self._measure(make_png(20, 10, line, filter_type))
                self.assertEqual(result["inked_pixels"], 20)
                self.assertAlmostEqual(result["ink_fraction"], 0.1)

    def test_rejects_non_png_and_truncated_data(self):
        with self.assertRaises(ValueError):
            decode_png(b"%PDF-1.7")
        good = make_png(4, 4, lambda x, y: (0, 0, 0))
        with self.assertRaises(Exception):
            decode_png(good[:40])


if __name__ == "__main__":
    unittest.main()
