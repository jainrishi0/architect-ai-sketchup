"""Build a whole house from a CAD plan: reads the SketchUp intake dump and the drawing profile (both private, in
tests/fixtures/real/_reports/), writes <drawing>.house_ops.json for the SketchUp build step and prints the report.

    engine\\.venv\\Scripts\\python tools\\house_from_plan.py tests\\fixtures\\real\\_reports\\house [design.json]
    engine\\.venv\\Scripts\\python tools\\house_from_plan.py --synthetic [design.json]
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from architect_engine import cad_house  # noqa: E402
from architect_engine.furniture import geom as g  # noqa: E402
from architect_engine.furniture.catalog import world_meshes  # noqa: E402


def main(base, design_file=None):
    design = json.loads(Path(design_file).read_text(encoding="utf-8")) if design_file else None  # AI0 design specification
    if base == "--synthetic":  # the Q0 test house (engine/tests/house_fixture.py): no private drawing involved
        sys.path.insert(0, str(ROOT / "engine" / "tests"))
        import house_fixture as F

        dump, profile = F.dump(), F.profile()
        base = str(ROOT / "tmp" / "synthetic" / "house")
        Path(base).parent.mkdir(parents=True, exist_ok=True)
        for suffix, data in (("sketchup_import", dump), ("profile", profile)):  # inputs for the SketchUp -Flow test (AI1)
            Path(f"{base}.{suffix}.json").write_text(json.dumps(data), encoding="utf-8")
    else:
        dump = json.loads(Path(f"{base}.sketchup_import.json").read_text(encoding="utf-8"))
        profile = json.loads(Path(f"{base}.profile.json").read_text(encoding="utf-8"))
    out = cad_house.build(dump, profile, design=design)
    lib = os.environ.get("ARCHITECT_AI_MODELS")  # the model library folder: real .skp models where one fits (docs/MODEL_LIBRARY.md)
    if lib:
        from architect_engine import models as M
        out["report"]["models"] = M.apply(out["operations"], M.from_library(lib))
        print("model library:", json.dumps(out["report"]["models"]), file=sys.stderr)
    bad = []  # every generated tree must be closed solids (walls / slabs are checked in SketchUp)
    for op in out["operations"]:
        if op["op"] == "furniture":
            for n, vs, fs in world_meshes(op["tree"]):
                m = g.Mesh()
                m.v, m.f = vs, fs
                if g.check(m) != (True, True):
                    bad.append(f"{op['name']}/{n['name']}")
        elif op["op"] == "solid" and not op["category"].startswith("Stairs"):
            m = g.Mesh()
            m.v, m.f = op["mesh"]["v"], op["mesh"]["f"]
            if g.check(m) != (True, True):
                bad.append(op["name"])
    out["report"]["not_closed"] = bad
    Path(f"{base}.house_ops.json").write_text(json.dumps(out), encoding="utf-8")
    print(json.dumps(out["report"], indent=1))
    print(len(out["operations"]), "operations")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
