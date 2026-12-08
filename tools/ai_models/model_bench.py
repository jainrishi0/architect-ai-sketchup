"""Score sheet for photo-to-model: every picture in a folder through FurniMaker's mesh route, each result measured
against its own picture, one row per picture in scores.csv. The number to move when the pipeline changes.

    python tools/ai_models/model_bench.py PICTURES_DIR OUT_DIR [--seeds 42,7] [--faces 25000] [--only chair]
    python tools/ai_models/model_bench.py --selftest

PICTURES_DIR: *.png / *.jpg, and an optional sizes.json {"chair": [780, 800, 820]} in mm (default 600 x 600 x 800).
--seeds: several tries per picture; the best outline is kept (the others stay in the folder and in tries.csv).
Runs on the GPU, about 7 to 20 minutes a try. A picture that fails is a row with its reason, not a stop.
"""
import argparse, csv, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "extension", "architect_ai", "furnimaker", "furnimaker_mesh.py")
PY = os.environ.get("FURNIMAKER_PYTHON", "A:/SKETCHUP/FurniMaker/venv/Scripts/python.exe")
COLS = ["picture", "seed", "verdict", "outline_percent", "colour_off_percent", "pieces", "open_edges_percent", "backend", "cut_out", "seconds", "note"]
ORDER = {"matches": 0, "close": 1, "does not match": 2, "not measured": 3}


def row(name, seed, result):
    """One score row from a furnimaker_mesh result (or its failure)."""
    st = result.get("stats") or {}
    fit = st.get("fit") or {}
    m = fit.get("match") or {}
    sol = m.get("solid") or {}
    note = result.get("error") or fit.get("why") or "; ".join(m.get("differences") or [])
    return {"picture": name, "seed": seed, "verdict": m.get("verdict") or ("failed" if not result.get("ok") else "not measured"),
            "outline_percent": m.get("outline_percent", ""), "colour_off_percent": m.get("colour_off_percent", ""),
            "pieces": sol.get("pieces", ""), "open_edges_percent": sol.get("open_edges_percent", ""), "backend": st.get("backend", ""),
            "cut_out": st.get("cut_out", ""), "seconds": st.get("seconds", ""), "note": str(note)[:300]}


def best(rows):
    """The try to keep: the better verdict, then the higher outline, then the lower colour error."""
    return min(rows, key=lambda r: (ORDER.get(r["verdict"], 9), -(r["outline_percent"] or 0), r["colour_off_percent"] or 100))


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)


def run(a):
    pics = sorted(f for f in os.listdir(a.pictures) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and (not a.only or a.only in f))
    sizes = {}
    if os.path.isfile(os.path.join(a.pictures, "sizes.json")):
        with open(os.path.join(a.pictures, "sizes.json"), encoding="utf-8") as f:
            sizes = json.load(f)
    tries, kept = [], []
    for pic in pics:
        name = os.path.splitext(pic)[0]
        mine = []
        for seed in a.seeds:
            job = os.path.join(a.out, f"{name}_s{seed}")
            os.makedirs(job, exist_ok=True)
            res = os.path.join(job, "result.json")
            cmd = [PY, MESH, os.path.join(a.pictures, pic), res, "--size", *[str(v) for v in sizes.get(name, [600, 600, 800])],
                   "--faces", str(a.faces), "--seed", str(seed), "--backend", "trellis"]
            with open(os.path.join(job, "log.txt"), "w", encoding="utf-8") as log:
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
            try:
                with open(res, encoding="utf-8") as f:
                    result = json.load(f)
            except (OSError, ValueError) as e:
                result = {"ok": False, "error": f"no result ({type(e).__name__}); see {job}/log.txt"}
            mine.append(row(name, seed, result))
            print(json.dumps(mine[-1]), flush=True)
            write(os.path.join(a.out, "tries.csv"), tries + mine)
        tries += mine
        kept.append(best(mine))
        write(os.path.join(a.out, "scores.csv"), kept)
    n = len(kept)
    print(f"{n} picture(s): {sum(r['verdict'] == 'matches' for r in kept)} match, {sum(r['verdict'] == 'close' for r in kept)} close, "
          f"mean outline {round(sum(r['outline_percent'] or 0 for r in kept) / max(n, 1))} %")


def selftest():
    good = {"ok": True, "stats": {"backend": "trellis2", "cut_out": "sam", "seconds": 400, "fit": {"match": {
        "verdict": "close", "outline_percent": 91, "colour_off_percent": 6, "solid": {"pieces": 1, "open_edges_percent": 0.0}, "differences": ["top: 4 % extra"]}}}}
    worse = json.loads(json.dumps(good))
    worse["stats"]["fit"]["match"].update(verdict="does not match", outline_percent=95)
    a, b, c = row("chair", 42, good), row("chair", 7, worse), row("chair", 1, {"ok": False, "error": "CUDA out of memory"})
    assert a["verdict"] == "close" and a["outline_percent"] == 91 and a["pieces"] == 1 and a["note"] == "top: 4 % extra", a
    assert c["verdict"] == "failed" and c["note"] == "CUDA out of memory" and c["outline_percent"] == "", c
    assert best([b, c, a]) is a, "the better verdict wins over a higher outline, and a failure never wins"
    assert set(a) == set(COLS)
    print("model_bench selftest: ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("pictures")
    ap.add_argument("out")
    ap.add_argument("--seeds", type=lambda s: [int(x) for x in s.split(",")], default=[42])
    ap.add_argument("--faces", type=int, default=25000)
    ap.add_argument("--only")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    run(a)
