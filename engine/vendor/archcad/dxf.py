"""Independent structural checks for the project's ASCII DXF R12 exports.

This is a conservative parser for the entity subset emitted by archcad. It is
not an AutoCAD reopen or a general-purpose DXF implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path


class DXFError(ValueError):
    """DXF text is malformed or outside the supported R12 entity subset."""


@dataclass(frozen=True, slots=True)
class DXFReport:
    path: str
    version: str
    units_code: int
    entity_count: int
    entity_types: dict[str, int]
    layers: tuple[str, ...]
    entity_anchor_bounds_mm: tuple[float, float, float, float] | None
    sha256: str
    validation_level: str = "independent-structural-parse"


def validate_dxf(path: str | Path) -> DXFReport:
    """Parse a generated ASCII DXF and check structure, units, layers and geometry."""
    import hashlib

    source = Path(path).resolve(strict=True)
    if not source.is_file() or source.suffix.casefold() != ".dxf":
        raise DXFError("Expected an existing .dxf file")
    raw = source.read_bytes()
    try:
        lines = raw.decode("ascii").splitlines()
    except UnicodeDecodeError as exc:
        raise DXFError("Supported DXF exports must be ASCII") from exc
    if len(lines) < 4 or len(lines) % 2:
        raise DXFError("DXF must contain complete group-code/value pairs")
    pairs: list[tuple[int, str]] = []
    for index in range(0, len(lines), 2):
        try:
            code = int(lines[index].strip())
        except ValueError as exc:
            raise DXFError(f"Invalid group code on line {index + 1}") from exc
        pairs.append((code, lines[index + 1].strip()))

    values = [value for _, value in pairs]
    if pairs[0] != (0, "SECTION") or pairs[-1] != (0, "EOF"):
        raise DXFError("DXF must start with SECTION and end with EOF")
    sections: dict[str, list[tuple[int, str]]] = {}
    current: str | None = None
    index = 0
    while index < len(pairs):
        code, value = pairs[index]
        if code == 0 and value == "SECTION":
            if current is not None or index + 1 >= len(pairs) or pairs[index + 1][0] != 2:
                raise DXFError("Malformed or nested SECTION")
            current = pairs[index + 1][1]
            if current in sections:
                raise DXFError(f"Duplicate SECTION {current}")
            sections[current] = []
            index += 2
            continue
        if code == 0 and value == "ENDSEC":
            if current is None:
                raise DXFError("ENDSEC without an open SECTION")
            current = None
            index += 1
            continue
        if code == 0 and value == "EOF":
            if current is not None or index != len(pairs) - 1:
                raise DXFError("EOF inside a SECTION or trailing data after EOF")
            index += 1
            continue
        if current is None:
            raise DXFError("Data appears outside a SECTION")
        sections[current].append((code, value))
        index += 1
    if current is not None or not {"HEADER", "TABLES", "ENTITIES"}.issubset(sections):
        raise DXFError("Required DXF sections are missing or unclosed")

    header = sections["HEADER"]
    version = _header_value(header, "$ACADVER", 1)
    if version != "AC1009":
        raise DXFError(f"Expected DXF R12 (AC1009), got {version!r}")
    try:
        units = int(_header_value(header, "$INSUNITS", 70))
    except (TypeError, ValueError) as exc:
        raise DXFError("$INSUNITS must be an integer") from exc
    if units != 4:
        raise DXFError(f"Expected millimetre units ($INSUNITS=4), got {units}")

    layers = _layer_names(sections["TABLES"])
    entity_types: dict[str, int] = {}
    bounds: list[float] = []
    entities = sections["ENTITIES"]
    # block definitions (furniture and fixtures): an INSERT must name one of them
    blocks_sec = sections.get("BLOCKS", [])
    block_names: set[str] = set()
    in_block = False
    for c, v in blocks_sec:
        if (c, v) == (0, "BLOCK"):
            in_block = True
        elif in_block and c == 2:
            block_names.add(v)
            in_block = False
    cursor = 0
    while cursor < len(entities):
        code, kind = entities[cursor]
        if code != 0 or kind not in {"LINE", "CIRCLE", "ARC", "TEXT", "INSERT", "SOLID"}:
            raise DXFError(f"Unsupported or malformed entity at ENTITIES pair {cursor}")
        cursor += 1
        fields: dict[int, list[str]] = {}
        while cursor < len(entities) and entities[cursor][0] != 0:
            group, value = entities[cursor]
            fields.setdefault(group, []).append(value)
            cursor += 1
        layer_values = fields.get(8, [])
        if len(layer_values) != 1 or layer_values[0] not in layers:
            raise DXFError(f"{kind} must reference exactly one declared layer")
        required = {"LINE": (10, 20, 11, 21), "CIRCLE": (10, 20, 40), "ARC": (10, 20, 40, 50, 51), "TEXT": (10, 20, 40, 1),
                    "INSERT": (10, 20, 2), "SOLID": (10, 20, 11, 21, 12, 22, 13, 23)}[kind]
        if any(group not in fields or len(fields[group]) != 1 for group in required):
            raise DXFError(f"{kind} is missing required coordinate/text groups")
        if kind == "INSERT" and fields[2][0] not in block_names:
            raise DXFError(f"INSERT names an undefined block {fields[2][0]!r}")
        try:
            nums = [float(fields[group][0]) for group in required if group not in (1, 2)]
        except ValueError as exc:
            raise DXFError(f"{kind} contains a nonnumeric coordinate") from exc
        if any(not math.isfinite(number) for number in nums):
            raise DXFError(f"{kind} contains a non-finite coordinate")
        if kind == "LINE":
            x1, y1, x2, y2 = nums
            if math.isclose(x1, x2) and math.isclose(y1, y2):
                raise DXFError("Zero-length LINE is not valid generated geometry")
            bounds.extend((x1, y1, x2, y2))
        elif kind in ("CIRCLE", "ARC"):
            x, y, radius = nums[:3]
            if radius <= 0:
                raise DXFError(f"{kind} radius must be positive")
            if kind == "ARC" and math.isclose(nums[3] % 360, nums[4] % 360):
                raise DXFError("ARC start and end angles must differ")
            bounds.extend((x-radius, y-radius, x+radius, y+radius))
        elif kind in ("INSERT", "SOLID"):
            bounds.extend(nums)
        else:
            x, y, height = nums
            if height <= 0:
                raise DXFError("TEXT height must be positive")
            bounds.extend((x, y))
        entity_types[kind] = entity_types.get(kind, 0) + 1
    if not entity_types:
        raise DXFError("ENTITIES section is empty")
    # Bounds are represented conservatively from entity anchors/endpoints.
    bbox = (min(bounds[::2]), min(bounds[1::2]), max(bounds[::2]), max(bounds[1::2]))
    return DXFReport(str(source), version, units, sum(entity_types.values()),
                     entity_types, tuple(sorted(layers)), bbox,
                     hashlib.sha256(raw).hexdigest())


def _header_value(pairs: list[tuple[int, str]], variable: str, value_code: int) -> str:
    for index, (code, value) in enumerate(pairs):
        if code == 9 and value == variable:
            if index + 1 < len(pairs) and pairs[index + 1][0] == value_code:
                return pairs[index + 1][1]
            raise DXFError(f"{variable} has no group code {value_code}")
    raise DXFError(f"Missing required header variable {variable}")


def _layer_names(pairs: list[tuple[int, str]]) -> set[str]:
    layers: set[str] = set()
    inside_layer_table = False
    for code, value in pairs:
        if code == 0 and value == "TABLE":
            inside_layer_table = False
        elif code == 2 and value == "LAYER":
            inside_layer_table = True
        elif code == 0 and value == "ENDTAB":
            inside_layer_table = False
        elif inside_layer_table and code == 0 and value == "LAYER":
            continue
        elif inside_layer_table and code == 2:
            layers.add(value)
    if "0" not in layers:
        raise DXFError("Required layer 0 is missing")
    return layers
