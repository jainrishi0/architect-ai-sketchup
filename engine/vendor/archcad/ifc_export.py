"""IFC4 export and independent validation through IfcOpenShell.

IfcOpenShell is optional: it lives in the project's `.venv-ifc` (see
scripts/install_ifc.ps1). Nothing here hand-writes IFC; every entity comes from
the IfcOpenShell API, and the result is reopened, schema-validated and its
geometry tessellated before it is reported as valid.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from archcad.building import Building, Opening, Rect, load_building


class IfcUnavailable(RuntimeError):
    """IfcOpenShell is not installed in this interpreter."""


def _api():
    try:
        import numpy as np
        import ifcopenshell
        import ifcopenshell.api.aggregate
        import ifcopenshell.api.context
        import ifcopenshell.api.feature
        import ifcopenshell.api.geometry
        import ifcopenshell.api.project
        import ifcopenshell.api.pset
        import ifcopenshell.api.root
        import ifcopenshell.api.spatial
        import ifcopenshell.api.unit
    except ImportError as exc:
        raise IfcUnavailable("IfcOpenShell is not installed; run scripts\\install_ifc.ps1") from exc
    return ifcopenshell, ifcopenshell.api, np


def _matrix(np: Any, x_mm: float, y_mm: float, z_mm: float, along_y: bool) -> Any:
    """Placement in metres; along_y rotates the local X axis onto global Y."""
    m = np.eye(4)
    if along_y:
        m[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
    m[:3, 3] = [x_mm / 1000, y_mm / 1000, z_mm / 1000]
    return m


def _box_axes(r: Rect) -> tuple[bool, float, float, float, float]:
    """Wall-style extrusion of a rectangle: (along_y, origin x, origin y, length, thickness).

    Local X runs along the length and local +Y across the thickness, so a
    north-south rectangle is placed at its east edge after rotating 90 degrees.
    """
    if r.w >= r.h:
        return False, r.x0, r.y0, r.w, r.h
    return True, r.x1, r.y0, r.h, r.w


def export_ifc(spec: dict[str, Any], path: Path) -> dict[str, int]:
    """One IfcBuildingStorey per level (a single-storey spec is one level)."""
    ifcopenshell, api, np = _api()
    levels = spec.get("levels") or [spec]
    b: Building = load_building(levels[0])
    f = api.project.create_file(version="IFC4")
    project = api.root.create_entity(f, ifc_class="IfcProject", name=b.name)
    api.unit.assign_unit(f, length={"is_metric": True, "raw": "MILLIMETERS"})
    model = api.context.add_context(f, context_type="Model")
    body = api.context.add_context(f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model)
    site = api.root.create_entity(f, ifc_class="IfcSite", name="Synthetic Site")
    building = api.root.create_entity(f, ifc_class="IfcBuilding", name=b.name)
    api.aggregate.assign_object(f, products=[site], relating_object=project)
    api.aggregate.assign_object(f, products=[building], relating_object=site)
    totals = {"walls": 0, "spaces": 0, "openings": 0, "storeys": len(levels)}
    for index, level in enumerate(levels):
        b = load_building(level)
        storey = api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=level["storeys"][0].get("name", f"Level {index:02d}"))
        storey.Elevation = b.elevation
        api.aggregate.assign_object(f, products=[storey], relating_object=building)
        counts = _export_level(api, np, f, body, b, storey, top=index == len(levels) - 1)
        for k in ("walls", "spaces", "openings"):
            totals[k] += counts[k]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".ifc.tmp")
    f.write(str(tmp))
    tmp.replace(path)
    return totals


def _export_level(api: Any, np: Any, f: Any, body: Any, b: Building, storey: Any, top: bool) -> dict[str, int]:
    z0 = b.elevation

    wall_h = (b.storey_height - b.slab) / 1000
    contained = []
    walls: dict[Rect, Any] = {}
    for i, r in enumerate(b.wall_rects(), 1):
        along_y, ox, oy, length, thick = _box_axes(r)
        wall = api.root.create_entity(f, ifc_class="IfcWall", name=f"W-{i:02d}")
        rep = api.geometry.add_wall_representation(f, context=body, length=length / 1000, height=wall_h, thickness=thick / 1000)
        api.geometry.assign_representation(f, product=wall, representation=rep)
        api.geometry.edit_object_placement(f, product=wall, matrix=_matrix(np, ox, oy, z0, along_y))
        external = r.x0 <= b.footprint.x0 or r.y0 <= b.footprint.y0 or r.x1 >= b.footprint.x1 or r.y1 >= b.footprint.y1
        pset = api.pset.add_pset(f, product=wall, name="Pset_WallCommon")
        api.pset.edit_pset(f, pset=pset, properties={"IsExternal": bool(external), "LoadBearing": bool(external)})
        qto = api.pset.add_qto(f, product=wall, name="Qto_WallBaseQuantities")
        api.pset.edit_qto(f, qto=qto, properties={"Length": length, "Height": wall_h * 1000, "Width": thick,
                                                   "GrossVolume": length * thick * wall_h * 1000 / 1e9})
        walls[r] = wall
        contained.append(wall)

    fp = b.footprint
    outline = [(fp.x0 / 1000, fp.y0 / 1000), (fp.x1 / 1000, fp.y0 / 1000), (fp.x1 / 1000, fp.y1 / 1000), (fp.x0 / 1000, fp.y1 / 1000)]
    slabs = [(f"Floor slab {storey.Name}", z0 - b.slab, "FLOOR")] + ([("Roof slab", z0 + b.storey_height - b.slab, "ROOF")] if top else [])
    for name, z, kind in slabs:
        slab = api.root.create_entity(f, ifc_class="IfcSlab", name=name, predefined_type=kind)
        rep = api.geometry.add_slab_representation(f, context=body, depth=b.slab / 1000, polyline=outline)
        api.geometry.assign_representation(f, product=slab, representation=rep)
        api.geometry.edit_object_placement(f, product=slab, matrix=_matrix(np, 0, 0, z, False))
        contained.append(slab)

    for room in b.rooms:
        r = room.rect
        space = api.root.create_entity(f, ifc_class="IfcSpace", name=room.name, predefined_type="INTERNAL")
        space.LongName = room.name
        poly = [(r.x0 / 1000, r.y0 / 1000), (r.x1 / 1000, r.y0 / 1000), (r.x1 / 1000, r.y1 / 1000), (r.x0 / 1000, r.y1 / 1000)]
        rep = api.geometry.add_slab_representation(f, context=body, depth=b.ceiling / 1000, polyline=poly)
        api.geometry.assign_representation(f, product=space, representation=rep)
        api.geometry.edit_object_placement(f, product=space, matrix=_matrix(np, 0, 0, z0, False))
        api.aggregate.assign_object(f, products=[space], relating_object=storey)
        common = api.pset.add_pset(f, product=space, name="Pset_SpaceCommon")
        api.pset.edit_pset(f, pset=common, properties={"Reference": room.occupancy or room.name, "IsExternal": False})
        qto = api.pset.add_qto(f, product=space, name="Qto_SpaceBaseQuantities")
        api.pset.edit_qto(f, qto=qto, properties={"NetFloorArea": room.area_m2, "NetPerimeter": 2 * (r.w + r.h),
                                                   "NetVolume": room.area_m2 * b.ceiling / 1000, "Height": b.ceiling})

    for o in b.openings:
        host_rect = b.host_wall(o)
        host = walls[host_rect]
        along_y, ox, oy, _, thick = _box_axes(host_rect)
        a, c = o.along()
        # opening box spans the full host thickness (+1 mm each side for a clean void)
        if along_y:
            origin = (host_rect.x1 + 1, a)
        else:
            origin = (a, host_rect.y0 - 1)
        opening = api.root.create_entity(f, ifc_class="IfcOpeningElement", name=f"{storey.Name} {o.name}-void")
        rep = api.geometry.add_wall_representation(f, context=body, length=o.width / 1000, height=o.height / 1000, thickness=(thick + 2) / 1000)
        api.geometry.assign_representation(f, product=opening, representation=rep)
        api.geometry.edit_object_placement(f, product=opening, matrix=_matrix(np, *origin, z0 + o.sill, along_y))
        api.feature.add_feature(f, feature=opening, element=host)
        if o.kind == "opening":
            continue
        cls = "IfcDoor" if o.kind == "door" else "IfcWindow"
        filling = api.root.create_entity(f, ifc_class=cls, name=o.name)
        filling.OverallWidth, filling.OverallHeight = o.width, o.height
        panel = api.geometry.add_wall_representation(f, context=body, length=o.width / 1000, height=o.height / 1000, thickness=0.05)
        api.geometry.assign_representation(f, product=filling, representation=panel)
        # 50 mm panel centred in the wall; a rotated wall's local +Y points to -X.
        mid = (host_rect.x1 - thick / 2 + 25, a) if along_y else (a, host_rect.y0 + thick / 2 - 25)
        api.geometry.edit_object_placement(f, product=filling, matrix=_matrix(np, *mid, z0 + o.sill, along_y))
        api.feature.add_filling(f, opening=opening, element=filling)
        contained.append(filling)

    api.spatial.assign_container(f, products=contained, relating_structure=storey)
    return {"walls": len(walls), "spaces": len(b.rooms), "openings": len(b.openings)}


def validate_ifc(path: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Reopen the file, schema-validate it, check relationships and geometry."""
    ifcopenshell, _, _ = _api()
    import logging
    import ifcopenshell.geom
    import ifcopenshell.validate

    levels = [load_building(lv) for lv in (spec.get("levels") or [spec])]
    f = ifcopenshell.open(str(path))
    problems: list[str] = []

    class Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            problems.append(f"schema: {record.getMessage()[:200]}")

    logger = logging.getLogger(f"ifc-validate-{id(f)}")
    logger.addHandler(Collect())
    logger.setLevel(logging.ERROR)
    logger.propagate = False
    ifcopenshell.validate.validate(f, logger)

    counts = {cls: len(f.by_type(cls)) for cls in ("IfcWall", "IfcSlab", "IfcSpace", "IfcOpeningElement", "IfcDoor", "IfcWindow")}
    expected = {
        "IfcSpace": sum(len(b.rooms) for b in levels), "IfcOpeningElement": sum(len(b.openings) for b in levels),
        "IfcDoor": sum(o.kind == "door" for b in levels for o in b.openings),
        "IfcWindow": sum(o.kind == "window" for b in levels for o in b.openings),
        "IfcSlab": len(levels) + 1, "IfcBuildingStorey": len(levels),
    }
    counts["IfcBuildingStorey"] = len(f.by_type("IfcBuildingStorey"))
    for cls, want in expected.items():
        if counts[cls] != want:
            problems.append(f"{cls}: {counts[cls]} in file, model has {want}")
    import ifcopenshell.util.element as element
    for product in f.by_type("IfcSpace") + f.by_type("IfcWall"):
        qtos = [k for k in element.get_psets(product, qtos_only=True)]
        if not qtos:
            problems.append(f"{product.is_a()} {product.Name} has no base quantities")
    area = sum(element.get_psets(sp, qtos_only=True).get("Qto_SpaceBaseQuantities", {}).get("NetFloorArea", 0) for sp in f.by_type("IfcSpace"))
    model_area = sum(r.area_m2 for b in levels for r in b.rooms)
    if not math.isclose(area, model_area, rel_tol=1e-6):
        problems.append(f"space area in IFC {area:.2f} m2 != model {model_area:.2f} m2")
    counts["NetFloorArea_m2"] = round(area, 2)
    for opening in f.by_type("IfcOpeningElement"):
        if not opening.VoidsElements:
            problems.append(f"{opening.Name} voids no wall")
    for filling in f.by_type("IfcDoor") + f.by_type("IfcWindow"):
        if not filling.FillsVoids:
            problems.append(f"{filling.Name} fills no opening")

    settings = ifcopenshell.geom.settings()
    shapes = 0
    volume_m3 = 0.0
    for product in f.by_type("IfcWall") + f.by_type("IfcSlab") + f.by_type("IfcDoor") + f.by_type("IfcWindow"):
        try:
            shape = ifcopenshell.geom.create_shape(settings, product)
            verts = shape.geometry.verts
            if len(verts) < 9:
                raise ValueError("empty geometry")
            shapes += 1
        except Exception as exc:  # noqa: BLE001 - every failure is reported, none is fatal here
            problems.append(f"geometry {product.is_a()} {product.Name}: {exc}")
    # wall volume as built (openings subtracted) vs. the model's wall region
    region = sum(sum(r.w * r.h for r in b.wall_rects()) * (b.storey_height - b.slab) for b in levels) / 1e9
    voids = sum(o.width * o.height * o.rect.w * o.rect.h / max(o.rect.w, o.rect.h) for b in levels for o in b.openings) / 1e9
    for wall in f.by_type("IfcWall"):
        try:
            shape = ifcopenshell.geom.create_shape(settings, wall)
            volume_m3 += _mesh_volume(shape.geometry.verts, shape.geometry.faces)
        except Exception:  # noqa: BLE001 - already reported above
            pass
    expected_volume = region - voids
    if not math.isclose(volume_m3, expected_volume, rel_tol=0.01):
        problems.append(f"wall volume {volume_m3:.3f} m3 != model {expected_volume:.3f} m3 (openings not cut?)")
    return {
        "passed": not problems, "schema": f.schema, "counts": counts, "geometry_ok": shapes,
        "wall_volume_m3": round(volume_m3, 3), "expected_wall_volume_m3": round(expected_volume, 3),
        "problems": problems[:50],
    }


def _mesh_volume(verts: Any, faces: Any) -> float:
    v = list(verts)
    total = 0.0
    for i in range(0, len(faces), 3):
        a, b, c = (faces[i + k] * 3 for k in range(3))
        ax, ay, az = v[a:a + 3]; bx, by, bz = v[b:b + 3]; cx, cy, cz = v[c:c + 3]
        total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return abs(total) / 6
