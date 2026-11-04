"""Architecture: parametric room shell (floor slab + four walls), millimetres."""

from .validate import box, room

FLOOR_MM = 100
DEFAULTS = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}


def room_operations(data):
    w, d, h, t = room({"room": {**DEFAULTS, **data}})
    ops = [
        box("Floor", [0, 0, -FLOOR_MM], [w, d, FLOOR_MM], "Floor"),
        box("Wall South", [0, 0, 0], [w, t, h], "Wall"),
        box("Wall North", [0, d - t, 0], [w, t, h], "Wall"),
        box("Wall West", [0, t, 0], [t, d - 2 * t, h], "Wall"),
        box("Wall East", [w - t, t, 0], [t, d - 2 * t, h], "Wall"),
    ]
    return {"operations": ops, "room": {"width_mm": w, "depth_mm": d, "height_mm": h, "wall_mm": t}}
