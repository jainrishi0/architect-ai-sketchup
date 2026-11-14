"""AI8: board materials and their standard thicknesses, and the choice of board for each casework role.

    BOARDS                      the catalogue: name, Indian standard, kind (core / surface / panel), moisture class,
                                stock thicknesses (mm), typical density
    get(board_id)               -> the entry, or ValueError naming the ids
    select(spec, std, wet)      -> std["boards"] with the chosen carcass, shutter and back boards (names and
                                   thicknesses), each checked against that board's stock thicknesses

The choice is recorded on the spec (keys board_carcass, board_shutter, board_back, carcass_thickness,
shutter_thickness, back_thickness) with its source, like every other parameter. A wet location (a sink base, a vanity)
defaults to BWP plywood; an interior-only board chosen there is kept (the owner's choice) and flagged as an assumption
to confirm. Stock thicknesses are the common Indian trade sizes, reference values to confirm with the supplier.
"""

BOARDS = {
    "ply_bwp": {"name": "Plywood, BWP / marine grade", "standard": "IS 710 / IS 303 (BWP)", "kind": "core", "moisture": "boiling waterproof",
                "thicknesses": [4, 6, 9, 12, 16, 18, 19, 25], "density": 650},
    "ply_bwr": {"name": "Plywood, BWR grade", "standard": "IS 303 (BWR)", "kind": "core", "moisture": "water resistant",
                "thicknesses": [4, 6, 8, 9, 12, 16, 18, 19, 25], "density": 600},
    "ply_mr": {"name": "Plywood, MR (commercial) grade", "standard": "IS 303 (MR)", "kind": "core", "moisture": "interior",
               "thicknesses": [4, 6, 8, 9, 12, 16, 18, 19, 25], "density": 550},
    "mdf": {"name": "MDF, interior grade", "standard": "IS 12406", "kind": "core", "moisture": "interior",
            "thicknesses": [2.5, 3, 6, 9, 12, 15, 18, 25], "density": 700},
    "mdf_hmr": {"name": "HMR MDF (moisture-resistant, green core)", "standard": "IS 12406 (MR)", "kind": "core", "moisture": "water resistant",
                "thicknesses": [6, 9, 12, 15, 18, 25], "density": 800},
    "hdf": {"name": "HDF (high-density fibreboard)", "standard": "IS 12406 (high density)", "kind": "core", "moisture": "interior",
            "thicknesses": [3, 5, 6, 8], "density": 900},
    "particle": {"name": "Pre-laminated particle board", "standard": "IS 12823", "kind": "core", "moisture": "interior",
                 "thicknesses": [9, 12, 18, 25], "density": 650},
    "solid_wood": {"name": "Solid wood, seasoned hardwood", "standard": "species and moisture content to confirm", "kind": "core",
                   "moisture": "water resistant", "thicknesses": [18, 20, 25, 32, 38, 45], "density": 700},
    "veneer": {"name": "Decorative veneer 0.5 mm (on a core)", "standard": "to confirm with supplier", "kind": "surface", "moisture": "interior",
               "thicknesses": [0.5, 0.6], "density": None},
    "laminate": {"name": "Decorative high-pressure laminate", "standard": "IS 2046", "kind": "surface", "moisture": "water resistant",
                 "thicknesses": [0.8, 1.0, 1.25], "density": None},
    "acrylic": {"name": "Acrylic laminate / sheet", "standard": "to confirm with supplier", "kind": "surface", "moisture": "water resistant",
                "thicknesses": [1.0, 1.5, 3, 5], "density": None},
    "glass": {"name": "Toughened glass", "standard": "IS 2553 (safety glass)", "kind": "panel", "moisture": "boiling waterproof",
              "thicknesses": [4, 5, 6, 8, 10, 12], "density": 2500},
    "metal": {"name": "Aluminium / mild steel sheet", "standard": "to confirm with fabricator", "kind": "panel", "moisture": "boiling waterproof",
              "thicknesses": [0.8, 1.0, 1.2, 1.5, 2, 3], "density": None},
    "stone": {"name": "Quartz or granite slab", "standard": "to confirm with supplier", "kind": "panel", "moisture": "boiling waterproof",
              "thicknesses": [15, 18, 20, 30], "density": 2600},
    "upholstery": {"name": "PU foam, 32-40 kg/m3", "standard": "IS 7888 (to confirm)", "kind": "panel", "moisture": "interior",
                   "thicknesses": [25, 50, 75, 100, 150], "density": 36},
}

# roles of a carcass: (spec key, std thickness key, std material key, default dry, default wet)
ROLES = (("carcass", "carcass_mm", "carcass_material", "ply_bwr", "ply_bwp"),
         ("shutter", "shutter_mm", "shutter_material", "ply_bwr", "ply_bwp"),
         ("back", "back_mm", "back_material", "ply_mr", "ply_bwr"))


def get(board_id):
    if board_id not in BOARDS:
        raise ValueError(f"unknown board {board_id!r}; choose one of: {', '.join(BOARDS)}")
    return BOARDS[board_id]


def select(spec, std, wet=False):
    b = dict(std["boards"])
    for role, t_key, m_key, dry, wet_default in ROLES:
        bid = spec.choice(f"board_{role}", tuple(k for k, v in BOARDS.items() if v["kind"] == "core"), design=wet_default if wet else dry)
        board = get(bid)
        t = spec.number(f"{role}_thickness", f"boards.{t_key}", lo=2, hi=50)
        if not any(abs(t - s) < 1e-6 for s in board["thicknesses"]):
            raise ValueError(f"{role}: {board['name']} is stocked in {', '.join(f'{s:g}' for s in board['thicknesses'])} mm, not {t:g} mm")
        if wet and board["moisture"] == "interior":
            spec.assume(f"{role}: {board['name']} is an interior board in a wet location; BWP plywood or HMR MDF is usual (confirm)")
        b[t_key] = t
        b[m_key] = f"{board['name']} ({board['standard']})"
        b[f"{role}_board"] = bid
    return b
