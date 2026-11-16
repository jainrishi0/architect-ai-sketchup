"""Bill of quantities measured from the model (net quantities plus stated wastage).

Measured, not priced: unit rates vary by city and year, so the rate and
amount columns are left for the estimator. Openings are deducted in full;
IS 1200 allows small openings to be ignored, so these are slightly
conservative net figures. Wastage allowances are office defaults.
"""
from __future__ import annotations

from typing import Any

from archcad.building import Building, Room
from archcad.interiors import fixtures
from archcad.mep import electrical, plumbing

WET = ("bathroom", "toilet")
WASTE = {"tile": 0.05, "board": 0.05, "stone": 0.05}


def _doors_of(b: Building, room: Room) -> list:
    from archcad.design_check import touch_across
    return [o for o in b.openings if o.kind != "window" and (o.room == room.name or touch_across(room.rect, o.rect))]


def _openings_of(b: Building, room: Room) -> list:
    return _doors_of(b, room) + [o for o in b.openings if o.kind == "window" and o.room == room.name]


def boq(b: Building) -> list[dict[str, Any]]:
    """Rows: ref, item, unit, qty, basis."""
    rows: list[dict[str, Any]] = []

    def add(item: str, unit: str, qty: float, basis: str) -> None:
        rows.append({"ref": f"{len(rows) + 1:02d}", "item": item, "unit": unit, "qty": round(qty, 2), "basis": basis})

    fin = __import__("archcad.design_check", fromlist=["standards"]).standards()["interiors"]["finishes"]
    dado, skirt = fin["wet_tile_dado_mm"] / 1000, fin["skirting_mm"] / 1000
    h = b.ceiling / 1000
    rooms = [r for r in b.rooms]
    dry = [r for r in rooms if r.occupancy not in WET]
    wet = [r for r in rooms if r.occupancy in WET]

    # masonry: wall plan area x clear storey height, less opening volumes
    wall_h = (b.storey_height - b.slab) / 1000
    vol = sum(w.w * w.h for w in b.wall_rects()) / 1e6 * wall_h
    vol -= sum(o.width * o.height * (b.exterior_wall if o.exterior else b.partition) for o in b.openings) / 1e9
    add("Masonry walls (exterior and partitions)", "m3", vol, "wall plan area x clear height, less openings")

    def wall_area(r: Room) -> float:
        perim = 2 * (r.rect.w + r.rect.h) / 1000
        return perim * h - sum(o.width * min(o.height, b.ceiling) for o in _openings_of(b, r)) / 1e6

    plaster = sum(wall_area(r) for r in rooms)
    add("Internal plaster 12 mm, walls", "m2", plaster, "room perimeters x ceiling height, less openings")
    dado_area = sum(2 * (r.rect.w + r.rect.h) / 1000 * dado - sum(o.width * min(o.height, fin["wet_tile_dado_mm"]) for o in _openings_of(b, r)) / 1e6 for r in wet)
    add("Glazed wall tiles to dado (wet rooms)", "m2", dado_area * (1 + WASTE["tile"]), f"to +{fin['wet_tile_dado_mm']:.0f}, +5% wastage")
    add("Acrylic emulsion paint, walls (putty, primer, 2 coats)", "m2", plaster - dado_area, "plaster area less wall tiles")
    floor_dry = sum(r.rect.w * r.rect.h for r in dry) / 1e6
    floor_wet = sum(r.rect.w * r.rect.h for r in wet) / 1e6
    add("Vitrified floor tiles 600 x 600", "m2", floor_dry * (1 + WASTE["tile"]), "dry-room floor area, +5% wastage")
    add("Anti-skid ceramic floor tiles 300 x 300", "m2", floor_wet * (1 + WASTE["tile"]), "wet-room floor area, +5% wastage")
    skirting = sum(2 * (r.rect.w + r.rect.h) / 1000 - sum(o.width for o in _doors_of(b, r)) / 1000 for r in dry)
    add(f"Tile skirting {fin['skirting_mm']:.0f} mm", "rm", skirting, "dry-room perimeters less door widths")
    add("Gypsum board false ceiling, GI framework", "m2", floor_dry * (1 + WASTE["board"]), "dry-room ceiling area, +5% wastage")
    add("Moisture-resistant false ceiling (wet rooms)", "m2", floor_wet * (1 + WASTE["board"]), "wet-room ceiling area, +5% wastage")
    add("Ceiling paint (2 coats)", "m2", floor_dry + floor_wet, "ceiling area")
    doors = [o for o in b.openings if o.kind == "door"]
    for w in sorted({o.width for o in doors}):
        n = sum(o.width == w for o in doors)
        add(f"Flush door shutter and frame, {w:.0f} x 2100", "nos", n, "door schedule")
    windows = [o for o in b.openings if o.kind == "window"]
    add("Aluminium sliding windows with glazing", "m2", sum(o.width * o.height for o in windows) / 1e6, f"{len(windows)} windows")
    joinery = [f for f in fixtures(b) if f.joinery]
    base = [f for f in joinery if f.kind == "base-unit"]
    add("Kitchen base units (carcass, shutters, hardware)", "rm", sum(max(f.rect.w, f.rect.h) for f in base) / 1000, "joinery schedule")
    add("Kitchen wall units", "rm", sum(max(f.rect.w, f.rect.h) for f in joinery if f.kind == "wall-unit") / 1000, "joinery schedule")
    add("Countertop 20 mm stone, 600 deep", "rm", sum(max(f.rect.w, f.rect.h) for f in base) / 1000 * (1 + WASTE["stone"]), "base-unit length, +5% wastage")
    wardrobes = [f for f in joinery if f.kind == "wardrobe"]
    add("Wardrobes 600 deep x 2100 high", "rm", sum(max(f.rect.w, f.rect.h) for f in wardrobes) / 1000, f"{len(wardrobes)} wardrobes")
    e = electrical(b)
    add("Electrical points (lights, fans, sockets)", "pts", sum(c["points"] for c in e["circuits"]), f"{len(e['circuits'])} circuits; see electrical schedule")
    add("Distribution board with MCBs and RCCB", "nos", 1, f"main MCB {e['main_mcb_a']} A")
    p = plumbing(b)
    for kind in sorted({f["fixture"] for f in p["fixtures"]}):
        add(f"Sanitary fixture: {kind}", "nos", sum(f["fixture"] == kind for f in p["fixtures"]), "plumbing schedule")
    add("Overhead water tank", "L", p["overhead_tank_l"], "plumbing schedule")
    return rows
