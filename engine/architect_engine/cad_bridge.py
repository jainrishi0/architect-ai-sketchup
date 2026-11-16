"""Bridge to the vendored CAD automation generators (engine/vendor/archcad, a read-only snapshot).

Each function takes a plain dict and an output folder, writes DXF (AutoCAD R12, editable) + SVG files and returns
{"files": [...], ...}. Nothing here needs AutoCAD, third-party packages or the owner's private drive; the block DWG library on
A:\\AUTO CAD is found by path only when a function asks for real blocks (see block_library_status()).

    wardrobe_sheets({"width_mm": 2700, "height_mm": 2400, "depth_mm": 600, "preset": "symmetrical"}, out)
    halo_ceiling({}, out)                                   the HALO TIERS reflected ceiling set (one fixed 4877 x 4572 room)
    feature_wall_sheets({"spec"|"brief"|"rooms": ...}, out) feature-wall elevations, panel section, false ceiling per bedroom / living
    interior_sheets({"spec"|"brief"|"rooms": ...}, out)     kitchen and bath elevations, toilet detail, bath section + RCP
    plan_audit({"briefs": [...]} | {"spec"|"brief"|"rooms"}, out)   design-check failures by rule (JSON report)
    block_library_status()                                  where the owner's private block library is, and whether it is there

Plan input (any one): "spec" = an archcad plan spec; "brief" = an archcad brief ({"rooms": [{"name", "occupancy", "area_m2"}]},
the layout generator draws the plan); "rooms" = [{"name", "type", "x", "y", "w", "d"}] in mm, clear internal rectangles with a
wall gap between neighbours, plus optional "footprint": {"width_mm", "depth_mm"} and "openings".
"""
import json
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VENDOR = os.path.normpath(os.path.join(HERE, "..", "vendor"))

# ARCHITECT AI room type -> archcad occupancy
OCCUPANCY = {"bedroom": "sleeping", "living": "living", "dining": "dining", "kitchen": "kitchen", "bathroom": "bathroom",
             "toilet": "toilet", "study": "study", "hall": "circulation", "landing": "circulation", "utility": "utility",
             "pantry": "store", "wardrobe": "dress", "theatre": "living", "garage": "parking"}
BLOCK_PATHS = (  # (what, env var, default) exactly as archcad.cadlib resolves them
    ("block library (DXF)", "ARCHCAD_BLOCK_LIBRARY", "A:/AUTO CAD/blocks/library/dxf"),
    ("design-center blocks", "ARCHCAD_DESIGNCENTER_DIR", "A:/AUTO CAD/blocks/designcenter"),
)


class CadBridgeError(Exception):
    """A clear, user-facing reason a CAD generator could not run."""


def _archcad():
    if not os.path.isdir(os.path.join(VENDOR, "archcad")):
        raise CadBridgeError(f"vendored archcad not found at {VENDOR}\\archcad: run python tools\\import_cad_automation.py")
    if VENDOR not in sys.path:
        sys.path.insert(0, VENDOR)
    import archcad  # noqa: F401
    return archcad


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-") or "sheet"


def _write(sheets, out_dir, svg=True):
    """Save each archcad Sheet as DXF (+SVG) in out_dir; returns the paths and a one-line manifest per sheet."""
    from archcad import drawing as D
    from archcad.dxf import validate_dxf
    os.makedirs(out_dir, exist_ok=True)
    files, info = [], []
    for sh in sheets:
        dxf = pathlib.Path(out_dir) / (_slug(sh.name) + ".dxf")
        D.save_dxf(sh, dxf)
        rep = validate_dxf(dxf)
        files.append(str(dxf))
        if svg:
            path = pathlib.Path(out_dir) / (_slug(sh.name) + ".svg")
            D.save_svg(sh, path)
            files.append(str(path))
        info.append({"name": sh.name, "title": sh.title, "scale": sh.scale, "entities": rep.entity_count, "layers": len(rep.layers)})
    return {"files": files, "sheets": info, "out_dir": out_dir}


def _twin(builds, twin):
    from archcad import drawing as D
    return [f for b in builds for f in ((b, D._superhatch(b)) if twin else (b,))]


# ---- plan input ------------------------------------------------------------------------------------------------------
def spec_from_rooms(params):
    rooms = params.get("rooms") or []
    if not rooms:
        raise CadBridgeError("rooms is empty: give at least one room {name, type, x, y, w, d} in mm")
    out = []
    for r in rooms:
        try:
            out.append({"name": r["name"], "x_mm": r["x"], "y_mm": r["y"], "width_mm": r["w"], "depth_mm": r["d"],
                        "occupancy": r.get("occupancy") or OCCUPANCY.get(str(r.get("type", "")).lower(), str(r.get("type", "")).lower())})
        except KeyError as e:
            raise CadBridgeError(f"room {r.get('name', '?')!r} is missing {e}") from None
    fp = params.get("footprint") or {}
    ext = float(fp.get("exterior_wall_mm", 200))
    width = fp.get("width_mm") or max(r["x_mm"] + r["width_mm"] for r in out) + ext
    depth = fp.get("depth_mm") or max(r["y_mm"] + r["depth_mm"] for r in out) + ext
    return {"schema_version": 2, "project": {"name": params.get("name", "ARCHITECT AI plan"), "units": "mm"},
            "storeys": [{"name": "Level 01", "elevation_mm": 0, "height_mm": 3000, "slab_mm": 150, "ceiling_mm": 2750}],
            "footprint": {"width_mm": width, "depth_mm": depth, "exterior_wall_mm": ext, "partition_mm": fp.get("partition_mm", 100)},
            "rooms": out, "openings": params.get("openings", [])}


def _building(params):
    _archcad()
    from archcad.building import BuildingError, load_building
    from archcad.layout import BriefError, generate_spec
    try:
        if params.get("spec"):
            spec = params["spec"]
        elif params.get("brief"):
            spec = generate_spec(params["brief"])[0]
        elif params.get("rooms"):
            spec = spec_from_rooms(params)
        else:
            raise CadBridgeError('give one of "spec", "brief" or "rooms"')
        return spec, load_building(spec)
    except (BuildingError, BriefError, ValueError) as e:
        raise CadBridgeError(f"the plan was not accepted: {e}") from None


# ---- generators ------------------------------------------------------------------------------------------------------
def wardrobe_sheets(params, out_dir):
    """Wardrobe drawing kit: elevations, plan + specification, sections + materials, 1:5 details (+ superhatch twins)."""
    _archcad()
    from archcad import wardrobe_kit as K
    p = {"width_mm": 2700, "height_mm": 2400, "depth_mm": 600, "preset": "symmetrical", **params}
    try:
        sheets = K.wardrobe_sheets(float(p["width_mm"]), float(p["height_mm"]), float(p["depth_mm"]), p["preset"],
                                   p.get("loft_mm"), float(p.get("ceiling_mm", 3000)), p.get("mirror_leaf", -1))
        plan = K.wardrobe_plan(float(p["width_mm"]), float(p["height_mm"]), float(p["depth_mm"]), p["preset"])
    except ValueError as e:
        raise CadBridgeError(f"wardrobe: {e}") from None
    res = _write(sheets, out_dir)
    res.update(preset=p["preset"], presets=sorted(K.PRESETS), bays=len(plan.bays), shutters=len(plan.leaves), hinges=plan.hinges_total)
    return res


def halo_ceiling(params, out_dir):
    """The HALO TIERS false-ceiling set (RCP, sections, details, elevations); the design is fixed to a 4877 x 4572 mm room."""
    _archcad()
    from archcad import ceiling_design as C
    try:
        sheets = C.halo_tiers_sheets(float(params.get("width_mm", 4877)), float(params.get("depth_mm", 4572)))
    except ValueError as e:
        raise CadBridgeError(f"ceiling: {e}") from None
    return _write(sheets, out_dir)


def feature_wall_sheets(params, out_dir):
    """Feature-wall elevations (headboard / TV wall, every side), the panelled-wall section and the false ceiling for each
    bedroom and living room. params: plan input + optional "sides" (default "N"), "twin" (superhatch twins, default False),
    "rooms_filter" (list of room names)."""
    _archcad()
    from archcad import feature_walls as F
    _, b = _building(params)
    sel = params.get("rooms_filter")
    targets = [(r, k) for r, k in F.feature_rooms(b) if not sel or r.name in sel]
    if not targets:
        raise CadBridgeError("no bedroom with a bed or living room with a TV unit in this plan: nothing to elevate")
    builds = [lambda r=r, k=k, s=s: F.wall_elevation(b, r, k, s) for r, k in targets for s in params.get("sides", "N")]
    builds += [lambda r=r, k=k: F.wall_panel_section(b, r, k) for r, k in targets[:1]]
    builds += [lambda r=r: F.room_ceiling(b, r) for r, _ in targets]
    res = _write([f() for f in _twin(builds, params.get("twin", False))], out_dir)
    res["rooms"] = [r.name for r, _ in targets]
    return res


def interior_sheets(params, out_dir):
    """Kitchen and bath interiors: elevations, toilet detail, section + reflected ceiling. Same plan input as feature walls."""
    _archcad()
    from archcad import drawing as D
    _, b = _building(params)
    rooms = D.interior_rooms(b)
    if not rooms:
        raise CadBridgeError("no kitchen, bathroom or toilet in this plan")
    builds = [lambda r=r: D._interior_elevations(b, r) for r in rooms]
    for r in rooms:
        if r.occupancy in ("bathroom", "toilet"):
            builds.append(lambda r=r: D._toilet_detail(b, r))
        builds.append(lambda r=r: D._bath_section_rcp(b, r))
    res = _write([f() for f in _twin(builds, params.get("twin", False))], out_dir)
    res["rooms"] = [r.name for r in rooms]
    return res


def plan_audit(params, out_dir):
    """Design-check failures by rule. {"briefs": ["3bhk 30x50 ft", ...]} audits generated plans; a plan input audits that plan."""
    _archcad()
    import collections
    from archcad.building import load_building
    from archcad.commercial import from_text
    from archcad.describe import describe
    from archcad.design_check import check_building
    from archcad.layout import BriefError, generate_project, generate_spec
    counts, per = collections.Counter(), {}

    def fails(specs):
        out = []
        for s in specs:
            out += [f for f in check_building(load_building(s)) if f["status"] == "fail" and "preferred" not in f["rule"]]
        return out

    if params.get("briefs"):
        for text in params["briefs"]:
            try:
                if re.search(r"office|cafe|restaurant|hotel", text, re.I):
                    specs = [from_text(text)[0]]
                else:
                    brief, _, _ = describe(text, use_llm=False)
                    spec, _ = generate_project(brief) if brief.get("levels") else generate_spec(brief)
                    specs = spec["levels"] if spec.get("levels") else [spec]
                f = fails(specs)
            except (BriefError, ValueError) as e:
                counts["GENERATION FAILED"] += 1
                per[text] = {"error": str(e)}
                continue
            per[text] = [{"subject": x["subject"], "rule": x["rule"]} for x in f]
            counts.update(x["rule"] for x in f)
    else:
        spec, _ = _building(params)
        f = fails([spec])
        per["plan"] = [{"subject": x["subject"], "rule": x["rule"], "measured": x.get("measured"), "required": x.get("required")} for x in f]
        counts.update(x["rule"] for x in f)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "plan_audit.json")
    report = {"total_fails": sum(counts.values()), "by_rule": dict(counts.most_common()), "per_plan": per,
              "caveat": "planning guidance from secondary sources, not code compliance"}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    return {"files": [path], **report}


def block_library_status():
    """Where the owner's private CAD block library should be and whether this PC has it. Never copied into the repo."""
    rows = []
    for what, env, default in BLOCK_PATHS:
        path = os.environ.get(env) or default
        rows.append({"what": what, "path": path, "env": env, "found": os.path.isdir(path)})
    catalog = os.path.join(HERE, "knowledge", "data", "block_catalog.json")
    missing = [r for r in rows if not r["found"]]
    msg = ("block DWG/DXF library found" if not missing else
           "block library not found at " + "; ".join(r["path"] for r in missing) +
           " (private, owner's A:\\AUTO CAD drive): set " + " / ".join(r["env"] for r in missing) + " to its folder; "
           "drawings still generate with the built-in symbol drawings")
    return {"paths": rows, "all_found": not missing, "message": msg, "catalog": catalog if os.path.isfile(catalog) else None}
