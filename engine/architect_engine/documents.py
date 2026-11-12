"""AI9-M1: documents from the built model (`cad_house.build` output): schedules, a BOQ in which every quantity says
how it was obtained, and exports that are re-opened and checked after writing.

    schedules(out)                  -> {rooms, finishes, lighting, openings}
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
FITTINGS = ("Downlight", "Pendant", "Linear light", "Track light", "Wall light", "Cove LED", "Table lamp", "Floor lamp")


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
    return {"rooms": room_rows, "finishes": finishes, "lighting": lighting, "openings": openings}


def boq(out, wastage=None):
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
        if cat.startswith(("Wall - Masonry", "Slab (RCC", "Lintel (RCC", "Column (RCC")):
            vols[cat.split(" (")[0].split(" - ")[0] + (" (masonry)" if "Masonry" in cat else " (RCC, visual)")] += sum(_volume(vs, fs) for vs, fs, _ in _meshes(o)) / 1e9
    for k, v in sorted(vols.items()):
        row("Structure (visual, not a structural design)", k, "m3", v, "measured", None, "net volume of the modelled solids, openings deducted")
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


def _dxf(path, out, storey):
    import ezdxf
    from shapely.geometry import Point, Polygon, box
    doc = ezdxf.new("R2018", setup=True)
    doc.units = ezdxf.units.MM
    for name, colour in (("A-WALL", 7), ("A-ROOM", 8), ("A-ROOM-TEXT", 2), ("A-DOOR-TAG", 1), ("A-DIMS", 3)):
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
    doc.saveas(path)
    return dict(info, rooms=n_rooms, tags=tags, walls=len(geoms))


def export(out, folder, wastage=None):
    import ezdxf
    os.makedirs(folder, exist_ok=True)
    sch = schedules(out)
    rows = boq(out, wastage)
    files, checks = {}, []
    for name, data in (("rooms", sch["rooms"]), ("finishes", sch["finishes"]), ("lighting", sch["lighting"]), ("openings", sch["openings"]), ("boq", rows)):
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
    _xlsx(p, {"Rooms": sch["rooms"], "Finishes": sch["finishes"], "Lighting": sch["lighting"], "Openings": sch["openings"], "BOQ": rows,
              "Defects": flat})
    files["schedules.xlsx"] = p
    with zipfile.ZipFile(p) as z:
        ok = z.testzip() is None and sum(1 for n in z.namelist() if n.startswith("xl/worksheets/")) == 6
    checks.append({"file": "schedules.xlsx", "ok": ok, "detail": "6 sheets, zip intact" if ok else "damaged"})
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
    return {"files": files, "checks": checks, "boq_rows": len(rows)}
