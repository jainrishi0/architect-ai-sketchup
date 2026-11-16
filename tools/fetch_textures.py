"""Download the approved CC0 textures (1k JPG) into assets/textures/ and verify each file's MD5.

Two sources, each with its own pinned manifest (committed); the images themselves are not in Git:
  Poly Haven  -> engine/architect_engine/textures.json      (single map files from dl.polyhaven.org)
  ambientCG   -> engine/architect_engine/textures_acg.json  (one ZIP per set from ambientcg.com; only the three map
                                                              images are taken out of it, by exact name, never a path)
  py tools/fetch_textures.py              download missing files, verify all (re-run safe)
  py tools/fetch_textures.py --pin        (maintainer) rebuild the Poly Haven manifest for IDS below
  py tools/fetch_textures.py --pin-acg    (maintainer) rebuild the ambientCG manifest for ACG_IDS below
Approved by the user: Poly Haven on 2026-11-05 / 2026-11-07; ambientCG on 2026-11-09 ("find more sites like these
and materials use those also"; licences checked in docs/ASSET_SOURCES.md). Both sources are CC0 1.0.
"""

import hashlib
import io
import json
import sys
import urllib.parse
import urllib.request
import zipfile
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

# ambientCG (approved 2026-11-09): floors, stone, tiles, plaster, panelling and fabric the palette was missing
ACG_MANIFEST = ROOT / "engine" / "architect_engine" / "textures_acg.json"
ACG_HOST = "https://ambientcg.com/get?file="
ACG_IDS = {  # set -> tile size in mm when the API gives none (dimension 0)
    "WoodFloor051": None, "WoodFloor064": 1200, "Tiles107": None, "Tiles143": None, "Marble012": 1200, "Marble016": 1200,
    "Marble014": 1200, "Travertine009": None, "Plaster001": 1500, "Fabric061": None, "Concrete034": None,
    "Terrazzo019L": None, "Wood092": None, "Bricks105": None,
    "Metal009": 600}  # 2026-11-15 (package F, owner: "you can download those"): linear brushed metal for steel, aluminium, brass
ACG_MAPS = {"Color": "diff", "NormalGL": "nor_gl", "Roughness": "rough"}
MAX_BYTES = 20 * 2**20  # per download (docs/ASSET_SOURCES.md rule 3)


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
    if "poly_wool_herringbone" in sets:  # bedroom-39 rug: the same scan at half scale (a fine loop pile); keeps the alias set across re-pins
        w = sets["poly_wool_herringbone"]["tile_mm"]
        sets["poly_wool_fine"] = {"name": "Poly Wool Herringbone, fine (bedroom-39 loop-pile rug: the same scan at half scale)", "tile_mm": [round(w[0] / 2, 1), round(w[1] / 2, 1)]}
    MANIFEST.write_text(json.dumps({"source": "Poly Haven (polyhaven.com)", "license": "CC0 1.0", "sets": sets, "files": files}, indent=1) + "\n",
                        encoding="utf-8")
    print(f"pinned {len(files)} files, {sum(f['size'] for f in files) / 2**20:.1f} MB")


def pin_acg():
    files, sets = [], {}
    for aid, fallback in ACG_IDS.items():
        q = urllib.parse.urlencode({"id": aid, "include": "downloadData,dimensionsData"})
        a = json.loads(get(f"https://ambientcg.com/api/v2/full_json?{q}"))["foundAssets"][0]
        zips = a["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]
        z = next(d for d in zips if d["attribute"] == "1K-JPG")
        if not z["downloadLink"].startswith(ACG_HOST) or z["size"] > MAX_BYTES:
            raise SystemExit(f"refusing {aid}: {z['downloadLink']} ({z['size']} bytes)")
        data = get(z["downloadLink"])
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for key, short in ACG_MAPS.items():
                member = f"{aid}_1K-JPG_{key}.jpg"
                body = zf.read(member)  # exact name: a missing map is an error, nothing else is ever taken
                files.append({"id": aid, "map": short, "url": z["downloadLink"], "member": member, "md5": hashlib.md5(body).hexdigest(),
                              "size": len(body), "file": f"{aid}/{member}"})
        cm = [a.get("dimensionX") or 0, a.get("dimensionY") or 0]
        tile = [v * 10.0 for v in cm] if all(cm) else [float(fallback or 1000)] * 2
        sets[aid] = {"name": a.get("displayName", aid), "tile_mm": tile}
    ACG_MANIFEST.write_text(json.dumps({"source": "ambientCG (ambientcg.com)", "license": "CC0 1.0", "sets": sets, "files": files}, indent=1) + "\n",
                            encoding="utf-8")
    print(f"pinned {len(files)} files from {len(sets)} ambientCG sets, {sum(f['size'] for f in files) / 2**20:.1f} MB")


def fetch_acg():
    if not ACG_MANIFEST.exists():
        return 0, []
    files = json.loads(ACG_MANIFEST.read_text(encoding="utf-8"))["files"]
    bad, zips = [], {}
    for f in files:
        if not f["url"].startswith(ACG_HOST):
            raise SystemExit(f"refusing {f['url']}: not on {ACG_HOST}")
        p = OUT / f["file"]
        if p.exists() and hashlib.md5(p.read_bytes()).hexdigest() == f["md5"]:
            continue
        if f["url"] not in zips:
            data = get(f["url"])
            if len(data) > MAX_BYTES:
                raise SystemExit(f"refusing {f['url']}: larger than {MAX_BYTES} bytes")
            zips[f["url"]] = zipfile.ZipFile(io.BytesIO(data))
        body = zips[f["url"]].read(f["member"])
        if hashlib.md5(body).hexdigest() != f["md5"]:
            bad.append(f["file"])
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
    return len(files), bad


def fetch():
    n_acg, bad_acg = fetch_acg()
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    bad = list(bad_acg)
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
    ok = len(files) + n_acg - len(bad)
    print(f"{ok}/{len(files) + n_acg} files present and verified in {OUT}")
    if bad:
        raise SystemExit(f"checksum mismatch, not saved: {bad}")


if __name__ == "__main__":
    pin() if "--pin" in sys.argv else pin_acg() if "--pin-acg" in sys.argv else fetch()
