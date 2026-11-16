"""Brief-to-plan generator: a room programme becomes a valid plan spec.

Pipeline (all deterministic):
1. Footprint: given, or sized from the programme (rounded to a 300 mm module).
2. Zoning: day zone (living, dining, kitchen) to the south, a circulation
   strip, night zone (bedrooms, baths) to the north.
3. Tiling: each zone is split with the squarified treemap algorithm
   (Bruls, Huizing & van Wijk, 2000), which keeps rooms close to square.
   Tile edges snap to a 100 mm grid; partitions are centred on tile edges, so
   neighbouring rooms are exactly one partition apart by construction.
4. Doors: rooms on the circulation strip open onto it; other rooms open into
   an already-connected neighbour (kitchen into dining, WC into a bedroom).
   Living and dining are joined by a wide opening.
5. Windows: on the longest exterior side, sized so glazing is at least 10 % of
   the floor area (a common building-code daylight rule of thumb).
The result is checked by building.load_building like any hand-written spec,
plus reachability from the entrance and daylight for habitable rooms.
"""
from __future__ import annotations

import math
from typing import Any

from archcad.building import Building, BuildingError, Rect, load_building
from archcad.design_check import check_bathrooms, check_building, check_kitchens, check_zoning, standards, touch_across, zone_of
from archcad.vastu import Mandala, check_vastu

GRID = 100.0
DAY = ("living", "foyer", "dining", "kitchen", "pooja", "study")  # pooja and study belong with the family rooms, not the bedrooms
WET = ("bathroom", "toilet")
HABITABLE = ("living", "dining", "kitchen", "sleeping", "servant")


class BriefError(ValueError):
    """The brief cannot be laid out as a valid plan."""


# -- squarified treemap ------------------------------------------------------------

def _worst(row: list[float], side: float) -> float:
    s = sum(row)
    return max(max(side * side * r / (s * s), (s * s) / (side * side * r)) for r in row)


def squarify(items: list[tuple[str, float]], rect: Rect) -> dict[str, Rect]:
    """Tile `rect` with areas proportional to the items (Bruls et al. 2000)."""
    total = sum(a for _, a in items)
    scale = rect.w * rect.h / total
    queue = [(n, a * scale) for n, a in items]
    out: dict[str, Rect] = {}
    free = rect
    while queue:
        side = min(free.w, free.h)
        row = [queue.pop(0)]
        while queue and _worst([a for _, a in row + [queue[0]]], side) <= _worst([a for _, a in row], side):
            row.append(queue.pop(0))
        strip = sum(a for _, a in row)
        if free.w >= free.h:  # lay the row as a column on the west of the free space
            width = strip / free.h if queue else free.w
            y = free.y0
            for i, (name, area) in enumerate(row):
                h = area / width if i < len(row) - 1 else free.y1 - y
                out[name] = Rect(free.x0, y, free.x0 + width, y + h)
                y += h
            free = Rect(free.x0 + width, free.y0, free.x1, free.y1)
        else:  # lay the row along the south of the free space
            height = strip / free.w if queue else free.h
            x = free.x0
            for i, (name, area) in enumerate(row):
                w = area / height if i < len(row) - 1 else free.x1 - x
                out[name] = Rect(x, free.y0, x + w, free.y0 + height)
                x += w
            free = Rect(free.x0, free.y0 + height, free.x1, free.y1)
    return out


def _snap(v: float) -> float:
    return round(v / GRID) * GRID


# -- generator ----------------------------------------------------------------------

ORDERINGS = ("dry-then-wet", "wet-then-dry", "wet-in-middle", "largest-first")
# Each ordering is also tiled transposed (rows along the corridor instead of
# columns) and mirrored, giving 16 deterministic candidates.
VARIANTS = tuple((o, t, m) for o in ORDERINGS for t in (False, True) for m in (False, True))
# Width/depth proportions tried when the brief gives no footprint.
ASPECTS = (0.75, 1.0, 1.33)


def generate_project(brief: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Multi-storey brief: {"levels": [{"name", "rooms"}, ...], ...shared options}.

    Every level shares the footprint, the corridor line and a dog-leg stair
    core in a strip along the east wall (with a utility and a store at its
    ends). The ground level is generated first; upper levels follow its
    footprint and corridor and have no entrance door.
    """
    from archcad.stairs import design

    levels = brief.get("levels") or []
    if len(levels) < 2:
        raise BriefError("A multi-storey brief needs at least two levels")
    height = float(brief.get("storey_height_mm", 3000))
    st = design(height)
    shared = {k: v for k, v in brief.items() if k not in ("levels", "rooms", "vastu")}
    if brief.get("plot") and len(levels) == 2:  # a described G+1 house: the duplex hub plan, else the corridor plan below
        try:
            return _duplex_project(brief, shared, levels, st, height)
        except (BriefError, ValueError):
            pass
    # the strip loses a partition (half each side, plus the snapping to the room grid) where it meets the rooms, so reserve that too
    # on the 100 mm grid, so snapping cannot eat into the flights
    shared |= {"_reserve_east_mm": math.ceil((st.core_w + float(brief.get("partition_mm", 150))) / GRID) * GRID, "_core_l_mm": math.ceil(st.core_l / GRID) * GRID + GRID}  # +1 grid for partition insets
    specs, reports = [], []
    for i, level in enumerate(levels):
        sub_brief = shared | {"rooms": level["rooms"], "_level_name": str(level.get("name", f"Level {i:02d}")), "_elevation_mm": i * height}
        if i:
            g = specs[0]
            fp = g["footprint"]
            passage = next(r for r in g["rooms"] if r["occupancy"] == "circulation")
            sub_brief |= {"footprint": {"width_mm": fp["width_mm"], "depth_mm": fp["depth_mm"]}, "_no_entrance": True,
                          "_day_h_mm": passage["y_mm"] - fp["exterior_wall_mm"] - fp["partition_mm"] / 2}
        spec, report = generate_spec(sub_brief)
        specs.append(spec)
        reports.append(report)
    project = {"schema_version": 2, "project": {**specs[0]["project"], "name": str(brief.get("name", "Generated Project"))},
               "levels": specs, "site": specs[0]["site"],
               "stair": {"risers": st.risers, "riser_mm": round(st.riser, 1), "tread_mm": st.tread, "flight_width_mm": st.flight_width}}
    return project, {"levels": reports, "warnings": [f"{lv['storeys'][0]['name']}: {w}" for lv, r in zip(specs, reports) for w in r["warnings"]],
                     "footprint_mm": reports[0]["footprint_mm"], "ordering": "; ".join(r["ordering"] for r in reports)}


def _duplex_project(brief: dict[str, Any], shared: dict[str, Any], levels: list[dict[str, Any]], st: Any,
                    height: float) -> tuple[dict[str, Any], dict[str, Any]]:
    """G+1 on a described plot: both floors from archcad.hub.duplex_tiles, one stair core, one footprint."""
    from archcad.hub import duplex_tiles
    from archcad.design_check import check_building
    ext, part = float(brief.get("exterior_wall_mm", 230)), float(brief.get("partition_mm", 150))  # owner: 230 external, 150 internal (115 brick + plaster both faces)
    fp = brief.get("footprint") or {}
    if not fp:
        raise BriefError("the duplex plan needs the buildable footprint")
    interior = Rect(ext, ext, float(fp["width_mm"]) - ext, float(fp["depth_mm"]) - ext)
    face = {"S": 0, "E": 90, "N": 180, "W": 270}.get(str(brief.get("entrance", "S")).upper(), 0)
    canon = Rect(0, 0, interior.w, interior.h) if face in (0, 180) else Rect(0, 0, interior.h, interior.w)
    plot = brief.get("plot") or {}
    sb = plot.get("setbacks_mm") or {}
    if plot and sb and not plot.get("polygon_mm"):  # the hub sizes its own floors: it may use the whole buildable area, not the programme's estimate
        canon = Rect(0, 0, max(canon.w, plot["width_mm"] - sb.get("side", 0) * sb.get("sides", 2) - 2 * ext),
                     max(canon.h, plot["depth_mm"] - sb.get("front", 0) - sb.get("rear", 0) - 2 * ext))
    progs = [[{"name": r["name"], "occupancy": str(r.get("occupancy", "other")).lower(), "area": float(r["area_m2"]),
               "target": float(r["area_m2"]), "attached_to": r.get("attached_to")} for r in lv["rooms"]] for lv in levels]
    best = None
    for mirrored in (False, True):
        tiles, (hw, hh) = duplex_tiles(progs, canon, mirrored, st.core_w + part / 2, st.core_l + part)  # the core loses half a partition across (outer wall on the other side) and a whole one along its length
        iw, ih = (hw, hh) if face in (0, 180) else (hh, hw)
        inner = Rect(ext, ext, ext + iw, ext + ih)
        specs, reports = [], []
        for i, ((t, extra, root), rooms, level) in enumerate(zip(tiles, progs, levels)):
            sub = shared | {"_level_name": str(level.get("name", f"Level {i:02d}")), "_elevation_mm": i * height,
                            **({"_no_entrance": True} if i else {})}
            turned = {n: _turn(r, inner, face) for n, r in t.items()}
            occupancy = {r["name"]: r["occupancy"] for r in rooms} | extra
            spec, report = _finish(sub, rooms, turned, occupancy, inner, ext, part, iw + 2 * ext, ih + 2 * ext, root)
            specs.append(spec)
            reports.append(report)
        fails = sum(f["status"] == "fail" and "preferred" not in f["rule"] for sp in specs for f in check_building(load_building(sp)))
        if best is None or fails < best[0]:
            best = (fails, specs, reports)
    _, specs, reports = best
    for r in reports:
        r["typology"] = "duplex-hub"
    project = {"schema_version": 2, "project": {**specs[0]["project"], "name": str(brief.get("name", "Generated Project"))},
               "levels": specs, "site": specs[0]["site"],
               "stair": {"risers": st.risers, "riser_mm": round(st.riser, 1), "tread_mm": st.tread, "flight_width_mm": st.flight_width}}
    return project, {"levels": reports, "warnings": [f"{lv['storeys'][0]['name']}: {w}" for lv, r in zip(specs, reports) for w in r["warnings"]],
                     "footprint_mm": reports[0]["footprint_mm"], "ordering": "duplex-hub", "typology": "duplex-hub"}


def generate_spec(brief: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Returns (spec v2, report).

    Generate-and-evaluate: the zone tiling is tried with each room ordering in
    ORDERINGS and the best-scoring valid plan is kept (habitable rooms without
    a window weigh most, then elongated rooms, then area deviation). The
    candidate set is fixed, so the same brief always yields the same plan.
    """
    if brief.get("commercial"):
        from archcad.commercial import generate
        return generate(brief["commercial"])
    if brief.get("levels"):
        return generate_project(brief)
    if "partition_mm" not in brief:  # the owner's 150 internal walls; a plot too tight for them falls back to bare 115 brick
        try:
            return _generate_spec(brief | {"partition_mm": 150})
        except BriefError:
            spec, report = _generate_spec(brief | {"partition_mm": 115})
            report.setdefault("warnings", []).append("planning: internal walls 115 (not the 150 standard): the plot is too tight for 150")
            return spec, report
    return _generate_spec(brief)


def _generate_spec(brief: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    best: tuple[float, dict[str, Any], dict[str, Any]] | None = None
    errors = []
    aspects = ASPECTS if not brief.get("footprint") else (None,)
    vastu = bool(brief.get("vastu"))
    north = float(brief.get("north_deg", 0))
    # Vastu briefs also try the day zone on each side (rotated zoning), so the
    # kitchen can reach the south-east and the master bedroom the south-west.
    turns = (0, 90, 180, 270) if vastu else (0,)
    # Several plan typologies are laid out and scored on the same rules (see docs/knowledge/ZONING_AND_SPACE_PLANNING.md);
    # multi-storey levels keep the corridor typology so the stair core and corridor line up.
    multi = brief.get("_reserve_east_mm") or brief.get("_day_h_mm") is not None
    typologies = ("corridor",) if multi else TYPOLOGIES
    candidates = [(a, o, t, m, q, y) for a in aspects for o, t, m in VARIANTS for q in turns for y in typologies]
    for aspect, ordering, transposed, mirrored, turn, typology in candidates:
        try:
            spec, report = _generate(brief, ordering, transposed, mirrored, aspect, turn, typology)
        except BriefError as exc:
            errors.append(f"{ordering}: {exc}")
            continue
        score = (10 * sum("no window" in w or "reached through" in w or w.startswith("privacy") for w in report["warnings"])
                 + 5 * sum("below minimum" in w or w.startswith("kitchen") for w in report["warnings"])
                 + sum("elongated" in w for w in report["warnings"])
                 + 2 * sum(w.startswith("planning") for w in report["warnings"])
                 + 0.01 * sum(abs(r["area_m2"] - r["target_m2"]) for r in report["rooms"] if r["target_m2"]))
        # the plan is judged on the same design checks the audit uses: NBC minimums, daylight and essential
        # adjacencies weigh most; the advisory preferred-span finding is left out
        for f in check_building(load_building(spec)):
            if f["status"] == "fail" and "preferred" not in f["rule"]:
                # a kitchen with no outer air (smoke, gas) is the worst of these
                score += (9 if ("daylight" in f["rule"] and f["subject"] == "Kitchen") else 15 if "master bedroom has an attached bath" in f["rule"]
                          else 6 if ("IN-NBC" in f["rule"] or "essential" in f["rule"] or "attached bath" in f["rule"]) else 3)
        score += 6 * _odd_baths(spec)  # a stretched or squeezed bath loses to a standard-module one
        if vastu:  # weighs less than function and privacy, more than shape and area
            fails = [f for f in check_vastu(load_building(spec), north) if f["status"] == "fail"]
            report["warnings"] += [f"vastu: {f['subject']}: {f['rule']} ({f['measured']})" for f in fails]
            score += 15 * len(fails)  # the client asked for it: outweighs any single design-check finding
        report["ordering"] = f"{ordering}{' transposed' if transposed else ''}{' mirrored' if mirrored else ''}{f' day-zone turned {turn}' if turn else ''}"
        report["typology"] = typology
        report["score"] = round(score, 3)
        if best is None or score < best[0]:
            best = (score, spec, report)
    if best is None:
        raise BriefError("No valid plan: " + " | ".join(dict.fromkeys(e.split(": ", 1)[1] for e in errors)))
    return best[1], best[2]


def _odd_baths(spec: dict[str, Any]) -> int:
    """Baths off the standard shape: short side under 1.5 m (1.2 m for a toilet / powder room), or the aspect past
    1.8 (2.2 for a bath at least 1.5 m wide)."""
    bt = standards()["bathrooms"]
    n = 0
    for st in spec.get("levels") or [spec]:
        for r in st["rooms"]:
            if r["occupancy"] in WET:
                w, h = sorted((r["width_mm"], r["depth_mm"]))
                n += not (w >= (1100 if r["occupancy"] == "toilet" else 1500)  # a WC-only toilet: NBC asks 0.9 m
                          and (h / w <= bt["max_aspect"] or (w >= bt["linear"]["min_width_mm"] and h / w <= bt["linear"]["max_aspect"])))
    return n


def _tile(items: list[tuple[str, float]], rect: Rect, transposed: bool, mirrored: bool) -> dict[str, Rect]:
    """squarify, optionally on the transposed and/or mirrored rectangle."""
    if transposed:
        tiles = squarify(items, Rect(rect.y0, rect.x0, rect.y1, rect.x1))
        tiles = {n: Rect(t.y0, t.x0, t.y1, t.x1) for n, t in tiles.items()}
    else:
        tiles = squarify(items, rect)
    if mirrored:
        tiles = {n: Rect(rect.x0 + rect.x1 - t.x1, t.y0, rect.x0 + rect.x1 - t.x0, t.y1) for n, t in tiles.items()}
    return tiles


# "corridor-treemap": the corridor plan with its private band tiled freely (no suites); it competes on score,
# e.g. when Vastu zones matter more than bath modules
TYPOLOGIES = ("hub", "corridor", "service-strip", "split", "spine", "corridor-treemap", "corridor-spur")


def _generate(brief: dict[str, Any], ordering: str, transposed: bool = False, mirrored: bool = False,
              aspect: float | None = 0.75, turn: int = 0, typology: str = "corridor") -> tuple[dict[str, Any], dict[str, Any]]:
    rooms_in = brief.get("rooms") or []
    if not rooms_in:
        raise BriefError("The brief has no rooms")
    names = [str(r.get("name", "")).strip() for r in rooms_in]
    if any(not n for n in names) or len(set(names)) != len(names):
        raise BriefError("Every room needs a unique name")
    rooms = []
    for r, name in zip(rooms_in, names):
        try:
            area = float(r["area_m2"])
        except (KeyError, TypeError, ValueError) as exc:
            raise BriefError(f"{name}: area_m2 is required") from exc
        if not math.isfinite(area) or area < 1.5:
            raise BriefError(f"{name}: area_m2 must be at least 1.5")
        occ = str(r.get("occupancy", "")).lower() or "other"
        # Tiles below 2.5 m2 cannot hold a door plus fixtures once partitions are
        # inset; such rooms are laid out at 2.5 m2 and the deviation is reported.
        rooms.append({"name": name, "occupancy": occ, "area": max(area, 1.8 if occ in WET else 2.5), "target": area,
                      "attached_to": r.get("attached_to")})

    ext, part = float(brief.get("exterior_wall_mm", 230)), float(brief.get("partition_mm", 150))  # owner: 230 external, 150 internal (115 brick + plaster both faces)
    corridor = float(brief.get("corridor_mm", math.ceil((1100 + part) / GRID) * GRID))  # at least 1.1 m clear between the walls (the 1.0 m stair opening keeps 50 mm piers), on the grid
    # service rooms (utility, store) stay with the kitchen in the day band, never in the bedroom band
    day = [r for r in rooms if r["occupancy"] in DAY or zone_of(r["occupancy"]) == "service"]
    day += [r for r in rooms if r not in day and r.get("attached_to") in {d["name"] for d in day}]  # a bath follows its room
    night = [r for r in rooms if r not in day]
    total = sum(r["area"] for r in rooms)
    if not day or not night or min(sum(r["area"] for r in day), sum(r["area"] for r in night)) < 0.2 * total:
        # One zone holds almost everything: a single band with the corridor on
        # its north edge reads better than a sliver of a second zone.
        day, night = rooms, []

    reserve = float(brief.get("_reserve_east_mm", 0))  # stair strip along the east wall (multi-storey)
    forced_day_h = brief.get("_day_h_mm")  # corridor line shared with the level below
    fp = brief.get("footprint") or {}
    if forced_day_h is not None:
        # Upper floor: fill the two bands in proportion to their size so the
        # corridor lines up with the floor below; spare area becomes an open terrace, not bigger rooms.
        w_in = float(fp["width_mm"]) - 2 * ext - reserve
        cap = [w_in * float(forced_day_h) / 1e6 * 0.92, w_in * (float(fp["depth_mm"]) - 2 * ext - float(forced_day_h) - corridor) / 1e6 * 0.92]
        bands: list[list[dict[str, Any]]] = [[r for r in rooms if r["occupancy"] in DAY], []]
        for r in sorted((r for r in rooms if r["occupancy"] not in DAY), key=lambda r: -r["area"]):
            fill = [sum(x["area"] for x in band) / c for band, c in zip(bands, cap)]
            bands[fill.index(min(fill))].append(r)
        for i, band in enumerate(bands):
            spare = cap[i] - sum(x["area"] for x in band)
            if spare >= 4:
                t = {"name": "Terrace" if i == 0 else "Terrace 2", "occupancy": "terrace", "area": spare, "target": None}
                band.append(t)
                rooms.append(t)
        day, night = bands
    net = sum(r["area"] for r in rooms) * 1e6
    if fp:
        width, depth = float(fp["width_mm"]), float(fp["depth_mm"])
    else:
        # size the footprint: rooms + corridor + partitions, aspect about 3:4
        gross = net * (1.12 + 0.0016 * (part - 100))  # floor allowance for walls and furniture clearance: 1.12 at 100 mm partitions, 1.20 at the owner's 150 (the thicker walls shrink every room)
        inner_w = math.sqrt(gross * (aspect or 0.75))
        width = math.ceil((inner_w + 2 * ext + reserve) / 300) * 300
        inner_d = gross / (width - 2 * ext - reserve) + corridor
        depth = math.ceil((inner_d + 2 * ext) / 300) * 300
    interior = Rect(ext, ext, width - ext, depth - ext)
    if interior.w < 3000 or interior.h < 3000:
        raise BriefError("Footprint is too small for any plan")

    # Zoning is laid out in a canonical frame (day zone at the bottom), then
    # turned so the day zone faces S (0), E (90), N (180) or W (270).
    frame = Rect(0, 0, interior.w - reserve, interior.h) if turn in (0, 180) else Rect(0, 0, interior.h, interior.w - reserve)
    passage_name = str(brief.get("corridor_name", "Passage"))
    extra_occ: dict[str, str] = {}
    strip: list[dict[str, Any]] = []
    if typology == "service-strip":
        # Front-to-back plan with a service strip: kitchen, utility and store stacked along one side
        # (kitchen at the public end, beside dining); public front band, short lobby, private rear band.
        strip = [r for r in day + night if zone_of(r["occupancy"]) == "service"]
        strip += [r for r in day + night if r not in strip and r.get("attached_to") in {x["name"] for x in strip}]
        if not strip or not night:
            raise BriefError("service-strip needs service rooms and a private zone")
        # the strip occupies the front (public) band only, so every service room meets the corridor or the kitchen
        ws = _snap(max(sum(r["area"] for r in strip) * 1e6 / (0.5 * frame.h), 1900))
        if ws > frame.w / 3:
            raise BriefError("service rooms too large for a strip")
        day = [r for r in day if r not in strip]
        night = [r for r in night if r not in strip]
        full = frame
        frame = Rect(full.x0 + ws, full.y0, full.x1, full.y1) if mirrored else Rect(full.x0, full.y0, full.x1 - ws, full.y1)
        sx0, sx1 = (full.x0, full.x0 + ws) if mirrored else (full.x1 - ws, full.x1)
    if typology == "hub":  # the Indian hub plan, from standard room sizes; the footprint shrinks to the rooms
        if forced_day_h is not None or reserve or turn or brief.get("vastu"):
            raise BriefError("hub plan is single-storey, faces its own entrance and does not do Vastu zoning")
        if not brief.get("plot"):  # a hand-written brief keeps its own areas and footprint; the hub sizes its own rooms
            raise BriefError("hub plan works from a described plot (its rooms take standard sizes)")
        from archcad.hub import hub_tiles
        face = {"S": 0, "E": 90, "N": 180, "W": 270}.get(str(brief.get("entrance", "S")).upper(), 0)
        canon = Rect(0, 0, interior.w, interior.h) if face in (0, 180) else Rect(0, 0, interior.h, interior.w)
        try:
            hub, hub_occ, root, (hw, hh) = hub_tiles(rooms, canon, mirrored)
        except ValueError as exc:
            raise BriefError(str(exc)) from exc
        iw, ih = (hw, hh) if face in (0, 180) else (hh, hw)
        inner = Rect(ext, ext, ext + iw, ext + ih)
        hub = {n: _turn(t, inner, face) for n, t in hub.items()}
        occupancy = {r["name"]: r["occupancy"] for r in rooms} | hub_occ
        return _finish(brief, rooms, hub, occupancy, inner, ext, part, iw + 2 * ext, ih + 2 * ext, root)
    if typology == "spine":
        return _generate_spine(brief, rooms, day, night, frame, interior, turn, mirrored, ordering, ext, part, corridor, width, depth, passage_name, transposed)
    if typology == "split":
        return _generate_split(brief, rooms, day, night, frame, interior, turn, mirrored, ordering, ext, part, corridor, width, depth, passage_name)
    # zone depths proportional to zone areas; corridor between them
    usable = frame.h - corridor
    day_area = sum(r["area"] for r in day)
    night_area = sum(r["area"] for r in night)
    day_h = _snap(usable * day_area / (day_area + night_area)) if night else usable
    if night:
        # each zone at least 2.7 m deep (a habitable room's minimum useful depth)
        if usable < 2 * 2700:
            raise BriefError("Footprint is too shallow for two zones and a corridor")
        day_h = min(max(day_h, 2700), usable - 2700)
    if forced_day_h is not None:
        day_h = float(forced_day_h)
    tiles: dict[str, Rect] = {}
    if day:
        # a day-band room with its own toilet (servant's room) is tiled as one block, then the toilet is cut off it,
        # so the toilet keeps bath proportions instead of whatever sliver the treemap leaves
        pairs = {r["attached_to"]: r for r in day if r["occupancy"] in WET and r.get("attached_to") in {d["name"] for d in day}}
        merged = [dict(r, area=r["area"] + pairs[r["name"]]["area"]) if r["name"] in pairs else r
                  for r in day if r not in pairs.values()]
        day_rect = Rect(frame.x0, frame.y0, frame.x1, frame.y0 + day_h)
        templ = _day_template(merged, day_rect, mirrored) if typology in ("corridor", "corridor-spur") else None
        tiles.update(templ or _tile(_order(merged, ordering), day_rect, transposed, mirrored))
        for host, wc in pairs.items():
            tiles[host], tiles[wc["name"]] = _cut_wc(tiles[host], wc["area"])
    corridor_rect = Rect((full if strip else frame).x0, frame.y0 + day_h, (full if strip else frame).x1, frame.y0 + day_h + corridor)
    if night:
        # opposite mirror: the largest night room (master) lands at the far end from the largest day room (living, entrance)
        back = full if strip else frame  # with a service strip the private band runs the full width
        band = Rect(back.x0, corridor_rect.y1, back.x1, back.y1)
        if typology == "corridor-spur":
            # deep private band: a spur passage from the main corridor to the back wall, suites stacked down both
            # sides of it, so every bedroom keeps an outer (side) wall (the narrow-plot houses reviewed do this)
            if band.h < 7500 or band.w < 2 * 3000 + corridor:
                raise BriefError("private band not deep enough for a spur passage")
            sx = _snap(band.cx - corridor / 2)
            halves = (Rect(band.x0, band.y0, sx, band.y1), Rect(sx + corridor, band.y0, band.x1, band.y1))
            groups: list[list[dict[str, Any]]] = [[], []]
            owners = {r["attached_to"] for r in night if r.get("attached_to")}
            units = [[r] + [x for x in night if x.get("attached_to") == r["name"]] for r in night
                     if not r.get("attached_to") and r["name"] in owners]
            units += [[r] for r in night if not r.get("attached_to") and r["name"] not in owners]
            cap = [h.w * h.h for h in halves]
            for u in sorted(units, key=lambda u: -sum(x["area"] for x in u)):
                load = [sum(x["area"] for x in g) * 1e6 / c for g, c in zip(groups, cap)]
                groups[load.index(min(load))] += u
            for k, (g, h) in enumerate(zip(groups, halves)):
                if g:
                    col, occ_ = _suite_band(g, h, mirrored, corridor_low=(k == 1), variant=ORDERINGS.index(ordering) * 2 + transposed,
                                            along_y=True)
                    tiles.update(col)
                    extra_occ.update(occ_)
            spur = f"{passage_name} 2"
            tiles[spur] = Rect(sx, band.y0, sx + corridor, band.y1)
            extra_occ[spur] = "circulation"
        else:
          try:  # bedroom suites with module-sized baths; the treemap only when they do not fit
            if typology == "corridor-treemap":
                raise BriefError("free tiling")
            col, occ_ = _suite_band(night, band, mirrored, variant=ORDERINGS.index(ordering) * 2 + transposed)
            tiles.update(col)
            extra_occ.update(occ_)
          except BriefError:
            tiles.update(_tile(_order(night, ordering), band, transposed, not mirrored))

    tiles[passage_name] = corridor_rect
    if strip:
        # kitchen first (at the public end), then the rest of the service rooms up the strip
        y = frame.y0
        total = sum(r["area"] for r in strip)
        band = day_h  # the public band; the corridor runs past the strip to the private rooms beyond it
        own = {r["attached_to"]: r for r in strip if r["occupancy"] in WET and r.get("attached_to")}
        for r in sorted((r for r in strip if r not in own.values()), key=lambda r: r["occupancy"] != "kitchen"):
            wc = own.get(r["name"])
            h = band * (r["area"] + (wc["area"] if wc else 0)) / total
            t = Rect(sx0, y, sx1, y + h)
            if wc:
                tiles[r["name"]], tiles[wc["name"]] = _cut_wc(t, wc["area"])
            else:
                tiles[r["name"]] = t
            y += h
    tiles = {n: _turn(t, interior, turn) for n, t in tiles.items()}
    occupancy = {r["name"]: r["occupancy"] for r in rooms} | {passage_name: "circulation"} | extra_occ
    if reserve:
        # stair core in the strip, centred on the corridor; the strip's ends become a utility and a store
        core_l = float(brief["_core_l_mm"])
        x0 = interior.x1 - reserve
        mid = interior.y0 + day_h + corridor / 2
        cy0 = interior.y0 + _snap(min(max(mid - core_l / 2, interior.y0), interior.y1 - core_l) - interior.y0)  # on the grid, so snapping keeps its length
        pieces = {"Utility": (interior.y0, cy0), "Store": (cy0 + core_l, interior.y1)}
        for name, (a, c) in pieces.items():
            if c - a < 1500:  # too small to use: give it to the stair core
                cy0, core_l = (min(cy0, a), core_l + (c - a))
                continue
            tiles[name] = Rect(x0, a, interior.x1, c)
            occupancy[name] = "utility" if name == "Utility" else "store"
        tiles["Stair"] = Rect(x0, cy0, interior.x1, cy0 + core_l)
        occupancy["Stair"] = "stair"

    return _finish(brief, rooms, tiles, occupancy, interior, ext, part, width, depth, passage_name)




def _day_template(day: list[dict[str, Any]], band: Rect, mirrored: bool) -> dict[str, Rect] | None:
    """The day band as Indian house plans lay it out (docs/knowledge/drawing-reviews): three columns across the band,
    the front wall (low y) carrying the entrance, the corridor along the back (high y):
    - a service column on one side wall: the kitchen at the back (beside the dining room), then utility, store and a
      servant's room toward the front (its own outer wall);
    - a middle column: the dining room at the back (it links living, kitchen and the passage), and the foyer with the
      pooja room / study at the front, the entrance in the foyer;
    - the living room down the other side wall, full depth.
    Returns None when the programme does not fit this pattern (the treemap is used instead)."""
    by = {r["occupancy"]: r for r in day}
    if not all(k in by for k in ("living", "dining", "kitchen")):
        return None
    W, H = band.w, band.h
    if H < 4500 or W < 8000:
        return None
    service = [by["kitchen"]] + [r for r in day if r["occupancy"] in ("utility", "store", "servant", "laundry")]
    front = [r for r in day if r["occupancy"] in ("foyer", "pooja", "study")]
    rest = [r for r in day if r not in service and r not in front and r["occupancy"] not in ("living", "dining")]
    front += rest
    area = lambda rs: sum(r["area"] for r in rs) * 1e6  # noqa: E731
    # minimum working widths: kitchen 2.4 m (two counters need 2.7), dining / foyer 2.6 m, living 3.0 m
    wa = _snap(min(max(area(service) / H, 2700 if W >= 9000 else 2400), 0.34 * W))
    wb = _snap(min(max((area(front) + by["dining"]["area"] * 1e6) / H, 3000 if W >= 9000 else 2600), W - wa - 3000))
    wc = W - wa - wb
    if wb < 2600 or wc < 3000:
        return None
    out: dict[str, Rect] = {}
    xa, xb, xc = (band.x1 - wa, band.x1 - wa - wb, band.x0) if mirrored else (band.x0, band.x0 + wa, band.x0 + wa + wb)
    # service column, from the corridor (back) to the front wall
    hk = _snap(min(max(by["kitchen"]["area"] * 1e6 / wa, 2700), H - 1500 * (len(service) - 1)))
    y = band.y1
    out[by["kitchen"]["name"]] = Rect(xa, y - hk, xa + wa, y)
    y -= hk
    others = service[1:]
    if others:
        tot = area(others)
        for k, r in enumerate(others):
            h = (y - band.y0) if k == len(others) - 1 else _snap((y - band.y0) * r["area"] * 1e6 / tot)
            out[r["name"]] = Rect(xa, y - h, xa + wa, y)
            y -= h
    else:
        out[by["kitchen"]["name"]] = Rect(xa, band.y0, xa + wa, band.y1)
    # middle column: dining at the back, the front row shared by foyer / pooja / study
    hf = _snap(min(max(area(front) / wb, 1800), H - 2700)) if front else 0.0
    out[by["dining"]["name"]] = Rect(xb, band.y0 + hf, xb + wb, band.y1)
    if front:
        front.sort(key=lambda r: r["occupancy"] != "foyer")  # the foyer beside the living room
        if not mirrored:
            front.reverse()
        tot, x = area(front), xb
        for k, r in enumerate(front):
            w = (xb + wb - x) if k == len(front) - 1 else _snap(wb * r["area"] * 1e6 / tot)
            out[r["name"]] = Rect(x, band.y0, x + w, band.y0 + hf)
            x += w
    out[by["living"]["name"]] = Rect(xc, band.y0, xc + wc, band.y1)
    return out

def _cut_wc(t: Rect, area_m2: float) -> tuple[Rect, Rect]:
    """Split a room-and-own-toilet block: the toilet as a row across the low end or a slice at the x1 end,
    whichever keeps the toilet within bath proportions and leaves the room widest."""
    aspect = standards()["bathrooms"]["linear"]["max_aspect"]  # a linear toilet (fixtures in a row) at least 1.5 m wide
    best = None
    for row in (True, False):
        span, depth = (t.w, t.h) if row else (t.h, t.w)
        d = _snap(max(1600, area_m2 * 1e6 / span, span / aspect + 100))  # 1.5 m clear after the partitions
        if depth - d < 1500:
            continue
        short, long_ = sorted((span, d))
        # the side slice keeps the room on both the corridor and the outer wall (door and window)
        score = (short >= 1300 and long_ / short <= aspect, min(span, depth - d) >= 2400, not row, min(span, depth - d))
        cut = ((Rect(t.x0, t.y0 + d, t.x1, t.y1), Rect(t.x0, t.y0, t.x1, t.y0 + d)) if row else
               (Rect(t.x0, t.y0, t.x1 - d, t.y1), Rect(t.x1 - d, t.y0, t.x1, t.y1)))
        if best is None or score > best[0]:
            best = (score, cut)
    if best is None:  # too small to split well: a 1.6 m slice off the longer side, flagged by the checks
        d = 1600.0
        return ((Rect(t.x0, t.y0 + d, t.x1, t.y1), Rect(t.x0, t.y0, t.x1, t.y0 + d)) if t.h >= t.w else
                (Rect(t.x0, t.y0, t.x1 - d, t.y1), Rect(t.x1 - d, t.y0, t.x1, t.y1)))
    return best[1]

def _turn(t: Rect, interior: Rect, turn: int) -> Rect:
    """Map a canonical-frame rectangle into the interior, day zone facing S/E/N/W for turn 0/90/180/270."""
    X0, Y0, X1, Y1 = interior.x0, interior.y0, interior.x1, interior.y1
    f = {0: lambda u, v: (X0 + u, Y0 + v), 180: lambda u, v: (X1 - u, Y1 - v),
         90: lambda u, v: (X1 - v, Y0 + u), 270: lambda u, v: (X0 + v, Y1 - u)}[turn]
    (ax, ay), (bx, by) = f(t.x0, t.y0), f(t.x1, t.y1)
    return Rect(min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))


def _order(rooms: list[dict[str, Any]], ordering: str) -> list[tuple[str, float]]:
    """Tiling order. Wet rooms stay consecutive so they share a plumbing wall; an attached bath
    follows its own bedroom so the two are tiled side by side."""
    pairs = {r["attached_to"]: r for r in rooms if r.get("attached_to")}
    if pairs:
        rest = [r for r in rooms if not r.get("attached_to")]
        seq = _order(rest, ordering)
        out = []
        for name, area in seq:
            out.append((name, area))
            if name in pairs:
                out.append((pairs[name]["name"], pairs[name]["area"]))
        return out + [(r["name"], r["area"]) for r in pairs.values() if (r["name"], r["area"]) not in out]
    dry = sorted((r for r in rooms if r["occupancy"] not in WET), key=lambda r: -r["area"])
    wet = sorted((r for r in rooms if r["occupancy"] in WET), key=lambda r: -r["area"])
    seq = {"dry-then-wet": dry + wet, "wet-then-dry": wet + dry,
           "wet-in-middle": dry[: (len(dry) + 1) // 2] + wet + dry[(len(dry) + 1) // 2:],
           "largest-first": sorted(rooms, key=lambda r: -r["area"])}[ordering]
    return [(r["name"], r["area"]) for r in seq]


def _shared(a: Rect, b: Rect, part: float) -> tuple[str, float, float] | None:
    """Side of `a` that faces `b` across one partition, with the overlap span."""
    if math.isclose(b.y0 - a.y1, part) and min(a.x1, b.x1) - max(a.x0, b.x0) > 0:
        return "N", max(a.x0, b.x0), min(a.x1, b.x1)
    if math.isclose(a.y0 - b.y1, part) and min(a.x1, b.x1) - max(a.x0, b.x0) > 0:
        return "S", max(a.x0, b.x0), min(a.x1, b.x1)
    if math.isclose(b.x0 - a.x1, part) and min(a.y1, b.y1) - max(a.y0, b.y0) > 0:
        return "E", max(a.y0, b.y0), min(a.y1, b.y1)
    if math.isclose(a.x0 - b.x1, part) and min(a.y1, b.y1) - max(a.y0, b.y0) > 0:
        return "W", max(a.y0, b.y0), min(a.y1, b.y1)
    return None


PREFERRED_HOST = {"living": ("foyer",), "circulation": ("dining", "living"),  # an inner lobby opens off the family rooms
                  "utility": ("stair", "kitchen", "dining"), "store": ("kitchen", "stair"), "stair": ("foyer", "circulation", "living", "dining"),
                  "terrace": ("sleeping", "living"), "kitchen": ("dining", "circulation", "living"), "toilet": ("sleeping", "bathroom"), "bathroom": ("sleeping",), "dining": ("living", "foyer", "kitchen")}


def _openings(rects: dict[str, Rect], occ: dict[str, str], passage: str, interior: Rect, part: float, entrance: str,
              with_entrance: bool = True, accessible: bool = False, attached: dict[str, str] | None = None,
              door_mid: bool = False) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    used: dict[tuple[str, str], list[tuple[float, float]]] = {}

    def place(room: str, side: str, lo: float, hi: float, width: float, kind: str, margin: float = 200, **extra: Any) -> bool:
        r = rects[room]
        start = r.x0 if side in ("N", "S") else r.y0
        length = (r.w if side in ("N", "S") else r.h)
        # house rooms only: a hall's or shop's doors stay where its exits and counters put them
        corner = (kind == "door" and not door_mid and not extra.get("mid")
                  and occ.get(room) in ("sleeping", "bathroom", "toilet", "dress", "store", "utility", "pooja", "study", "servant"))
        extra.pop("mid", None)
        if corner:  # a door sits at the room's corner, its jamb 150 from the side wall, the hinge on that side: the leaf folds flat against it
            fits = []
            a = lo + 150
            horiz = side in ("N", "S")
            wall = (r.y1 if side == "N" else r.y0) if horiz else (r.x1 if side == "E" else r.x0)

            def clash(a0: float, a1: float) -> bool:  # another opening on the same wall line (either room's side of it)
                for o in out:
                    q = rects.get(o["room"])
                    if q is None or (o["side"] in ("N", "S")) != horiz:
                        continue
                    w_ = (q.y1 if o["side"] == "N" else q.y0) if horiz else (q.x1 if o["side"] == "E" else q.x0)
                    if abs(w_ - wall) > part + 1:
                        continue
                    s_ = (q.x0 if horiz else q.y0) + o["offset_mm"]
                    if a0 < s_ + o["width_mm"] + 200 and s_ < a1 + 200:
                        return True
                return False
            while a + width <= hi - 150 + 1e-6:
                if all(a + width + 200 <= s or a >= e + 200 for s, e in used.get((room, side), [])) and not clash(a, a + width):
                    near_lo = a - start <= start + length - (a + width)
                    fits.append((min(a - start, start + length - a - width), not near_lo, a, near_lo))
                a += 50
            if fits:
                _, _, a, near_lo = min(fits)
                out.append({"name": "", "room": room, "side": side, "offset_mm": a - start, "width_mm": width, "kind": kind,
                            **extra, "hinge": "start" if near_lo else "end"})
                used.setdefault((room, side), []).append((a, a + width))
                return True
        # try positions along the shared span, clear of corners (200 mm; 100 for a frameless opening), avoiding earlier openings
        a = lo + margin
        while a + width <= hi - margin + 1e-6:
            if all(a + width + 200 <= s or a >= e + 200 for s, e in used.get((room, side), [])):
                out.append({"name": "", "room": room, "side": side, "offset_mm": a - start, "width_mm": width, "kind": kind, **extra})
                used.setdefault((room, side), []).append((a, a + width))
                return True
            a += 100
        return False

    connected = {passage}
    if with_entrance:  # the foyer that takes the front door is a root of the plan like the corridor
        connected |= {n for n in rects if occ[n] == "foyer" and _exterior_sides(rects[n], interior)}
    # the public rooms connect first, so the dining room opens to the living room (open plan), not the foyer
    pending = sorted((n for n in rects if n != passage), key=lambda n: {"foyer": 0, "living": 1}.get(occ[n], 2))
    hosted: dict[str, str] = {}
    # Phase 1 allows only the corridor and each room's preferred hosts (kitchen
    # via dining, WC via a bedroom); phase 2 falls back to any connected
    # neighbour, which the report flags when it routes through a private room.
    for strict in (True, False):
        while pending:
            progress = False
            for name in list(pending):
                if attached and name in attached:  # an attached bath opens from its own bedroom (fallback: circulation)
                    if occ[name] in WET and attached[name] in pending:  # a bath waits for its bedroom (a dressing lobby may be the way in)
                        continue
                    dress = f"Dress {attached[name]}"
                    if occ[name] in WET and occ.get(dress) == "dress":
                        if dress in pending:
                            continue  # the bath waits for the dressing area: bedroom, dressing, bath is one suite
                        hosts = [dress, attached[name]] + ([] if strict else [passage])
                    else:
                        hosts = []
                    hosts = hosts or [attached[name]] + [h for h in rects if occ[h] == "dress" and h == f"Dress {attached[name]}"] + (
                        [] if strict else [passage] + [h for h in rects if occ[h] in ("circulation", "foyer")])
                    if occ[name] == "dress" and not _shared(rects[attached[name]], rects[passage], part):
                        hosts.insert(1, passage)  # an entry lobby: the only way from the corridor into its bedroom
                elif occ[name] in WET:  # common baths and powder rooms open from circulation or the hall (fallback: a bedroom, flagged)
                    hosts = [passage] + [h for h in rects if occ[h] in ("circulation", "foyer")] +                             ([] if strict else [h for h in rects if occ[h] == "sleeping"])
                else:
                    preferred = [h for want in PREFERRED_HOST.get(occ[name], ()) for h in rects if occ[h] == want]
                    preferred = [h for h in (f"Dress {name}", f"Entry {name.split()[-1]}") if h in rects and occ[h] == "dress"] + preferred
                    # fallback never routes a public or service room through a private one
                    private_ok = zone_of(occ[name]) == "private"
                    # day rooms join their preferred neighbours first (foyer - living - dining - kitchen), the corridor after
                    first = preferred + [passage] if occ[name] in DAY or zone_of(occ[name]) == "service" else [passage] + preferred
                    # an entry through the dressing room only when the bedroom has no lobby wall of its own
                    entry_dress = f"Dress {name}" in pending and any(
                        occ[h] == "circulation" and _shared(rects[f"Dress {name}"], rects[h], part) for h in rects) and not any(
                        occ[h] == "circulation" and _shared(rects[name], rects[h], part) for h in rects)
                    if occ[name] == "sleeping" and (entry_dress or any(
                            occ[h] == "circulation" and h in pending and _shared(rects[name], rects[h], part) for h in rects)):
                        continue  # a bedroom waits for the lobby next to it rather than opening off a day room
                    wait_for = {"kitchen": ("dining",), "store": ("kitchen",), "utility": ("kitchen",)}.get(occ[name], ())
                    if strict and any(occ[h] in wait_for and h in pending and _shared(rects[name], rects[h], part) for h in rects):
                        continue  # a kitchen waits for the dining room or the passage (not the living room); a store for the kitchen
                    hosts = first + ([] if strict else sorted((h for h in rects if occ[h] not in WET and
                                                               (private_ok or zone_of(occ[h]) != "private")),
                                                              key=lambda h: {"circulation": 0, "dining": 1}.get(occ[h], 2)))
                for host in hosts:
                    if host == name or host not in connected:
                        continue
                    shared = _shared(rects[name], rects[host], part)
                    if not shared:
                        continue
                    side_, lo, hi = shared
                    if occ[name] == "stair":
                        # stair: a doorless opening of at least the flight width, 50 mm piers allowed
                        width = min(1200.0, hi - lo - 100)
                        if width >= 900 and place(name, side_, lo - 150, hi + 150, width, "opening", height_mm=2100):
                            connected.add(name); pending.remove(name); hosted[name] = host; progress = True
                            break
                        continue
                    pair = {occ[name], occ[host]}
                    open_plan = pair <= {"living", "dining", "foyer"}
                    # no door on the inner lobby (an archway from the day rooms), none between a bedroom and its own
                    # dressing area: doors there only when a brief asks for them
                    arch = ("circulation" in pair and pair & {"living", "dining", "foyer"}) or (
                        pair == {"dress", "sleeping"} and attached is not None and attached.get(name if occ[name] == "dress" else host)
                        == (host if occ[name] == "dress" else name))
                    open_plan = bool(open_plan or arch)
                    width = (1200 if arch else 1800) if open_plan else (900 if accessible else 750 if occ[name] in WET else 900)
                    width = min(width, hi - lo - (200 if open_plan else 400))  # a frameless opening needs only 100 piers
                    if width < (900 if accessible else 700):  # wheelchair: 900 clear or try another wall
                        continue
                    kind = "opening" if open_plan else "door"
                    extra = {"height_mm": 2100} | ({} if kind == "opening" else {"hinge": "start"})
                    if place(name, side_, lo, hi, width, kind, margin=100 if open_plan else 200, **extra):
                        # the same span is taken on the host's face of the wall too, so no opening lands on top of it
                        o_, r_ = out[-1], rects[name]
                        a_ = (r_.x0 if side_ in ("N", "S") else r_.y0) + o_["offset_mm"]
                        used.setdefault((host, {"N": "S", "S": "N", "E": "W", "W": "E"}[side_]), []).append((a_, a_ + width))
                        connected.add(name)
                        pending.remove(name)
                        hosted[name] = host
                        progress = True
                        break
            if not progress:
                break
    if pending:
        raise BriefError(f"No door position reaches: {', '.join(pending)}")

    # Entrance (intimacy gradient): into the public zone, at the exterior
    # position farthest from every bedroom and bath door. Upper floors have none.
    host = next((n for want in ("foyer", "living", "dining") for n in rects if occ[n] == want and _exterior_sides(rects[n], interior)), passage)
    if not with_entrance:
        host = None
    r = rects[host] if host else interior
    private = [_door_point(rects, o) for o in out if zone_of(occ[o["room"]]) == "private"]
    best = None
    for side_, length in (_exterior_sides(r, interior) if host else []):
        start = r.x0 if side_ in ("N", "S") else r.y0
        a = start + 200
        while a + 1000 <= start + length - 200 + 1e-6:
            if all(a + 1200 <= s or a >= e + 200 for s, e in used.get((host, side_), [])):
                pt = _door_point(rects, {"room": host, "side": side_, "offset_mm": a - start, "width_mm": 1000})
                score = min((math.dist(pt, q) for q in private), default=0) + (500 if side_ == entrance else 0)
                if best is None or score > best[0]:
                    best = (score, side_, a)
            a += 100
    if host and best is None:
        raise BriefError(f"{host} has no exterior wall long enough for the entrance door")
    if host:
        _, side_, a = best
        start = r.x0 if side_ in ("N", "S") else r.y0
        out.insert(0, {"name": "", "room": host, "side": side_, "offset_mm": a - start, "width_mm": 1000, "kind": "door", "height_mm": 2100, "hinge": "start"})
        used.setdefault((host, side_), []).append((a, a + 1000))
        # a service (back) door from the utility to the wash yard (not the kitchen: its walls carry the window and counters): every reviewed Indian house has
        # one, and it is a second way out (archcad.fire counts every exterior door)
        svc = next((n for n in rects if occ[n] == "utility" and _exterior_sides(rects[n], interior)), None)
        if svc and svc != host:
            r = rects[svc]
            for sd, length in sorted(_exterior_sides(r, interior), key=lambda t: (t[0] == side_, -t[1])):
                st0 = r.x0 if sd in ("N", "S") else r.y0
                if length >= 1500 and place(svc, sd, st0, st0 + length, 900.0, "door", height_mm=2100, hinge="start"):
                    break

    # windows: longest exterior side, >= 10 % of floor area
    for name, r in rects.items():
        if occ[name] in ("circulation", "terrace"):  # a terrace or sit-out is open: no window in its parapet
            continue
        sides = _exterior_sides(r, interior)
        if not sides:
            continue
        side_, length = max(sides, key=lambda t: t[1])
        if occ[name] in WET:
            w, sill, h = 600.0, 1500.0, 600.0
        else:
            sill, h = (1050.0, 1050.0) if occ[name] == "kitchen" else (900.0, 1200.0)
            area = r.w * r.h
            if occ[name] in ("living", "dining"):  # an open-plan partner with no outer wall borrows this window
                area += sum(q.w * q.h for n, q in rects.items() if n != name and occ[n] in ("living", "dining")
                            and not _exterior_sides(q, interior) and _shared(r, q, part))
            need = area * 0.10 / h
            w = min(max(math.ceil(need / 300) * 300, 900.0), length - 600)
        start = r.x0 if side_ in ("N", "S") else r.y0
        mid = start + (length - w) / 2
        if not any(not (mid + w + 200 <= s or mid >= e + 200) for s, e in used.get((name, side_), [])):
            out.append({"name": "", "room": name, "side": side_, "offset_mm": _snap(mid - start), "width_mm": w,
                         "kind": "window", "sill_mm": sill, "height_mm": h})
            used.setdefault((name, side_), []).append((mid, mid + w))
        else:
            place(name, side_, start, start + length, w, "window", sill_mm=sill, height_mm=h)
        # a corner living room, dining room or study gets a second window on its other outer wall: cross-ventilation,
        # and the street facade gets its windows (reviewed Indian plans glaze corner rooms on both walls)
        if occ[name] in ("living", "dining", "study"):  # bedrooms keep one window: the bed needs its solid wall
            for side2, length2 in _exterior_sides(r, interior):
                if side2 != side_ and length2 >= 2100:
                    st2 = r.x0 if side2 in ("N", "S") else r.y0
                    place(name, side2, st2, st2 + length2, min(1500.0, length2 - 900), "window", sill_mm=sill, height_mm=h)
                    break

    counters = {"door": 0, "opening": 0, "window": 0}
    prefix = {"door": "D", "opening": "O", "window": "W"}
    for o in out:
        counters[o["kind"]] += 1
        o["name"] = f"{prefix[o['kind']]}{counters[o['kind']]:02d}"
    return out


def _exterior_sides(r: Rect, interior: Rect) -> list[tuple[str, float]]:
    return [(s, length) for s, length, on in (
        ("S", r.w, math.isclose(r.y0, interior.y0)), ("N", r.w, math.isclose(r.y1, interior.y1)),
        ("W", r.h, math.isclose(r.x0, interior.x0)), ("E", r.h, math.isclose(r.x1, interior.x1))) if on]


def _door_point(rects: dict[str, Rect], o: dict[str, Any]) -> tuple[float, float]:
    """Centre of a door, in plan, on its room's face."""
    r = rects[o["room"]]
    mid = (r.x0 if o["side"] in ("N", "S") else r.y0) + o["offset_mm"] + o["width_mm"] / 2
    return {"N": (mid, r.y1), "S": (mid, r.y0), "E": (r.x1, mid), "W": (r.x0, mid)}[o["side"]]


def _report(b: Building, rooms: list[dict[str, Any]], passage: str) -> dict[str, Any]:
    # door graph: interior openings connect the two rooms either side
    adj: dict[str, set[str]] = {r.name: set() for r in b.rooms}
    entrance = None
    for o in b.openings:
        if o.kind == "window":
            continue
        if o.exterior:
            entrance = o.room
            continue
        far = next((r.name for r in b.rooms if r.name != o.room and (
            math.isclose(r.rect.y0, o.rect.y1) or math.isclose(r.rect.y1, o.rect.y0) or
            math.isclose(r.rect.x0, o.rect.x1) or math.isclose(r.rect.x1, o.rect.x0)) and
            r.rect.x0 <= o.rect.cx <= r.rect.x1 + 1 and r.rect.y0 - 1 <= o.rect.cy <= r.rect.y1 + 1 or
            r.name != o.room and touch_across(r.rect, o.rect)), None)
        if far:
            adj[o.room].add(far); adj[far].add(o.room)
    seen, stack = set(), [entrance] if entrance else []
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(adj[n] - seen)
    target = {r["name"]: r["target"] for r in rooms}
    windows = {o.room for o in b.openings if o.kind == "window"}
    rows = []
    for r in b.rooms:
        aspect = max(r.rect.w, r.rect.h) / min(r.rect.w, r.rect.h)
        rows.append({"room": r.name, "area_m2": round(r.area_m2, 2), "target_m2": target.get(r.name),
                     "size_mm": [r.rect.w, r.rect.h], "aspect": round(aspect, 2), "window": r.name in windows})
    through = [f"{name} is reached through {host}" for name, host in _hosts(b).items()
               if host and b.room(host).occupancy in ("sleeping", "bathroom", "toilet") and not (
                   b.room(name).occupancy in WET + ("dress",) and b.room(host).occupancy == "sleeping")]
    below_min = [f"{f['subject']} below minimum: {f['rule']} {f['measured']} < {f['required']}"
                 for f in check_building(b) if f["status"] == "fail" and ("area" in f["rule"] or "width" in f["rule"])]
    # privacy rules weigh like a missing window; efficiency rules (wet clustering, circulation,
    # essential adjacency) weigh less than Vastu, so a Vastu brief may trade them away
    zoning = [f for f in check_zoning(b) if f["status"] == "fail"]
    efficiency = ("zoning: wet rooms", "zoning: circulation", "zoning: kitchen adjoins", "zoning: living adjoins", "zoning: dining adjoins",
                  "zoning: room proportion", "zoning: dining no larger", "zoning: living room at least", "zoning: kitchen working",
                  "zoning: no leftover", "zoning: the entrance opens")
    privacy = [f"privacy: {f['subject']}: {f['rule']} ({f['measured']})" for f in zoning if not f["rule"].startswith(efficiency)]
    privacy_eff = [f"planning: {f['subject']}: {f['rule']} ({f['measured']})" for f in zoning if f["rule"].startswith(efficiency)]
    kitchen = [f"kitchen: {f['subject']}: {f['rule']} ({f['measured']})" for f in check_kitchens(b) if f["status"] == "fail"]
    kitchen += [f"kitchen: {f['subject']}: {f['rule']} ({f['measured']})" for f in check_bathrooms(b) if f["status"] == "fail"]
    warnings = through + privacy + privacy_eff + kitchen + below_min + [f"{x['room']} has no window (habitable room)" for x, r in zip(rows, b.rooms) if r.occupancy in HABITABLE and not x["window"]]
    warnings += [f"{x['room']} is elongated (aspect {x['aspect']})" for x in rows if x["aspect"] > 2.5 and x["room"] != passage]
    warnings += [f"{x['room']} area {x['area_m2']} m2 is {100 * (x['area_m2'] / x['target_m2'] - 1):+.0f}% from target"
                 for x in rows if x["target_m2"] and abs(x["area_m2"] / x["target_m2"] - 1) > 0.25]
    return {"rooms": rows, "reachable_from_entrance": sorted(seen), "unreachable": sorted(set(adj) - seen),
            "footprint_mm": [b.footprint.w, b.footprint.h], "warnings": warnings}


def _hosts(b: Building) -> dict[str, str | None]:
    """For each room, the room its own door opens into (None for the corridor side)."""
    out: dict[str, str | None] = {}
    for o in b.openings:
        if o.kind == "window" or o.exterior or o.room in out:
            continue
        out[o.room] = next((r.name for r in b.rooms if r.name != o.room and touch_across(r.rect, o.rect)), None)
    return out


def _fit_baths(tiles: dict[str, Rect], occupancy: dict[str, str], rooms: list[dict[str, Any]],
               interior: Rect) -> tuple[dict[str, Rect], dict[str, str]]:
    """Bring a bath tile that is not a sensible bath back toward its standard module (standards.json
    bathrooms.modules_mm): an oversized one (over 25% of the module area) gives a strip back, one under its minimum
    clear width takes a strip. The strip moves to or from the neighbour that shares the cut edge exactly (a bedroom,
    dressing room, store...). With no such neighbour a strip of 1 m or more becomes a linen store on the side away
    from the outer wall (the bath keeps its window); a thinner one stays with the bath."""
    m = _modules()
    master = _master([r for r in rooms if r["occupancy"] not in WET])
    owner = {r["name"]: r.get("attached_to") for r in rooms}
    taker = ("sleeping", "dress", "store", "utility", "study", "servant", "other", "pooja", "laundry")
    donor = taker + ("living",)
    out = dict(tiles)
    occ = dict(occupancy)

    def neighbour(t: Rect, side: str, kinds: tuple[str, ...]) -> str | None:
        for n, o in out.items():
            if occupancy.get(n) not in kinds:
                continue
            if ((side == "x1" and math.isclose(o.x0, t.x1) or side == "x0" and math.isclose(o.x1, t.x0)) and math.isclose(o.y0, t.y0) and math.isclose(o.y1, t.y1)
                    or (side == "y1" and math.isclose(o.y0, t.y1) or side == "y0" and math.isclose(o.y1, t.y0)) and math.isclose(o.x0, t.x0) and math.isclose(o.x1, t.x1)):
                return n
        return None

    def move(name: str, n: str, side: str, d: float) -> None:
        """Move the edge shared by bath `name` and its neighbour `n` (on `side` of the bath) by d (positive = up the axis)."""
        t, o = out[name], out[n]
        c = {"x1": (t.x0, t.y0, t.x1 + d, t.y1), "x0": (t.x0 + d, t.y0, t.x1, t.y1),
             "y1": (t.x0, t.y0, t.x1, t.y1 + d), "y0": (t.x0, t.y0 + d, t.x1, t.y1)}[side]
        q = {"x1": (o.x0 + d, o.y0, o.x1, o.y1), "x0": (o.x0, o.y0, o.x1 + d, o.y1),
             "y1": (o.x0, o.y0 + d, o.x1, o.y1), "y0": (o.x0, o.y0, o.x1, o.y1 + d)}[side]
        out[name], out[n] = Rect(*c), Rect(*q)

    for name in sorted(tiles):
        if occupancy.get(name) not in WET:
            continue
        w0, d0 = m["powder"] if occupancy[name] == "toilet" else (
            m["master"] if master and owner.get(name) == master["name"] else m["attached"] if owner.get(name) in tiles else m["common"])
        floor = (1200 if occupancy[name] == "toilet" else 1500) + 100  # clear width plus the partition
        ms, ml = max(min(w0, d0) + 100, floor), max(w0, d0) + 100
        for axis, sides, size in (("x", ("x1", "x0"), lambda r: r.w), ("y", ("y1", "y0"), lambda r: r.h)):  # too narrow: take a strip
            t = out[name]
            if size(t) >= floor:
                continue
            for side in sides:
                n = neighbour(t, side, donor)
                if n is None:
                    continue
                need = _snap(floor - size(t) + GRID / 2)
                if size(out[n]) - need < 2400 if occupancy[n] in ("sleeping", "living") else size(out[n]) - need < 900:
                    continue
                move(name, n, side, need if side.endswith("1") else -need)
                break
        for _ in range(2):  # too big: give a strip back, one cut on each axis at most
            t = out[name]
            if t.w * t.h <= 1.25 * ms * ml:
                break
            tw, th = (ml, ms) if t.w >= t.h else (ms, ml)
            cuts = sorted(((t.w - tw, "x1", "x0"), (t.h - th, "y1", "y0")), reverse=True)
            for excess, *sides in cuts:
                if excess < 200:
                    continue
                for side in sides:
                    n = neighbour(t, side, taker)
                    if n is not None:
                        move(name, n, side, -_snap(excess) if side.endswith("1") else _snap(excess))
                        break
                else:
                    c = _snap(excess)
                    span = t.h if sides[0][0] == "x" else t.w
                    if c < 1000 or span < 1200:
                        continue

                    def cut(sd: str) -> tuple[Rect, Rect]:
                        return ({"x1": Rect(t.x0, t.y0, t.x1 - c, t.y1), "x0": Rect(t.x0 + c, t.y0, t.x1, t.y1),
                                 "y1": Rect(t.x0, t.y0, t.x1, t.y1 - c), "y0": Rect(t.x0, t.y0 + c, t.x1, t.y1)}[sd],
                                {"x1": Rect(t.x1 - c, t.y0, t.x1, t.y1), "x0": Rect(t.x0, t.y0, t.x0 + c, t.y1),
                                 "y1": Rect(t.x0, t.y1 - c, t.x1, t.y1), "y0": Rect(t.x0, t.y0, t.x1, t.y0 + c)}[sd])

                    def door_wall(b_: Rect) -> float:  # longest shared wall with a room the bath's door can open from
                        return max((min(b_.y1, o.y1) - max(b_.y0, o.y0) if math.isclose(o.x0, b_.x1) or math.isclose(o.x1, b_.x0) else
                                    min(b_.x1, o.x1) - max(b_.x0, o.x0) if math.isclose(o.y0, b_.y1) or math.isclose(o.y1, b_.y0) else 0.0
                                    for n_, o in out.items() if n_ != name and occ.get(n_) in ("circulation", "foyer", "sleeping", "dress")), default=0.0)

                    def outer(sd: str) -> bool:
                        return math.isclose({"x1": t.x1, "x0": t.x0, "y1": t.y1, "y0": t.y0}[sd],
                                            {"x1": interior.x1, "x0": interior.x0, "y1": interior.y1, "y0": interior.y0}[sd])
                    # the strip leaves from the end that keeps the bath's door wall, then the end away from the outer wall (its window)
                    ends = sorted((sd for sd in sides if door_wall(cut(sd)[0]) >= 1100), key=outer)
                    if not ends:
                        continue
                    sd = ends[0]
                    store = f"Linen {name}"
                    out[name], out[store] = cut(sd)
                    occ[store] = "store"
                break
            else:
                break
    return out, occ


def _finish(brief: dict[str, Any], rooms: list[dict[str, Any]], tiles: dict[str, Rect], occupancy: dict[str, str], interior: Rect,
            ext: float, part: float, width: float, depth: float, passage_name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Every typology ends here: baths brought back to their modules, then the plan built; as drawn if that fails."""
    try:
        fitted, occ = _fit_baths(tiles, occupancy, rooms, interior)
        if fitted != tiles:
            return _finish_tiles(brief, rooms, fitted, occ, interior, ext, part, width, depth, passage_name)
    except BriefError:
        pass
    return _finish_tiles(brief, rooms, tiles, occupancy, interior, ext, part, width, depth, passage_name)


def _finish_tiles(brief: dict[str, Any], rooms: list[dict[str, Any]], tiles: dict[str, Rect], occupancy: dict[str, str], interior: Rect,
                  ext: float, part: float, width: float, depth: float, passage_name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Snap and inset the tiles, place openings and build the spec."""
    # snap tile edges, then inset by half a partition where a tile edge is interior
    spec_rooms = []
    rects: dict[str, Rect] = {}
    for name, t in tiles.items():
        # the grid starts at the inner face of the external wall (230 mm is not a multiple of the 100 mm grid)
        x0, x1 = (interior.x0 + _snap(v - interior.x0) for v in (t.x0, t.x1))
        y0, y1 = (interior.y0 + _snap(v - interior.y0) for v in (t.y0, t.y1))
        x0 = interior.x0 if math.isclose(t.x0, interior.x0) else x0 + part / 2
        y0 = interior.y0 if math.isclose(t.y0, interior.y0) else y0 + part / 2
        x1 = interior.x1 if math.isclose(t.x1, interior.x1) else x1 - part / 2
        y1 = interior.y1 if math.isclose(t.y1, interior.y1) else y1 - part / 2
        if x1 - x0 < 900 or y1 - y0 < 900:
            raise BriefError(f"{name} would be {x1 - x0:.0f} x {y1 - y0:.0f} mm; enlarge it or the footprint")
        rects[name] = Rect(x0, y0, x1, y1)
        spec_rooms.append({"name": name, "x_mm": x0, "y_mm": y0, "width_mm": x1 - x0, "depth_mm": y1 - y0, "occupancy": occupancy[name]})

    attached = {r["name"]: r["attached_to"] for r in rooms if r.get("attached_to") in rects}
    attached |= {n: n[len("Dress "):] for n in rects if n.startswith("Dress ") and n[len("Dress "):] in rects}
    openings = _openings(rects, occupancy, passage_name, interior, part, str(brief.get("entrance", "W")).upper(),
                         with_entrance=not brief.get("_no_entrance"), accessible=bool(brief.get("accessible")), attached=attached,
                         door_mid=str(brief.get("door_position", "corner")).lower() == "mid")
    spec = {
        "schema_version": 2,
        "project": {
            "name": str(brief.get("name", "Generated Plan")), "units": "mm",
            "display_units": str(brief.get("display_units", "mm")),  # "ft-in": drawings dimensioned in feet and inches
            "assumptions": ["Generated from a room programme by archcad.layout; not a code-compliant design."],
        },
        "storeys": [{"name": str(brief.get("_level_name", "Level 01")), "elevation_mm": float(brief.get("_elevation_mm", 0)),
                     "height_mm": float(brief.get("storey_height_mm", 3000)),
                     "slab_mm": 150, "ceiling_mm": float(brief.get("ceiling_mm", 2750))}],
        "footprint": {"width_mm": width, "depth_mm": depth, "exterior_wall_mm": ext, "partition_mm": part},
        "rooms": spec_rooms,
        "openings": openings,
        "generated_from": {"generator": "archcad.layout", "brief_rooms": [r["name"] for r in rooms]},
        "site": {"north_deg": float(brief.get("north_deg", 0)), "vastu": bool(brief.get("vastu")), "accessible": bool(brief.get("accessible")),
                 **({"plot": brief["plot"]} if brief.get("plot") else {})},
    }
    try:
        building = load_building(spec)
        building = _hide_private_doors(spec, building, rects)
    except BuildingError as exc:
        raise BriefError(f"Generated plan failed validation: {exc}") from exc
    return spec, _report(building, rooms, passage_name)


def _hide_private_doors(spec: dict[str, Any], building: Any, rects: dict[str, Rect]) -> Any:
    """Slide a toilet or bedroom door along its wall until it is out of sight of the front door and the living and
    dining rooms (design_check.check_privacy). When that is not enough, the lobby's door from the day rooms slides to
    an end of its wall too, so the two doors are staggered. A door with no hidden position stays where it was."""
    from archcad.design_check import check_privacy, door_links

    def span(d: dict[str, Any], other: Rect) -> tuple[float, float, float]:
        h = rects[d["room"]]
        if d["side"] in ("N", "S"):
            return max(h.x0, other.x0), min(h.x1, other.x1), h.x0
        return max(h.y0, other.y0), min(h.y1, other.y1), h.y0

    def free(d: dict[str, Any], pos: float, start: float) -> bool:
        return all(pos + d["width_mm"] + 200 <= start + q["offset_mm"] or pos >= start + q["offset_mm"] + q["width_mm"] + 200
                   for q in spec["openings"] if q is not d and q["room"] == d["room"] and q["side"] == d["side"])

    def fails(bld: Any) -> list[str]:
        return [f["subject"] for f in check_privacy(bld) if f["status"] == "fail"]

    occ = {r.name: r.occupancy for r in building.rooms}
    for _ in range(4):
        seen = fails(building)
        if not seen:
            break
        name = seen[0]
        links = [(a, far, spec["openings"][building.openings.index(o)]) for a, far, o in door_links(building) if far]
        door = next(((a, far, d) for a, far, d in links if name in (a, far) and d["kind"] == "door"), None)
        if door is None or door[2]["room"] not in rects:
            break
        a, far, d = door
        host = far if a == name else a  # the room the door opens from
        lo, hi, start = span(d, rects[far if d["room"] == a else a])
        gates = [(ga, gf, g) for ga, gf, g in links if g is not d and host in (ga, gf)
                 and occ.get(gf if ga == host else ga) in ("living", "dining", "foyer") and g["room"] in rects]
        options: list[tuple[dict[str, Any] | None, float | None]] = [(None, None)]
        for ga, gf, g in gates:
            glo, ghi, g0 = span(g, rects[gf if g["room"] == ga else ga])
            gw = min(g["width_mm"], 1000.0)  # an archway narrows to 1000 when it is pushed to one end
            options += [(g, (v - g0, gw)) for v in (glo + 100, ghi - 100 - gw) if v >= glo + 100 - 1e-6]
        old = d["offset_mm"]
        done = False
        for g, g_new in options:
            g_old = (g["offset_mm"], g["width_mm"]) if g is not None else None
            if g is not None:
                g["offset_mm"], g["width_mm"] = g_new
            pos = lo + 200
            while pos + d["width_mm"] <= hi - 200 + 1e-6:
                if free(d, pos, start):
                    d["offset_mm"] = pos - start
                    try:
                        trial = load_building(spec)
                    except BuildingError:
                        trial = None
                    if trial is not None and name not in fails(trial):
                        building, done = trial, True
                        break
                pos += 100
            if done:
                break
            d["offset_mm"] = old
            if g is not None:
                g["offset_mm"], g["width_mm"] = g_old
        if not done:
            break
    return building


def _generate_split(brief: dict[str, Any], rooms: list[dict[str, Any]], day: list[dict[str, Any]], night: list[dict[str, Any]],
                    frame: Rect, interior: Rect, turn: int, mirrored: bool, ordering: str, ext: float, part: float, corridor: float,
                    width: float, depth: float, passage_name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split-bedroom plan: living, dining and service in a central column; the master suite in one wing and
    the other bedrooms in the opposite wing, each wing entered from the centre by its own short lobby."""
    private = [r for r in night if zone_of(r["occupancy"]) == "private" and r["occupancy"] == "sleeping"]
    if len(private) < 2 or not day:
        raise BriefError("split plan needs two or more bedrooms and day rooms")
    master = max(private, key=lambda r: ("master" in r["name"].lower(), r["area"]))
    units, common = _bath_units(night, master)
    wing_a = next(u for u in units if u[0] is master)  # the master suite with its bath
    service = [r for r in night if zone_of(r["occupancy"]) == "service"]
    wing_b = [r for r in night if r not in wing_a and r not in service]
    centre = day + service
    areas = [sum(r["area"] for r in g) for g in (wing_a, centre, wing_b)]
    lobby = corridor - 100  # a short private lobby, narrower than a public corridor
    widths = [frame.w * a / sum(areas) for a in areas]
    widths[0] += lobby * 0.5
    widths[2] += lobby * 0.5
    widths[1] = frame.w - widths[0] - widths[2]
    if min(widths[0] - lobby, widths[2] - lobby, widths[1]) < 2400:
        raise BriefError("plot too narrow for a split plan")
    xa, xc, xb = frame.x0, frame.x0 + widths[0], frame.x0 + widths[0] + widths[1]
    if mirrored:
        wing_a, wing_b = wing_b, wing_a
    tiles: dict[str, Rect] = {}
    tiles.update(_tile(_order(centre, ordering), Rect(xc, frame.y0, xb, frame.y1), True, False))
    tiles["Lobby A"] = Rect(xc - lobby, frame.y0, xc, frame.y1)
    tiles["Lobby B"] = Rect(xb, frame.y0, xb + lobby, frame.y1)
    extra_occ: dict[str, str] = {}
    for wing, (x0, x1), high in ((wing_a, (xa, xc - lobby), True), (wing_b, (xb + lobby, frame.x1), False)):
        wing_units = [u for u in units if u[0] in wing] + [[r] for r in wing if r["occupancy"] not in WET + ("sleeping",)]
        wing_common = [r for r in common if r in wing]
        try:  # suites with module-sized baths; the treemap only when they do not fit
            col, occ_ = _suite_column(wing_units, x0, x1, frame.y0, frame.y1, high, master, wing_common)
            tiles.update(col)
            extra_occ.update(occ_)
        except BriefError:
            tiles.update(_tile(_order(wing, ordering), Rect(x0, frame.y0, x1, frame.y1), True, False))
    tiles = {n: _turn(t, interior, turn) for n, t in tiles.items()}
    occupancy = {r["name"]: r["occupancy"] for r in rooms} | {"Lobby A": "circulation", "Lobby B": "circulation"} | extra_occ
    return _finish(brief, rooms, tiles, occupancy, interior, ext, part, width, depth, "Lobby A")


def _generate_spine(brief: dict[str, Any], rooms: list[dict[str, Any]], day: list[dict[str, Any]], night: list[dict[str, Any]],
                    frame: Rect, interior: Rect, turn: int, mirrored: bool, ordering: str, ext: float, part: float, corridor: float,
                    width: float, depth: float, passage_name: str, transposed: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """Large-house plan: public and service rooms across the front; a spine corridor runs back into the private
    zone with rooms on both sides, each one room deep, so every bedroom and bath opens off the spine."""
    if not day or len(night) < 3:
        raise BriefError("spine plan needs day rooms and three or more private rooms")
    lobby = corridor
    extra_occ: dict[str, str] = {}
    col_w = (frame.w - lobby) / 2
    if col_w < 3000:
        raise BriefError("plot too narrow for a spine plan")
    # Front band: living (and other public rooms) | dining over the spine's start | kitchen and service rooms.
    # The dining room is the hub: it meets the living room, the kitchen and the spine to the bedrooms.
    left = [r for r in day if zone_of(r["occupancy"]) != "service" and r["occupancy"] != "dining"]
    dining = [r for r in day if r["occupancy"] == "dining"]
    service_order = {"kitchen": 0, "utility": 1}
    right = sorted((r for r in day + night if zone_of(r["occupancy"]) == "service"), key=lambda r: service_order.get(r["occupancy"], 2))
    if not left or not dining or not right:
        raise BriefError("spine plan needs living, dining and kitchen")
    sx = frame.x0 + col_w
    need = max(sum(r["area"] for r in left) * 1e6 / (sx - frame.x0 - 600),
               sum(r["area"] for r in right) * 1e6 / (frame.x1 - sx - lobby - 600),
               dining[0]["area"] * 1e6 / (lobby + 1200))
    day_h = _snap(min(max(need, 3000), frame.h - 2 * 2700))
    back_h = frame.h - day_h
    # balance the private rooms between the two sides; the master ends up last (deepest) on its side
    master = max((r for r in night if r["occupancy"] == "sleeping"), key=lambda r: ("master" in r["name"].lower(), r["area"]), default=None)
    units, common = _bath_units(night, master)  # common bath and powder room: off the hall
    units += [[r] for r in night if r["occupancy"] not in WET + ("sleeping",) and zone_of(r["occupancy"]) != "service"]
    sides: list[list[list[dict[str, Any]]]] = [[], []]
    master_unit = next((u for u in units if u[0] is master), None)
    for u in sorted((u for u in units if u is not master_unit), key=lambda u: -sum(r["area"] for r in u)):
        load = [sum(r["area"] for g in side for r in g) for side in sides]
        sides[load.index(min(load))].append(u)
    if master_unit:
        load = [sum(r["area"] for g in side for r in g) for side in sides]
        sides[load.index(min(load))].append(master_unit)  # last on its side: the deepest room
    if mirrored:
        sides.reverse()
    tiles: dict[str, Rect] = {}
    tiles[passage_name] = Rect(sx, frame.y0 + day_h, sx + lobby, frame.y1)
    xl = _snap(frame.x0 + sum(r["area"] for r in left) * 1e6 / day_h)
    xr = _snap(frame.x1 - sum(r["area"] for r in right) * 1e6 / day_h)
    if xl > sx - 300 or xr < sx + lobby + 300:
        raise BriefError("front band too tight for a dining hub")
    if frame.x1 - xr < 1900 or xl - frame.x0 < 2500:  # kitchen min width 1.8 m (NBC) and a usable living room
        raise BriefError("side columns too narrow for a kitchen or living room")
    # Dining at the front of the hub (outer wall, window); a hall behind it joins the spine. The hall takes the
    # spare depth, capped at 3 m; anything beyond that stays with the dining room.
    hub_h = max(dining[0]["area"] * 1e6 / (xr - xl), 3000)
    hall_h = _snap(min(day_h - hub_h, 3000))
    modules = _modules()
    if common:
        hall_h = _snap(max(hall_h, min(max(modules["common"][1], 2100), 3000)))
    if hall_h >= 1500:
        hx1 = xr
        for r in sorted(common, key=lambda r: r["area"]):  # baths at the service end of the hall, beside the kitchen wall
            bw = _snap(max(r["area"] * 1e6 / hall_h, modules["powder"][0], hall_h / 1.7 + 100))  # keep bath proportions
            pd = modules["powder"][1]
            if r["occupancy"] == "toilet" and hall_h - pd >= 1000:  # powder room one module deep, linen store behind
                bw = _snap(max(modules["powder"][0], r["area"] * 1e6 / pd))
                tiles[r["name"]] = Rect(hx1 - bw, frame.y0 + day_h - pd, hx1, frame.y0 + day_h)
                tiles["Linen"] = Rect(hx1 - bw, frame.y0 + day_h - hall_h, hx1, frame.y0 + day_h - pd)
                extra_occ["Linen"] = "store"
            else:
                tiles[r["name"]] = Rect(hx1 - bw, frame.y0 + day_h - hall_h, hx1, frame.y0 + day_h)
            hx1 -= bw
        if hx1 - xl < lobby + 300:
            raise BriefError("hall too short for its baths")
        tiles["Hall"] = Rect(xl, frame.y0 + day_h - hall_h, hx1, frame.y0 + day_h)
        extra_occ["Hall"] = "foyer"
    elif common:
        raise BriefError("no hall for the common baths")
    else:
        hall_h = 0
    tiles[dining[0]["name"]] = Rect(xl, frame.y0, xr, frame.y0 + day_h - hall_h)
    # left column: living at the front; right column: kitchen at the back (beside dining), then utility, store
    for (x0, x1), group, from_back in (((frame.x0, xl), left, False), ((xr, frame.x1), right, True)):
        total = sum(r["area"] for r in group)
        y = frame.y0 + day_h if from_back else frame.y0
        for r in group:  # full-width slices of the side column; every one meets the hub
            h = day_h * r["area"] / total
            tiles[r["name"]] = Rect(x0, y - h, x1, y) if from_back else Rect(x0, y, x1, y + h)
            y = y - h if from_back else y + h
    # front: living (and other public rooms) on one side; dining, kitchen and service on the other, in that order,
    # so dining meets the kitchen and the kitchen meets the utility
    columns = ((frame.x0, sx), (sx + lobby, frame.x1))
    for (x0, x1), group in zip(columns, sides):
        col, occ_ = _suite_column(group, x0, x1, frame.y0 + day_h, frame.y1, x1 == sx, master)
        tiles.update(col)
        extra_occ.update(occ_)
    tiles = {n: _turn(t, interior, turn) for n, t in tiles.items()}
    occupancy = {r["name"]: r["occupancy"] for r in rooms} | {passage_name: "circulation"} | extra_occ
    return _finish(brief, rooms, tiles, occupancy, interior, ext, part, width, depth, passage_name)


def _modules() -> dict[str, list[float]]:
    return standards()["bathrooms"]["modules_mm"]


def _master(night: list[dict[str, Any]]) -> dict[str, Any] | None:
    return max((r for r in night if r["occupancy"] == "sleeping"), key=lambda r: ("master" in r["name"].lower(), r["area"]), default=None)


def _bath_units(night: list[dict[str, Any]], master: dict[str, Any] | None) -> tuple[list[list[dict[str, Any]]], list[dict[str, Any]]]:
    """Bedroom units ([bedroom] or [bedroom, its attached bath], master first) and the unattached (common) baths.
    Attachments come from the brief (attached_to); without them the largest baths go to the largest bedrooms."""
    beds = sorted((r for r in night if r["occupancy"] == "sleeping"), key=lambda r: (r is not master, -r["area"]))
    baths = sorted((r for r in night if r["occupancy"] in WET), key=lambda r: -r["area"])
    names = {b_["name"] for b_ in beds}
    named = {r["attached_to"]: r for r in baths if r.get("attached_to") in names}
    if any(r.get("attached_to") for r in baths):
        attached = named
    elif len(baths) >= len(beds) or len(beds) == 1:  # a bath for every bedroom
        attached = dict(zip((b_["name"] for b_ in beds), baths))
    else:  # fewer baths than bedrooms (count rule): the master's is attached, the rest are common, off the corridor
        attached = dict(zip((b_["name"] for b_ in beds[:1]), baths[:1]))
    common = [r for r in baths if r not in attached.values()]
    return [[b_] + ([attached[b_["name"]]] if b_["name"] in attached else []) for b_ in beds], common


def _suite_column(seq: list[list[dict[str, Any]]], x0: float, x1: float, y0: float, y1: float, corridor_high: bool,
                  master: dict[str, Any] | None, common: list[dict[str, Any]] = (), front: bool = False,
                  common_last: bool = False) -> tuple[dict[str, Rect], dict[str, str]]:
    """One band of private rooms beside a corridor, spine or lobby, in a canonical frame: every room spans across x
    from the corridor (at x1 if corridor_high, else x0) to the outer wall, and the rooms stack along y.

    Baths are standard modules (standards.json bathrooms.modules_mm), never treemap leftovers:
    - an attached bath sits at the outer wall (window for ventilation) in a row between bedrooms; two neighbouring
      bedrooms put their baths back to back in one row; a dressing room fills the row toward the corridor;
    - common baths and the powder room sit in one row at the corridor (their doors open from it), before the first
      bedroom, whose dressing room fills the row behind them.
    """
    if front:
        return _front_suites(seq, x0, x1, y0, y1, corridor_high, master, common)
    m = _modules()
    W = x1 - x0
    tiles: dict[str, Rect] = {}
    extra: dict[str, str] = {}

    def module(bath: dict[str, Any], owner: dict[str, Any] | None) -> list[float]:
        if owner is None:
            return m["powder"] if bath["occupancy"] == "toilet" else m["common"]
        return m["master"] if owner is master else m["attached"]

    flat: list[list[Any]] = []
    k = 0
    while k < len(seq):
        u = seq[k]
        nxt = seq[k + 1] if k + 1 < len(seq) else None
        if len(u) == 2 and nxt is not None and len(nxt) == 2:
            flat += [[u[0]], ["BATHS", u, nxt], [nxt[0]]]
            k += 2
            continue
        if len(u) == 2:  # bedrooms take the band's ends: corner rooms get two outer walls (light, cross-ventilation)
            flat += [["BATHS", u], [u[0]]] if 0 < k == len(seq) - 1 else [[u[0]], ["BATHS", u]]
        else:
            flat.append(list(u))
        k += 1
    if common:
        order = range(len(flat) - 1, -1, -1) if common_last else range(len(flat))  # beside the first or the last bedroom
        i = next((j for j in order if flat[j][0] != "BATHS" and flat[j][0]["occupancy"] == "sleeping"), None)
        if i is None:
            raise BriefError("no bedroom beside the common baths")
        flat.insert(i, ["COMMON", flat[i][0], *common])
    # small rooms share a slice
    slices: list[list[Any]] = []
    buf: list[dict[str, Any]] = []
    for unit in flat:
        if unit[0] in ("BATHS", "COMMON"):
            if buf:
                slices.append(buf)
                buf = []
            slices.append(unit)
        elif len(unit) == 1 and unit[0]["area"] * 1e6 / W < 1800:
            buf.append(unit[0])
            if sum(r["area"] for r in buf) * 1e6 / W >= 1800:
                slices.append(buf)
                buf = []
        else:
            slices.append(list(unit))
    if buf:
        if slices and slices[-1][0] not in ("BATHS", "COMMON") and sum(r["area"] for r in buf) * 1e6 / W < 1800:
            slices[-1] += buf
        else:
            slices.append(buf)

    def row_h(sl: list[Any]) -> float:
        if sl[0] == "BATHS":  # baths laid across: the row is one module deep
            return max(module(u[1], u[0])[1] for u in sl[1:])
        depth = max(module(b, None)[1] for b in sl[2:])  # common baths side by side, each a module wide
        depth = W if W - depth < 1200 else depth
        return sum(max(module(b, None)[0], depth / 1.8) for b in sl[2:])

    fixed = sum(row_h(sl) for sl in slices if sl[0] in ("BATHS", "COMMON"))
    plain = [sl for sl in slices if sl[0] not in ("BATHS", "COMMON")]
    total = sum(r["area"] for sl in plain for r in sl) or 1
    if y1 - y0 - fixed < 2700 * max(1, len(plain)) * 0.8:
        raise BriefError("too little length for the bedrooms beside the bath rows")
    outer = x0 if corridor_high else x1  # the outer wall

    def span(a: float, b: float, y: float, h: float) -> Rect:
        """Across-distance a..b measured from the outer wall."""
        return Rect(outer + a, y, outer + b, y + h) if corridor_high else Rect(outer - b, y, outer - a, y + h)

    y = y0
    for sl in slices:
        if sl[0] == "BATHS":
            h = row_h(sl)
            widths = [module(u[1], u[0])[0] for u in sl[1:]]
            if sum(widths) > W:
                if W / len(widths) < 1200:
                    raise BriefError("band too shallow for the baths")
                widths = [W / len(widths)] * len(widths)
            spare = W - sum(widths)
            if 0 < spare < 1500:  # too narrow for a dressing room (reviewed dressings are 1.9-2.2 m wide): the baths take it
                widths = [w + spare / len(widths) for w in widths]
                spare = 0
            a = 0.0
            for u, w in zip(sl[1:], widths):
                tiles[u[1]["name"]] = span(a, a + w, y, h)
                a += w
            if spare > 0:
                owners = sl[1:] if spare / len(sl[1:]) >= 1500 else sl[1:2]  # each dressing at least 1.5 m wide
                dw = spare / len(owners)
                for k2, u in enumerate(owners):
                    name = f"Dress {u[0]['name']}"
                    tiles[name] = span(a + k2 * dw, a + (k2 + 1) * dw, y, h)
                    extra[name] = "dress"
            y += h
            continue
        if sl[0] == "COMMON":
            owner, baths = sl[1], sl[2:]
            depth = max(module(b, None)[1] for b in baths)
            depth = W if W - depth < 1200 else depth
            for b in baths:
                w = max(module(b, None)[0], depth / 1.8)
                tiles[b["name"]] = span(W - depth, W, y, w)  # at the corridor
                y += w
            if depth < W:
                name = f"Dress {owner['name']}"
                h = sum(max(module(b, None)[0], depth / 1.8) for b in baths)
                tiles[name] = span(0, W - depth, y - h, h)
                extra[name] = "dress"
            continue
        h = (y1 - y0 - fixed) * sum(r["area"] for r in sl) / total
        sl = sorted(sl, key=lambda r: -r["area"])  # the largest room meets the corridor
        widths = [max(r["area"] * 1e6 / h, 1500) for r in sl[1:]]  # small rooms at least 1.5 m wide
        widths = [W - sum(widths)] + widths
        if widths[0] < 2400:
            raise BriefError("slice too narrow for its main room")
        a = W
        for r, w in zip(sl, widths):  # the first room of a slice meets the corridor
            tiles[r["name"]] = span(a - w, a, y, h)
            a -= w
        y += h
    return tiles, extra


def _suite_band(night: list[dict[str, Any]], band: Rect, reverse: bool, corridor_low: bool = True,
                variant: int = 0, along_y: bool = False) -> tuple[dict[str, Rect], dict[str, str]]:
    """The private band of a corridor plan: _suite_column turned so the rooms stack along the corridor (x) and span
    from it (low y if corridor_low) to the outer wall. The master suite is last (the far end of the corridor);
    `variant` rotates the order of the other suites, so the candidates differ (e.g. for Vastu zones)."""
    master = _master(night)
    units, common = _bath_units(night, master)
    units = [u for u in units if u[0] is not master] + [[r] for r in night if r["occupancy"] not in WET + ("sleeping",)]
    k = variant % len(units) if units else 0
    units = units[k:] + units[:k] + [u for u in _bath_units(night, master)[0] if u[0] is master]
    if reverse:
        units.reverse()
    if along_y:  # rooms stacked along y, spanning x from the corridor (low x if corridor_low) to the outer wall
        try:
            return _suite_column(units, band.x0, band.x1, band.y0, band.y1, not corridor_low, master, common,
                                 common_last=bool(variant % 2))
        except BriefError:
            return _suite_column(units, band.x0, band.x1, band.y0, band.y1, not corridor_low, master, common, front=True)
    try:
        col, extra = _suite_column(units, band.y0, band.y1, band.x0, band.x1, not corridor_low, master, common,
                                   common_last=bool(variant % 2))
    except BriefError:  # deep band, short corridor: baths in front of the bedrooms instead of between them
        col, extra = _suite_column(units, band.y0, band.y1, band.x0, band.x1, not corridor_low, master, common, front=True)
    return {n: Rect(t.y0, t.x0, t.y1, t.x1) for n, t in col.items()}, extra


def _front_suites(seq: list[list[dict[str, Any]]], x0: float, x1: float, y0: float, y1: float, corridor_high: bool,
                  master: dict[str, Any] | None, common: list[dict[str, Any]]) -> tuple[dict[str, Rect], dict[str, str]]:
    """Suites for a deep band along a short corridor (canonical frame as _suite_column). Each bedroom spans the
    band's length share at the outer wall; in front of it, at the corridor, one module deep, sit its attached bath
    and an entry / dressing lobby (the bedroom door), and in one suite the common baths with doors on the corridor.
    Neighbouring suites are mirrored so their attached baths sit back to back."""
    m = _modules()
    W, L = x1 - x0, y1 - y0
    outer = x0 if corridor_high else x1

    def span(a: float, b: float, y: float, h: float) -> Rect:
        return Rect(outer + a, y, outer + b, y + h) if corridor_high else Rect(outer - b, y, outer - a, y + h)

    beds = [u for u in seq if u[0]["occupancy"] == "sleeping"]
    host = next((u for u in beds if len(u) == 1), beds[0] if beds else None)  # common baths join a suite without its own
    if common and host is None:
        raise BriefError("no bedroom for the common baths")
    rows = []  # (unit, front items [(room, width, depth)], minimum width)
    for u in seq:
        items: list[tuple[Any, float, float]] = []
        if u[0]["occupancy"] == "sleeping":
            if len(u) == 2:
                w_, d_ = m["master"] if u[0] is master else m["attached"]
                items.append((u[1], w_, d_))
            for c in (common if u is host else []):
                w_, d_ = m["powder"] if c["occupancy"] == "toilet" else m["common"]
                items.append((c, max(w_, d_ / 1.8), d_))
            if items:
                items.insert(len(items) if len(u) == 1 else 1, ("DRESS", 1200.0, 0.0))  # entry lobby: a 900 door with its jambs
        rows.append((u, items, max(sum(w for _, w, _ in items), 2700 if u[0]["occupancy"] == "sleeping" else 1500)))
    db = {id(u): max((d for _, _, d in items), default=0.0) for u, items, _ in rows}
    if any(W - db[id(u)] < 3000 for u, items, _ in rows if items):
        raise BriefError("band too shallow for baths in front of the bedrooms")
    if sum(mw for _, _, mw in rows) > L:
        raise BriefError("corridor too short for the suites")
    area = [sum(r["area"] for r in u) + sum(c["area"] for c, _, _ in items if c != "DRESS" and c not in u) for u, items, _ in rows]
    widths = [L * a / sum(area) for a in area]
    for _ in range(len(rows)):  # raise rooms to their minimum; the others give up the difference in proportion
        short = [i for i, (_, _, mw) in enumerate(rows) if widths[i] < mw - 1e-6]
        if not short:
            break
        free = [i for i in range(len(rows)) if i not in short]
        need = sum(rows[i][2] - widths[i] for i in short)
        for i in short:
            widths[i] = rows[i][2]
        pool = sum(widths[i] for i in free) or 1
        for i in free:
            widths[i] -= need * widths[i] / pool
    tiles: dict[str, Rect] = {}
    extra: dict[str, str] = {}
    y = y0
    for k, ((u, items, _), w) in enumerate(zip(rows, widths)):
        d = db[id(u)]
        if not items:
            parts = sorted(u, key=lambda r: -r["area"])
            pw = [w] if len(parts) == 1 else [w * r["area"] / sum(r["area"] for r in parts) for r in parts]
            for r, h in zip(parts, pw):  # rooms without baths span the band
                tiles[r["name"]] = span(0, W, y, h)
                y += h
            continue
        tiles[u[0]["name"]] = span(0, W - d, y, w)
        lobby = w - sum(iw for c, iw, _ in items if c != "DRESS")
        order = items if k % 2 else list(reversed(items))  # mirrored suites: baths back to back
        yy = y
        for c, iw, idepth in order:
            iw = lobby if c == "DRESS" else iw
            if c == "DRESS":
                name = f"Dress {u[0]['name']}"
                tiles[name] = span(W - d, W, yy, iw)
                extra[name] = "dress"
            else:
                tiles[c["name"]] = span(W - d, W, yy, iw)  # at the corridor, the front row's depth
            yy += iw
        y += w
    return tiles, extra
