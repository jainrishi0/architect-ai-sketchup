"""Sample-drawing intake: non-destructive inventory, quality report and preview for every drawing in
tests/fixtures/real/ (git-ignored). Run with the project Python:

    engine\\.venv\\Scripts\\python tools\\cad_intake.py [folder]

Writes only into <folder>/_reports/. Originals are hashed before and after; any change is reported as a failure.
DWG: only the release is read from the file header until the ODA File Converter is approved.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

from architect_engine.cad_compare import compare  # noqa: E402
from architect_engine.cad_inventory import RELEASES, inventory, sha256, summary  # noqa: E402
from architect_engine.cad_preview import preview_svg  # noqa: E402
from architect_engine.cad_quality import quality  # noqa: E402

TRUTH_TEMPLATE = {
    "drawing": "", "exported_by": "program and version, e.g. AutoCAD 2024", "drawn_in_unit": "mm | cm | m | in | ft",
    "storeys_in_file": 1,
    "counts": {"external_walls": None, "internal_walls": None, "doors": None, "windows": None, "openings": None,
               "columns": None, "beams": None, "rooms": None, "staircases": None},
    "wall_thicknesses": [{"value": None, "unit": "", "where": "e.g. external walls"}],
    "verified_dimensions": [{"what": "e.g. Living room width", "value": None, "unit": "", "between": "e.g. inner wall faces"}],
    "rooms": [{"name": "", "area": None, "unit": ""}],
    "layer_meanings": {"<layer name exactly as in the inventory>": "wall | door | window | column | ... | ignore"},
    "block_meanings": {"<block name exactly as in the inventory>": "door | window | furniture | fixture | ..."},
    "notes": "",
}


def dwg_release(path):
    head = Path(path).read_bytes()[:6].decode("ascii", "replace")
    return head, RELEASES.get(head)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def intake(folder):
    folder = Path(folder)
    out = folder / "_reports"
    out.mkdir(exist_ok=True)
    files = sorted(f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in (".dxf", ".dwg"))
    others = sorted(f.name for f in folder.iterdir() if f.is_file() and f.suffix.lower() not in (".dxf", ".dwg"))
    before = {f: sha256(f) for f in files}
    index, inventories = [], {}
    for f in files:
        row = {"file": f.name, "format": f.suffix[1:].upper(), "sha256": before[f], "bytes": f.stat().st_size}
        try:
            if f.suffix.lower() == ".dxf":
                inv = inventory(f)
                q = quality(f)
                write(out / f"{f.name}.inventory.json", inv)
                write(out / f"{f.name}.quality.json", q)
                pv = preview_svg(f, out / f"{f.name}.preview.svg")
                (out / f"{f.name}.inventory.txt").write_text(summary(inv), encoding="utf-8")
                inventories[f] = inv
                row.update(release=inv["release"], units=inv["units"]["name"] or "NOT SET", entities=inv["entity_count"],
                           layers=len(inv["layers"]), issues=len(inv["issues"]), quality=q["summary"],
                           preview_truncated=pv["truncated"])
            else:
                code, release = dwg_release(f)
                row.update(release=release or f"unknown header {code!r}",
                           status="DWG header read; full inventory needs the ODA File Converter (not installed)")
        except ValueError as e:
            row["error"] = str(e)
        truth = out / f"{f.name}.truth.json"
        if not truth.exists():  # never overwrite a sheet the user has filled in
            write(truth, {**TRUTH_TEMPLATE, "drawing": f.name})
        index.append(row)

    pairs = []
    stems = {}
    for f in files:
        stems.setdefault(f.stem.lower(), []).append(f)
    for group in stems.values():
        if len(group) < 2:
            continue
        dxf = [g for g in group if g in inventories]
        if len(dxf) >= 2:
            c = compare(inventories[dxf[0]], inventories[dxf[1]])
            write(out / f"compare_{dxf[0].name}_vs_{dxf[1].name}.json", c)
            pairs.append({"files": [d.name for d in dxf[:2]], "identical": c["identical"], "differences": c["differences"]})
        if any(g.suffix.lower() == ".dwg" for g in group):
            pairs.append({"files": [g.name for g in group],
                          "status": "DXF/DWG comparison waits for the ODA File Converter (not installed)"})

    after = {f: sha256(f) for f in files}
    changed = [f.name for f in files if before[f] != after[f]]
    report = {"folder": str(folder), "drawings": index, "comparisons": pairs, "ignored_files": others,
              "originals_unchanged": not changed, "changed_originals": changed}
    write(out / "INDEX.json", report)
    return report


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "fixtures" / "real"
    if not target.is_dir():
        sys.exit(f"folder not found: {target}")
    r = intake(target)
    for d in r["drawings"]:
        print(f"{d['file']}: {d.get('release')}  {d.get('units', '')}  {d.get('error') or d.get('status') or ''}")
    for c in r["comparisons"]:
        print("compare", c)
    print("originals unchanged:", r["originals_unchanged"])
    print(f"reports written to {target / '_reports'}")
    sys.exit(0 if r["originals_unchanged"] else 1)
