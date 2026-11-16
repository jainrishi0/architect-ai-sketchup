"""Contact sheet of the drawings on block library files: numbered thumbnails, each with its size, for picking blocks into
src/archcad/data/block_catalog.json. Usage: python scripts/block_sheet.py OUT_DIR file_stem [file_stem ...] (needs Pillow).
The files are the DXFs scripts/autocad/ingest_blocks.ps1 made in the owner's library."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PIL import Image, ImageDraw  # noqa: E402

from archcad import cadlib  # noqa: E402

LIB = cadlib._library_root()
OUT = Path(sys.argv[1])
cw, ch, cols = 230, 230, 8
for name in sys.argv[2:]:
    found = cadlib.items(LIB / f"{name}.dxf")
    its = found[:48]
    rows = max(1, (len(its) + cols - 1) // cols)
    im = Image.new("RGB", (cols * cw, rows * ch + 24), "white")
    dr = ImageDraw.Draw(im)
    dr.text((4, 4), f"{name}: {len(found)} items", fill="red")
    for k, (polys, (x0, y0, x1, y1)) in enumerate(its):
        ox, oy = (k % cols) * cw, (k // cols) * ch + 24
        sc = min((cw - 24) / max(x1 - x0, 1e-9), (ch - 40) / max(y1 - y0, 1e-9))
        for p in polys:
            dr.line([(ox + 12 + (x - x0) * sc, oy + ch - 14 - (y - y0) * sc) for x, y in p], fill="black", width=1)
        dr.text((ox + 4, oy + 2), f"#{k} {x1 - x0:.4g}x{y1 - y0:.4g}", fill="blue")
    im.save(OUT / f"cs_{name}.png")
    print(name, len(found))
