"""Materials library (colour-based; textures arrive in Phase 7)."""


def _m(id_, name, category, color, alpha=None):
    m = {"id": id_, "name": f"AI {name}", "category": category, "color": color}
    if alpha is not None:
        m["alpha"] = alpha
    return m


LIBRARY = [
    _m("white_paint", "White Paint", "Paint", [245, 244, 238]),
    _m("warm_grey_paint", "Warm Grey Paint", "Paint", [196, 188, 178]),
    _m("sage_paint", "Sage Paint", "Paint", [163, 177, 150]),
    _m("navy_paint", "Navy Paint", "Paint", [44, 62, 92]),
    _m("oak_floor", "Oak Flooring", "Wood", [190, 150, 100]),
    _m("walnut", "Walnut", "Wood", [110, 75, 50]),
    _m("laminate_white", "White Laminate", "Board", [236, 236, 232]),
    _m("concrete", "Polished Concrete", "Stone", [160, 160, 158]),
    _m("marble_white", "White Marble", "Stone", [232, 230, 226]),
    _m("ceramic_tile", "Ceramic Tile", "Tile", [214, 208, 198]),
    _m("brick_red", "Red Brick", "Masonry", [150, 72, 52]),
    _m("fabric_charcoal", "Charcoal Fabric", "Fabric", [70, 72, 78]),
    _m("brushed_steel", "Brushed Steel", "Metal", [170, 172, 176]),
    _m("clear_glass", "Clear Glass", "Glass", [200, 225, 235], alpha=0.35),
]
BY_ID = {m["id"]: m for m in LIBRARY}


def list_materials():
    return {"materials": LIBRARY}
