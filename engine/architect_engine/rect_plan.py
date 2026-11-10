"""A single-floor plan of rectangular rooms on wall centrelines: geometry, walls, the engine's build input and the
generic planning checks. Shared by hand-made plans (tools/premium_3bhk.py) and the layout solver (layout_solver.py).

    rooms:     id -> (name, engine type, zone, x0, y0, x1, y1)        mm, x east, y north, origin at the south-west corner
    doors:     (id, room a or "OUT", room b, x, y, width)             on the shared wall; the leaf swings into room b
    passages:  (room a, room b, x0, y0, x1, y1)                       open ways (no wall, no leaf) along a shared wall
    windows:   (room, x, y, width, sill, head)                        centre on an outer wall
    columns:   (x, y); shafts: (room, x0, y0, x1, y1); furniture: (block, x0, y0, x1, y1, rot)
"""

from collections import deque

EXT, INT, ACOUSTIC = 230, 150, 300
NBC_MIN = {"bedroom": (7.5, 2100), "living": (9.5, 2400), "kitchen": (5.0, 1800), "dining": (7.5, 2100),
           "study": (7.5, 2100), "bathroom": (1.1, 900), "theatre": (9.5, 2400)}  # m2, clear width mm (NBC 2016 Part 3)
HABITABLE = ("bedroom", "living", "dining", "study", "kitchen")
PUBLIC_HEAVY = ("living", "dining", "kitchen")


class Plan:
    def __init__(self, name, W, D, rooms, doors, passages, windows, columns=(), shafts=(), furniture=(), blocks=None,
                 acoustic=(), ceiling=3000):
        self.name, self.W, self.D, self.ceiling = name, W, D, ceiling
        self.rooms, self.doors, self.passages, self.windows = dict(rooms), list(doors), list(passages), list(windows)
        self.columns, self.shafts, self.furniture = list(columns), list(shafts), list(furniture)
        self.blocks, self.acoustic = dict(blocks or {}), set(acoustic)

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
        return w * d / 1e6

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
            bx, by = (self.rect(b)[0] + self.rect(b)[2]) / 2, (self.rect(b)[1] + self.rect(b)[3]) / 2
            d = (e[0] - s[0], e[1] - s[1])
            left = (-d[1], d[0])
            side = "LEFT" if left[0] * (bx - x) + left[1] * (by - y) > 0 else "RIGHT"
            plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": side, "height": 2.1 if w < 1400 else 2.4,
                                  "groundClearance": 0, "type": "DOUBLE_DOOR" if w >= 1200 else "DOOR"})
        for r, x, y, w, sill, head in self.windows:
            s, e = ((x - w / 2, y), (x + w / 2, y)) if y in (0, self.D) else ((x, y - w / 2), (x, y + w / 2))
            plan["holes"].append({"start": pt(*s), "end": pt(*e), "openSide": "LEFT", "height": m(head - sill),
                                  "groundClearance": m(sill), "type": "FRENCH_WINDOW" if sill <= 300 else "WINDOW"})
        for x, y in self.columns:
            plan["pillars"].append({"polygon": [pt(x - 225, y - 225), pt(x + 225, y - 225), pt(x + 225, y + 225), pt(x - 225, y + 225)]})
        from .coohom_plan import ROOM_TYPE_IDS
        for rid, (name, kind, zone, x0, y0, x1, y1) in self.rooms.items():
            plan["rooms"].append({"name": f"{rid} {kind}", "roomTypeId": ROOM_TYPE_IDS.get(kind, 17), "position": pt((x0 + x1) / 2, (y0 + y1) / 2)})
        passages = [{"plan": 0, "start": pt(x0, y0), "end": pt(x1, y1), "thickness": m(INT)} for _, _, x0, y0, x1, y1 in self.passages]
        return plan, passages

    def build_input(self):
        from .coohom_plan import to_build
        plan, passages = self.coohom_plan()
        dump, profile = to_build([plan], storey_names=["Apartment"], passages=passages)
        for i, (blk, x0, y0, x1, y1, rot) in enumerate(self.furniture):
            dump["inserts"].append({"id": 10_000 + i, "block": blk, "tag": "furniture", "path": "plan#0",
                                    "world_mm": [[x0, y0, 0], [x1, y1, 0]], "rot_deg": rot, "mirrored": False})
        profile["blocks"] = self.blocks
        profile["root_block"] = "plan"
        return plan, passages, dump, profile

    # ---- generic planning checks -------------------------------------------------------------------------------------
    def graph(self):
        g = {r: set() for r in self.rooms}
        for did, a, b, *_ in self.doors:
            if a != "OUT":
                g[a].add(b)
                g[b].add(a)
        for a, b, *_ in self.passages:
            g[a].add(b)
            g[b].add(a)
        return g

    def depths(self, entry):
        g, depth, q = self.graph(), {entry: 1}, deque([entry])
        while q:
            u = q.popleft()
            for v in g[u]:
                if v not in depth:
                    depth[v] = depth[u] + 1
                    q.append(v)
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
        # windows and daylight
        inner = [f"{r}" for r, x, y, *_ in self.windows if not (x in (0, W) or y in (0, D))]
        check("windows: every window is in an outer wall", not inner, f"{inner}")
        dark = []
        for r in R:
            if self.kind(r) in HABITABLE or self.rooms[r][0].lower().startswith("staff room"):
                wa = sum(w * (head - sill) for rr, x, y, w, sill, head in self.windows if rr == r) / 1e6
                if wa < self.area(r) / 10:
                    dark.append(f"{r} {wa:.1f} m2 for {self.area(r):.1f}")
        check("daylight: glazing >= 1/10 of the floor in every habitable room", not dark, f"{dark}")
        # zoning
        depth = self.depths(entry)
        check("every room reachable from the entrance", len(depth) == len(R), f"unreached {sorted(set(R) - set(depth))}")
        check("no room opens off the foyer (only the front door and the open way in)",
              not [d[0] for d in self.doors if entry in (d[1], d[2]) and d[1] != "OUT"], "")
        beds = [r for r in R if self.kind(r) == "bedroom" and self.rooms[r][2] == "private"]
        pub = [r for r in R if self.rooms[r][2] == "public"]
        if beds and pub and len(depth) == len(R):
            check("bedrooms deeper than every public room", min(depth[b] for b in beds) > max(depth[p] for p in pub),
                  f"bedrooms {sorted(depth[b] for b in beds)}, public max {max(depth[p] for p in pub)}")
        heavy = [r for r in R if self.kind(r) in PUBLIC_HEAVY]
        check("bedrooms reached without crossing living, dining or kitchen", all(self.reach(entry, b, heavy) for b in beds))
        g = self.graph()
        check("no bathroom opens to living, dining or kitchen", not any(self.kind(v) == "bathroom" for r in heavy for v in g[r]))
        opened = {r: set() for r in R}
        for a, b, *_ in self.passages:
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
        nov = [r for r in R if self.kind(r) == "bathroom" and not any(w[0] == r for w in self.windows) and r not in {s[0] for s in self.shafts}]
        check("ventilation: every bath without a window has its own shaft", not nov, f"{nov}")
        # beds: 600 mm on both long sides
        tb = []
        for blk, x0, y0, x1, y1, rot in self.furniture:
            if blk not in ("bed king", "bed queen"):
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
        return res

