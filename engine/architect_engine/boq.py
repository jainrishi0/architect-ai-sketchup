"""Bill of quantities from model parts reported by SketchUp."""


def boq(data):
    parts = data.get("parts")
    if not isinstance(parts, list):
        raise ValueError("parts must be a list")
    rows = {}
    for p in parts:
        if not isinstance(p, dict):
            raise ValueError("each part must be an object")
        vol = p.get("volume_m3", 0)
        if isinstance(vol, bool) or not isinstance(vol, (int, float)) or vol < 0:
            raise ValueError("volume_m3 must be a non-negative number")
        category = str(p.get("category") or "Other")
        name = str(p.get("name") or "")
        item = name.removeprefix("Furniture - ") if category == "Furniture" else category
        material = str(p.get("material") or "Default")
        q = p.get("quantity")  # engine-stated quantity: value, unit (m, m2, m3, no.), basis (modelled / calculated / estimate)
        if q is not None and (not isinstance(q, dict) or q.get("unit") not in ("m", "m2", "m3", "no.")
                              or isinstance(q.get("value"), bool) or not isinstance(q.get("value"), (int, float))):
            raise ValueError("quantity must be {value, unit: m|m2|m3|no., basis}")
        unit, basis = (q["unit"], str(q.get("basis") or "calculated")) if q else ("", "")
        row = rows.setdefault((category, item, material, unit, basis),
                              {"category": category, "item": item, "material": material, "count": 0, "volume_m3": 0.0,
                               "quantity": 0.0 if q else None, "unit": unit, "basis": basis})
        row["count"] += 1
        row["volume_m3"] += vol
        if q:
            row["quantity"] += q["value"]
    out = sorted(rows.values(), key=lambda r: (r["category"], r["item"], r["material"]))
    total = sum(r["volume_m3"] for r in out)
    for r in out:
        r["volume_m3"] = round(r["volume_m3"], 3)
        if r["quantity"] is not None:
            r["quantity"] = round(r["quantity"], 3)
    return {"rows": out, "part_count": len(parts), "total_volume_m3": round(total, 3)}
