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
                {"headboard": "upholstered", "bed_type": "upholstered", "material_frame": "fabric_beige", "material_headboard": "fabric_beige"}],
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
        "bed": [{"headboard": "upholstered", "bed_type": "upholstered", "headboard_height": 1300, "material_frame": "fabric_beige", "material_headboard": "fabric_beige"}],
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
