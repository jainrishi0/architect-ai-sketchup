"""Photoreal render assets (Q11): a CC0 sky HDRI and CC0 lawn / paving textures from Poly Haven's official API.

    py tools/fetch_render_assets.py --pin   # resolve the pinned ids to URLs + MD5 (writes tools/render_assets.json)
    py tools/fetch_render_assets.py         # download what the manifest lists, verifying every MD5

Same rules as the texture library (docs/ASSET_SOURCES.md): official domain only, a 20 MB cap per file, MD5 checked, cached
in the git-ignored assets/render/. Images (.hdr / .jpg) and, since L4, three CC0 plant models (glTF: .gltf / .bin / .jpg,
data only, never executed). The owner approved these downloads on 2026-11-09.
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).resolve().parent / "render_assets.json"
OUT = ROOT / "assets" / "render"
UA = {"User-Agent": "ArchitectAI-dev"}
CAP = 20 * 1024 * 1024
HDRI = "kloofendal_48d_partly_cloudy_puresky"
TEXTURES = {"lawn": "leafy_grass", "paving": "patterned_concrete_pavers_03"}
MAPS = {"diff": "Diffuse", "nor_gl": "nor_gl", "rough": "Rough"}
MODELS = {"plant": ("potted_plant_01", "potted_plant_02", "potted_plant_04")}  # L4: real plants replace the stylised ones
SUFFIXES = (".hdr", ".jpg", ".png", ".gltf", ".bin")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def pin():
    files = []
    h = json.loads(get(f"https://api.polyhaven.com/files/{HDRI}"))["hdri"]["2k"]["hdr"]
    files.append({"role": "sky", "id": HDRI, "file": f"{HDRI}_2k.hdr", **{k: h[k] for k in ("url", "md5", "size")}})
    for role, tid in TEXTURES.items():
        info = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        meta = json.loads(get(f"https://api.polyhaven.com/info/{tid}"))
        for short, key in MAPS.items():
            f = info[key]["1k"]["jpg"]
            files.append({"role": role, "id": tid, "map": short, "file": Path(f["url"]).name, "tile_mm": meta.get("dimensions"),
                          **{k: f[k] for k in ("url", "md5", "size")}})
    for role, ids in MODELS.items():
        for mid in ids:
            g = json.loads(get(f"https://api.polyhaven.com/files/{mid}"))["gltf"]["1k"]["gltf"]
            files.append({"role": role, "id": mid, "file": f"{mid}/{Path(g['url']).name}", **{k: g[k] for k in ("url", "md5", "size")}})
            for rel, inc in (g.get("include") or {}).items():
                files.append({"role": role, "id": mid, "file": f"{mid}/{rel}", **{k: inc[k] for k in ("url", "md5", "size")}})
    for f in files:
        if not f["url"].startswith("https://dl.polyhaven.org/") or f["size"] > CAP or not f["file"].endswith(SUFFIXES) or ".." in f["file"]:
            raise SystemExit(f"refused: {f['url']} ({f['size']} bytes)")
    MANIFEST.write_text(json.dumps({"source": "Poly Haven (polyhaven.com)", "license": "CC0 1.0", "files": files}, indent=1), encoding="utf-8")
    print(f"pinned {len(files)} files")


def fetch():
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for f in man["files"]:
        p = OUT / f["file"]
        if p.exists() and hashlib.md5(p.read_bytes()).hexdigest() == f["md5"]:
            continue
        if not f["url"].startswith("https://dl.polyhaven.org/") or f["size"] > CAP or not f["file"].endswith(SUFFIXES) or ".." in f["file"]:
            raise SystemExit(f"refused: {f['url']}")
        p.parent.mkdir(parents=True, exist_ok=True)
        data = get(f["url"])
        if hashlib.md5(data).hexdigest() != f["md5"]:
            raise SystemExit(f"MD5 mismatch: {f['file']}")
        p.write_bytes(data)
        print(f"fetched {f['file']} ({len(data) // 1024} KB)")
    print(f"{len(man['files'])} files verified in {OUT}")


if __name__ == "__main__":
    pin() if "--pin" in sys.argv else fetch()
