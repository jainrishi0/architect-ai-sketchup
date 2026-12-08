"""Interoperability: the built model (`cad_house.build` output) as an IFC4 file (ISO 10303-21, Reference View).

    export(out, path, name="Residence") -> {path, entities, elements: {IfcWall: n, ...}, skipped: {why: n}, checks: [...]}
    read(path)                          -> {schema, counts: {TYPE: n}, refs_ok, header}   (a minimal STEP reader)

Spatial structure: IfcProject > IfcSite > IfcBuilding > IfcBuildingStorey (one per storey, its elevation) > IfcSpace
(one per room: its outline extruded to the storey height, its name and use). Building elements by what the builder
made: walls (parapet walls as PARAPET), slabs, columns, beams (lintels as LINTEL), doors, windows, the stair, ceilings
and floor finishes as coverings, furniture, sanitary terminals and light fittings, each with its exact geometry as
faceted B-reps in millimetres. Decor, rugs and curtains are left out (listed in `skipped`).

Written with the standard library (no IFC toolkit is installed); `read` re-opens the file and checks the schema,
the entity counts and that every #reference is defined. It has not been opened in a third-party IFC viewer here.
"""

import collections
import math
import re
import time
import uuid

from . import wall_systems as WS
from .documents import _meshes, _room, _volume, wall_strips

QTO = {"IFCWALL": "Qto_WallBaseQuantities", "IFCSLAB": "Qto_SlabBaseQuantities", "IFCCOLUMN": "Qto_ColumnBaseQuantities",
       "IFCBEAM": "Qto_BeamBaseQuantities"}  # the standard sets that hold NetVolume; other kinds get a plain "BaseQuantities"

_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def guid():
    """A new IFC GlobalId: a UUID in IFC's 22-character base-64."""
    n = uuid.uuid4().int
    out = [_B64[(n >> (6 * i)) & 63] for i in range(21)] + [_B64[(n >> 126) & 3]]
    return "".join(reversed(out))


def _s(text):
    t = str(text).replace("\\", "\\\\").replace("'", "''")
    return "'" + "".join(c if ord(c) < 128 else f"\\X2\\{ord(c):04X}\\X0\\" for c in t) + "'"


def _f(x):
    v = round(float(x), 3)
    return f"{0.0 if v == 0 else v:.3f}"  # a STEP real always has its decimal point


def _kind(op):
    """(IFC entity, predefined type) for an operation, or (None, why skipped)."""
    cat = op.get("category") or (op.get("item") or {}).get("category") or ""
    tag, nm = op.get("tag") or "", op["name"]
    if cat.startswith(("Sloped roof", "Curved RCC shell roof")):
        return "IFCROOF", {"Gable": ".GABLE_ROOF.", "Hip": ".HIP_ROOF.", "Shed": ".SHED_ROOF.", "Barrel": ".BARREL_ROOF."}.get(nm.split(" ")[0], ".NOTDEFINED.")
    if cat.startswith("Wall - Masonry"):
        return "IFCWALL", ".STANDARD."
    if cat.startswith("Parapet"):
        return "IFCWALL", ".PARAPET."
    if cat.startswith(("Slab (RCC", "Balcony", "Roof screed")) or nm.startswith(("Floor slab", "Roof slab")):
        return "IFCSLAB", ".ROOF." if nm.startswith(("Roof", "Roof screed")) else ".FLOOR."
    if cat.startswith("Chajja"):
        return "IFCSLAB", ".NOTDEFINED."
    if cat.startswith("Column (RCC"):
        return "IFCCOLUMN", ".COLUMN."
    if cat.startswith("Lintel"):
        return "IFCBEAM", ".LINTEL."
    if cat.startswith("Beam (RCC"):
        return "IFCBEAM", ".BEAM."
    if tag == "AI Doors" or nm.startswith("Door "):
        return "IFCDOOR", ".DOOR."
    if tag == "AI Windows" or nm.startswith("Window "):
        return "IFCWINDOW", ".WINDOW."
    if tag == "AI Stairs" or nm.startswith("Staircase"):
        return "IFCSTAIR", ".NOTDEFINED."
    if tag == "AI Ceilings":
        return "IFCCOVERING", ".CEILING."
    if tag == "AI Floor finishes":
        return "IFCCOVERING", ".FLOORING."
    if tag == "AI Wall finishes":
        return "IFCCOVERING", ".CLADDING."
    if tag == "AI Trim":
        return "IFCCOVERING", ".SKIRTINGBOARD." if nm.startswith("Skirting") else ".MOLDING."
    if tag in ("AI Lighting", "AI Lighting & Electrical"):
        return "IFCLIGHTFIXTURE", ".NOTDEFINED."
    if tag == "AI Sanitary":
        return "IFCSANITARYTERMINAL", ".NOTDEFINED."
    if tag in ("AI Furniture", "AI Joinery"):
        return "IFCFURNITURE", ".NOTDEFINED."
    if tag == "AI Facade":
        if nm.startswith("Facade cladding"):
            return "IFCCOVERING", ".CLADDING."
        return ("IFCSHADINGDEVICE", ".LOUVER.") if nm.startswith(("Facade fins", "Louvres")) else ("IFCBUILDINGELEMENTPROXY", ".NOTDEFINED.")
    if tag == "AI Structure":
        return "IFCBUILDINGELEMENTPROXY", ".NOTDEFINED."
    return None, f"not exported ({tag or cat or 'untagged'})"


class _W:
    def __init__(self):
        self.lines, self.n = [], 0

    def add(self, text):
        self.n += 1
        self.lines.append(f"#{self.n}={text};")
        return f"#{self.n}"


def export(out, path, name="Residence", wall_system=None):
    """`wall_system`: the owner's wall build-up (wall_systems key); otherwise the usual one for each wall's drawn thickness."""
    w = _W()
    qto_of, mat_ent, set_ent, by_set, walls, fills = collections.defaultdict(list), {}, {}, collections.defaultdict(list), [], []

    def qto(ent, qname, rows):
        """An element quantity set: rows of (STEP type, name, value)."""
        qs = [w.add(f"{t}({_s(n)},$,$,{_f(v)},$)") for t, n, v in rows]
        qto_of[w.add(f"IFCELEMENTQUANTITY('{guid()}',$,{_s(qname)},$,'ARCHITECT AI model geometry',({','.join(qs)}))")].append(ent)
    o = w.add("IFCCARTESIANPOINT((0.,0.,0.))")
    z_up, x_dir = w.add("IFCDIRECTION((0.,0.,1.))"), w.add("IFCDIRECTION((1.,0.,0.))")
    axis = w.add(f"IFCAXIS2PLACEMENT3D({o},{z_up},{x_dir})")
    ctx = w.add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,{axis},$)")
    body = w.add(f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,{ctx},$,.MODEL_VIEW.,$)")
    units = [w.add("IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.)"), w.add("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)"),
             w.add("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)"), w.add("IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.)")]
    ua = w.add(f"IFCUNITASSIGNMENT(({','.join(units)}))")
    project = w.add(f"IFCPROJECT('{guid()}',$,{_s(name)},'ARCHITECT AI model',$,$,$,({ctx}),{ua})")
    site_pl = w.add(f"IFCLOCALPLACEMENT($,{axis})")
    site = w.add(f"IFCSITE('{guid()}',$,'Site',$,$,{site_pl},$,$,.ELEMENT.,$,$,$,$,$)")
    bld_pl = w.add(f"IFCLOCALPLACEMENT({site_pl},{axis})")
    bld = w.add(f"IFCBUILDING('{guid()}',$,{_s(name)},$,$,{bld_pl},$,$,.ELEMENT.,$,$,$)")
    w.add(f"IFCRELAGGREGATES('{guid()}',$,$,$,{project},({site}))")
    w.add(f"IFCRELAGGREGATES('{guid()}',$,$,$,{site},({bld}))")
    storeys = out.get("storeys") or [{"name": "Ground", "z": 0.0, "top": 3000.0}]
    st_ent, st_pl, contained, spaces = {}, {}, collections.defaultdict(list), collections.defaultdict(list)
    for s in storeys:
        pl = w.add(f"IFCLOCALPLACEMENT({bld_pl},{axis})")  # geometry is written in world millimetres
        st_ent[s["name"]] = w.add(f"IFCBUILDINGSTOREY('{guid()}',$,{_s(s['name'])},$,$,{pl},$,$,.ELEMENT.,{_f(s['z'])})")
        st_pl[s["name"]] = pl
    w.add(f"IFCRELAGGREGATES('{guid()}',$,$,$,{bld},({','.join(st_ent.values())}))")

    def storey_of(op, zmin):
        for p in op.get("path") or []:
            if p.get("type") == "storey":
                n = (p.get("tag") or "").replace("AI Storey - ", "")
                if n in st_ent:
                    return n
        best = storeys[0]["name"]
        for s in storeys:  # by level: the highest storey at or under the element's foot (100 mm tolerance)
            if zmin >= s["z"] - 100:
                best = s["name"]
        return best
    # rooms: their outlines extruded to the storey height
    top = {s["name"]: s.get("top", s["z"] + 3000) for s in storeys}
    z_of = {s["name"]: s["z"] for s in storeys}
    n_space = 0
    for r in out["report"].get("rooms", []):
        if r["storey"] not in st_ent or len(r.get("outline") or []) < 3:
            continue
        pts = [w.add(f"IFCCARTESIANPOINT(({_f(x)},{_f(y)}))") for x, y in r["outline"]]
        poly = w.add(f"IFCPOLYLINE(({','.join(pts + pts[:1])}))")
        prof = w.add(f"IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,{_s(r['id'])},{poly})")
        zp = w.add(f"IFCCARTESIANPOINT((0.,0.,{_f(z_of[r['storey']])}))")
        pos = w.add(f"IFCAXIS2PLACEMENT3D({zp},{z_up},{x_dir})")
        solid = w.add(f"IFCEXTRUDEDAREASOLID({prof},{pos},{z_up},{_f(top[r['storey']] - z_of[r['storey']])})")
        rep = w.add(f"IFCSHAPEREPRESENTATION({body},'Body','SweptSolid',({solid}))")
        pds = w.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
        pl = w.add(f"IFCLOCALPLACEMENT({st_pl[r['storey']]},{axis})")
        spaces[r["storey"]].append(w.add(f"IFCSPACE('{guid()}',$,{_s(r['id'])},$,{_s(r['type'])},{pl},{pds},{_s(r.get('name') or r['type'])},.ELEMENT.,.INTERNAL.,$)"))
        qto(spaces[r["storey"]][-1], "Qto_SpaceBaseQuantities", [("IFCQUANTITYAREA", "NetFloorArea", r["area_m2"]),
                                                                 ("IFCQUANTITYLENGTH", "Height", top[r["storey"]] - z_of[r["storey"]])])
        n_space += 1
    elements, skipped = collections.Counter(), collections.Counter()
    for op in out["operations"]:
        ent, pre = _kind(op)
        if ent is None:
            skipped[pre] += 1
            continue
        items, zmin, ztop, vol, box = [], None, None, 0.0, None
        for vs, fs, _ in _meshes(op):
            if not fs:
                continue
            vol += _volume(vs, fs)
            ztop = max([v[2] for v in vs] + ([ztop] if ztop is not None else []))
            xs, ys = [v[0] for v in vs], [v[1] for v in vs]
            box = [min(xs + box[:1]), min(ys + box[1:2]), max(xs + box[2:3]), max(ys + box[3:4])] if box else [min(xs), min(ys), max(xs), max(ys)]
            zmin = min([v[2] for v in vs] + ([zmin] if zmin is not None else []))
            ids = {}
            faces = []
            for f in fs:
                if len(f) < 3:
                    continue
                for i in f:
                    if i not in ids:
                        x, y, z = vs[i]
                        ids[i] = w.add(f"IFCCARTESIANPOINT(({_f(x)},{_f(y)},{_f(z)}))")
                loop = w.add(f"IFCPOLYLOOP(({','.join(ids[i] for i in f)}))")
                bound = w.add(f"IFCFACEOUTERBOUND({loop},.T.)")
                faces.append(w.add(f"IFCFACE(({bound}))"))
            if faces:
                shell = w.add(f"IFCCLOSEDSHELL(({','.join(faces)}))")
                items.append(w.add(f"IFCFACETEDBREP({shell})"))
        if not items:
            skipped["no geometry"] += 1
            continue
        rep = w.add(f"IFCSHAPEREPRESENTATION({body},'Body','Brep',({','.join(items)}))")
        pds = w.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
        st = storey_of(op, zmin or 0.0)
        pl = w.add(f"IFCLOCALPLACEMENT({st_pl[st]},{axis})")
        common = f"'{guid()}',$,{_s(op['name'])},$,$,{pl},{pds},{_s(_room(op) or '')}"
        if ent == "IFCDOOR":
            e = w.add(f"IFCDOOR({common},$,$,{pre},$,$)")
        elif ent == "IFCWINDOW":
            e = w.add(f"IFCWINDOW({common},$,$,{pre},$,$)")
        elif ent == "IFCBUILDINGELEMENTPROXY":
            e = w.add(f"IFCBUILDINGELEMENTPROXY({common},{pre})")
        else:
            e = w.add(f"{ent}({common},{pre})")
        contained[st].append(e)
        elements[ent] += 1
        rows = [("IFCQUANTITYVOLUME", "NetVolume", vol / 1e9)] if vol > 0 else []
        if ent == "IFCWALL" and pre == ".STANDARD.":
            walls.append((e, st, box, zmin, ztop))
            strips = list(wall_strips(op))
            if strips:
                t, A, wtop, foot = max(strips, key=lambda s: s[1])  # the element's largest solid sets its build-up
                rows += [("IFCQUANTITYLENGTH", "Length", sum(s[1] / s[0] for s in strips)), ("IFCQUANTITYLENGTH", "Width", t),
                         ("IFCQUANTITYLENGTH", "Height", wtop - foot)]
                system = wall_system or WS.classify(t)
                try:
                    layers = WS.layers(system, t)
                except ValueError:  # a junction piece or stub thinner than the system: its own build-up, as documents.wall_layers
                    layers = WS.layers(system)
                key = (system, tuple((l["material"], round(l["mm"], 1)) for l in layers))
                if key not in set_ent:
                    ls = []
                    for l in layers:
                        if l["material"] not in mat_ent:
                            mat_ent[l["material"]] = w.add(f"IFCMATERIAL({_s(l['material'])},$,$)")
                        ls.append(w.add(f"IFCMATERIALLAYER({mat_ent[l['material']]},{_f(l['mm'])},$,{_s(l['layer'])},$,$,$)"))
                    set_ent[key] = w.add(f"IFCMATERIALLAYERSET(({','.join(ls)}),{_s(WS.get(system)['name'])},$)")
                by_set[set_ent[key]].append(e)
        if ent in ("IFCDOOR", "IFCWINDOW"):
            fills.append((e, st, op))
        if rows:
            qto(e, QTO.get(ent, "BaseQuantities"), rows)
    # openings: each door and window fills an opening that voids its nearest wall on the storey (the wall solids are
    # already cut, so the opening carries the relation and its own box, not a subtraction)
    sched = {o["ref"]: o for o in out["report"].get("schedule", [])}
    n_open, unhosted = 0, 0
    for e, st, op in fills:
        o = sched.get(op["name"].split(" ", 1)[-1])
        if not o:
            unhosted += 1
            continue
        qto(e, "Qto_DoorBaseQuantities" if o["kind"] == "door" else "Qto_WindowBaseQuantities",
            [("IFCQUANTITYLENGTH", "Width", o["width_mm"]), ("IFCQUANTITYLENGTH", "Height", o["height_mm"]),
             ("IFCQUANTITYAREA", "Area", o["width_mm"] * o["height_mm"] / 1e6)])  # the schedule's own sizes
        cx, cy = o["centre"][:2]
        z0 = z_of[st] + o.get("sill_mm", 0)  # a host stands beside the opening's height: never the sill wall under a window
        near = [(max(b[0] - cx, 0, cx - b[2]) ** 2 + max(b[1] - cy, 0, cy - b[3]) ** 2, we) for we, ws, b, lo, hi in walls
                if ws == st and hi > z0 + 1 and lo < z0 + o["height_mm"]]
        d2, host = min(near, default=(None, None))
        if host is None or d2 > (o["width_mm"] / 2 + 100) ** 2:
            unhosted += 1
            continue
        a = math.radians(op.get("rot") or 0)
        ux, uy, hw, ht = math.cos(a), math.sin(a), o["width_mm"] / 2, o["wall_mm"] / 2
        ring = [(cx + sx * hw * ux - sy * ht * uy, cy + sx * hw * uy + sy * ht * ux) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        pts = [w.add(f"IFCCARTESIANPOINT(({_f(x)},{_f(y)}))") for x, y in ring]
        poly = w.add(f"IFCPOLYLINE(({','.join(pts + pts[:1])}))")
        prof = w.add(f"IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,$,{poly})")
        zp = w.add(f"IFCCARTESIANPOINT((0.,0.,{_f(z0)}))")
        pos = w.add(f"IFCAXIS2PLACEMENT3D({zp},{z_up},{x_dir})")
        solid = w.add(f"IFCEXTRUDEDAREASOLID({prof},{pos},{z_up},{_f(o['height_mm'])})")
        rep = w.add(f"IFCSHAPEREPRESENTATION({body},'Body','SweptSolid',({solid}))")
        pds = w.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
        pl = w.add(f"IFCLOCALPLACEMENT({st_pl[st]},{axis})")
        oe = w.add(f"IFCOPENINGELEMENT('{guid()}',$,{_s('Opening ' + o['ref'])},$,$,{pl},{pds},$,.OPENING.)")
        w.add(f"IFCRELVOIDSELEMENT('{guid()}',$,$,$,{host},{oe})")
        w.add(f"IFCRELFILLSELEMENT('{guid()}',$,$,$,{oe},{e})")
        n_open += 1
    for ls, els in by_set.items():
        w.add(f"IFCRELASSOCIATESMATERIAL('{guid()}',$,$,$,({','.join(els)}),{ls})")
    for q, els in qto_of.items():
        w.add(f"IFCRELDEFINESBYPROPERTIES('{guid()}',$,$,$,({','.join(els)}),{q})")
    for st, sp in spaces.items():
        w.add(f"IFCRELAGGREGATES('{guid()}',$,$,$,{st_ent[st]},({','.join(sp)}))")
    for st, els in contained.items():
        w.add(f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{guid()}',$,$,$,({','.join(els)}),{st_ent[st]})")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    head = ["ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('ViewDefinition [ReferenceView_V1.2]'),'2;1');",
            f"FILE_NAME({_s(name + '.ifc')},'{stamp}',(''),(''),'ARCHITECT AI','ARCHITECT AI','');", "FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;"]
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(head + w.lines + ["ENDSEC;", "END-ISO-10303-21;", ""]))
    back = read(path)
    want = dict(elements, IFCSPACE=n_space, IFCBUILDINGSTOREY=len(st_ent), IFCOPENINGELEMENT=n_open, IFCRELVOIDSELEMENT=n_open,
                IFCRELFILLSELEMENT=n_open, IFCMATERIALLAYERSET=len(set_ent), IFCELEMENTQUANTITY=len(qto_of))
    checks = [{"check": "schema IFC4", "ok": back["schema"] == "IFC4"},
              {"check": "every #reference defined", "ok": back["refs_ok"]},
              {"check": "entity counts read back", "ok": all(back["counts"].get(k, 0) == n for k, n in want.items()),
               "detail": ", ".join(f"{k} {n}" for k, n in sorted(want.items()))}]
    return {"path": path, "entities": w.n, "elements": dict(elements), "spaces": n_space, "skipped": dict(skipped), "checks": checks,
            "openings": n_open, "openings_unhosted": unhosted, "layer_sets": len(set_ent), "quantity_sets": len(qto_of)}


def read(path):
    """A minimal ISO 10303-21 reader: the schema, entity counts by type, and whether every #reference is defined."""
    with open(path, encoding="ascii") as f:
        text = f.read()
    schema = re.search(r"FILE_SCHEMA\(\('([^']+)'\)\)", text)
    data = text.split("DATA;", 1)[1].rsplit("ENDSEC;", 1)[0]
    defined, counts, used = set(), collections.Counter(), set()
    for line in data.split(";\n"):
        line = line.strip()
        m = re.match(r"#(\d+)=([A-Z0-9_]+)\((.*)\)$", line, re.S)
        if not m:
            continue
        defined.add(int(m.group(1)))
        counts[m.group(2)] += 1
        body = re.sub(r"'(?:[^']|'')*'", "''", m.group(3))  # references inside strings do not count
        used.update(int(x) for x in re.findall(r"#(\d+)", body))
    return {"schema": schema.group(1) if schema else None, "counts": dict(counts), "refs_ok": used <= defined,
            "header": text.split("DATA;", 1)[0]}
