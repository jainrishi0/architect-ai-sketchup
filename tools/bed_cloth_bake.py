"""Decimate the raw Blender cloth (tools/bed_cloth_sim.py) with Open3D (tools/ai_models/mesh_tools.py) and store it where platform_bed loads it.
usage: py tools/bed_cloth_bake.py RAW_DIR [faces=30000]  -> engine/architect_engine/assets/bed_cloth/duvet.npz, throw.npz
The cloth is a single open surface; the generator thickens it (14 mm duvet, 9 mm throw) and closes the rim."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ai_models"))
import mesh_tools as MT  # noqa: E402

OUT = os.path.join(HERE, "..", "engine", "architect_engine", "assets", "bed_cloth")


def main():
    raw, faces = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 30000
    os.makedirs(OUT, exist_ok=True)
    for name in ("duvet", "throw"):
        z = np.load(os.path.join(raw, name + "_raw.npz"))
        v, f = z["verts"], z["faces"]
        if len(f) > faces:  # floaters off: the cloth is one piece; no smoothing (keeps the fold crests)
            try:
                v, f = MT.process_in_venv(v, f, faces=faces, floaters=0)
            except Exception as e:  # noqa: BLE001
                print("decimate failed, keeping raw:", e)
        np.savez_compressed(os.path.join(OUT, name + ".npz"), verts=np.asarray(v, np.float32), faces=np.asarray(f, np.int32))
        print(name, len(v), "verts", len(f), "tris")


if __name__ == "__main__":
    main()
