"""The "Beige glass-wardrobe bedroom" recipe (reference 39): generators close, the wall adapts to the span, names never read as structure."""
import math
import unittest

from architect_engine import arch_treatments as AT
from architect_engine import bedroom_furn as BF
from architect_engine import bedroom_room as BR
from architect_engine import bedroom_suite as BS
from architect_engine.furniture import geom as g
from architect_engine.furniture import parts as P


def audit(node):
    """(faces, [names of meshes that are not closed and outward])."""
    bad, faces = [], 0
    for n, _ in P.walk(node):
        for m in n["meshes"]:
            mm = g.Mesh()
            mm.v, mm.f = m["v"], m["f"]
            faces += len(m["f"])
            if g.check(mm) != (True, True):
                bad.append(n["name"])
    return faces, bad


def names(node):
    return [n["name"] for n, _ in P.walk(node)]


class Generators(unittest.TestCase):
    def test_every_generator_is_closed_and_outward(self):
        for label, tree in (("bed", BF.platform_bed()), ("bedside", BF.bedside_drum()), ("bust", BF.bust_block()), ("bench", BF.bench_oval()),
                            ("rug", BF.rug_ribbed(2400, 2000)), ("ac", BF.split_ac()), ("loop", BF.loop_pendant()), ("globes", BF.globe_string()),
                            ("swirl", BS.swirl_panel()), ("grid", BS.flat_panel_grid(3000, 2900)), ("strips", BS.bronze_mirror_strips(2900)),
                            ("mirror", BS.wall_mirror(3000, 2900)), ("pillar", BS.fabric_pillar(2900)), ("wardrobe", BS.glass_wardrobe_filled(2400, 2900))):
            faces, bad = audit(tree)
            self.assertGreater(faces, 20, label)
            self.assertEqual(bad, [], label)

    def test_bed_has_every_soft_part(self):
        n = names(BF.platform_bed())
        for want in ("Bed tray", "Bed plinth", "Headboard back pad", "Headboard inner pad", "Duvet", "Throw", "Pillow 1", "Pillow 2", "Bolster", "Mattress"):
            self.assertIn(want, n)

    def test_cloth_boundary_smoothing_trims_a_ragged_edge(self):
        import numpy as np
        n = 21  # a flat n x n sheet whose right edge is made ragged
        v = np.array([[i * 10.0 + (7.0 * ((j * 7) % 3 - 1) if i == n - 1 else 0.0), j * 10.0, 0.0] for j in range(n) for i in range(n)])
        f = np.array([t for j in range(n - 1) for i in range(n - 1) for t in ((j * n + i, j * n + i + 1, (j + 1) * n + i), (j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i))])
        out = BF.cloth_smooth_boundary(v, f, iters=30)
        edge = [k for k in range(len(v)) if k % n == n - 1]
        self.assertLess(np.std(out[edge, 0]), np.std(v[edge, 0]) / 2)  # the ragged edge is smoother
        self.assertEqual(out.shape, v.shape)
        self.assertTrue(np.allclose(out[:, 2], 0.0))

    def test_bed_profile_params_default_to_the_old_shape(self):
        base = audit(BF.platform_bed())[0]
        BF.BED.update(tr_lean=0.1, ip_rtr=90.0, p1rot=5.0)  # new profile params change the bed and keep it closed and outward
        try:
            faces, bad = audit(BF.platform_bed())
        finally:
            for k in ("tr_lean", "ip_rtr", "p1rot"):
                BF.BED.pop(k)
        self.assertEqual(bad, [])
        self.assertGreater(faces, 20)
        self.assertEqual(audit(BF.platform_bed())[0], base)

    def test_duvet_has_real_folds(self):
        bedding = next(c for c in BF.platform_bed()["children"] if c["name"] == "Bedding")  # generated fallback inside the kit wrapper
        duv = next(c for c in bedding["children"] if c["name"] == "Duvet")
        zs = [v[2] for v in duv["meshes"][0]["v"]]
        self.assertGreater(max(zs) - min(zs), 120)  # roll over the sides plus folds across the top
        top = sorted({round(z) for z in zs})
        self.assertGreater(len(top), 100)  # many heights: folds are geometry, not a flat sheet

    def test_loop_pendant_has_four_rods_and_two_bars(self):
        n = BF.loop_pendant()
        self.assertEqual(n["light"]["kelvin"], 3000)
        kids = {c["name"]: c for c in n["children"]}
        self.assertEqual(len(kids["Loop rods"]["meshes"]), 4)
        self.assertEqual(len(kids["LED bars"]["meshes"]), 2)

    def test_globe_string_has_five_globes(self):
        glo = next(c for c in BF.globe_string()["children"] if c["name"] == "Opal globes")
        self.assertEqual(len(glo["meshes"]), 5)

    def test_swirl_is_geometry_with_ribbons(self):
        sw = BS.swirl_panel(500, 2700)
        rib = next(c for c in sw["children"] if c["name"] == "Swirl ribbons")
        self.assertGreaterEqual(len(rib["meshes"]), 6)  # smooth contoured ribbons (curved polygons), not raster runs
        self.assertGreater(sum(len(m["f"]) for m in rib["meshes"]), 300)
        from architect_engine.furniture import geom as g
        for m in rib["meshes"]:
            mm = g.Mesh(); mm.v, mm.f = m["v"], m["f"]
            self.assertEqual(g.check(mm), (True, True))  # closed and outward
        xs = [v[0] for m in rib["meshes"] for v in m["v"]]
        self.assertGreaterEqual(min(xs), 0)
        self.assertLessEqual(max(xs), 500)  # the ribbons stay inside the panel

    def test_grid_joints_are_five_mm(self):
        gr = BS.flat_panel_grid(2300, 2900)
        pan = next(c for c in gr["children"] if c["name"] == "Lacquer panels")
        xs = sorted({round(v[0], 1) for m in pan["meshes"] for v in m["v"]})
        gaps = [round(b - a, 1) for a, b in zip(xs, xs[1:]) if 4 < b - a < 7]
        self.assertTrue(gaps and all(abs(x - 5.0) < 0.6 for x in gaps), gaps)

    def test_wardrobe_has_contents_and_shelf_leds(self):
        w = BS.glass_wardrobe_filled(2400, 2900)
        nm = names(w)
        for want in ("Garments", "Folded stacks", "Shelf LED strips", "Drawer fronts", "Hanging rails"):
            self.assertIn(want, nm)

    def test_no_part_reads_as_structure(self):
        trees = [BS.bed_wall(6500, 2900, 2, 3500, 5600)[0], BF.platform_bed(), BF.loop_pendant(), BS.wall_mirror(3000, 2900)]
        for t in trees:
            for nm in names(t):
                self.assertFalse(nm.startswith(("Wall ", "Beam ")), nm)


class WallAdapts(unittest.TestCase):
    def test_full_wall_has_all_zones(self):
        _t, used = BS.bed_wall(6500, 2900, 2, 3500, 5600)
        for want in ("pillar", "glass wardrobe", "swirl", "panel grid", "split AC", "mirror strips", "LED wash"):
            self.assertIn(want, used)

    def test_small_wall_drops_zones_instead_of_squeezing(self):
        _t, used = BS.bed_wall(3600, 2900, 2, 700, 2700)
        self.assertNotIn("glass wardrobe", used)
        self.assertIn("panel grid", used)

    def test_registered_as_a_panelling_style(self):
        self.assertIn(BR.RECIPE, AT.TREATMENTS)
        self.assertEqual(AT.build(BR.RECIPE, 5000, 2900, 2, bed_x0=2300, bed_x1=4200)["name"], "Beige bed wall")


class RoomLevel(unittest.TestCase):
    def test_apply_room_replaces_bed_and_adds_pieces(self):
        from shapely.geometry import Polygon
        from architect_engine.cad_house import place
        from architect_engine.furniture.catalog import generate
        poly = Polygon([(0, 0), (4600, 0), (4600, 4200), (0, 4200)])
        old = generate("bed", {"size": "custom", "mattress_width": 1650, "mattress_length": 1910}, 2)["tree"]
        back = (0, 1)
        bed = place(old, (2300, 3000), back, 0)
        sides = []
        for x in (1250, 3350):
            t = generate("bedside_round", {"width": 480}, 2)["tree"]
            sides.append(place(t, (x, 3900), back, 0))
        ops = []
        notes = BR.apply_room(ops, (0, 0), 0, bed, sides, (-1, 0), back, poly, 2900, place, 2)
        self.assertEqual(bed["name"], "Platform bed")
        got = {o["name"] for o in ops}
        self.assertIn("Pendant - loop", got)
        self.assertIn("Bench - oval boucle", got)
        self.assertEqual(sorted(o["name"] for o in sides), ["Bedside - bust block", "Bedside - round drum with lamp"])
        self.assertTrue(all(not n.startswith("Wall ") for n in got))
        self.assertIsInstance(notes, list)

    def test_finish_room_builds_the_rest_of_the_room(self):
        from architect_engine.cad_house import place
        from architect_engine.furniture.catalog import generate, tree_bounds
        face = [(0, 0), (4600, 0), (4600, 4200), (0, 4200)]
        back = (0, 1)
        bed = place(generate("bed", {"size": "custom", "mattress_width": 1650, "mattress_length": 1910}, 2)["tree"], (2300, 3000), back, 0)
        bed.update({"_zone": (0, 0)})
        sides = []
        for x in (1250, 3350):
            o = place(generate("bedside_round", {"width": 480}, 2)["tree"], (x, 3900), back, 0)
            o["_zone"] = (0, 0)
            sides.append(o)
        junk = {"op": "furniture", "name": "Table lamp", "at": [1250, 3900, 500], "rot": 0, "tree": BF.table_lamp_stone(), "_zone": (0, 0)}
        ops = [bed] + sides + [junk]
        # feature span: the north wall, walking east (u = +x); the room is to its south (nn = -y)
        feature = ((0.0, 4200.0), (1.0, 0.0), (0.0, -1.0), 100.0, 4500.0, 1)
        west = ((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), 100.0, 4100.0, 1)  # west wall, walking north, room to its east
        east = ((4600.0, 0.0), (0.0, 1.0), (-1.0, 0.0), 100.0, 3300.0, 1)  # east wall, shorter
        notes = BR.finish_room(ops, (0, 0), 0.0, 2900.0, feature, [feature, west, east], face, {"ceiling": {"type": "cove"}}, place, 2, tree_bounds, AT.build)
        got = [o["name"] for o in ops]
        self.assertNotIn("Table lamp", got)
        for want in ("Platform bed", "Pendant - loop", "Mirror - full height", "Bench - oval boucle"):
            self.assertIn(want, got)
        self.assertNotIn("Glass wardrobe - side wall", got)  # never a separate side-wall piece: the wardrobe is the return wing inside the bed-wall tree
        self.assertTrue(any(n.startswith("Downlight") for n in got))
        self.assertTrue(all(not n.startswith(("Wall ", "Beam ")) for n in got), got)
        self.assertIsInstance(notes, list)


class SideWallOpenings(unittest.TestCase):
    """Owner rule: never block or move a door, window, wall, beam or column. The wardrobe return, the pillar and its ceiling step give way to them."""
    LEN, H = 6500, 2900

    def _names(self, keepout):
        notes = []
        t, used = BS.bed_wall(self.LEN, self.H, 2, 3500, 5600, keepout=keepout, notes=notes)
        return used, notes

    def test_no_openings_builds_everything(self):
        used, notes = self._names([])
        self.assertIn("glass wardrobe", used)
        self.assertIn("pillar", used)
        self.assertEqual(notes, [])

    # for the 6500 mm wall with the bed at 3500..5600 the return's back plane is x = 1231 (a free-standing return, 460 deep) and the pillar stands at x 2368..2668
    def test_window_inside_the_return_skips_it(self):
        used, notes = self._names([(1100.0, 1700.0, 200.0, 1300.0)])
        self.assertNotIn("glass wardrobe", used)
        self.assertTrue(any("not built" in n for n in notes), notes)

    def test_window_beyond_part_of_the_return_shortens_it(self):
        used, notes = self._names([(1100.0, 1700.0, 1200.0, 2000.0)])
        self.assertIn("glass wardrobe", used)
        self.assertIn("pillar", used)  # the pillar is elsewhere along the wall
        self.assertTrue(any("shortened to 1100" in n for n in notes), notes)

    def test_door_swing_at_the_pillar_skips_pillar_and_step_only(self):
        used, notes = self._names([(2300.0, 2700.0, 2400.0, 3300.0)])  # beyond the pillar's 2183 + 100 margin: clear
        self.assertIn("pillar", used)
        used2, notes2 = self._names([(2300.0, 2700.0, 2000.0, 3000.0)])
        self.assertNotIn("pillar", used2)
        self.assertIn("glass wardrobe", used2)
        self.assertTrue(any("pillar and ceiling step not built" in n for n in notes2), notes2)

    def test_keepouts_from_plan_openings(self):
        # room 0..6500 x 0..4200, bed wall = north (u = +x, room to -y); a window in the west wall at y 3000..3900 (that is 300..1200 from the bed wall)
        face = [(0, 0), (6500, 0), (6500, 4200), (0, 4200)]
        a, u, nn = (0.0, 4200.0), (1.0, 0.0), (0.0, -1.0)
        win = {"width": 900, "kind": "window"}
        door = {"width": 900, "kind": "door"}
        quad_w = [(-120, 3000), (0, 3000), (0, 3900), (-120, 3900)]
        quad_d = [(6500, 100), (6620, 100), (6620, 1000), (6500, 1000)]
        ko = BR.keepouts([win, door], [quad_w, quad_d], a, u, 100.0, nn, face)
        self.assertEqual(len(ko), 2)
        x0, x1, d0, d1 = ko[0]
        self.assertLess(x0, -50)  # touches the wall plane (x = -100 in the span frame)
        self.assertAlmostEqual(d0, 4200 - 3900 - 150, delta=2)
        # the door's swing square reaches 900 into the room
        self.assertLess(ko[1][0], 6400 - 100 - 900 + 300)


class RoomNotes(unittest.TestCase):
    def test_finish_room_keeps_pillar_free_mirror_when_pillar_skipped(self):
        from architect_engine.cad_house import place
        from architect_engine.furniture.catalog import generate, tree_bounds
        from architect_engine import cad_house
        face = [(0, 0), (6500, 0), (6500, 4200), (0, 4200)]
        # no feature wall op in ops: has_w / has_p False -> mirror is the full free side span
        back = (0, 1)
        bed = place(generate("bed", {"size": "custom", "mattress_width": 1650, "mattress_length": 1910}, 2)["tree"], (3250, 3000), back, 0)
        bed["_zone"] = (0, 0)
        feature = ((0.0, 4200.0), (1.0, 0.0), (0.0, -1.0), 100.0, 6400.0, 1)
        west = ((0.0, 0.0), (0.0, 1.0), (1.0, 0.0), 100.0, 4100.0, 1)
        ops = [bed]
        notes = BR.finish_room(ops, (0, 0), 0.0, 2900.0, feature, [feature, west], face, {"ceiling": {"type": "cove"}}, place, 2, tree_bounds, AT.build,
                               ["glass wardrobe return not built: it would cover a door or window on the side wall (or its swing)"])
        self.assertTrue(any("return not built" in n for n in notes))
        self.assertFalse(any("too short" in n for n in notes))


class PhotoMatchedPieces(unittest.TestCase):
    def test_lamp_block_has_a_real_u_notch_and_three_balls(self):
        from architect_engine.furniture import parts as P_
        lamp = BF.table_lamp_stone()
        blk = next(n for n, _ in P_.walk(lamp) if n["name"] == "Lamp block")
        vs = [v for m in blk["meshes"] for v in m["v"]]
        bottom = BF.LAMP["az"] - BF.LAMP["ar"]
        self.assertTrue(any(abs(v[0]) < 6 and abs(v[2] - bottom) < 3 for v in vs), "no U bottom vertex")
        self.assertFalse(any(abs(v[0]) < BF.LAMP["ar"] * 0.5 and bottom + 5 < v[2] < BF.LAMP["bh"] - 5 for v in vs), "the notch is filled")
        balls = next(n for n, _ in P_.walk(lamp) if n["name"] == "Lamp beads")
        self.assertEqual(len(balls["meshes"]), 3)

    def test_bust_stands_in_front_of_its_pad_not_on_it(self):
        BU = BF.BUST
        self.assertLess(BU["bdy"] + BU["phy"], BU["pdy"] - BU["hy"], "the bust plinth overlaps the pad in plan")
        self.assertLessEqual(BU["ph"], BU["bz"], "the bust must not be buried in its plinth")


if __name__ == "__main__":
    unittest.main()
