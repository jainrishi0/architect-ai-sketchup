"""Input validation shared by all engine endpoints (trust boundary: every request body)."""

LIMIT_MM = 100_000


def mm(data, key, default=None):
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= LIMIT_MM:
        raise ValueError(f"{key} must be a number between 0 and {LIMIT_MM} mm")
    return float(value)


def choice(data, key, options):
    value = data.get(key)
    if value not in options:
        raise ValueError(f"{key} must be one of: {', '.join(sorted(options))}")
    return value


def room(data):
    """Resolved room dimensions from a request's "room" object."""
    r = data.get("room")
    if not isinstance(r, dict):
        raise ValueError("room must be an object with width_mm, depth_mm, height_mm, wall_mm")
    w, d, h, t = (mm(r, k) for k in ("width_mm", "depth_mm", "height_mm", "wall_mm"))
    if w <= 2 * t or d <= 2 * t:
        raise ValueError("room must be wider and deeper than two wall thicknesses")
    return w, d, h, t


def box(name, origin, size, category, material=None):
    op = {"op": "box", "name": name, "origin": origin, "size": size, "category": category}
    if material:
        op["material"] = material
    return op
