"""AI3: design concepts and room alternatives. Every concept is a valid design that builds; applying one keeps the
user's own decisions; alternatives are meaningfully different (two or more of furniture style, ceiling, floor family,
wall family), never a colour change alone."""

import os
import unittest

# server.py registers its test-only job kinds at import time; this module may import it before test_server.py does
os.environ.setdefault("ARCHITECT_ENGINE_TEST", "1")

from architect_engine import cad_house as H  # noqa: E402
from architect_engine import concepts as C  # noqa: E402
from architect_engine import design_spec as D  # noqa: E402
from architect_engine import server  # noqa: E402
from house_fixture import dump, profile  # noqa: E402


class ConceptsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms = H.build(dump(), profile())["report"]["rooms"]

    def test_every_concept_builds(self):
        self.assertEqual(len(C.catalog()), 13)  # + Modern luxury, Art Deco neoclassical; AI6: minimalist, traditional Indian, biophilic, Mediterranean, transitional
        for cid in C.CONCEPTS:
            design = C.apply(cid)
            out = H.build(dump(), profile(), design=design)
            self.assertGreater(len(out["operations"]), 150, cid)
            self.assertEqual(out["report"]["unresolved"], [], cid)
            styles = {o["item"]["spec"]["style"] for o in out["operations"] if (o.get("item") or {}).get("type") == "furniture" and "spec" in o["item"]}
            self.assertEqual(styles, {C.CONCEPTS[cid]["style"]}, cid)  # the concept's construction style reaches every generated piece

    def test_apply_keeps_user_decisions(self):
        design = {"rooms": {"F-R1": {"name": "Master bedroom", "walls": "navy_paint", "floor": "terrazzo", "sources": {"walls": "user", "floor": "recommended"}}}}
        out = C.apply("japandi_calm", design)
        room = out["rooms"]["F-R1"]
        self.assertEqual((room["name"], room["walls"]), ("Master bedroom", "navy_paint"))  # user's wall kept, name kept
        self.assertNotIn("floor", room)  # a recommended value is replaced by the concept
        self.assertEqual(out["concept"], "japandi_calm")
        D.complete(out)
        with self.assertRaises(ValueError):
            C.apply("baroque")

    def test_alternatives_are_meaningfully_different(self):
        for r in self.rooms:
            alts = C.room_alternatives(None, r["id"], r["type"])
            now = D.room(D.complete(None), r["id"], r["type"])
            self.assertGreaterEqual(len(alts), 1, r["id"])
            for i, a in enumerate(alts):
                self.assertGreaterEqual(len(C.difference(a["changes"], now, r["type"])), 2, (r["id"], a["name"]))
                for b in alts[i + 1:]:
                    self.assertGreaterEqual(len(C.difference(a["changes"], b["changes"], r["type"])), 2, (r["id"], a["name"], b["name"]))
                D.validate({"rooms": {r["id"]: a["changes"]}})
        self.assertEqual(len(C.room_alternatives(None, "G-R3", "living")), 3)

    def test_colour_alone_is_not_a_difference(self):
        a = {"style": None, "walls": "white_paint", "floor": "terrazzo", "ceiling": {"type": "flat"}}
        b = {**a, "walls": "navy_paint"}
        self.assertEqual(C.difference(a, b), [])
        self.assertEqual(C.difference({**a, "style": "japandi"}, a, "bathroom"), [])  # fixtures ignore furniture style
        self.assertEqual(C.difference({**a, "floor": "oak_floor"}, {**a, "floor": "parquet_oak"}), ["floor"])  # plank vs herringbone

    def test_engine_jobs(self):
        for kind in ("design.concepts", "design.concept", "design.alternatives"):
            self.assertIn(kind, server.KINDS)


if __name__ == "__main__":
    unittest.main()
