"""Dimension-driven editing of a plan spec through the constraint solver.

The plan's topology is read from the spec and frozen as constraints:
  * room edges on the interior face of an exterior wall stay there;
  * rooms separated by a partition keep exactly that partition gap;
  * room edges that line up (stacked bath and WC, a row of rooms) stay aligned.
An edit such as ``Living.width_mm=5400`` adds one more constraint, and the
minimum-norm solve moves only what the topology forces to move. The result is
re-validated as a whole building (openings included) before it is accepted.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Any

from archcad.building import BuildingError, load_building
from archcad.constraints import Sketch

EDITABLE = ("width_mm", "depth_mm", "x_mm", "y_mm")
MIN_ROOM_MM = 900.0


class EditError(ValueError):
    """The requested edit conflicts with the plan or produces an invalid building."""


def parse_edit(text: str) -> tuple[str, str, float, str]:
    """'Room.width_mm=5400' or 'Room.width_mm=5400@E'. The anchor names the side
    that stays put, like dragging one dimension handle in CAD: width defaults to
    W (west edge fixed, east edge moves), depth to S."""
    m = re.fullmatch(r"\s*(.+?)\.(width_mm|depth_mm|x_mm|y_mm)\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:@\s*([NSEW]))?\s*", text)
    if not m:
        raise EditError(f"Edit must look like 'Room Name.width_mm=5400[@E]' (one of {EDITABLE}); got {text!r}")
    field = m.group(2)
    anchor = (m.group(4) or ("W" if field == "width_mm" else "S")).upper()
    if (field == "width_mm" and anchor not in "EW") or (field == "depth_mm" and anchor not in "NS"):
        raise EditError(f"{text!r}: width anchors are E/W, depth anchors are N/S")
    return m.group(1), field, float(m.group(3)), anchor


def apply_edits(spec: dict[str, Any], edits: list[str]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Returns (new_spec, report). The input spec is never modified."""
    building = load_building(spec)  # the starting plan must itself be valid
    part, interior = building.partition, building.interior
    names = [r.name for r in building.rooms]
    s = Sketch()
    v: dict[str, tuple[int, int, int, int]] = {}
    for room in building.rooms:
        r = room.rect
        v[room.name] = (s.var(f"{room.name}.x0", r.x0), s.var(f"{room.name}.y0", r.y0),
                        s.var(f"{room.name}.x1", r.x1), s.var(f"{room.name}.y1", r.y1))

    # exterior faces stay put
    for room in building.rooms:
        r, (x0, y0, x1, y1) = room.rect, v[room.name]
        for value, edge, var in ((r.x0, interior.x0, x0), (r.y0, interior.y0, y0), (r.x1, interior.x1, x1), (r.y1, interior.y1, y1)):
            if math.isclose(value, edge):
                s.fix(var, edge, f"{room.name} on exterior wall")
    # partition gaps between side-by-side rooms
    for i, a in enumerate(building.rooms):
        for b in building.rooms[i + 1:]:
            ra, rb = a.rect, b.rect
            va, vb = v[a.name], v[b.name]
            if ra.y0 < rb.y1 and rb.y0 < ra.y1:
                if math.isclose(rb.x0 - ra.x1, part):
                    s.equal(va[2], vb[0], part, f"partition {a.name}|{b.name}")
                elif math.isclose(ra.x0 - rb.x1, part):
                    s.equal(vb[2], va[0], part, f"partition {b.name}|{a.name}")
            if ra.x0 < rb.x1 and rb.x0 < ra.x1:
                if math.isclose(rb.y0 - ra.y1, part):
                    s.equal(va[3], vb[1], part, f"partition {a.name}/{b.name}")
                elif math.isclose(ra.y0 - rb.y1, part):
                    s.equal(vb[3], va[1], part, f"partition {b.name}/{a.name}")
    # aligned edges stay aligned (same axis, same coordinate)
    for axis in (0, 1):
        edges: dict[float, list[int]] = {}
        for room in building.rooms:
            r = room.rect
            for coord, var in ((r.x0, v[room.name][0]), (r.x1, v[room.name][2])) if axis == 0 else ((r.y0, v[room.name][1]), (r.y1, v[room.name][3])):
                edges.setdefault(round(coord, 3), []).append(var)
        for group in edges.values():
            for other in group[1:]:
                s.equal(group[0], other, 0.0, f"aligned {s.names[group[0]]}={s.names[other]}")

    applied = []
    for text in edits:
        room, field, value, anchor = parse_edit(text)
        if room not in v:
            raise EditError(f"Unknown room {room!r}; rooms are {', '.join(names)}")
        x0, y0, x1, y1 = v[room]
        if field == "width_mm":
            if value < MIN_ROOM_MM:
                raise EditError(f"{room} width {value:.0f} is below the {MIN_ROOM_MM:.0f} mm minimum")
            keep = x0 if anchor == "W" else x1
            s.fix(keep, s.value(keep), f"anchor {room} {anchor}")
            s.equal(x0, x1, value, f"edit {text}")
        elif field == "depth_mm":
            if value < MIN_ROOM_MM:
                raise EditError(f"{room} depth {value:.0f} is below the {MIN_ROOM_MM:.0f} mm minimum")
            keep = y0 if anchor == "S" else y1
            s.fix(keep, s.value(keep), f"anchor {room} {anchor}")
            s.equal(y0, y1, value, f"edit {text}")
        elif field == "x_mm":
            s.fix(x0, value, f"edit {text}")
        else:
            s.fix(y0, value, f"edit {text}")
        applied.append(text)

    result = s.solve(tol=1e-3)
    if not result.converged:
        raise EditError("Edit conflicts with the plan's fixed walls or partitions: " + "; ".join(result.conflicts[:6]))

    new = copy.deepcopy(spec)
    changed = {}
    for item in new["rooms"]:
        x0, y0, x1, y1 = (round(s.value(i)) for i in v[item["name"]])
        before = (item["x_mm"], item["y_mm"], item["width_mm"], item["depth_mm"])
        after = (x0, y0, x1 - x0, y1 - y0)
        if any(not math.isclose(a, b) for a, b in zip(before, after)):
            changed[item["name"]] = {"from": before, "to": after}
        if after[2] < MIN_ROOM_MM or after[3] < MIN_ROOM_MM:
            raise EditError(f"Edit would shrink {item['name']} to {after[2]:.0f} x {after[3]:.0f} mm (minimum {MIN_ROOM_MM:.0f})")
        item["x_mm"], item["y_mm"], item["width_mm"], item["depth_mm"] = after
    # Openings keep their offset when they still fit; otherwise they slide back
    # inside their side, keeping a 100 mm jamb at the far end.
    sizes = {r["name"]: (r["width_mm"], r["depth_mm"]) for r in new["rooms"]}
    moved = {}
    for op in new.get("openings", []):
        w, d = sizes.get(op.get("room"), (0, 0))
        side_len = w if str(op.get("side", "")).upper() in ("N", "S") else d
        if op["width_mm"] > side_len - 100:
            raise EditError(f"Opening {op.get('name')} ({op['width_mm']:.0f} wide) no longer fits {op['room']}'s {op['side']} side ({side_len:.0f})")
        limit = side_len - op["width_mm"] - 100
        if op["offset_mm"] > limit:
            moved[op.get("name")] = {"offset_from": op["offset_mm"], "offset_to": limit}
            op["offset_mm"] = limit
    try:
        load_building(new)
    except BuildingError as exc:
        raise EditError(f"Edit solves geometrically but breaks the building: {exc}") from exc
    report = {
        "edits": applied, "changed_rooms": changed, "moved_openings": moved,
        "solver": {"iterations": result.iterations, "max_residual_mm": result.max_residual,
                   "degrees_of_freedom": result.dof, "redundant_constraints": result.redundant},
    }
    return new, report
