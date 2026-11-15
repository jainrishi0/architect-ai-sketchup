"""A single-floor plan of rectangular rooms on wall centrelines: geometry, walls, the engine's build input and the
generic planning checks. Shared by hand-made plans (tools/premium_3bhk.py) and the layout solver (layout_solver.py).

    rooms:     id -> (name, engine type, zone, x0, y0, x1, y1)        mm, x east, y north, origin at the south-west corner
    doors:     (id, room a or "OUT", room b, x, y, width)             on the shared wall; the leaf swings into room b
    passages:  (room a, room b, x0, y0, x1, y1)                       open ways (no wall, no leaf) along a shared wall
    windows:   (room, x, y, width, sill, head)                        centre on an outer wall
    columns:   (x, y); shafts: (room, x0, y0, x1, y1); furniture: (block, x0, y0, x1, y1, rot)
"""

import math
from collections import deque

EXT, INT, ACOUSTIC = 230, 150, 300
NBC_MIN = {"bedroom": (7.5, 2100), "living": (9.5, 2400), "kitchen": (5.0, 1800), "dining": (7.5, 2100),
           "study": (7.5, 2100), "bathroom": (1.1, 900), "theatre": (9.5, 2400)}  # m2, clear width mm (NBC 2016 Part 3)
HABITABLE = ("bedroom", "living", "dining", "study", "kitchen")
PUBLIC_HEAVY = ("living", "dining", "kitchen")
# plan-quality numbers from the owner's CAD automation project (src/archcad): design_check.py check_zoning for the
# proportion caps and the kitchen width, data/standards.json "bathrooms" for the bath ratios. Office practice, not code.
PROPORTION_MAX = {"living": 1.75, "dining": 1.75, "bedroom": 1.75, "study": 1.8, "kitchen": 2.0}  # long / short side
BATH_ASPECT, BATH_LINEAR = 1.8, (1500, 2.2)  # a linear bath (fixtures in a row) >= 1500 wide may run to 2.2
KITCHEN_WORK_WIDTH = 2100  # a single-wall working kitchen (7 ft); NBC_MIN keeps the code's 1800
# ADVISORY: checks every plan reports (pass False when it misses one) but that fail no gate: Plan.failing() leaves them
# out. Each is office practice the planner's search does not yet guarantee on every brief (measured 2026-11-14 on the
# 1 / 2 / 3 / 3 G+1 / 4 BHK briefs): its soft costs and its choice among drawn plans steer towards them, no more.
# Move a name out of this set once the planner draws no plan that misses it.
ADVISORY = frozenset({
    "toilet doors: none in sight of the front door or the middle of the living or dining room",
    "master bedroom is the largest bedroom",
    "living room no smaller than the master bedroom",
    "room proportions: living, dining, bedroom <= 1.75, study <= 1.8, kitchen <= 2.0 (long / short side)",
    "bath proportions <= 1.8 (<= 2.2 for a linear bath >= 1500 mm wide)",
    "wet rooms cluster: bath clusters <= ceil(baths / 2) + 1",
    # the planner's own search already refuses a plan without one ("no common toilet", planner._cost); the old
    # layout_solver (the fallback) draws its 2 BHK with two en-suite baths and none on the passage
    "a common toilet opens from the circulation (2+ bedrooms), not only through a bedroom",
})


SIDES = ("S", "N", "W", "E")  # outer walls: y = 0, y = D, x = 0, x = W
BAY_GLASS = (450, 2400)  # sill, head of a bay's glazing


def _corner(two):
    """A corner name from two side letters in any order: "N" / "S" first ("ES" -> "SE")."""
    ns = next(c for c in two if c in "NS")
    return ns + next(c for c in two if c in "EW")


class Plan:
    """balconies: (room, side, a, b, depth)          clear depth beyond the outer wall's face, a..b along the wall
    bays:      (room, side, a, b, depth, shape)    the outer wall between a and b pushed out by depth: "angled" (45 deg
                                                  sides) or "curved" (an arc, built as facets as SketchUp draws arcs)"""

    def __init__(self, name, W, D, rooms, doors, passages, windows, columns=(), shafts=(), furniture=(), blocks=None,
                 acoustic=(), ceiling=3000, balconies=(), bays=(), chamfers=(), screens=(), extras=None):
        self.name, self.W, self.D, self.ceiling = name, W, D, ceiling
        self.rooms, self.doors, self.passages, self.windows = dict(rooms), list(doors), list(passages), list(windows)
        self.columns, self.shafts, self.furniture = list(columns), list(shafts), list(furniture)
        self.blocks, self.acoustic = dict(blocks or {}), set(acoustic)
        self.balconies, self.bays = [tuple(b) for b in balconies], [tuple(b) for b in bays]
        self.chamfers = [tuple(c) for c in chamfers]  # (room, corner "SW" | "SE" | "NW" | "NE", size): an outer corner cut at 45 deg
        self.screens = [(a, b, dict(s)) for a, b, s in screens]  # AI7-M3: (room a, room b, partition spec) filling their passage
        from .plan_features import blank
        self.extras = blank(extras)  # the floor-plan tools' columns, beams, door and window styles, flues (plan_features.py)

    # ---- saving and loading (a drafted plan is edited later: plan_edit.py) ----------------------------------------------
    def to_dict(self):
        return {"name": self.name, "W": self.W, "D": self.D, "ceiling": self.ceiling,
                "rooms": {k: list(v) for k, v in self.rooms.items()}, "doors": [list(d) for d in self.doors],
                "passages": [list(p) for p in self.passages], "windows": [list(w) for w in self.windows],
                "columns": [list(c) for c in self.columns], "shafts": [list(s) for s in self.shafts],
                "furniture": [list(f) for f in self.furniture], "blocks": self.blocks, "acoustic": sorted(self.acoustic),
                "balconies": [list(b) for b in self.balconies], "bays": [list(b) for b in self.bays],
                "chamfers": [list(c) for c in self.chamfers], "screens": [[a, b, dict(s)] for a, b, s in self.screens],
                "extras": {**self.extras, "dstyle": {k: list(v) for k, v in self.extras["dstyle"].items()}}}

    @classmethod
    def from_dict(cls, d):
        t = lambda xs: [tuple(x) for x in xs or []]  # noqa: E731
        return cls(d["name"], d["W"], d["D"], {k: tuple(v) for k, v in d["rooms"].items()}, t(d["doors"]), t(d["passages"]),
                   t(d["windows"]), t(d.get("columns")), t(d.get("shafts")), t(d.get("furniture")), d.get("blocks"),
                   d.get("acoustic", ()), d.get("ceiling", 3000), t(d.get("balconies")), t(d.get("bays")), t(d.get("chamfers")), d.get("screens") or (), d.get("extras"))

    def copy(self):
        return Plan.from_dict(self.to_dict())

    # ---- orientation: the whole plan turned anticlockwise by 90, 180 or 270 degrees (x east, y north) -----------------
    def transformed(self, turn):
        """A copy turned anticlockwise by `turn` degrees about the plan, back on the origin: the solver's south (prime)
        facade then faces east (90), north (180) or west (270). Doors, windows, furniture, bays and balconies turn with it."""
        turn %= 360
        if turn == 0:
            return self.copy()
        W, D = self.W, self.D
        f = {90: lambda x, y: (D - y, x), 180: lambda x, y: (W - x, D - y), 270: lambda x, y: (y, W - x)}[turn]

        def rect(x0, y0, x1, y1):
            (a, b), (c, d) = f(x0, y0), f(x1, y1)
            return min(a, c), min(b, d), max(a, c), max(b, d)
        side = {90: {"S": "E", "E": "N", "N": "W", "W": "S"}, 180: {"S": "N", "N": "S", "E": "W", "W": "E"},
                270: {"S": "W", "W": "N", "N": "E", "E": "S"}}[turn]

        def along(s, a, b):  # a..b along side s, in the turned plan's coordinates along its new side
            pts = [self._side_point(s, a), self._side_point(s, b)]
            q = [f(*p) for p in pts]
            k = 0 if side[s] in ("S", "N") else 1
            return min(q[0][k], q[1][k]), max(q[0][k], q[1][k])
        p = self.copy()
        p.W, p.D = (D, W) if turn in (90, 270) else (W, D)
        p.rooms = {r: v[:3] + tuple(int(c) for c in rect(*v[3:7])) for r, v in self.rooms.items()}
        p.doors = [(i, a, b, *f(x, y), w) for i, a, b, x, y, w in self.doors]
        p.passages = [(a, b, *rect(x0, y0, x1, y1)) for a, b, x0, y0, x1, y1 in self.passages]
        p.windows = [(r, *f(x, y), w, s, h) for r, x, y, w, s, h in self.windows]
        p.columns = [f(x, y) for x, y in self.columns]
        p.shafts = [(r, *rect(x0, y0, x1, y1)) for r, x0, y0, x1, y1 in self.shafts]
        p.furniture = [(b, *rect(x0, y0, x1, y1), (rot + turn) % 360) for b, x0, y0, x1, y1, rot in self.furniture]
        p.balconies = [(r, side[s], *along(s, a, b), dp) for r, s, a, b, dp in self.balconies]
        p.bays = [(r, side[s], *along(s, a, b), dp, sh) for r, s, a, b, dp, sh in self.bays]
        p.chamfers = [(r, _corner(side[c[0]] + side[c[1]]), n) for r, c, n in self.chamfers]
        from .plan_features import transform_extras
        p.extras = transform_extras(self.extras, f, rect, side)
        return p

    def mirrored(self):
        """A copy mirrored east-west (the bedroom wing on the other side): x -> W - x."""
        W = self.W
        p = self.copy()
        side = {"W": "E", "E": "W", "S": "S", "N": "N"}
        p.rooms = {r: v[:3] + (W - v[5], v[4], W - v[3], v[6]) for r, v in self.rooms.items()}
        p.doors = [(i, a, b, W - x, y, w) for i, a, b, x, y, w in self.doors]
        p.passages = [(a, b, min(W - x0, W - x1), y0, max(W - x0, W - x1), y1) for a, b, x0, y0, x1, y1 in self.passages]
        p.windows = [(r, W - x, y, w, s, h) for r, x, y, w, s, h in self.windows]
        p.columns = [(W - x, y) for x, y in self.columns]
        p.shafts = [(r, W - x1, y0, W - x0, y1) for r, x0, y0, x1, y1 in self.shafts]
        p.furniture = [(b, W - x1, y0, W - x0, y1, (360 - rot) % 360) for b, x0, y0, x1, y1, rot in self.furniture]
        flip = lambda s, a, b: (a, b) if s in ("W", "E") else (W - b, W - a)  # noqa: E731
        p.balconies = [(r, side[s], *flip(s, a, b), d) for r, s, a, b, d in self.balconies]
        p.bays = [(r, side[s], *flip(s, a, b), d, sh) for r, s, a, b, d, sh in self.bays]
        p.chamfers = [(r, c[0] + side[c[1]], n) for r, c, n in self.chamfers]
        from .plan_features import transform_extras
        p.extras = transform_extras(self.extras, lambda x, y: (W - x, y), lambda x0, y0, x1, y1: (W - x1, y0, W - x0, y1), side)
        return p

    def chamfer_points(self, ch):
        """(corner point, point along the horizontal wall, point along the vertical wall) of a corner cut."""
        r, c, n = ch
        cx, cy = (0 if c[1] == "W" else self.W), (0 if c[0] == "S" else self.D)
        dx, dy = (1 if c[1] == "W" else -1), (1 if c[0] == "S" else -1)
        return (cx, cy), (cx + dx * n, cy), (cx, cy + dy * n)

    # ---- bays and balconies: outlines beyond the outer walls ------------------------------------------------------------
    def _side_point(self, side, u, v=0):
        """A point `u` along outer wall `side` and `v` outward from its centreline."""
        return {"S": (u, -v), "N": (u, self.D + v), "W": (-v, u), "E": (self.W + v, u)}[side]

    @staticmethod
    def bay_profile(a, b, depth, shape):
        """(u, v) points of a bay's wall centreline from a to b: v outward from the wall line."""
        if shape == "curved":  # a circular arc through a, the apex (depth out) and b, in facets of about 700 mm (glazed)
            c = (b - a) / 2
            r = (c * c + depth * depth) / (2 * depth)
            half = math.asin(min(1.0, c / r))
            n = max(3, round(2 * half * r / 700))
            return [((a + b) / 2 + r * math.sin(t), depth - r + r * math.cos(t))
                    for t in (-half + 2 * half * i / n for i in range(n + 1))]
        d = min(depth, (b - a) / 2 - 300)  # angled: 45 degree cheeks, a flat front at least 600 wide
        return [(a, 0), (a + d, d), (b - d, d), (b, 0)]

    def is_open(self, w):
        """True for an unglazed opening (plan_features): it lets light and air through but is not glazing."""
        return any((q[0], q[1]) == (w[1], w[2]) and q[2] == "open" for q in self.extras["wstyle"])

    def glazed(self):
        return [w for w in self.windows if not self.is_open(w)]

    def _on_side(self, win, side):
        return {"S": win[2] == 0, "N": win[2] == self.D, "W": win[1] == 0, "E": win[1] == self.W}[side]

    def bay_points(self, bay):
        r, side, a, b, depth, shape = bay
        return [self._side_point(side, u, v) for u, v in self.bay_profile(a, b, depth, shape)]

    def bay_area(self, bay):
        pts = self.bay_profile(*bay[2:6])
        return abs(sum(u0 * v1 - u1 * v0 for (u0, v0), (u1, v1) in zip(pts, pts[1:]))) / 2 / 1e6  # closed by the wall line

    def bay_glass(self, bay):
        """(start, end) glazing on each bay facet long enough for one (150 mm frames at the ends)."""
        import math
        pts = self.bay_points(bay)
        out = []
        for p, q in zip(pts, pts[1:]):
            L = math.dist(p, q)
            if L >= 600:
                k = 150 / L
                out.append(((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k), (q[0] - (q[0] - p[0]) * k, q[1] - (q[1] - p[1]) * k)))
        return out

    def balcony_outline(self, bal):
        """The balcony's floor outline (from the outer wall's face out) and its railing, as world points."""
        r, side, a, b, depth = bal
        f = EXT / 2
        poly = [self._side_point(side, u, v) for u, v in ((a, f), (b, f), (b, f + depth), (a, f + depth))]
        rail = [self._side_point(side, u, v) for u, v in ((a, f), (a, f + depth - 25), (b, f + depth - 25), (b, f))]
        return poly, rail

    # ---- geometry ------------------------------------------------------------------------------------------------
    def rect(self, r):
        return self.rooms[r][3:7]

    def inner_box(self, r):
        """Clear interior: the centreline rectangle less half of each bounding wall (the thicker leaf wins)."""
        x0, y0, x1, y1 = self.rect(r)

        def half(edge_outer, line, horiz):
            t = EXT if edge_outer else INT
            for o in self.acoustic:  # an acoustic room's wall is thick on both of its faces
                ox0, oy0, ox1, oy1 = self.rect(o)
                if (horiz and line in (oy0, oy1) and ox0 < x1 and x0 < ox1) or (not horiz and line in (ox0, ox1) and oy0 < y1 and y0 < oy1):
                    t = max(t, ACOUSTIC)
            return t / 2
        return (x0 + half(x0 == 0, x0, False), y0 + half(y0 == 0, y0, True),
                x1 - half(x1 == self.W, x1, False), y1 - half(y1 == self.D, y1, True))

    def interior(self, r):
        bx0, by0, bx1, by1 = self.inner_box(r)
        return bx1 - bx0, by1 - by0

    def area(self, r):
        w, d = self.interior(r)
        return w * d / 1e6 + sum(self.bay_area(b) for b in self.bays if b[0] == r) - sum(n * n / 2e6 for rr, c, n in self.chamfers if rr == r)

    def door_horiz(self, x, y):
        return any(y in (self.rect(r)[1], self.rect(r)[3]) and self.rect(r)[0] < x < self.rect(r)[2] for r in self.rooms)

    # ---- walls ---------------------------------------------------------------------------------------------------
    def walls(self):
        """Every room edge as a wall on its centreline, merged per line, minus the open passages; the acoustic rooms'
        edges again at 300 mm (the build unions overlapping walls). Returns segments (x0, y0, x1, y1, thickness)."""
        W, D = self.W, self.D
        lines = {}
        for r in self.rooms:
            x0, y0, x1, y1 = self.rect(r)
            for key, a, b in ((("h", y0), x0, x1), (("h", y1), x0, x1), (("v", x0), y0, y1), (("v", x1), y0, y1)):
                lines.setdefault(key, []).append((a, b))

        def cut(o, c, a, b):
            pieces = [(a, b)]
            for p in self.passages:
                if not ((o == "h" and p[3] == p[5] == c) or (o == "v" and p[2] == p[4] == c)):
                    continue
                ca, cb = (p[2], p[4]) if o == "h" else (p[3], p[5])
                nxt = []
                for pa, pb in pieces:
                    if cb <= pa or ca >= pb:
                        nxt.append((pa, pb))
                        continue
                    if ca > pa:
                        nxt.append((pa, ca))
                    if cb < pb:
                        nxt.append((cb, pb))
                pieces = nxt
            return [(pa, pb) for pa, pb in pieces if pb - pa >= 1]

        segs = []
        for (o, c), spans in lines.items():
            spans.sort()
            merged = [list(spans[0])]
            for a, b in spans[1:]:
                if a <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            outer = (o == "h" and c in (0, D)) or (o == "v" and c in (0, W))
            for a, b in merged:
                for pa, pb in cut(o, c, a, b):
                    t = EXT if outer else INT
                    segs.append((pa, c, pb, c, t) if o == "h" else (c, pa, c, pb, t))
        for r in self.acoustic:
            x0, y0, x1, y1 = self.rect(r)
            for o, c, a, b in (("h", y0, x0, x1), ("h", y1, x0, x1), ("v", x0, y0, y1), ("v", x1, y0, y1)):
                if (o == "h" and c in (0, D)) or (o == "v" and c in (0, W)):
                    continue
                for pa, pb in cut(o, c, a, b):
                    segs.append((pa, c, pb, c, ACOUSTIC) if o == "h" else (c, pa, c, pb, ACOUSTIC))
        for bay in self.bays:  # the outer wall between a and b gives way to the bay's facets
            r, side, a, b, *_ = bay
            hz, c = side in ("S", "N"), {"S": 0, "N": D, "W": 0, "E": W}[side]
            out = []
            for s in segs:
                x0, y0, x1, y1, t = s
                on = (hz and y0 == y1 == c) or (not hz and x0 == x1 == c)
                lo, hi = (min(x0, x1), max(x0, x1)) if hz else (min(y0, y1), max(y0, y1))
                if not on or hi <= a or lo >= b:
                    out.append(s)
                    continue
                for pa, pb in ((lo, a), (b, hi)):
                    if pb - pa >= 1:
                        out.append((pa, c, pb, c, t) if hz else (c, pa, c, pb, t))
            pts = self.bay_points(bay)
            segs = out + [(p[0], p[1], q[0], q[1], EXT) for p, q in zip(pts, pts[1:])]
        for ch in self.chamfers:  # the two outer walls stop short of the corner; a 45 deg wall joins them
            (cx, cy), a, b = self.chamfer_points(ch)
            out = []
            for s_ in segs:
                x0, y0, x1, y1, t = s_
                if y0 == y1 == cy and min(x0, x1) < max(cx, a[0]) and max(x0, x1) > min(cx, a[0]):
                    lo, hi = min(x0, x1), max(x0, x1)
                    keep = (max(lo, max(cx, a[0])), hi) if cx < a[0] else (lo, min(hi, min(cx, a[0])))
                    if keep[1] - keep[0] >= 1:
                        out.append((keep[0], cy, keep[1], cy, t))
                elif x0 == x1 == cx and min(y0, y1) < max(cy, b[1]) and max(y0, y1) > min(cy, b[1]):
                    lo, hi = min(y0, y1), max(y0, y1)
                    keep = (max(lo, max(cy, b[1])), hi) if cy < b[1] else (lo, min(hi, min(cy, b[1])))
                    if keep[1] - keep[0] >= 1:
                        out.append((cx, keep[0], cx, keep[1], t))
                else:
                    out.append(s_)
            segs = out + [(a[0], a[1], b[0], b[1], EXT)]
        return segs

    # ---- the Coohom-schema plan (metres) and the engine build input -------------------------------------------------
    def coohom_plan(self):
        m = lambda v: round(v / 1000, 4)  # noqa: E731
        pt = lambda x, y: {"x": m(x), "y": m(y)}  # noqa: E731
        plan = {"name": self.name, "height": self.ceiling / 1000, "walls": [], "holes": [], "rooms": [], "pillars": [], "flues": [], "beams": []}
        for x0, y0, x1, y1, t in self.walls():
            plan["walls"].append({"start": pt(x0, y0), "end": pt(x1, y1), "type": "LINE", "thickness": m(t)})
        for did, a, b, x, y, w in self.doors:
            s, e = ((x - w / 2, y), (x + w / 2, y)) if self.door_horiz(x, y) else ((x, y - w / 2), (x, y + w / 2))
            st = self.extras["dstyle"].get(did)
            if st and st[1] in ("W", "S"):
                s, e = e, s  # a sliding leaf parks on the west / south side: the opening is read the other way round
            bx, by = (self.rect(b)[0] + self.rect(b)[2]) / 2, (self.rect(b)[1] + self.rect(b)[3]) / 2
            d = (e[0] - s[0], e[1] - s[1])
            left = (-d[1], d[0])
            side = "LEFT" if left[0] * (bx - x) + left[1] * (by - y) > 0 else "RIGHT"
            plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": side, "height": 2.1 if w < 1400 else 2.4,
                                  "groundClearance": 0, "type": "SLIDE_DOOR" if st and st[0] == "sliding" else "DOUBLE_DOOR" if w >= 1200 else "DOOR",
                                  **({"style": st[0]} if st else {})})
        for r, x, y, w, sill, head in self.windows:
            s, e = ((x - w / 2, y), (x + w / 2, y)) if y in (0, self.D) else ((x, y - w / 2), (x, y + w / 2))
            ws = next((q[2] for q in self.extras["wstyle"] if (q[0], q[1]) == (x, y)), None)
            plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": "LEFT", "height": m(head - sill),
                                  "groundClearance": m(sill), "type": "FRENCH_WINDOW" if sill <= 300 else "WINDOW",
                                  **({"style": ws} if ws else {})})
        for bay in self.bays:
            sill, head = BAY_GLASS
            for s, e in self.bay_glass(bay):
                plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": "LEFT", "height": m(head - sill),
                                      "groundClearance": m(sill), "type": "WINDOW"})
            # mitred corners: the facets' flat-ended rectangles leave wedges at each bend, this outline fills them
            from shapely.geometry import LineString
            r_, side, a, b, *_ = bay
            prof = self.bay_profile(*bay[2:6])
            line = [self._side_point(side, a - 300)] + [self._side_point(side, u, v) for u, v in prof] + [self._side_point(side, b + 300)]
            poly = LineString(line).buffer(EXT / 2, cap_style="flat", join_style="mitre", mitre_limit=3)
            plan["pillars"].append({"polygon": [pt(x, y) for x, y in list(poly.exterior.coords)[:-1]]})
        for ch in self.chamfers:  # mitred joints at both ends of the corner cut
            from shapely.geometry import LineString
            (cx, cy), a, b = self.chamfer_points(ch)
            ux, uy = (a[0] - cx) / max(abs(a[0] - cx), 1), (b[1] - cy) / max(abs(b[1] - cy), 1)
            line = [(a[0] + ux * 300, cy), a, b, (cx, b[1] + uy * 300)]
            poly = LineString(line).buffer(EXT / 2, cap_style="flat", join_style="mitre", mitre_limit=3)
            plan["pillars"].append({"polygon": [pt(x, y) for x, y in list(poly.exterior.coords)[:-1]]})
        for x, y in self.columns:
            if any((x, y) == self.chamfer_points(ch)[0] for ch in self.chamfers):
                continue  # no column in a corner that is cut away
            plan["pillars"].append({"polygon": [pt(x - 225, y - 225), pt(x + 225, y - 225), pt(x + 225, y + 225), pt(x - 225, y + 225)]})
        from .plan_features import FLUE_WALL as FW
        rect4 = lambda a, b, c, d: {"polygon": [pt(a, b), pt(c, b), pt(c, d), pt(a, d)]}  # noqa: E731
        for x0, y0, x1, y1 in self.extras["posts"]:  # a column of the floor-plan tool: wall hatch, like the engine's own
            plan["pillars"].append(rect4(x0, y0, x1, y1))
        for x0, y0, x1, y1 in self.extras["flues"]:  # a shaft: four brick walls round a clear void (the void stays open)
            plan["pillars"] += [rect4(x0 - FW, y0 - FW, x1 + FW, y0), rect4(x0 - FW, y1, x1 + FW, y1 + FW),
                                rect4(x0 - FW, y0, x0, y1), rect4(x1, y0, x1 + FW, y1)]
            plan["flues"].append({"polygon": [pt(x0, y0), pt(x1, y0), pt(x1, y1), pt(x0, y1)]})
        for x0, y0, x1, y1, bw, bd in self.extras["beams"]:
            plan["beams"].append({"start": pt(x0, y0), "end": pt(x1, y1), "width": m(bw), "depth": m(bd)})
        from .coohom_plan import ROOM_TYPE_IDS
        for rid, (name, kind, zone, x0, y0, x1, y1) in self.rooms.items():
            plan["rooms"].append({"name": f"{rid} {kind}", "roomTypeId": ROOM_TYPE_IDS.get(kind, 17), "position": pt((x0 + x1) / 2, (y0 + y1) / 2)})
        passages = []
        segs = self.walls() if self.passages else []
        for a, b, x0, y0, x1, y1 in self.passages:
            sc = self.screen(a, b)
            fr = [x0, y0, x1, y1] in self.extras["pframes"]  # a doorway with a door frame and no leaf
            if True:  # AI7-M3 / M5 (CI-014): every opening stops at a cross wall's face (not its centreline), so it no longer
                # notches the cross wall and a partition's frame meets plaster; an end where the wall simply carries on (no
                # cross wall) stays where it is, or the rooms would leak together
                h = y0 == y1

                def half(px, py):  # half the thickness of a wall running across the passage line through (px, py), or 0
                    ts = [t for wx0, wy0, wx1, wy1, t in segs
                          if (wx0 == wx1 == px and min(wy0, wy1) <= py <= max(wy0, wy1) if h else
                              wy0 == wy1 == py and min(wx0, wx1) <= px <= max(wx0, wx1))]
                    return max(ts, default=0) / 2
                e0, e1 = half(x0, y0), half(x1, y1)
                x0, y0, x1, y1 = (x0 + e0, y0, x1 - e1, y1) if h else (x0, y0 + e0, x1, y1 - e1)
            passages.append({"plan": 0, "start": pt(x0, y0), "end": pt(x1, y1), "thickness": m(INT), **({"screen": sc} if sc else {}),
                             **({"frame": True} if fr else {})})
        return plan, passages

    def build_input(self):
        plans, passages, dump, profile = build_floors([self], ["Apartment"])
        return plans[0], passages, dump, profile


    # ---- generic planning checks -------------------------------------------------------------------------------------
    def graph(self):
        g = {r: set() for r in self.rooms}
        for did, a, b, *_ in self.doors:
            if a != "OUT":
                g[a].add(b)
                g[b].add(a)
        for a, b, *_ in self.passages:
            sc = self.screen(a, b)
            if sc and not sc.get("door"):
                continue  # a fixed partition is no way through
            g[a].add(b)
            g[b].add(a)
        return g

    def screen(self, a, b):
        """The partition spec filling the passage between rooms a and b (AI7-M3), or None."""
        return next((s for x, y, s in self.screens if {x, y} == {a, b}), None)

    def depths(self, entry):
        g, depth, q = self.graph(), {entry: 1}, deque([entry])
        while q:
            u = q.popleft()
            for v in g[u]:
                if v not in depth:
                    depth[v] = depth[u] + 1
                    q.append(v)
        return depth

    def entry_view(self, entry):
        """The private openings straight ahead of the front door: the strip the door's width looks along, through the
        open ways it meets, until a solid wall. Returns the doors into private rooms and the open ways into a lobby or
        corridor (a hall that is not the entry) that lie in that strip."""
        d = next((d for d in self.doors if d[1] == "OUT" and d[2] == entry), None)
        if not d:
            return []
        _, _, room, x, y, w = d
        hz = self.door_horiz(x, y)
        c = x if hz else y
        lo, hi = c - w / 2 - 300, c + w / 2 + 300  # the door's width and a little either side
        sgn = (-1 if y == self.D else 1) if hz else (-1 if x == self.W else 1)
        hits, seen = [], set()
        while room and room not in seen:
            seen.add(room)
            x0, y0, x1, y1 = self.rect(room)
            far = (y0 if sgn < 0 else y1) if hz else (x0 if sgn < 0 else x1)
            nxt = None
            for did, a, b, dx, dy, dw in self.doors:  # doors on the far wall, in the strip
                if a == "OUT" or room not in (a, b) or self.door_horiz(dx, dy) != hz:
                    continue
                c, at = (dx, dy) if hz else (dy, dx)
                o = b if a == room else a
                if at == far and c + dw / 2 > lo and c - dw / 2 < hi and (self.rooms[o][2] == "private" or self.kind(o) == "bedroom"):
                    hits.append(did)
            for a, b, px0, py0, px1, py1 in self.passages:  # open ways on the far wall continue the view
                if room not in (a, b) or (py0 == py1) != hz:
                    continue
                s0, s1, at = (px0, px1, py0) if hz else (py0, py1, px0)
                o = b if a == room else a
                if at == far and s1 > lo and s0 < hi:
                    if self.kind(o) in ("hall", "landing") and o != entry and self.rooms[o][2] != "public":  # a public hall continues the view
                        hits.append(f"{room}-{o}")
                    else:
                        nxt = o
            room = nxt
        return hits

    def door_depths(self, entry):
        """{room: fewest doors passed from the entry}: open ways cost nothing, doors one (0-1 breadth-first)."""
        step = {}
        for did, a, b, *_ in self.doors:
            if a != "OUT":
                step[(a, b)] = step[(b, a)] = 1
        for a, b, *_ in self.passages:
            sc = self.screen(a, b)
            if sc and not sc.get("door"):
                continue
            w = 1 if sc and sc.get("door") != "open" else 0  # a partition with a door is a door; an open walkway through a screen is still an open way
            step[(a, b)] = step[(b, a)] = min(w, step.get((a, b), 1))
        g, depth, q = self.graph(), {entry: 0}, deque([entry])
        while q:
            u = q.popleft()
            for v in g[u]:
                d = depth[u] + step.get((u, v), 1)
                if d < depth.get(v, 1 << 30):
                    depth[v] = d
                    q.appendleft(v) if step.get((u, v), 1) == 0 else q.append(v)
        return depth

    def reach(self, start, goal, forbidden):
        g, seen, q = self.graph(), {start}, deque([start])
        while q:
            u = q.popleft()
            if u == goal:
                return True
            for v in g[u] - seen - set(forbidden):
                seen.add(v)
                q.append(v)
        return False

    def kind(self, r):
        return self.rooms[r][1]

    def checks(self, entry):
        """Planning checks every plan must pass: [(name, ok, detail)]. `entry`: the room the front door opens into."""
        res = []

        def check(name, ok, detail=""):
            res.append((name, bool(ok), detail))
        R, W, D = self.rooms, self.W, self.D
        for r, (name, kind, *_rest) in R.items():
            if kind in NBC_MIN:
                amin, wmin = NBC_MIN[kind]
                w, d = self.interior(r)
                check(f"size {name}", w * d / 1e6 >= amin and min(w, d) >= wmin, f"{w:.0f} x {d:.0f} = {w * d / 1e6:.1f} m2")
        overlap = [f"{a}/{b}" for i, a in enumerate(R) for b in list(R)[i + 1:]
                   if self.rect(a)[0] < self.rect(b)[2] and self.rect(b)[0] < self.rect(a)[2] and self.rect(a)[1] < self.rect(b)[3] and self.rect(b)[1] < self.rect(a)[3]]
        check("rooms do not overlap", not overlap, f"{overlap}")
        narrow = [f"{name}: {min(self.interior(r)):.0f}" for r, (name, kind, *_rest) in R.items()
                  if kind in ("hall", "landing") and min(self.interior(r)) < 1000]
        check("corridors and halls: clear width >= 1000 mm", not narrow, f"{narrow}")
        cover = sum((x1 - x0) * (y1 - y0) for *_, x0, y0, x1, y1 in R.values())
        check("rooms tile the footprint (no left-over space)", abs(cover - W * D) < 1e3, f"{cover / 1e6:.1f} of {W * D / 1e6:.1f} m2")
        # doors: widths, nibs, 600 mm clear, swings
        tight, blocked = [], []
        for did, a, b, x, y, w in self.doors:
            need = 1000 if a == "OUT" and b == entry else 750 if self.kind(b) == "bathroom" else 800
            if w < need:
                tight.append(f"{did} width {w} < {need}")
            hz = self.door_horiz(x, y)
            for r in (a, b):
                if r == "OUT":
                    continue
                bx0, by0, bx1, by1 = self.inner_box(r)
                lo, hi = (bx0, bx1) if hz else (by0, by1)
                c = x if hz else y
                if c - w / 2 - 100 < lo or c + w / 2 + 100 > hi:
                    tight.append(f"{did} nib in {r}")
            zone = (x - w / 2, y - 600, x + w / 2, y + 600) if hz else (x - 600, y - w / 2, x + 600, y + w / 2)
            blocked += [f"{did}: {f[0]}" for f in self.furniture if f[1] < zone[2] and zone[0] < f[3] and f[2] < zone[3] and zone[1] < f[4]]
        for a, b, x0, y0, x1, y1 in self.passages:
            zone = (x0, y0 - 600, x1, y1 + 600) if y0 == y1 else (x0 - 600, y0, x1 + 600, y1)
            blocked += [f"{a}-{b}: {f[0]}" for f in self.furniture if f[1] < zone[2] and zone[0] < f[3] and f[2] < zone[3] and zone[1] < f[4]]
        check("doors: widths and >= 100 mm nibs", not tight, f"{tight}")
        check("doorways and passages: 600 mm clear on both faces", not blocked, f"{blocked}")

        def swing(did, a, b, x, y, w):
            bx, by = (self.rect(b)[0] + self.rect(b)[2]) / 2, (self.rect(b)[1] + self.rect(b)[3]) / 2
            if self.door_horiz(x, y):
                return (x - w / 2, y, x + w / 2, y + w) if by > y else (x - w / 2, y - w, x + w / 2, y)
            return (x, y - w / 2, x + w, y + w / 2) if bx > x else (x - w, y - w / 2, x, y + w / 2)
        sw = [(d[0], swing(*d)) for d in self.doors if d[1] != "OUT" and d[5] < 1200]
        clash = [f"{p} / {q}" for i, (p, u) in enumerate(sw) for q, v in sw[i + 1:] if u[0] < v[2] and v[0] < u[2] and u[1] < v[3] and v[1] < u[3]]
        check("doors: no two leaves sweep the same floor", not clash, f"{clash}")
        hit = [f"{did}: {f[0]}" for did, z in sw for f in self.furniture if f[1] < z[2] and z[0] < f[3] and f[2] < z[3] and z[1] < f[4]]
        check("doors: every leaf sweeps clear of furniture", not hit, f"{hit}")
        fx = [f for f in self.furniture if f[0] in ("wc", "basin", "shower", "bathtub")]
        clash = [f"{a[0]} / {b[0]} at {a[1]:.0f},{a[2]:.0f}" for i, a in enumerate(fx) for b in fx[i + 1:]
                 if a[1] < b[3] - 1 and b[1] < a[3] - 1 and a[2] < b[4] - 1 and b[2] < a[4] - 1]
        check("sanitary fixtures do not overlap", not clash, f"{clash}")
        # windows and daylight
        inner = [f"{r}" for r, x, y, *_ in self.windows if not (x in (0, W) or y in (0, D))]
        check("windows: every window is in an outer wall", not inner, f"{inner}")
        dark = []
        for r in R:
            if self.kind(r) in HABITABLE or self.rooms[r][0].lower().startswith("staff room"):
                wa = sum(w * (head - sill) for rr, x, y, w, sill, head in self.glazed() if rr == r) / 1e6
                wa += sum(math.dist(s, e) * (BAY_GLASS[1] - BAY_GLASS[0]) for b in self.bays if b[0] == r for s, e in self.bay_glass(b)) / 1e6
                if wa < self.area(r) / 10:
                    dark.append(f"{r} {wa:.1f} m2 for {self.area(r):.1f}")
        check("daylight: glazing >= 1/10 of the floor in every habitable room", not dark, f"{dark}")
        if self.balconies or self.bays:  # outdoor spaces and bays: on an outer wall of their own room, usable, reached
            bad = []
            for r, side, a, b, *rest in self.balconies + self.bays:
                x0, y0, x1, y1 = self.rect(r)
                lo, hi, line = ((x0, x1, {"S": y0, "N": y1}.get(side)) if side in ("S", "N") else (y0, y1, {"W": x0, "E": x1}.get(side)))
                if line != {"S": 0, "N": D, "W": 0, "E": W}[side] or a < lo + 100 or b > hi - 100:
                    bad.append(f"{r} {side}: not on its own outer wall")
            for r, side, a, b, depth in self.balconies:
                if depth < 1200 or b - a < 1500:
                    bad.append(f"{r} balcony {b - a:.0f} x {depth:.0f} (usable: >= 1500 x 1200)")
                if not any(w[0] == r and w[4] <= 300 and self._on_side(w, side) and a <= (w[1] if side in ("S", "N") else w[2]) <= b for w in self.windows):
                    bad.append(f"{r} balcony: no door onto it")
            check("balconies and bays: on the room's outer wall, usable, a door onto each balcony", not bad, f"{bad}")
        # zoning
        depth = self.depths(entry)
        check("every room reachable from the entrance", len(depth) == len(R), f"unreached {sorted(set(R) - set(depth))}")
        check("no room opens off the foyer (only the front door and the open way in)",
              not [d[0] for d in self.doors if entry in (d[1], d[2]) and d[1] != "OUT"], "")
        beds = [r for r in R if self.kind(r) == "bedroom" and self.rooms[r][2] == "private"]
        pub = [r for r in R if self.rooms[r][2] == "public"]
        if beds and pub and len(depth) == len(R):
            # privacy depth counts the doors passed, not the rooms: an open living-dining is one space (CI-001: the
            # room count forced the foyer to touch every public room and grow into a hall)
            dd = self.door_depths(entry)
            check("bedrooms deeper than every public room", min(dd[b] for b in beds) > max(dd[p] for p in pub),
                  f"doors to bedrooms {sorted(dd[b] for b in beds)}, to public rooms max {max(dd[p] for p in pub)}")
        heavy = [r for r in R if self.kind(r) in PUBLIC_HEAVY]
        g = self.graph()
        # owner, 2026-11-12: enter into a foyer in front of the living room; the bedroom lobby opens off the living-dining
        # space, never the bedrooms themselves, and never through the kitchen
        kitchens = [r for r in R if self.kind(r) == "kitchen"]
        check("bedrooms reached without crossing the kitchen; none opens directly off living, dining or kitchen",
              all(self.reach(entry, b, kitchens) for b in beds) and not any(self.kind(v) == "bedroom" for r in heavy for v in g[r]))
        seen = self.entry_view(entry)
        check("front door: no direct view of a bedroom door or the bedroom lobby", not seen, f"{seen}")
        check("no bathroom opens to living, dining or kitchen", not any(self.kind(v) == "bathroom" for r in heavy for v in g[r]))
        opened = {r: set() for r in R}
        for a, b, *_ in self.passages:
            sc = self.screen(a, b)
            if sc and sc.get("type") != "slats" and sc.get("door") != "open":
                continue  # a glazed partition (with or without its door) closes the way
            opened[a].add(b)
            opened[b].add(a)

        def open_reach(u):
            seen, q = {u}, [u]
            while q:
                for v in opened[q.pop()] - seen:
                    seen.add(v)
                    q.append(v)
            return seen
        priv = {r for r in R if self.rooms[r][2] == "private"}
        check("a closed door between kitchen / living and the bedroom wing", not any(priv & open_reach(h) for h in heavy))
        # services
        wet = [r for r in R if self.kind(r) in ("bathroom", "kitchen", "utility")]

        def touch(a, b):
            ax0, ay0, ax1, ay1 = self.rect(a)
            bx0, by0, bx1, by1 = self.rect(b)
            return ax0 <= bx1 and bx0 <= ax1 and ay0 <= by1 and by0 <= ay1
        alone = [r for r in wet if not any(touch(r, o) for o in wet if o != r) and r not in {s[0] for s in self.shafts}]
        check("services: every wet room pairs with another or has its own shaft", not alone, f"{alone}")
        nov = [r for r in R if self.kind(r) == "bathroom" and not any(w[0] == r for w in self.glazed()) and r not in {s[0] for s in self.shafts}]
        check("ventilation: every bath without a window has its own shaft", not nov, f"{nov}")
        # beds: 600 mm on both long sides
        tb = []
        for blk, x0, y0, x1, y1, rot in self.furniture:
            if blk not in ("bed king", "bed queen", "bed double"):
                continue
            own = next((r for r in R if self.rect(r)[0] <= (x0 + x1) / 2 <= self.rect(r)[2] and self.rect(r)[1] <= (y0 + y1) / 2 <= self.rect(r)[3]), None)
            if own:
                bx0, by0, bx1, by1 = self.inner_box(own)
                gap = (x0 - bx0, bx1 - x1) if rot in (0, 180) else (y0 - by0, by1 - y1)
                if min(gap) < 600:
                    tb.append(f"{own}: {min(gap):.0f}")
        check("beds: >= 600 mm on both long sides", not tb, f"{tb}")
        circ = sum(self.area(r) for r in R if self.kind(r) in ("hall", "landing"))
        carpet = sum(self.area(r) for r in R)
        check("circulation <= 18 % of carpet", circ / carpet <= 0.18, f"{100 * circ / carpet:.1f} %")
        self._cad_checks(entry, check)
        return res

    @staticmethod
    def failing(checks):
        """The names of the failed checks that count against a plan: an ADVISORY miss is reported, not a failure."""
        return [n for n, ok, _ in checks if not ok and not any(n.endswith(a) for a in ADVISORY)]  # "First: <name>" too

    def sees(self, p0, p1, doors=()):
        """True when the straight line p0 to p1 crosses no wall: every point of it lies in a room's clear interior, in
        an open way (a passage, screened or not: glass and slats are seen through) or in the opening of one of `doors`
        (the door looked from or at). Closed doors hide what is behind them."""
        boxes = [self.inner_box(r) for r in self.rooms]
        t = EXT / 2
        gaps = [(x0, y0 - t, x1, y1 + t) if y0 == y1 else (x0 - t, y0, x1 + t, y1) for _, _, x0, y0, x1, y1 in self.passages]
        gaps += [(x - w / 2, y - t, x + w / 2, y + t) if self.door_horiz(x, y) else (x - t, y - w / 2, x + t, y + w / 2)
                 for _, _, _, x, y, w in doors]
        n = max(8, int(math.dist(p0, p1) // 25))  # finer than the thinnest wall (150 mm)
        for k in range(1, n):
            x, y = p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n
            if not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in boxes + gaps):
                return False
        return True

    def door_seen_from(self, entry, d):
        """Who has door d in sight: "the front door" (its centre) and the living and dining rooms (their middles)."""
        front = next((f for f in self.doors if f[1] == "OUT" and f[2] == entry), None)
        eyes = [("the front door", front[3:5], [front])] if front else []
        eyes += [(v[0], ((v[3] + v[5]) / 2, (v[4] + v[6]) / 2), []) for v in self.rooms.values() if v[1] in ("living", "dining")]
        return [name for name, eye, own in eyes if self.sees(eye, d[3:5], own + [d])]

    def master_bedroom(self):
        """The bedroom named "master", else the largest bedroom (None without bedrooms)."""
        beds = sorted((r for r in self.rooms if self.kind(r) == "bedroom"), key=lambda r: ("master" not in self.rooms[r][0].lower(), -self.area(r)))
        return beds[0] if beds else None

    def _cad_checks(self, entry, check):
        """Plan-quality checks ported from the owner's CAD automation project (architectural-cad-bim-automation,
        src/archcad): the rule numbers are copied from the file each comment names, the logic is rewritten on this
        plan's own data. The names in ADVISORY are reported but do not fail the planner's gate."""
        R, g = self.rooms, self.graph()
        kinds = lambda k: [r for r in R if self.kind(r) == k]  # noqa: E731
        beds, baths, master = kinds("bedroom"), kinds("bathroom"), self.master_bedroom()
        # design_check.py check_privacy / _sightlines: a toilet door on view from the entry or the living room is a common
        # floor-plan fault. An attached bath's door (bedroom to bath) is inside its bedroom and is not looked for.
        seen = []
        for d in self.doors:
            if d[1] == "OUT" or "bathroom" not in (self.kind(d[1]), self.kind(d[2])) or "bedroom" in (self.kind(d[1]), self.kind(d[2])):
                continue
            who = self.door_seen_from(entry, d)
            if who:
                seen.append(f"{d[0]} from {', '.join(who)}")
        check("toilet doors: none in sight of the front door or the middle of the living or dining room", not seen, f"{seen}")
        # design_check.py check_zoning, size order: the master is the largest bedroom; the living room is not smaller than it
        if len(beds) >= 2:
            big = max(beds, key=self.area)
            check("master bedroom is the largest bedroom", self.area(master) >= self.area(big) - 0.05,
                  f"{R[master][0]} {self.area(master):.1f} m2, largest {R[big][0]} {self.area(big):.1f} m2")
        if beds and kinds("living"):
            lv = max(self.area(r) for r in kinds("living"))
            check("living room no smaller than the master bedroom", lv >= self.area(master) - 0.05,
                  f"living {lv:.1f} m2, {R[master][0]} {self.area(master):.1f} m2")
        # design_check.py check_zoning, proportions (long / short side): strip rooms read as badly planned
        long_ = []
        for r in R:
            cap = PROPORTION_MAX.get(self.kind(r))
            w, d = sorted(self.interior(r))
            if cap and d / max(w, 1) > cap:
                long_.append(f"{R[r][0]} {d:.0f} x {w:.0f} = {d / max(w, 1):.2f} (<= {cap})")
        check("room proportions: living, dining, bedroom <= 1.75, study <= 1.8, kitchen <= 2.0 (long / short side)", not long_, f"{long_}")
        # design_check.py check_bathrooms + data/standards.json bathrooms: max_aspect, linear {min_width_mm, max_aspect}
        long_ = []
        for r in baths:
            w, d = sorted(self.interior(r))
            if d / max(w, 1) > (BATH_LINEAR[1] if w >= BATH_LINEAR[0] else BATH_ASPECT):
                long_.append(f"{R[r][0]} {d:.0f} x {w:.0f} = {d / max(w, 1):.2f}")
        check("bath proportions <= 1.8 (<= 2.2 for a linear bath >= 1500 mm wide)", not long_, f"{long_}")
        # design_check.py check_zoning: a working kitchen is 2.1 m (7 ft) wide; NBC's own 1.8 m stays in "size Kitchen"
        thin = [f"{R[r][0]} {min(self.interior(r)):.0f}" for r in kinds("kitchen") if min(self.interior(r)) < KITCHEN_WORK_WIDTH]
        check("kitchen working width >= 2100 mm", not thin, f"{thin} (>= {KITCHEN_WORK_WIDTH})")
        # design_check.py check_bathrooms: the master's bath is attached (a bath entered through the bedroom's own dressing
        # counts); with 2+ bedrooms a common toilet opens from circulation. One bedroom: attached or common, not checked.
        circ = {r for r in R if self.kind(r) in ("hall", "landing") or r == entry}

        def owner(h):  # a dressing / wardrobe stands for the bedroom it opens off
            return next((v for v in g[h] if self.kind(v) == "bedroom"), h) if self.kind(h) == "wardrobe" else h
        via = {b: {owner(h) for h in g[b]} for b in baths}
        if len(beds) >= 2 and baths:
            att = [R[b][0] for b in baths if via[b] == {master}]
            check("master bedroom has an attached bath", att, f"{R[master][0]}: {att or 'none'}")
            common = [R[b][0] for b in baths if via[b] and via[b] <= circ]
            check("a common toilet opens from the circulation (2+ bedrooms), not only through a bedroom", common, f"{common or 'none'}")
        # design_check.py check_zoning + standards.json zoning.service_rule: service rooms are never reached only through a
        # private room. (No bath or bedroom door into living, dining or kitchen: this module's own checks above.)
        behind = [f"{R[r][0]} via {sorted(g[r])}" for r in R if self.kind(r) in ("kitchen", "utility", "pantry")
                  and g[r] and all(R[v][2] == "private" and self.kind(v) not in ("hall", "landing", "stair") for v in g[r])]  # a
        # private landing or lobby is circulation, not a private room (the source's zones: sleeping, bath, dressing)
        check("kitchen and service rooms not reached only through a private room", not behind, f"{behind}")
        # design_check.py check_zoning: baths pair up on shared stacks, <= ceil(baths / 2) + 1 of them. Here a stack is a
        # cluster of wet rooms sharing a wall; as in the source, the kitchen's own waste stack (no bath on it) is not counted.
        if baths:
            wet = baths + kinds("kitchen") + kinds("utility")

            def wall(a, b):
                ax0, ay0, ax1, ay1 = self.rect(a)
                bx0, by0, bx1, by1 = self.rect(b)
                ox, oy = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
                return (ox > 0 and oy == 0) or (oy > 0 and ox == 0)
            left, n = set(wet), 0
            while left:
                grp, q = set(), [left.pop()]
                while q:
                    u = q.pop()
                    grp.add(u)
                    near = {v for v in left if wall(u, v)}
                    left -= near
                    q += near
                n += any(self.kind(r) == "bathroom" for r in grp)
            allowed = math.ceil(len(baths) / 2) + 1
            check("wet rooms cluster: bath clusters <= ceil(baths / 2) + 1", n <= allowed, f"{n} clusters for {len(baths)} baths (<= {allowed})")



def _shift_body(body, passages, dx, dy):
    """A Coohom plan body (metres) and its passages moved by (dx, dy) mm: an upper floor placed over the ground floor."""
    mx, my = dx / 1000, dy / 1000

    def mv(pt):
        pt["x"], pt["y"] = round(pt["x"] + mx, 4), round(pt["y"] + my, 4)
    for w in body["walls"] + body["holes"]:
        mv(w["start"])
        mv(w["end"])
    for r in body["rooms"]:
        mv(r["position"])
    for pl in body["pillars"]:
        for pt in pl["polygon"]:
            mv(pt)
    for q in passages:
        mv(q["start"])
        mv(q["end"])


def build_floors(plans, names, stair=None, origins=None, terraces=()):
    """The engine's build input for one or more floors (lowest first, one coordinate system: walls stack where they
    line up). `origins`: each floor's (x, y) offset over the ground floor. `stair`: {rect: the stair's clear rectangle
    on the lowest floor with flights along y, turn, W0, D0} (the stair is drawn in that frame and turned into place), or a
    plain rectangle. `terraces`: guard rails on a floor's roof terrace. Returns (coohom plans, passages, dump, profile)."""
    from .coohom_plan import SHEET_GAP, to_build
    origins = origins or [(0, 0)] * len(plans)
    bodies, passages = [], []
    for k, p in enumerate(plans):
        body, ps = p.coohom_plan()
        ps = [dict(q, plan=k) for q in ps]
        if tuple(origins[k]) != (0, 0):
            _shift_body(body, ps, *origins[k])
        bodies.append(body)
        passages += ps
    dump, profile = to_build(bodies, storey_names=list(names), passages=passages)
    # to_build lays floors side by side on its sheet, k * 2 * span apart (span: the widest wall x + the gap)
    span = max((abs(w[e]["x"]) * 1000 for b in bodies for w in b["walls"] for e in ("start", "end")), default=0) + SHEET_GAP
    for k, p in enumerate(plans):
        ox = k * span * 2
        fx, fy = origins[k]
        for i, (blk, x0, y0, x1, y1, rot) in enumerate(p.furniture):
            dump["inserts"].append({"id": 10_000 * (k + 1) + i, "block": blk, "tag": "furniture", "path": "plan#0",
                                    "world_mm": [[x0 + fx + ox, y0 + fy, 0], [x1 + fx + ox, y1 + fy, 0]], "rot_deg": rot, "mirrored": False})
        from .plan_features import beam_rect, niche_pieces
        for n in p.extras["niches"]:
            profile.setdefault("niches", []).append({"storey": k, "pieces": [([r_[0] + fx, r_[1] + fy, r_[2] + fx, r_[3] + fy], z0, z1)
                                                                         for r_, z0, z1 in niche_pieces(p, n)]})
        for bm in p.extras["beams"]:
            r_ = beam_rect(bm)
            profile.setdefault("beams", []).append({"storey": k, "width": bm[4], "depth": bm[5],
                                                   "poly": [(r_[0] + fx, r_[1] + fy), (r_[2] + fx, r_[1] + fy), (r_[2] + fx, r_[3] + fy), (r_[0] + fx, r_[3] + fy)]})
        for key in ("flues", "voids"):
            for v in p.extras[key]:
                profile.setdefault(key, []).append({"storey": k, "rect": [v[0] + fx, v[1] + fy, v[2] + fx, v[3] + fy]})
        for bal in p.balconies:
            poly, rail = p.balcony_outline(bal)
            profile.setdefault("balconies", []).append({"storey": k, "room": bal[0], "poly": [(x + fx, y + fy) for x, y in poly],
                                                        "rail": [(x + fx, y + fy) for x, y in rail]})
    for t in terraces or ():
        profile.setdefault("balconies", []).append(dict(t))
    if stair:
        sd = stair if isinstance(stair, dict) else {"rect": list(stair)}
        x0, y0, x1, y1 = sd["rect"]
        profile["stairs"] = {"rect": [x0, y0, x1, y1], "landing_y": round(y1 - (x1 - x0) / 2), "going": 280,
                             "turn": sd.get("turn", 0), "W0": sd.get("W0", 0), "D0": sd.get("D0", 0), "type": sd.get("type", "U")}
    profile["blocks"] = dict(plans[0].blocks)
    profile["root_block"] = "plan"
    return bodies, passages, dump, profile
