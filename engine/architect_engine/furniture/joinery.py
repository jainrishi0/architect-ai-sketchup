"""AI8-M2: joinery from the geometry (CI-006). Every pair of boards that touch is a joint; its method follows the
parts' roles, and its hardware is counted from the joint's real length (basis "calculated", not a flat estimate).

    joints(tree, tol=0.6) -> {"joints": [{a, b, method, length_mm, hardware}], "hardware": {item: qty}, "note"}
    exploded(tree, spread=0.35) -> a static tree: every part moved away from the piece's centre (for a drawing)

Methods (common Indian modular-workshop practice; the workshop may differ, so each line says "confirm"):
- carcass panel to carcass panel (sides, top, bottom, partitions, fixed shelves, plinth): cam-lock (minifix) and
  dowels, one pair per 400 mm of joint, at least two;
- adjustable shelf on a carcass side: four shelf-support pins (32 mm system), no fixing;
- back panel: screwed to the carcass edges at 150 mm centres;
- drawer box parts: dowelled and glued, one dowel per 150 mm;
- anything else touching (solid timber, frames): "fixing to confirm" with no hardware counted.
"""

import copy
import math

from .catalog import world_meshes


def _boards(tree):
    out = []
    for n, vs, _ in world_meshes(tree):
        line = next((b for b in n.get("bom", []) if b.get("type") == "board"), None)
        if not line or not vs:
            continue
        xs, ys, zs = zip(*vs)
        out.append({"name": n["name"], "role": n.get("role") or "", "lo": (min(xs), min(ys), min(zs)), "hi": (max(xs), max(ys), max(zs)),
                    "t": line["thickness_mm"]})
    return out


def _kind(b):
    import re
    nm, role = b["name"].lower(), b["role"].lower()
    if re.search(r"\bdrawer \d", nm):  # a drawer box part ("S2 drawer 1 side L"), not "shelf over drawers"
        return "drawer" if "front" not in nm else "moving"
    if "shutter" in nm or "leaf" in nm or role in ("shutter", "leaf"):
        return "moving"  # hung on hinges / runners: its hardware is counted with it
    if "adjustable" in nm or role == "adjustable shelf":
        return "adjustable"
    if re.search(r"\bback\b", nm) or role == "back":
        return "back"
    if any(w in nm for w in ("side", "top", "bottom", "partition", "shelf", "plinth", "rail", "base", "kick")):
        return "carcass"
    return "other"


def joints(tree, tol=0.6):
    bs = _boards(tree)
    found, hw = [], {}
    for i in range(len(bs)):
        for j in range(i + 1, len(bs)):
            a, b = bs[i], bs[j]
            gaps = [max(a["lo"][k] - b["hi"][k], b["lo"][k] - a["hi"][k]) for k in range(3)]
            over = [min(a["hi"][k], b["hi"][k]) - max(a["lo"][k], b["lo"][k]) for k in range(3)]
            touch = [k for k in range(3) if abs(gaps[k]) <= tol]
            if len(touch) != 1:
                continue
            k = touch[0]
            others = [over[q] for q in range(3) if q != k]
            if min(others) < 5:  # an edge or a corner only: no joint
                continue
            L = max(others)
            ka, kb = _kind(a), _kind(b)
            kinds = {ka, kb}
            if kinds & {"moving", "adjustable"} or kinds == {"back"}:
                continue  # hinged / sliding parts, shelves on pins, and back pieces meeting each other are not joints
            if "back" in kinds:
                method, h = "back screwed to the carcass edge, 150 mm centres", {"Screw 4 x 25 mm (back panel)": max(2, math.ceil(L / 150))}
            elif "adjustable" in kinds:
                method, h = "adjustable shelf on support pins (32 mm system)", {"Shelf support pin": 2}  # two per end
            elif "drawer" in kinds and ka == kb:
                method, h = "dowelled and glued drawer box", {"Dowel 8 x 30 mm": max(2, math.ceil(L / 150))}
            elif kinds <= {"carcass"}:
                c = max(2, math.ceil(L / 400))
                method, h = "cam-lock (minifix) and dowels", {"Cam-lock (minifix) set": c, "Dowel 8 x 30 mm": c}
            else:
                method, h = "fixing to confirm", {}
            for item, q in h.items():
                hw[item] = hw.get(item, 0) + q
            found.append({"a": a["name"], "b": b["name"], "method": method, "length_mm": round(L), "hardware": h})
    return {"joints": found, "hardware": hw,
            "note": "joints found where boards touch in the model; methods are common workshop practice: confirm with the workshop"}


def exploded(tree, spread=0.35):
    """Every leaf part placed at its world position plus spread x (its centre - the piece's centre): one flat, static
    tree (motion removed) for an exploded drawing. Materials and names are kept."""
    from .geom import Mesh, translate
    from .parts import node
    parts = [(n, vs, f) for n, vs, f in world_meshes(tree) if vs]
    if not parts:
        return node("Exploded view", role="drawing")
    allv = [v for _, vs, _ in parts for v in vs]
    C = [(min(v[k] for v in allv) + max(v[k] for v in allv)) / 2 for k in range(3)]
    kids = []
    for n, vs, f in parts:
        c = [(min(v[k] for v in vs) + max(v[k] for v in vs)) / 2 for k in range(3)]
        m = Mesh()
        m.v, m.f = [list(v) for v in vs], copy.deepcopy(f)
        m = translate(m, *[(c[k] - C[k]) * spread for k in range(3)])
        kids.append(node(n["name"], [(m, False)], role=n.get("role"), material=n.get("material")))
    return node(f"{tree['name']} - exploded", children=kids, role="drawing")
