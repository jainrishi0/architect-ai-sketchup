"""Room presets for the universal pipeline (building.build). A preset only produces a RoomSpec; it builds nothing.

- plain_shell:          A1 room (single-solid walls, default openings) -- the Build Room default, unchanged.
- finished_room:        the same room with D1 construction: plastered and painted wall layers, skirting, cornice,
                        flat false ceiling at height - 300, rule-based downlights and door switchboards, oak floor.
- demo_master_bedroom:  the approved demonstration room (bd6d44c layout, D1 detailing) expressed as a RoomSpec.
"""

import copy

from . import building as B

FINISH_DEFAULT = {"*": {"inside": {"plaster_mm": 12, "finish": "paint", "material": "paint_warm_white", "plaster": "plaster"},
                        "outside": {"plaster_mm": 15, "finish": "paint", "material": "paint_ext_cream", "plaster": "plaster"}}}
SKIRTING = {"height_mm": 100, "thickness_mm": 12, "profile": "bevel", "material": "teak"}
CORNICE = {"size_mm": 60, "profile": "cove", "material": "paint_warm_white"}
PRESETS = ("plain", "finished")


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def plain_shell(room, openings=None):
    return {"room": room, "openings": openings}


def finished_room(room, openings=None, options=None):
    """Build Room "Finished room": D1 construction applied to an ordinary room. options may override wall_finish,
    skirting, cornice, ceiling (design / level / detail), floor finish and materials."""
    o = options or {}
    level = o.get("ceiling_mm", room["height_mm"] - 300)
    return {"room": room, "openings": openings, "wall_finish": _merge(FINISH_DEFAULT, o.get("wall_finish")),
            "materials": _merge({"ceiling": "gypsum"}, o.get("materials")), "floor": {"finish": o.get("floor", "oak_floor")},
            "trim": {"skirting": _merge(SKIRTING, o.get("skirting")), "cornice": _merge(CORNICE, o.get("cornice"))},
            "ceiling": {"level_mm": level, "board_mm": 12.5, "zones": [{"name": "room", "design": o.get("ceiling_design", "flat"),
                                                                         "ring_mm": 600}],
                        "detail": o.get("detail", "finish"), "slab_mm": None},
            "fittings": "auto", "flags": {"finished": True, "preset": "finished"}}


# ---- the demonstration room ------------------------------------------------------------------------------------
DEMO_ROOM = {"width_mm": 5000, "depth_mm": 6000, "height_mm": 3000, "wall_mm": 230}
DEMO_OPTIONS = {  # user-facing options of the demo (same keys as D1)
    "walls_mm": {"S": 230, "E": 230, "N": 230, "W": 230},
    "wall_finish": _merge(FINISH_DEFAULT, {"W": {"outside": {"plaster_mm": 15, "finish": "stone", "material": "sandstone",
                                                             "plaster": "plaster"}}}),
    "partition": {"y": 4000, "thickness": 100, "board_mm": 12.5,
                  "south": {"finish": "wallpaper", "material": "wallpaper_linen"},
                  "north": {"finish": "paint", "material": "paint_warm_white"},
                  "door": {"type": "flush", "offset": 3970, "width": 800, "height": 2100, "swing": "in"}},
    "skirting": SKIRTING, "cornice": CORNICE,
    "ceilings": {"bedroom": {"design": "cove", "ring_mm": 600}, "dressing": {"design": "flat"}},
    "detail": "construction",
    "materials": {"flooring": "oak_floor", "ceiling": "gypsum", "door_frame": "teak", "door_shutter": "laminate_oak",
                  "door_hardware": "brass", "glass": "clear_glass", "sill": "granite_black", "threshold": "granite_black"},
    "furniture": {},
}


def demo_master_bedroom(data=None):
    data = data or {}
    o = _merge(DEMO_OPTIONS, {k: v for k, v in data.items() if k in DEMO_OPTIONS})
    tw = o["walls_mm"]
    W, D = DEMO_ROOM["width_mm"] - tw["W"] - tw["E"], DEMO_ROOM["depth_mm"] - tw["S"] - tw["N"]
    py, pth = o["partition"]["y"], o["partition"]["thickness"]
    kit = B.Kit(int(data.get("lod", 2)), o["furniture"])
    bw, bd = kit.size("bed")
    sw, sd = kit.size("bedside")
    x0 = (3400 - (bw + 2 * sw)) / 2  # bed and bedsides centred on the baseline 3400 mm partition run (positions kept)
    tvw, _ = kit.size("tv_unit")
    aw, _ = kit.size("armchair", 270)
    ww, wd = kit.size("wardrobe")
    _, dd = kit.size("dresser")
    plan = [["bed", x0 + sw, py - bd, 0], ["bedside", x0, py - sd, 0], ["bedside", x0 + sw + bw, py - sd, 0],
            ["tv_unit", x0 + sw + (bw - tvw) / 2, 0, 180], ["armchair", W - aw, 200, 270],
            ["wardrobe", 0, D - wd, 0], ["dresser", ww + 600, D - dd, 0]]
    fit = ([{"kind": "downlight", "x": x, "y": y} for x, y in
            ((1000, 300), (2270, 300), (3540, 300), (1000, 3750), (2270, 3750), (3540, 3750), (300, 1350), (300, 2400),
             (W - 300, 1700), (W - 300, 2700))] +
           [{"kind": "spotlight", "x": 450, "y": 4700}, {"kind": "spotlight", "x": 1350, "y": 4700},
            {"kind": "profile", "pocket": [2300, 4825, 3500, 4875]},
            {"kind": "pendant", "x": W - 450, "y": 660, "drop": 1000},
            {"kind": "table_lamp", "x": 673, "y": 3785, "on": "bedside"}, {"kind": "table_lamp", "x": 2727, "y": 3785, "on": "bedside"},
            {"kind": "wall_light", "face": ["x", 0, 1], "along": 2600, "z": 1800},
            {"kind": "wall_light", "face": ["y", py + pth, 1], "along": 2100, "z": 1800}] +
           [{"kind": "plate", "name": n, "face": f, "along": al, "z": z, "modules": m, "what": wt} for n, f, al, z, m, wt in (
               ("Switchboard - entrance", ["x", 0, 1], 420, 1150, 4, "lights, fan, 1 socket"),
               ("Switchboard - bedside left", ["y", py, -1], 300, 700, 4, "light switches + 2 sockets"),
               ("Switchboard - bedside right", ["y", py, -1], 3150, 700, 4, "light switches + 2 sockets"),
               ("Switchboard - dressing", ["y", py + pth, 1], 4460, 1150, 2, "lights"),
               ("TV point", ["y", 0, 1], 1700, 1050, 4, "TV, data, 2 sockets"),
               ("AC point", ["x", 0, 1], 2550, 2200, 2, "AC socket 16 A"),
               ("Socket - dressing", ["y", D, -1], 2100, 300, 2, "1 socket"))])
    openings = [
        {"id": "D1", "kind": "door", "type": "flush", "wall": "W", "offset": D - 1000, "width": 900, "height": 2100},
        {"id": "W1", "kind": "window", "type": "sliding", "wall": "E", "offset": 2000, "width": 1500, "height": 1200, "sill": 900, "mesh": True},
        {"id": "W2", "kind": "window", "type": "casement", "wall": "S", "offset": 3500, "width": 900, "height": 1200, "sill": 900},
        {"id": "W3", "kind": "window", "type": "fixed", "wall": "N", "offset": 700, "width": 900, "height": 600, "sill": 1500}]
    part = {"id": "P1", **o["partition"]}
    if part.get("door"):
        part["door"] = {"id": "D2", **part["door"]}
    spec = {"room": DEMO_ROOM, "walls": {"S": "brick", "E": "brick", "N": "aac", "W": "brick"}, "walls_mm": tw,
            "openings": openings, "wall_finish": o["wall_finish"], "materials": {k: v for k, v in o["materials"].items() if v},
            "floor": {"finish": o["materials"]["flooring"]}, "partitions": [part],
            "furniture": {"plan": plan, "overrides": o["furniture"], "pairs": [["bed", "bedside", 0], ["bedside", "bedside", 0]]},
            "trim": {"skirting": o["skirting"], "cornice": o["cornice"]},
            "ceiling": {"level_mm": 2700, "board_mm": 12.5, "detail": o["detail"], "slab_mm": 125,
                        "zones": [{"name": "bedroom", **o["ceilings"]["bedroom"]}, {"name": "dressing", **o["ceilings"]["dressing"]}]},
            "fittings": fit, "flags": {"demo": True}, "lod": int(data.get("lod", 2))}
    if o["detail"] not in ("construction", "finish"):
        raise ValueError("detail must be 'construction' or 'finish'")
    return spec, {k: o[k] for k in ("walls_mm", "wall_finish", "partition", "skirting", "cornice", "ceilings", "detail", "materials")}
