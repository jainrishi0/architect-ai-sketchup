"""The furniture library: registers the library templates (lib_a bedroom / kids / living / dining, lib_b kitchen / bathroom /
office / hallway / prayer, lib_c outdoor / entertainment / lighting) into the catalogue and describes every template for the
asset panel: room, asset category, styles, size ranges, size presets.

An item the library offers = template x style x style variant x size preset (variants: 3 per style)."""

from . import lib_a, lib_b, lib_c, lib_d, lib_e  # noqa: F401  (importing registers the templates in LIB)
from .lib_core import LIB, auto_presets
from .styles import GROUP, STYLES

VARIANTS = 3
# the original templates: (assets room, assets category)
CORE_META = {
    "sofa_straight": ("living", "sofa"), "armchair": ("living", "chair"), "sofa_l": ("living", "sofa"), "sofa_curved": ("living", "sofa"),
    "bed": ("bedroom", "bed"), "wardrobe": ("bedroom", "wardrobe"), "bedside": ("bedroom", "table"), "dresser": ("bedroom", "storage"),
    "dining_table": ("dining", "table"), "dining_chair": ("dining", "chair"), "tv_unit": ("living", "storage"),
    "kitchen_base": ("kitchen", "kitchen"), "kitchen_wall": ("kitchen", "kitchen"), "desk": ("study", "table"),
    "office_chair": ("study", "chair"), "bookcase": ("study", "storage"), "coffee_table": ("living", "table"),
}


def register_all(templates, fields, roles):
    """Add the library to the catalogue dicts (TEMPLATES, FIELDS, ROLES) and the style groups."""
    for tid, m in LIB.items():
        templates[tid] = (m["room_label"], m["label"], m["gen"], m["fixed"])
        fields[tid] = m["form"]
        roles[tid] = m["roles"]
        GROUP[tid] = m["group"]


def budget_scale(tid):
    """Sets (6-8 chair copies) and long kitchen runs hold many full casework pieces: their face budget is scaled."""
    return 2.0 if tid.startswith("dining_set_") else 1.5 if tid.startswith("kitchen_") else 1.0


def presets(tid):
    m = LIB[tid]
    if m["presets"]:
        return [{"label": a, "params": dict(p)} for a, p in m["presets"]]
    out = []
    for a, p in auto_presets(m["size"], m["ints"]):
        out.append({"label": a, "params": {k: min(max(v, m["size"][k][0]), m["size"][k][2]) for k, v in p.items()}})
    return out


def meta(tid):
    """Panel metadata of one template: room, category, styles, size ranges, presets."""
    if tid in CORE_META:
        room, cat = CORE_META[tid]
        return {"room": room, "asset_category": cat, "styles": list(STYLES), "variants": VARIANTS, "sizes": {}, "presets": [], "library": False}
    m = LIB[tid]
    return {"room": m["room"], "asset_category": m["asset_category"], "styles": list(STYLES), "variants": VARIANTS,
            "sizes": {k: {"min": lo, "default": d, "max": hi, "kind": "int" if k in m["ints"] else "length"} for k, (lo, d, hi) in m["size"].items()},
            "presets": presets(tid), "library": True}


def stats(templates):
    """Distinct items offered: template x style x variant x size preset (originals have no presets: counted once)."""
    core = [t for t in templates if t in CORE_META]
    new = [t for t in templates if t in LIB]
    per = len(STYLES) * VARIANTS
    before = len(core) * per
    after = before + sum(per * max(1, len(presets(t))) for t in new)
    return {"templates_before": len(core), "templates_after": len(core) + len(new), "items_before": before, "items_after": after}


def assets_rb_lines():
    """Ready-to-paste entries for assets.rb KIND_ROOM / KIND_CAT (kind = template id) for every library template."""
    rooms = ", ".join(f"'{t}' => '{m['room']}'" for t, m in LIB.items())
    cats = ", ".join(f"'{t}' => '{m['asset_category']}'" for t, m in LIB.items())
    return f"KIND_ROOM additions: {rooms}\nKIND_CAT additions: {cats}\n"
