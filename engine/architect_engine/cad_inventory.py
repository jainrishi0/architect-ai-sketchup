"""DXF inventory: exactly what a drawing contains, in its own coordinates and units.

No interpretation and no guessing: units come only from the header, coordinates are reported raw,
and anything missing or unsupported is flagged for the user. Recognition rules build on this later.

CLI:  .venv\\Scripts\\python -m architect_engine.cad_inventory drawing.dxf [--json report.json]
"""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

MAX_BYTES = 200 * 1024 * 1024
SUPPORTED = {"LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "INSERT", "HATCH", "TEXT", "MTEXT", "DIMENSION"}
LIST_LIMIT = 200  # cap long lists (texts, handles) so reports stay readable


def _noop(progress, message=""):
    pass


def _key(*values):
    # exact-geometry key; 9 decimals only removes float noise, never real drafting differences
    return tuple(round(v, 9) for v in values)


def _geometry_key(e):
    t = e.dxftype()
    if t == "LINE":
        a, b = sorted([tuple(e.dxf.start), tuple(e.dxf.end)])
        return (t, _key(*a, *b))
    if t == "CIRCLE":
        return (t, _key(*e.dxf.center, e.dxf.radius))
    if t == "ARC":
        return (t, _key(*e.dxf.center, e.dxf.radius, e.dxf.start_angle, e.dxf.end_angle))
    if t == "LWPOLYLINE":
        return (t, _key(*[c for p in e.get_points("xyb") for c in p]), e.closed)
    return None


def _zero_length(e):
    t = e.dxftype()
    if t == "LINE":
        return e.dxf.start == e.dxf.end
    if t in ("CIRCLE", "ARC"):
        return e.dxf.radius == 0
    return False


def _units(doc):
    from ezdxf import units

    code = doc.header.get("$INSUNITS", 0)
    out = {"insunits": code, "name": units.unit_name(code) if code else None,
           "measurement": {0: "imperial", 1: "metric"}.get(doc.header.get("$MEASUREMENT")),
           "mm_per_unit": None, "needs_user": code == 0}
    if code:
        try:
            out["mm_per_unit"] = units.conversion_factor(code, units.MM)
        except (KeyError, ValueError):
            out["needs_user"] = True  # a code ezdxf cannot convert: ask, never assume
    return out


# DXF $ACADVER and the first 6 bytes of a DWG use the same release codes.
RELEASES = {"AC1009": "R12", "AC1012": "R13", "AC1014": "R14", "AC1015": "2000", "AC1018": "2004",
            "AC1021": "2007", "AC1024": "2010", "AC1027": "2013", "AC1032": "2018"}
DIM_KINDS = {0: "linear", 1: "aligned", 2: "angular", 3: "diameter", 4: "radius", 5: "angular-3pt", 6: "ordinate"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _nesting(blocks_by_name):
    """Depth of block nesting per block name (1 = no nested inserts); cycles reported as None."""
    depth = {}

    def walk(name, stack):
        if name in depth:
            return depth[name]
        if name in stack or name not in blocks_by_name:
            return None if name in stack else 0
        inner = [walk(e.dxf.name, stack | {name}) for e in blocks_by_name[name].query("INSERT")]
        depth[name] = None if None in inner else 1 + max(inner, default=0)
        return depth[name]

    for n in blocks_by_name:
        walk(n, frozenset())
    return depth


def read(path):
    """Validated, read-only open shared by every CAD module: (Path, doc, auditor, sha256 before reading)."""
    import ezdxf
    from ezdxf import recover

    p = Path(str(path))
    if p.suffix.lower() != ".dxf":
        raise ValueError("file must be a .dxf drawing (convert DWG with the free ODA File Converter first)")
    if not p.is_file():
        raise ValueError(f"file not found: {p}")
    if p.stat().st_size > MAX_BYTES:
        raise ValueError(f"file is larger than {MAX_BYTES // 1024 // 1024} MB")
    digest = sha256(p)
    try:
        doc, auditor = recover.readfile(p)  # tolerant reader: damaged files are read and their faults listed
    except (IOError, ezdxf.DXFStructureError) as e:
        raise ValueError(f"not a readable DXF file: {e}")
    return p, doc, auditor, digest


def inventory(path, report=_noop):
    """Returns the inventory dict. `report(progress, message)` may raise to cancel (Phase 2 jobs).
    The file is only read; its SHA-256 is checked before and after to prove it was not changed."""
    from ezdxf import bbox

    report(0.05, "reading drawing")
    p, doc, auditor, digest = read(path)
    msp = doc.modelspace()

    report(0.3, "counting entities")
    by_type, by_layer = Counter(), defaultdict(Counter)
    unsupported = defaultdict(list)
    zero, seen, dupes = [], {}, []
    texts, dims, attribs, hatches = [], [], [], []
    entities = list(msp)
    for i, e in enumerate(entities):
        if i % 2000 == 0:
            report(0.3 + 0.5 * i / max(len(entities), 1), f"entity {i} of {len(entities)}")
        t, layer = e.dxftype(), e.dxf.get("layer", "0")
        by_type[t] += 1
        by_layer[layer][t] += 1
        if t not in SUPPORTED:
            unsupported[t].append(e.dxf.handle)
        if _zero_length(e):
            zero.append({"handle": e.dxf.handle, "type": t, "layer": layer})
        k = _geometry_key(e)
        if k is not None:
            if k in seen:
                dupes.append({"handle": e.dxf.handle, "duplicate_of": seen[k][0], "type": t,
                              "layers": sorted({layer, seen[k][1]})})
            else:
                seen[k] = (e.dxf.handle, layer)
        if t in ("TEXT", "MTEXT") and len(texts) < LIST_LIMIT:
            txt = e.plain_text() if t == "MTEXT" else e.dxf.text
            texts.append({"text": txt, "layer": layer, "at": list(e.dxf.insert)[:2], "handle": e.dxf.handle})
        if t == "DIMENSION" and len(dims) < LIST_LIMIT:
            try:
                measured = e.get_measurement()
                measured = measured if isinstance(measured, (int, float)) else None  # angular dims return a vector
            except Exception:
                measured = None
            dims.append({"handle": e.dxf.handle, "layer": layer, "measured": measured,
                         "kind": DIM_KINDS.get(e.dxf.get("dimtype", 0) & 7, "other"),
                         "text_override": e.dxf.get("text", "") or None})
        if t == "INSERT" and len(attribs) < LIST_LIMIT:
            for a in e.attribs:  # e.g. door / window tags carried by block attributes
                attribs.append({"block": e.dxf.name, "tag": a.dxf.tag, "value": a.dxf.text, "layer": layer,
                                "insert": e.dxf.handle})
        if t == "HATCH" and len(hatches) < LIST_LIMIT:
            hatches.append({"handle": e.dxf.handle, "layer": layer, "pattern": e.dxf.get("pattern_name"),
                            "solid": bool(e.dxf.get("solid_fill", 0)), "boundary_paths": len(e.paths)})

    report(0.85, "layers, blocks and extents")
    layers = []
    for layer in doc.layers:
        name = layer.dxf.name
        layers.append({"name": name, "color": layer.color, "linetype": layer.dxf.get("linetype"),
                       "off": layer.is_off(), "frozen": layer.is_frozen(), "locked": layer.is_locked(),
                       "plot": bool(layer.dxf.get("plot", 1)), "entities": dict(by_layer.get(name, {}))})
    for name in set(by_layer) - {l["name"] for l in layers}:  # entities on layers missing from the table
        layers.append({"name": name, "missing_from_layer_table": True, "entities": dict(by_layer[name])})

    inserts = Counter(e.dxf.name for e in msp.query("INSERT"))
    named = {b.name: b for b in doc.blocks if not b.name.startswith("*")}  # skip layouts, anonymous dim/hatch blocks
    depth = _nesting(named)
    blocks = []
    for name, blk in named.items():
        xref = blk.block_record.is_xref
        blocks.append({"name": name, "inserts_in_model": inserts.get(name, 0),
                       "entities": dict(Counter(e.dxftype() for e in blk)), "xref": xref,
                       "xref_path": blk.block.dxf.get("xref_path") if xref else None,
                       "nesting_depth": depth.get(name),
                       "attribute_tags": sorted({a.dxf.tag for a in blk.query("ATTDEF")})})

    ext = bbox.extents(msp, fast=True)
    extents = {"min": list(ext.extmin)[:2], "max": list(ext.extmax)[:2],
               "size": [ext.size.x, ext.size.y]} if ext.has_data else None

    issues = []
    units = _units(doc)
    if units["needs_user"]:
        issues.append({"severity": "blocking", "issue": "drawing units are not set in the file ($INSUNITS)",
                       "action": "tell ARCHITECT AI the unit the drawing was made in"})
    if unsupported:
        issues.append({"severity": "warning", "issue": f"unsupported entity types: {', '.join(sorted(unsupported))}",
                       "action": "these are reported but not interpreted"})
    if any(b["xref"] for b in blocks):
        issues.append({"severity": "warning", "issue": "drawing references external files (XREF)",
                       "action": "bind XREFs in your CAD program and export again"})
    if dupes:
        issues.append({"severity": "warning", "issue": f"{len(dupes)} exactly duplicated entities",
                       "action": "review; duplicates are ignored, never deleted from your file"})
    if zero:
        issues.append({"severity": "warning", "issue": f"{len(zero)} zero-length entities", "action": "review"})
    if auditor.has_errors:
        issues.append({"severity": "warning", "issue": f"{len(auditor.errors)} DXF structure errors were recovered",
                       "action": "re-export the drawing if results look wrong"})
    paper = sum(len(l) for l in doc.layouts if l.name != "Model")
    if paper:
        issues.append({"severity": "info", "issue": f"{paper} entities in paper-space layouts",
                       "action": "only model space is analysed"})
    if any(d is None for d in depth.values()):
        issues.append({"severity": "warning", "issue": "blocks that insert themselves (circular nesting)",
                       "action": "these blocks cannot be expanded; review in your CAD program"})

    report(0.98, "confirming the original file is unchanged")
    unchanged = sha256(p) == digest
    if not unchanged:  # should never happen: we only read; reported loudly if anything else touched it
        issues.append({"severity": "blocking", "issue": "the file changed while it was being read",
                       "action": "close other programs using it and run the inventory again"})
    report(1.0, "done")
    return {
        "file": str(p), "sha256": digest, "source_unchanged": unchanged,
        "dxf_version": doc.dxfversion, "release": RELEASES.get(doc.dxfversion, "unknown"),
        "units": units, "extents": extents,
        "entity_count": len(entities), "entities_by_type": dict(by_type),
        "layers": sorted(layers, key=lambda l: l["name"].lower()), "blocks": sorted(blocks, key=lambda b: b["name"].lower()),
        "texts": texts, "dimensions": dims, "attributes": attribs, "hatches": hatches,
        "structure_errors": [str(err.message) for err in auditor.errors][:LIST_LIMIT],
        "unsupported": {t: {"count": len(h), "handles": h[:LIST_LIMIT]} for t, h in unsupported.items()},
        "duplicates": dupes[:LIST_LIMIT], "zero_length": zero[:LIST_LIMIT], "issues": issues,
    }


def summary(inv):
    u = inv["units"]
    lines = [f"File: {inv['file']}", f"SHA-256: {inv['sha256']} (unchanged after reading: {inv['source_unchanged']})",
             f"DXF version: {inv['dxf_version']} (AutoCAD {inv['release']})",
             f"Units: {u['name'] or 'NOT SET'}" + (f" (1 unit = {u['mm_per_unit']:g} mm)" if u["mm_per_unit"] else ""),
             f"Extents (drawing units): {inv['extents']}", f"Model-space entities: {inv['entity_count']}",
             "", "Entities by type:"]
    lines += [f"  {t:<12} {n}" for t, n in sorted(inv["entities_by_type"].items(), key=lambda x: -x[1])]
    lines += ["", "Layers (entities):"]
    for l in inv["layers"]:
        flags = " ".join(f for f in ("off", "frozen", "locked") if l.get(f))
        counts = ", ".join(f"{t} {n}" for t, n in l["entities"].items()) or "empty"
        lines.append(f"  {l['name']:<28} {counts}{'  [' + flags + ']' if flags else ''}")
    lines += ["", "Blocks (inserts in model space):"]
    lines += [f"  {b['name']:<28} x{b['inserts_in_model']}  {b['entities']}" for b in inv["blocks"]] or ["  none"]
    lines += ["", f"Texts: {len(inv['texts'])}   Dimensions: {len(inv['dimensions'])}", "", "Issues:"]
    lines += [f"  [{i['severity']}] {i['issue']} -> {i['action']}" for i in inv["issues"]] or ["  none"]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    inv = inventory(sys.argv[1])
    print(summary(inv))
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(inv, indent=2))
