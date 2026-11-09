"""Photoreal renders of an ARCHITECT AI model with Blender Cycles (open source, already installed; nothing downloaded).

    py tools/render_cycles.py <base> [--samples 64] [--size 1600x1000] [--camera NAME ...]

<base>.obj and <base>.render.json come from SketchUp (RenderExport.export; the -House selftest writes them).
Each image is checked: not black, not blown out, not flat. Exit code 1 when any check fails.
"""

import argparse
import glob
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def blender():
    found = sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"))
    if not found:
        raise SystemExit("Blender not found under C:\\Program Files\\Blender Foundation (install it only with the owner's approval)")
    return found[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--samples", type=int, default=192)  # Q11 review: sharper; --size 3840x2400 for 4K
    ap.add_argument("--size", default="1600x1000")
    ap.add_argument("--camera", nargs="*", default=[])
    a = ap.parse_args()
    base = str(Path(a.base).resolve())
    w, h = a.size.lower().split("x")
    try:
        exe = blender()
    except SystemExit as e:  # the SketchUp button waits for the report: say why there is none
        Path(base + ".cycles_report.json").write_text(json.dumps({"error": str(e), "renders": []}), encoding="utf-8")
        raise
    p = subprocess.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(HERE / "blender_cycles.py"),
                        "--", base, str(a.samples), w, h, *a.camera], capture_output=True, text=True)
    if p.returncode:
        print(p.stdout[-3000:], p.stderr[-3000:])
        # the SketchUp button waits for this report: an error must end the wait too
        Path(base + ".cycles_report.json").write_text(json.dumps({"error": f"Blender failed ({p.returncode})", "renders": []}), encoding="utf-8")
        raise SystemExit(f"Blender failed ({p.returncode})")
    rep = json.loads(Path(base + ".cycles_report.json").read_text(encoding="utf-8"))
    bad = []
    for r in rep["renders"]:
        ok = 0.04 < r["mean"] < 0.92 and r["spread"] > 0.03 and r["clipped"] < 0.25
        bad += [] if ok else [r["camera"]]
        print(f"{'PASS' if ok else 'FAIL'} {r['camera']:<28} mean {r['mean']:.3f} spread {r['spread']:.3f} clipped {r['clipped']:.3f}  {r['file']}")
    print(f"materials matched {rep['materials_matched']}, unmatched {rep['materials_unmatched'][:8]}")
    if rep["materials_unmatched"] or not rep["renders"]:
        bad.append("materials")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
