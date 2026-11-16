"""Shop-drawing data for modular joinery: module split, hinges and cutting lists.

Units are mm. Sizes come from the "joinery" section of data/standards.json.
A carcass is two sides, a bottom, a top (two rails for base units), a back
and one shelf; each module has one shutter (two if wider than the maximum
shutter width).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from archcad.design_check import standards


@dataclass(frozen=True)
class Part:
    name: str
    qty: int
    length: float
    width: float
    thickness: float
    material: str
    edge: str


def modules(length: float, max_width: float = 600) -> list[float]:
    """Split a run into near-equal module widths, none over max_width, rounded up to 5 mm (the last is the shortest)."""
    n = max(1, math.ceil(length / max_width))
    w = math.ceil(length / n / 5) * 5  # never over max_width (a multiple of 5); last module takes the shortfall
    return [w] * (n - 1) + [length - w * (n - 1)]


def hinges(door_height: float) -> int:
    for limit, n in standards()["joinery"]["hinges_by_door_height_mm"]:
        if door_height <= limit:
            return n
    return standards()["joinery"]["hinges_by_door_height_mm"][-1][1] + 1


def shutters(width: float) -> int:
    return 1 if width <= standards()["joinery"]["max_shutter_width_mm"] else 2


def carcass_parts(width: float, height: float, depth: float, kind: str) -> list[Part]:
    j = standards()["joinery"]
    t, back, gap = j["board_mm"], j["back_panel_mm"], j["shutter_gap_mm"]
    ply, edge_c, edge_s = "18 PLY + LAM", f"{j['edge_band_mm']['carcass']} PVC front", f"{j['edge_band_mm']['shutter']} PVC 4 sides"
    inner = width - 2 * t
    parts = [Part("side panel", 2, height, depth, t, ply, edge_c),
             Part("bottom", 1, inner, depth, t, ply, edge_c)]
    if kind == "base":
        parts.append(Part("top rail", 2, inner, 100, t, ply, edge_c))
    else:
        parts.append(Part("top", 1, inner, depth, t, ply, edge_c))
    parts += [Part("back panel", 1, width - 2 * t + 2 * 8, height - 2 * t + 2 * 8, back, "6 PLY + LAM", "-"),  # in 8 mm grooves
              Part("shelf", 1 if kind != "wardrobe" else 0, inner - 2, depth - 20, t, ply, edge_c)]
    n = shutters(width)
    parts.append(Part("shutter", n, height - gap, (width - gap * (n + 1)) / n, j["shutter_mm"], "18 PLY + 1.0 LAM", edge_s))
    return [p for p in parts if p.qty]


def wardrobe_parts(width: float) -> list[Part]:
    j = standards()["joinery"]
    w = j["wardrobe"]
    t = j["board_mm"]
    parts = carcass_parts(width, w["height_mm"], w["carcass_depth_mm"], "wardrobe")
    inner = width - 2 * t
    shelves = max(0, math.floor((w["height_mm"] - w["rod_height_mm"] - 100) / w["shelf_pitch_mm"]))
    parts += [Part("shelf (above rod)", shelves + 1, inner - 2, w["carcass_depth_mm"] - 20, t, "18 PLY + LAM", "0.8 PVC front"),
              Part("drawer front", w["drawers"], inner - 6, w["drawer_height_mm"] - 6, t, "18 PLY + LAM", "0.8 PVC 4 sides"),
              Part("hanging rod (oval, SS)", 1, inner, 0, 0, "SS 304", "-")]
    return parts


def cutting_list(fixtures: list) -> list[list[str]]:
    """Merged cutting-list rows (unit, part, qty, L, W, T, material, edge) for the longest
    kitchen base run and the first wardrobe in the fixture model."""
    j = standards()["joinery"]
    rows: list[list[str]] = []

    def add(label: str, parts: list[Part]) -> None:
        merged: dict[tuple, int] = {}
        for p in parts:
            key = (p.name, round(p.length), round(p.width), p.thickness, p.material, p.edge)
            merged[key] = merged.get(key, 0) + p.qty
        for (name, L, W, T, mat, edge), q in merged.items():
            rows.append([label, name, str(q), f"{L}", f"{W}" if W else "-", f"{T:g}" if T else "-", mat, edge])

    base = [f for f in fixtures if f.kind == "base-unit"]
    if base:
        run = max(base, key=lambda f: max(f.rect.w, f.rect.h))
        add("KITCHEN BASE", [p for w in modules(max(run.rect.w, run.rect.h), j["max_shutter_width_mm"])
                             for p in carcass_parts(w, j["base"]["carcass_height_mm"], j["base"]["carcass_depth_mm"], "base")])
    ward = next((f for f in fixtures if f.kind == "wardrobe"), None)
    if ward:
        wlen = max(ward.rect.w, ward.rect.h)
        add(f"WARDROBE {wlen:.0f}", [p for w in modules(wlen, j["max_shutter_width_mm"]) for p in wardrobe_parts(w)])
    return rows
