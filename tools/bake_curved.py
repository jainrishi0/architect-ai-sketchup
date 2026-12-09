"""Bake the engine's curve-built furniture into the extension, so the Room Generator builds it inside SketchUp with no
engine call: one JSON a piece in extension/architect_ai/curved/ (parts with their finish, vertices and faces, in mm).

    python tools/bake_curved.py            (run from the repo root after changing lib_d / lib_e / curves.py)

The piece's footprint is centred on x = 0, y = 0 and it stands on z = 0; its front faces -y, as the generator's pieces do.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "engine"))
from architect_engine.furniture import catalog as K  # noqa: E402
from architect_engine.furniture import geom as g  # noqa: E402

PIECES = {"armchair_tub": {"width": 760, "depth": 740, "height": 820}, "executive_chair_shell": {}, "coffee_table_soft": {"width": 800, "depth": 800},
          "desk_executive": {}}
OUT = os.path.join(ROOT, "extension", "architect_ai", "curved")


def bake(tid, params):
    r = K.generate(tid, params, lod=2)
    meshes = list(K.world_meshes(r["tree"]))
    xs = [v[0] for _, vs, _ in meshes for v in vs]
    ys = [v[1] for _, vs, _ in meshes for v in vs]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    parts = []
    for node, vs, fs in meshes:
        m = g.Mesh()
        m.v, m.f = vs, fs
        assert g.check(m) == (True, True), (tid, node["name"])
        mat = node.get("material") or {}
        parts.append({"name": node["name"], "role": node.get("role") or node["name"].lower(), "finish": mat.get("id"), "rgb": mat.get("color") or [200, 200, 200],
                      "set": (mat.get("texture") or {}).get("set"), "roughness": mat.get("roughness", 0.7), "metallic": mat.get("metallic", 0),
                      "v": [[round(v[0] - cx, 2), round(v[1] - cy, 2), round(v[2], 2)] for v in vs], "f": fs})
    return {"id": tid, "label": r["name"], "size_mm": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(v[2] for _, vs, _ in meshes for v in vs), 1)],
            "faces": sum(len(p["f"]) for p in parts), "parts": parts}


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for tid, params in PIECES.items():
        d = bake(tid, params)
        with open(os.path.join(OUT, tid + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, separators=(",", ":"))
        print(tid, d["size_mm"], d["faces"], "faces,", len(d["parts"]), "parts,", os.path.getsize(os.path.join(OUT, tid + ".json")) // 1024, "KB")
