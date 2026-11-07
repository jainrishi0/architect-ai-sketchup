import unittest

from architect_engine.architecture import room_operations
from architect_engine.furniture import geom as g
from architect_engine.furniture.catalog import world_meshes
from architect_engine.interior import layout

ROOM = {"width_mm": 4000, "depth_mm": 5000, "height_mm": 3000, "wall_mm": 200}


def mesh(data):
    m = g.Mesh()
    for f in data["f"]:
        m.poly([data["v"][i] for i in f])
    return m


class ArchitectureTest(unittest.TestCase):
    def test_default_shell_has_frame_openings_and_closed_solids(self):
        r = room_operations(dict(ROOM))
        ops = r["operations"]
        names = [o["name"] for o in ops]
        for n in ("Floor", "Wall South", "Wall East", "Wall North", "Wall West", "Column SW", "Beam N", "Lintel D1",
                  "Lintel W1", "Chajja W1", "Chajja W2"):
            self.assertIn(n, names)
        self.assertNotIn("Chajja D1", names)  # sunshades over windows only
        solids = [o for o in ops if o["op"] == "solid"]
        self.assertTrue(all(g.check(mesh(o["mesh"])) == (True, True) for o in solids))
        items = [o for o in ops if o["op"] == "furniture"]
        self.assertEqual(sorted(o["item"]["template"] for o in items), ["casement", "flush", "sliding"])
        for o in items:  # every door / window part is a closed, outward solid
            for _, vs, fs in world_meshes(o["tree"]):
                m = g.Mesh()
                for f in fs:
                    m.poly([vs[i] for i in f])
                self.assertEqual(g.check(m), (True, True), o["name"])
        # wall volume is net of openings and lintels: west wall 4600 long x 2550 high x 200, minus door 900 x 2100,
        # minus lintel 1200 x 150
        west = next(o for o in solids if o["name"] == "Wall West")
        self.assertAlmostEqual(g.volume(mesh(west["mesh"])) / 1e9, 4.6 * 2.55 * 0.2 - 0.9 * 2.1 * 0.2 - 1.2 * 0.15 * 0.2, places=4)
        self.assertEqual([o["id"] for o in r["room"]["openings"]], ["D1", "W1", "W2"])
        hw = {h["item"]: h["modelled"] for o in items for h in o["item"]["schedule"]["hardware"]}
        self.assertTrue(hw["Butt hinge 100 mm, stainless steel"])
        self.assertFalse(hw["Mortise lock body + cylinder"])  # listed for purchase only
        self.assertTrue(all("not structural" in o.get("note", "") for o in solids if "RCC" in o["category"]))

    def test_openings_are_validated(self):
        for bad in ([{"id": "X", "kind": "door", "type": "flush", "wall": "S", "offset": 150, "width": 900, "height": 2100}],
                    [{"id": "X", "kind": "window", "type": "sliding", "wall": "E", "offset": 2300, "width": 1500, "height": 2000,
                      "sill": 900}],
                    [{"id": "X", "kind": "window", "type": "louvre", "wall": "E", "offset": 2300, "width": 900, "height": 900,
                      "sill": 900}],
                    [{"id": "A", "kind": "door", "type": "flush", "wall": "S", "offset": 1000, "width": 900, "height": 2100},
                     {"id": "B", "kind": "door", "type": "flush", "wall": "S", "offset": 1900, "width": 900, "height": 2100}]):
            with self.assertRaises(ValueError):
                room_operations({**ROOM, "openings": bad})
        plain = room_operations({**ROOM, "openings": []})
        self.assertFalse([o for o in plain["operations"] if o["op"] == "furniture"])

    def test_layouts_keep_doors_and_windows_clear(self):
        openings = room_operations(dict(ROOM))["room"]["openings"]
        for kind in ("bedroom", "living", "dining", "kitchen", "office"):  # default openings: every layout fits
            d = layout({"room_type": kind, "room": {**ROOM, "openings": openings}})
            self.assertFalse(d["warnings"], (kind, d["warnings"]))
        north_door = [{"id": "D9", "kind": "door", "type": "flush", "wall": "N", "offset": 1800, "width": 900, "height": 2100}]
        d = layout({"room_type": "bedroom", "room": {**ROOM, "openings": north_door}})
        self.assertTrue(any("Queen bed" in m and "door D9" in m for m in d["warnings"]), d["warnings"])
        high_window = [{"id": "W9", "kind": "window", "type": "sliding", "wall": "S", "offset": 900, "width": 1200, "height": 1200,
                        "sill": 900}]
        d = layout({"room_type": "bedroom", "room": {**ROOM, "openings": high_window}})
        self.assertTrue(any("Wardrobe" in m and "window W9" in m for m in d["warnings"]), d["warnings"])


class DemoRoomTest(unittest.TestCase):
    def test_demo_room_integrates_every_generator(self):
        from architect_engine.demo import demo_room

        r = demo_room()
        self.assertFalse(r["warnings"])
        ops = r["operations"]
        solids = [o for o in ops if o["op"] == "solid"]
        self.assertTrue(all(g.check(mesh(o["mesh"])) == (True, True) for o in solids))
        cats = {o["category"] for o in solids if o["category"].startswith("Wall")}
        self.assertEqual(cats, {"Wall - Brick masonry", "Wall - AAC block masonry", "Wall - Gypsum partition"})
        names = {o["name"] for o in ops}
        self.assertTrue({"Ceiling drop band (bedroom)", "Raised ceiling panel (bedroom)", "Ceiling board (dressing)", "Roof slab",
                         "Partition stud zone", "Chajja W3", "D2 - Door - flush"} <= names)
        opens = sorted(o["item"]["template"] for o in ops if o["op"] == "furniture" and o["item"]["type"] == "opening")
        self.assertEqual(opens, ["casement", "fixed", "flush", "flush", "sliding"])  # D2: the partition door
        furn = sorted(i["template"] for i in r["items"])
        self.assertEqual(furn, ["armchair", "bed", "bedside", "bedside", "dresser", "tv_unit", "wardrobe"])
        part = r["room"]["partition"]
        for i in r["items"]:  # nothing stands in the partition; the bed and bedsides back onto it
            x0, y0, x1, y1 = i["rect"]
            self.assertFalse(x0 < 4540 and y1 > part["y"] + 0.5 and y0 < part["y"] + part["thickness"] - 0.5, i)
        self.assertEqual(r["room"]["walls"]["N"], "aac")


SOFT = {"cushion", "seat cushion", "back cushion", "pillow", "mattress", "bedding", "upholstered frame", "arm", "back frame",
        "rail", "back", "seat", "plan symbol", "rug"}  # rug (A5): furniture legs stand on it
BASELINE = {  # bd6d44c furniture footprints (interior mm): must not move
    "bed": [898.0, 1879.0, 2502.0, 4000.0], "tv_unit": [800.0, 0, 2600.0, 418.0], "armchair": [3640.0, 200, 4540.0, 1120.0],
    "wardrobe": [0, 4906.0, 1800.0, 5540.0], "dresser": [2400.0, 5056.0, 3600.0, 5540.0]}


def world_parts(ops):
    """(op index, name, role, lo, hi, vertices, faces) for every mesh of every operation, in room coordinates."""
    import math as _m
    out = []
    for k, o in enumerate(ops):
        if o["op"] == "box":
            (x, y, z), (a, b, c) = o["origin"], o["size"]
            m = g.box(x, y, z, x + a, y + b, z + c)
            meshes = [(o["name"], "floor", m.v, m.f)]
            at, rot = (0, 0, 0), 0
        elif o["op"] == "solid":
            meshes = [(o["name"], o["category"], o["mesh"]["v"], o["mesh"]["f"])]
            at, rot = o["at"], o["rot"]
        elif o["op"] == "furniture":
            meshes = [(n["name"], n["role"], vs, fs) for n, vs, fs in world_meshes(o["tree"])]
            at, rot = o["at"], o["rot"]
        else:
            continue
        c, s = round(_m.cos(_m.radians(rot))), round(_m.sin(_m.radians(rot)))
        for name, role, vs, fs in meshes:
            wv = [[v[0] * c - v[1] * s + at[0], v[0] * s + v[1] * c + at[1], v[2] + at[2]] for v in vs]
            lo = [min(v[i] for v in wv) for i in range(3)]
            hi = [max(v[i] for v in wv) for i in range(3)]
            out.append((k, name, role, lo, hi, wv, fs))
    return out


def clashes(parts):
    """Pairs of parts from DIFFERENT operations that interpenetrate (> 1 mm, confirmed inside both meshes)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    from furniture_review import overlap

    hard = [p for p in parts if p[2] not in SOFT]
    hard.sort(key=lambda p: p[3][0])
    found = []
    for i, a in enumerate(hard):
        for b in hard[i + 1:]:
            if b[3][0] >= a[4][0] - 1:
                break
            if a[0] == b[0]:
                continue
            if overlap((a[1], a[2], a[3], a[4], False, 0, a[5], a[6]), (b[1], b[2], b[3], b[4], False, 1, b[5], b[6])):
                found.append(f"{a[1]} / {b[1]}")
    return found


class DemoDetailingTest(unittest.TestCase):
    def test_detailed_demo_is_clean_and_keeps_the_baseline(self):
        from architect_engine.demo import demo_room

        for detail in ("construction", "finish"):
            r = demo_room({"detail": detail})
            self.assertFalse(r["warnings"], detail)
            rects = {i["template"]: i["rect"] for i in r["items"]}
            for k, v in BASELINE.items():
                self.assertEqual(rects[k], v, (detail, k))  # furniture positions unchanged
            self.assertEqual({k: r["room"][k] for k in ("width_mm", "depth_mm", "height_mm")},
                             {"width_mm": 5000, "depth_mm": 6000, "height_mm": 3000})
            parts = world_parts(r["operations"])
            for k, name, role, lo, hi, vs, fs in parts:  # every part closed and outward
                m = g.Mesh()
                for f in fs:
                    m.poly([vs[i] for i in f])
                self.assertEqual(g.check(m), (True, True), (detail, name))
            self.assertEqual(clashes(parts), [], detail)  # nothing passes through anything else
            ops = r["operations"]
            self.assertTrue(all(o.get("material") for o in ops if o["op"] == "solid"))  # material assignment
            framing = [o for o in ops if o["op"] == "furniture" and o["item"].get("kind") == "framing"]
            self.assertEqual(bool(framing), detail == "construction")
            basis = {l["basis"] for l in r["schedule"]}
            self.assertTrue({"modelled", "calculated", "schedule only"} <= basis)
            if detail == "finish":
                self.assertIn("estimate", basis)  # framing quantity estimated when not modelled

    def test_wall_layers_share_the_openings_and_keep_the_nominal_thickness(self):
        spec = {"*": {"inside": {"plaster_mm": 12, "finish": "tiles", "material": "tile_grey"},
                      "outside": {"plaster_mm": 15, "finish": "paint", "material": "paint_ext_cream"}}}
        r = room_operations({**ROOM, "walls_mm": {"S": 300, "E": 230, "N": 230, "W": 150}, "wall_finish": spec})
        ops = {o["name"]: o for o in r["operations"] if o["op"] == "solid"}
        self.assertEqual(r["room"]["walls_mm"], {"S": 300, "E": 230, "N": 230, "W": 150})
        for wl, t in (("South", 300), ("West", 150)):
            names = [n for n in ops if n.endswith(f"{wl[0]} inside") or n.endswith(f"{wl[0]} outside") or n == f"Wall {wl}"]
            ys = []
            for n in names:
                vs = ops[n]["mesh"]["v"]
                ys.append((min(v[1] for v in vs), max(v[1] for v in vs)))
            self.assertAlmostEqual(min(y[0] for y in ys), 0, places=3)  # outside face
            self.assertAlmostEqual(max(y[1] for y in ys), t, places=3)  # inside face: the nominal thickness
        self.assertIn("Wall tiles incl. adhesive S inside", ops)
        # every layer of the west wall has the door opening at the same place (x range in the wall frame)
        def holes_x(o):
            vs = o["mesh"]["v"]
            return sorted({round(v[0], 3) for v in vs})
        door = next(x for x in r["room"]["openings"] if x["id"] == "D1")
        x0, x1 = door["offset"] - door["width"] / 2, door["offset"] + door["width"] / 2
        for n in ("Plaster W inside", "Wall tiles incl. adhesive W inside", "Plaster W outside"):  # layers: finished opening
            xs = holes_x(ops[n])
            start = min(xs)
            self.assertTrue(any(abs(x - x0) < 1e-3 for x in xs) or any(abs(x - (x0 - start)) < 1e-3 for x in xs), n)
        # masonry core: the opening is wider by the 12 mm inside plaster that returns into the reveal, and the return
        # pieces fill exactly that gap (x0 - 12 .. x0 on the hinge jamb, x1 .. x1 + 12 on the other)
        core = holes_x(ops["Wall West"])
        self.assertTrue(any(abs(x - (x0 - 12)) < 1e-3 for x in core) and not any(abs(x - x0) < 1e-3 for x in core))
        left = holes_x(ops["Reveal plaster D1 left"])
        right = holes_x(ops["Reveal plaster D1 right"])
        self.assertEqual((round(min(left), 3), round(max(left), 3)), (round(x0 - 12, 3), round(x0, 3)))
        self.assertEqual((round(min(right), 3), round(max(right), 3)), (round(x1, 3), round(x1 + 12, 3)))
        parts = world_parts(r["operations"])
        self.assertEqual(clashes(parts), [])
        # per-wall thickness reaches the layouts: the interior starts at (west, south) = (150, 300)
        d = layout({"room_type": "bedroom", "room": {**ROOM, **r["room"]}})
        self.assertFalse(d["warnings"], d["warnings"])
        built = [o for o in d["operations"] if o["op"] == "furniture"]
        wr = next(o for o in built if o["item"]["template"] == "wardrobe")
        self.assertGreaterEqual(min(p[3][1] for p in world_parts([wr])), 300 - 0.5)


if __name__ == "__main__":
    unittest.main()
