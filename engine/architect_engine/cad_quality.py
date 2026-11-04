"""CAD quality report: drafting problems in a DXF, reported with location. The file is never changed.

Tolerances are relative to the drawing (REL_TOL of its extents diagonal), never an assumed unit.
Checks run on model-space entities as drawn (block contents are reported once, in the inventory).
"""

import math
from collections import defaultdict
from pathlib import Path

from .cad_inventory import LIST_LIMIT, read, sha256

REL_TOL = 1e-4  # 0.01 % of the drawing size: "almost touching / almost closed"
OUTLIER_FACTOR = 100  # extents > 100x the size of where 98 % of the drawing is -> stray far-away entities


def _noop(progress, message=""):
    pass


def _ends(e):
    t = e.dxftype()
    if t == "LINE":
        return [tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]]
    if t == "LWPOLYLINE" and not e.closed and len(e) > 1:
        pts = e.get_points("xy")
        return [pts[0], pts[-1]]
    return []


def _centre(e):
    from ezdxf import bbox

    b = bbox.extents([e], fast=True)
    return ((b.extmin.x + b.extmax.x) / 2, (b.extmin.y + b.extmax.y) / 2) if b.has_data else None


def _quantile(values, q):
    s = sorted(values)
    return s[min(len(s) - 1, max(0, int(q * (len(s) - 1))))]


def quality(path, report=_noop):
    from ezdxf import bbox, path as ezpath

    report(0.05, "reading drawing")
    p, doc, auditor, digest = read(path)
    msp = doc.modelspace()
    entities = list(msp)
    ext = bbox.extents(msp, fast=True)
    diag = math.hypot(ext.size.x, ext.size.y) if ext.has_data else 0.0
    # Size of where the drawing really is (1st-99th percentile of entity centres): one stray entity far away
    # must not inflate the tolerance and hide real problems.
    centres = [(c, e) for e in entities if (c := _centre(e))]
    core = diag
    if len(centres) >= 20:
        xs, ys = [c[0] for c, _ in centres], [c[1] for c, _ in centres]
        core = math.hypot(_quantile(xs, 0.99) - _quantile(xs, 0.01), _quantile(ys, 0.99) - _quantile(ys, 0.01)) or diag
    tol = core * REL_TOL
    out = {"file": str(p), "sha256": digest, "tolerance_drawing_units": tol,
           "tolerance_rule": f"{REL_TOL * 100:g} % of the size of the main drawing area"}

    report(0.2, "open polylines and unclosed boundaries")
    open_pl = []
    for e in msp.query("LWPOLYLINE POLYLINE"):
        closed = e.closed if e.dxftype() == "LWPOLYLINE" else e.is_closed
        if closed:
            continue
        pts = e.get_points("xy") if e.dxftype() == "LWPOLYLINE" else [tuple(v.dxf.location)[:2] for v in e.vertices]
        if len(pts) < 2:
            continue
        gap = math.dist(pts[0], pts[-1])
        open_pl.append({"handle": e.dxf.handle, "layer": e.dxf.layer, "vertices": len(pts), "end_gap": gap,
                        "almost_closed": 0 < gap <= tol})
    out["open_polylines"] = sorted(open_pl, key=lambda r: r["end_gap"])[:LIST_LIMIT]
    out["open_polyline_count"] = len(open_pl)
    out["unclosed_boundaries"] = [r for r in open_pl if r["almost_closed"]][:LIST_LIMIT]

    report(0.4, "line ends that almost meet")
    cells = defaultdict(list)
    size = tol or 1.0
    for e in entities:
        for pt in _ends(e):
            cells[(int(pt[0] // size), int(pt[1] // size))].append((pt, e.dxf.handle, e.dxf.layer))
    near = []
    seen = set()
    for (cx, cy), items in cells.items():
        neighbours = [x for dx in (-1, 0, 1) for dy in (-1, 0, 1) for x in cells.get((cx + dx, cy + dy), [])]
        for a in items:
            for b in neighbours:
                if a[1] == b[1]:
                    continue
                d = math.dist(a[0], b[0])
                key = tuple(sorted((a[1], b[1])))
                if 0 < d <= tol and key not in seen:
                    seen.add(key)
                    near.append({"handles": list(key), "layers": sorted({a[2], b[2]}), "gap": d, "at": list(a[0])})
    out["near_miss_joints"] = near[:LIST_LIMIT]
    out["near_miss_count"] = len(near)

    report(0.6, "overlapping lines")
    groups = defaultdict(list)
    for e in msp.query("LINE"):
        a, b = tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]
        L = math.dist(a, b)
        if L == 0:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        if ux < 0 or (ux == 0 and uy < 0):
            ux, uy = -ux, -uy
        offset = a[0] * uy - a[1] * ux  # signed distance of the infinite line from the origin
        s1, s2 = sorted((a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy))
        groups[(round(ux, 9), round(uy, 9), round(offset / size))].append((s1, s2, e.dxf.handle, e.dxf.layer))
    overlaps = []
    for segs in groups.values():
        segs.sort()
        for i, (s1, s2, h, lay) in enumerate(segs):
            for t1, t2, h2, lay2 in segs[i + 1:]:
                if t1 >= s2:
                    break
                ov = min(s2, t2) - t1
                exact = abs(s1 - t1) < 1e-9 and abs(s2 - t2) < 1e-9  # exact duplicates are in the inventory
                if ov > tol and not exact:
                    overlaps.append({"handles": [h, h2], "layers": sorted({lay, lay2}), "overlap": ov})
    out["overlapping_lines"] = overlaps[:LIST_LIMIT]
    out["overlap_count"] = len(overlaps)

    report(0.75, "unusual coordinates")
    stray = []
    if len(centres) >= 20 and core > 0 and diag > OUTLIER_FACTOR * core:
        mx, my = _quantile(xs, 0.5), _quantile(ys, 0.5)
        far = sorted(centres, key=lambda ce: -math.dist(ce[0], (mx, my)))
        stray = [{"handle": e.dxf.handle, "type": e.dxftype(), "layer": e.dxf.layer, "at": list(c)}
                 for c, e in far if math.dist(c, (mx, my)) > 10 * core][:LIST_LIMIT]
    huge = [e.dxf.handle for c, e in centres if max(abs(c[0]), abs(c[1])) > 1e9][:LIST_LIMIT]
    out["stray_entities"] = stray
    out["huge_coordinates"] = huge

    report(0.85, "layers, references and damaged entities")
    used = {e.dxf.layer for e in entities}
    for blk in doc.blocks:
        used |= {e.dxf.layer for e in blk}
    standard = {"0", "defpoints"}  # created by every CAD program; empty is normal for them
    out["empty_layers"] = sorted(l.dxf.name for l in doc.layers
                                 if l.dxf.name not in used and l.dxf.name.lower() not in standard)
    missing_xrefs = []
    for blk in doc.blocks:
        if blk.block_record.is_xref:
            ref = blk.block.dxf.get("xref_path") or ""
            target = Path(ref) if Path(ref).is_absolute() else p.parent / ref
            if not target.is_file():
                missing_xrefs.append({"block": blk.name, "xref_path": ref})
    out["missing_xrefs"] = missing_xrefs
    damaged = []
    for e in entities:
        if e.dxftype() in ("TEXT", "MTEXT", "INSERT", "DIMENSION", "POINT"):
            continue
        try:
            ezpath.make_path(e)
        except Exception as err:  # geometry that cannot be read is reported, not guessed
            if e.dxftype() in ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "SPLINE", "ELLIPSE", "HATCH"):
                damaged.append({"handle": e.dxf.handle, "type": e.dxftype(), "layer": e.dxf.layer, "error": str(err)})
    out["damaged_entities"] = damaged[:LIST_LIMIT]
    out["structure_errors"] = [str(err.message) for err in auditor.errors][:LIST_LIMIT]
    units = doc.header.get("$INSUNITS", 0)
    out["missing_units"] = units == 0

    report(0.98, "confirming the original file is unchanged")
    out["source_unchanged"] = sha256(p) == digest
    out["summary"] = {k: (len(v) if isinstance(v, list) else v) for k, v in out.items()
                      if k in ("open_polyline_count", "unclosed_boundaries", "near_miss_count", "overlap_count",
                               "stray_entities", "huge_coordinates", "empty_layers", "missing_xrefs",
                               "damaged_entities", "structure_errors", "missing_units")}
    report(1.0, "done")
    return out
