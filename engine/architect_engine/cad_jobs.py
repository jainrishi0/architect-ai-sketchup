"""cad.* engine jobs: the vendored CAD generators (cad_bridge) run from the panel, on the real built house.

    job("feature_wall_sheets", params, report) -> {"dir", "sheets": [{name, title, scale, svg, png, dxf, pdf}], "files", ...}

params: the cad_bridge input plus
  "scene": {"name", "ext_wall_mm", "int_wall_mm", "rooms": [{name, type, x0, y0, x1, y1}], "openings": [{kind, centre, width_mm, ...}]}
           the house as SketchUp built it (millimetres, house frame); turned into a plan input by plan_from_scene()
  "dir":   output folder
Each sheet is also drawn to a PNG preview (headless Chrome / Edge, as the climate sheets do); a missing browser is a warning.
"""
import contextlib
import json
import os
import re
import tempfile

from . import cad_bridge as B

PLAN_KINDS = ("feature_wall_sheets", "interior_sheets", "plan_audit")
SNAP = 80.0  # a room edge this close to the outermost edge is on the outer wall


def _tidy(rects, part):
    """Make room rectangles legal for archcad: no overlap, and at least `part` between neighbours. Mutates and returns notes."""
    notes = []
    for _ in range(6):
        changed = False
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
                oy = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
                if ox > 0 and oy > 0:  # overlap: the smaller room gives way along the shallower axis
                    s, big = (a, b) if (a["x1"] - a["x0"]) * (a["y1"] - a["y0"]) <= (b["x1"] - b["x0"]) * (b["y1"] - b["y0"]) else (b, a)
                    if ox <= oy:
                        if s["x0"] + s["x1"] <= big["x0"] + big["x1"]:
                            s["x1"] = big["x0"] - part
                        else:
                            s["x0"] = big["x1"] + part
                    elif s["y0"] + s["y1"] <= big["y0"] + big["y1"]:
                        s["y1"] = big["y0"] - part
                    else:
                        s["y0"] = big["y1"] + part
                    notes.append(f"{s['name']} trimmed where it overlapped {big['name']}")
                    changed = True
                    continue
                for ax0, ax1, ox2 in (("x0", "x1", oy), ("y0", "y1", ox)):
                    if ox2 <= 0:
                        continue
                    for p, q in ((a, b), (b, a)):  # q lies after p along the axis
                        gap = q[ax0] - p[ax1]
                        if -1e-6 <= gap < part - 1e-6:
                            d = (part - gap) / 2
                            p[ax1] -= d
                            q[ax0] += d
                            changed = True
        if not changed:
            break
    return [n for n in dict.fromkeys(notes)]


def plan_from_scene(scene):
    """The SketchUp house (rooms as rectangles, openings by centre) -> an archcad plan spec {rooms, footprint, openings}."""
    ext = float(scene.get("ext_wall_mm") or 230)
    part = float(scene.get("int_wall_mm") or 150)
    src = [r for r in scene.get("rooms") or [] if r.get("x1", 0) - r.get("x0", 0) >= 600 and r.get("y1", 0) - r.get("y0", 0) >= 600]
    if not src:
        raise B.CadBridgeError("the house has no rooms to draw: build a house first")
    names, rects = set(), []
    for r in src:
        n, k = str(r.get("name") or r.get("type") or "Room"), 2
        base = n
        while n in names:
            n, k = f"{base} {k}", k + 1
        names.add(n)
        rects.append({"name": n, "type": r.get("type") or "", "pieces": r.get("pieces") or [], "x0": float(r["x0"]), "y0": float(r["y0"]), "x1": float(r["x1"]), "y1": float(r["y1"])})
    lo = (min(r["x0"] for r in rects), min(r["y0"] for r in rects))
    hi = (max(r["x1"] for r in rects), max(r["y1"] for r in rects))
    for r in rects:  # outer edges snap to exactly the outer wall (archcad finds exterior walls by exact match)
        if r["x0"] - lo[0] < SNAP:
            r["x0"] = lo[0]
        if r["y0"] - lo[1] < SNAP:
            r["y0"] = lo[1]
        if hi[0] - r["x1"] < SNAP:
            r["x1"] = hi[0]
        if hi[1] - r["y1"] < SNAP:
            r["y1"] = hi[1]
    notes = _tidy(rects, part)
    lo = (min(r["x0"] for r in rects), min(r["y0"] for r in rects))
    hi = (max(r["x1"] for r in rects), max(r["y1"] for r in rects))
    ox, oy = ext - lo[0], ext - lo[1]
    rooms = [{"name": r["name"], "type": r["type"], "x": round(r["x0"] + ox, 1), "y": round(r["y0"] + oy, 1),
              "w": round(r["x1"] - r["x0"], 1), "d": round(r["y1"] - r["y0"], 1), "pieces": r["pieces"]} for r in rects]
    ops, used = [], set()
    for i, o in enumerate(scene.get("openings") or []):
        c = o.get("centre") or [0, 0]
        cx, cy = float(c[0]) + ox, float(c[1]) + oy
        w = float(o.get("width_mm") or 900)
        best = None
        for r in rooms:
            for side, face, along, lo_a, hi_a in (("N", r["y"] + r["d"], cx, r["x"], r["x"] + r["w"]), ("S", r["y"], cx, r["x"], r["x"] + r["w"]),
                                                   ("E", r["x"] + r["w"], cy, r["y"], r["y"] + r["d"]), ("W", r["x"], cy, r["y"], r["y"] + r["d"])):
                across = cy if side in "NS" else cx
                # the opening centre sits in the wall thickness beyond the face: within half a wall plus a margin
                beyond = (across - face) if side in "NE" else (face - across)
                if not -60 <= beyond <= max(ext, part) + 60 or not lo_a - 1 <= along <= hi_a + 1 or w > hi_a - lo_a - 2:
                    continue
                if best is None or abs(beyond - part / 2) < best[0]:
                    best = (abs(beyond - part / 2), r, side, along, lo_a, hi_a)
        if not best:
            notes.append(f"opening {o.get('ref') or i + 1} is not in any room wall: left out")
            continue
        _, r, side, along, lo_a, hi_a = best
        off = min(max(along - w / 2 - lo_a, 0.0), hi_a - lo_a - w)
        kind = "window" if str(o.get("kind", "")).lower().startswith("win") else "door"
        nm = f"{kind[0].upper()}{i + 1}"
        while nm in used:
            nm += "x"
        used.add(nm)
        ops.append({"name": nm, "room": r["name"], "side": side, "kind": kind, "offset_mm": round(off, 1), "width_mm": round(w, 1),
                    "height_mm": float(o.get("height_mm") or (2100 if kind == "door" else 1200)),
                    "sill_mm": float(o.get("sill_mm") or 0 if kind == "window" else 0)})
    return {"name": scene.get("name") or "House", "rooms": rooms, "openings": ops, "notes": notes, "shift": [ox, oy],
            "footprint": {"width_mm": round(hi[0] - lo[0] + 2 * ext, 1), "depth_mm": round(hi[1] - lo[1] + 2 * ext, 1),
                          "exterior_wall_mm": ext, "partition_mm": part}}


def _with_plan(params):
    """Plan input for the plan-based generators: from the scene when given (dropping openings archcad refuses, with a note)."""
    if params.get("scene"):
        plan = plan_from_scene(params["scene"])
        notes, ops = list(plan.pop("notes")), list(plan["openings"])
        p = {k: v for k, v in params.items() if k != "scene"}
        p.update(rooms=plan["rooms"], footprint=plan["footprint"], name=plan["name"], shift=plan["shift"],
                 pieces={r["name"]: r["pieces"] for r in plan["rooms"] if r.get("pieces")})

        while True:
            p["openings"] = ops
            try:
                B._building(p)
                return p, notes
            except B.CadBridgeError as e:
                m = re.search(r"Opening(?:s)? (\w+)", str(e))
                bad = next((o for o in ops if m and o["name"] == m.group(1)), None)
                if not bad:
                    raise
                ops.remove(bad)
                notes.append(f"{bad['kind']} {bad['name']} in {bad['room']} left out: {str(e).split(':', 1)[-1].strip()}")
    return params, []


# ---- the model's own furniture instead of archcad's generic fixtures ---------------------------------------------------
KEYS = (  # (kind, label, regex, joinery); first match wins, so the narrow words come first
    ("fridge", "REFRIGERATOR", r"fridge|refrigerator", False), ("hob", "HOB", r"\bhob\b|cooktop|cook top|stove|cooking range", False),
    ("sink", "SINK", r"\bsink\b", False), ("wall-unit", "WALL UNITS", r"wall (unit|cabinet)|overhead|upper (unit|cabinet)|\bloft", True),
    ("base-unit", "BASE UNITS", r"base|cabinet|counter|island|kitchen unit|worktop|kitchen", True),
    ("wc", "WC", r"\bwc\b|toilet|water closet|commode", False), ("shower", "SHOWER", r"shower", False),
    ("bathtub", "BATHTUB", r"bath ?tub|\btub\b", False), ("vanity", "VANITY", r"vanity", False),
    ("basin", "BASIN", r"basin|wash ?hand", False), ("mirror", "MIRROR", r"mirror", False),
    ("side-table", "BEDSIDE TABLE", r"bedside|side table|nightstand", False), ("bed", "BED", r"\bbed\b", False),
    ("wardrobe", "WARDROBE", r"wardrobe|almirah|closet", True), ("desk", "DESK / TV", r"desk|study|tv unit|console", True),
)
ALLOWED = {"kitchen": {"fridge", "hob", "sink", "wall-unit", "base-unit"}, "bathroom": {"wc", "shower", "bathtub", "vanity", "basin", "mirror"},
           "toilet": {"wc", "shower", "vanity", "basin", "mirror"}, "sleeping": {"bed", "side-table", "wardrobe", "desk"}}


def _map_room(room, pieces, ox, oy):
    """archcad Fixtures from one room's model pieces ({name, cat, x0, y0, x1, y1, z0, z1} house frame); [] when none fit."""
    from archcad.building import Rect
    from archcad.interiors import Fixture
    ok, r, out = ALLOWED.get(room.occupancy, set()), room.rect, []
    for p in pieces or []:
        text = f"{p.get('name', '')} {p.get('cat', '')}".lower()
        hit = next((k for k in KEYS if k[0] in ok and re.search(k[2], text)), None)
        if not hit:
            continue
        kind = hit[0]
        z0, z1 = float(p.get("z0", 0)), float(p.get("z1", 800))
        if kind == "base-unit" and z0 > 900:
            kind = "wall-unit"
        q = Rect(max(p["x0"] + ox, r.x0), max(p["y0"] + oy, r.y0), min(p["x1"] + ox, r.x1), min(p["y1"] + oy, r.y1))
        if q.w < 50 or q.h < 50:
            continue
        gap = {"S": q.y0 - r.y0, "N": r.y1 - q.y1, "W": q.x0 - r.x0, "E": r.x1 - q.x1}
        out.append(Fixture(room.name, kind, p.get("name") or hit[1], q, z0, z1, hit[3], min(gap, key=gap.get)))
    return out


@contextlib.contextmanager
def model_fixtures(p, notes):
    """While active, every archcad sheet sees the house's own furniture (position, size, name) in each room that has recognisable
    pieces; kinds the model does not have keep archcad's generic fixture. Said in notes."""
    pieces = p.get("pieces")
    if not pieces:
        yield
        return
    from archcad import boq, drawing, feature_walls, interiors
    orig = interiors.fixtures
    ox, oy = p.get("shift") or (0, 0)
    memo = {}

    def fx(b):
        got = memo.get(id(b))
        if got and got[0] is b:
            return got[1]
        out = []
        for room in b.rooms:
            generic = [f for f in orig(b) if f.room == room.name]
            mine = _map_room(room, pieces.get(room.name), ox, oy)
            cover = {f.kind for f in mine}
            if mine and room.name not in memo.setdefault("said", {}):
                lack = sorted({f.kind for f in generic} - cover)
                memo["said"][room.name] = (f"{room.name}: from the model {', '.join(sorted(cover))}" + (f"; generic {', '.join(lack)}" if lack else ""))
            out += [f for f in generic if f.kind not in cover] + mine
        out += [f for f in orig(b) if f.room not in {r.name for r in b.rooms}]
        memo[id(b)] = (b, out)
        return out

    mods = [m for m in (interiors, drawing, feature_walls, boq) if hasattr(m, "fixtures")]
    saved = [(m, m.fixtures) for m in mods]
    for m in mods:
        m.fixtures = fx
    try:
        yield
    finally:
        for m, f in saved:
            m.fixtures = f
        notes.extend(memo.get("said", {}).values())


def _png(svg, png, scale, max_px=2600):
    from . import climate_sheets as C
    with open(svg, encoding="utf-8") as fh:
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', fh.read(400))
    if not m:
        return False
    s = float(scale or 1) or 1.0
    return C.svg_to_png(svg, png, float(m.group(1)) / s, float(m.group(2)) / s, max_px=max_px)


def _pdf(svg, pdf, scale):
    from . import climate_sheets as C
    with open(svg, encoding="utf-8") as fh:
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', fh.read(400))
    s = float(scale or 1) or 1.0
    return bool(m) and C.svg_to_pdf(svg, pdf, round(float(m.group(1)) / s, 1), round(float(m.group(2)) / s, 1))


def job(kind, params, report):
    """kind: a cad_bridge function name; returns its result plus per-sheet svg / png / dxf paths."""
    if kind == "block_library_status":
        return B.block_library_status()
    if kind not in ("wardrobe_sheets", "halo_ceiling", "feature_wall_sheets", "interior_sheets", "plan_audit"):
        raise B.CadBridgeError(f"unknown CAD tool {kind!r}")
    out = params.get("dir") or os.path.join(tempfile.gettempdir(), "ArchitectAI", "cad_sheets", kind)
    os.makedirs(out, exist_ok=True)
    report(0.05, "Reading the house")
    notes = []
    p = params
    if kind in PLAN_KINDS and params.get("scene"):
        p, notes = _with_plan(params)
    report(0.15, "Drawing the sheets")
    with model_fixtures(p, notes):
        res = getattr(B, kind)(p, out)
    sheets = res.get("sheets") or []
    warn = []
    todo = [s for s in sheets if not str(s["name"]).startswith("superhatch")]
    for i, s in enumerate(sheets):
        base = os.path.join(out, B._slug(s["name"]))
        s["dxf"], s["svg"] = base + ".dxf", base + ".svg"
    for i, s in enumerate(todo):
        report(0.3 + 0.65 * i / max(len(todo), 1), f"Preview {i + 1} of {len(todo)}: {s['title']}")
        base = os.path.join(out, B._slug(s["name"]))
        if os.path.isfile(s["svg"]) and _png(s["svg"], base + ".png", s.get("scale")):
            s["png"] = base + ".png"
            if params.get("pdf") and _pdf(s["svg"], base + ".pdf", s.get("scale")):
                s["pdf"] = base + ".pdf"
        else:
            warn.append(f"{s['name']}: preview picture not written (no Chrome or Edge, or the sheet is empty)")
    res["files"] = [f for f in res.get("files", [])] + [s[k] for s in todo for k in ("png", "pdf") if s.get(k)]
    res["dir"] = out
    res["kind"] = kind
    res["warnings"] = warn
    res["notes"] = notes
    if kind == "plan_audit":
        with open(os.path.join(out, "plan_audit.json"), encoding="utf-8") as fh:
            res["report"] = json.load(fh)
    report(1.0, "Done")
    return res


def runner(kind):
    return lambda params, jobobj: job(kind, params, jobobj.report)

