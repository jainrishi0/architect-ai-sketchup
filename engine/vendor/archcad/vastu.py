"""Vastu Shastra analysis (traditional guidance, advisory only).

The footprint is read as the Vastu Purusha Mandala's 3 x 3 grid: eight
directional zones and the centre (Brahmasthan). Plan +y is "plan north";
`north_deg` is the angle of true north measured clockwise from plan +y, so a
plot whose true north points to the plan's right has north_deg = 90.

Rules and their sources live in the "vastu" section of data/standards.json.
Every finding is labelled traditional guidance: it is not a code, structural
or scientific requirement.
"""
from __future__ import annotations

import math
from typing import Any

from archcad.building import Building, Rect
from archcad.design_check import _finding, master_bedroom, standards

CELLS = {(0, 1): "N", (1, 1): "NE", (1, 0): "E", (1, -1): "SE", (0, -1): "S", (-1, -1): "SW", (-1, 0): "W", (-1, 1): "NW", (0, 0): "C"}
FACE_OF = {"N": 0, "E": 90, "S": 180, "W": 270}


class Mandala:
    """Maps plan points to true (east, north) offsets from the footprint centre."""

    def __init__(self, footprint: Rect, north_deg: float = 0.0) -> None:
        t = math.radians(north_deg)
        self.north = (math.sin(t), math.cos(t))
        self.east = (math.cos(t), -math.sin(t))
        self.cx, self.cy = footprint.cx, footprint.cy
        corners = [(footprint.x0, footprint.y0), (footprint.x1, footprint.y0), (footprint.x0, footprint.y1), (footprint.x1, footprint.y1)]
        self.half_e = max(abs(self.en(x, y)[0]) for x, y in corners)
        self.half_n = max(abs(self.en(x, y)[1]) for x, y in corners)

    def en(self, x: float, y: float) -> tuple[float, float]:
        dx, dy = x - self.cx, y - self.cy
        return dx * self.east[0] + dy * self.east[1], dx * self.north[0] + dy * self.north[1]

    def plan(self, e: float, n: float) -> tuple[float, float]:
        return self.cx + e * self.east[0] + n * self.north[0], self.cy + e * self.east[1] + n * self.north[1]

    def zone(self, x: float, y: float) -> str:
        e, n = self.en(x, y)
        col = -1 if e < -self.half_e / 3 else 1 if e > self.half_e / 3 else 0
        row = -1 if n < -self.half_n / 3 else 1 if n > self.half_n / 3 else 0
        return CELLS[(col, row)]

    def pada(self, x: float, y: float) -> str:
        """Entrance pada: face letter and 1-8, numbered clockwise round the plot."""
        e, n = self.en(x, y)
        u, v = e / self.half_e, n / self.half_n
        if abs(u) >= abs(v):
            face, t = ("E", (1 - v) / 2) if u > 0 else ("W", (v + 1) / 2)
        else:
            face, t = ("N", (u + 1) / 2) if v > 0 else ("S", (1 - u) / 2)
        return f"{face}{min(8, int(t * 8) + 1)}"

    def true_face(self, plan_side: str, north_deg: float) -> str:
        """True compass face of a plan facade (N/E/S/W), snapped to the nearest cardinal."""
        ang = (FACE_OF[plan_side] - north_deg) % 360
        return min(FACE_OF, key=lambda f: min(abs(FACE_OF[f] - ang), 360 - abs(FACE_OF[f] - ang)))


def role(b: Building, room_name: str) -> str:
    occ = b.room(room_name).occupancy
    if occ == "sleeping" and room_name == master_bedroom(b):
        return "master_bedroom"
    return {"circulation": "", "stairs": "stair", "staircase": "stair", "puja": "pooja", "prayer": "pooja", "storage": "store"}.get(occ, occ)


def check_vastu(b: Building, north_deg: float = 0.0) -> list[dict[str, Any]]:
    v = standards()["vastu"]
    conf = v["confidence"]
    m = Mandala(b.footprint, north_deg)
    out: list[dict[str, Any]] = []

    def judge(rule: str, subject: str, zone: str, r: dict[str, list[str]], note: str = "") -> None:
        grade = "preferred" if zone in r["preferred"] else "avoid" if zone in r["avoid"] else "acceptable"
        out.append(_finding(rule, subject, f"{zone} ({grade})", "preferred " + "/".join(r["preferred"]), grade != "avoid", conf,
                            note or "traditional guidance, not a code requirement"))

    entrance = next((o for o in b.openings if o.kind == "door" and o.exterior), None)
    if entrance:
        x, y = entrance.rect.cx, entrance.rect.cy
        pada = m.pada(x, y)
        judge("vastu: main entrance direction", entrance.name, m.zone(x, y), v["rooms"]["entrance"],
              f"pada {pada} ({'commonly cited auspicious' if pada in v['entrance_padas']['auspicious'] else 'not in the common auspicious list'}; low confidence)")
    for room in b.rooms:
        rl = role(b, room.name)
        if rl in v["rooms"]:
            judge(f"vastu: {rl.replace('_', ' ')} zone", room.name, m.zone(room.rect.cx, room.rect.cy), v["rooms"][rl])
    centre = (b.footprint.cx, b.footprint.cy)
    blocked = [r.name for r in b.rooms if r.rect.x0 <= centre[0] <= r.rect.x1 and r.rect.y0 <= centre[1] <= r.rect.y1
               and role(b, r.name) in v["brahmasthan_keep_clear_of"]]
    out.append(_finding("vastu: Brahmasthan (centre) kept clear of wet rooms, kitchen and stairs", "plan centre",
                        ", ".join(blocked) or "clear", "clear", not blocked, conf))
    glazing = {f: 0.0 for f in "NESW"}
    for o in b.openings:
        if o.kind == "window" and o.exterior:
            glazing[m.true_face(o.side, north_deg)] += o.width * o.height / 1e6
    ne, sw = glazing["N"] + glazing["E"], glazing["S"] + glazing["W"]
    out.append(_finding("vastu: more glazing on north and east than on south and west", "windows",
                        f"N+E {ne:.2f} m2 / S+W {sw:.2f} m2", "N+E >= S+W", ne >= sw, conf))
    return out
