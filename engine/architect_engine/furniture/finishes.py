"""Furniture finishes (flat colours today; CC0 textures arrive in F6 with approval). Same shape as the
room materials library so the SketchUp Builder creates them the same way."""

def _f(fid, name, cat, rgb):
    return fid, {"id": fid, "name": f"AI {name}", "category": cat, "color": rgb}


FINISHES = dict([
    _f("fabric_beige", "Beige Linen", "Fabric", [214, 200, 178]), _f("fabric_boucle", "Cream Boucle", "Fabric", [236, 230, 218]),
    _f("fabric_grey", "Grey Weave", "Fabric", [128, 130, 134]), _f("fabric_green", "Olive Velvet", "Fabric", [96, 104, 66]),
    _f("leather_tan", "Tan Leather", "Leather", [150, 96, 58]), _f("fabric_charcoal", "Charcoal Fabric", "Fabric", [70, 72, 78]),
    _f("oak", "Natural Oak", "Wood", [194, 158, 112]), _f("walnut", "Walnut", "Wood", [104, 70, 46]),
    _f("teak", "Teak", "Wood", [150, 100, 55]), _f("laminate_white", "White Laminate", "Laminate", [238, 238, 234]),
    _f("laminate_grey", "Grey Laminate", "Laminate", [150, 150, 148]), _f("laminate_oak", "Oak Laminate", "Laminate", [200, 168, 124]),
    _f("ply_raw", "Plywood (unfinished)", "Board", [214, 186, 140]), _f("brass", "Brushed Brass", "Metal", [181, 148, 82]),
    _f("black_metal", "Matt Black Metal", "Metal", [38, 38, 40]), _f("chrome", "Chrome", "Metal", [196, 198, 202]),
    _f("granite_black", "Black Granite", "Stone", [44, 44, 46]), _f("quartz_white", "White Quartz", "Stone", [236, 234, 230]),
    _f("marble_white", "White Marble", "Stone", [232, 230, 226]), _f("mattress", "Mattress Ticking", "Fabric", [244, 244, 240]),
    _f("bedding_white", "White Bedding", "Fabric", [250, 250, 248]), _f("bedding_sand", "Sand Bedding", "Fabric", [222, 208, 186]),
    # architectural finishes (rooms); one library for rooms and furniture so a name never has two colours
    _f("white_paint", "White Paint", "Paint", [245, 244, 238]), _f("warm_grey_paint", "Warm Grey Paint", "Paint", [196, 188, 178]),
    _f("sage_paint", "Sage Paint", "Paint", [163, 177, 150]), _f("navy_paint", "Navy Paint", "Paint", [44, 62, 92]),
    _f("oak_floor", "Oak Flooring", "Wood", [190, 150, 100]), _f("concrete", "Polished Concrete", "Stone", [160, 160, 158]),
    _f("ceramic_tile", "Ceramic Tile", "Tile", [214, 208, 198]), _f("brick_red", "Red Brick", "Masonry", [150, 72, 52]),
    _f("brushed_steel", "Brushed Steel", "Metal", [170, 172, 176]),
    _f("rcc", "RCC (exposed concrete)", "Concrete", [176, 174, 168]),
    _f("aluminium", "Anodised Aluminium", "Metal", [184, 186, 190]), _f("upvc_white", "White uPVC", "Plastic", [240, 240, 236]),
    _f("aac_block", "AAC Block", "Masonry", [206, 206, 200]), _f("gypsum", "Gypsum Board", "Board", [238, 238, 234]),
    # D1 detailing: plaster, paints, wallpaper, tiles, ceiling, lighting and electrical
    _f("plaster", "Cement Plaster", "Plaster", [200, 196, 186]), _f("paint_warm_white", "Warm White Paint", "Paint", [242, 238, 228]),
    _f("paint_ext_cream", "Exterior Cream Paint", "Paint", [226, 212, 182]), _f("wallpaper_linen", "Linen Wallpaper", "Wallpaper", [198, 186, 168]),
    _f("tile_grey", "Grey Ceramic Wall Tile", "Tile", [176, 178, 180]), _f("gi_steel", "GI Steel", "Metal", [158, 164, 170]),
    _f("tile_terracotta", "Terracotta Clay Roof Tile", "Tile", [168, 88, 58]),
    _f("lawn_grass", "Lawn Grass", "Landscape", [104, 138, 70]),
    _f("light_white", "Light Fitting White", "Lighting", [248, 248, 246]), _f("led_emitter", "LED Emitter (assign light in renderer)", "Lighting", [255, 244, 214]),
    _f("switch_white", "Switch Plate White", "Electrical", [244, 244, 242]), _f("sandstone", "Sandstone Cladding", "Stone", [196, 168, 128]), _f("lampshade_linen", "Linen Lampshade", "Fabric", [232, 222, 200]),
])
FINISHES["clear_glass"] = {"id": "clear_glass", "name": "AI Clear Glass", "category": "Glass", "color": [200, 225, 235], "alpha": 0.35}
FINISHES["fluted_glass"] = {"id": "fluted_glass", "name": "AI Fluted Glass", "category": "Glass", "color": [214, 226, 228], "alpha": 0.6}  # AI7-M3
FINISHES["frosted_glass"] = {"id": "frosted_glass", "name": "AI Frosted Glass", "category": "Glass", "color": [232, 238, 240], "alpha": 0.75}
FINISHES["epdm_black"] = {"id": "epdm_black", "name": "AI Seal Black (EPDM)", "category": "Rubber", "color": [28, 28, 30]}
FINISHES["sheer_white"] = {"id": "sheer_white", "name": "AI Sheer Curtain", "category": "Fabric", "color": [246, 243, 236], "alpha": 0.55}
FINISHES["mesh_grey"] = {"id": "mesh_grey", "name": "AI Insect Mesh", "category": "Mesh", "color": [60, 62, 66], "alpha": 0.55}
# milestone A5 soft furnishings
FINISHES.update(dict([_f("rug_wool", "Wool Rug", "Fabric", [150, 138, 120]), _f("curtain_linen", "Linen Curtain", "Fabric", [226, 218, 202]),
                      _f("foliage", "Plant Foliage", "Plant", [74, 110, 58]),
                      # accents for soft furnishings and art (house design pass)
                      _f("accent_terracotta", "Terracotta Linen", "Fabric", [170, 92, 66]),
                      _f("accent_sage", "Sage Linen", "Fabric", [138, 152, 122]),
                      _f("accent_ochre", "Ochre Linen", "Fabric", [196, 150, 82]),
                      # design-pass surfaces (Poly Haven CC0, approved 2026-11-07)
                      _f("parquet_oak", "Herringbone Oak Parquet", "Wood", [176, 136, 92]),
                      _f("terrazzo", "Terrazzo", "Stone", [214, 210, 202]), _f("marble_tile", "Marble Floor Tile", "Stone", [224, 222, 218]),
                      _f("microcement", "Microcement", "Plaster", [196, 192, 186]), _f("rosewood", "Rosewood Veneer", "Wood", [112, 66, 48]),
                      # ambientCG CC0 sets (approved 2026-11-09): floors, stone, tiles, plaster, panelling, fabric
                      _f("oak_plank_light", "Light Oak Planks", "Wood", [196, 164, 124]), _f("parquet_dark", "Dark Parquet", "Wood", [96, 64, 44]),
                      _f("porcelain_white", "White Porcelain Tile", "Tile", [232, 230, 226]),
                      _f("porcelain_beige", "Beige Porcelain Tile", "Tile", [206, 190, 166]),
                      _f("marble_statuario", "Statuario Marble", "Stone", [236, 234, 230]), _f("marble_black", "Black Marble", "Stone", [40, 40, 42]),
                      _f("marble_beige", "Beige Marble", "Stone", [214, 196, 170]), _f("travertine", "Travertine", "Stone", [210, 190, 160]),
                      _f("limewash", "Limewash Plaster", "Plaster", [222, 214, 200]), _f("fabric_weave", "Woven Fabric", "Fabric", [184, 170, 150]),
                      _f("polished_concrete", "Polished Concrete", "Concrete", [170, 168, 164]),
                      _f("terrazzo_beige", "Beige Terrazzo", "Stone", [216, 204, 184]),
                      _f("walnut_panel", "Walnut Wall Panelling", "Wood", [92, 60, 40]), _f("brick_exposed", "Exposed Brick", "Masonry", [176, 120, 96])]))
# AI4 NL: paint shades either side of the house paints, so "a bit darker / lighter / warmer" walls has a step to take
# (flat colours, the same matt factors as the other paints)
AI4_PAINTS = dict([_f("sage_paint_deep", "Deep Sage Paint", "Paint", [128, 142, 116]), _f("sage_paint_pale", "Pale Sage Paint", "Paint", [196, 205, 186]),
                   _f("greige_paint_deep", "Deep Greige Paint", "Paint", [160, 150, 138]), _f("greige_paint_pale", "Pale Greige Paint", "Paint", [222, 216, 206]),
                   _f("taupe_paint", "Taupe Paint", "Paint", [176, 160, 142]), _f("charcoal_paint", "Charcoal Paint", "Paint", [78, 80, 84]),
                   _f("navy_paint_deep", "Deep Navy Paint", "Paint", [30, 42, 64]), _f("navy_paint_soft", "Soft Navy Paint", "Paint", [72, 90, 120]),
                   _f("cream_paint", "Cream Paint", "Paint", [238, 228, 206]), _f("terracotta_paint", "Terracotta Paint", "Paint", [178, 104, 78])])
FINISHES.update(AI4_PAINTS)

# ---- Milestone A: PBR (metallic / roughness) ------------------------------------------------------------------
# finish -> (roughness, metallic, Poly Haven texture set or None, tint). tint: the texture is recoloured to the finish
# colour (one weave serves several fabric colours); otherwise the photo's own colour is used. Values are visual
# approximations for viewport / renderer preview, not measured material data.
PBR = {
    **{fid: (0.85, 0, None, False) for fid in AI4_PAINTS},  # AI4 NL paint shades: matt, untextured
    "fabric_beige": (1, 0, "rough_linen", True), "fabric_grey": (1, 0, "rough_linen", True),
    "fabric_charcoal": (1, 0, "rough_linen", True), "wallpaper_linen": (1, 0, "rough_linen", True),
    "lampshade_linen": (1, 0, "rough_linen", True), "curtain_linen": (1, 0, "rough_linen", True),
    "rug_wool": (1, 0, "poly_wool_herringbone", False), "parquet_oak": (1, 0, "herringbone_parquet", False),
    "terrazzo": (1, 0, "Terrazzo019L", False), "marble_tile": (0.3, 0, "Marble012", False), "microcement": (0.6, 0, "Plaster001", True),  # F (15 Nov): terrazzo_tiles was orange and marble_01 yellow: neither could carry their finish colour;  # Q11: marble_tile was a worn mosaic set and microcement a stained plaster (both read as dirt)
    "rosewood": (1, 0, "rosewood_veneer1", False), "accent_terracotta": (1, 0, "rough_linen", True),
    "accent_sage": (1, 0, "rough_linen", True), "accent_ochre": (1, 0, "rough_linen", True), "fabric_boucle": (1, 0, "curly_teddy_natural", False),
    "fabric_green": (1, 0, "velour_velvet", True), "leather_tan": (1, 0, "brown_leather", False),
    "mattress": (1, 0, "cotton_jersey", True), "bedding_white": (1, 0, "cotton_jersey", True),
    "bedding_sand": (1, 0, "cotton_jersey", True),
    "oak": (1, 0, "oak_veneer_01", False), "laminate_oak": (1, 0, "oak_veneer_01", False),
    "walnut": (1, 0, "walnut_veneer_02", False), "teak": (1, 0, "teak_veneer", False), "ply_raw": (1, 0, "plywood", False),
    "oak_floor": (1, 0, "wood_floor", False),
    "granite_black": (1, 0, "granite_tile", True), "marble_white": (1, 0, "Marble012", False),
    # concrete: one fine, even concrete grain tinted to each finish's grey (concrete_wall_003, a stained and peeling
    # wall, read as rust on beams and columns - corrected after the A visual review)
    "sandstone": (1, 0, "sandstone_blocks_05", False), "concrete": (1, 0, "concrete_floor_02", True),
    "rcc": (1, 0, "concrete_floor_02", True), "brick_red": (1, 0, "red_brick", False),
    "tile_terracotta": (0.85, 0, None, False),  # clay roof tile: flat colour until a licensed tile texture is chosen
    "lawn_grass": (0.95, 0, None, False),  # site lawn: flat colour
    "ceramic_tile": (1, 0, "floor_tiles_06", False), "tile_grey": (1, 0, "long_white_tiles", True),
    "plaster": (1, 0, "white_plaster_02", True), "aac_block": (1, 0, "rough_block_wall", True),
    # ambientCG CC0 sets (textures_acg.json)
    "oak_plank_light": (0.6, 0, "WoodFloor051", False), "parquet_dark": (0.55, 0, "WoodFloor064", False),
    "porcelain_white": (0.35, 0, "Tiles107", False), "porcelain_beige": (0.4, 0, "Tiles143", False),
    "marble_statuario": (0.25, 0, "Marble012", False), "marble_black": (0.2, 0, "Marble016", False),
    "marble_beige": (0.3, 0, "Marble014", False), "travertine": (0.6, 0, "Travertine009", False),
    "limewash": (0.95, 0, "Plaster001", True), "fabric_weave": (1, 0, "Fabric061", True),
    "polished_concrete": (0.45, 0, "Concrete034", False), "terrazzo_beige": (0.45, 0, "Terrazzo019L", False),
    "walnut_panel": (0.6, 0, "Wood092", True), "brick_exposed": (0.9, 0, "Bricks105", False),
    # untextured: colour + factors
    "white_paint": (0.85, 0, None, False), "warm_grey_paint": (0.85, 0, None, False), "sage_paint": (0.85, 0, None, False),
    "navy_paint": (0.85, 0, None, False), "paint_warm_white": (0.85, 0, None, False), "paint_ext_cream": (0.9, 0, None, False),
    "laminate_white": (0.45, 0, None, False), "laminate_grey": (0.45, 0, None, False), "quartz_white": (0.2, 0, None, False),
    "gypsum": (0.9, 0, None, False), "upvc_white": (0.4, 0, None, False),
    # brushed metals: one linear brushed set (ambientCG Metal009) baked to each metal's colour; chrome stays a mirror
    "brass": (0.35, 1, "Metal009", True), "chrome": (0.05, 1, None, False), "brushed_steel": (0.35, 1, "Metal009", True),
    "aluminium": (0.3, 1, "Metal009", True), "gi_steel": (0.45, 1, None, False), "black_metal": (0.7, 0, None, False),
    "light_white": (0.5, 0, None, False), "led_emitter": (0.5, 0, None, False), "switch_white": (0.4, 0, None, False),
    "clear_glass": (0.05, 0, None, False), "mesh_grey": (0.8, 0, None, False), "foliage": (0.7, 0, None, False),
    "sheer_white": (0.9, 0, None, False), "fluted_glass": (0.15, 0, None, False), "frosted_glass": (0.6, 0, None, False), "epdm_black": (0.8, 0, None, False),
}


GRAIN = {"oak_veneer_01", "wood_floor", "walnut_veneer_02", "teak_veneer", "plywood", "rosewood_veneer1",  # directional: grain along V
         "WoodFloor051", "Wood092"}


def _pbr():
    import json
    from pathlib import Path

    here = Path(__file__).resolve().parents[1]
    store = Path(__file__).resolve().parents[3] / "assets" / "textures"  # filled by tools/fetch_textures.py
    maps, sets = {}, {}
    for name in ("textures.json", "textures_acg.json"):  # Poly Haven, ambientCG (each set keeps its own source / licence)
        if not here.joinpath(name).exists():
            continue
        man = json.loads(here.joinpath(name).read_text(encoding="utf-8"))
        for sid, meta in man["sets"].items():
            sets[sid] = {**meta, "source": man["source"], "license": man["license"]}
        for f in man["files"]:
            maps.setdefault(f["id"], {})[f["map"]] = store / f["file"]
    for fid, (rough, metal, tset, tint) in PBR.items():
        m = FINISHES[fid]
        m.update({"roughness": rough, "metallic": metal})
        if tset:
            files = maps[tset]
            # textures not downloaded: the finish stays colour-only (stated in the record, never silently)
            ok = all(p.exists() for p in files.values())
            out = {k: str(p) for k, p in files.items()}
            # the colour map baked to the finish's own colour (tools/bake_finish_textures.py): walnut dark, a linen beige,
            # in SketchUp exactly as in the previews and renders; the photo's own map stays as diff_src
            baked = store / "_baked" / f"{fid}.jpg"
            if ok and baked.exists() and baked.stat().st_mtime >= files["diff"].stat().st_mtime:
                out.update(diff=str(baked), diff_src=str(files["diff"]))
                for k in ("rough", "nor_gl"):  # turned with the colour map where the photo's grain ran across
                    alt = store / "_baked" / f"{fid}_{k}.jpg"
                    if k in out and alt.exists():
                        out[k] = str(alt)
            m["texture"] = {"set": tset, "tile_mm": sets[tset]["tile_mm"], "tint": tint and "diff_src" not in out, "grain": tset in GRAIN,
                            "baked": "diff_src" in out, "source": sets[tset]["source"],
                            "license": sets[tset]["license"], "available": ok,
                            **({"maps": out} if ok else {})}


_pbr()


# ---- OpenCutList interoperability (data only; OpenCutList is GPL-3.0, no code is used) -------------------------------
# OpenCutList reads a material's "ladb_opencutlist" attributes: type 1 solid wood, 2 sheet good, 5 hardware, plus
# thickness lists. Furniture finishes carry them, so OpenCutList lists our generated parts with the right raw material.
# Sheet thicknesses: the India preset's board sizes (carcass / shutter / shelf 18, back 8, drawer side 12 and bottom
# 6, heavy 25). Floors, walls, stone and fabric are not cut-list materials and get no record.
OCL_SHEET = {"laminate_white", "laminate_grey", "laminate_oak", "ply_raw"}
OCL_SOLID = {"oak", "walnut", "teak", "rosewood"}
OCL_HARDWARE = {"brass", "black_metal", "chrome", "brushed_steel", "aluminium"}


def _ocl():
    for fid in OCL_SHEET:
        FINISHES[fid]["ocl"] = {"type": 2, "std_thicknesses": "6mm;8mm;12mm;18mm;25mm", "grained": fid == "laminate_oak",
                                "description": f"ARCHITECT AI: {FINISHES[fid]['name'][3:]} (BWR plywood board, India preset)"}
    for fid in OCL_SOLID:
        FINISHES[fid]["ocl"] = {"type": 1, "std_thicknesses": "18mm;25mm;32mm;45mm", "grained": True,
                                "description": f"ARCHITECT AI: {FINISHES[fid]['name'][3:]} (solid wood)"}
    for fid in OCL_HARDWARE:
        FINISHES[fid]["ocl"] = {"type": 5, "description": f"ARCHITECT AI: {FINISHES[fid]['name'][3:]} (hardware)"}


_ocl()


def resolve(spec, role, default):
    """Material for a role: user choice (by id) or the style/template default. Recorded in the spec."""
    fid = spec.get(f"material_{role}", design=default)
    if fid not in FINISHES:
        raise ValueError(f"unknown finish {fid!r} for {role}; choose one of: {', '.join(sorted(FINISHES))}")
    return FINISHES[fid]
