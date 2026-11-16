"""Model library: real furniture and decor models (.skp files the owner collected) in place of generated geometry.

The SketchUp side indexes a folder of .skp files, one sub-folder per kind (sofa, bed, armchair, vase ...), and sends
the index with a house build: [{kind, path, w, d, h}] in mm, w along the model's x (its width seen from the front),
d its depth, h its height; the model's front faces -y, like every generated tree.

    apply(ops, models) -> report; marks the furniture ops a library model fits with op["model"]

A marked op keeps its generated tree: the engine's checks (clearances, rugs, views, schedules) go on using its
footprint, and a build without the library, a test or a renderer that reads trees still gets the generated piece.
The builder places the .skp instead of the tree: turned to face -y, scaled (per axis) and centred on the tree's
footprint.

Nothing here downloads anything: the library is whatever the owner put in the folder, under its own licences, and it
stays on this computer (it is not part of the repository).
"""

from .furniture.catalog import tree_bounds

KINDS = ("sofa", "armchair", "bed", "bed_single", "bedside", "coffee_table", "side_table", "console", "dining_table", "dining_chair",
         "desk", "office_chair", "tv_unit", "bench", "vase", "plant", "books", "floor_lamp", "table_lamp", "decor",
         "pendant", "rug", "art", "mirror")
FLOOR = {"sofa", "armchair", "bed", "bed_single", "bedside", "coffee_table", "side_table", "console", "dining_table", "dining_chair",
         "desk", "office_chair", "tv_unit", "bench"}  # fitted by footprint; the others (decor) by height
FACE_LIMIT = 120_000  # one model heavier than this is left out (it would slow every view)
FACE_BUDGET = 1_500_000  # all library models placed in one house; past it the generated pieces are used
SCALE = (0.85, 1.2)  # a model is scaled uniformly, and only this far: further and it stops looking like itself
DECOR_SCALE = (0.45, 1.6)


# Ergonomic size ranges by kind, mm: (largest plan side, height). A model outside them is first checked for wrong
# units (cm, m, inches, or the reverse) and repaired by the one factor that brings both into range (the owner, 2026-11-10:
# a wanted model of the wrong size is rebuilt to the required size and used, not dropped). KNOWLEDGE_BASE: standard sizes.
ERGO = {"sofa": ((1300, 3600), (600, 1100)), "armchair": ((550, 1200), (600, 1250)), "bed": ((1800, 2800), (300, 1800)),
        "bed_single": ((1800, 2400), (300, 1400)), "bedside": ((350, 750), (350, 800)), "coffee_table": ((450, 1700), (250, 550)),
        "side_table": ((300, 750), (350, 800)), "console": ((700, 2400), (600, 1000)), "dining_table": ((800, 3400), (680, 800)),
        "dining_chair": ((380, 700), (700, 1150)), "desk": ((800, 2200), (680, 800)), "office_chair": ((500, 900), (800, 1400)),
        "tv_unit": ((1000, 3200), (250, 800)), "bench": ((800, 2000), (350, 550)), "vase": ((40, 900), (80, 1500)),
        "plant": ((200, 1600), (300, 2600)), "books": ((120, 600), (20, 400)), "floor_lamp": ((200, 900), (1100, 2100)),
        "table_lamp": ((120, 700), (250, 900)), "decor": ((40, 1200), (20, 1200)), "pendant": ((100, 1500), (150, 3200)),
        "rug": ((1000, 5000), (0, 60)), "art": ((250, 2400), (200, 2000)), "mirror": ((300, 1800), (300, 2200))}
UNIT_FACTORS = (0.1, 0.01, 0.001, 1 / 25.4, 1 / 2.54, 10.0, 25.4, 2.54, 100.0, 1000.0)


def _units(kind, w, d, h):
    """1.0 if the model is at a plausible size for its kind, the unit factor that repairs it, or None."""
    rng = ERGO.get(kind)
    if not rng:
        return 1.0
    (plo, phi), (hlo, hhi) = rng

    def ok(f):
        side, hh = max(w, d) * f, h * f
        return plo * 0.6 <= side <= phi * 1.5 and hlo * 0.6 <= hh <= hhi * 1.5
    if ok(1.0):
        return 1.0
    if plo / 5 <= max(w, d) <= phi * 5:
        return None  # off, but not by a unit: the file carries extras (a floor, a figure); it is not rescaled to fit
    fits = [f for f in UNIT_FACTORS if ok(f)]
    return fits[0] if fits else None


LONG = {"sofa", "console", "desk", "tv_unit", "bench", "dining_table"}  # pieces longer than deep
THIN = {"art", "mirror"}  # hung flat on a wall


def _shape_ok(kind, w, d, h):
    """A model whose proportions cannot be the piece (a 'TV unit' as deep as it is long, 'art' a metre deep) is a file
    with extras in it, whatever its size."""
    if kind in LONG and min(w, d) > 0.75 * max(w, d):
        return False
    if kind in THIN and min(w, d) > 0.15 * max(w, d):
        return False
    return True


def kind_of(op):
    """The library kind a furniture op asks for, or None (joinery, sanitaryware, finishes and lights stay generated)."""
    name = (op.get("name") or "").lower()
    item = op.get("item") or {}
    if "tree" not in op:
        return None
    if item.get("kind") in ("lighting", "light") and name.startswith("pendant"):
        return "pendant"  # the only light a library model replaces: downlights, tracks and coves stay built
    if item.get("kind") in ("finish", "ceiling", "trim", "lighting", "light", "structure"):
        return None
    for key, kind in (("bedside", "bedside"), ("single bed", "bed_single"), ("bed", "bed"), ("sofa", "sofa"), ("armchair", "armchair"),
                      ("side table", "side_table"), ("console table", "console"), ("coffee table", None), ("dining table", "dining_table"),
                      ("dining chair", "dining_chair"), ("office chair", "office_chair"),
                      ("desk", "desk"), ("tv unit", "tv_unit"), ("bench", "bench"), ("vase", "vase"), ("potted plant", "plant"),
                      ("books", "books"), ("floor lamp", "floor_lamp"), ("table lamp", "table_lamp"),
                      ("rug", "rug"), ("wall art", "art"), ("mirror", "mirror")):
        if name.startswith(key) or f" {key}" in f" {name}":
            if key == "coffee table":  # consoles and side tables are built by the coffee-table generator: told apart by shape
                lo, hi = tree_bounds(op["tree"])
                w, d, h = sorted((hi[0] - lo[0], hi[1] - lo[1]), reverse=True) + [hi[2] - lo[2]]
                return "side_table" if w <= 700 else "console" if d <= 500 and w >= 2.4 * d else "coffee_table"
            return kind
    return None


def clean(models):
    """The index as sent by SketchUp, reduced to well-formed entries (it crosses a process boundary)."""
    out = []
    for m in models if isinstance(models, list) else []:
        if not isinstance(m, dict) or m.get("kind") not in KINDS or not isinstance(m.get("path"), str) or not m["path"].lower().endswith(".skp"):
            continue
        try:
            w, d, h = (float(m[k]) for k in ("w", "d", "h"))
        except (KeyError, TypeError, ValueError):
            continue
        if sorted((w, d, h))[1] <= 0 or min(w, d, h) < 0:
            continue
        faces = m.get("faces")
        rot = m.get("rot") if m.get("rot") in (0, 90, 180, 270) else 0  # the model's own turn to face -y (library.json)
        if rot in (90, 270):
            w, d = d, w
        unit = _units(m["kind"], w, d, h)
        if unit is None or not _shape_ok(m["kind"], w, d, h):
            continue  # neither its units nor its extras explain it: left out (the model check shows which and why)
        w, d, h = w * unit, d * unit, h * unit
        out.append({"kind": m["kind"], "path": m["path"], "w": w, "d": d, "h": h, "rot": rot, "unit": unit,
                    "faces": int(faces) if isinstance(faces, (int, float)) and faces >= 0 else 0})
    return out


STRETCH = {"dining_table", "console", "desk", "tv_unit", "bench"}  # long pieces: length and depth scaled separately
FLAT = {"rug"}  # laid to the planned size on both axes, its thickness kept
WALL = {"art", "mirror"}  # hung: scaled to the planned width, its height may differ from the plan by 40 %
STRETCH_RANGE = (0.7, 1.5)
TABLES = {"coffee_table", "side_table"}  # any shape goes in the planned slot: scaled down to stay inside it
TABLE_SCALE = (0.6, 1.2)


def _fit(m, kind, w, d, h):
    """((sx, sy, sz), error) for model `m` standing in for a planned piece w x d x h, or None when it does not fit.
    The rule depends on what the piece is:
    - long pieces (dining tables, consoles, desks ...) stretch to the planned length and depth, each by 0.7 to 1.5;
    - coffee and side tables keep their shape and shrink to stay inside the planned slot;
    - beds are matched by length (a wide headboard may pass behind the bedside tables, up to 1.4 x the width);
    - plants keep their real size unless their spread is over 1.6 x the planned pot;
    - other decor (vases, lamps, books) is matched by height;
    - everything else (sofas, chairs, bedsides) by width within 12 %, depth inside 125 % of the plan."""
    if kind in FLAT:
        sx, sy = w / m["w"], d / m["d"]
        if not (0.5 <= sx <= 2.0 and 0.5 <= sy <= 2.0):
            return None
        return (sx, sy, 1.0), abs(sx - 1) + abs(sy - 1)
    if kind in WALL:
        s = w / m["w"]
        if not 0.5 <= s <= 1.8 or abs(m["h"] * s - h) > 0.4 * h:
            return None
        return (s, s, s), abs(s - 1)
    if kind == "pendant":  # matched by its shade's width; hung from the planned top (the cable meets the ceiling)
        s = min(max(max(w, d) / max(m["w"], m["d"]), 0.6), 1.6)
        if m["h"] * s > h + 100:  # the shade bottom stays where the plan put it (750 mm over a dining table, 2100 mm off the floor): a taller file shrinks to fit, or is not used
            s = (h + 100) / m["h"]
            if s < 0.6:
                return None
        return (s, s, s), abs(s - 1)
    if kind in STRETCH:
        sx, sy = w / m["w"], d / m["d"]
        if not (STRETCH_RANGE[0] <= sx <= STRETCH_RANGE[1] and STRETCH_RANGE[0] <= sy <= STRETCH_RANGE[1]):
            return None
        return (sx, sy, 1.0), abs(sx - 1) + abs(sy - 1)
    if kind in TABLES:
        s = min(w / m["w"], (1.25 * d + 50) / m["d"], TABLE_SCALE[1])
        if s < TABLE_SCALE[0]:
            return None
        return (s, s, s), abs(s - 1)
    if kind in ("bed", "bed_single"):
        s = min(max(d / m["d"], SCALE[0]), SCALE[1])
        if abs(m["d"] * s - d) > 0.12 * d or m["w"] * s > 1.4 * w or m["w"] * s < 0.8 * w:
            return None
        return (s, s, s), abs(s - 1) + abs(m["w"] * s - w) / w
    if kind == "plant":
        s = min(1.0, 1.6 * max(w, d, 300) / max(m["w"], m["d"]))
        if s < DECOR_SCALE[0]:
            return None
        return (s, s, s), abs(s - 1)
    if kind in FLOOR:
        s = min(max(w / m["w"], SCALE[0]), SCALE[1])
        if abs(m["w"] * s - w) > 0.12 * w or m["d"] * s > 1.25 * d + 50 or m["d"] * s < 0.6 * d:
            return None
        return (s, s, s), abs(m["d"] * s - d) / d + abs(s - 1)
    s = min(max(h / m["h"], DECOR_SCALE[0]), DECOR_SCALE[1])
    if max(m["w"], m["d"]) * s > 1.6 * max(w, d, 200):
        return None
    return (s, s, s), abs(m["h"] * s - h) / h


def choose(models, kind, w, d, h, n=0, room=FACE_LIMIT):
    """(model, (sx, sy, sz)) for a piece of this kind and size, or None. Among the models that fit (_fit), the
    closest; equally close ones rotate with `n`, so a room does not repeat one vase. `room`: faces left in the budget."""
    fits = []
    for m in models:
        if m["kind"] != kind or m.get("faces", 0) > min(FACE_LIMIT, room):
            continue
        got = _fit(m, kind, w, d, h)
        if got:
            fits.append((round(got[1], 1), m["path"], m, got[0]))
    if not fits:
        return None
    fits.sort(key=lambda f: (f[0], f[1]))
    best = [f for f in fits if f[0] == fits[0][0]]
    _, _, m, sc = best[n % len(best)]
    return m, sc


def _forced(models, kind, rel, w, d, h):
    """(model, scale, None) of the owner's named file (AI4: "use my grey sofa") standing in for a planned w x d x h piece, or
    (None, None, reason). The owner chose the model, so it is not dropped for a size the automatic pick would refuse: it is
    scaled uniformly (0.5 to 2) into the planned footprint, and refused only when it still overruns it by over 30 %."""
    rel = rel.replace("\\", "/").lower().lstrip("/")
    ms = sorted((m for m in models if m["kind"] == kind and m["path"].replace("\\", "/").lower().endswith("/" + rel)), key=lambda m: m["path"])
    if not ms:
        return None, None, f"{rel} is not in the model library index (it must stand in the {kind} folder; a file whose size or shape does not fit its kind is left out)"
    m = ms[0]
    got = _fit(m, kind, w, d, h)
    if got:
        return m, got[0], None
    s = max(0.5, min(2.0, min(w / m["w"], d / m["d"])))
    if m["w"] * s > 1.3 * w + 100 or m["d"] * s > 1.3 * d + 100:
        return None, None, f"{rel} ({round(m['w'])} x {round(m['d'])} mm) is too large for the {round(w)} x {round(d)} mm place"
    return m, (s, s, s), None


def apply(ops, models):
    """Mark every furniture op a library model fits. Returns {"used": {kind: count}, "no_fit": {kind: count}, "models": n}.
    An op tagged op["_use"] = "sofa/grey.skp" (AI4: the owner's own choice, cad_house._ai4_rooms) takes that file when it is in
    the library ("owner": {"used": n, "refused": [reasons]})."""
    uses = {id(op): op.pop("_use") for op in ops if "_use" in op}
    owner = {"used": 0, "refused": []}
    models = clean(models)
    used, no_fit, seen, faces = {}, {}, {}, 0
    if not models:
        owner["refused"] = [f"{r}: the model library is empty" for r in sorted(set(uses.values()))]
        return {"used": used, "no_fit": no_fit, "models": 0, **({"owner": owner} if uses else {})}
    have = {m["kind"] for m in models}
    for op in ops:
        if op.get("op") != "furniture":
            continue
        kind = kind_of(op)
        if id(op) in uses and kind:
            lo, hi = tree_bounds(op["tree"])
            m, sc, why = _forced(models, kind, uses[id(op)], hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
            if why:
                owner["refused"].append(why)
            else:
                faces += m.get("faces", 0)
                u = m.get("unit", 1.0)
                op["model"] = {"path": m["path"], "kind": kind, "scale": [round(v * u, 6) for v in sc], "rot": m.get("rot", 0), "unit": u,
                               "size_mm": [round(m["w"] * sc[0]), round(m["d"] * sc[1]), round(m["h"] * sc[2])], "owner_choice": True,
                               "centre": [round((lo[0] + hi[0]) / 2, 1), round((lo[1] + hi[1]) / 2, 1)], "base": round(lo[2], 1)}
                used[kind] = used.get(kind, 0) + 1
                owner["used"] += 1
                seen[kind] = seen.get(kind, 0) + 1
                continue
        if kind not in have:
            continue
        lo, hi = tree_bounds(op["tree"])
        w, d, h = hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]
        got = choose(models, kind, w, d, h, seen.get(kind, 0), FACE_BUDGET - faces)
        seen[kind] = seen.get(kind, 0) + 1
        if not got:
            no_fit[kind] = no_fit.get(kind, 0) + 1
            continue
        m, sc = got
        faces += m.get("faces", 0)
        u = m.get("unit", 1.0)  # a unit repair multiplies the fit: the builder scales the file as drawn
        op["model"] = {"path": m["path"], "kind": kind, "scale": [round(v * u, 6) for v in sc], "rot": m.get("rot", 0), "unit": u,
                       "size_mm": [round(m["w"] * sc[0]), round(m["d"] * sc[1]), round(m["h"] * sc[2])],
                       "centre": [round((lo[0] + hi[0]) / 2, 1), round((lo[1] + hi[1]) / 2, 1)],
                       "base": round(hi[2] - m["h"] * sc[2] if kind == "pendant" else lo[2], 1)}  # a pendant hangs from its top
        used[kind] = used.get(kind, 0) + 1
    return {"used": used, "no_fit": no_fit, "models": len(models), "faces": faces, **({"owner": owner} if uses else {})}


def from_library(root):
    """The index SketchUp wrote for a library folder (index.json, with library.json's rot / skip applied), as `apply`
    takes it. For builds outside SketchUp (tools/house_from_plan.py): files SketchUp has not measured yet are absent."""
    import json
    import os

    def read(name):
        try:
            with open(os.path.join(root, name), encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}
    index, fix, out = read("index.json"), read("library.json"), []
    for path, c in index.items():
        kind, name = os.path.basename(os.path.dirname(path)), os.path.basename(path)
        o = fix.get(f"{kind}/{name}") or {}
        if o.get("skip") is True or not os.path.isfile(path) or not isinstance(c, dict) or "w" not in c:
            continue
        out.append({"kind": kind, "path": path, "w": c["w"], "d": c["d"], "h": c["h"], "faces": c.get("faces", 0), "rot": o.get("rot", 0)})
    return out
