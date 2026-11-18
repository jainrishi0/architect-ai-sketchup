"""Curated Poly Haven (CC0) set for interiors: 8 HDRIs + 20 PBR textures, fetched one by one from the official API.
usage: python polyhaven_library.py [--fetch] [--register] [--check]
  --fetch     download what is missing (2K, jpg maps diff / nor_gl / rough / ao), verify md5, write polyhaven/manifest.json
  --register  add each texture to the Library as "mat:polyhaven/<id>" in _assets/assets.json (a backup is kept beside it once)
  --check     selftest: every listed file exists with the manifest size and md5, every library entry points at a real image
Everything lands in <library>/_materials/polyhaven/ (library = A:\\SKETCHUP\\ArchitectAI Models, or $ARCHITECT_AI_MODELS_DIR):
  <id>/<id>_diff_2k.jpg, _nor_gl_2k.jpg, _rough_2k.jpg, _ao_2k.jpg   and   hdri/<id>_<res>.hdr
Licence: CC0 1.0 (https://polyhaven.com/license). No bulk download: only the ids listed below. No sign-in, no key.
Not on Poly Haven (checked 2026-11-19): travertine, brushed bronze / brass. Use Architextures / ambientCG for those."""
import argparse, hashlib, json, os, sys, time, urllib.request

LIB = os.environ.get("ARCHITECT_AI_MODELS_DIR", r"A:\SKETCHUP\ArchitectAI Models")
OUT = os.path.join(LIB, "_materials", "polyhaven")
STORE = os.path.join(LIB, "_assets", "assets.json")
API = "https://api.polyhaven.com/"
HOST = "https://dl.polyhaven.org/"
UA = {"User-Agent": "ArchitectAI-dev"}  # Poly Haven asks API clients to identify themselves
HDRIS = {  # id -> resolution (warm interiors, window light, evening lamps)
    "lythwood_lounge": "4k", "cayley_interior": "4k", "anniversary_lounge": "2k", "kiara_interior": "2k", "wooden_lounge": "2k",
    "warm_reception_dinner": "2k", "lythwood_room": "2k", "relax_inn_seaview_suite": "2k"}
TEXTURES = {  # id -> Library category (assets.rb MATERIAL_CATS)
    "oak_wood_planks": "wood", "wood_floor": "wood", "rectangular_parquet": "wood", "herringbone_parquet": "wood",
    "oak_veneer_01": "wood", "white_oak_veneer": "wood", "washed_grey_oak_veneer": "wood", "mocha_oak_veneer": "wood",
    "rough_linen": "fabric", "velour_velvet": "fabric", "wool_boucle": "fabric", "curly_teddy_natural": "fabric",
    "polar_fleece": "fabric", "crepe_satin": "fabric",
    "marble_01": "stone", "terrazzo_tiles": "tile", "grey_cartago_01": "tile",
    "beige_wall_001": "plaster", "white_plaster_02": "plaster", "clay_plaster": "plaster"}
MAPS = {"diff": "Diffuse", "nor_gl": "nor_gl", "rough": "Rough", "ao": "AO"}
RES = "2k"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def j(path):
    return json.loads(get(API + path))


def fetch_file(f, dest):
    """f = API record {url, md5, size}. Skips a file already right; refuses any host but dl.polyhaven.org."""
    if not f["url"].startswith(HOST):
        raise ValueError("unexpected host " + f["url"])
    if os.path.isfile(dest) and md5(dest) == f["md5"]:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = get(f["url"])
    if hashlib.md5(data).hexdigest() != f["md5"]:
        raise ValueError("md5 mismatch for " + f["url"])
    with open(dest, "wb") as fh:
        fh.write(data)


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 22), b""):
            h.update(c)
    return h.hexdigest()


def fetch():
    items = []
    for hid, res in HDRIS.items():
        f = j("files/" + hid)["hdri"][res]["hdr"]
        dest = os.path.join(OUT, "hdri", f"{hid}_{res}.hdr")
        fetch_file(f, dest)
        info = j("info/" + hid)
        items.append({"kind": "hdri", "id": hid, "name": info["name"], "authors": list(info.get("authors", {})), "file": os.path.relpath(dest, OUT).replace("\\", "/"),
                      "bytes": os.path.getsize(dest), "md5": f["md5"], "sha256": sha256(dest), "source": "https://polyhaven.com/a/" + hid, "licence": "CC0 1.0"})
        print("hdri", hid, res, items[-1]["bytes"], flush=True)
        time.sleep(0.5)
    for tid, cat in TEXTURES.items():
        files = j("files/" + tid)
        info = j("info/" + tid)
        got = {}
        for key, api_key in MAPS.items():
            rec = files.get(api_key, {}).get(RES, {}).get("jpg")
            if not rec:
                continue
            dest = os.path.join(OUT, tid, f"{tid}_{key}_{RES}.jpg")
            fetch_file(rec, dest)
            got[key] = {"file": os.path.relpath(dest, OUT).replace("\\", "/"), "bytes": os.path.getsize(dest), "md5": rec["md5"], "sha256": sha256(dest)}
        dim = info.get("dimensions") or [1000, 1000]  # Poly Haven gives the real size of one tile in mm
        items.append({"kind": "texture", "id": tid, "name": info["name"], "category": cat, "authors": list(info.get("authors", {})), "tile_mm": [float(dim[0]), float(dim[1])],
                      "maps": got, "source": "https://polyhaven.com/a/" + tid, "licence": "CC0 1.0"})
        print("tex", tid, sorted(got), flush=True)
        time.sleep(0.5)
    man = {"source": "Poly Haven (polyhaven.com), official API api.polyhaven.com", "licence": "CC0 1.0 (https://polyhaven.com/license)", "fetched": time.strftime("%Y-%m-%d"),
           "resolution": RES, "total_bytes": sum(m["bytes"] for i in items for m in ([i] if i["kind"] == "hdri" else i["maps"].values())), "items": items}
    json.dump(man, open(os.path.join(OUT, "manifest.json"), "w"), indent=1)
    print("total MB", round(man["total_bytes"] / 1e6))


def mean_rgb(path):
    from PIL import Image
    im = Image.open(path).convert("RGB").resize((1, 1), Image.BOX)
    return [int(v) for v in im.getpixel((0, 0))]


def register():
    man = json.load(open(os.path.join(OUT, "manifest.json")))
    data = json.load(open(STORE)) if os.path.isfile(STORE) else {}
    data.setdefault("items", {})
    bak = STORE + ".before_polyhaven"
    if os.path.isfile(STORE) and not os.path.isfile(bak):
        with open(STORE, "rb") as a, open(bak, "wb") as b:
            b.write(a.read())
    n = 0
    for t in man["items"]:
        if t["kind"] != "texture":
            continue
        diff = os.path.join(OUT, t["maps"]["diff"]["file"])
        rel = os.path.relpath(diff, LIB).replace("\\", "/")
        data["items"][f"mat:polyhaven/{t['id']}"] = {
            "name": t["name"], "category": t["category"], "room": "any", "added": time.strftime("%Y-%m-%dT%H:%M:%S"), "texture": rel,
            "tile_mm": t["tile_mm"], "rgb": mean_rgb(diff), "source": "Poly Haven CC0",
            "pbr": {k: os.path.relpath(os.path.join(OUT, v["file"]), LIB).replace("\\", "/") for k, v in t["maps"].items()}}
        n += 1
    tmp = STORE + ".tmp"
    json.dump(data, open(tmp, "w"), indent=1)
    os.replace(tmp, STORE)
    print("registered", n)


def check():
    man = json.load(open(os.path.join(OUT, "manifest.json")))
    files = [i for i in man["items"] if i["kind"] == "hdri"] + [m for i in man["items"] if i["kind"] == "texture" for m in i["maps"].values()]
    for f in files:
        p = os.path.join(OUT, f["file"])
        assert os.path.getsize(p) == f["bytes"] and md5(p) == f["md5"], p
    ntex = sum(1 for i in man["items"] if i["kind"] == "texture")
    nh = sum(1 for i in man["items"] if i["kind"] == "hdri")
    data = json.load(open(STORE))
    reg = {k: v for k, v in data["items"].items() if k.startswith("mat:polyhaven/")}
    for k, v in reg.items():
        assert os.path.isfile(os.path.join(LIB, v["texture"])), k
    assert len(reg) == ntex, (len(reg), ntex)
    assert man["total_bytes"] < 5 * 2**30
    print(f"PASS {nh} hdri, {ntex} textures, {len(files)} files verified, {round(man['total_bytes'] / 1e6)} MB, {len(reg)} in Library")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for f in ("fetch", "register", "check"):
        ap.add_argument("--" + f, action="store_true")
    a = ap.parse_args()
    if a.fetch:
        fetch()
    if a.register:
        register()
    if a.check or not (a.fetch or a.register):
        check()
