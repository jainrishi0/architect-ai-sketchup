"""Design styles as construction rules per furniture group (legs, arms, edges, handles, headboards, finishes),
not colour swaps. Each style also lists variants: alternatives that stay inside the same design language,
used by "variations" (your dimensions and functional choices always win over style values)."""

GROUP = {"sofa_straight": "sofa", "armchair": "sofa", "sofa_l": "sofa", "sofa_curved": "sofa", "bed": "bed", "wardrobe": "casework",
         "bedside": "casework", "dresser": "casework", "tv_unit": "casework", "kitchen_base": "casework",
         "kitchen_wall": "casework", "dining_table": "table", "dining_chair": "chair",
         "desk": "table", "coffee_table": "table", "bookcase": "casework", "office_chair": "chair"}

STYLES = {
    "modern": {
        "sofa": [{"arm_style": "track", "leg_style": "block", "corner_radius": 12, "material_legs": "black_metal", "material_fabric": "fabric_grey"},
                 {"arm_style": "track", "leg_style": "metal_round", "corner_radius": 12, "material_legs": "chrome", "material_fabric": "fabric_charcoal"},
                 {"arm_style": "none", "leg_style": "block", "corner_radius": 8, "material_legs": "black_metal", "material_fabric": "fabric_grey"}],
        "bed": [{"headboard": "panel", "bed_type": "platform", "leg_style": "block", "material_frame": "laminate_grey", "material_headboard": "laminate_grey"},
                {"headboard": "upholstered", "bed_type": "upholstered", "material_frame": "fabric_grey", "material_headboard": "fabric_grey"}],
        "casework": [{"handle_style": "profile", "material_shutter": "laminate_grey"}, {"handle_style": "none", "material_shutter": "laminate_white"}],
        "table": [{"leg_style": "block", "material_top": "quartz_white", "material_legs": "black_metal"}],
        "chair": [{"leg_style": "block", "back": "upholstered", "material_frame": "black_metal", "material_fabric": "fabric_grey"}],
    },
    "contemporary": {
        "sofa": [{"arm_style": "rounded", "leg_style": "tapered_round", "corner_radius": 60, "material_fabric": "fabric_boucle", "material_legs": "walnut"},
                 {"arm_style": "rounded", "leg_style": "block", "corner_radius": 70, "material_fabric": "fabric_beige", "material_legs": "walnut"}],
        "bed": [{"headboard": "curved", "bed_type": "upholstered", "material_frame": "fabric_boucle", "material_headboard": "fabric_boucle"},
                {"headboard": "upholstered", "bed_type": "upholstered", "material_frame": "fabric_beige", "material_headboard": "fabric_beige"},
                {"headboard": "cloud", "bed_type": "upholstered", "material_frame": "fabric_boucle", "material_headboard": "fabric_boucle"},
                {"headboard": "shell", "bed_type": "upholstered", "material_frame": "fabric_beige", "material_headboard": "fabric_beige"},
                {"headboard": "wing", "bed_type": "upholstered", "material_frame": "fabric_grey", "material_headboard": "fabric_grey"}],
        "casework": [{"handle_style": "bar", "material_shutter": "laminate_white", "material_hardware": "brass"}],
        "table": [{"leg_style": "pedestal", "material_top": "marble_white", "material_legs": "walnut"}],
        "chair": [{"leg_style": "tapered_square", "back": "upholstered", "material_frame": "walnut", "material_fabric": "fabric_boucle"}],
    },
    "scandinavian": {
        "sofa": [{"arm_style": "track", "leg_style": "tapered_round", "corner_radius": 25, "material_fabric": "fabric_beige", "material_legs": "oak"}],
        "bed": [{"headboard": "panel", "bed_type": "platform", "leg_style": "tapered_round", "material_frame": "oak", "material_headboard": "oak"}],
        "casework": [{"handle_style": "knob", "material_shutter": "laminate_white", "material_hardware": "chrome"}],
        "table": [{"leg_style": "tapered_round", "material_top": "oak", "material_legs": "oak"}],
        "chair": [{"leg_style": "tapered_square", "back": "slats", "seat": "wood", "material_frame": "oak"}],
    },
    "japandi": {
        "sofa": [{"arm_style": "track", "leg_style": "block", "corner_radius": 20, "leg_height": 60, "material_fabric": "fabric_beige", "material_legs": "oak"}],
        "bed": [{"headboard": "panel", "bed_type": "platform", "leg_style": "block", "mattress_top_height": 380, "material_frame": "oak", "material_headboard": "oak"}],
        "casework": [{"handle_style": "none", "material_shutter": "laminate_oak"}],
        "table": [{"leg_style": "block", "material_top": "oak", "material_legs": "oak"}],
        "chair": [{"leg_style": "block", "back": "slats", "seat": "wood", "material_frame": "oak"}],
    },
    "industrial": {
        "sofa": [{"arm_style": "track", "leg_style": "metal_round", "corner_radius": 15, "material_fabric": "leather_tan", "material_legs": "black_metal"}],
        "bed": [{"headboard": "panel", "bed_type": "platform", "leg_style": "metal_round", "material_frame": "black_metal", "material_headboard": "walnut"}],
        "casework": [{"handle_style": "bar", "material_shutter": "laminate_grey", "material_hardware": "black_metal"}],
        "table": [{"leg_style": "block", "material_top": "teak", "material_legs": "black_metal"}],
        "chair": [{"leg_style": "block", "back": "slats", "seat": "wood", "material_frame": "black_metal"}],
    },
    "mid_century": {
        "sofa": [{"arm_style": "track", "leg_style": "tapered_round", "corner_radius": 18, "leg_height": 160, "material_fabric": "fabric_green", "material_legs": "walnut"}],
        "bed": [{"headboard": "panel", "bed_type": "platform", "leg_style": "tapered_round", "material_frame": "walnut", "material_headboard": "walnut"}],
        "casework": [{"handle_style": "knob", "material_shutter": "laminate_oak", "material_hardware": "brass"}],
        "table": [{"leg_style": "tapered_round", "material_top": "walnut", "material_legs": "walnut"}],
        "chair": [{"leg_style": "tapered_square", "back": "upholstered", "material_frame": "walnut", "material_fabric": "fabric_green"}],
    },
    "neoclassical": {
        # Art Deco-neoclassical luxe (the owner's references, 2026-11-10): low track-arm seating on a plinth in a greige weave,
        # block-leg walnut tables, brass (turned legs and cream boucle read dated beside the references)
        "sofa": [{"arm_style": "track", "leg_style": "none", "corner_radius": 70, "material_fabric": "fabric_weave", "material_legs": "walnut"}],
        "bed": [{"headboard": "upholstered", "bed_type": "upholstered", "headboard_height": 1300, "material_frame": "fabric_beige", "material_headboard": "fabric_beige"},
                {"headboard": "panelled", "bed_type": "platform", "headboard_height": 1300, "leg_style": "turned", "material_frame": "walnut", "material_headboard": "walnut"}],
        "casework": [{"handle_style": "knob", "material_shutter": "walnut", "material_hardware": "brass"}],
        "table": [{"leg_style": "block", "material_top": "walnut", "material_legs": "walnut"}],
        "chair": [{"leg_style": "tapered_square", "back": "upholstered", "material_frame": "walnut", "material_fabric": "fabric_beige"}],
    },
}


def style_values(template, style, variant=0):
    if not style:
        return {}
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}; choose one of: {', '.join(STYLES)}")
    options = STYLES[style][GROUP[template]]
    return dict(options[variant % len(options)])


def variant_count(template, style):
    return len(STYLES[style][GROUP[template]]) if style else 1


# ---- the library group ("lib", used by the library templates in lib_a / lib_b / lib_c) ---------------------------
# One palette row per variant: (body, front, metal, fabric, wood, top, counter, ceramic, shade, cord, handle, leg).
_PAL_COLS = ("body", "front", "metal", "fabric", "wood", "top", "counter", "ceramic", "shade", "cord", "handle", "leg")
_PAL = {
    "modern": [("laminate_white", "laminate_grey", "black_metal", "fabric_grey", "oak", "quartz_white", "quartz_white", "porcelain_white", "lampshade_linen", "black_metal", "profile", "block"),
               ("laminate_grey", "laminate_white", "chrome", "fabric_charcoal", "walnut", "marble_white", "granite_black", "porcelain_white", "frosted_glass", "chrome", "none", "metal_round"),
               ("laminate_white", "laminate_oak", "brushed_steel", "fabric_beige", "teak", "oak", "marble_white", "porcelain_beige", "lampshade_linen", "brushed_steel", "bar", "tapered_square")],
    "contemporary": [("laminate_white", "laminate_white", "brass", "fabric_boucle", "walnut", "marble_white", "marble_white", "porcelain_white", "lampshade_linen", "brass", "bar", "tapered_round"),
                     ("laminate_oak", "walnut", "brass", "fabric_beige", "walnut", "walnut", "quartz_white", "porcelain_beige", "frosted_glass", "black_metal", "knob", "block"),
                     ("laminate_grey", "laminate_white", "chrome", "fabric_boucle", "oak", "marble_white", "granite_black", "porcelain_white", "lampshade_linen", "chrome", "profile", "tapered_square")],
    "scandinavian": [("laminate_white", "laminate_white", "chrome", "fabric_beige", "oak", "oak", "quartz_white", "porcelain_white", "lampshade_linen", "black_metal", "knob", "tapered_round"),
                     ("laminate_oak", "laminate_white", "brushed_steel", "fabric_grey", "oak", "oak", "marble_white", "porcelain_white", "frosted_glass", "brushed_steel", "bar", "tapered_square"),
                     ("laminate_white", "oak", "black_metal", "fabric_boucle", "teak", "teak", "quartz_white", "porcelain_beige", "lampshade_linen", "black_metal", "none", "block")],
    "japandi": [("laminate_oak", "laminate_oak", "black_metal", "fabric_beige", "oak", "oak", "quartz_white", "porcelain_beige", "lampshade_linen", "black_metal", "none", "block"),
                ("laminate_white", "oak", "brushed_steel", "fabric_boucle", "oak", "walnut", "marble_beige", "porcelain_white", "lampshade_linen", "brushed_steel", "profile", "tapered_round"),
                ("laminate_grey", "laminate_oak", "brass", "fabric_beige", "teak", "teak", "travertine", "porcelain_beige", "frosted_glass", "brass", "knob", "block")],
    "industrial": [("laminate_grey", "laminate_grey", "black_metal", "leather_tan", "teak", "teak", "granite_black", "porcelain_white", "lampshade_linen", "black_metal", "bar", "metal_round"),
                   ("laminate_grey", "walnut", "black_metal", "fabric_charcoal", "walnut", "walnut", "concrete", "porcelain_white", "frosted_glass", "black_metal", "profile", "block"),
                   ("laminate_oak", "laminate_grey", "brushed_steel", "leather_tan", "oak", "teak", "granite_black", "porcelain_white", "lampshade_linen", "brushed_steel", "bar", "tapered_square")],
    "mid_century": [("laminate_oak", "walnut", "brass", "fabric_green", "walnut", "walnut", "quartz_white", "porcelain_white", "lampshade_linen", "brass", "knob", "tapered_round"),
                    ("walnut", "laminate_oak", "brass", "fabric_beige", "walnut", "teak", "marble_white", "porcelain_beige", "frosted_glass", "black_metal", "knob", "tapered_square"),
                    ("laminate_white", "walnut", "chrome", "leather_tan", "teak", "walnut", "quartz_white", "porcelain_white", "lampshade_linen", "chrome", "profile", "tapered_round")],
    "neoclassical": [("laminate_white", "walnut", "brass", "fabric_weave", "walnut", "marble_statuario", "marble_statuario", "porcelain_white", "lampshade_linen", "brass", "knob", "block"),
                     ("laminate_white", "laminate_white", "brass", "fabric_beige", "walnut", "marble_beige", "marble_beige", "porcelain_beige", "frosted_glass", "brass", "bar", "tapered_square"),
                     ("walnut", "walnut", "brass", "fabric_boucle", "rosewood", "marble_black", "marble_black", "porcelain_white", "lampshade_linen", "brass", "knob", "turned")],
}
_LIB_MAP = {"material_carcass": "body", "material_shutter": "front", "material_hardware": "metal", "material_fitting": "metal", "material_metal": "metal",
            "material_fabric": "fabric", "material_legs": "wood", "material_wood": "wood", "material_top": "top", "material_counter": "counter",
            "material_ceramic": "ceramic", "material_shade": "shade", "material_cord": "cord", "handle_style": "handle", "leg_style": "leg"}
_POOL = {"metal": ("brass", "black_metal", "chrome", "brushed_steel"), "cord": ("brass", "black_metal", "chrome", "brushed_steel"),
         "wood": ("oak", "walnut", "teak", "rosewood"), "top": ("oak", "walnut", "teak", "marble_white"),
         "shade": ("lampshade_linen", "frosted_glass", "fluted_glass"), "ceramic": ("porcelain_white", "porcelain_beige", "laminate_white"),
         "handle": ("bar", "knob", "profile", "none"), "leg": ("block", "metal_round", "tapered_square", "tapered_round", "turned")}
for _s, _rows in _PAL.items():
    _rows = [list(r) for r in _rows]
    for _c, _pool in _POOL.items():  # the three variants of a style differ in every one of these choices
        _i = _PAL_COLS.index(_c)
        for _k in range(1, 3):
            _used = {r[_i] for r in _rows[:_k]}
            if _rows[_k][_i] in _used:
                _rows[_k][_i] = next(p for p in _pool + _pool if p not in _used)
    STYLES[_s]["lib"] = [{k: dict(zip(_PAL_COLS, r))[v] for k, v in _LIB_MAP.items()} for r in _rows]
