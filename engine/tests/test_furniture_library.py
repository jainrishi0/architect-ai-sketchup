"""The furniture library (lib_a / lib_b / lib_c): every template builds at min / default / max size, in every choice
and style, inside its declared bounds, from real parts (no zero-size parts), and is described for the asset panel."""

import unittest
from collections import Counter
from pathlib import Path

from architect_engine.furniture import library as LB
from architect_engine.furniture.catalog import TEMPLATES, catalog, generate, tree_bounds, world_meshes
from architect_engine.furniture.styles import STYLES

# read from extension/architect_ai/assets.rb (the assets owner may add rooms / categories: Kids, Hallway, Prayer room...)
ROOMS = {"living", "bedroom", "kitchen", "dining", "bathroom", "study", "outdoor", "any"}
CATS = {"sofa", "chair", "bed", "table", "wardrobe", "storage", "kitchen", "appliance", "sanitary", "plumbing fixture", "light", "decor", "plant", "rug",
        "curtain", "unsorted"}
X_KEYS, Y_KEYS, Z_KEYS = ("width", "set_width"), ("depth", "set_depth"), ("height",)
NEW = sorted(LB.LIB)


def dims_at(tid, which):
    sz = LB.LIB[tid]["size"]
    pick = {"min": 0, "default": 1, "max": 2}[which]
    return {k: v[pick] for k, v in sz.items()}


def choice_options(tid):
    return [(k, c) for k, _, kind, ch in LB.LIB[tid]["form"] if kind == "choice" and ch for c in ch]


class FurnitureLibrary(unittest.TestCase):
    def check_bounds(self, tid, r, dims, label):
        lo, hi = tree_bounds(r["tree"])
        ext = [hi[i] - lo[i] for i in range(3)]
        small_ok = tid in ("towel_rail", "shower_partition")  # these hold bars / a thin glass sheet: depth / height is only a limit
        for keys, i in ((X_KEYS, 0), (Y_KEYS, 1), (Z_KEYS, 2)):
            for k in keys:
                if k in dims:
                    top = hi[i] if i == 1 else ext[i]  # y: the back (wall) side is the limit; handles may stand off the front
                    self.assertLessEqual(top, dims[k] + 1.0, f"{tid} {label}: {k} {dims[k]} but built {top:.1f}")
                    if not small_ok:
                        self.assertGreater(ext[i], 0.25 * dims[k], f"{tid} {label}: {k} {dims[k]} but built only {ext[i]:.1f}")
        self.assertGreaterEqual(lo[0], -1.0, f"{tid} {label}")
        self.assertGreaterEqual(lo[1], -61.0, f"{tid} {label}: front stands off more than a handle")
        self.assertGreaterEqual(lo[2], -1.0, f"{tid} {label}: below the floor")
        for k in Y_KEYS:
            if k in dims:
                self.assertLessEqual(hi[1], dims[k] + 1.0)

    def test_every_template_builds_at_min_default_max_inside_bounds(self):
        for tid in NEW:
            for which in ("min", "default", "max"):
                dims = dims_at(tid, which)
                with self.subTest(tid=tid, size=which):
                    r = generate(tid, dims, lod=2)
                    self.check_bounds(tid, r, dims, which)
                    for k, v in dims.items():
                        self.assertEqual(r["spec"]["params"][k]["value"], float(v), (tid, k))
                    if dims:
                        self.assertEqual(r["spec"]["params"][next(iter(dims))]["source"], "user")

    def test_every_choice_every_lod_and_every_style_builds(self):
        for tid in NEW:
            dims = dims_at(tid, "default")
            faces = []
            for lod in (1, 2, 3):
                with self.subTest(tid=tid, lod=lod):
                    r = generate(tid, dims, lod=lod)
                    faces.append(r["faces"])
                    self.check_bounds(tid, r, dims, f"lod{lod}")
            self.assertEqual(faces, sorted(faces), f"{tid}: detail must not shrink with LOD")
            for key, c in choice_options(tid):
                with self.subTest(tid=tid, choice=f"{key}={c}"):
                    r = generate(tid, {**dims, key: c}, lod=1)
                    self.check_bounds(tid, r, dims, f"{key}={c}")
            for style in STYLES:
                with self.subTest(tid=tid, style=style):
                    generate(tid, dims, lod=1, style=style)

    def test_no_zero_size_parts_and_every_piece_has_real_parts(self):
        for tid in NEW:
            r = generate(tid, dims_at(tid, "default"), lod=2)
            leaves = [(n, vs) for n, vs, _ in world_meshes(r["tree"]) if vs]
            nodes = {id(n) for n, _ in leaves}
            with self.subTest(tid=tid):
                self.assertGreaterEqual(len(leaves), 4, f"{tid} must be built from real parts, not a placeholder block")
                self.assertEqual(r["parts"], len(nodes))
                self.assertGreaterEqual(len({n["name"] for n, _ in leaves}), 3, f"{tid}: parts must have distinct names / roles")
                for n, vs in leaves:
                    ext = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
                    self.assertTrue(all(e >= 0.5 for e in ext), f"{tid}: part {n['name']!r} has a zero-size direction {ext}")
                    self.assertTrue(n.get("material"), f"{tid}: part {n['name']!r} has no material")

    def test_catalogue_describes_every_template_for_the_panel(self):
        cat = {t["id"]: t for t in catalog()["templates"]}
        self.assertEqual(set(cat), set(TEMPLATES))
        for tid in LB.CORE_META:
            self.assertIn(tid, cat)
            self.assertIn(cat[tid]["room"], ROOMS)
            self.assertIn(cat[tid]["asset_category"], CATS)
        for tid in NEW:
            t = cat[tid]
            with self.subTest(tid=tid):
                self.assertIn(t["room"], ROOMS)
                self.assertIn(t["asset_category"], CATS)
                self.assertGreaterEqual(len(t["styles"]), 4)
                self.assertGreaterEqual(t["variants"], 2)
                self.assertTrue(t["fields"] and t["roles"] and t["category"])
                self.assertGreaterEqual(len(t["presets"]), 3)
                for k, s in t["sizes"].items():
                    self.assertLess(s["min"], s["default"], (tid, k))
                    self.assertLess(s["default"], s["max"], (tid, k))
                for p in t["presets"]:
                    for k, v in p["params"].items():
                        if k in t["sizes"]:
                            self.assertTrue(t["sizes"][k]["min"] <= v <= t["sizes"][k]["max"], (tid, p["label"], k, v))
                    generate(tid, p["params"], lod=1)  # every preset builds

    def test_counts_by_room_and_item_total(self):
        by_room = Counter(LB.LIB[t]["room"] for t in NEW)
        by_label = Counter(LB.LIB[t]["room_label"] for t in NEW)
        self.assertGreaterEqual(len(NEW), 50)
        for room in ("living", "bedroom", "kitchen", "dining", "bathroom", "study", "outdoor", "any"):
            self.assertGreaterEqual(by_room[room], 3, (room, by_room))
        for label in ("Bedroom", "Kids", "Living", "Dining", "Kitchen", "Bathroom", "Home office", "Hallway", "Prayer room", "Outdoor", "Entertainment", "Lighting"):
            self.assertGreaterEqual(by_label[label], 1, (label, by_label))
        stats = LB.stats(TEMPLATES)
        print("\nlibrary templates by room:", dict(by_room), "| by Coohom room:", dict(by_label), "|", stats)
        self.assertEqual(stats["templates_before"], 17)
        self.assertEqual(stats["templates_after"], 17 + len(NEW))
        self.assertGreater(stats["items_after"], 10 * stats["items_before"])

    def test_each_style_gives_three_different_variations_that_keep_the_size(self):
        for tid in NEW:
            dims = dims_at(tid, "default")
            for style in STYLES:
                vs = [generate(tid, dims, 1, style, variant=v) for v in range(3)]
                picks = [tuple(sorted((k, str(p["value"])) for k, p in v["spec"]["params"].items() if p["source"] == "style")) for v in vs]
                with self.subTest(tid=tid, style=style):
                    self.assertEqual(len(set(picks)), 3)
                    self.assertTrue(all(abs(v["size_mm"][0] - vs[0]["size_mm"][0]) < 1.0 for v in vs), "a variation keeps the width")

    def test_bad_input_is_refused_and_assets_lines_are_current(self):
        with self.assertRaises(ValueError):
            generate("bunk_bed", {"width": 100})
        with self.assertRaises(ValueError):
            generate("pendant", {"shade": "square"})
        with self.assertRaises(ValueError):
            generate("kitchen_run", {"handle_style": "laser"})
        lines = Path(LB.__file__).with_name("assets_rb_lines.txt")
        self.assertTrue(lines.exists(), "run: python -c \"from architect_engine.furniture import library; open('assets_rb_lines.txt','w').write(library.assets_rb_lines())\" in the furniture folder")
        self.assertEqual(lines.read_text(encoding="utf-8"), LB.assets_rb_lines())


if __name__ == "__main__":
    unittest.main()
