"""LEGACY (D1, 38e57aa) demo generator, kept unchanged only as the parity reference for the milestone B pipeline.
Removed once the preset path is proven identical (tests/test_building.py). Do not use for new work.

Integrated demonstration room: one master bedroom built by every working generator together (D1 detailing).

Room 5000 x 6000 mm, 230 mm finished walls, 3000 mm to the slab soffit. Room size, furniture and positions are the
approved bd6d44c baseline and are not changed by any option. Everything else is configurable through `data`
(merged over SPEC):
- **Walls:** brick (S, E, W) and AAC block (N) cores. Each wall is a plaster + finish layer stack inside its nominal
  thickness (`walls_mm`, `wall_finish`): inside cement plaster with paint; outside sand-faced plaster with exterior
  paint, or stone cladding on the west wall.
- **Partition:** gypsum, 12.5 mm board + 75 mm stud zone + 12.5 mm board, wallpaper on the bedroom side, paint on the
  dressing side. Its door (or a plain opening) is in the former walk-through gap.
- **Openings:** flush doors with threshold, stopper, tower bolt and a swing arc on the plan; sliding window with an
  insect-mesh track; casement and fixed windows.
- **Interior trim:** skirting and cornice (configurable profiles and sizes), stopped at doors and behind furniture.
- **Ceilings:** bedroom cove ceiling (600 mm drop band at 2700, cove lip + LED strip pocket, raised centre at 2850);
  dressing area flat at 2700 with a light pocket. Optional GI suspension framing (`detail`: "construction").
- **Lighting and electrical:** downlights, spotlights, cove LED strips, profile light, pendant, wall lights, bedside
  lamps, switch and socket plates, TV / AC points, ceiling junction boxes. Geometry only: no renderer lights.

The furniture plan is fixed for this room. It is a demonstration and regression test of integration, not a layout
generator."""

import copy

from . import architecture as A
from . import detailing as Dt
from . import interior as I
from . import openings as O
from .furniture import geom as g
from .furniture import parts as P
from .furniture.finishes import FINISHES
from .furniture.schedule import schedule
from .furniture.spec import load_standards

ROOM = {"width_mm": 5000, "depth_mm": 6000, "height_mm": 3000, "wall_mm": 230}
WALLS = {"S": "brick", "E": "brick", "N": "aac", "W": "brick"}
CEILING_MM, CEILING_T, SLAB_MM = 2700, 12.5, 125
SPEC = {
    "walls_mm": {"S": 230, "E": 230, "N": 230, "W": 230},
    "wall_finish": {"*": {"inside": {"plaster_mm": 12, "finish": "paint", "material": "paint_warm_white", "plaster": "plaster"},
                          "outside": {"plaster_mm": 15, "finish": "paint", "material": "paint_ext_cream", "plaster": "plaster"}},
                    "W": {"outside": {"plaster_mm": 15, "finish": "stone", "material": "sandstone", "plaster": "plaster"}}},
    "partition": {"y": 4000, "thickness": 100, "board_mm": 12.5,
                  "south": {"finish": "wallpaper", "material": "wallpaper_linen"},
                  "north": {"finish": "paint", "material": "paint_warm_white"},
                  "door": {"type": "flush", "offset": 3970, "width": 800, "height": 2100, "swing": "in"}},
    "skirting": {"height_mm": 100, "thickness_mm": 12, "profile": "bevel", "material": "teak"},
    "cornice": {"size_mm": 60, "profile": "cove", "material": "paint_warm_white"},
    "ceilings": {"bedroom": {"design": "cove", "ring_mm": 600}, "dressing": {"design": "flat"}},
    "detail": "construction",  # "construction": GI suspension framing modelled; "finish": boards only
    "materials": {"flooring": "oak_floor", "ceiling": "gypsum", "door_frame": "teak", "door_shutter": "laminate_oak",
                  "door_hardware": "brass", "glass": "clear_glass", "sill": "granite_black", "threshold": "granite_black"},
    "furniture": {},  # per item key: {"material_<role>": finish id}, e.g. {"bed": {"material_frame": "teak"}}
}


def _openings(W, D):
    return [
        {"id": "D1", "kind": "door", "type": "flush", "wall": "W", "offset": D - 1000, "width": 900, "height": 2100},
        {"id": "W1", "kind": "window", "type": "sliding", "wall": "E", "offset": 2000, "width": 1500, "height": 1200, "sill": 900,
         "mesh": True},
        {"id": "W2", "kind": "window", "type": "casement", "wall": "S", "offset": 3500, "width": 900, "height": 1200, "sill": 900},
        {"id": "W3", "kind": "window", "type": "fixed", "wall": "N", "offset": 700, "width": 900, "height": 600, "sill": 1500},
    ]


def _furniture(W, D, kit, py):
    bw, bd = kit.size("bed")
    sw, sd = kit.size("bedside")
    x0 = (3400 - (bw + 2 * sw)) / 2  # bed and bedsides centred on the baseline 3400 mm partition run (positions kept)
    tw, _ = kit.size("tv_unit")
    aw, _ = kit.size("armchair", 270)
    ww, wd = kit.size("wardrobe")
    dw, dd = kit.size("dresser")
    return [("bed", x0 + sw, py - bd, 0), ("bedside", x0, py - sd, 0), ("bedside", x0 + sw + bw, py - sd, 0),
            ("tv_unit", x0 + sw + (bw - tw) / 2, 0, 180), ("armchair", W - aw, 200, 270),
            ("wardrobe", 0, D - wd, 0), ("dresser", ww + 600, D - dd, 0)]


PAIRS = {frozenset({"bed", "bedside"}): 0, frozenset({"bedside"}): 0}


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class _Kit(I._Kit):
    """Furniture generator cache with per-item material overrides from the spec."""

    def __init__(self, lod, overrides):
        super().__init__(lod)
        self.overrides = overrides

    def get(self, key):
        if key not in self.made and key in self.overrides:
            from .furniture.catalog import generate, tree_bounds

            template, params = I.GENERATED[key]
            r = generate(template, {**params, **self.overrides[key]}, self.lod)
            r["bounds"] = tree_bounds(r["tree"])
            self.made[key] = r
        return super().get(key)


def demo_room(data=None):
    data = data or {}
    spec = _merge(SPEC, {k: v for k, v in data.items() if k in SPEC})
    std = load_standards("india")[0]
    a = std["architecture"]
    w, d, h = ROOM["width_mm"], ROOM["depth_mm"], ROOM["height_mm"]
    tw = A.thicknesses({"walls_mm": spec["walls_mm"]}, ROOM["wall_mm"])
    ox0, oy0 = tw["W"], tw["S"]
    W, D = w - tw["W"] - tw["E"], d - tw["S"] - tw["N"]
    mats = spec["materials"]
    for k, v in list(mats.items()) + [("skirting", spec["skirting"]["material"]), ("cornice", spec["cornice"]["material"])]:
        if v is not None and v not in FINISHES:
            raise ValueError(f"{k}: unknown finish {v!r}")
    if spec["detail"] not in ("construction", "finish"):
        raise ValueError("detail must be 'construction' or 'finish'")
    r = A.room_operations({**ROOM, "walls": WALLS, "walls_mm": tw, "openings": _openings(W, D),
                           "wall_finish": spec["wall_finish"], "materials": {k: v for k, v in mats.items() if v}})
    ops, room = r["operations"], r["room"]
    ops[0]["material"] = FINISHES["rcc"]  # floor slab; the flooring is the material of its top face
    ops[0]["face_finish"] = {"normal": [0, 0, 1], "material": FINISHES[mats["flooring"]]}
    ops[0]["quantity"] = {"value": round(W * D / 1e6, 3), "unit": "m2", "basis": "calculated", "note": "flooring area inside the walls"}
    sched = []  # D1 schedule lines: modelled / calculated / estimated / schedule only

    def solid(name, category, mesh, mat, note, qty=None, face=None, at=(0, 0, 0)):
        op = {"op": "solid", "name": name, "category": category, "mesh": mesh.data(), "merge": True,
              "at": [round(ox0 + at[0], 3), round(oy0 + at[1], 3), at[2]], "rot": 0, "material": FINISHES[mat], "note": note}
        if qty:
            op["quantity"] = qty
        if face:
            op["face_finish"] = {"normal": face[0], "material": FINISHES[face[1]]}
        ops.append(op)

    def item(name, tree, category, kind, qty=None):
        it = {"type": "part", "category": category, "kind": kind, "schedule": schedule(tree, std)}
        if qty:
            it["quantity"] = qty
        ops.append({"op": "furniture", "tree": tree, "name": name, "at": [ox0, oy0, 0], "rot": 0,
                    "tag": "AI Lighting & Electrical" if kind in ("lighting", "electrical") else "AI Ceiling", "item": it})

    # ---- partition: board / stud zone / board, cut by its door ----------------------------------------------------
    pt = spec["partition"]
    py, pth, pb = pt["y"], pt["thickness"], pt["board_mm"]
    pdoor = pt.get("door")
    holes = []
    if pdoor:
        px0, px1 = pdoor["offset"] - pdoor["width"] / 2, pdoor["offset"] + pdoor["width"] / 2
        if px0 < 100 or px1 > W - 100 or pdoor["height"] > CEILING_MM - 100:
            raise ValueError("partition door does not fit the partition")
        holes = [(px0, px1, 0, pdoor["height"])]
    for name, y0, y1, mat, face in (("Partition board south", 0, pb, None, pt["south"]), ("Partition stud zone", pb, pth - pb, "gypsum", None),
                                    ("Partition board north", pth - pb, pth, None, pt["north"])):
        mesh = g.translate(g.wall(W, y1 - y0, CEILING_MM, holes), 0, y0, 0)
        area = round((W * CEILING_MM - sum((x1 - x0) * (z1 - z0) for x0, x1, z0, z1 in holes)) / 1e6, 3)
        if face:
            fk = A.FINISH_TYPES[face["finish"]][0]
            solid(name, "Wall - Gypsum partition", mesh, "gypsum", f"12.5 mm gypsum board; face: {fk}",
                  {"value": area, "unit": "m2", "basis": "calculated"}, ([0, -1, 0] if y0 == 0 else [0, 1, 0], face["material"]), (0, py, 0))
        else:
            solid(name, "Wall - Gypsum partition", mesh, mat, "75 mm GI stud + insulation zone (studs not modelled individually)",
                  {"value": round(g.volume(mesh) / 1e9, 4), "unit": "m3", "basis": "modelled"}, at=(0, py, 0))
    if pdoor and pdoor.get("type") == "flush":
        tree = O.door("flush", px0, px1, pdoor["height"], pth, a, mats, swing=pdoor.get("swing", "in"))
        ops.append({"op": "furniture", "tree": tree, "name": f"D2 - {tree['name']}", "at": [ox0, oy0 + py, 0], "rot": 0, "tag": "AI Openings",
                    "item": {"type": "opening", "kind": "door", "template": "flush", "status": "prototype",
                             "opening": {"id": "D2", "kind": "door", "type": "flush", "wall": "partition", "offset": pdoor["offset"],
                                         "width": pdoor["width"], "height": pdoor["height"]},
                             "schedule": schedule(tree, std)}})

    # ---- furniture: unchanged plan, checked against the partition, door / window zones and each other ------------------
    kit = _Kit(int(data.get("lod", 2)), spec["furniture"])
    zones = I._keep_clear(room["openings"], W, D)
    if pdoor:  # the partition door swing must stay clear too (into the dressing area, or into the bedroom)
        sgn = 1 if pdoor.get("swing", "in") == "in" else -1
        zr = (px0, py + pth, px1, py + pth + pdoor["width"]) if sgn > 0 else (px0, py - pdoor["width"], px1, py)
        zones.append(({"id": "D2", "kind": "door"}, zr, (0.0, pdoor["height"])))
    obstacles = [("partition", (0, py, W, py + pth))]
    placed, warnings, items, foot = [], [], [], []
    for key, x, y, rot in _furniture(W, D, kit, py):
        fw, fd = kit.size(key, rot)
        rect = (x, y, x + fw, y + fd)
        res = kit.get(key)
        lo, hi = res["bounds"]
        problems = []
        if x < -0.5 or y < -0.5 or rect[2] > W + 0.5 or rect[3] > D + 0.5:
            problems.append("outside the room")
        problems += [f"overlaps the {n}" for n, o in obstacles if I._gap(o, rect) < -0.5]
        problems += [f"blocks {o['id']}" for o, z_rect, z in zones if I._gap(z_rect, rect) < -0.5 and lo[2] < z[1] and hi[2] > z[0]]
        problems += [f"too close to {p}" for p, pr in placed if I._gap(pr, rect) < PAIRS.get(frozenset({p, key}), I.CLEARANCE_MM) - 0.5]
        if problems:
            warnings.append(f"{res['name']} skipped: {', '.join(problems)}")
            continue
        placed.append((key, rect))
        foot.append(((rect[0], rect[1], lo[2]), (rect[2], rect[3], hi[2])))
        ops.append(I._generated_op(res, x, y, rot, (ox0, oy0)))
        items.append({"name": res["name"], "template": res["template"], "rect": [round(c, 1) for c in rect], "top": hi[2]})

    # ---- skirting and cornice -------------------------------------------------------------------------------------
    part = [{"y": py, "thickness": pth}]
    doors = [("x", 0, (D - 1000 - 450, D - 1000 + 450))]  # D1 on the west wall (interior y range)
    if pdoor:
        doors += [("y", py, (px0, px1)), ("y", py + pth, (px0, px1))]
    sk, sk_line = Dt.skirting(W, D, part, spec["skirting"], doors, foot, spec["skirting"]["material"])
    for name, mesh in sk:
        solid(name, "Skirting", mesh, spec["skirting"]["material"], sk_line["item"])
    sched.append({"category": "Skirting", "item": sk_line["item"], "quantity": sk_line["length_m"], "unit": "m", "basis": "modelled",
                  "material": FINISHES[sk_line["material"]]["name"]})
    co, co_line = Dt.cornice(W, D, part, spec["cornice"], CEILING_MM, spec["cornice"]["material"])
    for name, mesh in co:
        solid(name, "Cornice", mesh, spec["cornice"]["material"], co_line["item"])
    sched.append({"category": "Cornice", "item": co_line["item"], "quantity": co_line["length_m"], "unit": "m", "basis": "modelled",
                  "material": FINISHES[co_line["material"]]["name"]})

    # ---- ceilings, lights in them, framing above them -------------------------------------------------------------
    cmat = mats["ceiling"]
    seam = py + pth / 2  # the two ceiling zones meet over the partition top
    zones_c = {"bedroom": (0, 0, W, seam), "dressing": (0, seam, W, D)}
    down = [(1000, 300), (2270, 300), (3540, 300), (1000, 3750), (2270, 3750), (3540, 3750), (300, 1350), (300, 2400),
            (W - 300, 1700), (W - 300, 2700)]
    spots = [(450, 4700), (1350, 4700)]
    pocket = (2300, 4825, 3500, 4875)
    hs = 38
    ceiling_parts, obstacles_c, leds = [], [], []
    for zone, rect in zones_c.items():
        cs = spec["ceilings"][zone]
        pts = [(x, y, hs) for x, y in (down if zone == "bedroom" else spots)]
        pk = [pocket] if zone == "dressing" else []
        parts_z, obs, led = Dt.ceiling(rect, cs["design"], CEILING_MM, CEILING_T, cs.get("ring_mm", 600), pts, pk)
        ceiling_parts += [(zone, n, m) for n, _, m in parts_z]
        obstacles_c += obs
        leds += led
    total_board = 0.0
    for zone, n, m in ceiling_parts:
        area = round(g.volume(m) / CEILING_T / 1e6, 3)
        total_board += area
        solid(f"{n} ({zone})", f"Ceiling - Gypsum false ceiling ({spec['ceilings'][zone]['design']})", m, cmat,
              "12.5 mm gypsum board", {"value": area, "unit": "m2", "basis": "calculated", "note": "board area (one face)"})
    fittings = []  # (name, tree, kind)
    for x, y in down:
        fittings.append(("Downlight", Dt.downlight(x, y, CEILING_MM), "lighting"))
    for x, y in spots:
        fittings.append(("Spotlight", Dt.downlight(x, y, CEILING_MM, square=True, label="Spotlight (adjustable)"), "lighting"))
    fittings.append(("Profile light", Dt.profile_light(pocket[0], pocket[2], (pocket[1] + pocket[3]) / 2, CEILING_MM), "lighting"))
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
    fittings.append(("Pendant light", Dt.pendant(W - 450, 660, CEILING_MM, 1000), "lighting"))
    for x, y, z in ((673, 3785, 0), (2727, 3785, 0)):
        top = next((i["top"] for i in items if i["template"] == "bedside" and abs((i["rect"][0] + i["rect"][2]) / 2 - x) < 5), None)
        if top is not None:
            fittings.append(("Bedside lamp", Dt.table_lamp(x, y, top), "lighting"))
    fittings.append(("Wall light", Dt.wall_light(("x", 0, 1), 2600, 1800), "lighting"))
    fittings.append(("Wall light", Dt.wall_light(("y", py + pth, 1), 2100, 1800), "lighting"))
    plates = [("Switchboard - entrance", ("x", 0, 1), 420, 1150, 4, "lights, fan, 1 socket"),
              ("Switchboard - bedside left", ("y", py, -1), 300, 700, 4, "light switches + 2 sockets"),
              ("Switchboard - bedside right", ("y", py, -1), 3150, 700, 4, "light switches + 2 sockets"),
              ("Switchboard - dressing", ("y", py + pth, 1), 4460, 1150, 2, "lights"),
              ("TV point", ("y", 0, 1), 1700, 1050, 4, "TV, data, 2 sockets"),
              ("AC point", ("x", 0, 1), 2550, 2200, 2, "AC socket 16 A"),
              ("Socket - dressing", ("y", D, -1), 2100, 300, 2, "1 socket")]
    for name, face, along, z, modules, what in plates:
        fittings.append((name, Dt.plate_on_wall(name, face, along, z, modules, what), "electrical"))
    jb_points = down + spots + [(W - 450, 660), (pocket[0] + 150, 4850), (pocket[2] - 150, 4850)]
    for x, y in jb_points:
        fittings.append(("Ceiling junction box", Dt.junction_box(x, y, ROOM["height_mm"]), "electrical"))
    for name, tree, kind in fittings:
        item(name, tree, "Lighting" if kind == "lighting" else "Electrical", kind)
    counts = {}
    for name, _, kind in fittings:
        counts[(name, kind)] = counts.get((name, kind), 0) + 1
    for (name, kind), n in sorted(counts.items()):
        sched.append({"category": "Lighting" if kind == "lighting" else "Electrical", "item": name, "quantity": n, "unit": "no.",
                      "basis": "modelled"})
    sched.append({"category": "Electrical", "item": "Wiring, conduits, circuits and DB", "quantity": None, "unit": "",
                  "basis": "schedule only", "note": "not designed: needs an electrical layout by a qualified designer"})

    # GI suspension framing (construction-detail level)
    fobst = obstacles_c + list(leds)
    for _, tree, _ in fittings:  # fitting bodies and junction boxes above the boards are obstacles for the framing
        from .furniture.catalog import world_meshes

        for _, vs, _ in world_meshes(tree):
            lo = [min(v[i] for v in vs) for i in range(3)]
            hi = [max(v[i] for v in vs) for i in range(3)]
            if hi[2] > CEILING_MM + CEILING_T:
                fobst.append((tuple(lo), tuple(hi)))
    if spec["detail"] == "construction":
        top = CEILING_MM + CEILING_T
        regions = []
        bed = spec["ceilings"]["bedroom"]
        if bed["design"] == "flat":
            regions.append(("bedroom", zones_c["bedroom"], [(x - hs, y - hs, x + hs, y + hs) for x, y in down], top, True))
        else:
            ring = bed.get("ring_mm", 600)
            hole = (ring, ring, W - ring, seam - ring)
            regions.append(("bedroom band", zones_c["bedroom"], [hole] + [(x - hs, y - hs, x + hs, y + hs) for x, y in down], top, True))
            pan = next(b for b in obstacles_c if abs(b[1][2] - b[0][2] - CEILING_T) < 0.01)  # the raised panel
            regions.append(("raised panel", (pan[0][0], pan[0][1], pan[1][0], pan[1][1]), [], pan[1][2], False))
        regions.append(("dressing", zones_c["dressing"], [(x - hs, y - hs, x + hs, y + hs) for x, y in spots] + [pocket], top, True))
        totals = {}
        for rname, region, rh, btop, sides in regions:
            obs = [b for b in fobst if not (rname == "raised panel" and abs(b[0][2] - btop + CEILING_T) < 0.01)]
            members, lengths = Dt.framing(region, rh, btop, ROOM["height_mm"], obs, sides)
            kids = [P.node(n, [(m, False)], role="framing", material=FINISHES["gi_steel"]) for n, m in members]
            for k, v in lengths.items():
                totals[k] = totals.get(k, 0) + v
            tree = P.node(f"GI framing - {rname}", children=kids, role="framing")
            item(f"GI framing - {rname}", tree, "Ceiling - GI suspension framing", "framing")
            # framing members are obstacles for the next region's hangers
            for _, m in members:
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
    sched.append({"category": "Flooring", "item": FINISHES[mats["flooring"]]["name"], "quantity": ops[0]["quantity"]["value"],
                  "unit": "m2", "basis": "calculated", "note": "inside the walls; under furniture included"})
    solid("Roof slab", "Slab (RCC, visual)", g.box(-ox0, -oy0, 0, w - ox0, d - oy0, SLAB_MM), "rcc", A.VISUAL, at=(0, 0, h))

    # wall finish areas (calculated from the layer geometry)
    for o in ops:
        q = o.get("quantity")
        if o["op"] != "solid" or not q or q["unit"] != "m2" or o["category"].startswith("Ceiling"):
            continue
        if o["category"].startswith(("Plaster", "Finish")):
            sched.append({"category": o["category"], "item": o["name"], "quantity": q["value"], "unit": "m2", "basis": "calculated",
                          "material": o["material"]["name"], "note": "face area net of openings; reveals not included"})
        fin = o.get("face_finish")
        if fin and o["name"] != "Floor":  # paint / wallpaper: the exposed face of a plaster layer or gypsum board
            sched.append({"category": f"Finish - {fin["material"]["category"]}", "item": f"{fin["material"]["name"]} on {o["name"]}",
                          "quantity": q["value"], "unit": "m2", "basis": "calculated", "material": fin["material"]["name"],
                          "note": "face area net of openings; reveals not included"})
    room.update({"demo": True, "partition": {"y": py, "thickness": pth, "door": pdoor}, "ceiling_mm": CEILING_MM, "slab_mm": SLAB_MM,
                 "detail": spec["detail"], "ceilings": spec["ceilings"]})
    return {"operations": ops, "room": room, "items": items, "warnings": warnings, "schedule": sched,
            "spec": {k: spec[k] for k in ("walls_mm", "wall_finish", "partition", "skirting", "cornice", "ceilings", "detail", "materials")}}
