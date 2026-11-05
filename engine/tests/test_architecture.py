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
        self.assertTrue({"False ceiling", "Roof slab", "Partition P1", "Chajja W3"} <= names)
        opens = sorted(o["item"]["template"] for o in ops if o["op"] == "furniture" and o["item"]["type"] == "opening")
        self.assertEqual(opens, ["casement", "fixed", "flush", "sliding"])
        furn = sorted(i["template"] for i in r["items"])
        self.assertEqual(furn, ["armchair", "bed", "bedside", "bedside", "dresser", "tv_unit", "wardrobe"])
        part = r["room"]["partition"]
        for i in r["items"]:  # nothing stands in the partition; the bed and bedsides back onto it
            x0, y0, x1, y1 = i["rect"]
            self.assertFalse(x0 < part["length"] and y1 > part["y"] + 0.5 and y0 < part["y"] + part["thickness"] - 0.5, i)
        self.assertEqual(r["room"]["walls"]["N"], "aac")


if __name__ == "__main__":
    unittest.main()
