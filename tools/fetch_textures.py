"""Download the approved Poly Haven textures (CC0, 1k JPG) into assets/textures/ and verify each file's MD5.

The file list is pinned in engine/architect_engine/textures.json (committed); the images themselves are not in Git.
  py tools/fetch_textures.py          download missing files, verify all (re-run safe)
  py tools/fetch_textures.py --pin    (maintainer) rebuild the manifest from the Poly Haven API for IDS below
Approved by the user on 2026-11-05: 20 sets x 3 maps (colour, normal GL, roughness), 33.3 MB.
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "textures"
MANIFEST = ROOT / "engine" / "architect_engine" / "textures.json"  # read by the engine (furniture/finishes.py)
UA = {"User-Agent": "ArchitectAI-dev"}  # Poly Haven asks API clients to identify themselves
IDS = ["oak_veneer_01", "wood_floor", "walnut_veneer_02", "teak_veneer", "plywood", "rough_linen", "curly_teddy_natural",
       "velour_velvet", "brown_leather", "cotton_jersey", "granite_tile", "marble_01", "sandstone_blocks_05",
       "concrete_floor_02", "concrete_wall_003", "red_brick", "floor_tiles_06", "long_white_tiles", "white_plaster_02",
       "rough_block_wall",
       # approved 2026-11-07 (house design pass): parquet, terrazzo, marble tiles, dark veneer, boucle, wool rug, plaster
       "herringbone_parquet", "terrazzo_tiles", "marble_tiles", "rosewood_veneer1", "wool_boucle", "poly_wool_herringbone",
       "grey_plaster"]
MAPS = {"Diffuse": "diff", "nor_gl": "nor_gl", "Rough": "rough"}
HOST = "https://dl.polyhaven.org/"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def pin():
    files, sets = [], {}
    for tid in IDS:
        meta = json.loads(get(f"https://api.polyhaven.com/info/{tid}"))  # real-world size of one tile, in mm
        sets[tid] = {"name": meta["name"], "tile_mm": [round(v, 1) for v in meta["dimensions"]]}
        info = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        for key, short in MAPS.items():
            f = info[key]["1k"]["jpg"]
            files.append({"id": tid, "map": short, "url": f["url"], "md5": f["md5"], "size": f["size"],
                          "file": f"{tid}/{tid}_{short}_1k.jpg"})
    MANIFEST.write_text(json.dumps({"source": "Poly Haven (polyhaven.com)", "license": "CC0 1.0", "sets": sets, "files": files}, indent=1) + "\n",
                        encoding="utf-8")
    print(f"pinned {len(files)} files, {sum(f['size'] for f in files) / 2**20:.1f} MB")


def fetch():
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    bad = []
    for f in files:
        if not f["url"].startswith(HOST):  # only the approved host
            raise SystemExit(f"refusing {f['url']}: not on {HOST}")
        p = OUT / f["file"]
        if not (p.exists() and hashlib.md5(p.read_bytes()).hexdigest() == f["md5"]):
            data = get(f["url"])
            if hashlib.md5(data).hexdigest() != f["md5"]:
                bad.append(f["file"])
                continue
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
    ok = len(files) - len(bad)
    print(f"{ok}/{len(files)} files present and verified in {OUT}")
    if bad:
        raise SystemExit(f"checksum mismatch, not saved: {bad}")


if __name__ == "__main__":
    pin() if "--pin" in sys.argv else fetch()
