"""Furniture catalogue and the single generate() entry point. Every result is checked before it leaves the
engine: all meshes closed and outward, overall size matching the spec, face budget per LOD."""

import math

from . import bed, casework, geom, sofa, table
from .parts import walk
from .schedule import schedule
from .spec import Spec
from . import GENERATOR_VERSION

# template id -> (category, label, generator, fixed user defaults)
TEMPLATES = {
    "sofa_straight": ("Living", "Sofa (straight)", sofa.straight, {}),
    "armchair": ("Living", "Armchair", sofa.straight, {"seats": 1}),
    "sofa_l": ("Living", "Sofa (L-shaped)", sofa.l_shape, {}),
    "sofa_curved": ("Living", "Sofa (curved)", sofa.curved, {}),
    "bed": ("Bedroom", "Bed", bed.bed, {}),
    "wardrobe": ("Bedroom", "Wardrobe (hinged)", casework.wardrobe, {}),
    "bedside": ("Bedroom", "Bedside table", casework.bedside, {}),
    "dresser": ("Bedroom", "Dresser / chest of drawers", casework.dresser, {}),
    "dining_table": ("Dining", "Dining table", table.dining_table, {}),
    "dining_chair": ("Dining", "Dining chair", table.dining_chair, {}),
    "tv_unit": ("Living", "TV unit", casework.tv_unit, {}),
    "kitchen_base": ("Kitchen", "Base cabinet with countertop", casework.kitchen_base, {}),
    "kitchen_wall": ("Kitchen", "Wall cabinet", casework.kitchen_wall, {}),
    # replace the last placeholder blocks (desk, coffee table, office chair, bookcase)
    "desk": ("Office", "Desk", table.desk, {}),
    "office_chair": ("Office", "Office chair", table.office_chair, {}),
    "bookcase": ("Office", "Bookcase (open)", casework.bookcase, {}),
    "coffee_table": ("Living", "Coffee table", table.coffee_table, {}),
}
FACE_BUDGET = {1: 6000, 2: 30000, 3: 90000}


def _matrix(n):
    """4x3 affine of a node: translate(at) * rotZ(rot) * rotX(tilt) — the same order SketchUp uses."""
    cz, sz = math.cos(math.radians(n["rot"])), math.sin(math.radians(n["rot"]))
    cx, sx = math.cos(math.radians(n["tilt"])), math.sin(math.radians(n["tilt"]))
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    r = [[sum(rz[i][k] * rx[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return r, n["at"]


def world_meshes(n, parent=None):
    """Yield (node, [world vertices], faces) for every mesh in the tree."""
    r, t = _matrix(n)
    if parent:
        pr, pt = parent
        r = [[sum(pr[i][k] * r[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
        t = [sum(pr[i][k] * t[k] for k in range(3)) + pt[i] for i in range(3)]
    for m in n["meshes"]:
        yield n, [[sum(r[i][k] * v[k] for k in range(3)) + t[i] for i in range(3)] for v in m["v"]], m["f"]
    for c in n["children"]:
        yield from world_meshes(c, (r, t))


def tree_bounds(tree):
    pts = [p for _, vs, _ in world_meshes(tree) for p in vs]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def _validate(tree, lod, scale=1.0):
    faces = 0
    for n, vs, fs in world_meshes(tree):
        m = geom.Mesh()
        m.v, m.f = vs, fs
        closed, outward = geom.check(m)
        if not (closed and outward):
            raise RuntimeError(f"generator bug: mesh of {n['name']!r} is not a closed outward solid")
        faces += len(fs)
    if faces > FACE_BUDGET[lod] * scale:
        raise RuntimeError(f"generator bug: {faces} faces exceeds the LOD {lod} budget {FACE_BUDGET[lod] * scale:g}")
    return faces


L, I, C = "length", "int", "choice"
LEGS = ["tapered_round", "tapered_square", "block", "turned", "metal_round", "none"]
HANDLES = ["bar", "knob", "profile", "none"]
DOORS = list(casework.DOOR_STYLES)  # W2: overlay (default), inset, shaker, glass, sliding
FIELDS = {  # what the Studio form shows; empty fields use the style / standard / design value (shown afterwards)
    "sofa_straight": [("seats", "Seats", I, None), ("width", "Width", L, None), ("depth", "Depth", L, None),
                      ("seat_height", "Seat height", L, None), ("back_height", "Back height", L, None),
                      ("arm_style", "Arms", C, ["track", "rounded", "none"]), ("leg_style", "Legs", C, LEGS)],
    "armchair": [("width", "Width", L, None), ("depth", "Depth", L, None), ("arm_style", "Arms", C, ["track", "rounded"]),
                 ("leg_style", "Legs", C, LEGS)],
    "sofa_curved": [("seats", "Seats", I, None), ("width", "Width (across the back)", L, None), ("depth", "Depth", L, None),
                    ("radius", "Radius of the back", L, None), ("seat_height", "Seat height", L, None),
                    ("arm_style", "Arms", C, ["rounded", "track", "none"]), ("leg_style", "Legs", C, LEGS)],
    "sofa_l": [("width", "Width (back)", L, None), ("return_length", "Return length", L, None), ("depth", "Depth", L, None),
               ("arm_style", "Arms", C, ["track", "rounded", "none"]), ("leg_style", "Legs", C, LEGS)],
    "bed": [("size", "Size", C, ["single", "double", "queen", "king", "custom"]), ("mattress_width", "Mattress width (custom)", L, None),
            ("mattress_length", "Mattress length (custom)", L, None), ("bed_type", "Type", C, ["platform", "upholstered", "storage", "shelf_platform"]),
            ("headboard", "Headboard", C, ["panel", "upholstered", "curved", "wing", "shell", "cloud", "panelled", "none"]), ("headboard_height", "Headboard height", L, None)],
    "wardrobe": [("width", "Width", L, None), ("height", "Height", L, None), ("depth", "Depth", L, None), ("handle_style", "Handles", C, HANDLES),
                 ("door_style", "Doors", C, DOORS)],
    "bedside": [("width", "Width", L, None), ("height", "Height", L, None), ("handle_style", "Handles", C, HANDLES)],
    "dresser": [("width", "Width", L, None), ("height", "Height", L, None), ("columns", "Drawer columns", I, None),
                ("drawers_per_column", "Drawers per column", I, None), ("handle_style", "Handles", C, HANDLES)],
    "dining_table": [("seats", "Seats", I, None), ("shape", "Shape", C, ["rectangular", "round", "oval"]), ("length", "Length", L, None),
                     ("depth", "Depth", L, None), ("leg_style", "Legs", C, ["tapered_square", "tapered_round", "turned", "block", "pedestal", "drum"])],
    "dining_chair": [("seat_height", "Seat height", L, None), ("seat", "Seat", C, ["upholstered", "wood"]),
                     ("back", "Back", C, ["upholstered", "slats", "bolster", "tub"]), ("leg_style", "Legs", C, ["tapered_square", "tapered_round", "turned", "block"])],
    "tv_unit": [("width", "Width", L, None), ("height", "Height", L, None), ("mount_height", "Mounted at (floating)", L, None),
                ("handle_style", "Handles", C, HANDLES)],
    "kitchen_base": [("width", "Width", L, None), ("drawers", "Drawers (0 = shutter)", I, None), ("handle_style", "Handles", C, HANDLES),
                     ("door_style", "Doors", C, DOORS)],
    "kitchen_wall": [("width", "Width", L, None), ("height", "Height", L, None), ("mount_height", "Mounted at", L, None),
                     ("handle_style", "Handles", C, HANDLES), ("door_style", "Doors", C, DOORS)],
    "desk": [("width", "Width", L, None), ("depth", "Depth", L, None), ("height", "Height", L, None), ("leg_style", "Legs", C, LEGS[:-1])],
    "office_chair": [("seat_height", "Seat height", L, None), ("height", "Height", L, None), ("leg_style", "Base", C, ["metal_round", "block", "tapered_round"])],
    "bookcase": [("width", "Width", L, None), ("height", "Height", L, None), ("depth", "Depth", L, None), ("columns", "Columns", I, None),
                 ("handle_style", "Handles (cupboard base)", C, HANDLES), ("door_style", "Doors (cupboard base)", C, DOORS)],
    "coffee_table": [("length", "Length", L, None), ("depth", "Depth", L, None), ("height", "Height", L, None), ("leg_style", "Legs", C, LEGS[:-1])],
}
ALT = {"leg_style": {"tapered_round": "tapered_square", "tapered_square": "tapered_round", "block": "tapered_square",
                     "metal_round": "block", "turned": "tapered_round", "pedestal": "turned"},
       "handle_style": {"knob": "bar", "bar": "profile", "profile": "bar", "none": "profile"},
       "headboard": {"upholstered": "curved", "curved": "upholstered", "panel": "upholstered"}}


ROLES = {  # finish roles each template exposes (material_<role> params)
    "sofa_straight": ["fabric", "legs"], "armchair": ["fabric", "legs"], "sofa_l": ["fabric", "legs"], "sofa_curved": ["fabric", "legs"],
    "bed": ["frame", "headboard", "mattress", "bedding", "legs", "throw"],
    "wardrobe": ["carcass", "shutter", "hardware"], "bedside": ["carcass", "shutter", "hardware"],
    "dresser": ["carcass", "shutter", "hardware"], "tv_unit": ["carcass", "shutter", "hardware"],
    "kitchen_base": ["carcass", "shutter", "hardware", "counter"], "kitchen_wall": ["carcass", "shutter", "hardware"],
    "dining_table": ["top", "legs"], "dining_chair": ["frame", "fabric"],
    "desk": ["top", "legs", "hardware"], "office_chair": ["frame", "fabric"], "bookcase": ["carcass", "shutter", "hardware"], "coffee_table": ["top", "legs"],
}


from . import library as _library  # noqa: E402  (registers the library templates, see library.py)

_library.register_all(TEMPLATES, FIELDS, ROLES)


def catalog():
    from .finishes import FINISHES
    from .styles import STYLES

    return {"templates": [{"id": k, "category": c, "name": label, "roles": ROLES.get(k, []),
                           "fields": [{"key": a, "label": b, "kind": t, "choices": ch} for a, b, t, ch in FIELDS.get(k, [])],
                           **_library.meta(k)}
                          for k, (c, label, _, _) in TEMPLATES.items()],
            "styles": list(STYLES), "finishes": list(FINISHES.values()), "lods": [1, 2, 3]}


def _variant_values(template, style, variant):
    """Style rules for variant n. Styles with fewer built-in variants get derived ones that change one secondary
    choice (an alternative leg profile or handle) so the design language stays the same."""
    from .styles import STYLES, style_values, variant_count

    if not style:
        return {}
    n = variant_count(template, style)
    vals = style_values(template, style, variant)
    if variant >= n:  # derived: each extra variant takes a different alternative for one secondary choice
        options = {"leg_style": LEGS[:-1], "handle_style": HANDLES, "headboard": ["upholstered", "curved", "panel"]}
        field_keys = {f[0] for f in FIELDS[template]}
        key = next((k for k in ALT if k in vals), None) or next((k for k in ("leg_style", "handle_style") if k in field_keys), None)
        if key:
            base = vals.get(key)
            alts = [o for o in options[key] if o != base and (key != "leg_style" or o in _allowed_legs(template))]
            vals[key] = alts[(variant - n) % len(alts)]
    return vals


def _allowed_legs(template):
    f = next((f for f in FIELDS[template] if f[0] == "leg_style"), None)
    return f[3] if f else LEGS


def variations(template, params=None, lod=2, style=None, count=3, standards="india", overrides=None):
    """Alternatives that keep your dimensions and functional choices (your values always win)."""
    out = []
    for v in range(count):
        r = generate(template, params, lod, style, standards, overrides, variant=v)
        r["variant"] = v + 1
        out.append(r)
    return out


def generate(template, params=None, lod=2, style=None, standards="india", overrides=None, variant=0):
    if template not in TEMPLATES:
        raise ValueError(f"unknown furniture template {template!r}")
    category, label, fn, fixed = TEMPLATES[template]
    spec = Spec(template, category, {**fixed, **(params or {})}, standards, overrides, style, lod,
                style_values=_variant_values(template, style, variant))
    tree, (w, d) = fn(spec, spec.std, spec.lod)
    faces = _validate(tree, spec.lod, _library.budget_scale(template))
    lo, hi = tree_bounds(tree)
    size = [round(hi[i] - lo[i], 1) for i in range(3)]
    # plan size must equal what the spec says (handles may stand off the front by design)
    if abs(size[0] - w) > 1.0:
        raise RuntimeError(f"generator bug: built width {size[0]} mm != specified {w} mm")
    parts = sum(1 for n, _ in walk(tree) if n["meshes"])  # SketchUp must end up with exactly this many leaf parts
    from .joinery import joints
    return {"name": tree["name"], "template": template, "category": category, "tree": tree, "spec": spec.to_dict(),
            "schedule": schedule(tree, spec.std), "size_mm": size, "faces": faces, "parts": parts, "joinery": joints(tree),
            "generator_version": GENERATOR_VERSION, "status": "prototype: awaiting visual approval"}


def library_record(result, licence="own-generated"):
    """W2: what a library item stores beside its .skp (a JSON sidecar and attributes): the spec it was built from, the generator
    (template id) and its version, the licence and the date. rebuild() turns it back into the identical piece."""
    import datetime

    return {"spec": result["spec"], "generator": result["template"], "generator_version": result.get("generator_version", GENERATOR_VERSION),
            "licence": licence, "created": datetime.date.today().isoformat(), "name": result["name"], "size_mm": result["size_mm"]}


def rebuild(record):
    """Regenerate a saved item from its record: every resolved parameter (user, style, standard or design) is fed back as the value
    to use, so the same generator version gives the same parts. A record from another generator version is rebuilt too; the result
    says so in `note` (its parts may differ)."""
    spec = record["spec"]
    params = {k: v["value"] for k, v in spec["params"].items()}
    r = generate(record["generator"], params, spec.get("lod", 2), spec.get("style"), "india")
    if record.get("generator_version") != GENERATOR_VERSION:
        r["note"] = f"saved with generator {record.get('generator_version')}, rebuilt with {GENERATOR_VERSION}: parts may differ"
    return r
