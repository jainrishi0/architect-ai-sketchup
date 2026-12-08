"""AI9-M1: documents from the built model (`cad_house.build` output): schedules, a BOQ in which every quantity says
how it was obtained, and exports that are re-opened and checked after writing.

    schedules(out)                  -> {rooms, finishes, lighting, openings, electrical, hardware}
    boq(out, wastage=None)          -> [{section, item, unit, qty, wastage, order_qty, basis, note}]
    export(out, folder, wastage=None, units="mm") -> {files: {...}, checks: [...]}

Basis of a quantity: "measured" (summed from the model's geometry), "calculated" (from measured values by a stated
rule), "schedule" (counted items: doors, fittings), "estimated" (no geometry; a stated assumption). Wastage
percentages are configurable; the defaults are common trade allowances, marked as assumptions in the BOQ.
The DXF plans are drawn from the model: wall footprints, room outlines with names and areas, opening tags and
overall dimensions, on separate layers; labels are moved apart where they would overlap.
"""

import collections
import csv
import math
import os
import zipfile
from xml.sax.saxutils import escape

from .furniture import geom as g
from .furniture.catalog import world_meshes

WASTAGE = {"flooring": 0.05, "wall finish": 0.0, "paint": 0.0, "tile": 0.08, "ceiling": 0.05, "skirting": 0.05}
FITTINGS = ("Downlight", "Pendant", "Linear light", "Track light", "Wall light", "Cove LED", "Under-cabinet light", "Table lamp", "Floor lamp")


def _room(op):
    for p in op.get("path") or []:
        if p.get("room_id"):
            return p["room_id"]
    return None


def _meshes(op):
    """(vertices, faces, material id) of an operation in world coordinates."""
    rot, at = math.radians(op.get("rot") or 0), op.get("at") or [0, 0, 0]
    c, s = math.cos(rot), math.sin(rot)

    def w(v):
        return [v[0] * c - v[1] * s + at[0], v[0] * s + v[1] * c + at[1], v[2] + at[2]]
    if op.get("mesh"):
        yield [w(v) for v in op["mesh"]["v"]], op["mesh"]["f"], (op.get("material") or {}).get("id")
    if op.get("tree"):
        for n, vs, f in world_meshes(op["tree"]):
            yield [w(v) for v in vs], f, (n.get("material") or {}).get("id") or (op.get("material") or {}).get("id")


def _area(vs, fs):
    m = g.Mesh()
    m.v, m.f = vs, fs
    return g.area(m)


def _volume(vs, fs):
    m = g.Mesh()
    m.v, m.f = vs, fs
    return abs(g.volume(m))


def _finish_name(mid):
    from .furniture.finishes import FINISHES
    return FINISHES[mid]["name"][3:] if mid in FINISHES else (mid or "unassigned")


def schedules(out):
    ops, rep = out["operations"], out["report"]
    rooms = {r["id"]: r for r in rep.get("rooms", [])}
    per = collections.defaultdict(lambda: {"floor": None, "walls": collections.Counter(), "ceiling": None, "lights": collections.Counter(),
                                           "skirting": False, "rails": False})
    fin = collections.defaultdict(lambda: {"area": 0.0, "rooms": set(), "kind": None})
    for o in ops:
        rid = _room(o)
        nm = o["name"]
        cat = o.get("category") or (o.get("item") or {}).get("category") or ""
        if nm.startswith("Floor finish") and rid:
            per[rid]["floor"] = cat.replace("Floor finish - ", "")
            q = o.get("quantity") or (o.get("item") or {}).get("quantity") or {}
            key = ("flooring", cat.replace("Floor finish - ", "").split(" (")[0])
            fin[key]["area"] += q.get("value") or 0.0
            fin[key]["rooms"].add(rid)
            fin[key]["basis"] = "measured"
        elif nm.startswith("Wall finish") and rid:
            for vs, fs, mid in _meshes(o):
                a = _area(vs, fs) / 2 / 1e6  # a 6 mm lining: its two broad faces dominate; the room-side face is half
                per[rid]["walls"][_finish_name(mid)] += a
                key = ("wall finish", _finish_name(mid))
                fin[key]["area"] += a
                fin[key]["rooms"].add(rid)
        elif nm.startswith("Ceiling") and rid and not nm.startswith("Ceiling slats"):
            per[rid]["ceiling"] = cat
        elif nm.startswith("Skirting") and rid:
            per[rid]["skirting"] = True
        elif nm.startswith("Wall rails") and rid:
            per[rid]["rails"] = True
        kind = next((f for f in FITTINGS if nm.startswith(f)), None)
        if kind and rid:
            per[rid]["lights"][kind] += 1
    room_rows = []
    for rid, r in rooms.items():
        p = per[rid]
        room_rows.append({"room": rid, "name": r.get("name") or r["type"], "type": r["type"], "storey": r["storey"], "area_m2": r["area_m2"],
                          "floor": p["floor"] or "-", "floor_pattern": (rep.get("floor_patterns") or {}).get(rid, "-"),
                          "walls": ", ".join(f"{k} {v:.1f} m2" for k, v in p["walls"].most_common()) or "-",
                          "ceiling": p["ceiling"] or "-", "skirting": "yes" if p["skirting"] else "no", "rails": "yes" if p["rails"] else "no",
                          "lights": ", ".join(f"{v} {k.lower()}" for k, v in sorted(p["lights"].items())) or "-"})
    finishes = [{"surface": k[0], "finish": k[1], "area_m2": round(v["area"], 2), "rooms": ", ".join(sorted(v["rooms"])),
                 "basis": "measured"} for k, v in sorted(fin.items())]
    lighting = [{"room": rid, "fitting": k, "qty": n, "basis": "schedule"} for rid in sorted(per) for k, n in sorted(per[rid]["lights"].items())]
    openings = [dict(r) for r in rep.get("schedule", [])]
    return {"rooms": room_rows, "finishes": finishes, "lighting": lighting, "openings": openings,
            "electrical": _electrical(out, rooms, per, openings), "hardware": _hardware(out)}


HABITABLE = ("bedroom", "living", "dining", "study", "family", "theatre")
LAMPS = ("Table lamp", "Floor lamp")  # plugged in: served by a socket, not a light point


def _doors_of(rooms, openings):
    """{room id: [door refs]}: the rooms either side of each door, found by probing just past both wall faces across
    the wall (along the wall the probes stay in the opening, inside no room)."""
    from shapely.geometry import Point, Polygon
    polys = {rid: Polygon(r["outline"]) for rid, r in rooms.items() if len(r.get("outline") or []) >= 3}
    out = collections.defaultdict(list)
    for o in openings:
        if o.get("kind") != "door" or not o.get("centre"):
            continue
        (x, y), d = o["centre"][:2], (o.get("wall_mm") or 150) / 2 + 60

        def at(px, py):
            return next((rid for rid, poly in polys.items() if rooms[rid].get("storey") == o.get("storey") and poly.contains(Point(px, py))), None)
        for a, b in ((at(x - d, y), at(x + d, y)), (at(x, y - d), at(x, y + d))):
            if a != b:
                out.update({r: out[r] + [o["ref"]] for r in (a, b) if r})
                break
    return out


def _electrical(out, rooms, per, openings):
    """AI9: the electrical points schedule. Light points are counted from the model; switchboards and sockets are placed
    by the knowledge base's rules, each row naming its rule and basis. Not a circuit design: wiring, circuits, loads and
    the distribution board are for a qualified electrical designer (stated in the last row)."""
    import re
    from . import knowledge as K
    sw_h = K.value("elec.switch_height") or [1200, 1350]
    hab = (K.value("elec.sockets_per_room") or [4, 6])[0]
    spacing = K.value("kitchen.socket_spacing") or 1200
    doors = _doors_of(rooms, openings)
    counter = collections.Counter()
    for o in out["operations"]:
        m = re.match(r"Kitchen base cabinet (\d+) mm", o["name"])
        if m and _room(o):
            counter[_room(o)] += int(m.group(1))
    rows = []

    def row(rid, point, qty, height, rule, basis, note=""):
        if qty:
            rows.append({"room": rid, "name": rooms[rid].get("name") or rooms[rid]["type"], "point": point, "qty": qty,
                         "height_mm": height, "rule": rule, "basis": basis, "note": note})
    for rid in sorted(rooms):
        t = rooms[rid]["type"]
        lights = sum(n for k, n in per[rid]["lights"].items() if k not in LAMPS)
        row(rid, "Light point (ceiling or wall fitting)", lights, "-", "-", "schedule", "one per fitting in the model")
        nd = len(doors.get(rid, []))
        if lights or nd:
            row(rid, "Switchboard (modular, beside the door)", max(1, nd), f"{sw_h[0]}-{sw_h[1]} to centre", "elec.switch_height", "rule",
                ("2-way (or intermediate) switching between the doors" if nd > 1 else "one by the entrance") + (f"; doors {', '.join(doors[rid])}" if nd else "; open room: by its main approach"))
        if t in HABITABLE:
            row(rid, "General socket 5/6 A", hab, "300", "elec.sockets_per_room", "rule", "the rule's lower bound; sockets follow the furniture plan")
            if t in ("bedroom", "living", "study"):
                row(rid, "Power socket 16 A (AC unit)", 1, "2100", "-", "estimated", "assumption: one split AC per habitable room; confirm")
        elif t == "kitchen":
            run = counter.get(rid, 0)
            row(rid, "Counter socket 6/16 A", max(2, math.ceil(run / spacing)) if run else 2, "1100", "kitchen.socket_spacing",
                "calculated" if run else "estimated", (f"{run} mm of base cabinets / {spacing} mm (an international reference spacing)" if run
                                                       else "no counter in the model: assumption"))
            row(rid, "Appliance point 16 A (hob, chimney, refrigerator, microwave)", 4, "-", "-", "estimated", "assumption: the usual Indian kitchen set; confirm with the appliance list")
        elif t == "bathroom":
            row(rid, "Geyser point 16 A", 1, "1800", "-", "estimated", "assumption: one water heater per bathroom")
            row(rid, "Exhaust fan point", 1, "2100", "-", "estimated", "assumption: wet rooms are mechanically vented")
        elif t == "utility":
            row(rid, "Washing machine point 16 A", 1, "1000", "-", "estimated", "assumption")
    if rows:
        rows.append({"room": "-", "name": "-", "point": "Wiring, circuits, loads, earthing and distribution board", "qty": 0, "height_mm": "-",
                     "rule": "elec.socket_heights", "basis": "not designed",
                     "note": "for a qualified electrical designer; the board not above 1800 mm (NBC 2016 Part 8)"})
    return rows


def electrical_points(out, storey, sched=None):
    """AI9: where the rule-placed electrical points of a storey go on its plan: [{kind, room, x, y}].
    A switchboard 150 mm past each door's edge, just inside the room (the side that is in the room; an open room gets
    one where its outline comes nearest a door); general sockets spread evenly round the room's outline, 100 mm in,
    none within 600 mm of a door. The points without a rule-based position (AC, appliances, geyser) are scheduled only."""
    from shapely.geometry import Point, Polygon
    sched = sched if sched is not None else schedules(out)["electrical"]
    rooms = {r["id"]: r for r in out["report"].get("rooms", []) if r["storey"] == storey and len(r.get("outline") or []) >= 3}
    openings = [o for o in out["report"].get("schedule", []) if o.get("storey") == storey]
    doors = {o["ref"]: o for o in openings if o.get("kind") == "door" and o.get("centre")}
    of = _doors_of(rooms, openings)
    pts = []
    for row in sched:
        rid = row["room"]
        if rid not in rooms:
            continue
        poly = Polygon(rooms[rid]["outline"]).buffer(0)
        poly = max(getattr(poly, "geoms", [poly]), key=lambda q: q.area)  # a room the outline splits: its main part
        inner = poly.buffer(-100)
        inner = max(getattr(inner, "geoms", [inner]), key=lambda q: q.area) if not inner.is_empty else inner  # a narrow neck: the larger side
        if row["point"].startswith("Switchboard"):
            refs = of.get(rid) or []
            for ref in refs:
                o = doors[ref]
                (x, y), d = o["centre"][:2], (o.get("wall_mm") or 150) / 2 + 100
                along = (0, 1) if any(poly.contains(Point(x + sx * d, y)) for sx in (-1, 1)) else (1, 0)  # the wall runs across the probe
                spot = None
                for sa in (1, -1):
                    for sx in (-1, 1):
                        ax, ay = along
                        cx, cy = x + sa * ax * (o["width_mm"] / 2 + 150) + sx * ay * d, y + sa * ay * (o["width_mm"] / 2 + 150) + sx * ax * d
                        if poly.contains(Point(cx, cy)):
                            spot = spot or (cx, cy)
                if spot:
                    pts.append({"kind": "switchboard", "room": rid, "x": spot[0], "y": spot[1]})
            if not refs:
                near = min(doors.values(), key=lambda o: poly.exterior.distance(Point(o["centre"][:2])), default=None)
                p = inner.exterior.interpolate(inner.exterior.project(Point(near["centre"][:2]))) if near and not inner.is_empty else poly.representative_point()
                pts.append({"kind": "switchboard", "room": rid, "x": p.x, "y": p.y})
        elif row["point"].startswith("General socket") and not inner.is_empty:
            ring = inner.exterior
            free = [t for t in range(0, int(ring.length), 100)
                    if all(math.dist(ring.interpolate(t).coords[0], doors[r]["centre"][:2]) > 600 for r in of.get(rid, []))]
            n = row["qty"]
            for k in range(n):
                if free:
                    p = ring.interpolate(free[int((k + 0.5) * len(free) / n)])
                    pts.append({"kind": "socket", "room": rid, "x": p.x, "y": p.y})
    return pts


def _hardware(out):
    """AI9: the hardware schedule: every hardware line in the model's bills (doors, windows, joinery, furniture),
    summed per category and item; `modelled` says whether the item is also geometry. Lighting trees are left out:
    their fittings are in the lighting schedule."""
    tot = collections.defaultdict(lambda: {"qty": 0.0, "modelled": False, "rooms": set(), "note": ""})

    def walk(n, cat, rid):
        for b in n.get("bom") or []:
            if b.get("type") == "hardware":
                t = tot[(cat, b["item"])]
                t["qty"] += b.get("qty") or 0
                t["modelled"] |= bool(b.get("modelled"))
                t["note"] = t["note"] or b.get("note") or ""
                if rid:
                    t["rooms"].add(rid)
        for k in n.get("children") or []:
            walk(k, cat, rid)
    for o in out["operations"]:
        tag = o.get("tag") or ""
        if o.get("tree") and "Lighting" not in tag:
            walk(o["tree"], tag.replace("AI ", "") or "Other", _room(o))
    return [{"category": c, "item": i, "qty": round(v["qty"], 2), "unit": "m" if "(m)" in i else "no.",
             "modelled": "yes" if v["modelled"] else "no (schedule only)", "rooms": ", ".join(sorted(v["rooms"])) or "-",
             "basis": "schedule", "note": v["note"]} for (c, i), v in sorted(tot.items())]


def wall_strips(op):
    """(thickness, plan area, top, foot) in mm of each solid of a wall operation, from its top faces."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    for vs, fs, _ in _meshes(op):
        top = max(v[2] for v in vs)
        plan = unary_union([Polygon([vs[i][:2] for i in f]) for f in fs if len(f) >= 3 and all(abs(vs[i][2] - top) < 0.5 for i in f)
                            and Polygon([vs[i][:2] for i in f]).area > 0])
        A, Pm = plan.area, plan.length
        if A > 0:
            # strip width from area and perimeter (as WAL-002)
            yield (Pm - math.sqrt(max(Pm * Pm - 16 * A, 0.0))) / 4, A, top, min(v[2] for v in vs)


def wall_layers(out, system=None):
    """AI7: the masonry walls' build-up quantities: each wall solid's length and height from its geometry, its system
    the owner's choice (`system`) or the usual one for its drawn thickness (wall_systems.classify)."""
    from . import wall_systems as WS
    walls = collections.defaultdict(list)
    for o in out["operations"]:
        if not (o.get("category") or "").startswith("Wall - Masonry"):
            continue
        for t, A, top, foot in wall_strips(o):
            s = system or WS.classify(t)
            try:
                WS.layers(s, t)
                tt = t
            except ValueError:  # a junction piece or stub thinner than the system: counted at the system's own build-up
                tt = None
            walls[s].append({"system": s, "thickness": tt, "length": A / t, "height": top - foot})
    rows = []
    for s, ws in sorted(walls.items()):
        rows += [dict(q, system=s) for q in WS.quantities(ws)]
    return rows


def boq(out, wastage=None, wall_system=None):
    w = dict(WASTAGE, **(wastage or {}))
    sch = schedules(out)
    rows = []

    def row(section, item, unit, qty, basis, waste_key=None, note=""):
        wf = w.get(waste_key, 0.0) if waste_key else 0.0
        rows.append({"section": section, "item": item, "unit": unit, "qty": round(qty, 2), "wastage": f"{wf:.0%}" if waste_key else "-",
                     "order_qty": round(qty * (1 + wf), 2), "basis": basis,
                     "note": note + ("; wastage is a trade allowance (assumption, configurable)" if waste_key and wf else "")})
    for f in sch["finishes"]:
        key = "flooring" if f["surface"] == "flooring" else "wall finish"
        if any(w_ in f["finish"] for w_ in ("Tile", "Porcelain", "Marble", "Granite")):
            key = "tile"  # cut tiles and stone: the tile allowance, floor or wall
        row("Finishes", f"{f['surface'].capitalize()}: {f['finish']}", "m2", f["area_m2"], "measured", key, f"rooms {f['rooms']}")
    ceil, skirt = collections.Counter(), 0.0
    for o in out["operations"]:
        nm = o["name"]
        if nm.startswith("Ceiling") and not nm.startswith(("Ceiling slats", "Ceiling beams", "Ceiling baffles")) and _room(o):
            cat = o.get("category") or (o.get("item") or {}).get("category") or "Ceiling"
            for vs, fs, _ in _meshes(o):
                if (o.get("item") or {}).get("category", "").endswith("framing"):
                    continue
                ceil[cat] += _area(vs, fs) / 2 / 1e6  # a thin board or paint layer: the room face is half its surface
        elif nm.startswith("Skirting"):
            for vs, _, _ in _meshes(o):  # one run per mesh: its length is the longer plan extent
                xs, ys = [v[0] for v in vs], [v[1] for v in vs]
                skirt += max(max(xs) - min(xs), max(ys) - min(ys)) / 1000
    for k, v in sorted(ceil.items()):
        row("Ceilings", k, "m2", v, "measured", "ceiling")
    if skirt:
        row("Finishes", "Skirting", "m", skirt, "measured", "skirting", "runs as modelled (stopped at doors)")
    vols = collections.Counter()
    for o in out["operations"]:
        cat = o.get("category") or ""
        if cat.startswith(("Wall - Masonry", "Slab (RCC", "Lintel (RCC", "Column (RCC", "Beam (RCC")):
            vols[cat.split(" (")[0].split(" - ")[0] + (" (masonry)" if "Masonry" in cat else " (RCC, visual)")] += sum(_volume(vs, fs) for vs, fs, _ in _meshes(o)) / 1e9
    for k, v in sorted(vols.items()):
        row("Structure (visual, not a structural design)", k, "m3", v, "measured", None, "net volume of the modelled solids, openings deducted")
    for q in wall_layers(out, wall_system):
        unit, qty = ("m3", q["volume_m3"]) if q["volume_m3"] >= 0.05 * q["area_m2"] else ("m2", q["area_m2"])  # blocks by volume, linings by area
        row("Wall systems (by layer)", f"{q['layer']}: {q['material']}", unit, qty, "calculated", None,
            f"{q['walls']} wall pieces; drawn thickness taken as the whole wall; system {q['system']}")
    kinds = collections.Counter(r["kind"] for r in sch["openings"])
    fam = collections.Counter((r["kind"], r["family"], r["width_mm"]) for r in sch["openings"])
    for (k, f_, wd), n in sorted(fam.items()):
        row("Openings", f"{k.capitalize()} - {f_}, {wd} mm", "no.", n, "schedule")
    lit = collections.Counter(r["fitting"] for r in sch["lighting"])
    for k, n in sorted(lit.items()):
        row("Lighting", k, "no.", sum(r["qty"] for r in sch["lighting"] if r["fitting"] == k), "schedule")
    import re
    furn = collections.Counter(re.sub(r"\s+\d+$", "", o["name"].split(" - ")[0]) for o in out["operations"]  # "Dining chair 3" -> one line
                               if (o.get("item") or {}).get("type") == "furniture" or (o.get("item") or {}).get("kind") == "furniture")
    for k, n in sorted(furn.items()):
        row("Furniture", k, "no.", n, "schedule")
    for e in sch["electrical"]:
        if e["qty"]:
            row("Electrical points (not a circuit design)", e["point"], "no.", e["qty"], e["basis"], None, f"{e['room']}; rule {e['rule']}")
    for h in sch["hardware"]:
        row("Hardware", f"{h['category']}: {h['item']}", h["unit"], h["qty"], "schedule", None, "modelled" if h["modelled"] == "yes" else "schedule only")
    stairs = [o for o in out["operations"] if o["name"].startswith("Staircase")]
    if stairs:
        row("Stairs", f"Staircase ({out['report'].get('stairs', {}).get('type', 'U')})", "no.", len(stairs), "schedule")
    if not kinds:
        pass
    return rows


# ---- exports ---------------------------------------------------------------------------------------------------------
def _csv(path, rows):
    if not rows:
        rows = [{"note": "nothing to schedule"}]
    keys = list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=keys)
        wr.writeheader()
        wr.writerows(rows)


def _xlsx(path, sheets):
    """A minimal Office Open XML workbook (inline strings), written with the standard library."""
    def col(i):
        s = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s

    def sheet_xml(rows):
        keys = list(rows[0]) if rows else ["note"]
        out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
        for ri, vals in enumerate([keys] + [[r.get(k, "") for k in keys] for r in rows], 1):
            cells = []
            for ci, v in enumerate(vals):
                ref = f"{col(ci)}{ri}"
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    cells.append(f'<c r="{ref}"><v>{v}</v></c>')
                else:
                    cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
            out.append(f'<row r="{ri}">{"".join(cells)}</row>')
        out.append("</sheetData></worksheet>")
        return "".join(out)
    names = list(sheets)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for i in range(len(names))) + "</Types>")
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(n[:31])}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                             for i in range(len(names))) + "</Relationships>")
        for i, n in enumerate(names):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", sheet_xml(sheets[n]))


def _wall_footprints(out, storey):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for o in out["operations"]:
        if not (o.get("category") or "").startswith("Wall - Masonry"):
            continue
        if not any(p.get("type") == "storey" and p.get("tag") == f"AI Storey - {storey}" for p in (o.get("path") or [])):
            continue
        for vs, fs, _ in _meshes(o):
            z0 = min(v[2] for v in vs)
            for f in fs:
                pts = [vs[i] for i in f]
                if len(pts) >= 3 and all(abs(p[2] - z0) < 0.5 for p in pts):
                    pg = Polygon([(p[0], p[1]) for p in pts]).buffer(0)
                    if pg.area > 1:
                        polys.append(pg)
    return unary_union(polys) if polys else None


def _grid_lines(out, storey, tol=150):
    """Structural grid from the modelled columns of a storey: column centres grouped into lines (within `tol`);
    numbered 1, 2, .. along x (vertical lines), lettered A, B, .. along y (horizontal lines)."""
    xs, ys = [], []
    for o in out["operations"]:
        if o["name"].startswith("Column ") and o["name"].endswith(f" - {storey}"):
            for vs, _, _ in _meshes(o):
                xs.append((min(v[0] for v in vs) + max(v[0] for v in vs)) / 2)
                ys.append((min(v[1] for v in vs) + max(v[1] for v in vs)) / 2)

    def group(vals):
        lines = []
        for v in sorted(vals):
            if lines and v - lines[-1][-1] <= tol:
                lines[-1].append(v)
            else:
                lines.append([v])
        return [sum(g_) / len(g_) for g_ in lines]
    return group(xs), group(ys)


def _annotate(msp, out, storey, bounds, label, dim):
    """AI9: the plan's annotation beyond names, areas, tags and overall sizes: the structural grid with bubbles and a
    grid dimension chain, the storey's finished floor level, a north arrow, a scale bar and a layer legend. Placed
    outside the building, through `label` so no text lies on another."""
    x0, y0, x1, y1 = bounds
    gx, gy = _grid_lines(out, storey)
    R = 350  # bubble radius
    for i, x in enumerate(gx):
        msp.add_line((x, y0 - 2400), (x, y1 + 600), dxfattribs={"layer": "S-GRID", "linetype": "CENTER"})
        msp.add_circle((x, y0 - 2400 - R), R, dxfattribs={"layer": "S-GRID"})
        label(str(i + 1), (x, y0 - 2400 - R), 300, "S-GRID-TEXT")
    for j, y in enumerate(gy):
        msp.add_line((x0 - 2400, y), (x1 + 600, y), dxfattribs={"layer": "S-GRID", "linetype": "CENTER"})
        msp.add_circle((x0 - 2400 - R, y), R, dxfattribs={"layer": "S-GRID"})
        label(chr(65 + j) if j < 26 else f"A{chr(65 + j - 26)}", (x0 - 2400 - R, y), 300, "S-GRID-TEXT")
    if len(gx) > 1:  # the grid dimension chain between the overall dimension and the bubbles
        for a, b in zip(gx, gx[1:]):
            msp.add_linear_dim(base=(a, y0 - 1800), p1=(a, y0), p2=(b, y0), dxfattribs={"layer": "S-GRID-DIMS"}, override=dict(dim, dimtxt=180)).render()
    ax = x1 + 2500  # annotation column to the right of the plan, top down
    z = next((s["z"] for s in out.get("storeys", []) if s["name"] == storey), 0.0)
    lvl = f"FFL {'+' if z >= 0 else '-'}{abs(z) / 1000:.3f}"
    msp.add_lwpolyline([(ax, y1 - 600), (ax + 300, y1 - 300), (ax - 300, y1 - 300)], close=True, dxfattribs={"layer": "A-ANNO"})
    label(lvl, (ax + 1300, y1 - 450), 250, "A-ANNO")
    ny = y1 - 2600  # north arrow: up the drawing (+y), the planner's frame
    msp.add_circle((ax, ny), 600, dxfattribs={"layer": "A-ANNO"})
    msp.add_lwpolyline([(ax, ny + 600), (ax + 250, ny - 400), (ax, ny - 150), (ax - 250, ny - 400)], close=True, dxfattribs={"layer": "A-ANNO"})
    label("N", (ax, ny + 950), 300, "A-ANNO")
    sy = ny - 1800  # scale bar: 0-5 m in 1 m blocks (the drawing is 1:1 in mm; plot at 1:100)
    for k in range(5):
        msp.add_lwpolyline([(ax + k * 1000, sy), (ax + (k + 1) * 1000, sy), (ax + (k + 1) * 1000, sy + 200), (ax + k * 1000, sy + 200)],
                           close=True, dxfattribs={"layer": "A-ANNO"})
    for k in (0, 1, 2, 5):
        label(str(k), (ax + k * 1000, sy - 300), 180, "A-ANNO")
    label("SCALE 1:100 (m)", (ax + 2500, sy + 550), 200, "A-ANNO")
    legend = [("A-WALL", "walls (masonry, cut)"), ("A-ROOM", "room outlines, names, areas"), ("A-DOOR-TAG", "door and window tags"),
              ("A-DIMS", "overall dimensions"), ("S-GRID-DIMS", "grid dimensions"), ("S-GRID", f"structural grid ({len(gx)} x {len(gy)} lines)"),
              ("A-ANNO", "level, north, scale"), ("E-POWER", "switchboards (box) and 6 A sockets (circle); other points: schedule")]
    ly = sy - 1100
    label("LEGEND", (ax + 2000, ly), 220, "A-ANNO")
    for k, (lay, what) in enumerate(legend):
        text = f"{lay}: {what}"
        label(text, (ax + len(text) * 150 * 0.31, ly - 400 * (k + 1)), 150, "A-ANNO")
    return {"grid": [len(gx), len(gy)], "level": lvl}


def _dxf(path, out, storey):
    import ezdxf
    from shapely.geometry import Point, Polygon, box
    doc = ezdxf.new("R2018", setup=True)
    doc.units = ezdxf.units.MM
    for name, colour in (("A-WALL", 7), ("A-ROOM", 8), ("A-ROOM-TEXT", 2), ("A-DOOR-TAG", 1), ("A-DIMS", 3), ("S-GRID", 4),
                         ("S-GRID-TEXT", 4), ("S-GRID-DIMS", 4), ("A-ANNO", 7), ("E-POWER", 6)):
        doc.layers.add(name, color=colour)
    msp = doc.modelspace()
    walls = _wall_footprints(out, storey)
    geoms = [] if walls is None else ([walls] if walls.geom_type == "Polygon" else list(walls.geoms))
    for pg in geoms:
        for ring in [pg.exterior, *pg.interiors]:
            msp.add_lwpolyline([(x, y) for x, y in ring.coords], close=True, dxfattribs={"layer": "A-WALL"})
    placed = []

    def label(text, at, h, layer):  # move down in steps until the text's box is clear of the others
        w = len(text) * h * 0.62
        x, y = at
        for _ in range(12):
            bb = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if not any(bb.intersects(p) for p in placed):
                break
            y -= h * 1.4
        placed.append(bb)
        msp.add_text(text, height=h, dxfattribs={"layer": layer}).set_placement((x, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    n_rooms = 0
    for r in out["report"].get("rooms", []):
        if r["storey"] != storey or not r.get("outline"):
            continue
        pg = Polygon(r["outline"])
        msp.add_lwpolyline(r["outline"], close=True, dxfattribs={"layer": "A-ROOM"})
        pt = pg.representative_point()
        label(f"{(r.get('name') or r['type']).upper()}", (pt.x, pt.y + 160), 200, "A-ROOM-TEXT")
        label(f"{r['area_m2']:.1f} m2", (pt.x, pt.y - 160), 150, "A-ROOM-TEXT")
        n_rooms += 1
    tags, info = 0, {}
    for s in out["report"].get("schedule", []):
        if s["storey"] != storey or not s.get("centre"):
            continue
        label(s["ref"], tuple(s["centre"]), 120, "A-DOOR-TAG")
        tags += 1
    if geoms:
        x0, y0, x1, y1 = walls.bounds
        dim = {"dimlfac": 1, "dimtxt": 250, "dimasz": 200, "dimexo": 100, "dimdec": 0}  # millimetres, 1:1 (ezdxf's default scales by 100)
        msp.add_linear_dim(base=(x0, y0 - 1200), p1=(x0, y0), p2=(x1, y0), dxfattribs={"layer": "A-DIMS"}, override=dim).render()
        msp.add_linear_dim(base=(x0 - 1200, y0), p1=(x0, y0), p2=(x0, y1), angle=90, dxfattribs={"layer": "A-DIMS"}, override=dim).render()
        info["overall_mm"] = [round(x1 - x0), round(y1 - y0)]
        info.update(_annotate(msp, out, storey, (x0, y0, x1, y1), label, dim))
    for e in electrical_points(out, storey):  # AI9: the electrical layout on its own layer
        x, y = e["x"], e["y"]
        if e["kind"] == "switchboard":
            msp.add_lwpolyline([(x - 120, y - 60), (x + 120, y - 60), (x + 120, y + 60), (x - 120, y + 60)], close=True, dxfattribs={"layer": "E-POWER"})
            msp.add_line((x - 120, y - 60), (x + 120, y + 60), dxfattribs={"layer": "E-POWER"})
        else:
            msp.add_circle((x, y), 90, dxfattribs={"layer": "E-POWER"})
            msp.add_line((x - 40, y), (x - 40, y + 50), dxfattribs={"layer": "E-POWER"})
            msp.add_line((x + 40, y), (x + 40, y + 50), dxfattribs={"layer": "E-POWER"})
        info["electrical"] = info.get("electrical", 0) + 1
    doc.saveas(path)
    return dict(info, rooms=n_rooms, tags=tags, walls=len(geoms))


def drawing_matches_model(doc, out, storey, tol=0.01):
    """AI11: the plan drawing, read back from the written DXF, against the model it was drawn from: one room outline
    per modelled room with the same area (within `tol`), one tag per scheduled opening at its centre (within 1 mm),
    and the overall dimensions equal to the walls' extent. -> {check, ok, detail}. The export adds it for every plan,
    with the BOQ's flooring against the finish schedule."""
    from shapely.geometry import Polygon
    msp = doc.modelspace()
    bad = []
    drawn = sorted(Polygon([p[:2] for p in e.get_points()]).area / 1e6 for e in msp.query('LWPOLYLINE[layer=="A-ROOM"]'))
    model = sorted(Polygon(r["outline"]).area / 1e6 for r in out["report"].get("rooms", []) if r["storey"] == storey and r.get("outline"))
    if len(drawn) != len(model):
        bad.append(f"{len(drawn)} room outlines drawn, {len(model)} rooms modelled")
    else:
        bad += [f"room area {a:.2f} vs {b:.2f} m2" for a, b in zip(drawn, model) if abs(a - b) > tol * max(b, 1)]
    tags = {t.dxf.text: t for t in msp.query('TEXT[layer=="A-DOOR-TAG"]')}
    for s in out["report"].get("schedule", []):
        if s["storey"] != storey or not s.get("centre"):
            continue
        t = tags.get(s["ref"])
        if t is None:
            bad.append(f"{s['ref']} not tagged")
            continue
        p = t.dxf.align_point if t.dxf.hasattr("align_point") else t.dxf.insert
        dx, dy = p.x - s["centre"][0], p.y - s["centre"][1]
        if abs(dx) > 1 or not -12 * 168 - 1 <= dy <= 1:  # label() may only step a tag down, 12 steps at most, off a crowded spot
            bad.append(f"{s['ref']} tag {math.hypot(dx, dy):.0f} mm from its opening")
    walls = _wall_footprints(out, storey)
    if walls is not None:
        x0, y0, x1, y1 = walls.bounds
        meas = [round(d.get_measurement()) for d in msp.query('DIMENSION[layer=="A-DIMS"]')]
        for want in (round(x1 - x0), round(y1 - y0)):  # each overall size its own dimension entity
            hit = next((i for i, m in enumerate(meas) if abs(m - want) <= 1), None)
            if hit is None:
                bad.append(f"overall {want} mm not dimensioned")
            else:
                meas.pop(hit)
    return {"check": "drawing matches the model", "ok": not bad, "detail": "; ".join(bad) or f"{len(drawn)} rooms, {len(tags)} tags, overall sizes"}


def export(out, folder, wastage=None, ifc=False):
    import ezdxf
    os.makedirs(folder, exist_ok=True)
    sch = schedules(out)
    rows = boq(out, wastage)
    files, checks = {}, []
    for name, data in (("rooms", sch["rooms"]), ("finishes", sch["finishes"]), ("lighting", sch["lighting"]), ("openings", sch["openings"]),
                       ("electrical", sch["electrical"]), ("hardware", sch["hardware"]), ("boq", rows)):
        p = os.path.join(folder, f"{name}.csv")
        _csv(p, data)
        files[f"{name}.csv"] = p
        with open(p, encoding="utf-8") as f:
            n = sum(1 for _ in csv.reader(f)) - 1
        checks.append({"file": f"{name}.csv", "ok": n == max(1, len(data)) or n == len(data), "detail": f"{n} rows"})
    # AI11: the defect register, kept across exports (an earlier register in the folder gives open / fixed statuses)
    from . import validation as V
    import json as _json
    reg_path = os.path.join(folder, "defects.json")
    prev = None
    if os.path.exists(reg_path):
        with open(reg_path, encoding="utf-8") as f:
            prev = _json.load(f).get("defects")
    reg = V.defects(out["report"]["validation"], prev) if out["report"].get("validation") else []
    with open(reg_path, "w", encoding="utf-8") as f:
        _json.dump({"defects": reg, "summary": out["report"].get("validation", {}).get("summary")}, f, indent=1)
    files["defects.json"] = reg_path
    flat = [{k: (", ".join(v["rooms"] + v["openings"]) if k == "location" else v) for k, v in d.items()} for d in reg]
    _csv(os.path.join(folder, "defects.csv"), flat)
    files["defects.csv"] = os.path.join(folder, "defects.csv")
    checks.append({"file": "defects.json", "ok": True, "detail": f"{len(reg)} defects: " + ", ".join(
        f"{n} {k}" for k, n in collections.Counter(d["status"] for d in reg).items())})
    p = os.path.join(folder, "schedules.xlsx")
    _xlsx(p, {"Rooms": sch["rooms"], "Finishes": sch["finishes"], "Lighting": sch["lighting"], "Openings": sch["openings"], "Electrical": sch["electrical"],
              "Hardware": sch["hardware"], "BOQ": rows,
              "Defects": flat})
    files["schedules.xlsx"] = p
    with zipfile.ZipFile(p) as z:
        ok = z.testzip() is None and sum(1 for n in z.namelist() if n.startswith("xl/worksheets/")) == 8
    checks.append({"file": "schedules.xlsx", "ok": ok, "detail": "8 sheets, zip intact" if ok else "damaged"})
    for st in out.get("storeys", []):
        p = os.path.join(folder, f"plan_{st['name'].replace(' ', '_')}.dxf")
        info = _dxf(p, out, st["name"])
        files[os.path.basename(p)] = p
        doc = ezdxf.readfile(p)
        auditor = doc.audit()
        ents = collections.Counter(e.dxf.layer for e in doc.modelspace())
        ok = not auditor.has_errors and ents.get("A-WALL", 0) > 0 and ents.get("A-ROOM", 0) == info["rooms"]
        checks.append({"file": os.path.basename(p), "ok": ok, "detail": f"{info['walls']} wall outlines, {info['rooms']} rooms, {info['tags']} tags; "
                       f"audit errors {len(auditor.errors)}"})
        checks.append(drawing_matches_model(doc, out, st["name"]) | {"file": os.path.basename(p)})
    fl_boq = sum(r["qty"] for r in rows if r["section"] == "Finishes" and r["item"].startswith("Flooring"))
    fl_sch = sum(f["area_m2"] for f in sch["finishes"] if f["surface"] == "flooring")
    checks.append({"file": "boq.csv", "check": "BOQ flooring equals the finish schedule", "ok": abs(fl_boq - fl_sch) < 0.05,
                   "detail": f"{fl_boq:.2f} vs {fl_sch:.2f} m2"})
    if ifc:  # the model as IFC4 for other BIM tools (ifc_export), re-read and checked like the rest
        from . import ifc_export as IFC
        r = IFC.export(out, os.path.join(folder, "model.ifc"))
        files["model.ifc"] = r["path"]
        checks += [dict(c, file="model.ifc") for c in r["checks"]]
    return {"files": files, "checks": checks, "boq_rows": len(rows)}
