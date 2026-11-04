"""Panel-built casework: one cabinet engine for wardrobes, dressers, bedside tables, TV units and kitchen
modules. Every panel is a real board (thickness, cut size, edge banding) so cutting lists are exact.
Coordinates: front at y = 0 (shutters / drawer fronts in 0..t_sh), carcass behind, back panel at y = D."""

import math

from . import geom as g
from . import parts as P
from .finishes import FINISHES, resolve

SECTION_TYPES = ("hanging", "hanging_drawers", "shelves", "drawers", "open")


def _hinges(height, rule):
    return next(n for limit, n in rule if height <= limit)


def cabinet(spec, std, lod, W, H, D, *, sections, shutters=True, external_drawers=False, plinth=True,
            handle_style="bar", handle_len=None, carcass_mat=None, front_mat=None, name="Cabinet", z0=0.0):
    b, c = std["boards"], std["casework"]
    t, bt, st = b["carcass_mm"], b["back_mm"], b["shutter_mm"]
    gap = c["shutter_gap_mm"]
    carcass = carcass_mat or resolve(spec, "carcass", "laminate_white")
    front = front_mat or resolve(spec, "shutter", "laminate_oak")
    metal = resolve(spec, "hardware", "brass")
    has_front = shutters or external_drawers
    y0 = st if has_front else 0  # carcass starts behind the fronts
    Dc = D - y0
    pz = c["plinth_mm"] if plinth else 0
    kids, boards = [], []
    # finish shown in SketchUp + what the schedule calls the board (sheet material and its finish)
    cm = {**carcass, "bom": f"{b['carcass_material']} - finish {carcass['name'][3:]}"}
    fm = {**front, "bom": f"{b['shutter_material']} - finish {front['name'][3:]}"}

    def add(n):
        kids.append(n)
        return n

    add(P.board("Side - left", (t, Dc, H), (0, y0, 0), cm, 0, ("z",)))
    add(P.board("Side - right", (t, Dc, H), (W - t, y0, 0), cm, 0, ("z",)))
    add(P.board("Bottom", (W - 2 * t, Dc - bt, t), (t, y0, pz), cm, 2, ("x",), ("x",)))
    add(P.board("Top", (W - 2 * t, Dc - bt, t), (t, y0, H - t), cm, 2, ("x",), ("x",)))
    add(P.board("Back", (W - 2 * t, bt, H - pz), (t, D - bt, pz), {**FINISHES["ply_raw"], "bom": b["back_material"]}, 1, note="in rebate / groove"))
    if plinth:
        add(P.board("Plinth", (W - 2 * t, t, pz), (t, y0 + c["plinth_setback_mm"], 0), cm, 1, ("x",)))
    horizontals = 2  # panels joined to both sides: top and bottom

    inner_w = W - 2 * t - (len(sections) - 1) * t
    widths = [s.get("width") for s in sections]
    free = inner_w - sum(w for w in widths if w)
    auto = [i for i, w in enumerate(widths) if not w]
    for i in auto:
        widths[i] = free / len(auto)
    if min(widths) < 150:
        raise ValueError(f"{name}: a section is narrower than 150 mm; reduce sections or widen the unit")
    zb, zt = pz + t, H - t  # inside bottom / top
    shelf_d = Dc - bt - c["shelf_front_setback_mm"]
    x = t
    spans = []  # outer x-span of each section for its fronts (centre of partitions)
    for i, (sec, w) in enumerate(zip(sections, widths)):
        kind = sec["type"]
        if kind not in SECTION_TYPES:
            raise ValueError(f"section type must be one of {SECTION_TYPES}")
        x_end = x + w
        spans.append((0 if i == 0 else x - t / 2, W if i == len(sections) - 1 else x_end + t / 2))
        if i < len(sections) - 1:
            add(P.board(f"Partition {i + 1}", (t, Dc - bt, zt - zb), (x_end, y0, zb), cm, 0, ("z",)))
        level = zb
        n_dr = sec.get("drawers", 0) if kind in ("hanging_drawers", "drawers") else 0
        if kind == "drawers" and not n_dr:
            n_dr = max(1, int((zt - zb) // (c["drawer_height_mm"] + 20)))
        top_drawers = sec.get("drawers_top", False)  # e.g. bedside table: drawer on top, open shelf below
        dh = c["drawer_height_mm"] if kind != "drawers" or top_drawers else (zt - zb) / n_dr
        if top_drawers:
            level = zt - n_dr * dh
            add(P.board(f"S{i + 1} divider", (w, Dc - bt, t), (x, y0, level - t), cm, 2, ("x",)))
            horizontals += 1
        for k in range(n_dr):
            kids.extend(_drawer(f"S{i + 1} drawer {k + 1}", x, w, level, dh, y0, Dc - bt, std, lod, cm, fm, metal,
                                external_drawers, handle_style, spans[-1]))
            level += dh
        if n_dr and kind == "hanging_drawers":
            add(P.board(f"S{i + 1} shelf over drawers", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], level), cm, 2, ("x",)))
            horizontals += 1
            level += t
        if kind in ("hanging", "hanging_drawers"):
            top_shelf = zt - sec.get("top_shelf_gap", 350)
            add(P.board(f"S{i + 1} top shelf", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], top_shelf), cm, 2, ("x",)))
            horizontals += 1
            rz = top_shelf - c["hanging_rod_from_top_mm"]
            rod = g.frustum((x + 2, y0 + Dc / 2, rz), (x + w - 2, y0 + Dc / 2, rz), c["hanging_rod_mm"] / 2, c["hanging_rod_mm"] / 2,
                            P.ROUND_SEG[lod])
            add(P.node(f"S{i + 1} hanging rod", [(rod, True)], role="hanging rod", material=resolve(spec, "rod", "chrome"),
                       bom=[P.hardware(f"Hanging rod {round(w)} mm", 1), P.hardware("Rod support (pair)", 1)]))
        if kind == "shelves":
            n_sh = sec.get("shelves") or max(1, int((zt - level) // 380))
            step = (zt - level) / (n_sh + 1)
            for k in range(n_sh):
                add(P.board(f"S{i + 1} shelf {k + 1}", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], level + step * (k + 1)),
                            cm, 2, ("x",)))
                horizontals += 1
        x = x_end + t

    if shutters:
        rule = c["hinge_rule"]
        sh_h = H - pz - gap
        for i, (sx0, sx1) in enumerate(spans):
            if sections[i]["type"] == "open":
                continue
            span = sx1 - sx0
            n = max(1, math.ceil(span / c["shutter_max_width_mm"]))
            lw = span / n
            for k in range(n):
                lx = sx0 + k * lw + gap / 2
                leaf = P.board(f"S{i + 1} shutter {k + 1}", (lw - gap, st, sh_h), (lx, 0, pz + gap / 2), fm, 1, ("x", "x", "z", "z"))
                hinge_left = (k % 2 == 0) if n > 1 else True
                leaf["bom"].append(P.hardware("Concealed hinge 35 mm, soft-close", _hinges(sh_h, rule)))
                kids.append(leaf)
                if handle_style != "none":
                    hl = handle_len or (min(600, sh_h * 0.3) if sh_h > 1200 else 160)
                    hx = lx + (lw - gap) - 45 if hinge_left else lx + 45
                    hz = pz + min(1050 - hl / 2, sh_h - hl - 80) if sh_h > 1200 else pz + sh_h - hl - 60
                    kids.append(P.handle(handle_style, hl, lod, metal, (hx, 0, max(pz + 40, hz))))
    joints = horizontals + max(0, len(sections) - 1)
    kids.append(P.node("Carcass fittings", role="hardware",
                       bom=[P.hardware("Cam-lock (minifix) + dowel set", joints * 4, basis="estimate",
                                       note="4 per panel joint; actual count depends on workshop method")]))
    if plinth:
        kids[-1]["bom"].append(P.hardware("Adjustable cabinet leg", 4 if W <= 1200 else 6, basis="estimate"))
    spec.assume("Carcass joinery: cam-lock fittings and dowels, back panel in a 8 mm groove (typical; confirm)")
    return P.node(name, children=kids, at=(0, 0, z0), role="cabinet")


def _drawer(name, x, w, z, dh, y0, depth, std, lod, cm, fm, metal, external, handle_style, span):
    """Drawer = front panel + box (2 sides, back, bottom) + runner pair. External fronts overlay the carcass."""
    b, c = std["boards"], std["casework"]
    ds, dbt = b["drawer_side_mm"], b["drawer_bottom_mm"]
    clr = c["drawer_clearance_mm"]  # runner space each side
    gap = c["shutter_gap_mm"]
    box_h = max(60, dh - 50)
    box_d = max(250, depth - 40)
    bw = w - 2 * clr
    by = y0 + (5 if external else 25)
    out = []
    if external:
        fx0, fx1 = span
        out.append(P.board(f"{name} front", (fx1 - fx0 - gap, b["shutter_mm"], dh - gap), (fx0 + gap / 2, 0, z + gap / 2), fm, 1,
                           ("x", "x", "z", "z")))
        if handle_style != "none":
            hl = min(320, (fx1 - fx0) * 0.4)
            out.append(P.handle(handle_style, hl, lod, metal, ((fx0 + fx1) / 2 - hl / 2, 0, z + dh / 2), vertical=False))
    else:
        out.append(P.board(f"{name} front", (bw, ds, box_h), (x + clr, by - ds, z + 20), cm, 1, ("x", "x", "z", "z")))
    if lod >= 2:  # the box is hidden at space-planning detail
        out.append(P.board(f"{name} side L", (ds, box_d, box_h), (x + clr, by, z + 20), cm, 0, (), ("y",)))
        out.append(P.board(f"{name} side R", (ds, box_d, box_h), (x + clr + bw - ds, by, z + 20), cm, 0, (), ("y",)))
        out.append(P.board(f"{name} back", (bw - 2 * ds, ds, box_h - dbt), (x + clr + ds, by + box_d - ds, z + 20 + dbt), cm, 1, (), ("x",)))
        out.append(P.board(f"{name} bottom", (bw - 2 * ds, box_d - ds, dbt), (x + clr + ds, by, z + 20), cm, 2))
    out[-1]["bom"].append(P.hardware(f"Telescopic runner pair {int(box_d // 50 * 50)} mm, soft-close", 1))
    return out


def dresser(spec, std, lod):
    W = spec.number("width", design=1200, lo=450, hi=3000)
    H = spec.number("height", "dresser.height_mm", lo=400, hi=1400)
    D = spec.number("depth", "dresser.depth_mm", lo=300, hi=700)
    cols = int(spec.number("columns", design=2 if W >= 900 else 1, lo=1, hi=4))
    rows = int(spec.number("drawers_per_column", design=3, lo=1, hi=8))
    handle = spec.choice("handle_style", P.HANDLE_STYLES, design="bar")
    cab = cabinet(spec, std, lod, W, H, D, sections=[{"type": "drawers", "drawers": rows}] * cols, shutters=False,
                  external_drawers=True, handle_style=handle, name="Dresser")
    return P.node(f"Dresser {round(W)} mm", children=[cab], role="dresser"), (W, D)


def bedside(spec, std, lod):
    s = std["bedside"]
    W = spec.number("width", "bedside.width_mm", lo=300, hi=900)
    D = spec.number("depth", "bedside.depth_mm", lo=250, hi=700)
    H = spec.number("height", "bedside.height_mm", lo=300, hi=900)
    handle = spec.choice("handle_style", P.HANDLE_STYLES, design="knob")
    cab = cabinet(spec, std, lod, W, H, D, sections=[{"type": "drawers", "drawers": 1, "drawers_top": True}], shutters=False,
                  external_drawers=True, handle_style=handle, name="Bedside table")
    return P.node("Bedside table", children=[cab], role="bedside table"), (W, D)


def tv_unit(spec, std, lod):
    W = spec.number("width", design=1800, lo=900, hi=4000)
    H = spec.number("height", "tv_unit.height_mm", lo=250, hi=900)
    D = spec.number("depth", "tv_unit.depth_mm", lo=250, hi=600)
    floating = spec.get("floating", design=True)
    z0 = spec.number("mount_height", design=300, lo=0, hi=1200) if floating else 0.0
    handle = spec.choice("handle_style", P.HANDLE_STYLES, design="profile")
    secs = [{"type": "drawers", "drawers": 2}, {"type": "open"}, {"type": "drawers", "drawers": 2}]
    cab = cabinet(spec, std, lod, W, H, D, sections=secs, shutters=False, external_drawers=True, plinth=not floating,
                  handle_style=handle, name="TV unit", z0=z0)
    if floating:
        cab["children"].append(P.node("Wall cleat", role="hardware",
                                      bom=[P.hardware("French cleat / concealed wall bracket set", 1, basis="estimate",
                                                      note="fixing depends on wall construction; confirm")]))
        spec.assume("Floating unit hung on a French cleat into a masonry wall (confirm wall type)")
    return P.node(f"TV unit {round(W)} mm", children=[cab], role="tv unit"), (W, D)


def kitchen_base(spec, std, lod):
    k = std["kitchen"]
    W = spec.number("width", design=600, lo=150, hi=1200)
    counter = spec.number("counter_thickness", "kitchen.counter_mm", lo=10, hi=60)
    total = spec.number("counter_height", "kitchen.counter_height_mm", lo=700, hi=1000)
    D = spec.number("depth", "kitchen.base_depth_mm", lo=300, hi=750)
    drawers = int(spec.number("drawers", design=0, lo=0, hi=6))
    std = {**std, "casework": {**std["casework"], "plinth_mm": k["toe_kick_mm"]}}
    sec = {"type": "drawers", "drawers": drawers} if drawers else {"type": "shelves", "shelves": 1}
    cab = cabinet(spec, std, lod, W, total - counter, D, sections=[sec], shutters=not drawers, external_drawers=bool(drawers),
                  handle_style=spec.choice("handle_style", P.HANDLE_STYLES, design="profile"), name="Base cabinet")
    stone = resolve(spec, "counter", "quartz_white")
    ov = k["counter_overhang_mm"]
    slab = g.box(0, -ov, 0, W, D, counter)
    cab["children"].append(P.node("Countertop", [(slab, False)], at=(0, 0, total - counter), role="countertop", material=stone,
                                  bom=[{"type": "item", "item": f"Countertop {round(W)} x {round(D + ov)} x {round(counter)} mm", "qty": 1,
                                        "basis": "fabrication", "note": k["counter_material"]}]))
    return P.node(f"Kitchen base cabinet {round(W)} mm", children=[cab], role="kitchen base"), (W, D)


def kitchen_wall(spec, std, lod):
    k = std["kitchen"]
    W = spec.number("width", design=600, lo=150, hi=1200)
    H = spec.number("height", "kitchen.wall_height_mm", lo=300, hi=1200)
    D = spec.number("depth", "kitchen.wall_depth_mm", lo=200, hi=500)
    z0 = spec.number("mount_height", "kitchen.wall_mount_height_mm", lo=1000, hi=2400)
    cab = cabinet(spec, std, lod, W, H, D, sections=[{"type": "shelves", "shelves": 1}], plinth=False,
                  handle_style=spec.choice("handle_style", P.HANDLE_STYLES, design="profile"), name="Wall cabinet", z0=z0)
    cab["children"].append(P.node("Wall hangers", role="hardware", bom=[P.hardware("Concealed cabinet hanger pair", 1)]))
    return P.node(f"Kitchen wall cabinet {round(W)} mm", children=[cab], role="kitchen wall"), (W, D)


def wardrobe(spec, std, lod):
    W = spec.number("width", design=1800, lo=450, hi=6000)
    H = spec.number("height", "wardrobe.height_mm", lo=600, hi=3600)
    D = spec.number("depth", "wardrobe.depth_mm", lo=300, hi=900)
    n = max(1, round(W / 900))
    default = [{"type": "hanging_drawers", "drawers": 2} if i % 2 == 0 else {"type": "shelves"} for i in range(n)]
    sections = spec.get("sections", design=default)
    handle = spec.choice("handle_style", P.HANDLE_STYLES, design="bar")
    cab = cabinet(spec, std, lod, W, H, D, sections=sections, handle_style=handle, name="Wardrobe")
    return P.node(f"Wardrobe {round(W)} mm", children=[cab], role="wardrobe"), (W, D)
