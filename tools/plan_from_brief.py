"""AI4c: a brief -> room programme -> a drafted plan, its checks, the engine's build input and a plan sketch.

    engine\\.venv\\Scripts\\python tools/plan_from_brief.py [brief.json | --text "client brief"] [out_dir]

With --text the local model reads the brief first (llm.extract_brief); with a JSON file (a brief as extract_brief
returns it) no model is used. Writes <out>/plan.coohom.json, plan.sketchup_import.json, plan.profile.json (for
tools/house_from_plan.py and the SketchUp -House build), checks.json, report.json and plan.svg.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

from architect_engine import layout_solver  # noqa: E402

PREMIUM = {"bhk": 3, "carpet_sqft": 3000, "floors": 1, "rooms": [{"type": "theatre", "count": 1}],
           "must_have": ["island kitchen with breakfast bar", "walk-in wardrobes", "staff room", "pooja", "home theatre"],
           "avoid": ["rooms opening at the entrance"], "unclear": []}
COLOURS = {"public": "#efe3cf", "semi-private": "#e3d6ef", "private": "#d6e6ef", "service": "#e6efd6"}


def svg(p, scale=0.04):
    W, D = p.W * scale, p.D * scale
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 {W + 40} {D + 40}" font-family="sans-serif">',
           f'<rect x="-20" y="-20" width="{W + 40}" height="{D + 40}" fill="#fff"/>']
    Y = lambda y: D - y * scale  # noqa: E731  north up
    for rid, (name, kind, zone, x0, y0, x1, y1) in p.rooms.items():
        out.append(f'<rect x="{x0 * scale}" y="{Y(y1)}" width="{(x1 - x0) * scale}" height="{(y1 - y0) * scale}" '
                   f'fill="{COLOURS.get(zone, "#eee")}" stroke="#555" stroke-width="0.6"/>')
        out.append(f'<text x="{(x0 + x1) / 2 * scale}" y="{Y((y0 + y1) / 2)}" font-size="7" text-anchor="middle">{name}</text>')
        out.append(f'<text x="{(x0 + x1) / 2 * scale}" y="{Y((y0 + y1) / 2) + 8}" font-size="6" text-anchor="middle" fill="#555">'
                   f'{p.area(rid):.1f} m²</text>')
    for blk, x0, y0, x1, y1, rot in p.furniture:
        out.append(f'<rect x="{x0 * scale}" y="{Y(y1)}" width="{(x1 - x0) * scale}" height="{(y1 - y0) * scale}" fill="none" stroke="#a66" stroke-width="0.4"/>')
    for did, a, b, x, y, w in p.doors:
        hz = p.door_horiz(x, y) or y in (0, p.D)
        x0, y0, x1, y1 = (x - w / 2, y, x + w / 2, y) if hz else (x, y - w / 2, x, y + w / 2)
        out.append(f'<line x1="{x0 * scale}" y1="{Y(y0)}" x2="{x1 * scale}" y2="{Y(y1)}" stroke="#c33" stroke-width="2.5"/>')
    for a, b, x0, y0, x1, y1 in p.passages:
        out.append(f'<line x1="{x0 * scale}" y1="{Y(y0)}" x2="{x1 * scale}" y2="{Y(y1)}" stroke="#fff" stroke-width="2.5"/>')
    for r, x, y, w, *_ in p.windows:
        hz = y in (0, p.D)
        x0, y0, x1, y1 = (x - w / 2, y, x + w / 2, y) if hz else (x, y - w / 2, x, y + w / 2)
        out.append(f'<line x1="{x0 * scale}" y1="{Y(y0)}" x2="{x1 * scale}" y2="{Y(y1)}" stroke="#39c" stroke-width="2.5"/>')
    out.append("</svg>")
    return "\n".join(out)


def main(args):
    out = Path(args[1]) if len(args) > 1 and not args[0] == "--text" else ROOT / "tmp" / "solver_plan"
    if args and args[0] == "--text":
        from architect_engine import llm
        brief = llm.extract_brief(args[1])["brief"]
        out = Path(args[2]) if len(args) > 2 else out
    elif args:
        brief = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    else:
        brief = PREMIUM
    r = layout_solver.from_brief(brief, str(out))
    p = layout_solver.solve(r["programme"])["plan"]
    (out / "plan.svg").write_text(svg(p), encoding="utf-8")
    r["checks"] = [(c["check"], c["pass"], c["detail"]) for c in r["checks"]]
    for n, ok, d in r["checks"]:
        print(("PASS " if ok else "FAIL ") + f"{n:66s} {d if not ok else ''}")
    rep = r["report"]
    print(f"\n{rep['checks_passed']}/{rep['checks']} checks; footprint {rep['footprint_mm'][0]} x {rep['footprint_mm'][1]} mm; "
          f"carpet {rep['carpet_m2']} m2 (target {rep['target_carpet_m2']}); not placed: {rep['not_placed']}")
    return 0 if rep["checks_passed"] == rep["checks"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
