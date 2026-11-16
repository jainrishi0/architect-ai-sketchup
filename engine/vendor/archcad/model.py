"""Small source-neutral model; all linear dimensions are millimetres."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass(frozen=True, slots=True)
class Point2D:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Room:
    name: str
    origin: Point2D
    width_mm: float
    depth_mm: float
    level: str = "Level 01"
    occupancy: str | None = None

    @property
    def area_m2(self) -> float:
        return self.width_mm * self.depth_mm / 1_000_000


@dataclass(frozen=True, slots=True)
class Wall:
    name: str
    start: Point2D
    end: Point2D
    thickness_mm: float
    height_mm: float
    kind: str = "partition"


@dataclass(frozen=True, slots=True)
class Opening:
    name: str
    wall_name: str
    offset_mm: float
    width_mm: float
    height_mm: float
    sill_mm: float = 0
    kind: str = "door"


@dataclass(frozen=True, slots=True)
class Storey:
    name: str
    elevation_mm: float
    height_mm: float


@dataclass(slots=True)
class Project:
    name: str
    units: str = "mm"
    rooms: list[Room] = field(default_factory=list)
    walls: list[Wall] = field(default_factory=list)
    openings: list[Opening] = field(default_factory=list)
    storeys: list[Storey] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.name.strip():
            errors.append("Project name is required")
        if self.units != "mm":
            errors.append("Core model units must be millimetres")
        if len({room.name for room in self.rooms}) != len(self.rooms):
            errors.append("Room names must be unique")
        for room in self.rooms:
            if room.width_mm <= 0 or room.depth_mm <= 0:
                errors.append(f"Room {room.name!r} must have positive width and depth")
        wall_names = {wall.name for wall in self.walls}
        if len(wall_names) != len(self.walls):
            errors.append("Wall names must be unique")
        for wall in self.walls:
            if wall.start == wall.end:
                errors.append(f"Wall {wall.name!r} has zero length")
            if wall.thickness_mm <= 0 or wall.height_mm <= 0:
                errors.append(f"Wall {wall.name!r} must have positive thickness and height")
        for opening in self.openings:
            if opening.wall_name not in wall_names:
                errors.append(f"Opening {opening.name!r} references unknown wall {opening.wall_name!r}")
            if opening.width_mm <= 0 or opening.height_mm <= 0:
                errors.append(f"Opening {opening.name!r} must have positive width and height")
        return errors


def validate_project(project: Project) -> None:
    errors = project.validate()
    if errors:
        raise ValueError("Invalid project:\n- " + "\n- ".join(errors))


def room_names(rooms: Iterable[Room]) -> tuple[str, ...]:
    return tuple(room.name for room in rooms)
