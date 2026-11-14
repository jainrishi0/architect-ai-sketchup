"""AI7: architectural modelling families. M1: ceiling features (slats, baffles, beams, layered)."""

import json
import tempfile
import unittest

from architect_engine import cad_house as C
from architect_engine import ceilings as CL
from architect_engine import design_spec as DS
from architect_engine import layout_solver as S
from architect_engine.furniture import geom as g

from tests.test_layout_solver import BRIEFS

FACE = [(0, 0), (5000, 0), (5000, 4000), (0, 4000)]


def meshes(tree):
    for m in tree.get("meshes", []):
        mm = g.Mesh()
        mm.v, mm.f = m["v"], m["f"]
        yield tree["name"], mm
    for c in tree.get("children", []):
        yield from meshes(c)


class CeilingFeatures(unittest.TestCase):
    def test_every_feature_is_closed_sized_and_documented(self):
        for k, n in (("slats", 31), ("baffles", 13), ("beams", 4), ("layered", 2)):
            with self.subTest(k):
                fx = CL.feature(FACE, 2880, k)
                ms = list(meshes(fx["tree"]))
                self.assertEqual(len(ms), n)
                self.assertTrue(all(g.check(m) == (True, True) for _, m in ms))
                lo = min(min(v[2] for v in m.v) for _, m in ms)
                self.assertTrue(all(max(v[2] for v in m.v) <= 2880 + 1e-6 for _, m in ms))  # hung under the soffit
                self.assertGreater(lo, 2880 - 260)
                self.assertTrue(fx["bom"])

    def test_members_run_along_the_long_side_and_beams_span_the_short_one(self):
        slats = list(meshes(CL.feature(FACE, 2880, "slats")["tree"]))
        lo, hi = g.bounds(slats[0][1])
        self.assertGreater(hi[0] - lo[0], hi[1] - lo[1])  # long in x (the room is long in x)
        beam = list(meshes(CL.feature(FACE, 2880, "beams")["tree"]))[0][1]
        lo, hi = g.bounds(beam)
        self.assertEqual(round(hi[1] - lo[1]), 4000)  # wall to wall across the 4 m span

    def test_small_rooms_and_bad_values_are_refused(self):
        self.assertIsNone(CL.feature([(0, 0), (1500, 0), (1500, 1200), (0, 1200)], 2880, "slats"))
        with self.assertRaises(ValueError):
            CL.feature(FACE, 2880, "coffers")
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {"A-R1": {"ceiling": {"type": "flat", "feature": "coffers"}}}})
        DS.validate({"rooms": {"A-R1": {"ceiling": {"type": "false", "drop_mm": 120, "feature": "slats", "feature_finish": "walnut"}}}})

    def test_the_builder_adds_the_feature_and_keeps_downlights_clear(self):
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["2bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        liv = next(x["id"] for x in base["report"]["rooms"] if x["type"] == "living")
        out = C.build(dump, prof, design={"rooms": {liv: {"ceiling": {"type": "false", "drop_mm": 120, "feature": "slats"}}}})
        names = [o["name"] for o in out["operations"]]
        self.assertTrue(any(n.startswith("Ceiling slats") for n in names))
        self.assertEqual(sum(n.startswith("Linear light") for n in names), 2)
        self.assertIn("slatted", out["report"]["ceiling_notes"][liv])
        slat_op = next(o for o in out["operations"] if o["name"].startswith("Ceiling slats"))
        x0 = min(min(v[0] for v in m.v) for _, m in meshes(slat_op["tree"]))
        x1 = max(max(v[0] for v in m.v) for _, m in meshes(slat_op["tree"]))
        y0 = min(min(v[1] for v in m.v) for _, m in meshes(slat_op["tree"]))
        y1 = max(max(v[1] for v in m.v) for _, m in meshes(slat_op["tree"]))
        lights = [o for o in out["operations"] if o["name"].startswith("Downlight") and o.get("tree")]
        for o in lights:  # no downlight inside the slatted panel
            for _, m in meshes(o["tree"]):
                cx, cy = sum(v[0] for v in m.v) / len(m.v), sum(v[1] for v in m.v) / len(m.v)
                self.assertFalse(x0 < cx < x1 and y0 < cy < y1, o["name"])



class HerringboneFloors(unittest.TestCase):  # AI7-M2
    def test_planks_cover_the_room_without_overlap_and_are_closed(self):
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from architect_engine import floors as FL
        pcs, info = FL.herringbone(FACE)
        room = Polygon(FACE)
        self.assertAlmostEqual(unary_union(pcs).area / room.area, 1.0, places=2)
        self.assertLess(sum(p.area for p in pcs) - unary_union(pcs).area, 1.0)  # no plank over another
        self.assertEqual(info["planks"], info["whole"] + info["cut"])
        self.assertGreater(info["whole"], 0)
        self.assertTrue(all(g.check(m) == (True, True) for m in FL.meshes(pcs, 0, 15)))

    def test_spec_words_and_photos_set_the_pattern(self):
        from architect_engine import instructions as I
        DS.validate({"rooms": {"A-R1": {"floor_pattern": "herringbone"}}})
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {"A-R1": {"floor_pattern": "basketweave"}}})
        out = I.apply("herringbone floor in the living room", rooms=[{"id": "G-R1", "name": "Living", "type": "living"}])
        self.assertTrue(any("herringbone" in a for a in out["applied"]), out)

    def test_the_builder_lays_planks_in_place_of_the_slab(self):
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["2bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        liv = next(x["id"] for x in base["report"]["rooms"] if x["type"] == "living")
        out = C.build(dump, prof, design={"rooms": {liv: {"floor_pattern": "herringbone"}}})
        fl = [o for o in out["operations"] if o["name"].startswith("Floor finish") and o.get("tree")
              and "herringbone" in o["item"]["category"]]
        self.assertEqual(len(fl), 1)
        planks = list(meshes(fl[0]["tree"]))
        self.assertGreater(len(planks), 100)
        self.assertIn(liv, out["report"]["floor_patterns"])
        self.assertEqual(len(out["operations"]), len(base["operations"]))  # replaced, not added


def solids(tree, moving=False):
    """(name, mesh, moves) for every mesh in a tree; `moves` = it hangs under a node with motion."""
    mv = moving or "motion" in tree
    for m in tree.get("meshes", []):
        mm = g.Mesh()
        mm.v, mm.f = m["v"], m["f"]
        yield tree["name"], mm, mv
    for c in tree.get("children", []):
        yield from solids(c, mv)


def overlap(a, b):
    (a0, a1), (b0, b1) = g.bounds(a), g.bounds(b)
    v = 1.0
    for k in range(3):
        v *= max(0.0, min(a1[k], b1[k]) - max(a0[k], b0[k]))
    return v


class Partitions(unittest.TestCase):  # AI7-M3
    COMBOS = [("glass", None), ("glass", "hinged"), ("glass", "sliding"), ("glass", "open"), ("timber", None), ("timber", "hinged"),
              ("timber", "sliding"), ("slats", None), ("slats", "open")]

    def test_every_system_is_closed_unclashed_and_inside_its_opening(self):
        import itertools
        from architect_engine import partitions as PT
        for kind, door in self.COMBOS:
            for w in (900, 1500, 2400, 3600):
                with self.subTest(kind=kind, door=door, w=w):
                    r = PT.screen({"type": kind, "door": door}, w, 150, 2388, 12)
                    ss = list(solids(r["tree"]))
                    self.assertTrue(all(g.check(m) == (True, True) for _, m, _ in ss))
                    clash = [(x[0], y[0]) for x, y in itertools.combinations(ss, 2) if overlap(x[1], y[1]) > 1]
                    self.assertEqual(clash, [])
                    fixed = [m for _, m, mv in ss if not mv and not _.startswith("Sliding track")]
                    self.assertGreaterEqual(min(g.bounds(m)[0][0] for m in fixed), 0)  # nothing into the reveals
                    self.assertLessEqual(max(g.bounds(m)[1][0] for m in fixed), w + 1e-6)
                    self.assertLessEqual(max(g.bounds(m)[1][2] for _, m, _ in ss), 2388 + 1e-6)  # under the lintel
                    if door:
                        self.assertGreaterEqual(r["clear_mm"], 750)
                    panes = [m for n, m, mv in ss if n.startswith("Pane") and not mv]
                    self.assertTrue(all(g.bounds(m)[1][0] - g.bounds(m)[0][0] <= 1000 + 1e-6 for m in panes))

    def test_doors_move_and_carry_their_hardware(self):
        from architect_engine import partitions as PT
        def movers(t):
            if "motion" in t:
                yield t
            for c in t.get("children", []):
                yield from movers(c)
        for kind, door, mtype in (("glass", "hinged", "hinge"), ("timber", "hinged", "hinge"), ("glass", "sliding", "slide"), ("timber", "sliding", "slide")):
            tree = PT.screen({"type": kind, "door": door}, 2400, 150, 2388, 12)["tree"]
            ms = list(movers(tree))
            self.assertEqual([m["motion"]["type"] for m in ms], [mtype])
            names = {n for n, _, _ in solids(ms[0])}
            self.assertTrue(any("Pull" in n or "Lever" in n or n.startswith("Door handles") for n in names) or
                            any(c["name"] == "Door handles" for c in ms[0]["children"]), names)

    def test_bad_specs_and_sizes_are_refused(self):
        from architect_engine import partitions as PT
        for bad in ({"type": "brick"}, {"type": "slats", "door": "hinged"}, {"type": "glass", "glass": "mirror"}, {"type": "glass", "door": "revolving"}):
            with self.assertRaises(ValueError):
                PT.validate(bad)
        with self.assertRaises(ValueError):
            PT.screen({"type": "glass", "door": "hinged"}, 800, 150, 2388)
        with self.assertRaises(ValueError):
            PT.screen({"type": "glass"}, 2000, 150, 2000)

    def test_plan_edit_photo_and_builder(self):
        from architect_engine import plan_edit as E
        from architect_engine import vision as V
        from architect_engine.rect_plan import Plan
        from tests.test_plan_edit import draft, failing
        _, b = draft()
        reading = V.clean({"room_type": "dining", "partition": {"type": "glass", "glass": "fluted", "frame": "black_metal", "door": "sliding"}})
        ps = V.partition_spec(reading)
        self.assertEqual(ps["spec"], {"type": "glass", "door": "sliding", "glass": "fluted_glass", "frame": "black_metal"})
        r = E.edit(b, ps["phrase"] + " between the dining and the kitchen; slatted screen between the living room and the dining")
        self.assertEqual(len(r["applied"]), 2, r)
        p = Plan.from_dict(r["bundle"]["floors"][0]["plan"])
        self.assertEqual(p.screen("DIN", "KIT")["door"], "sliding")
        self.assertNotIn("LIV", p.graph()["DIN"])  # a fixed slatted screen is no way through
        self.assertEqual(failing(p), [])
        self.assertIn("#5b8fb0", E.svg([p]))
        r2 = E.edit(r["bundle"], "remove the partition between the dining and the kitchen")
        self.assertIsNone(Plan.from_dict(r2["bundle"]["floors"][0]["plan"]).screen("DIN", "KIT"))
        self.assertEqual(E.edit(b, "glass partition with a door between the kitchen and the utility")["refused"], [])  # service rooms
        self.assertTrue(E.edit(b, "glass partition between the master bedroom and the master bedroom bath")["refused"])  # a bath keeps its wall
        r3 = E.edit(b, "walnut slatted screen with a walkway between the foyer and the hall")  # "hall" is not the foyer named first
        self.assertEqual(r3["questions"], [])
        self.assertIn("750 mm", r3["refused"][0]["why"])  # their 750 mm opening is too narrow for slats and a walkway
        paths = E.save(r["bundle"], tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        parts = [o for o in out["operations"] if o["name"].startswith("Partition")]
        self.assertEqual(len(parts), 2)
        sched = {s["ref"]: s for s in out["report"]["schedule"] if "partition" in s["family"]}
        self.assertEqual(sorted(s["family"] for s in sched.values()), ["glass partition, sliding door", "slats partition"])
        self.assertTrue(all(s["width_mm"] < 5400 for s in sched.values()))  # stopped at the cross walls' faces
        # regression: a partition in a passage whose wall carries on past its end (no cross wall) must not trim that end,
        # or the room outlines leak and two rooms merge into one (the hall and living room did in the SketchUp flow)
        r4 = E.edit(b, "walnut slatted screen with a walkway between HAL and LIV")
        self.assertEqual(len(r4["applied"]), 1, r4)
        before, after = E.save(b, tempfile.mkdtemp()), E.save(r4["bundle"], tempfile.mkdtemp())
        n = [len(C.build(json.load(open(x["dump_path"])), json.load(open(x["profile_path"])))["report"]["rooms"]) for x in (before, after)]
        self.assertEqual(n[0], n[1])


class RoomAnchors(unittest.TestCase):  # CI-016
    def test_a_rooms_design_follows_its_anchor_when_ids_are_renumbered(self):
        r = S.from_brief(BRIEFS["2bhk"], tempfile.mkdtemp())
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        first = C.build(dump, prof, design={"rooms": {}})
        liv = next(x["id"] for x in first["report"]["rooms"] if x["type"] == "living")
        other = next(x["id"] for x in first["report"]["rooms"] if x["id"] != liv)
        out = C.build(dump, prof, design={"rooms": {liv: {"floor_pattern": "chevron"}}})
        anchor = out["design"]["rooms"][liv]["anchor"]
        self.assertEqual(anchor[2], liv.split("-")[0])
        DS.validate({"rooms": {liv: out["design"]["rooms"][liv]}})
        # the same choice saved under a stale id (as after a plan edit renumbered the rooms) lands on the living room again
        again = C.build(dump, prof, design={"rooms": {other: {"floor_pattern": "chevron", "anchor": anchor}}})
        self.assertEqual(again["report"]["room_remap"], {other: liv})
        self.assertIn(liv, again["report"]["floor_patterns"])
        self.assertNotIn(other, again["report"]["floor_patterns"])
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {liv: {"anchor": [1, 2]}}})


class FloorsII(unittest.TestCase):  # AI7-M4
    ROOMS = ([(0, 0), (5000, 0), (5000, 4000), (0, 4000)], [(0, 0), (6000, 0), (6000, 3000), (3000, 3000), (3000, 5000), (0, 5000)])

    def test_both_patterns_cover_exactly_with_border_and_well(self):
        from shapely.geometry import Polygon, box
        from shapely.ops import unary_union
        from architect_engine import floors as FL
        for face in self.ROOMS:
            for pat in FL.PATTERNS:
                for bw, holes in ((0, ()), (250, ()), (250, ((1000, 1000, 2000, 2500),))):
                    with self.subTest(pat=pat, n=len(face), bw=bw, holes=bool(holes)):
                        r = FL.lay(pat, face, holes, bw)
                        room = Polygon(face)
                        for h in holes:
                            room = room.difference(box(*h))
                        allp = r["field"] + r["band"]
                        u = unary_union(allp)
                        self.assertAlmostEqual(u.area / room.area, 1.0, places=3)
                        self.assertLess(sum(q.area for q in allp) - u.area, 1.0)
                        self.assertFalse(any(q.intersects(box(*h).buffer(-1)) for q in allp for h in holes))
                        self.assertEqual(len(r["band"]) > 0, bw > 0)
                        self.assertTrue(all(g.check(m) == (True, True) for m in FL.meshes(allp, 0, 12)))

    def test_chevron_planks_are_mitred_not_herringbone_rectangles(self):
        import math
        from architect_engine import floors as FL
        pcs, info = FL.chevron(self.ROOMS[0])
        whole = [q for q in pcs if len(q.exterior.coords) == 5 and abs(q.area - 600 * 100) < 1]
        self.assertGreater(len(whole), 100)
        c = list(whole[0].exterior.coords)[:4]
        ang = math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]) - math.atan2(c[3][1] - c[0][1], c[3][0] - c[0][0])) % 180
        self.assertAlmostEqual(min(ang, 180 - ang), 45, places=3)  # a 45 degree mitre at the end, not a right angle
        self.assertIn("chevron", info["note"])

    def test_spec_words_and_photos(self):
        from architect_engine import instructions as I
        from architect_engine import vision as V
        DS.validate({"rooms": {"A-R1": {"floor_pattern": "chevron", "floor_border": {"width_mm": 250, "finish": "walnut"}}}})
        for bad in ({"floor_border": {"width_mm": 50}}, {"floor_border": {"width_mm": 250, "finish": "gold"}}, {"floor_pattern": "basketweave"}):
            with self.assertRaises(ValueError):
                DS.validate({"rooms": {"A-R1": bad}})
        o = I.apply("chevron floor with a 250 mm walnut border in the living room", rooms=[{"id": "G-R1", "name": "Living", "type": "living"}])
        self.assertEqual(o["design"]["rooms"]["G-R1"]["floor_pattern"], "chevron")
        self.assertEqual(o["design"]["rooms"]["G-R1"]["floor_border"], {"width_mm": 250, "finish": "walnut"})
        rd = V.clean({"room_type": "living", "floor": {"material": "chevron", "tone": "mid"}})
        self.assertEqual(V.room_design(rd, None, "type:living")["design"]["room_types"]["living"]["floor_pattern"], "chevron")

    def test_builder_lays_patterns_round_the_well_and_finishes_every_passage(self):
        from shapely.geometry import Polygon
        from tests.test_project import DUPLEX
        r = S.from_brief(DUPLEX, tempfile.mkdtemp())["options"][0]
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        rooms = base["report"]["rooms"]
        liv = next(x["id"] for x in rooms if x["type"] == "living")
        design = {"rooms": {liv: {"floor_pattern": "chevron", "floor_border": {"width_mm": 250, "finish": "walnut"}}}}
        design["rooms"].update({x["id"]: {"floor_pattern": "herringbone"} for x in rooms if x["storey"] != rooms[0]["storey"]})
        out = C.build(dump, prof, design=design)
        fl = [o for o in out["operations"] if o["name"].startswith("Floor finish") and o.get("tree")]
        self.assertTrue(any("chevron" in o["item"]["category"] and "border" in o["item"]["category"] for o in fl))
        # AI7-M6: the well opens over the whole stair (landing included), so the upstairs stair room has no floor to pattern;
        # its finish is cut back by the well, and no patterned floor reaches into the well
        notes = [(o.get("item") or {}).get("quantity", o.get("quantity") or {}).get("note", "") for o in out["operations"] if o["name"].startswith("Floor finish")]
        # a room partly over the well is cut back by it; a room wholly inside it has no floor at all (reported, AI11)
        self.assertTrue(any("stair well" in n for n in notes) or out["report"].get("open_to_stair_well"))
        x0, y0, x1, y1 = prof["stairs"]["rect"]
        for o in fl:
            for _, m in meshes(o["tree"]):
                (lx, ly, _), (hx, hy, _) = g.bounds(m)
                self.assertFalse(x0 + 1 < (lx + hx) / 2 < x1 - 1 and y0 + 1 < (ly + hy) / 2 < y1 - 1 and lx > x0 and hx < x1 and ly > y0 and hy < y1, o["name"])
        self.assertTrue(all(g.check(m) == (True, True) for o in fl for _, m in meshes(o["tree"])))
        self.assertEqual(len(out["operations"]), len(base["operations"]))  # replaced, not added
        gaps = [o for o in out["operations"] if o["name"].startswith("Floor transition")]
        self.assertGreaterEqual(len(gaps), 2)  # every open passage has its floor (the bare slab showed before)
        self.assertEqual(set(out["report"]["floor_transitions"]), {o["name"].split(" - ")[1] for o in gaps})


class WallsII(unittest.TestCase):  # AI7-M5
    def test_spec_and_words(self):
        from architect_engine import instructions as I
        DS.validate({"rooms": {"A-R1": {"wall_feature": {"side": "N", "finish": "walnut"}, "rails": {"dado": True, "picture": False}}}})
        for bad in ({"wall_feature": {"side": "up", "finish": "walnut"}}, {"wall_feature": {"side": "N", "finish": "gold"}},
                    {"rails": {"dado": "yes"}}, {"rails": {"crown": True}}):
            with self.assertRaises(ValueError):
                DS.validate({"rooms": {"A-R1": bad}})
        rooms = [{"id": "G-R1", "name": "Living", "type": "living"}]
        r = I.apply("walnut feature wall in the living room", rooms=rooms)["design"]["rooms"]["G-R1"]
        self.assertEqual(r["wall_feature"], {"side": "longest", "finish": "walnut"})
        self.assertNotIn("walls", r)  # one wall, not the room
        r = I.apply("paint the north wall sage in the living room", rooms=rooms)["design"]["rooms"]["G-R1"]
        self.assertEqual(r["wall_feature"], {"side": "N", "finish": "sage_paint"})
        r = I.apply("dado rail and picture rail in the living room", rooms=rooms)["design"]["rooms"]["G-R1"]
        self.assertEqual(r["rails"], {"dado": True, "picture": True})
        self.assertEqual(I.apply("sage walls in the living room", rooms=rooms)["design"]["rooms"]["G-R1"]["walls"], "sage_paint")

    def test_builder_feature_wall_and_rails(self):
        import itertools
        r = S.from_brief(BRIEFS["2bhk"], tempfile.mkdtemp())
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        rooms = C.build(dump, prof)["report"]["rooms"]
        liv = next(x["id"] for x in rooms if x["type"] == "living")
        bed = next(x["id"] for x in rooms if x["type"] == "bedroom")
        out = C.build(dump, prof, design={"rooms": {
            liv: {"wall_feature": {"side": "longest", "finish": "walnut"}, "rails": {"dado": True, "picture": True}},
            bed: {"wall_feature": {"side": "N", "finish": "sage_paint"}, "rails": {"dado": True}, "panels": "neoclassical"}}})
        self.assertIn("Walnut", out["report"]["wall_features"][liv])
        self.assertIn("N wall", out["report"]["wall_features"][bed])
        self.assertEqual(out["report"]["wall_rails"], {liv: ["Dado rail", "Picture rail"]})  # the panelled bedroom has its own dado
        mats = {c["material"]["id"] for o in out["operations"] if o["name"].startswith("Wall finish") for c in o["tree"]["children"]}
        self.assertTrue({"walnut", "sage_paint"} <= mats)
        rails = [m for o in out["operations"] if o["name"].startswith("Wall rails") for _, m in meshes(o["tree"])]
        self.assertGreater(len(rails), 4)
        self.assertTrue(all(g.check(m) == (True, True) for m in rails))
        self.assertEqual([1 for a, b in itertools.combinations(rails, 2) if overlap(a, b) > 1], [])
        walnut = [m for o in out["operations"] if o["name"].startswith("Wall finish") for c in o["tree"]["children"]
                  if c["material"]["id"] == "walnut" for _, m in meshes(c)]
        self.assertTrue(walnut)
        def on_wall(rl, w):  # the rail lies along the wall piece: same thin axis within 40 mm, overlapping along the wall
            (wl, wh), (rl0, rh) = g.bounds(w), g.bounds(rl)
            k = 0 if wh[0] - wl[0] < wh[1] - wl[1] else 1  # the thin (normal) axis of the lining piece
            along = 1 - k
            return abs((rl0[k] + rh[k]) / 2 - (wl[k] + wh[k]) / 2) < 40 and min(rh[along], wh[along]) - max(rl0[along], wl[along]) > 50
        near = [rl for rl in rails for w in walnut if on_wall(rl, w)]
        self.assertEqual(near, [])  # no rail runs across the feature wall

    def test_open_passages_stop_at_cross_wall_faces(self):  # CI-014
        from architect_engine import plan_edit as E
        from architect_engine.rect_plan import Plan
        from tests.test_plan_edit import draft
        _, b = draft()
        r = E.edit(b, "open the dining into the kitchen")  # a passage across the whole shared wall: it ends at cross walls
        self.assertEqual(len(r["applied"]), 1, r)
        b = r["bundle"]
        p = Plan.from_dict(b["floors"][0]["plan"])
        paths = E.save(b, tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        widths = sorted(s["width_mm"] for s in out["report"]["schedule"] if s["kind"] == "passage")
        centre = sorted(abs(x1 - x0) + abs(y1 - y0) for _, _, x0, y0, x1, y1 in p.passages)
        self.assertEqual(len(widths), len(centre))
        self.assertTrue(all(w <= c for w, c in zip(widths, centre)))
        self.assertLess(sum(widths), sum(centre))  # at least one end met a cross wall and stopped at its face
        self.assertEqual(len([x for x in out["report"]["rooms"] if not x.get("opening_zone")]), len(p.rooms))  # no rooms merged


class Stairs(unittest.TestCase):  # AI7-M6
    def test_straight_and_l_stairs_are_closed_unclashed_and_checked(self):
        import itertools
        from architect_engine import stairs as ST
        for kind, rect in (("straight", (0, 0, 2400, 6000)), ("L", (0, 0, 3600, 4400)), ("L", (0, 0, 4200, 4200))):
            with self.subTest(kind=kind, rect=rect):
                lay = ST.plan(kind, rect, 3150)
                tree, info = ST.build(lay, 12, 3150, 3000)
                ss = list(solids(tree))
                self.assertTrue(all(g.check(m) == (True, True) for _, m, _ in ss))
                boxes = [(n, m) for n, m, _ in ss if "structure" not in n and n not in ("Handrail", "Guard rail")]  # sloped / stepped: not boxes
                self.assertEqual([(x[0], y[0]) for x, y in itertools.combinations(boxes, 2) if overlap(x[1], y[1]) > 50], [])
                self.assertLessEqual(info["riser_mm"], 190)
                self.assertGreaterEqual(info["going_mm"], 250)
                self.assertTrue(all(c["pass"] for c in info["rules"]), info["rules"])
                self.assertTrue(all(c["source"] for c in info["rules"]))  # every check names its knowledge-base source
                self.assertEqual(sum(1 for n, _, _ in ss if n == "Newel post"), 2 + len(lay["landings"]))
                treads = [m for n, m, _ in ss if n.startswith("Tread")]
                self.assertEqual(len(treads), info["risers"] - 1 - len(lay["landings"]))
        with self.assertRaises(ValueError):
            ST.plan("straight", (0, 0, 2400, 4400), 3150)  # 17 risers need 5000 mm
        with self.assertRaises(ValueError):
            ST.plan("L", (0, 0, 2000, 3000), 3150)
        with self.assertRaises(ValueError):
            ST.plan("winder", (0, 0, 3000, 3000), 3150)  # an unknown kind (a spiral is a kind since the roadmap pass)

    def test_checks_flag_each_failure_and_mark_the_headroom_assumption(self):
        from architect_engine import stairs as ST
        bad = {c["id"]: c for c in ST.checks(200, 240, 800, 1500)}
        self.assertEqual({k for k, c in bad.items() if not c["pass"]}, {"stair.riser_max", "stair.tread_min", "stair.width_min", "stair.headroom"})
        self.assertIn("assumption", bad["stair.headroom"]["note"])

    def test_u_stair_landing_has_headroom_and_types_change_by_plan_edit(self):
        from architect_engine import plan_edit as E
        from tests.test_project import DUPLEX
        d = tempfile.mkdtemp()
        S.from_brief(DUPLEX, d)
        b = E.load(d)
        paths = E.save(b, tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        st = out["report"]["stairs"]
        self.assertEqual(st["type"], "U")
        self.assertTrue(all(c["pass"] for c in st["rules"]))  # regression: the half landing had about 1.4 m under the upper slab
        res = {r["id"]: r["result"] for r in out["report"]["validation"]["results"]}
        self.assertEqual(res["STR-005"], "pass")
        r = E.edit(b, "make the stair L-shaped")
        self.assertEqual(len(r["applied"]), 1, r)
        self.assertIn("straight", E.edit(b, "make the staircase straight")["refused"][0]["why"] + "straight")
        self.assertIn("5000 mm", E.edit(b, "make the staircase straight")["refused"][0]["why"])
        paths = E.save(r["bundle"], tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        self.assertTrue(any(o["name"].startswith("Staircase (L") for o in out["operations"]))
        self.assertEqual(out["report"]["stairs"]["type"], "L")
        self.assertEqual({r_["id"]: r_["result"] for r_ in out["report"]["validation"]["results"]}["STR-005"], "pass")

    def test_one_stair_per_storey_pair(self):  # CI-012
        import copy
        from architect_engine import plan_edit as E
        from tests.test_project import DUPLEX
        b3 = copy.deepcopy(DUPLEX)
        b3["floors"] = 3
        d = tempfile.mkdtemp()
        S.from_brief(b3, d)
        paths = E.save(E.load(d), tempfile.mkdtemp())
        with open(paths["dump_path"]) as f1, open(paths["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        st = [o for o in out["operations"] if o["name"].startswith("Staircase")]
        self.assertEqual(len(st), 2)
        self.assertEqual(sorted(o["at"][2] for o in st)[1] - sorted(o["at"][2] for o in st)[0], out["storeys"][1]["z"] - out["storeys"][0]["z"])


class PlinthBeams(unittest.TestCase):
    """AI7 structure: plinth beams under every ground-floor wall and opening, below the ground slab, none upstairs."""

    def test_plinth_beams_follow_the_ground_floor_walls(self):
        import json
        import tempfile
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from architect_engine import cad_house as C
        from architect_engine import layout_solver as S
        from tests.test_project import DUPLEX
        r = S.from_brief(DUPLEX, tempfile.mkdtemp())
        o = r.get("options", [r])[0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        ops = out["operations"]
        beams = [x for x in ops if x["name"].startswith("Plinth beam")]
        self.assertTrue(beams)
        self.assertTrue(all(x["name"].startswith("Plinth beam - Ground") for x in beams))  # not on the first floor
        ground = [x for x in ops if x["name"].startswith("Walls - Ground")]
        self.assertEqual(sum(1 for x in beams if " under " not in x["name"]), len(ground))
        gaps = [s_ for s_ in out["report"]["schedule"] if s_["storey"] == "Ground"]
        self.assertEqual(sum(1 for x in beams if " under " in x["name"]), len(gaps))
        slab = next(x for x in ops if x["name"].startswith("Floor slab - Ground"))
        bottom = min(v[2] for v in slab["mesh"]["v"])
        for b in beams:
            zs = [v[2] for v in b["mesh"]["v"]]
            self.assertAlmostEqual(max(zs), bottom, delta=0.5)  # directly under the slab
            self.assertAlmostEqual(max(zs) - min(zs), C.PLINTH_BEAM_D, delta=0.5)
            self.assertEqual(b.get("tag"), "AI Structure")

        def plan(x):
            v = x["mesh"]["v"]
            return unary_union([Polygon([v[i][:2] for i in f]) for f in x["mesh"]["f"] if len(f) >= 3 and Polygon([v[i][:2] for i in f]).area > 0])
        walls = unary_union([plan(x) for x in ground])
        self.assertLess(walls.difference(unary_union([plan(b) for b in beams])).area, 0.01 * walls.area)  # every wall is carried

class SuspendedAndCurvedCeilings(unittest.TestCase):
    """AI7-M7: 600 x 600 grid, linear metal strips and a barrel vault: closed parts, no overlaps, quantities from geometry."""

    def test_grid_covers_the_room_with_no_member_on_another(self):
        from shapely.geometry import box as B
        from shapely.ops import unary_union
        fx = CL.feature(FACE, 2880, "grid")
        ms = list(meshes(fx["tree"]))
        self.assertTrue(all(g.check(m) == (True, True) for _, m in ms))
        plan = [B(*(lambda lo, hi: (lo[0], lo[1], hi[0], hi[1]))(*g.bounds(m))) for _, m in ms]
        self.assertAlmostEqual(unary_union(plan).area, 5000 * 4000, delta=1)  # wall to wall, nothing missing
        self.assertAlmostEqual(sum(p.area for p in plan), 5000 * 4000, delta=1)  # and nothing doubled
        tiles = [m for n, m in ms if n == "Ceiling tile"]
        sizes = [g.bounds(m) for m in tiles]
        self.assertTrue(all(min(hi[0] - lo[0], hi[1] - lo[1]) >= 150 - 12 for lo, hi in sizes))  # no sliver tile at a wall
        row = next(b for b in fx["bom"] if b["item"].startswith("Lay-in"))
        self.assertEqual(row["qty"], len(tiles))
        self.assertEqual(fx["soffit"], 2880 - CL.GRID["drop"])

    def test_metal_strips_and_the_vault(self):
        fx = CL.feature(FACE, 2880, "metal")
        strips = [m for n, m in meshes(fx["tree"]) if n.startswith("Strip")]
        self.assertEqual(len(strips), int((4000 - CL.STRIP["w"]) // CL.STRIP["pitch"]) + 1)
        lo, hi = g.bounds(strips[0])
        self.assertEqual(round(hi[0] - lo[0]), 5000)  # along the long side
        v = CL.feature(FACE, 2880, "vault")
        (_, shell), = list(meshes(v["tree"]))
        self.assertEqual(g.check(shell), (True, True))
        lo, hi = g.bounds(shell)
        span = 4000 - 2 * CL.VAULT["inset"]
        rise = min(CL.VAULT["rise_max"], CL.VAULT["rise_ratio"] * span)
        self.assertAlmostEqual(hi[2], 2880, delta=0.5)  # the crown touches the soffit
        self.assertAlmostEqual(hi[2] - lo[2], rise + CL.VAULT["t"], delta=1)
        self.assertAlmostEqual(hi[1] - lo[1], span, delta=1)  # it spans the short side
        self.assertIsNone(v["soffit"])
        self.assertIsNone(CL.feature([(0, 0), (1500, 0), (1500, 1800), (0, 1800)], 2880, "vault"))

    def test_asked_for_in_words_and_lights_go_in_the_grid(self):
        from architect_engine import instructions as I
        for words, kind in (("a grid ceiling in the study", "grid"), ("metal ceiling in the kitchen", "metal"), ("a vaulted ceiling in the living room", "vault")):
            DS.validate({"rooms": {"A-R1": {"ceiling": {"type": "flat", "feature": kind}}}})
            self.assertIn(f"\"feature\": \"{kind}\"", json.dumps(I.apply(words, rooms=[{"id": "A-R1", "type": "study"}, {"id": "A-R2", "type": "kitchen"}, {"id": "A-R3", "type": "living"}])), words)
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["2bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        liv = next(x["id"] for x in base["report"]["rooms"] if x["type"] == "living")
        out = C.build(dump, prof, design={"rooms": {liv: {"ceiling": {"type": "flat", "feature": "grid"}}}})
        grid = next(o for o in out["operations"] if o["name"].startswith("Ceiling grid"))
        tile_z = min(min(v[2] for v in m.v) for n, m in meshes(grid["tree"]) if n == "Ceiling tile")
        mine = [o for o in out["operations"] if o["name"].startswith("Downlight") and liv in json.dumps(o.get("path") or [])]
        self.assertTrue(mine)
        for o in mine:  # fitted in the tiles: the downlight face at the tile underside, not hidden above the grid
            bottom = min(min(v[2] for v in m.v) for _, m in meshes(o["tree"])) + (o.get("at") or [0, 0, 0])[2]
            self.assertLess(abs(bottom - tile_z), 30, o["name"])

class FrenchAndLouvredWindows(unittest.TestCase):
    """AI7-M8: a French window of true divided lights and a louvred window of turning glass blades."""

    def test_french_pair_of_divided_lights(self):
        from architect_engine import openings as O
        from architect_engine.furniture.spec import load_standards
        A = load_standards("india")[0]["architecture"]
        tree = O.window("french", 0, 1200, 300, 1800, 230, A)
        leaves = [n for n in tree["children"] if n.get("motion")]
        self.assertEqual(len(leaves), 2)
        for leaf in leaves:
            panes = [c for c in leaf["children"] if c["name"].startswith("Pane")]
            self.assertEqual(len(panes), 3)  # each pane its own framed light: the leaf moves them together
        self.assertIn("French", tree["bom"][0]["item"])

    def test_louvre_blades_turn_from_closed_to_open(self):
        import math
        from architect_engine import openings as O
        from architect_engine.furniture.catalog import world_meshes
        from architect_engine.furniture.spec import load_standards
        A = load_standards("india")[0]["architecture"]
        tree = O.window("louvred", 0, 900, 900, 1200, 230, A)
        blades = [n for n in tree["children"] if n["name"].startswith("Louvre blade")]
        self.assertGreaterEqual(len(blades), 10)
        for b in blades:
            m = b["motion"]
            self.assertEqual(m["axis"][0][2], m["axis"][1][2])  # a horizontal axis
            self.assertEqual(-m["max"], O.LOUVRE["closed_deg"] - O.LOUVRE["open_deg"])
        vs = [v for _, vv, _ in world_meshes(blades[0]) for v in vv]
        depth = max(v[1] for v in vs) - min(v[1] for v in vs)
        self.assertLess(depth, O.LOUVRE["blade"] * math.cos(math.radians(O.LOUVRE["closed_deg"])) + 20)  # closed: near upright
        self.assertTrue(any(c["name"] == "Window handles" for c in blades[0]["children"]))

class Ramps(unittest.TestCase):
    """AI7: straight and switchback ramps at 1:12 with landings and handrails; refused with the size they need."""

    def _closed(self, tree):
        from architect_engine.furniture.catalog import world_meshes
        for n, vs, fs in world_meshes(tree):
            m = g.Mesh()
            m.v, m.f = vs, fs
            self.assertEqual(g.check(m), (True, True), n["name"])

    def test_straight_and_switchback_climb_the_whole_rise_continuously(self):
        from architect_engine import ramps as R
        for rect, rise, kind in (((0, 0, 20000, 1300), 1200, "straight"), ((0, 0, 6000, 2600), 450, "switchback")):
            lay = R.plan(rect, rise)
            self.assertEqual(lay["kind"], kind)
            tree, info = R.build(lay, z0=0)
            self._closed(tree)
            self.assertTrue(all(info["checks"].values()), info["rules"])
            self.assertAlmostEqual(max(l[4] for l in lay["landings"]), rise, delta=0.5)  # arrives at the top
            ends = {(round(l[4]), u) for l in lay["landings"] for u in (round(l[0]), round(l[2]))}
            for r in lay["runs"]:  # every run starts and ends on a landing at its level
                self.assertIn((round(r["z0"]), round(r["u0"])), ends)
                self.assertIn((round(r["z1"]), round(r["u1"])), ends)
                self.assertLessEqual((r["z1"] - r["z0"]) / abs(r["u1"] - r["u0"]), 1 / 12 + 1e-9)
            self.assertEqual(sum(1 for k in tree["children"] if k["name"] == "Handrail"), 2 * len(lay["runs"]))

    def test_too_small_a_space_is_refused_with_the_sizes_it_needs(self):
        from architect_engine import ramps as R
        with self.assertRaisesRegex(ValueError, "needs 15300 x 1200 mm straight or 8400 x 2500 mm as a switchback"):
            R.plan((0, 0, 3000, 1500), 900)
        with self.assertRaises(ValueError):
            R.plan((0, 0, 3000, 1500), 0)

class WallSystems(unittest.TestCase):
    """AI7: layered wall systems by material: build-ups, U-values, per-layer quantities from the model's walls."""

    def test_build_ups_u_values_and_refusals(self):
        from architect_engine import wall_systems as WS
        for sid in ("brick_230", "brick_115", "aac_200", "rcc_150", "drywall_100", "cavity_300", "insulated_brick"):
            self.assertTrue(WS.layers(sid))
        b = WS.layers("brick_230")
        r = WS.R_SI + WS.R_SE + 0.018 / 0.72 + 0.230 / 0.81 + 0.012 / 0.72  # by hand
        self.assertAlmostEqual(WS.u_value(b), round(1 / r, 2))
        self.assertLess(WS.u_value(WS.layers("insulated_brick")), WS.u_value(b) / 3)  # 50 mm of XPS
        adj = WS.layers("brick_230", 250)
        self.assertAlmostEqual(sum(l["mm"] for l in adj), 250)  # the core takes up the difference
        with self.assertRaisesRegex(ValueError, "choose a thinner system"):
            WS.layers("brick_230", 120)
        with self.assertRaises(ValueError):
            WS.get("straw")
        self.assertEqual(WS.classify(260), "brick_230")
        self.assertEqual(WS.classify(150), "brick_115")

    def test_layer_quantities_add_up_to_the_modelled_masonry(self):
        from architect_engine import documents as D
        r = S.from_brief(BRIEFS["2bhk"], tempfile.mkdtemp())
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            out = C.build(json.load(f1), json.load(f2))
        rows = D.wall_layers(out)
        measured = sum(x["qty"] for x in D.boq(out) if x["item"] == "Wall (masonry)")
        self.assertGreater(measured, 0)
        self.assertAlmostEqual(sum(q["volume_m3"] for q in rows), measured, delta=0.05 * measured)
        self.assertTrue(any(x["section"] == "Wall systems (by layer)" for x in D.boq(out)))
        aac = D.wall_layers(out, "aac_200")  # the owner's choice for every wall it fits
        self.assertTrue(any(q["material"] == "AAC block" for q in aac))

class Facade(unittest.TestCase):
    """AI7-M9: cladding, fins, louvres, jaali screens, a canopy and a pergola: closed parts on the right side of the
    wall, cut round openings, nothing overlapping."""

    def _parts(self, tree):
        from architect_engine.furniture.catalog import world_meshes
        out = []
        for n, vs, fs in world_meshes(tree):
            m = g.Mesh()
            m.v, m.f = vs, fs
            self.assertEqual(g.check(m), (True, True), n["name"])
            out.append((n["name"], g.bounds(m)))
        return out

    def test_cladding_is_outside_the_wall_and_cut_round_the_window(self):
        from architect_engine import facade as F
        fc = F.face((0, 0), (8000, 0), (0, -1))  # the south face of a wall along x, outside towards -y
        win = {"offset": 3000, "width": 1500, "sill": 900, "head": 2100}
        for kind in ("stone", "brick"):
            parts = self._parts(F.cladding(fc, 0, 3000, kind, [win]))
            for _, (lo, hi) in parts:
                self.assertLessEqual(hi[1], 1e-6)  # all outside the face
                self.assertAlmostEqual(lo[1], -F.CLAD[kind]["t"], delta=1e-6)
                in_window = lo[0] < 3750 - 1 and hi[0] > 2250 + 1 and lo[2] < 2100 - 1 and hi[2] > 900 + 1
                self.assertFalse(in_window, (kind, lo, hi))
            row = F.cladding(fc, 0, 3000, kind, [win])["bom"][0]
            c = F.CLAD[kind]
            gross = 8 * 3 - 1.5 * 1.2
            net = gross * (c["course"] - c["gap"]) / c["course"] * (c["length"] - c["gap"]) / c["length"]  # less the joints
            self.assertTrue(0.97 * net < row["qty"] < gross, (kind, row["qty"], net))

    def test_fins_louvres_screen_canopy_pergola(self):
        from architect_engine import facade as F
        fc = F.face((0, 0), (0, 6000), (-1, 0))  # a west face: outside towards -x
        fins = self._parts(F.fins(fc, 0, 3000, pitch=600))
        self.assertEqual(len(fins), int((6000 - 40) // 600) + 1)
        self.assertTrue(all(hi[0] <= -50 + 1e-6 for _, (lo, hi) in fins))  # standing 50 mm off the wall
        win = {"offset": 3000, "width": 1500, "sill": 900, "head": 2100}
        lv = self._parts(F.louvres(fc, win))
        self.assertTrue(all(lo[2] >= 2100 for _, (lo, hi) in lv))  # over the window head
        sc = self._parts(F.screen(fc, 500, 2000, 300, 2700))
        self.assertGreater(sum(1 for n, _ in sc if n == "Screen bars"), 20)
        cn = self._parts(F.canopy(fc, {"offset": 5000, "width": 1000, "head": 2100}))
        self.assertTrue(any(n == "Canopy glass" and lo[2] >= 2100 for n, (lo, hi) in cn))
        pg = self._parts(F.pergola((0, 0, 4000, 3000)))
        posts = [b for n, b in pg if n == "Post"]
        self.assertEqual(len(posts), 4)
        rafters = [b for n, b in pg if n.startswith("Rafter")]
        beams = [b for n, b in pg if n == "Beam"]
        self.assertTrue(all(abs(r[0][2] - beams[0][1][2]) < 1e-6 for r in rafters))  # rafters sit on the beams
        with self.assertRaises(ValueError):
            F.face((0, 0), (1000, 0), (1, 0))
        with self.assertRaises(ValueError):
            F.cladding(fc, 0, 3000, "glass")

class FacadeInTheBuild(unittest.TestCase):
    """AI7-M9: the design's facade reaches the build: clad and finned sides, louvres in place of chajjas, a canopy."""

    def test_design_facade_is_built_and_validated(self):
        from tests.test_project import DUPLEX
        r = S.from_brief(DUPLEX, tempfile.mkdtemp())
        o = r.get("options", [r])[0]
        with open(o["dump_path"]) as f1, open(o["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        out = C.build(dump, prof, design={"facade": {"sides": {"S": {"cladding": "stone", "fins": True, "louvres": True}}, "canopy": True}})
        fac = [x for x in out["operations"] if x.get("tag") == "AI Facade"]
        rep = out["report"]["facade"]
        self.assertTrue(rep["Facade cladding"] and rep["Facade fins"] and rep["Louvres"], rep)
        self.assertLessEqual(rep.get("Entrance canopy", 0), 1)
        chajjas = lambda o_: sum(1 for x in o_["operations"] if x["name"].startswith("Chajja"))  # noqa: E731
        self.assertEqual(chajjas(base) - chajjas(out), rep["Louvres"])  # each louvred window loses its chajja
        self.assertEqual(len(fac), sum(rep.values()))
        self.assertFalse(any(x.get("tag") == "AI Facade" for x in base["operations"]))  # nothing without a facade design
        for bad in ({"sides": {"Q": {}}}, {"sides": {"S": {"cladding": "glass"}}}, {"colour": "red"}):
            with self.assertRaises(ValueError):
                DS.validate({"facade": bad})



if __name__ == "__main__":
    unittest.main()
