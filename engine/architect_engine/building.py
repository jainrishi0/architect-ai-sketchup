"""Universal room pipeline (milestone B): one RoomSpec -> operations, for Build Room, the demo room, CAD-derived rooms
and (later) multi-room projects. The demo room is a preset of this pipeline (presets.py), not a separate generator.

RoomSpec (schema 1, all lengths mm, interior coordinates = from the inside faces of the walls):
  room        {width_mm, depth_mm, height_mm, wall_mm}
  walls_mm    {S, E, N, W} thickness per wall (default wall_mm)          walls  {S: brick | aac | rcc, ...}
  openings    list (see architecture.py) or None = the A1 default set
  wall_finish {"*" | S/E/N/W: {inside, outside}} or None = single-solid walls (A1)
  materials   {flooring, ceiling, door_frame, door_shutter, door_hardware, glass, sill, threshold, window_frame, ...}
  floor       {"finish": id} or None
  partitions  [{id, y, thickness, board_mm, south: {finish, material}, north: {...}, door: {type, offset, width, height,
               swing} or None}]  -- full-width, east-west partitions (B scope)
  furniture   {"plan": [[key, x, y, rot], ...], "overrides": {key: params}, "pairs": [[a, b, gap], ...]} or None
  trim        {"skirting": {...} or None, "cornice": {...} or None}
  ceiling     {level_mm, board_mm, zones: [{name, design, ring_mm}] (south to north, split at partitions),
               detail: construction | finish, slab_mm} or None
  fittings    "auto" | [explicit fittings] | None
  flags       extra keys copied onto the room record (e.g. {"demo": true})
"""

from . import architecture as A
from . import detailing as Dt
from . import interior as I
from . import openings as O
from .furniture import geom as g
from .furniture import parts as P
from .furniture.catalog import world_meshes
from .furniture.finishes import FINISHES
from .furniture.schedule import schedule
from .furniture.spec import load_standards

SCHEMA = 1
HS = 38  # half size of a recessed fitting cut-out (76 mm square)


class Kit(I._Kit):
    """Furniture generator cache with per-item parameter overrides."""

    def __init__(self, lod, overrides=None):
        super().__init__(lod)
        self.overrides = overrides or {}

    def get(self, key):
        if key not in self.made and key in self.overrides:
            from .furniture.catalog import generate, tree_bounds

            template, params = I.GENERATED[key]
            r = generate(template, {**params, **self.overrides[key]}, self.lod)
            r["bounds"] = tree_bounds(r["tree"])
            self.made[key] = r
        return super().get(key)


def _door_faces(openings, W, D):
    """Interior face and range of every door in the walls (for skirting cuts and switch positions)."""
    out = []
    for o in openings:
        if o["kind"] != "door":
            continue
        lo, hi = o["offset"] - o["width"] / 2, o["offset"] + o["width"] / 2
        out.append({"S": ("y", 0, (lo, hi)), "E": ("x", W, (lo, hi)), "N": ("y", D, (W - hi, W - lo)),
                    "W": ("x", 0, (D - hi, D - lo))}[o["wall"]])
    return out


def _latch_plates(openings, W, D):
    """A switchboard beside each wall door, 130 mm past the latch-side jamb (hinges at the opening's start)."""
    plates = []
    for o in openings:
        if o["kind"] != "door":
            continue
        local = o["offset"] + o["width"] / 2 + 130 + 100  # plate centre along the wall frame
        L = W if o["wall"] in ("S", "N") else D
        if local + 100 > L:
            local = o["offset"] - o["width"] / 2 - 230  # no room on the latch side: put it on the hinge side
        face, along = {"S": (("y", 0, 1), local), "E": (("x", W, -1), local), "N": (("y", D, -1), W - local),
                       "W": (("x", 0, 1), D - local)}[o["wall"]]
        plates.append({"kind": "plate", "name": f"Switchboard - {o['id']}", "face": list(face), "along": along, "z": 1150,
                       "modules": 4, "what": "lights, fan, 1 socket"})
    return plates


def auto_fittings(spec, W, D, zones):
    """Generic lighting / electrical rule for a finished room (not used by the demo, which lists its fittings):
    downlights on the band centre line of cove / tray zones (about 1200 mm apart), a grid at most 1500 mm apart in flat
    zones (450 mm clear of walls), a switchboard beside every wall door, a junction box over every ceiling fitting.
    Sockets follow the furniture plan and are not placed by this rule."""
    out = []
    for z in zones:
        x0, y0, x1, y1 = z["rect"]
        if z["design"] in ("cove", "tray"):
            c = z.get("ring_mm", 600) / 2
            for a, b, fixed, axis in ((x0 + c + 400, x1 - c - 400, y0 + c, "x"), (x0 + c + 400, x1 - c - 400, y1 - c, "x"),
                                      (y0 + c + 400, y1 - c - 400, x0 + c, "y"), (y0 + c + 400, y1 - c - 400, x1 - c, "y")):
                n = max(1, round((b - a) / 1200) + 1)
                for k in range(n):
                    t = a + (b - a) * k / (n - 1) if n > 1 else (a + b) / 2
                    out.append({"kind": "downlight", "x": t if axis == "x" else fixed, "y": fixed if axis == "x" else t})
        else:
            nx, ny = max(1, round((x1 - x0 - 900) / 1500) + 1), max(1, round((y1 - y0 - 900) / 1500) + 1)
            for i in range(nx):
                for j in range(ny):
                    out.append({"kind": "downlight", "x": x0 + 450 + (x1 - x0 - 900) * (i / (nx - 1) if nx > 1 else 0.5),
                                "y": y0 + 450 + (y1 - y0 - 900) * (j / (ny - 1) if ny > 1 else 0.5)})
    return out + _latch_plates(spec["_openings"], W, D)


def room_job(data):
    """Build Room: preset "plain" (default) = the A1 shell exactly as before; "finished" = this pipeline."""
    from . import presets
    from .validate import room as valid_room

    preset = data.get("preset", "plain")
    if preset == "plain":
        return A.room_operations(data)
    if preset != "finished":
        raise ValueError("preset must be 'plain' or 'finished'")
    w, d, h, t = valid_room({"room": {**A.DEFAULTS, **{k: v for k, v in data.items() if k in A.DEFAULTS}}})
    spec = presets.finished_room({"width_mm": w, "depth_mm": d, "height_mm": h, "wall_mm": t}, data.get("openings"), data.get("options"))
    # Upgrade room: footprints of furniture already in the room, [[x0, y0, z0], [x1, y1, z1]] in the room group's frame
    # (outer wall corner = origin); the pipeline works inside the walls, so shift by the wall thickness
    spec["existing_furniture"] = [((lo[0] - t, lo[1] - t, lo[2]), (hi[0] - t, hi[1] - t, hi[2])) for lo, hi in data.get("existing_furniture") or []]
    r = build(spec)
    return {"operations": r["operations"], "room": r["room"], "warnings": r["warnings"], "schedule": r["schedule"]}


def build(spec):
    """RoomSpec -> {operations, room, items, warnings, schedule}."""
    std = load_standards("india")[0]
    a = std["architecture"]
    rm = spec["room"]
    w, d, h = rm["width_mm"], rm["depth_mm"], rm["height_mm"]
    tw = A.thicknesses({"walls_mm": spec.get("walls_mm")}, rm["wall_mm"])
    ox0, oy0 = tw["W"], tw["S"]
    W, D = w - tw["W"] - tw["E"], d - tw["S"] - tw["N"]
    mats = spec.get("materials") or {}
    trim = spec.get("trim") or {}
    ceiling = spec.get("ceiling")
    for k, v in list(mats.items()) + [(f"{t}.material", (trim.get(t) or {}).get("material")) for t in ("skirting", "cornice")]:
        if v is not None and v not in FINISHES:
            raise ValueError(f"{k}: unknown finish {v!r}")
    if ceiling and ceiling.get("detail", "finish") not in ("construction", "finish"):
        raise ValueError("ceiling.detail must be 'construction' or 'finish'")
    r = A.room_operations({**rm, "walls": spec.get("walls") or {}, "walls_mm": tw, "openings": spec.get("openings"),
                           "wall_finish": spec.get("wall_finish"), "materials": {k: v for k, v in mats.items() if v},
                           "ceiling_mm": ceiling["level_mm"] if ceiling else None})
    ops, room = r["operations"], r["room"]
    spec = {**spec, "_openings": room["openings"]}  # resolved openings, for rule-based fittings
    if spec.get("floor"):
        fin = spec["floor"]["finish"]
        ops[0]["material"] = FINISHES["rcc"]  # floor slab; the flooring is the material of its top face
        ops[0]["face_finish"] = {"normal": [0, 0, 1], "material": FINISHES[fin]}
        ops[0]["quantity"] = {"value": round(W * D / 1e6, 3), "unit": "m2", "basis": "calculated", "note": "flooring area inside the walls"}
    sched, warnings, items, foot, wall_items = [], [], [], [], []

    def solid(name, category, mesh, mat, note, qty=None, face=None, at=(0, 0, 0)):
        op = {"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True,
              "at": [round(ox0 + at[0], 3), round(oy0 + at[1], 3), at[2]], "rot": 0, "material": FINISHES[mat], "note": note}
        if qty:
            op["quantity"] = qty
        if face:
            op["face_finish"] = {"normal": face[0], "material": FINISHES[face[1]]}
        ops.append(op)

    def item(name, tree, category, kind):
        it = {"type": "part", "category": category, "kind": kind, "schedule": schedule(tree, std)}
        ops.append({"op": "furniture", "tree": tree, "name": name, "at": [ox0, oy0, 0], "rot": 0,
                    "tag": "AI Lighting & Electrical" if kind in ("lighting", "electrical") else "AI Ceiling", "item": it})

    # ---- partitions: board / stud zone / board, cut by their doors ------------------------------------------------
    level = ceiling["level_mm"] if ceiling else h
    parts_in = sorted(spec.get("partitions") or [], key=lambda p: p["y"])
    zones_kc = I._keep_clear(room["openings"], W, D)
    pdoors = []
    for pt in parts_in:
        py, pth, pb = pt["y"], pt["thickness"], pt["board_mm"]
        pdoor = pt.get("door")
        holes = []
        if pdoor:
            px0, px1 = pdoor["offset"] - pdoor["width"] / 2, pdoor["offset"] + pdoor["width"] / 2
            if px0 < 100 or px1 > W - 100 or pdoor["height"] > level - 100:
                raise ValueError(f"partition {pt.get('id')} door does not fit the partition")
            holes = [(px0, px1, 0, pdoor["height"])]
            pdoors.append((pt, px0, px1))
        for name, y0, y1, mat, face in (("Partition board south", 0, pb, None, pt["south"]), ("Partition stud zone", pb, pth - pb, "gypsum", None),
                                        ("Partition board north", pth - pb, pth, None, pt["north"])):
            mesh = g.translate(g.wall(W, y1 - y0, level, holes), 0, y0, 0)
            area = round((W * level - sum((x1 - x0) * (z1 - z0) for x0, x1, z0, z1 in holes)) / 1e6, 3)
            if face:
                fk = A.FINISH_TYPES[face["finish"]][0]
                solid(name, "Wall - Gypsum partition", mesh, "gypsum", f"12.5 mm gypsum board; face: {fk}",
                      {"value": area, "unit": "m2", "basis": "calculated"}, ([0, -1, 0] if y0 == 0 else [0, 1, 0], face["material"]), (0, py, 0))
            else:
                solid(name, "Wall - Gypsum partition", mesh, mat, "75 mm GI stud + insulation zone (studs not modelled individually)",
                      {"value": round(g.volume(mesh) / 1e9, 4), "unit": "m3", "basis": "modelled"}, at=(0, py, 0))
        if pdoor and pdoor.get("type") == "flush":
            did = pdoor.get("id", "D2")
            tree = O.door("flush", px0, px1, pdoor["height"], pth, a, mats, swing=pdoor.get("swing", "in"))
            ops.append({"op": "furniture", "tree": tree, "name": f"{did} - {tree['name']}", "at": [ox0, oy0 + py, 0], "rot": 0, "tag": "AI Openings",
                        "item": {"type": "opening", "kind": "door", "template": "flush", "status": "prototype",
                                 "opening": {"id": did, "kind": "door", "type": "flush", "wall": "partition", "offset": pdoor["offset"],
                                             "width": pdoor["width"], "height": pdoor["height"]},
                                 "schedule": schedule(tree, std)}})
        if pdoor:  # the partition door swing must stay clear too
            sgn = 1 if pdoor.get("swing", "in") == "in" else -1
            zr = (px0, py + pth, px1, py + pth + pdoor["width"]) if sgn > 0 else (px0, py - pdoor["width"], px1, py)
            zones_kc.append(({"id": pdoor.get("id", "D2"), "kind": "door"}, zr, (0.0, pdoor["height"])))

    # ---- furniture plan (fixed positions, checked against partitions, door / window zones and each other) -----------
    fspec = spec.get("furniture")
    if fspec:
        kit = Kit(int(spec.get("lod", 2)), fspec.get("overrides"))
        obstacles = [("partition", (0, p["y"], W, p["y"] + p["thickness"])) for p in parts_in]
        pairs = {frozenset(p[:2]): p[2] for p in fspec.get("pairs", [])}
        placed = []
        for key, x, y, rot in fspec["plan"]:
            fw, fd = kit.size(key, rot)
            rect = (x, y, x + fw, y + fd)
            res = kit.get(key)
            lo, hi = res["bounds"]
            problems = []
            if x < -0.5 or y < -0.5 or rect[2] > W + 0.5 or rect[3] > D + 0.5:
                problems.append("outside the room")
            problems += [f"overlaps the {n}" for n, o in obstacles if I._gap(o, rect) < -0.5]
            problems += [f"blocks {o['id']}" for o, z_rect, z in zones_kc if I._gap(z_rect, rect) < -0.5 and lo[2] < z[1] and hi[2] > z[0]]
            problems += [f"too close to {p}" for p, pr in placed if I._gap(pr, rect) < pairs.get(frozenset({p, key}), I.CLEARANCE_MM) - 0.5]
            if problems:
                warnings.append(f"{res['name']} skipped: {', '.join(problems)}")
                continue
            placed.append((key, rect))
            foot.append(((rect[0], rect[1], lo[2]), (rect[2], rect[3], hi[2])))
            ops.append(I._generated_op(res, x, y, rot, (ox0, oy0)))
            items.append({"name": res["name"], "template": res["template"], "rect": [round(c, 1) for c in rect], "top": hi[2]})
    foot += [tuple(map(tuple, f)) for f in spec.get("existing_furniture", [])]  # furniture already in the room (upgrade)

    # ---- skirting and cornice -------------------------------------------------------------------------------------
    plist = [{"y": p["y"], "thickness": p["thickness"]} for p in parts_in]
    doors = _door_faces(room["openings"], W, D)
    for pt, px0, px1 in pdoors:
        doors += [("y", pt["y"], (px0, px1)), ("y", pt["y"] + pt["thickness"], (px0, px1))]
    if trim.get("skirting"):
        sk_spec = trim["skirting"]
        sk, sk_line = Dt.skirting(W, D, plist, sk_spec, doors, foot, sk_spec["material"])
        for name, mesh in sk:
            solid(name, "Skirting", mesh, sk_spec["material"], sk_line["item"])
        sched.append({"category": "Skirting", "item": sk_line["item"], "quantity": sk_line["length_m"], "unit": "m", "basis": "modelled",
                      "material": FINISHES[sk_line["material"]]["name"]})
    if trim.get("cornice") and ceiling:
        co_spec = trim["cornice"]
        co, co_line = Dt.cornice(W, D, plist, co_spec, level, co_spec["material"])
        for name, mesh in co:
            solid(name, "Cornice", mesh, co_spec["material"], co_line["item"])
        sched.append({"category": "Cornice", "item": co_line["item"], "quantity": co_line["length_m"], "unit": "m", "basis": "modelled",
                      "material": FINISHES[co_line["material"]]["name"]})

    # ---- ceilings, fittings, framing --------------------------------------------------------------------------------
    if ceiling:
        _ceiling(spec, ceiling, W, D, h, level, parts_in, items, solid, item, sched, mats, warnings, foot, wall_items)
    elif spec.get("floor"):
        sched.append({"category": "Flooring", "item": FINISHES[spec["floor"]["finish"]]["name"], "quantity": round(W * D / 1e6, 3),
                      "unit": "m2", "basis": "calculated", "note": "inside the walls; under furniture included"})
    solid_slab = ceiling.get("slab_mm") if ceiling else None
    if solid_slab:
        solid("Roof slab", "Slab (RCC, visual)", g.box(-ox0, -oy0, 0, w - ox0, d - oy0, solid_slab), "rcc", A.VISUAL, at=(0, 0, h))

    # wall finish areas (calculated from the layer geometry)
    for o in ops:
        q = o.get("quantity")
        if o["op"] != "solid" or not q or q["unit"] != "m2" or o["category"].startswith("Ceiling"):
            continue
        if o["category"].startswith(("Plaster", "Finish")):
            sched.append({"category": o["category"], "item": o["name"], "quantity": q["value"], "unit": "m2", "basis": "calculated",
                          "material": o["material"]["name"], "note": q.get("note") or "face area net of openings"})
        fin = o.get("face_finish")
        if fin and o["name"] != "Floor":  # paint / wallpaper: the exposed face of a plaster layer or gypsum board
            fq = o.get("finish_quantity") or q
            sched.append({"category": f"Finish - {fin["material"]["category"]}", "item": f"{fin["material"]["name"]} on {o["name"]}",
                          "quantity": fq["value"], "unit": "m2", "basis": "calculated", "material": fin["material"]["name"],
                          "note": fq.get("note") or "face area net of openings"})
    room.update(spec.get("flags") or {})
    room.update({"schema": SCHEMA, "trim": trim or None, "wall_finish": spec.get("wall_finish"), "wall_items": wall_items})
    if parts_in:
        p0 = parts_in[0]
        room["partition"] = {"y": p0["y"], "thickness": p0["thickness"], "door": p0.get("door")}
    if ceiling:
        room.update({"ceiling_mm": level, "slab_mm": ceiling.get("slab_mm"), "detail": ceiling.get("detail", "finish"),
                     "ceilings": {z["name"]: {k: v for k, v in z.items() if k != "name"} for z in ceiling["zones"]}})
    return {"operations": ops, "room": room, "items": items, "warnings": warnings, "schedule": sched}


def _ceiling(spec, ceiling, W, D, h, level, parts_in, items, solid, item, sched, mats, warnings, foot, wall_items):
    bt = ceiling.get("board_mm", 12.5)
    cmat = mats.get("ceiling", "gypsum")
    seams = [p["y"] + p["thickness"] / 2 for p in parts_in]  # zones meet over partition tops
    edges = [0] + seams + [D]
    zdefs = ceiling["zones"]
    if len(zdefs) != len(edges) - 1:
        raise ValueError(f"ceiling needs {len(edges) - 1} zone(s) (one per space between partitions), got {len(zdefs)}")
    zones = [{**z, "rect": (0, edges[k], W, edges[k + 1])} for k, z in enumerate(zdefs)]
    fit = spec.get("fittings")
    if fit == "auto":
        fit = auto_fittings(spec, W, D, zones)
    fit = fit or []
    by = lambda kind: [f for f in fit if f["kind"] == kind]  # noqa: E731

    def zone_of(y):
        return next(z for z in zones if z["rect"][1] <= y < z["rect"][3] or (y == D and z["rect"][3] == D))

    downs = [(f["x"], f["y"]) for f in by("downlight")]
    spots = [(f["x"], f["y"]) for f in by("spotlight")]
    pockets = [tuple(f["pocket"]) for f in by("profile")]
    ceiling_parts, obstacles_c, leds = [], [], []
    for z in zones:
        pts = [(x, y, HS) for x, y in downs + spots if zone_of(y) is z]
        pk = [p for p in pockets if zone_of((p[1] + p[3]) / 2) is z]
        z["holes"] = [(x - HS, y - HS, x + HS, y + HS) for x, y, _ in pts] + pk
        parts_z, obs, led = Dt.ceiling(z["rect"], z["design"], level, bt, z.get("ring_mm", 600), pts, pk)
        ceiling_parts += [(z, n, m) for n, _, m in parts_z]
        z["obstacles"] = obs
        obstacles_c += obs
        leds += led
    total_board = 0.0
    for z, n, m in ceiling_parts:
        area = round(g.volume(m) / bt / 1e6, 3)
        total_board += area
        solid(f"{n} ({z['name']})", f"Ceiling - Gypsum false ceiling ({z['design']})", m, cmat,
              "12.5 mm gypsum board", {"value": area, "unit": "m2", "basis": "calculated", "note": "board area (one face)"})
    fittings = []  # (name, tree, kind) in a fixed order: downlights, spotlights, profiles, cove, pendants, lamps, wall lights, plates
    for x, y in downs:
        fittings.append(("Downlight", Dt.downlight(x, y, level), "lighting"))
    for x, y in spots:
        fittings.append(("Spotlight", Dt.downlight(x, y, level, square=True, label="Spotlight (adjustable)"), "lighting"))
    for p in pockets:
        fittings.append(("Profile light", Dt.profile_light(p[0], p[2], (p[1] + p[3]) / 2, level), "lighting"))
    if leds:
        # strip pieces touch at the corners: separate parts, so each stays a closed solid in SketchUp
        strip = P.node("Cove LED strip", children=[P.node(f"LED strip {k + 1}", [(g.box(*lo, *hi), False)], role="emitter",
                                                          material=FINISHES["led_emitter"]) for k, (lo, hi) in enumerate(leds)],
                       role="emitter",
                       bom=[P.hardware("LED strip 10 mm (m)", round(sum(max(hi[0] - lo[0], hi[1] - lo[1]) for lo, hi in leds) / 1000, 2),
                                       basis="calculated", modelled=True, note="length from the modelled strips"),
                            P.hardware("LED driver for the cove strip", 1, note="not modelled; rating to be specified")])
        strip["light"] = {"kind": "cove LED", "renderer_light": "none (assign in the renderer)", "spec": "to be specified"}
        fittings.append(("Cove LED strip", strip, "lighting"))
    for f in by("pendant"):
        fittings.append(("Pendant light", Dt.pendant(f["x"], f["y"], level, f.get("drop", 1000)), "lighting"))
    for f in by("table_lamp"):
        top = next((i["top"] for i in items if i["template"] == f["on"] and abs((i["rect"][0] + i["rect"][2]) / 2 - f["x"]) < 5), None)
        if top is not None:
            fittings.append(("Bedside lamp", Dt.table_lamp(f["x"], f["y"], top), "lighting"))
    for f in by("wall_light"):
        fittings.append(("Wall light", Dt.wall_light(tuple(f["face"]), f["along"], f["z"]), "lighting"))
    for f in by("plate"):
        tree = Dt.plate_on_wall(f["name"], tuple(f["face"]), f["along"], f["z"], f["modules"], f["what"])
        lo, hi = _bounds(tree)
        clash = next((ft for ft in foot if all(min(hi[i], ft[1][i]) - max(lo[i], ft[0][i]) > 0.5 for i in range(3))), None)
        if clash:  # a plate never goes behind furniture that already stands there
            warnings.append(f"{f['name']} not placed: furniture stands in front of it")
            continue
        fittings.append((f["name"], tree, "electrical"))
        dz = 50  # keep-clear depth in front of a plate
        axis, f0, sgn = f["face"]
        rect = (lo[0], min(lo[1], hi[1] + sgn * dz) if axis == "y" else lo[1], hi[0], max(hi[1], lo[1] + sgn * dz) if axis == "y" else hi[1])
        if axis == "x":
            rect = (min(lo[0], hi[0] + sgn * dz), lo[1], max(hi[0], lo[0] + sgn * dz), hi[1])
        wall_items.append({"id": f["name"], "rect": [round(c, 1) for c in rect], "z": [round(lo[2], 1), round(hi[2], 1)]})
    jb = downs + spots + [(f["x"], f["y"]) for f in by("pendant")] + [pt for p in pockets for pt in ((p[0] + 150, (p[1] + p[3]) / 2),
                                                                                                    (p[2] - 150, (p[1] + p[3]) / 2))]
    for x, y in jb:
        fittings.append(("Ceiling junction box", Dt.junction_box(x, y, h), "electrical"))
    for name, tree, kind in fittings:
        item(name, tree, "Lighting" if kind == "lighting" else "Electrical", kind)
    counts = {}
    for name, _, kind in fittings:
        counts[(name, kind)] = counts.get((name, kind), 0) + 1
    for (name, kind), n in sorted(counts.items()):
        sched.append({"category": "Lighting" if kind == "lighting" else "Electrical", "item": name, "quantity": n, "unit": "no.",
                      "basis": "modelled"})
    if fittings:
        sched.append({"category": "Electrical", "item": "Wiring, conduits, circuits and DB", "quantity": None, "unit": "",
                      "basis": "schedule only", "note": "not designed: needs an electrical layout by a qualified designer"})

    # GI suspension framing (construction-detail level)
    fobst = obstacles_c + list(leds)
    for _, tree, _ in fittings:  # fitting bodies and junction boxes above the boards are obstacles for the framing
        for _, vs, _ in world_meshes(tree):
            lo = [min(v[i] for v in vs) for i in range(3)]
            hi = [max(v[i] for v in vs) for i in range(3)]
            if hi[2] > level + bt:
                fobst.append((tuple(lo), tuple(hi)))
    if ceiling.get("detail", "finish") == "construction":
        top = level + bt
        regions = []
        raised = [z for z in zones if z["design"] != "flat"]
        for z in zones:
            if z["design"] == "flat":
                regions.append((z["name"], z["rect"], z["holes"], top, True))
            else:
                ring = z.get("ring_mm", 600)
                x0, y0, x1, y1 = z["rect"]
                regions.append((f"{z['name']} band", z["rect"], [(x0 + ring, y0 + ring, x1 - ring, y1 - ring)] + z["holes"], top, True))
                pan = next(b for b in z["obstacles"] if abs(b[1][2] - b[0][2] - bt) < 0.01)  # the raised panel
                pname = "raised panel" if len(raised) == 1 else f"raised panel ({z['name']})"
                regions.append((pname, (pan[0][0], pan[0][1], pan[1][0], pan[1][1]), [], pan[1][2], False))
        totals = {}
        for rname, region, rh, btop, sides in regions:
            obs = [b for b in fobst if not (rname.startswith("raised panel") and abs(b[0][2] - btop + bt) < 0.01)]
            members, lengths = Dt.framing(region, rh, btop, h, obs, sides)
            kids = [P.node(n, [(m, False)], role="framing", material=FINISHES["gi_steel"]) for n, m in members]
            for k, v in lengths.items():
                totals[k] = totals.get(k, 0) + v
            tree = P.node(f"GI framing - {rname}", children=kids, role="framing")
            item(f"GI framing - {rname}", tree, "Ceiling - GI suspension framing", "framing")
            for _, m in members:  # framing members are obstacles for the next region's hangers
                lo = [min(v[i] for v in m.v) for i in range(3)]
                hi = [max(v[i] for v in m.v) for i in range(3)]
                fobst.append((tuple(lo), tuple(hi)))
        for k, v in totals.items():
            sched.append({"category": "Ceiling - GI suspension framing", "item": k, "quantity": v, "unit": "m", "basis": "modelled"})
    else:
        sched.append({"category": "Ceiling - GI suspension framing", "item": "GI framing (wall angle, sections, channels, hangers)",
                      "quantity": round(total_board * 3.5, 1), "unit": "m", "basis": "estimate",
                      "note": "about 3.5 m of members per m2 of board; not modelled at the finish detail level"})
    sched.append({"category": "Ceiling - Gypsum false ceiling", "item": "Gypsum board 12.5 mm", "quantity": round(total_board, 2),
                  "unit": "m2", "basis": "calculated"})
    if spec.get("floor"):
        sched.append({"category": "Flooring", "item": FINISHES[spec["floor"]["finish"]]["name"], "quantity": round(W * D / 1e6, 3),
                      "unit": "m2", "basis": "calculated", "note": "inside the walls; under furniture included"})


def _bounds(tree):
    vs = [v for _, mv, _ in world_meshes(tree) for v in mv]
    return [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
