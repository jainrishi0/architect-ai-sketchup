"""Validated single-storey building model derived from a benchmark spec.

Rooms are clear internal rectangles. Walls are not listed separately: they are
the footprint minus the rooms, so plans, sections, elevations and the
isometric all read the same geometry and cannot disagree. Openings sit on a
room side and are resolved to a rectangle through the wall they cut.
All dimensions are millimetres; origin is the south-west external corner.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Any, Mapping

SIDES = ("N", "S", "E", "W")
KINDS = ("door", "window", "opening")


class BuildingError(ValueError):
    """The spec does not describe a buildable, unambiguous layout."""


@dataclass(frozen=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def w(self) -> float:
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    def overlaps(self, other: "Rect") -> bool:
        """True when the interiors intersect (touching edges do not count)."""
        return self.x0 < other.x1 and other.x0 < self.x1 and self.y0 < other.y1 and other.y0 < self.y1

    def contains(self, other: "Rect") -> bool:
        return self.x0 <= other.x0 and self.y0 <= other.y0 and other.x1 <= self.x1 and other.y1 <= self.y1


@dataclass(frozen=True)
class Room:
    name: str
    rect: Rect
    occupancy: str

    @property
    def area_m2(self) -> float:
        return self.rect.w * self.rect.h / 1_000_000


@dataclass(frozen=True)
class Opening:
    name: str
    room: str
    side: str
    kind: str
    rect: Rect          # footprint of the opening through the wall thickness
    width: float
    height: float
    sill: float
    hinge: str          # "start" or "end" along the side (doors only)
    exterior: bool
    swing: str = "in"   # "in": the leaf opens into its room; "out": away from it (exits, accessible WCs)

    @property
    def head(self) -> float:
        return self.sill + self.height

    def along(self) -> tuple[float, float]:
        """Start/end coordinate along the wall (x for N/S sides, y for E/W)."""
        return (self.rect.x0, self.rect.x1) if self.side in ("N", "S") else (self.rect.y0, self.rect.y1)


@dataclass(frozen=True)
class Building:
    name: str
    footprint: Rect
    exterior_wall: float
    partition: float
    storey_height: float
    slab: float
    ceiling: float
    rooms: tuple[Room, ...]
    openings: tuple[Opening, ...]
    elevation: float = 0.0  # storey floor level above ground, mm
    building_type: str = "residential"  # site.building_type: residential, office, restaurant, hotel
    fixture_counts: tuple = ()  # programme.fixtures as ((room, ((kind, n), ...)), ...): code counts for public toilets
    # a stilt or podium floor carries the frame of the floor above: its column points and beams come straight down
    columns_above: tuple = ()  # ((x, y), ...)
    storey_name: str = ""  # "Ground Floor", "Floor 01", "Typical Floor" ...
    beams_above: tuple = ()  # (((x, y), (x, y)), ...)
    bay_mm: tuple = (2500.0, 5000.0)  # a car bay, width and length (the city's size where it asks a bigger one)
    loads_above: tuple = ()  # every column of the floor above, including those picked up by beams here

    @property
    def interior(self) -> Rect:
        t = self.exterior_wall
        f = self.footprint
        return Rect(f.x0 + t, f.y0 + t, f.x1 - t, f.y1 - t)

    def room(self, name: str) -> Room:
        return next(r for r in self.rooms if r.name == name)

    def wall_intervals(self, axis: str, at: float, lo: float, hi: float) -> list[tuple[float, float]]:
        """Solid wall along a cut line, as (start, end) intervals.

        axis "x": the cut runs north-south at x == at, returning y intervals.
        axis "y": the cut runs east-west at y == at, returning x intervals.
        """
        spans = [(lo, hi)]
        for room in self.rooms:
            r = room.rect
            if axis == "x" and r.x0 < at < r.x1:
                spans = _subtract(spans, r.y0, r.y1)
            elif axis == "y" and r.y0 < at < r.y1:
                spans = _subtract(spans, r.x0, r.x1)
        return [s for s in spans if s[1] - s[0] > 1e-6]

    def openings_cut(self, axis: str, at: float) -> list[Opening]:
        """Openings whose wall rectangle the cut line passes through."""
        out = []
        for o in self.openings:
            r = o.rect
            if axis == "x" and r.x0 < at < r.x1 and o.side in ("N", "S"):
                out.append(o)
            elif axis == "y" and r.y0 < at < r.y1 and o.side in ("E", "W"):
                out.append(o)
        return out

    def exterior_openings(self, facade: str) -> list[Opening]:
        """Openings in the exterior wall facing N, S, E or W."""
        return [o for o in self.openings if o.exterior and o.side == facade]

    def wall_rects(self) -> list[Rect]:
        """The wall region (footprint minus rooms) as non-overlapping rectangles.

        Built in horizontal bands between room edges, then merged where a band's
        piece continues the piece above it. Used where walls must be discrete
        elements (IFC); the drawings read the region directly.
        """
        f = self.footprint
        ys = sorted({f.y0, f.y1} | {v for r in self.rooms for v in (r.rect.y0, r.rect.y1)})
        open_rects: dict[tuple[float, float], Rect] = {}
        done: list[Rect] = []
        for ya, yb in zip(ys, ys[1:]):
            mid = (ya + yb) / 2
            pieces = self.wall_intervals("y", mid, f.x0, f.x1)
            nxt: dict[tuple[float, float], Rect] = {}
            for a, c in pieces:
                prev = open_rects.pop((a, c), None)
                nxt[(a, c)] = Rect(a, prev.y0 if prev else ya, c, yb)
            done.extend(open_rects.values())
            open_rects = nxt
        done.extend(open_rects.values())
        return sorted(done, key=lambda r: (r.y0, r.x0))

    def host_wall(self, opening: Opening) -> Rect:
        """The wall rectangle an opening cuts (the one it overlaps most)."""
        def overlap(r: Rect) -> float:
            q = opening.rect
            return max(0.0, min(r.x1, q.x1) - max(r.x0, q.x0)) * max(0.0, min(r.y1, q.y1) - max(r.y0, q.y0))
        best = max(self.wall_rects(), key=overlap)
        if overlap(best) <= 0:
            raise BuildingError(f"Opening {opening.name} is not inside any wall")
        return best


def _subtract(spans: list[tuple[float, float]], a: float, b: float) -> list[tuple[float, float]]:
    out = []
    for s, e in spans:
        if b <= s or a >= e:
            out.append((s, e))
            continue
        if a > s:
            out.append((s, a))
        if b < e:
            out.append((b, e))
    return out


def _num(value: Any, label: str, *, positive: bool = False) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise BuildingError(f"{label} must be a number") from exc
    if not math.isfinite(number) or number < 0 or (positive and number == 0):
        raise BuildingError(f"{label} must be finite, non-negative{' and positive' if positive else ''}")
    return number


def _faces_court(room: Room, side: str, rooms: list[Room], partition: float) -> bool:
    """The wall on this side looks onto an open-to-sky court (a light well): a window may open onto it."""
    r = room.rect
    face = {"N": r.y1, "S": r.y0, "E": r.x1, "W": r.x0}[side]
    for o in rooms:
        if o.occupancy != "court":
            continue
        q = o.rect
        o_face = {"N": q.y0, "S": q.y1, "E": q.x0, "W": q.x1}[side]
        along = (min(r.x1, q.x1) - max(r.x0, q.x0)) if side in ("N", "S") else (min(r.y1, q.y1) - max(r.y0, q.y0))
        if abs(abs(o_face - face) - partition) < 1 and along > 0:
            return True
    return False


def _wall_behind(interior: Rect, room: Room, side: str, partition: float, ext: float) -> tuple[float, bool]:
    """Thickness of the wall on a room side and whether it is exterior."""
    r = room.rect
    face = {"N": r.y1, "S": r.y0, "E": r.x1, "W": r.x0}[side]
    edge = {"N": interior.y1, "S": interior.y0, "E": interior.x1, "W": interior.x0}[side]
    if math.isclose(face, edge):
        return ext, True
    return partition, False


def load_building(spec: Mapping[str, Any]) -> Building:
    project = spec.get("project", {})
    fp = spec.get("footprint", {})
    storey = (spec.get("storeys") or [{}])[0]
    width = _num(fp.get("width_mm"), "footprint width", positive=True)
    depth = _num(fp.get("depth_mm"), "footprint depth", positive=True)
    ext = _num(fp.get("exterior_wall_mm", 200), "exterior wall thickness", positive=True)
    part = _num(fp.get("partition_mm", 100), "partition thickness", positive=True)
    height = _num(storey.get("height_mm", 3000), "storey height", positive=True)
    slab = _num(storey.get("slab_mm", 150), "slab thickness", positive=True)
    ceiling = _num(storey.get("ceiling_mm", min(2750.0, height - slab)), "ceiling height", positive=True)
    if ceiling > height - slab:
        raise BuildingError("Ceiling height must sit below the slab soffit")
    footprint = Rect(0, 0, width, depth)
    interior = Rect(ext, ext, width - ext, depth - ext)

    rooms: list[Room] = []
    for i, item in enumerate(spec.get("rooms", [])):
        name = str(item.get("name", "")).strip()
        if not name:
            raise BuildingError(f"Room {i + 1} needs a name")
        if any(r.name == name for r in rooms):
            raise BuildingError(f"Duplicate room name: {name}")
        x = _num(item.get("x_mm"), f"{name} x")
        y = _num(item.get("y_mm"), f"{name} y")
        w = _num(item.get("width_mm"), f"{name} width", positive=True)
        d = _num(item.get("depth_mm"), f"{name} depth", positive=True)
        rect = Rect(x, y, x + w, y + d)
        if not interior.contains(rect):
            raise BuildingError(f"Room {name} lies outside the building footprint's interior")
        for other in rooms:
            if rect.overlaps(other.rect):
                raise BuildingError(f"Rooms {name} and {other.name} overlap")
            o = other.rect
            # Side-by-side rooms need at least a partition between them.
            gaps = []
            if rect.y0 < o.y1 and o.y0 < rect.y1:
                gaps += [rect.x0 - o.x1, o.x0 - rect.x1]
            if rect.x0 < o.x1 and o.x0 < rect.x1:
                gaps += [rect.y0 - o.y1, o.y0 - rect.y1]
            for gap in gaps:
                if 0 <= gap < part - 1e-6:
                    raise BuildingError(f"Rooms {name} and {other.name} are {gap:.0f} mm apart; a partition needs {part:.0f} mm")
        rooms.append(Room(name, rect, str(item.get("occupancy", "")).lower()))
    if not rooms:
        raise BuildingError("The spec has no rooms")

    openings: list[Opening] = []
    for item in spec.get("openings", []):
        name = str(item.get("name", "")).strip() or f"OP{len(openings) + 1:02d}"
        if any(o.name == name for o in openings):
            raise BuildingError(f"Duplicate opening name: {name}")
        room = next((r for r in rooms if r.name == item.get("room")), None)
        if room is None:
            raise BuildingError(f"Opening {name} references unknown room {item.get('room')!r}")
        side = str(item.get("side", "")).upper()
        kind = str(item.get("kind", "")).lower()
        if side not in SIDES or kind not in KINDS:
            raise BuildingError(f"Opening {name} needs side in {SIDES} and kind in {KINDS}")
        offset = _num(item.get("offset_mm"), f"{name} offset")
        width_o = _num(item.get("width_mm"), f"{name} width", positive=True)
        height_o = _num(item.get("height_mm", 2100), f"{name} height", positive=True)
        sill = _num(item.get("sill_mm", 0), f"{name} sill")
        if sill + height_o > ceiling:
            raise BuildingError(f"Opening {name} head ({sill + height_o:.0f}) is above the ceiling ({ceiling:.0f})")
        thickness, exterior = _wall_behind(interior, room, side, part, ext)
        if kind == "window" and not exterior and not _faces_court(room, side, rooms, part):
            raise BuildingError(f"Window {name} is on an interior partition")
        r = room.rect
        if side in ("N", "S"):
            a, b = r.x0 + offset, r.x0 + offset + width_o
            if b > r.x1 + 1e-6:
                raise BuildingError(f"Opening {name} runs past the end of {room.name}'s {side} side")
            y = r.y1 if side == "N" else r.y0 - thickness
            rect = Rect(a, y, b, y + thickness)
        else:
            a, b = r.y0 + offset, r.y0 + offset + width_o
            if b > r.y1 + 1e-6:
                raise BuildingError(f"Opening {name} runs past the end of {room.name}'s {side} side")
            x = r.x1 if side == "E" else r.x0 - thickness
            rect = Rect(x, a, x + thickness, b)
        for other in rooms:
            if other.name != room.name and rect.overlaps(other.rect):
                raise BuildingError(f"Opening {name} cuts into {other.name}")
        if not exterior and not any(o.name != room.name and _across(rect, side, o.rect) for o in rooms):
            raise BuildingError(f"Opening {name} does not lead into another room")
        hinge = str(item.get("hinge", "start")).lower()
        if hinge not in ("start", "end"):
            raise BuildingError(f"Opening {name} hinge must be start or end")
        swing = str(item.get("swing", "in")).lower()
        if swing not in ("in", "out"):
            raise BuildingError(f"Opening {name} swing must be in or out")
        openings.append(Opening(name, room.name, side, kind, rect, width_o, height_o, sill, hinge, exterior, swing))
    for i, a in enumerate(openings):
        for b in openings[i + 1:]:
            if a.rect.overlaps(b.rect):
                raise BuildingError(f"Openings {a.name} and {b.name} overlap")

    return _wet_doors_out(Building(
        name=str(project.get("name", "Untitled")), footprint=footprint, exterior_wall=ext, partition=part,
        storey_height=height, slab=slab, ceiling=ceiling, rooms=tuple(rooms), openings=tuple(openings),
        elevation=float(storey.get("elevation_mm", 0)),
        building_type=str((spec.get("site") or {}).get("building_type", "residential")),
        fixture_counts=tuple(sorted((str(n), tuple(sorted((str(k), int(v)) for k, v in c.items())))
                                    for n, c in ((spec.get("programme") or {}).get("fixtures") or {}).items())),
        storey_name=str(storey.get("name", "")),
        bay_mm=tuple(float(v) for v in spec.get("parking_bay_mm") or (2500.0, 5000.0)),
        columns_above=tuple((float(x), float(y)) for x, y in (spec.get("structure_above") or {}).get("columns", [])),
        loads_above=tuple((float(x), float(y)) for x, y in (spec.get("structure_above") or {}).get("loads", [])),
        beams_above=tuple(((float(a[0]), float(a[1])), (float(c[0]), float(c[1])))
                          for a, c in (spec.get("structure_above") or {}).get("beams", [])),
    ))


def _wet_doors_out(b: "Building") -> "Building":
    """A bath or toilet too small for any layout that keeps its WC, basin and shower clear of an inward-opening door
    (or a store or utility shallower than its door's leaf plus a step) gets its door hung to open outward (the usual answer for a compact toilet, and what lets someone who falls
    against the door be reached). Its fixtures are then laid out again without that swing."""
    from archcad.interiors import bathroom, door_swings, _overlap  # interiors imports this module

    flip: set[str] = set()
    for room in b.rooms:  # a store or utility too shallow for its door's leaf to open inside it: the door opens out
        if room.occupancy in ("store", "utility", "pooja"):
            for o in b.openings:
                if o.kind == "door" and not o.exterior and _opens_into(o, room, b) and min(room.rect.w, room.rect.h) < o.width + 600:
                    flip.add(o.name)
    for room in b.rooms:
        if room.occupancy not in ("bathroom", "toilet"):
            continue
        solid = [f.rect for f in bathroom(b, room) if f.kind in ("wc", "basin", "shower")]
        if not any(_overlap(q, sw) > 0 for q in solid for sw in door_swings(b, room)):
            continue
        for o in b.openings:  # the doors that open into this room
            if o.kind == "door" and not o.exterior and _opens_into(o, room, b):
                flip.add(o.name)
    if not flip:
        return b
    ops = tuple(replace(o, swing="out" if o.swing == "in" else "in") if o.name in flip else o for o in b.openings)
    return replace(b, openings=ops)


def _opens_into(o: "Opening", room: "Room", b: "Building") -> bool:
    """Whether door `o` swings into `room`: its own room when it opens in, the room across the wall when it opens out."""
    if o.room == room.name:
        return o.swing == "in"
    q, r = o.rect, room.rect
    touches = q.x0 <= r.x1 and r.x0 <= q.x1 and q.y0 <= r.y1 and r.y0 <= q.y1
    return touches and o.swing == "out"


def _across(wall: Rect, side: str, room: Rect) -> bool:
    """The far face of an interior opening is a side of `room`."""
    if side == "N":
        return math.isclose(room.y0, wall.y1) and room.x0 <= wall.x0 and wall.x1 <= room.x1
    if side == "S":
        return math.isclose(room.y1, wall.y0) and room.x0 <= wall.x0 and wall.x1 <= room.x1
    if side == "E":
        return math.isclose(room.x0, wall.x1) and room.y0 <= wall.y0 and wall.y1 <= room.y1
    return math.isclose(room.x1, wall.x0) and room.y0 <= wall.y0 and wall.y1 <= room.y1
