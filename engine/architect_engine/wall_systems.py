"""AI7: layered wall systems by material. Each system is its build-up from the outside face in: layer, material,
thickness and thermal conductivity. The model's walls are single solids at their drawn thickness; this module says
what that thickness is made of, so quantities and U-values can be given per layer.

    SYSTEMS                     brick, half brick, AAC, RCC, gypsum drywall, cavity, insulated brick
    layers(system, thickness)   -> the build-up; the core (masonry, blocks, studs or the cavity) takes up the difference
                                   when the wall is drawn thicker or thinner than the catalogue, never below its minimum
    u_value(layers)             -> W/m2K, with the standard surface resistances (0.13 inside, 0.04 outside)
    classify(thickness)         -> the system a drawn thickness most likely is (the owner's choice overrides it)
    quantities(walls)           -> per layer material: area m2 and volume m3 for walls [{system, thickness, length, height}]

Conductivities are typical published values for the materials (assumptions to confirm with the supplier's data),
not measured; the U-value is a steady-state estimate without thermal bridges.
"""

R_SI, R_SE = 0.13, 0.04

#: (layer name, material, thickness mm, conductivity W/mK, core?) from the outside face in
SYSTEMS = {
    "brick_230": {"name": "Brick wall, 230 mm, plastered both sides", "layers": [
        ("External plaster", "cement plaster", 18, 0.72, False), ("Masonry", "burnt clay brick", 230, 0.81, True),
        ("Internal plaster", "cement plaster", 12, 0.72, False)]},
    "brick_115": {"name": "Half-brick partition, 115 mm, plastered both sides", "layers": [
        ("Plaster", "cement plaster", 12, 0.72, False), ("Masonry", "burnt clay brick", 115, 0.81, True),
        ("Plaster", "cement plaster", 12, 0.72, False)]},
    "aac_200": {"name": "AAC block wall, 200 mm", "layers": [
        ("External plaster", "cement plaster", 15, 0.72, False), ("Blocks", "AAC block", 200, 0.16, True),
        ("Internal finish", "gypsum plaster", 10, 0.43, False)]},
    "rcc_150": {"name": "RCC wall, 150 mm", "layers": [
        ("Render", "cement plaster", 12, 0.72, False), ("Concrete", "reinforced concrete", 150, 2.3, True),
        ("Internal finish", "gypsum plaster", 10, 0.43, False)]},
    "drywall_100": {"name": "Gypsum drywall partition (75 mm studs, 12.5 mm boards both sides)", "layers": [
        ("Board", "gypsum board", 12.5, 0.25, False), ("Studs and insulation", "GI studs, mineral wool", 75, 0.04, True),
        ("Board", "gypsum board", 12.5, 0.25, False)]},
    "cavity_300": {"name": "Cavity wall: brick, 50 mm air gap, brick", "layers": [
        ("Outer leaf", "burnt clay brick", 115, 0.81, False), ("Cavity", "air gap (ventilated not)", 50, 0.28, True),
        ("Inner leaf", "burnt clay brick", 115, 0.81, False), ("Internal plaster", "cement plaster", 12, 0.72, False)]},
    "insulated_brick": {"name": "Brick wall with 50 mm insulation and an inner board", "layers": [
        ("External plaster", "cement plaster", 18, 0.72, False), ("Masonry", "burnt clay brick", 230, 0.81, True),
        ("Insulation", "XPS board", 50, 0.034, False), ("Inner lining", "gypsum board on battens", 12.5, 0.25, False)]},
}
CORE_MIN = 0.6  # a core is never thinned below 60 % of its catalogue thickness: a thinner wall is another system


def get(system):
    if system not in SYSTEMS:
        raise ValueError(f"unknown wall system {system!r}; choose one of: {', '.join(SYSTEMS)}")
    return SYSTEMS[system]


def layers(system, thickness=None):
    out = [{"layer": n, "material": m, "mm": float(t), "k": k, "core": c} for n, m, t, k, c in get(system)["layers"]]
    if thickness is None:
        return out
    total = sum(l["mm"] for l in out)
    core = next(l for l in out if l["core"])
    new = core["mm"] + (thickness - total)
    if new < CORE_MIN * core["mm"] - 1e-6:
        raise ValueError(f"{get(system)['name']}: {thickness:g} mm leaves the {core['material']} only {new:g} mm "
                         f"(at least {CORE_MIN * core['mm']:g}); choose a thinner system")
    core["mm"] = new
    return out


def u_value(ls):
    r = R_SI + R_SE + sum(l["mm"] / 1000 / l["k"] for l in ls)
    return round(1 / r, 2)


DEFAULTS = ("brick_230", "brick_115")  # what an Indian residential plan's walls usually are (drywall is a choice)


def classify(thickness):
    """The usual system for a drawn wall thickness (taken as the whole wall, plaster included): the default system
    whose total is nearest. AAC, RCC, drywall, cavity and insulated walls are the owner's choice, never guessed."""
    return min(DEFAULTS, key=lambda s: abs(sum(t for _, _, t, _, _ in SYSTEMS[s]["layers"]) - thickness))


def quantities(walls):
    """walls: [{system, thickness, length, height}] in mm -> [{material, layer, area_m2, volume_m3, walls}]"""
    tot = {}
    for w in walls:
        for l in layers(w["system"], w.get("thickness")):
            k = (l["material"], l["layer"])
            row = tot.setdefault(k, {"material": l["material"], "layer": l["layer"], "area_m2": 0.0, "volume_m3": 0.0, "walls": 0})
            a = w["length"] * w["height"] / 1e6
            row["area_m2"] += a
            row["volume_m3"] += a * l["mm"] / 1000
            row["walls"] += 1
    return [dict(r, area_m2=round(r["area_m2"], 2), volume_m3=round(r["volume_m3"], 3)) for r in tot.values()]
