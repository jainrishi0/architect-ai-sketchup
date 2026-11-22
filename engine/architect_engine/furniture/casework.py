"""Panel-built casework: one cabinet engine for wardrobes, dressers, bedside tables, TV units and kitchen
modules. Every panel is a real board (thickness, cut size, edge banding) so cutting lists are exact.
Coordinates: front at y = 0 (shutters / drawer fronts in 0..t_sh), carcass behind, back panel at y = D."""

import math

from . import boards as BD
from . import geom as g
from . import hardware as HWD
from . import parts as P
from .finishes import FINISHES, resolve

SECTION_TYPES = ("hanging", "hanging_drawers", "shelves", "drawers", "open")
DOOR_STYLES = ("overlay", "inset", "shaker", "glass", "sliding")  # W2: overlay = the flush slab (default)


def _door_style(spec, shutters, external_drawers):
    """The door style of a cabinet. Only a style the owner asked for is recorded on the spec (overlay specs stay as they were);
    fronts that are drawers, or no fronts, are always overlay."""
    if not shutters or external_drawers or spec.user.get("door_style") is None:  # (library pieces keep their own door_style values)
        return "overlay"
    return spec.choice("door_style", DOOR_STYLES)


def _front_offset(std, ds):
    """Depth in front of the carcass taken by the doors: one shutter thickness (overlay, shaker, glass), none for an inset door
    (it sits in the opening), two leaf layers for a sliding door."""
    st = std["boards"]["shutter_mm"]
    return {"inset": 0.0, "sliding": 2 * st + std["casework"]["door_styles"]["slide_layer_gap_mm"]}.get(ds, st)


def _hinges(height, rule):
    return next(n for limit, n in rule if height <= limit)


def _bbox(n):
    vs = [v for m in n["meshes"] for v in m["v"]]
    if not vs:
        return None
    return ([min(v[i] for v in vs) + n["at"][i] for i in range(3)], [max(v[i] for v in vs) + n["at"][i] for i in range(3)])


def _hinge_spots(kids, face, left, y0, z0, h, count):
    """z of each hinge plate (12 x 50 x 45 mm) on the panel face behind the hinge edge, evenly spaced 80 mm from the
    shutter ends, nudged up to 200 mm to stay clear of shelves, drawers and runners; a hinge with no clear spot is skipped."""
    x0 = face if left else face - 12
    lo, hi = z0 + 80, z0 + h - 80 - 45
    boxes = [b for b in (_bbox(n) for n in kids) if b]

    def clear(z):
        return all(not (min(x0 + 12, q[1][0]) - max(x0, q[0][0]) > 0.5 and min(y0 + 50, q[1][1]) - max(y0, q[0][1]) > 0.5
                        and min(z + 45, q[1][2]) - max(z, q[0][2]) > 0.5) for q in boxes)

    out = []
    for j in range(count):
        want = lo + (hi - lo) * j / (count - 1) if count > 1 else (lo + hi) / 2
        z = next((z for d in range(0, 201, 25) for z in (want + d, want - d) if lo <= z <= hi and clear(z)), None)
        if z is not None and all(abs(z - o) >= 60 for o in out):
            out.append(z)
    return out


def _cup_hinge(name, edge_x, hinge_left, z, st, lod, material):
    """A real 35 mm cup, 13 mm deep, bored into the back of the shutter at the hinge edge (a child of the shutter's mover: it turns
    with the door). z: the mounting plate's bottom (45 mm tall), the cup is centred on it. Node origin = cup centre; its record
    carries the bore for the manufacturing data (standards/hardware.json: cup size and distance from the door edge)."""
    c = HWD.HW["hinges"]["cup"]
    cx = edge_x + c["cup_edge_mm"] * (1 if hinge_left else -1)
    r, dep = c["cup_d_mm"] / 2, c["cup_depth_mm"]
    cup = g.frustum((0, -dep, 0), (0, 0, 0), r, r, P.ROUND_SEG[lod])
    return P.node(name, [(cup, False)], at=(cx, st, z + c["plate"]["h_mm"] / 2), role="hinge", material=material, k=P.key("cup", r, dep, lod),
                  hw={"type": "cup_hinge", "d": float(c["cup_d_mm"]), "depth": float(dep)})


def _backs(add, spec, b, W, H, D, t, bt, pz, inner, fixed):
    """Back panel in sheet-sized pieces. Joints land on a partition (vertical) or a fixed shelf (horizontal), where the
    two pieces share the panel edge they are screwed to; pieces are as large as one sheet allows."""
    sheet = [v - 2 * b.get("trim_mm", 0) for v in b["sheet_mm"]]  # usable size: the nesting keeps the trim at the sheet edges clear
    mat = {**FINISHES["ply_raw"], "bom": b["back_material"]}
    h = H - pz

    def fits(w, hh):
        return max(w, hh) <= max(sheet) and min(w, hh) <= min(sheet)

    # vertical joints at partition centres, merging sections while the piece still fits a sheet
    cuts = [t] + [inner[i][1] + t / 2 for i in range(len(inner) - 1)] + [W - t]
    groups, start = [], 0
    for j in range(1, len(cuts)):
        if j < len(cuts) - 1 and fits(cuts[j + 1] - cuts[start], h):
            continue
        groups.append((start, j))
        start = j
    pieces = []
    for s, e in groups:
        x0, x1 = cuts[s], cuts[e]
        if fits(x1 - x0, h):
            pieces.append((x0, x1, pz, H))
            continue
        # one section too large: horizontal joints on fixed shelves that span it (only a single-section group can do this)
        zs = sorted(z for z in (fixed[s] if e - s == 1 else []))
        levels, z_from = [], pz
        for k, z in enumerate(zs):
            nxt = zs[k + 1] if k + 1 < len(zs) else H
            if not fits(x1 - x0, nxt - z_from):
                levels.append(z)
                z_from = z
        bands = list(zip([pz] + levels, levels + [H]))
        if all(fits(x1 - x0, z1 - z0) for z0, z1 in bands):
            pieces += [(x0, x1, z0, z1) for z0, z1 in bands]
        else:  # no panel to join on: equal strips; the joint support is an assumption
            n = math.ceil((x1 - x0) / min(sheet))
            pieces += [(x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n, pz, H) for k in range(n)]
            spec.assume("Back panel joint without a partition or fixed shelf behind it: needs a back rail (not modelled; confirm)")
    many = len(pieces) > 1
    for k, (x0, x1, z0, z1) in enumerate(pieces):
        add(P.board("Back" if not many else f"Back {k + 1} of {len(pieces)}", (x1 - x0, bt, z1 - z0), (x0, D - bt, z0), mat, 1,
                    note="in rebate / groove" if not many else "in rebate / groove; joints screwed to the partition or shelf edge behind",
                    kind="back", grain="-"))


def cabinet(spec, std, lod, W, H, D, *, sections, shutters=True, external_drawers=False, plinth=True,
            handle_style="bar", handle_len=None, carcass_mat=None, front_mat=None, name="Cabinet", z0=0.0, wet=False):
    b, c = BD.select(spec, std, wet), std["casework"]  # AI8: the board for each role, checked against its stock sizes
    t, bt, st = b["carcass_mm"], b["back_mm"], b["shutter_mm"]
    gap = c["shutter_gap_mm"]
    carcass = carcass_mat or resolve(spec, "carcass", "laminate_white")
    front = front_mat or resolve(spec, "shutter", "laminate_oak")
    metal = resolve(spec, "hardware", "brass")
    has_front = shutters or external_drawers
    ds = _door_style(spec, shutters, external_drawers)
    dsc = c["door_styles"]
    y0 = st if has_front else 0  # carcass starts behind the fronts
    if ds != "overlay":
        y0 = _front_offset({"boards": {"shutter_mm": st}, "casework": c}, ds)
    Dc = D - y0
    pz = c["plinth_mm"] if plinth else 0
    kids, boards = [], []
    # finish shown in SketchUp + what the schedule calls the board (sheet material and its finish)
    cm = {**carcass, "bom": f"{b['carcass_material']} - finish {carcass['name'][3:]}"}
    fm = {**front, "bom": f"{b['shutter_material']} - finish {front['name'][3:]}"}

    def add(n):
        kids.append(n)
        return n

    add(P.board("Side - left", (t, Dc, H), (0, y0, 0), cm, 0, ("z",), kind="side"))
    add(P.board("Side - right", (t, Dc, H), (W - t, y0, 0), cm, 0, ("z",), kind="side"))
    add(P.board("Bottom", (W - 2 * t, Dc - bt, t), (t, y0, pz), cm, 2, ("x",), ("x",), kind="bottom"))
    add(P.board("Top", (W - 2 * t, Dc - bt, t), (t, y0, H - t), cm, 2, ("x",), ("x",), kind="top"))
    if plinth:
        add(P.board("Plinth", (W - 2 * t, t, pz), (t, y0 + c["plinth_setback_mm"], 0), cm, 1, ("x",), kind="plinth"))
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
    inner = []  # inside x-span of each section (faces of sides / partitions)
    fixed = []  # per section: z of full-width horizontal boards that meet the back (possible back-panel joints)
    for i, (sec, w) in enumerate(zip(sections, widths)):
        kind = sec["type"]
        if kind not in SECTION_TYPES:
            raise ValueError(f"section type must be one of {SECTION_TYPES}")
        x_end = x + w
        inner.append((x, x_end))
        fixed.append([])
        spans.append((0 if i == 0 else x - t / 2, W if i == len(sections) - 1 else x_end + t / 2))
        if i < len(sections) - 1:
            add(P.board(f"Partition {i + 1}", (t, Dc - bt, zt - zb), (x_end, y0, zb), cm, 0, ("z",), kind="partition"))
        level = zb
        n_dr = sec.get("drawers", 0) if kind in ("hanging_drawers", "drawers") else 0
        if kind == "drawers" and not n_dr:
            n_dr = max(1, int((zt - zb) // (c["drawer_height_mm"] + 20)))
        top_drawers = sec.get("drawers_top", False)  # e.g. bedside table: drawer on top, open shelf below
        dh = c["drawer_height_mm"] if kind != "drawers" or top_drawers else (zt - zb) / n_dr
        if top_drawers:
            level = zt - n_dr * dh
            add(P.board(f"S{i + 1} divider", (w, Dc - bt, t), (x, y0, level - t), cm, 2, ("x",), kind="shelf_fixed"))
            fixed[-1].append(level - t / 2)
            horizontals += 1
        for k in range(n_dr):
            kids.extend(_drawer(f"S{i + 1} drawer {k + 1}", x, w, level, dh, y0, Dc - bt, std, lod, cm, fm, metal,
                                external_drawers, handle_style, spans[-1]))
            level += dh
        if n_dr and kind == "hanging_drawers":
            add(P.board(f"S{i + 1} shelf over drawers", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], level), cm, 2, ("x",), kind="shelf_fixed"))
            fixed[-1].append(level + t / 2)
            horizontals += 1
            level += t
        if kind in ("hanging", "hanging_drawers"):
            top_shelf = zt - sec.get("top_shelf_gap", 350)
            add(P.board(f"S{i + 1} top shelf", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], top_shelf), cm, 2, ("x",), kind="shelf_fixed"))
            fixed[-1].append(top_shelf + t / 2)
            horizontals += 1
            rz = top_shelf - c["hanging_rod_from_top_mm"]
            # rod between two round end supports (flanges) screwed to the side / partition faces
            fl, seg, rr = 8, P.ROUND_SEG[lod], c["hanging_rod_mm"] / 2
            ry = y0 + Dc / 2
            rod = g.frustum((x + fl, ry, rz), (x + w - fl, ry, rz), rr, rr, seg)
            ends = [g.frustum((x0, ry, rz), (x0 + fl, ry, rz), rr + 12, rr + 12, seg) for x0 in (x, x + w - fl)]
            add(P.node(f"S{i + 1} hanging rod", [(rod, True)] + [(e, True) for e in ends], role="hanging rod",
                       material=resolve(spec, "rod", "chrome"),
                       bom=[P.hardware(f"Hanging rod {round(w - 2 * fl)} mm", 1, modelled=True),
                            P.hardware("Rod support (pair)", 1, modelled=True)]))
        if kind == "shelves":
            n_sh = sec.get("shelves") or max(1, int((zt - level) // 380))
            step = (zt - level) / (n_sh + 1)
            adj = bool(sec.get("adjustable"))
            for k in range(n_sh):
                if adj:  # AI8: on four support pins, 1 mm clear of each side so it lifts out; no fixing, no back joint
                    sh = P.board(f"S{i + 1} adjustable shelf {k + 1}", (w - 2, shelf_d, t), (x + 1, y0 + c["shelf_front_setback_mm"], level + step * (k + 1)),
                                 cm, 2, ("x",), role="adjustable shelf", kind="shelf_adj")
                    sh["bom"].append(P.hardware("Shelf support pin (32 mm system)", 4, note="not modelled"))
                    add(sh)
                    continue
                add(P.board(f"S{i + 1} shelf {k + 1}", (w, shelf_d, t), (x, y0 + c["shelf_front_setback_mm"], level + step * (k + 1)),
                            cm, 2, ("x",), kind="shelf_fixed"))
                fixed[-1].append(level + step * (k + 1) + t / 2)
                horizontals += 1
        x = x_end + t

    _backs(add, spec, b, W, H, D, t, bt, pz, inner, fixed)

    if shutters and ds == "sliding":
        _sliding(kids, spec, c, dsc, spans, sections, fm, metal, handle_style, handle_len, lod, H, pz, st, y0, gap)
    elif shutters:
        rule = c["hinge_rule"]
        sh_h = H - pz - gap
        for i, (sx0, sx1) in enumerate(spans):
            if sections[i]["type"] == "open":
                continue
            span = sx1 - sx0
            if ds == "inset":  # the leaves stand in the opening between the sides / partitions, a reveal all round
                rv = dsc["inset_reveal_mm"]
                ox0, ox1 = inner[i]
                n = int(sections[i].get("shutters") or max(1, math.ceil((ox1 - ox0) / c["shutter_max_width_mm"])))
            else:
                n = int(sections[i].get("shutters") or max(1, math.ceil(span / c["shutter_max_width_mm"])))  # AI8: as briefed
            lw = span / n
            for k in range(n):
                lx = sx0 + k * lw + gap / 2
                if ds == "inset":
                    leaf_w = (ox1 - ox0 - (n + 1) * rv) / n
                    leaf_x, leaf_z, leaf_h = ox0 + rv + k * (leaf_w + rv), zb + rv, (zt - zb) - 2 * rv
                    edge_r = leaf_x + leaf_w
                else:
                    leaf_x, leaf_w, leaf_z, leaf_h = lx, lw - gap, pz + gap / 2, sh_h
                    edge_r = lx + lw - gap
                hinge_left = (k % 2 == 0) if n > 1 else True
                if ds in ("overlay", "inset"):
                    parts = [P.board(f"S{i + 1} shutter {k + 1}", (leaf_w, st, leaf_h), (leaf_x, 0, leaf_z), fm, 1, ("x", "x", "z", "z"), kind="shutter")]
                    carrier = parts[0]
                else:
                    parts, carrier = _frame_leaf(ds, f"S{i + 1} shutter {k + 1}", (leaf_x, leaf_z, leaf_w, leaf_h), st, fm, dsc, hinge_left)
                count = _hinges(leaf_h, rule)
                # hinge on the side / partition face behind the hinge edge; none exists behind a middle leaf
                face = inner[i][0] if hinge_left and k == 0 else inner[i][1] if not hinge_left and k == n - 1 else None
                done_n, cups = 0, []
                if face is not None and lod >= 2:
                    py = y0 + (st if ds == "inset" else 0)  # an inset leaf fills the front of the opening: the plate sits behind it
                    zs = _hinge_spots(kids, face, hinge_left, py, leaf_z, leaf_h, count)
                    if zs:
                        hx = face if hinge_left else face - 12
                        kids.append(P.node(f"S{i + 1} shutter {k + 1} hinges", [(g.box(0, 0, z, 12, 50, z + 45), False) for z in zs],
                                           at=(hx, py, 0), role="hardware", material=FINISHES["chrome"],
                                           k=P.key("hinges", [round(z, 2) for z in zs])))
                        done_n = len(zs)
                        cups = [_cup_hinge(f"Cup hinge 35 mm - S{i + 1} leaf {k + 1}.{j + 1}", leaf_x if hinge_left else edge_r, hinge_left, z, st, lod, metal)
                                for j, z in enumerate(zs)]
                if done_n:
                    carrier["bom"].append(P.hardware("Concealed hinge 35 mm, soft-close", done_n, modelled=True))
                if count - done_n:
                    carrier["bom"].append(P.hardware("Concealed hinge 35 mm, soft-close", count - done_n,
                                                     note="not modelled" + ("" if face is not None else "; no carcass panel behind this hinge edge (confirm)")))
                moving = [*parts, *cups]
                if ds == "glass":
                    moving += _glass_clips(f"S{i + 1} shutter {k + 1}", (leaf_x, leaf_z, leaf_w, leaf_h), st, dsc)
                if handle_style != "none":
                    hl = handle_len or (min(600, leaf_h * 0.3) if leaf_h > 1200 else 160)
                    hx = leaf_x + leaf_w - 45 if hinge_left else leaf_x + 45
                    hz = pz + min(1050 - hl / 2, leaf_h - hl - 80) if leaf_h > 1200 else pz + leaf_h - hl - 60
                    moving.append(P.handle(handle_style, hl, lod, metal, (hx, 0, max(pz + 40, hz))))
                # Q6: the shutter and its handle turn together on the hinge edge, outwards, to 95 degrees
                ax = leaf_x if hinge_left else edge_r
                az = (pz, pz + sh_h) if ds == "overlay" else (leaf_z, leaf_z + leaf_h)
                mover = P.node(f"S{i + 1} shutter {k + 1} (opening)", children=moving, role="shutter")
                mover["motion"] = {"type": "hinge", "axis": [[ax, 0, az[0]], [ax, 0, az[1]]], "min": 0, "max": -95 if hinge_left else 95, "unit": "deg"}
                kids.append(mover)
    # cam-locks and dowels are counted once, from the joints in the finished tree (joinery.joints; catalog.generate adds them)
    kids.append(P.node("Carcass fittings", role="hardware"))
    if plinth:
        kids[-1]["bom"].append(P.hardware("Adjustable cabinet leg", 4 if W <= 1200 else 6, basis="estimate", note="not modelled; the plinth is modelled"))
    spec.assume("Carcass joinery: cam-lock fittings and dowels, back panel in a 8 mm groove (typical; confirm)")
    return P.node(name, children=kids, at=(0, 0, z0), role="cabinet")


def _frame_leaf(ds, name, box, st, fm, dsc, hinge_left):
    """A framed door leaf as real boards: 2 stiles (full height), 2 rails between them and the infill. shaker: a recessed 6 mm
    panel; glass: a toughened pane. The infill runs groove_depth into the frame all round (the groove or rebate it sits in), so
    stiles + rails + the visible opening add up to the leaf. Returns (parts, the stile that carries the hinge cups)."""
    x, z, w, h = box
    shaker = ds == "shaker"
    S = dsc["frame_w_mm"] if shaker else dsc["glass_frame_w_mm"]
    gd = dsc["groove_depth_mm"]
    sl = P.board(f"{name} stile L", (S, st, h), (x, 0, z), fm, 1, ("x", "x", "z", "z"), kind="shutter_stile")
    sr = P.board(f"{name} stile R", (S, st, h), (x + w - S, 0, z), fm, 1, ("x", "x", "z", "z"), kind="shutter_stile")
    rb = P.board(f"{name} rail bottom", (w - 2 * S, st, S), (x + S, 0, z), fm, 1, ("x", "x"), kind="shutter_rail")
    rt = P.board(f"{name} rail top", (w - 2 * S, st, S), (x + S, 0, z + h - S), fm, 1, ("x", "x"), kind="shutter_rail")
    ow, oh = w - 2 * S, h - 2 * S  # the visible opening
    if shaker:
        pt = dsc["panel_t_mm"]
        fill = P.board(f"{name} panel", (ow + 2 * gd, pt, oh + 2 * gd), (x + S - gd, dsc["panel_recess_mm"], z + S - gd), fm, 1, kind="shutter_panel")
    else:
        gt = dsc["glass_t_mm"]
        fill = P.board(f"{name} glass", (ow + 2 * gd, gt, oh + 2 * gd), (x + S - gd, dsc["glass_recess_mm"], z + S - gd),
                       {**FINISHES["clear_glass"], "bom": f"Toughened glass {gt:g} mm, clear"}, 1, kind="glass", grain="-")
    return [sl, sr, rb, rt, fill], (sl if hinge_left else sr)


def _glass_clips(name, box, st, dsc):
    """Four retaining clips behind the pane, one in each corner of the opening (real small blocks, hardware.json glass clip)."""
    x, z, w, h = box
    S, c, y = dsc["glass_frame_w_mm"], dsc["glass_clip_mm"], dsc["glass_recess_mm"] + dsc["glass_t_mm"]
    out = []
    for j, (cx, cz) in enumerate([(x + S, z + S), (x + w - S - c, z + S), (x + S, z + h - S - c), (x + w - S - c, z + h - S - c)]):
        out.append(P.node(f"{name} glass clip {j + 1}", [(g.box(0, 0, 0, c, 7, c), False)], at=(cx, y, cz), role="hardware",
                          material=FINISHES["chrome"], k=P.key("glass_clip", c), hw={"type": "glass_clip"},
                          bom=[P.hardware(HWD.HW["glass"]["clip"]["item"], 1, modelled=True)]))
    return out


def _sliding(kids, spec, c, dsc, spans, sections, fm, metal, handle_style, handle_len, lod, H, pz, st, fz, gap):
    """Sliding doors on offset tracks: 2 or more slab leaves in alternate layers (front, rear), overlapping 30 mm, in surface track
    sets (top + bottom) in front of the carcass. No hinges: each leaf slides toward the middle; fz = depth of the two leaf layers."""
    ov, lg = dsc["slide_overlap_mm"], dsc["slide_layer_gap_mm"]
    tb, tt = dsc["bottom_track_h_mm"], dsc["top_track_h_mm"]
    leaf_z, leaf_h = pz + tb, H - pz - tb - tt
    tr = HWD.HW["sliding"]
    for i, (sx0, sx1) in enumerate(spans):
        if sections[i]["type"] == "open":
            continue
        xa, xb = sx0 + gap / 2, sx1 - gap / 2
        n = max(2, int(sections[i].get("shutters") or math.ceil((xb - xa + ov) / dsc["slide_max_leaf_mm"])))
        lw = (xb - xa + (n - 1) * ov) / n  # n leaves, each overlapping the next by ov, cover exactly xa..xb
        for k in range(n):
            lx, ly = xa + k * (lw - ov), (k % 2) * (st + lg)
            leaf = P.board(f"S{i + 1} sliding leaf {k + 1}", (lw, st, leaf_h), (lx, ly, leaf_z), fm, 1, ("x", "x", "z", "z"), kind="shutter")
            moving = [leaf]
            if handle_style != "none":
                hl = handle_len or (min(600, leaf_h * 0.3) if leaf_h > 1200 else 160)
                hx = lx + lw - 45 if k % 2 == 0 else lx + 45
                hz = pz + min(1050 - hl / 2, leaf_h - hl - 80) if leaf_h > 1200 else pz + leaf_h - hl - 60
                moving.append(P.handle(handle_style, hl, lod, metal, (hx, ly, max(pz + 40, hz))))
            mover = P.node(f"S{i + 1} sliding leaf {k + 1} (opening)", children=moving, role="shutter")
            mover["motion"] = {"type": "slide", "dir": [1 if k < n / 2 else -1, 0, 0], "min": 0, "max": round(lw - ov, 1), "unit": "mm"}
            kids.append(mover)
        span = sx1 - sx0
        top, bot = g.box(0, 0, H - tt, span, fz, H), g.box(0, 0, pz, span, fz, pz + tb)
        kids.append(P.node(f"S{i + 1} sliding track set", [(top, False), (bot, False)], at=(sx0, 0, 0), role="hardware", material=FINISHES["chrome"],
                           k=P.key("track", round(span, 2), fz, H - pz, tt, tb), hw={"type": "track", "length_mm": round(span, 1), "leaves": n},
                           bom=[P.hardware(f"{tr['track']['item'].replace(' (per metre)', '')} {round(span)} mm", 1, modelled=True),
                                P.hardware(tr["roller"]["item"], n, note="not modelled")]))
    spec.assume("Sliding doors run in surface-mounted top and bottom track sets fixed to the carcass front edges (assumed; confirm the system)")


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
                           ("x", "x", "z", "z"), kind="drawer_front"))
        if handle_style != "none":
            hl = min(320, (fx1 - fx0) * 0.4)
            out.append(P.handle(handle_style, hl, lod, metal, ((fx0 + fx1) / 2 - hl / 2, 0, z + dh / 2), vertical=False))
    else:
        out.append(P.board(f"{name} front", (bw, ds, box_h), (x + clr, by - ds, z + 20), cm, 1, ("x", "x", "z", "z"), kind="drawer_box_front"))
    if lod >= 2:  # the box is hidden at space-planning detail
        out.append(P.board(f"{name} side L", (ds, box_d, box_h), (x + clr, by, z + 20), cm, 0, (), ("y",), kind="drawer_side"))
        out.append(P.board(f"{name} side R", (ds, box_d, box_h), (x + clr + bw - ds, by, z + 20), cm, 0, (), ("y",), kind="drawer_side"))
        out.append(P.board(f"{name} back", (bw - 2 * ds, ds, box_h - dbt), (x + clr + ds, by + box_d - ds, z + 20 + dbt), cm, 1, (), ("x",), kind="drawer_back"))
        out.append(P.board(f"{name} bottom", (bw - 2 * ds, box_d - ds, dbt), (x + clr + ds, by, z + 20), cm, 2, kind="drawer_bottom", grain="-"))
        # runner pair (modelled): fills the clearance between drawer side and carcass panel on each side
        rh, rz = 35, z + 20 + max(0, (box_h - 35) / 2)
        runners = [g.box(x0, 0, 0, x0 + clr, box_d, rh) for x0 in (0, w - clr)]
        out.append(P.node(f"{name} runners", [(m, False) for m in runners], at=(x, by, rz), role="hardware", material=FINISHES["chrome"],
                          k=P.key("runners", w, clr, box_d, rh),
                          hw={"type": "runner", "boxes": [[x0, 0.0, 0.0, x0 + clr, box_d, rh] for x0 in (0, w - clr)]},
                          bom=[P.hardware(f"Telescopic runner pair {int(box_d // 50 * 50)} mm, soft-close", 1, modelled=True)]))
    else:
        out[-1]["bom"].append(P.hardware(f"Telescopic runner pair {int(box_d // 50 * 50)} mm, soft-close", 1, note="not modelled at LOD 1"))
    # Q6: front, handle and box slide out together (full-extension runners); the runner pair stays on the carcass
    static = [n for n in out if n["name"].endswith(" runners")]
    mover = P.node(f"{name} (opening)", children=[n for n in out if n not in static], role="drawer")
    mover["motion"] = {"type": "slide", "dir": [0, -1, 0], "min": 0, "max": round(box_d - 50, 1), "unit": "mm"}
    return [mover] + static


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
                                                      note="not modelled; fixing depends on wall construction; confirm")]))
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
    cab = cabinet(spec, std, lod, W, total - counter, D, sections=[sec], shutters=not drawers, external_drawers=bool(drawers), wet=True,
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
    cab["children"].append(P.node("Wall hangers", role="hardware", bom=[P.hardware("Concealed cabinet hanger pair", 1, note="not modelled")]))
    return P.node(f"Kitchen wall cabinet {round(W)} mm", children=[cab], role="kitchen wall"), (W, D)


def bookcase(spec, std, lod):
    """Open bookcase: carcass on a plinth, one column per ~800 mm with adjustable shelves every ~330 mm, full back."""
    W = spec.number("width", design=900, lo=300, hi=6000)  # built-in runs, like wardrobes
    H = spec.number("height", design=2000, lo=600, hi=2700)
    D = spec.number("depth", design=350, lo=200, hi=600)
    cols = int(spec.number("columns", design=max(1, round(W / 800)), lo=1, hi=6))
    doors = spec.get("lower_doors", design=H >= 1400)  # cupboard base under the open shelves
    handle = spec.choice("handle_style", P.HANDLE_STYLES, design="knob")
    carcass = resolve(spec, "carcass", "laminate_oak")
    kids, hb = [], 0.0
    if doors:
        hb = 800.0
        kids.append(cabinet(spec, std, lod, W, hb, D, sections=[{"type": "shelves", "shelves": 1}] * cols, handle_style=handle,
                            carcass_mat=carcass, name="Cupboard base"))
    hu = H - hb
    n_sh = max(1, int((hu - (0 if doors else 150)) // 330) - 1)
    # on a cupboard base the open part stands back by the shutter thickness, flush with the base carcass
    st = _front_offset(std, _door_style(spec, True, False)) if doors else 0.0
    up = cabinet(spec, std, lod, W, hu, D - st, sections=[{"type": "shelves", "shelves": n_sh}] * cols, shutters=False, plinth=not doors,
                 carcass_mat=carcass, name="Open shelves", z0=hb)
    up["at"][1] = st
    kids.append(up)
    kids.append(P.node("Shelf supports", role="hardware",
                       bom=[P.hardware("Shelf support pin", 4 * (n_sh + (1 if doors else 0)) * cols, note="not modelled; 32 mm system holes")]))
    kids.append(P.node("Wall restraint", role="hardware",
                       bom=[P.hardware("Anti-tip wall restraint", 1, basis="estimate", note="not modelled; required over 1200 mm tall")]))
    return P.node(f"Bookcase {round(W)} mm", children=kids, role="bookcase"), (W, D)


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
