"""Furniture BOQ from the component tree: cutting list, boards, edge banding, hardware, upholstery, finishes.

basis "fabrication": computed exactly from the modelled parts (cut sizes, counts, edge lengths).
basis "estimate": sheet counts (nesting not optimised), fabric/foam (surface/volume + allowance), finish areas.
"""

import math
from collections import defaultdict

from .parts import walk


def schedule(tree, std):
    boards = defaultdict(lambda: {"qty": 0})
    hardware, foam, fabric, frames = defaultdict(int), 0.0, 0.0, []  # hardware key: (item, basis, modelled)
    for n, _ in walk(tree):
        for line in n["bom"]:
            t = line["type"]
            if t == "board":
                k = (line["part"], line["material"], line["thickness_mm"], line["length_mm"], line["width_mm"])
                b = boards[k]
                b.update({"part": line["part"], "material": line["material"], "thickness_mm": line["thickness_mm"],
                          "length_mm": line["length_mm"], "width_mm": line["width_mm"],
                          "edge_band_visible_m": line["edge_band_visible_m"], "edge_band_hidden_m": line["edge_band_hidden_m"],
                          "band": line.get("band", ""), "grain": line.get("grain", "L")})
                b["qty"] += 1
            elif t == "hardware":
                hardware[(line["item"], line["basis"], line.get("modelled", False))] += line["qty"]
            elif t == "foam":
                foam += line["volume_m3"]
            elif t == "fabric":
                fabric += line["area_m2"]
            elif t == "frame":
                frames.append(line["part"])

    cutting = sorted(boards.values(), key=lambda b: (b["material"], -b["thickness_mm"], -b["length_mm"]))
    by_material = defaultdict(lambda: {"area_m2": 0.0, "edge_visible_m": 0.0, "edge_hidden_m": 0.0})
    for b in cutting:
        m = by_material[(b["material"], b["thickness_mm"])]
        m["area_m2"] += b["length_mm"] * b["width_mm"] * b["qty"] / 1e6
        m["edge_visible_m"] += b["edge_band_visible_m"] * b["qty"]
        m["edge_hidden_m"] += b["edge_band_hidden_m"] * b["qty"]
    sheet = std["boards"]["sheet_mm"]
    waste = std["boards"]["sheet_wastage"]
    sheet_area = sheet[0] * sheet[1] / 1e6
    materials = [{"material": mat, "thickness_mm": t, "area_m2": round(v["area_m2"], 3),
                  "sheets": math.ceil(v["area_m2"] * (1 + waste) / sheet_area) if v["area_m2"] else 0,
                  "sheets_basis": "estimate",
                  "sheets_note": f"{sheet[0]} x {sheet[1]} mm sheets, {int(waste * 100)} % wastage, nesting not optimised",
                  "edge_band_visible_m": round(v["edge_visible_m"], 2), "edge_band_hidden_m": round(v["edge_hidden_m"], 2),
                  "basis": "fabrication"} for (mat, t), v in sorted(by_material.items())]
    # W1: cam-locks and dowels of the carcass are counted ONCE, from the joints in the tree (the CNC data drills the same number)
    from .joinery import joints
    fit = defaultdict(int)
    for j in joints(tree)["joints"]:
        if j["method"].startswith("cam-lock"):
            for item, q in j["hardware"].items():
                fit[item if item.startswith("Cam") else "Dowel 8 x 30 mm (carcass joints)"] += q
    out = {"cutting_list": cutting, "materials": materials,
           # modelled=False: listed for purchase only, no geometry in the model (never counted as modelled hardware)
           "hardware": [{"item": i, "qty": v, "basis": b, "modelled": m} for (i, b, m), v in sorted(hardware.items())]}
    out["hardware"] += [{"item": i, "qty": v, "basis": "calculated", "modelled": False, "note": "machined in the CNC data (bores, not geometry)"}
                        for i, v in sorted(fit.items())]
    out["hardware"].sort(key=lambda h: h["item"])
    if foam or fabric:
        out["upholstery"] = {"foam_m3": round(foam, 3), "fabric_m2": round(fabric, 2), "basis": "estimate",
                             "note": "foam = cushion volumes; fabric = outer surface + cutting allowance; confirm with upholsterer",
                             "frames_not_modelled": sorted(set(frames))}
    return out
