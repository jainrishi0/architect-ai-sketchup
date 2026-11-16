"""Standard-library checks for plotted output.

A plot can "succeed" and still be blank (wrong plot area, frozen layers, an
empty layout). AutoCAD plots a PNG preview beside each PDF; this module decodes
that PNG and measures how much of the sheet carries ink, so a blank plot fails
instead of being accepted.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png(data: bytes) -> tuple[int, int, int, list[bytes], list[tuple[int, int, int]]]:
    """Returns width, height, colour type, unfiltered rows and the palette.

    Only 8-bit, non-interlaced images are supported; anything else raises
    ValueError rather than being guessed at.
    """
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    pos, idat, palette = 8, bytearray(), []
    width = height = depth = colour = interlace = None
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i : i + 3]) for i in range(0, len(body), 3)]
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if width is None or colour not in _CHANNELS:
        raise ValueError("missing or unsupported IHDR")
    if depth != 8 or interlace:
        raise ValueError(f"unsupported PNG layout (bit depth {depth}, interlace {interlace})")
    bpp = _CHANNELS[colour]
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) < height * (stride + 1):
        raise ValueError("truncated PNG image data")
    rows: list[bytes] = []
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
        for x in range(stride):
            left = line[x - bpp] if x >= bpp else 0
            up = previous[x]
            up_left = previous[x - bpp] if x >= bpp else 0
            if kind == 1:
                line[x] = (line[x] + left) & 0xFF
            elif kind == 2:
                line[x] = (line[x] + up) & 0xFF
            elif kind == 3:
                line[x] = (line[x] + ((left + up) >> 1)) & 0xFF
            elif kind == 4:
                line[x] = (line[x] + _paeth(left, up, up_left)) & 0xFF
            elif kind != 0:
                raise ValueError(f"invalid PNG filter type {kind}")
        rows.append(bytes(line))
        previous = line
    return width, height, colour, rows, palette


def png_ink_fraction(path: Path, threshold: int = 200) -> dict:
    """Fraction of pixels darker than `threshold` (0-255 luminance)."""
    width, height, colour, rows, palette = decode_png(Path(path).read_bytes())
    bpp = _CHANNELS[colour]
    inked = 0
    for line in rows:
        for x in range(0, len(line), bpp):
            if colour == 3:
                r, g, b = palette[line[x]] if line[x] < len(palette) else (255, 255, 255)
            elif colour in (0, 4):
                r = g = b = line[x]
            else:
                r, g, b = line[x], line[x + 1], line[x + 2]
            if colour in (4, 6) and line[x + bpp - 1] < 128:
                continue  # transparent pixel carries no ink
            if (r * 299 + g * 587 + b * 114) // 1000 < threshold:
                inked += 1
    total = width * height
    return {"width": width, "height": height, "inked_pixels": inked, "ink_fraction": inked / total if total else 0.0}
