"""AI5: references -> composed design -> alternatives for the selected room; furniture photo sizes; the assistant.
Recorded readings: no vision model is needed (the model's part, reading one image into the form, is test_vision's)."""

import os
import tempfile
import unittest
from unittest import mock

from architect_engine import ai_design as A
from architect_engine import design_spec as DS

LIVING = {"room_type": "living", "style": "modern_luxury", "concept": None, "floor": {"material": "marble", "tone": "light"},
          "walls": {"treatment": "paint", "tone": "light"}, "ceiling": {"type": "cove", "tone": "light"},
          "feature_wall": {"where": "tv_wall", "treatment": "fluted_panels"}, "furniture": [{"piece": "sofa"}, {"piece": "armchair"}],
          "lighting": ["cove", "downlights"], "notes": ""}
PANELLED = dict(LIVING, ceiling={"type": None, "tone": None}, walls={"treatment": "mouldings", "tone": "mid"},
                feature_wall={"where": "sofa_wall", "treatment": "mouldings"}, floor={"material": "wood_planks", "tone": "mid"}, style="neoclassical")
DARK = dict(LIVING, walls={"treatment": "paint", "tone": "dark"}, floor={"material": "wood_planks", "tone": "dark"}, style="industrial",
            ceiling={"type": "flat", "tone": "dark"}, feature_wall={"where": "none", "treatment": None})
ROOM = {"id": "A-R4", "type": "living", "name": "Living room", "area_m2": 28.0, "height_mm": 3000}
SMALL = {"id": "A-R1", "type": "bedroom", "name": "Bedroom", "area_m2": 10.5, "height_mm": 2700}
BATH = {"id": "A-R2", "type": "bathroom", "name": "Bath", "area_m2": 4.5, "height_mm": 2700}
PAL = [{"rgb": [236, 228, 214], "share": 0.5}, {"rgb": [120, 96, 70], "share": 0.3}, {"rgb": [40, 38, 36], "share": 0.2}]


class Roles(unittest.TestCase):
    def test_the_users_words_assign_each_image_a_part(self):
        r = A.roles("Take the ceiling from the first image, the wall panelling from the second, the furniture style from the third "
                    "and the colour palette from the fourth", 4)
        self.assertEqual({i: sorted(v) for i, v in r.items()}, {0: ["ceiling"], 1: ["walls"], 2: ["furniture"], 3: ["palette"]})

    def test_mix_and_unnamed_images(self):
        r = A.roles("mix the second and third", 3)
        self.assertEqual(r[0], set())
        self.assertEqual(r[1], A.ALL)
        self.assertEqual(A.roles("", 2), {0: A.ALL, 1: A.ALL})
        self.assertEqual(A.roles("use image 2 for the walls", 2)[1], {"walls"})


class Compose(unittest.TestCase):
    def test_named_parts_win_and_clashes_are_reported(self):
        c = A.compose([LIVING, PANELLED, DARK], {0: {"ceiling"}, 1: {"walls", "ceiling"}, 2: {"palette", "floor"}}, [None, None, PAL])
        self.assertEqual(c["sources"]["walls"], 2)
        self.assertEqual(c["sources"]["ceiling"], 1)
        self.assertTrue(any("ceiling" in x and "named first" in x for x in c["conflicts"]))
        self.assertEqual(c["reading"]["floor"]["tone"], "dark")
        self.assertEqual(c["palette"], PAL)

    def test_an_image_without_the_named_part_falls_back_and_says_so(self):
        c = A.compose([PANELLED, LIVING], {0: {"ceiling"}, 1: {"walls"}}, None)
        self.assertEqual(c["sources"]["ceiling"], 2)
        self.assertTrue(any("does not show a ceiling" in n for n in c["notes"]))


class Alternatives(unittest.TestCase):
    def test_three_alternatives_change_only_the_selected_room(self):
        alts, comp = A.alternatives([LIVING, PANELLED], A.roles("ceiling from the first, panelling from the second", 2), [PAL, None], ROOM)
        self.assertEqual([a["key"] for a in alts], ["A", "B", "C"])
        for a in alts:
            d = DS.complete(a["design"])
            self.assertEqual(set((d.get("rooms") or {})), {"A-R4"})  # nothing outside the selected room
            DS.validate({k: v for k, v in d.items() if k != "concept"})
        self.assertEqual(alts[0]["changes"]["ceiling"]["type"], "cove")
        self.assertEqual(alts[0]["changes"]["panels"], "neoclassical")

    def test_adapted_option_fits_a_small_low_room_and_a_wet_room(self):
        alts, _ = A.alternatives([DARK], {0: A.ALL}, [None], SMALL)
        self.assertTrue(any("tone lighter" in w for w in alts[1]["why"]))
        alts, _ = A.alternatives([LIVING], {0: A.ALL}, [None], dict(SMALL, area_m2=8.0))
        self.assertTrue(any("false ceiling" in w for w in alts[1]["why"]))
        self.assertEqual(alts[1]["changes"]["ceiling"]["type"], "false")
        alts, _ = A.alternatives([DARK], {0: A.ALL}, [None], BATH)
        self.assertTrue(any("wet room" in w for w in alts[1]["why"]))

    def test_wall_scope_keeps_floor_ceiling_and_furniture(self):
        alts, _ = A.alternatives([LIVING, PANELLED], {0: A.ALL, 1: A.ALL}, [None, None], ROOM, scope="wall")
        for a in alts:
            self.assertFalse({"floor", "ceiling", "style"} & set(a["changes"]), a["changes"])


class Furniture(unittest.TestCase):
    READ = {"piece": "sofa", "style": "modern_luxury", "arm": "track", "legs": "hidden", "shape": "rectangular", "material": "boucle",
            "tone": "light", "frame": None, "headboard": None, "notes": ""}

    def test_sizes_are_asked_for_never_invented(self):
        r = A.furniture(self.READ)
        self.assertEqual({n["key"] for n in r["needs"]}, {"width", "depth", "seat_height"})
        self.assertTrue(all("not measurable" in n["why"] for n in r["needs"]))
        r = A.furniture(self.READ, dims={"width": 2100, "depth": 950, "seat_height": 420})
        self.assertEqual(r["needs"], [])
        self.assertEqual(r["spec"]["params"]["width"], 2100)
        r = A.furniture(self.READ, dims={"width": 21, "depth": 950, "seat_height": 420})
        self.assertEqual([n["key"] for n in r["needs"]], ["width"])

    def test_readings_are_cached_by_content(self):
        f = os.path.join(tempfile.mkdtemp(), "ref.png")
        with open(f, "wb") as fh:
            fh.write(b"\x89PNG\r\n\x1a\n" + os.urandom(64))
        with mock.patch.object(A, "CACHE", tempfile.mkdtemp()), mock.patch.object(A.V, "read", return_value={"reading": LIVING, "model": "m"}) as rd:
            A.cached_read(f)
            r = A.cached_read(f)
        self.assertEqual(rd.call_count, 1)
        self.assertTrue(r["cached"])


class Assistant(unittest.TestCase):
    CTX = {"room": {"id": "A-R1", "type": "bedroom"}, "references": [{}, {}, {}],
           "rooms": [{"id": "A-R1", "type": "bedroom", "name": "Bedroom"}, {"id": "A-R3", "type": "bedroom", "name": "Bedroom 2"},
                     {"id": "A-R4", "type": "living", "name": "Living room"}]}

    def test_intents(self):
        a = lambda m, **kw: A.assistant(dict(self.CTX, **kw), m)  # noqa: E731
        self.assertEqual(a("use the first image's ceiling")["action"], "roles")
        self.assertEqual(a("mix the second and third")["action"], "roles")
        self.assertEqual(a("show me two alternatives")["action"], "alternatives")
        self.assertEqual(a("go with option b")["key"], "B")
        self.assertEqual(a("make this more luxurious")["action"], "restyle")
        self.assertEqual(a("make the panelling more subtle")["action"], "restyle")
        self.assertEqual(a("use the same finish in the other bedroom")["rooms"], ["A-R3"])
        self.assertEqual(a("make it suitable for my room")["key"], "B")
        self.assertEqual(a("keep the existing layout and only change the wall")["scope"], "wall")
        p = a("use this furniture design but reduce its width to 1800 mm", piece={"name": "Sofa"})
        self.assertEqual(p["params"], {"width": 1800})
        p = a("keep my existing sofa but change its upholstery to velvet", piece={"name": "Sofa"})
        self.assertEqual(p["params"], {"material_fabric": "fabric_green"})
        self.assertEqual(a("add a reading lamp")["action"], "instruct")

    def test_restyle_merges_parts(self):
        r = A.restyle(LIVING, {"walls": {"tone": "dark"}, "ceiling": {"type": "false"}})
        self.assertEqual(r["walls"], {"treatment": "paint", "tone": "dark"})
        self.assertEqual(r["floor"], LIVING["floor"])


class More(unittest.TestCase):
    def test_analysis_questions_and_missing_pieces(self):
        im = A.analyse([LIVING, PANELLED], [PAL, None])
        self.assertEqual(im[0]["parts"]["ceiling"]["confidence"], 1.0)
        self.assertEqual(im[1]["parts"]["ceiling"]["confidence"], 0.0)
        self.assertEqual(len(im[0]["colours"]), 3)
        comp = A.compose([PANELLED, LIVING], {0: {"ceiling"}, 1: {"walls"}}, None)
        q = A.questions(comp, ROOM, [PANELLED, LIVING])
        self.assertTrue(any("is that right" in x for x in q["questions"]))
        self.assertTrue(any("nothing is scaled from a photo" in x for x in q["assumptions"]))
        self.assertEqual(A.missing_pieces(LIVING, ["sofa 3s", "coffee table"]), ["armchair"])

    def test_consistency_explain_suggest(self):
        rooms = [{"id": "A-R1", "type": "bedroom"}, {"id": "A-R2", "type": "bedroom"}]
        design = {"rooms": {"A-R1": {"floor": "marble_tile", "sources": {"floor": "user"}}}}
        f = A.consistency(design, rooms, {"rooms": {"A-R2": {"changes": {"floor": "terrazzo"}}}})
        self.assertTrue(any("differ in floor" in x["finding"] for x in f))
        self.assertTrue(any("A-R2 no longer matches" in x["finding"] for x in f))
        alts, comp = A.alternatives([LIVING], {0: A.ALL}, [None], ROOM)
        self.assertTrue(any(line.startswith("ceiling: from image 1") for line in A.explain(comp, alts)))
        s = A.suggest(DARK, dict(SMALL, height_mm=3000, area_m2=10))
        self.assertTrue(any("feature wall" in x for x in s) and any("lighter walls" in x for x in s))
        self.assertEqual(A.assistant({"room": ROOM}, "why this design?")["action"], "explain")
        self.assertEqual(A.assistant({"room": ROOM}, "check the house for consistency")["action"], "consistency")

    def test_lighting_from_a_reference_is_a_validated_decision(self):
        alts, _ = A.alternatives([dict(LIVING, lighting=["pendant", "wall_light"])], {0: A.ALL}, [None], ROOM)
        lt = alts[0]["changes"]["lighting"]
        self.assertEqual(lt, {"downlights": "few", "pendants": True, "track": False, "wall_lights": True})
        DS.validate({k: v for k, v in DS.complete(alts[0]["design"]).items() if k != "concept"})
        with self.assertRaises(ValueError):
            DS.validate({"rooms": {"A-R1": {"lighting": {"downlights": "lots"}}}})

    def test_the_builder_honours_the_lighting_decision(self):
        import json
        from architect_engine import cad_house as C, layout_solver as S
        from tests.test_layout_solver import BRIEFS
        d = tempfile.mkdtemp()
        r = S.from_brief(BRIEFS["1bhk"], d)
        with open(r["dump_path"]) as f1, open(r["profile_path"]) as f2:
            dump, prof = json.load(f1), json.load(f2)
        base = C.build(dump, prof)
        lit = C.build(dump, prof, design={"rooms": {"A-R1": {"lighting": {"downlights": "few", "pendants": True, "wall_lights": True}}}})
        self.assertLess(lit["report"]["lighting"]["A-R1"]["downlights"], base["report"]["lighting"]["A-R1"]["downlights"])
        names = [o["name"] for o in lit["operations"]]
        self.assertEqual(sum(n.startswith("Wall light") for n in names), 2)
        self.assertGreater(sum(n.startswith("Pendant") for n in names), sum(o["name"].startswith("Pendant") for o in base["operations"]))


if __name__ == "__main__":
    unittest.main()
