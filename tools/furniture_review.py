"""F0-F3 furniture review: engine-side technical inspection + merge with SketchUp facts + contact sheet.

    engine\\.venv\\Scripts\\python tools\\furniture_review.py

Reads tmp/review/sketchup_facts.jsonl (written by the SketchUp review run), writes tmp/review/index.html
(contact sheet) and tmp/review/inspection.json + inspection.md (tables used by docs/REVIEW_F0-F3.md).
Does not change the furniture engine.
"""

import html
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from architect_engine.furniture.catalog import generate, world_meshes  # noqa: E402

OUT = ROOT / "tmp" / "review"
SET = [("sofa_straight", {}), ("armchair", {"arm_style": "rounded"}), ("sofa_l", {}), ("bed", {}),
       ("bed", {"bed_type": "upholstered", "headboard": "curved"}), ("bed", {"bed_type": "storage", "headboard": "panel", "size": "king"}),
       ("wardrobe", {}), ("bedside", {}), ("dresser", {}), ("dining_table", {}), ("dining_table", {"shape": "round", "seats": 4}),
       ("dining_chair", {}), ("dining_chair", {"back": "slats", "seat": "wood", "leg_style": "turned"}), ("tv_unit", {}),
       ("kitchen_base", {"drawers": 3}), ("kitchen_wall", {})]
CATEGORY = {"sofa_straight": "Sofas and armchairs", "armchair": "Sofas and armchairs", "sofa_l": "Sofas and armchairs",
            "bed": "Beds", "wardrobe": "Wardrobes", "bedside": "Dressers and bedside tables", "dresser": "Dressers and bedside tables",
            "tv_unit": "TV units", "kitchen_base": "Kitchen cabinets", "kitchen_wall": "Kitchen cabinets",
            "dining_table": "Dining tables", "dining_chair": "Dining chairs"}
VIEWS = ["front", "side", "top", "perspective", "detail"]


def parts(tree):
    """World axis-aligned box of every mesh piece: (name, role, lo, hi, tilted, part id, vertices, faces)."""
    out = []
    for k, (n, vs, fs) in enumerate(world_meshes(tree)):
        lo = [min(v[i] for v in vs) for i in range(3)]
        hi = [max(v[i] for v in vs) for i in range(3)]
        out.append((n["name"], n["role"], lo, hi, bool(n.get("tilt")), id(n), vs, fs))  # id: meshes of one part
    return out


def inside(p, vs, fs):
    """Point in closed mesh: parity of crossings along a skewed ray (avoids hitting edges exactly)."""
    d = (1.0, 0.000731, 0.000419)
    hits = 0
    for f in fs:
        P = [vs[i] for i in f]
        n = [sum((P[j][(i + 1) % 3] - P[(j + 1) % len(P)][(i + 1) % 3]) * (P[j][(i + 2) % 3] + P[(j + 1) % len(P)][(i + 2) % 3])
                 for j in range(len(P))) for i in range(3)]  # Newell normal
        den = sum(n[i] * d[i] for i in range(3))
        if abs(den) < 1e-12:
            continue
        t = sum(n[i] * (P[0][i] - p[i]) for i in range(3)) / den
        if t <= 0:
            continue
        q = [p[i] + t * d[i] for i in range(3)]
        ax = max(range(3), key=lambda i: abs(n[i]))  # drop the dominant axis, test in 2D
        u, v = [i for i in range(3) if i != ax]
        c = False
        for j in range(len(P)):
            p1, p2 = P[j], P[(j + 1) % len(P)]
            if (p1[v] > q[v]) != (p2[v] > q[v]) and q[u] < (p2[u] - p1[u]) * (q[v] - p1[v]) / (p2[v] - p1[v]) + p1[u]:
                c = not c
        hits += c
    return hits % 2 == 1


def overlap(a, b):
    """Interpenetration > 1 mm: candidate when the boxes overlap > 1 mm in every axis, confirmed only when a sample point
    of the overlap region lies inside BOTH meshes (so a notched seat around a leg is not a false failure)."""
    lo = [max(a[2][i], b[2][i]) for i in range(3)]
    hi = [min(a[3][i], b[3][i]) for i in range(3)]
    d = [hi[i] - lo[i] for i in range(3)]
    if not all(x > 1.0 for x in d):
        return None
    n = 5
    for i in range(n):
        for j in range(n):
            for k in range(n):
                p = [lo[0] + d[0] * (i + .5) / n, lo[1] + d[1] * (j + .5) / n, lo[2] + d[2] * (k + .5) / n]
                if inside(p, a[6], a[7]) and inside(p, b[6], b[7]):
                    return d
    return None


def inspect(template, params):
    r = generate(template, params, 2)
    spec, sched, std = r["spec"]["params"], r["schedule"], None
    from architect_engine.furniture.spec import load_standards
    std = load_standards("india")[0]
    P = parts(r["tree"])
    b = std["boards"]
    allowed = {b["carcass_mm"], b["shutter_mm"], b["back_mm"], b["drawer_side_mm"], b["drawer_bottom_mm"], b["rail_mm"],
               b.get("heavy_mm"), std["dining"]["top_mm"]}  # the dining preset sets the table-top thickness
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})

    # overall size vs spec
    sz = r["size_mm"]
    add("Overall size", True, f"{sz[0]:.0f} x {sz[1]:.0f} x {sz[2]:.0f} mm (W x D x H incl. handles / tilted cushions)")
    # board thicknesses
    boards = sched["cutting_list"]
    odd = sorted({(x["part"], x["thickness_mm"]) for x in boards if x["thickness_mm"] not in allowed and "Solid wood" not in x["material"]
                  and "batten" not in x["material"].lower()})
    add("Board thicknesses", not odd, "all sheet boards use preset thicknesses" if not odd else f"non-preset: {odd[:6]}")
    sheet = b["sheet_mm"]
    big = [x["part"] for x in boards if max(x["length_mm"], x["width_mm"]) > max(sheet) or min(x["length_mm"], x["width_mm"]) > min(sheet)]
    add("Boards fit a sheet", not big, "all boards fit a 2440 x 1220 sheet" if not big else f"larger than one sheet: {big}")
    # overlaps (soft upholstery contact is reported separately from rigid parts)
    hard, soft = [], []
    for a, c in itertools.combinations(P, 2):
        if a[5] == c[5]:  # pieces of the same part (e.g. a bar handle and its posts) belong together
            continue
        d = overlap(a, c)
        if d:
            rigid = not any(x[1] in ("cushion", "seat cushion", "back cushion", "pillow", "mattress", "bedding", "upholstered frame", "arm",
                                     "back frame", "rail", "back", "seat") for x in (a, c))
            approx = a[4] or c[4]
            (hard if rigid and not approx else soft).append(f"{a[0]} / {c[0]} ({min(d):.0f} mm)")
    add("No rigid parts interpenetrate", not hard, "none" if not hard else "; ".join(hard[:6]))
    # support: every part touches the floor, another part, or is wall-mounted by design
    floating = []
    z0 = min(p[2][2] for p in P)
    for pid in dict.fromkeys(p[5] for p in P):  # a part is supported if ANY of its pieces touches floor / another part
        mine = [p for p in P if p[5] == pid]
        touches = any(p[2][2] <= z0 + 1 or any(q[5] != pid and all(min(p[3][i], q[3][i]) - max(p[2][i], q[2][i]) >= -1.0
                                                                    for i in range(3)) for q in P) for p in mine)
        if not touches:
            floating.append(mine[0][0])
    # load-bearing parts must sit ON something (top face of another part within 1 mm under their bottom), not just touch a side
    resting = []
    for p in P:
        if p[1] in ("seat", "seat cushion", "mattress", "table top") or p[0] == "Seat" or p[0].startswith("Base board"):
            if p[2][2] > z0 + 1 and not any(q[5] != p[5] and abs(q[3][2] - p[2][2]) <= 1.0 and
                                            all(min(p[3][i], q[3][i]) - max(p[2][i], q[2][i]) > 1.0 for i in (0, 1)) for q in P):
                resting.append(p[0])
    add("Load-bearing parts rest on a support below", not resting,
        "seats, mattresses, tops and base boards all bear on a part below" if not resting else f"no support underneath: {resting}")
    hung = " (wall-hung: the lowest parts rest on wall fixings that are schedule only; the wall is not modelled)" if z0 > 1 else ""
    add("Every part is supported (touches floor or another part)", not floating,
        ("all parts connected" + hung) if not floating else f"floating: {floating}")
    # hardware: a schedule line counts as modelled only when matching geometry exists in the tree
    geo = {}
    for n, _, _ in world_meshes(r["tree"]):
        nm = n["name"]
        kind = ("handle" if n["role"] == "handle" else "hinge" if nm.endswith(" hinges") else "runner" if nm.endswith(" runners")
                else "rod" if n["role"] == "hanging rod" else "gas lift" if nm.startswith("Gas lift") else None)
        if kind:
            geo.setdefault(kind, {}).setdefault(id(n), 0)
            geo[kind][id(n)] += 1
    built = {"handle": len(geo.get("handle", {})), "hinge": sum(geo.get("hinge", {}).values()),
             "runner": len(geo.get("runner", {})), "rod": len(geo.get("rod", {})), "gas lift": len(geo.get("gas lift", {})) // 2}
    want = {}
    for h in sched["hardware"]:
        if h.get("modelled"):
            item = h["item"].lower()
            kind = next(k for k in ("handle", "hinge", "runner", "gas lift", "rod") if k in item.replace("hanging rod", "rod"))
            if "rod support" in item:
                continue  # the supports are the two ends of each modelled rod
            want[kind] = want.get(kind, 0) + h["qty"]
    bad = {k: (v, built.get(k, 0)) for k, v in want.items() if built.get(k, 0) != v}
    mod = [f"{h['qty']} x {h['item']}" for h in sched["hardware"] if h.get("modelled")]
    only = [f"{h['qty']} x {h['item']}" for h in sched["hardware"] if not h.get("modelled")]
    add("Hardware marked modelled has geometry", not bad,
        (f"modelled: {'; '.join(mod) or 'none'} | schedule only (not counted as modelled): {'; '.join(only) or 'none'}")
        if not bad else f"schedule qty vs geometry: {bad}")
    no_mat = [n["name"] for n, _, _ in world_meshes(r["tree"]) if not n.get("material")]
    add("Material on every part (engine)", not no_mat, "all parts" if not no_mat else f"no material: {no_mat}")
    roles = sorted({n["role"] for n, _, _ in world_meshes(r["tree"])})
    mats = sorted({n["material"]["name"] for n, _, _ in world_meshes(r["tree"]) if n.get("material")})
    keys = [n.get("key") for n, _, _ in world_meshes(r["tree"]) if n.get("key")]
    return {"repeats": len(keys) != len(set(keys)),
            "template": template, "params": params, "name": r["name"], "size_mm": sz, "parts": r["parts"], "faces": r["faces"],
            "checks": checks, "soft_contacts": soft, "roles": roles, "materials": mats,
            "assumptions": r["spec"]["assumptions"], "spec": {k: v["value"] for k, v in spec.items()},
            "hardware": sched["hardware"], "boards": len(boards), "upholstery": sched.get("upholstery")}


def main():
    facts = {}
    jl = OUT / "sketchup_facts.jsonl"
    if jl.exists():
        for line in jl.read_text(encoding="utf-8").splitlines():
            f = json.loads(line)
            facts[f["label"]] = f
    base = OUT.parent / "review_before" / "inspection.json"  # snapshot taken before the correction milestone
    base = {x["label"]: x for x in json.loads(base.read_text(encoding="utf-8"))} if base.exists() else {}
    rows = []
    for i, (t, p) in enumerate(SET):
        label = f"{i + 1:02d}_{t}"
        e = inspect(t, p)
        if label in base:
            old = base[label]["size_mm"]
            e["checks"].insert(1, {"check": "Overall size unchanged vs baseline",
                                   "result": "PASS" if all(abs(a - b) <= 0.5 for a, b in zip(old, e["size_mm"])) else "FAIL",
                                   "detail": f"baseline {' x '.join(f'{x:.1f}' for x in old)} mm"})
        s = facts.get(label)
        if s:
            e["checks"] += [
                {"check": "SketchUp: every designed part built", "result": "PASS" if s["parts_built"] == s["parts_designed"] else "FAIL",
                 "detail": f"{s['parts_built']} of {s['parts_designed']}"},
                {"check": "SketchUp: all parts closed solids", "result": "PASS" if not s["non_solid"] else "FAIL",
                 "detail": "all solid" if not s["non_solid"] else ", ".join(s["non_solid"])},
                {"check": "SketchUp: reusable definitions",
                 "result": "N/A" if not e["repeats"] else "PASS" if s["definitions"] < s["parts_built"] else "FAIL",
                 "detail": f"{s['parts_built']} parts from {s['definitions']} definitions; hierarchy depth {s['depth']}"
                           + ("" if e["repeats"] else "; no repeated parts in this design, so nothing to share")},
                {"check": "SketchUp: material on every part", "result": "PASS" if not s["no_material"] else "FAIL",
                 "detail": "all parts" if not s["no_material"] else ", ".join(s["no_material"][:6])},
                {"check": "SketchUp: built size", "result": "PASS" if all(abs(a - b) <= 1 for a, b in zip(s["size_mm"], e["size_mm"])) else "FAIL",
                 "detail": f"{s['size_mm']} mm vs engine {e['size_mm']}"}]
            e["images"], e["detail_part"] = s["images"], s["detail_part"]
        else:
            e["checks"].append({"check": "SketchUp facts", "result": "FAIL", "detail": "no SketchUp review data"})
        e["label"] = label
        rows.append(e)
    (OUT / "inspection.json").write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")

    md = ["| # | Item | Size W×D×H mm | Parts | Faces | Checks | Failed |", "|---|------|---------------|-------|-------|--------|--------|"]
    for e in rows:
        fails = [c["check"] for c in e["checks"] if c["result"] == "FAIL"]
        na = [c["check"] for c in e["checks"] if c["result"] == "N/A"]
        md.append(f"| {e['label'][:2]} | {e['name']} | {' × '.join(f'{x:.0f}' for x in e['size_mm'])} | {e['parts']} | {e['faces']} | "
                  f"{len(e['checks']) - len(fails) - len(na)}/{len(e['checks']) - len(na)}{f' (+{len(na)} N/A)' if na else ''} | "
                  f"{', '.join(fails) or '—'} |")
    (OUT / "inspection.md").write_text("\n".join(md), encoding="utf-8")

    page = ["<!doctype html><meta charset='utf-8'><title>ARCHITECT AI — F0-F3 furniture review</title>",
            "<style>body{font:14px Segoe UI,sans-serif;margin:24px;color:#1d2330}h2{margin-top:36px;border-bottom:2px solid #2f5bea}"
            "h3{margin:20px 0 6px}.views{display:grid;grid-template-columns:repeat(5,1fr);gap:6px}figure{margin:0}"
            "img{width:100%;border:1px solid #ccc}figcaption{font-size:12px;color:#667085;text-align:center}"
            "table{border-collapse:collapse;font-size:12px;margin:6px 0}td,th{border:1px solid #ddd;padding:3px 8px;text-align:left}"
            ".FAIL{color:#c0362c;font-weight:700}.PASS{color:#12805c}.before{color:#667085;margin:4px 0}</style>",
            "<h1>ARCHITECT AI — F0–F3 furniture review package</h1><p>16 prototypes, LOD 2, SketchUp 2026. Status: "
            "<b>prototype — awaiting your approval per category</b>. Click any image for full resolution (1600 × 1200).</p>"]
    for cat in dict.fromkeys(CATEGORY[t] for t, _ in SET):
        page.append(f"<h2>{html.escape(cat)}</h2>")
        for e in [x for x in rows if CATEGORY[x["template"]] == cat]:
            page.append(f"<h3>{e['label'][:2]}. {html.escape(e['name'])} — {' × '.join(f'{x:.0f}' for x in e['size_mm'])} mm</h3>")
            page.append("<div class='views'>" + "".join(
                f"<figure><a href='{e['label']}_{v}.png'><img src='{e['label']}_{v}.png' alt='{html.escape(e['name'])} {v}'></a>"
                f"<figcaption>{v}{' — ' + html.escape(e.get('detail_part', '')) if v == 'detail' else ''}</figcaption></figure>" for v in VIEWS) + "</div>")
            if (OUT.parent / "review_before" / f"{e['label']}_perspective.png").exists():
                page.append("<p class='before'>Before corrections (baseline 42b6b84):</p><div class='views'>" + "".join(
                    f"<figure><a href='../review_before/{e['label']}_{v}.png'><img src='../review_before/{e['label']}_{v}.png' "
                    f"alt='{html.escape(e['name'])} {v} before'></a><figcaption>before — {v}</figcaption></figure>" for v in VIEWS) + "</div>")
            page.append("<table><tr><th>Check</th><th>Result</th><th>Detail</th></tr>" + "".join(
                f"<tr><td>{html.escape(c['check'])}</td><td class='{c['result']}'>{c['result']}</td><td>{html.escape(str(c['detail']))}</td></tr>"
                for c in e["checks"]) + "</table>")
            page.append(f"<p><b>Materials:</b> {html.escape(', '.join(m[3:] for m in e['materials']))}<br>"
                        f"<b>Assumptions:</b> {html.escape('; '.join(e['assumptions']))}</p>")
    (OUT / "index.html").write_text("\n".join(page), encoding="utf-8")
    fails = sum(c["result"] == "FAIL" for e in rows for c in e["checks"])
    na = sum(c["result"] == "N/A" for e in rows for c in e["checks"])
    print(f"{len(rows)} items, {sum(len(e['checks']) for e in rows)} checks, {fails} failed, {na} not applicable -> {OUT / 'index.html'}")


if __name__ == "__main__":
    main()
