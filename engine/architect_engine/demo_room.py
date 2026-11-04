"""Phase 0 test room: floor slab + four walls as SketchUp box operations (millimetres)."""

LIMIT_MM = 100_000
FLOOR_MM = 100


def _mm(data, key, default):
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= LIMIT_MM:
        raise ValueError(f"{key} must be a number between 0 and {LIMIT_MM} mm")
    return float(value)


def _box(name, origin, size):
    return {"op": "box", "name": name, "origin": origin, "size": size}


def room_operations(data):
    w = _mm(data, "width_mm", 4000)
    d = _mm(data, "depth_mm", 5000)
    h = _mm(data, "height_mm", 3000)
    t = _mm(data, "wall_mm", 200)
    if w <= 2 * t or d <= 2 * t:
        raise ValueError("room must be wider and deeper than two wall thicknesses")
    return [
        _box("Floor", [0, 0, -FLOOR_MM], [w, d, FLOOR_MM]),
        _box("Wall South", [0, 0, 0], [w, t, h]),
        _box("Wall North", [0, d - t, 0], [w, t, h]),
        _box("Wall West", [0, t, 0], [t, d - 2 * t, h]),
        _box("Wall East", [w - t, t, 0], [t, d - 2 * t, h]),
    ]
