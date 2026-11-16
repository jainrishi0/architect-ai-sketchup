"""Q0: full-house integration test on a synthetic two-storey plan (house_fixture.py), through the real pipeline
(cad_house.build): rooms, openings, storeys, finishes, furniture, stairs, closed solids, repeatability and a clash
ratchet - the coordination defects still open are listed with the milestone that removes them; any NEW clash type or a
higher count fails."""

import collections
import hashlib
import json
import math
import re
import unittest

from architect_engine import cad_house as H
from architect_engine.furniture import geom as g
from architect_engine.furniture.catalog import world_meshes
from house_fixture import dump, profile
from test_architecture import clashes, world_parts

# Open clashes (normalised pair -> max count), each with the roadmap milestone that must bring it to zero. NONE of these is
# accepted quality. Two classes:
# INTENTIONAL: one part is really built into the other in construction; still to be modelled with a cut-out / recess so
#   the solids stop overlapping. Intentional is NOT accepted.
INTENTIONAL = {}  # Q8 (2026-11-09): the stair's flight / landing / slab joint is modelled, 0 left
# DEFECTS: genuine clashes, parts in the wrong place or missing a void.
# Fixed in AI2a (Q7, 2026-11-07), now 0 and therefore NOT in the budget (any return fails the test): downlights housed in
# a board with cut-outs or surface-mounted (160 records), pendant canopies on the finished ceiling (3), coves from the
# lining face (24), no cove over the stair well (3).
# Q9 (2026-11-09): the last 40 records are fixed - furniture stands off the 6 mm lining, feature panels stop short of
# windows and stand on the lining, decor clear of lamp and pendant shades. The budget is now EMPTY: any clash fails.
DEFECTS = {}
CLASH_BUDGET = {**INTENTIONAL, **DEFECTS}


def _norm(name):
    name = re.sub(r" (over|under) [A-Z0-9]+-[A-Z]\d+$", "", name)  # Lintel over G-D1, Sill wall under G-W2
    name = re.sub(r"( - | )(Ground|First)\b.*$", "", name)
    return re.sub(r"\s+\d+$", "", name)


def _centre(op):
    """Plan centre of a fitting op (trees are in world coordinates for lights)."""
    vs = [v for n, vv, ff in world_meshes(op["tree"]) for v in vv]
    return ((min(v[0] for v in vs) + max(v[0] for v in vs)) / 2, (min(v[1] for v in vs) + max(v[1] for v in vs)) / 2)


class HouseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = H.build(dump(), profile())
        cls.ops = cls.out["operations"]

    def test_storeys_rooms_openings(self):
        rep = self.out["report"]
        self.assertEqual([s["rooms"] for s in rep["storeys"]], [3, 3])
        for s in rep["storeys"]:
            self.assertEqual(s["openings"], {"door": 3, "window": 4}, s["name"])
        kinds = {k.split(":")[1] for k in rep["placed"] if k.startswith("room:")}
        self.assertEqual(kinds, {"living", "kitchen", "dining", "study", "bedroom", "bathroom"})
        for name, z0 in (("Walls - Ground W", 0), ("Walls - First W", 3000)):
            walls = [o for o in self.ops if o["name"].startswith(name)]
            # Q2: one solid per wall, each a straight strip 150 or 300 thick; Q3: the partition junction column splits
            # one partition, so 13 drawn pieces become 14 walls
            self.assertEqual(len(walls), 14, name)
            zs = [v[2] for o in walls for v in o["mesh"]["v"]]
            self.assertEqual((min(zs), max(zs)), (z0, z0 + 2800))
            for o in walls:
                xs, ys = [v[0] for v in o["mesh"]["v"]], [v[1] for v in o["mesh"]["v"]]
                self.assertIn(round(min(max(xs) - min(xs), max(ys) - min(ys))), (150, 300), o["name"])
        self.assertEqual(rep["walls"], {"Ground": 14, "First": 14})

    def test_trims(self):
        """Q4: architraves (both room faces of an interior door, the inside face of the entrance), stepped 70 x 15 mm
        section with 45-degree mitred heads; gypsum cove cornice in flat-ceiling rooms, 90 x 90 mm, mitred corners."""
        arch = {}
        for o in self.ops:
            if o["name"].startswith("Door "):
                arch[o["name"]] = [vs for n, vs, fs in world_meshes(o["tree"]) if n["name"] == "Architrave"]
        # 6 bands per face (2 jambs + head, x 2 steps): entrance doors one face, interior doors two
        self.assertEqual(sorted(len(v) // 6 for v in arch.values()), [1, 1, 2, 2, 2, 2])
        heads = [vs for v in arch.values() for vs in v if min(p[2] for p in vs) > 2000]
        for vs in heads:  # the head is a trapezoid: outer edge = inner edge + 2 x width (45-degree mitres)
            zs = sorted({round(p[2]) for p in vs})
            top = [p for p in vs if round(p[2]) == zs[-1]]
            bot = [p for p in vs if round(p[2]) == zs[0]]
            span = lambda ps: max(math.hypot(a[0] - b[0], a[1] - b[1]) for a in ps for b in ps)
            self.assertAlmostEqual(span(top) - span(bot), 2 * (zs[-1] - zs[0]), delta=1.0)
        depths = sorted({round(min(max(p[0] for p in vs) - min(p[0] for p in vs), max(p[1] for p in vs) - min(p[1] for p in vs)))
                         for v in arch.values() for vs in v})
        self.assertEqual(depths, [5, 10])  # back band 10 + bead 5 = 15 mm
        corn = {o["name"]: o for o in self.ops if o["name"].startswith("Cornice - ")}
        self.assertEqual(set(corn), {"Cornice - Ground kitchen", "Cornice - Ground living", "Cornice - First study"})
        for o in corn.values():
            self.assertEqual(o["tag"], "AI Trim")
            vs = [p for n, v, f in world_meshes(o["tree"]) for p in v]
            zs = [p[2] for p in vs]
            self.assertEqual(round(max(zs) - min(zs)), 90)  # 90 high, up to the ceiling line
            self.assertEqual(round(max(zs)) % 3000, 2794)
            runs = [v for n, v, f in world_meshes(o["tree"])]
            self.assertGreaterEqual(len(runs), 4)  # one mitred run per wall of the room

    def test_opening_schedule(self):
        """Q5: one schedule line per opening, with family and sizes; the entrance door is panelled, inner doors flush."""
        sch = self.out["report"]["schedule"]
        self.assertEqual(len(sch), 14)  # 3 doors + 4 windows per storey
        self.assertEqual(len({r["ref"] for r in sch}), 14)
        for r in sch:
            self.assertTrue(r["width_mm"] > 0 and r["height_mm"] > 0, r)
            if r["kind"] == "door":
                self.assertEqual(r["family"], "panelled" if r["exterior"] else "flush", r)
        doors = {o["name"]: o["tree"]["name"] for o in self.ops if o["name"].startswith("Door ")}
        self.assertEqual(sorted(doors.values()).count("Door - panelled"), 2)

    def test_ceiling_framing_and_circulation(self):
        """Q7: GI framing on every board ceiling, clear of every downlight (the clash budget is empty); an aluminium
        channel either side of each cove LED strip. Q9: door swings checked against the floor items on their floor."""
        framing = [o for o in self.ops if o["name"].startswith("Ceiling framing - ")]
        boards = [o for o in self.ops if o["name"].startswith(("Cove centre board - ", "False ceiling - "))]
        self.assertEqual(len(framing), len(boards))
        self.assertTrue(len(boards) >= 2)
        for o in framing:
            names = collections.Counter(n["name"] for n, vs, fs in world_meshes(o["tree"]))
            self.assertGreater(names["Ceiling section"], 3)
            self.assertGreater(names["Intermediate channel"], 0)
        cove = next(o for o in self.ops if o["name"].startswith("Cove ceiling - "))
        self.assertGreater(sum(1 for n, vs, fs in world_meshes(cove["tree"]) if n["name"] == "LED channel"), 0)
        circ = self.out["report"]["circulation"]
        self.assertEqual(circ["door_swings"], 6)
        # the fixture's own drawing puts a dining chair in the swing of G-D1: reported, never moved
        self.assertEqual(circ["door_swings_blocked"], [{"door": "Door G-D1", "by": ["Dining chair"]}])
        # the fixture's drawing also puts the dining set and the first-floor vanity / bench in front of a doorway
        self.assertEqual([d["door"] for d in circ["doorways_blocked"]], ["Door G-D1", "Door F-D1"])

    def test_decor(self):
        """Q11 review: fuller rooms, placed only where they fit (the clash budget stays empty); the bathroom mirror is
        left out because the drawing's vanity stands in a doorway."""
        dec = self.out["report"]["decor"]
        self.assertEqual(dec["added"], {"plant": 4, "art": 3, "shower": 1})
        self.assertEqual(dec["no_room_for"], {"bathroom: mirror": 1})
        tags = {o["tag"] for o in self.ops if (o.get("item") or {}).get("kind") == "decor"}
        self.assertTrue(tags <= {"AI Decor", "AI Sanitary"}, tags)

    def test_access_panel_in_a_false_ceiling(self):
        """Q7: a false ceiling gets a 600 mm access panel clear of its lights, cut out of the board."""
        out = H.build(dump(), profile(), design={"room_types": {"bathroom": {"ceiling": {"type": "false", "drop_mm": 150}}}})
        ops = out["operations"]
        self.assertEqual(len(out["report"].get("access_panels", [])), 1)
        ap = next(o for o in ops if o["name"].startswith("Access panel - "))
        lid = next(vs for n, vs, fs in world_meshes(ap["tree"]) if n["name"] == "Hatch lid")
        self.assertEqual(round(max(v[0] for v in lid) - min(v[0] for v in lid)), 556)
        got = collections.Counter(tuple(sorted(map(_norm, c.split(" / ")))) for c in clashes(world_parts(ops)))
        self.assertEqual(dict(got), {})

    def test_stairs(self):
        """Q8: every stair part a closed solid; risers equal and within rise / going rules; treads with nosing; one
        continuous handrail 900 above the nosing line; balusters <= 100 mm clear; guard on the open well edges."""
        st = self.out["report"]["stairs"]
        self.assertTrue(all(st["checks"].values()), st["checks"])
        self.assertEqual(st["risers"] * st["riser_mm"], 3000)  # floor-to-floor, finish to finish
        op = next(o for o in self.ops if o["name"] == "Staircase (U, dogleg)")
        self.assertEqual(op["tag"], "AI Stairs")
        parts = list(world_meshes(op["tree"]))
        for n, vs, fs in parts:
            m = g.Mesh()
            m.v, m.f = vs, fs
            self.assertEqual(g.check(m), (True, True), n["name"])
        names = collections.Counter(n["name"] for n, vs, fs in parts)
        self.assertEqual(names["Tread"], 2 * (st["risers"] // 2 - 1))
        self.assertGreater(names["Baluster"], 30)
        self.assertGreater(names["Guard baluster"], 0)
        pts = st["rail_points"]  # continuous: each segment starts where the last ended (rails are built from these points)
        self.assertEqual(len(pts), 5)
        self.assertEqual(pts[1][2], pts[2][2])  # level round the landing turn
        for n, vs, fs in parts:  # balusters: 18 mm, clear gaps <= 100 (centres <= 118 along a run)
            if n["name"] == "Baluster":
                self.assertAlmostEqual(max(v[0] for v in vs) - min(v[0] for v in vs), 18, delta=0.01)
        bal = sorted(((min(v[0] for v in vs) + max(v[0] for v in vs)) / 2, (min(v[1] for v in vs) + max(v[1] for v in vs)) / 2)
                     for n, vs, fs in parts if n["name"] == "Baluster")
        runs = collections.defaultdict(list)
        for x, y in bal:
            runs[round(x)].append(y)
        for ys in runs.values():
            ys.sort()
            self.assertTrue(all(b - a <= 118.01 for a, b in zip(ys, ys[1:])), ys)

    def test_structure(self):
        """Q3 (visual, not structural design): corner columns, chajjas over every window, plinth, parapet + coping, screed
        to a 1:100 fall. No structural element intersects an opening."""
        rep = self.out["report"]
        self.assertEqual(rep["columns"], {"Ground": 5, "First": 5})  # 4 corners + the partition junction
        cols = [o for o in self.ops if o["name"].startswith("Column ")]
        self.assertEqual(len(cols), 10)
        self.assertTrue(all("not structural design" in o["category"] for o in cols))
        for o in cols:  # wall-sized squares, the wall height
            xs, ys, zs = ([v[k] for v in o["mesh"]["v"]] for k in range(3))
            self.assertLessEqual(max(max(xs) - min(xs), max(ys) - min(ys)), 300.5, o["name"])
            self.assertEqual(round(max(zs) - min(zs)), 2800)
        ch = [o for o in self.ops if o["name"].startswith("Chajja over")]
        self.assertEqual(len(ch), 8)  # 4 windows per storey
        for o in ch:
            xs, ys, zs = ([v[k] for v in o["mesh"]["v"]] for k in range(3))
            self.assertEqual(round(min(max(xs) - min(xs), max(ys) - min(ys))), 588)
            self.assertEqual(round(min(zs)) % 3000, 2100)  # sits on the window head
            self.assertTrue(min(xs) >= -700 and max(xs) <= 10700 and min(ys) >= -700 and max(ys) <= 8700)
            # outside the building: no chajja enters the plan (an opening or a room)
            inside = (min(xs) > 0 and max(xs) < 10000) and (min(ys) > 0 and max(ys) < 8000)
            self.assertFalse(inside, o["name"])
        names = {o["name"] for o in self.ops}
        self.assertTrue({"Plinth", "Parapet", "Roof screed (1:100 fall)"} <= names)
        sc = next(o for o in self.ops if o["name"] == "Roof screed (1:100 fall)")
        top = [v for v in sc["mesh"]["v"] if v[2] > min(w[2] for w in sc["mesh"]["v"]) + 1]
        slopes = []
        for k in (0, 1):  # drainage.axis: the screed falls across the plan's shorter side
            lo, hi = min(top, key=lambda v: v[k]), max(top, key=lambda v: v[k])
            slopes.append(abs(hi[2] - lo[2]) / (hi[k] - lo[k]))  # it may fall to the rear (-y)
        self.assertAlmostEqual(max(slopes), 0.01, places=4)
        self.assertTrue(all(o["tag"] == "AI Structure" for o in self.ops if o["name"].startswith(("Column", "Chajja", "Plinth", "Parapet", "Roof screed"))))

    def test_furniture_finishes_stairs(self):
        p = self.out["report"]["placed"]
        for k, n in {"sofa": 1, "coffee_table": 1, "dining_table": 1, "dining_chair": 4, "bed": 1, "bedside": 2, "wc": 1, "basin": 1,
                     "desk": 1, "office_chair": 1}.items():
            self.assertEqual(p.get(k), n, k)
        self.assertGreaterEqual(p.get("kitchen units", 0), 8)
        floors = [o for o in self.ops if o["name"].startswith("Floor finish")]
        self.assertEqual(len(floors), 6)
        self.assertTrue(all((o.get("quantity") or o["item"]["quantity"])["basis"] == "modelled" for o in floors))  # over the well: boards
        st = self.out["report"]["stairs"]
        self.assertTrue(st["riser_mm"] <= 190 and st["going_mm"] >= 250, st)
        slabs = [o for o in self.ops if o["name"].startswith("Floor slab - First")]  # one seamless slab with the stair well as a hole
        self.assertEqual(len(slabs), 1)
        vs = slabs[0]["mesh"]["v"] if isinstance(slabs[0]["mesh"], dict) else slabs[0]["mesh"][0]["v"]
        self.assertTrue(any(abs(v[0] - 600) < 1 and abs(v[1] - 4100) < 1 for v in vs))  # a corner of the well (fixture STAIRS)

    def test_organisation(self):
        """Q1: every part has one system tag and a place House / Storey / Zone, a unique meaningful name in its zone; rooms,
        storeys and openings are named consistently."""
        tags = collections.Counter(o["tag"] for o in self.ops)
        self.assertLessEqual(set(tags), set(H.SYSTEM_TAGS))
        self.assertTrue(all(o["tag_folder"] == H.SYSTEMS for o in self.ops))
        places = [tuple(p["name"] for p in o["path"]) for o in self.ops]
        self.assertEqual(set(places), {("Ground floor", "Shell"), ("Ground floor", "Living"), ("Ground floor", "Kitchen"), ("Ground floor", "Dining"),
                                       ("First floor", "Shell"), ("First floor", "Study"), ("First floor", "Bedroom"), ("First floor", "Bathroom"),
                                       ("Roof", "Roof structure")})
        names = collections.Counter(places[i] + (o["name"],) for i, o in enumerate(self.ops))
        self.assertEqual([k for k, v in names.items() if v > 1], [])  # unique inside each zone
        for o in self.ops:
            st, zone = o["path"]
            self.assertEqual((st["type"], st["folder"], zone["type"], zone["folder"]), ("storey", H.STOREYS, "zone", H.ZONES))
            self.assertEqual(st["tag"], "AI Storey - " + st["name"].replace(" floor", ""))
            self.assertNotRegex(o["name"], r"^(Group|Component)#?\d*$")
        shell = {o["name"]: o["tag"] for o in self.ops if o["path"][1]["name"] == "Shell"}
        self.assertEqual({t for t in shell.values()}, {"AI Walls", "AI Structure", "AI Doors", "AI Windows", "AI Stairs", "AI Wall finishes"})  # + render (AI2c)
        self.assertIn("Lintel over G-D1", shell)
        self.assertIn("Sill wall under F-W4", shell)
        self.assertEqual(sorted(n for n in shell if n.startswith(("Door ", "Window "))),
                         ["Door F-D1", "Door F-D2", "Door F-D3", "Door G-D1", "Door G-D2", "Door G-D3",
                          "Window F-W1", "Window F-W2", "Window F-W3", "Window F-W4", "Window G-W1", "Window G-W2", "Window G-W3", "Window G-W4"])
        living = {o["name"]: o["tag"] for o in self.ops if o["path"][1]["name"] == "Living"}
        self.assertEqual((living["3-seat sofa"], living["Floor lamp"], living["Wall art"], living["Floor finish - Ground living"]),
                         ("AI Furniture", "AI Lighting", "AI Decor", "AI Floor finishes"))
        self.assertEqual(tags["AI Lighting"], 74)  # arch pass: +2 bedside pendants, +1 coffee-table globe cluster; P1 premium: a lit cove carries half the ambient light (2 fewer downlights); finer grids (900 mm) reach the lux targets; P1: 60 downlights by the lumen method (84 in the AI2a grid), 3 pendants, 2 lamps; P2: 4 under-cabinet LEDs

    def test_ceilings(self):
        """AI2a: cove rooms have a raised centre board with one cut-out per downlight; recessed downlights sit in a board,
        never in the slab; flat ceilings get surface lights; the stair well is reported, not covered by a cove."""
        rep = self.out["report"]
        self.assertEqual(rep["cove_unsupported"], ["G-R3"])
        self.assertEqual(rep["ceiling_notes"], {"G-R3": "stair well in the room"})
        boards = [o for o in self.ops if o["name"].startswith("Cove centre board")]
        self.assertEqual(len(boards), 2)
        for o in self.ops:
            if not o["name"].startswith("Downlight"):
                continue
            parts = {n["name"] for n in o["tree"]["children"]}
            room = o["path"][1]["name"]
            recessed = "Trim" in parts
            self.assertEqual(recessed, room in ("Dining", "Bedroom"), (room, parts))

    def test_skirting(self):
        """AI2b: profiled skirting on the finished wall face, mitred where two runs meet, stopped behind the kitchen
        units, continued under windows; downlights keep 300 mm from the dining pendants."""
        import math

        sk = {o["name"]: o for o in self.ops if o["name"].startswith("Skirting")}
        self.assertEqual(set(sk), {"Skirting - Ground dining", "Skirting - Ground kitchen", "Skirting - Ground living",
                                   "Skirting - First bedroom", "Skirting - First study"})
        for o in sk.values():
            for n, vs, fs in world_meshes(o["tree"]):
                self.assertGreaterEqual(len(vs), 8)  # a profile, not a box: the bevel has 4 points per section
                self.assertAlmostEqual(max(v[2] for v in vs) - min(v[2] for v in vs), 80)
        units = [o for o in self.ops if o["name"].startswith("Kitchen base cabinet")]
        from architect_engine.furniture.catalog import tree_bounds
        kitchen = sk["Skirting - Ground kitchen"]
        for u in units:  # no skirting run passes behind a base unit
            lo, hi = tree_bounds(u["tree"])
            c, s_ = math.cos(math.radians(u["rot"])), math.sin(math.radians(u["rot"]))
            pts = [(x * c - y * s_ + u["at"][0], x * s_ + y * c + u["at"][1]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])]
            bx = (min(p[0] for p in pts) + 1, max(p[0] for p in pts) - 1, min(p[1] for p in pts) + 1, max(p[1] for p in pts) - 1)
            for n, vs, fs in world_meshes(kitchen["tree"]):
                inside_unit = [v for v in vs if bx[0] < v[0] < bx[1] and bx[2] < v[1] < bx[3]]
                self.assertEqual(inside_unit, [], u["name"])
        pend = [o for o in self.ops if o["name"].startswith("Pendant")]
        lights = [o for o in self.ops if o["name"].startswith("Downlight") and o["path"][1]["name"] == "Dining"]
        for pd in pend:
            for lt in lights:
                self.assertGreaterEqual(math.dist(_centre(pd), _centre(lt)), 299)

    def test_wall_layers(self):
        """AI2c: the stone sill sits on the sill wall; every window has its reveal returns; the solid wall either side of an
        opening is lined; each storey has an external render open at the openings."""
        sills = [o for o in self.ops if o["name"].startswith("Sill wall under")]
        self.assertEqual(len(sills), 8)
        for o in sills:
            self.assertEqual(max(v[2] for v in o["mesh"]["v"]) % 3000, 880)  # 900 sill - 20 mm stone
        renders = {o["name"]: o for o in self.ops if o["name"].startswith("External render")}
        self.assertEqual(set(renders), {"External render - Ground", "External render - First"})
        for o in renders.values():
            self.assertEqual(o["tag"], "AI Wall finishes")
            self.assertEqual(o["path"][1]["name"], "Shell")
        living = next(o for o in self.ops if o["name"] == "Wall finish - Ground living")
        reveals = [vs for n, vs, fs in world_meshes(living["tree"])
                   if round(max(v[2] for v in vs) - min(v[2] for v in vs)) in (H.PLASTER_IN, 1200 - H.PLASTER_IN)]  # head soffits and jambs
        self.assertEqual(len(reveals), 3 * 3)  # three living-room windows (west, south, north), three returns each
        west = [vs for n, vs, fs in world_meshes(living["tree"]) if max(v[0] for v in vs) <= 300 + H.PLASTER_IN + 0.5 and min(v[2] for v in vs) <= 12]
        spans = sorted((min(v[1] for v in vs), max(v[1] for v in vs)) for vs in west if max(v[2] for v in vs) > 2000)
        self.assertTrue(any(lo <= 300.5 for lo, hi in spans) and any(hi >= 7699.5 for lo, hi in spans), spans)  # wall either side of the window
        # Q2: 100 % of windows have external reveal returns too (2 jambs + head, outer face to the frame)
        for o in renders.values():
            ext = [vs for n, vs, fs in world_meshes(o["tree"])
                   if round(max(v[2] for v in vs) - min(v[2] for v in vs)) in (H.PLASTER_EXT, 1200 - H.PLASTER_EXT)]  # head soffit, jambs
            self.assertEqual(len(ext), 4 * 3, o["name"])  # 4 windows per storey
            for vs in ext:  # each return stays inside the wall thickness, never out past the face
                span = min(max(v[0] for v in vs) - min(v[0] for v in vs), max(v[1] for v in vs) - min(v[1] for v in vs))
                self.assertLessEqual(span, 300, o["name"])

    def test_every_part_is_a_closed_solid(self):
        bad = []
        for op in self.ops:
            if op["op"] == "solid":
                m = g.Mesh()
                m.v, m.f = op["mesh"]["v"], op["mesh"]["f"]
                if g.check(m) != (True, True):
                    bad.append(op["name"])
            else:
                for n, vs, fs in world_meshes(op["tree"]):
                    m = g.Mesh()
                    m.v, m.f = vs, fs
                    if g.check(m) != (True, True):
                        bad.append(f"{op['name']}/{n['name']}")
        self.assertEqual(bad, [])

    def test_repeatable(self):
        again = H.build(dump(), profile())
        h = lambda o: hashlib.sha256(json.dumps(o["operations"], sort_keys=True).encode()).hexdigest()  # noqa: E731
        self.assertEqual(h(self.out), h(again))

    def test_clash_ratchet(self):
        got = collections.Counter(tuple(sorted(map(_norm, c.split(" / ")))) for c in clashes(world_parts(self.ops)))
        new = {k: v for k, v in got.items() if k not in CLASH_BUDGET}
        over = {k: (v, CLASH_BUDGET[k]) for k, v in got.items() if k in CLASH_BUDGET and v > CLASH_BUDGET[k]}
        self.assertEqual((new, over), ({}, {}))
        self.assertFalse(INTENTIONAL.keys() & DEFECTS.keys())  # each pair is in exactly one class
        self.assertEqual((sum(got.values()), sum(CLASH_BUDGET.values())), (0, 0))  # 328 at Q0; AI2a -190; AI2b -21; AI2c -26; Q8 -3; Q5 -6; Q9 -82
        self.assertFalse([k for k in got if "Body" in k or "Canopy" in k or "Cove board" in k or "Cove lip" in k or "LED strip" in k
                          or "Skirting run" in k])


if __name__ == "__main__":
    unittest.main()
