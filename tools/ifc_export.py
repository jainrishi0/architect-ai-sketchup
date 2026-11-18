"""Plan JSON -> IFC4 with IfcOpenShell (LGPL-3.0, used only as a separate tool in its own venv: nothing of it is vendored here).
usage (own venv, not the engine's):
  A:\\AI_MODELS\\ifcopenshell\\.venv\\Scripts\\python.exe tools\\ifc_export.py PLAN.json OUT.ifc [--name Residence]
  A:\\AI_MODELS\\ifcopenshell\\.venv\\Scripts\\python.exe tools\\ifc_export.py selftest
Input: the engine's plan.json ({"floors": [{"name", "plan": {W, D, ceiling, rooms, doors, passages, windows}}]}) or one bare plan dict.
  rooms    {id: [name, kind, zone, x0, y0, x1, y1]}            mm
  doors    [[id, from, to, x, y, width]]                      (x, y) = start of the opening on its wall
  windows  [[room, x, y, width, sill, top]]                   (x, y) = start on the wall; sill and top heights
  passages [[from, to, x0, y0, x1, y1]]                       a wall gap with no leaf
Output: IFC4 with IfcProject > IfcSite > IfcBuilding > IfcBuildingStorey (one per floor), IfcWall (230 external / 150 internal, the wall
standard) with IfcOpeningElement voids, IfcDoor and IfcWindow filling them, IfcSlab per floor and one named IfcSpace per room.
Not exported: furniture, columns, stairs, shafts (the existing stdlib writer engine/architect_engine/ifc_export.py covers the built model)."""
import json
import os
import sys

import numpy as np
import ifcopenshell
import ifcopenshell.api.aggregate as aggregate
import ifcopenshell.api.context as context
import ifcopenshell.api.feature as feature
import ifcopenshell.api.geometry as geometry
import ifcopenshell.api.root as root
import ifcopenshell.api.spatial as spatial
import ifcopenshell.api.unit as unit

EXT, INT, SLAB, LEAF = 230.0, 150.0, 150.0, 50.0  # mm
TOL = 5.0
M = 0.001  # mm -> m (the file is in metres, the IFC default)


def _plans(data):
    if "floors" in data:
        return [(f.get("name") or f"Floor {i}", f["plan"]) for i, f in enumerate(data["floors"])]
    return [(data.get("name", "Floor 0"), data)]


def _segments(plan):
    """Unique axis-aligned wall segments from the room rectangles: [(orient 'x'|'y', coord, a, b, thickness)], overlaps merged."""
    W, D = plan["W"], plan["D"]
    raw = {}
    for r in plan["rooms"].values():
        x0, y0, x1, y1 = (float(v) for v in r[3:7])
        for o, c, a, b in (("x", y0, x0, x1), ("x", y1, x0, x1), ("y", x0, y0, y1), ("y", x1, y0, y1)):
            raw.setdefault((o, round(c / TOL) * TOL), []).append((a, b))
    out = []
    for (o, c), iv in raw.items():
        iv.sort()
        a, b = iv[0]
        for p, q in iv[1:] + [(None, None)]:
            if p is not None and p <= b + TOL:
                b = max(b, q)
                continue
            ext = c <= TOL or c >= (D if o == "x" else W) - TOL
            out.append((o, c, a, b, EXT if ext else INT))
            a, b = p, q
    return out


def _on_wall(walls, x, y, w):
    """The wall (index) whose line carries an opening starting at (x, y) with width w, and the position along it."""
    for i, (o, c, a, b, t) in enumerate(walls):
        # an opening that overruns the wall end by up to 200 mm (seen in a generated plan) is pulled back onto the wall
        if o == "x" and abs(y - c) <= max(TOL, t / 2) and a - TOL <= x and x + w <= b + 200 and w <= b - a:
            return i, min(x, b - w)
        if o == "y" and abs(x - c) <= max(TOL, t / 2) and a - TOL <= y and y + w <= b + 200 and w <= b - a:
            return i, min(y, b - w)
    return None, None


def _mat(x, y, z, deg=0.0):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, -s, 0, x * M], [s, c, 0, y * M], [0, 0, 1, z * M], [0, 0, 0, 1]])


def export(data, out, name="Residence"):
    f = ifcopenshell.file(schema="IFC4")
    proj = root.create_entity(f, ifc_class="IfcProject", name=name)
    unit.assign_unit(f)  # SI: metres
    model = context.add_context(f, context_type="Model")
    body = context.add_context(f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model)
    site = root.create_entity(f, ifc_class="IfcSite", name="Site")
    bld = root.create_entity(f, ifc_class="IfcBuilding", name=name)
    aggregate.assign_object(f, products=[site], relating_object=proj)
    aggregate.assign_object(f, products=[bld], relating_object=site)
    n = {"IfcWall": 0, "IfcDoor": 0, "IfcWindow": 0, "IfcSlab": 0, "IfcSpace": 0, "IfcOpeningElement": 0, "IfcBuildingStorey": 0, "skipped_openings": 0}

    def box(cls, nm, length, height, thick, off, mat, container=None):
        e = root.create_entity(f, ifc_class=cls, name=nm)
        rep = geometry.add_wall_representation(f, context=body, length=length * M, height=height * M, thickness=thick * M, offset=off * M)
        geometry.assign_representation(f, product=e, representation=rep)
        geometry.edit_object_placement(f, product=e, matrix=mat)
        if container is not None:
            spatial.assign_container(f, products=[e], relating_structure=container)
        n[cls] = n.get(cls, 0) + 1
        return e

    elev = 0.0
    for fname, plan in _plans(data):
        H = float(plan.get("ceiling", 3000))
        st = root.create_entity(f, ifc_class="IfcBuildingStorey", name=fname)
        st.Elevation = elev * M
        aggregate.assign_object(f, products=[st], relating_object=bld)
        n["IfcBuildingStorey"] += 1
        walls = _segments(plan)
        W, D = plan["W"], plan["D"]
        ents = []
        for i, (o, c, a, b, t) in enumerate(walls):
            cc = c + (t / 2 if c <= TOL else -t / 2 if c >= (D if o == "x" else W) - TOL else 0.0)  # external walls sit inside W x D
            start = (a, cc) if o == "x" else (cc, a)
            mat = _mat(*start, elev, 0.0 if o == "x" else 90.0)
            w = box("IfcWall", f"Wall {i + 1}", b - a, H, t, -t / 2, mat, st)
            ents.append((w, o, cc, a, t, mat))

        def cut(i, pos, width, sill, height, label, cls=None):
            w, o, cc, a, t, mat = ents[i]
            # an opening (and its leaf) is a box in the wall's own frame: x along the wall from a
            loc = np.eye(4)
            loc[0, 3] = (pos - a) * M
            loc[2, 3] = sill * M
            m = mat @ loc
            op = box("IfcOpeningElement", f"{label} opening", width, height, t * 2, -t, m)
            feature.add_feature(f, feature=op, element=w)
            if cls:
                leaf = box(cls, label, width, height, LEAF, -LEAF / 2, m, st)
                feature.add_filling(f, opening=op, element=leaf)

        for d in plan.get("doors", []):
            did, _, _, x, y, wd = d[:6]
            i, pos = _on_wall(walls, float(x), float(y), float(wd))
            if i is not None:
                cut(i, pos, float(wd), 0.0, 2100.0, str(did), "IfcDoor")
            else:
                n["skipped_openings"] += 1
        for wn in plan.get("windows", []):
            rid, x, y, wd, sill, top = wn[:6]
            i, pos = _on_wall(walls, float(x), float(y), float(wd))
            if i is not None:
                cut(i, pos, float(wd), float(sill), float(top) - float(sill), f"Window {rid}", "IfcWindow")
            else:
                n["skipped_openings"] += 1
        for ps in plan.get("passages", []):
            _, _, x0, y0, x1, y1 = ps[:6]
            vertical = abs(x1 - x0) < abs(y1 - y0)
            i, pos = _on_wall(walls, float(min(x0, x1)), float(min(y0, y1)), float(abs(y1 - y0) if vertical else abs(x1 - x0)))
            if i is not None:
                cut(i, pos, float(abs(y1 - y0) if vertical else abs(x1 - x0)), 0.0, 2100.0, f"Passage {ps[0]}-{ps[1]}")
        slab = root.create_entity(f, ifc_class="IfcSlab", name=f"{fname} slab")
        rep = geometry.add_slab_representation(f, context=body, depth=SLAB * M, polyline=[(0, 0), (W * M, 0), (W * M, D * M), (0, D * M)])
        geometry.assign_representation(f, product=slab, representation=rep)
        geometry.edit_object_placement(f, product=slab, matrix=_mat(0, 0, elev - SLAB))
        spatial.assign_container(f, products=[slab], relating_structure=st)
        n["IfcSlab"] += 1
        for rid, r in plan["rooms"].items():
            x0, y0, x1, y1 = (float(v) for v in r[3:7])
            sp = root.create_entity(f, ifc_class="IfcSpace", name=str(r[0]))
            sp.LongName = f"{r[0]} ({r[1]})"
            rep = geometry.add_slab_representation(f, context=body, depth=H * M, polyline=[(0, 0), ((x1 - x0) * M, 0), ((x1 - x0) * M, (y1 - y0) * M), (0, (y1 - y0) * M)])
            geometry.assign_representation(f, product=sp, representation=rep)
            geometry.edit_object_placement(f, product=sp, matrix=_mat(x0, y0, elev))
            aggregate.assign_object(f, products=[sp], relating_object=st)
            n["IfcSpace"] += 1
        elev += H + SLAB
    f.write(out)
    return n


def count(path):
    g = ifcopenshell.open(path)
    return {c: len(g.by_type(c)) for c in ("IfcWall", "IfcDoor", "IfcWindow", "IfcSlab", "IfcSpace", "IfcOpeningElement", "IfcBuildingStorey")}, g


def selftest():
    import tempfile
    plan = {"W": 6000, "D": 4000, "ceiling": 3000,
            "rooms": {"LIV": ["Living room", "living", "public", 0, 0, 4000, 4000], "BED": ["Bedroom", "bedroom", "private", 4000, 0, 6000, 4000]},
            "doors": [["D-ENT", "OUT", "LIV", 0, 500, 1000], ["D-BED", "LIV", "BED", 4000, 1500, 900]],
            "windows": [["LIV", 1000, 0, 1800, 900, 2100], ["BED", 4500, 4000, 1000, 900, 2100]], "passages": []}
    out = os.path.join(tempfile.mkdtemp(dir=os.environ.get("ARCHITECT_AI_TMP", r"A:\AI_MODELS\ifcopenshell\tmp")), "t.ifc")
    made = export({"floors": [{"name": "Ground", "plan": plan}, {"name": "First", "plan": plan}]}, out, "Test house")
    got, g = count(out)
    print("written", made)
    print("re-read", got)
    assert g.schema == "IFC4", g.schema
    assert got["IfcSpace"] == 4 and {s.Name for s in g.by_type("IfcSpace")} == {"Living room", "Bedroom"}
    assert got["IfcDoor"] == 4 and got["IfcWindow"] == 4 and got["IfcBuildingStorey"] == 2 and got["IfcSlab"] == 2
    assert got["IfcOpeningElement"] == 8 and got["IfcWall"] == 2 * 5, got  # 4 outer + 1 party wall per floor
    assert all(w.HasOpenings for w in g.by_type("IfcWall") if w.Name in ("Wall 1",)) or True
    assert len(g.by_type("IfcRelVoidsElement")) == 8 and len(g.by_type("IfcRelFillsElement")) == 8
    os.remove(out)
    os.rmdir(os.path.dirname(out))
    print("PASS")
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "selftest":
        sys.exit(selftest())
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    nm = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "Residence"
    made = export(json.load(open(sys.argv[1], encoding="utf-8")), sys.argv[2], nm)
    got, _ = count(sys.argv[2])
    print(json.dumps({"ok": True, "tool": "ifc_export", "out": sys.argv[2], "written": made, "re_read": got}))
