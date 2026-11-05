"""Architecture: rectangular room shell (A1, detailed in D1), millimetres.

RCC frame with masonry infill, as a VISUAL representation (sizes are preset starting values, not structural design):
floor slab, 4 corner columns, a beam on each wall, infill walls between the columns cut by real openings, lintels over
openings, chajjas over windows, doors and windows as component trees.

Walls are numbered counter-clockwise around the interior: S (west to east), E (south to north), N (east to west),
W (north to south). Each wall has its own frame: x along the wall from its start corner (inner face of the column),
y = 0 outside face, y = t inside face. An opening is given by wall, offset (centre, measured along that wall from its
start), width, height and, for windows, sill height.

Wall thickness may differ per wall (`walls_mm`). With `wall_finish`, a wall is a layer stack inside its NOMINAL
(finished) thickness: outside finish layer, outside plaster, masonry core, inside plaster, inside finish layer. Paint
and wallpaper have no thickness: they are the material of the plaster's exposed face. Every layer is cut by the
same openings, and plaster runs over the lintel and the beam. Rooms without `wall_finish` are built exactly as in A1."""

from . import openings as O
from .furniture import geom as g
from .furniture.finishes import FINISHES
from .furniture.schedule import schedule
from .furniture.spec import load_standards
from .validate import box, mm, room

FLOOR_MM = 100
DEFAULTS = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}
WALLS = ("S", "E", "N", "W")
WALL_NAMES = {"S": "Wall South", "E": "Wall East", "N": "Wall North", "W": "Wall West"}
VISUAL = "visual representation; sizes are preset starting values, not structural design (engineer to size)"
# infill wall constructions: id -> (label, finish)
WALL_TYPES = {"brick": ("Brick masonry", "brick_red"), "aac": ("AAC block masonry", "aac_block"), "rcc": ("RCC wall", "rcc")}
# finish layers: id -> (label, thickness mm or 0 = face material only)
FINISH_TYPES = {"paint": ("Paint", 0), "wallpaper": ("Wallpaper", 0), "tiles": ("Wall tiles incl. adhesive", 10),
                "stone": ("Stone cladding incl. adhesive", 25), "none": ("Unfinished plaster", 0)}


def thicknesses(data, t):
    """Per-wall thickness S, E, N, W (mm); every value defaults to the room wall thickness."""
    raw = data.get("walls_mm") or {}
    if not isinstance(raw, dict) or any(k not in WALLS for k in raw):
        raise ValueError("walls_mm must map S, E, N, W to a thickness in mm")
    out = {k: mm(raw, k) if k in raw else t for k in WALLS}
    if any(not 75 <= v <= 600 for v in out.values()):
        raise ValueError("each wall thickness must be 75-600 mm")
    return out


def interior(room_data):
    """(x0, y0, W, D): the interior rectangle of a room dict (uses walls_mm when present)."""
    w, d, t = room_data["width_mm"], room_data["depth_mm"], room_data["wall_mm"]
    tw = room_data.get("walls_mm") or {k: t for k in WALLS}
    return tw["W"], tw["S"], w - tw["W"] - tw["E"], d - tw["S"] - tw["N"]


def _frames(w, d, tw):
    """Wall -> (origin x, y, rotation, length, thickness); local x runs along the interior from the start corner."""
    tS, tE, tN, tW = (tw[k] for k in WALLS)
    return {"S": (tW, 0, 0, w - tW - tE, tS), "E": (w, tS, 90, d - tS - tN, tE),
            "N": (w - tE, d, 180, w - tW - tE, tN), "W": (0, d - tN, 270, d - tS - tN, tW)}


def default_openings(frames, a):
    """A door in the middle of the west wall, a sliding window in the middle of the east wall and a casement window
    on the south wall, 70 % along it (clear of a wardrobe in the south-west corner)."""
    dr, wn = a["door"], a["window"]
    return [{"id": "D1", "kind": "door", "type": "flush", "wall": "W", "offset": frames["W"][3] / 2,
             "width": dr["width_mm"], "height": dr["height_mm"]},
            {"id": "W1", "kind": "window", "type": "sliding", "wall": "E", "offset": frames["E"][3] / 2,
             "width": wn["width_mm"], "height": wn["height_mm"], "sill": wn["sill_mm"]},
            {"id": "W2", "kind": "window", "type": "casement", "wall": "S", "offset": frames["S"][3] * 0.7,
             "width": 900, "height": wn["height_mm"], "sill": wn["sill_mm"]}]


def _opening(o, frames, wall_h, a):
    """Validated opening with its wall-local hole, lintel and chajja extents."""
    if not isinstance(o, dict):
        raise ValueError("each opening must be an object")
    kind, typ, wall = o.get("kind"), o.get("type"), o.get("wall")
    if kind not in O.TYPES or typ not in O.TYPES[kind]:
        raise ValueError(f"opening {o.get('id')}: kind/type must be one of {O.TYPES}")
    if wall not in WALLS:
        raise ValueError(f"opening {o.get('id')}: wall must be one of {', '.join(WALLS)}")
    num = {}
    for k in ("offset", "width", "height") + (("sill",) if kind == "window" else ()):
        v = o.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"opening {o.get('id')}: {k} must be a number of mm")
        num[k] = float(v)
    L = frames[wall][3]
    x0, x1 = num["offset"] - num["width"] / 2, num["offset"] + num["width"] / 2
    z0 = 0.0 if kind == "door" else num["sill"] - a["window"]["sill_stone_mm"]
    top = num["height"] if kind == "door" else num["sill"] + num["height"]
    if x0 < 100 or x1 > L - 100 or num["width"] < 300:
        raise ValueError(f"opening {o.get('id')} ({num['width']:.0f} mm) does not fit wall {wall} ({L:.0f} mm) with 100 mm piers")
    if top > wall_h or z0 < 0:
        raise ValueError(f"opening {o.get('id')}: top at {top:.0f} mm is above the wall under the beam ({wall_h:.0f} mm)")
    lb, lt = a["lintel_bearing_mm"], a["lintel_mm"]
    lintel = (max(0.0, x0 - lb), min(L, x1 + lb), top, top + lt) if top + lt <= wall_h else None  # else the beam spans it
    return {**o, **num, "x0": x0, "x1": x1, "z0": z0, "top": top, "lintel": lintel}


def _side(spec, where):
    """One side of a wall finish spec -> (plaster mm, plaster finish id, layer mm, layer label, face finish id)."""
    spec = spec or {}
    kind = spec.get("finish", "paint")
    if kind not in FINISH_TYPES:
        raise ValueError(f"{where}: finish must be one of {', '.join(FINISH_TYPES)}")
    pl = spec.get("plaster_mm", 12)
    if isinstance(pl, bool) or not isinstance(pl, (int, float)) or not 0 <= pl <= 40:
        raise ValueError(f"{where}: plaster_mm must be 0-40")
    mat = spec.get("material", "white_paint")
    pmat = spec.get("plaster", "plaster")
    for m in (mat, pmat):
        if m not in FINISHES:
            raise ValueError(f"{where}: unknown finish {m!r}")
    label, layer = FINISH_TYPES[kind]
    return float(pl), pmat, float(layer), label, mat, kind


def wall_finishes(data):
    """Resolved per-wall finish stacks, or None (A1 behaviour). Spec: {"*" or wall: {"inside": {...}, "outside": {...}}}."""
    raw = data.get("wall_finish")
    if raw is None:
        return None
    if not isinstance(raw, dict) or any(k not in WALLS + ("*",) for k in raw):
        raise ValueError("wall_finish must map '*' or S, E, N, W to {inside, outside}")
    out = {}
    for wl in WALLS:
        spec = {**(raw.get("*") or {}), **(raw.get(wl) or {})}
        out[wl] = {side: _side(spec.get(side), f"wall_finish {wl} {side}") for side in ("inside", "outside")}
    return out


def room_operations(data):
    std = load_standards("india")[0]
    a = std["architecture"]
    w, d, h, t = room({"room": {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}})
    tw = thicknesses(data, t)
    bd = min(a["beam_depth_mm"], h / 3)
    wall_h = h - bd
    frames = _frames(w, d, tw)
    raw = data.get("openings")
    raw = default_openings(frames, a) if raw is None else raw
    if not isinstance(raw, list):
        raise ValueError("openings must be a list")
    ops_open = [_opening(o, frames, wall_h, a) for o in raw]
    for wl in WALLS:  # openings on one wall must keep their lintels apart
        spans = sorted((o["lintel"] or (o["x0"], o["x1"]))[:2] for o in ops_open if o["wall"] == wl)
        if any(b[0] < a_[1] for a_, b in zip(spans, spans[1:])):
            raise ValueError(f"openings on wall {wl} are too close together (their lintels overlap)")
    kinds = data.get("walls") or {}
    if not isinstance(kinds, dict) or any(k not in WALLS or v not in WALL_TYPES for k, v in kinds.items()):
        raise ValueError(f"walls must map {", ".join(WALLS)} to one of {", ".join(WALL_TYPES)}")
    fin = wall_finishes(data)
    mats = data.get("materials") or {}  # door_frame, door_shutter, window_frame, glass, ...
    for k, v in mats.items():
        if v not in FINISHES:
            raise ValueError(f"materials.{k}: unknown finish {v!r}")

    concrete = FINISHES["rcc"]
    ops = [box("Floor", [0, 0, -FLOOR_MM], [w, d, FLOOR_MM], "Floor")]

    def solid(name, category, mesh, at, rot, mat, note=None, face=None, qty=None, finish_qty=None):
        op = {"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True,
              "at": [round(c, 3) for c in at], "rot": rot, "material": mat}
        if note:
            op["note"] = note
        if face:  # (local normal, finish): material of the exposed face only (paint, wallpaper)
            op["face_finish"] = {"normal": face[0], "material": FINISHES[face[1]]}
        if qty:
            op["quantity"] = qty
        if finish_qty:  # area of the face finish that is actually applied (e.g. paint below the false ceiling)
            op["finish_quantity"] = finish_qty
        ops.append(op)

    def out_in(wl):  # outside build-up and inside build-up thickness of a wall
        if not fin:
            return 0.0, 0.0
        (po, _, lo, *_), (pi, _, li, *_) = fin[wl]["outside"], fin[wl]["inside"]
        return po + lo, pi + li

    # columns: corner squares of the two walls' thickness, inside the outside plaster when the walls are finished
    corners = {"SW": ((0, 0), ("W", "S")), "SE": ((w, 0), ("E", "S")), "NE": ((w, d), ("E", "N")), "NW": ((0, d), ("W", "N"))}
    for cname, ((cx, cy), (wx, wy)) in corners.items():
        sx, sy = tw[wx], tw[wy]
        ox, oy = out_in(wx)[0], out_in(wy)[0]
        x0, x1 = (ox, sx) if cx == 0 else (w - sx, w - ox)
        y0, y1 = (oy, sy) if cy == 0 else (d - sy, d - oy)
        solid(f"Column {cname}", "Column (RCC, visual)", g.box(x0, y0, 0, x1, y1, h), (0, 0, 0), 0, concrete, VISUAL)
    tmax = max(tw.values())
    for wl in WALLS:
        ox, oy, rot, L, t_w = frames[wl]
        mine = [o for o in ops_open if o["wall"] == wl]
        holes = [(o["x0"], o["x1"], o["z0"], o["top"]) for o in mine]  # finished openings (layers, frames)
        pr = fin[wl]["inside"][0] if fin else 0.0  # reveal plaster return thickness
        lb, lt = a["lintel_bearing_mm"], a["lintel_mm"]
        for o in mine:  # masonry opening = finished opening + the returns on the jambs and head; the lintel sits above it
            o["eff_lintel"] = o["lintel"] if not pr else (
                (max(0.0, o["x0"] - pr - lb), min(L, o["x1"] + pr + lb), o["top"] + pr, o["top"] + pr + lt)
                if o["top"] + pr + lt <= wall_h else None)
        core_holes = [(o["x0"] - pr, o["x1"] + pr, o["z0"], o["top"] + pr) for o in mine]
        lintels = [o["eff_lintel"] for o in mine if o["eff_lintel"]]
        label, core_fin = WALL_TYPES[kinds.get(wl, "brick")]
        y_out, y_in = out_in(wl)
        c0, c1 = y_out, t_w - y_in  # masonry core between the build-ups
        if c1 - c0 < 50:
            raise ValueError(f"wall {wl}: finishes leave less than 50 mm of masonry")
        core = g.translate(g.wall(L, c1 - c0, wall_h, core_holes + lintels), 0, c0, 0)
        solid(WALL_NAMES[wl], f"Wall - {label}", core, (ox, oy, 0), rot, FINISHES[core_fin],
              f"{label}, {c1 - c0:.0f} mm core" + (f" in a {t_w:.0f} mm finished wall" if fin else "") + "; net of openings",
              qty={"value": round(g.volume(core) / 1e9, 4), "unit": "m3", "basis": "modelled"})
        solid(f"Beam {wl}", "Beam (RCC, visual)", g.box(0, c0, wall_h, L, c1, h), (ox, oy, 0), rot, concrete, VISUAL)
        for o in mine:
            if o["eff_lintel"]:
                lx0, lx1, lz0, lz1 = o["eff_lintel"]
                solid(f"Lintel {o['id']}", "Lintel (RCC, visual)", g.box(lx0, c0, lz0, lx1, c1, lz1), (ox, oy, 0), rot, concrete, VISUAL)
        if fin:
            _layers(solid, wl, fin[wl], frames, tw, out_in, L, t_w, h, holes, (ox, oy, rot), data.get("ceiling_mm"))
            if pr:
                _returns(solid, wl, fin[wl]["inside"], mine, pr, c0, c1, (ox, oy, rot))
        for o in mine:
            if o["kind"] == "window":  # chajja: cantilevered sunshade on the outside face at lintel level
                cz = o["eff_lintel"][3] if o["eff_lintel"] else wall_h
                ov = a["chajja_overhang_mm"]
                mesh = g.box(max(-tmax, o["x0"] - ov), -a["chajja_projection_mm"], cz - a["chajja_mm"],
                             min(L + tmax, o["x1"] + ov), 0, cz)
                solid(f"Chajja {o['id']}", "Chajja (RCC, visual)", mesh, (ox, oy, 0), rot, concrete, VISUAL)
            tree = O.door(o["type"], o["x0"], o["x1"], o["top"], t_w, a, mats, swing=o.get("swing", "in")) if o["kind"] == "door" else \
                O.window(o["type"], o["x0"], o["x1"], o["sill"], o["height"], t_w, a, mats, mesh=bool(o.get("mesh")))
            ops.append({"op": "furniture", "tree": tree, "name": f"{o['id']} - {tree['name']}", "at": [ox, oy, 0], "rot": rot,
                        "tag": "AI Openings",
                        "item": {"type": "opening", "kind": o["kind"], "template": o["type"], "status": "prototype",
                                 "opening": {k: o[k] for k in ("id", "kind", "type", "wall", "offset", "width", "height", "sill") if k in o},
                                 "schedule": schedule(tree, std)}})
    resolved = [{k: o[k] for k in ("id", "kind", "type", "wall", "offset", "width", "height", "sill") if k in o} for o in ops_open]
    return {"operations": ops,
            "room": {"width_mm": w, "depth_mm": d, "height_mm": h, "wall_mm": t, "walls_mm": tw, "openings": resolved,
                     "walls": {wl: kinds.get(wl, "brick") for wl in WALLS},
                     "structure": {"beam_depth_mm": bd, "note": a["note"]}}}


def _returns(solid, wl, inside, mine, pr, c0, c1, place):
    """Plaster returns lining each opening's jambs and head across the masonry core (between the plaster layers),
    finished with the inside face finish. Window bottoms are the stone sill (full reveal depth); door bottoms the
    threshold."""
    ox, oy, rot = place
    pl, pmat, layer, label, mat, kind = inside
    for o in mine:
        x0, x1, z0, top = o["x0"], o["x1"], o["z0"], o["top"]
        pieces = [("left", g.box(x0 - pr, c0, z0, x0, c1, top), [1, 0, 0], (top - z0) * (c1 - c0)),
                  ("right", g.box(x1, c0, z0, x1 + pr, c1, top), [-1, 0, 0], (top - z0) * (c1 - c0)),
                  ("head", g.box(x0 - pr, c0, top, x1 + pr, c1, top + pr), [0, 0, -1], (x1 - x0) * (c1 - c0))]
        for side, mesh, normal, area in pieces:
            solid(f"Reveal plaster {o['id']} {side}", f"Plaster (reveal returns, {pr:.0f} mm)", mesh, (ox, oy, 0), rot, FINISHES[pmat],
                  f"plaster return, {side} of {o['id']}; exposed face: {FINISH_TYPES[kind][0]}",
                  face=(normal, mat) if kind != "none" else None,
                  qty={"value": round(area / 1e6, 3), "unit": "m2", "basis": "calculated", "note": "exposed reveal face"})


def _layers(solid, wl, stack, frames, tw, out_in, L, t_w, h, holes, place, ceiling_mm=None):
    """Plaster and finish layers of one wall, full height (over lintel and beam), cut by the openings only.
    Inside layers run between the inside layers of the neighbouring walls; outside layers of S and N run the full
    building width, those of E and W between them (no overlapping corner squares)."""
    ox, oy, rot = place
    prev, nxt = {"S": "W", "E": "S", "N": "E", "W": "N"}[wl], {"S": "E", "E": "N", "N": "W", "W": "S"}[wl]
    # inside: shorten at both ends by the neighbours' inside build-up when this is an E or W wall
    ia = out_in(prev)[1] if wl in ("E", "W") else 0.0
    ib = out_in(nxt)[1] if wl in ("E", "W") else 0.0
    # outside: S/N cover the corners (extend over the neighbours' full thickness); E/W stop at the S/N outside layers
    if wl in ("S", "N"):
        oa, ob = -tw[prev], tw[nxt]
    else:
        oa, ob = -(tw[prev] - out_in(prev)[0]), tw[nxt] - out_in(nxt)[0]
    for side in ("outside", "inside"):
        pl, pmat, layer, label, mat, kind = stack[side]
        xa, xb = (oa, L + ob) if side == "outside" else (ia, L - ib)
        sh = [(x0 - xa, x1 - xa, z0, z1) for x0, x1, z0, z1 in holes]  # hole x relative to the layer start
        if side == "outside":
            bands = [("plaster", layer, layer + pl, pmat), ("finish", 0.0, layer, mat)]
            normal = [0, -1, 0]
        else:
            bands = [("plaster", t_w - layer - pl, t_w - layer, pmat), ("finish", t_w - layer, t_w, mat)]
            normal = [0, 1, 0]
        exposed = "finish" if layer > 0 else ("plaster" if pl > 0 else None)
        for band, y0, y1, m in bands:
            if y1 - y0 <= 0:
                continue
            mesh = g.translate(g.wall(xb - xa, y1 - y0, h, sh), xa, y0, 0)
            area = round(((xb - xa) * h - sum((x1 - x0) * (z1 - z0) for x0, x1, z0, z1 in sh)) / 1e6, 3)
            if band == "plaster":
                name, cat = f"Plaster {wl} {side}", f"Plaster ({side}, {pl:.0f} mm)"
            else:
                name, cat = f"{label} {wl} {side}", f"Finish - {label} ({side})"
            face = (normal, mat) if exposed == band and layer == 0 and kind != "none" else None
            fq = None
            if face and side == "inside" and ceiling_mm and ceiling_mm < h:  # paint only where it is seen
                cl = ceiling_mm
                vis = (xb - xa) * cl - sum((x1 - x0) * max(0.0, min(z1, cl) - z0) for x0, x1, z0, z1 in sh)
                fq = {"value": round(vis / 1e6, 3), "unit": "m2", "basis": "calculated",
                      "note": f"below the false ceiling ({cl:.0f} mm); {round(area - vis / 1e6, 3)} m2 above it left unfinished"}
            solid(name, cat, mesh, (ox, oy, 0), rot, FINISHES[m],
                  f"{side} {band}, {y1 - y0:.1f} mm" + (f"; exposed face finished: {FINISH_TYPES[kind][0]}" if face else ""),
                  face=face, qty={"value": area, "unit": "m2", "basis": "calculated",
                                  "note": "face area of the layer, net of openings (reveals listed separately)"}, finish_qty=fq)
