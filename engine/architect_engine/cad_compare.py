"""Compare two inventories of the same drawing (e.g. its DXF and DWG versions). Reports differences only."""

from collections import Counter


def _mm(inv, values):
    f = inv["units"]["mm_per_unit"]
    return [v * f for v in values] if f else None


def _diff_counts(a, b):
    keys = sorted(set(a) | set(b), key=str.lower)
    return {k: {"a": a.get(k, 0), "b": b.get(k, 0)} for k in keys if a.get(k, 0) != b.get(k, 0)}


def compare(a, b):
    out = {"a": a["file"], "b": b["file"], "differences": []}

    def note(area, text):
        out["differences"].append({"area": area, "detail": text})

    ua, ub = a["units"], b["units"]
    out["units"] = {"a": ua["name"], "b": ub["name"]}
    if ua["insunits"] != ub["insunits"]:
        note("units", f"{ua['name'] or 'not set'} vs {ub['name'] or 'not set'}")

    ea, eb = a["extents"], b["extents"]
    out["extents"] = {"a": ea, "b": eb}
    if bool(ea) != bool(eb):
        note("extents", "one drawing has no geometry")
    elif ea:
        sa, sb = _mm(a, ea["size"]), _mm(b, eb["size"])
        if sa and sb:
            ratio = [x / y if y else None for x, y in zip(sa, sb)]
            out["scale_ratio"] = ratio
            if any(r is None or abs(r - 1) > 1e-6 for r in ratio):
                note("scale", f"size {sa} mm vs {sb} mm (ratio {ratio})")
            shift = [x - y for x, y in zip(_mm(a, ea["min"]), _mm(b, eb["min"]))]  # both in mm first
            if any(abs(s) > 1e-6 for s in shift):
                note("coordinates", f"drawing origin shifted by {shift} mm")
        elif ea["size"] != eb["size"]:
            note("extents", f"size {ea['size']} vs {eb['size']} (units unknown, cannot convert)")

    la, lb = {l["name"] for l in a["layers"]}, {l["name"] for l in b["layers"]}
    out["layers"] = {"a": len(la), "b": len(lb), "only_in_a": sorted(la - lb), "only_in_b": sorted(lb - la)}
    if la != lb:
        note("layers", f"{len(la - lb)} only in A, {len(lb - la)} only in B")

    out["entities_by_type"] = _diff_counts(a["entities_by_type"], b["entities_by_type"])
    if out["entities_by_type"]:
        note("entities", f"counts differ for {', '.join(out['entities_by_type'])}")

    ba = {x["name"]: x["inserts_in_model"] for x in a["blocks"]}
    bb = {x["name"]: x["inserts_in_model"] for x in b["blocks"]}
    out["blocks"] = {"a": len(ba), "b": len(bb), "insert_differences": _diff_counts(ba, bb)}
    if out["blocks"]["insert_differences"]:
        note("blocks", f"{len(out['blocks']['insert_differences'])} blocks differ in name or insert count")

    da = Counter(round(d["measured"], 6) for d in a["dimensions"] if d["measured"] is not None)
    db = Counter(round(d["measured"], 6) for d in b["dimensions"] if d["measured"] is not None)
    out["dimensions"] = {"a": len(a["dimensions"]), "b": len(b["dimensions"]),
                         "values_only_in_a": sorted((da - db).elements()), "values_only_in_b": sorted((db - da).elements())}
    if da != db or len(a["dimensions"]) != len(b["dimensions"]):
        note("dimensions", "dimension count or measured values differ")

    ta, tb = Counter(t["text"] for t in a["texts"]), Counter(t["text"] for t in b["texts"])
    out["texts"] = {"a": len(a["texts"]), "b": len(b["texts"]),
                    "only_in_a": sorted((ta - tb).elements()), "only_in_b": sorted((tb - ta).elements())}
    if ta != tb:
        note("annotations", "texts differ")

    out["unsupported"] = {"a": {k: v["count"] for k, v in a["unsupported"].items()},
                          "b": {k: v["count"] for k, v in b["unsupported"].items()}}
    if out["unsupported"]["a"] != out["unsupported"]["b"]:
        note("unsupported", "unsupported entities differ")

    out["identical"] = not out["differences"]
    return out
